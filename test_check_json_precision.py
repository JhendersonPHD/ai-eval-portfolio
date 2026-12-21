"""Wave-299 behavior tests for check_json_precision.py (l3-portfolio/ai-eval-portfolio).

Convention per w294 test_check_xml_feeds.py: root-level test file, importlib
unique-spec, tmp_path fixtures only, no live-census pin (anti-busywork gate).
Laws pinned: RFC 8259 NaN/Infinity law (bare literals = python-json extension;
strings exempt); overflow-to-inf law (1e400, 400-digit int); excess-precision
law (fractional digits > --max-decimals, default 6; trailing zeros COUNT;
exponent form counts digits before e/E; integers never flagged); line-based
scanner law (violation line = the token's line, .json included); JSONL blank
lines skipped; parse_error/read_error records; w290 hidden skip; w288
include/exclude; rc 0/2/1; --json payload; deterministic sorted order.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "check_json_precision",
    HERE / "scripts" / "check_json_precision.py")
cp = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(cp)


def _doc(root: Path, name: str, text: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _scan(root: Path, **kw) -> dict:
    return cp.scan(root, list(kw.get("includes", [])),
                   list(kw.get("excludes", [])),
                   max_decimals=kw.get("max_decimals", 6))


CLEAN_JSON = '{"accuracy": 0.875, "loss": 0.125, "n": 42, ' \
             '"note": "NaN in a string"}'
CLEAN_JSONL = '{"score": 0.5}\n{"score": 0.25}\n'


# ---- clean corpus ----------------------------------------------------------

def test_clean_corpus_rc0(tmp_path):
    _doc(tmp_path, "a.json", CLEAN_JSON)
    _doc(tmp_path, "b.jsonl", CLEAN_JSONL)
    res = _scan(tmp_path)
    assert res["violations"] == []
    assert res["files"] == 2
    assert res["json_files"] == 1 and res["jsonl_files"] == 1
    assert cp.main([str(tmp_path)]) == 0


# ---- NaN / Infinity literal law (RFC 8259 extension) -----------------------

def test_nan_literal_line_law(tmp_path):
    _doc(tmp_path, "a.json", '{\n  "b":\n  NaN\n}\n')
    (v,) = _scan(tmp_path)["violations"]
    assert v["kind"] == "nan" and v["token"] == "NaN"
    assert v["line"] == 3 and v["file"] == "a.json"


def test_infinity_literals(tmp_path):
    _doc(tmp_path, "a.json", '{"a": Infinity, "b": -Infinity}')
    vs = _scan(tmp_path)["violations"]
    assert [v["token"] for v in vs] == ["-Infinity", "Infinity"]
    assert all(v["kind"] == "infinity" for v in vs)


def test_nan_inside_string_not_flagged(tmp_path):
    _doc(tmp_path, "a.json", CLEAN_JSON)
    assert _scan(tmp_path)["violations"] == []


@pytest.mark.parametrize("tok", ["1e400", "1" + "0" * 399])
def test_overflow_to_inf(tmp_path, tok):
    _doc(tmp_path, "a.json", '{"a": %s}' % tok)
    (v,) = _scan(tmp_path)["violations"]
    assert v["kind"] == "infinity" and "overflow" in v["detail"]


# ---- excess-precision law ---------------------------------------------------

def test_excess_precision_default(tmp_path):
    _doc(tmp_path, "a.json", '{"a": 0.1234567}')
    (v,) = _scan(tmp_path)["violations"]
    assert v["kind"] == "excess_precision"
    assert v["token"] == "0.1234567" and "7" in v["detail"]


def test_precision_boundary_six_ok_seven_flagged(tmp_path):
    _doc(tmp_path, "a.json", '{"a": 0.123456, "b": 0.1234567}')
    vs = _scan(tmp_path)["violations"]
    assert len(vs) == 1 and vs[0]["token"] == "0.1234567"


def test_max_decimals_override(tmp_path):
    _doc(tmp_path, "a.json", '{"a": 0.1234, "b": 0.123}')
    vs = _scan(tmp_path, max_decimals=3)["violations"]
    assert len(vs) == 1 and vs[0]["token"] == "0.1234"


def test_integers_never_flagged(tmp_path):
    _doc(tmp_path, "a.json", '{"a": 1234567890, "b": -42}')
    assert _scan(tmp_path)["violations"] == []


def test_exponent_form_counts_frac_digits(tmp_path):
    _doc(tmp_path, "a.json", '{"a": 1.2345678e3}')
    (v,) = _scan(tmp_path)["violations"]
    assert v["kind"] == "excess_precision" and v["token"] == "1.2345678e3"


def test_trailing_zeros_count(tmp_path):
    _doc(tmp_path, "a.json", '{"a": 0.5000000}')
    (v,) = _scan(tmp_path)["violations"]
    assert v["kind"] == "excess_precision"


def test_negative_number_flagged(tmp_path):
    _doc(tmp_path, "a.json", '{"a": -0.1234567}')
    (v,) = _scan(tmp_path)["violations"]
    assert v["kind"] == "excess_precision" and v["token"] == "-0.1234567"


# ---- JSONL laws --------------------------------------------------------------

def test_jsonl_violation_line_number(tmp_path):
    _doc(tmp_path, "a.jsonl", '{"s": 0.5}\n{"s": NaN}\n{"s": 0.25}\n')
    (v,) = _scan(tmp_path)["violations"]
    assert v["kind"] == "nan" and v["line"] == 2


def test_jsonl_blank_lines_skipped(tmp_path):
    _doc(tmp_path, "a.jsonl", '{"a": 1}\n\n   \n{"b": 2}\n')
    res = _scan(tmp_path)
    assert res["violations"] == [] and res["files"] == 1


def test_jsonl_parse_error_per_line(tmp_path):
    _doc(tmp_path, "a.jsonl", '{"a": 1}\n{"b":\n')
    (v,) = _scan(tmp_path)["violations"]
    assert v["kind"] == "parse_error" and v["line"] == 2


def test_json_parse_error(tmp_path):
    _doc(tmp_path, "a.json", '{"a": }\n')
    (v,) = _scan(tmp_path)["violations"]
    assert v["kind"] == "parse_error" and v["line"] == 1


# ---- error / tree laws -------------------------------------------------------

def test_read_error_recorded(tmp_path):
    p = _doc(tmp_path, "locked.json", CLEAN_JSON)
    p.chmod(0)
    res = _scan(tmp_path)
    (v,) = res["violations"]
    assert v["kind"] == "read_error" and v["line"] == 1
    assert res["files"] == 1


def test_hidden_dir_skip(tmp_path):
    _doc(tmp_path, ".hidden/x.json", '{"a": NaN}')
    _doc(tmp_path, "keep.json", CLEAN_JSON)
    res = _scan(tmp_path)
    assert res["files"] == 1 and res["violations"] == []


def test_include_exclude_and_echo(tmp_path):
    _doc(tmp_path, "a.json", '{"a": NaN}')
    _doc(tmp_path, "sub/b.json", '{"a": NaN}')
    res = _scan(tmp_path, includes=["sub/*.json"])
    assert [v["file"] for v in res["violations"]] == ["sub/b.json"]
    assert res["includes"] == ["sub/*.json"] and res["excludes"] == []
    res2 = _scan(tmp_path, excludes=["a.json"])
    assert len(res2["violations"]) == 1


def test_nested_dirs_posix_rel(tmp_path):
    _doc(tmp_path, "x/y/z.jsonl", '{"s": Infinity}\n')
    (v,) = _scan(tmp_path)["violations"]
    assert v["file"] == "x/y/z.jsonl"


def test_determinism_and_sorted(tmp_path):
    _doc(tmp_path, "b.json", '{"a": NaN, "b": Infinity}')
    _doc(tmp_path, "a.json", '{"c": 0.1234567}')
    r1 = _scan(tmp_path)
    r2 = _scan(tmp_path)
    assert json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True)
    keys = [(v["file"], v["line"], v["kind"], v["token"])
            for v in r1["violations"]]
    assert keys == sorted(keys)


# ---- payload / CLI laws -------------------------------------------------------

def test_payload_keys(tmp_path):
    _doc(tmp_path, "a.json", CLEAN_JSON)
    res = _scan(tmp_path)
    assert set(res) == {"root", "includes", "excludes", "max_decimals",
                        "files", "json_files", "jsonl_files",
                        "violations", "by_kind"}
    assert res["by_kind"] == {}
    _doc(tmp_path, "b.jsonl", '{"s": NaN}\n')
    res = _scan(tmp_path)
    assert res["by_kind"] == {"nan": 1}


def test_rc_laws(tmp_path):
    _doc(tmp_path, "a.json", CLEAN_JSON)
    assert cp.main([str(tmp_path)]) == 0
    _doc(tmp_path, "b.json", '{"a": NaN}')
    assert cp.main([str(tmp_path)]) == 2
    assert cp.main([str(tmp_path / "nope")]) == 1


def test_human_output_shape(tmp_path, capsys):
    _doc(tmp_path, "a.json", '{"a": NaN}')
    assert cp.main([str(tmp_path)]) == 2
    out = capsys.readouterr().out
    assert "a.json:1: nan:" in out
    assert "1 violations" in out and "nan=1" in out


def test_json_flag_payload(tmp_path, capsys):
    _doc(tmp_path, "a.json", CLEAN_JSON)
    assert cp.main([str(tmp_path), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["files"] == 1 and payload["violations"] == []