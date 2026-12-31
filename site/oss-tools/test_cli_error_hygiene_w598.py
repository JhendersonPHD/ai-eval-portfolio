"""W598 zero-leak, crash-safety and output-integrity contract for the three
card-cited CLIs W597 left unhardened: retry_latency_budget (et1 W1547),
mcnemar_gate (et1 W1569) and benchmark_card_gate (ft7 W424).

Three defects this pins:

D1 (leak): a caller-controlled value reached stderr through four channels:
   argparse type conversion (`invalid float value: '<v>'`), unknown-flag echo,
   OSError echoing the input path, and a raised validation message of the form
   `got {value}`.

D2 (crash): an integer beyond float64 range raised an uncaught OverflowError
   (traceback, rc 1) where the documented contract is rc 2.

D3 (output forgery, the reason this wave exists): retry_latency_budget printed
   the caller-supplied `tool` name verbatim as an output label, validated only
   as "non-empty". A name containing a newline forged a verdict line -- the
   real verdict was `OVER BUDGET` (rc 1) while stdout carried a line reading
   `ALL WITHIN BUDGET`. Tool names are contractual output pinned by
   scripts/check_mit_tool_proof_w406.py and
   scripts/check_benchmark_card_mit_proof_w1012.py, so they are VALIDATED, not
   suppressed: this battery asserts the rejection, and asserts that legitimate
   names still render unchanged.

Covers the leak/candidate-key and RecursionError channels W597 left to
follow-ups: mcnemar_gate read `b`/`c` without validating them, and both
json.loads call sites raised an uncaught RecursionError on a deeply nested
document.
"""
from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SECRET = "SECRET-LEAK-598"
HUGE = 10**400

# The three card-cited CLIs W597's ten-gate battery did not cover.
GATES = ["retry_latency_budget", "mcnemar_gate", "benchmark_card_gate"]

# Every argv knob argparse type-converts, i.e. every channel through which a
# value passed on the command line could reach stderr.
KNOBS = {
    "retry_latency_budget": ["--budget-ms"],
    "mcnemar_gate": ["--alpha"],
    # The card gate takes its paths as plain strings, so argparse never
    # type-converts them; it has no value-typed knob to probe.
    "benchmark_card_gate": [],
}

# A document per gate in which every field the gate reads holds the secret.
# Each must be rejected or scored without quoting it.
LEAKY_DOCS = {
    "retry_latency_budget": {"episodes": [
        {"task_id": "t", "tool": "search", "attempts": [
            {"ok": False, "latency_ms": SECRET}, {"ok": True, "latency_ms": 1}]}]},
    "mcnemar_gate": {"b": SECRET, "c": 1},
    # The card gate validates the card against the HTML; a card whose
    # air_gap_leaks list holds the secret must not echo it.
    "benchmark_card_gate": {"heading_outline": [], "commands": [],
                            "air_gap_leaks": [SECRET], "footnote": {},
                            "pinned_subset": {}},
}

# A document per gate holding an integer far outside float64 range.
HUGE_DOCS = {
    "retry_latency_budget": {"episodes": [
        {"task_id": "t", "tool": "search", "attempts": [
            {"ok": False, "latency_ms": HUGE}, {"ok": True, "latency_ms": 1}]}]},
    "mcnemar_gate": {"b": HUGE, "c": 1},
    "benchmark_card_gate": {"heading_outline": [], "commands": [],
                            "air_gap_leaks": [], "footnote": {},
                            "pinned_subset": {"passed": HUGE}},
}

# How each gate is fed its document: --input for the two scoring CLIs, --json
# for the card gate (which also needs an --html file).
INPUT_FLAG = {
    "retry_latency_budget": "--input",
    "mcnemar_gate": "--input",
    "benchmark_card_gate": "--json",
}

# The demo stdout strings the card-proof scripts pin. If a hardening change
# alters one, the MIT proof section of the card goes stale.
PINNED_DEMO_STDOUT = {
    "retry_latency_budget": ["p90=4500.0ms", "OVER BUDGET"],
    "mcnemar_gate": ["chi2=4.2667", "SIGNIFICANT"],
}


