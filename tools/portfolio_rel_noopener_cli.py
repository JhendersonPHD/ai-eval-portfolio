#!/usr/bin/env python3
"""portfolio_rel_noopener_cli.py — rel=noopener EFFECTIVENESS auditor (W388).

Pure stdlib, offline, deterministic. Reads local HTML with ``html.parser`` and
answers the question no incumbent in this lane asks: when a page DECLARES an
opener-severing guard (``rel="noopener"``), does that declaration actually
reach the browser — and are there context-creating declarations every
existing tool walks straight past?

Gap analysis (all incumbents read 2026-12-26; none covers these axes):
  * scripts/check_anchor_rel_noopener.py (W107) — static <a>/<area>/<form>/
    <base> laws N1-N6, advisories M1-M3, J1/J2 over STANDALONE *.js. It builds
    ``{k.lower(): v for k, v in attrs}`` per tag (line 207): on a DUPLICATE
    attribute a dict keeps the LAST value while the HTML parser — and every
    browser — keeps the FIRST. So
    ``<a target="_blank" rel="opener" rel="noopener">`` reads SAFE to W107
    while the browser ships a live window.opener (fail-open); the mirror order
    is a false positive. It never reads <button>/<input> and never reads on*
    handler attributes.
  * tools/check_external_link_rel.py (W223) — injected <a strings and INLINE
    <script> bodies only; never on* attributes, never formtarget, never
    duplicate-attribute semantics.
  * scripts/check_ext_link_rel.py (W337), scripts/link_target_rel_audit_cli.py,
    tools/external_link_lint.py — static anchors only.
  * tools/portfolio_lazy_img_cli.py (W387) — image loading hints, disjoint.

Semantics used throughout: the BROWSER read is the FIRST occurrence of every
attribute (WHATWG tokenizer: duplicate attribute is a parse error, subsequent
occurrences dropped); the incumbent dict read is the LAST. A law fires only
when those two reads flip the verdict.

Laws fired (schema ``l3-portfolio/rel-noopener-effect/v1``):

 R1 shadowed_verdict_flip  duplicate rel= or target= on one <a>/<area>/<form>/
      <base> where first-vs-last flips the audit verdict on a context the
      browser actually opens (rel case) or on whether any context exists at
      all (target case). rel flip with browser-unguarded/dict-guarded =
      FAIL-OPEN; the mirror = W107 FALSE POSITIVE. Identical duplicates never
      fire (no verdict change — W107 keeps its own N-laws for the values).
 R2 formtarget_context_uncovered  <button>/<input> formtarget that creates or
      reuses an auxiliary context. W107 N5 covers <form target> only; a
      control-level formtarget overrides the form (or bypasses its absence),
      and rel is NOT a valid attribute on button/input — the element that
      declares the context cannot carry the guard. The WHATWG form submission
      algorithm nulls opener for a FRESH auxiliary context, but a named target
      REUSES an existing auxiliary context (no reset), and field reports
      (stackoverflow.com/q/70294272 — Chrome 96 / Firefox 94, 2021: a FORM
      target=_blank still exposed window.opener where the anchor case was
      already implicit-noopener) show engines shipped anchor-side protection
      first. Either way the shape is an uncovered audit surface today.
 R3 handler_context_unguarded  an on* event-handler attribute whose JS opens
      a context with no severance: window.open without a noopener feature
      string, or a "_blank" assignment with no noopener/noreferrer token in
      the handler. html.parser hands attribute values ALREADY ENTITY-DECODED,
      so ``onclick="&#x77;indow.open(...)"`` is visible here while every
      raw-line scanner (W107's JS half, W223's lexer) walks past the encoded
      bytes. Chrome 88+ implicit noopener covers anchor target=_blank ONLY —
      never window.open, never named targets.
 R4 inert_security_rel  rel carrying noopener/noreferrer/opener on an element
      outside a/area/link/form, where the spec defines no rel keywords at
      all: the author believes a guard exists; the token does nothing.

Counted, NEVER re-fired (stays with incumbents):
  static unguarded blank/named anchors, rel='opener' conflicts, form/base
  targets, inert-keyword advisories on VALID elements, standalone-*.js,
  injected-string and inline-<script> shapes (W107 N/M/J, W223 L/A), SFW
  gate, and all image-loading axes (W387).

Grounding (verified 2026-12-26 via search_hub; re-verify before quoting):
  https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/noopener
  https://html.spec.whatwg.org/multipage/links.html#link-type-noopener
  https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#attr-fs-formtarget
  https://html.spec.whatwg.org/multipage/parsing.html#parse-error-duplicate-attribute
  https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/event_handler_content_attribute
  https://owasp.org/www-community/attacks/Reverse_Tabnabbing

exit codes: 0 clean · 1 findings · 2 input law (no inputs, bad extension,
missing file, root not a directory).

Usage:
  portfolio_rel_noopener_cli.py [--fixture F ...] [--root D ...]
      [--format md|json] [--json-out PATH]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/rel-noopener-effect/v1"
TOOL = "portfolio_rel_noopener_cli"
HTML_EXT = (".html", ".htm")
SAFE_TOKENS = ("noopener", "noreferrer")
REL_SECURITY_TOKENS = SAFE_TOKENS + ("opener",)
RESERVED_INERT = ("_self", "_top", "_parent", "")
REL_VALID = ("a", "area", "link", "form")          # spec: rel keywords here only
CONTEXT_TAGS = ("a", "area", "form", "base")       # W107's static population
CONTROL_TAGS = ("button", "input")

LAW_TITLES = {
    "R1": "shadowed_verdict_flip",
    "R2": "formtarget_context_uncovered",
    "R3": "handler_context_unguarded",
    "R4": "inert_security_rel",
}


def norm(value: Optional[str]) -> str:
    """Browser keyword normalisation: collapse whitespace, lowercase."""
    return " ".join((value or "").lower().split())


def rel_guarded(rel_norm: str) -> bool:
    return bool(set(rel_norm.split()) & set(SAFE_TOKENS))


def creates_context(target_norm: str) -> bool:
    """target/formtarget keyword creating or reusing an auxiliary context."""
    return bool(target_norm) and target_norm not in RESERVED_INERT


class Tag:
    """One start tag. html.parser lowercases names, keeps duplicate pairs IN
    ORDER, entity-decodes values, and treats <script>/<style> bodies as raw
    text (markup inside JS strings never reaches us as tags)."""

    __slots__ = ("name", "line", "attrs")

    def __init__(self, name: str, line: int, attrs: List[Tuple[str, Optional[str]]]):
        self.name = name
        self.line = line
        self.attrs = attrs

    def values(self, attr: str) -> List[Optional[str]]:
        return [v for k, v in self.attrs if k == attr]

    def first(self, attr: str) -> Optional[str]:
        for k, v in self.attrs:
            if k == attr:
                return v
        return None

    def last(self, attr: str) -> Optional[str]:
        found: Optional[str] = None
        for k, v in self.attrs:
            if k == attr:
                found = v
        return found

    def count(self, attr: str) -> int:
        return sum(1 for k, _ in self.attrs if k == attr)


class Collector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: List[Tag] = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(Tag(tag, self.getpos()[0], attrs))

    def handle_startendtag(self, tag, attrs):
        self.tags.append(Tag(tag, self.getpos()[0], attrs))


def parse_html(text: str) -> List[Tag]:
    c = Collector()
    c.feed(text)
    return c.tags


def analyze_tag(t: Tag) -> Tuple[List[Dict[str, str]], Counter]:
    out: List[Dict[str, str]] = []
    counts: Counter = Counter()

    # Browser read (first) and incumbent dict read (last), normalised.
    t_b, t_d = norm(t.first("target")), norm(t.last("target"))
    r_b, r_d = norm(t.first("rel")), norm(t.last("rel"))

    # ---- R1 duplicate rel= / target= flipping the verdict.
    if t.name in CONTEXT_TAGS:
        counts["context_tags"] += 1
        if t.count("rel") > 1:
            counts["dup_attrs"] += 1
            if r_b != r_d and creates_context(t_b):
                b_safe, d_safe = rel_guarded(r_b), rel_guarded(r_d)
                if b_safe != d_safe:
                    direction = (
                        "browser keeps a live window.opener while the "
                        "last-wins dict read sees a guard (W107 FAIL-OPEN)"
                        if d_safe else
                        "browser severs opener while the last-wins dict read "
                        "sees no guard (W107 FALSE POSITIVE)")
                    out.append({"law": "R1", "detail": (
                        f"<{t.name}> declares rel twice "
                        f"(browser-first={r_b!r}, dict-last={r_d!r}) with "
                        f"target={t_b!r}: {direction}")})
        if t.count("target") > 1:
            counts["dup_attrs"] += 1
            if creates_context(t_b) != creates_context(t_d):
                if creates_context(t_b) and not rel_guarded(r_b):
                    direction = ("browser opens a context the last-wins dict "
                                 "read calls inert (W107 FAIL-OPEN)")
                else:
                    direction = ("last-wins dict read opens a context the "
                                 "browser never does (W107 FALSE POSITIVE)")
                out.append({"law": "R1", "detail": (
                    f"<{t.name}> declares target twice "
                    f"(browser-first={t_b!r}, dict-last={t_d!r}): {direction}")})

    # ---- R2 control-level formtarget.
    if t.name in CONTROL_TAGS and t.first("formtarget") is not None:
        counts["formtarget_attrs"] += 1
        ft = norm(t.first("formtarget"))          # browser: FIRST
        if creates_context(ft):
            out.append({"law": "R2", "detail": (
                f"<{t.name} formtarget={ft!r}> creates/reuses an auxiliary "
                "browsing context; no incumbent reads button/input (W107 N5 "
                "is <form target> only) and rel is invalid on this element, "
                "so the guard must sit on the owning <form> — or drop the "
                "attribute")})

    # ---- R3 unguarded context creation inside on* handlers.
    for k, v in t.attrs:
        if not k.startswith("on") or len(k) < 3:
            continue
        counts["on_attrs"] += 1
        if not v:
            continue
        low = v.lower()
        compact = "".join(low.split())
        if "window.open(" in compact:
            if "noopener" not in low:
                out.append({"law": "R3", "detail": (
                    f"<{t.name}> {k} calls window.open() with no noopener "
                    "feature string — the implicit browser default covers "
                    "anchor target=_blank only, never window.open; "
                    "entity-encoded spellings stay invisible to raw-line JS "
                    "scanners but reach this parser decoded")})
        elif '"_blank"' in compact or "'_blank'" in compact:
            if not any(s in low for s in SAFE_TOKENS):
                out.append({"law": "R3", "detail": (
                    f"<{t.name}> {k} assigns a _blank browsing-context "
                    "target with no noopener/noreferrer token in the "
                    "handler")})

    # ---- R4 rel security keyword on an element that reads no rel.
    if t.name not in REL_VALID and t.first("rel") is not None:
        hit = set(r_b.split()) & set(REL_SECURITY_TOKENS)
        if hit:
            counts["inert_rel_tags"] += 1
            extra = ""
            if creates_context(t_b):
                extra = f" and its target={t_b!r} is inert on this element too"
            out.append({"law": "R4", "detail": (
                f"<{t.name}> carries rel={r_b!r} ({', '.join(sorted(hit))}): "
                "rel keywords are defined on a/area/link/form only — the "
                "declared guard does nothing" + extra)})

    return out, counts


def audit_page(path: Path, roots: List[Path]) -> Tuple[List[Dict[str, Any]], Counter]:
    relp = str(path)
    for r in roots:
        try:
            relp = path.relative_to(r).as_posix()
            break
        except ValueError:
            continue
    text = path.read_text(encoding="utf-8", errors="replace")
    findings: List[Dict[str, Any]] = []
    total: Counter = Counter()
    for t in parse_html(text):
        fs, cs = analyze_tag(t)
        total.update(cs)
        for f in fs:
            findings.append({"page": relp, "law": f["law"],
                             "key": LAW_TITLES[f["law"]],
                             "line": t.line, "detail": f["detail"]})
        if t.name in ("a", "area"):
            total["anchors"] += 1
            if creates_context(norm(t.first("target"))):
                total["ctx_creating"] += 1
                if rel_guarded(norm(t.first("rel"))):
                    total["ctx_guarded"] += 1
    return findings, total


def collect_inputs(fixtures: List[str], roots: List[str]
                   ) -> Tuple[List[Path], List[Path], List[str]]:
    files: List[Path] = []
    used_roots: List[Path] = []
    errors: List[str] = []
    seen = set()

    def add(p: Path) -> None:
        rp = str(p.resolve())
        if rp not in seen:
            seen.add(rp)
            files.append(p)

    for f in fixtures:
        p = Path(f)
        if not p.is_file():
            errors.append(f"fixture not a file: {f}")
            continue
        if p.suffix.lower() not in HTML_EXT:
            errors.append(f"fixture extension (want .html/.htm): {f}")
            continue
        add(p)
    for r in roots:
        d = Path(r)
        if not d.is_dir():
            errors.append(f"root not a directory: {r}")
            continue
        used_roots.append(d)
        for p in sorted(d.rglob("*")):
            if p.is_file() and p.suffix.lower() in HTML_EXT:
                add(p)
    return files, used_roots, errors


def run(fixtures: List[str], roots: List[str]) -> Dict[str, Any]:
    files, used_roots, skipped = collect_inputs(fixtures, roots)
    all_findings: List[Dict[str, Any]] = []
    total: Counter = Counter()
    for p in files:
        fs, cs = audit_page(p, used_roots)
        all_findings.extend(fs)
        total.update(cs)
    all_findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["detail"]))
    by_law = Counter(f["law"] for f in all_findings)
    return {
        "schema_version": SCHEMA,
        "tool": TOOL,
        "inputs": {"fixtures": sorted(set(fixtures)), "roots": sorted(set(roots)),
                   "skipped": skipped},
        "findings": all_findings,
        "by_law": {k: by_law.get(k, 0) for k in ("R1", "R2", "R3", "R4")},
        "census": {
            "pages_scanned": len(files),
            "anchors": total.get("anchors", 0),
            "context_tags": total.get("context_tags", 0),
            "ctx_creating": total.get("ctx_creating", 0),
            "ctx_guarded": total.get("ctx_guarded", 0),
            "dup_attrs": total.get("dup_attrs", 0),
            "formtarget_attrs": total.get("formtarget_attrs", 0),
            "on_attrs": total.get("on_attrs", 0),
            "inert_rel_tags": total.get("inert_rel_tags", 0),
        },
    }


def render_md(res: Dict[str, Any]) -> str:
    c = res["census"]
    ln = [f"# {TOOL} ({SCHEMA})", ""]
    ln.append(f"pages={c['pages_scanned']} anchors={c['anchors']} "
              f"context_tags={c['context_tags']} ctx_creating={c['ctx_creating']} "
              f"ctx_guarded={c['ctx_guarded']} dup_attrs={c['dup_attrs']} "
              f"formtarget={c['formtarget_attrs']} on_attrs={c['on_attrs']} "
              f"inert_rel={c['inert_rel_tags']} findings={len(res['findings'])}")
    ln.append("")
    if not res["findings"]:
        ln.append("No findings: every declared guard reaches the browser on the "
                  "first read, and no uncovered context-creating shape "
                  "(formtarget / on* handler / inert rel) was found.")
    else:
        ln.append("| law | key | page | line | detail |")
        ln.append("|---|---|---|---|---|")
        for f in res["findings"]:
            ln.append(f"| {f['law']} | {f['key']} | {f['page']} | {f['line']} | "
                      f"{f['detail'].replace('|', '!')} |")
    if res["inputs"]["skipped"]:
        ln.append("")
        ln.append("Skipped: " + "; ".join(res["inputs"]["skipped"]))
    ln.append("")
    ln.append("by_law: " + ", ".join(f"{k}={v}" for k, v in res["by_law"].items()))
    return "\n".join(ln) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fixture", action="append", default=[])
    ap.add_argument("--root", action="append", default=[])
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)

    if not args.fixture and not args.root:
        print("input law: pass at least one --fixture or --root", file=sys.stderr)
        return 2
    files, _, errors = collect_inputs(args.fixture, args.root)
    if errors:
        for e in errors:
            print(f"input law: {e}", file=sys.stderr)
        return 2
    if not files:
        print("input law: no .html/.htm inputs resolved", file=sys.stderr)
        return 2

    res = run(args.fixture, args.root)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(res, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    if args.format == "json":
        print(json.dumps(res, sort_keys=True, indent=2))
    else:
        print(render_md(res))
    return 1 if res["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
