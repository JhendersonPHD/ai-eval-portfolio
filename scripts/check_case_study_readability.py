#!/usr/bin/env python3
"""W177 — case-study word-count & readability card CLI.

For every page under --root/--glob (default site/case-studies/*.html):
collects VISIBLE text (head/script/style/noscript/template/svg/title
skipped; nav/footer text counts), counts words and sentences, tallies
h1/h2/h3 sections, computes reading time, and flags long sentences.

Sentence split: `[.!?]+` followed by whitespace and an uppercase letter,
digit, opening quote/bracket, or end-of-text. So decimals ("6.5s"),
abbreviations ("e.g. x") and "vLLM-style" tokens do NOT split; "…recovery.
The next" does. Quirk pinned, documented, not hidden.

Laws — findings (rc=2):
  R1 long_sentence_flag — a sentence longer than --long-sentence-words
     (default 40) words; reported with word count + 60-char preview.
  C1 case_study_under_200_words — fewer than 200 visible words: a
     skeleton page, not a case study.
  E1 exec_summary_grade_over_ceiling — an `exec-summary` block (the W544
     plain-language 15-second contract, section class="exec-summary"
     aria-label="Executive summary in plain language") whose Flesch-Kincaid
     grade exceeds --exec-grade (default 9.0 = the WCAG 2.2 SC 3.1.5
     lower-secondary floor, https://www.w3.org/WAI/WCAG22/Understanding/
     reading-level.html). Grade comes from scripts/check_readability.py —
     the SAME scorer test_wave544 pins, so CLI and test can never drift.
     Absent block = no law (landing pages legitimately have none).
  E2 exec_evidence_no_number — an exec-summary Evidence paragraph with
     no digit: evidence without a measured value is an assertion.

Advisory (rc-independent):
  A1 reading_time_over_cap — reading time above --cap-min (default 15
     minutes at --wpm 200 words/min): a candidate for the 30s explainer
     / deep-dive split, not a defect.

Per-page card: word_count, sentence_count, avg_sentence_words,
longest_sentence_words + preview, h1/h2/h3 + section_total,
reading_time_min (ceil(words / wpm)).

Exit codes: 0 clean / 2 findings / 1 bad --root.
Schema: l3-portfolio/case-study-readability/v1
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/case-study-readability/v1"
SKIP_TAGS = {"head", "script", "style", "noscript", "template", "svg", "title"}
SENT_SPLIT_RE = re.compile(r"[.!?]+(?=\s+[A-Z0-9\"'(]|\s*$)")
# W416 fix: this demanded aria-label="Executive summary in plain language",
# a form ZERO pages on site use — all 44 exec blocks are
# `<section class="exec-summary" aria-labelledby="exec">` (name comes from the
# <h2 id="exec">), so exec_block_grade returned None for every real page and
# the E1 law could never fire outside a fixture. Now: any exec-summary section
# that declares an accessible name via aria-label OR aria-labelledby.
EXEC_RE = re.compile(
    r'<section\b[^>]*\bclass="[^"]*\bexec-summary\b[^"]*"'
    r'[^>]*\baria-(?:label|labelledby)="[^"]+"'
    r'[^>]*>(.*?)</section>', re.S)

_SCORER: object | None = None


def scorer():
    """Lazy importlib load of the sibling readability scorer (the exact
    module test_wave544 grades with; no stdout, stdlib-only)."""
    global _SCORER
    if _SCORER is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "check_readability_for_case_studies",
            Path(__file__).resolve().parent / "check_readability.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        _SCORER = mod
    return _SCORER


def exec_block_grade(html_text: str) -> float | None:
    """FK grade of the exec-summary block's visible text, None if absent."""
    m = EXEC_RE.search(html_text)
    if not m:
        return None
    s = scorer()
    text = s.clean_text(m.group(1))  # type: ignore[attr-defined]
    words = s.tokenize_words(text)  # type: ignore[attr-defined]
    sentences = s.split_sentences(text) or [text]
    if not words:
        return None
    syl = sum(s.count_syllables(w) for w in words)  # type: ignore[attr-defined]
    return round(s.flesch_kincaid_grade(  # type: ignore[attr-defined]
        len(words), len(sentences), syl), 2)

