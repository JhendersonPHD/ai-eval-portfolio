"""W1566 (et1): mobile exec-summary container surface.

Distinct from W1563 (first-of-type paragraph surface, all widths)
and W342 (accent rail). Pins: the <=640px container rule is appended
after the W1563 block, targets .exec-summary itself (not a child),
and no site/audit*.html pages are recreated.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "site/style.css").read_text()
W1566 = "/* Wave 1566 (et1)"


def test_w1566_block_appended_last():
    assert W1566 in CSS
    assert CSS.rindex(W1566) > CSS.rindex("/* Wave 1563 (et1)")


def test_mobile_container_surface_only():
    block = CSS[CSS.rindex(W1566):]
    assert "@media (max-width:640px){" in block
    assert ".exec-summary{background:var(--panel2);border:1px solid var(--line2);border-radius:10px;padding:12px 14px;margin:0 0 16px}" in block
    # container, not a child selector
    assert ".exec-summary>" not in block and ".exec-summary " not in block


def test_no_audit_pages_recreated():
    assert not list((ROOT / "site").glob("audit*.html"))
