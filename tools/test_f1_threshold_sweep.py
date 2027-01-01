import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from f1_threshold_sweep import build_report, main, metrics_at, parse_records, render_svg  # noqa: E402

RECORDS = [(0.95, 1), (0.9, 1), (0.85, 0), (0.8, 1), (0.6, 0), (0.4, 1), (0.3, 0), (0.1, 0)]


def test_metrics_at_threshold():
    row = metrics_at(RECORDS, 0.85)  # TP=2, FP=1, FN=2, TN=3
    assert (row["tp"], row["fp"], row["fn"], row["tn"]) == (2, 1, 2, 3)
    assert row["precision"] == 2 / 3 and row["recall"] == 0.5
    assert abs(row["mcc"] - 4 / (240 ** 0.5)) < 1e-12  # (6-2)/sqrt(3*4*4*5)
    assert abs(row["f1"] - 4 / 7) < 1e-12


def test_best_by_f1_and_sweep_order():
    report = build_report(RECORDS)
    assert report["schema"] == "l3-portfolio/f1-threshold-sweep/v1"
    assert [r["threshold"] for r in report["sweep"]] == sorted({s for s, _ in RECORDS}, reverse=True)
    # MCC ties 0.9 and 0.4 at 0.5774; higher-threshold tie-break picks 0.9.
    assert build_report(RECORDS, optimize="mcc")["best"]["threshold"] == 0.9


def test_parse_aliases_and_validation():
    assert parse_records('[{"probability": 0.9, "true": 1}, {"score": 0.1, "label": 0}]') == [(0.9, 1), (0.1, 0)]
    for bad in ('[{"score": 1.2, "label": 1}, {"score": 0.1, "label": 0}]',
                '[{"score": 0.9, "label": 2}, {"score": 0.1, "label": 0}]',
                '[{"score": 0.9, "label": 1}, {"score": 0.8, "label": 1}]', ""):
        try:
            parse_records(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad!r}")


def test_main_out_svg_and_exit_codes(tmp_path):
    src = Path(__file__).parent / "f1_threshold_sweep_example.jsonl"
    dest, svg = tmp_path / "nested" / "report.json", tmp_path / "pr.svg"
    assert main([str(src), "--out", str(dest), "--svg", str(svg)]) == 0
    report = json.loads(dest.read_text())
    assert report["n"] == 8 and report["best"]["threshold"] == 0.4
    text = svg.read_text()
    assert 'role="img"' in text and "<polyline" in text and "<circle" in text
    assert main([str(tmp_path / "missing.jsonl")]) == 2
    assert main([str(src), "--optimize", "f1", "--out", str(dest)]) == 0
