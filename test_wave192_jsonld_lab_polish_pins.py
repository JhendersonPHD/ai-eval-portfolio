"""Wave 192 pins — JSON-LD lab preview cards + validation summary."""
from pathlib import Path

SITE = Path(__file__).parent / "site"
HTML = (SITE / "jsonld-social-schema-lab.html").read_text(encoding="utf-8")
JS = (SITE / "jsonld-social-schema-lab.js").read_text(encoding="utf-8")
CSS = (SITE / "jsonld-social-schema-lab.css").read_text(encoding="utf-8")

def test_validation_summary_in_all_four_panels():
    for lab in ("ld", "sm", "aa", "cli"):
        assert f'id="{lab}-validation-summary"' in HTML, lab
        assert f'setValidationSummary("{lab}-validation-summary"' in JS, lab
    assert "Validation:" in JS and "filtered" in JS

def test_kpi_cards_carry_tone_and_accessible_label():
    assert '"aria-label": it.label + ": " + it.value' in JS
    assert 'card.setAttribute("data-tone", it.tone)' in JS
    for tone in ("em", "cy", "am", "rd", "pu"):
        assert f'.jss-kpi[data-tone="{tone}"]' in CSS, tone
    assert ".jss-validation-summary" in CSS

def test_cli_preview_cards_category_and_copy_labels():
    assert '"data-category": s.category' in JS
    assert '"Copy command for " + s.name' in JS
    assert ".jss-cli-card:hover" in CSS and ".jss-cli-card:focus-within" in CSS
    assert ".jss-cli-card[data-category]" in CSS
    assert "break-inside: avoid" in CSS.split("@media print", 1)[1]
