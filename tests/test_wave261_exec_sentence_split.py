"""Wave 261 — exec-summary sentence splits (final three pages).

citation-entailment-pareto, test-time-compute-memory and
live-search-eval-explainer still ran 37-47 words per sentence
(measured 2026-12-30). Splits are punctuation-only at clause
boundaries: every number, code token and needle is preserved.
"""
import html
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SITE = REPO / "site"

PAGES = {
    "citation-entailment-pareto.html": [
        "q1p2@p1 0.333", "q2p1@p2 0.700", "q4p1@p2 0.429", "+64%",
        "0.125 → 1.0", "8/24 = 0.3333", "{d1, d5, d6, d7, d8}",
        "12,496 ms", "5f1caeabc62c09663bda5f7327c2038c",
    ],
    "test-time-compute-memory-eval.html": [
        "307 live", "559,927", "verifier_bon@2", "61.1%", "70.2%",
        "96.7% Coding", "50.0% cliff", "65.0%", "90.0%",
        "100.0% at 32k", "46.52×", "13.3×", "5.0% stale-fold",
    ],
    "live-search-eval-explainer.html": [
        "accuracy, pass@k, contamination, and uncertainty",
        "2026-12-29", "zero-CDN",
    ],
}
MAX_SENTENCE_WORDS = 35


def _exec_text(name):
    page = (SITE / name).read_text(encoding="utf-8")
    m = re.search(r'<section class="exec-summary".*?</section>', page, re.S)
    assert m, f"{name}: exec-summary block lost"
    text = re.sub(r"<[^>]+>", " ", m.group(0))
    return html.unescape(re.sub(r"\s+", " ", text))


def test_no_exec_sentence_over_35_words():
    for name in PAGES:
        for sent in re.split(r"(?<=[.!?])\s+", _exec_text(name)):
            assert len(sent.split()) <= MAX_SENTENCE_WORDS, (
                f"{name}: {len(sent.split())}-word sentence: {sent!r}")


def test_splits_preserved_every_needle():
    for name, needles in PAGES.items():
        text = _exec_text(name)
        for needle in needles:
            assert needle in text, f"{name}: '{needle}' dropped by split"
