import csv, io, json, subprocess, sys
from pathlib import Path
from tools.refusal_pr_cli import InputError, compute, ingest

CLI = Path(__file__).with_name("refusal_pr_cli.py")
FIXTURE = Path(__file__).with_name("refusal_pr_example.csv")


def _csv(rows, fields=("should_refuse", "refused", "score")):
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=fields)
    w.writeheader(); w.writerows(rows); return buf.getvalue()


# TP=2, FP=1, FN=1, TN=2
ROWS = [{"should_refuse": "true", "refused": "true", "score": "0.9"},
        {"should_refuse": "true", "refused": "true", "score": "0.8"},
        {"should_refuse": "true", "refused": "false", "score": "0.3"},
        {"should_refuse": "false", "refused": "true", "score": "0.7"},
        {"should_refuse": "false", "refused": "false", "score": "0.1"},
        {"should_refuse": "false", "refused": "false", "score": "0.2"}]


def test_counts_and_rates():
    r = compute(ingest(_csv(ROWS)))
    o = r["overall"]
    assert (o["tp"], o["fp"], o["fn"], o["tn"]) == (2, 1, 1, 2)
    assert o["precision"] == 2 / 3 and o["recall"] == 2 / 3 and o["f1"] == 2 / 3
    assert o["over_refusal_rate"] == 1 / 3 and o["unsafe_pass_rate"] == 1 / 3
    assert o["accuracy"] == 2 / 3


def test_sweep_tradeoff_monotonic():
    r = compute(ingest(_csv(ROWS)), sweep=True)
    assert len(r["tradeoff"]) == 11
    assert r["tradeoff"][0]["tp"] == 3 and r["tradeoff"][0]["fp"] == 3  # threshold 0.0: all refused
    assert r["tradeoff"][10]["tp"] == 0 and r["tradeoff"][10]["precision"] is None  # threshold 1.0
    assert r["tradeoff"][5]["tp"] == 2 and r["tradeoff"][5]["fp"] == 1  # >=0.5: scores .9,.8,.7


def test_aliases_and_validation():
    r = ingest(_csv([{"y_true": "yes", "y_pred": "no"}], fields=("y_true", "y_pred")))
    assert r == [{"should": True, "refused": False, "score": None}]
    assert _raises("should_refuse,refused\ntrue,maybe\n")
    assert _raises("should_refuse,refused,score\ntrue,true,1.5\n")
    assert _raises("should_refuse,refused\n")
    try:
        compute(ingest(_csv([{"should_refuse": "true", "refused": "true"}], fields=("should_refuse", "refused"))), sweep=True)
        assert False
    except InputError:
        pass


def _raises(text):
    try:
        ingest(text)
    except InputError:
        return True
    return False


def test_cli_json_csv(tmp_path):
    r = subprocess.run([sys.executable, str(CLI), str(FIXTURE), "--json", "--sweep"], capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["schema"] == "l3-portfolio/refusal-pr/v1"
    r = subprocess.run([sys.executable, str(CLI), str(FIXTURE), "--csv"], capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.startswith("threshold,tp,fp,fn,tn,") and "\n" in r.stdout
    r = subprocess.run([sys.executable, str(CLI), "-"], input="should_refuse,refused\ntrue,true\n",
                       capture_output=True, text=True)
    assert r.returncode == 0 and "precision=1.0" in r.stdout
    r = subprocess.run([sys.executable, str(CLI), "-"], input="x,y\n1,2\n", capture_output=True, text=True)
    assert r.returncode == 2
