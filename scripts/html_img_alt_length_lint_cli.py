#!/usr/bin/env python3
"""html_img_alt_length_lint_cli.py — ALT LENGTH / redundancy lint over the
THREE alt-bearing elements (W348). Read-only, stdlib-only, offline.

WHY THIS EXISTS AND WHY IT IS NOT A FOURTH ``<img>`` alt linter. Four alt
tools ship in this repo; their union covers the naive per-``<img>`` reading,
and this CLI deliberately does NOT re-own those axes:

  * ``scripts/check_alt_text_quality.py`` (Q1-Q7, W-series) owns per-page alt
    CONTENT on ``<img>``: missing/prefix-redundant/filename/duplicate-within-
    ONE-page, with fixed bounds 15/125 chars.
  * ``scripts/check_alt_coverage.py`` owns the strict coverage floor
    (no decorative allowance, width/height required).
  * ``scripts/check_accessibility_labels.py`` (W326) owns alt PRESENCE.
  * ``scripts/portfolio_img_alt_quality_cli.py`` (W129) owns alt IN CONTEXT
    (link names, aria-label conflicts, figcaption restatement).

The gaps measured in scripts/ before writing (grep ``area`` /
``input.*type=.image`` across every alt tool: zero hits; grep cross-page alt
duplicate: none — Q6 is per-page only; speech-duration axis: none):

  G1 ELEMENT SCOPE. WHATWG gives ``alt`` to exactly three HTML elements —
  ``img``, ``area`` and ``input[type=image]``
  (https://html.spec.whatwg.org/multipage/embedded-content.html#alt
  , https://html.spec.whatwg.org/multipage/image-maps.html#the-area-element,
  https://html.spec.whatwg.org/multipage/input.html#image-button-state-(type=image)).
  Every existing linter in this repo walks ``<img>`` ONLY, so an image-map
  hotspot or an image submit button with NO alt — a hard WCAG 1.1.1 failure —
  is invisible to CI. L1 here covers all three elements.
  G2 THE LENGTH DISTRIBUTION, not one fixed ceiling. Practitioner ceilings
  disagree: Siteimprove 100 chars, OSU 125-150, CSS-Tricks 150
  (https://css-tricks.com/just-how-long-should-alt-text-be/), Queen's
  "aim under 250; beyond that belongs in a long description"
  (https://www.queensu.ca/digital-engagement/best-practices/image-alt-text-and-captions).
  So this CLI ships a soft ceiling (default 150, advisory) AND a hard ceiling
  (default 250, error = "move it to figcaption/longdesc") plus a band census,
  instead of silently picking one author's number.
  G3 SPEECH TIME. Screen readers READ alt, so the useful unit is seconds of
  speech. Typical adult speech rate is 140-180 wpm and experienced SR users
  run far faster (https://pmc.ncbi.nlm.nih.gov/articles/PMC10360968/
  , https://neurrone.com/posts/software-development-at-800-wpm/); the census
  reports estimated seconds at ``--speech-wpm`` (default 180) so "240 chars"
  becomes "~24 s of speech at normal rate".
  G4 REDUNDANCY ANYWHERE, not prefix-only. Q4 fires on "image of" at the
  START; a role word buried mid-string ("scatter plot showing an image of
  the pipeline") is equally redundant and passes there. Word-boundary
  matching; ``photometry``/``iconography`` never fire.
  G5 CROSS-PAGE DUPLICATE. Q6 catches the same alt twice on ONE page.
  A template copy-paste that reuses one alt sentence across FIVE case-study
  pages is a different defect (the description can only be true of one
  image) and is unowned. L5 groups by normalized alt across pages.

Decorative law: ``alt=""`` is the WHATWG-sanctioned decorative marker
(check_alt_text_quality treats it legal, check_alt_coverage fails it on
purpose). This CLI counts it in the census and stays neutral —
``--strict-empty`` promotes empty alt to L1 for SFW-floor parity with the
coverage tool. That is the only deliberate duplication of an existing law.

Exit codes follow the family: 0 no error-severity finding, 1 error findings
(or advisory-only with ``--strict-advisories``), 2 InputLaw (bad root,
soft/hard ceiling nonsense, empty selection).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/html-img-alt-length/v1"

DEFAULT_SOFT_CHARS = 150
DEFAULT_HARD_CHARS = 250
DEFAULT_SPEECH_WPM = 180

# Elements whose alt attribute is defined by the HTML spec.
ALT_ELEMENTS = ("img", "area", "input")

# Role words that restate what the element already announces. Matched on
# word boundaries only, so photometry / graphicscard / logo-esque stay clean.
ROLE_WORDS = (
    "image", "images", "picture", "pictures", "photo", "photos",
    "graphic", "graphics", "icon", "icons", "pic", "pics",
)
_ROLE_RE = re.compile(r"\b(" + "|".join(ROLE_WORDS) + r")\b", re.IGNORECASE)

WS_RE = re.compile(r"\s+")

LAWS: Dict[str, str] = {
    "L1": "alt_missing — an <img>, <area> or <input type=\"image\"> carries no "
          "alt attribute at all (the three spec-defined alt elements).",
    "L2": "alt_over_soft — normalized alt longer than --soft-chars; practitioner "
          "ceilings cluster at 100-150 chars.",
    "L3": "alt_over_hard — normalized alt longer than --hard-chars; beyond this "
          "it belongs in a figcaption/long description, not an alt.",
    "L4": "alt_redundant_role_word — a role word (image/picture/photo/graphic/"
          "icon/pic) appears anywhere in the alt; the screen reader already "
          "announces the role.",
    "L5": "alt_duplicate_cross_page — the SAME normalized non-empty alt is used "
          "on two or more distinct pages; one description cannot fit two images.",
}

SEVERITY: Dict[str, str] = {"L1": "error", "L2": "advisory", "L3": "error",
                            "L4": "advisory", "L5": "advisory"}

BANDS = ((0, 100, "1-100"), (101, 150, "101-150"), (151, 250, "151-250"),
         (251, 400, "251-400"), (401, 10**9, ">400"))


def _norm(text: str) -> str:
    return WS_RE.sub(" ", text).strip()


class _AltTag:
    __slots__ = ("tag", "line", "has_alt", "alt", "n_dup_alt")

    def __init__(self, tag: str, line: int, has_alt: bool, alt: str,
                 n_dup_alt: int) -> None:
        self.tag = tag
        self.line = line
        self.has_alt = has_alt
        self.alt = alt
        self.n_dup_alt = n_dup_alt


class _Scanner(HTMLParser):
    """Collects every spec alt-bearing element; input only when type=image."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: List[_AltTag] = []

    def handle_starttag(self, tag: str,
                        attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag not in ALT_ELEMENTS:
            return
        if tag == "input":
            typ = next((v for k, v in attrs if k == "type"), None)
            if not typ or typ.strip().lower() != "image":
                return
        line = self.getpos()[0]
        alt_vals = [v for k, v in attrs if k == "alt"]
        if not alt_vals:
            self.tags.append(_AltTag(tag, line, False, "", 0))
            return
        # HTML keeps the FIRST duplicate attribute; mirror that.
        self.tags.append(_AltTag(tag, line, True, alt_vals[0] or "",
                                 len(alt_vals)))

    # XHTML-style self-closing tags (<img ... />) route to handle_startendtag,
    # which by default does NOT reach handle_starttag in HTMLParser.
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def _scan_page(page: Path, rel: str) -> Dict[str, Any]:
    try:
        text = page.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:  # unreadable file must not kill the sweep
        return {"page": rel, "error": str(exc), "tags": []}
    sc = _Scanner()
    try:
        sc.feed(text)
        sc.close()
    except Exception:  # noqa: BLE001 — malformed HTML still yields partial tags
        pass
    recs = []
    for t in sc.tags:
        alt = t.alt
        nalt = _norm(alt)
        words = len(nalt.split()) if nalt else 0
        recs.append({"tag": t.tag, "line": t.line, "has_alt": t.has_alt,
                     "n_dup_alt": t.n_dup_alt, "alt": alt, "norm": nalt,
                     "chars": len(nalt), "words": words})
    return {"page": rel, "error": None, "tags": recs}


def audit_page(rec: Dict[str, Any], soft: int, hard: int, wpm: int,
               strict_empty: bool) -> List[Dict[str, str]]:
    """Per-page laws L1-L4; L5 is corpus-level and added by summarize()."""
    out: List[Dict[str, str]] = []
    for r in rec["tags"]:
        if not r["has_alt"]:
            out.append(_finding(rec["page"], "L1",
                                f"<{r['tag']}> at line {r['line']} has no alt "
                                "attribute"))
            continue
        n = r["chars"]
        if n == 0:
            if strict_empty:
                out.append(_finding(rec["page"], "L1",
                                    f"<{r['tag']}> at line {r['line']} has an "
                                    "empty alt (decorative marker; "
                                    "--strict-empty)"))
            continue
        if n > hard:
            out.append(_finding(rec["page"], "L3",
                                f"alt is {n} chars (> {hard}); move the detail "
                                "to a figcaption/long description"))
        elif n > soft:
            out.append(_finding(rec["page"], "L2",
                                f"alt is {n} chars (> {soft}, ~{r['words']} "
                                "words)"))
        m = _ROLE_RE.search(r["norm"])
        if m:
            out.append(_finding(rec["page"], "L4",
                                f"role word \"{m.group(1).lower()}\" inside the "
                                "alt — the screen reader announces the role"))
    return out


def _finding(page: str, code: str, detail: str) -> Dict[str, str]:
    return {"page": page, "code": code, "severity": SEVERITY[code],
            "law": LAWS[code].split(" — ")[0], "detail": detail}


def summarize(roots: Sequence[Path], exclude: Sequence[str],
              soft: int, hard: int, wpm: int, strict_empty: bool) -> Dict[str, Any]:
    records: List[Dict[str, Any]] = []
    seen: set = set()
    for root in roots:
        for page in sorted(root.rglob("*.html")):
            if not page.is_file():
                continue
            rel = str(page.relative_to(root))
            if any(x in rel for x in exclude):
                continue
            if rel in seen:
                continue
            seen.add(rel)
            records.append(_scan_page(page, rel))

    findings: List[Dict[str, str]] = []
    by_tag = {"img": 0, "area": 0, "input": 0}
    band_counts = {"missing": 0, "empty_decorative": 0}
    for lo, hi, label in BANDS:
        band_counts[label] = 0
    longest: List[Tuple[int, str, int]] = []
    total_words = 0
    dup_attr = 0
    for rec in records:
        findings.extend(audit_page(rec, soft, hard, wpm, strict_empty))
        for r in rec["tags"]:
            by_tag[r["tag"]] += 1
            if r["n_dup_alt"] > 1:  # HTML keeps first; count the surplus tags
                dup_attr += 1
            if not r["has_alt"]:
                band_counts["missing"] += 1
                continue
            if r["chars"] == 0:
                band_counts["empty_decorative"] += 1
                continue
            for lo, hi, label in BANDS:
                if lo <= r["chars"] <= hi:
                    band_counts[label] += 1
                    break
            longest.append((r["chars"], rec["page"], r["line"]))
            total_words += r["words"]

    # L5: cross-page duplicate, one finding at the first page of each group.
    groups: Dict[str, List[Tuple[str, int]]] = {}
    for rec in records:
        for r in rec["tags"]:
            key = r["norm"].casefold()
            if r["has_alt"] and key:
                groups.setdefault(key, []).append((rec["page"], r["line"]))
    for key, hits in sorted(groups.items()):
        pages = sorted({p for p, _ in hits})
        if len(pages) < 2:
            continue
        first_page, first_line = min(hits, key=lambda h: (h[0], h[1]))
        others = ", ".join(p for p in pages if p != first_page)
        findings.append(_finding(
            first_page, "L5",
            f"alt \"{key[:48]}{'…' if len(key) > 48 else ''}\" at line "
            f"{first_line} also appears on: {others}"))

    findings.sort(key=lambda f: (f["page"], f["code"], f["detail"]))

    n_alt = sum(1 for rec in records for r in rec["tags"]
                if r["has_alt"] and r["chars"] > 0)
    total_chars = sum(r["chars"] for rec in records for r in rec["tags"])
    longest.sort(reverse=True)
    errors = [f for f in findings if f["severity"] == "error"]
    advisories = [f for f in findings if f["severity"] == "advisory"]
    by_code: Dict[str, int] = {}
    for f in findings:
        by_code[f["code"]] = by_code.get(f["code"], 0) + 1
    return {
        "schema": SCHEMA,
        "roots": [str(r) for r in roots],
        "config": {"soft_chars": soft, "hard_chars": hard, "speech_wpm": wpm,
                   "strict_empty": strict_empty},
        "summary": {
            "pages": len(records),
            "alt_elements": sum(by_tag.values()),
            "by_tag": by_tag,
            "with_alt": sum(1 for rec in records for r in rec["tags"]
                            if r["has_alt"]),
            "empty_decorative": band_counts["empty_decorative"],
            "duplicate_alt_attribute": dup_attr,
            "band_census": band_counts,
            "mean_chars": round(total_chars / n_alt, 1) if n_alt else 0.0,
            "total_speech_seconds": round(total_words / wpm * 60, 1)
                                    if wpm else 0.0,
            "longest": [{"page": p, "line": ln, "chars": c}
                        for c, p, ln in longest[:5]],
            "findings": len(findings),
            "errors": len(errors),
            "advisories": len(advisories),
            "by_code": by_code,
            "clean": not errors,
        },
        "findings": findings,
    }


def render_md(payload: Dict[str, Any]) -> str:
    s = payload["summary"]
    c = payload["config"]
    lines = ["# HTML img-alt LENGTH lint (W348)", "",
             f"- schema: `{payload['schema']}`",
             f"- roots: {', '.join('`%s`' % r for r in payload['roots'])}",
             f"- ceilings: soft {c['soft_chars']} chars / hard "
             f"{c['hard_chars']} chars; speech at {c['speech_wpm']} wpm"
             f"{' ; strict-empty ON' if c['strict_empty'] else ''}",
             "- guidance basis (live-cited 2026-12-26): 100-150 char "
             "practitioner ceilings (Siteimprove, OSU, CSS-Tricks), 250 char "
             "long-description hand-off (Queen's); 140-180 wpm typical "
             "speech (Brysbaert 2023, PMC10360968). No spec-mandated "
             "character limit exists — every bound here is policy, not law.",
             "", "## Census", ""]
    lines.append(f"- pages scanned: {s['pages']}")
    lines.append(f"- alt elements: {s['alt_elements']} "
                 f"(img {s['by_tag']['img']}, area {s['by_tag']['area']}, "
                 f"input[image] {s['by_tag']['input']})")
    lines.append(f"- elements with alt attribute: {s['with_alt']}; empty "
                 f"decorative: {s['empty_decorative']}; duplicate alt "
                 f"attribute: {s['duplicate_alt_attribute']}")
    lines.append(f"- mean non-empty alt: {s['mean_chars']} chars; total "
                 f"speech of all alts: {s['total_speech_seconds']} s")
    lines.append("")
    lines.append("|band|count|")
    lines.append("|---|---|")
    for k, v in s["band_census"].items():
        lines.append(f"|{k}|{v}|")
    if s["longest"]:
        lines += ["", "## Longest alts", ""]
        for e in s["longest"]:
            lines.append(f"- `{e['page']}:{e['line']}` — {e['chars']} chars")
    lines += ["", f"## Findings — {s['findings']} "
            f"({s['errors']} error, {s['advisories']} advisory)", ""]
    if not s["findings"]:
        lines.append("None.")
    else:
        for f in payload["findings"]:
            lines.append(f"- **{f['code']}** ({f['severity']}) "
                         f"`{f['page']}` — {f['detail']}")
    return "\n".join(lines) + "\n"


def _inputlaw(msg: str) -> int:
    print(f"alt-length-lint InputLaw: {msg}", file=sys.stderr)
    return 2


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="html_img_alt_length_lint_cli")
    ap.add_argument("--root", action="append", default=[],
                    help="directory to sweep for *.html (repeatable)")
    ap.add_argument("--exclude", action="append", default=[],
                    help="substring exclusion on the page rel-path")
    ap.add_argument("--soft-chars", type=int, default=DEFAULT_SOFT_CHARS)
    ap.add_argument("--hard-chars", type=int, default=DEFAULT_HARD_CHARS)
    ap.add_argument("--speech-wpm", type=int, default=DEFAULT_SPEECH_WPM)
    ap.add_argument("--strict-empty", action="store_true",
                    help="treat alt=\"\" as an L1 finding")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisory-only findings still exit 1")
    ap.add_argument("--json-out", help="write the payload JSON here")
    ap.add_argument("--md-out", help="write the Markdown report here")
    args = ap.parse_args(argv)

    if not args.root:
        return _inputlaw("no --root given")
    roots: List[Path] = []
    for r in args.root:
        p = Path(r)
        if not p.is_dir():
            return _inputlaw(f"--root not a directory: {r}")
        roots.append(p)
    if args.soft_chars < 0 or args.hard_chars <= 0:
        return _inputlaw("ceilings must be non-negative / positive")
    if args.hard_chars <= args.soft_chars:
        return _inputlaw("--hard-chars must exceed --soft-chars")
    if args.speech_wpm <= 0:
        return _inputlaw("--speech-wpm must be positive")

    payload = summarize(roots, args.exclude, args.soft_chars, args.hard_chars,
                        args.speech_wpm, args.strict_empty)
    md = render_md(payload)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(payload, indent=1,
                                                  sort_keys=True) + "\n",
                                       encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    else:
        print(md, end="")
    s = payload["summary"]
    if s["errors"]:
        return 1
    if s["advisories"] and args.strict_advisories:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
