import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from wilson_leaderboard import analyze, generate, load_jsonl, main, wilson_interval

CLI = Path(__file__).parent / "wilson_leaderboard.py"


def run_cli(*args, stdin=None):
    return subprocess.run([sys.executable, str(CLI), *args], capture_output=True,
                          text=True, input=stdin)


def test_wilson_hand_computed_and_bounds():
    # 9/10 at 95%: known Wilson interval approx [0.5958, 0.9821].
    low, high = wilson_interval(9, 10)
    assert low == pytest.approx(0.5958, abs=1e-3)
    assert high == pytest.approx(0.9821, abs=1e-3)
    # Perfect score: low < 1, high == 1; zero score: low == 0.
    assert wilson_interval(10, 10)[1] == pytest.approx(1.0, abs=1e-9)
    assert wilson_interval(0, 10)[0] == 0.0
    # Larger n narrows interval at same accuracy.
    assert wilson_interval(90, 100)[1] - wilson_interval(90, 100)[0] < \
        wilson_interval(9, 10)[1] - wilson_interval(9, 10)[0]
    with pytest.raises(ValueError):
        wilson_interval(1, 0)
    with pytest.raises(ValueError):
        wilson_interval(1, 2, 0.5)


def test_ranking_by_lower_bound_not_raw_accuracy():
    # small: 9/10 (acc 0.9, low ~0.596); big: 85/100 (acc 0.85, low ~0.767).
    rows = [("small", True)] * 9 + [("small", False)] + \
           [("big", True)] * 85 + [("big", False)] * 15
    board = analyze(rows)["leaderboard"]
    assert [r["model"] for r in board] == ["big", "small"]
    assert board[0]["rank"] == 1 and board[1]["rank"] == 2
    assert board[0]["accuracy"] < board[1]["accuracy"]  # raw accuracy would flip it


def test_analyze_empty_and_bad_confidence():
    with pytest.raises(ValueError):
        analyze([])
    with pytest.raises(ValueError):
        analyze([("m", True)], 0.8)


def test_load_aliases_and_errors(tmp_path):
    path = tmp_path / "rows.jsonl"
    path.write_text('{"system": "a", "label": 1}\n{"name": "b", "passed": "false"}\n'
                    '{"correct": true}\n{"model": "c", "ok": "yes"}\n')
    assert load_jsonl(str(path)) == [("a", True), ("b", False), ("unknown", True), ("c", True)]
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"model": "a", "correct": "maybe"}\n')
    with pytest.raises(ValueError, match="line 1"):
        load_jsonl(str(bad))
    bad2 = tmp_path / "bad2.jsonl"
    bad2.write_text('{"model": "a"}\n')
    with pytest.raises(ValueError, match="line 1"):
        load_jsonl(str(bad2))


def test_generate_deterministic_and_ordered():
    rows = generate(200, 42)
    assert rows == generate(200, 42)
    assert len(rows) == 600
    rates = {m: sum(c for mm, c in rows if mm == m) / 200 for m in ("strong", "mid", "weak")}
    assert rates["strong"] > rates["mid"] > rates["weak"]
    with pytest.raises(ValueError):
        generate(0, 42)


def test_cli_json_plain_threshold_stdin_emit():
    stdin = '{"model": "a", "correct": true}\n' * 9 + '{"model": "a", "correct": false}\n'
    r = run_cli("--input", "-", "--json", stdin=stdin)
    assert r.returncode == 0
    assert json.loads(r.stdout)["leaderboard"][0]["n"] == 10
    r = run_cli("--input", "-", "--min-lower", "0.7", stdin=stdin)
    assert r.returncode == 2 and "#1 a:" in r.stdout
    r = run_cli("--input", "-", "--min-lower", "0.5", stdin=stdin)
    assert r.returncode == 0
    r = run_cli("--generate", "50", "--seed", "42", "--emit-jsonl")
    assert r.returncode == 0 and len(r.stdout.strip().splitlines()) == 150
    assert json.loads(r.stdout.splitlines()[0])["model"] == "strong"
    r = run_cli("--generate", "200", "--seed", "42", "--json")
    assert r.returncode == 0
    assert [e["model"] for e in json.loads(r.stdout)["leaderboard"]] == ["strong", "mid", "weak"]
    assert run_cli("--input", "/nonexistent.jsonl").returncode == 1
    assert main(["--input", "-", "--json"]) == 1  # stdin empty -> no records, via main()
