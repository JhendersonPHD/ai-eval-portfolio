import json, subprocess, sys
from pathlib import Path
from tools.slice_diff_cli import InputError, compute, ingest

CLI = Path(__file__).with_name("slice_diff_cli.py")
BASE = Path(__file__).with_name("slice_diff_baseline_example.jsonl")
CAND = Path(__file__).with_name("slice_diff_candidate_example.jsonl")


def _jsonl(rows):
    return "\n".join(json.dumps(r) for r in rows) + "\n"


def _row(slice_, correct, id_=None):
    r = {"slice": slice_, "correct": correct}
    if id_:
        r["id"] = id_
    return r


def test_per_slice_deltas_and_classification():
    base = ingest(_jsonl([_row("adv", True), _row("adv", False), _row("clean", True)]), "baseline")
    cand = ingest(_jsonl([_row("adv", False), _row("adv", False), _row("clean", True),
                          _row("new", True)]), "candidate")
    r = compute(base, cand)
    by = {x["slice"]: x for x in r["rows"]}
    assert by["ALL"]["delta"] == 0.5 - 2 / 3 and r["regressions"] == ["ALL", "adv"]
    assert by["clean"]["delta"] == 0.0 and by["clean"]["classification"] == "unchanged"
    assert by["new"]["status"] == "added" and by["new"]["delta"] is None
    assert by["adv"]["delta_ci95"][0] < -0.5 < by["adv"]["delta_ci95"][1]


def test_predicted_gold_derivation_and_tolerance():
    base = ingest(_jsonl([{"slice": "s", "predicted": " Cat ", "gold": "cat"},
                          {"slice": "s", "predicted": "dog", "gold": "cat"}]), "baseline")
    cand = ingest(_jsonl([{"slice": "s", "predicted": "cat", "gold": "cat"},
                          {"slice": "s", "predicted": "cat", "gold": "cat"}]), "candidate")
    assert compute(base, cand, tolerance=0.6)["rows"][1]["classification"] == "unchanged"
    assert compute(base, cand, tolerance=0.0)["rows"][1]["classification"] == "gain"


def test_validation_and_min_n():
    assert _raises(_jsonl([{"correct": True}]))  # no slice
    assert _raises(_jsonl([_row("s", "maybe")]))  # bad correct
    assert _raises(_jsonl([_row("s", True, "x"), _row("s", False, "x")]))  # dup id
    assert _raises("")
    base = ingest(_jsonl([_row("tiny", True)]), "baseline")
    cand = ingest(_jsonl([_row("tiny", False)]), "candidate")
    assert [r["slice"] for r in compute(base, cand, min_n=2)["rows"]] == ["ALL"]


def _raises(text):
    try:
        ingest(text, "baseline")
    except InputError:
        return True
    return False


def test_cli_json_csv_and_exit_codes():
    r = subprocess.run([sys.executable, str(CLI), str(BASE), str(CAND), "--json"], capture_output=True, text=True)
    assert r.returncode == 1, r.stderr
    assert json.loads(r.stdout)["schema"] == "l3-portfolio/slice-diff/v1"
    r = subprocess.run([sys.executable, str(CLI), str(BASE), str(CAND), "--csv"], capture_output=True, text=True)
    assert r.returncode == 1 and r.stdout.startswith("slice,status,") and "adversarial" in r.stdout
    r = subprocess.run([sys.executable, str(CLI), str(BASE), str(BASE)], capture_output=True, text=True)
    assert r.returncode == 0 and "unchanged" in r.stdout
