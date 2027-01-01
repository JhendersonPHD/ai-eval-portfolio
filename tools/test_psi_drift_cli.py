import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from psi_drift_cli import build_report, main, parse_scores  # noqa: E402

BASELINE = [i / 100 for i in range(100)]  # uniform 0.00..0.99


def test_identical_distributions_zero_drift():
    report = build_report(BASELINE, list(BASELINE), bins=10)
    assert report["psi"] == 0.0 and report["jensen_shannon"] == 0.0
    assert report["verdict"] == "stable" and report["bins_used"] == 10


def test_shifted_distribution_significant_and_symmetric_js():
    shifted = [min(1.0, x + 0.4) for x in BASELINE]
    report = build_report(BASELINE, shifted, bins=10)
    assert report["psi"] > 0.25 and report["verdict"] == "significant"
    assert 0.0 < report["jensen_shannon"] <= 0.6932  # ln 2
    swapped = build_report(shifted, BASELINE, bins=10)
    assert abs(swapped["jensen_shannon"] - report["jensen_shannon"]) < 0.01  # bins re-derived from new baseline


def test_parse_forms_and_validation():
    assert parse_scores('{"score": 0.5}\n{"probability": 0.25}') == [0.5, 0.25]
    assert parse_scores('[{"value": 0.5}, {"score": 0.25}]') == [0.5, 0.25]
    assert parse_scores('[0.1, 0.2]') == [0.1, 0.2]
    for bad in ('[{"score": "high"}]', '[{"label": 1}]', ""):
        try:
            parse_scores(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad!r}")
    try:
        build_report(BASELINE, BASELINE, bins=1)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError for bins=1")


def test_main_out_and_exit_codes(tmp_path):
    here = Path(__file__).parent
    dest = tmp_path / "nested" / "report.json"
    assert main(["--baseline", str(here / "psi_drift_baseline_example.jsonl"),
                 "--current", str(here / "psi_drift_current_example.jsonl"),
                 "--out", str(dest)]) == 0
    report = json.loads(dest.read_text())
    assert report["schema"] == "l3-portfolio/psi-drift/v1"
    assert report["n_baseline"] == 200 and report["n_current"] == 200
    assert report["psi"] > 0.25 and report["verdict"] == "significant"
    assert main(["--baseline", str(tmp_path / "missing.jsonl"),
                 "--current", str(here / "psi_drift_current_example.jsonl")]) == 2
