#!/usr/bin/env python3
"""ft7 Wave 359 — recruiter benchmark card: command paths exist, Expect grounded.

Distinct from check_benchmark_card.py (Copy-All parity + footnote) and
check_recruiter_card_snippets.py (snippet shape): every path token in the
card's <pre> command block must exist on disk relative to the
ai-eval-portfolio/ root (commands run from there, so ../build/ resolves
against the parent), and every Expect segment must be grounded — a digit
or a SUMMARY:/PREFLIGHT token, never vague prose. Pure stdlib, offline.
Exit 0 = OK, 1 = findings, 2 = usage. --root overrides repo root.
"""
import argparse
import html
import re
import sys
from pathlib import Path

PRE_RE = re.compile(r"<pre><code>(.*?)</code></pre>", re.S)
EXPECT_RE = re.compile(r"Expect:\s*(.*?)(?:</p>|<p>)", re.S)
PATH_RE = re.compile(r"(?:\.{1,2}/)?[\w.-]+(?:/[\w.-]+)*\.(?:py|sh|json|md)|(?:\.{1,2}/)?[\w.-]+/[\w.-]+")
GROUND_RE = re.compile(r"\d|SUMMARY:|PREFLIGHT")


def check(html_text: str, root: Path) -> list[str]:
    findings = []
    m = PRE_RE.search(html_text)
    if not m:
        return ["NO_PRE_COMMAND_BLOCK"]
    commands = html.unescape(m.group(1)).strip().splitlines()
    for line in commands:
        line = line.strip()
        if not line:
            continue
        paths = PATH_RE.findall(line)
        if not paths:
            findings.append(f"NO_PATH_IN_COMMAND:{line}")
            continue
        for p in paths:
            if not (root / p).exists():
                findings.append(f"PATH_MISSING:{p}")
    em = EXPECT_RE.search(html_text)
    if not em:
        findings.append("NO_EXPECT_LINE")
    else:
        expect = html.unescape(re.sub(r"<[^>]+>", " ", em.group(1)))
        for seg in expect.split("·"):
            seg = seg.strip().strip("·").strip().rstrip(".").strip()
            if seg and not GROUND_RE.search(seg):
                findings.append(f"EXPECT_UNGROUNDED:{seg}")
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("card", nargs="?", default=str(
        Path(__file__).resolve().parents[1] / "site" / "recruiter-benchmark-card.html"))
    args = ap.parse_args(argv)
    card = Path(args.card)
    if not card.is_file():
        print(f"card not found: {card}", file=sys.stderr)
        return 2
    findings = check(card.read_text(encoding="utf-8"), Path(args.root))
    for f in findings:
        print(f)
    print("CARD_COMMAND_PATHS_OK" if not findings else "CARD_COMMAND_PATHS_FINDINGS")
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
