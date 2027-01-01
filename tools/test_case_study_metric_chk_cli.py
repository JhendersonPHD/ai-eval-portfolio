import json
import subprocess
import sys
from pathlib import Path

from tools.case_study_metric_chk_cli import InputError, check_json, check_markdown

CLI = Path(__file__).with_name("case_study_metric_chk_cli.py")
MD = """# Case study
---
title: draft
---
Accuracy improved by 12.5% in the latest run (see runs/bench/results.json).
The model reached accuracy 0.84 on the held-out set.
F1 of 0.91 was reported in the paper (Smith, 2024).
```python
# 99% fake, accuracy 0.01
```
A bare 45% claim with no citation at all.
"""


def test_markdown_percent_and_score_grounding():
    rows = check_markdown(MD)
    assert [(r["kind"], r["grounded"]) for r in rows] == [
        ("percent", True), ("score", False), ("score", True), ("percent", False)]
    assert rows[0]["artifact"] == "runs/bench/results.json"
    assert rows[1]["value"] == 0.84 and rows[1]["line"] == 6


def test_json_list_and_dict_metrics():
    data = {"case_studies": [
        {"title": "A", "metrics": [
            {"name": "accuracy", "value": 0.9, "artifact": "runs/a/results.json"},
            {"metric": "latency_ms", "value": 120}]},
        {"title": "B", "metrics": {"recall": 0.7}, "artifacts": ["runs/b/results.csv"]},
        {"title": "C", "metrics": {"note": "qualitative"}},
    ]}
    rows = check_json(data)
    assert [(r["kind"], r["grounded"]) for r in rows] == [("score", True), ("percent", False), ("score", True)]
    assert rows[2]["artifact"] == "runs/b/results.csv"


def test_validation():
    for bad in (42, [], {"case_studies": []}, {"case_studies": [{"metrics": [{"value": 1}]}]}):
        try:
            check_json(bad)
            assert False, bad
        except InputError:
            pass


def test_cli_exit_codes_and_json(tmp_path):
    md = tmp_path / "case.md"
    md.write_text(MD)
    r = subprocess.run([sys.executable, str(CLI), str(md)], capture_output=True, text=True)
    assert r.returncode == 1 and "2/4 claims grounded" in r.stdout
    r = subprocess.run([sys.executable, str(CLI), str(md), "--json"], capture_output=True, text=True)
    payload = json.loads(r.stdout)
    assert payload["claims"] == 4 and payload["ungrounded"] == 2
    assert payload["schema"] == "l3-portfolio/case-study-metric-chk/v1"
    r = subprocess.run([sys.executable, str(CLI), "-"], input="No metrics here.", capture_output=True, text=True)
    assert r.returncode == 0
    r = subprocess.run([sys.executable, str(CLI), str(tmp_path / "missing.md")], capture_output=True, text=True)
    assert r.returncode == 2
