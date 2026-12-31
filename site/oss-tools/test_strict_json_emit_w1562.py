"""Strict JSON emission law (mm2 Wave 454 / W1562, MIT, stdlib only).

Law: every --json surface of the oss-tools CLIs is RFC 8259 strict —
no bare json.dumps that can leak Python-specific NaN/Infinity literals.
Repro fixed here: 300 retry episodes at latency_ms=1e308 overflowed the
scorer's mean() to +Inf and printed `"mean": Infinity` with rc 0, which
strict parsers (json.loads(parse_constant=raise), jq, JS JSON.parse)
reject. Fix: allow_nan=False on every emit + finite-mean guard so
overflow becomes clean rc 2 input rejection, not invalid output.
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STRICT_CONST = ("NaN", "Infinity", "-Infinity")


def _strict_parse(text):
    return json.loads(text, parse_constant=lambda c: (_ for _ in ()).throw(
        ValueError(f"non-strict literal: {c}")))


def _run(cli, *argv):
    return subprocess.run(
        [sys.executable, str(HERE / cli), *argv],
        capture_output=True, text=True, timeout=60)


def test_cli_census_has_no_bare_json_dumps():
    """Every json.dumps call site in shipped CLIs is allow_nan=False."""
    offenders = []
    for src in sorted(HERE.glob("*.py")):
        if src.name.startswith("test_"):
            continue
        lines = src.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            if "json.dumps(" not in line:
                continue
            window = "\n".join(lines[i:i + 3])  # wraps across 2-line calls
            if "allow_nan=False" not in window:
                offenders.append(f"{src.name}:{i + 1}")
    assert not offenders, "bare json.dumps (non-strict): " + ", ".join(offenders)


def test_scorer_demo_json_is_strict():
    r = _run("mcp_recovery_scorer.py", "--demo", "--json")
    assert r.returncode == 0, r.stderr
    _strict_parse(r.stdout)


def test_scorer_overflow_is_clean_rc2_not_infinity():
    eps = [{"task_id": f"t{i}", "tool": "search", "attempts": [
        {"ok": False, "error_kind": "timeout", "latency_ms": 1e308},
        {"ok": True, "latency_ms": 1e308}]} for i in range(300)]
    import mcp_recovery_scorer as m
    try:
        m.score_episodes(eps)
    except ValueError as exc:
        assert "non-finite" in str(exc)
    else:
        raise AssertionError("1e308 latencies must not yield a finite mean")


def test_scorer_overflow_cli_rc2(tmp_path):
    eps = {"episodes": [{"task_id": f"t{i}", "tool": "search", "attempts": [
        {"ok": False, "error_kind": "timeout", "latency_ms": 1e308},
        {"ok": True, "latency_ms": 1e308}]} for i in range(300)]}
    p = tmp_path / "eps.json"
    p.write_text(json.dumps(eps))
    r = _run("mcp_recovery_scorer.py", "--input", str(p), "--json")
    assert r.returncode == 2
    assert r.stdout == ""
    assert "Infinity" not in r.stdout + r.stderr
    assert "Traceback" not in r.stderr
    assert "error" in r.stderr.lower() or "mcp_recovery_scorer:" in r.stderr


def test_retry_budget_demo_json_is_strict():
    r = _run("retry_latency_budget.py", "--demo", "--json")
    assert r.returncode in (0, 1), r.stderr  # verdict-dependent, never 2 on demo
    _strict_parse(r.stdout)


def test_collect_drift_json_is_strict(tmp_path):
    doc = tmp_path / "card.md"
    doc.write_text("6,883 in tests/ + 454 in state/ and 6,883 in tests/ + 1 in x\n")
    r = subprocess.run(
        [sys.executable, str(HERE / "collect_drift.py"),
         "--collect-cmd", "echo '6883 tests collected in 0.10s'",
         "--docs", str(doc), "--json"],
        capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    model = _strict_parse(r.stdout)
    assert model["live"] == 6883 and model["checked"] == 2


def test_no_nan_literals_reach_any_demo_stdout():
    for cli in ("mcp_recovery_scorer.py", "retry_latency_budget.py",
                "ece_gate.py", "f1_gate.py", "auroc_gate.py",
                "wilson_ci_gate.py", "pass_at_k_gate.py", "judge_kappa_gate.py"):
        r = _run(cli, "--demo", "--json")
        assert r.returncode != 2, f"{cli} demo broken: {r.stderr}"
        _strict_parse(r.stdout)
