"""Wave 550 — mobile scroll affordance parity + exec-summary shape on the
three inline-style flagship pages.

Two gaps closed:

1. The W547 <=640px right-edge fade and the W803 focus-ring rule listed
   .tw/.oc-wrap/.ck-table-wrap/.ar-scroll/*-table-scroll/*-table-wrap but
   missed the two named wrappers .ocm-wrap (oss-tools-hub, 9 uses) and
   .rifpm-wrap (rag-fuzz-payload-matrix-explorer, which ships its own
   inline stylesheet and is not linked to style.css at all). Both were
   already unified for chrome/sticky headers in W1373, so the fade and
   ring lists were simply stale. container scroll-state() was evaluated
   for edge-aware fades and REJECTED: not Baseline (Chrome/Edge 133+/144+,
   Firefox unsupported — caniuse wf-container-scroll-state-queries), so
   the static inset shadow remains the whole law.

2. The three inline-style flagship exec summaries (dom-action-replay,
   grounding-pareto-frontier, live-search-eval-explainer) measured
   Flesch-Kincaid 12.38 / 11.75 / 11.19 pre-wave — above the WCAG 2.2
   SC 3.1.5 AAA bar (<= 9.0) the site pages already meet since W547.
   https://www.w3.org/WAI/WCAG22/Understanding/reading-level.html
   dom-action also carried TWO Boundary paragraphs and put Evidence
   after the bullet list; live-search had a verbless fragment.

Pre-wave measured grades (git show HEAD~ of these files, same scorer):
12.38 / 11.75 / 11.19. Post-wave: 8.76 / 8.49 / 7.52. This test pins
the <=9.0 target directly (no FK_CEILING-style slack needed) plus the
sentence cap, the label shape, and the wrapper-parity CSS lists.
"""
import html
import importlib.util
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SITE = REPO / "site"

_SPEC = importlib.util.spec_from_file_location(
    "check_readability", REPO / "scripts" / "check_readability.py")
_SCORER = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_SCORER)

CSS = (SITE / "style.css").read_text(encoding="utf-8")
MOBILE_BLOCK_RE = re.compile(r"@media \(max-width:640px\)\{(.+?)\n\}", re.S)

EXEC_RE = re.compile(r'<section[^>]*class="exec-summary".*?</section>', re.S)
GRADE_CEILING = 9.0            # WCAG 2.2 SC 3.1.5 reading level
SENTENCE_WORD_CEILING = 22     # same bar as W547/W544 label bodies
PRE_WAVE_GRADE = {             # measured pre-wave; >=2 pts must drop
    "dom-action-replay-validator.html": 12.38,
    "grounding-pareto-frontier.html": 11.75,
    "live-search-eval-explainer.html": 11.19,
}
PAGES = sorted(PRE_WAVE_GRADE)
LABELS = ["<strong>What:</strong>", "<strong>Evidence:</strong>",
          "<strong>So what:</strong>", "<strong>Boundary:</strong>",
          "<strong>Next:</strong>"]


def _exec(page):
    m = EXEC_RE.search((SITE / page).read_text(encoding="utf-8"))
    assert m, f"{page}: exec-summary block lost"
    return m.group(0)


def _exec_text(page):
    body = re.sub(r"<h2[^>]*>.*?</h2>", " ", _exec(page), flags=re.S)
    x = html.unescape(re.sub(r"<[^>]+>", " ", body))
    return _SCORER.clean_text(re.sub(r"\s+", " ", x).strip())


def _grade(text):
    ws = _SCORER.tokenize_words(text)
    ss = _SCORER.split_sentences(text) or [text]
    syl = sum(_SCORER.count_syllables(w) for w in ws)
    assert ws and syl, "scorer saw no words — page text extraction broke"
    return _SCORER.flesch_kincaid_grade(len(ws), len(ss), syl)


def test_scorer_is_not_vacuous():
    # The scorer's own docstring example distribution: a grade must react
    # to hard words, and this file's pages must land in a sane band.
    easy = _grade("The cat sat on the mat. It was a good day.")
    hard = _grade("Pneumonoultramicroscopicsilicovolcanoconiosis "
                  "electroencephalographically characterizes "
                  "counterrevolutionary misinterpretations.")
    assert easy < 2.0 < 15.0 < hard, (easy, hard)


def test_exec_grades_meet_wc_aaa_bar():
    for page in PAGES:
        g = _grade(_exec_text(page))
        assert g <= GRADE_CEILING, (page, round(g, 2))


