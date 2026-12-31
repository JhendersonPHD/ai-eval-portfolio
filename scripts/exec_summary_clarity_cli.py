#!/usr/bin/env python3
"""Wave 975: executive-summary clarity gate for case-study pages.

Every case study in site/case-studies/ must keep its "In 15 seconds"
exec-summary scannable on mobile:
  - <section class="exec-summary"> present, heading "In 15 seconds"
  - exactly the 6 labels, in order: Bottom line, What, Evidence,
    Boundary, So what, Next  (each a <p><strong>Label:</strong>...)
  - Bottom line <= 40 words and contains a number (verdict, not vibe)
  - Evidence contains a number (receipt, not claim)
  - no exec paragraph > 60 words (mobile readability)
Stdlib only. rc 0 all pass, 1 findings, 2 usage error.
"""
import html
import re
import sys
from pathlib import Path

LABELS = ["Bottom line:", "What:", "Evidence:", "Boundary:", "So what:", "Next:"]
MAX_BOTTOM_LINE_WORDS = 40
MAX_PARAGRAPH_WORDS = 60


def _text(p):
    return html.unescape(re.sub(r"<[^>]+>", " ", p)).split()


def audit_file(path):
    text = path.read_text(errors="ignore")
    errors = []
    m = re.search(r'<section class="exec-summary".*?</section>', text, re.S)
    if not m:
        return [f"{path.name}: no exec-summary section"]
    sec = m.group(0)
    if "In 15 seconds" not in sec:
        errors.append(f"{path.name}: heading must be 'In 15 seconds'")
    paras = re.findall(r"<p[^>]*>(.*?)</p>", sec, re.S)
    labels = [re.search(r"<strong>([^<]+)</strong>", p).group(1)
              for p in paras if re.search(r"<strong>([^<]+)</strong>", p)]
    if labels != LABELS:
        errors.append(f"{path.name}: labels {labels} != {LABELS}")
    for p in paras:
        words = _text(p)
        if len(words) > MAX_PARAGRAPH_WORDS:
            errors.append(f"{path.name}: paragraph {len(words)} words > {MAX_PARAGRAPH_WORDS}")
    for label in ("Bottom line:", "Evidence:"):
        for p in paras:
            if label in p:
                words = _text(p)
                if not re.search(r"\d", " ".join(words)):
                    errors.append(f"{path.name}: {label} has no number")
                if label == "Bottom line:" and len(words) > MAX_BOTTOM_LINE_WORDS:
                    errors.append(f"{path.name}: Bottom line {len(words)} words > {MAX_BOTTOM_LINE_WORDS}")
    return errors


def main(argv):
    if len(argv) < 2:
        print("usage: exec_summary_clarity_cli.py <case-studies-dir>", file=sys.stderr)
        return 2
    files = sorted(Path(argv[1]).glob("*.html"))
    if not files:
        print(f"no html files in {argv[1]}", file=sys.stderr)
        return 2
    errors = []
    for f in files:
        errors.extend(audit_file(f))
    for e in errors:
        print(f"  {e}")
    print(f"files={len(files)} errors={len(errors)}")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
