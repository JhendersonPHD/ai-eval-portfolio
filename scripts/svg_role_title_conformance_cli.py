#!/usr/bin/env python3
"""svg_role_title_conformance_cli.py — Wave 195: SVG role/title CONFORMANCE
MATRIX and <use> SHADOW-TREE name resolution for inline SVG.

THE GAP THIS CLI OWNS
---------------------
Three incumbents already grade inline SVG, and none of them checks whether the
AUTHOR'S DECLARATIONS CONTRADICT EACH OTHER:

* ``scripts/check_inline_svg_a11y.py`` (W175, this repo) — per-element S1/S2/S3
  (missing role, role=img unnamed, name empty/dangling) plus advisory A1
  (aria-hidden + role=img). Decorative = ``aria-hidden``/``role=presentation/
  none``; named = ``role=img`` with a name source.
* ``scripts/svg_aria_label_audit_cli.py`` (this repo) — per-PAGE rollup of the
  same shapes: NAMED / DECORATIVE / UNDECLARED / ROLE-IMG-UNNAMED.
* ``../scripts/svg_aria_label_hygiene_cli.py`` (W161, parent repo) — name
  BINDING and name QUALITY laws H1-H8 (title binds a descendant, title inside
  an unrendered subtree, title not first child, aria on a shape primitive…).

Unowned, and owned here:
(a) a DECORATIVE svg that also carries a name source — ``aria-hidden="true"``
    plus ``<title>``/``aria-label``. Both audits silently count it decorative;
    the author wrote an accessible name no technology will ever announce
    (R1 ERROR; the aria-hidden contract from SVG 2 §5.2 wins and the name is
    dead weight).
(b) ``role="img"`` asserted together with ``aria-hidden="true"`` — the exact
    contradiction W175 records only as advisory A1; here it is R2 (advisory,
    never failing outside ``--strict``) and the detail names WHICH contract is
    dead weight, because aria-hidden always wins.
(c) ``role="img"``/graphics-role with NO name source of its own while its ONLY
    name candidate lives in a ``<symbol>``/``<g>`` reached through ``<use
    href="#id">``. The SVG 1.1 use-element shadow tree copies the referenced
    subtree, but assistive technologies are inconsistent about exposing a
    ``<title>`` that never appears in the DOM of the referencing document
    (R3 ERROR; graphics-aria-1.0 makes the referencing content the accessible
    graphic — name it there).
(d) ``<title>`` text on an svg that carries neither ``role`` nor
    ``aria-hidden``: the author clearly meant it to be informative, yet the
    element is UNDECLARED in W175-S1 terms (R4 ERROR — the matrix cell where
    title intent and missing role collide; W175 fires a generic missing-role
    and never notices the wasted title).
(e) a ``role`` token that is NOT a registered ARIA role at all:
    ``role="image"`` (the author meant ``img``), ``role="graphics"``,
    ``role="svg"``. UAs match role keywords ASCII case-insensitively and
    accept a space-separated fallback list (``"graphics-document document"``),
    so casing is NOT an error — an unregistered token is: the element falls
    back to its implicit ``graphics-document`` role and the author's contract
    silently never applies (R5 ERROR). Non-canonical casing/padding is
    recorded as advisory A3: conforming UAs match, but every literal
    ``[role="img"]`` CSS selector, validator grep and downstream tool in the
    fleet will miss the element.
(f) ``<use href="#id">`` pointing at an id that exists NOWHERE on the page:
    the sprite renders nothing and no shadow name can resolve (R6 ERROR —
    W175-S3 resolves dangling ``aria-labelledby`` ids but never looks at
    ``<use>`` references).
(g) advisory A1: ``<use>``-only shadow title on an svg that HAS a resolvable
    own name anyway (belt-and-braces; recorded, never fails outside
    ``--strict``). A2: ``focusable="true"`` on an informative svg (legacy IE
    keyboard exposure; advisory only).

LAWS
----
  R1 decorative_but_named          error
  R2 role_img_and_aria_hidden      advisory
  R3 use_only_shadow_title         error
  R4 undeclared_title_only         error
  R5 role_token_not_registered   error
  R6 dangling_use_reference      error
  A1 shadow_title_with_own_name  advisory
  A2 focusable_true_on_informative advisory
  A3 role_not_canonically_written  advisory

Exit codes (W117 contract): 0 clean, 1 findings, 2 input law (missing root,
empty glob, unreadable file, malformed ``--glob``), 3 SFW-token fail-closed
(nope — this CLI scans only the portfolio's own HTML; the token gate is the
report-side guard: if the RENDERED report text contains a banned token the run
exits 3 without writing). ``--strict`` promotes advisories to findings.

Reports: Markdown + JSON, schema ``l3-portfolio/svg-role-title-conformance/v1``.
Stdout is exactly one summary line. Fully deterministic: no timestamps
anywhere, findings sorted by (file, line, code), JSON dumped with sorted
keys.

Usage
-----
    python3 scripts/svg_role_title_conformance_cli.py --root site \
        --json reports/W195-svg-role-title-conformance.json \
        --md reports/W195-svg-role-title-conformance.md
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/svg-role-title-conformance/v1"
BANNED_SFW_TOKENS = ("porn", "nsfw", "xxx", "nude", "erotic")

LAWS: Dict[str, Tuple[str, str, bool]] = {
    "R1": ("decorative_but_named", "error",
           "aria-hidden/role=presentation|none svg carries a <title> or "
           "aria-label no technology will announce"),
    "R2": ("role_img_and_aria_hidden", "advisory",
           'role="img" asserted together with aria-hidden="true": '
           "contradictory contracts, aria-hidden always wins"),
    "R3": ("use_only_shadow_title", "error",
           "informative svg whose sole name lives in a <symbol>/<g> reached "
           "via <use href> — AT exposure of shadow titles is unreliable"),
    "R4": ("undeclared_title_only", "error",
           "<title> present but the svg declares neither role nor "
           "aria-hidden: informative intent left undeclared"),
    "R5": ("role_token_not_registered", "error",
           'no role token is a non-abstract registered ARIA role '
           '(role="image"/"graphics"/"svg"): the token is ignored and the '
           "implicit graphics-document applies instead"),
    "R6": ("dangling_use_reference", "error",
           "<use href=\"#id\"> points at an id that exists nowhere on the "
           "page: nothing renders and no shadow name can resolve"),
    "A1": ("shadow_title_with_own_name", "advisory",
           "shadow title present although the svg has its own name"),
    "A2": ("focusable_true_on_informative", "advisory",
           'focusable="true" on an informative svg: legacy IE exposure'),
    "A3": ("role_not_canonically_written", "advisory",
           "valid role token spelled with odd case/padding: UAs match, "
           "literal CSS selectors and downstream greps do not"),
}

_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_SCRIPT_RE = re.compile(r"<(script|style)\b.*?</\1\s*>", re.S | re.I)
_SVG_TAG_RE = re.compile(r"<svg\b[^>]*>", re.I)
_CLOSE_SVG_RE = re.compile(r"</svg\s*>", re.I)
_OPEN_SVG_RE = re.compile(r"<svg\b", re.I)
_TITLE_RE = re.compile(r"<title\b[^>]*>(.*?)</title\s*>", re.I | re.S)
_USE_RE = re.compile(r"<use\b[^>]*>", re.I)
_HREF_RE = re.compile(r'\b(?:xlink:href|href)\s*=\s*["\']#([^"\']+)["\']', re.I)
_SYM_RE = re.compile(r"<(symbol|g)\b([^>]*)>", re.I)
_ATTR_RE = re.compile(r'([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*"([^"]*)"|'
                      r"([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*'([^']*)'")
_ENTITIES = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"',
             "&#39;": "'", "&nbsp;": " "}
_SYMBOL_BLOCK_RE = re.compile(r"<symbol\b.*?</symbol\s*>", re.S | re.I)
_ID_RE = re.compile(r'\bid\s*=\s*["\']([^"\']+)["\']', re.I)
# Registered non-abstract roles usable on <svg> (WAI-ARIA 1.2 + Graphics
# ARIA 1.0; 'image'/'graphics'/'svg' are deliberately absent — not roles).
SVG_ROLES = frozenset({
    "img", "presentation", "none", "graphics-document", "graphics-symbol",
    "graphics-object", "document", "application", "figure", "group", "button",
    "link", "heading", "region", "dialog", "checkbox", "radiobutton",
    "textbox", "tab", "menubar", "menu", "menuitem", "toolbar", "status",
    "alert", "progressbar", "slider", "switch",
})


def _hidden_flag(val: Optional[str]) -> Optional[str]:
    """aria-hidden is an enumerated attribute: true/false/default, matched
    ASCII case-insensitively with leading/trailing whitespace stripped."""
    if val is None:
        return None
    v = val.strip().lower()
    return v if v in ("true", "false", "default") else "default"


class InputLawError(Exception):
    """rc=2: the CLI refuses to guess about a malformed corpus."""


def _attrs(tag: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in _ATTR_RE.finditer(tag):
        key = (m.group(1) or m.group(3)).lower()
        out[key] = m.group(2) if m.group(2) is not None else m.group(4)
    return out


def _norm_name(text: str) -> str:
    t = text.strip()
    for k, v in _ENTITIES.items():
        t = t.replace(k, v)
    t = re.sub(r"<[^>]+>", "", t)
    return re.sub(r"\s+", " ", t).strip()


def _blank_page(html: str) -> str:
    """Comments, script and style bodies out so tags inside them never count."""
    html = _COMMENT_RE.sub(lambda m: " " * len(m.group(0)), html)
    html = _SCRIPT_RE.sub(lambda m: " " * len(m.group(0)), html)
    return html


def _svg_slices(html: str) -> List[Tuple[int, int, str, str]]:
    """(tag_start, slice_end, tag_text, inner_html) per top-level <svg>."""
    out: List[Tuple[int, int, str, str]] = []
    pos = 0
    while True:
        m = _SVG_TAG_RE.search(html, pos)
        if not m:
            return out
        depth = 1
        cur = m.end()
        while depth:
            nxt_open = _OPEN_SVG_RE.search(html, cur)
            nxt_close = _CLOSE_SVG_RE.search(html, cur)
            if not nxt_close:
                cur = len(html)
                break
            if nxt_open and nxt_open.start() < nxt_close.start():
                depth += 1
                cur = nxt_open.end()
            else:
                depth -= 1
                cur = nxt_close.end()
        out.append((m.start(), cur, m.group(0), html[m.end():cur]))
        pos = cur


def _symbol_index(html: str) -> Dict[str, List[str]]:
    """id -> list of <title> texts inside <symbol id=…>/<g id=…> defs."""
    idx: Dict[str, List[str]] = {}
    for m in _SYM_RE.finditer(html):
        attrs = _attrs(m.group(2))
        sid = attrs.get("id")
        if not sid:
            continue
        # bound to the closest following close of the same tag
        closer = re.compile(r"</%s\s*>" % m.group(1), re.I).search(html, m.end())
        end = closer.start() if closer else len(html)
        titles = [t for t in
                  (_norm_name(t) for t in _TITLE_RE.findall(html[m.end():end]))
                  if t]
        idx[sid] = titles
    return idx


@dataclass
class Finding:
    file: str
    line: int
    code: str
    law: str
    detail: str


@dataclass
class PageRec:
    file: str
    svgs: int = 0
    other: int = 0
    named: int = 0
    decorative: int = 0
    undeclared: int = 0
    findings: List[Finding] = field(default_factory=list)



def audit_page(path: Path, text: str) -> PageRec:
    rec = PageRec(file=str(path))
    blanked = _blank_page(text)
    symbols = _symbol_index(blanked)
    page_ids = set(_ID_RE.findall(blanked))
    lines_offsets = [0]
    for ln in text.splitlines(True):
        lines_offsets.append(lines_offsets[-1] + len(ln))

    def line_of(off: int) -> int:
        lo, hi = 0, len(lines_offsets) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if lines_offsets[mid] <= off:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1

    for start, _end, tag, inner in _svg_slices(blanked):
        rec.svgs += 1
        attrs = _attrs(tag)
        role_raw = attrs.get("role")
        hidden = _hidden_flag(attrs.get("aria-hidden"))
        label_raw = attrs.get("aria-label")
        labelledby_raw = attrs.get("aria-labelledby")
        focus_raw = attrs.get("focusable")
        line = line_of(start)

        hidden_norm = hidden == "true"
        # role is a space-separated fallback list matched ASCII
        # case-insensitively (WAI-ARIA 1.2, ACT 674b10): first registered
        # token wins; unknown tokens are ignored and the implicit role applies.
        raw_tokens = role_raw.split() if role_raw else []
        canon = [t for t in (x.lower() for x in raw_tokens) if t in SVG_ROLES]
        first = canon[0] if canon else None
        informative_role = first == "img" or (first or "").startswith(
            "graphics-")
        decorative_role = first in ("presentation", "none")

        # a <title> inside <symbol> belongs to the shadow template, not to
        # this element's own accessible name (SVG 2 use-element shadow tree)
        own_inner = _SYMBOL_BLOCK_RE.sub(" ", inner)
        title_m = _TITLE_RE.search(own_inner)
        title_text = _norm_name(title_m.group(1)) if title_m else None
        has_own_name = bool((label_raw or "").strip() or (title_text or ""))
        has_labelledby = bool((labelledby_raw or "").strip())
        shadow_ids = [m.group(1) for m in
                      (_HREF_RE.search(u) for u in _USE_RE.findall(inner)) if m]
        shadow_name = any(symbols.get(sid) for sid in shadow_ids)

        if hidden_norm or decorative_role:
            rec.decorative += 1
            if informative_role:
                rec.findings.append(Finding(
                    rec.file, line, "R2", LAWS["R2"][0],
                    f'role="{role_raw}" with aria-hidden="true" at line '
                    f"{line}: contradictory contracts — aria-hidden wins, "
                    "so the image role and any name are dead weight"))
            if has_own_name or has_labelledby:
                srcs = [s for s, on in (("<title>", bool(title_text)),
                        ("aria-label", bool((label_raw or "").strip())),
                        ("aria-labelledby", has_labelledby)) if on]
                rec.findings.append(Finding(
                    rec.file, line, "R1", LAWS["R1"][0],
                    f'decorative <svg> ({"aria-hidden" if hidden_norm else "role=" + str(first)}) '
                    f"at line {line} also carries {', '.join(srcs)}: the "
                    "name is unreachable — delete one of the two contracts"))
        elif informative_role:
            rec.named += 1
            if not has_own_name and not has_labelledby:
                if shadow_name:
                    rec.findings.append(Finding(
                        rec.file, line, "R3", LAWS["R3"][0],
                        f'role="{role_raw}" <svg> at line {line} names itself '
                        "only through <use href> into a symbol/g carrying the "
                        "sole <title>: shadow-tree names are announced "
                        "inconsistently — add aria-label to the <svg>"))
                # fully-unnamed role=img is W175-S2's law, not re-owned here
            elif shadow_name:
                rec.findings.append(Finding(
                    rec.file, line, "A1", LAWS["A1"][0],
                    f"<svg> at line {line} has its own name and a shadow "
                    "title via <use>: the shadow title is never announced"))
        elif first is None:
            rec.undeclared += 1
            if title_text or has_labelledby:
                rec.findings.append(Finding(
                    rec.file, line, "R4", LAWS["R4"][0],
                    f"<svg> at line {line} has "
                    + ("a <title>" if title_text else "an aria-labelledby")
                    + " but declares no role and is not aria-hidden: "
                    "informative intent left undeclared (add role="
                    '"img" or aria-hidden="true")'))
        else:
            rec.other += 1
        if raw_tokens and not canon:
            rec.findings.append(Finding(
                rec.file, line, "R5", LAWS["R5"][0],
                f'role="{role_raw}" at line {line}: no token is a registered '
                "ARIA role — browsers ignore the attribute and the <svg> "
                "keeps its implicit graphics-document role; the author most "
                'likely meant role="img"'))
        elif raw_tokens and role_raw != " ".join(x.lower() for x in raw_tokens):
            rec.findings.append(Finding(
                rec.file, line, "A3", LAWS["A3"][0],
                f'role="{role_raw}" at line {line}: valid, but not written '
                "in canonical lowercase — literal [role=\"img\"] selectors, "
                "validator greps and downstream fleet CLIs will miss it"))
        for sid in dict.fromkeys(shadow_ids):
            if sid not in page_ids:
                rec.findings.append(Finding(
                    rec.file, line, "R6", LAWS["R6"][0],
                    f'<use href="#{sid}"> at line {line}: no element on the '
                    "page carries that id — the sprite renders nothing and "
                    "no shadow name can resolve"))
        if focus_raw is not None and focus_raw.strip().lower() == "true" and (
                informative_role or title_text):
            rec.findings.append(Finding(
                rec.file, line, "A2", LAWS["A2"][0],
                f'focusable="true" on the informative <svg> at line {line}: '
                "legacy IE keyboard exposure; prefer tabindex=-1"))
    return rec


def collect(root: Path, glob: str) -> List[Path]:
    if not root.exists():
        raise InputLawError(f"root does not exist: {root}")
    if not root.is_dir():
        raise InputLawError(f"root is not a directory: {root}")
    if not glob or glob.startswith("/"):
        raise InputLawError(f"malformed --glob: {glob!r}")
    try:
        files = sorted({p for p in root.glob(glob) if p.is_file()
                        and p.suffix.lower() in (".html", ".htm")})
    except (re.error, ValueError) as exc:
        raise InputLawError(f"glob failed: {exc}")
    if not files:
        raise InputLawError(f"glob matched no html files under {root}")
    return files


def run(root: Path, glob: str, strict: bool) -> Tuple[dict, List[Finding]]:
    pages: List[PageRec] = []
    all_findings: List[Finding] = []
    for path in collect(root, glob):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLawError(f"unreadable file {path}: {exc}")
        rec = audit_page(path, text)
        pages.append(rec)
        all_findings.extend(rec.findings)
    errors = [f for f in all_findings if LAWS[f.code][1] == "error"]
    advisories = [f for f in all_findings if LAWS[f.code][1] == "advisory"]
    failing = errors + (advisories if strict else [])
    counts: Dict[str, int] = {c: 0 for c in LAWS}
    for f in failing if strict else all_findings:
        counts[f.code] += 1
    report = {
        "schema": SCHEMA,
        "root": str(root),
        "glob": glob,
        "strict": strict,
        "totals": {
            "pages": len(pages),
            "svgs": sum(p.svgs for p in pages),
            "named": sum(p.named for p in pages),
            "decorative": sum(p.decorative for p in pages),
            "undeclared": sum(p.undeclared for p in pages),
            "other": sum(p.other for p in pages),
            "errors": len(errors),
            "advisories": len(advisories),
            "failing": len(failing),
        },
        "law_counts": counts,
        "pages": [{"file": p.file, "svgs": p.svgs, "named": p.named,
                   "decorative": p.decorative, "undeclared": p.undeclared,
                   "other": p.other,
                   "findings": len(p.findings)} for p in pages if p.svgs],
        "findings": [{"file": f.file, "line": f.line, "code": f.code,
                      "law": f.law, "severity": LAWS[f.code][1],
                      "detail": f.detail}
                     for f in sorted(all_findings,
                                     key=lambda x: (x.file, x.line, x.code))],
    }
    return report, failing


def check_sfw_gate(report: dict) -> None:
    blob = json.dumps(report).lower()
    for tok in BANNED_SFW_TOKENS:
        if tok in blob:
            raise SystemExit(f"FAIL-CLOSED: banned token {tok!r} in report")


def render_md(report: dict) -> str:
    t = report["totals"]
    out = ["# W195 SVG role/title conformance matrix", "",
           f"- corpus: `{report['root']}` / `{report['glob']}`",
           f"- svgs: **{t['svgs']}** — named {t['named']}, decorative "
           f"{t['decorative']}, undeclared {t['undeclared']}",
           f"- findings: **{t['errors']} error**, {t['advisories']} advisory "
           f"({'strict' if report['strict'] else 'default'} mode, "
           f"{t['failing']} failing){'' if t['svgs'] else ' — corpus empty of svg, vacuous pass'}",
           ""]
    if report["findings"]:
        out += ["|file|line|code|law|detail|", "|---|---|---|---|---|"]
        out += [f"|{f['file']}|{f['line']}|{f['code']}|{f['law']}|"
                f"{f['detail']}|" for f in report["findings"]]
    else:
        out.append("No conformance-matrix findings: every decorative svg is "
                   "clean, every informative svg names itself in the DOM.")
    out += ["", "## Law census", ""]
    out += [f"- **{code}** `{law[0]}` ({law[1]}): {report['law_counts'][code]}"
            f" — {law[2]}" for code, law in sorted(LAWS.items())]
    out.append("")
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="site", type=Path)
    ap.add_argument("--glob", default="**/*.html")
    ap.add_argument("--strict", action="store_true",
                    help="advisories fail the run too")
    ap.add_argument("--json", dest="json_path", type=Path)
    ap.add_argument("--md", dest="md_path", type=Path)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    try:
        report, failing = run(args.root, args.glob, args.strict)
    except InputLawError as exc:
        print(f"INPUT LAW: {exc}", file=sys.stderr)
        return 2
    try:
        check_sfw_gate(report)
    except SystemExit as exc:
        print(str(exc), file=sys.stderr)
        return 3
    if args.json_path:
        args.json_path.parent.mkdir(parents=True, exist_ok=True)
        args.json_path.write_text(json.dumps(report, indent=2, sort_keys=True)
                                  + "\n", encoding="utf-8")
    if args.md_path:
        args.md_path.parent.mkdir(parents=True, exist_ok=True)
        args.md_path.write_text(render_md(report), encoding="utf-8")
    if not args.quiet:
        t = report["totals"]
        print(f"svg_role_title_conformance: {t['svgs']} svgs on "
              f"{t['pages']} pages -> {t['errors']} error, "
              f"{t['advisories']} advisory "
              f"({t['failing']} failing{', strict' if args.strict else ''})")
    return 1 if failing else 0


if __name__ == "__main__":
    raise SystemExit(main())
