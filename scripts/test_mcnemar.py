import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import mcnemar as cli  # noqa: E402


def _pairs(a_only, b_only, both=0, neither=0):
    return [(1, 0)] * a_only + [(0, 1)] * b_only + [(1, 1)] * both + [(0, 0)] * neither


def test_exact_p_value_known():
    # n=10, k=1: 2*(C(10,0)+C(10,1))/1024 = 22/1024
    r = cli.analyze(_pairs(9, 1, both=5, neither=2))
    assert r["n"] == 17 and r["discordant"] == 10
    assert r["p_value"] == 22 / 1024 and r["significant"] is True
    assert r["accuracy_a"] == 14 / 17 and r["accuracy_b"] == 6 / 17
    assert abs(r["chi2_continuity_corrected"] - 49 / 10) < 1e-12


def test_balanced_and_no_discordant():
    assert cli.analyze(_pairs(5, 5))["p_value"] == 1.0  # capped
    r = cli.analyze(_pairs(0, 0, both=3, neither=1))
    assert r["p_value"] == 1.0 and r["chi2_continuity_corrected"] == 0.0
    assert r["significant"] is False


def test_alpha_and_validation():
    assert cli.analyze(_pairs(9, 1), alpha=0.01)["significant"] is False
    for bad in ([], [(1, 0)]):
        try:
            cli.analyze(bad, alpha=1.5)
        except ValueError:
            pass
        else:
            raise AssertionError(bad)


def test_cli_json_plain_and_exit_codes(tmp_path):
    f = tmp_path / "preds.jsonl"
    f.write_text("".join(json.dumps({"a_correct": a, "b_correct": b}) + "\n"
                         for a, b in _pairs(9, 1)), encoding="utf-8")
    j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(f), "--json"],
                       capture_output=True, text=True)
    assert j.returncode == 2, j.stderr
    payload = json.loads(j.stdout)
    assert payload["schema"] == "continuous/mcnemar/v1" and payload["p_value"] == 22 / 1024
    plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(f)],
                           capture_output=True, text=True)
    assert plain.returncode == 2 and "significant: True" in plain.stdout
    balanced = tmp_path / "bal.jsonl"
    balanced.write_text("".join(json.dumps({"a_correct": a, "b_correct": b}) + "\n"
                                for a, b in _pairs(5, 5)), encoding="utf-8")
    assert subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(balanced)],
                          capture_output=True, text=True).returncode == 0
    assert subprocess.run([sys.executable, str(Path(cli.__file__)), "--input",
                           str(tmp_path / "nope.jsonl")], capture_output=True, text=True).returncode == 1


def test_cli_bad_flag(tmp_path):
    f = tmp_path / "bad.jsonl"
    f.write_text('{"a_correct": 2, "b_correct": true}\n', encoding="utf-8")
    assert subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(f)],
                          capture_output=True, text=True).returncode == 1
