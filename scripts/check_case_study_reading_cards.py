#!/usr/bin/env python3
"""check_case_study_reading_cards.py — W336 reading-card auditor.

Pure-stdlib CLI (no third-party imports, offline, deterministic).
Scans site/case-studies/*.html and emits ONE reading card per page
(HTML -> MD): body word count, reading time at the 200-260 wpm adult
reading band convention (230 wpm used;
https://charactercounter.com/reading-time-calculator), section spine
counts (h1/h2/h3/<section>), words-per-h2 density, executive-summary
presence, and a heuristic Flesch-Kincaid grade level
(0.39*(words/sentence) + 11.8*(syllables/word) - 15.59, vowel-group
syllable heuristic, clamped at 0 —
https://github.com/words/flesch-kincaid).

Laws (findings; exit 0 clean / 2 with findings):
  R1 page_without_headings   — no <h1 and no <h2: card has no spine.
  R2 body_words_zero         — tag/script/style-stripped body has 0 words.
  R3 section_density_thin    — h2 >= 1 and words-per-h2 outside [100, 1500].
  R4 exec_summary_missing    — no executive-summary marker on the page.

Claim contract: executive-summary marker = /exec(utive)?[- ]?summary/i
anywhere in the page source (text, heading, or data attribute).

Schema: l3-portfolio/case-study-reading-cards/v1
CLI:    --root DIR (default: repo root of this file's parents[1])
        --md PATH    write the MD card report
        --json PATH  write the JSON audit
        --quiet      suppress stdout summary
"""
from __future__ import annotations

import argparse
import html
import json
import math
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/case-study-reading-cards/v1"
WPM = 230
DENSITY_LO = 100
DENSITY_HI = 1500
EXEC_RE = re.compile(r"exec(?:utive)?[- ]?summary", re.I)
H1_RE = re.compile(r"<h1[\s>]", re.I)
H2_RE = re.compile(r"<h2[\s>]", re.I)
H3_RE = re.compile(r"<h3[\s>]", re.I)
SECTION_RE = re.compile(r"<section[\s>]", re.I)
SCRIPT_STYLE_RE = re.compile(r"<(script|style)\b.*?</\1>", re.I | re.S)
TAG_RE = re.compile(r"<[^>]+>")
SENT_RE = re.compile(r"[.!?]+(?:\s|$)")
VOWEL_RUN_RE = re.compile(r"[aeiouy]+", re.I)


def strip_body(src: str) -> str:
    """script/style blocks out, tags out, entities resolved, whitespace folded."""
    src = SCRIPT_STYLE_RE.sub(" ", src)
    src = TAG_RE.sub(" ", src)
    src = html.unescape(src)
    return re.sub(r"\s+", " ", src).strip()


def word_count(body: str) -> int:
    return len(body.split()) if body else 0


def sentence_count(body: str) -> int:
    if not body:
        return 0
    return sum(1 for s in SENT_RE.split(body) if s.strip())


def syllable_count(word: str) -> int:
    runs = VOWEL_RUN_RE.findall(word.lower())
    return max(1, len(runs))


def fk_grade_level(body: str) -> float:
    words = word_count(body)
    sentences = sentence_count(body)
    if words == 0 or sentences == 0:
        return 0.0
    syl = sum(syllable_count(w) for w in body.split())
    grade = 0.39 * (words / sentences) + 11.8 * (syl / words) - 15.59
    return round(max(0.0, grade), 1)


def reading_minutes(words: int) -> int:
    return math.ceil(words / WPM) if words else 0


def audit_page(path: Path) -> dict:
    src = path.read_text(encoding="utf-8")
    body = strip_body(src)
    words = word_count(body)
    h2 = len(H2_RE.findall(src))
    h3 = len(H3_RE.findall(src))
    sections = len(SECTION_RE.findall(src))
    has_h1 = bool(H1_RE.search(src))
    exec_summary = bool(EXEC_RE.search(src))
    density = round(words / h2, 1) if h2 else None
    findings = []
    if not has_h1 and h2 == 0:
        findings.append("R1 page_without_headings")
    if words == 0:
        findings.append("R2 body_words_zero")
    if h2 >= 1 and density is not None and not (DENSITY_LO <= density <= DENSITY_HI):
        findings.append("R3 section_density_thin")
    if not exec_summary:
        findings.append("R4 exec_summary_missing")
    return {
        "page": path.name,
        "body_words": words,
        "reading_minutes": reading_minutes(words),
        "h1": has_h1,
        "h2": h2,
        "h3": h3,
        "section": sections,
        "words_per_h2": density,
        "exec_summary": exec_summary,
        "fk_grade_level": fk_grade_level(body),
        "findings": findings,
    }


def audit(root: Path) -> dict:
    pages_dir = root / "site" / "case-studies"
    cards = [audit_page(p) for p in sorted(pages_dir.glob("*.html"))]
    law_counts: dict[str, int] = {}
    for c in cards:
        for f in c["findings"]:
            law_counts[f] = law_counts.get(f, 0) + 1
    return {
        "schema": SCHEMA,
        "wpm": WPM,
        "density_band": [DENSITY_LO, DENSITY_HI],
        "pages": len(cards),
        "cards": cards,
        "law_counts": law_counts,
        "findings_total": sum(law_counts.values()),
    }


def render_md(audit_dict: dict) -> str:
    lines = [
        "# Case-study reading cards",
        "",
        "- schema: %s" % audit_dict["schema"],
        "- wpm convention: %d" % audit_dict["wpm"],
        "- density band: [%d, %d] words per h2" % tuple(audit_dict["density_band"]),
        "- pages: %d" % audit_dict["pages"],
        "- findings: %d %s" % (
            audit_dict["findings_total"],
            "CLEAN" if audit_dict["findings_total"] == 0 else "NOT-CLEAN",
        ),
        "",
    ]
    for law, n in sorted(audit_dict["law_counts"].items()):
        lines.append("- %s: %d" % (law, n))
    if not audit_dict["law_counts"]:
        lines.append("- (no findings)")
    lines.append("")
    for c in audit_dict["cards"]:
        lines.append("## %s" % c["page"])
        lines.append("")
        lines.append("- body_words: %d" % c["body_words"])
        lines.append("- reading_minutes: %d" % c["reading_minutes"])
        lines.append("- spine: h1=%s h2=%d h3=%d section=%d"
                     % (c["h1"], c["h2"], c["h3"], c["section"]))
        lines.append("- words_per_h2: %s" % c["words_per_h2"])
        lines.append("- exec_summary: %s" % c["exec_summary"])
        lines.append("- fk_grade_level: %s" % c["fk_grade_level"])
        lines.append("- findings: %s" % (", ".join(c["findings"]) or "(none)"))
        lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=None)
    ap.add_argument("--md", default=None)
    ap.add_argument("--json", dest="json_path", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root) if args.root else Path(__file__).resolve().parents[1]
    a = audit(root)
    if args.json_path:
        Path(args.json_path).write_text(
            json.dumps(a, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    if args.md:
        Path(args.md).write_text(render_md(a), encoding="utf-8")
    if not args.quiet:
        print("pages=%d findings=%d laws=%s rc=%d" % (
            a["pages"], a["findings_total"],
            json.dumps(a["law_counts"], sort_keys=True),
            2 if a["findings_total"] else 0))
    return 2 if a["findings_total"] else 0


if __name__ == "__main__":
    sys.exit(main())