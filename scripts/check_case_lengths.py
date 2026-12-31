#!/usr/bin/env python3
"""Case-study summary length auditor (pure Python, stdlib only).

Reports, per case study, the size and scannability of its summary:
the ``## Executive Summary`` section when present, otherwise the lead
prose before the first ``##`` heading (H1 and ``**Field:**`` header
lines excluded). Word counts are whitespace tokens over the raw
markdown; sentence splitting is approximate (``.!?`` + capital/digit
start) and only used for the longest-sentence measure.

Default mode is a reporter: exit 0 always, ``--json`` for structured
output. ``--strict`` exits 1 when any file carries a flag:
``empty``, ``under_min``, ``over_max``, ``long_sentence``, ``no_digit``.

Usage: python3 scripts/check_case_lengths.py [FILE ...] [--json] [--strict]
Defaults: case-studies/*.md, min 15 / max 500 words, max sentence 50.
"""
import argparse
import json
import re
import sys
from pathlib import Path

DEFAULT_MIN_WORDS = 15
DEFAULT_MAX_WORDS = 500
DEFAULT_MAX_SENTENCE_WORDS = 50

_HEADER_FIELD = re.compile(r"^\*\*[^*]+:\*\*")
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")


def extract_summary(text):
    """Return (source, summary_text) for a case-study document."""
    m = re.search(r"^## Executive Summary\s*$", text, re.M)
    if m:
        rest = text[m.end():]
        nxt = re.search(r"^## ", rest, re.M)
        return "executive_summary", rest[:nxt.start()] if nxt else rest
    lines = text.splitlines()
    idx = next((i for i, l in enumerate(lines) if l.startswith("## ")),
               len(lines))
    lead = [l for l in lines[:idx]
            if not l.startswith("# ") and not _HEADER_FIELD.match(l)]
    return "lead", "\n".join(lead)


def _sentences(text):
    flat = re.sub(r"\s+", " ", text).strip()
    if not flat:
        return []
    return [p for p in _SENT_SPLIT.split(flat) if p.strip()]


def audit_text(text, min_words=DEFAULT_MIN_WORDS,
               max_words=DEFAULT_MAX_WORDS,
               max_sentence_words=DEFAULT_MAX_SENTENCE_WORDS):
    """Audit one document's summary; return a JSON-serialisable dict."""
    source, summary = extract_summary(text)
    words = summary.split()
    sentences = _sentences(summary)
    flags = []
    if not words:
        flags.append("empty")
    else:
        if len(words) < min_words:
            flags.append("under_min")
        if len(words) > max_words:
            flags.append("over_max")
    longest = max((len(s.split()) for s in sentences), default=0)
    if longest > max_sentence_words:
        flags.append("long_sentence")
    has_digit = bool(re.search(r"\d", summary))
    if words and not has_digit:
        flags.append("no_digit")
    return {
        "source": source,
        "word_count": len(words),
        "char_count": len(summary),
        "sentence_count": len(sentences),
        "longest_sentence_words": longest,
        "paragraph_count": len(
            [b for b in re.split(r"\n\s*\n", summary) if b.strip()]),
        "has_digit": has_digit,
        "has_link": "](" in summary,
        "flags": flags,
    }


def audit_file(path, **kwargs):
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return {"file": str(path), "source": "unreadable", "word_count": 0,
                "char_count": 0, "sentence_count": 0,
                "longest_sentence_words": 0, "paragraph_count": 0,
                "has_digit": False, "has_link": False,
                "flags": [f"unreadable: {exc}"]}
    return {"file": str(path), **audit_text(text, **kwargs)}


def build_report(records):
    return {
        "checked": len(records),
        "files": records,
        "totals": {
            "over_max": sum("over_max" in r["flags"] for r in records),
            "under_min": sum("under_min" in r["flags"] for r in records),
            "long_sentence": sum("long_sentence" in r["flags"]
                                 for r in records),
            "no_digit": sum("no_digit" in r["flags"] for r in records),
            "empty": sum("empty" in r["flags"] for r in records),
        },
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", type=Path,
                    help="case-study files (default: case-studies/*.md)")
    ap.add_argument("--min-words", type=int, default=DEFAULT_MIN_WORDS)
    ap.add_argument("--max-words", type=int, default=DEFAULT_MAX_WORDS)
    ap.add_argument("--max-sentence-words", type=int,
                    default=DEFAULT_MAX_SENTENCE_WORDS)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true",
                    help="exit 1 when any file has flags (default: report only)")
    args = ap.parse_args(argv)
    repo = Path(__file__).resolve().parents[1]
    files = args.files or sorted((repo / "case-studies").glob("*.md"))
    kwargs = dict(min_words=args.min_words, max_words=args.max_words,
                  max_sentence_words=args.max_sentence_words)
    records = [audit_file(p, **kwargs) for p in files]
    report = build_report(records)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for r in records:
            flag_txt = ",".join(r["flags"]) if r["flags"] else "ok"
            print(f"  {r['file']}: {r['word_count']} words, "
                  f"longest sentence {r['longest_sentence_words']} "
                  f"({r['source']}) [{flag_txt}]")
        print(f"checked {report['checked']} case stud(ies): "
              f"{report['totals']}")
    if args.strict and any(r["flags"] for r in records):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
