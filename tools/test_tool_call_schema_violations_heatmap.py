"""Wave 252 pins — tool_call_schema_violations_heatmap.py (tcv:).

17 deterministic offline pins: envelope/sort/coverage laws, heat-color
+ readability laws, container codes, count/calls edges, determinism +
hash envelope, a11y structure, matrix geometry, rate/total laws,
verdict + inclusive gate, envelope recompute, rc law, rc-2 via main,
CLI flags, runner child.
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

import tool_call_schema_violations_heatmap as tcv  # noqa: E402

FIXTURE = os.path.join(
    HERE, "tool_call_schema_violations_heatmap_example.json")
RC2_CODES = ("bad_json", "bad_name", "bad_models", "bad_types",
             "bad_cells", "bad_cell", "bad_model_id", "bad_type_id",
             "bad_count", "bad_duplicate", "bad_calls")


def _doc(**over) -> str:
    with open(FIXTURE, encoding="utf-8") as fh:
        doc = json.load(fh)
    doc.update(over)
    return json.dumps(doc)


def _html(**over) -> str:
    return tcv.run(_doc(**over))[1]


def _env(**over):
    return tcv.run(_doc(**over))[0]


def _doc_cells(pairs) -> str:
    """Build a doc: models m-a/m-b (10 calls each), given (model,type,count)."""
    return json.dumps({
        "name": "tie-probe",
        "models": [{"id": "m-a", "calls": 10}, {"id": "m-b", "calls": 10}],
        "violation_types": ["t1", "t2"],
        "cells": [{"model": m, "violation_type": t, "count": c}
                  for m, t, c in pairs],
    })


def test_01_fixture_envelope():
    with open(FIXTURE, encoding="utf-8") as fh:
        env, _ = tcv.run(fh.read())
    assert env["schema"] == "l3-portfolio/tool-call-schema-violations/v1"
    assert env["prefix"] == "tcv"
    assert env["benchmark"] == "synthetic-tool-call-schema-violations"
    assert env["census"] == {"n_models": 3, "n_types": 3, "n_cells": 9,
                             "total_calls": 1130, "total_violations": 264}
    assert [m["id"] for m in env["models"]] == [
        "model-alpha", "model-beta", "model-gamma"]
    assert env["violation_types"] == ["hallucinated_enum", "missing_arg",
                                      "type_mismatch"]
    assert env["worst_model"]["id"] == "model-gamma"
    assert env["worst_model"]["total_violations"] == 145
    assert abs(env["worst_model"]["rate"] - 145.0 / 350.0) < 1e-12
    assert env["max_cell"] == {"model": "model-gamma",
                               "violation_type": "missing_arg",
                               "count": 63}
    assert env["thresholds"] == {"max_violation_rate": 0.45}
    assert env["verdict"] == "PASS"
    assert len(env["html_sha256"]) == 64
    assert len(env["table_sha256"]) == 64


def test_02_sort_and_matrix_laws():
    env = _env()
    assert env["matrix"]["model-alpha"] == {"hallucinated_enum": 5,
                                            "missing_arg": 18,
                                            "type_mismatch": 9}
    assert env["matrix"]["model-gamma"]["missing_arg"] == 63
    by_id = {pm["id"]: pm for pm in env["per_model"]}
    assert by_id["model-alpha"]["total_violations"] == 32
    assert by_id["model-alpha"]["rate"] == 0.08
    assert abs(by_id["model-beta"]["rate"] - 87.0 / 380.0) < 1e-12
    assert abs(by_id["model-gamma"]["rate"] - 145.0 / 350.0) < 1e-12
    assert by_id["model-beta"]["total_violations"] == 87


def test_03_tie_laws():
    # worst-model tie -> id-sorted first
    env = tcv.run(_doc_cells([("m-a", "t1", 5), ("m-a", "t2", 0),
                              ("m-b", "t1", 5), ("m-b", "t2", 0)]))[0]
    assert env["worst_model"]["id"] == "m-a"
    assert env["worst_model"]["total_violations"] == 5
    # max-cell tie -> id/type order first
    env = tcv.run(_doc_cells([("m-a", "t1", 7), ("m-a", "t2", 7),
                              ("m-b", "t1", 1), ("m-b", "t2", 2)]))[0]
    assert env["max_cell"] == {"model": "m-a", "violation_type": "t1",
                               "count": 7}


def test_04_heat_and_text_laws():
    assert tcv.heat_color(0.0) == "#0d1117"
    assert tcv.heat_color(1.0) == "#f85149"
    assert tcv.heat_color(18.0 / 63.0) == "#502325"
    assert tcv.text_color(0.5) == "#0d1117"   # boundary inclusive
    assert tcv.text_color(0.4999) == "#c9d1d9"
    zero = _doc(cells=[{"model": m["id"], "violation_type": t, "count": 0}
                       for m in json.loads(_doc())["models"]
                       for t in ["hallucinated_enum", "missing_arg",
                                 "type_mismatch"]])
    env, html = tcv.run(zero)
    assert env["max_cell"]["count"] == 0
    assert env["max_cell"]["violation_type"] == "hallucinated_enum"
    assert html.count('style="background:#0d1117') == 9  # all cells cool
    assert "0.0% of worst cell" in html


def test_05_container_codes():
    got = set()
    cases = {
        "bad_json": "[1]",
        "bad_name": _doc(name="  "),
        "bad_models": _doc(models=[]),
        "bad_types": _doc(violation_types=[]),
        "bad_cells": _doc(cells=[]),
        "bad_cell": _doc(cells=[7]),
        "bad_model_id": _doc(cells=_doc_cells(
            [("m-a", "t1", 1)]) and [
            {"model": "nope", "violation_type": "missing_arg",
             "count": 1}]),
        "bad_type_id": _doc(cells=[
            {"model": "model-alpha", "violation_type": "nope",
             "count": 1}]),
        "bad_count": _doc(cells=[
            {"model": "model-alpha", "violation_type": "missing_arg",
             "count": -1}]),
    }
    for code, text in cases.items():
        try:
            tcv.run(text)
        except tcv.TcvError as exc:
            assert exc.code == code, (code, exc.code)
            got.add(exc.code)
    # incomplete coverage -> bad_cells
    partial = json.loads(_doc())
    partial["cells"] = partial["cells"][:8]
    try:
        tcv.run(json.dumps(partial))
    except tcv.TcvError as exc:
        assert exc.code == "bad_cells"
        got.add(exc.code)
    # duplicate pair -> bad_duplicate
    dup = json.loads(_doc())
    dup["cells"].append({"model": "model-alpha",
                         "violation_type": "missing_arg", "count": 1})
    try:
        tcv.run(json.dumps(dup))
    except tcv.TcvError as exc:
        assert exc.code == "bad_duplicate"
        got.add(exc.code)
    # bad calls
    badc = json.loads(_doc())
    badc["models"][0]["calls"] = 0
    try:
        tcv.run(json.dumps(badc))
    except tcv.TcvError as exc:
        assert exc.code == "bad_calls"
        got.add(exc.code)
    assert got == set(RC2_CODES), got
    for bad in ("x", 1.5, float("nan")):
        try:
            tcv.run(_doc(), max_violation_rate=bad)
        except tcv.TcvError as exc:
            assert exc.code == "bad_max_rate"
        else:
            raise AssertionError("no bad_max_rate for %r" % (bad,))


def test_06_count_calls_edges():
    hit = None
    for bad in (3.0, "12", True, float("nan"), -2):
        try:
            tcv.run(_doc(cells=[
                {"model": "model-alpha", "violation_type": "missing_arg",
                 "count": bad}]))
        except tcv.TcvError as exc:
            hit = exc.code
    assert hit == "bad_count"
    hit = None
    for bad in (0, 1.5, "400", True):
        doc = json.loads(_doc())
        doc["models"] = [{"id": "model-alpha", "calls": bad},
                         doc["models"][1], doc["models"][2]]
        try:
            tcv.run(json.dumps(doc))
        except tcv.TcvError as exc:
            hit = exc.code
    assert hit == "bad_calls"


def test_07_deterministic():
    with open(FIXTURE, encoding="utf-8") as fh:
        text = fh.read()
    env_a, html_a = tcv.run(text)
    env_b, html_b = tcv.run(text)
    assert html_a == html_b
    assert env_a == env_b
    assert hashlib.sha256(html_a.encode("utf-8")).hexdigest() \
        == env_a["html_sha256"]
    table = tcv.render_table(env_a)
    assert hashlib.sha256(table.encode("utf-8")).hexdigest() \
        == env_a["table_sha256"]
    assert table in html_a
    assert env_a["table_sha256"][:12] in html_a  # footer prefix


def test_08_html_a11y_law():
    html = _html()
    assert html.count("<caption>") == 1
    assert html.count('scope="col"') == 6   # model + 3 types + total + rate
    assert html.count('scope="row"') == 4   # 3 models + type totals
    assert html.count("<th ") == 10  # "<th" would also match "<thead>"
    assert "aria-label=" in html and "title=" in html
    assert "<script" not in html and "<link" not in html
    assert "<img" not in html and "url(" not in html


def test_09_matrix_geometry_law():
    html = _html()
    assert html.count("<td") == 20  # 3x(3 heat + total + rate) + 4 tfoot
    assert html.count('style="background:#') == 9  # heat cells only, not body CSS
    assert html.count("color:#0d1117") == 4   # beta/missing_arg + 3 gamma
    assert html.count("color:#c9d1d9") == 6   # 5 light cells + body CSS
    assert "type totals" in html


def test_10_rate_and_total_laws():
    html = _html()
    assert "8.0%" in html and "22.9%" in html and "41.4%" in html
    assert ">122<" in html and ">74<" in html and ">68<" in html
    assert ">264<" in html  # grand total cell
    assert "32" in html and "87" in html and "145" in html


def test_11_verdict_law():
    html = _html()
    assert "VERDICT: PASS" in html
    assert "41.4%" in html and "model-gamma" in html
    assert "45.0%" in html  # gate threshold rendered
    assert "145 violations / 350 calls" in html


def test_12_gate_inclusive_law():
    env_pass = tcv.run(_doc(), max_violation_rate=145.0 / 350.0)[0]
    assert env_pass["verdict"] == "PASS"  # inclusive boundary
    env_fail = tcv.run(_doc(), max_violation_rate=0.41)[0]
    assert env_fail["verdict"] == "FAIL"
    assert tcv.DEFAULT_MAX_RATE == 0.45


def test_13_envelope_recomputes():
    with open(FIXTURE, encoding="utf-8") as fh:
        doc = json.load(fh)
    env = _env()
    assert {m["id"]: m["calls"] for m in env["models"]} == {
        m["id"]: m["calls"] for m in doc["models"]}
    for c in doc["cells"]:
        assert env["matrix"][c["model"]][c["violation_type"]] == c["count"]
    totals = {}
    for pm in env["per_model"]:
        totals[pm["id"]] = sum(env["matrix"][pm["id"]].values())
        assert pm["total_violations"] == totals[pm["id"]]
        assert abs(pm["rate"] - totals[pm["id"]] / pm["calls"]) < 1e-12
    assert env["census"]["total_violations"] == sum(totals.values())
    assert env["census"]["total_calls"] == sum(
        m["calls"] for m in env["models"])


def test_14_rc_law():
    assert tcv.main([FIXTURE, "--json"]) == 0
    assert tcv.main([FIXTURE, "--json",
                     "--max-violation-rate", "0.40"]) == 3
    assert tcv.main([FIXTURE, "--json", "--max-violation-rate", "0.40",
                     "--fail-on-verdict"]) == 4
    assert tcv.main([os.path.join(HERE, "nope.json"), "--json"]) == 2
    bp = os.path.join(HERE, "_bad_rc2_tcv.json")
    with open(bp, "w", encoding="utf-8") as fh:
        fh.write("[1]")
    try:
        assert tcv.main([bp, "--json"]) == 2
    finally:
        os.remove(bp)


def test_15_rc2_code_via_main():
    bp = os.path.join(HERE, "_bad_code_tcv.json")
    with open(bp, "w", encoding="utf-8") as fh:
        fh.write(_doc(cells=[
            {"model": "model-alpha", "violation_type": "missing_arg",
             "count": -1}]))
    try:
        assert tcv.main([bp, "--json"]) == 2
    finally:
        os.remove(bp)


def test_16_cli_flags():
    out = os.path.join(HERE, "_out_tcv_wave252.html")
    rc = tcv.main([FIXTURE, "--out", out, "--name", "cli-check",
                   "--max-violation-rate", "0.5"])
    assert rc == 0
    with open(out, encoding="utf-8") as fh:
        html = fh.read()
    try:
        assert "<h1>cli-check</h1>" in html and "<table>" in html
        assert 'scope="col"' in html
    finally:
        os.remove(out)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = tcv.main([FIXTURE, "--json"])
    assert rc == 0
    env = json.loads(buf.getvalue())
    assert env["schema"] == "l3-portfolio/tool-call-schema-violations/v1"
    assert env["benchmark"] == "synthetic-tool-call-schema-violations"


def test_17_runner_child():
    if os.environ.get("TCV_PINS_CHILD") == "1":
        return
    proc = subprocess.run(
        [sys.executable, os.path.abspath(__file__)],
        capture_output=True, text=True,
        env=dict(os.environ, TCV_PINS_CHILD="1"))
    assert proc.returncode == 0, proc.stdout[-500:] + proc.stderr[-500:]
    assert "17 passed" in proc.stdout


if __name__ == "__main__":
    if os.environ.get("TCV_PINS_CHILD") != "1":
        env = dict(os.environ, TCV_PINS_CHILD="1")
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