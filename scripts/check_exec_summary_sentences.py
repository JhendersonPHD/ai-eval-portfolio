#!/usr/bin/env python3
"""Wave 291: every exec-summary sentence must be <= 35 words.

Exec-summary blocks only (section.exec-summary); whole-page scans drown
in nav/table text. Splits at sentence terminators, strips tags, counts
whitespace tokens. Stdlib only. Exit 0 clean, 1 long sentences, 2 usage.
Usage: check_exec_summary_sentences.py --root site [--max-words 35]
"""
import argparse, html, re, sys
from pathlib import Path

EXEC_OPEN_RE = re.compile(
    r'<(section|div|article)\b[^>]*\bclass="[^"]*\bexec-summary\b[^"]*"[^>]*>',
    re.I)


def _exec_blocks(text):
    """Yield exec-summary block text from any structural open tag
    (W1534: the old `<section class="exec-summary"` literal missed the
    one `<div class="exec-summary">` on oss-tools/status.html). Segment
    runs to the first matching close tag; blocks are flat paragraphs."""
    for m in EXEC_OPEN_RE.finditer(text):
        close = re.search(rf"</{m.group(1)}>", text[m.end():], re.I)
        yield text[m.start(): m.end() + close.end()] if close else text[m.start():]


def long_sentences(text, max_words=35):
    out = []
    for block in _exec_blocks(text):
        plain = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", block)))
        for s in re.split(r"(?<=[.!?])\s+", plain):
            if len(s.split()) > max_words:
                out.append({"words": len(s.split()), "preview": s[:110]})
    return out

def exec_summary_issues(text):
    """Wave 296: an exec-summary without a number is adjectives, not
    evidence — every block must cite at least one digit."""
    out = []
    for block in _exec_blocks(text):
        plain = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", block)))
        if not re.search(r"\d", plain):
            out.append({"words": len(plain.split()), "preview": plain[:110]})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default="site")
    ap.add_argument("--max-words", type=int, default=35)
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    bad, no_digit = [], []
    for p in sorted(root.rglob("*.html")):
        text = p.read_text(encoding="utf-8", errors="ignore")
        for f in long_sentences(text, args.max_words):
            bad.append({"page": str(p), **f})
        for f in exec_summary_issues(text):
            no_digit.append({"page": str(p), **f})
    for b in bad:
        print(f"{b['page']}: {b['words']} words — {b['preview']}")
    print(f"checked {len(list(root.rglob('*.html')))} file(s), "
          f"{len(bad)} exec-summary sentence(s) over {args.max_words} words, "
          f"{len(no_digit)} exec-summary block(s) without a number")
    return 1 if bad or no_digit else 0


if __name__ == "__main__":
    raise SystemExit(main())
