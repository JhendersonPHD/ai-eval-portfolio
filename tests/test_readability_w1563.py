"""W1563 (et1): tablet-band bare-table scroll + Bottom-line surface.

Distinct from wt4_cua_grounding_v2 base spec and W397 (:has direct-child
only). Pins: the 641-900px bare-table rule exists after the W410 block
(appended last, cascade wins), excludes every scroll wrapper, gives a
sticky thead, and the Bottom-line paragraph gets a panel2 surface.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "site/style.css").read_text()

BAND = "@media (min-width:641px) and (max-width:900px){"
W1563 = "/* Wave 1563 (et1)"


def test_w1563_block_appended_last():
    assert W1563 in CSS
    assert CSS.rindex(W1563) > CSS.rindex(".exec-summary p.exec-next")
    assert CSS.rindex(W1563) > CSS.rindex("Wave 397: body{overflow-x:hidden}")  # after the W397 band rule


def test_tablet_bare_table_scrolls_with_sticky_thead():
    block = CSS[CSS.rindex(W1563):]
    assert "main table:not(.tw table)" in block
    assert "display:block;overflow-x:auto" in block
    assert "thead th{position:sticky;top:0" in block
    for wrapper in (".oc-wrap", ".ck-table-wrap", ".ar-scroll", ".ocm-wrap",
                    ".rifpm-wrap", '[class$="-table-scroll"]', '[class$="-table-wrap"]'):
        assert f":not({wrapper} table)" in block, wrapper


def test_bottom_line_gets_verdict_surface():
    assert ".exec-summary>p:first-of-type{background:var(--panel2);border-radius:8px;padding:10px 12px}" in CSS
    # lead size from W1491/W407 must survive (not overridden by surface rule)
    assert ".exec-summary>p:first-of-type{font-size:16.5px" in CSS


def test_no_audit_pages_recreated():
    assert not list((ROOT / "site").glob("audit*.html"))
