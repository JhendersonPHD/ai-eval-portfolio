"""Targeted unit tests for trajectory_step_budget_report.py (wave 277).

Pins the laws: TRAJ LAW (run record + closed action vocabulary),
COMPLETION LAW (completed iff the last step's action == done),
EXHAUSTION LAW (exhausted = steps_used >= step_budget and not completed),
UTILIZATION LAW (round(steps_used / step_budget, 3)), REDUNDANCY LAW (a
navigate step whose url was already visited by an earlier navigate in the
same run; repeated_urls sorted), DEPTH LAW (depth = len(steps)), RUNS ORDER
LAW (rows sorted by run_id), VERDICT LAW (PASS iff truncated == 0 and
exhausted == 0), GATE LAW (--fail-on-max-redundant N rc-4 when any run
exceeds N; N < 0 rc3; rc3 precedes rc4), FINDINGS LAW (redundant > 0 rows
sorted by run_id), MIRROR LAW, DETERMINISM (markdown_sha256),
runs-artifact parity, stdlib-only imports.
"""

from __future__ import annotations

import ast
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import trajectory_step_budget_report as tsb  # noqa: E402

CLI = HERE / "trajectory_step_budget_report.py"
EXAMPLE = HERE / "trajectory_step_budget_example.jsonl"
ROOT = HERE.parents[1]
RUNS_MD = ROOT / "runs" / "traj-step-budget" / "report.md"
RUNS_JSON = ROOT / "runs" / "traj-step-budget" / "envelope.json"


def load_example():
    return EXAMPLE.read_text(encoding="utf-8")


def _line(run_id, task_id, budget, steps):
    return json.dumps({"run_id": run_id, "task_id": task_id,
                       "step_budget": budget, "steps": steps})


PASS_LINE = _line("r01", "t1", 4, [
    {"action": "navigate", "url": "https://ex.com/a"},
    {"action": "click", "url": "https://ex.com/b"},
    {"action": "done", "url": ""},
])


def _code(text):
    """Run parse() and return the tsb: error code (None when it passes)."""
    buf = io.StringIO()
    old = sys.stderr
    try:
        sys.stderr = buf
        tsb.parse(text)
    except SystemExit:
        return buf.getvalue().strip().removeprefix("tsb: ")
    finally:
        sys.stderr = old
    return None


# ------------------------------------------------------------ census + laws


def test_census_and_verdict_laws():
    env, md = tsb.run(load_example())
    c = env["census"]
    assert c["runs"] == 8
    assert c["completed"] == 5 and c["truncated"] == 3
    assert c["exhausted"] == 3
    assert c["steps_total"] == 51
    assert c["redundant_total"] == 4
    assert env["verdict"] == "FAIL"
    assert md.startswith(
        "# Multi-step CUA trajectory truncation & step-budget report — ")


def test_utilization_depth_laws():
    env, _ = tsb.run(load_example())
    rows = {r["run_id"]: r for r in env["runs"]}
    assert rows["r01"]["utilization"] == 0.6
    assert rows["r03"]["utilization"] == 0.417
    assert rows["r04"]["utilization"] == 0.667
    assert rows["r06"]["utilization"] == 0.333
    assert rows["r08"]["utilization"] == 0.727
    for r in env["runs"]:
        assert r["exhausted"] == (not r["completed"]
                                  and r["steps_used"] >= r["step_budget"])
        assert r["depth"] == r["steps_used"]
        assert r["utilization"] == round(r["steps_used"] / r["step_budget"], 3)


def test_completion_law():
    env, _ = tsb.run(load_example())
    rows = {r["run_id"]: r for r in env["runs"]}
    assert rows["r02"]["completed"] is False
    assert rows["r05"]["completed"] is False
    assert rows["r07"]["completed"] is False
    assert rows["r01"]["completed"] is True
    completed = {rid for rid, r in rows.items() if r["completed"]}
    assert completed == {"r01", "r03", "r04", "r06", "r08"}


def test_redundancy_law():
    env, _ = tsb.run(load_example())
    rows = {r["run_id"]: r for r in env["runs"]}
    assert rows["r01"]["redundant_navigations"] == 1
    assert rows["r01"]["repeated_urls"] == ["https://ex.com/search"]
    assert rows["r04"]["redundant_navigations"] == 2
    assert rows["r04"]["repeated_urls"] == ["https://ex.com/a"]
    assert rows["r05"]["redundant_navigations"] == 1
    assert rows["r02"]["redundant_navigations"] == 0
    assert rows["r02"]["repeated_urls"] == []


def test_worst_utilization_and_mean_depth_law():
    env, _ = tsb.run(load_example())
    assert env["census"]["worst_utilization"] == 1.0
    assert env["census"]["mean_depth"] == 6.38


def test_runs_order_law():
    env, _ = tsb.run(load_example())
    ids = [r["run_id"] for r in env["runs"]]
    assert ids == sorted(ids)
    assert ids == ["r0%d" % i for i in range(1, 9)]


# ------------------------------------------------------------ jsonl laws


def test_jsonl_error_codes():
    assert _code("not json\n") == "bad_json_line_1"
    assert _code("[1,2]\n") == "bad_json_line_1"
    assert _code(_line("", "t", 4,
                       [{"action": "done", "url": ""}])) == "bad_run_line_1"
    assert _code(_line("r1", "t", 0,
                       [{"action": "done", "url": ""}])) == "bad_run_line_1"
    assert _code(_line("r1", "t", 4, [])) == "bad_run_line_1"
    assert _code(_line("r1", "", 4,
                       [{"action": "done", "url": ""}])) == "bad_run_line_1"
    assert _code("\n".join([
        _line("r1", "t", 4, [{"action": "done", "url": ""}]),
        _line("r1", "t2", 4, [{"action": "done", "url": ""}]),
    ])) == "dup_run_line_2"
    assert _code(_line("r1", "t", 4,
                       [{"action": "teleport", "url": ""}])) == "bad_action_line_1"
    assert _code("") == "empty"
    assert _code("\n\n") == "empty"


