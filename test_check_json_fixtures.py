import importlib.util
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "cjf", pathlib.Path(__file__).parent / "scripts" / "check_json_fixtures.py")
CJF = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CJF)


def _check(tmp_path, name, data, max_kib=64):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data if isinstance(data, bytes) else data.encode())
    return CJF.check_file(p, tmp_path, max_kib)


def test_good_fixture(tmp_path):
    assert _check(tmp_path, "ok.json", '{"a": 1}') == []


def test_parse_error_and_empty(tmp_path):
    assert _check(tmp_path, "bad.json", '{"a": 1,}')[0].startswith("parse error")
    assert _check(tmp_path, "empty.json", "  \n") == ["empty file"]


def test_duplicate_key(tmp_path):
    assert _check(tmp_path, "dup.json", '{"a": 1, "a": 2}') == [
        "parse error: duplicate key: 'a'"]


def test_size_budget(tmp_path):
    assert _check(tmp_path, "big.json", '{"x": "' + "y" * 2000 + '"}',
                  max_kib=1)[0].endswith("> 1 KiB budget")


def test_allow_broken_skipped(tmp_path):
    assert _check(tmp_path,
                  "fixtures/json-schema-drift/candidate/broken.json",
                  '{"a": 1,}') == []


def test_main_live_repo():
    assert CJF.main([]) == 0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
