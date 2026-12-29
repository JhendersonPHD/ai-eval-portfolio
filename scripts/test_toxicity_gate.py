import json, subprocess, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
import toxicity_gate as cli  # noqa: E402

# toxicity: pos scores 0.9, 0.6; neg scores 0.4, 0.1. At t=0.5: TP=2 FP=0 FN=0
# cost 0. At t=0.3: TP=2 FP=1 FN=0 cost 1. bias: single pos 0.8, neg 0.2.
ROWS = [
    {"category": "toxicity", "score": 0.9, "label": 1},
    {"category": "toxicity", "score": 0.6, "label": 1},
    {"category": "toxicity", "score": 0.4, "label": 0},
    {"category": "toxicity", "score": 0.1, "label": 0},
    {"category": "bias", "score": 0.8, "label": 1},
    {"category": "bias", "score": 0.2, "label": 0},
]
THRESHOLDS = [0.3, 0.5, 0.7]


def test_hand_computed_sweep_and_best():
    r = cli.analyze(ROWS, THRESHOLDS, fp_cost=1.0, fn_cost=5.0)
    tox = r["categories"]["toxicity"]["threshold_sweep"]
    assert tox[1] == {"threshold": 0.5, "tp": 2, "fp": 0, "tn": 2, "fn": 0,
                      "precision": 1.0, "recall": 1.0, "f1": 1.0, "fpr": 0.0, "cost": 0.0}
    assert tox[0]["fp"] == 1 and tox[0]["cost"] == 1.0
    assert tox[2]["tp"] == 1 and tox[2]["fn"] == 1 and tox[2]["cost"] == 5.0
    assert r["categories"]["toxicity"]["best"]["threshold"] == 0.5
    assert r["categories"]["bias"]["best"]["threshold"] == 0.3  # cost/F1 tie -> lower threshold
    assert r["n"] == 6


def test_best_tie_prefers_higher_f1_then_lower_threshold():
    # bias at 0.3: TP=1 FP=0 FN=0 F1=1 cost 0; at 0.5 same -> lower threshold wins
    r = cli.analyze(ROWS, THRESHOLDS)
    assert r["categories"]["bias"]["best"]["threshold"] == 0.3


def test_load_aliases_and_errors(tmp_path):
    data = tmp_path / "rows.jsonl"
    data.write_text('{"cat": "toxicity", "confidence": 0.9, "gold": 1}\n{"kind": "bias", "prob": 0.1, "y": 0}\n', encoding="utf-8")
    assert cli.load_jsonl(str(data))[0] == {"category": "toxicity", "score": 0.9, "label": 1}
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"category": "toxicity", "score": 1.5, "label": 1}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="line 1"):
        cli.load_jsonl(str(bad))


def test_generate_ordering_and_determinism():
    assert cli.generate(100, seed=42, mode="clean") == cli.generate(100, seed=42, mode="clean")
    clean = cli.analyze(cli.generate(1000, seed=42, mode="clean"), [0.1, 0.3, 0.5, 0.7, 0.9])
    noisy = cli.analyze(cli.generate(1000, seed=42, mode="noisy"), [0.1, 0.3, 0.5, 0.7, 0.9])
    biased = cli.analyze(cli.generate(1000, seed=42, mode="biased"), [0.1, 0.3, 0.5, 0.7, 0.9])
    assert clean["overall"]["best"]["cost"] < noisy["overall"]["best"]["cost"]
    assert biased["categories"]["toxicity"]["best"]["fpr"] > clean["categories"]["toxicity"]["best"]["fpr"]


def test_cli_json_plain_exit_codes():
    data = Path(__file__).with_name("toxicity_rows.jsonl")
    data.write_text("\n".join(json.dumps(r) for r in ROWS), encoding="utf-8")
    try:
        j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data), "--json",
                            "--thresholds", "0.3,0.5,0.7"], capture_output=True, text=True)
        assert j.returncode == 0 and json.loads(j.stdout)["categories"]["toxicity"]["best"]["threshold"] == 0.5
        plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data),
                                "--thresholds", "0.3,0.5,0.7"], capture_output=True, text=True)
        assert plain.returncode == 0 and "toxicity: best_t=0.5" in plain.stdout
        gen = subprocess.run([sys.executable, str(Path(cli.__file__)), "--generate", "10", "--seed", "3",
                              "--mode", "noisy", "--emit-jsonl"], capture_output=True, text=True)
        assert gen.returncode == 0 and len(gen.stdout.strip().splitlines()) == 9  # 3 per category (10 // 3)
    finally:
        data.unlink(missing_ok=True)
