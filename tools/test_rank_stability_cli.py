import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from rank_stability_cli import build_report, kendall_tau_b, main, parse_records, rank_items  # noqa: E402

RECORDS = ([("a", 0.9)] * 5 + [("b", 0.7)] * 5 + [("c", 0.5)] * 5 + [("d", 0.3)] * 5)


def test_tau_b_and_ranking():
    ranks = rank_items({"a": 0.9, "b": 0.7, "c": 0.5, "d": 0.3})
    assert ranks == {"a": 1.0, "b": 2.0, "c": 3.0, "d": 4.0}
    assert kendall_tau_b(ranks, dict(ranks)) == 1.0
    reversed_ranks = {"a": 4.0, "b": 3.0, "c": 2.0, "d": 1.0}
    assert kendall_tau_b(ranks, reversed_ranks) == -1.0
    # Tied means share the average rank.
    assert rank_items({"a": 0.5, "b": 0.5, "c": 0.1}) == {"a": 1.5, "b": 1.5, "c": 3.0}


def test_bootstrap_stability_for_separated_scores():
    report = build_report(RECORDS, resamples=50, seed=42)
    assert report["tau_mean"] == 1.0 and report["tau_fraction_ge_0_9"] == 1.0
    assert [r["item"] for r in report["items"]] == ["a", "b", "c", "d"]
    assert report["items"][0]["top_k_probability"] == 1.0
    assert report["items"][0]["rank_ci_low"] == 1.0 and report["items"][0]["rank_ci_high"] == 1.0


def test_parse_aliases_and_validation():
    assert parse_records('[{"name": "a", "value": 0.5}, {"id": "b", "rating": 0.4}]') == [("a", 0.5), ("b", 0.4)]
    for bad in ('[{"item": "a", "score": 0.5}]', '[{"item": "a", "score": "high"}, {"item": "b", "score": 0.1}]', ""):
        try:
            parse_records(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad!r}")


def test_main_out_and_exit_codes(tmp_path):
    here = Path(__file__).parent
    dest = tmp_path / "nested" / "report.json"
    assert main([str(here / "rank_stability_example.jsonl"), "--resamples", "20",
                 "--out", str(dest)]) == 0
    report = json.loads(dest.read_text())
    assert report["n"] == 40 and report["items"][0]["item"] == "model-a"
    assert report["items"][-1]["item"] == "model-c"
    assert main([str(tmp_path / "missing.jsonl")]) == 2
