import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import logloss_gate as lg  # noqa: E402


def _run(argv, capsys):
    try:
        rc = lg.main(argv)
    except SystemExit as exc:
        rc = exc.code if exc.code is not None else 2
    return rc, capsys.readouterr()


def test_perfect_and_constant_forecast():
    assert lg.compute_logloss([{"label": 1, "prob": 1.0}, {"label": 0, "prob": 0.0}]) < 1e-12
    assert abs(lg.compute_logloss([{"label": 1, "prob": 0.5}, {"label": 0, "prob": 0.5}]) - math.log(2)) < 1e-12


def test_demo_is_0_1643_and_passes():
    result = lg.score_logloss(lg.demo_data())
    assert result == {"n": 4, "n_positives": 2, "n_negatives": 2,
                      "logloss": 0.1643, "max_logloss": 0.6931, "passes": True}


def test_confident_mistake_punished_harder_than_brier():
    # One confident wrong answer: log-loss >> Brier's 1.0-scale penalty.
    loss = lg.compute_logloss([{"label": 1, "prob": 0.01}, {"label": 0, "prob": 0.99}])
    assert abs(loss - math.log(100)) < 1e-12


def test_ceiling_boundary_inclusive():
    data = [{"label": 1, "prob": 0.5}, {"label": 0, "prob": 0.5}]
    assert lg.score_logloss(data, max_logloss=math.log(2))["passes"] is True
    assert lg.score_logloss(data, max_logloss=0.69)["passes"] is False


def test_bad_inputs_raise():
    for bad in ([], [{"label": 1, "prob": 1.5}, {"label": 0, "prob": 0.1}],
                [{"label": 1, "prob": -0.1}, {"label": 0, "prob": 0.1}],
                [{"label": 1, "prob": float("nan")}, {"label": 0, "prob": 0.1}],
                [{"label": 2, "prob": 0.5}, {"label": 0, "prob": 0.1}],
                [{"label": True, "prob": 0.5}, {"label": 0, "prob": 0.1}],
                [{"label": 1}, {"label": 0, "prob": 0.1}], {"samples": []}, "nope"):
        try:
            lg.score_logloss(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad!r}")
    for bad_ceiling in (-0.1, 10.1, float("nan"), float("inf")):
        try:
            lg.score_logloss(lg.demo_data(), max_logloss=bad_ceiling)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for ceiling {bad_ceiling}")


def test_cli_demo_json_zero_leak_and_exit_codes(capsys):
    rc, cap = _run(["--demo", "--json"], capsys)
    assert rc == 0
    payload = json.loads(cap.out)
    assert payload["logloss"] == 0.1643 and payload["passes"] is True
    assert set(payload) == {"n", "n_positives", "n_negatives", "logloss", "max_logloss", "passes"}
    assert "0.9" not in cap.out and "prob" not in cap.out
    rc, _ = _run(["--demo", "--max-logloss=0.1"], capsys)
    assert rc == 1
    rc, cap = _run(["--demo", "--max-logloss=nan"], capsys)
    assert rc == 2 and cap.out == "" and "error" in cap.err.lower() and "Traceback" not in cap.err
    rc, _ = _run(["--demo", "--input", "x.json"], capsys)
    assert rc == 2


def test_cli_input_file_with_extra_keys_ignored(tmp_path, capsys):
    p = tmp_path / "samples.json"
    p.write_text(json.dumps({"samples": [
        {"label": 1, "prob": 0.9, "id": "secret-id-42"},
        {"label": 0, "prob": 0.1, "id": "secret-id-7"}]}))
    rc, cap = _run(["--input", str(p), "--json"], capsys)
    assert rc == 0
    assert "secret-id" not in cap.out
    assert json.loads(cap.out)["logloss"] == 0.1054
