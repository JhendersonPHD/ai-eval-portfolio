#!/usr/bin/env python3
"""page_meta_desc_len_cli.py — meta-description LENGTH audit (HTML -> Markdown).

Wave 263 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md: the
Deep Dive pages and case-study explainers are being re-authored page by page;
their ``<meta name="description">`` is the one SERP sentence the site controls,
and the live site carries 79/85 descriptions past the 160-char guidance band —
a re-authoring pass needs the per-page length table, not just a finding list).

SCOPE / DIVERGENCE from scripts/check_meta_description_bounds.py (W253-era;
overlap is real and partial, stated so the two never double-own a law):
  * that tool sweeps ``site/`` ONLY and is findings+duplicate-content+og-parity
    oriented (T1-T4 title, D1-D4 description bounds, X1-X4 cross-page dupes,
    G1/G2 og parity). It never audits the 224 non-site HTML files (runs/,
    tools/, ops/, projects/, fixtures/) and emits no length distribution.
  * THIS tool owns: (a) ANY roots (--root repeatable, --page explicit),
    (b) the length-BAND CENSUS + per-page table ranked longest-first,
    (c) three laws it does not have — L4 front-load truncation at the
    mobile-safe boundary, L5 duplicate ``<meta name="description">`` TAGS in
    one page (it compares content ACROSS pages, not tag multiplicity), and
    the band classification itself. It applies NO title/og/duplicate-content
    analysis. Length counting uses the same normalisation (entity-decode ->
    whitespace-collapse -> strip) and counts CHARACTERS (code points), not
    bytes.

GUIDANCE (cited, not invented): Google Search Central states there is NO
limit on meta description length and that snippets are "truncated in Google
Search results as needed, typically to fit the device width"
(https://developers.google.com/search/docs/appearance/snippet) — truncation is
PIXEL-based, so every character bound here is ADVISORY guidance, not a rule.
Band used: --min-chars 50 (a stub wastes the SERP sentence), --max-chars 160
(desktop snippet ~920px ~ 155-160 chars), --mobile-chars 120 (mobile ~680px;
core message belongs in the first 110-120 chars) — consistent with
check_meta_description_bounds.py defaults and the 2026 practitioner consensus
(okara.ai/blog/meta-description-length: "no limit… pixel width"; first 120
chars must survive truncation on any screen).

LAWS (pinned by tests/test_wave263_page_meta_desc_len_cli.py):
  L1 desc_missing              no ``<meta name="description">`` tag at all.
  L2 desc_under_min            normalised length < --min-chars.
  L3 desc_over_max             normalised length > --max-chars.
  L4 front_load_truncated      description longer than --mobile-chars AND the
      cut at that boundary falls INSIDE a word (the mobile snippet ends
      mid-word). Advisory.
  L5 duplicate_meta_desc       >=2 description tags in one page (crawlers pick
      unpredictably). Advisory.
  Findings are ADVISORY severity throughout (guidance, not a spec).
Exit: 0 clean · 1 findings · 2 InputLaw (root not a dir, explicit --page
missing, zero pages selected, --min-chars > --max-chars).
Comments are stripped before tag matching; ``og:description`` (property=) is
never matched. No network, no browser, no third-party parser; read-only except
--md-out/--json-out. Zero clock, sorted output -> byte-identical re-runs.

Usage::

    python3 scripts/page_meta_desc_len_cli.py
    python3 scripts/page_meta_desc_len_cli.py --root site --root runs --root tools
    python3 scripts/page_meta_desc_len_cli.py --page site/index.html --page site/about.html
    python3 scripts/page_meta_desc_len_cli.py --min-chars 70 --max-chars 155 --mobile-chars 110
    python3 scripts/page_meta_desc_len_cli.py --json-out r.json --md-out r.md
"""
from __future__ import annotations

import argparse
import html as html_mod
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent

OUT_SCHEMA = "l3-portfolio/page-meta-desc-len/v1"
DEFAULT_ROOT = "site"

_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_META_RE = re.compile(r"<meta\b[^>]*>", re.I)
_ATTR_RE = re.compile(
    r"""([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""")
