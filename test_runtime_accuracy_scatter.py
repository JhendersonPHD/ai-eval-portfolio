"""Wave-91 behavior tests for tools/runtime_accuracy_scatter.py.

Convention per w294/w300/w317: root-level test file, importlib unique-spec,
tmp_path fixtures only, no live-census pin (anti-busywork gate).
Laws pinned: dominance Pareto law (latency<= & pass>= with one strict); tie
duplicates both stay on frontier; record validation incl. the [0,100]
range law (rc 1); dark-theme law (#101418 bg, #e5e7eb text, #4ade80
frontier, #94a3b8 dominated); accessibility law (root <title>, role="img",
aria-label, per-point <title> "NAME: L ms, P% pass"); axis law (5 x-ticks +
5 y-ticks class="tick", x-block first, ascending labels, axis titles);
coordinate order law (cx ascending with latency, cy inverted with pass
rate); pareto-line law (polyline class="frontier", latency-ascending point
order, drawn after circles, muted before accent); viewBox/width/height +
overrides; determinism (byte-identical); rc 0/1/2 laws; --json payload;
XML escaping (ET.fromstring parses).
"""
from __future__ import annotations

import importlib.util
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "runtime_accuracy_scatter", HERE / "tools" / "runtime_accuracy_scatter.py")
ras = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(ras)

FIXTURE = {"models": [
    {"model": "epsilon", "latency_ms": 95, "pass_rate_pct": 40},
    {"model": "alpha", "latency_ms": 120, "pass_rate_pct": 61},
    {"model": "beta", "latency_ms": 180, "pass_rate_pct": 74},
    {"model": "gamma", "latency_ms": 300, "pass_rate_pct": 88},
    {"model": "delta", "latency_ms": 260, "pass_rate_pct": 70},
    {"model": "zeta", "latency_ms": 500, "pass_rate_pct": 45},
]}


def _write(tmp_path, doc=FIXTURE, name="bench.json"):
    p = tmp_path / name
    p.write_text(json.dumps(doc), encoding="utf-8")
    return str(p)


def _svg(tmp_path, *extra, doc=FIXTURE):
    out = tmp_path / "out.svg"
    rc = ras.main([_write(tmp_path, doc), "--out", str(out), *extra])
    return rc, out.read_text(encoding="utf-8")


def _run(tmp_path, *extra, doc=FIXTURE):
    """main() on a tmp fixture; returns (rc, stdout, stderr-captured paths)."""
    import io
    import contextlib
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = ras.main([_write(tmp_path, doc), *extra])
    return rc, out.getvalue(), err.getvalue()


# ---- happy path / file laws ---------------------------------------------------

def test_happy_path_rc0_and_file_written(tmp_path):
    rc, svg = _svg(tmp_path)
    assert rc == 0 and svg.startswith('<?xml version="1.0"')


def test_svg_wellformed_et(tmp_path):
    _, svg = _svg(tmp_path)
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")


def test_no_stdout_dump_when_out_written(tmp_path):
    rc, out, _ = _run(tmp_path, "--out", str(tmp_path / "o.svg"))
    assert rc == 0 and out == ""


# ---- dark-theme law -----------------------------------------------------------

def test_dark_bg_rect(tmp_path):
    _, svg = _svg(tmp_path)
    assert '<rect width="100%" height="100%" fill="#101418"/>' in svg


def test_palette_constants():
    assert (ras.DARK_BG, ras.TEXT, ras.GRID) == ("#101418", "#e5e7eb", "#374151")
    assert (ras.FRONTIER, ras.DOMINATED) == ("#4ade80", "#94a3b8")


# ---- accessibility law --------------------------------------------------------

def test_root_title_role_aria(tmp_path):
    _, svg = _svg(tmp_path)
    assert 'role="img"' in svg
    assert 'aria-label="Pareto frontier: runtime vs pass rate — 6 models"' in svg
    assert "<title>Pareto frontier: runtime vs pass rate — 6 models</title>" in svg


