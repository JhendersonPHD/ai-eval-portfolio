#!/usr/bin/env python3
"""check_heading_id_anchors.py — heading/section ANCHOR-SPACE audit.

Wave 341 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md: the
30s explainers' click-to-open Deep Dive panels land on ``#section-*`` heading
anchors — if the overhaul renames or duplicates a heading anchor, nothing in
the fleet watches the HEADING scope specifically).

WHY ANOTHER ANCHOR TOOL (stated, not hidden). The fleet has four link tools
and none owns this axis:

* ``anchor_target_hygiene_cli.py`` (W329) audits the whole-document target
  space: D1 duplicate EXPLICIT ids, D2 ``<a name>`` shadowing, A1 whitespace
  ids, inbound-ambiguity counts. It reads only authored ``id`` strings — a
  heading with no id simply does not exist for it.
* ``internal_link_anchor_integrity_cli.py`` (W325) / ``check_fragment_targets.py``
  (W340) / ``check_anchor_jsonld.py`` (W75) resolve fragment EXISTENCE over
  collected ids. Existence again: derived anchors are invisible.
* ``tools/check_link_anchors.py`` covers heading anchors of ONE page for
  exact-string duplicates only; ``tools/heading_outline.py`` O3 does the
  Markdown side.

WHAT ONLY THIS CLI SEES — the EFFECTIVE anchor: every heading has an anchor
the moment any slugifier touches the page (GitHub-style renderers, TOC
generators, Markdown exports of the case studies, the Deep Dive panels the
video overhaul is adding). Effective anchor = explicit ``id`` if present,
else the GitHub slug of the heading's own text (rumdl.dev/md080 "Heading
anchors must be unique"; carets.app anchor-link guide; verified 2026-12-26
via ops/research/search_hub.py). A page can be W329-clean today and ship a
COLLIDING anchor table the first time it is regenerated. This CLI grades the
anchor table BEFORE that happens.

Spec law (MDN id global attribute + W3C WAI-ARIA H93, fetched earlier by
W329; validator.w3.org duplicate-ID error): ids must be unique per document,
non-empty, no whitespace. Fragment lookup is CASE-SENSITIVE in browsers
(getElementById) but LOWERCASES in every slugifier — so case variants are
latent collisions, not live ones.

LAWS (schema ``l3-portfolio/heading-id-anchors/v1``; determinism: sorted
findings, no clock, no network).

ERRORS (move the exit code):
  E1 ``heading_anchor_duplicate``  two+ headings on one page share one
      EFFECTIVE anchor and at least one of them carries an explicit id —
      either an authored-vs-authored duplicate (W329 D1 at heading scope,
      reported here for the heading contract) or the NEW class: authored id
      colliding with a sibling heading's derived slug. Each row lists every
      colliding heading (tag, line, explicit/derived) so the fix can pick
  E2 ``malformed_heading_anchor``  explicit heading id that cannot survive a
      URL or a bare CSS selector: empty, whitespace, non-ASCII, a
      percent-danger character, or a leading digit (``#9lives`` is valid HTML
      but needs CSS escaping).

ADVISORIES (rc-neutral; ``--strict`` promotes):
  A1 ``unaddressable_heading``     heading with no id whose text is
      slugifiable — not broken, simply not linkable; drives the per-page
      ANCHOR COVERAGE ratio the overhaul's Deep Dive links need.
  A2 ``latent_slug_collision``     two+ slugifiable id-less headings share one
      derived slug (pure derived collision: harmless in raw HTML, breaks the
      moment a generator/Markdown export runs — the W329 blind spot).
  A3 ``case_variant_anchor``       explicit heading id that is spec-valid but
      outside ``[a-z][a-z0-9_-]*`` (camelCase/uppercase) — slugifiers
      lowercase it, so ``#DeepDive`` becomes ``#deepdive`` on regeneration:
      inbound link-rot class. Case-fold collision with a sibling heading's
      effective anchor is also A3 (browsers keep them apart, slugifiers do
      not).

H1 NOTE: exactly-one-h1 and heading-ORDER are check_a11y_headings.py (W177)
law — never restated here. This CLI takes h1 only as an anchor-space member.

COLLECTION. One HTMLParser pass per page (W325/W329 convention): start tags
only, lowercased tag/attr names, ``script``/``style`` rawtext excluded so a
JS ``'<h2 id="x">'`` string never pollutes the heading space; heading text =
concatenated CDATA inside the heading, whitespace-collapsed. Default scope
``<repo>/site/**/*.html`` RECURSIVE (W260 lesson: non-recursive defaults
miss subdirs), ``page.html`` EXCLUDED by mission lock (never scanned, never
written).

Exit codes (W259/W262 fail-closed): 0 clean or advisories only · 1 errors
present (or advisories under --strict) · 2 usage/IO (root missing, zero
pages matched, output written inside scanned root) · 3 banned tree
(/home/jonathon/ZWork, /home/jonathon/Probate) with nothing read.

Usage::

    python3 scripts/check_heading_id_anchors.py                 # site/ md
    python3 scripts/check_heading_id_anchors.py --root site --json
    python3 scripts/check_heading_id_anchors.py --root x --out r.md --strict
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/heading-id-anchors/v1"
HEADINGS = ("h1", "h2", "h3", "h4", "h5", "h6")
BANNED = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"))
_EXCLUDE_NAMES = {"page.html"}
_VALID_ID_RE = re.compile(r"[A-Za-z0-9_-]+")
_SLUG_OK_RE = re.compile(r"[a-z][a-z0-9_-]*")
_WS_RE = re.compile(r"\s")

MAX_HEADING_CHARS = 240     # detail truncation
MAX_TEXT_CHARS = 120


# --------------------------------------------------------------------------
# effective anchor (GitHub-style slugger)
# --------------------------------------------------------------------------

def slugify(text: str) -> str:
    """GitHub-slugger behaviour: NFKD strip combining marks, lowercase,
    drop everything except [a-z0-9 _-], whitespace runs -> single '-'.
    Returns '' for unslugifiable text (emoji/icon-only headings)."""
    norm = unicodedata.normalize("NFKD", text)
    ascii_bits = norm.encode("ascii", "ignore").decode("ascii")
    lowered = ascii_bits.lower()
    nosym = re.sub(r"[^\w\s-]", "", lowered, flags=re.UNICODE)
    dash = re.sub(r"\s+", "-", nosym.strip())
    return re.sub(r"-{2,}", "-", dash).strip("-")


def _collapse(text_parts: Sequence[str]) -> str:
    return _WS_RE.sub(" ", " ".join(text_parts)).strip()


# --------------------------------------------------------------------------
# parsing
# --------------------------------------------------------------------------

class _Page(HTMLParser):
    """Headings in document order + explicit-id map, rawtext-excluded."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.headings: List[Dict[str, Any]] = []
        self.skip_depth = 0
        self._open: Optional[Dict[str, Any]] = None

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag in ("script", "style"):
            self.skip_depth += 1
            return
        if self.skip_depth or tag not in HEADINGS:
            return
        d = {k.lower(): (v if v is not None else "") for k, v in attrs}
        self.headings.append({
            "tag": tag,
            "id": d.get("id"),
            "line": self.getpos()[0],
            "text": [],
        })
        self._open = self.headings[-1]

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            if self.skip_depth:
                self.skip_depth -= 1
            return
        if self._open is not None and self._open["tag"] == tag:
            self._open = None

    def handle_data(self, data: str) -> None:
        if self._open is not None and data.strip():
            self._open["text"].append(data.strip())


