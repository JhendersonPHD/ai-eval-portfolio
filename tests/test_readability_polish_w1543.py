"""Wave 1543: mobile table scroll covers classed tables; exec-summary clarity pins."""
from pathlib import Path

CSS = (Path(__file__).parent.parent / "site" / "style.css").read_text()


def test_mobile_scroll_covers_unwrapped_classed_tables():
    # 11 classed tables site-wide had no .tw wrapper (pm-compact x5, h3sl-drift x2, ...)
    for cls in ("table.pm-table", "table.oc-table", "table.cs-table",
                "table.ems-table", "table.h3sl-drift", "table.slf-print-table",
                "table.ddt-print-table"):
        assert cls in CSS, cls
    assert "table:not([class])" in CSS
    assert "@media (max-width: 720px)" in CSS
    assert "overflow-x:auto" in CSS and "overscroll-behavior-x:contain" in CSS


def test_exec_summary_clarity_invariants():
    assert ".exec-summary{max-width:68ch}" in CSS
    assert ".exec-summary>p:first-of-type{font-size:16.5px;line-height:1.6" in CSS
    assert ".exec-summary{border-left:3px solid var(--accent);padding-left:16px}" in CSS
    assert ".exec-summary code{overflow-wrap:anywhere}" in CSS
