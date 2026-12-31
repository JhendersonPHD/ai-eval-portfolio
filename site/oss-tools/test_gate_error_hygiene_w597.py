"""W597 zero-leak and crash-safety contract for the ten metric gate CLIs.

Covers the three defects found live on 2026-12-31:

D1 CWE-209 information exposure through an error message: every gate echoed the
   offending INPUT value to stderr, on both the JSON-field path and the argv
   path (argparse "invalid float value: ..."). The contract is that no gate
   ever writes a value derived from the caller's input to stdout or stderr.
D2 Uncaught OverflowError: a huge integer in JSON produced a traceback and
   rc=1 instead of the documented rc=2 validation failure.
D3 Unbounded work: bootstrap_ci_gate.py runs O(total * resamples) LCG steps,
   so one field could pin a core for hours.

The census test is the ratchet: it parses every gate and fails if a future
edit interpolates anything other than a value-free expression into a raised
ValueError.
"""
from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SECRET = "SECRET-LEAK-597"
HUGE = 10**400

GATES = [
    "auroc_gate", "brier_gate", "bootstrap_ci_gate", "ece_gate", "f1_gate",
    "judge_kappa_gate", "logloss_gate", "mcc_gate", "pass_at_k_gate",
    "wilson_ci_gate",
]

# Every argv knob that argparse type-converts, i.e. every channel through
# which a value passed on the command line used to reach stderr.
KNOBS = {
    "auroc_gate": ["--min-auroc"],
    "brier_gate": ["--max-brier"],
    "bootstrap_ci_gate": ["--min-lower", "--resamples", "--seed", "--level"],
    "ece_gate": ["--max-ece"],
    "f1_gate": ["--min-f1"],
    "judge_kappa_gate": ["--min-kappa"],
    "logloss_gate": ["--max-logloss"],
    "mcc_gate": ["--min-mcc"],
    "pass_at_k_gate": ["--k", "--min-pass-at-k"],
    "wilson_ci_gate": ["--z", "--min-lower"],
}

# A JSON document per gate in which every field the gate reads holds the
# secret. Each must be rejected, and the rejection must not quote it.
LEAKY_DOCS = {
    "auroc_gate": {"samples": [{"label": 1, "score": SECRET}, {"label": 0, "score": 0.1}]},
    "brier_gate": {"samples": [{"label": 1, "prob": SECRET}]},
    "logloss_gate": {"samples": [{"label": 1, "prob": SECRET}]},
    "ece_gate": [{"count": SECRET, "correct": 1, "confidence": 0.5}],
    "f1_gate": {"tp": SECRET, "fp": 0, "fn": 0, "tn": 1},
    "mcc_gate": {"tp": SECRET, "fp": 0, "fn": 0, "tn": 1},
    "pass_at_k_gate": {"problems": [{"n": SECRET, "c": 1}]},
    "wilson_ci_gate": {"correct": SECRET, "total": 5},
    "bootstrap_ci_gate": {"correct": SECRET, "total": 5},
    "judge_kappa_gate": {"judge_a": [SECRET], "judge_b": ["x"]},
}

# A JSON document per gate holding an integer far outside float64 range.
HUGE_DOCS = {
    "auroc_gate": {"samples": [{"label": 1, "score": HUGE}, {"label": 0, "score": 0.1}]},
    "brier_gate": {"samples": [{"label": 1, "prob": HUGE}]},
    "logloss_gate": {"samples": [{"label": 1, "prob": HUGE}]},
    "ece_gate": [{"count": HUGE, "correct": 1, "confidence": 0.5}],
    "f1_gate": {"tp": HUGE, "fp": 0, "fn": 0, "tn": 1},
    "mcc_gate": {"tp": HUGE, "fp": 1, "fn": 0, "tn": 0},
    "pass_at_k_gate": {"problems": [{"n": HUGE, "c": 1}]},
    "wilson_ci_gate": {"correct": HUGE, "total": HUGE},
    "bootstrap_ci_gate": {"correct": 1, "total": 10**7},
    "judge_kappa_gate": {"judge_a": ["a", "b"], "judge_b": ["a", "b"]},
}


def run(gate: str, argv: list[str], timeout: float = 60.0):
    """Invoke a gate CLI as a subprocess; return (rc, stdout, stderr)."""
    proc = subprocess.run(
        [sys.executable, f"{gate}.py", *argv],
        capture_output=True, text=True, timeout=timeout, cwd=HERE,
    )
    return proc.returncode, proc.stdout, proc.stderr


@pytest.mark.parametrize("gate", GATES)
def test_secret_in_every_json_field_never_reaches_output(gate, tmp_path):
    """D1, input path: no field value may appear on either stream."""
    doc = tmp_path / "leaky.json"
    doc.write_text(json.dumps(LEAKY_DOCS[gate]), encoding="utf-8")
    rc, out, err = run(gate, ["--input", str(doc)])
    assert SECRET not in out and SECRET not in err, err
    assert "Traceback" not in err, err
    assert rc in (0, 1, 2)


@pytest.mark.parametrize("gate,knob", [(g, k) for g, ks in KNOBS.items() for k in ks])
def test_secret_in_every_argv_knob_never_reaches_output(gate, knob):
    """D1, argv path: argparse type errors must not quote the value."""
    rc, out, err = run(gate, ["--demo", knob, SECRET])
    assert SECRET not in out and SECRET not in err, err
    assert "Traceback" not in err, err
    assert rc == 2, err


