#!/usr/bin/env python3
"""Exec first-sentence digit + table-caption strictness (Wave 1008).

Tightens check_exec_first_sentence.py (digit within first 3 sentences)
to digit IN the first sentence, and requires every static <table> to
carry a <caption> (JS-generated tables checked via their template
string). Stdlib only. Exit 0 clean, 1 issues.
"""
import argparse, html, re, sys
from pathlib import Path

EXEC_RE = re.compile(r'<section class="exec-summary".*?</section>', re.S)
TABLE_RE = re.compile(r'<table[^>]*>(.*?)</table>', re.S)


def first_sentence_digit_issues(text):
    out = []
    for m in EXEC_RE.finditer(text):
        plain = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(0)))).strip()
        if not plain:
            continue
        first = re.split(r"(?<=[.!?])\s+", plain)[0]
        if len(first.split()) > 35:
            out.append({"words": len(first.split()), "reason": "over 35 words", "preview": first[:110]})
        elif not re.search(r"\d", first):
            out.append({"words": len(first.split()), "reason": "no digit in first sentence", "preview": first[:110]})
    return out


def table_caption_issues(text):
    return [i for i, m in enumerate(TABLE_RE.finditer(text)) if "<caption" not in m.group(1)[:200]]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default="site")
    args = ap.parse_args(argv)
    root = Path(args.root)
    bad = 0
    for p in sorted(root.rglob("*.html")):
        text = p.read_text(encoding="utf-8", errors="ignore")
        for f in first_sentence_digit_issues(text):
            print(f"{p}: first sentence {f['words']} words ({f['reason']}): {f['preview']}"); bad += 1
        for i in table_caption_issues(text):
            print(f"{p}: table #{i} has no <caption>"); bad += 1
    print(f"checked {len(list(root.rglob('*.html')))} file(s), {bad} issue(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
