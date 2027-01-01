import json

import pytest

from case_study_validator import (ValidationError, parse_entry,
                                  validate_case_study, validate_entries)

GOOD = {"id": "cs13-grounding", "title": "VLM grounding accuracy",
        "benchmark_id": "CS 13",
        "summary": "Grounding eval over 240 cases with a reported CI.",
        "reproducible": True, "reproduce_command": "python3 run_all_benchmarks.py",
        "license": "MIT",
        "metrics": [{"name": "grounding_accuracy", "value": 85.42, "unit": "%",
                     "sample_size": 240,
                     "confidence_interval": [79.73, 89.71],
                     "source": "runs/vlm-grounding-eval/"}]}


def test_validate_good_entry():
    item = validate_case_study(GOOD)
    assert item["schema"] == "l3-portfolio/case-study/v1"
    assert item["metrics"][0]["value"] == 85.42
    assert item["metrics"][0]["baseline"] is None


def test_required_fields_and_license():
    for patch in ({"reproducible": False}, {"reproducible": "yes"},
                  {"license": "Apache-2.0"}, {"metrics": []},
                  {"reproduce_command": ""}, {"summary": "L2 GlassThorn"}):
        with pytest.raises(ValidationError):
            validate_case_study({**GOOD, **patch})
    with pytest.raises(ValidationError):
        validate_case_study("not a dict")


def test_metric_rules():
    for metric in ({"name": "x", "value": "85%", "source": "runs/"},
                   {"name": "x", "value": 1, "source": ""},
                   {"name": "x", "value": 1, "source": "runs/", "sample_size": 0},
                   {"name": "x", "value": 1, "source": "runs/",
                    "confidence_interval": [2.0, 3.0]},
                   {"name": "x", "value": 1, "source": "runs/", "baseline": "low"}):
        with pytest.raises(ValidationError):
            validate_case_study({**GOOD, "metrics": [metric]})


def test_secret_scan():
    for patch in ({"summary": "key sk-abcdefgh1234 here"},
                  {"summary": "host 192.168.1.20"},
                  {"summary": "ref op://claw/Item/field"},
                  {"api_key": "redacted"}):
        with pytest.raises(ValidationError):
            validate_case_study({**GOOD, **patch})


def test_validate_entries_duplicates():
    with pytest.raises(ValidationError):
        validate_entries([GOOD, GOOD])
    assert len(validate_entries([GOOD])) == 1


def test_parse_entry_json_and_yaml():
    assert parse_entry(json.dumps(GOOD))["id"] == "cs13-grounding"
    yaml_text = ("id: cs13-grounding\ntitle: VLM grounding\n"
                 "benchmark_id: CS 13\n")
    assert parse_entry(yaml_text)["benchmark_id"] == "CS 13"
    with pytest.raises(ValidationError):
        parse_entry("{bad json")
    with pytest.raises(ValidationError):
        parse_entry("- a\n- list\n")
