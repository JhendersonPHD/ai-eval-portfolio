import csv, io, json, subprocess, sys
from pathlib import Path
from tools.cal_curve_svg import build_svg, compute, ingest

CLI = Path(__file__).with_name("cal_curve_svg.py")

def _csv(rows):
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=["p", "outcome"])
    w.writeheader(); w.writerows(rows); return buf.getvalue()

# Perfectly calibrated: 10 rows at p=0.5, half positive -> observed 0.5.
PERFECT = _csv([{"p": 0.5, "outcome": i % 2} for i in range(10)])

def test_perfect_calibration_ece_zero():
    r = compute(ingest(PERFECT), bins=10)
    assert r["ece"] == 0.0
    b = next(b for b in r["bin_table"] if b["count"])
    assert b["mean_predicted"] == 0.5 and b["observed_frequency"] == 0.5 and b["count"] == 10

def test_overconfident_ece_positive():
    rows = _csv([{"p": 0.9, "outcome": 1}] * 5 + [{"p": 0.9, "outcome": 0}] * 5)
    assert compute(ingest(rows), bins=10)["ece"] == 0.4

def test_svg_accessible_with_counts():
    svg = build_svg(compute(ingest(PERFECT), bins=10))
    assert 'role="img"' in svg and "perfect calibration" in svg
    assert "Mean predicted probability" in svg and "Observed frequency" in svg
    assert "n=10" in svg and svg.count("<circle") == 1

def test_cli_json_and_svg(tmp_path):
    f = tmp_path / "preds.csv"; f.write_text(PERFECT)
    r = subprocess.run([sys.executable, str(CLI), str(f), "--json"], capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["ece"] == 0.0
    out = tmp_path / "cal.svg"
    r = subprocess.run([sys.executable, str(CLI), str(f), "--output", str(out)], capture_output=True, text=True)
    assert r.returncode == 0 and out.read_text().startswith("<svg")
    assert subprocess.run([sys.executable, str(CLI), "-"], input="p,outcome\n1.5,1\n",
                          capture_output=True, text=True).returncode == 2
