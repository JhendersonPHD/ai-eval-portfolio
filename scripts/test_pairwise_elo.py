import json, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from pairwise_elo import analyze, generate, main

ROWS_3_1 = [("A", "B", "a")] * 3 + [("A", "B", "b")]

def test_hand_computed_bt_3_to_1():
    r = analyze(ROWS_3_1)
    top, second = r["leaderboard"]
    assert top["model"] == "A" and second["model"] == "B"
    assert top["strength"] == pytest.approx(3 ** 0.5, rel=1e-6)
    assert top["elo"] == pytest.approx(1295.4248, abs=1e-3)
    assert second["elo"] == pytest.approx(1104.5752, abs=1e-3)
    assert top["win_rate"] == pytest.approx(0.75)

def test_all_ties_and_sequential_elo_hand():
    r = analyze([("A", "B", "tie")])
    assert [x["elo"] for x in r["leaderboard"]] == [1200.0, 1200.0]
    r1 = analyze([("A", "B", "a")], k=32.0)
    seq = {x["model"]: x["sequential_elo"] for x in r1["leaderboard"]}
    assert seq == {"A": 1216.0, "B": 1184.0}

def test_generate_ordering_and_determinism():
    assert generate(100, 42, "strong") == generate(100, 42, "strong")
    strong = analyze(generate(2000, 42, "strong"))["leaderboard"]
    assert strong[0]["model"] == "strong-model"
    weak = analyze(generate(2000, 42, "weak"))["leaderboard"]
    assert weak[0]["model"] == "weak-model"
    assert weak[-1]["model"] == "strong-model"

def test_cli_json_plain_threshold(tmp_path, capsys):
    p = tmp_path / "pairs.jsonl"
    p.write_text("\n".join(json.dumps({"a": a, "b": b, "winner": w}) for a, b, w in ROWS_3_1) + "\n")
    assert main([str(p), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "continuous/pairwise-elo/v1" and out["leaderboard"][0]["model"] == "A"
    assert main([str(p)]) == 0
    assert "A: elo=1295.42" in capsys.readouterr().out
    assert main([str(p), "--min-games", "5"]) == 2
    capsys.readouterr()
    assert main(["--generate", "200", "--mode", "strong"]) == 0
    capsys.readouterr()
    assert main(["--generate", "10", "--emit"]) == 0
    assert json.loads(capsys.readouterr().out.splitlines()[0])["winner"] in ("a", "b", "tie")
    assert main(["/nonexistent.jsonl"]) == 1
    with pytest.raises(ValueError, match="need >="):
        analyze([])
