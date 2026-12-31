"""W938: l3-portfolio/ai-eval-portfolio/site/agent-trajectory-lab.js timeline polish.

Row labels are truncated to 16 chars (ellipsis) so long id/kind cannot
overflow the leftPad gutter; aria-labels now carry the step position,
start/end offsets, width_pct and tokens; the SVG title counts the
filtered steps instead of hardcoding six; wide bars carry the duration
inside, narrow bars outside. Strict L2/L3 air-gap.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "site" / "agent-trajectory-lab.js"
DATA = ROOT / "site" / "agent-trajectory-lab-data.js"


def _js():
    return JS.read_text(encoding="utf-8")


def test_truncate_label_helper():
    js = _js()
    assert "function truncateLabel(text, max)" in js
    assert 'str.slice(0, max - 1) + "…"' in js
    assert "truncateLabel(st.id + \" \" + st.kind, 16)" in js


def test_aria_label_carries_position_offsets_and_share():
    js = _js()
    assert '"Step " + (i + 1) + " of " + filtered.length' in js
    assert 'starts " + starts[st.id] + " ms, ends "' in js
    assert '"% of timeline)"' in js
    assert '"aria-pressed": selected' in js


def test_svg_title_counts_filtered_steps():
    js = _js()
    assert '"Waterfall timeline chart of " + filtered.length' in js
    assert "of six sequential agent trajectory steps" not in js


def test_duration_inside_wide_bars_only():
    js = _js()
    assert "bw >= 48 ? x + bw - 6" in js
    assert '"text-anchor": bw >= 48 ? "end" : "start"' in js


def test_data_steps_have_fields_labels_depend_on():
    data = DATA.read_text(encoding="utf-8")
    for field in ('"duration_ms"', '"width_pct"', '"kind"', '"id"'):
        assert field in data
    # t2 is the longest bar (1200ms of 2880) -> inside-bar path exercised.
    assert '"id": "t2"' in data and '"duration_ms": 1200' in data


def test_air_gap_and_no_html_injection():
    js = _js()
    assert "GlassThorn" not in js and "192.168" not in js
    assert "innerHTML" not in js
    assert re.search(r"function renderTimeline\(\)", js)
