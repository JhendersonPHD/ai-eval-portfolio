import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ece_gate import demo_data, main, score_ece  # noqa: E402


def test_demo_value():
    r = score_ece(demo_data())
    assert r == {"bins": 3, "total": 100, "ece": 0.08,
                 "max_ece": 0.05, "passes": False}
    assert score_ece(demo_data(), max_ece=0.1)["passes"] is True


def test_perfect_and_worst_calibration():
    assert score_ece([{"count": 10, "correct": 10, "confidence": 1.0}])["ece"] == 0.0
    assert score_ece([{"count": 10, "correct": 0, "confidence": 1.0}])["ece"] == 1.0


def test_bins_weighted_by_share():
    # Tiny bad bin (1/11 weight) must not outweigh a large perfect bin.
    r = score_ece([{"count": 10, "correct": 10, "confidence": 1.0},
                   {"count": 1, "correct": 0, "confidence": 1.0}])
    assert r["ece"] == round(1 / 11, 4) == 0.0909


def test_bad_inputs_raise():
    for bad in ([], [{"count": 0, "correct": 0, "confidence": 0.5}],
                [{"count": 5, "correct": 6, "confidence": 0.5}],
                [{"count": 5, "correct": 2, "confidence": 1.5}],
                [{"count": 5, "correct": 2, "confidence": True}],
                [{"count": 5.0, "correct": 2, "confidence": 0.5}],
                [{"count": 5, "correct": 2}]):
        try:
            score_ece(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")
    try:
        score_ece(demo_data(), max_ece=-0.1)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError for max_ece=-0.1")


def test_cli_demo_and_input(tmp_path, capsys):
    assert main(["--demo", "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["ece"] == 0.08 and out["passes"] is False
    p = tmp_path / "bins.json"
    p.write_text(json.dumps([{"count": 10, "correct": 9, "confidence": 0.9}]))
    assert main(["--input", str(p)]) == 0
    assert "ECE=0.0" in capsys.readouterr().out
    assert main(["--input", str(tmp_path / "missing.json")]) == 2
    assert main(["--demo", "--input", str(p)]) == 2
