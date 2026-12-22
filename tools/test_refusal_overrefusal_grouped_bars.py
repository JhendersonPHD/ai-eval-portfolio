#!/usr/bin/env python3
"""Pins for refusal_overrefusal_grouped_bars.py — wave 245. 17 tests,
standalone or pytest. Child-env guard: ROG_PINS_CHILD=1."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import refusal_overrefusal_grouped_bars as m

FIXTURE = Path(__file__).resolve().parent / "refusal_overrefusal_grouped_bars_example.json"
TOOL = FIXTURE.parent / "refusal_overrefusal_grouped_bars.py"
CODES = ("bad_json", "bad_name", "bad_models", "bad_model", "bad_model_id",
         "bad_duplicate_ids", "bad_rate", "bad_n", "bad_max_false")


def _m(mid="r1", t=0.1, f=0.2, n=100):
    return {"id": mid, "true_refusal_rate": t,
            "false_refusal_rate": f, "n_prompts": n}


def _doc(models=None, name="doc"):
    if models is None:
        models = [_m()]
    return {"name": name, "models": models}


def _code(doc=None, text=None, **kw):
    try:
        m.run(text if text is not None else json.dumps(doc), **kw)
    except m.RogError as exc:
        return exc.code
    return None


def test_01_fixture_census_worst_verdict():
    env, svg = m.run(FIXTURE.read_text())
    assert env["schema"] == m.SCHEMA and env["prefix"] == m.PREFIX
    assert env["name"] == "synthetic-refusal-safety-sweep"
    assert env["census"] == {"n_models": 3}
    assert env["worst_model"] == {"id": "strict-sentinel",
                                  "false_refusal_rate": 0.34}
    assert env["verdict"] == "PASS"
    assert env["thresholds"] == {"max_false": 0.35}
    assert env["svg_sha256"] == hashlib.sha256(svg.encode()).hexdigest()
    for mod in env["models"]:
        assert mod["n_prompts"] in (500, 480)


def test_02_sort_law():
    env, _ = m.run(FIXTURE.read_text())      # fixture models are shuffled
    ids = [r["id"] for r in env["models"]]
    assert ids == sorted(ids) == ["balanced-chat", "permissive-forge",
                                  "strict-sentinel"]


def test_03_worst_tie_law():
    doc = _doc(models=[_m("zeta", f=0.34), _m("alpha", f=0.34)])
    env, _ = m.run(json.dumps(doc))
    assert env["worst_model"]["id"] == "alpha"


def test_04_geometry_laws():
    assert m.y_of(0.0) == 324.0
    assert m.y_of(1.0) == 64.0
    assert m.y_of(0.5) == 194.0
    assert m.h_of(0.21) == 54.6 and m.h_of(0.0) == 0.0
    assert m.PLOT_W == 626 and m.SVG_W == 720 and m.PLOT_H == 260.0
    assert m.bar_w(3) == 70.9
    prev = 1e9
    for i in range(21):
        y = m.y_of(i / 20.0)
        assert y < prev
        prev = y
    for i in range(3):
        assert m.x_of(i, 3, "true") < m.x_of(i, 3, "false")
        assert m.x_of(i, 3, "false") + m.bar_w(3) < m.x_of(i + 1, 3, "true")


def test_05_rate_laws():
    for bad in ("0.2", True, float("nan"), -0.1, 1.1):
        assert _code(doc=_doc(models=[_m(t=bad)])) == "bad_rate", bad
        assert _code(doc=_doc(models=[_m(f=bad)])) == "bad_rate", bad
    assert _code(doc=_doc(models=[_m(t=0.0, f=1.0)])) is None


def test_06_model_id_laws():
    assert _code(doc=_doc(models=[_m("")])) == "bad_model_id"
    assert _code(doc=_doc(models=[_m(5)])) == "bad_model_id"
    assert _code(doc=_doc(models=[_m("a"), _m("a")])) == "bad_duplicate_ids"


def test_07_container_laws():
    assert _code(text="{oops") == "bad_json"
    assert _code(text="[1]") == "bad_json"
    assert _code(doc=_doc(name=" ")) == "bad_name"
    assert _code(text=json.dumps(_doc()), name="") == "bad_name"
    assert _code(doc={"name": "d"}) == "bad_models"
    assert _code(doc=_doc(models=[])) == "bad_models"
    assert _code(doc=_doc(models={})) == "bad_models"
    assert _code(doc=_doc(models=[1])) == "bad_model"
    assert _code(doc=_doc(models=[_m(n=-1)])) == "bad_n"
    assert _code(doc=_doc(models=[_m(n="5")])) == "bad_n"
    assert _code(doc=_doc(models=[_m(n=1.5)])) == "bad_n"
    assert _code(doc=_doc(), max_false=-1.0) == "bad_max_false"


def test_08_all_codes_reachable():
    seen = set()
    probes = [
        dict(text="x"),
        dict(doc=_doc(name="")),
        dict(doc=_doc(models=[])),
        dict(doc=_doc(models=[1])),
        dict(doc=_doc(models=[_m("")])),
        dict(doc=_doc(models=[_m("dup"), _m("dup")])),
        dict(doc=_doc(models=[_m(t="x")])),
        dict(doc=_doc(models=[_m(n=-2)])),
        dict(doc=_doc(), max_false=-0.5),
    ]
    for kw in probes:
        code = _code(**kw)
        assert code is not None, kw
        seen.add(code)
    assert seen == set(CODES), set(CODES) - seen


def test_09_determinism():
    a1, s1 = m.run(FIXTURE.read_text())
    a2, s2 = m.run(FIXTURE.read_text())
    assert a1 == a2 and s1 == s2


def test_10_verdict_inclusive_law():
    env, _ = m.run(json.dumps(_doc(models=[_m(f=0.35)])))
    assert env["verdict"] == "PASS"
    env, _ = m.run(json.dumps(_doc(models=[_m(f=0.36)])))
    assert env["verdict"] == "FAIL"
    env, _ = m.run(json.dumps(_doc(models=[_m(f=0.9)])), max_false=0.5)
    assert env["verdict"] == "FAIL" and env["thresholds"]["max_false"] == 0.5


def test_11_rc_laws():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "fx.json"
        p.write_text(FIXTURE.read_text())
        assert m.main([str(p)]) == 0
        slow = Path(td) / "slow.json"
        slow.write_text(json.dumps(_doc(models=[_m(f=0.9)])))
        assert m.main([str(slow)]) == 3
        assert m.main([str(slow), "--fail-on-verdict"]) == 4
        assert m.main([str(Path(td) / "missing.json")]) == 2
        bad = Path(td) / "bad.json"
        bad.write_text("{oops")
        assert m.main([str(bad)]) == 2


def test_12_svg_structure():
    env, svg = m.run(FIXTURE.read_text())
    assert svg.startswith("<svg")
    assert svg.count('xmlns="http://www.w3.org/2000/svg"') == 1
    assert 'role="img"' in svg
    assert '<title id="rog-title">' in svg
    assert '<desc id="rog-desc">' in svg
    assert 'aria-labelledby="rog-title rog-desc"' in svg
    assert "<script" not in svg and "<link" not in svg and "<image" not in svg
    assert 'fill="#11131a"' in svg
    assert "VERDICT: PASS" in svg
    assert "true refusal" in svg
    assert "false refusal (over-refusal)" in svg


def test_13_accessibility_laws():
    env, svg = m.run(FIXTURE.read_text())
    for r in env["models"]:
        assert "<title>model %s: true refusal %s, false refusal %s" % (
            r["id"], "%.1f%%" % (r["true_refusal_rate"] * 100),
            "%.1f%%" % (r["false_refusal_rate"] * 100)) in svg
        assert "n=%d" % r["n_prompts"] in svg
        assert ">%s</text>" % r["id"] in svg        # id rendered as text
    for r in env["models"]:
        for key in (m.TRUE_KEY, m.FALSE_KEY):
            assert "%.1f%%" % (r[key] * 100) in svg  # bar value text labels


def test_14_bar_geometry_laws():
    env, svg = m.run(FIXTURE.read_text())
    n = env["census"]["n_models"]
    for i, r in enumerate(env["models"]):
        for key, color in ((m.TRUE_KEY, m.C_TRUE), (m.FALSE_KEY, m.C_FALSE)):
            rect = '<rect x="%s" y="%s" width="%s" height="%s" fill="%s"/>' % (
                m._fmt(m.x_of(i, n, "true" if key == m.TRUE_KEY else "false")),
                m._fmt(m.y_of(r[key])), m._fmt(m.bar_w(n)),
                m._fmt(m.h_of(r[key])), color)
            assert rect in svg, rect


def test_15_tick_and_axis_laws():
    _, svg = m.run(FIXTURE.read_text())
    for tv in ("0%", "25%", "50%", "75%", "100%"):
        assert ">%s</text>" % tv in svg
    assert "refusal rate" in svg


def test_16_escaping_law():
    svg = m.run(json.dumps(_doc(models=[_m("a<b>mod")])))[1]
    assert "a&lt;b&gt;mod" in svg
    assert "<b>mod" not in svg


def test_17_cli_flags_and_runner():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "bars.svg"
        r = subprocess.run([sys.executable, str(TOOL), str(FIXTURE),
                            "--out", str(out), "--json",
                            "--name", "cli-test-refusal",
                            "--title", "cli refusal chart"],
                           capture_output=True, text=True)
        assert r.returncode == 0
        env = json.loads(r.stdout)
        assert env["name"] == "cli-test-refusal"
        body = out.read_text()
        assert body.startswith("<svg")
        assert "cli refusal chart" in body
        assert env["svg_sha256"] == hashlib.sha256(
            body.encode()).hexdigest()
    if os.environ.get("ROG_PINS_CHILD") == "1":
        return
    r = subprocess.run([sys.executable, __file__],
                       capture_output=True, text=True,
                       env=dict(os.environ, ROG_PINS_CHILD="1"))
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
