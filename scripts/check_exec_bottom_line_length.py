#!/usr/bin/env python3
"""Bottom-line block length (Wave 348).

Distinct from check_exec_first_sentence.py (first sentence <=35 words):
the whole <strong>Bottom line:</strong> block must be <=35 words, so a
verdict cannot bury itself under provenance. Twelve pre-existing lab
pages exceed the cap; they are pinned in BASELINE at their measured
word counts and may only shrink (ratchet) — a new page over 35 or a
baseline page growing fails. Stdlib only. Exit 0 = clean, 1 = issues.
"""
import argparse, re, sys
from pathlib import Path

MAX_WORDS = 35
BASELINE = {
    "site/adversarial-prompt-multimodal-injection-guardrail-precision-recall.html": 40,
    "site/audit.html": 39,
    "site/case-study-readability-lab.html": 99,
    "site/case-study-taxonomy-lab.html": 97,
    "site/eval-pipeline-production.html": 44,
    "site/golden-set-construction.html": 53,
    "site/grounding-pareto-frontier.html": 36,
    "site/judge-inter-run-consistency.html": 53,
    "site/judge-prompt-variant-matrix.html": 52,
    "site/live-search-eval-explainer.html": 39,
    "site/multi-agent-falsification-gates.html": 38,
    "site/playground.html": 44,
}
BL_RE = re.compile(r"<strong>Bottom line:</strong>(.*?)</p>", re.S)


def bottom_line_words(html_text: str) -> int | None:
    m = BL_RE.search(html_text)
    if not m:
        return None
    return len(re.sub(r"<[^>]+>", "", m.group(1)).split())


def check_text(rel: str, html_text: str) -> list[str]:
    n = bottom_line_words(html_text)
    if n is None:
        return []
    if n <= MAX_WORDS:
        return []
    cap = BASELINE.get(rel)
    if cap is None:
        return [f"{rel}: Bottom line {n} words > cap {MAX_WORDS} (new page over cap)"]
    if n > cap:
        return [f"{rel}: Bottom line {n} words grew past baseline {cap}"]
    return []


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = Path(args.root)
    issues = []
    for page in sorted((root / "site").rglob("*.html")):
        rel = str(page.relative_to(root))
        issues += check_text(rel, page.read_text(encoding="utf-8", errors="ignore"))
    for issue in issues:
        print(issue)
    print(f"Bottom-line length: {'OK' if not issues else f'{len(issues)} issue(s)'}")
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
