"""W407: mobile table-scroll parity + unique region names + Bottom-line ledes
for the two case-study lab pages (case-study-taxonomy-lab, case-study-readability-lab).

Defect A (scroll law): W554's parity sweep and W557's lab sweep both covered
the class="tw" pages and benchmark-repro-oss-lab; these two labs wrap their
tables in differently-named containers that kept a thin CSS law. Before this
wave `.cst-table-wrap` carried only `overflow-x:auto` + padding, and
`.csr-table-scroll` only `overflow-x:auto` + border-top — no contained
overscroll, no thin scrollbar, no touch momentum, no width clamp, no sticky
header, no focus-visible ring on a keyboard-scrollable region. Grounding: the
W3C ARIA Authoring Practices table pattern and accessible-data-interfaces'
keyboard-scrollable-container recipe (div role=region + tabindex=0 +
overflow-x + visible focus ring), plus the site-internal .tw law at
site/style.css:405-434 already pinned by w554/w557.

Defect B (region names): taxonomy shipped 4 wrappers labelled
aria-label="Scrollable table" with NO role="region" at all; readability shipped
4 labelled "csr-table-scroll table, scrollable" and 2 print-brief .tw labelled
"Table, scrollable". Six same-named landmarks per page collide in a screen
reader's landmark list — the exact defect w387 fixed across 30 site pages.
Every scroll region here now carries a unique "Scrollable data table: <topic>"
name tied to its table's caption.

Defect C (BLUF): neither lede led with the finding. Both now open
"<strong>Bottom line:</strong> …" and, after sentence-splitting, measure
Flesch-Kincaid <= 12 on scripts/check_readability.py's own scorer
(was FK 18.7 / 19.6). All w55/w71 copy-only needles are preserved verbatim
and re-pinned here so the rewrite can't drop a dogfooding claim.
"""
import html
import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"

_spec = importlib.util.spec_from_file_location(
    "check_readability_w407", ROOT / "scripts" / "check_readability.py")
_cr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_cr)

LABS = ("case-study-taxonomy-lab", "case-study-readability-lab")
WRAP_CLASS = {"case-study-taxonomy-lab": "cst-table-wrap",
              "case-study-readability-lab": "csr-table-scroll"}
LEDE_CLASS = {"case-study-taxonomy-lab": "cst-lede",
              "case-study-readability-lab": "csr-lede"}

# The site .tw scroll law (style.css:405-434), transposed onto each lab's own
# wrapper/table selectors.
SCROLL_TOKENS = {
    "case-study-taxonomy-lab": (
        r"\.cst-table-wrap\s*\{[^}]*overflow-x:\s*auto",
        r"\.cst-table-wrap\s*\{[^}]*max-width:\s*100%",
        r"\.cst-table-wrap\s*\{[^}]*-webkit-overflow-scrolling:\s*touch",
        r"\.cst-table-wrap\s*\{[^}]*scrollbar-width:\s*thin",
        r"\.cst-table-wrap\s*\{[^}]*overscroll-behavior-x:\s*contain",
        r"\.cst-table-wrap:focus-visible\s*\{[^}]*outline:\s*2px",
        r"\.cst-table\s*\{[^}]*min-width:\s*min\(560px,\s*100%\)",
        r"\.cst-table\s*\{[^}]*min-width:\s*min\(480px,\s*100%\)",
        r"\.cst-table thead th\s*\{[^}]*position:\s*sticky",
    ),
    "case-study-readability-lab": (
        r"\.csr-table-scroll\s*\{[^}]*overflow-x:\s*auto",
        r"\.csr-table-scroll\s*\{[^}]*max-width:\s*100%",
        r"\.csr-table-scroll\s*\{[^}]*-webkit-overflow-scrolling:\s*touch",
        r"\.csr-table-scroll\s*\{[^}]*scrollbar-width:\s*thin",
        r"\.csr-table-scroll\s*\{[^}]*overscroll-behavior-x:\s*contain",
        r"\.csr-table-scroll:focus-visible\s*\{[^}]*outline:\s*2px",
        r"\.csr-table\s*\{[^}]*min-width:\s*min\(560px,\s*100%\)",
        r"\.csr-table\s*\{[^}]*min-width:\s*min\(480px,\s*100%\)",
        r"\.csr-table thead th\s*\{[^}]*position:\s*sticky",
    ),
}

