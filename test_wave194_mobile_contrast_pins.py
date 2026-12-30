"""Wave 194 pins — 390px spacing + WCAG contrast on shared style.css (58 pages)."""
import re
from pathlib import Path

CSS = (Path(__file__).parent / "site" / "style.css").read_text(encoding="utf-8")

def _block(selector):
    m = re.search(re.escape(selector) + r"\{(.*?)\n\}", CSS, re.S)
    assert m, selector
    return m.group(1)

def _vars(block):
    return dict(re.findall(r"--([\w-]+):(#[0-9a-fA-F]{6})", block))

def _lum(h):
    c = [int(h[i:i+2], 16) / 255 for i in (1, 3, 5)]
    f = lambda x: x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])

def _cr(a, b):
    return (max(_lum(a), _lum(b)) + 0.05) / (min(_lum(a), _lum(b)) + 0.05)

def test_all_text_tokens_pass_4_5_on_both_themes():
    for sel in [":root", "[data-theme=light]"]:
        v = _vars(_block(sel))
        for fg in ["fg", "fg2", "muted", "dim", "accent", "ok", "warn"]:
            for bg in ["bg", "panel", "panel2"]:
                assert _cr(v[fg], v[bg]) >= 4.5, f"{sel} {fg} on {bg}: {_cr(v[fg], v[bg]):.2f}"

def test_skip_link_light_contrast():
    light = _block("[data-theme=light]")
    assert ".skip-link{color:#ffffff}" in light or "[data-theme=light] .skip-link{color:#ffffff}" in CSS
    assert _cr("#ffffff", _vars(light)["accent"]) >= 4.5
    assert _cr("#0b0d12", _vars(light)["accent"]) < 4.5  # the pre-fix fail

def test_390px_spacing_rules():
    m = re.search(r"@media \(max-width:480px\)\{(.*?)\n\}", CSS, re.S)
    assert m and ".wrap{padding:0 16px}" in m.group(1)
    assert ".nav .wrap{padding:0 12px;gap:8px}" in m.group(1)
    assert ".nav nav a{padding:8px 6px}" in m.group(1)
    assert ".tbtn" in CSS and "min-height:44px" in CSS  # touch targets preserved
