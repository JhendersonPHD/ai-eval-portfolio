import csv, io, json, subprocess, sys
from pathlib import Path
from tools.mcnemar_cli import compute, ingest

CLI = Path(__file__).with_name("mcnemar_cli.py")

def _csv(rows):
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=["y_true", "pred_a", "pred_b"])
    w.writeheader(); w.writerows(rows); return buf.getvalue()

# b=9 (A right, B wrong), c=1 (A wrong, B right), 10 both correct.
ROWS = ([{"y_true": 1, "pred_a": 1, "pred_b": 0}] * 9 +
        [{"y_true": 1, "pred_a": 0, "pred_b": 1}] * 1 +
        [{"y_true": 1, "pred_a": 1, "pred_b": 1}] * 10)

def test_exact_p_and_counts():
    r = compute(ingest(_csv(ROWS)))
    assert (r["b_a_correct_b_wrong"], r["c_a_wrong_b_correct"], r["both_correct"]) == (9, 1, 10)
    # 2 * (C(10,0)+C(10,1)) / 2^10 = 22/1024
    assert r["p_exact"] == 22 / 1024 and r["significant"] is True
    assert r["chi2_cc"] == (8 - 1) ** 2 / 10 and r["odds_ratio"] == 9.0

def test_no_discordant_pairs():
    r = compute(ingest(_csv([{"y_true": 0, "pred_a": 0, "pred_b": 0}] * 5)))
    assert r["p_exact"] == 1.0 and r["chi2_cc"] == 0.0 and r["significant"] is False

def test_balanced_discordant_not_significant():
    rows = ([{"y_true": 1, "pred_a": 1, "pred_b": 0}] * 5 +
            [{"y_true": 1, "pred_a": 0, "pred_b": 1}] * 5)
    assert compute(ingest(_csv(rows)))["p_exact"] == 1.0

def test_cli_json_and_bad_input(tmp_path):
    f = tmp_path / "preds.csv"; f.write_text(_csv(ROWS))
    r = subprocess.run([sys.executable, str(CLI), str(f), "--json"], capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["schema"] == "l3-portfolio/mcnemar/v1"
    r = subprocess.run([sys.executable, str(CLI), "-"], input="y_true,pred_a,pred_b\n1,2,1\n",
                       capture_output=True, text=True)
    assert r.returncode == 2
