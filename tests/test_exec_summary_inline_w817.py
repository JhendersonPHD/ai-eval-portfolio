"""W817: exec-summary lead on the 3 inline-style pages (no style.css).

Each page must carry a self-styled .exec-summary section placed after the
h1/intro, with an evidence-first lead (digit in first paragraph) and
bullets, stay L2/L3 air-gapped, and keep its .tw mobile-scroll rule.
"""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
PAGES = {
    "grounding-pareto-frontier.html": ["6 synthetic", "400 trials", "310 ms", "47%"],
    "live-search-eval-explainer.html": ["4 numbers", "accuracy", "pass@k", "2026-12-29"],
    "dom-action-replay-validator.html": ["9 steps", "9 defects", "synthetic-replay-001"],
}


def _section(html):
    m = re.search(r'<section class="exec-summary".*?</section>', html, re.S)
    assert m, "no exec-summary section"
    return m.group(0)


def test_inline_pages_have_evidence_first_exec_summary():
    for name, needles in PAGES.items():
        html = (SITE / name).read_text(encoding="utf-8")
        assert 'href="style.css"' not in html, name  # inline-style page
        sec = _section(html)
        lead = re.search(r"</h2>\s*<p>(.*?)</p>", sec, re.S).group(1)
        assert re.search(r"\d", lead), (name, lead)  # evidence-first lead
        assert "<ul>" in sec and sec.count("<li>") >= 3, name
        for needle in needles:
            assert needle in sec, (name, needle)
        # section must precede the first <h2> body section, not trail it
        assert html.index('<section class="exec-summary"') < html.index("</section>") + 1
        assert html.index('<section class="exec-summary"') < html.index("<h2", html.index("</h1>"))


def test_inline_pages_self_style_exec_summary_and_tw_scroll():
    for name in PAGES:
        html = (SITE / name).read_text(encoding="utf-8")
        style = html.split("<style>", 1)[1].split("</style>", 1)[0]
        assert ".exec-summary{" in style, name
        assert "@media (max-width:640px)" in style, name
        assert ".tw{" in style and "overflow-x:auto" in style, name


def test_inline_pages_air_gap():
    for name in PAGES:
        html = (SITE / name).read_text(encoding="utf-8")
        assert "ZWork" not in html and "Probate" not in html, name
        assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", html), name
