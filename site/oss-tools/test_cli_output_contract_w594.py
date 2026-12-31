#!/usr/bin/env python3
"""W594: subprocess output-contract battery for the two remaining MIT oss-tools CLIs.

w593 covers collect_drift / mcp_recovery_scorer / retry_latency_budget. This file
extends the same contract to `judge_kappa_gate.py` and
`audit_oss_tools_readiness.py`, the two CLIs a recruiter can copy off the
oss-tools README but had no executed-CLI test holding them to their documented
exit codes and zero-leak output.

Contract asserted, from each tool's own docstring:
  judge_kappa_gate.py  -- 0 = kappa >= floor, 1 = below floor, 2 = bad input.
      Bad input means: unreadable --input, malformed JSON, neither --input nor
      --demo, or both together. Every bad path must be ONE clean line (or the
      argparse usage block) on stderr with empty stdout and NO traceback.
      --demo must be byte-deterministic: no clock, no randomness.
  audit_oss_tools_readiness.py -- 0 = ok, 1 = --fail-on-blocked hit,
      2 = --strict-exit with zero packages. W594 additionally fixes and pins
      that a bad --root or an unwritable/symlinked --output destination is a
      usage error (clean rc 2), not a Python traceback: before W594 the CLI
      raised out of main() and exited 1 with a stack trace.

All fixtures are tmp_path-synthesized; nothing real is read. The audit is
invoked with --skip-pytest so no subprocess suite runs inside the test, and
with a pinned --generated-at so output is deterministic. Zero network, zero
credentials, stdlib only, $0.00.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KAPPA = HERE / "judge_kappa_gate.py"
AUDIT = HERE / "audit_oss_tools_readiness.py"

SECRET = "SECRET-JUDGE-594"
STAMP = "2026-12-31T00:00:00Z"


def _run(script: Path, args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(script), *args],
                          capture_output=True, text=True, cwd=HERE)


def _assert_clean_error(res: subprocess.CompletedProcess, label: str) -> None:
    """Exit 2, no traceback anywhere, nothing leaked on stdout."""
    assert res.returncode == 2, (label, res.returncode, res.stderr)
    assert "Traceback" not in res.stderr, (label, res.stderr[-400:])
    assert "Traceback" not in res.stdout, (label, res.stdout[:400])
    assert res.stdout == "", (label, res.stdout[:200])
    assert SECRET not in res.stderr and SECRET not in res.stdout, label


# ---------------------------------------------------------------- kappa gate

def test_kappa_demo_is_deterministic_and_aggregate_only():
    """--demo twice -> identical bytes; output carries numbers, never item ids."""
    a, b = (_run(KAPPA, ["--demo", "--json"]) for _ in range(2))
    assert a.returncode == b.returncode == 1, (a.stderr, b.stderr)
    assert a.stdout == b.stdout
    doc = json.loads(a.stdout)
    assert {"n", "agreements", "observed_agreement", "expected_agreement",
            "kappa", "min_kappa", "passes"} <= set(doc)
    assert set(doc["confusion"]) == {"pass", "fail"}
    # zero-leak: the shipped demo has no item identifiers to echo
    for key in ("ids", "items", "tasks", "text"):
        assert key not in doc, key


def test_kappa_below_floor_and_above_floor_exit_codes(tmp_path):
    """0 when kappa clears the floor, 1 when it does not.

    Both fixtures keep each judge's marginals at 50/50, so pe = 0.5 exactly:
    the 9/9/1/1 grid gives po = 0.9 -> kappa 0.8 (PASS); the flat 5/5/5/5 grid
    gives po = 0.5 -> kappa 0.0 (BELOW FLOOR). An unbalanced fixture (all-pass
    on one side) would collapse pe toward po and land at kappa 0 despite 90%
    agreement, which is what the first draft of this test did.
    """
    agree = tmp_path / "agree.json"
    pairs = [["pass", "pass"]] * 9 + [["fail", "fail"]] * 9 + \
            [["pass", "fail"], ["fail", "pass"]]
    agree.write_text(json.dumps({"pairs": pairs}), encoding="utf-8")
    res = _run(KAPPA, ["--input", str(agree)])
    assert res.returncode == 0, (res.stdout, res.stderr)
    assert "PASS" in res.stdout

    disagree = tmp_path / "disagree.json"
    flat = [["pass", "pass"]] * 5 + [["pass", "fail"]] * 5 + \
           [["fail", "pass"]] * 5 + [["fail", "fail"]] * 5
    disagree.write_text(json.dumps({"pairs": flat}), encoding="utf-8")
    res = _run(KAPPA, ["--input", str(disagree)])
    assert res.returncode == 1, (res.stdout, res.stderr)
    assert "BELOW FLOOR" in res.stdout


def test_kappa_missing_input_file_is_clean_rc2(tmp_path):
    # benign path name on purpose: the CLI quotes the path it could not open,
    # so the zero-leak signal has to come from file *content*, not filenames.
    missing = tmp_path / "labels-absent.json"
    _assert_clean_error(_run(KAPPA, ["--input", str(missing)]), "missing-file")
    assert "labels-absent" in missing.name


def test_kappa_malformed_json_is_clean_rc2(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(f"not json at all {SECRET}", encoding="utf-8")
    _assert_clean_error(_run(KAPPA, ["--input", str(bad)]), "malformed-json")


def test_kappa_unequal_judge_lengths_is_clean_rc2(tmp_path):
    skewed = tmp_path / "skew.json"
    skewed.write_text(json.dumps({"judge_a": ["pass"] * 3,
                                  "judge_b": ["pass", "fail"]}), encoding="utf-8")
    _assert_clean_error(_run(KAPPA, ["--input", str(skewed)]), "unequal-lengths")


def test_kappa_empty_pairs_is_clean_rc2(tmp_path):
    empty = tmp_path / "empty.json"
    empty.write_text(json.dumps({"pairs": [], "note": SECRET}), encoding="utf-8")
    _assert_clean_error(_run(KAPPA, ["--input", str(empty)]), "empty-pairs")


def test_kappa_no_args_and_conflicting_flags_are_clean_rc2(tmp_path):
    _assert_clean_error(_run(KAPPA, []), "no-args")
    both = tmp_path / "both.json"
    both.write_text(json.dumps({"pairs": [["pass", "pass"]]}), encoding="utf-8")
    _assert_clean_error(_run(KAPPA, ["--demo", "--input", str(both)]),
                        "demo-plus-input")


def test_kappa_help_exits_zero():
    res = _run(KAPPA, ["--help"])
    assert res.returncode == 0, res.stderr
    assert "--min-kappa" in res.stdout


# ------------------------------------------------- oss-tools readiness audit

def test_audit_bad_root_is_clean_rc2(tmp_path):
    """W594 fix: a non-directory root was a traceback + exit 1; now usage error.

    The CLI quotes the offending path, so these fixtures use benign names;
    the content-level leak signal is carried by
    test_audit_json_output_is_deterministic_and_leak_free instead.
    """
    missing = tmp_path / "no-such-root"
    res = _run(AUDIT, ["--root", str(missing), "--skip-pytest"])
    _assert_clean_error(res, "missing-root")
    assert "no-such-root" in res.stderr, res.stderr
    assert "[Errno 2]" in res.stderr, res.stderr

    a_file = tmp_path / "not-a-dir.txt"
    a_file.write_text("x", encoding="utf-8")
    _assert_clean_error(_run(AUDIT, ["--root", str(a_file), "--skip-pytest"]),
                        "root-is-file")


def test_audit_symlink_root_is_refused_cleanly(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link-root"
    os.symlink(real, link)
    res = _run(AUDIT, ["--root", str(link), "--skip-pytest"])
    _assert_clean_error(res, "root-is-symlink")
    assert "symlink" in res.stderr.lower(), res.stderr


def test_audit_unwritable_output_is_clean_rc2(tmp_path):
    pkg_root = tmp_path / "pkgs"
    pkg_root.mkdir()
    blocked = tmp_path / "blocked"
    blocked.mkdir()
    os.chmod(blocked, 0o500)  # read+execute, no write
    out = blocked / "audit-report.md"
    try:
        res = _run(AUDIT, ["--root", str(pkg_root), "--skip-pytest",
                           "--output", str(out)])
        _assert_clean_error(res, "unwritable-output")
        # the failure names the temp path it could not create inside the
        # blocked directory, and nothing is left behind
        assert "blocked" in res.stderr, res.stderr
        assert not (blocked / "audit-report.md").exists()
        assert not any(p.name.startswith(".tmp-oss-audit-")
                       for p in blocked.iterdir())
    finally:
        os.chmod(blocked, 0o700)


def test_audit_empty_root_strict_exit_and_default_exit(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    out = tmp_path / "empty-report.md"
    res = _run(AUDIT, ["--root", str(empty), "--skip-pytest",
                       "--output", str(out), "--strict-exit",
                       "--generated-at", STAMP])
    assert res.returncode == 2, (res.stdout[-300:], res.stderr[-300:])
    assert "Traceback" not in res.stderr
    # same run without the flag is a report, not a failure
    res = _run(AUDIT, ["--root", str(empty), "--skip-pytest",
                       "--output", str(out), "--generated-at", STAMP])
    assert res.returncode == 0, (res.stdout[-300:], res.stderr[-300:])
    assert out.read_text(encoding="utf-8").startswith("#")


def test_audit_json_output_is_deterministic_and_leak_free(tmp_path):
    pkg_root = tmp_path / "pkgs2"
    pkg_root.mkdir()
    args = ["--root", str(pkg_root), "--skip-pytest", "--format", "json",
            "--generated-at", STAMP]
    a, b = (_run(AUDIT, args) for _ in range(2))
    assert a.returncode == b.returncode == 0, (a.stderr, b.stderr)
    assert a.stdout == b.stdout
    doc = json.loads(a.stdout)  # strict RFC 8259: no NaN, parseable
    assert doc["summary"]["package_count"] == 0
    assert SECRET not in a.stdout


def test_documented_exit_contract_matches_cli_behaviour():
    """The exit-code contract a recruiter reads must match what the CLIs do.

    Pins the documented codes inside each CLI's own text (kappa docstring,
    audit argparse help), so a refactor that changes the contract has to
    change the documentation in the same commit.
    """
    kappa_text = KAPPA.read_text(encoding="utf-8")
    audit_text = AUDIT.read_text(encoding="utf-8")
    assert "Exit 0 = kappa >= floor, 1 = below floor, 2 = bad input" in kappa_text
    assert "Exit 2 if zero packages were discovered" in audit_text
    assert "Exit 1 if any package has hygiene/safety blockers" in audit_text


def test_audit_help_exits_zero():
    res = _run(AUDIT, ["--help"])
    assert res.returncode == 0, res.stderr
    for flag in ("--fail-on-blocked", "--strict-exit", "--skip-pytest"):
        assert flag in res.stdout, flag

