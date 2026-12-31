"""W936: safety-lab chip filters announce selection via status regions.

Chip clicks already synced aria-pressed and re-rendered the detail
(aria-live). They never named the selection in the panel's role=status
region, so a keyboard user heard the detail change but not which filter
was active. Each handler now calls setStatus before re-rendering, and
focus stays on the clicked chip (chips are created once, not re-built).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "site/agent-safety-lab.js").read_text(encoding="utf-8")
HTML = (ROOT / "site/agent-safety-lab.html").read_text(encoding="utf-8")


def test_each_chip_group_announces_selection():
    assert 'setStatus("sf-status", "Showing checkpoint " + state.sfSelected + ".")' in JS
    assert 'setStatus("as-status", "Showing category " + state.asCategory + ".")' in JS
    assert 'setStatus("cua-status", "Model filter: " + state.cuaModel' in JS


def test_status_announcement_precedes_rerender():
    for status, render in [
        ('setStatus("sf-status"', "renderSafetyFrontier();"),
        ('setStatus("as-status"', "renderAttackSurface();"),
        ('setStatus("cua-status"', "renderCuaExplorer();"),
    ]:
        at = JS.index(status)
        assert JS.index(render, at) > at, status


def test_status_regions_are_live():
    for sid in ("sf-status", "as-status", "cua-status"):
        assert f'id="{sid}" role="status" aria-live="polite"' in HTML, sid


def test_chips_keep_aria_pressed_sync_and_focus_visible_css():
    assert JS.count('setPressedGroup("[data-') >= 3
    css = (ROOT / "site/agent-safety-lab.css").read_text(encoding="utf-8")
    assert "button:focus-visible" in css and "outline: 2px solid var(--asl-cy)" in css
