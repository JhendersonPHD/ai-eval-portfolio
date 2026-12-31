"""W1550: the OSS status matrix is a keyboard-reachable labelled scroll region.

check_all_tables_scroll (W894) scans site-wide and was DRIFT-red on exactly
one page after the W1549 clamp: site/oss-tools/status.html wrapped its 16-column
Verification Matrix in <div class="table-wrap"> but the tag carried only the
class — no tabindex="0", no role="region", no aria-label — so a mobile user
could not focus (and therefore could not keyboard-scroll) the 640px min-width
table the gate exists to protect. A CSS-only clamp does not satisfy the law.
This test pins the fix at file level so a future regeneration of the status
page cannot silently drop the attributes: the gate helper must return no
issues for the real page, and because the region is focusable the page's own
inline stylesheet must carry a visible focus indicator (the W449 keyboard law:
a focusable region with no :focus-visible outline is a trap for a different
input modality).
"""
import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "site" / "oss-tools" / "status.html"
_spec = importlib.util.spec_from_file_location(
    "check_all_tables_scroll_w1550", ROOT / "scripts" / "check_all_tables_scroll.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def _text():
    return PAGE.read_text(encoding="utf-8")


def test_page_has_exactly_the_one_wrapped_table():
    text = _text()
    assert text.count("<table>") == 1
    assert re.search(r'<div class="table-wrap"[^>]*>\s*<table>', text), \
        "the matrix table must sit directly inside its scroll wrapper"


def test_scroll_region_attributes_present():
    m = re.search(r"<div class=\"table-wrap\"[^>]*>", _text())
    attrs = m.group(0)
    assert 'tabindex="0"' in attrs
    assert 'role="region"' in attrs
    label = re.search(r'aria-label="([^"]+)"', attrs)
    assert label and "scroll" in label.group(1).lower()


def test_gate_helper_accepts_the_real_page():
    assert mod.issues_for(_text(), "oss-tools/status.html") == []


def test_focusable_region_has_visible_focus_style():
    # the page ships no style.css link; its inline block must define the ring
    style = _text().split("<style>")[1].split("</style>")[0]
    assert re.search(r"\.table-wrap:focus-visible\s*\{[^}]*outline\s*:", style)


def test_gate_fails_if_the_region_attrs_are_dropped():
    # the pin must be load-bearing: strip the attributes and the gate must re-drift
    stripped = _text().replace(
        ' class="table-wrap" tabindex="0" role="region" aria-label="Verification matrix, scrollable"',
        ' class="table-wrap"', 1)
    assert mod.issues_for(stripped, "oss-tools/status.html") != []