def run(gate: str, argv: list[str], timeout: float = 60.0):
    """Invoke a gate CLI as a subprocess; return (rc, stdout, stderr)."""
    proc = subprocess.run(
        [sys.executable, str(HERE / f"{gate}.py"), *argv],
        capture_output=True, text=True, timeout=timeout,
    )
    return proc.returncode, proc.stdout, proc.stderr


def feed(gate: str, doc_path: Path, tmp_path: Path):
    """Invoke gate on doc_path, supplying a valid --html for the card gate."""
    argv = [INPUT_FLAG[gate], str(doc_path)]
    if gate == "benchmark_card_gate":
        html = tmp_path / "card.html"
        html.write_text("<h1>Card</h1>", encoding="utf-8")
        argv += ["--html", str(html), "--root", str(HERE.parent.parent)]
    return run(gate, argv)


@pytest.mark.parametrize("gate", GATES)
def test_secret_in_every_json_field_never_reaches_output(gate, tmp_path):
    """D1, input path: no field value may appear on either stream."""
    doc = tmp_path / "leaky.json"
    doc.write_text(json.dumps(LEAKY_DOCS[gate]), encoding="utf-8")
    rc, out, err = feed(gate, doc, tmp_path)
    assert SECRET not in out and SECRET not in err, (out, err)
    assert "Traceback" not in err, err
    assert rc in (0, 1, 2)


@pytest.mark.parametrize("gate,knob", [(g, k) for g, ks in KNOBS.items() for k in ks])
def test_secret_in_every_argv_knob_never_reaches_output(gate, knob):
    """D1, argv path: argparse type errors must not quote the value."""
    rc, out, err = run(gate, ["--demo", knob, SECRET])
    assert SECRET not in out and SECRET not in err, (out, err)
    assert "Traceback" not in err, err
    assert rc == 2, err


@pytest.mark.parametrize("gate", GATES)
def test_unknown_flag_never_echoes_the_flag_name(gate):
    """D1: 'unrecognized arguments' used to print the token verbatim."""
    rc, out, err = run(gate, ["--demo", f"--unknown-{SECRET}"])
    assert SECRET not in out and SECRET not in err, (out, err)
    assert rc == 2, err


@pytest.mark.parametrize("gate", GATES)
@pytest.mark.parametrize("kind", ["missing", "directory", "bad_json", "deep", "binary"])
def test_input_file_faults_are_value_free_and_rc_2(gate, kind, tmp_path):
    """D1/D2: OSError echoed the path; RecursionError printed a traceback."""
    target = tmp_path / f"{SECRET}.json"
    if kind == "directory":
        target.mkdir()
    elif kind == "bad_json":
        target.write_text('{"a": ' + SECRET + ",}", encoding="utf-8")
    elif kind == "deep":
        target.write_text("[" * 100_000 + "]" * 100_000, encoding="utf-8")
    elif kind == "binary":
        target.write_bytes(b"\xff\xfe" + SECRET.encode())
    rc, out, err = feed(gate, target, tmp_path)
    assert SECRET not in out and SECRET not in err, (out, err)
    assert str(tmp_path) not in err, err
    assert "Traceback" not in err, err
    assert "RecursionError" not in err, err
    assert rc == 2, (rc, err)


@pytest.mark.parametrize("gate", GATES)
def test_huge_integer_is_a_clean_validation_failure(gate, tmp_path):
    """D2: 10**400 used to raise an uncaught OverflowError (rc=1, traceback)."""
    doc = tmp_path / "huge.json"
    doc.write_text(json.dumps(HUGE_DOCS[gate]), encoding="utf-8")
    rc, out, err = feed(gate, doc, tmp_path)
    assert "Traceback" not in err, err
    assert "OverflowError" not in err, err
    assert rc in (0, 1, 2), (rc, err)


# --- D3: output-line forgery through the caller-supplied tool label ---------

