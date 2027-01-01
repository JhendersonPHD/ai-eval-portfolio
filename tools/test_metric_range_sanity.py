import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from metric_range_sanity import build_report, main  # noqa: E402


def _kinds(report):
    return [issue["kind"] for issue in report["issues"]]


def test_percent_bounds_inclusive():
    assert build_report({"accuracy_pct": 0, "coverage_percent": 100})["issues"] == []
    assert _kinds(build_report({"accuracy_pct": 100.5})) == ["percent_out_of_range"]
    assert _kinds(build_report({"accuracy_pct": -1})) == ["percent_out_of_range"]
    assert _kinds(build_report({"accuracy_pct": "104%"})) == ["percent_out_of_range"]
    assert build_report({"accuracy_pct": "42%"})["issues"] == []
    assert _kinds(build_report({"accuracy_pct": "high"})) == ["non_numeric"]
    # Fractions / plain scores are not percentages.
    assert build_report({"accuracy": 1.4, "rate_fraction": 0.9})["issues"] == []


def test_triple_ordering_and_aliases():
    assert build_report({"min": 1, "median": 2, "max": 3})["issues"] == []
    assert _kinds(build_report({"min": 3, "median": 2, "max": 1})) == [
        "inverted_min_max", "median_below_min", "median_above_max"]
    assert _kinds(build_report({"min": 5, "max": 4})) == ["inverted_min_max"]
    assert _kinds(build_report({"min_value": 1, "p50": 9, "max_value": 5})) == ["median_above_max"]
    assert _kinds(build_report({"min": "low", "median": 2, "max": 3})) == ["non_numeric"]


def test_low_high_pairs():
    assert build_report({"ci_low_pct": 68.8, "ci_high_pct": 78.5})["issues"] == []
    assert _kinds(build_report({"ci_low_pct": 90, "ci_high_pct": 70})) == ["inverted_low_high"]
    assert build_report({"low": 1})["issues"] == []  # unpaired low is not a pair


def test_nested_paths_and_counts():
    report = build_report({"rows": [{"suite": "a", "pass_rate_pct": 120},
                                    {"stats": {"min": 2, "median": 1, "max": 3}}]})
    assert report["schema"] == "l3-portfolio/metric-range-sanity/v1"
    assert report["issue_count"] == 2
    assert report["counts"] == {"percent_out_of_range": 1, "median_below_min": 1}
    assert report["issues"][0]["path"] == "rows[0].pass_rate_pct"
    assert report["issues"][1]["path"] == "rows[1].stats"


def _write(tmp_path, payload):
    src = tmp_path / "metrics.json"
    src.write_text(json.dumps(payload))
    return src


def test_main_exit_codes_and_out(tmp_path):
    clean = _write(tmp_path, {"accuracy_pct": 42})
    dest = tmp_path / "nested" / "report.json"
    assert main([str(clean), "--out", str(dest)]) == 0
    assert json.loads(dest.read_text())["issue_count"] == 0
    assert main([str(_write(tmp_path, {"accuracy_pct": 101}))]) == 1
    assert main([str(tmp_path / "missing.json")]) == 2
    assert main([str(_write(tmp_path, 42))]) == 2
