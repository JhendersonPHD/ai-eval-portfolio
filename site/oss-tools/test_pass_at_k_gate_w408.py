import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pass_at_k_gate import demo_data, main, pass_at_k, score_pass_at_k  # noqa: E402


def test_estimator_values():
    assert pass_at_k(10, 3, 3) == 1 - 35 / 120
    assert pass_at_k(10, 0, 3) == 0.0
    assert pass_at_k(10, 8, 3) == 1.0  # n - c < k: every draw hits a pass
    assert pass_at_k(10, 10, 1) == 1.0


def test_demo_mean_and_floor():
    r = score_pass_at_k(demo_data(), k=3)
    assert r["per_problem"] == [0.7083, 0.0]
    assert r["mean_pass_at_k"] == 0.3542
    assert r["passes"] is False


def test_bad_inputs_raise():
    for bad in ([{"n": 0, "c": 0}], [{"n": 5, "c": 6}], [{"n": 5.0, "c": 1}],
                [{"n": 5}], [], {"problems": "nope"}):
        try:
            score_pass_at_k(bad, k=1)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")
    try:
        pass_at_k(3, 1, 4)  # k > n
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError for k > n")


def test_cli_demo_and_input(tmp_path, capsys):
    assert main(["--demo", "--k", "3", "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["mean_pass_at_k"] == 0.3542
    p = tmp_path / "problems.json"
    p.write_text(json.dumps([{"n": 10, "c": 10}]))
    assert main(["--input", str(p), "--k", "1"]) == 0
    assert "pass@1=1.0" in capsys.readouterr().out
    assert main(["--input", str(tmp_path / "missing.json")]) == 2
