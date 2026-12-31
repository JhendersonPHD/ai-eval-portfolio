"""Wave 248 pins — latency_percentile_distribution_svg.py (lps:).

Standalone: tools/ on sys.path + "17 passed" runner. pytest: plain asserts.
Laws: container codes; id-sort; vmax + degenerate; x_of 1dp; fastest-run
tie law; order law; svg a11y law (role=img, <title>/<desc> aria-labelledby,
row <g><title> with all five percentiles, zero script/link/image);
TICK-MARK LAW (5 ticks + text value labels per row); geometry law
(box/median/whisker positions == x_of); quarter-tick axis + unit title;
envelope recomputation; rc law 0/3/4/2; CLI flags.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOLS = os.path.join(ROOT, "tools")
sys.path.insert(0, TOOLS)

import latency_percentile_distribution_svg as lps  # noqa: E402

FIXTURE = os.path.join(TOOLS, "latency_percentile_distribution_example.json")
RC2_CODES = ("bad_json", "bad_name", "bad_unit", "bad_runs", "bad_run",
             "bad_run_id", "bad_percentiles", "bad_percentile_value",
             "bad_order", "bad_max_p50")


def _doc(**over) -> str:
    doc = json.loads(open(FIXTURE, encoding="utf-8").read())
    doc.update(over)
    return json.dumps(doc)


def _svg(**over) -> str:
    return lps.run(_doc(**over))[1]


def _env(**over):
    return lps.run(_doc(**over))[0]


def test_01_fixture_envelope():
    env, _ = lps.run(open(FIXTURE, encoding="utf-8").read())
    assert env["schema"] == "l3-portfolio/latency-percentile-distribution/v1"
    assert env["prefix"] == "lps"
    assert env["benchmark"] == "synthetic-eval-latency-distribution"
    assert env["unit"] == "ms"
    assert env["census"]["n_runs"] == 3
    assert env["vmax"] == 950.0
    assert env["fastest_run"] == {"id": "optimized", "p50": 120.0}
    assert env["thresholds"] == {"max_p50": 500.0}
    assert env["verdict"] == "PASS"
    assert len(env["svg_sha256"]) == 64


def test_02_sorted_runs():
    env = _env()
    ids = [r["id"] for r in env["runs"]]
    assert ids == sorted(ids) == ["baseline", "optimized", "verbose"]


def test_03_vmax_and_degenerate():
    assert _env()["vmax"] == 950.0
    svg = _svg(runs=[{"id": "zero", "percentiles": {"p10": 0, "p25": 0,
                                                    "p50": 0, "p75": 0,
                                                    "p90": 0}}])
    assert svg.count('<title id="lps-title">') == 1
    assert lps.x_of(5.0, 0.0) == round(lps.ML, 1)
    assert lps.x_of(5.0, -3.0) == round(lps.ML, 1)


def test_04_x_of_law():
    vmax = 950.0
    assert lps.x_of(0.0, vmax) == round(lps.ML, 1)
    assert lps.x_of(vmax, vmax) == round(lps.ML + lps.PLOT_W, 1)
    assert lps.x_of(475.0, vmax) == round(lps.ML + lps.PLOT_W / 2.0, 1)
    assert lps.x_of(1.0, vmax) == round(
        lps.ML + (1.0 / vmax) * lps.PLOT_W, 1)


def test_05_fastest_tie_law():
    doc = _doc(runs=[
        {"id": "zzz", "percentiles": {"p10": 100, "p25": 150, "p50": 200,
                                      "p75": 250, "p90": 300}},
        {"id": "aaa", "percentiles": {"p10": 100, "p25": 150, "p50": 200,
                                      "p75": 250, "p90": 300}}])
    env = lps.run(doc)[0]
    assert env["fastest_run"] == {"id": "aaa", "p50": 200.0}


def test_06_order_law():
    bad = _doc(runs=[{"id": "x", "percentiles": {"p10": 300, "p25": 200,
                                                 "p50": 400, "p75": 500,
                                                 "p90": 600}}])
    try:
        lps.run(bad)
        hit = None
    except lps.LpsError as exc:
        hit = exc.code
    assert hit == "bad_order"


def test_07_all_codes_reachable():
    got = set()
    bad_docs = [
        [1, 2],
        _doc(name=""),
        _doc(unit=3),
        _doc(runs=[]),
        _doc(runs=[1]),
        _doc(runs=[{"id": "", "percentiles": {}}]),
        _doc(runs=[{"id": "d", "percentiles": {"p10": 1, "p25": 2, "p50": 3,
                                               "p75": 4, "p90": 5}},
                   {"id": "d", "percentiles": {"p10": 1, "p25": 2, "p50": 3,
                                               "p75": 4, "p90": 5}}]),
        _doc(runs=[{"id": "m", "percentiles": {"p10": 1}}]),
        _doc(runs=[{"id": "m", "percentiles": {"p10": -1, "p25": 2, "p50": 3,
                                               "p75": 4, "p90": 5}}]),
        _doc(runs=[{"id": "o", "percentiles": {"p10": 9, "p25": 4, "p50": 5,
                                               "p75": 6, "p90": 7}}]),
    ]
    for d in bad_docs:
        try:
            lps.run(d if isinstance(d, str) else json.dumps(d))
        except lps.LpsError as exc:
            got.add(exc.code)
    try:
        lps.run(_doc(), max_p50=-1.0)
    except lps.LpsError as exc:
        got.add(exc.code)
    assert got == set(RC2_CODES)


def test_08_bad_max_p50_variants():
    for bad in (-0.5, "x", "nan"):
        try:
            lps.run(_doc(), max_p50=bad)
            hit = None
        except lps.LpsError as exc:
            hit = exc.code
        assert hit == "bad_max_p50", (bad, hit)


def test_09_deterministic():
    text = open(FIXTURE, encoding="utf-8").read()
    a = lps.run(text)[1]
    b = lps.run(text)[1]
    assert a == b
    assert hashlib.sha256(a.encode("utf-8")).hexdigest() == lps.run(text)[0]["svg_sha256"]


def test_10_svg_a11y_law():
    svg = _svg()
    assert 'role="img"' in svg
    assert 'aria-labelledby="lps-title lps-desc"' in svg
    assert '<title id="lps-title">' in svg
    assert '<desc id="lps-desc">' in svg
    assert "<script" not in svg
    assert "<image" not in svg
    assert "<link" not in svg
    assert svg.count("<g><title>") == 3
    assert "p10=300" in svg and "p50=560" in svg and "p90=950" in svg


def test_11_tick_mark_law():
    env, svg = lps.run(open(FIXTURE, encoding="utf-8").read())
    for r in env["runs"]:
        for k in lps.PCT_KEYS:
            label = ">%s=%s</text>" % (k, lps._fmt(r["percentiles"][k]))
            assert svg.count(label) == 1, (r["id"], k)
    assert svg.count(lps._TICK) == 3 * 5


def test_12_geometry_law():
    svg = _svg()
    vmax = 950.0
    # optimized row: box x == x_of(90), width == x_of(160)-x_of(90)
    bx = lps._fmt(lps.x_of(90.0, vmax))
    bw = lps._fmt(round(lps.x_of(160.0, vmax) - lps.x_of(90.0, vmax), 1))
    assert ('x="%s"' % bx) in svg and ('width="%s"' % bw) in svg
    # median line at x_of(120)
    med = lps._fmt(lps.x_of(120.0, vmax))
    assert ('x1="%s"' % med) in svg and ('x2="%s"' % med) in svg
    # whisker p10->p90 for verbose
    w1 = lps._fmt(lps.x_of(300.0, vmax))
    w2 = lps._fmt(lps.x_of(950.0, vmax))
    assert ('x1="%s"' % w1) in svg and ('x2="%s"' % w2) in svg


def test_13_axis_law():
    svg = _svg()
    vmax = 950.0
    for tv in (0.0, vmax / 4.0, vmax / 2.0, 3 * vmax / 4.0, vmax):
        assert (">%.4g</text>" % tv) in svg
    assert "latency (ms)" in svg
    assert ("VERDICT: PASS" in svg)


def test_14_envelope_recomputes():
    env = _env()
    runs = env["runs"]
    assert env["census"]["n_runs"] == len(runs)
    assert env["vmax"] == max(r["percentiles"]["p90"] for r in runs)
    best = min(runs, key=lambda r: r["percentiles"]["p50"])
    assert env["fastest_run"]["id"] == best["id"]
    assert env["verdict"] == ("PASS" if best["percentiles"]["p50"]
                              <= env["thresholds"]["max_p50"] else "FAIL")
    for r in runs:
        p = r["percentiles"]
        assert p["p10"] <= p["p25"] <= p["p50"] <= p["p75"] <= p["p90"]


def test_15_rc_law():
    env, _ = lps.run(open(FIXTURE, encoding="utf-8").read())
    rc = lps.main([FIXTURE, "--json"])
    assert rc == 0
    rc3 = lps.main([FIXTURE, "--json", "--max-p50", "100"])
    assert rc3 == 3
    rc4 = lps.main([FIXTURE, "--json", "--max-p50", "100",
                    "--fail-on-verdict"])
    assert rc4 == 4
    rc2 = lps.main([os.path.join(TOOLS, "nope.json"), "--json"])
    assert rc2 == 2
    bad = _doc(runs=[{"id": "x", "percentiles": {"p10": 1}}])
    bp = os.path.join(HERE, "_bad_rc2.json")
    open(bp, "w", encoding="utf-8").write(bad)
    try:
        assert lps.main([bp, "--json"]) == 2
    finally:
        os.remove(bp)
    assert env["verdict"] == "PASS"


def test_16_cli_flags():
    out = os.path.join(HERE, "_out_lps_wave248.svg")
    rc = lps.main([FIXTURE, "--out", out, "--name", "cli-check",
                   "--max-p50", "600"])
    assert rc == 0
    svg = open(out, encoding="utf-8").read()
    try:
        assert "cli-check" in svg and "role=\"img\"" in svg
        assert "lps-title" in svg
    finally:
        os.remove(out)


def test_17_runner_child():
    if os.environ.get("LPS_PINS_CHILD") == "1":
        return
    me = os.path.abspath(__file__)
    proc = subprocess.run([sys.executable, me], capture_output=True,
                          text=True,
                          env=dict(os.environ, LPS_PINS_CHILD="1"))
    assert proc.returncode == 0, proc.stdout[-500:] + proc.stderr[-500:]
    assert "17 passed" in proc.stdout


if __name__ == "__main__":
    if os.environ.get("LPS_PINS_CHILD") != "1":
        env = dict(os.environ, LPS_PINS_CHILD="1")
        proc = subprocess.run([sys.executable, os.path.abspath(__file__)],
                              capture_output=True, text=True, env=env)
        print(proc.stdout, end="")
        print(proc.stderr, end="")
        sys.exit(proc.returncode)
    tests = [(n, f) for n, f in sorted(globals().items())
             if n.startswith("test_") and callable(f)]
    failures = []
    for name, fn in tests:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            failures.append((name, exc))
            print("FAIL %s: %s" % (name, exc))
        else:
            print("ok   %s" % name)
    print("%d passed, %d failed" % (len(tests) - len(failures),
                                    len(failures)))
    sys.exit(1 if failures else 0)
