import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ndcg_synth as cli  # noqa: E402


def test_perfect_mode_is_ideal():
    r = cli.evaluate(cli.generate(30, 20, 42, "perfect"), k=10)
    assert r["mean_ndcg"] == 1.0 and r["mean_mrr"] == 1.0


def test_inverted_worse_than_perfect_same_seed():
    assert (cli.evaluate(cli.generate(30, 20, 42, "inverted"), k=10)["mean_ndcg"]
            < cli.evaluate(cli.generate(30, 20, 42, "perfect"), k=10)["mean_ndcg"])


def test_generate_deterministic_and_valid():
    a = cli.generate(10, 10, 7, "noisy")
    assert a == cli.generate(10, 10, 7, "noisy")
    for qid, ranked, rel in a:
        assert len(ranked) == len(set(ranked)) == 10
        assert rel and all(0 < v <= 3 for v in rel.values())
    for bad in (lambda: cli.generate(0, 10, 1, "perfect"),
                lambda: cli.generate(5, 1, 1, "perfect"),
                lambda: cli.generate(5, 10, 1, "nope")):
        try:
            bad()
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")


def test_evaluate_hand_computed():
    # ranked [a,b], relevance a=1,b=3: DCG@2 = 1 + 7/log2(3); ideal = 7 + 1/log2(3)
    # MRR = 1 (first doc relevant)
    r = cli.evaluate([("q1", ["a", "b"], {"a": 1.0, "b": 3.0})], k=2)
    import math
    expected = (1 + 7 / math.log2(3)) / (7 + 1 / math.log2(3))
    assert abs(r["mean_ndcg"] - expected) < 1e-12 and r["mean_mrr"] == 1.0


def test_cli_json_emit_and_bad(tmp_path):
    out = tmp_path / "rows.jsonl"
    j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--mode", "perfect",
                        "--queries", "5", "--seed", "1", "--emit-jsonl", str(out), "--json"],
                       capture_output=True, text=True)
    assert j.returncode == 0
    payload = json.loads(j.stdout)
    assert payload["schema"] == "continuous/ndcg-synth/v1" and payload["mean_ndcg"] == 1.0
    assert len(out.read_text().splitlines()) == 5
    plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--queries", "3"], capture_output=True, text=True)
    assert plain.returncode == 0 and "mean_ndcg:" in plain.stdout
    bad = subprocess.run([sys.executable, str(Path(cli.__file__)), "--queries", "0"], capture_output=True, text=True)
    assert bad.returncode == 1
