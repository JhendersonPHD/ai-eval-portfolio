#!/usr/bin/env python3
"""Wave 291: every exec-summary sentence must be <= 35 words.

Exec-summary blocks only (section.exec-summary); whole-page scans drown
in nav/table text. Splits at sentence terminators, strips tags, counts
whitespace tokens. Stdlib only. Exit 0 clean, 1 long sentences, 2 usage.
Usage: check_exec_summary_sentences.py --root site [--max-words 35]
"""
import argparse, html, re, sys
from pathlib import Path

EXEC_RE = re.compile(r'<section class="exec-summary".*?</section>', re.S)


def long_sentences(text, max_words=35):
    out = []
    for m in EXEC_RE.finditer(text):
        plain = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(0))))
        for s in re.split(r"(?<=[.!?])\s+", plain):
            if len(s.split()) > max_words:
                out.append({"words": len(s.split()), "preview": s[:110]})
    return out

def exec_summary_issues(text):
    """Wave 296: an exec-summary without a number is adjectives, not
    evidence — every block must cite at least one digit."""
    out = []
    for m in EXEC_RE.finditer(text):
        plain = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(0))))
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