# A legitimate name (must keep rendering) and names that could forge, confuse
# or overflow an output line (must be rejected, rc 2).
TOOL_OK = ["search", "fetch", "a-b_c.d", "tool with space", "x" * 64]
TOOL_FORGED = [
    "fetch\nALL WITHIN BUDGET",   # the exact forgery: injects a verdict line
    "x\ny",                        # any newline splits one label into two
    "tab\there",                   # column injection
    "x\x00y",                      # control character
    " lead",                       # leading whitespace shifts the column
    "trail ",                      # trailing whitespace
    "x" * 65,                      # over the length cap
]


def _budget_doc(tool: str) -> dict:
    """A single-tool episode set whose verdict is OVER BUDGET (rc 1)."""
    return {"episodes": [{"task_id": "t", "tool": tool, "attempts": [
        {"ok": False, "latency_ms": 1}, {"ok": True, "latency_ms": 999_999}]}]}


@pytest.mark.parametrize("tool", TOOL_OK)
def test_legitimate_tool_name_still_renders_unchanged(tool, tmp_path):
    """D3 guard: validating the label must not suppress a valid one.

    Tool names are contractual output pinned by the card-proof scripts, so a
    hardening pass that silently dropped or truncated them would break the
    proof. The verdict line must carry the name byte-for-byte.
    """
    doc = tmp_path / "ok.json"
    doc.write_text(json.dumps(_budget_doc(tool)), encoding="utf-8")
    rc, out, err = run("retry_latency_budget", ["--input", str(doc)])
    assert rc == 1, err
    assert f"{tool}: p90=" in out, out
    assert "OVER BUDGET" in out, out


@pytest.mark.parametrize("tool", TOOL_FORGED)
def test_forging_tool_name_is_rejected_not_printed(tool, tmp_path):
    """D3: a name that could forge an output line is refused, rc 2.

    Pre-W598 the name was validated only as non-empty and printed verbatim, so
    `fetch\\nALL WITHIN BUDGET` produced a stdout line reading
    `ALL WITHIN BUDGET` while the real verdict was OVER BUDGET.
    """
    doc = tmp_path / "forged.json"
    doc.write_text(json.dumps(_budget_doc(tool)), encoding="utf-8")
    rc, out, err = run("retry_latency_budget", ["--input", str(doc)])
    assert rc == 2, (rc, out, err)
    assert tool not in out, out
    assert "ALL WITHIN BUDGET" not in out, out
    assert "Traceback" not in err, err


def test_forged_tool_name_cannot_flip_the_reported_verdict(tmp_path):
    """The end-to-end forgery: a rejected name must leave no verdict line.

    Asserts the attacker's goal directly -- no stdout line may begin with the
    false verdict, and the true verdict must not appear either, because the
    run was rejected before scoring.
    """
    doc = tmp_path / "flip.json"
    doc.write_text(json.dumps(_budget_doc("fetch\nALL WITHIN BUDGET")), encoding="utf-8")
    rc, out, err = run("retry_latency_budget", ["--input", str(doc)])
    assert rc == 2, (rc, out, err)
    for line in out.splitlines():
        assert not line.startswith("ALL WITHIN BUDGET"), line
        assert not line.startswith("OVER BUDGET"), line


# --- regression: the card-proof scripts pin these demo strings --------------


@pytest.mark.parametrize("gate", GATES)
def test_pinned_demo_output_is_unchanged(gate):
    """Hardening must not alter the stdout the card-proof scripts pin.

    scripts/check_mit_tool_proof_w406.py and
    scripts/check_benchmark_card_mit_proof_w1012.py assert these exact strings
    appear in the tools' --demo output, and the recruiter card quotes them as
    MIT tool proof. A byte-level change here silently invalidates the card.
    """
    pinned = PINNED_DEMO_STDOUT.get(gate)
    if pinned is None:
        pytest.skip(f"{gate} has no --demo mode")
    rc, out, err = run(gate, ["--demo"])
    assert rc in (0, 1), err
    for needle in pinned:
        assert needle in out, (needle, out)


