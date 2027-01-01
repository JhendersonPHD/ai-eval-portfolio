#!/usr/bin/env python3
"""Project reading-time estimator: Markdown prose minutes, code excluded.

Pure Python, stdlib only. Unlike scripts/calc_reading_times.py (which
also prices code blocks at a technical rate), this estimator counts
prose only: fenced code blocks (``` and ~~~, unclosed fence runs to
EOF), inline code spans, YAML frontmatter, HTML comments, images and
link targets are dropped; link text is kept. Words are whitespace
tokens containing at least one alphanumeric character. Minutes are
rounded half-up at --wpm (default 238, the house rate: Brysbaert &
Duñabeitia 2019 meta-analysis, 190 studies / 18,573 participants,
238 wpm adult silent non-fiction; https://oadoi.org/10.31234/osf.io/xynwg).
Empty prose -> 0 minutes. Accepts one .md file or a directory of
*.md (non-recursive, sorted). --json emits schema
l3-portfolio/reading-time-estimator/v1; --fail-over N exits 1 when any
file exceeds N minutes. Exit 0 ok, 1 over threshold, 2 bad input.
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/reading-time-estimator/v1"
DEFAULT_WPM = 238.0
_FENCE = re.compile(r"^\s*(```+|~~~+)")
_FRONTMATTER = re.compile(r"\A---\r?\n.*?\r?\n---\r?\n", re.S)
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_IMG = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_INLINE_CODE = re.compile(r"`[^`]*`")
_TAG = re.compile(r"<[^>]+>")
_MARKUP = re.compile(r"[*_~#>|]+")


def strip_code_blocks(text):
    """Drop fenced code blocks; an unclosed fence runs to EOF."""
    kept, in_fence = [], False
    for line in text.splitlines():
        if _FENCE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            kept.append(line)
    return "\n".join(kept)


def prose_text(text):
    """Markdown -> prose only: no frontmatter, fences, inline code, images."""
    text = _FRONTMATTER.sub("", text, count=1)
    text = strip_code_blocks(text)
    text = _COMMENT.sub("", text)
    text = _IMG.sub("", text)
    text = _LINK.sub(r"\1", text)
    text = _INLINE_CODE.sub("", text)
    text = _TAG.sub("", text)
    return text


def count_words(text):
    return sum(1 for tok in text.split() if any(c.isalnum() for c in tok))


def minutes_for(words, wpm):
    if words <= 0:
        return 0
    return max(1, math.floor(words / wpm + 0.5))


def estimate_text(text, wpm=DEFAULT_WPM):
    words = count_words(prose_text(text))
    return {"words": words, "wpm": wpm, "minutes": minutes_for(words, wpm)}


def estimate_file(path, wpm=DEFAULT_WPM):
    result = estimate_text(Path(path).read_text(encoding="utf-8"), wpm)
    return {"path": str(path), **result}


def collect_targets(path):
    """Return (sorted .md paths, error)."""
    p = Path(path)
    if not p.exists():
        return None, f"no such file or directory: {path}"
    if p.is_file():
        if p.suffix.lower() != ".md":
            return None, f"not a Markdown file: {path}"
        return [p], None
    files = sorted(p.glob("*.md"))
    if not files:
        return None, f"no .md files in {path}"
    return files, None


def build_report(targets, wpm=DEFAULT_WPM):
    entries = [estimate_file(p, wpm) for p in targets]
    return {
        "schema": SCHEMA,
        "wpm": wpm,
        "files": entries,
        "total_words": sum(e["words"] for e in entries),
        "total_minutes": sum(e["minutes"] for e in entries),
        "file_count": len(entries),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("path", help="Markdown file or directory of *.md files")
    ap.add_argument("--wpm", type=float, default=DEFAULT_WPM,
                    help="reading rate in words/minute (default: 238)")
    ap.add_argument("--json", action="store_true", help="emit the JSON report")
    ap.add_argument("--out", help="write the JSON report here (implies --json)")
    ap.add_argument("--fail-over", type=float, default=None, metavar="MINUTES",
                    help="exit 1 if any file exceeds this many minutes")
    args = ap.parse_args(argv)
    if args.wpm <= 0:
        print("error: --wpm must be > 0", file=sys.stderr)
        return 2
    targets, error = collect_targets(args.path)
    if error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    report = build_report(targets, args.wpm)
    if args.json or args.out:
        payload = json.dumps(report, indent=2) + "\n"
        if args.out:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(payload, encoding="utf-8")
        else:
            sys.stdout.write(payload)
    else:
        for entry in report["files"]:
            print(f"{entry['path']}: {entry['words']} words, "
                  f"{entry['minutes']} min at {entry['wpm']:g} wpm")
        print(f"total: {report['total_words']} words, "
              f"{report['total_minutes']} min across {report['file_count']} file(s)")
    if args.fail_over is not None and any(e["minutes"] > args.fail_over for e in report["files"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
