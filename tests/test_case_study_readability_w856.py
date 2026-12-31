"""W856: one consolidation pin for the case-study readability contract.

Prior waves fixed each surface separately (W811/W813 .tw wrappers, W850
grounding, W853 boundaries, W391/547/547 mobile fade). This locks them
together so a future edit cannot silently regress any one of them:

1. every case-study page has an exec-summary scoring FK grade <= 9.0
   (WCAG 2.2 SC 3.1, via scripts/check_readability.py);
2. no sentence in an exec-summary exceeds 22 words;
3. every <table> has a <caption> as first child, scope= attributes, and
   sits inside a keyboard-focusable, labelled .tw scroll region;
4. every exec-summary carries Next: and Boundary:;
5. style.css keeps the .tw overflow-x scroll + <=640px right-edge fade.
"""
import importlib.util
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CS_DIR = REPO / "site" / "case-studies"
_SPEC = importlib.util.spec_from_file_location(
    "check_readability", REPO / "scripts" / "check_readability.py")
_SCORER = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_SCORER)

GRADE_CEILING = 9.0
SENTENCE_WORD_CEILING = 22
EXEC_RE = re.compile(r'<section class="exec-summary".*?</section>', re.S)


def _pages():
    pages = sorted(CS_DIR.glob("*.html"))
    assert pages, "no case-study pages"
    return pages


def _exec_text(page):
    m = EXEC_RE.search(page.read_text(encoding="utf-8"))
    assert m, f"{page.name}: exec-summary missing"
    return m.group(0), _SCORER.clean_text(m.group(0))


def test_exec_summaries_meet_wcag_reading_level():
    for page in _pages():
        _, text = _exec_text(page)
        sentences = _SCORER.split_sentences(text)
        words = _SCORER.tokenize_words(text)
        assert sentences and words, page.name
        syllables = sum(_SCORER.count_syllables(w) for w in words)
        grade = _SCORER.flesch_kincaid_grade(len(words), len(sentences), syllables)
        assert grade <= GRADE_CEILING, f"{page.name}: FK grade {grade} > {GRADE_CEILING}"


def test_exec_summary_sentences_within_22_words():
    for page in _pages():
        _, text = _exec_text(page)
        long = [(len(_SCORER.tokenize_words(s)), s[:70])
                for s in _SCORER.split_sentences(text)
                if len(_SCORER.tokenize_words(s)) > SENTENCE_WORD_CEILING]
        assert not long, f"{page.name}: sentences over {SENTENCE_WORD_CEILING} words: {long}"


def test_exec_summaries_carry_next_and_boundary():
    for page in _pages():
        exec_html, _ = _exec_text(page)
        assert "Next:" in exec_html and "Boundary:" in exec_html, page.name


def test_every_table_captioned_scoped_and_in_labelled_tw():
    for page in _pages():
        html = page.read_text(encoding="utf-8")
        tables = re.findall(r'<table.*?</table>', html, re.S)
        assert tables, f"{page.name}: no tables"
        for i, table in enumerate(tables):
            inner = re.sub(r'^<table[^>]*>', '', table, count=1)
            assert inner.lstrip().startswith("<caption"), f"{page.name} table {i}: caption not first child"
            assert "scope=" in table, f"{page.name} table {i}: no scope= attributes"
        wrappers = re.findall(r'<div[^>]*class="[^"]*\btw\b[^"]*"[^>]*>', html)
        assert len(wrappers) >= len(tables), f"{page.name}: {len(wrappers)} .tw wrappers < {len(tables)} tables"
        for tag in wrappers:
            assert 'tabindex="0"' in tag and 'role="region"' in tag and "aria-label" in tag, \
                f"{page.name}: .tw wrapper missing a11y attrs: {tag[:110]}"


def test_mobile_tw_scroll_and_fade_rules_present():
    css = (REPO / "site" / "style.css").read_text(encoding="utf-8")
    assert ".tw{overflow-x:auto" in css, ".tw scroll rule missing"
    assert re.search(r'@media \(max-width:640px\)\{[^}]*\.tw[^{]*\{[^}]*box-shadow:inset -14px', css, re.S), \
        "<=640px .tw right-edge fade missing"
