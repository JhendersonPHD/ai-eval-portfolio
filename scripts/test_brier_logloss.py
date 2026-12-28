import json
import math
import pytest
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import brier_logloss as cli  # noqa: E402


def test_score_record_hand_computed():
    # [0.9, 0.1] label 0: brier 0.01+0.01=0.02, log-loss -ln(0.9)
    r = cli.score_record([0.9, 0.1], 0)
    assert r["brier"] == pytest.approx(0.02) and r["predicted"] == 0 and r["correct"] == 1
    assert math.isclose(r["log_loss"], -math.log(0.9), rel_tol=1e-12)
    # [0.4, 0.6] label 0: brier 0.36+0.36=0.72, wrong prediction
    r = cli.score_record([0.4, 0.6], 0)
    assert r["brier"] == pytest.approx(0.72) and r["predicted"] == 1 and r["correct"] == 0
    # zero probability on label clips to eps, not inf
    assert cli.score_record([0.0, 1.0], 0)["log_loss"] == -math.log(1e-15)


def test_analyze_aggregates_and_per_class():
    r = cli.analyze([([0.9, 0.1], 0), ([0.4, 0.6], 0)])
    assert r["n"] == 2 and r["n_classes"] == 2 and r["accuracy"] == 0.5
    assert r["mean_brier"] == pytest.approx(0.37)
    assert math.isclose(r["mean_log_loss"], (-math.log(0.9) - math.log(0.4)) / 2, rel_tol=1e-12)
    # class 0: ((0.9-1)^2 + (0.4-1)^2)/2 = 0.185; class 1: ((0.1)^2 + (0.6)^2)/2 = 0.185
    assert r["per_class_brier"] == pytest.approx([0.185, 0.185])
    try:
        cli.analyze([([0.5, 0.5], 0), ([0.5, 0.5, 0.0], 0)])
    except ValueError:
        pass
    else:
        raise AssertionError("ragged classes must raise")


def _run(args, **kw):
    return subprocess.run([sys.executable, str(Path(cli.__file__)), *args],
                          capture_output=True, text=True, **kw)


def _write(tmp_path, rows):
    f = tmp_path / "preds.jsonl"
    f.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return f


def test_cli_json_plain_stdin_and_thresholds(tmp_path):
    f = _write(tmp_path, [{"probabilities": [0.9, 0.1], "label": 0},
                          {"probs": [0.4, 0.6], "y": 0}])
    j = _run(["--input", str(f), "--json"])
    assert j.returncode == 0, j.stderr
    payload = json.loads(j.stdout)
    assert payload["schema"] == "continuous/brier-logloss/v1" and payload["mean_brier"] == pytest.approx(0.37)
    plain = _run(["--input", str(f)])
    assert plain.returncode == 0 and "mean_brier: 0.370000" in plain.stdout
    assert _run(["--input", str(f), "--max-brier", "0.3"]).returncode == 2
    assert _run(["--input", str(f), "--max-brier", "0.4"]).returncode == 0
    assert _run(["--input", "-", "--json"], input=f.read_text()).returncode == 0
    assert _run(["--input", str(tmp_path / "nope.jsonl")]).returncode == 1


def test_cli_bad_records(tmp_path):
    for row in ({"probabilities": [0.5, 0.4], "label": 0}, {"probabilities": [0.9, 0.1], "label": 2},
                {"probabilities": [1.1, -0.1], "label": 0}, {"label": 0}, {"probabilities": [1.0]}):
        assert _run(["--input", str(_write(tmp_path, [row]))]).returncode == 1, row
