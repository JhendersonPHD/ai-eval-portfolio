#!/usr/bin/env python3
"""Markdown case-study reading-time estimator (pure Python, stdlib only).

Estimates read minutes for every ``case-studies/*.md`` and writes a
deterministic summary JSON (no timestamps). Prose = markdown with code
fences split out as code tokens, images dropped, links reduced to their
text, markup stripped. Bands mirror ``scripts/build_reading_times.py``:
avg 238 wpm (Brysbaert & Duñabeitia 2019), scan 200 wpm, technical
175 wpm over prose + half of code tokens. Minutes round half-up,
minimum 1. Strict L2/L3 air-gap: files mentioning ZWork/Probate/
GlassThorn, fleet codenames, or RFC1918 addresses are flagged.

Usage:
  python3 scripts/calc_reading_times.py [--out docs/reading-times.json]
  python3 scripts/calc_reading_times.py --check   # exit 0 if current
  python3 scripts/calc_reading_times.py --stdout  # print, write nothing
Exit 0 ok, 1 drift (--check), 2 bad input.
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path
from statistics import median

SCHEMA = "l3-portfolio/reading-times/v1"
RATES = {"scan": 200.0, "avg": 238.0, "technical": 175.0}
RATE_CITATION = ("Brysbaert & Duñabeitia 2019 meta-analysis (190 studies, "
                 "18,573 participants): 238 wpm adult silent non-fiction rate")
_AIRGAP = ("zwork", "probate", "glassthorn", "koopa", "bowser", "mario",
           "luigi", "donkeykong", "kingboo", "windtoad", "firetoad",
           "earthtoad")
_RFC1918 = re.compile(r"\b(?:192\.168|10|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b")
_IMG = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_TAG = re.compile(r"<[^>]+>")
_MARKUP = re.compile(r"[*_`#>|]+")


def _words(text):
    return [tok for tok in text.split() if any(c.isalnum() for c in tok)]


def split_prose_code(text):
    """Return (prose_text, code_text) with fenced blocks split out."""
    prose, code, in_fence = [], [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        (code if in_fence else prose).append(line)
    return "\n".join(prose), "\n".join(code)


def count_words(text):
    """(prose_words, code_words) for a markdown document."""
    prose, code = split_prose_code(text)
    prose = _IMG.sub("", prose)
    prose = _LINK.sub(r"\1", prose)
    prose = _TAG.sub("", prose)
    prose = _MARKUP.sub(" ", prose)
    return len(_words(prose)), len(_words(code))


def minutes(words, wpm):
    """Read minutes at wpm: rounded half-up, minimum 1."""
    return max(1, math.floor(words / wpm + 0.5))


def air_gap_leaks(text):
    """Sorted list of air-gap tokens found in text (lowercased)."""
    lowered = text.lower()
    found = [tok for tok in _AIRGAP if tok in lowered]
    if _RFC1918.search(text):
        found.append("rfc1918")
    return sorted(set(found))


def estimate(path):
    """Per-file reading-time estimate dict."""
    text = path.read_text(encoding="utf-8", errors="replace")
    prose_words, code_words = count_words(text)
    return {
        "path": path.name,
        "prose_words": prose_words,
        "code_words": code_words,
        "minutes_avg": minutes(prose_words, RATES["avg"]),
        "minutes_scan": minutes(prose_words, RATES["scan"]),
        "minutes_technical": minutes(prose_words + code_words / 2,
                                     RATES["technical"]),
        "air_gap_leaks": air_gap_leaks(text),
    }


def build_summary(root):
    """Deterministic summary dict for root/*.md (sorted by filename)."""
    rows = [estimate(path) for path in sorted(root.glob("*.md"))]
    minutes_avg = sorted(r["minutes_avg"] for r in rows)
    median_minutes = median(minutes_avg) if minutes_avg else 0
    return {
        "schema": SCHEMA,
        "generator": "scripts/calc_reading_times.py",
        "rates_wpm": RATES,
        "rate_citation": RATE_CITATION,
        "corpus": "case-studies/*.md",
        "file_count": len(rows),
        "total_prose_words": sum(r["prose_words"] for r in rows),
        "total_minutes_avg": sum(r["minutes_avg"] for r in rows),
        "median_minutes_avg": median_minutes,
        "max_minutes_avg": max(minutes_avg, default=0),
        "files_with_air_gap_leaks": sum(1 for r in rows if r["air_gap_leaks"]),
        "files": rows,
    }
def render(summary):
    return json.dumps(summary, indent=2, sort_keys=False) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=None,
                    help="case-studies dir (default: repo/case-studies)")
    ap.add_argument("--out", type=Path, default=None,
                    help="summary path (default: repo/docs/reading-times.json)")
    ap.add_argument("--check", action="store_true",
                    help="verify existing summary matches recomputed values")
    ap.add_argument("--stdout", action="store_true",
                    help="print summary to stdout, write nothing")
    args = ap.parse_args(argv)
    repo = Path(__file__).resolve().parents[1]
    root = (args.root or repo / "case-studies").resolve()
    if not root.is_dir():
        print(f"error: root not a directory: {root}", file=sys.stderr)
        return 2
    out = (args.out or repo / "docs" / "reading-times.json").resolve()
    summary = build_summary(root)
    if args.stdout:
        print(render(summary), end="")
        return 0
    if args.check:
        try:
            current = out.read_text(encoding="utf-8")
        except OSError:
            print(f"missing summary: {out}", file=sys.stderr)
            return 1
        if current == render(summary):
            print(f"reading-times: {summary['file_count']} files, "
                  f"{summary['total_prose_words']} prose words, up to date")
            return 0
        print(f"reading-times: drift ({summary['file_count']} files)")
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(summary), encoding="utf-8")
    print(f"wrote {out}: {summary['file_count']} files, "
          f"{summary['total_prose_words']} prose words")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
