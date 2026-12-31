#!/usr/bin/env python3
"""check_alt_coverage.py — STRICT SFW alt-text COVERAGE gate for portfolio HTML.

Pure stdlib (``html.parser`` + ``json`` + ``re`` + ``pathlib``), read-only,
offline: no network, no browser, no third-party parser, no image library.

Every ``<img>`` in every ``*.html`` page under the site root must carry a
NON-EMPTY DESCRIPTIVE ``alt`` plus BOTH ``width`` and ``height`` attributes.
This is the strict-coverage sibling of the existing auditors; the overlap is
real and partial, and the divergence is deliberate:

* ``scripts/check_alt_text_quality.py`` judges alt CONTENT quality (Q1-Q7)
  and treats ``alt=""`` as LEGAL decorative text. This CLI is the coverage
  floor: in this portfolio every image is a chart, screenshot or card — no
  decorative usage is sanctioned — so a bare ``alt=""`` is a finding unless
  the caller passes ``--allow-decorative`` AND the tag declares
  ``role="presentation"``/``role="none"``/``aria-hidden="true"``.
* ``scripts/check_html_media.py`` (W58) owns layout laws (responsive
  breakpoints, ratio, lazy loading). It only checks dimensions as ONE of
  eight R1 escape hatches (a CSS ``aspect-ratio`` rule rescues the tag
  there); here the attributes are required flatly — the A11y-first gate is
  about the DOM, not the computed box.

WCAG note: 1.1.1 permits empty alt for genuinely decorative images; this
gate intentionally does not, because "decorative" in an AI-eval portfolio
is almost always an un-labelled content image. Screen-reader users cannot
tell. ``--allow-decorative`` restores the WCAG allowance explicitly.

Laws
----
C1 ``alt_missing``          no ``alt`` attribute at all.
C2 ``alt_empty``            ``alt`` present but empty/whitespace-only.
C3 ``alt_not_descriptive``  alt below ``--min-alt-chars`` (default 12) or
                            below ``--min-alt-words`` (default 2), or the
                            whole alt is a placeholder token (``image``,
                            ``logo``, ``chart``, ``todo``, ``n/a``, ...).
C4 ``missing_dimensions``   ``width`` or ``height`` absent, non-numeric,
                            or <= 0.

SFW gate (fail-closed, checked BEFORE any output is written)
-----------------------------------------------------------
Every alt text and src path is word-tokenised against a banned explicit-
vocabulary list. Any hit -> rc 3, the offending page+token named on
stderr, and NO JSON/MD written anywhere. The portfolio is strictly SFW by
charter; alt text is user-visible prose and gets the same gate as prompts
got in wave 98's ``showcase_readme_table.py``.

Findings are sorted by (page, line, law, detail); the payload carries no
clock and no randomness, so two runs are byte-identical. Payload paths are
site-relative POSIX — never absolute, never the home directory.

Payload schema: l3-portfolio/alt-coverage/v1
Exit codes: 0 clean · 1 findings · 2 usage / IO error · 3 SFW law violation.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = "l3-portfolio/alt-coverage/v1"

DEFAULT_MIN_ALT_CHARS = 12
DEFAULT_MIN_ALT_WORDS = 2

PLACEHOLDER_ALTS = {
    "image", "images", "img", "photo", "photos", "picture", "pictures",
    "graphic", "graphics", "logo", "icon", "icons", "banner", "chart",
    "charts", "graph", "diagram", "placeholder", "todo", "tbd", "alt",
    "alt text", "n/a", "na", "untitled", "test", "test image", "figure",
    "decorative", "spacer", "pixel",
}

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})

_WORD_RE = re.compile(r"[a-z]+")
_INT_RE = re.compile(r"^\s*(\d+)\s*$")
DECORATIVE_ROLES = {"presentation", "none"}


def _tokens(text: str) -> List[str]:
    return _WORD_RE.findall((text or "").lower())


def sfw_scan(alt: str, src: str) -> Optional[str]:
    """Return the first banned token found in alt or src, else None."""
    for tok in _tokens(alt):
        if tok in BANNED_SFW_TOKENS:
            return tok
    for tok in _tokens(re.sub(r"[/\\._\-]+", " ", src or "")):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


class _ImgCollector(HTMLParser):
    """Collect every ``<img>`` start tag with line number and attrs."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.imgs: List[Dict[str, Optional[str]]] = []

    def handle_starttag(self, tag: str, attrs: List) -> None:
        if tag != "img":
            return
        merged: Dict[str, Optional[str]] = {}
        for name, value in attrs:
            if name not in merged:
                merged[name] = value
        merged["_line"] = str(self.getpos()[0])
        self.imgs.append(merged)

    handle_startendtag = handle_starttag


