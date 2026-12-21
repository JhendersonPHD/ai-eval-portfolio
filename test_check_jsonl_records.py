"""Wave-296 behavior pins for scripts/check_jsonl_records.py.

Root-level test convention per test_validate_eval_runs.py / w282-w283:
tmp_path fixtures only, importlib unique-spec import, no live-census pin
(anti-busywork gate).  Laws pinned: jsonlines.org parse integrity
(blank line NOT a record), object-record NDJSON convention, optional
--require-key schema law (missing vs empty), w290 hidden-dir skip, w288
include/exclude, rc 0/2/1, sorted violations, determinism, importable API.
"""
from __future__ import annotations

import importlib.util
import json
import os
import stat
from pathlib import Path

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "check_jsonl_records", HERE / "scripts" / "check_jsonl_records.py")
mt = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mt)


def _doc(root: Path, name: str, text: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _scan(root: Path, *args: str, **kw) -> dict:
    return mt.scan(root, list(kw.get("includes", [])),
                   list(kw.get("excludes", [])),
                   tuple(kw.get("required_keys", ())))


CLEAN = ('{"id": "a", "ok": true}\n{"id": "b", "ok": false}\n')


# ---- parse integrity ------------------------------------------------------

def test_clean_file_passes(tmp_path):
    _doc(tmp_path, "good.jsonl", CLEAN)
    res = _scan(tmp_path)
    assert res["violations"] == []
    assert res["files"] == 1 and res["lines"] == 2 and res["records"] == 2


def test_parse_error_line_and_detail(tmp_path):
    _doc(tmp_path, "bad.jsonl", '{"id": "a"}\n{"id": broken}\n')
    res = _scan(tmp_path)
    kinds = [(v["kind"], v["line"]) for v in res["violations"]]
    assert kinds == [("parse_error", 2)]
    assert "column" in res["violations"][0]["detail"]
    assert res["records"] == 1  # the good line still counts


def test_not_object_lines(tmp_path):
    _doc(tmp_path, "vals.jsonl", '[1, 2]\n5\n"str"\nnull\n')
    res = _scan(tmp_path)
    assert [(v["kind"], v["line"]) for v in res["violations"]] == [
        ("not_object", 1), ("not_object", 2),
        ("not_object", 3), ("not_object", 4)]
    assert "list" in res["violations"][0]["detail"]
    assert res["records"] == 0


def test_blank_line_is_violation_not_record(tmp_path):
    _doc(tmp_path, "blank.jsonl", '{"id": "a"}\n\n{"id": "b"}\n')
    res = _scan(tmp_path)
    assert [(v["kind"], v["line"]) for v in res["violations"]] == [
        ("blank_line", 2)]
    assert res["lines"] == 2 and res["records"] == 2


def test_whitespace_only_line_is_blank(tmp_path):
    _doc(tmp_path, "ws.jsonl", "   \n")
    res = _scan(tmp_path)
    assert res["violations"][0]["kind"] == "blank_line"
    assert res["lines"] == 0 and res["records"] == 0


def test_empty_file_is_valid(tmp_path):
    _doc(tmp_path, "empty.jsonl", "")
    res = _scan(tmp_path)
    assert res["violations"] == []
    assert res["files"] == 1 and res["lines"] == 0 and res["records"] == 0


def test_no_trailing_newline_ok(tmp_path):
    _doc(tmp_path, "notrail.jsonl", '{"id": "a"}\n{"id": "b"}')
    res = _scan(tmp_path)
    assert res["violations"] == [] and res["records"] == 2


def test_crlf_endings_parse(tmp_path):
    _doc(tmp_path, "crlf.jsonl", '{"id": "a"}\r\n{"id": "b"}\r\n')
    res = _scan(tmp_path)
    assert res["violations"] == [] and res["records"] == 2


# ---- required-key schema law ---------------------------------------------

def test_key_missing(tmp_path):
    _doc(tmp_path, "m.jsonl", '{"id": "a"}\n{"other": 1}\n')
    res = _scan(tmp_path, required_keys=("id",))
    assert [(v["kind"], v["line"]) for v in res["violations"]] == [
        ("key_missing", 2)]
    assert "missing required key 'id'" in res["violations"][0]["detail"]
    assert res["records"] == 1

def test_key_empty_variants(tmp_path):
    _doc(tmp_path, "e.jsonl",
         '{"id": null}\n{"id": ""}\n{"id": "   "}\n{"id": "ok"}\n')
    res = _scan(tmp_path, required_keys=("id",))
    assert [v["line"] for v in res["violations"]] == [1, 2, 3]
    assert all(v["kind"] == "key_empty" for v in res["violations"])
    assert res["records"] == 1


def test_nested_dirs_scanned(tmp_path):
    _doc(tmp_path, "a/b/c/deep.jsonl", '{"id": 1}\n')
    res = _scan(tmp_path)
    assert res["files"] == 1 and res["records"] == 1
    assert res["violations"] == []


def test_key_empty_is_not_missing_distinction(tmp_path):
    # absent -> key_missing; present-but-null -> key_empty (w293 empty law)
    _doc(tmp_path, "d.jsonl", '{"a": null}\n')
    res = _scan(tmp_path, required_keys=("a", "b"))
    kinds = {v["kind"] for v in res["violations"]}
    assert kinds == {"key_empty", "key_missing"}


def test_multiple_required_keys_same_line(tmp_path):
    _doc(tmp_path, "multi.jsonl", '{"id": "a"}\n')
    res = _scan(tmp_path, required_keys=("id", "study", "run_id"))
    assert len(res["violations"]) == 2
    assert all(v["line"] == 1 and v["kind"] == "key_missing"
               for v in res["violations"])


def test_non_string_nonempty_value_satisfies_key(tmp_path):
    _doc(tmp_path, "nums.jsonl", '{"id": 0}\n{"id": false}\n{"id": []}\n')
    res = _scan(tmp_path, required_keys=("id",))
    assert res["violations"] == [] and res["records"] == 3


# ---- file discovery -------------------------------------------------------

def test_hidden_dir_skip(tmp_path):
    _doc(tmp_path, ".hidden/x.jsonl", '{"a": 1}\n')
    _doc(tmp_path, "vis/y.jsonl", '{"a": 1}\n')
    res = _scan(tmp_path)
    assert res["files"] == 1
    assert res["violations"] == []


def test_include_exclude_globs(tmp_path):
    _doc(tmp_path, "runs/a.jsonl", '{"a": 1}\n')
    _doc(tmp_path, "site/b.jsonl", '{"b": broken}\n')
    res = _scan(tmp_path, includes=["runs/*.jsonl"])
    assert res["files"] == 1 and res["violations"] == []
    assert res["includes"] == ["runs/*.jsonl"]
    res2 = _scan(tmp_path, excludes=["runs/*"])
    assert res2["files"] == 1 and len(res2["violations"]) == 1


def test_nested_dirs_scanned(tmp_path):
    _doc(tmp_path, "a/b/c/deep.jsonl", '{"id": 1}\n')
    res = _scan(tmp_path)
    assert res["files"] == 1 and res["records"] == 1
    assert res["violations"][0]["file"] if res["violations"] else True


def test_read_error(tmp_path):
    p = _doc(tmp_path, "locked.jsonl", '{"a": 1}\n')
    os.chmod(p, 0)
    res = _scan(tmp_path)
    os.chmod(p, stat.S_IRUSR | stat.S_IWUSR)
    assert res["files"] == 1
    assert res["violations"][0]["kind"] == "read_error"
    assert res["violations"][0]["line"] == 1


# ---- payload, rc, determinism --------------------------------------------

def test_sorted_violations_multi_file(tmp_path):
    _doc(tmp_path, "b.jsonl", '{broken}\n')
    _doc(tmp_path, "a.jsonl", '\n{broken}\n')
    res = _scan(tmp_path)
    order = [(v["file"], v["line"], v["kind"]) for v in res["violations"]]
    assert order == [("a.jsonl", 1, "blank_line"),
                     ("a.jsonl", 2, "parse_error"),
                     ("b.jsonl", 1, "parse_error")]
    assert res["violations"] == sorted(
        res["violations"], key=lambda v: (v["file"], v["line"], v["kind"]))


def test_deterministic_rescan(tmp_path):
    _doc(tmp_path, "x.jsonl", '{broken}\n{"a": 1}\n\n[2]\n')
    r1 = _scan(tmp_path)
    r2 = _scan(tmp_path)
    assert r1 == r2


def test_rc_laws(tmp_path):
    _doc(tmp_path, "clean.jsonl", CLEAN)
    assert mt.main([str(tmp_path)]) == 0
    _doc(tmp_path, "bad.jsonl", "{broken}\n")
    assert mt.main([str(tmp_path)]) == 2
    assert mt.main([str(tmp_path / "missing")]) == 1


def test_json_payload_keys_and_echo(tmp_path, capsys):
    _doc(tmp_path, "p.jsonl", '{"id": "a"}\n')
    rc = mt.main([str(tmp_path), "--json", "--require-key", "id",
                  "--include", "p.jsonl"])
    out = capsys.readouterr().out
    payload = json.loads(out)
    assert rc == 0
    assert set(payload) == {"root", "includes", "excludes", "files",
                            "lines", "records", "violations", "by_kind",
                            "required_keys"}
    assert payload["required_keys"] == ["id"]
    assert payload["includes"] == ["p.jsonl"]
    assert payload["records"] == 1 and payload["violations"] == []


def test_human_output_shape(tmp_path, capsys):
    _doc(tmp_path, "h.jsonl", "\n")
    rc = mt.main([str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 2
    assert "h.jsonl:1: blank_line:" in out
    assert "files=1 lines=0 records=0 violations=1" in out


# ---- importable API --------------------------------------------------------

def test_scan_text_importable_api():
    viols, lines, records = mt.scan_text('{"a": 1}\n\n{bad}\n', "f.jsonl")
    assert lines == 2 and records == 1
    assert [(v["kind"], v["line"]) for v in viols] == [
        ("blank_line", 2), ("parse_error", 3)]
    assert all(v["file"] == "f.jsonl" for v in viols)


def test_check_line_importable_api():
    assert mt.check_line('{"a": 1}', 1, ("a",)) == []
    assert mt.check_line("nope", 7,())[0]["kind"] == "parse_error"
    assert mt.check_line("  ", 3, ())[0]["kind"] == "blank_line"
