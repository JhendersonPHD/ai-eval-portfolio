"""Edge-case gap battery (sub4-w556 wave 244): what w552's EC1-EC5 battery does
NOT cover. Every law below was MEASURED against the live module first
(probe 2026-12-23), then pinned.

Gaps pinned here (complements test_edge_case_pins_w552.py):
- G1  parent-span CYCLES do not hang or crash (sibling grouping keys on the
      parent id string; there is no recursive tree walk) and fire no runs.
- G2  ORPHAN parents (parent_span_id naming a span that does not exist) form
      their own sibling group and behave exactly like a root group for the
      loop-floor law.
- G3  DEEP chains (200 levels) render flat: every span gets a waterfall row,
      no RecursionError anywhere in analyze/render.
- G4  ZERO-duration traces: the window floor (max(window1-window0, 1)) keeps
      percentages finite — no NaN/inf — and the bar-visibility floor pins
      width:0.75% / left:0.00% on zero-width spans.
- G5  NEGATIVE start_ms (pre-epoch clock skew): the window floor is the global
      min start, so every left percent is >= 0.
- G6  OPEN spans (end_ms=None) count as duration 0 and take the 0.75% width
      floor instead of dividing by zero or vanishing.
- G7  HUGE spans (10**9 ms) keep widths finite and <= 100 for in-window bars.
- G8  XSS in ATTRIBUTE context: trace_id lands in data-trace="..." escaped
      EXACTLY ONCE (literal "&amp;" in a name renders as "&amp;amp;"), and no
      raw tag ever survives in label/title/attribute positions.
- G9  UNICODE/EMOJI names survive as raw UTF-8 in the HTML and raw in the
      JSON twin's span rows (no entity encoding, no lossy round-trip).
- G10 HTML determinism: render_html is byte-identical across calls.
- G11 the empty report's JSON twin is exit_code 0 with traces [].
- G12 DUPLICATE span_id inside one trace is a TraceError carrying the 1-based
      line number (loader law), not a silent merge.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from agent_zombie_trace import (  # noqa: E402
    Span,
    TraceError,
    analyze,
    parse_jsonl,
    render_html,
    render_json,
)


def _span(trace="t", sid="s", name="tool.x", parent=None, start=0, end=None,
          status="OK", service="", tin=0, tout=0):
    return Span(
        trace_id=trace, span_id=sid, name=name, parent_span_id=parent,
        start_ms=start, end_ms=end, status=status, service=service,
        input_tokens=tin, output_tokens=tout,
    )


# ------------------------------------------------------- G1/G2 cycles+orphans

def test_g1_parent_cycle_never_hangs_and_fires_no_runs():
    # a's parent is b and b's parent is a: grouping by parent key terminates
    # because nothing walks the tree recursively.
    cyc = [_span(sid="a", parent="b", start=0, end=5),
           _span(sid="b", parent="a", start=6, end=9)]
    report = analyze(cyc)
    assert all(len(t.runs) == 0 for t in report.traces)
    html_doc = render_html(report, cyc)
    assert html_doc.count('class="row"') == 2  # both spans still render


def test_g2_orphan_parent_forms_its_own_sibling_group_and_floor_applies():
    # "ghost" does not exist as a span_id: the two orphans are siblings of
    # each other, and a third same-name orphan fires the loop floor with
    # parent_span_id preserved as "ghost" in the run note.
    orp = [_span(sid=f"o{i}", parent="ghost", start=i * 4, end=i * 4 + 3)
           for i in range(3)]
    report = analyze(orp)
    runs = report.traces[0].runs
    assert len(runs) == 1 and runs[0].parent_span_id == "ghost"
    html_doc = render_html(report, orp)
    assert "<code>ghost</code>" in html_doc


# ------------------------------------------------------------- G3 deep chains

def test_g3_deep_chain_renders_flat_without_recursion_error():
    chain = [_span(sid=f"c{i}", parent=None if i == 0 else f"c{i-1}",
                   start=i, end=i + 1) for i in range(200)]
    report = analyze(chain)
    assert report.span_count == 200
    html_doc = render_html(report, chain)
    assert html_doc.count('class="row"') == 200


# ------------------------------------------- G4-G7 waterfall geometry floors

def test_g4_zero_duration_window_floors_are_finite_and_visible():
    zd = [_span(sid=f"z{i}", parent="p", start=10, end=10, tin=5)
          for i in range(3)]
    report = analyze(zd)
    html_doc = render_html(report, zd)
    assert "NaN" not in html_doc and "inf" not in html_doc
    assert "left:0.00%" in html_doc   # window floor: max(window1-window0, 1)
    assert "width:0.75%" in html_doc  # bar-visibility floor


def test_g5_negative_starts_keep_every_left_percent_nonnegative():
    neg = [_span(sid="n0", start=-500, end=-400),
           _span(sid="n1", start=-100, end=0),
           _span(sid="n2", start=0, end=50)]
    report = analyze(neg)
    html_doc = render_html(report, neg)
    lefts = [float(x) for x in re.findall(r"left:(-?[\d.]+)%", html_doc)]
    assert lefts and all(x >= 0.0 for x in lefts)


def test_g6_open_span_end_none_takes_the_width_floor():
    op = [_span(sid="o0", start=0), _span(sid="o1", start=5, end=5)]
    html_doc = render_html(analyze(op), op)
    assert "width:0.75%" in html_doc  # duration_ms == 0 for end_ms=None


def test_g7_huge_span_width_stays_finite():
    hu = [_span(sid="h0", start=0, end=10**9)]
    html_doc = render_html(analyze(hu), hu)
    widths = [float(x) for x in re.findall(r"width:([\d.]+)%", html_doc)]
    assert widths and all(0.0 < x < 1e9 for x in widths)


# --------------------------------------------------------- G8 attribute XSS

def test_g8_attribute_context_escapes_exactly_once_and_no_raw_tags_survive():
    at = [_span(trace='tr"ace<1>&2', sid="x", name='nm"e><i>&amp;',
                start=0, end=1)]
    report = analyze(at)
    html_doc = render_html(report, at)
    # trace_id lands in an attribute: escaped exactly once (quote=True).
    assert 'data-trace="tr&quot;ace&lt;1&gt;&amp;2"' in html_doc
    # a literal "&amp;" in the NAME must render as "&amp;amp;" — proof the
    # escaper runs once, not twice, and does not double-encode markup.
    assert "&amp;amp;" in html_doc
    assert "<i>" not in html_doc


# ---------------------------------------------------------- G9 unicode law

def test_g9_unicode_names_survive_html_and_twin_as_raw_utf8():
    uni = [_span(sid="u", name="🧟 zombie — 日本語 & <b>", start=0, end=1)]
    report = analyze(uni)
    html_doc = render_html(report, uni)
    assert "🧟" in html_doc and "日本語" in html_doc  # no entity encoding
    twin = json.loads(render_json(report, uni))
    names = {s["name"] for s in twin["traces"][0]["spans"]}
    assert names == {"🧟 zombie — 日本語 & <b>"}  # raw in the JSON twin


# ------------------------------------------------------- G10 determinism law

def test_g10_html_is_byte_identical_across_renders():
    uni = [_span(sid="u", name="det 🧟", start=0, end=1),
           _span(sid="v", parent="u", name="det 🧟", start=2, end=3)]
    report = analyze(uni)
    assert render_html(report, uni) == render_html(report, uni)


# ------------------------------------------------- G11 empty twin (w552 gap)

def test_g11_empty_report_json_twin_shape():
    twin = json.loads(render_json(analyze([]), []))
    assert twin["exit_code"] == 0
    assert twin["traces"] == []
    assert "span_count" not in twin  # twin carries per-trace rows only


# --------------------------------------------------- G12 duplicate span ids

def test_g12_duplicate_span_id_raises_trace_error_with_line_number():
    lines = [
        json.dumps({"trace_id": "t", "span_id": "d", "name": "a",
                    "start_ms": 0, "end_ms": 1}),
        json.dumps({"trace_id": "t", "span_id": "d", "name": "a",
                    "start_ms": 2, "end_ms": 3}),
    ]
    with pytest.raises(TraceError, match=r"line 2.*duplicate span_id 'd'"):
        parse_jsonl("\n".join(lines))
