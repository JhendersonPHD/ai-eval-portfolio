"""Wave 633: mcp_recovery_scorer edge-case + CLI error-handling hardening.

Pre-W633 defects pinned fixed:
1. Python's json.loads accepts the non-standard literals NaN/Infinity/
   -Infinity by default (docs.python.org/3/library/json.html, parse_constant;
   jsonlinter.dev/nan-and-infinity-in-json/). A single NaN latency_ms passed
   validation (nan < 0 is False) and poisoned every percentile, then the
   --json stdout emitted NaN — invalid JSON, breaking the module's own
   output contract. CLI now parses strict; _validate requires finite.
2. latency_ms = 10**400 (valid JSON integer) survived validation and raised
   OverflowError inside _latency_summary -> traceback + exit 1 instead of a
   clean exit-2 error. float() is now wrapped and non-finite -> ValueError.

Exit-code convention follows 0/1/2 (usage + input errors = 2;
python-cli-toolcraft.com advanced-input-parsing-user-experience/
error-handling-and-exit-codes/).
"""
import json
import math
import sys
from pathlib import Path

import pytest

OSS_DIR = Path(__file__).resolve().parent
if str(OSS_DIR) not in sys.path:
    sys.path.insert(0, str(OSS_DIR))

import mcp_recovery_scorer as mrs  # noqa: E402


def _ep(*attempts, **extra):
    return {"task_id": "t", "attempts": list(attempts), **extra}


# ------------------------- validation: finiteness -------------------------

def test_nan_inf_latency_rejected_at_score_level():
    for bad in (float("nan"), float("inf"), float("-inf"), math.nan):
        with pytest.raises(ValueError, match="finite non-negative"):
            mrs.score_episodes([_ep({"ok": False, "error_kind": "timeout",
                                     "latency_ms": 5},
                                    {"ok": True, "latency_ms": bad})])


def test_huge_int_latency_no_overflow_traceback():
    ep = _ep({"ok": False, "error_kind": "timeout", "latency_ms": 5},
             {"ok": True, "latency_ms": 10 ** 400})
    with pytest.raises(ValueError, match="finite non-negative"):
        mrs.score_episodes([ep])


def test_latency_type_messages_distinguish_shape_from_finiteness():
    with pytest.raises(ValueError, match="number required"):
        mrs.score_episodes([_ep({"ok": True, "latency_ms": "12"})])
    with pytest.raises(ValueError, match="number required"):
        mrs.score_episodes([_ep({"ok": True, "latency_ms": [1]})])
    with pytest.raises(ValueError, match="finite non-negative"):
        mrs.score_episodes([_ep({"ok": True, "latency_ms": -0.0001})])


def test_zero_and_float_latency_still_valid():
    r = mrs.score_episodes([_ep({"ok": False, "error_kind": "timeout", "latency_ms": 0},
                                 {"ok": True, "latency_ms": 12.5},
                                 {"ok": True, "latency_ms": 0})], max_attempts=5)
    s = r["per_tool_retry_latency"]["unknown"]
    assert s["count"] == 2 and s["p50"] == 0.0 and s["p99"] == 12.5


# ------------------------- strict JSON at the CLI -------------------------

def test_cli_rejects_nan_literal_with_clean_exit2(tmp_path, capsys):
    f = tmp_path / "eps.json"
    f.write_text('[{"attempts":[{"ok":false,"error_kind":"timeout"},'
                 '{"ok":true,"latency_ms":NaN}]}]')
    assert mrs.main(["--input", str(f)]) == 2
    err = capsys.readouterr().err
    assert err.startswith("mcp_recovery_scorer: NaN is not valid strict JSON")
    assert "Traceback" not in err


@pytest.mark.parametrize("literal", ["Infinity", "-Infinity"])
def test_cli_rejects_infinity_literals(tmp_path, capsys, literal):
    f = tmp_path / "eps.json"
    payload = json.dumps([{"attempts": [{"ok": False, "error_kind": "timeout"},
                                        {"ok": True}]}])
    f.write_text(payload.replace('"timeout"', f'"timeout","latency_ms":{literal}'))
    assert mrs.main(["--input", str(f), "--json"]) == 2
    err = capsys.readouterr().err
    assert err.startswith("mcp_recovery_scorer:") and literal in err
    assert "Traceback" not in err


