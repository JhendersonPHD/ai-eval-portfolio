"""W853: short exec summaries carry Next: and Boundary: (case studies: W850).

dom-action-replay-validator, grounding-pareto-frontier and
live-search-eval-explainer previously ended at Next: with no stated scope
limit; each now states its Boundary in the exec block itself.
"""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
PAGES = [
    "dom-action-replay-validator.html",
    "grounding-pareto-frontier.html",
    "live-search-eval-explainer.html",
]


def _exec(page):
    html = (SITE / page).read_text(encoding="utf-8")
    i = html.find('<section class="exec-summary"')
    assert i >= 0, page
    return html[i:html.find("</section>", i)]


def test_short_exec_summaries_have_next_and_boundary():
    for page in PAGES:
        blk = _exec(page)
        assert "Next:" in blk, page
        assert "Boundary:" in blk, page


def test_boundary_precedes_next():
    for page in PAGES:
        blk = _exec(page)
        assert blk.index("Boundary:") < blk.index("Next:"), page
