"""Wave 547 — page-level exec-summary readability + wrapper scroll affordance.

W544 graded the six case-study exec blocks; the four SITE pages
(index, architecture, proof-matrix, eval-reproduction-guide) were never
scored and measured Flesch-Kincaid 9.3-12.47 on 2026-12-29 (re-measured with
git show against the pre-wave commits) — above the WCAG 2.2 SC 3.1.5 AAA bar
(grade <= 9.0) the case studies already meet.
https://www.w3.org/WAI/WCAG22/Understanding/reading-level.html

This test pins, via the repo scorer (scripts/check_readability.py):
1. each of the four exec blocks scores grade <= 9.0;
2. no label body carries a sentence past 22 words;
3. each block stays under a tightened 160-word skim budget (the old
   w1350/w232 invariant only capped at 300);
4. the load-bearing needles survive the plain-language pass;
5. the <=640px block fades the right edge of every table WRAPPER, like
   the bare-table rule, so a half-cut column reads as scrollable.
"""
import importlib.util
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SITE = REPO / "site"

_SPEC = importlib.util.spec_from_file_location(
    "check_readability", REPO / "scripts" / "check_readability.py")
_SCORER = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_SCORER)

PAGES = ("index.html", "architecture.html", "proof-matrix.html",
         "eval-reproduction-guide.html")
BLOCK_RE = re.compile(r'<section class="exec-summary"[^>]*>.*?</section>', re.S)
LABEL_BODY_RE = re.compile(r"<strong>([^<]+)</strong>(.*?)</p>", re.S)

GRADE_CEILING = 9.0            # WCAG 2.2 SC 3.1.5, same bar as W544
SENTENCE_WORD_CEILING = 22     # per w544: measured per label body
BLOCK_WORD_CEILING = 160       # tightened from the 300-word w1350/w232 cap

CSS = (SITE / "style.css").read_text(encoding="utf-8")
MOBILE_BLOCK_RE = re.compile(r"@media \(max-width:640px\)\{(.+?)\n\}", re.S)

NEEDLES = {
    "index.html": ("In 15 seconds", "hire for measurement",
                   "proof-matrix.html", "eval-reproduction-guide.html"),
    "architecture.html": ("In one sentence", "eight production AI systems",
                          "re-runnable artifact"),
    "proof-matrix.html": ("In 60 seconds", "hire for measurement",
                          "#audit-90s"),
    "eval-reproduction-guide.html": ("Why trust it:", "498",
                                     "proof-matrix.html"),
}


def _page(name):
    return (SITE / name).read_text(encoding="utf-8")


def _block(name):
    m = BLOCK_RE.search(_page(name))
    assert m, f"{name}: exec-summary block lost"
    return m.group(0)


def test_scorer_rejects_dense_lead_accepts_plain_lead():
    # Non-vacuity: the ceiling must fail the pre-wave register and pass the
    # rewritten one on the same scorer, or the pin proves nothing.
    dense = ("In one sentence: this tour maps eight production AI systems, "
             "from eval harnesses to the three-node fleet, where every "
             "figure comes from a committed, re-runnable artifact and not "
             "from a marketing slide whatsoever.")
    plain = ("In one sentence: this tour maps eight production AI systems. "
             "Every figure comes from a committed artifact, not a slide.")
    assert _SCORER.score_block("dense", _SCORER.clean_text(dense))["grade"] > GRADE_CEILING
    assert _SCORER.score_block("plain", _SCORER.clean_text(plain))["grade"] <= GRADE_CEILING


def test_every_page_exec_block_meets_the_wcag_ceiling():
    for name in PAGES:
        m = _SCORER.score_block(name, _SCORER.clean_text(_block(name)))
        assert m["grade"] <= GRADE_CEILING, (
            f"{name}: exec-summary grades {m['grade']} (> {GRADE_CEILING} "
            "WCAG 3.1.5); measured 2026-12-29 pre-wave: 9.3-12.1")


def test_no_exec_sentence_runs_past_scannability():
    for name in PAGES:
        for label, body in LABEL_BODY_RE.findall(_block(name)):
            for sentence in _SCORER.split_sentences(_SCORER.clean_text(body)):
                words = len(_SCORER.tokenize_words(sentence))
                assert words <= SENTENCE_WORD_CEILING, (
                    f"{name} [{label}]: {words}-word sentence past "
                    f"the {SENTENCE_WORD_CEILING}-word cap: {sentence!r}")


def test_exec_blocks_stay_inside_the_skim_budget():
    for name in PAGES:
        words = len(_SCORER.clean_text(_block(name)).split())
        assert words <= BLOCK_WORD_CEILING, (
            f"{name}: exec-summary {words} words (> {BLOCK_WORD_CEILING})")


def test_plain_language_pass_kept_the_needles():
    for name, needles in NEEDLES.items():
        block = _block(name)
        for needle in needles:
            assert needle in block, f"{name}: '{needle}' dropped by the rewrite"


def test_wrapper_scroll_fade_pinned_on_mobile():
    blocks = MOBILE_BLOCK_RE.findall(CSS)
    assert blocks, "no <=640px block in style.css"
    mobile = "\n".join(blocks)
    fade = re.search(
        r"\.tw,\.oc-wrap,\.ck-table-wrap,\.ar-scroll,"
        r"\.ocm-wrap,\.rifpm-wrap,"
        r"\[class\$=\"-table-scroll\"\],\[class\$=\"-table-wrap\"\]"
        r"\{([^}]*)\}", mobile)
    assert fade, "wrapper right-edge fade disappeared from the mobile block"
    body = fade.group(1)
    assert "box-shadow" in body and "inset" in body, (
        "fade must be an inset shadow so it pins to the viewport edge")
    assert "var(--muted)" in body, "fade colour must theme with the page"


def test_wrapper_fade_does_not_leak_to_desktop():
    pre_mobile = CSS.split("@media (max-width:640px)")[0]
    assert ".ck-table-wrap,.ar-scroll" not in pre_mobile, (
        "wrapper fade stays inside the mobile block; desktop tables fit")
