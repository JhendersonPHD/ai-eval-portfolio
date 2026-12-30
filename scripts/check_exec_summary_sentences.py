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


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default="site")
    ap.add_argument("--max-words", type=int, default=35)
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    bad = []
    for p in sorted(root.rglob("*.html")):
        for f in long_sentences(p.read_text(encoding="utf-8", errors="ignore"),
                                args.max_words):
            bad.append({"page": str(p), **f})
    for b in bad:
        print(f"{b['page']}: {b['words']} words — {b['preview']}")
    print(f"checked {len(list(root.rglob('*.html')))} file(s), "
          f"{len(bad)} exec-summary sentence(s) over {args.max_words} words")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
