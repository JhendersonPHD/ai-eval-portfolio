"""Wave 440: accessible tier-comparison filter on eval-tier-cards.html.

Static contract tests (no browser needed): radio group, labelled search,
live status region, data-tier on every card, filter script behaviour
hooks, and hygiene (single h1, no external scripts, no consulting copy).
"""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

PAGE = Path(__file__).resolve().parents[1] / "site" / "eval-tier-cards.html"
HTML = PAGE.read_text(encoding="utf-8")


def _script_block() -> str:
    blocks = re.findall(r"<script>(.*?)</script>", HTML, re.S)
    assert len(blocks) == 1, f"expected one inline script, got {len(blocks)}"
    return blocks[0]


def test_filter_toolbar_is_accessible_radio_group():
    assert 'id="tc-filter-form"' in HTML
    assert "<fieldset>" in HTML and "<legend>Filter by tier</legend>" in HTML
    for value in ("all", "1", "2", "3"):
        assert f'name="tc-tier" value="{value}"' in HTML, value
    assert 'name="tc-tier" value="all" checked' in HTML
    assert '<label for="tc-search">Search card text</label>' in HTML
    assert 'id="tc-search"' in HTML and 'type="search"' in HTML
    assert 'id="tc-reset"' in HTML
    assert 'id="tc-filter-status"' in HTML
    assert 'role="status"' in HTML and 'aria-live="polite"' in HTML


def test_every_card_carries_filter_data_attributes():
    cards = re.findall(r'<article class="tc-card"[^>]*>', HTML)
    assert len(cards) == 3, cards
    expected = {
        "tc-smoke": ("1", "per-pr", "true"),
        "tc-production-ci": ("2", "pre-merge", "false"),
        "tc-continuous": ("3", "nightly", "false"),
    }
    for tag in cards:
        card_id = re.search(r'id="([^"]+)"', tag).group(1)
        tier, cadence, offline = expected[card_id]
        assert f'data-tier="{tier}"' in tag, tag
        assert f'data-cadence="{cadence}"' in tag, tag
        assert f'data-offline="{offline}"' in tag, tag
        assert 'aria-labelledby=' in tag


def test_filter_script_combines_tier_and_text_search():
    script = _script_block()
    assert 'querySelectorAll(".tc-card[data-tier]")' in script
    assert 'card.getAttribute("data-tier")' in script
    assert "card.textContent.toLowerCase()" in script
    assert "card.hidden = !show" in script
    assert 'status.textContent = "Showing "' in script
    assert 'addEventListener("change", applyFilter)' in script
    assert 'addEventListener("input", applyFilter)' in script
    assert 'addEventListener("click"' in script  # reset
    # Script must live inside <body>, before </body>.
    assert HTML.index("<script>") < HTML.index("</body>")
    assert HTML.index("</script>") < HTML.index("</body>")


def test_filter_script_is_valid_javascript():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not on PATH")
    proc = subprocess.run(
        [node, "--check", "-"], input=_script_block(), capture_output=True, text=True
    )
    assert proc.returncode == 0, proc.stderr


def test_page_hygiene_single_h1_no_cdns_no_consulting():
    assert len(re.findall(r"<h1[ >]", HTML)) == 1
    assert "consulting" not in HTML.lower()
    assert "GlassThorn" not in HTML
    assert not re.search(r'<script[^>]+src=', HTML)
    assert not re.search(r'<link[^>]+rel="stylesheet"[^>]+href="https?://', HTML)
    assert 'class="tc-card[hidden]"' not in HTML  # CSS rule, not a class
    assert ".tc-card[hidden] { display: none !important; }" in HTML
    assert ".tc-filter" in HTML and "@media print" in HTML
