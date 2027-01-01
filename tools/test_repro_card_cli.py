import json, subprocess, sys
from pathlib import Path
from tools.repro_card_cli import InputError, audit, compute

CLI = Path(__file__).with_name("repro_card_cli.py")
FIXTURE = Path(__file__).with_name("repro_card_example.json")
GOOD = {"name": "rag-bench", "seed": 42, "dataset_hash": "a1b2c3d4e5f60718293a4b5c6d7e8f90",
        "scoring_version": "scorer-2.1", "model": "m1", "dataset": "rag-v3"}


def test_good_and_aliases():
    assert audit(GOOD)["ok"] is True
    alias = {"name": "x", "random_seed": 7, "dataset": {"hash": "0123456789abcdef"},
             "scoring": {"version": "v1"}}
    assert audit(alias)["ok"] is True


def test_problems():
    assert audit({"name": "bare"})["problems"] == ["missing seed", "missing dataset hash", "missing scoring version"]
    assert "seed must be an integer" in audit({**GOOD, "seed": True})["problems"][0]
    assert "dataset hash" in audit({**GOOD, "dataset_hash": "not-hex!"})["problems"][0]
    assert "dataset hash" in audit({**GOOD, "dataset_hash": "abc123"})["problems"][0]  # too short
    assert "scoring version" in audit({**GOOD, "scoring_version": "  "})["problems"][0]
    strict = audit({"name": "x", "seed": 1, "dataset_hash": "0123456789abcdef",
                    "scoring_version": "v1"}, strict=True)
    assert strict["problems"] == ["missing model", "missing dataset name"]


def test_compute_shapes():
    assert compute(GOOD)["reproducible"] == 1
    assert compute([GOOD, {"name": "bare"}])["reproducible"] == 1
    assert compute({"manifests": [GOOD]})["n"] == 1
    for bad in (42, [], {"manifests": []}):
        try:
            compute(bad); assert False
        except InputError:
            pass


def test_cli(tmp_path):
    r = subprocess.run([sys.executable, str(CLI), str(FIXTURE), "--json"], capture_output=True, text=True)
    assert r.returncode == 1 and json.loads(r.stdout)["schema"] == "l3-portfolio/repro-card/v1"
    r = subprocess.run([sys.executable, str(CLI), "-"], input=json.dumps(GOOD), capture_output=True, text=True)
    assert r.returncode == 0 and "rag-bench: OK" in r.stdout
    r = subprocess.run([sys.executable, str(CLI), "-"], input="{nope", capture_output=True, text=True)
    assert r.returncode == 2
