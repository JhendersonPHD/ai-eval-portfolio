"""Pins for tools/pass_at_k_curve_svg.py — pass@k binomial curve CLI (wave 188)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).parent
TOOL = REPO / "tools" / "pass_at_k_curve_svg.py"
EXAMPLE = REPO / "tools" / "pass_at_k_example.json"


def _load():
    spec = importlib.util.spec_from_file_location("pak", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pak = _load()
NS = "{http://www.w3.org/2000/svg}"

# example: arithmetic n=4 c=3, sorting n=6 c=4, regex n=2 c=1
# aggregate pass@1 = (75.0 + 66.6667 + 50.0)/3 = 63.8889
# geometry: ML=56 PW=820 max_k=6 -> x(k) = 56 + 164*(k-1)


def _rep(doc, title="Pass@k"):
    svg, html, viol, env, rc = pak.build_report(doc, title)
    return svg, html, viol, env, rc


def _example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


# ------------------------------------------------------------- golden


def test_pin01_golden_clean_run():
    svg, html, viol, env, rc = _rep(_example())
    assert rc == 0 and viol == []
    assert env["schema"] == "l3-portfolio/pass-at-k-curve/v1"
    s = env["summary"]
    assert s == {"n_problems": 3, "total_trials": 12,
                 "mean_pass_at_1": 63.8889, "max_k": 6}
    assert [r["k"] for r in env["curve"]] == [1, 2, 3, 4, 5, 6]
    k1 = env["curve"][0]
    assert k1["mean"] == 63.8889 and k1["contributors"] == 3
    # input order preserved in detail + legend
    assert [d["name"] for d in env["problems_detail"]] == [
        "arithmetic", "sorting", "regex"]
    assert "<svg" in svg and "</svg>" in svg and "<!DOCTYPE html>" in html


def test_pin02_estimator_law():
    f = pak.pass_at_k
    # 1 - C(n-c,k)/C(n,k), exact
    assert abs(f(4, 3, 1) - 0.75) < 1e-12        # 1 - C(1,1)/C(4,1)
    assert abs(f(6, 4, 1) - 2 / 3) < 1e-12       # 1 - C(2,1)/C(6,1)
    assert abs(f(6, 4, 2) - 14 / 15) < 1e-12     # 1 - C(2,2)/C(6,2)
    assert f(4, 3, 2) == 1.0                     # k > n-c -> 1
    assert f(2, 1, 2) == 1.0                     # k > n-c -> 1
    assert f(4, 4, 1) == 1.0                     # all correct
    assert f(3, 0, 1) == 0.0                     # never correct
    try:
        f(2, 1, 3)
        raise AssertionError("k > n must raise")
    except ValueError:
        pass


def test_pin03_curve_and_contributor_laws():
    _, _, _, env, rc = _rep(_example())
    assert rc == 0
    curve = {r["k"]: r for r in env["curve"]}
    # contributors = #{problems with n >= k}
    assert curve[2]["contributors"] == 3
    assert curve[3]["contributors"] == 2   # regex (n=2) drops out
    assert curve[6]["contributors"] == 1
    # per-problem curves monotone non-decreasing in k
    for d in env["problems_detail"]:
        vals = [d["curve"][str(k)] for k in range(1, d["n_trials"] + 1)]
        assert vals == sorted(vals)
    # arithmetic pass@k: 75, 100, 100, 100 ; regex: 50, 100
    arith = next(d for d in env["problems_detail"]
                 if d["name"] == "arithmetic")
    assert [arith["curve"][str(k)] for k in (1, 2)] == [75.0, 100.0]


def test_pin04_pass_at_1_law():
    _, _, _, env, _ = _rep(_example())
    p1 = {d["name"]: d["pass_at_1"] for d in env["problems_detail"]}
    assert p1["arithmetic"] == 75.0          # 3/4
    assert p1["sorting"] == 66.6667          # round(4/6*100, 4)
    assert p1["regex"] == 50.0               # 1/2
    assert env["summary"]["mean_pass_at_1"] == 63.8889
    # totals law
    for d in env["problems_detail"]:
        assert d["n_correct"] <= d["n_trials"]


# --------------------------------------------------------- violations


def test_pin05_bad_json_violations():
    _, _, viol, _, rc = _rep({"problems": "nope"})
    assert rc == 2
    assert viol == [{"kind": "bad_json", "name": "root",
                     "detail": "problems missing or not a list"}]
    _, _, viol2, _, rc2 = _rep("a string")
    assert rc2 == 2
    assert viol2 == [{"kind": "bad_json", "name": "root",
                      "detail": "top level is not an object or list"}]


def test_pin06_bad_problem_violations():
    doc = {"problems": [
        "not-an-object",                        # idx 0
        {"name": "", "outcomes": [1]},          # idx 1 empty name
        {"outcomes": [1]},                      # idx 2 missing name
        {"name": "no-oc"},                      # idx 3 missing outcomes
        {"name": "empty", "outcomes": []},      # idx 4
        {"name": "vals", "outcomes": [1, 2]},   # idx 5 bad value
        {"name": "str", "outcomes": ["1"]},     # idx 6
        {"name": "ok", "outcomes": [True, 0]},  # bool accepted
    ]}
    _, _, viol, env, rc = _rep(doc)
    assert rc == 2
    assert all(v["kind"] == "bad_problem" for v in viol)
    names = [v["name"] for v in viol]
    assert names == ["0", "1", "2", "empty", "no-oc", "str", "vals"]
    details = {v["name"]: v["detail"] for v in viol}
    assert details["vals"] == "outcome at index 1 not 0/1"
    assert details["str"] == "outcome at index 0 not 0/1"
    # only the bool-outcome problem survives, bools coerced to ints
    assert [d["name"] for d in env["problems_detail"]] == ["ok"]
    assert env["problems_detail"][0]["n_correct"] == 1


def test_pin07_empty_input():
    _, _, viol, env, rc = _rep({"problems": []})
    assert rc == 2
    assert viol == [{"kind": "empty_input", "name": "",
                     "detail": "no problems in input"}]
    assert env["summary"] == {"n_problems": 0, "total_trials": 0,
                              "mean_pass_at_1": 0.0, "max_k": 0}
    assert env["curve"] == []
    _, _, viol2, _, rc2 = _rep([])
    assert rc2 == 2 and viol2 == viol


def test_pin08_violations_sorted_kind_name():
    doc = {"problems": [{"name": "z", "outcomes": [2]},
                        {"name": "a", "outcomes": [2]}]}
    _, _, viol, _, rc = _rep(doc)
    assert rc == 2
    got = [(v["kind"], v["name"]) for v in viol]
    assert got == sorted(got)
    assert got == [("bad_problem", "a"), ("bad_problem", "z")]


# ----------------------------------------------------------- geometry


def _agg_markers(root):
    return [c for c in root.iter(f"{NS}circle")
            if c.get("r") == "4"]


def test_pin09_geometry_law():
    svg, _, _, _, rc = _rep(_example())
    root = ET.fromstring(svg)
    agg = _agg_markers(root)
    assert len(agg) == 6                     # one per curve row
    xs = [int(c.get("cx")) for c in agg]
    assert xs == [56, 220, 384, 548, 712, 876]   # 56 + 164*(k-1)
    # y_of(63.8889) = round(56 + 0.361111*280) = 157
    assert int(agg[0].get("cy")) == 157
    # y_of(100.0) = 56 (top gridline)
    assert int(agg[-1].get("cy")) == 56
    # per-problem markers r=3 exist for every trial count
    small = [c for c in root.iter(f"{NS}circle") if c.get("r") == "3"]
    assert len(small) == 4 + 6 + 2


def test_pin10_tooltip_law():
    svg, _, _, _, _ = _rep(_example())
    root = ET.fromstring(svg)
    titles = [t.text or "" for t in root.iter(f"{NS}title")]
    assert "k=1: mean 63.9% over 3 problems" in titles
    assert "k=6: mean 100.0% over 1 problems" in titles
    assert "arithmetic: pass@1 = 75.0%" in titles
    assert "regex: pass@2 = 100.0%" in titles


def test_pin11_accessibility_law():
    svg, _, _, _, _ = _rep(_example())
    root = ET.fromstring(svg)
    assert root.get("role") == "img"
    assert root.get("aria-labelledby") == "pk-title pk-desc"
    kids = list(root)
    assert kids[0].tag == f"{NS}title" and kids[0].get("id") == "pk-title"
    assert kids[1].tag == f"{NS}desc" and kids[1].get("id") == "pk-desc"
    desc = kids[1].text or ""
    assert "3 problems" in desc and "12 trials" in desc
    assert "63.9 percent" in desc and "k=1..6" in desc


def test_pin12_zero_external_and_html_law():
    svg, html, _, _, _ = _rep(_example())
    for doc in (svg, html):
        assert "href=" not in doc and "<script" not in doc
        for line in doc.splitlines():
            if "http" in line:
                assert "xmlns" in line
    assert html.startswith("<!DOCTYPE html>")
    assert '<html lang="en">' in html
    assert '<meta charset="utf-8">' in html
    assert "<svg" in html and "</svg>" in html
    assert "<link" not in html


# ------------------------------------------------------------- escape


def test_pin13_escape_law():
    doc = {"problems": [{"name": 'a&b<c>d"e', "outcomes": [1, 0]}]}
    svg, html, _, env, rc = _rep(doc)
    assert rc == 0
    assert 'a&amp;b&lt;c&gt;d&quot;e' in svg
    assert 'a&b<c>d"e' not in svg
    assert 'a&amp;b&lt;c&gt;d&quot;e' in html
    assert env["problems_detail"][0]["name"] == 'a&b<c>d"e'


# ------------------------------------------------------------- CLI


def test_pin14_cli_json_and_rc_law(tmp_path):
    out = tmp_path / "pk.svg"
    proc = subprocess.run(
        [sys.executable, str(TOOL), str(EXAMPLE), "--out", str(out),
         "--json"], capture_output=True, text=True)
    assert proc.returncode == 0
    env = json.loads(proc.stdout)
    assert env["schema"] == "l3-portfolio/pass-at-k-curve/v1"
    assert env["summary"]["mean_pass_at_1"] == 63.8889
    # html + envelope land next to --out by default
    assert out.exists()
    assert out.with_suffix(".html").exists()
    assert out.with_suffix(".json").exists()
    # rc 2 on violations
    bad = tmp_path / "bad.json"
    bad.write_text('{"problems": [{"name": "x", "outcomes": []}]}',
                   encoding="utf-8")
    proc2 = subprocess.run(
        [sys.executable, str(TOOL), str(bad), "--out", str(out)],
        capture_output=True, text=True)
    assert proc2.returncode == 2
    assert "violations: 1 (bad_problem)" in proc2.stderr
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


def test_pin15_dogfood_determinism():
    run_dir = REPO / "runs" / "pass-at-k-curve"
    out1 = run_dir / "pk1.svg"
    out2 = run_dir / "pk2.svg"
    blobs = []
    for out in (out1, out2):
        proc = subprocess.run(
            [sys.executable, str(TOOL), str(EXAMPLE), "--out", str(out)],
            capture_output=True, text=True)
        assert proc.returncode == 0
        blobs.append((out.read_text(encoding="utf-8"),
                      out.with_suffix(".html").read_text(encoding="utf-8")))
    assert blobs[0] == blobs[1]   # byte-identical svg AND html
    svg = blobs[0][0]
    assert "aggregate pass@k" in svg and "63.9%" in svg
    # height law: legend_y0 = 56+280+40 = 376; h = 376 + 18*4 + 22 = 470
    assert ET.fromstring(svg).get("height") == "470"
    for out in (out1, out2):
        out.unlink()
        out.with_suffix(".html").unlink()
        out.with_suffix(".json").unlink()


def test_pin16_html_wrapper_law():
    doc = _example()
    svg, html, _, env, _ = _rep(doc, title="My <Pass@k> Report")
    assert html == pak.render_html("My <Pass@k> Report", svg)
    assert "<title>My &lt;Pass@k&gt; Report</title>" in html
    # empty input still renders a valid (zero-curve) report
    svg2, html2, _, _, rc2 = _rep({"problems": []})
    assert rc2 == 2
    assert ET.fromstring(svg2).get("role") == "img"
    assert "<svg" in html2 and "no trials." in html2