_WS_RE = re.compile(r"\s+")

BANDS = ("missing", "<50", "50-120", "121-160", "161-300", ">300")


def _rel(p: Path, base: Path) -> str:
    try:
        return p.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def normalise(raw: Optional[str]) -> str:
    """entity-decode -> collapse whitespace -> strip (bounds-tool law)."""
    if raw is None:
        return ""
    return _WS_RE.sub(" ", html_mod.unescape(raw)).strip()


def extract_descriptions(text: str) -> List[Optional[str]]:
    """content= of every ``<meta name="description">`` (comments stripped).

    ``None`` = tag present without a content attribute. ``og:description``
    (property=) never matches; ``name`` matching is case-insensitive."""
    out: List[Optional[str]] = []
    for tag in _META_RE.findall(_COMMENT_RE.sub("", text)):
        attrs: Dict[str, str] = {}
        for m in _ATTR_RE.finditer(tag):
            key = m.group(1).lower()
            val = m.group(2) if m.group(2) is not None else (
                m.group(3) if m.group(3) is not None else (m.group(4) or ""))
            attrs.setdefault(key, val)
        if attrs.get("name", "").lower() == "description":
            out.append(attrs.get("content"))
    return out


def band_of(chars: int) -> str:
    if chars < 50:
        return "<50"
    if chars <= 120:
        return "50-120"
    if chars <= 160:
        return "121-160"
    if chars <= 300:
        return "161-300"
    return ">300"


def cuts_mid_word(text: str, mobile: int) -> bool:
    """True when the cut at ``mobile`` chars lands inside a word."""
    if len(text) <= mobile:
        return False
    before = text[mobile - 1]
    after = text[mobile] if mobile < len(text) else " "
    return not before.isspace() and not after.isspace()


def audit_page(path: Path, base: Path, min_chars: int, max_chars: int,
               mobile: int) -> Dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    tags = extract_descriptions(text)
    rel = _rel(path, base)
    findings: List[Dict[str, str]] = []
    if not tags:
        findings.append({"rule": "L1", "kind": "desc_missing", "page": rel,
                         "detail": "no <meta name=\"description\"> tag"})
        return {"page": rel, "chars": None, "band": "missing", "tags": 0,
                "findings": findings}
    desc = normalise(tags[0])
    chars = len(desc)
    if chars < min_chars:
        findings.append({"rule": "L2", "kind": "desc_under_min", "page": rel,
                         "detail": "%d chars < --min-chars %d" % (chars, min_chars)})
    if chars > max_chars:
        findings.append({"rule": "L3", "kind": "desc_over_max", "page": rel,
                         "detail": "%d chars > --max-chars %d" % (chars, max_chars)})
    if cuts_mid_word(desc, mobile):
        findings.append({"rule": "L4", "kind": "front_load_truncated",
                         "page": rel,
                         "detail": "cut at %d chars falls mid-word" % mobile})
    if len(tags) > 1:
        findings.append({"rule": "L5", "kind": "duplicate_meta_desc",
                         "page": rel,
                         "detail": "%d description tags in one page" % len(tags)})
    return {"page": rel, "chars": chars, "band": band_of(chars),
            "tags": len(tags), "findings": findings}


def select_pages(roots: List[str], pages: List[str], repo: Path
                 ) -> Tuple[List[Path], List[str]]:
    """(sorted page paths, root labels). Raises ValueError on InputLaw."""
    picked: List[Path] = []
    seen: set = set()
    labels: List[str] = []
    for s in pages:
        p = Path(s)
        p = p if p.is_absolute() else (repo / p)
        if not p.is_file():
            raise ValueError("explicit --page is not a file: %s" % _rel(p, repo))
        key = p.resolve().as_posix()
        if key not in seen:
            seen.add(key)
            picked.append(p)
    for s in roots:
        root = Path(s)
        root = root if root.is_absolute() else (repo / root)
        if not root.is_dir():
            raise ValueError("--root is not a directory: %s" % _rel(root, repo))
        labels.append(_rel(root, repo))
        for f in sorted(root.rglob("*.html")):
            if not f.is_file():
                continue
            key = f.resolve().as_posix()
            if key not in seen:
                seen.add(key)
                picked.append(f)
    picked.sort(key=lambda p: _rel(p, repo))
    return picked, labels


