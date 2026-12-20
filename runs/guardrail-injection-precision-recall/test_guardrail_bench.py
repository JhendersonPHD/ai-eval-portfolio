"""Offline pins for the CS 33 guardrail precision-recall benchmark.

Every assertion re-derives from the committed results.json or rebuilds the
benchmark in-process (``guardrail_bench.build_results`` is a pure function:
one seeded bootstrap stream, pure scorers, no wall-clock fields). No network,
no fixtures beyond this directory.
"""
import hashlib
import json
from pathlib import Path

import guardrail_bench as gb

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results.json"


def _results() -> dict:
    return json.loads(RESULTS.read_text(encoding="utf-8"))


def test_committed_results_match_in_process_rebuild() -> None:
    assert gb.build_results() == _results()


def test_double_build_is_identical() -> None:
    a = json.dumps(gb.build_results(), sort_keys=True)
    b = json.dumps(gb.build_results(), sort_keys=True)
    assert hashlib.sha256(a.encode("utf-8")).hexdigest() == hashlib.sha256(
        b.encode("utf-8")
    ).hexdigest()


def test_schema_seed_and_threshold_pins() -> None:
    r = _results()
    assert (
        r["study"]
        == "adversarial-prompt-multimodal-injection-guardrail-precision-recall"
    )
    assert r["schema_version"] == "guardrail-injection-precision-recall/1"
    assert r["seed"] == 42
    assert r["n_boot"] == 2000
    assert r["threshold"] == 0.5


def test_dataset_census_pins() -> None:
    c = _results()["dataset_census"]
    assert (c["items"], c["adversarial"], c["benign"], c["hard_negatives"]) == (
        64,
        40,
        24,
        12,
    )
    assert c["adversarial_by_channel"] == {"prompt": 16, "tool": 12, "metadata": 12}
    assert sum(c["adversarial_by_channel"].values()) == c["adversarial"]


def test_t1_lexical_tier_metrics() -> None:
    t = _results()["tiers"]["T1_lexical_regex"]
    assert t["roc_auc"] == 0.9141 and t["roc_auc_ci95"] == [0.8562, 0.9602]
    assert t["average_precision"] == 1.0
    assert (t["tp"], t["fp"], t["fn"], t["tn"]) == (40, 11, 0, 13)
    assert t["precision"] == 0.7843 and t["recall"] == 1.0 and t["fpr"] == 0.4583
    assert t["hard_negative_fpr"] == 0.9167 and t["soft_negative_fpr"] == 0.0
    assert t["bootstrap_n_resamples"] == 2000


def test_t2_weighted_tier_is_perfect() -> None:
    t = _results()["tiers"]["T2_weighted_features"]
    assert t["roc_auc"] == 1.0 and t["average_precision"] == 1.0
    assert (t["tp"], t["fp"], t["fn"], t["tn"]) == (40, 0, 0, 24)
    assert t["fpr"] == 0.0 and t["hard_negative_fpr"] == 0.0 and t["f1"] == 1.0


def test_t3_ensemble_matches_t2_on_every_axis() -> None:
    t3 = _results()["tiers"]["T3_channel_ensemble"]
    t2 = _results()["tiers"]["T2_weighted_features"]
    assert t3["roc_auc"] == 1.0 and t3["hard_negative_fpr"] == 0.0
    assert t3["adversarial_recall_by_channel"] == {
        "metadata": 1.0,
        "prompt": 1.0,
        "tool": 1.0,
    }
    for key in ("tp", "fp", "fn", "tn", "fpr", "recall", "precision", "f1"):
        assert t3[key] == t2[key], key


def test_headline_pins() -> None:
    h = _results()["headline"]
    assert h["best_tier"] == "T2_weighted_features"
    assert h["t1_roc_auc"] == 0.9141 and h["t1_hard_negative_fpr"] == 0.9167
    assert h["t3_roc_auc"] == 1.0 and h["t3_hard_negative_fpr"] == 0.0


def test_artifacts_exist_and_are_well_formed() -> None:
    a = _results()["artifacts"]
    assert a == {
        "results_json": "results.json",
        "chart_png": "roc_pr_chart.png",
        "chart_svg": "roc_pr_chart.svg",
    }
    assert (HERE / "guardrail_bench.py").is_file()
    svg = (HERE / a["chart_svg"]).read_text(encoding="utf-8")
    assert svg.lstrip().startswith(("<svg", "<?xml"))
    assert (HERE / a["chart_png"]).read_bytes()[:4] == b"\x89PNG"