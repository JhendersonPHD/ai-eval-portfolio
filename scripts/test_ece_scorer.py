import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ece_scorer as cli  # noqa: E402


def test_perfect_calibration_zero_ece():
    # Each bin: accuracy exactly equals mean confidence.
    rows = [(0.5, 1), (0.5, 0), (1.0, 1), (0.0, 0)]
    r = cli.score(rows, bins=2)
    assert r["ece"] == 0.0 and r["mce"] == 0.0 and r["n"] == 4
    assert r["accuracy"] == 0.5 and r["mean_confidence"] == 0.5


def test_known_ece_hand_computed():
    # bins=2: low bin (0.0,0),(0.25,1) -> conf .125 acc .5 gap .375, weight 2/4
    # high bin (0.75,1),(1.0,1) -> conf .875 acc 1.0 gap .125, weight 2/4
    # ECE = .5*.375 + .5*.125 = .25 ; MCE = .375
    r = cli.score([(0.0, 0), (0.25, 1), (0.75, 1), (1.0, 1)], bins=2)
    assert r["ece"] == 0.25 and r["mce"] == 0.375
    assert [b["count"] for b in r["bin_reports"]] == [2, 2]
    assert r["bin_reports"][1]["hi"] == 1.0  # conf==1.0 in last bin


def test_empty_bins_excluded_and_bins_validation():
    r = cli.score([(0.95, 1)], bins=10)
    assert len(r["bin_reports"]) == 1 and r["bin_reports"][0]["bin"] == 9
    assert abs(r["ece"] - 0.05) < 1e-12
    for bad in (lambda: cli.score([], 10), lambda: cli.score([(0.5, 1)], 0)):
        try:
            bad()
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")


def test_parse_row_aliases_and_errors():
    assert cli.parse_row({"confidence": 0.8, "correct": True}, 1) == (0.8, 1)
    assert cli.parse_row({"confidence": 0.8, "label": 0}, 1) == (0.8, 0)
    for obj in ({"confidence": 1.2, "label": 1}, {"confidence": 0.5, "label": 2},
                {"label": 1}, {"confidence": 0.5}, {"confidence": True, "label": 1}):
        try:
            cli.parse_row(obj, 7)
        except ValueError as exc:
            assert "line 7" in str(exc)
        else:
            raise AssertionError(f"expected ValueError for {obj}")
    assert cli.load_rows('{"confidence": 0.5, "label": 1}\n\n') == [(0.5, 1)]


def test_cli_json_plain_stdin_and_missing(tmp_path):
    data = tmp_path / "rows.jsonl"
    data.write_text('{"confidence": 0.9, "label": 1}\n{"confidence": 0.1, "label": 0}\n', encoding="utf-8")
    j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data), "--json"],
                       capture_output=True, text=True)
    assert j.returncode == 0 and json.loads(j.stdout)["schema"] == "continuous/ece/v1"
    plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data)],
                           capture_output=True, text=True)
    assert plain.returncode == 0 and "ece:" in plain.stdout
    stdin = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", "-"],
                           input='{"confidence": 0.5, "label": 1}\n', capture_output=True, text=True)
    assert stdin.returncode == 0 and "n: 1" in stdin.stdout
    missing = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(tmp_path / "nope.jsonl")],
                             capture_output=True, text=True)
    assert missing.returncode == 1
