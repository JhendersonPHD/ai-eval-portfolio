import csv, io, json, subprocess, sys
from pathlib import Path
import pytest
from tools.subgroup_parity_cli import compute, ingest

CLI = Path(__file__).with_name("subgroup_parity_cli.py")

def _csv(rows):
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=["group", "y_true", "predicted"])
    w.writeheader(); w.writerows(rows); return buf.getvalue()

# Group A: perfect. Group B: misses half the positives, one FP.
ROWS = ([{"group": "A", "y_true": 1, "predicted": 1}] * 5 +
        [{"group": "A", "y_true": 0, "predicted": 0}] * 5 +
        [{"group": "B", "y_true": 1, "predicted": 1}] * 2 +
        [{"group": "B", "y_true": 1, "predicted": 0}] * 2 +
        [{"group": "B", "y_true": 0, "predicted": 1}] * 1 +
        [{"group": "B", "y_true": 0, "predicted": 0}] * 3)

def test_per_group_metrics_and_disparity():
    r = compute(ingest(_csv(ROWS)), bootstrap=100, seed=42)
    assert r["groups"]["A"] == {**r["groups"]["A"], "precision": 1.0, "recall": 1.0, "fpr": 0.0}
    assert r["groups"]["B"]["recall"] == 0.5 and r["groups"]["B"]["precision"] == pytest.approx(2 / 3)
    assert r["groups"]["B"]["fpr"] == 0.25
    assert r["disparity"]["recall"]["max_minus_min"] == 0.5
    assert r["disparity"]["recall"]["max_group"] == "A"

def test_bootstrap_ci_contains_point_and_deterministic():
    a = compute(ingest(_csv(ROWS)), bootstrap=200, seed=42)
    b = compute(ingest(_csv(ROWS)), bootstrap=200, seed=42)
    assert a == b
    for g in a["groups"].values():
        for m in ("precision", "recall", "fpr"):
            assert g[f"{m}_ci"][0] <= g[m] <= g[f"{m}_ci"][1]

def test_cli_json_and_bad_input(tmp_path):
    f = tmp_path / "eval.csv"; f.write_text(_csv(ROWS))
    r = subprocess.run([sys.executable, str(CLI), str(f), "--json", "--bootstrap", "50"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["schema"] == "l3-portfolio/subgroup-parity/v1"
    r = subprocess.run([sys.executable, str(CLI), "-", "--bootstrap", "10"],
                       input="group,y_true,predicted\nA,2,1\n", capture_output=True, text=True)
    assert r.returncode == 2
