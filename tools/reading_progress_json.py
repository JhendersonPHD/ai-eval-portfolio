#!/usr/bin/env python3
"""Case-study reading-progress JSON (stdlib only).

Extracts heading-level reading-time checkpoints from Markdown case
studies: every H1/H2/H3 heading (outside fenced code blocks) becomes a
checkpoint with its GitHub-style anchor, the words in its section, and
cumulative words/minutes from the document start at 238 wpm (the
house rate: Brysbaert & Duñabeitia 2019, used by
docs/READING-TIMES.md). Words are attributed to the most recent
heading; preamble words before the first heading count toward the
total but belong to no checkpoint. Markdown syntax (links, images,
HTML tags, code fences) is stripped before counting. Deterministic:
no timestamps.

Usage:
    python3 tools/reading_progress_json.py FILE.md [...] | DIR
        [--wpm 238] [--out progress.json]
Exit 0 ok, 2 bad input. JSON goes to --out or stdout.
"""
import argparse
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

SCHEMA = "l3-portfolio/reading-progress/v1"
_HEADING = re.compile(r"^(#{1,3})\s+(.+?)\s*#*\s*$")
_FENCE = re.compile(r"^(```+|~~~+)")
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_HTML_TAG = re.compile(r"<[^>]+>")


def slugify(text):
    """GitHub-style heading anchor slug."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^\w\s-]", "", text.lower()).strip()
    return re.sub(r"\s", "-", text)


def _plain_text(line):
    """Strip markdown/HTML syntax, leaving countable prose."""
    line = _IMAGE.sub("", line)
    line = _LINK.sub(r"\1", line)
    line = _HTML_TAG.sub("", line)
    return re.sub(r"[*_`~#]", "", line)


def extract_checkpoints(text, wpm=238):
    """Return (checkpoints, total_words, preamble_words) for one document."""
    checkpoints = []
    current = None
    total_words = 0
    preamble_words = 0
    fence = None
    for lineno, line in enumerate(text.splitlines(), start=1):
        m = _FENCE.match(line.strip())
        if m:
            fence = None if fence and m.group(1)[0] == fence[0] else m.group(1)
            continue
        if fence is not None:
            continue
        heading = _HEADING.match(line)
        if heading:
            current = {"line": lineno, "level": len(heading.group(1)),
                       "heading": heading.group(2), "anchor": slugify(heading.group(2)),
                       "section_words": 0}
            checkpoints.append(current)
            continue
        words = len(_plain_text(line).split())
        if words:
            total_words += words
            if current is None:
                preamble_words += words
            else:
                current["section_words"] += words
    running = 0
    for checkpoint in checkpoints:
        running += checkpoint["section_words"]
        checkpoint["cumulative_words"] = running
        checkpoint["cumulative_minutes"] = math.ceil(running / wpm) if running else 0
        checkpoint["section_minutes"] = math.ceil(checkpoint["section_words"] / wpm) if checkpoint["section_words"] else 0
        checkpoint["progress_pct"] = round(100 * running / total_words, 2) if total_words else 0.0
    return checkpoints, total_words, preamble_words


def build_report(paths, wpm=238):
    """Build the reading-progress document for the given Markdown files."""
    files = []
    for path in paths:
        try:
            text = Path(path).read_text(encoding="utf-8")
        except OSError as exc:
            raise ValueError(f"{path}: {exc}") from exc
        checkpoints, total_words, preamble_words = extract_checkpoints(text, wpm)
        files.append({"path": str(path), "total_words": total_words,
                      "total_minutes": math.ceil(total_words / wpm) if total_words else 0,
                      "preamble_words": preamble_words, "checkpoints": checkpoints})
    return {"schema": SCHEMA, "wpm": wpm, "files": files,
            "summary": {"files": len(files),
                        "total_words": sum(f["total_words"] for f in files),
                        "total_checkpoints": sum(len(f["checkpoints"]) for f in files)}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("targets", nargs="+", help="Markdown file(s) or directory (recursive *.md)")
    ap.add_argument("--wpm", type=int, default=238, help="reading rate, words per minute (default: 238)")
    ap.add_argument("--out", default=None, help="write JSON here instead of stdout")
    args = ap.parse_args(argv)
    if args.wpm <= 0:
        print("reading_progress_json: --wpm must be > 0", file=sys.stderr)
        return 2
    paths = []
    for target in args.targets:
        p = Path(target)
        if p.is_dir():
            paths.extend(sorted(p.rglob("*.md")))
        elif p.is_file():
            paths.append(p)
        else:
            print(f"reading_progress_json: no such path: {target}", file=sys.stderr)
            return 2
    if not paths:
        print("reading_progress_json: no Markdown files found", file=sys.stderr)
        return 2
    try:
        report = build_report(paths, wpm=args.wpm)
    except ValueError as exc:
        print(f"reading_progress_json: {exc}", file=sys.stderr)
        return 2
    payload = json.dumps(report, indent=2) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        sys.stdout.write(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
