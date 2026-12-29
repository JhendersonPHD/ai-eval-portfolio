import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import mrr_recall_compare as mc  # noqa: E402

CLI = Path(__file__).parent / "mrr_recall_compare.py"


def run_cli(tmp_path, records, *extra, stdin=False):
    if stdin:
        data = "".join(json.dumps(r) + "\n" for r in records)
        return subprocess.run([sys.executable, str(CLI), "--input", "-", "--json", *extra],
                              input=data, capture_output=True, text=True)
    path = tmp_path / "runs.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return subprocess.run([sys.executable, str(CLI), "--input", str(path), "--json", *extra],
                          capture_output=True, text=True)


def rec(qid, a_ranked, a_gold, b_ranked, b_gold):
    return {"query_id": qid, "a": {"ranked": a_ranked, "gold": a_gold},
            "b": {"ranked": b_ranked, "gold": b_gold}}


def test_mrr_and_recall_at_k_units():
    assert mc.mrr_at_k(["x", "g1"], {"g1"}, 10) == pytest.approx(0.5)
    assert mc.mrr_at_k(["g1"], {"g1"}, 10) == pytest.approx(1.0)
    assert mc.mrr_at_k(["x"], {"g1"}, 10) == pytest.approx(0.0)
    assert mc.mrr_at_k(["x", "g1"], {"g1"}, 1) == pytest.approx(0.0)  # truncated
    assert mc.recall_at_k(["g1", "x", "g2"], {"g1", "g2", "g3"}, 2) == pytest.approx(1 / 3)
    assert mc.recall_at_k(["g1", "g2"], {"g1", "g2"}, 10) == pytest.approx(1.0)


def test_sign_test_exact_values():
    assert mc._sign_test_p(0, 0) == pytest.approx(1.0)
    assert mc._sign_test_p(5, 0) == pytest.approx(0.0625)  # 2 * 1/32
    assert mc._sign_test_p(3, 1) == pytest.approx(0.625)  # 2 * 5/16
    assert mc._sign_test_p(2, 2) == pytest.approx(1.0)


def test_analyze_paired_means_and_sign():
    records = [( "q1", (["x", "g"], {"g"}), (["g"], {"g"})),
               ("q2", (["g"], {"g"}), (["x"], {"g"}))]
    r = mc.analyze(records, 10)
    assert r["mean_mrr_a"] == pytest.approx(0.75) and r["mean_mrr_b"] == pytest.approx(0.5)
    assert r["mean_mrr_diff"] == pytest.approx(-0.25)
    assert r["sign_test"] == {"n_nonzero": 2, "n_positive": 1, "n_negative": 1, "p_value": 1.0}
    assert r["schema"] == "continuous/mrr-recall-compare/v1"


def test_cli_b_wins_all_queries(tmp_path):
    records = [rec(f"q{i}", ["x", "g"], ["g"], ["g"], ["g"]) for i in range(5)]
    proc = run_cli(tmp_path, records, "--alpha", "0.1", stdin=True)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert out["mean_mrr_diff"] == pytest.approx(0.5)
    assert out["sign_test"]["p_value"] == pytest.approx(0.0625)


def test_cli_exit_codes(tmp_path):
    records = [rec("q1", ["g"], ["g"], ["x", "g"], ["g"])]  # b worse
    assert run_cli(tmp_path, records, "--min-mrr-diff", "0.0", stdin=True).returncode == 2
    assert run_cli(tmp_path, records, "--min-mrr-diff", "-1.0", stdin=True).returncode == 0
    assert run_cli(tmp_path, records, "--alpha", "0.5", stdin=True).returncode == 2  # p=1.0


def test_cli_aliases_and_graded_gold(tmp_path):
    data = [{"id": 7, "a": {"rankings": ["x", "g"], "relevance": {"g": 2, "z": 0}},
             "b": {"results": ["g"], "relevance": {"g": 1}}}]
    proc = run_cli(tmp_path, data, stdin=True)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert out["per_query"][0]["a"]["mrr"] == pytest.approx(0.5)
    assert out["per_query"][0]["b"]["recall"] == pytest.approx(1.0)


def test_validation_errors(tmp_path):
    assert run_cli(tmp_path, [rec("q", ["g", "g"], ["g"], ["g"], ["g"])]).returncode == 1
    assert run_cli(tmp_path, [rec("q", ["g"], [], ["g"], ["g"])]).returncode == 1
    assert run_cli(tmp_path, [rec("q", ["g"], ["g"], ["g"], ["g"])], "--k", "0").returncode == 1
    assert run_cli(tmp_path, []).returncode == 1


def test_text_smoke(tmp_path):
    path = tmp_path / "runs.jsonl"
    path.write_text(json.dumps(rec("q", ["x", "g"], ["g"], ["g"], ["g"])) + "\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--input", str(path)], capture_output=True, text=True)
    assert proc.returncode == 0 and "mrr_diff=0.5000" in proc.stdout
