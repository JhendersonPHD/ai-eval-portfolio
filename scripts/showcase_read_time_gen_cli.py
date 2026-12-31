#!/usr/bin/env python3
"""showcase_read_time_gen_cli.py — FT7 Wave 82: case-study reading-time + word-count badge generator.

Computes word count and reading time (ceil(words/--wpm), default 200 wpm,
min 1 min if words > 0) for local Markdown case studies and emits a badge:
  <!-- reading-time: N min | words: W -->
Default is dry-run: prints the badge + a JSON report to stdout. --write
inserts/replaces the badge comment after YAML frontmatter (or at file top)
and, when frontmatter exists, sets word_count / reading_time_minutes keys
in place (preserving other frontmatter lines). --check compares declared
frontmatter values (reading_time_minutes/reading_time/minutes, word_count/
words) against computed ones: rc 1 on drift, rc 0 when all agree.
Counting: frontmatter, fenced code (unless --include-code) and HTML
comments/tags excluded; link text and image alt counted; a word is a
whitespace token containing at least one alphanumeric character.
Distinct from showcase_read_time_parity_cli.py (check-only parity) and
showcase_reading_time_badge_cli.py (emission only, no frontmatter sync).
Stdlib only; rc 0 ok / 1 --check drift / 2 usage-IO. Air-gap guard.
Ref: 200 wpm adult reading-speed convention.
"""
from __future__ import annotations
import argparse, json, math, os, re, sys
from pathlib import Path

SCHEMA = "l3-portfolio/showcase-read-time-gen/v1"
BANNED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
BANNED_NEEDLES = ("/mnt/backup",)
BADGE_RE = re.compile(r"<!--\s*reading-time:.*?\|\s*words:\s*\d+\s*-->", re.I | re.S)
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
MIN_KEYS = ("reading_time_minutes", "reading_time", "minutes")
WORD_KEYS = ("word_count", "words")


class InputError(Exception):
    pass


def guard_path(path: str) -> Path:
    norm = os.path.normpath(os.path.abspath(os.path.expanduser(path)))
    if any(norm == p or norm.startswith(p + "/") for p in BANNED_PREFIXES) or any(n in norm for n in BANNED_NEEDLES):
        raise InputError(f"guarded path (L2/L3 air-gap): {path}")
    return Path(norm)


def _split_frontmatter(text: str):
    """Return (frontmatter_lines_or_None, body, fm_end_offset_lines)."""
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() in ("---", "..."):
                return lines[: i + 1], "\n".join(lines[i + 1:]), i + 1
    return None, text, 0


def _strip_for_count(body: str, *, include_code: bool) -> str:
    out, in_fence = [], None
    for line in body.splitlines():
        m = FENCE_RE.match(line)
        if m:
            ch = m.group(1)[0]
            if in_fence is None:
                in_fence = ch
            elif ch == in_fence:
                in_fence = None
            continue
        if in_fence and not include_code:
            continue
        out.append(line)
    text = "\n".join(out)
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)          # HTML comments
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)          # image alt kept
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)            # link text kept
    text = re.sub(r"<[^>]+>", " ", text)                           # HTML tags
    return text


def count_words(text: str, *, include_code: bool = False) -> int:
    _fm, body, _ = _split_frontmatter(text)
    stripped = _strip_for_count(body, include_code=include_code)
    return sum(1 for tok in stripped.split() if any(c.isalnum() for c in tok))


def reading_minutes(words: int, wpm: int) -> int:
    if words <= 0:
        return 0
    return max(1, math.ceil(words / wpm))


def _declared(fm_lines):
    """Parse simple `key: value` frontmatter lines -> {key: int|None}."""
    found = {}
    for line in fm_lines[1:-1]:
        m = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.+?)\s*$", line)
        if m and m.group(1) in MIN_KEYS + WORD_KEYS:
            try:
                found[m.group(1)] = int(m.group(2).strip().strip("\"'"))
            except ValueError:
                found[m.group(1)] = None
    return found


def _set_fm_key(fm_lines, key, value):
    for i, line in enumerate(fm_lines[1:-1], start=1):
        if re.match(rf"^{re.escape(key)}\s*:", line):
            fm_lines[i] = f"{key}: {value}"
            return
    fm_lines.insert(len(fm_lines) - 1, f"{key}: {value}")
def process(path: Path, *, wpm=200, include_code=False, write=False, check=False) -> dict:
    if wpm < 1:
        raise InputError("--wpm must be >= 1")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        raise InputError(f"{path}: {e}")
    words = count_words(text, include_code=include_code)
    minutes = reading_minutes(words, wpm)
    badge = f"<!-- reading-time: {minutes} min | words: {words} -->"
    fm_lines, _body, fm_end = _split_frontmatter(text)
    declared = _declared(fm_lines) if fm_lines else {}
    drift = []
    for k in MIN_KEYS:
        if k in declared and declared[k] != minutes:
            drift.append(f"{k}={declared[k]} != computed {minutes}")
    for k in WORD_KEYS:
        if k in declared and declared[k] != words:
            drift.append(f"{k}={declared[k]} != computed {words}")
    report = {"schema": SCHEMA, "file": str(path), "words": words,
              "reading_time_minutes": minutes, "wpm": wpm, "badge": badge,
              "declared": declared, "drift": drift, "written": False}
    if write:
        rest_lines = text.splitlines()[fm_end:]
        if fm_lines is not None:
            _set_fm_key(fm_lines, "word_count", words)
            _set_fm_key(fm_lines, "reading_time_minutes", minutes)
            if BADGE_RE.search("\n".join(rest_lines)):
                new_text = "\n".join(fm_lines) + "\n\n" + BADGE_RE.sub(badge, "\n".join(rest_lines), count=1)
            else:
                new_text = "\n".join(fm_lines) + "\n\n" + badge + "\n\n" + "\n".join(rest_lines)
        elif BADGE_RE.search(text):
            new_text = BADGE_RE.sub(badge, text, count=1)
        else:
            new_text = badge + "\n\n" + text
        try:
            path.write_text(new_text if new_text.endswith("\n") else new_text + "\n", encoding="utf-8")
        except OSError as e:
            raise InputError(f"{path}: {e}")
        report["written"] = True
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("targets", nargs="+", help="Markdown case-study files")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--wpm", type=int, default=200)
    ap.add_argument("--include-code", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    try:
        reports = [process(guard_path(t), wpm=args.wpm, include_code=args.include_code,
                           write=args.write, check=args.check) for t in args.targets]
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(reports, indent=2))
    else:
        for r in reports:
            print(f"{r['file']}: {r['words']} words, {r['reading_time_minutes']} min @ {r['wpm']} wpm")
            print(f"  {r['badge']}")
            for d in r["drift"]:
                print(f"  drift: {d}")
    if args.check and any(r["drift"] for r in reports):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
