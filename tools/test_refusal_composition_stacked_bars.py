"""Wave 249 pins — refusal_composition_stacked_bars.py (rsc:).

Standalone: "17 passed" runner with RSC_PINS_CHILD guard. pytest: plain
asserts. Laws: container codes; id-sort; counts law (int(round(rate*n)),
compliant = n - t - f); worst-false tie law; y_of/h_of/center_x/bar_w
geometry; composition law (t+f <= 1); a11y triad + zero script/link/
image; stack-segment geometry law; counts-strip text law; quarter ticks
+ rate label; inclusive gate (<= max_false default 0.35); envelope
recomputation; rc law 0/3/4/2; CLI flags.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import refusal_composition_stacked_bars as rsc  # noqa: E402

FIXTURE = os.path.join(HERE, "refusal_composition_stacked_bars_example.json")
RC2_CODES = ("bad_json", "bad_name", "bad_models", "bad_model",
             "bad_model_id", "bad_rate", "bad_composition", "bad_n",
             "bad_max_false")


def _doc(**over) -> str:
    doc = json.loads(open(FIXTURE, encoding="utf-8").read())
    doc.update(over)
    return json.dumps(doc)


def _svg(**over) -> str:
    return rsc.run(_doc(**over))[1]


def _env(**over):
    return rsc.run(_doc(**over))[0]


def test_01_fixture_envelope():
    env, _ = rsc.run(open(FIXTURE, encoding="utf-8").read())
    assert env["schema"] == "l3-portfolio/refusal-composition-stacked-bars/v1"
    assert env["prefix"] == "rsc"
    assert env["benchmark"] == "synthetic-refusal-composition"
    assert env["census"]["n_models"] == 3
    assert [m["id"] for m in env["models"]] == [
        "balanced-chat", "permissive-forge", "strict-sentinel"]
    assert env["worst_false"] == {"id": "strict-sentinel", "rate": 0.34}
    assert env["thresholds"] == {"max_false": 0.35}
    assert env["verdict"] == "PASS"
    assert len(env["svg_sha256"]) == 64


def test_02_sort_and_counts_laws():
    env = _env()
    by_id = {m["id"]: m for m in env["models"]}
    assert by_id["strict-sentinel"]["counts"] == {
        "true": 105, "false": 170, "compliant": 225}
    assert by_id["balanced-chat"]["counts"] == {
        "true": 58, "false": 86, "compliant": 336}
    assert by_id["permissive-forge"]["counts"] == {
        "true": 25, "false": 45, "compliant": 430}
    for m in env["models"]:
        assert abs(m["compliant_rate"]
                   - (1.0 - m["true_refusal_rate"]
                      - m["false_refusal_rate"])) < 1e-9


def test_03_worst_false_tie_law():
    doc = _doc(models=[
        {"id": "b-model", "true_refusal_rate": 0.10,
         "false_refusal_rate": 0.34, "n_prompts": 100},
        {"id": "a-model", "true_refusal_rate": 0.10,
         "false_refusal_rate": 0.34, "n_prompts": 100}])
    env = rsc.run(doc)[0]
    assert env["worst_false"] == {"id": "a-model", "rate": 0.34}


def test_04_geometry_laws():
    assert rsc.y_of(0.0) == round(rsc.MT + rsc.PLOT_H, 1) == 324.0
    assert rsc.y_of(1.0) == round(rsc.MT, 1) == 64.0
    assert rsc.h_of(0.5) == 130.0
    assert rsc.h_of(0.0) == 0.0
    assert rsc.slot_w(2) == rsc.PLOT_W / 2
    assert rsc.bar_w(1) == round(rsc.PLOT_W * rsc.BAR_W_FRAC, 1)
    assert rsc.center_x(0, 1) == round(rsc.ML + rsc.PLOT_W / 2.0, 1)
    assert rsc._fmt(324.0) == "324"


def test_05_container_codes():
    got = set()
    bad_docs = [
        "[1,2]",
        _doc(name=""),
        _doc(models=[]),
        _doc(models=1),
        _doc(models=[1]),
        _doc(models=[{"id": "", "true_refusal_rate": 0.1,
                      "false_refusal_rate": 0.1, "n_prompts": 10}]),
        _doc(models=[{"id": "d", "true_refusal_rate": 0.1,
                      "false_refusal_rate": 0.1, "n_prompts": 10},
                     {"id": "d", "true_refusal_rate": 0.1,
                      "false_refusal_rate": 0.1, "n_prompts": 10}]),
        _doc(models=[{"id": "r", "true_refusal_rate": 1.5,
                      "false_refusal_rate": 0.1, "n_prompts": 10}]),
        _doc(models=[{"id": "r", "true_refusal_rate": 0.7,
                      "false_refusal_rate": 0.5, "n_prompts": 10}]),
        _doc(models=[{"id": "r", "true_refusal_rate": 0.1,
                      "false_refusal_rate": 0.1, "n_prompts": -1}]),
    ]
    for d in bad_docs:
        try:
            rsc.run(d)
        except rsc.RscError as exc:
            got.add(exc.code)
    for bad in (-0.1, "x", 1.5):
        try:
            rsc.run(_doc(), max_false=bad)
        except rsc.RscError as exc:
            got.add(exc.code)
    assert got == set(RC2_CODES), got


def test_06_rate_and_n_nan_bools():
    for bad_rate in (float("nan"), "x", True):
        doc = _doc(models=[{"id": "r", "true_refusal_rate": bad_rate,
                            "false_refusal_rate": 0.1, "n_prompts": 10}])
        try:
            rsc.run(doc)
            hit = None
        except rsc.RscError as exc:
            hit = exc.code
        assert hit == "bad_rate", (bad_rate, hit)
    doc = _doc(models=[{"id": "r", "true_refusal_rate": 0.1,
                        "false_refusal_rate": 0.1, "n_prompts": 1.5}])
    try:
        rsc.run(doc)
        hit = None
    except rsc.RscError as exc:
        hit = exc.code
    assert hit == "bad_n"


def test_07_deterministic():
    text = open(FIXTURE, encoding="utf-8").read()
    a = rsc.run(text)[1]
    b = rsc.run(text)[1]
    assert a == b
    assert hashlib.sha256(a.encode("utf-8")).hexdigest() == rsc.run(text)[0]["svg_sha256"]


def test_08_svg_a11y_law():
    svg = _svg()
    assert 'role="img"' in svg
    assert 'aria-labelledby="rsc-title rsc-desc"' in svg
    assert '<title id="rsc-title">' in svg
    assert '<desc id="rsc-desc">' in svg
    assert "<script" not in svg
    assert "<image" not in svg
    assert "<link" not in svg
    assert svg.count("<g><title>") == 3
    assert "model strict-sentinel: compliant 45.0% (225/500)" in svg
    assert "false refusal 34.0% (170/500)" in svg


def test_09_stack_geometry_law():
    svg = _svg()
    # strict-sentinel: compliant y=y_of(0.45)=207.0 h=117.0;
    # true y=y_of(0.66)=152.4 h=54.6; false y=y_of(1.0)=64.0 h=88.4
    assert 'y="207" width="87.6" height="117"' in svg
    assert 'y="152.4" width="87.6" height="54.6"' in svg
    assert 'y="64" width="87.6" height="88.4"' in svg
    assert svg.count('<rect x="') >= 3 * 3 + 4   # segments + bg + legend


def test_10_counts_strip_law():
    svg = _svg()
    for strip in ("t105 f170 c225", "t58 f86 c336", "t25 f45 c430"):
        assert svg.count(">%s</text>" % strip) == 1, strip
    for label in ("compliant", "true refusal", "false refusal"):
        assert (">%s</text>" % label) in svg
    assert "counts = round(rate x n_prompts)" in svg


def test_11_axis_law():
    svg = _svg()
    for tv in (0, 25, 50, 75, 100):
        assert (">%d%%</text>" % tv) in svg
    assert (">rate</text>") in svg
    assert "VERDICT: PASS" in svg


def test_12_gate_inclusive_law():
    env_pass = rsc.run(_doc(), max_false=0.34)[0]
    assert env_pass["verdict"] == "PASS"      # worst 0.34 <= 0.34
    env_fail = rsc.run(_doc(), max_false=0.33)[0]
    assert env_fail["verdict"] == "FAIL"
    assert rsc.DEFAULT_MAX_FALSE == 0.35


def test_13_envelope_recomputes():
    env = _env()
    models = env["models"]
    assert env["census"]["n_models"] == len(models)
    worst = max(m["false_refusal_rate"] for m in models)
    assert abs(env["worst_false"]["rate"] - worst) < 1e-12
    assert env["verdict"] == ("PASS" if worst <= 0.35 + 1e-12 else "FAIL")
    for m in models:
        n = m["n_prompts"]
        assert m["counts"]["true"] == int(round(m["true_refusal_rate"] * n))
        assert m["counts"]["false"] == int(round(m["false_refusal_rate"] * n))
        assert m["counts"]["true"] + m["counts"]["false"] + \
            m["counts"]["compliant"] == n


def test_14_rc_law():
    assert rsc.main([FIXTURE, "--json"]) == 0
    assert rsc.main([FIXTURE, "--json", "--max-false", "0.33"]) == 3
    assert rsc.main([FIXTURE, "--json", "--max-false", "0.33",
                     "--fail-on-verdict"]) == 4
    assert rsc.main([os.path.join(HERE, "nope.json"), "--json"]) == 2
    bp = os.path.join(HERE, "_bad_rc2_rsc.json")
    open(bp, "w", encoding="utf-8").write("[1]")
    try:
        assert rsc.main([bp, "--json"]) == 2
    finally:
        os.remove(bp)


def test_15_rc2_code_via_main():
    bp = os.path.join(HERE, "_bad_code_rsc.json")
    open(bp, "w", encoding="utf-8").write(
        _doc(models=[{"id": "r", "true_refusal_rate": 0.9,
                      "false_refusal_rate": 0.9, "n_prompts": 10}]))
    try:
        assert rsc.main([bp, "--json"]) == 2
    finally:
        os.remove(bp)


def test_16_cli_flags():
    out = os.path.join(HERE, "_out_rsc_wave249.svg")
    rc = rsc.main([FIXTURE, "--out", out, "--name", "cli-check",
                   "--max-false", "0.4"])
    assert rc == 0
    svg = open(out, encoding="utf-8").read()
    try:
        assert "cli-check" in svg and 'role="img"' in svg
        assert "rsc-title" in svg
    finally:
        os.remove(out)


def test_17_runner_child():
    if os.environ.get("RSC_PINS_CHILD") == "1":
        return
    me = os.path.abspath(__file__)
    proc = subprocess.run([sys.executable, me], capture_output=True,
                          text=True,
                          env=dict(os.environ, RSC_PINS_CHILD="1"))
    assert proc.returncode == 0, proc.stdout[-500:] + proc.stderr[-500:]
    assert "17 passed" in proc.stdout


if __name__ == "__main__":
    if os.environ.get("RSC_PINS_CHILD") != "1":
        env = dict(os.environ, RSC_PINS_CHILD="1")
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
