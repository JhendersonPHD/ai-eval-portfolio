"""Wave 394 — readability polish: five-move exec summaries on the three
thinnest site pages + dom-action mobile scroll parity.

architecture (60w), videos (67w) and dom-action-replay-validator (68w)
carried only a lead + a Next line; every other flagship page got the
W1370 five-move treatment. Each section must now show What / Evidence /
So what / Boundary / Next, stay inside the 300-word budget, keep the
needles sibling waves pin (W843/W817/W847/W215), and stay air-gapped.
dom-action-replay-validator's inline .tw rule also lacked the sticky
thead / overscroll containment its sibling inline pages carry.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
MOVES = ["<strong>What:</strong>", "<strong>Evidence:</strong>",
         "<strong>So what:</strong>", "<strong>Boundary:</strong>",
         "<strong>Next:</strong>"]

TARGETS = {
    "architecture.html": ("In one sentence", "eight production AI systems",
                          "re-runnable artifact"),
    "videos.html": ("47", "24 thirty-second", "22 twelve-second"),
    "dom-action-replay-validator.html": ("9 steps", "9 defects",
                                         "synthetic-replay-001"),
}


def _section(name: str) -> str:
    html = (SITE / name).read_text(encoding="utf-8")
    m = re.search(r'<section[^>]*class="exec-summary".*?</section>', html, re.S)
    assert m, name
    return m.group(0)


def test_three_thinnest_sections_carry_five_moves():
    for name in TARGETS:
        block = _section(name)
        for label in MOVES:
            assert label in block, (name, label)


def test_sections_stay_in_word_budget():
    for name in TARGETS:
        words = re.sub(r"<[^>]+>", " ", _section(name)).split()
        assert len(words) <= 300, (name, len(words))


def test_sibling_needles_survive_the_rewrite():
    for name, needles in TARGETS.items():
        block = _section(name)
        for needle in needles:
            assert needle in block, (name, needle)


def test_every_section_keeps_a_reproducible_next_link():
    for name in TARGETS:
        block = _section(name)
        assert 'href="eval-reproduction-guide.html"' in block or 'href="#' in block, name
        assert "192.168" not in block and "ZWork" not in block, name


def test_dom_page_tw_rule_matches_sibling_inline_pages():
    css = (SITE / "dom-action-replay-validator.html").read_text(encoding="utf-8")
    css = css.split("<style>", 1)[1].split("</style>", 1)[0]
    rule = re.search(r"\.tw\{([^}]*)\}", css)
    assert rule, ".tw rule missing"
    tw = rule.group(1)
    for prop in ("overflow-x:auto", "overscroll-behavior-x:contain",
                 "scrollbar-width:thin"):
        assert prop in tw, prop
    assert ".tw thead th{position:sticky;top:0" in css
    assert ".tw table{min-width:min(480px,100%)}" in css  # W404 clamp
    assert ".tw:focus-visible" in css


def test_sections_air_gap():
    for name in TARGETS:
        block = _section(name)
        assert "GlassThorn" not in block, name
        assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", block), name
