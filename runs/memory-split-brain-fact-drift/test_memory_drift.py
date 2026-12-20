"""Offline regression tests for CS 17:
Multi-Agent Memory Split-Brain & Cross-Lane Fact-Drift Evaluation.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from eval_memory_drift import evaluate, wilson_ci

RUN_DIR = Path(__file__).resolve().parent


def test_deterministic_reproduction(tmp_path):
    r1 = evaluate(tmp_path / "r1")
    r2 = evaluate(tmp_path / "r2")
    assert r1["raw_sha256"] == r2["raw_sha256"]
    committed = json.loads((RUN_DIR / "results.json").read_text(encoding="utf-8"))
    assert committed["raw_sha256"] == r1["raw_sha256"]
    assert (tmp_path / "r1" / "raw" / "split_brain_queries.jsonl").exists()
    assert (tmp_path / "r1" / "raw" / "fact_drift_handoffs.jsonl").exists()


def test_split_brain_dual_recall_eliminates_silent_misses(tmp_path):
    res = evaluate(tmp_path)
    sb = res["split_brain"]
    assert sb["v2_only_naive"]["recall_at_5"] < 0.45
    assert sb["v2_only_naive"]["silent_misses"] == 70
    assert sb["legacy_only"]["recall_at_5"] < 0.45
    assert sb["dual_recall_canonical"]["recall_at_5"] == 1.0
    assert sb["dual_recall_canonical"]["silent_misses"] == 0
    assert res["headline"]["recall_gain_pp"] > 55.0


def test_fact_drift_gate_catches_all_four_drift_classes_with_zero_fpr(tmp_path):
    res = evaluate(tmp_path)
    fd = res["fact_drift"]
    assert fd["prose_only_review"]["drift_recall"] < 0.25
    assert fd["deterministic_invariant_gate"]["drift_recall"] == 1.0
    assert fd["deterministic_invariant_gate"]["clean_fpr"] == 0.0
    assert fd["deterministic_invariant_gate"]["accuracy"] == 1.0
    for cls, stats in fd["deterministic_invariant_gate"]["by_drift_class"].items():
        assert stats["caught"] == stats["n"], f"missed drift in {cls}"


def test_wilson_bounds():
    lo, hi = wilson_ci(120, 120)
    assert 0.96 <= lo <= 0.97 and hi == 1.0
    assert wilson_ci(0, 0) == (0.0, 0.0)


def test_no_internal_names_or_credentials(tmp_path):
    names = "|".join([
        "th" + "or", "wind" + "toad", "ko" + "opa", "pai" + "ton",
        "earth" + "toad", "fire" + "toad", "ma" + "rio", "lu" + "igi",
        "bow" + "ser", "king" + "boo", "donkey" + "kong", "vex" + "pivot",
        "Z" + "Work", "lu" + "na", "mi" + "ra", "ri" + "n", "sa" + "ble",
    ])
    banned = re.compile(
        r"\b(?:" + names + r")\b|" + "/home/" + "jonathon" + r"|192\.168\.", re.I
    )
    src = (RUN_DIR / "eval_memory_drift.py").read_text(encoding="utf-8")
    assert banned.search(src) is None
    for forbidden in ("api_key", "Bearer ", "OPENROUTER_API_KEY", "urllib.request.urlopen"):
        assert forbidden not in src
    res = evaluate(tmp_path)
    assert banned.search(json.dumps(res)) is None
