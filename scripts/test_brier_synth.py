import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import brier_synth as cli  # noqa: E402


def test_temper_sharpens_and_flattens():
    p = [0.6, 0.3, 0.1]
    sharp = cli.temper(p, 0.5)
    assert sharp[0] > p[0] and sharp[2] < p[2] and abs(sum(sharp) - 1.0) < 1e-12
    flat = cli.temper(p, 2.0)
    assert flat[0] < p[0] and flat[2] > p[2] and abs(sum(flat) - 1.0) < 1e-12
    assert cli.temper(p, 1.0) == p


def test_generate_deterministic_and_valid():
    a = cli.generate(20, 3, 42, "calibrated")
    assert a == cli.generate(20, 3, 42, "calibrated")
    assert a != cli.generate(20, 3, 43, "calibrated")
    for probs, label in a:
        assert abs(sum(probs) - 1.0) < 1e-9 and 0 <= label < 3
    for bad in (lambda: cli.generate(0, 3, 1, "calibrated"),
                lambda: cli.generate(5, 1, 1, "calibrated"),
                lambda: cli.generate(5, 3, 1, "nope")):
        try:
            bad()
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")


def test_evaluate_perfect_and_known():
    r = cli.evaluate([([1.0, 0.0], 0), ([0.0, 1.0], 1)])
    assert r["mean_brier"] == 0.0 and r["mean_log_loss"] == 0.0 and r["accuracy"] == 1.0
    # probs [0.75, 0.25], label 0: brier = .0625 + .0625 = .125; logloss = -ln(.75)
    r2 = cli.evaluate([([0.75, 0.25], 0)])
    assert abs(r2["mean_brier"] - 0.125) < 1e-12
    assert abs(r2["mean_log_loss"] - 0.2876820724517809) < 1e-12


def test_modes_same_latent_draws_differ_only_by_temperature():
    cal = cli.generate(50, 3, 7, "calibrated")
    over = cli.generate(50, 3, 7, "overconfident")
    assert [label for _, label in cal] == [label for _, label in over]
    assert cal != over


def test_cli_json_emit_and_bad_mode(tmp_path):
    out = tmp_path / "rows.jsonl"
    j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--mode", "overconfident",
                        "--n", "10", "--seed", "1", "--emit-jsonl", str(out), "--json"],
                       capture_output=True, text=True)
    assert j.returncode == 0
    payload = json.loads(j.stdout)
    assert payload["schema"] == "continuous/brier-synth/v1" and payload["mode"] == "overconfident"
    rows = [json.loads(line) for line in out.read_text().splitlines()]
    assert len(rows) == 10 and all(set(r) == {"probabilities", "label"} for r in rows)
    plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--n", "5"], capture_output=True, text=True)
    assert plain.returncode == 0 and "mean_brier:" in plain.stdout
    bad = subprocess.run([sys.executable, str(Path(cli.__file__)), "--n", "0"], capture_output=True, text=True)
    assert bad.returncode == 1