def _is_positive_int(value: Optional[str]) -> bool:
    m = _INT_RE.match(value or "")
    return bool(m) and int(m.group(1)) > 0


def _is_decorative(img: Dict[str, Optional[str]]) -> bool:
    role = (img.get("role") or "").strip().lower()
    aria = (img.get("aria-hidden") or "").strip().lower()
    return role in DECORATIVE_ROLES or aria == "true"


def judge_img(img: Dict[str, Optional[str]], *, allow_decorative: bool,
              min_alt_chars: int, min_alt_words: int) -> List[str]:
    """Return the law codes violated by one collected <img> (possibly [])."""
    codes: List[str] = []
    alt_attr = img.get("alt")
    alt = (alt_attr or "").strip()
    decorative_exempt = allow_decorative and alt == "" and _is_decorative(img)
    if alt_attr is None:
        codes.append("alt_missing")
    elif alt == "":
        if not decorative_exempt:
            codes.append("alt_empty")
    else:
        words = _tokens(alt)
        if len(alt) < min_alt_chars or len(words) < min_alt_words \
                or alt.lower() in PLACEHOLDER_ALTS:
            codes.append("alt_not_descriptive")
    if not (_is_positive_int(img.get("width"))
            and _is_positive_int(img.get("height"))):
        codes.append("missing_dimensions")
    return codes


def audit_page(rel: str, html_text: str, *, allow_decorative: bool,
               min_alt_chars: int, min_alt_words: int
               ) -> List[Dict[str, Any]]:
    parser = _ImgCollector()
    parser.feed(html_text)
    parser.close()
    findings: List[Dict[str, Any]] = []
    law_names = {
        "alt_missing": "C1 alt_missing",
        "alt_empty": "C2 alt_empty",
        "alt_not_descriptive": "C3 alt_not_descriptive",
        "missing_dimensions": "C4 missing_dimensions",
    }
    for img in parser.imgs:
        line = int(img.pop("_line", "0") or 0)
        src = img.get("src") or img.get("data-src") or "(no src)"
        for code in judge_img(dict(img, _line=str(line)),
                              allow_decorative=allow_decorative,
                              min_alt_chars=min_alt_chars,
                              min_alt_words=min_alt_words):
            findings.append({
                "page": rel,
                "line": line,
                "law": law_names[code],
                "detail": f"src={src}",
            })
    return findings


def audit_site(site: Path, *, pages: Optional[List[Path]] = None,
               allow_decorative: bool = False,
               min_alt_chars: int = DEFAULT_MIN_ALT_CHARS,
               min_alt_words: int = DEFAULT_MIN_ALT_WORDS
               ) -> Dict[str, Any]:
    """Scan pages; raise SfwViolation before producing any payload text."""
    if pages is None:
        pages = sorted(site.rglob("*.html"))
    findings: List[Dict[str, Any]] = []
    img_count = 0
    for page in pages:
        rel = page.relative_to(site).as_posix()
        text = page.read_text(encoding="utf-8", errors="replace")
        parser = _ImgCollector()
        parser.feed(text)
        parser.close()
        img_count += len(parser.imgs)
        for img in parser.imgs:
            hit = sfw_scan(img.get("alt") or "", img.get("src") or "")
            if hit:
                raise SfwViolation(f"{rel}: banned token {hit!r}")
        findings.extend(audit_page(
            rel, text,
            allow_decorative=allow_decorative,
            min_alt_chars=min_alt_chars, min_alt_words=min_alt_words))
    findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["detail"]))
    by_law = Counter(f["law"] for f in findings)
    return {
        "schema": SCHEMA,
        "pages": len(pages),
        "imgs": img_count,
        "allow_decorative": allow_decorative,
        "min_alt_chars": min_alt_chars,
        "min_alt_words": min_alt_words,
        "summary": {"findings": len(findings),
                    "by_law": dict(sorted(by_law.items()))},
        "findings": findings,
        "clean": not findings,
    }