def render_md(payload: Dict[str, Any]) -> str:
    g = payload["guidance"]
    c = payload["census"]
    out = ["# Meta description length audit", ""]
    out.append("- roots: %s | pages: %d | findings: %d"
               % (", ".join(payload["roots"]) or "(explicit pages)",
                  c["pages"], c["findings"]))
    out.append("- guidance: %d-%d chars (mobile-safe %d) — advisory; Google "
               "truncates by pixel width, not characters"
               % (g["min_chars"], g["max_chars"], g["mobile_chars"]))
    out.append("")
    out.append("## Band census")
    out.append("")
    out.append("| band | pages |")
    out.append("| --- | ---: |")
    for band in BANDS:
        out.append("| %s | %d |" % (band, c["bands"].get(band, 0)))
    out.append("")
    out.append("## Pages (longest first)")
    out.append("")
    out.append("| page | chars | band | tags | findings |")
    out.append("| --- | ---: | --- | ---: | --- |")
    for p in payload["pages"]:
        out.append("| %s | %s | %s | %d | %s |" % (
            p["page"].replace("|", "\\|"),
            "—" if p["chars"] is None else str(p["chars"]),
            p["band"], p["tags"],
            ", ".join(sorted({f["kind"] for f in p["findings"]})) or "—"))
    out.append("")
    if payload["findings"]:
        out.append("## Findings")
        out.append("")
        for f in payload["findings"]:
            out.append("- `%s` [%s] %s — %s"
                       % (f["rule"], f["kind"], f["page"], f["detail"]))
        out.append("")
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--root", action="append", dest="roots", default=[],
                    help="directory to sweep for *.html (repeatable; "
                         "default: site)")
    ap.add_argument("--page", action="append", dest="pages", default=[],
                    help="explicit HTML file (repeatable)")
    ap.add_argument("--min-chars", type=int, default=50)
    ap.add_argument("--max-chars", type=int, default=160)
    ap.add_argument("--mobile-chars", type=int, default=120)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)
    repo = Path(args.repo)
    if not repo.is_dir():
        print("INPUT-LAW: repo root is not a directory: %s" % repo,
              file=sys.stderr)
        return 2
    if args.min_chars > args.max_chars:
        print("INPUT-LAW: --min-chars %d > --max-chars %d"
              % (args.min_chars, args.max_chars), file=sys.stderr)
        return 2
    roots = args.roots or ([] if args.pages else [DEFAULT_ROOT])
    try:
        files, labels = select_pages(roots, args.pages, repo)
    except ValueError as exc:
        print("INPUT-LAW: %s" % exc, file=sys.stderr)
        return 2
    if not files:
        print("INPUT-LAW: zero HTML pages selected (roots=%s pages=%s)"
              % (roots, args.pages), file=sys.stderr)
        return 2
    pages = [audit_page(p, repo, args.min_chars, args.max_chars,
                        args.mobile_chars) for p in files]
    pages.sort(key=lambda p: (-(p["chars"] if p["chars"] is not None else -1),
                              p["page"]))
    findings: List[Dict[str, str]] = []
    for p in pages:
        findings.extend(p["findings"])
    findings.sort(key=lambda f: (f["rule"], f["page"], f["detail"]))
    bands: Dict[str, int] = {b: 0 for b in BANDS}
    for p in pages:
        bands[p["band"]] = bands.get(p["band"], 0) + 1
    payload = {
        "schema": OUT_SCHEMA,
        "roots": labels,
        "guidance": {"min_chars": args.min_chars, "max_chars": args.max_chars,
                     "mobile_chars": args.mobile_chars},
        "census": {"pages": len(pages), "findings": len(findings),
                   "bands": bands,
                   "with_description": sum(1 for p in pages
                                           if p["chars"] is not None)},
        "pages": pages,
        "findings": findings,
    }
    md = render_md(payload)
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=True))
    else:
        sys.stdout.write(md)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