def test_exec_grades_improved_two_points_from_pre_wave():
    for page, before in PRE_WAVE_GRADE.items():
        g = _grade(_exec_text(page))
        assert g <= before - 2.0, (page, round(g, 2), before)


def test_no_exec_sentence_over_22_words():
    for page in PAGES:
        for s in _SCORER.split_sentences(_exec_text(page)):
            n = len(_SCORER.tokenize_words(s))
            assert n <= SENTENCE_WORD_CEILING, (page, n, s[:60])


def test_dom_boundary_paragraph_is_singular():
    # W550 merged the two Boundary paragraphs into one scope statement.
    assert _exec("dom-action-replay-validator.html").count(
        "<strong>Boundary:</strong>") == 1


def test_every_page_labels_in_order_evidence_after_list():
    for page in PAGES:
        blk = _exec(page)
        for label in LABELS:
            assert label in blk, (page, label)
        order = [blk.index(l) for l in LABELS]
        assert order == sorted(order), (page, "labels out of order")
        assert blk.index("</ul>") < blk.index("<strong>Evidence:</strong>"), (
            page, "Evidence must follow the bullets")
    assert _exec("dom-action-replay-validator.html").count(
        "<strong>Boundary:</strong>") == 1


def test_w817_w394_w261_needles_survive():
    needles = {
        "dom-action-replay-validator.html":
            ["9 steps", "9 defects", "synthetic-replay-001"],
        "grounding-pareto-frontier.html":
            ["6 synthetic", "400 trials", "310 ms", "47%",
             "6 synthetic grounding configs", "3 sit on the Pareto"],
        "live-search-eval-explainer.html":
            ["4 numbers", "accuracy", "pass@k", "2026-12-29", "zero-CDN",
             "accuracy, pass@k, contamination, and uncertainty",
             "lucky run"],
    }
    for page, ns in needles.items():
        blk = _exec(page)
        for n in ns:
            assert n in blk, (page, n)


def test_mobile_fade_list_covers_every_wrapper_class():
    blocks = MOBILE_BLOCK_RE.findall(CSS)
    assert blocks, "no <=640px block in style.css"
    mobile = "\n".join(blocks)
    fade = re.search(
        r"\.tw,\.oc-wrap,\.ck-table-wrap,\.ar-scroll,"
        r"\.ocm-wrap,\.rifpm-wrap,"
        r"\[class\$=\"-table-scroll\"\],\[class\$=\"-table-wrap\"\]"
        r"\{([^}]*)\}", mobile)
    assert fade, "extended wrapper fade list disappeared"
    assert "box-shadow" in fade.group(1) and "inset" in fade.group(1)


def test_desktop_focus_ring_list_covers_every_wrapper_class():
    for cls in (".tw:focus-visible", ".oc-wrap:focus-visible",
                ".ck-table-wrap:focus-visible", ".ar-scroll:focus-visible",
                ".ocm-wrap:focus-visible", ".rifpm-wrap:focus-visible"):
        assert cls in CSS, cls


def test_rifpm_page_self_styles_its_wrapper():
    # rag-fuzz-payload-matrix-explorer has no link to style.css; its
    # inline stylesheet must carry the same two affordances.
    t = (SITE / "rag-fuzz-payload-matrix-explorer.html").read_text(
        encoding="utf-8")
    assert 'href="style.css"' not in t
    style = t.split("<style>", 1)[1].split("</style>", 1)[0]
    assert ".rifpm-wrap:focus-visible" in style
    m = re.search(r"@media \(max-width:640px\)\{[^}]*\.rifpm-wrap"
                  r"\{box-shadow:inset[^}]*\}", style)
    assert m, "rifpm fade rule missing from the inline stylesheet"
    code_css = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    code_style = re.sub(r"/\*.*?\*/", "", style, flags=re.S)
    assert "scroll-state" not in code_css, (
        "scroll-state() is not Baseline; the static shadow is the law")
    assert "scroll-state" not in code_style, "same for the inline sheet"


def test_bare_table_rule_still_excludes_wrapped_tables():
    # W397/W249 literal: the bare-table fade must keep its :not() guards.
    assert ("main table:not(.tw table):not(.oc-wrap table)"
            ":not(.ar-scroll table):not(.ck-table-wrap table)"
            "{display:block;overflow-x:auto") in CSS
