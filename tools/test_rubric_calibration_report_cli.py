import json, subprocess, sys
from pathlib import Path
from tools.rubric_calibration_report_cli import InputError, compute, ingest, render_markdown

CLI = Path(__file__).with_name("rubric_calibration_report_cli.py")
CSV = "judge_a,judge_b\n5,5\n4,4\n3,2\n0,0\n"


def test_agreement_stats():
    r = compute(ingest(CSV))
    assert r["n"] == 4 and r["exact_agreement"] == 0.75
    assert r["within_tolerance"] == 1.0 and r["mean_abs_diff"] == 0.25
    assert r["pearson_r"] is not None and 0.9 < r["pearson_r"] <= 1.0
    assert r["judge_a"]["mean"] == 3.0 and r["judge_b"]["mean"] == 2.75


def test_bins_cover_range():
    r = compute(ingest(CSV), n_bins=5)
    assert sum(b["count"] for b in r["judge_a"]["bins"]) == 4

    assert [b["count"] for b in r["judge_a"]["bins"]] == [1, 0, 0, 1, 2]  # 0, 3, 4, 5, 5
    assert [b["count"] for b in r["judge_b"]["bins"]] == [1, 0, 1, 0, 2]  # 0, 2, 4, 5, 5

def test_validation_and_aliases():
    assert ingest("judge1,judge2\n1,2\n") == [(1.0, 2.0)]
    for bad in ("judge_a,judge_b\n6,1\n", "judge_a,judge_b\nx,1\n", "judge_a,judge_b\n"):
        try:
            ingest(bad); assert False
        except InputError:
            pass


def test_markdown_and_cli(tmp_path):
    md = render_markdown(compute(ingest(CSV)))
    assert md.startswith("# Rubric Calibration Report") and "| Exact agreement | 0.750 |" in md
    assert "| 0–1 | 1 | 1 |" in md
    out = tmp_path / "report.md"
    r = subprocess.run([sys.executable, str(CLI), "-", "--out", str(out)], input=CSV, capture_output=True, text=True)
    assert r.returncode == 0 and out.read_text().startswith("# Rubric Calibration Report")
    r = subprocess.run([sys.executable, str(CLI), "-", "--json"], input=CSV, capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["schema"] == "l3-portfolio/rubric-calibration/v1"
    r = subprocess.run([sys.executable, str(CLI), "-"], input="judge_a,judge_b\n9,1\n", capture_output=True, text=True)
    assert r.returncode == 2
