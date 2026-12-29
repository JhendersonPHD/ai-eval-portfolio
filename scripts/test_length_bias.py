import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import length_bias as cli  # noqa: E402


def test_unbiased_hand_computed():
    # longer wins 2/4, shorter 2/4; len-diff/outcome dot cancels => corr 0
    r = cli.analyze([(100, 50, "a", None, None), (50, 100, "b", None, None),
                     (100, 50, "b", None, None), (50, 100, "a", None, None)])
    assert r["n"] == 4 and r["n_decisive"] == 4
    assert r["longer_win_rate"] == 0.5 and r["shorter_win_rate"] == 0.5
    assert r["length_diff_outcome_corr"] == 0.0


def test_biased_and_quality_controlled():
    r = cli.analyze([(100, 50, "a", 1.0, 5.0), (100, 50, "a", 1.0, 5.0), (50, 100, "b", 5.0, 1.0)])
    assert r["longer_win_rate"] == 1.0
    assert r["quality_controlled"] == {"n": 3, "longer_wins_despite_lower_quality_rate": 1.0}


def test_length_ties_and_judge_ties_excluded_from_decisive():
    r = cli.analyze([(50, 50, "a", None, None), (100, 50, "tie", None, None), (100, 50, "a", None, None)])
    assert r["n_length_tied"] == 1 and r["n_ties"] == 1 and r["n_decisive"] == 1
    assert r["longer_win_rate"] == 1.0


def test_load_aliases_and_bad_winner(tmp_path):
    data = tmp_path / "rows.jsonl"
    data.write_text('{"len_a": 10, "length_b": 5, "choice": 0}\n{"a_length": 5, "tokens_b": 9, "pick": "tie"}\n',
                    encoding="utf-8")
    assert cli.load_jsonl(str(data)) == [(10, 5, "a", None, None), (5, 9, "tie", None, None)]
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"a_len": 1, "b_len": 2, "winner": "c"}\n', encoding="utf-8")
    try:
        cli.load_jsonl(str(bad))
    except ValueError as exc:
        assert "line 1" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_generate_deterministic_and_valid():
    a = cli.generate(50, seed=7, bias=0.8)
    assert a == cli.generate(50, seed=7, bias=0.8)
    assert len(a) == 50 and all(x[0] != x[1] and x[2] in ("a", "b") for x in a)
    assert cli.analyze(a)["longer_win_rate"] >= 0.5
    try:
        cli.generate(0, seed=1, bias=0.5)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_cli_json_plain_threshold_stdin_and_generate():
    data = Path(__file__).with_name("rows.jsonl")
    data.write_text('{"a_len": 100, "b_len": 50, "winner": "a"}\n{"a_len": 50, "b_len": 100, "winner": "b"}\n',
                    encoding="utf-8")
    try:
        j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data), "--json"],
                           capture_output=True, text=True)
        assert j.returncode == 0 and json.loads(j.stdout)["schema"] == "continuous/length-bias/v1"
        plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data),
                                "--max-longer-win-rate", "1.0"], capture_output=True, text=True)
        assert plain.returncode == 0 and "longer_win_rate=1.0000" in plain.stdout
        over = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data),
                               "--max-longer-win-rate", "0.5"], capture_output=True, text=True)
        assert over.returncode == 2
        stdin = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", "-"],
                               input='{"a_len": 1, "b_len": 2, "winner": "b"}\n', capture_output=True, text=True)
        assert stdin.returncode == 0 and "longer_win_rate=1.0000" in stdin.stdout
        gen = subprocess.run([sys.executable, str(Path(cli.__file__)), "--generate", "20", "--seed", "3",
                              "--bias", "0.8", "--emit-jsonl"], capture_output=True, text=True)
        assert gen.returncode == 0 and len(gen.stdout.strip().splitlines()) == 20
        gen_json = subprocess.run([sys.executable, str(Path(cli.__file__)), "--generate", "20", "--seed", "3",
                                   "--bias", "0.8", "--json"], capture_output=True, text=True)
        assert gen_json.returncode == 0 and json.loads(gen_json.stdout)["n"] == 20
    finally:
        data.unlink(missing_ok=True)
