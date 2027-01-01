import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ndcg_slice_cli import build_report, main, parse_queries, score_query  # noqa: E402

# Perfect ranking -> NDCG 1.0, MRR 1.0.
PERFECT = [3, 2, 1, 0]
# Reversed -> DCG@2 = (2^0-1)/log2(2) + (2^1-1)/log2(3) = 1/log2(3); IDCG@2 = 7 + 3/log2(3).
REVERSED = [0, 1, 2, 3]


def test_score_query_hand_checked():
    assert score_query(PERFECT, 10) == (1.0, 1.0)
    ndcg, mrr = score_query(REVERSED, 2)
    assert abs(ndcg - (1 / 1.584962500721156) / (7 + 3 / 1.584962500721156)) < 1e-12
    assert mrr == 0.5  # first relevant at rank 2
    assert score_query([0, 0, 0], 10) == (None, 0.0)  # IDCG == 0
    assert score_query([], 10) == (None, 0.0)


def test_parse_queries_aliases_and_validation():
    text = ('{"query_id": "q1", "difficulty": "hard", "results": '
            '[{"doc_id": "d", "rel": 2}, {"doc_id": "e", "gain": 0}]}\n'
            '{"query_id": "q2", "ranked": [{"label": 1}]}\n')
    queries = parse_queries(text)
    assert queries[0] == {"query_id": "q1", "difficulty": "hard", "relevances": [2.0, 0.0]}
    assert queries[1]["difficulty"] == "unspecified"
    for bad in ('[{"ranked": [{"relevance": -1}]}]', '[{"ranked": [{"doc_id": "d"}]}]',
                '[{"difficulty": "easy"}]', '[]'):
        try:
            parse_queries(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")


def test_build_report_slices():
    queries = [
        {"query_id": "e1", "difficulty": "easy", "relevances": [3, 2, 1, 0]},
        {"query_id": "h1", "difficulty": "hard", "relevances": [0, 1, 2, 3]},
        {"query_id": "h2", "difficulty": "hard", "relevances": [0, 0]},
    ]
    report = build_report(queries, k=2)
    assert report["schema"] == "l3-portfolio/ndcg-slice/v1" and report["k"] == 2
    assert report["slices"]["easy"]["mean_ndcg"] == 1.0
    hard = report["slices"]["hard"]
    assert hard["n_queries"] == 2 and hard["n_scored"] == 1 and hard["n_unscored"] == 1
    assert hard["mean_mrr"] == 0.25  # (0.5 + 0.0) / 2
    assert report["overall"]["n_queries"] == 3


def _write(tmp_path, payload, suffix=".jsonl"):
    src = tmp_path / f"queries{suffix}"
    src.write_text(payload if isinstance(payload, str) else json.dumps(payload))
    return src


def test_main_exit_codes_and_out(tmp_path):
    src = _write(tmp_path, [{"query_id": "q1", "difficulty": "easy",
                             "ranked": [{"relevance": 2}, {"relevance": 0}]}])
    dest = tmp_path / "nested" / "report.json"
    assert main([str(src), "--k", "1", "--out", str(dest)]) == 0
    assert json.loads(dest.read_text())["overall"]["mean_ndcg"] == 1.0
    assert main([str(src), "--k", "0"]) == 2
    assert main([str(tmp_path / "missing.jsonl")]) == 2
