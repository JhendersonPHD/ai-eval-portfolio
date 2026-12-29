import json, subprocess, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
import pair_bias as cli  # noqa: E402

# p1: a wins both (consistent, a longer). p2: first wins both (position-driven,
# b longer). p3: tie + b wins (incomplete consistency, b longer).
ROWS = [
    {"pair_id": "p1", "first": "a", "winner": "a", "len_a": 200, "len_b": 100},
    {"pair_id": "p1", "first": "b", "winner": "a", "len_a": 200, "len_b": 100},
    {"pair_id": "p2", "first": "a", "winner": "a", "len_a": 100, "len_b": 200},
    {"pair_id": "p2", "first": "b", "winner": "b", "len_a": 100, "len_b": 200},
    {"pair_id": "p3", "first": "a", "winner": "tie", "len_a": 100, "len_b": 200},
    {"pair_id": "p3", "first": "b", "winner": "b", "len_a": 100, "len_b": 200},
]
def test_hand_computed_metrics():
    r = cli.analyze(ROWS)

    assert r["first_win_rate"] == pytest.approx(4 / 5)  # p1-a, p2-a, p2-b, p3-b
    assert r["position_bias"] == pytest.approx(0.3)
    assert r["consistency_rate"] == pytest.approx(1 / 3)  # only p1
    assert r["position_driven_rate"] == pytest.approx(1 / 3)  # only p2
    assert r["longer_win_rate"] == pytest.approx(4 / 5)  # p1-a x2, p2-b, p3-b
    assert r["mean_winner_minus_loser_len"] == pytest.approx(60.0)  # (100+100-100+100+100)/5


def test_incomplete_and_duplicate_presentation():
    rows = ROWS + [{"pair_id": "p4", "first": "a", "winner": "a", "len_a": 10, "len_b": 5}]
    r = cli.analyze(rows)
    assert r["n_incomplete_pairs"] == 1 and r["n_complete_pairs"] == 3
    dup = [{"pair_id": "x", "first": "a", "winner": "a", "len_a": 1, "len_b": 2},
           {"pair_id": "x", "first": "a", "winner": "b", "len_a": 1, "len_b": 2}]
    with pytest.raises(ValueError, match="no complete"):
        cli.analyze(dup)


def test_load_aliases_and_errors(tmp_path):
    data = tmp_path / "rows.jsonl"
    data.write_text('{"id": "p1", "presented_first": "a", "choice": "a", "a_len": 5, "b_len": 3}\n'
                    '{"id": "p1", "order": "b", "pick": "a", "length_a": 5, "length_b": 3}\n', encoding="utf-8")
    assert cli.load_jsonl(str(data))[0]["pair_id"] == "p1"
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"pair_id": "p", "first": "c", "winner": "a", "len_a": 1, "len_b": 2}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="line 1"):
        cli.load_jsonl(str(bad))


def test_generate_ordering_and_determinism():
    assert cli.generate(200, seed=42, mode="position") == cli.generate(200, seed=42, mode="position")
    assert cli.analyze(cli.generate(2000, seed=42, mode="position"))["first_win_rate"] > 0.65
    assert cli.analyze(cli.generate(2000, seed=42, mode="unbiased"))["first_win_rate"] < 0.6
    assert cli.analyze(cli.generate(2000, seed=42, mode="length"))["longer_win_rate"] > 0.7
    assert cli.analyze(cli.generate(2000, seed=42, mode="unbiased"))["longer_win_rate"] < 0.6


def test_cli_json_plain_exit_codes():
    data = Path(__file__).with_name("pair_bias_rows.jsonl")
    data.write_text("\n".join(json.dumps(r) for r in ROWS), encoding="utf-8")
    try:
        j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data), "--json"],
                           capture_output=True, text=True)
        assert j.returncode == 0 and json.loads(j.stdout)["consistency_rate"] == pytest.approx(1 / 3)
        plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data)],
                               capture_output=True, text=True)
        assert plain.returncode == 0 and "first_win_rate=0.8000" in plain.stdout
        over = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data),
                               "--max-position-bias", "0.05"], capture_output=True, text=True)
        assert over.returncode == 2
        gen = subprocess.run([sys.executable, str(Path(cli.__file__)), "--generate", "10", "--seed", "3",
                              "--mode", "both", "--emit-jsonl"], capture_output=True, text=True)
        assert gen.returncode == 0 and len(gen.stdout.strip().splitlines()) == 20
    finally:
        data.unlink(missing_ok=True)
