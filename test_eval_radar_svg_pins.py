#!/usr/bin/env python3
"""Wave 87 pins — tools/eval_radar_svg.py.

Root-level convention: importlib unique-spec load, tmp_path fixtures only,
no RNG/clock, hand-computed Fraction anchors (never literals copied from
the tool).

Anchors (hand-computed from the raw census, independent of the tool):
  accuracy    min .71 (baseline)  max .83 (candidate):
    baseline 0.0, candidate 1.0, judge (0.80-.71)/.12 = 0.75
  groundedness min .64 max .86 (judge):
    judge 1.0, baseline 0.0, candidate (0.79-.64)/.22 = 15/22
  latency (LOWER) min 1420 max 2100 (judge):
    candidate 1.0, judge 0.0, baseline (2100-1850)/680 = 250/680
  cost (LOWER)    min .021 max .034 (judge):
    baseline 1.0, judge 0.0, candidate (0.034-.027)/.013 = 7/13
  safety    min .85 max .91 (candidate):
    candidate 1.0, judge 0.0, baseline (0.88-.85)/.06 = 0.5
  geometry: cy=320, R=210 -> top vertex of the 1.0 ring = (320.00, 110.00);
    ring 0.25 top = (320.00, 267.50).
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parent / "tools" / "eval_radar_svg.py"
_spec = importlib.util.spec_from_file_location("w87_eval_radar_svg", TOOL)
ers = importlib.util.module_from_spec(_spec)
sys.modules["w87_eval_radar_svg"] = ers
_spec.loader.exec_module(ers)

EXPECTED = {
    "baseline-v1": [Fraction(0), Fraction(0), Fraction(250, 680),
                    Fraction(1), Fraction(1, 2)],
    "candidate-v2": [Fraction(1), Fraction(15, 22), Fraction(1),
                     Fraction(7, 13), Fraction(1)],
    "judge-repaired": [Fraction(3, 4), Fraction(1), Fraction(0),
                       Fraction(0), Fraction(0)],
}

def _vec(name):
    entry = next(e for e in ers.normalized(ers.SYNTHETIC_RUNS)
                 if e["name"] == name)
    return [float(v) for v in entry["normalized"]]


@pytest.fixture()
def summary():
    return ers.build_summary()


@pytest.fixture()
def svg():
    return ers.render_svg()


def test_schema_id(summary):
    assert summary["schema"] == "l3-portfolio/eval-radar/v1"
    assert [a["name"] for a in summary["axes"]] == [
        "accuracy", "groundedness", "latency", "cost", "safety"]
    assert [a["direction"] for a in summary["axes"]] == [
        "higher", "higher", "lower", "lower", "higher"]


def test_axis_bounds_law(summary):
    b = {a["name"]: (a["min"], a["max"]) for a in summary["axes"]}
    assert b["accuracy"] == (0.71, 0.83)
    assert b["groundedness"] == (0.64, 0.86)
    assert b["latency"] == (1420.0, 2100.0)
    assert b["cost"] == (0.021, 0.034)
    assert b["safety"] == (0.85, 0.91)


def test_normalization_anchors_fraction_exact():
    for name, want in EXPECTED.items():
        got = _vec(name)
        for g, w in zip(got, want):
            assert g == pytest.approx(float(w)), name


def test_best_worst_law():
    # per axis, the best run is exactly 1.0 and the worst exactly 0.0
    vecs = {e["name"]: e["normalized"]
            for e in ers.normalized(ers.SYNTHETIC_RUNS)}
    for i, (axis, direction) in enumerate(ers.AXES):
        col = [v[i] for v in vecs.values()]
        assert max(col) == pytest.approx(1.0), axis
        assert min(col) == pytest.approx(0.0), axis
        assert all(0.0 <= c <= 1.0 for c in col), axis


def test_degenerate_axis_law():
    runs = [
        {"name": "a", "accuracy": .5, "groundedness": .5, "latency": 100.0,
         "cost": .01, "safety": .5},
        {"name": "b", "accuracy": .7, "groundedness": .5, "latency": 100.0,
         "cost": .02, "safety": .5},
    ]
    vecs = {e["name"]: e["normalized"] for e in ers.normalized(runs)}
    # tied axes (groundedness, safety) -> 0.5 for everyone;
    # accuracy/cost keep their min-max signal; latency tied -> 0.5
    for name in ("a", "b"):
        assert vecs[name][1] == 0.5 and vecs[name][2] == 0.5
        assert vecs[name][4] == 0.5
    assert vecs["a"][0] == pytest.approx(0.0)
    assert vecs["b"][0] == pytest.approx(1.0)


def test_geometry_top_vertex_and_2dp(svg):
    # cy = 320, R = 210: the outermost (1.0) ring's first vertex is top
    assert 'points="320.00,110.00' in svg
    # ring 0.25 top vertex
    assert "320.00,267.50" in svg
    # every coordinate in every polygon carries exactly 2 decimals
    for m in re.finditer(r'points="([^"]+)"', svg):
        for pair in m.group(1).split():
            assert re.fullmatch(r"-?\d+\.\d{2},-?\d+\.\d{2}", pair), pair


def test_rings_and_spokes(svg):
    rings = re.findall(r'<polygon points="[^"]+" fill="none" '
                       r'stroke="#242c38" stroke-width="1"/>', svg)
    assert len(rings) == 4  # 0.25 / 0.5 / 0.75 / 1.0
    assert svg.count("<line ") == 5  # one spoke per axis


def test_a11y_root_and_desc(svg):
    assert 'role="img" aria-labelledby="lb-title lb-desc"' in svg
    assert '<title id="lb-title">' in svg and '<desc id="lb-desc">' in svg
    assert svg.index("<title id=") < svg.index("<desc id=")
    for name, run in zip([r["name"] for r in ers.SYNTHETIC_RUNS],
                         ers.SYNTHETIC_RUNS):
        assert name in svg
        for axis, _d in ers.AXES:
            assert f"{axis}={ers.fmt(run[axis])}" in svg
    assert "lower-is-better axes (latency, cost) inverted" in svg


def test_per_series_titles(svg):
    assert svg.count('<g class="series">') == 3
    for run in ers.SYNTHETIC_RUNS:
        t = (f"<title>{run['name']}: " + ", ".join(
            f"{a}={ers.fmt(run[a])}" for a, _ in ers.AXES) + "</title>")
        assert t in svg


def test_axis_label_direction_hint(svg):
    assert "latency (lower better)" in svg
    assert "cost (lower better)" in svg
    assert "accuracy (lower better)" not in svg


def test_escape_law():
    runs = [dict(r) for r in ers.SYNTHETIC_RUNS]
    runs[0]["name"] = "<b>raw&amp;</b>"
    out = ers.render_svg(runs=runs)
    assert "&lt;b&gt;raw&amp;amp;&lt;/b&gt;" in out
    assert "<b>raw&amp;</b>" not in out


def test_legend(svg):
    for run in ers.SYNTHETIC_RUNS:
        assert run["name"] in svg
    assert svg.count('rx="3"') == 3  # one legend swatch per run
    assert len(ers.SERIES_COLORS) == 3


def test_determinism_law():
    assert ers.render_svg() == ers.render_svg()


def test_fail_closed():
    def fresh():
        return [dict(r) for r in ers.SYNTHETIC_RUNS]

    # 1. missing axis (judge-repaired loses its cost column)
    bad = fresh()
    del bad[2]["cost"]
    with pytest.raises(ValueError, match="missing axis"):
        ers.normalized(bad)
    # 2. negative metric (candidate-v2 latency)
    bad = fresh()
    bad[1]["latency"] = -5.0
    with pytest.raises(ValueError, match="negative"):
        ers.normalized(bad)
    # 3. non-numeric metric (baseline-v1 safety)
    bad = fresh()
    bad[0]["safety"] = "fast"
    with pytest.raises(ValueError, match="not numeric"):
        ers.normalized(bad)


def test_summary_envelope_laws(summary):
    assert len(summary["runs"]) == 3
    assert summary["runs"][0]["raw"]["latency"] == 1850.0
    assert len(summary["normalized"]) == 3
    assert summary["laws"] and summary["provenance"]
    assert any("min-max" in law for law in summary["laws"])
    assert any("degenerate" in law for law in summary["laws"])


def test_write_artifacts_roundtrip(tmp_path):
    paths = ers.write_artifacts(tmp_path)
    assert set(paths) == {"json", "svg"}
    envelope = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert envelope == ers.build_summary()
    assert paths["svg"].read_text(encoding="utf-8") == ers.render_svg()


def test_main_rc0_and_census_line(tmp_path, capsys):
    rc = ers.main(["--out-dir", str(tmp_path)])
    assert rc == 0
    out = capsys.readouterr().out
    assert out.startswith("EVAL-RADAR: runs=3 axes=5")
    assert "best mean-normalized=candidate-v2" in out
    assert (tmp_path / "eval_radar.svg").exists()
    assert (tmp_path / "eval_radar.json").exists()


def test_main_json_flag(tmp_path, capsys):
    rc = ers.main(["--out-dir", str(tmp_path), "--json"])
    assert rc == 0
    envelope = json.loads(capsys.readouterr().out)
    assert envelope["schema"] == "l3-portfolio/eval-radar/v1"
    assert len(envelope["axes"]) == 5
