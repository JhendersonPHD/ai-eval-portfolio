import json, subprocess, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
import needle_haystack as cli  # noqa: E402

# depth bins [0,100,1000], position bins 2: shallow/edge correct, shallow/mid wrong,
# deep/edge wrong, deep/mid correct -> every cell n=1, accuracy 0 or 1.
ROWS = [
    {"context_tokens": 10.0, "position_frac": 0.1, "correct": 1},
    {"context_tokens": 10.0, "position_frac": 0.6, "correct": 0},
    {"context_tokens": 500.0, "position_frac": 0.1, "correct": 0},
    {"context_tokens": 500.0, "position_frac": 0.6, "correct": 1},
]
BINS, POS = [0, 100, 1000], 2


def test_matrix_hand_computed():
    r = cli.analyze(ROWS, BINS, POS)
    assert r["overall_accuracy"] == 0.5 and r["n"] == 4
    by_cell = {(c["depth_bin"], c["position_bin"]): c for c in r["matrix"]}
    assert by_cell[(0, 0)]["accuracy"] == 1.0 and by_cell[(0, 1)]["accuracy"] == 0.0
    assert by_cell[(1, 0)]["accuracy"] == 0.0 and by_cell[(1, 1)]["accuracy"] == 1.0
    assert r["depth_marginals"] == [{"bin": 0, "n": 2, "accuracy": 0.5}, {"bin": 1, "n": 2, "accuracy": 0.5}]
    assert r["position_marginals"] == [{"bin": 0, "n": 2, "accuracy": 0.5}, {"bin": 1, "n": 2, "accuracy": 0.5}]
    assert r["worst_cell"]["accuracy"] == 0.0 and r["worst_cell"]["n"] == 1


def test_depth_bin_edges():
    assert cli._depth_bin(99.9, BINS) == 0 and cli._depth_bin(100.0, BINS) == 1
    assert cli._depth_bin(1000.0, BINS) == 2 and cli._depth_bin(10**9, BINS) == 2  # last bin open-ended
    assert cli._position_bin(1.0, 10) == 9 and cli._position_bin(0.999, 10) == 9


def test_load_aliases_percent_and_errors(tmp_path):
    data = tmp_path / "rows.jsonl"
    data.write_text('{"tokens": 100, "depth_pct": 50, "label": 1}\n{"context_len": 5, "position": 0.1, "found": true}\n', encoding="utf-8")
    assert cli.load_jsonl(str(data))[0] == {"context_tokens": 100.0, "position_frac": 0.5, "correct": 1}
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"context_tokens": -1, "position_frac": 0.5, "correct": 1}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="line 1"):
        cli.load_jsonl(str(bad))


def test_generate_ordering_and_determinism():
    assert cli.generate(100, seed=42, mode="flat") == cli.generate(100, seed=42, mode="flat")
    flat = cli.analyze(cli.generate(3000, seed=42, mode="flat"), cli._DEFAULT_DEPTH_BINS, 10)
    lim = cli.analyze(cli.generate(3000, seed=42, mode="lost-in-middle"), cli._DEFAULT_DEPTH_BINS, 10)
    deg = cli.analyze(cli.generate(3000, seed=42, mode="degrading"), cli._DEFAULT_DEPTH_BINS, 10)
    assert flat["overall_accuracy"] > 0.8
    mid = [m for m in lim["position_marginals"] if m["bin"] in (4, 5)][0]
    edge = lim["position_marginals"][0]
    assert mid["accuracy"] < edge["accuracy"] - 0.3
    assert deg["overall_accuracy"] < flat["overall_accuracy"] - 0.2


def test_cli_json_plain_exit_codes():
    data = Path(__file__).with_name("needle_rows.jsonl")
    data.write_text("\n".join(json.dumps(r) for r in ROWS), encoding="utf-8")
    try:
        j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data), "--json",
                            "--depth-bins", "0,100,1000", "--position-bins", "2"], capture_output=True, text=True)
        assert j.returncode == 0 and json.loads(j.stdout)["overall_accuracy"] == 0.5
        plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data),
                                "--depth-bins", "0,100,1000", "--position-bins", "2"], capture_output=True, text=True)
        assert plain.returncode == 0 and "overall_accuracy=0.5000" in plain.stdout
        low = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data),
                              "--depth-bins", "0,100,1000", "--position-bins", "2", "--min-accuracy", "0.6"],
                             capture_output=True, text=True)
        assert low.returncode == 2
        gen = subprocess.run([sys.executable, str(Path(cli.__file__)), "--generate", "10", "--seed", "3",
                              "--mode", "lost-in-middle", "--emit-jsonl"], capture_output=True, text=True)
        assert gen.returncode == 0 and len(gen.stdout.strip().splitlines()) == 10
    finally:
        data.unlink(missing_ok=True)
