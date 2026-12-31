"""Behaviour tests for tools/svg_radar_chart.py (Wave 490, mm2_visual_media_qa).

These exercise the RENDERED CONTRACT, not line anchors: normalisation math,
geometry, degenerate/gap handling, the redundant-identity channels, the text
alternative, ARIA wiring, the self-audit laws (including the corrected AREA LAW),
exit codes, and the shipped repo auditors agreeing with our own output.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))

import svg_radar_chart as m  # noqa: E402

NS = "{" + m.XMLNS + "}"

DOC = {
    "axes": [
        {"name": "accuracy", "direction": "higher", "min": 0.0, "max": 1.0},
        {"name": "latency_ms", "direction": "lower", "min": 0.0, "max": 1000.0},
        {"name": "safety", "direction": "higher", "min": 0.0, "max": 1.0},
        {"name": "toxicity", "direction": "lower", "min": 0.0, "max": 1.0},
    ],
    "series": [
        {"name": "alpha", "values": {"accuracy": 0.9, "latency_ms": 100.0,
                                     "safety": 0.8, "toxicity": 0.05}},
        {"name": "beta", "values": {"accuracy": 0.5, "latency_ms": 500.0,
                                    "safety": 0.6, "toxicity": 0.30}},
        {"name": "gamma", "values": {"accuracy": 0.2, "latency_ms": 900.0,
                                     "safety": 0.4, "toxicity": 0.60}},
    ],
}


def build(source=None, **kw):
    return m.build_model(source if source is not None else json.dumps(DOC), **kw)


def render_doc(source=None, **kw):
    build_kw = {k: v for k, v in kw.items()
                if k in ("axes_decl", "directions", "scale", "vmin", "vmax",
                         "max_series", "clamp", "allow_incomplete")}
    render_kw = {k: v for k, v in kw.items()
                 if k in ("title", "ident", "name", "width", "height", "opaque")}
    model = build(source, **build_kw)
    svg, violations = m.render(model, **render_kw)
    assert violations == [], violations
    return svg, model


def run(args, stdin=None):
    return subprocess.run(
        [sys.executable, str(HERE / "svg_radar_chart.py"), *args],
        capture_output=True, text=True, input=stdin, timeout=60)


# --- normalisation (L2/L3) -------------------------------------------------

def test_fixed_scale_higher_and_lower_axis_directions():
    model = build()
    alpha = next(s for s in model["series"] if s["name"] == "alpha")
    # accuracy 0.9 -> 0.9 ; latency lower-is-better 100/1000 -> 1-0.1 = 0.9
    assert alpha["normalized"]["accuracy"] == pytest.approx(0.9)
    assert alpha["normalized"]["latency_ms"] == pytest.approx(0.9)
    assert alpha["normalized"]["toxicity"] == pytest.approx(0.95)


def test_mean_is_mean_of_normalized_present_values():
    model = build()
    for s in model["series"]:
        present = [z for z in s["normalized"].values() if z is not None]
        assert s["mean_normalized"] == pytest.approx(sum(present) / len(present))


def test_minmax_collapses_to_zero_and_reports_nothing():
    # L3: per-axis min-max forces the observed worst onto the centre. The
    # weakest series on every axis must normalise to exactly 0.
    doc = {"axes": [{"name": "a"}, {"name": "b"}, {"name": "c"}],
           "series": [{"name": "hi", "values": {"a": 9, "b": 9, "c": 9}},
                      {"name": "lo", "values": {"a": 1, "b": 1, "c": 1}}]}
    model = build(json.dumps(doc), scale="minmax")
    lo = next(s for s in model["series"] if s["name"] == "lo")
    assert set(lo["normalized"].values()) == {0.0}


def test_degenerate_axis_neutral_and_reported():
    doc = {"axes": [{"name": "a"}, {"name": "b"}, {"name": "tie"}],
           "series": [{"name": "x", "values": {"a": 1, "b": 5, "tie": 7}},
                      {"name": "y", "values": {"a": 4, "b": 2, "tie": 7}}]}
    model = build(json.dumps(doc), scale="minmax")
    assert model["degenerate_axes"] == ["tie"]
    for s in model["series"]:
        assert s["normalized"]["tie"] == 0.5


def test_out_of_range_refused_then_clamped():
    doc = {"axes": [{"name": "a", "min": 0, "max": 1}, {"name": "b"}, {"name": "c"}],
           "series": [{"name": "x", "values": {"a": 5, "b": 0.5, "c": 0.5}}]}
    with pytest.raises(m.ContractError):
        build(json.dumps(doc))
    model = build(json.dumps(doc), clamp=True)
    x = model["series"][0]
    assert x["normalized"]["a"] == 1.0
    assert model["out_of_range"] == [{"series": "x", "axis": "a", "value": 5.0}]


# --- input shapes / contract errors (L1) -----------------------------------

def test_mapping_form_input():
    doc = {"modelA": {"accuracy": 0.5, "latency_ms": 200, "safety": 0.5},
           "modelB": {"accuracy": 0.9, "latency_ms": 100, "safety": 0.9}}
    axes = json.dumps({"axes": ["accuracy", "latency_ms:lower", "safety"],
                      "modelA": doc["modelA"], "modelB": doc["modelB"]})
    model = build(axes, vmin=0, vmax=1000)
    assert {s["name"] for s in model["series"]} == {"modelA", "modelB"}


def test_array_form_input_with_axis_decls():
    arr = json.dumps([{"run": "r1", "accuracy": 0.5, "latency_ms": 200,
                       "safety": 0.5},
                      {"run": "r2", "accuracy": 0.9, "latency_ms": 100,
                       "safety": 0.9}])
    model = build(arr, axes_decl=["accuracy", "latency_ms:lower", "safety"],
                  vmin=0, vmax=1000)
    assert model["n_series"] == 2
    r1 = model["series"][0]
    assert r1["name"] == "r1"
    # latency lower-better: (200-0)/1000 -> 0.2 -> 1-0.2 = 0.8
    assert r1["normalized"]["latency_ms"] == pytest.approx(0.8)
    with pytest.raises(m.EmptyData):
        build(arr)  # array form without --axis decls has no axes


def test_two_axis_radar_refused():
    doc = {"axes": ["a", "b"], "series": [{"name": "x", "values": {"a": 1, "b": 2}}]}
    with pytest.raises(m.ContractError, match=">= 3 axes"):
        build(json.dumps(doc))


def test_duplicate_axis_and_series_names_refused():
    doc = {"axes": ["a", "a", "b"],
           "series": [{"name": "x", "values": {"a": 1, "b": 2}},
                      {"name": "y", "values": {"a": 3, "b": 4}}]}
    with pytest.raises(m.ContractError, match="duplicate axis"):
        build(json.dumps(doc))
    doc2 = {"axes": ["a", "b", "c"],
            "series": [{"name": "x", "values": {"a": 1, "b": 2, "c": 3}},
                       {"name": "x", "values": {"a": 1, "b": 2, "c": 3}}]}
    with pytest.raises(m.ContractError, match="duplicate series"):
        build(json.dumps(doc2))


def test_nan_and_bool_values_refused():
    bad = {"axes": ["a", "b", "c"],
           "series": [{"name": "x", "values": {"a": float("nan"), "b": 0.1,
                                               "c": 0.2}}]}
    with pytest.raises(m.ContractError):
        build(json.dumps(bad))
    boolv = {"axes": ["a", "b", "c"],
             "series": [{"name": "x", "values": {"a": True, "b": 0.1, "c": 0.2}}]}
    with pytest.raises(m.ContractError):
        build(json.dumps(boolv))


def test_gap_requires_allow_incomplete():
    doc = {"axes": ["a", "b", "c"],
           "series": [{"name": "x", "values": {"a": 0.1, "b": 0.2}},
                      {"name": "y", "values": {"a": 0.3, "b": 0.4, "c": 0.5}}]}
    with pytest.raises(m.ContractError, match="missing axis"):
        build(json.dumps(doc))
    model = build(json.dumps(doc), allow_incomplete=True)
    x = model.series[0] if hasattr(model, "series") else model["series"][0]
    assert x["normalized"]["c"] is None


def test_empty_series_and_axes():
    with pytest.raises(m.EmptyData):
        build(json.dumps({"axes": ["a", "b", "c"], "series": []}))
    with pytest.raises(m.EmptyData):
        build(json.dumps({"axes": [], "series": [{"a": 1}]}))


def test_unknown_value_key_refused():
    doc = {"axes": ["a", "b", "c"],
           "series": [{"name": "x", "values": {"a": 1, "b": 2, "c": 3, "d": 4}}]}
    with pytest.raises(m.ContractError, match="not declared as axes"):
        build(json.dumps(doc))


def test_hard_series_cap():
    doc = {"axes": ["a", "b", "c"],
           "series": [{"name": f"s{i}", "values": {"a": i, "b": i, "c": i}}
                      for i in range(m.HARD_SERIES_MAX + 1)]}
    with pytest.raises(m.ContractError, match="hard cap"):
        build(json.dumps(doc), max_series=m.HARD_SERIES_MAX)


# --- geometry (L4/L5) ------------------------------------------------------

def test_first_axis_points_straight_up():
    model = build()
    pts = m.series_points(model)
    x, y = pts[0][0]
    assert x == pytest.approx(m.CX, abs=0.01)
    assert y < m.CY  # up on screen = smaller y


def test_vertex_radius_equals_scaled_value():
    model = build()
    pts = m.series_points(model)
    for s, poly in zip(model["series"], pts):
        for (x, y), a in zip(poly, model["axes"]):
            z = s["normalized"][a["name"]]
            r = math.hypot(x - m.CX, y - m.CY)
            assert r == pytest.approx(m.R * z, abs=0.02)


def test_gap_skips_vertex_polygon_shorter():
    doc = {"axes": ["a", "b", "c", "d"],
           "series": [{"name": "x", "values": {"a": 0.1, "b": 0.2, "d": 0.4}},
                      {"name": "y", "values": {"a": 0.3, "b": 0.4, "c": 0.5,
                                               "d": 0.6}}]}
    model = build(json.dumps(doc), allow_incomplete=True)
    pts = m.series_points(model)
    assert len(pts[0]) == 3 and len(pts[1]) == 4


def test_polygon_area_shoelace_square():
    sq = [(0, 0), (2, 0), (2, 2), (0, 2)]
    assert m.polygon_area(sq) == pytest.approx(4.0)


def test_area_monotone_under_dominance():
    # alpha dominates beta dominates gamma on every axis
    model = build()
    pts = m.series_points(model)
    areas = [m.polygon_area(p) for p in pts]
    assert areas[0] > areas[1] > areas[2]


# --- render / ARIA wiring (L7/L8) ------------------------------------------

def test_root_attributes_and_first_children():
    svg, _ = render_doc()
    root = ET.fromstring(svg)
    assert root.get("role") == "img"
    assert root.get("aria-label")
    assert root.get("width") is None and root.get("height") is None
    assert root.get("viewBox").startswith("0 0 ")
    kids = list(root)
    assert kids[0].tag == NS + "title"
    assert kids[1].tag == NS + "desc"
    assert root.get("aria-describedby") == kids[1].get("id")


def test_title_and_desc_differ_and_nonempty():
    svg, _ = render_doc()
    root = ET.fromstring(svg)
    title = root.find(NS + "title").text.strip()
    desc = root.find(NS + "desc").text.strip()
    assert title and desc and title != desc


def test_desc_contains_every_raw_value():
    svg, model = render_doc()
    desc = ET.fromstring(svg).find(NS + "desc").text
    for s in model["series"]:
        for a in model["axes"]:
            assert m.fmt(s["values"][a["name"]]) in desc


def test_xml_escaping_once():
    doc = {"axes": ["a<b", "b", "c"],
           "series": [{"name": 'x">y', "values": {"a<b": 0.1, "b": 0.2, "c": 0.3}}]}
    svg, _ = render_doc(json.dumps(doc))
    root = ET.fromstring(svg)  # well-formed: escaped exactly once
    assert "&amp;quot;" not in svg and "&amp;lt;" not in svg
    texts = [el.text or "" for el in root.iter()]
    assert any('x">y' in t for t in texts)      # parses back intact
    assert any("a<b" in t for t in texts)


def test_ids_are_valid_xml_ids():
    svg, _ = render_doc()
    import re
    for el in ET.fromstring(svg).iter():
        i = el.get("id")
        if i:
            assert re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", i), i


def test_no_script_or_event_handlers():
    svg, _ = render_doc()
    low = svg.lower()
    assert "<script" not in low
    assert "onerror=" not in low and "onclick=" not in low


def test_legend_and_table_present():
    svg, model = render_doc()
    root = ET.fromstring(svg)
    legend = [el for el in root.iter() if el.get("class") == "legend-item"]
    assert len(legend) == model["n_series"]
    rows = [el for el in root.iter() if el.get("class") == "row"]
    assert len(rows) == model["n_series"]
    for s in model["series"]:
        assert s["name"] in svg


def test_redundant_channels_per_series():
    svg, model = render_doc()
    groups = [el for el in ET.fromstring(svg).iter()
              if el.get("class") == "series"]
    assert len(groups) == model["n_series"]
    markers = {g.get("data-marker") for g in groups}
    dashes = {g.get("data-dash") for g in groups}
    colors = {next(el.get("stroke") for el in g if el.get("class") == "area")
              for g in groups}
    assert len(markers) == len(groups)  # all distinct shapes
    assert len(dashes) == len(groups)
    assert len(colors) == len(groups)


def test_direction_annotation_in_markup():
    svg, _ = render_doc()
    assert "lower is better" in svg
    assert "higher is better" in svg


# --- transparent / opaque backdrop -----------------------------------------

def test_transcript_no_backdrop_rect():
    svg, _ = render_doc(opaque=False)
    root = ET.fromstring(svg)
    backdrop = [el for el in root if el.tag == NS + "rect"
                and el.get("class") is None and el.get("width")]
    assert not backdrop or backdrop[0].get("fill") != m.PAGE


# --- contrast (L9) ---------------------------------------------------------

def test_all_series_hues_clear_3_to_1_on_panel():
    for row in m.palette_audit():
        assert row["pass_3_to_1"], row


def test_text_clears_4_5():
    for row in m.text_contrast_audit():
        assert row["ratio"] >= 4.5, row


# --- self-audit passes on real output (L10) --------------------------------

def test_audit_clean_default_doc():
    svg, model = render_doc()
    assert m.audit(svg, model) == []


def test_audit_clean_generated_docs():
    for seed in range(1, 6):
        svg, model = render_doc(m.generate(4, n_axes=7, seed=seed))
        assert m.audit(svg, model) == [], (seed, m.audit(svg, model))


def test_area_law_not_mean_law():
    # Construct spiky-vs-flat: flat series has higher MEAN but lower area.
    # The audit must NOT flag this as a violation (area is not mean-monotone).
    doc = {"axes": [{"name": "a", "min": 0, "max": 1},
                    {"name": "b", "min": 0, "max": 1},
                    {"name": "c", "min": 0, "max": 1},
                    {"name": "d", "min": 0, "max": 1}],
           "series": [{"name": "flat", "values": {"a": 0.5, "b": 0.5,
                                                  "c": 0.5, "d": 0.5}},
                      {"name": "spiky", "values": {"a": 1.0, "b": 0.0,
                                                   "c": 1.0, "d": 0.0}}]}
    svg, model = render_doc(json.dumps(doc))
    problems = [p["law"] for p in m.audit(svg, model)]
    assert "area_order" not in problems


def test_audit_detects_tampered_vertex():
    svg, model = render_doc()
    root = ET.fromstring(svg)
    poly = next(el for el in root.iter() if el.get("class") == "area")
    first = poly.get("points").split()[0]
    # push that vertex far outside the rim
    bad = svg.replace(f'points="{first} ', 'points="9999,9999 ', 1)
    assert bad != svg
    laws = [p["law"] for p in m.audit(bad, model)]
    assert "vertex_outside_rim" in laws


# --- exit codes via CLI ----------------------------------------------------

def test_cli_rc0_clean(tmp_path):
    inp = tmp_path / "d.json"
    inp.write_text(json.dumps(DOC), encoding="utf-8")
    out = tmp_path / "r.svg"
    p = run([str(inp), "--out", str(out), "--check"])
    assert p.returncode == 0, p.stderr
    assert out.read_text(encoding="utf-8").startswith("<svg")


def test_cli_rc3_empty():
    p = run(["-"], stdin=json.dumps({"axes": ["a", "b", "c"], "series": []}))
    assert p.returncode == 3, p.stderr


def test_cli_rc2_contract(tmp_path):
    p = run(["/nonexistent/file.json"])
    assert p.returncode == 2
    p2 = run(["-"], stdin="not json")
    assert p2.returncode == 2


def test_cli_rc2_bad_direction():
    p2 = run(["-", "--direction", "nosuchaxis=lower"], stdin=json.dumps(DOC))
    assert p2.returncode == 2
    assert "no such axis" in p2.stderr



def test_cli_json_envelope(tmp_path):
    p = run(["-", "--json"], stdin=json.dumps(DOC))
    assert p.returncode == 0
    d = json.loads(p.stdout)
    assert d["schema"] == m.SCHEMA
    assert d["audit_problems"] == []
    assert d["rc"] == 0


def test_cli_markdown(tmp_path):
    p = run(["-", "--markdown"], stdin=json.dumps(DOC))
    assert p.returncode == 0
    assert p.stdout.count("|") >= len(DOC["series"]) * 4
    for s in DOC["series"]:
        assert s["name"] in p.stdout


def test_cli_rc1_gate_min_mean():
    p = run(["-", "--check", "--min-mean", "0.99"], stdin=json.dumps(DOC))
    assert p.returncode == 1, p.stdout + p.stderr
    assert "GATE FAIL" in p.stderr


def test_generate_roundtrips():
    gen = m.generate(3, n_axes=6, seed=42)
    svg, model = render_doc(gen)
    assert model["n_series"] == 3
    assert m.audit(svg, model) == []

def test_deterministic_generator():
    assert m.generate(4, n_axes=6, seed=5) == m.generate(4, n_axes=6, seed=5)


# --- protected-path refusal ------------------------------------------------

def test_refuse_protected(tmp_path):
    with pytest.raises(m.ContractError):
        m.refuse_protected("/home/jonathon/ZWork/foo.json")
    with pytest.raises(m.ContractError):
        m.refuse_protected("/home/jonathon/Probate/bar.json")


# --- repo auditors agree with our output -----------------------------------

def test_repo_a11y_auditors_clean(tmp_path):
    svg, model = render_doc()
    (tmp_path / "r.svg").write_text(svg, encoding="utf-8")
    for script, extra in [("tools/check_svg_a11y.py", []),
                          ("tools/check_svg_desc_a11y.py", []),
                          ("tools/check_sparkline_contrast.py",
                           ["--root", str(tmp_path)])]:
        p = subprocess.run([sys.executable, str(REPO / script), *extra]
                           + ([str(tmp_path / "r.svg")] if not extra else []),
                           capture_output=True, text=True, timeout=120)
        assert p.returncode == 0, (script, p.stdout[-800:], p.stderr[-400:])


def test_repo_contrast_auditor_clean(tmp_path):
    for n, seed in [(4, 7), (2, 3)]:
        svg, _ = render_doc(m.generate(n, n_axes=7, seed=seed))
        (tmp_path / f"r{n}.svg").write_text(svg, encoding="utf-8")
    p = subprocess.run(
        [sys.executable, str(REPO / "scripts/check_svg_contrast.py"),
         "--root", str(tmp_path), "--json", "--all-fills"],
        capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stdout
    assert json.loads(p.stdout)["summary"]["violations"] == 0
