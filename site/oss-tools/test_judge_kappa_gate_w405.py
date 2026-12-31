import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from judge_kappa_gate import demo_data, main, score_kappa  # noqa: E402


def test_demo_kappa_value_and_floor():
    r = score_kappa(demo_data())
    assert r["n"] == 10 and r["agreements"] == 8
    assert r["observed_agreement"] == 0.8
    assert r["expected_agreement"] == 0.58
    assert r["kappa"] == 0.5238
    assert r["passes"] is False
    assert r["confusion"]["pass"] == {"fail": 1, "pass": 6}


def test_perfect_and_single_label_agreement():
    assert score_kappa({"judge_a": ["pass", "fail"], "judge_b": ["pass", "fail"]})["kappa"] == 1.0
    assert score_kappa({"pairs": [["pass", "pass"]] * 3})["kappa"] == 1.0


def test_bad_inputs_raise():
    for bad in ({"judge_a": ["pass"], "judge_b": ["pass", "fail"]},
                {"judge_a": [], "judge_b": []},
                {"pairs": [["pass"]]},
                {"pairs": [["pass", ""]]},
                {"other": 1}):
        try:
            score_kappa(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")


def test_zero_leak_and_cli(tmp_path, capsys):
    assert main(["--demo", "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["kappa"] == 0.5238 and "demo" not in json.dumps(out)
    p = tmp_path / "labels.json"
    p.write_text(json.dumps({"judge_a": ["pass", "fail"], "judge_b": ["pass", "fail"]}))
    assert main(["--input", str(p)]) == 0
    assert "kappa=1.0" in capsys.readouterr().out
    assert main(["--input", str(tmp_path / "missing.json")]) == 2
