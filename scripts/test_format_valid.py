import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import format_valid as cli  # noqa: E402

SCHEMA = {
    "type": "object",
    "required": ["answer", "confidence"],
    "properties": {
        "answer": {"type": "string", "minLength": 1},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "tags": {"type": "array", "items": {"type": "string"}},
    },
    "additionalProperties": False,
}


def test_validate_types_required_and_bounds():
    assert cli.validate({"answer": "x", "confidence": 0.5}, SCHEMA) == []
    assert cli.validate({"answer": "x"}, SCHEMA)  # missing required
    assert cli.validate({"answer": "x", "confidence": 1.5}, SCHEMA)  # > maximum
    assert cli.validate({"answer": "", "confidence": 0.5}, SCHEMA)  # minLength
    assert cli.validate({"answer": "x", "confidence": True}, SCHEMA)  # bool != number
    assert cli.validate({"answer": "x", "confidence": 0.5, "extra": 1}, SCHEMA)  # additional
    assert cli.validate({"answer": "x", "confidence": 0.5, "tags": ["a", 2]}, SCHEMA)  # item type
    assert cli.validate("not-object", SCHEMA)


def test_score_rates_and_repair_denominator():
    records = [
        {"id": "ok", "schema": SCHEMA, "completion": '{"answer":"x","confidence":0.5}'},
        {"id": "bad-json", "schema": SCHEMA, "completion": "{oops",
         "repaired_completion": '{"answer":"x","confidence":0.5}'},
        {"id": "bad-schema", "schema": SCHEMA, "completion": '{"answer":"x"}',
         "repaired_completion": '{"answer":"x","confidence":0.2}'},
        {"id": "bad-unrepaired", "schema": SCHEMA, "completion": '{"confidence":0.5}'},
        {"id": "bad-repair-fails", "schema": SCHEMA, "completion": '{"answer":"x"}',
         "repaired_completion": '{"answer":"x","confidence":2}'},
    ]
    r = cli.score(records)
    assert r["total"] == 5
    assert r["parse_rate"] == pytest.approx(0.8)
    assert r["valid_rate"] == pytest.approx(0.2)
    # repair denominator: 3 invalid with repairs, 2 valid -> 2/3
    assert r["repair_denominator"] == 3
    assert r["repair_rate"] == pytest.approx(2 / 3)


def test_no_repairs_gives_none_and_empty_input():
    r = cli.score([{"id": "a", "schema": SCHEMA, "completion": '{"answer":"x","confidence":0.1}'}])
    assert r["repair_rate"] is None and r["repair_denominator"] == 0
    assert cli.score([])["valid_rate"] == 0.0


def _write(tmp_path, records):
    p = tmp_path / "eval.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
    return p


def test_cli_json_and_plain(tmp_path):
    p = _write(tmp_path, [{"id": "a", "schema": SCHEMA,
                           "completion": '{"answer":"x","confidence":0.5}'}])
    j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(p), "--json"],
                       capture_output=True, text=True)
    assert j.returncode == 0, j.stderr
    assert json.loads(j.stdout)["schema"] == "continuous/format-valid/v1"
    plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(p)],
                           capture_output=True, text=True)
    assert plain.returncode == 0 and "valid_rate: 1.0000" in plain.stdout
    missing = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input",
                              str(tmp_path / "nope.jsonl")], capture_output=True, text=True)
    assert missing.returncode == 1
