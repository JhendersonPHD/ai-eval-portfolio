import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ece_sensitivity import build_report, load_records, main, quantile_ece, uniform_ece  # noqa: E402


def _records():
    # Perfectly calibrated: confidence 0.5 always, half correct.
    return [{"confidence": 0.5, "label": 1 if i % 2 == 0 else 0} for i in range(20)]


def test_perfect_calibration_zero_ece_both_schemes():
    records = _records()
    assert uniform_ece(records, 5) == 0.0
    assert quantile_ece(records, 5) == 0.0
    assert uniform_ece(records, 10) == 0.0
    assert quantile_ece(records, 10) == 0.0


def test_miscalibrated_ece_positive_and_bounded():
    records = [{"confidence": 0.9, "label": 1 if i < 2 else 0} for i in range(10)]
    for function in (uniform_ece, quantile_ece):
        ece = function(records, 5)
        assert 0.0 < ece <= 1.0
    # Single uniform bin: |0.2 - 0.9| = 0.7
    assert uniform_ece(records, 1) == 0.7


def test_report_structure_and_stability(tmp_path):
    report = build_report(_records(), bin_counts=(5, 10), resamples=50, seed=3)
    assert report["schema"] == "l3-portfolio/ece-sensitivity/v1"
    assert report["bin_counts"] == [5, 10]
    for row in report["rows"]:
        for scheme in ("uniform", "quantile"):
            assert row[scheme]["ece"] == 0.0
            assert row[scheme]["bootstrap"]["std"] >= 0.0
            assert row[scheme]["bootstrap"]["ci95"]["low"] >= 0.0


def test_load_and_main(tmp_path):
    path = tmp_path / "cal.jsonl"
    path.write_text("\n".join(json.dumps({"confidence": 0.5, "correct": bool(i % 2 == 0)})
                              for i in range(20)) + "\n", encoding="utf-8")
    assert len(load_records(path)) == 20
    dest = tmp_path / "report.json"
    assert main([str(path), "--bins", "5,10", "--resamples", "20", "--out", str(dest)]) == 0
    assert json.loads(dest.read_text())["n_records"] == 20
    assert main([str(path), "--bins", "0"]) == 2
    assert main([str(tmp_path / "missing.jsonl")]) == 2
