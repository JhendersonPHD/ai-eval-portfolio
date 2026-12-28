import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ece_calibration as cli  # noqa: E402


def test_known_two_bin_values():
    # bin0 (0-0.5): conf 0.1 x2, 1 correct -> gap 0.4, contrib 0.2
    # bin1 (0.5-1]: conf 0.9 x2, 1 correct -> gap 0.4, contrib 0.2
    r = cli.analyze([(0.9, 1), (0.9, 0), (0.1, 1), (0.1, 0)], n_bins=2)
    assert r["n"] == 4 and r["n_bins"] == 2
    assert r["ece"] == 0.4 and r["mce"] == 0.4
    assert abs(r["brier_score"] - 0.41) < 1e-12
    assert r["bins"][0]["count"] == 2 and r["bins"][0]["accuracy"] == 0.5
    assert r["bins"][0]["mean_confidence"] == 0.1
    assert r["bins"][1]["mean_confidence"] == 0.9


def test_perfectly_calibrated_is_zero():
    r = cli.analyze([(0.5, 1), (0.5, 0)], n_bins=10)
    assert r["ece"] == 0.0 and r["mce"] == 0.0
    assert r["bins"][5]["count"] == 2  # 0.5 -> bin [0.5, 0.6)


def test_boundaries_and_empty_bins():
    r = cli.analyze([(0.0, 0), (1.0, 1)], n_bins=10)
    assert r["bins"][0]["count"] == 1 and r["bins"][9]["count"] == 1
    assert r["bins"][5]["count"] == 0 and r["bins"][5]["accuracy"] is None
    assert r["bins"][5]["contribution"] == 0.0
    assert r["ece"] == 0.0


def test_validation():
    try:
        cli.analyze([])
    except ValueError:
        pass
    else:
        raise AssertionError("empty must raise")
    for conf in (1.5, -0.1):
        try:
            cli._parse_record({"confidence": conf, "correct": True}, 1)
        except ValueError:
            pass
        else:
            raise AssertionError(f"confidence {conf} must raise")
    try:
        cli.analyze([(0.5, 1)], n_bins=0)
    except ValueError:
        pass
    else:
        raise AssertionError("n_bins=0 must raise")


def _write(tmp_path, text):
    f = tmp_path / "preds.jsonl"
    f.write_text(text, encoding="utf-8")
    return f


def test_cli_json_and_plain(tmp_path):
    f = _write(tmp_path, '{"confidence": 0.9, "correct": true}\n'
                         '{"confidence": 0.9, "correct": 0}\n'
                         '{"confidence": 0.1, "correct": 1}\n'
                         '{"confidence": 0.1, "correct": false}\n')
    j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(f),
                        "--bins", "2", "--json"], capture_output=True, text=True)
    assert j.returncode == 0, j.stderr
    payload = json.loads(j.stdout)
    assert payload["schema"] == "continuous/ece-calibration/v1"
    assert payload["ece"] == 0.4 and len(payload["bins"]) == 2
    plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(f),
                            "--bins", "2"], capture_output=True, text=True)
    assert plain.returncode == 0 and "ece: 0.4000" in plain.stdout


def test_cli_errors(tmp_path):
    assert subprocess.run([sys.executable, str(Path(cli.__file__)), "--input",
                           str(tmp_path / "nope.jsonl")], capture_output=True, text=True).returncode == 1
    for text in ('{"confidence": 2, "correct": true}\n', '{"confidence": 0.5}\n',
                 '{"confidence": 0.5, "correct": "yes"}\n', 'not json\n', ''):
        f = _write(tmp_path, text)
        r = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(f)],
                           capture_output=True, text=True)
        assert r.returncode == 1, (text, r.stdout)


def test_multiclass_hand_computed():
    # [0.9, 0.1] label 0: top1 conf 0.9 correct, brier 0.01+0.01=0.02
    # [0.4, 0.6] label 0: top1 conf 0.6 wrong, brier 0.36+0.36=0.72
    r = cli.analyze_multiclass([(0.9, 1, 0.02), (0.6, 0, 0.72)], n_bins=2)
    assert r["mode"] == "multi-class" and r["brier_score"] == 0.37
    assert r["ece"] == 0.25  # both in bin1: mean conf 0.75, acc 0.5, gap 0.25


def test_multiclass_parse_validation():
    conf, correct, brier = cli._parse_multiclass_record({"probabilities": [0.9, 0.1], "label": 0}, 1)
    assert (conf, correct) == (0.9, 1) and abs(brier - 0.02) < 1e-12
    for bad in ({"probabilities": [0.5, 0.4], "label": 0}, {"probabilities": [0.9, 0.1], "label": 2},
                {"probabilities": [], "label": 0}, {"probabilities": [0.9, 0.1], "label": True}):
        try:
            cli._parse_multiclass_record(bad, 1)
        except ValueError:
            pass
        else:
            raise AssertionError(bad)


def test_cli_multi_class(tmp_path):
    f = _write(tmp_path, '{"probabilities": [0.9, 0.1], "label": 0}\n'
                         '{"probabilities": [0.4, 0.6], "label": 0}\n')
    j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(f),
                        "--multi-class", "--bins", "2", "--json"], capture_output=True, text=True)
    assert j.returncode == 0, j.stderr
    payload = json.loads(j.stdout)
    assert payload["mode"] == "multi-class" and payload["brier_score"] == 0.37 and payload["ece"] == 0.25
    plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(f),
                            "--multi-class", "--bins", "2"], capture_output=True, text=True)
    assert plain.returncode == 0 and "brier: 0.3700" in plain.stdout