def test_cli_malformed_json_exits_2_no_traceback(tmp_path, capsys):
    f = tmp_path / "bad.json"
    f.write_text("{not json")
    assert mrs.main(["--input", str(f)]) == 2
    err = capsys.readouterr().err
    assert err.startswith("mcp_recovery_scorer: ") and "Traceback" not in err


def test_cli_directory_input_exits_2(tmp_path, capsys):
    assert mrs.main(["--input", str(tmp_path)]) == 2
    err = capsys.readouterr().err
    assert err.startswith("mcp_recovery_scorer: ") and "Traceback" not in err


def test_cli_wrong_top_level_shape_exits_2(tmp_path, capsys):
    f = tmp_path / "shape.json"
    f.write_text('{"episodes": "nope"}')
    assert mrs.main(["--input", str(f)]) == 2
    assert "top-level object needs an 'episodes' list" in capsys.readouterr().err


# ------------------------- argument contract -------------------------

def test_cli_requires_exactly_one_source_exits_2(capsys):
    with pytest.raises(SystemExit) as nx:   # argparse usage error = exit 2
        mrs.main([])
    assert nx.value.code == 2
    err = capsys.readouterr().err
    assert "exactly one of --input or --demo" in err and "Traceback" not in err


def test_cli_demo_and_input_together_exits_2(tmp_path, capsys):
    f = tmp_path / "eps.json"
    f.write_text("[]")
    with pytest.raises(SystemExit) as nx:
        mrs.main(["--demo", "--input", str(f)])
    assert nx.value.code == 2
    assert "exactly one of --input or --demo" in capsys.readouterr().err


def test_cli_max_attempts_zero_exits_2_via_validation(tmp_path, capsys):
    f = tmp_path / "eps.json"
    f.write_text(json.dumps([{"attempts": [{"ok": True}]}]))
    assert mrs.main(["--input", str(f), "--max-attempts", "0"]) == 2
    err = capsys.readouterr().err
    # W1557 reworded this to "must be an int >= 1"; the contract is a clean
    # validation error naming the flag with rc 2 and no traceback, not the wording.
    assert "max_attempts" in err and ">= 1" in err and "Traceback" not in err


def test_cli_max_attempts_non_integer_argparse_exit2(capsys):
    with pytest.raises(SystemExit) as nx:
        mrs.main(["--demo", "--max-attempts", "abc"])
    assert nx.value.code == 2  # argparse usage error convention
    assert "invalid int value" in capsys.readouterr().err


# ------------------------- happy path stays byte-stable -------------------------

def test_valid_input_unchanged_and_stdout_parses_strict(tmp_path, capsys):
    f = tmp_path / "eps.json"
    f.write_text(json.dumps({
        "episodes": [
            {"tool": "search", "attempts": [{"ok": False, "error_kind": "schema",
                                             "latency_ms": 40},
                                            {"ok": True, "latency_ms": 90.5}]},
            {"attempts": [{"ok": True}]},
        ]}))
    assert mrs.main(["--input", str(f), "--json"]) == 0
    raw = capsys.readouterr().out
    out = json.loads(raw,
                     parse_constant=lambda c: (_ for _ in ()).throw(AssertionError(c)))
    assert out["total"] == 2 and out["schema_recovery_rate"] == 1.0
    assert out["per_tool_retry_latency"]["search"]["p50"] == 90.5
    # zero-leak contract: no input path, no per-task ids on stdout
    assert "eps.json" not in raw and "task_id" not in out


def test_text_mode_line_still_prints(tmp_path, capsys):
    f = tmp_path / "eps.json"
    f.write_text('[]')
    assert mrs.main(["--input", str(f)]) == 0
    assert capsys.readouterr().out.startswith("episodes=0 first_try=0.0")
