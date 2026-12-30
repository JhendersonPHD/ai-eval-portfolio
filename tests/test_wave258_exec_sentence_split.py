"""Wave 258 — exec-summary sentence splits (remaining three pages).

test-time-compute-verifier, adversarial-prompt-multimodal and
adversarial-guardrail-rag still ran 36-45 words per sentence
(measured 2026-12-30). Splits are punctuation-only at clause
boundaries: every number, code token and needle is preserved.
"""
import html
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SITE = REPO / "site"

PAGES = {
    "test-time-compute-verifier-eval.html": [
        "600", "N=1..64", "84.17%", "43.83%", "+40.34 pp", "72.0%",
        "4.00%", "14.33%", "69.67%", "1.0 → 0.5971", "99.83% → 59.83%",
        "76.67% vs 54.67%",
    ],
    "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html": [
        "64 items", "40/40", "91.7%", "0.7843", "sigmoid(sum − 2.0)",
        "29 weighted features", "ROC-AUC", "0.9141", "b665392cbd423a1737b2b27e2af44dda",
    ],
    "adversarial-guardrail-rag-eval.html": [
        "CS 35", "P/R/F1 = 1.000", "6/9", "0.6667", "[D9]", "D1↔D3",
        "0/12", "2,869", "0.1667", "8/12", "max_tokens=256",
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
