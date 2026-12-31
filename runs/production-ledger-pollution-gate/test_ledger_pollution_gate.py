"""Offline regression tests for CS 20:
Test-Suite Production-State & Append-Only Ledger Pollution Gate.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from eval_ledger_pollution_gate import evaluate, wilson_ci

RUN_DIR = Path(__file__).resolve().parent


def test_deterministic_reproduction(tmp_path):
    r1 = evaluate(tmp_path / "r1")
    r2 = evaluate(tmp_path / "r2")
    assert r1["raw_sha256"] == r2["raw_sha256"]
    committed = json.loads((RUN_DIR / "results.json").read_text(encoding="utf-8"))
    assert committed["raw_sha256"] == r1["raw_sha256"]
    assert (tmp_path / "r1" / "raw" / "approval_queue_isolation.jsonl").exists()
    assert (tmp_path / "r1" / "raw" / "ledger_retraction_replay.jsonl").exists()


def test_autouse_redirect_eliminates_live_queue_pollution(tmp_path):
    res = evaluate(tmp_path)
    qi = res["queue_isolation"]
    opt = qi["opt_in_fixture_isolation"]
    auto = qi["autouse_path_redirect_plus_cold_subprocess_byte_delta_gate"]
    assert opt["live_queue_pollutions"] == 36
    assert opt["live_bytes_leaked"] > 0
    assert auto["live_queue_pollutions"] == 0
    assert auto["live_bytes_leaked"] == 0
    assert auto["clean_isolation_rate"] == 1.0


def test_two_pass_occurrence_retraction_eliminates_ghost_errors(tmp_path):
    res = evaluate(tmp_path)
    rr = res["retraction_replay"]
    sp = rr["single_pass_tombstone_reader"]
    tp = rr["two_pass_occurrence_indexed_retraction"]
    assert sp["ghost_or_collision_errors"] == 40
    assert sp["exact_replay_accuracy"] == 0.6667
    assert tp["ghost_or_collision_errors"] == 0
    assert tp["exact_replay_accuracy"] == 1.0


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
    src = (RUN_DIR / "eval_ledger_pollution_gate.py").read_text(encoding="utf-8")
    assert banned.search(src) is None
    for forbidden in ("api_key", "Bearer ", "OPENROUTER_API_KEY", "urllib.request.urlopen"):
        assert forbidden not in src
    res = evaluate(tmp_path)
    assert banned.search(json.dumps(res)) is None