def _effective(h: Dict[str, Any]) -> Tuple[str, str]:
    """(anchor, origin) — origin is 'explicit' or 'derived'. id-less or
    blank/whitespace ids fall back to the derived slug."""
    raw = h.get("id")
    if raw is not None:
        v = raw.strip()
        if v:
            return v, "explicit"
    return slugify(_collapse(h["text"])), "derived"


def audit_page(path: Path) -> Dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    parser = _Page()
    try:
        parser.feed(text)
        parser.close()
    except Exception:
        pass  # malformed tail still yields headings parsed so far
    for h in parser.headings:
        h["anchor"], h["origin"] = _effective(h)
        h["disp"] = _collapse(h["text"])[:MAX_TEXT_CHARS]
        if h["origin"] == "derived" and not h["anchor"]:
            h["origin"] = "unslugifiable"   # emoji/icon-only heading
    return {"headings": parser.headings}


# --------------------------------------------------------------------------
# laws
# --------------------------------------------------------------------------

def _classify(h: Dict[str, Any]) -> List[Tuple[str, str, str]]:
    """Per-heading law hits: (rule, severity, detail)."""
    out: List[Tuple[str, str, str]] = []
    rid = h.get("id")
    origin = h["origin"]
    if rid is not None and not rid.strip():
        out.append(("E2", "error",
                    f"id={rid!r}: present but blank/whitespace — spec-invalid "
                    "(anchor falls back to the derived slug)"))
    if origin == "explicit":
        danger = (not rid or _WS_RE.search(rid) or not rid.isascii()
                  or any(c in rid for c in "%\"'<>#&?/\\{}| ^"))
        if danger or not _VALID_ID_RE.fullmatch(rid):
            out.append(("E2", "error",
                        f"id={rid!r}: malformed heading anchor (empty/"
                        "whitespace/non-ASCII/dangerous char — breaks URL "
                        "fragment matching)"))
        elif rid[0].isdigit():
            out.append(("E2", "error",
                        f"id={rid!r}: leading digit — valid HTML but "
                        "unselectable in CSS without escaping (#9lives)"))
        elif not _SLUG_OK_RE.fullmatch(rid):
            out.append(("A3", "advisory",
                        f"id={rid!r}: spec-valid but a slugifier lowercases/"
                        f"rewrites it — inbound links rot on regeneration"))
    elif origin == "derived":
        out.append(("A1", "advisory",
                    f"<{h['tag']}> {h['disp']!r}: no id — anchor {h['anchor']!r}"
                    " exists only once a slugifier runs"))
    else:
        out.append(("A1", "advisory",
                    f"<{h['tag']}> {h['disp']!r}: no id and text does not "
                    "slugify — heading is unaddressable"))
    return out

