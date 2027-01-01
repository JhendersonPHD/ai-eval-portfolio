import json, subprocess, sys
from pathlib import Path
from tools.perturb_stab_cli import InputError, compute, ingest

CLI = Path(__file__).with_name("perturb_stab_cli.py")
FIXTURE = Path(__file__).with_name("perturb_stab_example.jsonl")


def _jsonl(rows):
    return "\n".join(json.dumps(r) for r in rows) + "\n"


def _row(gid, variant, label):
    return {"group_id": gid, "variant": variant, "prompt": f"prompt {variant} for {gid}", "label": label}


def test_flip_rates_and_wilson():
    rows = [_row("g1", "baseline", "yes"), _row("g1", "paraphrase-1", "YES "),
            _row("g1", "paraphrase-2", "no"), _row("g2", "baseline", "cat"),
            _row("g2", "paraphrase-1", "dog"), _row("g2", "paraphrase-2", "cat")]
    r = compute(ingest(_jsonl(rows)))
    assert r["flips"] == 2 and r["n_perturbations"] == 4 and r["flip_rate"] == 0.5
    assert r["stability"] == 0.5
    assert r["per_group"][0]["flip_rate"] == 0.5  # case/whitespace-insensitive
    assert r["per_variant"]["paraphrase-1"]["flip_rate"] == 0.5
    lo, hi = r["flip_rate_wilson95"]
    assert 0.0 < lo < 0.5 < hi < 1.0
    assert r["unstable_groups"] == ["g1", "g2"]  # both 0.5 > 0.25 default


def test_stable_and_threshold():
    rows = [_row("g1", "baseline", "yes"), _row("g1", "paraphrase-1", "yes")]
    r = compute(ingest(_jsonl(rows)), max_flip_rate=0.0)
    assert r["flip_rate"] == 0.0 and r["unstable_groups"] == []


def test_validation():
    assert _raises(_jsonl([_row("g1", "paraphrase-1", "yes")]))  # no baseline
    assert _raises(_jsonl([_row("g1", "baseline", "yes"), _row("g1", "baseline", "no")]))
    assert _raises(_jsonl([_row("g1", "baseline", "yes")]))  # no perturbation
    assert _raises("not json\n")
    assert _raises(_jsonl([{"group_id": "g1", "variant": "baseline", "label": "yes"}]))  # no prompt


def _raises(text):
    try:
        ingest(text)
    except InputError:
        return True
    return False


def test_cli_json_exit_codes():
    r = subprocess.run([sys.executable, str(CLI), str(FIXTURE), "--json"], capture_output=True, text=True)
    assert r.returncode == 1, r.stderr  # fixture has an unstable group
    assert json.loads(r.stdout)["schema"] == "l3-portfolio/perturb-stab/v1"
    r = subprocess.run([sys.executable, str(CLI), "-"], input=_jsonl(
        [_row("g1", "baseline", "yes"), _row("g1", "paraphrase-1", "yes")]),
        capture_output=True, text=True)
    assert r.returncode == 0 and "flip_rate=0.000" in r.stdout
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]\n", capture_output=True, text=True)
    assert r.returncode == 2
