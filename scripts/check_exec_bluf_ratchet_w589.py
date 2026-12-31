#!/usr/bin/env python3
"""Wave 589: a one-way ratchet on executive-summary sentence length.

The site's incumbent exec clarity law (`check_all_tables_scroll.py`, W915) caps
the first exec sentence at 30 words and every other sentence at 35. That is
loose against the plain-language standard the portfolio is written to: the
Australian Government Style Manual says to keep sentences to "an average of 15
words and no more than 25 words", and the same manual's editing tips note that
short sentences "are easier to read and understand because they limit the scope
of an idea" and "are easier to scan".
  https://www.stylemanual.gov.au/writing-and-designing-content/clear-language-and-writing-style/sentences
  https://www.stylemanual.gov.au/style-manual-resources/government-writing-handbook/editors-tips/sentence-length

W588 pulled six case-study leads under 28 words. Raising the site-wide number
to 28 today is not safe: the 15 remaining pages above 28 are being edited by
other lanes right now (recruiter-pack.html in particular is pinned by dozens of
benchmark-card count-parity tests), so a global cap would go red on work this
wave may not commit. A ratchet is the only progress available: freeze today's
worst per page in `LEDGER`, forbid any page from getting worse, forbid any new
page from joining, and fail when a page improves so its entry gets deleted.
The ceiling therefore only ever tightens, and every wave that edits an exec
summary inherits a concrete, measured burn-down list.

Zone extraction and the word counter are the incumbent ones on purpose
(`check_all_tables_scroll.exec_zones` + the tag-strip/`html.unescape` flatten of
`check_exec_summary_sentences.long_sentences`, W291) so this gate and the two
existing exec gates can never disagree about what a sentence is.

Exit 0 clean, 1 ratchet violations, 2 usage.
Usage: check_exec_bluf_ratchet_w589.py [--ceiling 28] [--verbose]
"""
import argparse
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_all_tables_scroll import exec_zones  # noqa: E402

CEILING = 28

# page -> worst exec sentence length measured 2026-12-30. Delete an entry the
# moment its page comes under the ceiling; never raise a number.
LEDGER = {
    "judge-prompt-variant-matrix.html": 35,
    "multi-agent-falsification-gates.html": 35,
    "recruiter-pack.html": 34,
    "exec-brief-grant-evidence-budget-lab.html": 32,
    "jepa-vs-llm-eval-translation-matrix.html": 32,
    "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html": 30,
    "agent-zombie-trace-walkthrough.html": 30,
    "citation-entailment-pareto.html": 30,
    "eval-benchmark-reproducibility.html": 30,
    "judge-inter-run-consistency.html": 30,
    "kappa-calculator.html": 30,
    "coordinate-ruler-perceptual-gate.html": 29,
    "h3-clip-showcase.html": 29,
    "judge-drift-check-walkthrough.html": 29,
    "judge-prompt-variant-comparison.html": 29,
}


def exec_sentences(text):
    """Every exec-summary sentence on a page, flattened exactly like W291."""
    out = []
    for _label, zone in exec_zones(text):
        plain = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", zone))).strip()
        out += [s for s in re.split(r"(?<=[.!?])\s+", plain) if len(s.split())]
    return out


def scan(text):
    """(worst sentence length, count over CEILING) for one page."""
    sents = exec_sentences(text)
    if not sents:
        return 0, 0
    return max(len(s.split()) for s in sents), sum(1 for s in sents if len(s.split()) > CEILING)


def issues(pages, ceiling=CEILING, ledger=None):
    """pages: {relative path: text}. Returns ratchet violations.

    `ledger` defaults to the live LEDGER; tests pass a scoped one so a fixture
    page does not trip the burn-down check for the 15 real allowlisted pages.
    """
    ledger = LEDGER if ledger is None else ledger
    out = []
    for rel, text in sorted(pages.items()):
        worst, _over = scan(text)
        recorded = ledger.get(rel)
        if recorded is None:
            if worst > ceiling:
                out.append(f"{rel}: exec sentence {worst} words > {ceiling} (new offender; "
                           f"split at a clause boundary instead of editing the LEDGER)")
        else:
            if worst > recorded:
                out.append(f"{rel}: exec sentence {worst} words > ledger {recorded} (regression)")
            elif worst <= ceiling:
                out.append(f"{rel}: ledger entry {recorded} is stale, measured {worst} <= {ceiling} "
                           f"(delete it from LEDGER)")
    for ghost in sorted(k for k in ledger if k not in pages):
        out.append(f"{ghost}: LEDGER names a page that is not on disk (delete the entry)")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ceiling", type=int, default=CEILING)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)
    if not SITE.is_dir():
        print(f"not a directory: {SITE}", file=sys.stderr)
        return 2
    pages = {}
    for p in sorted(SITE.rglob("*.html")):
        if p.is_file():
            pages[p.relative_to(SITE).as_posix()] = p.read_text(encoding="utf-8", errors="replace")
    exec_pages = sum(1 for t in pages.values() if exec_zones(t))
    bad = issues(pages, args.ceiling)
    if args.verbose:
        for b in bad:
            print(b)
    print(f"checked {len(pages)} site pages, {exec_pages} with an exec-summary zone; "
          f"{len(LEDGER)} ledger pages, {len(bad)} ratchet violation(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
