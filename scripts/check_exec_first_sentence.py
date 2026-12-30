#!/usr/bin/env python3
"""Wave 321: exec-summary must lead with evidence within 3 sentences.

Existing gates cap every sentence at 35 words and require a digit
somewhere in the block — but a block can open with adjectives and bury
the number in sentence 4. Site pattern is Bottom line -> What ->
Evidence, so this gate: first sentence <=35 words AND a digit in the
first 3 sentences. Stdlib only. Exit 0 clean, 1 issues, 2 usage.
Usage: check_exec_first_sentence.py --root site [--max-words 35]
"""
import argparse, html, re, sys
from pathlib import Path

EXEC_RE = re.compile(r'<section class="exec-summary".*?</section>', re.S)


def first_sentence_issues(text, max_words=35):
    out = []
    for m in EXEC_RE.finditer(text):
        plain = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(0))))
        plain = plain.strip()
        if not plain:
            continue
        sents = re.split(r"(?<=[.!?])\s+", plain)
        first = sents[0]
        if len(first.split()) > max_words:
            out.append({"words": len(first.split()), "reason": "over max words",
                        "preview": first[:110]})
        elif not any(re.search(r"\d", s) for s in sents[:3]):
            out.append({"words": len(first.split()), "reason": "no digit in first 3 sentences",
                        "preview": first[:110]})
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
        for f in first_sentence_issues(p.read_text(encoding="utf-8", errors="ignore"), args.max_words):
            bad.append({"page": str(p), **f})
    for f in bad:
        print(f"{f['page']}: first sentence {f['words']} words ({f['reason']}): {f['preview']}")
    print(f"checked {len(list(root.rglob('*.html')))} file(s), {len(bad)} first-sentence issue(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
