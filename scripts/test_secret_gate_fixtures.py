import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from secret_gate_fixtures import (  # noqa: E402
    DEFAULT_FIXTURES, load_fixtures, load_rules, main, matched_rules,
    normalize, redact, run_fixtures,
)

HERE = Path(__file__).resolve().parent


def test_normalize_strips_zero_width_homoglyphs_and_spaces():
    assert normalize("s k _ l i v e _ \u0430bc") == "sk_live_abc"
    assert normalize("sk_live_\u200babc") == "sk_live_abc"


def test_load_rules_has_real_gate_rules():
    names = [n for n, _ in load_rules()]
    assert "stripe_secret_key" in names and "github_pat" in names


def test_builtins_all_pass():
    results = run_fixtures(DEFAULT_FIXTURES, load_rules())
    assert len(results) == len(DEFAULT_FIXTURES) >= 10
    assert all(r["ok"] for r in results), results


def test_redact_leaves_no_match():
    rules = load_rules()
    assert matched_rules(redact("key " + "sk" + "_live_abcdefghij1234", rules), rules) == []
    assert "***" in redact("key " + "sk" + "_live_abcdefghij1234", rules)


def test_mismatch_and_negative_handling():
    results = run_fixtures(
        [{"id": "bad", "text": "plain words", "expect": True},
         {"id": "neg", "text": "plain words", "expect": False}], load_rules())
    assert [r["ok"] for r in results] == [False, True]


def test_cli_builtins_json_and_file_fixtures(tmp_path, capsys):
    assert main(["--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["passed"] == report["total"] == len(DEFAULT_FIXTURES)

    fx = tmp_path / "fx.json"
    fx.write_text(json.dumps({"fixtures": [
        {"id": "custom", "text": "ghp" + "_abcdefghijklmnopqrstuvwx", "expect": True}]}))
    assert main(["--fixtures", str(fx), "--no-builtins"]) == 0
    assert main(["--no-builtins"]) == 2
    assert main(["--fixtures", str(tmp_path / "missing.json")]) == 2
    assert load_fixtures(fx)[0]["id"] == "custom"
    with pytest.raises(ValueError):
        load_fixtures(tmp_path / "bad.json") if (tmp_path / "bad.json").write_text(
            json.dumps([{"text": "x"}])) else None


def test_subprocess_smoke():
    r = subprocess.run([sys.executable, str(HERE / "secret_gate_fixtures.py")],
                       capture_output=True, text=True, check=False)
    assert r.returncode == 0
    assert "PASS plain-sk" in r.stdout
