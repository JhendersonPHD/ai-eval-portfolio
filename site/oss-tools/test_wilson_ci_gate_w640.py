"""W640 pins: empty-input / malformed-JSON error handling on wilson_ci_gate.

Existing coverage (w411 score semantics, w1559 knob finiteness, w1562
strict-JSON emit) never pins the CWE-209 input-error contract the
_load_input / _ArgParser docstrings claim: every bad-input path exits 2
with a FIXED, value-free message that echoes neither the file path,
the file bytes, nor argv tokens. These pins lock that law with
sentinel canaries, on top of the empty-file / malformed-JSON edge
matrix itself. stdlib + pytest tmp_path only; hermetic, deterministic,
no network, no real files outside tmp_path.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wilson_ci_gate import main, score_wilson, _kind  # noqa: E402

CANARY = "ZZCANARY_SENTINEL_42"


def _run(capsys, argv):
    """True CLI exit code: main() returns it, argparse errors SystemExit (w1559)."""
    try:
        rc = main(argv)
    except SystemExit as exc:
        rc = exc.code if exc.code is not None else 2
    cap = capsys.readouterr()
    assert rc == 2, f"expected exit 2 for {argv}, got {rc}"
    assert cap.out == "", f"stdout must stay empty on error paths: {cap.out!r}"
    assert "Traceback" not in cap.err, cap.err
    return cap.err


def _assert_clean(capsys, argv, path=None, must_contain=None):
    err = _run(capsys, argv)
    assert CANARY not in err, f"file content leaked to stderr: {err!r}"
    if path is not None:
        assert str(path) not in err, f"file path leaked to stderr: {err!r}"
        assert path.name not in err, f"file name leaked to stderr: {err!r}"
    if must_contain is not None:
        assert must_contain in err, f"expected {must_contain!r} in {err!r}"
    return err


def test_empty_and_whitespace_input_rejected(tmp_path, capsys):
    empty = tmp_path / "empty.json"
    empty.write_text("")
    err = _assert_clean(capsys, ["--input", str(empty), "--json"], empty,
                        "input file is not valid JSON")
    # position is structural, not content: the only allowed detail
    assert "line" in err and "column" in err, err
    ws = tmp_path / "ws.json"
    ws.write_text("   \n\t ")
    err2 = _assert_clean(capsys, ["--input", str(ws), "--json"], ws,
                         "input file is not valid JSON")
    assert CANARY not in err2 and "\t" not in err2


def test_truncated_json_reports_position_never_content(tmp_path, capsys):
    p = tmp_path / "trunc.json"
    p.write_text('{"correct": 3, "total": ' + CANARY)
    err = _assert_clean(capsys, ["--input", str(p), "--json"], p,
                        "input file is not valid JSON")
    assert "line 1" in err and "column 25" in err
    assert CANARY not in err


def test_empty_top_level_list_rejected(tmp_path, capsys):
    p = tmp_path / "arr.json"
    p.write_text("[]")
    _assert_clean(capsys, ["--input", str(p), "--json"], p,
                  "non-empty list or single aggregate required")


def test_json_null_and_bool_fields_report_types_not_values(tmp_path, capsys):
    for body in (
        "null",
        '{"correct": null, "total": 5}',
        '{"correct": true, "total": 5}',
        '{"correct": 3.1415926535, "total": 5}',
        '{"correct": "' + CANARY + '", "total": 5}',
    ):
        p = tmp_path / "field.json"
        p.write_text(body)
        err = _assert_clean(capsys, ["--input", str(p), "--json"], p,
                            "aggregate[0]")
        assert CANARY not in err and "3.1415926535" not in err


def test_wrong_typed_aggregate_in_list_names_only_the_index(tmp_path, capsys):
    p = tmp_path / "mix.json"
    p.write_text(json.dumps([{"correct": 1, "total": 2},
                             {"correct": 99999, "total": "bad"}]))
    err = _assert_clean(capsys, ["--input", str(p), "--json"], p,
                        "aggregate[1]")
    assert "99999" not in err and "bad" not in err


def test_unreadable_input_never_echoes_path(tmp_path, capsys):
    missing = tmp_path / "does-not-exist.json"
    _assert_clean(capsys, ["--input", str(missing), "--json"], missing,
                  "input file could not be read")
    _assert_clean(capsys, ["--input", str(tmp_path), "--json"], tmp_path,
                  "input file could not be read")


def test_non_utf8_bytes_rejected_without_echoing_bytes(tmp_path, capsys):
    p = tmp_path / "bad.bin"
    p.write_bytes(b'{"correct": \xff\xfe\x00\x01, "total": 5}')
    err = _assert_clean(capsys, ["--input", str(p), "--json"], p,
                        "input file is not valid UTF-8 text")
    assert "\\xff" not in err and "\xff" not in err


def test_deeply_nested_json_rejected_as_too_deep(tmp_path, capsys):
    p = tmp_path / "deep.json"
    p.write_text("[" * 200000 + "]" * 200000)
    _assert_clean(capsys, ["--input", str(p), "--json"], p,
                  "input JSON is nested too deeply")


def test_argparse_errors_withhold_argv_token(capsys):
    err = _run(capsys, ["--demo", "--z", CANARY, "--json"])
    assert CANARY not in err
    assert "argument value withheld" in err
    assert "usage" in err


def test_argparse_rejects_unknown_option_without_echo(capsys):
    err = _run(capsys, ["--demo", "--" + CANARY])
    assert CANARY not in err
    assert "argument value withheld" in err


def test_error_messages_stable_across_different_bad_content(tmp_path, capsys):
    # same malformed shape + length, different content: identical message,
    # neither payload visible
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_text('{"correct": 111, "total": ' + CANARY + "}")
    b.write_text('{"correct": 999, "total": ' + "q" * 24 + "}")
    ea = _assert_clean(capsys, ["--input", str(a), "--json"], a,
                       "input file is not valid JSON")
    eb = _assert_clean(capsys, ["--input", str(b), "--json"], b,
                       "input file is not valid JSON")
    assert ea == eb
    assert "111" not in ea and "999" not in ea and "qqqq" not in ea


def test_kind_helper_names_types_only():
    assert _kind(None) == "null" and _kind(True) == "bool"
    assert _kind(1) == "int" and _kind(1.5) == "float"
    assert _kind(CANARY) == "str" and _kind([]) == "list"
    assert _kind({}) == "dict"


def test_valid_input_paths_unaffected(tmp_path, capsys):
    p = tmp_path / "ok.json"
    p.write_text(json.dumps({"correct": 42, "total": 50}))
    assert main(["--input", str(p), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["lower"] == 0.7149 and out["passes"] is True
    try:
        score_wilson({"correct": 0, "total": 0})
    except ValueError as exc:
        assert "total>=1" in str(exc)
    else:
        raise AssertionError("expected ValueError for total=0")
