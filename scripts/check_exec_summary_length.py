#!/usr/bin/env python3
"""Wave 331: exec-summary total length + signposting.

Sentence length (<=35 words, W291) and digit grounding (W296) are
checked elsewhere. This guards the whole block: <=320 words total,
and blocks over 200 words must be skimmable — at least 5 <strong>
signposts (the observed pattern in the current long blocks).
Stdlib only. Exit 0 clean, 1 issue(s), 2 usage.
Usage: check_exec_summary_length.py --root site [--max-words 320]
"""
import argparse, html, re, sys
from pathlib import Path

EXEC_RE = re.compile(r'<section class="exec-summary".*?</section>', re.S)


def exec_length_issues(text, max_words=320, long_words=200, min_signposts=5):
    out = []
    for m in EXEC_RE.finditer(text):
        block = m.group(0)
        plain = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", block)))
        words = len(plain.split())
        if words > max_words:
            out.append({"words": words, "kind": "over-max",
                        "preview": plain[:110]})
        elif words > long_words and block.count("<strong") < min_signposts:
            out.append({"words": words, "kind": "long-unsignposted",
                        "strong": block.count("<strong"),
                        "preview": plain[:110]})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default="site")
    ap.add_argument("--max-words", type=int, default=320)
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    bad = []
    for p in sorted(root.rglob("*.html")):
        text = p.read_text(encoding="utf-8", errors="ignore")
        for f in exec_length_issues(text, args.max_words):
            bad.append({"page": str(p), **f})
    for b in bad:
        print(f"{b['page']}: {b['words']} words ({b['kind']}) — {b['preview']}")
    print(f"checked {len(list(root.rglob('*.html')))} file(s), "
          f"{len(bad)} exec-summary length issue(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
