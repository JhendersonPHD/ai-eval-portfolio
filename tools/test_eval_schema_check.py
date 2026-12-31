import importlib.util
import json
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "esc", pathlib.Path(__file__).parent / "eval_schema_check.py")
ESC = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ESC)

VALID = {
    "item_id": "pos_01", "verdict": "SAME", "score": 95,
    "score_parsed": True, "latency_s": 11.552, "prompt_tokens": 1746,
    "completion_tokens": 21, "accepted": True, "error": None,
    "class": "positive", "framing": "render",
    "prompt_id": "neutral_oneline",
}


def test_valid_and_nullable_score():
    assert ESC.check_record(VALID) == []
    assert ESC.check_record({**VALID, "score": None,
                             "score_parsed": False}) == []


def test_type_and_range_issues():
    issues = ESC.check_record({**VALID, "score": 101, "latency_s": -1,
                               "prompt_tokens": True})
    assert any("above maximum 100" in i for i in issues)
    assert any("below minimum 0" in i for i in issues)
    assert any("prompt_tokens must be int" in i for i in issues)  # bool != int
    assert ESC.check_record({**VALID, "error": 5})  # error must be str/null


def test_missing_and_unknown_fields():
    record = {k: v for k, v in VALID.items() if k != "verdict"}
    assert any("missing required field 'verdict'" in i
               for i in ESC.check_record(record))
    assert ESC.check_record({**VALID, "extra": 1}) == []
    assert any("unknown field 'extra'" in i
               for i in ESC.check_record({**VALID, "extra": 1}, strict=True))


def test_validate_text_and_generate():
    count, issues = ESC.validate_text(json.dumps(VALID) + "\nnot json\n")
    assert count == 1 and any("invalid JSON" in i for i in issues)
    records = ESC.generate(10, seed=7)
    assert len(records) == 10
    assert all(ESC.check_record(r, strict=True) == [] for r in records)
    assert ESC.generate(3, seed=7) == ESC.generate(3, seed=7)


def test_main(tmp_path, capsys):
    path = tmp_path / "run.jsonl"
    path.write_text(json.dumps(VALID) + "\n")
    assert ESC.main(["--input", str(path)]) == 0
    path.write_text(json.dumps({**VALID, "score": -5}) + "\n")
    assert ESC.main(["--input", str(path)]) == 1
    assert ESC.main(["--input", str(tmp_path / "nope.jsonl")]) == 2


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