def test_title_override_hits_both_aria_and_title(tmp_path):
    _, svg = _svg(tmp_path, "--title", "My Chart")
    assert 'aria-label="My Chart"' in svg
    assert "<title>My Chart</title>" in svg


def test_per_point_titles(tmp_path):
    _, svg = _svg(tmp_path)
    assert "<title>alpha: 120 ms, 61% pass</title>" in svg
    assert "<title>epsilon: 95 ms, 40% pass</title>" in svg


def test_float_formatting_via_g(tmp_path):
    doc = {"models": [{"model": "f", "latency_ms": 100.0, "pass_rate_pct": 50.5}]}
    _, svg = _svg(tmp_path, doc=doc)
    assert "<title>f: 100 ms, 50.5% pass</title>" in svg


# ---- coordinate order law -----------------------------------------------------

def _cx(svg, name):
    m = re.search(r'<circle cx="([\d.]+)" cy="[\d.]+" r="5" fill="[^"]+">'
                  r"<title>%s: " % re.escape(name), svg)
    assert m, name
    return float(m.group(1))


def _cy(svg, name):
    m = re.search(r'<circle cx="[\d.]+" cy="([\d.]+)" r="5" fill="[^"]+">'
                  r"<title>%s: " % re.escape(name), svg)
    assert m, name
    return float(m.group(1))


def test_cx_ascending_with_latency(tmp_path):
    _, svg = _svg(tmp_path)
    assert (_cx(svg, "epsilon") < _cx(svg, "alpha")
            < _cx(svg, "beta") < _cx(svg, "gamma"))


def test_cy_inverted_with_pass_rate(tmp_path):
    _, svg = _svg(tmp_path)
    assert _cy(svg, "gamma") < _cy(svg, "alpha")  # 88% higher on chart


def test_identical_duplicates_both_stay_on_frontier(tmp_path):
    doc = {"models": [
        {"model": "twin-a", "latency_ms": 100, "pass_rate_pct": 50},
        {"model": "twin-b", "latency_ms": 100, "pass_rate_pct": 50},
        {"model": "slow", "latency_ms": 400, "pass_rate_pct": 50},
    ]}
    _, out, _ = _run(tmp_path, "--json", doc=doc)
    payload = json.loads(out)
    # twins never dominate each other (identical law) -> both on frontier;
    # slow IS dominated by each twin -> off frontier.
    assert payload["frontier"] == ["twin-a", "twin-b"]
    assert payload["dominated"] == ["slow"]


# ---- dominance / pareto law ---------------------------------------------------

def test_frontier_json_order_law(tmp_path):
    rc, out, _ = _run(tmp_path, "--json")
    payload = json.loads(out)
    assert rc == 0
    assert payload["frontier"] == ["epsilon", "alpha", "beta", "gamma"]
    assert payload["dominated"] == ["delta", "zeta"]
    assert payload["models"] == 6


def test_dominance_is_strict_one_side(tmp_path):
    # beta (180,74) dominates delta (260,70); delta must NOT dominate beta
    _, out, _ = _run(tmp_path, "--json")
    payload = json.loads(out)
    assert "delta" in payload["dominated"] and "beta" in payload["frontier"]


def test_zero_latency_allowed(tmp_path):
    doc = {"models": [{"model": "z", "latency_ms": 0, "pass_rate_pct": 10}]}
    rc, out, _ = _run(tmp_path, "--json", doc=doc)
    assert rc == 0 and json.loads(out)["frontier"] == ["z"]


# ---- pareto-line law ----------------------------------------------------------

