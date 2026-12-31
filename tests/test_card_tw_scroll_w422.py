import re
from pathlib import Path

CARD = Path(__file__).resolve().parents[1] / "site" / "recruiter-benchmark-card.html"


def test_card_tw_scrolls_horizontally_on_mobile():
    text = CARD.read_text(encoding="utf-8")
    m = re.search(r"\.bench-card \.tw\{([^}]*)\}", text)
    assert m, "card .tw rule missing"
    assert "overflow-x:auto" in m.group(1), ".tw must scroll horizontally on small screens"
    assert "-webkit-overflow-scrolling:touch" in m.group(1)
    assert "max-width:100%" in m.group(1)


def test_card_tw_div_is_keyboard_focusable_region():
    text = CARD.read_text(encoding="utf-8")
    m = re.search(r'<div class="tw"[^>]*>', text)
    assert m, "card .tw div missing"
    assert 'tabindex="0"' in m.group(0)
    assert 'role="region"' in m.group(0)
    assert "aria-label=" in m.group(0)
