#!/usr/bin/env python3
"""Pins for latency_percentile_boxplot.py — wave 244. 17 tests, standalone
or pytest. Child-env guard: LATENCY_PERCENTILE_BOXPLOT_PINS_CHILD=1."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import latency_percentile_boxplot as m

FIXTURE = Path(__file__).resolve().parent / "latency_percentile_boxplot_example.json"
TOOL = FIXTURE.parent / "latency_percentile_boxplot.py"
CODES = ("bad_json", "bad_name", "bad_unit", "bad_runs", "bad_run",
         "bad_run_id", "bad_percentiles", "bad_percentile_value",
         "bad_order", "bad_max_p50")


def _run(rid="r1", **pct):
    base = {"p10": 10, "p25": 20, "p50": 30, "p75": 40, "p90": 50}
    base.update(pct)
    return {"id": rid, "percentiles": base}


def _doc(runs=None, name="doc", unit="ms"):
    if runs is None:
        runs = [_run()]
    return {"name": name, "unit": unit, "runs": runs}


def _code(doc=None, text=None, **kw):
    try:
        m.run(text if text is not None else json.dumps(doc), **kw)
    except m.LpbError as exc:
        return exc.code
    return None


def test_01_fixture_census_fastest_verdict():
    env, svg = m.run(FIXTURE.read_text())
    assert env["schema"] == m.SCHEMA and env["prefix"] == m.PREFIX
    assert env["census"] == {"n_runs": 3}
    assert env["fastest_run"] == {"id": "optimized", "p50": 120.0}
    assert env["vmax"] == 950.0
    assert env["verdict"] == "PASS"
    assert env["thresholds"] == {"max_p50": 500.0}
    assert env["unit"] == "ms"
    assert env["svg_sha256"] == hashlib.sha256(svg.encode()).hexdigest()


def test_02_sort_law():
    env, _ = m.run(FIXTURE.read_text())     # fixture runs are shuffled
    ids = [r["id"] for r in env["runs"]]
    assert ids == sorted(ids) == ["baseline", "optimized", "verbose"]


def test_03_fastest_tie_law():
    doc = _doc(runs=[_run("b_run"), _run("a_run")])   # equal p50=30
    env, _ = m.run(json.dumps(doc))
    assert env["fastest_run"] == {"id": "a_run", "p50": 30.0}


def test_04_order_laws():
    assert _code(doc=_doc(runs=[_run(p50=15)])) == "bad_order"
    assert _code(doc=_doc(runs=[_run(p90=35)])) == "bad_order"
    assert _code(doc=_doc(runs=[_run(p25=5)])) == "bad_order"
    assert _code(doc=_doc(runs=[_run(p10=10, p25=10, p50=10,
                                     p75=10, p90=10)])) is None


def test_05_geometry_laws():
    assert m.x_of(0.0, 950.0) == 140.0
    assert m.x_of(950.0, 950.0) == 690.0
    assert m.x_of(0.0, 0.0) == 140.0          # degenerate vmax
    assert m.x_of(475.0, 0.0) == 140.0
    prev = -1.0
    for i in range(21):
        v = i * 50.0
        x = m.x_of(v, 1000.0)
        assert x >= prev
        prev = x
    assert m.PLOT_W == 550.0 and m.SVG_W == 720.0
    assert m.ROW_H == 64.0 and m.AXIS_H == 60.0


def test_06_percentile_value_laws():
    for bad in ("50", True, float("nan"), -1.0):
        assert _code(doc=_doc(runs=[_run(p50=bad)])) == "bad_percentile_value", bad
    d = _doc()
    del d["runs"][0]["percentiles"]["p50"]
    assert _code(doc=d) == "bad_percentiles"
    d = _doc()
    d["runs"][0]["percentiles"] = "no"
    assert _code(doc=d) == "bad_percentiles"


def test_07_run_id_laws():
    assert _code(doc=_doc(runs=[_run("a"), _run("a")])) == "bad_run_id"
    assert _code(doc=_doc(runs=[_run("")])) == "bad_run_id"
    assert _code(doc=_doc(runs=[_run(5)])) == "bad_run_id"
    assert _code(doc=_doc(runs=["x"])) == "bad_run"


def test_08_container_laws():
    assert _code(text="{oops") == "bad_json"
    assert _code(text="[1]") == "bad_json"
    assert _code(doc={"unit": "ms", "runs": [_run()]}) == "bad_name"
    assert _code(doc=_doc(name="  ")) == "bad_name"
    assert _code(text=json.dumps(_doc()), name=" ") == "bad_name"
    assert _code(doc=_doc(unit="")) == "bad_unit"
    assert _code(doc=_doc(unit=5)) == "bad_unit"
    assert _code(doc=_doc(runs=[])) == "bad_runs"
    assert _code(doc={"name": "d", "unit": "ms", "runs": {}}) == "bad_runs"
    assert _code(doc=_doc(), max_p50=-1.0) == "bad_max_p50"


def test_09_all_codes_reachable():
    seen = set()
    probes = [
        dict(text="x"),
        dict(doc=_doc(name="")),
        dict(doc=_doc(unit="")),
        dict(doc=_doc(runs=[])),
        dict(doc=_doc(runs=[1])),
        dict(doc=_doc(runs=[_run("dup"), _run("dup")])),
        dict(doc=_doc(runs=[{"id": "r", "percentiles": {"p10": 1}}])),
        dict(doc=_doc(runs=[_run(p50="x")])),
        dict(doc=_doc(runs=[_run(p50=1)])),
        dict(doc=_doc(), max_p50=-0.5),
    ]
    for kw in probes:
        code = _code(**kw)
        assert code is not None, kw
        seen.add(code)
    assert seen == set(CODES), set(CODES) - seen


def test_10_determinism():
    a1, s1 = m.run(FIXTURE.read_text())
    a2, s2 = m.run(FIXTURE.read_text())
    assert a1 == a2 and s1 == s2


def test_11_verdict_inclusive_law():
    fast = _run(p50=120, p75=130, p90=140)
    env, _ = m.run(json.dumps(_doc(runs=[fast])), max_p50=120)
    assert env["verdict"] == "PASS"
    env, _ = m.run(json.dumps(_doc(runs=[fast])), max_p50=119.9)
    assert env["verdict"] == "FAIL"
    slow = _run(p50=900, p75=910, p90=950)
    env, _ = m.run(json.dumps(_doc(runs=[slow])))
    assert env["verdict"] == "FAIL" and env["thresholds"]["max_p50"] == 500.0


def test_12_rc_laws():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "fx.json"
        p.write_text(FIXTURE.read_text())
        assert m.main([str(p)]) == 0
        slowf = Path(td) / "slow.json"
        slowf.write_text(json.dumps(
            _doc(runs=[_run(p50=900, p75=910, p90=950)])))
        assert m.main([str(slowf)]) == 3
        assert m.main([str(slowf), "--fail-on-verdict"]) == 4
        assert m.main([str(Path(td) / "missing.json")]) == 2
        bad = Path(td) / "bad.json"
        bad.write_text("{oops")
        assert m.main([str(bad)]) == 2


def test_13_svg_structure():
    env, svg = m.run(FIXTURE.read_text())
    assert svg.startswith("<svg")
    assert svg.count('xmlns="http://www.w3.org/2000/svg"') == 1
    assert 'role="img"' in svg
    assert '<title id="lpb-title">' in svg
    assert '<desc id="lpb-desc">' in svg
    assert 'aria-labelledby="lpb-title lpb-desc"' in svg
    assert "<script" not in svg and "<link" not in svg and "<image" not in svg
    assert 'fill="#11131a"' in svg           # dark background rect
    assert "VERDICT: PASS" in svg
    assert "latency (ms)" in svg
    # tick labels: 0, vmax/4, vmax/2, 3vmax/4, vmax
    for tv in ("0", "237.5", "475", "712.5", "950"):
        assert ">%s</text>" % tv in svg


def test_14_accessibility_laws():
    env, svg = m.run(FIXTURE.read_text())
    for r in env["runs"]:
        assert "<title>run %s:" % r["id"] in svg
        for k in m.PCT_KEYS:
            assert "%s=%s" % (k, r["percentiles"][k]) in svg
        assert ">%s</text>" % r["id"] in svg   # id rendered as text label


def test_15_box_geometry_laws():
    env, svg = m.run(FIXTURE.read_text())
    vmax = env["vmax"]
    r = next(x for x in env["runs"] if x["id"] == "optimized")
    p = r["percentiles"]
    bx = m.x_of(p["p25"], vmax)
    bw = round(m.x_of(p["p75"], vmax) - bx, 1)
    assert 'x="%s"' % m._fmt(bx) in svg
    assert 'width="%s"' % m._fmt(bw) in svg
    mx = m.x_of(p["p50"], vmax)
    assert 'x1="%s"' % m._fmt(mx) in svg and 'x2="%s"' % m._fmt(mx) in svg
    assert 'x1="%s"' % m._fmt(m.x_of(p["p10"], vmax)) in svg
    assert 'x2="%s"' % m._fmt(m.x_of(p["p90"], vmax)) in svg


def test_16_escaping_law():
    svg = m.run(json.dumps(_doc(runs=[_run("a<b>run")])))[1]
    assert "a&lt;b&gt;run" in svg
    assert "<b>run" not in svg


def test_17_cli_flags_and_runner():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "box.svg"
        r = subprocess.run([sys.executable, str(TOOL), str(FIXTURE),
                            "--out", str(out), "--json",
                            "--name", "cli-test-latency"],
                           capture_output=True, text=True)
        assert r.returncode == 0
        env = json.loads(r.stdout)
        assert env["benchmark"] == "cli-test-latency"
        body = out.read_text()
        assert body.startswith("<svg")
        assert env["svg_sha256"] == hashlib.sha256(
            body.encode()).hexdigest()
    if os.environ.get("LATENCY_PERCENTILE_BOXPLOT_PINS_CHILD") == "1":
        return
    r = subprocess.run([sys.executable, __file__],
                       capture_output=True, text=True,
                       env=dict(os.environ,
                                LATENCY_PERCENTILE_BOXPLOT_PINS_CHILD="1"))
    assert r.returncode == 0, r.stderr
    assert "17 passed" in r.stdout


def _main():
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_")]
    fails = 0
    for t in tests:
        try:
            t()
            print("ok   %s" % t.__name__)
        except AssertionError as exc:
            fails += 1
            print("FAIL %s: %s" % (t.__name__, exc))
    print("%d passed" % (len(tests) - fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(_main())