def exec_evidence_has_number(html_text: str) -> bool | None:
    """W917: True/False if the exec-summary Evidence paragraph carries a
    digit, None if no exec block or no Evidence paragraph. Evidence
    without a number is an assertion, not evidence."""
    m = EXEC_RE.search(html_text)
    if not m:
        return None
    ev = re.search(r"<strong>Evidence:</strong>(.*?)</p>", m.group(1), re.S)
    if not ev:
        return None
    return any(ch.isdigit() for ch in ev.group(1))


class _VisibleText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.headings: Counter = Counter()
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self._skip += 1
        elif tag in ("h1", "h2", "h3") and not self._skip:
            self.headings[tag] += 1

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def split_sentences(text: str) -> list[str]:
    """Slice at terminator matches, KEEPING the punctuation in each part."""
    out, start = [], 0
    for mm in SENT_SPLIT_RE.finditer(text):
        out.append(text[start:mm.end()])
        start = mm.end()
    out.append(text[start:])
    return [p.strip() for p in out if p.strip()]

def page_metrics(html_text: str, wpm: int, long_words: int, cap_min: int,
                 exec_grade: float = 9.0) -> dict:
    p = _VisibleText()
    p.feed(html_text)
    visible = " ".join(" ".join(p.parts).split())
    words = visible.split() if visible else []
    sentences = split_sentences(visible)
    sent_words = [len(s.split()) for s in sentences]
    longest_i = max(range(len(sent_words)), key=lambda i: sent_words[i]) if sent_words else -1
    longest = sentences[longest_i] if longest_i >= 0 else ""
    word_count = len(words)
    reading_min = math.ceil(word_count / wpm) if word_count else 0

    long_flags = [
        {
            "index": i,
            "words": n,
            "preview": s[:60] + ("…" if len(s) > 60 else ""),
        }
        for i, (s, n) in enumerate(zip(sentences, sent_words))
        if n > long_words
    ]
    h1, h2, h3 = p.headings["h1"], p.headings["h2"], p.headings["h3"]
    return {
        "word_count": word_count,
        "sentence_count": len(sentences),
        "avg_sentence_words": round(word_count / len(sentences), 1) if sentences else 0.0,
        "longest_sentence_words": sent_words[longest_i] if longest_i >= 0 else 0,
        "longest_sentence_preview": longest[:60] + ("…" if len(longest) > 60 else ""),
        "h1": h1,
        "h2": h2,
        "h3": h3,
        "section_total": h1 + h2 + h3,
        "reading_time_min": reading_min,
        "long_sentence_flags": long_flags,
        "under_200_words": word_count < 200,
        "over_cap": reading_min > cap_min,
        "exec_grade": exec_block_grade(html_text),
        "exec_grade_ceiling": exec_grade,
    }


def audit(root: Path, glob: str, wpm: int, long_words: int, cap_min: int,
          exec_grade: float = 9.0) -> dict:
    pages = sorted(root.glob(glob))
    rows, findings, advisories = [], [], []
    for f in pages:
        html_text = f.read_text(encoding="utf-8", errors="replace")
        m = page_metrics(html_text, wpm, long_words, cap_min, exec_grade)
        m["page"] = f.relative_to(root).as_posix()
        rows.append(m)
        for fl in m["long_sentence_flags"]:
            findings.append({
                "law": "R1",
                "page": m["page"],
                "sentence_index": fl["index"],
                "words": fl["words"],
                "preview": fl["preview"],
            })
        if m["under_200_words"]:
            findings.append({
                "law": "C1",
                "page": m["page"],
                "words": m["word_count"],
            })
        if m["exec_grade"] is not None and m["exec_grade"] > exec_grade:
            findings.append({
                "law": "E1",
                "page": m["page"],
                "exec_grade": m["exec_grade"],
                "grade_ceiling": exec_grade,
            })
        if exec_evidence_has_number(html_text) is False:
            findings.append({
                "law": "E2",
                "page": m["page"],
            })
        if m["over_cap"]:
            advisories.append({
                "law": "A1",
                "page": m["page"],
                "reading_time_min": m["reading_time_min"],
                "cap_min": cap_min,
            })
    return {
        "schema": SCHEMA,
        "root": str(root),
        "glob": glob,
        "wpm": wpm,
        "long_sentence_words": long_words,
        "cap_min": cap_min,
        "exec_grade_ceiling": exec_grade,
        "pages_scanned": len(rows),
        "rows": rows,
        "findings": findings,
        "advisories": advisories,
        "by_law": dict(Counter(f["law"] for f in findings)
                       + Counter(a["law"] for a in advisories)),
    }