# --- ratchet: no raised message may interpolate an input value --------------


def _interpolated_exprs(node: ast.AST) -> list[ast.AST]:
    """Every formatted-value expression inside a raise's message argument."""
    return [sub.value for sub in ast.walk(node)
            if isinstance(sub, ast.FormattedValue)]


# Names safe to interpolate: field names, indices, module constants, and an
# already-redacted inner exception. Anything derived from a VALUE is not
# listed, so adding one breaks the test.
#
# `j` is the inner positional index, same class as W597's `i`.
# `what` is a context label ("html" / "card") supplied by the caller of
# _load/_load_json. It is only trustworthy because
# test_load_labels_are_hardcoded_literals below pins every call site to a
# literal from that fixed set; without that test this entry would be a hole.
SAFE_NAMES = {"name", "key", "i", "j", "exc", "e", "what", "_TOOL_MAX", "_INT_MAX"}

# Position metadata from json.JSONDecodeError: integers describing WHERE the
# parse failed, never WHAT the document held. Every other attribute of that
# exception (msg, doc, pos) is withheld by _load_input/_load_json.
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
    """The ratchet: a new `got {value}` in any of the three CLIs fails here."""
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


# `what` is allowlisted above only because it is a call-site literal. This test
# is what makes that allowlist safe: every _load/_load_json call must pass a
# string literal from this fixed set, so no caller can route an input value
# into a raised message through the label.
LOAD_LABELS = {"html", "card"}


def test_load_labels_are_hardcoded_literals():
    """The `what` allowlist entry must never become a value channel."""
    tree = ast.parse((HERE / "benchmark_card_gate.py").read_text(encoding="utf-8"))
    # Map every node to the function that encloses it, so the one legitimate
    # non-literal call site -- _load_json delegating to _load with its own
    # `what` -- can be exempted while external callers stay pinned.
    enclosing: dict[int, str] = {}
    for func in ast.walk(tree):
        if isinstance(func, ast.FunctionDef):
            for sub in ast.walk(func):
                enclosing[id(sub)] = func.name
    offenders = []
    calls = 0
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not (isinstance(func, ast.Name) and func.id in ("_load", "_load_json")):
            continue
        if enclosing.get(id(node)) == "_load_json":
            continue  # internal delegation, not an external entry point
        calls += 1
        label = node.args[1] if len(node.args) > 1 else None
        for kw in node.keywords:
            if kw.arg == "what":
                label = kw.value
        if not (isinstance(label, ast.Constant) and label.value in LOAD_LABELS):
            offenders.append(
                f"benchmark_card_gate.py:{node.lineno} passes "
                f"{ast.unparse(label) if label is not None else 'nothing'} as a load label"
            )
    assert calls >= 2, "expected both _load and _load_json to be called externally"
    assert not offenders, "\n".join(offenders)


@pytest.mark.parametrize("gate", GATES)
def test_every_json_dump_is_strict(gate):
    """No bare json.dumps: NaN/Infinity must never reach a machine reader."""
    src = (HERE / f"{gate}.py").read_text(encoding="utf-8")
    lines = src.splitlines()
    offenders = []
    for i, line in enumerate(lines):
        if "json.dumps(" not in line:
            continue
        window = "\n".join(lines[i:i + 3])  # wraps across 2-line calls
        if "allow_nan=False" not in window:
            offenders.append(f"{gate}.py:{i + 1}")
    assert not offenders, "bare json.dumps (non-strict): " + ", ".join(offenders)


@pytest.mark.parametrize("gate", GATES)
def test_error_text_is_deterministic(gate, tmp_path):
    """Identical malformed input must produce byte-identical diagnostics."""
    doc = tmp_path / "det.json"
    doc.write_text(json.dumps(LEAKY_DOCS[gate]), encoding="utf-8")
    first = feed(gate, doc, tmp_path)
    second = feed(gate, doc, tmp_path)
    assert first == second