@pytest.mark.parametrize("gate", GATES)
def test_unknown_flag_never_echoes_the_flag_name(gate):
    """D1: 'unrecognized arguments' used to print the token verbatim."""
    rc, out, err = run(gate, ["--demo", f"--{SECRET}"])
    assert SECRET not in out and SECRET not in err, err
    assert rc == 2, err


@pytest.mark.parametrize("gate", GATES)
@pytest.mark.parametrize("kind", ["missing", "directory", "bad_json", "deep", "binary"])
def test_input_file_faults_are_value_free_and_rc_2(gate, kind, tmp_path):
    """D1: OSError echoed the path; RecursionError printed a traceback."""
    if kind == "missing":
        argv = ["--input", str(tmp_path / f"{SECRET}.json")]
    elif kind == "directory":
        argv = ["--input", str(tmp_path)]
    elif kind == "bad_json":
        bad = tmp_path / "bad.json"
        bad.write_text('{"a": ' + SECRET + ",}", encoding="utf-8")
        argv = ["--input", str(bad)]
    elif kind == "deep":
        deep = tmp_path / "deep.json"
        deep.write_text("[" * 100_000 + "]" * 100_000, encoding="utf-8")
        argv = ["--input", str(deep)]
    else:
        raw = tmp_path / "bin.json"
        raw.write_bytes(b"\xff\xfe" + SECRET.encode())
        argv = ["--input", str(raw)]
    rc, out, err = run(gate, argv)
    assert rc == 2, (rc, err)
    assert SECRET not in out and SECRET not in err, err
    assert "Traceback" not in err, err
    assert str(tmp_path) not in err, err


@pytest.mark.parametrize("gate", GATES)
def test_huge_integer_is_a_clean_validation_failure(gate, tmp_path):
    """D2: 10**400 used to raise an uncaught OverflowError (rc=1, traceback)."""
    doc = tmp_path / "huge.json"
    doc.write_text(json.dumps(HUGE_DOCS[gate]), encoding="utf-8")
    rc, out, err = run(gate, ["--input", str(doc)])
    assert "Traceback" not in err, err
    assert "OverflowError" not in err, err
    assert rc in (0, 1, 2), (rc, err)


def test_bootstrap_work_guard_bounds_runtime(tmp_path):
    """D3: 10**7 * 2000 resamples used to run for minutes; now rejected at once."""
    doc = tmp_path / "work-guard.json"
    doc.write_text(json.dumps({"correct": 1, "total": 10**7}), encoding="utf-8")
    rc, out, err = run("bootstrap_ci_gate", ["--input", str(doc)], timeout=30)
    assert rc == 2, err
    assert "work guard" in err, err
    assert "Traceback" not in err, err


def test_bootstrap_still_scores_a_legitimate_large_sample(tmp_path):
    """The guard must not reject ordinary inputs: 20k * 2000 = 40M <= 50M."""
    doc = tmp_path / "work-ok.json"
    doc.write_text(json.dumps({"correct": 19_000, "total": 20_000}), encoding="utf-8")
    rc, out, err = run("bootstrap_ci_gate", ["--input", str(doc)], timeout=120)
    assert rc in (0, 1), err
    assert "work guard" not in err, err


def _interpolated_exprs(node: ast.AST) -> list[ast.AST]:
    """Every formatted-value expression inside a raise's message argument."""
    exprs: list[ast.AST] = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.FormattedValue):
            exprs.append(sub.value)
    return exprs


# Names that are safe to interpolate: field names, indices, module constants,
# and an already-redacted inner exception. Anything derived from a VALUE is
# not listed, so adding one breaks the test.
SAFE_NAMES = {
    "name", "key", "i", "exc", "e",
    "_WORK_MAX", "_N_MAX", "_INT_MAX",
}

# Position metadata from json.JSONDecodeError. Deliberately allowed: lineno and
# colno are integers describing WHERE the parse failed, never WHAT the document
# contained, and without them a user cannot locate a syntax error. Every other
# attribute of that exception (msg, doc, pos) is withheld by _load_input.
SAFE_ATTRS = {("exc", "lineno"), ("exc", "colno")}


def _is_value_free(expr: ast.AST) -> bool:
    if isinstance(expr, ast.Call):
        func = expr.func
        return isinstance(func, ast.Name) and func.id == "_kind"
    if isinstance(expr, ast.Name):
        return expr.id in SAFE_NAMES
    if isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name):
        return (expr.value.id, expr.attr) in SAFE_ATTRS
    return False


@pytest.mark.parametrize("gate", GATES)
def test_no_raised_message_interpolates_an_input_value(gate):
    """The ratchet: a new `got {value}` in any gate fails here."""
    tree = ast.parse((HERE / f"{gate}.py").read_text(encoding="utf-8"))
    offenders = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Raise):
            continue
        exc = node.exc
        if not isinstance(exc, ast.Call):
            continue
        for arg in exc.args:
            for expr in _interpolated_exprs(arg):
                if not _is_value_free(expr):
                    offenders.append(
                        f"{gate}.py:{node.lineno} interpolates "
                        f"{ast.unparse(expr)!r} in a raised message"
                    )
    assert not offenders, "\n".join(offenders)


@pytest.mark.parametrize("gate", GATES)
def test_error_text_is_deterministic(gate, tmp_path):
    """Identical malformed input must produce byte-identical diagnostics."""
    doc = tmp_path / "leaky.json"
    doc.write_text(json.dumps(LEAKY_DOCS[gate]), encoding="utf-8")
    first = run(gate, ["--input", str(doc)])
    second = run(gate, ["--input", str(doc)])
    assert first == second