class SfwViolation(RuntimeError):
    """Banned explicit vocabulary found; the report is NOT written."""


def render_md(payload: Dict[str, Any]) -> str:
    lines = [
        "# Portfolio alt-text coverage audit (mm2 W99)",
        "",
        f"Schema: `{payload['schema']}` · pages {payload['pages']} · "
        f"<img> tags {payload['imgs']} · findings "
        f"{payload['summary']['findings']}",
        "",
        f"Decorative exemption: "
        f"{'ON (alt=\"\" legal with role/aria-hidden)' if payload['allow_decorative'] else 'OFF (every <img> needs descriptive alt)'}"
        f" · min alt {payload['min_alt_chars']} chars / "
        f"{payload['min_alt_words']} words",
        "",
        "| page | line | law | detail |",
        "|---|---|---|---|",
    ]
    for f in payload["findings"]:
        lines.append(f"| `{f['page']}` | {f['line']} | {f['law']} "
                     f"| {f['detail']} |")
    if not payload["findings"]:
        lines.append("| — | — | clean | every <img> carries descriptive "
                     "alt + width + height |")
    by_law = payload["summary"]["by_law"]
    lines += ["", "## Counts by law", ""]
    if by_law:
        lines += [f"- `{law}`: {n}" for law, n in by_law.items()]
    else:
        lines.append("- none")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="strict SFW alt-text coverage + width/height gate for "
                    "portfolio HTML (JSON + MD)")
    ap.add_argument("--site", default=None,
                    help="site dir to sweep (default: <repo>/site)")
    ap.add_argument("--page", default=None,
                    help="audit ONE page (relative to --site) instead of a sweep")
    ap.add_argument("--allow-decorative", action="store_true",
                    help='let alt="" stand when the tag declares '
                         'role="presentation"/"none" or aria-hidden="true"')
    ap.add_argument("--min-alt-chars", type=int,
                    default=DEFAULT_MIN_ALT_CHARS)
    ap.add_argument("--min-alt-words", type=int,
                    default=DEFAULT_MIN_ALT_WORDS)
    ap.add_argument("--json", action="store_true", help="JSON payload on stdout")
    ap.add_argument("--md-out", default=None, help="write the Markdown report here")
    ap.add_argument("--json-out", default=None, help="write the JSON payload here")
    args = ap.parse_args(argv)

    repo = Path(__file__).resolve().parent.parent
    site = Path(args.site) if args.site else repo / "site"
    try:
        if not site.is_dir():
            raise OSError(f"site dir not found: {site}")
        pages = None
        if args.page:
            target = site / args.page
            if not target.is_file():
                raise OSError(f"page not found: {target}")
            pages = [target]
        try:
            payload = audit_site(
                site, pages=pages,
                allow_decorative=args.allow_decorative,
                min_alt_chars=args.min_alt_chars,
                min_alt_words=args.min_alt_words)
        except SfwViolation as exc:
            print(f"check_alt_coverage: SFW LAW VIOLATION — report NOT "
                  f"written: {exc}", file=sys.stderr)
            return 3
    except OSError as exc:
        print(f"IO error: {exc}", file=sys.stderr)
        return 2
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")
    print(json.dumps(payload, indent=1) if args.json else render_md(payload))
    return 0 if payload["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
