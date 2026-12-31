"""W940: five pages still had So what before Boundary (W906 drift).

dom-action-replay-validator, grounding-pareto-frontier,
judge-prompt-variant-comparison, live-search-eval-explainer and
multimodal-judge-comparison now use the canonical order
Bottom line -> What -> Evidence -> Boundary -> So what -> Next,
with every number/token preserved verbatim.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
SECTION_RE = re.compile(
    r'<section[^>]*class="[^"]*exec-summary[^"]*"[^>]*>(.*?)</section>', re.S)

PAGES = {
    "dom-action-replay-validator.html": ["9 defects", "one synthetic trace"],
    "grounding-pareto-frontier.html": ["310 ms", "47%", "400 trials"],
    "judge-prompt-variant-comparison.html": ["12-18", "0.969 vs 0.674", "50 inputs"],
    "live-search-eval-explainer.html": ["accuracy, pass@k, contamination, and uncertainty"],
    "multimodal-judge-comparison.html": ["0.984", "0.012", "+0.04", "8 anchor sheets"],
}


def _exec(page):
    text = (SITE / page).read_text(encoding="utf-8")
    m = SECTION_RE.search(text)
    assert m, page
    return m.group(1)


def test_boundary_before_so_what_on_five_pages():
    for page in PAGES:
        body = _exec(page)
        assert body.find("Boundary:") < body.find("So what:"), page
        assert body.find("Evidence:") < body.find("Boundary:"), page
        assert body.find("So what:") < body.find("Next:"), page


def test_numbers_preserved_verbatim():
    for page, tokens in PAGES.items():
        body = _exec(page)
        for token in tokens:
            assert token in body, (page, token)


def test_air_gap():
    for page in PAGES:
        body = _exec(page)
        assert "GlassThorn" not in body and "192.168" not in body, page