def test_frontier_polyline_law(tmp_path):
    _, svg = _svg(tmp_path)
    m = re.search(r'<polyline class="frontier" points="([^"]+)" fill="none" '
                  r'stroke="#4ade80" stroke-width="2.5" '
                  r'stroke-linejoin="round"/>', svg)
    assert m
    pts = [tuple(map(float, p.split(","))) for p in m.group(1).split(" ")]
    assert len(pts) == 4
    xs = [p[0] for p in pts]
    assert xs == sorted(xs)  # latency-ascending order


def test_polyline_drawn_after_all_circles(tmp_path):
    _, svg = _svg(tmp_path)
    assert svg.rindex("</circle>") < svg.index('<polyline class="frontier"')


def test_muted_before_accent_document_order(tmp_path):
    _, svg = _svg(tmp_path)
    muted = [m.start() for m in re.finditer(r'fill="#94a3b8">', svg)]
    accent = [m.start() for m in re.finditer(r'fill="#4ade80">', svg)]
    assert muted and accent
    assert max(muted) < min(accent)


def test_legend_pairs_present(tmp_path):
    _, svg = _svg(tmp_path)
    assert "&#9632; frontier" in svg and "&#9632; dominated" in svg


# ---- axis law -----------------------------------------------------------------

def test_tick_count_and_block_order(tmp_path):
    _, svg = _svg(tmp_path)
    pos = [m.start() for m in re.finditer(r'<text class="tick"', svg)]
    assert len(pos) == 10
    xs = [m.start() for m in re.finditer(r'text-anchor="middle">[\d.]+</text>', svg)]
    ys = [m.start() for m in re.finditer(r'text-anchor="end">[\d.]+</text>', svg)]
    assert max(xs) < min(ys)  # x-block first in document order


def test_tick_labels_ascending(tmp_path):
    _, svg = _svg(tmp_path)
    xticks = [float(v) for v in re.findall(
        r'<text class="tick"[^>]*text-anchor="middle">([\d.]+)</text>', svg)]
    assert xticks == sorted(xticks) and len(set(xticks)) == 5


def test_axis_titles(tmp_path):
    _, svg = _svg(tmp_path)
    assert ">latency (ms)</text>" in svg
    assert ">pass rate (%)</text>" in svg


def test_span_padding_law(tmp_path):
    lo, hi = ras._span([10.0, 20.0])
    assert lo == pytest.approx(9.5) and hi == pytest.approx(20.5)


def test_degenerate_span_law():
    lo, hi = ras._span([7.0, 7.0])
    # ±0.5 pad THEN 5% of the new span 1.0 -> net ±0.55 (sibling parity)
    assert (lo, hi) == (6.45, 7.55)


# ---- size law -----------------------------------------------------------------

def test_default_size_law(tmp_path):
    _, svg = _svg(tmp_path)
    assert 'viewBox="0 0 800 500"' in svg
    assert 'width="800" height="500"' in svg


def test_size_override_hits_all_three(tmp_path):
    _, svg = _svg(tmp_path, "--width", "640", "--height", "400")
    assert 'viewBox="0 0 640 400"' in svg
    assert 'width="640" height="400"' in svg


# ---- determinism --------------------------------------------------------------

def test_byte_identical_reruns(tmp_path):
    _, a = _svg(tmp_path)
    out2 = tmp_path / "out2.svg"
    ras.main([_write(tmp_path), "--out", str(out2)])
    assert out2.read_text(encoding="utf-8") == a


# ---- record validation rc 1 ---------------------------------------------------

def test_missing_key_rc1(tmp_path):
    doc = {"models": [{"model": "x", "latency_ms": 10}]}
    rc, _, err = _run(tmp_path, doc=doc)
    assert rc == 1 and "missing key" in err


def test_not_numeric_rc1(tmp_path):
    doc = {"models": [{"model": "x", "latency_ms": "fast", "pass_rate_pct": 5}]}
    rc, _, err = _run(tmp_path, doc=doc)
    assert rc == 1 and "not numeric" in err


def test_bool_rejected_rc1(tmp_path):
    doc = {"models": [{"model": "x", "latency_ms": True, "pass_rate_pct": 5}]}
    rc, _, _ = _run(tmp_path, doc=doc)
    assert rc == 1