# ------------------------------------------------------------ findings laws


def test_findings_laws():
    env, _ = tsb.run(load_example())
    f = env["findings"]
    assert [x["run_id"] for x in f] == ["r01", "r04", "r05"]
    assert all(x["redundant_navigations"] > 0 for x in f)
    assert all(x["repeated_urls"] == sorted(x["repeated_urls"]) for x in f)


# ------------------------------------------------------------ md + mirror


def _row_run(r):
    return (f"| {r['run_id']} | {r['task_id']} | {r['steps_used']} | "
            f"{r['step_budget']} | {r['utilization']} | "
            f"{'yes' if r['exhausted'] else 'no'} | "
            f"{r['redundant_navigations']} | "
            f"{'yes' if r['completed'] else 'no'} | {r['depth']} |")


def _row_finding(f):
    return (f"| {f['run_id']} | {f['task_id']} | "
            f"{f['redundant_navigations']} | {', '.join(f['repeated_urls'])} |")


def test_mirror_law():
    env, md = tsb.run(load_example())
    for r in env["runs"]:
        assert _row_run(r) in md
    for f in env["findings"]:
        assert _row_finding(f) in md


def test_md_structure_laws():
    env, md = tsb.run(load_example(), title="Custom title")
    assert ("# Multi-step CUA trajectory truncation & step-budget report"
            " — Custom title") in md
    for section in ("## Per-run step budget",
                    "## Redundant navigation findings",
                    "## Completion depth", "## Laws", "## Provenance"):
        assert section in md
    assert "verdict: FAIL" in md
    assert ("generator: trajectory_step_budget_report.py"
            " (wave 277, wt4_cua_grounding_v2)") in md
    assert md.endswith("\n")
    assert not md.endswith("\n\n")


def test_pass_and_no_redundant_render_laws():
    env, md = tsb.run(PASS_LINE + "\n")
    assert env["verdict"] == "PASS"
    assert env["census"]["completed"] == 1
    assert env["findings"] == []
    assert ("_No redundant navigations — every navigate targeted a fresh"
            " URL._") in md
    assert "## Per-run step budget" in md


# ------------------------------------------------------------ determinism + CLI


def test_determinism_subprocess_and_sha():
    env, md = tsb.run(load_example(), tsb.DEFAULT_TITLE,
                      "ops/evals/trajectory_step_budget_example.jsonl")
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE)],
                       capture_output=True, text=True)
    assert p.returncode == 3
    assert p.stdout == md
    assert (hashlib.sha256(p.stdout.encode("utf-8")).hexdigest()
            == env["markdown_sha256"])


def test_cli_out_and_envelope_laws(tmp_path):
    out = tmp_path / "report.md"
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE),
                        "--out", str(out), "--json"],
                       capture_output=True, text=True)
    assert p.returncode == 3
    env = json.loads(p.stdout)
    assert env["schema"] == "l3-portfolio/trajectory-step-budget-report/v1"
    assert env["markdown_sha256"] == hashlib.sha256(
        out.read_bytes()).hexdigest()
    assert out.read_text(encoding="utf-8").startswith(
        "# Multi-step CUA trajectory truncation & step-budget report — ")
    assert p.stderr.startswith("tsb: wrote")


def test_rc_and_gate_laws(tmp_path):
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--quiet"],
                       capture_output=True, text=True)
    assert p.returncode == 3  # FAIL verdict
    pf = tmp_path / "pass.jsonl"
    pf.write_text(PASS_LINE + "\n", encoding="utf-8")
    p = subprocess.run([sys.executable, str(CLI), str(pf), "--quiet"],
                       capture_output=True, text=True)
    assert p.returncode == 0  # PASS verdict
    # gate: max redundant_navigations in EXAMPLE is 2 (r04)
    for n, rc in (("1", 4), ("0", 4), ("2", 3)):
        p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--quiet",
                            "--fail-on-max-redundant", n],
                           capture_output=True, text=True)
        assert p.returncode == rc, n
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--quiet",
                        "--fail-on-max-redundant", "-1"],
                       capture_output=True, text=True)
    assert p.returncode == 3  # rc3 precedes rc4
    assert p.stderr.startswith("tsb: bad_fail_on_max_redundant")
    p = subprocess.run([sys.executable, str(CLI), str(tmp_path / "nope.jsonl"),
                        "--quiet"], capture_output=True, text=True)
    assert p.returncode == 3
    assert p.stderr.startswith("tsb: bad_input")


def test_runs_artifact_parity():
    md_disk = RUNS_MD.read_text(encoding="utf-8")
    env_disk = json.loads(RUNS_JSON.read_text(encoding="utf-8"))
    env, md = tsb.run(load_example(), tsb.DEFAULT_TITLE,
                      "ops/evals/trajectory_step_budget_example.jsonl")
    assert md == md_disk
    assert env == env_disk


# ------------------------------------------------------------ stdlib law


def test_stdlib_only_law():
    src = CLI.read_text(encoding="utf-8")
    tree = ast.parse(src)
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    assert mods <= {"__future__", "argparse", "hashlib", "json", "os", "sys"}