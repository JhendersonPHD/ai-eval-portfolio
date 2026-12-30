"""Wave 318: .toc styling + grounding SVG focus/aria."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "site/style.css").read_text()
HTML = (ROOT / "site/grounding-pareto-frontier.html").read_text()

def test_toc_has_panel_chrome_and_fg2_contrast_text():
    assert ".toc{background:var(--panel)" in CSS
    assert ".toc a{color:var(--fg2)" in CSS
    assert ".toc-heading" in CSS

def test_toc_focus_ring_has_halo_and_panel_bg():
    m = re.search(r"\.toc a:focus-visible\{([^}]*)\}", CSS)
    assert m and "outline:2px solid var(--accent)" in m.group(1)
    assert "box-shadow:0 0 0 5px" in m.group(1)
    assert "background:var(--panel2)" in m.group(1)

def test_toc_mobile_links_are_44px_touch_targets():
    mobile = CSS.split("@media (max-width:640px)", 1)[1]
    assert ".toc a{display:flex" in mobile and "min-height:44px" in mobile

def test_grounding_svg_focus_visible_distinct_from_hover():
    assert "circle:focus-visible { stroke: var(--acc); stroke-width: 3.5;" in HTML
    assert "circle:focus, circle:hover" in HTML

def test_grounding_svg_and_points_carry_aria_labels():
    assert re.search(r'<svg[^>]*role="img"[^>]*aria-label="[^"]+"', HTML)
    circles = re.findall(r"<circle[^>]*>", HTML)
    assert circles and all('aria-label=' in c and 'tabindex="0"' in c for c in circles)

def test_no_nested_tw_wrappers_in_grounding_page():
    assert HTML.count('<div class="tw"') == HTML.count('class="tw"')
    assert not re.search(r'class="tw"[^>]*>\s*<div class="tw"', HTML)