def test_negative_latency_rc1(tmp_path):
    doc = {"models": [{"model": "x", "latency_ms": -3, "pass_rate_pct": 5}]}
    rc, _, err = _run(tmp_path, doc=doc)
    assert rc == 1 and "negative latency" in err


def test_pass_rate_range_law(tmp_path):
    for bad in (100.5, -0.1):
        doc = {"models": [{"model": "x", "latency_ms": 5,
                           "pass_rate_pct": bad}]}
        rc, _, err = _run(tmp_path, doc=doc)
        assert rc == 1 and "outside [0, 100]" in err


def test_bounds_inclusive_ok(tmp_path):
    doc = {"models": [{"model": "x", "latency_ms": 5, "pass_rate_pct": 0},
                      {"model": "y", "latency_ms": 5, "pass_rate_pct": 100}]}
    rc, _, _ = _run(tmp_path, "--json", doc=doc)
    assert rc == 0


def test_record_not_object_rc1(tmp_path):
    rc, _, err = _run(tmp_path, doc={"models": ["nope"]})
    assert rc == 1 and "not an object" in err


def test_top_level_law_rc1(tmp_path):
    for bad in ([], {"models": "x"}, {"nope": 1}, "str"):
        rc, _, err = _run(tmp_path, doc=bad)
        assert rc == 1 and "models" in err


def test_missing_file_rc1(tmp_path):
    import io
    import contextlib
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        rc = ras.main([str(tmp_path / "ghost.json")])
    assert rc == 1


def test_stderr_message_prefixed(tmp_path):
    _, _, err = _run(tmp_path, doc={"models": [{"model": "x"}]})
    assert err.startswith("runtime_accuracy_scatter: ")


def test_out_write_error_rc1(tmp_path):
    rc, _, err = _run(tmp_path, "--out", str(tmp_path / "no" / "dir.svg"))
    assert rc == 1 and "runtime_accuracy_scatter:" in err


# ---- rc 2 empty-models law ----------------------------------------------------

def test_empty_models_rc2_and_text(tmp_path):
    rc, out, _ = _run(tmp_path, "--json", doc={"models": []})
    assert rc == 2
    payload = json.loads(out)
    assert payload["models"] == 0 and payload["frontier"] == []


def test_empty_models_axes_only_chart(tmp_path):
    rc, out, _ = _run(tmp_path, doc={"models": []})
    assert rc == 2
    assert ">no models</text>" in out
    assert "<circle" not in out and "<polyline" not in out


def test_empty_models_with_out_rc2(tmp_path):
    rc, _, _ = _run(tmp_path, "--out", str(tmp_path / "e.svg"),
                    doc={"models": []})
    assert rc == 2


# ---- XML escaping -------------------------------------------------------------

def test_escape_ampersand_and_quotes(tmp_path):
    doc = {"models": [{"model": 'a&b<c"d>', "latency_ms": 10,
                       "pass_rate_pct": 10}]}
    rc, out, _ = _run(tmp_path, doc=doc)
    assert rc == 0
    root = ET.fromstring(out)
    titles = [t.text for t in root.iter()
              if t.tag.endswith("title")]  # svg default namespace
    assert "a&b<c\"d>: 10 ms, 10% pass" in titles
    assert 'a&amp;b&lt;c&quot;d&gt;' in out  # raw source escaped


# ---- bundled fixture dogfood pin ----------------------------------------------

def test_bundled_fixture_frontier(tmp_path):
    src = HERE / "tools" / "runtime_accuracy_scatter_example.json"
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = ras.main([str(src), "--json"])
    assert rc == 0
    payload = json.loads(buf.getvalue())
    assert payload["frontier"] == ["epsilon", "alpha", "beta", "gamma"]
    assert payload["dominated"] == ["delta", "zeta"]