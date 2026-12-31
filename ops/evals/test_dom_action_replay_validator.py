#!/usr/bin/env python3
"""Pins for dom_action_replay_validator.py — the JSON->MD replay
validator: schema error codes, target/duplicate/unreachable defect
laws, findings order, census/verdict, MD structure, mirror,
determinism, and CLI rc laws. Run: python3 -m pytest -q."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "dom_action_replay_validator.py"
EXAMPLE = HERE / "dom_action_replay_example.json"
PREFIX = "darv:"


def _mk(steps: list[dict], trace: str = "t-1") -> str:
    return json.dumps({"trace_id": trace, "steps": steps})


def _step(sid, ts, action, target="#x", deps=None):
    return {"step_id": sid, "timestamp": ts, "action": action,
            "target": target, "depends_on": deps}


_TRACE = Path(tempfile.mkdtemp(prefix="darv-test-")) / "trace.json"


def _run(text: str, *args: str) -> subprocess.CompletedProcess:
    """text = JSON content (materialized to _TRACE) or an existing path."""
    try:
        is_file = isinstance(text, Path) or Path(text).is_file()
    except OSError:  # ENAMETOOLONG on long JSON strings
        is_file = False
    if is_file:
        p = str(text)
    else:
        _TRACE.write_text(text, encoding="utf-8")
        p = str(_TRACE)
    return subprocess.run(
        [sys.executable, str(TOOL), p, *args],
        capture_output=True, text=True)


def _env(text: str) -> dict:
    return json.loads(_run(text, "--json").stdout)


# -- example (hand-computed) ------------------------------------------------


def test_example_census_law():
    env = _env(str(EXAMPLE))
    assert env["schema"] == "l3-portfolio/dom-action-replay-validator/v2"
    assert env["trace_id"] == "synthetic-replay-001"
    c = env["census"]
    assert c == {"steps": 9, "defects": 9, "missing_target": 1,
                 "duplicate_timestamp": 4, "unreachable": 4,
                 "verdict": "FAIL"}


def test_example_findings_rederived():
    env = _env(str(EXAMPLE))
    got = [(f["order"], f["step_id"], f["defect"], f["detail"])
           for f in env["findings"]]
    assert got == [
        (1, "s3", "missing_target", "targeted action `type` has no target"),
        (2, "s3", "duplicate_timestamp", "shares timestamp 200 with s4"),
        (3, "s4", "duplicate_timestamp", "shares timestamp 200 with s3"),
        (4, "s5", "unreachable", "depends on unknown step sX"),
        (5, "s6", "unreachable", "depends on unreachable s5"),
        (6, "s7", "duplicate_timestamp", "shares timestamp 500 with s8"),
        (7, "s7", "unreachable", "dependency cycle via s8"),
        (8, "s8", "duplicate_timestamp", "shares timestamp 500 with s7"),
        (9, "s8", "unreachable", "dependency cycle via s7"),
    ]


def test_pass_verdict_law():
    text = _mk([_step("a", 0, "navigate", "https://x/", []),
                _step("b", 1, "click"),
                _step("c", 2, "select", deps=["b"])])
    env = _env(text)
    assert env["census"]["verdict"] == "PASS"
    assert env["census"]["defects"] == 0
    assert env["findings"] == []
    md = _run(text).stdout
    assert "verdict: **PASS**" in md


# -- defect laws -------------------------------------------------------------


def test_missing_target_law():
    # targeted set enforced; untargated + unknown actions exempt
    text = _mk([_step("a", 0, "click", ""),
                _step("b", 1, "type", "   "),
                {"step_id": "c", "timestamp": 2, "action": "hover"},
                {"step_id": "d", "timestamp": 3, "action": "select",
                 "target": ""},
                _step("e", 4, "navigate", ""),
                _step("f", 5, "keypress", ""),
                _step("g", 6, "swipe", "")])
    d = {f["step_id"]: f["defect"] for f in _env(text)["findings"]}
    assert d == {"a": "missing_target", "b": "missing_target",
                 "c": "missing_target", "d": "missing_target"}


def test_duplicate_timestamp_law():
    text = _mk([_step("a", 7, "click"), _step("b", 7, "click"),
                _step("c", 7, "click"), _step("d", 8, "click")])
    by_sid = {f["step_id"]: f["detail"]
              for f in _env(text)["findings"]
              if f["defect"] == "duplicate_timestamp"}
    assert by_sid == {"a": "shares timestamp 7 with b, c",
                      "b": "shares timestamp 7 with a, c",
                      "c": "shares timestamp 7 with a, b"}
    assert all(f["step_id"] != "d" for f in _env(text)["findings"])


def test_unreachable_dangling_law():
    text = _mk([_step("a", 0, "click", deps=["nope"])])
    f = _env(text)["findings"]
    assert len(f) == 1 and f[0]["step_id"] == "a"
    assert f[0]["defect"] == "unreachable"
    assert f[0]["detail"] == "depends on unknown step nope"


def test_unreachable_cascade_law():
    text = _mk([_step("a", 0, "click", deps=["ghost"]),
                _step("b", 1, "click", deps=["a"]),
                _step("c", 2, "click", deps=["b"])])
    d = {f["step_id"]: f["detail"]
         for f in _env(text)["findings"] if f["defect"] == "unreachable"}
    assert d == {"a": "depends on unknown step ghost",
                 "b": "depends on unreachable a",
                 "c": "depends on unreachable b"}


def test_unreachable_cycle_law():
    # 2-cycle: symmetric back-edge details
    text = _mk([_step("a", 0, "click", deps=["b"]),
                _step("b", 1, "click", deps=["a"])])
    d = {f["step_id"]: f["detail"]
         for f in _env(text)["findings"] if f["defect"] == "unreachable"}
    assert d == {"a": "dependency cycle via b", "b": "dependency cycle via a"}
    # 3-cycle: each member points at its cycle successor
    text = _mk([_step("a", 0, "click", deps=["b"]),
                _step("b", 1, "click", deps=["c"]),
                _step("c", 2, "click", deps=["a"])])
    d = {f["step_id"]: f["detail"]
         for f in _env(text)["findings"] if f["defect"] == "unreachable"}
    assert d == {"a": "dependency cycle via b",
                 "b": "dependency cycle via c",
                 "c": "dependency cycle via a"}
    # self-dependency is a cycle
    text = _mk([_step("s", 0, "click", deps=["s"])])
    d = {f["step_id"]: f["detail"]
         for f in _env(text)["findings"] if f["defect"] == "unreachable"}
    assert d == {"s": "dependency cycle via s"}


def test_first_cause_wins_law():
    # dangling dep processed before cycle dep (dep order) -> dangling wins
    text = _mk([_step("a", 0, "click", deps=["ghost", "b"]),
                _step("b", 1, "click", deps=["a"])])
    d = {f["step_id"]: f["detail"]
         for f in _env(text)["findings"] if f["defect"] == "unreachable"}
    assert d["a"] == "depends on unknown step ghost"


def test_clean_steps_after_defects_law():
    # reachable steps downstream of clean roots are not over-flagged
    text = _mk([_step("a", 0, "navigate", "https://x/", []),
                _step("b", 1, "click", ""),  # missing target only
                _step("c", 2, "click", deps=["a"])])
    d = {f["step_id"]: f["defect"] for f in _env(text)["findings"]}
    assert d == {"b": "missing_target"}


def test_findings_order_law():
    # document order across steps; defect class order within a step
    text = _mk([_step("a", 0, "click", deps=["b"]),
                _step("b", 0, "click", deps=["a"])])  # dup + cycle pair
    got = [(f["order"], f["step_id"], f["defect"]) for f in _env(text)["findings"]]
    assert got == [(1, "a", "duplicate_timestamp"),
                   (2, "a", "unreachable"),
                   (3, "b", "duplicate_timestamp"),
                   (4, "b", "unreachable")]


# -- schema law --------------------------------------------------------------


def test_json_error_codes_law():
    cases = [
        ("{nope", "bad_json"),
        ("[]", "bad_json"),
        (json.dumps({"steps": []}), "bad_trace_id"),
        (json.dumps({"trace_id": "  ", "steps": []}), "bad_trace_id"),
        (json.dumps({"trace_id": 5, "steps": []}), "bad_trace_id"),
        (json.dumps({"trace_id": "t"}), "bad_steps"),
        (json.dumps({"trace_id": "t", "steps": []}), "bad_steps"),
        (json.dumps({"trace_id": "t", "steps": "x"}), "bad_steps"),
        (json.dumps({"trace_id": "t", "steps": [3]}), "bad_step_1"),
        (json.dumps({"trace_id": "t", "steps": [
            _step("a", 0, "click"), 3]}), "bad_step_2"),
        (json.dumps({"trace_id": "t", "steps": [_step("", 0, "click")]}),
         "bad_step_id_1"),
        (json.dumps({"trace_id": "t", "steps": [
            _step("a", 0, "click"), _step("a", 1, "click")]}),
         "dup_step_id_2"),
        (json.dumps({"trace_id": "t", "steps": [_step("a", -1, "click")]}),
         "bad_timestamp_1"),
        (json.dumps({"trace_id": "t", "steps": [_step("a", 1.5, "click")]}),
         "bad_timestamp_1"),
        (json.dumps({"trace_id": "t", "steps": [_step("a", True, "click")]}),
         "bad_timestamp_1"),
        (json.dumps({"trace_id": "t", "steps": [_step("a", "3", "click")]}),
         "bad_timestamp_1"),
        (json.dumps({"trace_id": "t", "steps": [_step("a", 0, "")]}),
         "bad_action_1"),
        (json.dumps({"trace_id": "t", "steps": [{"step_id": "a",
                                                 "timestamp": 0}]}),
         "bad_action_1"),
        (json.dumps({"trace_id": "t", "steps": [_step("a", 0, "click", 5)]}),
         "bad_target_1"),
        (json.dumps({"trace_id": "t", "steps": [
            {"step_id": "a", "timestamp": 0, "action": "click",
             "target": None}]}), "bad_target_1"),
        (json.dumps({"trace_id": "t", "steps": [_step("a", 0, "click", deps=3)]}),
         "bad_depends_on_1"),
        (json.dumps({"trace_id": "t", "steps": [_step("a", 0, "click", deps=[""])]}),
         "bad_depends_on_1"),
        (json.dumps({"trace_id": "t", "steps": [_step("a", 0, "click", deps=[2])]}),
         "bad_depends_on_1"),
    ]
    for text, code in cases:
        r = _run(text)
        assert r.returncode == 3, (text, code)
        assert r.stderr.strip() == f"{PREFIX} {code}", (text, r.stderr)


def test_timestamp_zero_and_empty_deps_ok():
    text = _mk([_step("a", 0, "click", deps=[])])
    env = _env(text)
    assert env["census"]["verdict"] == "PASS"


# -- markdown laws -----------------------------------------------------------


def test_md_structure_laws():
    env = _env(str(EXAMPLE))
    md = _run(str(EXAMPLE)).stdout
    assert md.startswith("# DOM action replay validation — Synthetic DOM action replay\n")
    assert ("- trace: synthetic-replay-001 · steps: 9 · defects: 9"
            " (missing-target: 1, duplicate-timestamps: 4,"
            " unreachable: 4)") in md
    assert "- verdict: **FAIL**" in md
    assert "## Findings" in md
    assert "| order | step_id | timestamp | defect | detail |" in md
    assert "|---|---|---|---|---|" in md
    rows = [ln for ln in md.splitlines()
            if ln.startswith("| ")
            and not ln.startswith(("| order", "| defect"))]
    # findings rows + 3 census data rows (headers excluded)
    assert len(rows) == env["census"]["defects"] + 3
    assert "## Defect census" in md
    assert "| defect | count | steps |" in md
    assert md.endswith("|\n")


def test_md_census_always_three_rows():
    text = _mk([_step("a", 0, "navigate", "https://x/", [])])
    md = _run(text).stdout
    for d in ("missing_target", "duplicate_timestamp", "unreachable"):
        assert f"| {d} | 0 | — |" in md


def test_mirror_law():
    env = _env(str(EXAMPLE))
    md = _run(str(EXAMPLE)).stdout
    for f in env["findings"]:
        row = (f"| {f['order']} | {f['step_id']} | {f['timestamp']}"
               f" | {f['defect']} | {f['detail']} |")
        assert row in md.splitlines(), row


def test_determinism_law(tmp_path):
    out = tmp_path / "r.md"
    r1 = _run(str(EXAMPLE), "--out", str(out), "--quiet")
    b1 = out.read_bytes()
    r2 = _run(str(EXAMPLE), "--out", str(out), "--quiet")
    assert r1.returncode == 0 and r2.returncode == 0
    assert b1 == out.read_bytes()
    env = json.loads(_run(str(EXAMPLE), "--json").stdout)
    assert env["markdown_sha256"] == hashlib.sha256(b1).hexdigest()


def test_envelope_and_cli_laws(tmp_path):
    env = _env(str(EXAMPLE))
    assert json.loads(json.dumps(env)) == env
    r = _run(str(EXAMPLE))
    assert r.returncode == 0 and r.stdout.startswith("# DOM action replay")
    bad = _run("{oops")
    assert bad.returncode == 3 and bad.stderr.startswith(PREFIX)
    t = _run(str(EXAMPLE), "--json", "--title", "Replay QA")
    assert json.loads(t.stdout)["census"]["verdict"] == "FAIL"
    md = _run(str(EXAMPLE)).stdout
    assert "Replay QA" in _run(str(EXAMPLE), "--title", "Replay QA").stdout
    assert md != _run(str(EXAMPLE), "--title", "Other").stdout
    miss = _run(tmp_path / "nope.json")
    assert miss.returncode == 3 and f"{PREFIX} bad_input" in miss.stderr
    o = tmp_path / "d" / "r.md"
    q = _run(str(EXAMPLE), "--out", str(o), "--quiet")
    assert q.returncode == 0 and q.stdout == "" and o.is_file()


# -- wave 227: truncation + verdict-gate laws --------------------------------


def test_schema_v2_and_default_truncation_law():
    env = _env(str(EXAMPLE))
    assert env["schema"] == "l3-portfolio/dom-action-replay-validator/v2"
    assert env["top_n"] is None
    assert env["findings_kept"] == 9 and env["findings_dropped"] == 0
    assert "truncated" not in _run(str(EXAMPLE)).stdout


def test_top_n_truncation_law():
    env = json.loads(_run(str(EXAMPLE), "--json", "--top-n", "3").stdout)
    assert env["top_n"] == 3
    assert env["findings_kept"] == 3 and env["findings_dropped"] == 6
    assert len(env["findings"]) == 9  # envelope keeps the full record
    assert env["census"]["defects"] == 9  # census stays complete
    md = _run(str(EXAMPLE), "--top-n", "3").stdout
    assert "findings truncated: top 3 of 9 shown, 6 dropped" in md
    rows = [ln for ln in md.splitlines()
            if ln.startswith("| ")
            and not ln.startswith(("| order", "| defect"))]
    assert len(rows) == 3 + 3  # kept findings + census rows
    for f in env["findings"][:3]:
        row = (f"| {f['order']} | {f['step_id']} | {f['timestamp']}"
               f" | {f['defect']} | {f['detail']} |")
        assert row in md.splitlines(), row
    for f in env["findings"][3:]:
        row = (f"| {f['order']} | {f['step_id']} | {f['timestamp']}"
               f" | {f['defect']} | {f['detail']} |")
        assert row not in md.splitlines(), row


def test_top_n_zero_oversize_and_bad_laws():
    env0 = json.loads(_run(str(EXAMPLE), "--json", "--top-n", "0").stdout)
    assert env0["findings_kept"] == 0 and env0["findings_dropped"] == 9
    md0 = _run(str(EXAMPLE), "--top-n", "0").stdout
    assert "findings truncated: top 0 of 9 shown, 9 dropped" in md0
    rows0 = [ln for ln in md0.splitlines()
             if ln.startswith("| ")
             and not ln.startswith(("| order", "| defect"))]
    assert len(rows0) == 3  # census rows only
    envb = json.loads(_run(str(EXAMPLE), "--json", "--top-n", "99").stdout)
    assert envb["findings_kept"] == 9 and envb["findings_dropped"] == 0
    assert "truncated" not in _run(str(EXAMPLE), "--top-n", "99").stdout
    for bad in ("-1", "x", "3.5", ""):
        r = _run(str(EXAMPLE), "--top-n", bad)
        assert r.returncode == 3, bad
        assert r.stderr.strip() == "darv: bad_top_n", (bad, r.stderr)


def test_fail_on_verdict_gate_law():
    r = _run(str(EXAMPLE), "--fail-on-verdict")
    assert r.returncode == 4
    assert r.stdout.startswith("# DOM action replay")  # report still emitted
    rp = _run(str(EXAMPLE), "--fail-on-verdict", "--json")
    assert rp.returncode == 4
    assert json.loads(rp.stdout)["census"]["verdict"] == "FAIL"
    pass_text = _mk([_step("a", 0, "navigate", "https://x/", [])])
    assert _run(pass_text, "--fail-on-verdict").returncode == 0
    bad = _run("{oops", "--fail-on-verdict")
    assert bad.returncode == 3 and bad.stderr.startswith(PREFIX)


def test_truncation_determinism_law(tmp_path):
    o = tmp_path / "t.md"
    r1 = _run(str(EXAMPLE), "--top-n", "2", "--out", str(o), "--quiet")
    b1 = o.read_bytes()
    r2 = _run(str(EXAMPLE), "--top-n", "2", "--out", str(o), "--quiet")
    assert r1.returncode == 0 and r2.returncode == 0
    assert b1 == o.read_bytes()
    env = json.loads(_run(str(EXAMPLE), "--json", "--top-n", "2").stdout)
    assert env["markdown_sha256"] == hashlib.sha256(b1).hexdigest()