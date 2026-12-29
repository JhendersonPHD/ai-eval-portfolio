import json, subprocess, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
import cost_recall as cli  # noqa: E402

# q1: gold g1 (100 tok, rank1) + g2 (300 tok, rank3). q2: gold g3 (200 tok, rank2).
QUERIES = [
    {"query_id": "q1", "ranked": [("g1", 100.0), ("d1", 100.0), ("g2", 300.0), ("d2", 100.0)], "gold": ["g1", "g2"]},
    {"query_id": "q2", "ranked": [("d3", 100.0), ("g3", 200.0)], "gold": ["g3"]},
]

def test_budget_table_hand_computed():
    r = cli.analyze(QUERIES, budgets=[0, 100, 300, 500], ks=[1, 2, 3])
    # budget 100: q1 hits g1 (1/2), q2 hits none -> 0.25. 300: q1 1/2, q2 1 -> 0.75.
    # 500: q1 all (1.0), q2 1 -> 1.0.
    assert [pt["recall"] for pt in r["budget_table"]] == pytest.approx([0.0, 0.25, 0.75, 1.0])
    assert r["recall_at_k"] == {"1": pytest.approx(0.25), "2": pytest.approx(0.75), "3": pytest.approx(1.0)}
    assert [pt["cost"] for pt in r["pareto_frontier"]] == [0, 100, 300, 500]
    assert r["knee"]["cost"] == 300  # largest normalized gain over chord


def test_frontier_drops_dominated_point():
    pts = [{"cost": 0, "recall": 0.0}, {"cost": 100, "recall": 0.5},
           {"cost": 200, "recall": 0.5}, {"cost": 300, "recall": 1.0}]
    assert [p["cost"] for p in cli._frontier(pts)] == [0, 100, 300]


def test_load_dict_ranked_and_parallel_tokens(tmp_path):
    data = tmp_path / "rows.jsonl"
    data.write_text('{"query_id": "q1", "ranked": [{"id": "g1", "tokens": 100}, {"doc_id": "d1", "cost": 50}], "gold": ["g1"]}\n'
                    '{"query_id": "q2", "ranked": ["g2", "d2"], "tokens": [10, 20], "gold": {"g2": 2}}\n', encoding="utf-8")
    qs = cli.load_jsonl(str(data))
    assert qs[0]["ranked"] == [("g1", 100.0), ("d1", 50.0)]
    assert qs[1]["gold"] == ["g2"]
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"query_id": "q", "ranked": [{"id": "g", "tokens": 1}], "gold": []}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="gold"):
        cli.load_jsonl(str(bad))


def test_generate_ordering_and_determinism():
    assert cli.generate(50, seed=42, mode="good") == cli.generate(50, seed=42, mode="good")
    good = cli.analyze(cli.generate(500, seed=42, mode="good"), budgets=[100, 500], ks=[1])
    flat = cli.analyze(cli.generate(500, seed=42, mode="flat"), budgets=[100, 500], ks=[1])
    assert good["budget_table"][1]["recall"] > flat["budget_table"][1]["recall"]
    assert good["recall_at_k"]["1"] > flat["recall_at_k"]["1"]


def test_cli_json_plain_selected_exit_code():
    data = Path(__file__).with_name("cost_recall_rows.jsonl")
    data.write_text("\n".join(json.dumps({"query_id": q["query_id"],
        "ranked": [{"id": d, "tokens": t} for d, t in q["ranked"]], "gold": q["gold"]}) for q in QUERIES),
        encoding="utf-8")
    try:
        j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data), "--json",
                            "--budgets", "100,500"], capture_output=True, text=True)
        assert j.returncode == 0 and json.loads(j.stdout)["budget_table"][1]["recall"] == 1.0
        plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data),
                                "--budgets", "100,500"], capture_output=True, text=True)
        assert plain.returncode == 0 and "cost=500:recall=1.0000" in plain.stdout
        sel = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data),
                              "--budgets", "100,500", "--max-cost", "100", "--min-recall", "0.5"],
                             capture_output=True, text=True)
        assert sel.returncode == 2  # best within 100 is recall 0.25
        gen = subprocess.run([sys.executable, str(Path(cli.__file__)), "--generate", "5", "--seed", "3",
                              "--mode", "good", "--emit-jsonl"], capture_output=True, text=True)
        assert gen.returncode == 0 and len(gen.stdout.strip().splitlines()) == 5
    finally:
        data.unlink(missing_ok=True)
