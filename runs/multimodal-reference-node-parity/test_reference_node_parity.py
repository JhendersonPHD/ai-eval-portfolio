"""Offline regression tests for CS 18:
Multimodal Reference-Sheet Purity & Distributed Node-Parity Gate.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from eval_reference_node_parity import evaluate, wilson_ci

RUN_DIR = Path(__file__).resolve().parent


def test_deterministic_reproduction(tmp_path):
    r1 = evaluate(tmp_path / "r1")
    r2 = evaluate(tmp_path / "r2")
    assert r1["raw_sha256"] == r2["raw_sha256"]
    committed = json.loads((RUN_DIR / "results.json").read_text(encoding="utf-8"))
    assert committed["raw_sha256"] == r1["raw_sha256"]
    assert (tmp_path / "r1" / "raw" / "reference_sheet_purity.jsonl").exists()
    assert (tmp_path / "r1" / "raw" / "node_parity_dispatch.jsonl").exists()


def test_reference_purity_gate_catches_all_contamination_classes(tmp_path):
    res = evaluate(tmp_path)
    rp = res["reference_purity"]
    assert rp["naive_single_centroid"]["contamination_recall"] <= 0.30
    assert rp["per_panel_alias_aware_embedding_gate"]["contamination_recall"] == 1.0
    assert rp["per_panel_alias_aware_embedding_gate"]["pure_fpr"] == 0.0
    assert rp["per_panel_alias_aware_embedding_gate"]["accuracy"] == 1.0
    for cls, stats in rp["per_panel_alias_aware_embedding_gate"]["by_contamination_class"].items():
        assert stats["caught"] == stats["n"], f"missed contamination in {cls}"


def test_node_parity_preflight_eliminates_silent_corruptions(tmp_path):
    res = evaluate(tmp_path)
    np = res["node_parity"]
    assert np["blind_round_robin_dispatch"]["silent_corruptions"] == 50
    assert np["blind_round_robin_dispatch"]["silent_corruption_rate"] > 0.40
    assert np["preflight_object_info_and_hash_parity_gate"]["silent_corruptions"] == 0
    assert np["preflight_object_info_and_hash_parity_gate"]["clean_yield"] == 1.0


def test_wilson_bounds():
    lo, hi = wilson_ci(120, 120)
    assert 0.96 <= lo <= 0.97 and hi == 1.0
    assert wilson_ci(0, 0) == (0.0, 0.0)


def test_strict_enterprise_sfw_and_no_credentials(tmp_path):
    names = "|".join([
        "th" + "or", "wind" + "toad", "ko" + "opa", "pai" + "ton",
        "earth" + "toad", "fire" + "toad", "ma" + "rio", "lu" + "igi",
        "bow" + "ser", "king" + "boo", "donkey" + "kong", "vex" + "pivot",
        "Z" + "Work", "lu" + "na", "mi" + "ra", "ri" + "n", "sa" + "ble",
    ])
    banned = re.compile(
        r"\b(?:" + names + r")\b|" + "/home/" + "jonathon" + r"|192\.168\.", re.I
    )
    src = (RUN_DIR / "eval_reference_node_parity.py").read_text(encoding="utf-8")
    assert banned.search(src) is None
    for forbidden in ("api_key", "Bearer ", "OPENROUTER_API_KEY", "urllib.request.urlopen"):
        assert forbidden not in src
    res = evaluate(tmp_path)
    assert banned.search(json.dumps(res)) is None
