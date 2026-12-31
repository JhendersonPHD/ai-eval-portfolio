import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brier_gate as bg  # noqa: E402


def _run(argv, capsys):
    try:
        rc = bg.main(argv)
    except SystemExit as exc:
        rc = exc.code if exc.code is not None else 2
    return rc, capsys.readouterr()


def test_perfect_and_constant_forecast():
    assert bg.compute_brier([{"label": 1, "prob": 1.0}, {"label": 0, "prob": 0.0}]) == 0.0
    assert bg.compute_brier([{"label": 1, "prob": 0.5}, {"label": 0, "prob": 0.5}]) == 0.25


def test_demo_is_0_025_and_passes():
    result = bg.score_brier(bg.demo_data())
    assert result == {"n": 4, "n_positives": 2, "n_negatives": 2,
                      "brier": 0.025, "max_brier": 0.25, "passes": True}


def test_ceiling_boundary_inclusive():
    data = [{"label": 1, "prob": 0.5}, {"label": 0, "prob": 0.5}]
    assert bg.score_brier(data, max_brier=0.25)["passes"] is True
    assert bg.score_brier(data, max_brier=0.24)["passes"] is False


def test_bad_inputs_raise():
    for bad in ([], [{"label": 1, "prob": 1.5}, {"label": 0, "prob": 0.1}],
                [{"label": 1, "prob": -0.1}, {"label": 0, "prob": 0.1}],
                [{"label": 1, "prob": float("nan")}, {"label": 0, "prob": 0.1}],
                [{"label": 2, "prob": 0.5}, {"label": 0, "prob": 0.1}],
                [{"label": True, "prob": 0.5}, {"label": 0, "prob": 0.1}],
                [{"label": 1}, {"label": 0, "prob": 0.1}], {"samples": []}, "nope"):
        try:
            bg.score_brier(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad!r}")
    for bad_ceiling in (-0.1, 1.1, float("nan"), float("inf")):
        try:
            bg.score_brier(bg.demo_data(), max_brier=bad_ceiling)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for ceiling {bad_ceiling}")


def test_cli_demo_json_zero_leak_and_exit_codes(capsys):
    rc, cap = _run(["--demo", "--json"], capsys)
    assert rc == 0
    payload = json.loads(cap.out)
    assert payload["brier"] == 0.025 and payload["passes"] is True
    assert set(payload) == {"n", "n_positives", "n_negatives", "brier", "max_brier", "passes"}
    assert "0.9" not in cap.out and "prob" not in cap.out
    rc, _ = _run(["--demo", "--max-brier=0.01"], capsys)
    assert rc == 1
    rc, cap = _run(["--demo", "--max-brier=nan"], capsys)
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
    assert json.loads(cap.out)["brier"] == 0.01
