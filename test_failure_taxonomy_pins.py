"""Pins for tools/failure_taxonomy_treemap_svg.py — treemap SVG CLI (wave 187)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).parent
TOOL = REPO / "tools" / "failure_taxonomy_treemap_svg.py"
EXAMPLE = REPO / "tools" / "failure_taxonomy_example.json"


def _load():
    spec = importlib.util.spec_from_file_location("ftt", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ftt = _load()
NS = "{http://www.w3.org/2000/svg}"

# example geometry: total 88, PW 800, ML 40 ->
# boundaries 349/540/667/749/813/840, widths 309/191/127/82/64/27


def _rep(doc, title="Taxonomy"):
    return ftt.build_report(doc, title)


def _example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


# ------------------------------------------------------------- golden


def test_pin01_golden_clean_run():
    svg, viol, env, rc = _rep(_example())
    assert rc == 0 and viol == []
    assert env["schema"] == "l3-portfolio/failure-taxonomy-treemap/v1"
    s = env["summary"]
    assert s["n_categories"] == 6 and s["total"] == 88.0
    assert s["top_name"] == "hallucination"
    assert abs(s["top_pct"] - 34.0 / 88.0 * 100.0) < 1e-9
    order = [c["name"] for c in env["categories_detail"]]
    assert order == ["hallucination", "tool_misuse", "timeout",
                     "refusal", "formatting", "other"]
    assert "<svg" in svg and "</svg>" in svg


def test_pin02_area_law_tiles_exactly():
    _, _, env, rc = _rep(_example())
    assert rc == 0
    rows = env["categories_detail"]
    # widths are boundary diffs: sum == PW exactly, no gaps/overlap
    assert sum(r["width_px"] for r in rows) == ftt.PW
    assert rows[0]["x_px"] == ftt.ML
    # boundary-diff law: x_i + width_i == x_{i+1}
    for a, b in zip(rows, rows[1:]):
        assert a["x_px"] + a["width_px"] == b["x_px"]
    assert rows[-1]["x_px"] + rows[-1]["width_px"] == ftt.ML + ftt.PW
    # golden geometry: first cell 40..349 (309 px), last 813..840 (27 px)
    assert rows[0]["width_px"] == 309
    assert rows[-1]["width_px"] == 27


def test_pin03_zero_count_law():
    doc = {"categories": [{"name": "a", "count": 5},
                          {"name": "zero", "count": 0}]}
    svg, viol, env, rc = _rep(doc)
    assert rc == 0 and viol == []
    rows = {r["name"]: r for r in env["categories_detail"]}
    assert rows["zero"]["width_px"] == 0
    assert rows["zero"]["pct"] == 0.0
    assert rows["a"]["width_px"] == ftt.PW
    # zero-count category still in the legend (name + count visible)
    assert "zero — 0 (0.0%)" in svg


def test_pin04_single_category_full_width():
    _, _, env, rc = _rep({"categories": [{"name": "only", "count": 7}]})
    assert rc == 0
    r = env["categories_detail"][0]
    assert r["width_px"] == ftt.PW and r["pct"] == 100.0
    assert env["summary"]["top_name"] == "only"


def test_pin05_ordering_law():
    doc = {"categories": [{"name": "zeta", "count": 10},
                          {"name": "alpha", "count": 10},
                          {"name": "big", "count": 99}]}
    _, _, env, rc = _rep(doc)
    assert rc == 0
    order = [c["name"] for c in env["categories_detail"]]
    assert order == ["big", "alpha", "zeta"]


# --------------------------------------------------------- violations


def test_pin06_bad_json_violations():
    _, viol, _, rc = _rep({"categories": "nope"})
    assert rc == 2
    assert viol == [{"kind": "bad_json", "name": "root",
                     "detail": "categories missing or not a list"}]
    _, viol2, _, rc2 = _rep("a string")
    assert rc2 == 2
    assert viol2 == [{"kind": "bad_json", "name": "root",
                      "detail": "top level is not an object or list"}]


def test_pin07_bad_category_violations():
    doc = {"categories": [
        {"name": "", "count": 1},                    # empty name
        {"name": "neg", "count": -3},                # negative
        {"name": "bool", "count": True},             # bool rejected
        {"name": "str", "count": "9"},               # non-numeric
        {"name": "miss"},                            # missing count
        "not-an-object",                             # non-dict entry
        {"name": "ok", "count": 4}]}
    _, viol, env, rc = _rep(doc)
    assert rc == 2
    assert all(v["kind"] == "bad_category" for v in viol)
    names = [v["name"] for v in viol]
    assert names == ["0", "5", "bool", "miss", "neg", "str"]
    # only the good category survives
    assert [c["name"] for c in env["categories_detail"]] == ["ok"]


def test_pin08_empty_input():
    _, viol, env, rc = _rep({"categories": []})
    assert rc == 2
    assert viol == [{"kind": "empty_input", "name": "",
                     "detail": "no categories in input"}]
    assert env["summary"]["n_categories"] == 0
    assert env["summary"]["top_name"] is None


def test_pin09_violations_sorted_kind_name():
    doc = {"categories": [{"name": "z", "count": -1},
                          {"name": "a", "count": -1},
                          {"name": "ok", "count": 2}]}
    _, viol, _, rc = _rep(doc)
    assert rc == 2
    got = [(v["kind"], v["name"]) for v in viol]
    assert got == sorted(got)
    assert got == [("bad_category", "a"), ("bad_category", "z")]


# ----------------------------------------------------------- geometry


def _cell(root, tip_needle):
    for r in root.iter(f"{NS}rect"):
        t = r.find(f"{NS}title")
        if t is not None and tip_needle in (t.text or ""):
            return r
    raise AssertionError(f"no cell with tip {tip_needle!r}")


def test_pin10_cell_geometry_law():
    svg, _, _, rc = _rep(_example())
    root = ET.fromstring(svg)
    c = _cell(root, "hallucination: 34 failures (38.6%)")
    assert int(c.get("x")) == 40 and int(c.get("width")) == 309
    c = _cell(root, "other: 3 failures (3.4%)")
    assert int(c.get("x")) == 813 and int(c.get("width")) == 27
    # zero-width cells are never drawn
    for r in root.iter(f"{NS}rect"):
        if r.get("width") == "0" and r.find(f"{NS}title") is not None:
            raise AssertionError("zero-width cell drawn")


def test_pin11_label_law():
    svg, _, _, _ = _rep(_example())
    root = ET.fromstring(svg)
    texts = [t.text or "" for t in root.iter(f"{NS}text")]
    # wide cells (>= 90 px) carry in-cell labels
    assert "hallucination" in texts and "34 (38.6%)" in texts
    assert "timeout" in texts
    # narrow cells (refusal 82 px) have NO in-cell count label ...
    assert "9 (10.2%)" not in texts
    # ... but every category is in the legend
    assert "refusal — 9 (10.2%)" in texts
    assert "other — 3 (3.4%)" in texts


def test_pin12_accessibility_law():
    svg, _, _, _ = _rep(_example())
    root = ET.fromstring(svg)
    assert root.get("role") == "img"
    assert root.get("aria-labelledby") == "tm-title tm-desc"
    kids = list(root)
    assert kids[0].tag == f"{NS}title" and kids[0].get("id") == "tm-title"
    assert kids[1].tag == f"{NS}desc" and kids[1].get("id") == "tm-desc"
    desc = kids[1].text or ""
    assert "6 categories" in desc and "total 88 failures" in desc
    assert "hallucination" in desc and "38.6 percent" in desc


def test_pin13_zero_external_law():
    svg, _, _, _ = _rep(_example())
    assert "href=" not in svg and "src=" not in svg and "<script" not in svg
    for line in svg.splitlines():
        if "http" in line:
            assert "xmlns" in line


def test_pin14_escape_law():
    doc = {"categories": [{"name": 'a&b<c>d"e', "count": 3}]}
    svg, _, env, rc = _rep(doc)
    assert rc == 0
    assert 'a&amp;b&lt;c&gt;d&quot;e' in svg
    assert 'a&b<c>d"e' not in svg
    assert env["categories_detail"][0]["name"] == 'a&b<c>d"e'


# ------------------------------------------------------------- CLI


def test_pin15_cli_json_and_rc_law(tmp_path):
    out = tmp_path / "tm.svg"
    proc = subprocess.run(
        [sys.executable, str(TOOL), str(EXAMPLE), "--out", str(out),
         "--json"], capture_output=True, text=True)
    assert proc.returncode == 0
    env = json.loads(proc.stdout)
    assert env["schema"] == "l3-portfolio/failure-taxonomy-treemap/v1"
    assert env["summary"]["total"] == 88.0
    d = env["categories_detail"][0]
    assert d["name"] == "hallucination" and d["width_px"] == 309
    assert out.exists() and out.with_suffix(".json").exists()
    # rc 2 on violations
    bad = tmp_path / "bad.json"
    bad.write_text('{"categories": [{"name": "x", "count": -2}]}',
                   encoding="utf-8")
    proc2 = subprocess.run(
        [sys.executable, str(TOOL), str(bad), "--out", str(out)],
        capture_output=True, text=True)
    assert proc2.returncode == 2
    assert "violations: 1 (bad_category)" in proc2.stderr
    # rc 1 on unparsable JSON and on missing input
    unp = tmp_path / "un.json"
    unp.write_text("{oops", encoding="utf-8")
    proc3 = subprocess.run(
        [sys.executable, str(TOOL), str(unp), "--out", str(out)],
        capture_output=True, text=True)
    assert proc3.returncode == 1
    proc4 = subprocess.run([sys.executable, str(TOOL)],
                           capture_output=True, text=True)
    assert proc4.returncode == 1


def test_pin16_dogfood_determinism():
    run_dir = REPO / "runs" / "failure-taxonomy-treemap"
    out1 = run_dir / "tm1.svg"
    out2 = run_dir / "tm2.svg"
    texts = []
    for out in (out1, out2):
        proc = subprocess.run(
            [sys.executable, str(TOOL), str(EXAMPLE), "--out", str(out)],
            capture_output=True, text=True)
        assert proc.returncode == 0
        texts.append(out.read_text(encoding="utf-8"))
    assert texts[0] == texts[1]  # byte-identical, no wall clock
    svg = texts[0]
    assert "hallucination" in svg and "34 (38.6%)" in svg
    h = ET.fromstring(svg).get("height")
    # height law: 70 + 260 + 44 + 6*18 = 482
    assert h == "482"
    out1.unlink()
    out2.unlink()
    (run_dir / "tm1.json").unlink()
    (run_dir / "tm2.json").unlink()