def render_md(report: dict) -> str:
    lines = [
        "# Case-study readability cards (W177)",
        "",
        f"- root: `{report['root']}` glob `{report['glob']}` — "
        f"{report['pages_scanned']} pages",
        f"- wpm {report['wpm']}, long-sentence threshold "
        f"> {report['long_sentence_words']} words, reading cap "
        f"{report['cap_min']} min",
        f"- findings {len(report['findings'])}  advisories "
        f"{len(report['advisories'])}  by_law {report['by_law']}",
        "",
        "| page | words | read | sentences | avg w/s | longest | exec | h1/h2/h3 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in report["rows"]:
        lines.append(
            f"| `{r['page']}` | {r['word_count']} | {r['reading_time_min']}m "
            f"| {r['sentence_count']} | {r['avg_sentence_words']} "
            f"| {r['longest_sentence_words']} "
            f"| {'-' if r['exec_grade'] is None else r['exec_grade']} "
            f"| {r['h1']}/{r['h2']}/{r['h3']} |"
        )
    lines.append("")
    if report["findings"]:
        lines += ["## Findings", ""]
        for f in report["findings"]:
            if f["law"] == "R1":
                lines.append(
                    f"- R1 `{f['page']}` sentence #{f['sentence_index']} "
                    f"({f['words']} words): \"{f['preview']}\""
                )
            elif f["law"] == "E1":
                lines.append(
                    f"- E1 `{f['page']}`: exec-summary FK grade "
                    f"{f['exec_grade']} > ceiling {f['grade_ceiling']} "
                    f"(WCAG 3.1.5) — rewrite the 15-second pitch in plain "
                    f"language"
                )
            elif f["law"] == "E2":
                lines.append(
                    f"- E2 `{f['page']}`: exec-summary Evidence paragraph "
                    f"carries no number — cite a measured value"
                )
            else:
                lines.append(f"- C1 `{f['page']}`: {f['words']} words (< 200)")
        lines.append("")
    if report["advisories"]:
        lines += ["## Advisories (rc-independent)", ""]
        for a in report["advisories"]:
            lines.append(
                f"- A1 `{a['page']}`: {a['reading_time_min']}m read "
                f"> {a['cap_min']}m cap — explainer/deep-dive split candidate"
            )
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="site", type=Path)
    ap.add_argument("--glob", default="case-studies/*.html")
    ap.add_argument("--wpm", default=200, type=int)
    ap.add_argument("--long-sentence-words", default=40, type=int)
    ap.add_argument("--cap-min", default=15, type=int)
    ap.add_argument("--exec-grade", default=9.0, type=float,
                    help="FK grade ceiling for exec-summary blocks "
                         "(WCAG 2.2 SC 3.1.5 lower-secondary = 9.0)")
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--md", type=Path, default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if not args.root.is_dir():
        print(f"check_case_study_readability: bad --root {args.root}", file=sys.stderr)
        return 1
    if args.wpm <= 0 or args.long_sentence_words <= 0:
        print("check_case_study_readability: --wpm and --long-sentence-words must be > 0",
              file=sys.stderr)
        return 1
    if args.exec_grade <= 0:
        print("check_case_study_readability: --exec-grade must be > 0",
              file=sys.stderr)
        return 1

    report = audit(args.root, args.glob, args.wpm, args.long_sentence_words,
                   args.cap_min, args.exec_grade)
    md = render_md(report)
    if args.md:
        args.md.parent.mkdir(parents=True, exist_ok=True)
        args.md.write_text(md, encoding="utf-8")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n",
                             encoding="utf-8")
    if not args.quiet:
        print(md, end="" if md.endswith("\n") else "\n")
    else:
        print(
            f"case-study-readability: pages={report['pages_scanned']}"
            f" findings={len(report['findings'])}"
            f" advisories={len(report['advisories'])}"
            f" by_law={report['by_law']}"
        )
    return 2 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())