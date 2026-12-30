"""Wave 255 — exec-summary sentence splits + wrapper scroll parity.

The three densest case-study leads ran 42-63 words per sentence
(measured 2026-12-29). Splits are punctuation-only at clause
boundaries: every number, code token and needle is preserved.
Also pins .oc-wrap/.ck-table-wrap to the .tw scroll behaviour
(thin scrollbar, overscroll containment) they lacked.
"""
import html
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SITE = REPO / "site"

PAGES = {
    "jepa-world-model-latent-prediction-eval.html": [
        "n=720", "n=360", "13 verified 2021", "V-JEPA 2 Steerability",
        "23.33%", "33.06%", "47.50%", "dR² ≈ 0.18",
    ],
    "coding-rl-verifiable-rewards-eval.html": [
        "python -I -S -B", "64 total, 29 failure modes", "208 syntax-valid",
        "13/13 tasks", "2 of 13 drafts",
    ],
    "pass-at-k-confidence-bands.html": [
        "seeded six-problem fixture", "70 total trials", "95% band",
        "elbow", "k*",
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


def test_oc_ck_wrappers_match_tw_scroll_behaviour():
    css = (SITE / "style.css").read_text(encoding="utf-8")
    for selector in (".tw{", ".oc-wrap{", ".ck-table-wrap{"):
        rule = re.search(re.escape(selector) + r"([^}]+)\}", css)
        assert rule, f"{selector} rule missing"
        for prop in ("overflow-x:auto", "scrollbar-width:thin",
                     "overscroll-behavior-x:contain"):
            assert prop in rule.group(1), f"{selector} lacks {prop}"
