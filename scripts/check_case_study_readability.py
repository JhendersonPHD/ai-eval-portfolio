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

def page_metrics(html_text: str, wpm: int, long_words: int, cap_min: int) -> dict:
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
    }


def audit(root: Path, glob: str, wpm: int, long_words: int, cap_min: int) -> dict:
    pages = sorted(root.glob(glob))
    rows, findings, advisories = [], [], []
    for f in pages:
        m = page_metrics(f.read_text(encoding="utf-8", errors="replace"),
                         wpm, long_words, cap_min)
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
        "| page | words | read | sentences | avg w/s | longest | h1/h2/h3 |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in report["rows"]:
        lines.append(
            f"| `{r['page']}` | {r['word_count']} | {r['reading_time_min']}m "
            f"| {r['sentence_count']} | {r['avg_sentence_words']} "
            f"| {r['longest_sentence_words']} | {r['h1']}/{r['h2']}/{r['h3']} |"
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

    report = audit(args.root, args.glob, args.wpm, args.long_sentence_words, args.cap_min)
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