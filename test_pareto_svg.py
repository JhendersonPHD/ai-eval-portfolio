"""Wave-301 behavior tests for tools/pareto_svg.py (l3-portfolio/ai-eval-portfolio).

Convention per w294/w299/w300: root-level test file, importlib unique-spec,
tmp_path fixtures only, no live-census pin (anti-busywork gate).
Laws pinned: dominance Pareto law (cost<= & acc>= with one strict); tie
duplicates both stay on frontier; per-segment record validation (rc 1);
dark-theme law (#101418 bg, #e5e7eb text, #4ade80 frontier, #94a3b8
dominated); accessibility law (root <title>, role="img", aria-label,
per-point <title>); axis law (5 x-ticks + 5 y-ticks class="tick",
ascending labels, axis titles); coordinate order law (cx ascending with
cost, cy inverted with accuracy); viewBox/width/height + overrides;
determinism (byte-identical); rc 0/1/2 laws; --json payload; XML escaping
(ET.fromstring parses).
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
    "pareto_svg", HERE / "tools" / "pareto_svg.py")
cp = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(cp)

FIXTURE = {"models": [
    {"model": "m-cheap", "cost_usd_per_mtok": 0.10, "accuracy_pct": 60.0},
    {"model": "m-dup", "cost_usd_per_mtok": 0.10, "accuracy_pct": 60.0},
    {"model": "m-d1", "cost_usd_per_mtok": 2.00, "accuracy_pct": 70.0},
    {"model": "m-mid", "cost_usd_per_mtok": 1.00, "accuracy_pct": 80.0},
    {"model": "m-big", "cost_usd_per_mtok": 12.00, "accuracy_pct": 91.0},
    {"model": "m-d2", "cost_usd_per_mtok": 0.50, "accuracy_pct": 55.0},
]}


def _write(tmp_path, doc=FIXTURE, name="bench.json"):
    p = tmp_path / name
    p.write_text(json.dumps(doc), encoding="utf-8")
    return str(p)


def _svg(tmp_path, *extra, doc=FIXTURE):
    out = tmp_path / "out.svg"
    rc = cp.main([_write(tmp_path, doc), "--out", str(out), *extra])
    return rc, out.read_text(encoding="utf-8")


# ---- happy path / file laws ---------------------------------------------------

def test_happy_path_rc0_and_file_written(tmp_path):
    rc, svg = _svg(tmp_path)
    assert rc == 0 and svg.startswith('<?xml version="1.0"')


def test_svg_wellformed_et(tmp_path):
    _, svg = _svg(tmp_path)
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")


def test_title_law(tmp_path):
    _, svg = _svg(tmp_path)
    assert "<title>" in svg and "Pareto frontier" in svg


def test_title_override_law(tmp_path):
    _, svg = _svg(tmp_path, "--title", "Custom Chart Title")
    assert "Custom Chart Title" in svg


# ---- dark theme + accessibility laws -------------------------------------------

def test_dark_theme_law(tmp_path):
    _, svg = _svg(tmp_path)
    assert 'fill="%s"' % cp.DARK_BG in svg
    assert 'width="100%" height="100%"' in svg
    assert cp.TEXT in svg


def test_role_aria_law(tmp_path):
    _, svg = _svg(tmp_path)
    assert 'role="img"' in svg and "aria-label=" in svg


def test_point_count_law(tmp_path):
    _, svg = _svg(tmp_path)
    assert svg.count("<circle") == 6


def test_frontier_colors_law(tmp_path):
    _, svg = _svg(tmp_path)
    assert 'fill="%s"' % cp.FRONTIER in svg  # m-cheap/m-dup/m-mid/m-big
    assert 'fill="%s"' % cp.DOMINATED in svg  # m-d1/m-d2


def test_per_point_title_law(tmp_path):
    _, svg = _svg(tmp_path)
    assert "m-cheap: $0.1/Mtok, 60% acc" in svg


# ---- Pareto / dominance laws ----------------------------------------------------

def test_dominance_law(tmp_path):
    _, svg = _svg(tmp_path)
    front = re.findall(r'<circle[^>]*fill="%s"[^>]*><title>([^:<]+):'
                       % re.escape(cp.FRONTIER), svg)
    muted = re.findall(r'<circle[^>]*fill="%s"[^>]*><title>([^:<]+):'
                       % re.escape(cp.DOMINATED), svg)
    assert sorted(front) == ["m-big", "m-cheap", "m-dup", "m-mid"]
    assert sorted(muted) == ["m-d1", "m-d2"]


def test_pareto_function_law():
    recs = [{"name": r["model"], "cost": r["cost_usd_per_mtok"],
             "acc": r["accuracy_pct"]} for r in FIXTURE["models"]]
    front = cp.pareto(recs)
    names = sorted(recs[i]["name"] for i in front)
    assert names == ["m-big", "m-cheap", "m-dup", "m-mid"]


def test_tie_duplicate_law():
    recs = [{"name": "a", "cost": 1.0, "acc": 50.0},
            {"name": "b", "cost": 1.0, "acc": 50.0}]
    assert len(cp.pareto(recs)) == 2  # neither strictly dominates


def test_edge_dominance_equal_cost():
    recs = [{"name": "a", "cost": 1.0, "acc": 50.0},
            {"name": "b", "cost": 1.0, "acc": 60.0}]
    assert cp.pareto(recs) == [1]


# ---- axis + coordinate laws -------------------------------------------------------

def test_axis_ticks_law(tmp_path):
    _, svg = _svg(tmp_path)
    labels = re.findall(r'class="tick"[^>]*>([^<]+)<', svg)
    assert len(labels) == 10  # 5 x + 5 y, document order
    xs = [float(v) for v in labels[:5]]
    ys = [float(v) for v in labels[5:]]
    assert xs == sorted(xs) and ys == sorted(ys)
    assert len(set(xs)) == 5 and len(set(ys)) == 5


def test_axis_titles_law(tmp_path):
    _, svg = _svg(tmp_path)
    assert "cost (USD / 1M tokens)" in svg and "accuracy (%)" in svg


def test_viewbox_law(tmp_path):
    _, svg = _svg(tmp_path)
    assert 'viewBox="0 0 800 500"' in svg
    assert 'width="800"' in svg and 'height="500"' in svg


def test_size_override_law(tmp_path):
    _, svg = _svg(tmp_path, "--width", "640", "--height", "400")
    assert 'viewBox="0 0 640 400"' in svg
    assert 'width="640"' in svg and 'height="400"' in svg


def test_coordinate_order_law(tmp_path):
    _, svg = _svg(tmp_path)
    circles = re.findall(r'<circle cx="([\d.]+)" cy="([\d.]+)"', svg)
    by_cx = sorted(circles, key=lambda t: float(t[0]))
    # cheapest (m-cheap) leftmost; its cy must be BELOW m-big (higher acc)
    assert len(by_cx) == 6
    assert float(by_cx[0][1]) > float(by_cx[-1][1])


def test_frontier_polyline_law(tmp_path):
    _, svg = _svg(tmp_path)
    m = re.search(r'<polyline[^>]*points="([^"]+)"', svg)
    assert m and 'class="frontier"' in svg
    pts = [tuple(map(float, p.split(","))) for p in m.group(1).split()]
    assert len(pts) == 4  # frontier size
    assert [p[0] for p in pts] == sorted(p[0] for p in pts)  # cost ascending


# ---- CLI laws ------------------------------------------------------------------------

def test_determinism(tmp_path):
    _, a = _svg(tmp_path)
    _, b = _svg(tmp_path)
    assert a == b


def test_stdout_mode(tmp_path, capsys):
    out = tmp_path / "no.svg"
    rc = cp.main([_write(tmp_path), "--out", str(out)])
    assert rc == 0 and out.exists()
    capsys.readouterr()
    rc = cp.main([_write(tmp_path)])
    assert rc == 0 and '<?xml' in capsys.readouterr().out


def test_json_payload(tmp_path, capsys):
    rc = cp.main([_write(tmp_path), "--json"])
    assert rc == 0
    d = json.loads(capsys.readouterr().out)
    assert set(d) == {"input", "models", "frontier", "dominated"}
    assert d["models"] == 6
    assert d["dominated"] == ["m-d1", "m-d2"]
    assert d["frontier"] == ["m-cheap", "m-dup", "m-mid", "m-big"]


def test_rc1_laws(tmp_path):
    assert cp.main([str(tmp_path / "nope.json")]) == 1
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert cp.main([str(bad)]) == 1
    assert cp.main([_write(tmp_path, [{"model": "x"}], "list.json")]) == 1
    assert cp.main([_write(tmp_path, {"models": [{"model": "x",
        "accuracy_pct": 1.0}]}, "miss.json")]) == 1
    assert cp.main([_write(tmp_path, {"models": [{"model": "x",
        "cost_usd_per_mtok": -1.0, "accuracy_pct": 1.0}]}, "neg.json")]) == 1
    assert cp.main([_write(tmp_path, {"models": [{"model": "x",
        "cost_usd_per_mtok": "1", "accuracy_pct": 1.0}]}, "str.json")]) == 1


def test_rc2_empty_models(tmp_path, capsys):
    rc = cp.main([_write(tmp_path, {"models": []}, "empty.json")])
    assert rc == 2
    out = capsys.readouterr().out
    assert "no models" in out


def test_single_model(tmp_path):
    doc = {"models": [{"model": "solo", "cost_usd_per_mtok": 2.0,
                       "accuracy_pct": 80.0}]}
    rc, svg = _svg(tmp_path, doc=doc)
    assert rc == 0 and svg.count("<circle") == 1
    assert "solo: $2/Mtok, 80% acc" in svg


def test_xml_escaping(tmp_path):
    doc = {"models": [{"model": "A & B <x>", "cost_usd_per_mtok": 1.0,
                       "accuracy_pct": 50.0}]}
    rc, svg = _svg(tmp_path, doc=doc)
    assert rc == 0
    root = ET.fromstring(svg)  # must not raise
    assert "A & B <x>" in "".join(root.itertext())