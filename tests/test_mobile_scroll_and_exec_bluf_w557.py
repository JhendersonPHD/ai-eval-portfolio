"""W557: mobile table-scroll parity for benchmark-repro-oss-lab.html plus the
Bottom-line lead on the two flagship explainers.

Defect A: benchmark-repro-oss-lab.html ships two class="tw" scroll wrappers
(lines 467/491, tabindex/role already correct) but its stylesheet — which the
W404 clamp sweep and W554 parity sweep both missed — carried only
`.tw{overflow-x:auto;max-width:100%}`. A phone got no contained overscroll, no
sticky header, no focus ring and no column-meaning-preserved width clamp.
Grounding: Chrome modern-web-guidance responsive tables + MDN
overscroll-behavior + the NN/g / Willison mobile-table standard already cited
by W554: overflow-x wrapper + sticky header + visible affordance + focus ring.

Defect B: grounding-pareto-frontier.html and live-search-eval-explainer.html
led their exec-summaries with method prose ("6 synthetic grounding configs
were measured...", "This page breaks down..."), so a recruiter scanning on a
phone met the setup before the finding. Both now lead with a plain-English
"Bottom line:" paragraph; W550's FK<=9.0 win and every w397/w550/w261 needle
are preserved by construction and re-pinned here."""
import html
import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"

_spec = importlib.util.spec_from_file_location(
    "check_readability_w557", ROOT / "scripts" / "check_readability.py")
_cr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_cr)

def _grade(text: str) -> float:
    ws = _cr.tokenize_words(text)
    ss = _cr.split_sentences(text) or [text]
    syl = sum(_cr.count_syllables(w) for w in ws)
    assert ws and syl, "scorer saw no words — page text extraction broke"
    return _cr.flesch_kincaid_grade(len(ws), len(ss), syl)


TW_TOKENS = (
    r"\.tw\s*\{[^}]*overflow-x:\s*auto",
    r"\.tw\s*\{[^}]*-webkit-overflow-scrolling:\s*touch",
    r"\.tw\s*\{[^}]*overscroll-behavior-x:\s*contain",
    r"\.tw\s*\{[^}]*scrollbar-width:\s*thin",
    r"\.tw table\s*\{[^}]*min-width:\s*min\(480px,\s*100%\)",
    r"\.tw thead th\s*\{[^}]*position:\s*sticky",
    r"\.tw:focus-visible\s*\{[^}]*outline:\s*2px",
)

BLUF_PAGES = ("grounding-pareto-frontier.html", "live-search-eval-explainer.html")

NEEDLES = {
    "grounding-pareto-frontier.html": [
        "6 synthetic", "400 trials", "310 ms", "47%",
        "3 sit on the Pareto", "Bottom line:",
    ],
    "live-search-eval-explainer.html": [
        "4 numbers", "accuracy", "pass@k", "2026-12-29", "zero-CDN",
        "accuracy, pass@k, contamination, and uncertainty", "lucky run",
        "Bottom line:",
    ],
}
LABELS = ["<strong>What:</strong>", "<strong>Evidence:</strong>",
          "<strong>So what:</strong>", "<strong>Boundary:</strong>",
          "<strong>Next:</strong>"]


def _combined_css(page: str) -> str:
    """The page's inline <style> blocks plus every locally-linked stylesheet."""
    text = (SITE / page).read_text(encoding="utf-8")
    css = "\n".join(re.findall(r"<style>(.*?)</style>", text, re.S))
    for href in re.findall(r'<link rel="stylesheet" href="([^"]+\.css)"', text):
        f = SITE / href
        if f.exists():
            css += "\n" + f.read_text(encoding="utf-8")
    return css


def _exec(page: str) -> str:
    m = re.search(r'<section class="exec-summary".*?</section>',
                  (SITE / page).read_text(encoding="utf-8"), re.S)
    assert m, f"{page}: exec-summary block lost"
    return m.group(0)


def _exec_text(page: str) -> str:
    return html.unescape(re.sub(r"\s+", " ",
                                re.sub(r"<[^>]+>", " ", _exec(page))))


def test_lab_page_style_tw_wrappers_parity():
    css = _combined_css("benchmark-repro-oss-lab.html")
    for tok in TW_TOKENS:
        assert re.search(tok, css), tok
    # desktop clamp present too (560px pairs the 480px mobile clamp)
    assert re.search(r"\.tw table\s*\{[^}]*min-width:\s*min\(560px,\s*100%\)", css)


def test_lab_page_wrappers_are_focusable_regions():
    text = (SITE / "benchmark-repro-oss-lab.html").read_text(encoding="utf-8")
    wrappers = re.findall(r'<div class="tw"[^>]*>', text)
    assert len(wrappers) >= 2
    for w in wrappers:
        assert 'tabindex="0"' in w and 'role="region"' in w, w[:70]


def test_bluf_leads_the_flagship_pages():
    for page in BLUF_PAGES:
        assert re.search(r"</h2>\s*<p><strong>Bottom line:</strong>", _exec(page)), \
            f"{page}: exec-summary does not lead with Bottom line"


def test_bluf_keeps_labels_budget_and_needles():
    for page, ns in NEEDLES.items():
        block = _exec(page)
        text = _exec_text(page)
        pos = -1
        for label in LABELS:
            at = block.find(label)
            assert at > pos, (page, label)
            pos = at
        assert len(text.split()) <= 300, (page, len(text.split()))
        for n in ns:
            assert n in text, (page, n)


def test_bluf_pages_hold_readability_gates():
    # W550 pinned FK <= 9.0 on the h2-stripped exec text; the BLUF rewrite
    # must not regress it, and every exec sentence stays under the site cap.
    for page in BLUF_PAGES:
        block = _exec(page)
        body = re.sub(r"<h2[^>]*>.*?</h2>", " ", block, flags=re.S)
        text = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))).strip()
        grade = _grade(_cr.clean_text(text))
        assert grade <= 9.0, (page, grade)
        full = _exec_text(page)
        for s in re.split(r"(?<=[.!?])\s+", full):
            assert len(s.split()) <= 35, (page, s)


def test_w557_files_air_gap():
    for f in ("site/benchmark-repro-oss-lab.css",
              "site/benchmark-repro-oss-lab.html",
              "site/grounding-pareto-frontier.html",
              "site/live-search-eval-explainer.html"):
        t = (ROOT / f).read_text(encoding="utf-8")
        assert "ZWork" not in t and "Probate" not in t, f
        assert ".ts.net" not in t and "op://" not in t, f
        assert not re.search(r"\b192\.168\.\d", t) and not re.search(r"\b10\.0\.\d", t), f