LEDE_NEEDLES = {
    "case-study-taxonomy-lab": [
        "Bottom line:", "231-file", "2-page print budget",
        "SITE-AUDIT", "SYNTHETIC", "N = 95", "2026-12-24",
        "duplicate-ID", "reports/*.json", "CS 01",
    ],
    "case-study-readability-lab": [
        "Bottom line:", "4 live SITE-AUDIT", "1 SWEEP-AUDIT",
        "6 SYNTHETIC-FIXTURE", "123,435", "N = 104", "pii_paths = 0",
        "4,727", "210,602", "textContent", "scope=\"col\"", "formula-safe",
    ],
}


def _page(lab: str) -> str:
    return (SITE / f"{lab}.html").read_text(encoding="utf-8")


def _combined_css(lab: str) -> str:
    """The page's inline <style> blocks plus every locally-linked stylesheet."""
    text = _page(lab)
    css = "\n".join(re.findall(r"<style>(.*?)</style>", text, re.S))
    for href in re.findall(r'<link rel="stylesheet" href="([^"]+\.css)"', text):
        f = SITE / href
        if f.exists():
            css += "\n" + f.read_text(encoding="utf-8")
    return css


def _lede(lab: str) -> str:
    m = re.search(r'<p class="%s"[^>]*>(.*?)</p>' % LEDE_CLASS[lab],
                  _page(lab), re.S)
    assert m, f"{lab}: lede paragraph lost"
    return m.group(1)


def _text(fragment: str) -> str:
    return html.unescape(re.sub(r"\s+", " ",
                                re.sub(r"<[^>]+>", " ", fragment))).strip()


def _grade(fragment: str) -> float:
    ws = _cr.tokenize_words(_text(fragment))
    ss = _cr.split_sentences(_text(fragment)) or [fragment]
    syl = sum(_cr.count_syllables(w) for w in ws)
    assert ws and syl, "scorer saw no words — page text extraction broke"
    return _cr.flesch_kincaid_grade(len(ws), len(ss), syl)


def test_lab_scroll_css_law_parity():
    for lab in LABS:
        css = _combined_css(lab)
        for tok in SCROLL_TOKENS[lab]:
            assert re.search(tok, css), (lab, tok)


def test_scroll_wrappers_are_unique_named_regions():
    for lab in LABS:
        text = _page(lab)
        wrappers = re.findall(r'<div class="(?:%s|tw)"[^>]*>'
                              % WRAP_CLASS[lab], text)
        assert len(wrappers) >= 4, (lab, len(wrappers))
        names = []
        for w in wrappers:
            assert 'tabindex="0"' in w and 'role="region"' in w, (lab, w[:80])
            m = re.search(r'aria-label="([^"]+)"', w)
            assert m and m.group(1).startswith("Scrollable data table: "), \
                (lab, w[:80])
            names.append(m.group(1))
        assert len(names) == len(set(names)), (lab, "duplicate region names")


def test_generic_scroll_labels_are_gone():
    for lab in LABS:
        text = _page(lab)
        assert 'aria-label="Scrollable table"' not in text, lab
        assert 'aria-label="Table, scrollable"' not in text, lab
        assert 'aria-label="csr-table-scroll table, scrollable"' not in text, lab


def test_leads_open_with_bottom_line():
    for lab in LABS:
        assert _lede(lab).lstrip().startswith(
            "<strong>Bottom line:</strong>"), lab


def test_lede_needles_survive_the_rewrite():
    for lab in LABS:
        body = _text(_lede(lab))
        for n in LEDE_NEEDLES[lab]:
            assert n in body, (lab, n)


def test_lede_readability_gates():
    for lab in LABS:
        assert _grade(_lede(lab)) <= 12.0, lab
        for s in re.split(r"(?<=[.!?])\s+", _text(_lede(lab))):
            assert len(s.split()) <= 35, (lab, s[:80])


def test_w407_files_air_gap():
    # The four shipped site files only; this test module quotes the banned
    # tokens itself, so it cannot be its own subject.
    for f in ("site/case-study-taxonomy-lab.html",
              "site/case-study-taxonomy-lab.css",
              "site/case-study-readability-lab.html",
              "site/case-study-readability-lab.css"):
        t = (ROOT / f).read_text(encoding="utf-8")
        assert "ZWork" not in t and "Probate" not in t, f
        assert ".ts.net" not in t and "op://" not in t, f
        assert not re.search(r"\b192\.168\.\d", t) and \
            not re.search(r"\b10\.0\.\d", t), f
        for host in ("bowser", "mario", "luigi", "kingboo", "donkeykong"):
            assert not re.search(r"\b%s\b" % host, t, re.I), (f, host)