def _page_laws(page: str, headings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for h in headings:
        if h["anchor"]:
            groups.setdefault(h["anchor"], []).append(h)
    for anchor, hs in sorted(groups.items()):
        if len(hs) < 2:
            continue
        explicit = [h for h in hs if h["origin"] == "explicit"]
        if explicit:                      # E1 — one is authored
            findings.append({
                "rule": "E1", "kind": "heading_anchor_duplicate",
                "severity": "error", "page": page, "anchor": anchor,
                "line": min(h["line"] for h in hs),
                "detail": "%d headings share anchor %r (%s); first author wins "
                          "getElementById, every slugifier emits %s-1 suffixes"
                          % (len(hs), anchor,
                             "+".join(sorted({h["origin"] for h in hs})),
                             anchor.lower()),
                "members": [{"tag": h["tag"], "line": h["line"],
                             "origin": h["origin"], "text": h["disp"],
                             "id": h.get("id")} for h in hs],
            })
        else:                             # A2 — pure derived, latent
            findings.append({
                "rule": "A2", "kind": "latent_slug_collision",
                "severity": "advisory", "page": page, "anchor": anchor,
                "line": min(h["line"] for h in hs),
                "detail": "%d id-less headings slugify to %r — raw HTML is "
                          "fine, the first regeneration (TOC, MD export, Deep "
                          "Dive) ships duplicate anchors" % (len(hs), anchor),
                "members": [{"tag": h["tag"], "line": h["line"],
                             "text": h["disp"]} for h in hs],
            })
    # A3 case-fold pairs: distinct anchors differing only by case are
    # separate for browsers yet merge under every slugifier. Independent of
    # group size — two singleton anchors can collide too.
    keys = sorted(groups)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if b.lower() != a.lower():
                continue
            findings.append({
                "rule": "A3", "kind": "case_variant_anchor",
                "severity": "advisory", "page": page, "anchor": a,
                "line": min(min(h["line"] for h in groups[a]),
                            min(h["line"] for h in groups[b])),
                "detail": "anchors %r and %r differ only by case — distinct "
                          "for browsers, identical after slugification"
                          % (a, b),
            })
    return findings


def scan(root: Path) -> Dict[str, Any]:
    pages = sorted(p for p in root.rglob("*.html")
                   if p.name not in _EXCLUDE_NAMES and p.is_file())
    findings: List[Dict[str, Any]] = []
    per_page: Dict[str, Dict[str, int]] = {}
    n_head = n_explicit = 0
    for p in pages:
        rel = p.relative_to(root).as_posix()
        data = audit_page(p)
        hs = data["headings"]
        n_head += len(hs)
        n_explicit += sum(1 for h in hs if h["origin"] == "explicit")
        hits: List[Dict[str, Any]] = []
        for h in hs:
            for rule, sev, detail in _classify(h):
                hits.append({
                    "rule": rule, "kind": {
                        "E2": "malformed_heading_anchor",
                        "A1": "unaddressable_heading",
                        "A3": "case_variant_anchor"}[rule],
                    "severity": sev, "page": rel, "anchor": h["anchor"],
                    "line": h["line"], "detail": detail[:MAX_HEADING_CHARS],
                })
        hits.extend(_page_laws(rel, hs))
        findings.extend(hits)
        per_page[rel] = {
            "headings": len(hs),
            "explicit": sum(1 for h in hs if h["origin"] == "explicit"),
            "derived": sum(1 for h in hs if h["origin"] == "derived"),
            "unslugifiable": sum(1 for h in hs if h["origin"] == "unslugifiable"),
        }
    findings.sort(key=lambda f: (f["page"], f["rule"], f["line"], f["detail"]))
    errors = [f for f in findings if f["severity"] == "error"]
    advisories = [f for f in findings if f["severity"] == "advisory"]
    by_rule: Dict[str, int] = {}
    for f in findings:
        by_rule[f["rule"]] = by_rule.get(f["rule"], 0) + 1
    return {
        "schema": SCHEMA,
        "root": str(root),
        "excluded": sorted(_EXCLUDE_NAMES),
        "pages": len(pages),
        "headings": n_head,
        "explicit_ids": n_explicit,
        "coverage_pct": round(100.0 * n_explicit / n_head, 1) if n_head else 0.0,
        "errors": errors,
        "advisories": advisories,
        "by_rule": by_rule,
        "per_page": per_page,
    }


# --------------------------------------------------------------------------
# reporting
# --------------------------------------------------------------------------

def to_markdown(rep: Dict[str, Any], limit: int = 60) -> str:
    ln = ["# Heading anchor-space audit", "",
          f"- root: `{rep['root']}` (excluded: "
          + ", ".join(f"`{e}`" for e in rep["excluded"]) + ")",
          f"- pages: {rep['pages']} | headings: {rep['headings']} "
          f"| explicit ids: {rep['explicit_ids']} "
          f"| anchor coverage: {rep['coverage_pct']}%",
          f"- errors: {len(rep['errors'])} | advisories: {len(rep['advisories'])} "
          f"| by rule: " + ", ".join(f"{k}={v}" for k, v in
                                    sorted(rep["by_rule"].items())),
          "",
          "Effective anchor = explicit id, else GitHub slug of heading text "
          "(rumdl.dev/md080, carets.app anchor guide). E1 = collision with an "
          "authored id (live today); A2 = collision only after regeneration.",
          ""]
    for title, rows in (("Errors", rep["errors"]), ("Advisories", rep["advisories"])):
        ln.append(f"## {title} ({len(rows)})")
        ln.append("")
        for f in rows[:limit]:
            ln.append(f"- **{f['rule']} {f['kind']}** `{f['page']}:{f['line']}` "
                      f"anchor `{f.get('anchor','') or '—'}` — {f['detail']}")
        if len(rows) > limit:
            ln.append(f"- … {len(rows) - limit} more")
        ln.append("")
    ln.append("## Per-page coverage")
    ln.append("")
    ln.append("| page | headings | explicit | derived | unslugifiable |")
    ln.append("|---|---|---|---|---|")
    for rel, c in sorted(rep["per_page"].items(),
                         key=lambda kv: (-kv[1]["headings"], kv[0]))[:40]:
        ln.append(f"| {rel} | {c['headings']} | {c['explicit']} "
                  f"| {c['derived']} | {c['unslugifiable']} |")
    if len(rep["per_page"]) > 40:
        ln.append(f"| … {len(rep['per_page']) - 40} more pages | | | | |")
    ln.append("")
    ln.append(f"_schema {rep['schema']}_")
    return "\n".join(ln) + "\n"


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="check_heading_id_anchors.py")
    ap.add_argument("--root", default=None, help="directory of *.html (default site/)")
    ap.add_argument("--out", default=None, help="write Markdown here")
    ap.add_argument("--json", action="store_true", help="machine report on stdout")
    ap.add_argument("--md", action="store_true",
                    help="write reports/heading-anchor-audit.{md,json}")
    ap.add_argument("--strict", action="store_true",
                    help="advisories also move the exit code")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--limit", type=int, default=60)
    args = ap.parse_args(argv)

    here = Path(__file__).resolve().parent.parent
    root = Path(args.root) if args.root else here / "site"
    root = root.resolve()
    if any(root == b or root in b.parents or b in root.parents for b in BANNED):
        print(f"BANNED TREE: {root}", file=sys.stderr)
        return 3
    if not root.is_dir():
        print(f"root missing: {root}", file=sys.stderr)
        return 2
    rep = scan(root)
    if rep["pages"] == 0:
        print(f"no pages under {root}", file=sys.stderr)
        return 2

    payload = {k: rep[k] for k in
               ("schema", "root", "excluded", "pages", "headings", "explicit_ids",
                "coverage_pct", "errors", "advisories", "by_rule", "per_page")}
    if args.md:
        out_dir = here / "reports"
        out_dir.mkdir(exist_ok=True)
        (out_dir / "heading-anchor-audit.md").write_text(
            to_markdown(rep, args.limit), encoding="utf-8")
        (out_dir / "heading-anchor-audit.json").write_text(
            json.dumps(payload, indent=1, sort_keys=True), encoding="utf-8")
        if not args.quiet:
            print(out_dir / "heading-anchor-audit.md")
    if args.out:
        op = Path(args.out).resolve()
        if root in op.parents:
            print("refusing output inside scanned root", file=sys.stderr)
            return 2
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(to_markdown(rep, args.limit), encoding="utf-8")
        if not args.quiet:
            print(op)
    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=True))
    elif not (args.md or args.out) and not args.quiet:
        print(f"pages={rep['pages']} headings={rep['headings']} "
              f"explicit={rep['explicit_ids']} coverage={rep['coverage_pct']}% "
              f"errors={len(rep['errors'])} advisories={len(rep['advisories'])} "
              f"rules={rep['by_rule']}")

    if rep["errors"]:
        return 1
    if args.strict and rep["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
