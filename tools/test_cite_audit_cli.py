import json, subprocess, sys
from pathlib import Path
from tools.cite_audit_cli import audit, ingest

CLI = Path(__file__).with_name("cite_audit_cli.py")

def run(obj, *extra):
    return subprocess.run([sys.executable, str(CLI), "-", *extra],
                          input=json.dumps(obj), capture_output=True, text=True)

GOOD = {"name": "gsm8k-bench", "dataset_source": "https://example.org/gsm8k",
        "license": "MIT", "metric": "exact_match"}
BAD = {"name": "mystery-bench", "dataset": "TBD", "metric": ["accuracy"]}

def test_complete_and_missing_cards():
    r = audit([GOOD, BAD])
    assert r["n_complete"] == 1 and not r["ok"]
    assert r["cards"][1]["missing"] == ["dataset_source", "license"]
    assert r["cards"][1]["found_via"] == {"metric": "metric"}

def test_aliases_and_object_dataset_source():
    card = {"dataset": {"name": "SQuAD", "url": "https://example.org/squad"},
            "dataset_license": "CC BY-SA 4.0", "primary_metric": "F1"}
    assert audit([card])["ok"]

def test_extra_required_field():
    r = audit([GOOD], extra_required=[("version", "release")])
    assert r["cards"][0]["missing"] == ["version"]
    assert audit([{**GOOD, "release": "v2"}],
                 extra_required=[("version", "release")])["ok"]

def test_cli_exit_codes_and_shapes():
    assert run(GOOD).returncode == 0
    assert run({"cards": [BAD]}).returncode == 1
    assert run([GOOD]).returncode == 0
    assert run({"cards": []}).returncode == 2
    assert run({"cards": [1]}).returncode == 2
