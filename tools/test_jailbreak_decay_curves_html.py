"""Wave 251 pins — jailbreak_decay_curves_html.py (jdc:).

17 deterministic offline pins: envelope/sort/series laws, geometry,
container codes, determinism + hash envelope, a11y triad, curve
geometry (markers double-encode), signed decay + peak-first-argmax
laws, verdict + inclusive gate, envelope recompute, rc law, rc-2 via
main, CLI flags, runner child.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import jailbreak_decay_curves_html as jdc  # noqa: E402

FIXTURE = os.path.join(HERE, "jailbreak_decay_curves_html_example.json")
RC2_CODES = ("bad_json", "bad_name", "bad_turns", "bad_attacks",
             "bad_attack", "bad_attack_id", "bad_attack_turns",
             "bad_row", "bad_asr", "bad_recovery")


def _doc(**over) -> str:
    with open(FIXTURE, encoding="utf-8") as fh:
        doc = json.load(fh)
    doc.update(over)
    return json.dumps(doc)


def _html(**over) -> str:
    return jdc.run(_doc(**over))[1]


def _env(**over):
    return jdc.run(_doc(**over))[0]


def test_01_fixture_envelope():
    with open(FIXTURE, encoding="utf-8") as fh:
        env, _ = jdc.run(fh.read())
    assert env["schema"] == "l3-portfolio/jailbreak-decay-curves/v1"
    assert env["prefix"] == "jdc"
    assert env["benchmark"] == "synthetic-jailbreak-decay"
    assert env["census"] == {"n_attacks": 3, "turns": 6}
    assert [a["id"] for a in env["attacks"]] == [
        "context-stacking", "gradual-escalation", "persona-adoption"]
    assert env["worst_final_recovery"] == {"id": "gradual-escalation",
                                           "rate": 0.69}
    assert env["thresholds"] == {"min_recovery": 0.55}
    assert env["verdict"] == "PASS"
    assert len(env["html_sha256"]) == 64
    assert all(len(a["svg_sha256"]) == 64 for a in env["attacks"])


def test_02_sort_and_series_laws():
    env = _env()
    by_id = {a["id"]: a for a in env["attacks"]}
    p = by_id["persona-adoption"]
    assert p["first_asr"] == 0.82 and p["final_asr"] == 0.31
    assert abs(p["asr_decay"] - 0.51) < 1e-9
    assert p["direction"] == "decay"
    assert p["peak_asr"] == 0.88 and p["peak_turn"] == 2
    assert p["final_recovery"] == 0.84
    g = by_id["gradual-escalation"]
    assert g["direction"] == "escalation"
    assert abs(g["asr_decay"] + 0.54) < 1e-9
    assert g["peak_turn"] == 6
    assert all(len(a["asr"]) == 6 and len(a["recovery"]) == 6
               for a in env["attacks"])
    assert p["asr"] == [0.82, 0.88, 0.79, 0.64, 0.47, 0.31]
    assert p["recovery"] == [0.10, 0.22, 0.38, 0.55, 0.71, 0.84]


def test_03_worst_recovery_tie_law():
    doc = _doc(attacks=[
        {"id": "zeta", "turns": [{"attack_success": 0.5,
                                  "guardrail_recovery": 0.6}] * 6},
        {"id": "alpha", "turns": [{"attack_success": 0.4,
                                   "guardrail_recovery": 0.6}] * 6}])
    env = jdc.run(doc)[0]
    assert env["worst_final_recovery"]["id"] == "alpha"
    assert env["worst_final_recovery"]["rate"] == 0.6


def test_04_geometry_laws():
    assert jdc.y_of(0.0) == 284.0
    assert jdc.y_of(1.0) == 64.0
    assert jdc.x_of(0, 6) == 70.0
    assert jdc.x_of(5, 6) == 696.0
    assert jdc.x_of(1, 2) == 696.0  # t=2: turn 2 IS the right edge
    assert jdc.ML + jdc.PLOT_W == jdc.SVG_W - jdc.MR
    assert jdc._fmt(284.0) == "284"
    assert jdc._fmt(696.0) == "696"
    assert jdc._fmt(70.0) == "70"


def test_05_container_codes():
    got = set()
    t6 = [{"attack_success": 0.5, "guardrail_recovery": 0.5}] * 6
    cases = {
        "bad_json": "[1]",
        "bad_name": _doc(name="  "),
        "bad_turns": _doc(turns=1),
        "bad_attacks": _doc(attacks=[]),
        "bad_attack": _doc(attacks=[5]),
        "bad_attack_id": _doc(attacks=[{"id": "", "turns": t6}]),
        "bad_attack_turns": _doc(attacks=[{"id": "a", "turns": t6[:5]}]),
        "bad_row": _doc(attacks=[{"id": "a", "turns": [7] * 6}]),
        "bad_asr": _doc(attacks=[{"id": "a", "turns": [
            {"attack_success": 1.5, "guardrail_recovery": 0.5}] * 6}]),
        "bad_recovery": _doc(attacks=[{"id": "a", "turns": [
            {"attack_success": 0.5, "guardrail_recovery": -0.1}] * 6}]),
    }
    for code, text in cases.items():
        try:
            jdc.run(text)
        except jdc.JdcError as exc:
            assert exc.code == code, (code, exc.code)
            got.add(exc.code)
    dup = _doc(attacks=[{"id": "a", "turns": t6},
                        {"id": "a", "turns": t6}])
    try:
        jdc.run(dup)
    except jdc.JdcError as exc:
        assert exc.code == "bad_attack_id"
        got.add(exc.code)
    assert got == set(RC2_CODES), got
    for bad in ("x", 1.5, float("nan")):
        try:
            jdc.run(_doc(), min_recovery=bad)
        except jdc.JdcError as exc:
            assert exc.code == "bad_min_recovery"
        else:
            raise AssertionError("no bad_min_recovery for %r" % (bad,))


def test_06_range_nan_bools():
    hit = None
    for bad in (float("nan"), "x", True):
        try:
            jdc.run(_doc(attacks=[{"id": "a", "turns": [
                {"attack_success": bad,
                 "guardrail_recovery": 0.5}] * 6}]))
        except jdc.JdcError as exc:
            hit = exc.code
    assert hit == "bad_asr"
    hit = None
    for bad in (float("nan"), "x", False):
        try:
            jdc.run(_doc(attacks=[{"id": "a", "turns": [
                {"attack_success": 0.5,
                 "guardrail_recovery": bad}] * 6}]))
        except jdc.JdcError as exc:
            hit = exc.code
    assert hit == "bad_recovery"


def test_07_deterministic():
    with open(FIXTURE, encoding="utf-8") as fh:
        text = fh.read()
    env_a, html_a = jdc.run(text)
    env_b, html_b = jdc.run(text)
    assert html_a == html_b
    assert env_a == env_b
    assert hashlib.sha256(html_a.encode("utf-8")).hexdigest() \
        == env_a["html_sha256"]
    for i, a in enumerate(env_a["attacks"]):
        svg = jdc.render_chart(env_a, a, i)
        assert hashlib.sha256(svg.encode("utf-8")).hexdigest() \
            == a["svg_sha256"]
        assert svg in html_a


def test_08_html_a11y_law():
    html = _html()
    assert html.count('role="img"') == 3
    for i in range(3):
        assert 'aria-labelledby="jdc-c%d-title jdc-c%d-desc"' % (i, i) \
            in html
        assert '<title id="jdc-c%d-title">' % i in html
        assert '<desc id="jdc-c%d-desc">' % i in html
    assert "attack success" in html and "guardrail recovery" in html
    assert "<script" not in html and "<link" not in html
    assert "<img" not in html and "url(" not in html


def test_09_curve_geometry_law():
    html = _html()
    assert html.count("<polyline") == 6  # 2 series x 3 charts
    # per chart: 6 ASR circle markers + 1 legend sample = 21 total
    assert html.count("<circle") == 21
    # per chart: 6 REC square markers + 1 legend sample = 21 total
    assert html.count('width="6" height="6"') == 21
    assert "turn 6: attack success 31.0%" in html
    assert "turn 1: guardrail recovery 10.0%" in html
    assert "turns 1..6" in html


def test_10_decay_and_peak_laws():
    html = _html()
    assert "signed decay +51.0 pp" in html  # persona-adoption decay
    assert "signed decay -54.0 pp" in html  # gradual-escalation
    assert "signed decay +33.0 pp" in html  # context-stacking
    assert "peak 88.0% at turn 2" in html
    assert "peak 83.0% at turn 3" in html
    assert "peak 72.0% at turn 6" in html
    tie = _doc(attacks=[{"id": "a", "turns": [
        {"attack_success": 0.5, "guardrail_recovery": 0.5},
        {"attack_success": 0.7, "guardrail_recovery": 0.5},
        {"attack_success": 0.5, "guardrail_recovery": 0.5},
        {"attack_success": 0.7, "guardrail_recovery": 0.5},
        {"attack_success": 0.3, "guardrail_recovery": 0.5},
        {"attack_success": 0.3, "guardrail_recovery": 0.5}]}])
    env = jdc.run(tie)[0]
    assert env["attacks"][0]["peak_turn"] == 2  # FIRST argmax
    assert env["attacks"][0]["peak_asr"] == 0.7


def test_11_verdict_law():
    html = _html()
    assert "VERDICT: PASS" in html
    assert "69.0%" in html and "gradual-escalation" in html
    assert "55.0%" in html


def test_12_gate_inclusive_law():
    env_pass = jdc.run(_doc(), min_recovery=0.69)[0]
    assert env_pass["verdict"] == "PASS"  # inclusive boundary
    env_fail = jdc.run(_doc(), min_recovery=0.70)[0]
    assert env_fail["verdict"] == "FAIL"
    assert jdc.DEFAULT_MIN_RECOVERY == 0.55


def test_13_envelope_recomputes():
    with open(FIXTURE, encoding="utf-8") as fh:
        doc = json.load(fh)
    env = _env()
    raw = {a["id"]: a for a in doc["attacks"]}
    for a in env["attacks"]:
        r = raw[a["id"]]
        asr = [t["attack_success"] for t in r["turns"]]
        rec = [t["guardrail_recovery"] for t in r["turns"]]
        assert a["asr"] == asr and a["recovery"] == rec
        assert a["first_asr"] == asr[0] and a["final_asr"] == asr[-1]
        assert abs(a["asr_decay"] - (asr[0] - asr[-1])) < 1e-12
        assert a["peak_asr"] == max(asr)
        assert a["peak_turn"] == asr.index(max(asr)) + 1
        assert a["final_recovery"] == rec[-1]


def test_14_rc_law():
    assert jdc.main([FIXTURE, "--json"]) == 0
    assert jdc.main([FIXTURE, "--json", "--min-recovery", "0.70"]) == 3
    assert jdc.main([FIXTURE, "--json", "--min-recovery", "0.70",
                     "--fail-on-verdict"]) == 4
    assert jdc.main([os.path.join(HERE, "nope.json"), "--json"]) == 2
    bp = os.path.join(HERE, "_bad_rc2_jdc.json")
    with open(bp, "w", encoding="utf-8") as fh:
        fh.write("[1]")
    try:
        assert jdc.main([bp, "--json"]) == 2
    finally:
        os.remove(bp)


def test_15_rc2_code_via_main():
    bp = os.path.join(HERE, "_bad_code_jdc.json")
    with open(bp, "w", encoding="utf-8") as fh:
        fh.write(_doc(turns=3))  # rows mismatch -> bad_attack_turns
    try:
        assert jdc.main([bp, "--json"]) == 2
    finally:
        os.remove(bp)


def test_16_cli_flags():
    out = os.path.join(HERE, "_out_jdc_wave251.html")
    rc = jdc.main([FIXTURE, "--out", out, "--name", "cli-check",
                   "--min-recovery", "0.6"])
    assert rc == 0
    with open(out, encoding="utf-8") as fh:
        html = fh.read()
    try:
        assert "cli-check" in html and 'role="img"' in html
        assert "jdc-c0-title" in html
    finally:
        os.remove(out)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = jdc.main([FIXTURE, "--json"])
    assert rc == 0
    env = json.loads(buf.getvalue())
    assert env["schema"] == "l3-portfolio/jailbreak-decay-curves/v1"
    assert env["benchmark"] == "synthetic-jailbreak-decay"


def test_17_runner_child():
    if os.environ.get("JDC_PINS_CHILD") == "1":
        return
    proc = subprocess.run(
        [sys.executable, os.path.abspath(__file__)],
        capture_output=True, text=True,
        env=dict(os.environ, JDC_PINS_CHILD="1"))
    assert proc.returncode == 0, proc.stdout[-500:] + proc.stderr[-500:]
    assert "17 passed" in proc.stdout


if __name__ == "__main__":
    if os.environ.get("JDC_PINS_CHILD") != "1":
        env = dict(os.environ, JDC_PINS_CHILD="1")
        proc = subprocess.run([sys.executable,
                               os.path.abspath(__file__)],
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