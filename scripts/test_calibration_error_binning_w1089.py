"""Wave 1089: calibration-error binning report."""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import calibration_error_binning as ceb

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "calibration_error_binning.py"


def _run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_perfectly_calibrated_bins_have_zero_ece():
    rows = [(0.0, 0), (1.0, 1)]  # 1.0 must land in last bin, not overflow
    r = ceb.bin_report(rows, bins=2)
    assert r["n"] == 2 and r["bins_detail"][1]["count"] == 1
    assert r["ece"] == 0.0 and r["mce"] == 0.0
    assert r["bins_detail"][0]["mean_pred"] == 0.0
def test_ece_mce_and_contributions_hand_computed():
    # bin0 [0,.5): p=0.25,y=1 -> gap .75, contrib 1/2*.75=.375
    # bin1 [.5,1]: p=0.75,y=0 -> gap -.75, contrib .375; ECE=.75, MCE=.75
    r = ceb.bin_report([(0.25, 1), (0.75, 0)], bins=2)
    assert r["ece"] == 0.75 and r["mce"] == 0.75 and r["accuracy"] == 0.5
    assert r["bins_detail"][0]["contribution"] == 0.375
    assert r["bins_detail"][1]["gap"] == -0.75
    assert sum(b["contribution"] for b in r["bins_detail"]) == r["ece"]


def test_empty_bins_reported_and_aliases_accepted():
    r = ceb.bin_report(ceb.normalize(
        [{"confidence": 0.1, "correct": True}, {"prob": 0.9, "outcome": 0}]), bins=10)
    assert r["bins_detail"][0]["count"] == 0 and r["bins_detail"][1]["count"] == 1
    assert r["bins_detail"][0]["mean_pred"] is None
    assert len(r["bins_detail"]) == 10


def test_validation_laws():
    for bad in ([], [{"probability": 1.2, "label": 1}], [{"probability": 0.5, "label": 2}],
                [{"probability": True, "label": 1}], [{"probability": 0.5}]):
        try:
            ceb.normalize(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")
    for bins in (0, 101, True):
        try:
            ceb.bin_report([(0.5, 1)], bins=bins)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for bins={bins}")


def test_cli_formats_threshold_and_demo(tmp_path):
    p = tmp_path / "preds.json"
    p.write_text(json.dumps({"predictions": [{"probability": 0.25, "label": 1},
                                             {"probability": 0.75, "label": 0}]}), encoding="utf-8")
    assert _run(str(p), "--bins", "2").returncode == 0
    assert _run(str(p), "--bins", "2", "--max-ece", "0.5").returncode == 1
    assert _run(str(p), "--bins", "2", "--max-ece", "0.75").returncode == 0
    lines = _run(str(p), "--bins", "2", "--format", "csv").stdout.splitlines()
    assert lines[1] == "0,0.0000,0.5000,1,0.2500,1.0000,0.7500,0.3750"
    assert json.loads(_run(str(p), "--bins", "2", "--format", "json").stdout)["ece"] == 0.75
    assert _run("--demo", "--bins", "10").returncode == 0
    assert _run(str(tmp_path / "missing.json")).returncode == 2
