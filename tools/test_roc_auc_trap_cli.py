import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from roc_auc_trap_cli import (  # noqa: E402
    build_report, main, mann_whitney_auc, parse_records, render_svg, roc_points,
)

# Positives 0.9, 0.7; negatives 0.8, 0.1 -> 3 of 4 pairs win -> AUC 0.75.
SAMPLE = [(0.9, 1, None), (0.7, 1, None), (0.8, 0, None), (0.1, 0, None)]


def test_mann_whitney_hand_checked():
    assert mann_whitney_auc(SAMPLE) == 0.75
    assert mann_whitney_auc([(0.5, 1, None), (0.5, 0, None)]) == 0.5  # tie
    assert mann_whitney_auc([(0.9, 1, None), (0.1, 1, None)]) is None  # one class
    assert mann_whitney_auc([(0.9, 1, None), (0.1, 0, None)]) == 1.0


def test_roc_points_endpoints():
    points = roc_points(SAMPLE)
    assert points[0] == (0.0, 0.0) and points[-1] == (1.0, 1.0)
    assert (0.0, 0.5) in points and (0.5, 1.0) in points  # threshold 0.9 then 0.7


def test_parse_records_aliases_and_groups():
    text = ('{"score": 0.9, "label": 1, "group": "hard"}\n'
            '{"probability": 0.2, "true": false}\n')
    assert parse_records(text) == [(0.9, 1, "hard"), (0.2, 0, None)]
    try:
        parse_records('[{"score": 0.5, "label": 2}]')
    except ValueError:
        pass
    else:
        raise AssertionError("label must be 0/1")

def test_build_report_groups_and_ci():
    records = SAMPLE + [(0.95, 1, "easy"), (0.05, 0, "easy")]
    report = build_report(records, resamples=100, seed=42)
    assert abs(report["overall"]["auc"] - 8 / 9) < 1e-12  # 8 of 9 pos-neg pairs win
    assert report["groups"]["easy"]["auc"] == 1.0
    ci = report["overall"]["ci"]
    assert ci["used"] + ci["skipped"] == 100 and ci["lo"] <= ci["hi"]
    assert build_report(records, resamples=100, seed=42) == report  # deterministic


def _write(tmp_path, payload, suffix=".jsonl"):
    src = tmp_path / f"records{suffix}"
    src.write_text(payload if isinstance(payload, str) else json.dumps(payload))
    return src


def test_main_exit_codes_and_svg(tmp_path):
    src = _write(tmp_path, "\n".join(json.dumps({"score": s, "label": y})
                                     for s, y, _ in SAMPLE))
    dest, svg = tmp_path / "nested" / "report.json", tmp_path / "nested" / "roc.svg"
    assert main([str(src), "--resamples", "50", "--out", str(dest), "--svg", str(svg)]) == 0
    assert json.loads(dest.read_text())["overall"]["auc"] == 0.75
    root = ET.parse(svg).getroot()
    assert root.get("role") == "img" and root.find("{http://www.w3.org/2000/svg}title") is not None
    assert main([str(src), "--resamples", "0"]) == 2
    assert main([str(tmp_path / "missing.jsonl")]) == 2
