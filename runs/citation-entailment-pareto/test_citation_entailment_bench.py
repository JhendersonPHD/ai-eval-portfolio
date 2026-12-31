"""Offline pins for the CS 34 citation-entailment Pareto benchmark.

Every assertion re-derives from the committed results.json or rebuilds the
benchmark in-process (``citation_entailment_bench.build_results`` is a pure
function over the committed fixture snapshot: no RNG, no wall-clock fields).
No network, no fixtures beyond this directory.
"""
import hashlib
import json
from pathlib import Path

import citation_entailment_bench as ceb

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results.json"


def _results() -> dict:
    return json.loads(RESULTS.read_text(encoding="utf-8"))


def test_committed_results_match_in_process_rebuild() -> None:
    assert ceb.build_results() == _results()


def test_double_build_is_identical() -> None:
    a = json.dumps(ceb.build_results(), sort_keys=True)
    b = json.dumps(ceb.build_results(), sort_keys=True)
    assert hashlib.sha256(a.encode("utf-8")).hexdigest() == hashlib.sha256(
        b.encode("utf-8")).hexdigest()


def test_schema_and_census() -> None:
    r = _results()
    assert r["schema_version"] == "citation-entailment-pareto/1"
    assert r["study"] == "citation-entailment-pareto"
    c = r["dataset_census"]
    assert c["queries"] == 4 and c["passages"] == 32
    assert c["claims"] == 24 and c["gold_claims"] == 16 and c["planted_claims"] == 8
    assert c["queries_by_channel"] == {"ai": 3, "web": 1}
    assert r["thresholds"] == {"cite_min": 0.30, "entail_min": 0.999}
    for qid, q in r["queries"].items():
        assert len(q["passages"]) == 8, qid
        assert all({"rank", "title", "url", "snippet"} <= set(p) for p in q["passages"])


def test_gold_claims_are_verbatim_entailed() -> None:
    for claim in ceb.CLAIMS:
        if claim["kind"] != "gold":
            continue
        passage = ceb.PASSAGES[claim["query"]][claim["support"]]
        assert ceb.coverage(claim["text"], passage) == 1.0, claim["id"]


def test_planted_claims_are_never_entailed() -> None:
    for claim in ceb.CLAIMS:
        if claim["kind"] != "planted":
            continue
        best = max(ceb.coverage(claim["text"], p) for p in ceb.PASSAGES[claim["query"]])
        assert best < ceb.ENTAIL_MIN, (claim["id"], best)


def test_q3_is_the_only_strict_query_at_max_depth() -> None:
    r = _results()
    d8 = r["depths"][-1]
    assert d8["depth"] == 8 and d8["strict_queries"] == 1
    strict = {qid: d8["per_query"][qid]["strict"] for qid in ceb.QUERY_IDS}
    assert strict == {"q1": False, "q2": False, "q3": True, "q4": False}
    q3 = d8["per_query"]["q3"]
    assert q3["gold_entailed"] == 4 and q3["planted_cited"] == 0


def test_citation_tie_resolves_to_lowest_rank() -> None:
    claim = {"id": "tie", "query": "q1", "kind": "planted", "support": None,
             "text": "alpha beta gamma"}
    passages = [
        {"title": "alpha beta gamma epsilon", "snippet": ""},
        {"title": "alpha beta gamma", "snippet": ""},
    ]
    rank, cov = ceb.best_citation(claim, passages)
    assert rank == 0 and cov == 1.0


def test_recall_monotone_and_hallucination_floor() -> None:
    depths = _results()["depths"]
    recalls = [d["recall"] for d in depths]
    assert recalls == sorted(recalls)
    assert depths[0]["recall"] == 0.125 and depths[-1]["recall"] == 1.0
    assert depths[0]["hallucination_rate"] == round(22 / 24, 4)
    assert depths[-1]["hallucination_rate"] == round(8 / 24, 4)


def test_accuracy_formula_and_pareto_frontier() -> None:
    r = _results()
    depths = r["depths"]
    for d in depths:
        assert d["accuracy"] == round(d["recall"] - d["planted_cited"] / 8.0, 4)
        assert d["precision"] == (round(d["entailed_cited"] / d["cited"], 4)
                                  if d["cited"] else 0.0)
    frontier = r["headline"]["pareto_frontier_depths"]
    dominated = r["headline"]["dominated_depths"]
    assert frontier == [1, 5, 6, 7, 8] and dominated == [2, 3, 4]
    by_depth = {d["depth"]: d for d in depths}
    for dd in dominated:
        pt = by_depth[dd]
        assert any(by_depth[f]["accuracy"] >= pt["accuracy"]
                   and by_depth[f]["latency_ms"] <= pt["latency_ms"]
                   and (by_depth[f]["accuracy"] > pt["accuracy"]
                        or by_depth[f]["latency_ms"] < pt["latency_ms"])
                   for f in frontier), dd


def test_cost_model_aggregates() -> None:
    r = _results()
    cm = r["cost_model"]
    for d in r["depths"]:
        lat = sum(d["per_query"][q]["latency_ms"] for q in ceb.QUERY_IDS)
        assert round(lat, 4) == d["latency_ms"]
        for q in ceb.QUERY_IDS:
            pq = d["per_query"][q]
            expect = (cm["ret_base_ms"] + d["depth"] * cm["ret_per_passage_ms"]
                      + cm["ttft_ms"]
                      + (cm["comp_base"] + pq["cited"] * cm["comp_per_cited"])
                      * cm["tpot_ms"])
            assert round(expect, 4) == pq["latency_ms"], (d["depth"], q)
        assert d["total_tokens"] == d["prompt_tokens"] + d["completion_tokens"]
    lats = [d["latency_ms"] for d in r["depths"]]
    toks = [d["total_tokens"] for d in r["depths"]]
    assert lats == sorted(lats) and toks == sorted(toks)
