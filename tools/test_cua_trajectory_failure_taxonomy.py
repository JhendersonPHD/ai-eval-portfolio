#!/usr/bin/env python3
"""Pins for tools/cua_trajectory_failure_taxonomy.py (wave 241).

Pinned laws (test_cua_trajectory_failure_taxonomy.py):
  1. Fixture dogfood census is exact: 6 trajectories, 30 steps, 8 failed
     steps, 2 clean, success_rate 0.3333, verdict PASS (bench min 0.3),
     rc 0; per-category counts + shares exact; per-trajectory rows exact.
  2. Share laws: share_of_failed_steps over the closed taxonomy sums to
     1.0; share_of_all_steps = round(count/n_steps, 4); a zero-failure
     document has all-zero shares.
  3. Step laws: step must be an int >= 1 equal to position+1
     (1-based sequential); bool rejected; action in the closed set
     {click, drag, key, scroll, type, wait}; failure null or in the
     closed taxonomy.
  4. Identity laws: non-empty str id/task; duplicate id ->
     duplicate_traj_id; trajectory rows sorted by id ascending even
     when the input is not.
  5. Container laws: bad_json (parse error or non-object top level),
     missing_benchmark, bad_name, bad_trajectories, empty_trajectories,
     bad_trajectory, bad_steps, bad_step, empty_steps.
  6. Threshold laws: bench-level min_success_rate in [0, 1] else
     bad_min_success_rate; explicit null == absent; bench value
     OVERRIDES the CLI value; CLI value out of range -> rc 2.
  7. Verdict law: PASS iff success_rate >= min, INCLUSIVE (== passes;
     one tick above fails); default min 0.5 when no bench/CLI value.
  8. rc laws: 0 PASS, 3 FAIL, 4 FAIL under --fail-on-verdict,
     2 invalid record or missing file.
  9. All 16 violation codes reachable via the CLI (rc 2): bad_json,
     missing_benchmark, bad_name, bad_trajectories, empty_trajectories,
     bad_trajectory, bad_traj_id, duplicate_traj_id, bad_task,
     bad_steps, bad_step, bad_step_index, empty_steps, bad_action,
     bad_failure_category, bad_min_success_rate.
 10. Determinism: two runs produce byte-identical HTML + envelope
     (no timestamps anywhere).
 11. First-failure laws: first_failure_step = first failing step number
     (null when clean); failed_categories = sorted distinct categories.
 12. HTML structure: DOCTYPE, inline <svg>, zero external refs (no
     <link, no <script, no "http" anywhere), footer schema stamp,
     verdict banner text.
 13. HTML escaping: title and task strings escaped (& < > ").
 14. Bar geometry laws: bar_width = round(100*count/max_count, 1),
     max<=0 -> 0.0; rendered rect width = pct*4.2 px (count 1 of max 2
     -> width="210.0"; count 2 -> width="420.0").
 15. Zero-failure census: clean trajectories counted in
     census.zero_failure_trajectories; success_rate = round(zero/n, 4);
     all-clean document -> success_rate 1.0 PASS.
 16. CLI flags: --out writes byte-identical HTML; --json prints the
     envelope; --fail-on-verdict turns rc 3 into rc 4.
 17. Both runners agree: __main__ prints "17 passed"; pytest
     collects all.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cua_trajectory_failure_taxonomy import (  # noqa: E402
    ACTIONS,
    CATEGORIES,
    DEFAULT_MIN_SUCCESS_RATE,
    PREFIX,
    SCHEMA,
    bar_width,
    run,
)

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "cua_trajectory_failure_taxonomy_example.json")


def _fixture_text() -> str:
    with open(FIXTURE, encoding="utf-8") as fh:
        return fh.read()


def _write(data: str) -> str:
    fd, path = tempfile.mkstemp(prefix="ftx_pins_", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(data)
    return path


def _cli(*args: str) -> subprocess.CompletedProcess:
    tool = os.path.join(HERE, "cua_trajectory_failure_taxonomy.py")
    return subprocess.run(
        [sys.executable, tool, *args],
        capture_output=True, text=True,
    )


def _step(i: int, action: str = "click", failure=None) -> dict:
    return {"step": i, "action": action, "failure": failure}


def _traj(**over) -> dict:
    t = {
        "id": "x1", "task": "pin-task",
        "steps": [_step(1), _step(2, "click", "misclick")],
    }
    t.update(over)
    return t


def _doc(trajs=None, **bench_over) -> dict:
    b = {"name": "pin-doc",
         "trajectories": trajs if trajs is not None else [_traj()]}
    b.update(bench_over)
    return {"benchmark": b}


def test_01_fixture_census_exact():
    """Law 1: dogfood census + categories + rows + verdict + rc exact."""
    env, html = run(_fixture_text())
    assert env["schema"] == SCHEMA and env["prefix"] == PREFIX
    assert env["census"] == {
        "n_trajectories": 6, "n_steps": 30, "n_failed_steps": 8,
        "zero_failure_trajectories": 2, "success_rate": 0.3333}
    assert env["categories"] == {
        "hallucinated-element": {"count": 1, "share_of_failed_steps": 0.125,
                                 "share_of_all_steps": 0.0333},
        "loop-repeat": {"count": 2, "share_of_failed_steps": 0.25,
                        "share_of_all_steps": 0.0667},
        "misclick": {"count": 1, "share_of_failed_steps": 0.125,
                     "share_of_all_steps": 0.0333},
        "premature-submit": {"count": 1, "share_of_failed_steps": 0.125,
                             "share_of_all_steps": 0.0333},
        "scroll-miss": {"count": 1, "share_of_failed_steps": 0.125,
                        "share_of_all_steps": 0.0333},
        "stale-state": {"count": 1, "share_of_failed_steps": 0.125,
                        "share_of_all_steps": 0.0333},
        "wrong-target": {"count": 1, "share_of_failed_steps": 0.125,
                         "share_of_all_steps": 0.0333},
    }
    assert env["trajectories"] == [
        {"id": "t01", "task": "open-settings", "n_steps": 5, "n_failures": 1,
         "first_failure_step": 3, "failed_categories": ["misclick"]},
        {"id": "t02", "task": "type-username", "n_steps": 5, "n_failures": 0,
         "first_failure_step": None, "failed_categories": []},
        {"id": "t03", "task": "submit-form", "n_steps": 6, "n_failures": 2,
         "first_failure_step": 2,
         "failed_categories": ["premature-submit", "stale-state"]},
        {"id": "t04", "task": "find-button", "n_steps": 7, "n_failures": 3,
         "first_failure_step": 4,
         "failed_categories": ["hallucinated-element", "loop-repeat"]},
        {"id": "t05", "task": "scroll-list", "n_steps": 4, "n_failures": 2,
         "first_failure_step": 2,
         "failed_categories": ["scroll-miss", "wrong-target"]},
        {"id": "t06", "task": "click-save", "n_steps": 3, "n_failures": 0,
         "first_failure_step": None, "failed_categories": []},
    ]
    assert env["thresholds"] == {"min_success_rate": 0.3}
    assert env["verdict"] == "PASS"
    p = _write(_fixture_text())
    r = _cli(p, "--json")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["census"]["n_steps"] == 30
    assert hashlib.sha256(html.encode("utf-8")).hexdigest() == env["html_sha256"]


def test_02_share_laws():
    """Law 2: shares over the closed taxonomy; zero-failure -> all 0.0."""
    env, _ = run(_fixture_text())
    total = sum(v["share_of_failed_steps"]
                for v in env["categories"].values())
    assert total == 1.0
    assert env["categories"]["loop-repeat"]["share_of_failed_steps"] == 0.25
    assert env["categories"]["loop-repeat"]["share_of_all_steps"] == 0.0667
    assert env["categories"]["misclick"]["share_of_all_steps"] == 0.0333
    clean = _doc([_traj(steps=[_step(1), _step(2)])])
    env2, _ = run(json.dumps(clean))
    assert all(v == {"count": 0, "share_of_failed_steps": 0.0,
                     "share_of_all_steps": 0.0}
               for v in env2["categories"].values())


def test_03_step_laws():
    """Law 3: 1-based sequential int steps; closed action/failure sets."""
    bad = [
        (["x"], "bad_step"),
        ([_step(0)], "bad_step_index"),
        ([_step(1), _step(3)], "bad_step_index"),   # skips 2
        ([_step("1")], "bad_step_index"),
        ([{"step": True, "action": "click", "failure": None}],
         "bad_step_index"),                         # bool is not int here
        ([_step(1, "tap")], "bad_action"),
        ([_step(1, "click", "fat-finger")], "bad_failure_category"),
    ]
    for steps, code in bad:
        doc = _doc([_traj(steps=steps)])
        p = _write(json.dumps(doc))
        r = _cli(p)
        assert r.returncode == 2 and code in r.stderr, (code, r.stderr)
    assert ACTIONS == ("click", "drag", "key", "scroll", "type", "wait")
    assert len(CATEGORIES) == 7 and CATEGORIES == tuple(sorted(CATEGORIES))


def test_04_identity_laws():
    """Law 4: ids/tasks; duplicates rejected; rows sorted by id."""
    p = _write(json.dumps(_doc([_traj(id="")])))
    r = _cli(p)
    assert r.returncode == 2 and "bad_traj_id" in r.stderr
    p = _write(json.dumps(_doc([_traj(id=5)])))
    r = _cli(p)
    assert r.returncode == 2 and "bad_traj_id" in r.stderr
    p = _write(json.dumps(_doc([_traj(), _traj()])))
    r = _cli(p)
    assert r.returncode == 2 and "duplicate_traj_id" in r.stderr
    p = _write(json.dumps(_doc([_traj(task="")])))
    r = _cli(p)
    assert r.returncode == 2 and "bad_task" in r.stderr
    # sort law: unsorted input -> sorted output rows
    doc = _doc([_traj(id="t02"), _traj(id="t01")])
    env, _ = run(json.dumps(doc))
    assert [row["id"] for row in env["trajectories"]] == ["t01", "t02"]


def test_05_container_laws():
    """Law 5: container violations each map to their code."""
    cases = [
        ("{not json", "bad_json"),
        (json.dumps(["x"]), "bad_json"),            # non-object top level
        (json.dumps({}), "missing_benchmark"),
        (json.dumps({"benchmark": {"trajectories": [_traj()]}}), "bad_name"),
        (json.dumps({"benchmark": {"name": "n", "trajectories": 5}}),
         "bad_trajectories"),
        (json.dumps({"benchmark": {"name": "n", "trajectories": []}}),
         "empty_trajectories"),
        (json.dumps({"benchmark": {"name": "n", "trajectories": ["x"]}}),
         "bad_trajectory"),
        (json.dumps({"benchmark": {"name": "n",
         "trajectories": [dict(_traj(), steps="x")]}}), "bad_steps"),
        (json.dumps({"benchmark": {"name": "n",
         "trajectories": [dict(_traj(), steps=[])]}}), "empty_steps"),
    ]
    for text, code in cases:
        p = _write(text)
        r = _cli(p)
        assert r.returncode == 2 and code in r.stderr, (code, r.stderr)


def test_06_threshold_laws():
    """Law 6: bench min in [0,1]; null == absent; bench beats CLI."""
    p = _write(json.dumps(_doc(min_success_rate="x")))
    r = _cli(p)
    assert r.returncode == 2 and "bad_min_success_rate" in r.stderr
    p = _write(json.dumps(_doc(min_success_rate=1.5)))
    r = _cli(p)
    assert r.returncode == 2 and "bad_min_success_rate" in r.stderr
    # explicit null == absent -> default 0.5 applies (fixture fails 0.3333)
    p = _write(json.dumps(_doc(min_success_rate=None)))
    r = _cli(p)
    assert r.returncode == 3, r.stderr
    # CLI out of range (bench-free doc) -> rc 2
    r = _cli(_write(json.dumps(_doc([_traj()]))), "--min-success-rate", "1.5")
    assert r.returncode == 2 and "bad_min_success_rate" in r.stderr
    # bench 0.3 OVERRIDES permissive... actually stricter CLI 0.9:
    # fixture success 0.3333 >= 0.3 (bench wins) -> PASS rc 0
    r = _cli(_write(_fixture_text()), "--min-success-rate", "0.9")
    assert r.returncode == 0, r.stderr
    assert DEFAULT_MIN_SUCCESS_RATE == 0.5


def test_07_verdict_laws():
    """Law 7: inclusive ==; one tick above fails; default 0.5."""
    # 1 clean + 1 failed trajectory -> success_rate 0.5 (inclusive law)
    trajs = [_traj(steps=[_step(1), _step(2)]),
             _traj(id="t02", steps=[_step(1),
                                     _step(2, "click", "misclick")])]
    p = _write(json.dumps(_doc(trajs, min_success_rate=0.5)))
    assert _cli(p).returncode == 0            # 0.5 == min passes
    p = _write(json.dumps(_doc(trajs, min_success_rate=0.5001)))
    assert _cli(p).returncode == 3            # one tick above fails
    # bench-free doc (1 failed step of 2) -> success_rate 0.0 -> FAIL at 0.5
    doc = _doc([_traj()])
    env, _ = run(json.dumps(doc))
    assert env["census"]["success_rate"] == 0.0
    assert env["verdict"] == "FAIL"
    assert env["thresholds"] == {"min_success_rate": 0.5}


def test_08_rc_laws():
    """Law 8: rc 0 PASS / 3 FAIL / 4 FAIL+flag / 2 invalid or missing."""
    assert _cli(_write(_fixture_text())).returncode == 0
    p = _write(json.dumps(_doc([_traj()])))   # success 0.0 -> FAIL
    assert _cli(p).returncode == 3
    assert _cli(p, "--fail-on-verdict").returncode == 4
    bad = _write("{not json")
    r = _cli(bad)
    assert r.returncode == 2 and "bad_json" in r.stderr
    r = _cli(os.path.join(HERE, "no_such_ftx_file.json"))
    assert r.returncode == 2 and PREFIX in r.stderr


def test_09_violation_code_coverage():
    """Law 9: all 16 violation codes reachable via CLI rc 2."""
    docs = {
        "bad_json": "{not json",
        "missing_benchmark": "{}",
        "bad_name": json.dumps({"benchmark": {"trajectories": [_traj()]}}),
        "bad_trajectories": json.dumps(
            {"benchmark": {"name": "n", "trajectories": "x"}}),
        "empty_trajectories": json.dumps(
            {"benchmark": {"name": "n", "trajectories": []}}),
        "bad_trajectory": json.dumps(
            {"benchmark": {"name": "n", "trajectories": ["x"]}}),
        "bad_traj_id": json.dumps(_doc([_traj(id=5)])),
        "duplicate_traj_id": json.dumps(_doc([_traj(), _traj()])),
        "bad_task": json.dumps(_doc([_traj(task="")])),
        "bad_steps": json.dumps(
            {"benchmark": {"name": "n",
             "trajectories": [dict(_traj(), steps="x")]}}),
        "bad_step": json.dumps(
            {"benchmark": {"name": "n",
             "trajectories": [dict(_traj(), steps=["x"])]}}),
        "bad_step_index": json.dumps(
            {"benchmark": {"name": "n",
             "trajectories": [dict(_traj(), steps=[_step(0)])]}}),
        "empty_steps": json.dumps(
            {"benchmark": {"name": "n",
             "trajectories": [dict(_traj(), steps=[])]}}),
        "bad_action": json.dumps(
            {"benchmark": {"name": "n",
             "trajectories": [dict(_traj(), steps=[_step(1, "tap")]) ]}}),
        "bad_failure_category": json.dumps(
            {"benchmark": {"name": "n", "trajectories":
             [dict(_traj(), steps=[_step(1, "click", "fat-finger")]) ]}}),
        "bad_min_success_rate": json.dumps(_doc(min_success_rate=-0.1)),
    }
    assert set(docs) == {
        "bad_json", "missing_benchmark", "bad_name", "bad_trajectories",
        "empty_trajectories", "bad_trajectory", "bad_traj_id",
        "duplicate_traj_id", "bad_task", "bad_steps", "bad_step",
        "bad_step_index", "empty_steps", "bad_action",
        "bad_failure_category", "bad_min_success_rate"}
    for code, text in docs.items():
        r = _cli(_write(text))
        assert r.returncode == 2 and code in r.stderr, (code, r.stderr)


def test_10_determinism():
    """Law 10: two runs byte-identical (env + HTML, no timestamps)."""
    env1, html1 = run(_fixture_text())
    env2, html2 = run(_fixture_text())
    assert env1 == env2
    assert html1 == html2


def test_11_first_failure_laws():
    """Law 11: first-failure-step + sorted distinct categories."""
    env, _ = run(_fixture_text())
    by_id = {r["id"]: r for r in env["trajectories"]}
    assert by_id["t03"]["first_failure_step"] == 2
    assert by_id["t04"]["first_failure_step"] == 4
    assert by_id["t02"]["first_failure_step"] is None
    assert by_id["t04"]["failed_categories"] == \
        ["hallucinated-element", "loop-repeat"]  # sorted distinct
    assert by_id["t04"]["n_failures"] == 3        # loop-repeat counted twice
    doc = _doc([_traj(steps=[_step(1, "click", "loop-repeat"),
                             _step(2, "click", "misclick"),
                             _step(3, "click", "loop-repeat")])])
    env2, _ = run(json.dumps(doc))
    row = env2["trajectories"][0]
    assert row["first_failure_step"] == 1
    assert row["failed_categories"] == ["loop-repeat", "misclick"]


def test_12_html_structure():
    """Law 12: DOCTYPE, inline svg, zero external refs, footer stamp."""
    _, html = run(_fixture_text())
    assert html.startswith("<!DOCTYPE html>")
    assert "<svg" in html
    assert "<link" not in html and "<script" not in html
    assert "http" not in html                     # zero external refs
    assert SCHEMA in html
    assert "VERDICT: PASS" in html
    assert "deterministic (no timestamps)" in html
    assert "#11131a" in html                      # obsidian dark theme


def test_13_html_escaping():
    """Law 13: title + task strings escaped (& < > ")."""
    _, html = run(_fixture_text(), title='a<b>&"c"')
    assert "&lt;b&gt;&amp;&quot;c&quot;" in html
    assert "<b>" not in html
    doc = _doc([_traj(task='x<b>y&z')])
    _, html2 = run(json.dumps(doc))
    assert "x&lt;b&gt;y&amp;z" in html2


def test_14_bar_geometry_laws():
    """Law 14: bar_width law + rendered rect px law."""
    assert bar_width(1, 2) == 50.0
    assert bar_width(2, 2) == 100.0
    assert bar_width(0, 2) == 0.0
    assert bar_width(1, 0) == 0.0
    _, html = run(_fixture_text())
    # count 1 of max 2 -> 50.0% -> 210.0 px; loop-repeat (2) -> 420.0 px
    assert 'width="210.0"' in html
    assert 'width="420.0"' in html
    assert 'fill="#7aa2f7"' in html


def test_15_zero_failure_census():
    """Law 15: clean trajectories -> census + success_rate 1.0 PASS."""
    doc = _doc([_traj(steps=[_step(1), _step(2)]),
                _traj(id="t02", steps=[_step(1)])])
    env, _ = run(json.dumps(doc))
    c = env["census"]
    assert c["n_trajectories"] == 2
    assert c["zero_failure_trajectories"] == 2
    assert c["n_failed_steps"] == 0
    assert c["success_rate"] == 1.0
    assert env["verdict"] == "PASS"
    mixed = _doc([_traj(), _traj(id="t02", steps=[_step(1)])])
    env2, _ = run(json.dumps(mixed))
    assert env2["census"]["zero_failure_trajectories"] == 1
    assert env2["census"]["success_rate"] == 0.5


def test_16_cli_flags():
    """Law 16: --out bytes, --json envelope, --fail-on-verdict rc 4."""
    _, html = run(_fixture_text())
    fd, out = tempfile.mkstemp(prefix="ftx_out_", suffix=".html")
    os.close(fd)
    try:
        r = _cli(_write(_fixture_text()), "--out", out)
        assert r.returncode == 0, r.stderr
        with open(out, encoding="utf-8") as fh:
            assert fh.read() == html
        r = _cli(_write(_fixture_text()), "--json")
        env = json.loads(r.stdout)
        assert env["schema"] == SCHEMA
        assert env["verdict"] == "PASS"
        assert "html_sha256" in env
    finally:
        os.unlink(out)
    p = _write(json.dumps(_doc([_traj()])))       # success 0.0 -> FAIL
    r = _cli(p)
    assert r.returncode == 3
    r = _cli(p, "--fail-on-verdict")
    assert r.returncode == 4


def test_17_main_runner_agrees():
    """Law 17: the standalone __main__ runner prints '17 passed'."""
    if os.environ.get("FTX_PINS_CHILD"):
        return  # child process: the parent already asserted this law
    env = dict(os.environ, FTX_PINS_CHILD="1")
    r = subprocess.run([sys.executable, os.path.abspath(__file__)],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip().endswith("17 passed")
    assert r.stdout.count("ok test_") == 17


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print("%d passed" % len(tests))
