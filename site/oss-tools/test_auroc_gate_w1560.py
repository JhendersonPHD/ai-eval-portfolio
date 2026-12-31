import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auroc_gate as ag  # noqa: E402


def _run(argv, capsys):
    try:
        rc = ag.main(argv)
    except SystemExit as exc:
        rc = exc.code if exc.code is not None else 2
    return rc, capsys.readouterr()


def test_perfect_and_reversed_rankings():
    assert ag.compute_auroc([{"label": 1, "score": 0.9}, {"label": 0, "score": 0.1}]) == 1.0
    assert ag.compute_auroc([{"label": 1, "score": 0.1}, {"label": 0, "score": 0.9}]) == 0.0
    # 4 pairs: tied pair 0.5, two wins for the 0.5 positive, two wins
    # for the 0.9 positive -> (0.5 + 1 + 1 + 1) / 4 = 0.875
    samples = [{"label": 1, "score": 0.5}, {"label": 0, "score": 0.5},
               {"label": 1, "score": 0.9}, {"label": 0, "score": 0.1}]
    assert ag.compute_auroc(samples) == 0.875


def test_demo_is_0_875_and_passes():
    result = ag.score_auroc(ag.demo_data())
    assert result == {"n": 8, "n_positives": 4, "n_negatives": 4,
                      "auroc": 0.875, "min_auroc": 0.8, "passes": True}


def test_bare_list_input_and_floor_boundary():
    data = [{"label": 1, "score": 0.8}, {"label": 0, "score": 0.2}]
    assert ag.score_auroc(data, min_auroc=1.0)["passes"] is True
    assert ag.score_auroc(data, min_auroc=1.0)["auroc"] == 1.0


def test_bad_inputs_raise():
    for bad in ([], [{"label": 1, "score": 0.5}], [{"label": 0, "score": 0.5}],
                [{"label": 2, "score": 0.5}, {"label": 0, "score": 0.1}],
                [{"label": True, "score": 0.5}, {"label": 0, "score": 0.1}],
                [{"label": 1, "score": float("nan")}, {"label": 0, "score": 0.1}],
                [{"label": 1, "score": float("inf")}, {"label": 0, "score": 0.1}],
                [{"label": 1}, {"label": 0, "score": 0.1}],
                {"samples": []}, {"wrong": []}, "nope"):
        try:
            ag.score_auroc(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad!r}")
    for bad_floor in (-0.1, 1.1, float("nan"), float("inf")):
        try:
            ag.score_auroc(ag.demo_data(), min_auroc=bad_floor)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for floor {bad_floor}")


def test_cli_demo_json_zero_leak_and_exit_codes(capsys):
    rc, cap = _run(["--demo", "--json"], capsys)
    assert rc == 0
    payload = json.loads(cap.out)
    assert payload["auroc"] == 0.875 and payload["passes"] is True
    assert set(payload) == {"n", "n_positives", "n_negatives", "auroc", "min_auroc", "passes"}
    assert "0.9" not in cap.out and "score" not in cap.out
    rc, _ = _run(["--demo", "--min-auroc=0.9"], capsys)
    assert rc == 1
    rc, cap = _run(["--demo", "--min-auroc=nan"], capsys)
    assert rc == 2 and cap.out == "" and "error" in cap.err.lower() and "Traceback" not in cap.err
    rc, _ = _run(["--demo", "--input", "x.json"], capsys)
    assert rc == 2


def test_cli_input_file_with_extra_keys_ignored(tmp_path, capsys):
    p = tmp_path / "samples.json"
    p.write_text(json.dumps({"samples": [
        {"label": 1, "score": 0.9, "id": "secret-id-42"},
        {"label": 0, "score": 0.1, "id": "secret-id-7"}]}))
    rc, cap = _run(["--input", str(p), "--json"], capsys)
    assert rc == 0
    assert "secret-id" not in cap.out
    assert json.loads(cap.out)["auroc"] == 1.0
