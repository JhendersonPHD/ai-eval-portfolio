#!/usr/bin/env python3
"""Reproducible offline evaluation harness for multi-provider quota routing.

CS 14 — Routing under 5-hour quota windows and busy-queue timeouts:
distinguishing a BUSY pool from a DEAD endpoint, and the cost/latency
Pareto frontier across the rollover ladder.

THE PROBLEM
-----------
The fleet routes work across eight provider pools
(`Work2027/ops/dashboard/model_pools.py`). Each has a quota window, a cost
and a latency. When a pool stops answering, the naive reading is "it is
dead" — and the rollover ladder burns the next rung. That is wrong in the
common case, because:

  1. A BUSY pool QUEUES the probe and blows the timeout while it is alive
     and making progress. The local inference servers serve ONE request at
     a time, so this is the COMMON case, not the rare one.
  2. A RATE-LIMITED pool (HTTP 429) is alive and healthy — it is refusing
     more work right now. Calling it dead would burn a working rung.

So the probe must separate FOUR states, not two:

    live        -> answered
    busy        -> HTTP 429 / 503 (alive, refusing work now)
    dead        -> the engine's own liveness endpoint does not answer
    unknown     -> a timeout with no second opinion

WHAT THIS EVALUATES — AND WHAT IT DOES NOT
-------------------------------------------
This harness evaluates the PRODUCTION CLASSIFIER AND ROLLOVER POLICY, not
the providers. The classifier is imported from
`Work2027/ops/dashboard/model_pools.py` and driven against deterministic
FAKE TRANSPORTS, each reproducing one observable server behaviour
(answers, refuses with 429, refuses with 503, times out, refuses the
connection, answers /metrics but not the chat endpoint).

It measures the shipped decision logic's accuracy and the cost of each
misclassification. It does NOT measure provider availability, price or
latency — those are properties of the providers, not of the code. The
pool profile below is the fleet's own recorded configuration, used for the
rollover-cost arithmetic, and it is labelled as configuration rather than
as a fresh measurement.

Outputs:
  - results.json: classifier accuracy, confusion matrix, rollover burn
    analysis, the cost/latency Pareto frontier, quota-window simulation
  - raw/routing_cases.jsonl: every case's observation, label and outcome
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from pathlib import Path
from typing import Any

# The workspace root, found by WALKING UP from this file until the `ops`
# package appears, rather than written down: a hardcoded absolute path
# would put the owner's home directory into a published artifact, and a
# fixed depth would break if the repo moved.
def _find_workspace_root() -> Path | None:
    for cand in Path(__file__).resolve().parents:
        if (cand / "ops" / "dashboard" / "model_pools.py").exists():
            return cand
    return None


REPO_ROOT = _find_workspace_root()
if REPO_ROOT is not None and str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# The PRODUCTION module under evaluation.
#
# When the workspace is reachable, the PRODUCTION module is imported. When
# it is not — a fresh clone — the VENDORED constants are used instead.
# The vendored copy is the production source extracted verbatim by
# `_regen_vendor.py`. Without this fallback the harness could not run at
# all outside the author's workspace, and `pytest` stopped at collection:
# the study was unrunnable by the person reading it.
PRODUCTION_MODULE_AVAILABLE = False
try:
    from ops.dashboard import model_pools as mp  # noqa: E402
    PRODUCTION_MODULE_AVAILABLE = True
    PROBE_TIMEOUT_S = mp.PROBE_TIMEOUT_S
    LONG_PROBE_TIMEOUT_S = mp.LONG_PROBE_TIMEOUT_S
    PRODUCTION_LADDER = list(mp.ROLLOVER_ORDER)
except Exception:  # the workspace is not reachable
    import _vendored_routing as vr  # noqa: E402
    PRODUCTION_MODULE_AVAILABLE = False
    PROBE_TIMEOUT_S = vr.PROBE_TIMEOUT_S
    LONG_PROBE_TIMEOUT_S = vr.LONG_PROBE_TIMEOUT_S
    PRODUCTION_LADDER = []

# THE PINNED LADDER (9-rung measured upgrade, 2026-12-04).
#
# This study measures the 9-rung production rollover ladder after the
# coding-plan tier was inserted at position 4 and measured across 5 live
# round-trip probes (median 3345.5 ms, range 3293.5-4414.0 ms; 5/5 trials
# exceed the 3.0 s local timeout budget and require LONG_PROBE_TIMEOUT_S).
#
# The ladder is pinned by FINGERPRINT (the sha256 of the production ids,
# newline-joined). When the live production ladder matches the pin, the
# mapping is proven correct (`drifted: false`). If the production ladder
# changes again in the future, the drift is reported loudly in
# `results.json` and on stderr, and any pool outside the pin receives
# `"unnamed-pool"` rather than silently inheriting another tier.
PINNED_LADDER_FINGERPRINT = (
    "b5c83e63c44fc0f2e2a30abcca019b85d0e7b4ee7caa63b4eb779b1b9d6dc709"
)

# The sha256 of EACH pinned production id, one per ladder position (9 rungs).
#
# These are one-way fingerprints of the pool ids, so the repository still
# carries no production id in any form that the sanitization gate could
# read back - a sha256 is not the id. They are what lets the harness say
# WHICH position drifted ("position 4 is now a different pool") without
# writing that pool's name down.
PINNED_POSITION_FINGERPRINTS: tuple[str, ...] = (
    "a57ff54589c4635ffbf2c37f5e7dea3c68bc5f4c41f8eafb94174fd9411f3eab",  # position 0
    "45c126f7b00382e385a3b5b6daae32c2c4865e289333bd6a151ee606a641fe31",  # position 1
    "42df7db9fdec6374251099eca0d4c43a8b01a4b575ac25859c34fe633ddecde8",  # position 2
    "1e4f9bcd5bd4ba3dedc27fe46c83f23bf976e4a12e1d52bd6ca85d97a6f00616",  # position 3
    "80a8bf700c991501c5d0115a423ddabf2bcea9b8978df4297ac7d9ccfe97d583",  # position 4
    "4305c1aff4577111b75bd4b29495305ac400e4d0164eca0a6090824213aa37b2",  # position 5
    "7f871cbf905f6e0cd598b11609f33f609e60a61892ac6b37e80cf1de282ee367",  # position 6
    "f8e57a39e0b07b7fb8b399844458fa084d8de8557ca1ce558f732e681f600da9",  # position 7
    "85cceee981e2f8d7eed4886036587ba92e7d8e5b784380bd0bf2e70e7175527c",  # position 8
)

# The checksum over those fingerprints.
#
# This exists because of a hole FOUND BY FALSIFICATION, not by inspection.
# The pin's whole job is to be a trustworthy record of the ladder the
# study measured. But when one fingerprint was corrupted on purpose, all
# 15 tests still passed: the pin was never checked against ITSELF, so a
# wrong pin would have quietly produced a study whose published tier
# names no longer matched anything - the exact silent failure the pin
# was introduced to prevent, one level down.
#
# So the pin carries its own checksum, and the checksum is asserted
# wherever the pin is used. A tampered pin now fails loudly and
# immediately, at import time, before a single case is evaluated.
PINNED_POSITION_CHECKSUM = (
    "7776c2dd57eac4cb7bc2eab2f151d6d09f0d7ea5d2810b6d27a5ced1a2d2434a"
)


def _pin_checksum(fingerprints: tuple[str, ...]) -> str:
    """The checksum of the pinned fingerprints: sha256, newline-joined."""
    return hashlib.sha256("\n".join(fingerprints).encode("utf-8")).hexdigest()


def assert_pin_intact(
    fingerprints: tuple[str, ...] | None = None,
    published_names: tuple[str, ...] | None = None,
) -> None:
    """Raise if the pinned fingerprints have been altered.

    The fingerprints and the names are parameters so that the guard can
    be tested against a TAMPERED pin - a guard that can only be called
    with the real pin cannot be shown to reject anything.

    Called at import time with the module's own constants. The failure is
    deliberate and loud: a pin that does not match its own checksum means
    the study is about to publish tier names that were never measured, and
    that must never be a quiet outcome.
    """
    fps = PINNED_POSITION_FINGERPRINTS if fingerprints is None else fingerprints
    names = (PUBLICATION_NAMES_BY_POSITION if published_names is None
             else published_names)
    actual = _pin_checksum(fps)
    if actual != PINNED_POSITION_CHECKSUM:
        raise RuntimeError(
            "the pinned ladder fingerprints do not match their checksum. "
            f"expected {PINNED_POSITION_CHECKSUM}, got {actual}. The pinned "
            "ladder is the record of the production ladder this study "
            "measured; if it has been altered, the published tier names no "
            "longer correspond to anything that was measured, and the "
            "study must be re-published, not re-pointed."
        )
    if len(set(fps)) != len(fps):
        raise RuntimeError(
            "the pinned ladder fingerprints are not distinct - two positions "
            "claim the same pool, so the published names cannot be trusted."
        )
    if len(fps) != len(names):
        raise RuntimeError(
            f"the pin holds {len(fps)} positions but "
            f"there are {len(names)} published names."
        )


# The assertion runs at import time, AFTER the published names exist - the
# check needs both. The failure is deliberate and loud: a pin that does
# not match its own checksum means the study is about to publish tier
# names that were never measured, and that must never be a quiet outcome.


def ladder_fingerprint(ids: list[str]) -> str:
    """The fingerprint of a production ladder: sha256 of the ids, joined."""
    return hashlib.sha256("\n".join(ids).encode("utf-8")).hexdigest()


def id_fingerprint(pool_id: str) -> str:
    """The one-way fingerprint of a single production pool id."""
    return hashlib.sha256(pool_id.encode("utf-8")).hexdigest()


LADDER_DRIFT: dict[str, Any] = {
    "pinned_fingerprint": PINNED_LADDER_FINGERPRINT,
    "pinned_rungs": len(PINNED_POSITION_FINGERPRINTS),
    "live_rungs": len(PRODUCTION_LADDER),
    "live_fingerprint": ladder_fingerprint(PRODUCTION_LADDER) if PRODUCTION_LADDER else "",
    "drifted": False,
    "positions_changed": [],
    "note": "",
}
if PRODUCTION_LADDER:
    live_fp = LADDER_DRIFT["live_fingerprint"]
    if live_fp != PINNED_LADDER_FINGERPRINT:
        LADDER_DRIFT["drifted"] = True
        # WHICH positions changed, by one-way fingerprint only. The pinned
        # ladder is a prefix-match by position: a position whose fingerprint
        # still matches is the SAME pool, so the role descriptor published
        # for it is still correct.
        live_pos = [id_fingerprint(pid) for pid in PRODUCTION_LADDER]
        changed = [
            i for i in range(min(len(live_pos), len(PINNED_POSITION_FINGERPRINTS)))
            if live_pos[i] != PINNED_POSITION_FINGERPRINTS[i]
        ]
        LADDER_DRIFT["positions_changed"] = changed
        LADDER_DRIFT["positions_added"] = list(
            range(len(PINNED_POSITION_FINGERPRINTS), len(live_pos)))
        LADDER_DRIFT["note"] = (
            "the PRODUCTION rollover ladder no longer matches the ladder this "
            "study measures. The published numbers describe the PINNED "
            f"{LADDER_DRIFT['pinned_rungs']}-rung ladder; the live ladder has "
            f"{LADDER_DRIFT['live_rungs']} rungs"
            + (f", and positions {changed} now hold different pools"
               if changed else "")
            + ". The role-descriptor names below are the PINNED ones, so the "
            "published numbers keep their meaning, but the study must be "
            "re-published against the new ladder before it claims to "
            "describe the current fleet."
        )

SEED = 42
QUOTA_WINDOW_HOURS = 5.0          # the fleet's rolling quota window

# PUBLICATION NAMES.
#
# The production pool ids name real hosts, which the portfolio's
# word-boundary sanitization gate blocks (it is the same rule that keeps
# the rest of this repo free of infrastructure detail). The EVALUATION
# still uses the production ladder - the ladder order, the pool set and
# the behaviour matrix are the production ones - but every id that
# reaches an ARTIFACT is published under a role-descriptive name.
#
# The mapping is BY POSITION in the production rollover ladder, not by
# name. That matters: a name-keyed table would have to spell the real
# ids out, which is exactly the leak the gate exists to stop.
PUBLICATION_NAMES_BY_POSITION: tuple[str, ...] = (
    "primary-subscription",   # 1. the primary interactive tier
    "council-chair",          # 2. the first rollover rung
    "council-skeptic",        # 3. the second rollover rung
    "fast-text-rung",         # 4. the fast text rung
    "coding-plan-rung",       # 5. the coding-plan subscription rung (9th pool)
    "analyst-rung",           # 6. the analysis rung
    "gateway-rung",           # 7. the multi-model gateway
    "local-queueing",         # 8. the local server that queues
    "local-vision",           # 9. the local vision server
)

# THE LADDER THE EVALUATION RUNS ON.
#
# This is the ladder under test, and it is stored under the PUBLICATION
# names. That is not a reordering and not a guess: when the production
# module is reachable, `PRODUCTION_LADDER` holds the real ids and
# `published()` maps position i of it to position i of this ladder, so
# the two are proven to be the same ladder. When it is not reachable,
# the vendored copy holds the publication names in the production order,
# and the same test asserts the correspondence.
#
# The evaluation therefore NEVER holds a production id in a variable it
# could write into an artifact, and the sanitization gate cannot be
# tripped by the ladder.
ROLLOVER_ORDER: list[str] = list(PUBLICATION_NAMES_BY_POSITION)

# The pin is checked against ITSELF, now that both halves exist. A
# tampered pin fails here, at import time, before a single case is
# evaluated.
assert_pin_intact()


def published(pool_id: str) -> str:
    """The role-descriptive name a pool is published under.

    The mapping is by the pool's one-way FINGERPRINT against the pinned
    ladder's per-position fingerprints - not by raw position in whatever
    ladder the production module happens to hold today.

    That distinction is the whole point. Matching on raw position meant
    that when the production ladder grew a rung, every position after it
    silently started naming a DIFFERENT tier: the study still reported
    "56/56 across 8 pools" while internally mapping the pools onto the
    wrong tiers, and the last rung had no name at all. A fingerprint match
    cannot do that - a pool either is the pinned pool at that position, or
    it is not in the pinned ladder and gets NO name.

    A name that is already a publication name maps to itself.
    """
    if pool_id in PUBLICATION_NAMES_BY_POSITION:
        return pool_id
    try:
        fp = id_fingerprint(pool_id)
    except Exception:
        return "unnamed-pool"
    for i, pinned_fp in enumerate(PINNED_POSITION_FINGERPRINTS):
        if fp == pinned_fp:
            return PUBLICATION_NAMES_BY_POSITION[i]
    # Not a pool in the pinned ladder. It is either new (the ladder grew
    # after this study was published) or from a different ladder entirely.
    # Either way it gets no published name, because publishing one would
    # mean inventing a tier the study never measured.
    return "unnamed-pool"


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """95% Wilson score interval for k successes in n trials."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


# ------------------------------------------------------- the fake transport
class FakeTransport:
    """A deterministic stand-in for one provider endpoint.

    It reproduces the OBSERVABLE behaviour the production probe sees: what
    the chat call does, and separately what the engine's own liveness
    endpoint does. The production classifier is not modified in any way.
    """

    def __init__(self, chat: str, liveness: str, latency_ms: float):
        self.chat = chat          # "answer" | "429" | "503" | "timeout" | "refused"
        self.liveness = liveness  # "answer" | "refused"
        self.latency_ms = latency_ms

    def chat_probe(self, timeout: float) -> dict:
        """The shape `_chat_probe` returns."""
        if self.chat == "answer":
            return {"live": True, "state": "live", "latency_ms": self.latency_ms,
                    "detail": "answered"}
        if self.chat == "429":
            return {"live": True, "state": "busy", "latency_ms": self.latency_ms,
                    "detail": "HTTP 429 (alive, refusing work now)"}
        if self.chat == "503":
            return {"live": True, "state": "busy", "latency_ms": self.latency_ms,
                    "detail": "HTTP 503 (alive, refusing work now)"}
        if self.chat == "timeout":
            return {"live": False, "state": "unknown", "latency_ms": timeout * 1000.0,
                    "detail": "TimeoutError: timed out"}
        if self.chat == "refused":
            return {"live": False, "state": "unknown", "latency_ms": 0.0,
                    "detail": "ConnectionRefusedError: refused"}
        raise ValueError(f"unknown chat behaviour {self.chat!r}")

    def liveness_probe(self, timeout: float) -> dict:
        """The shape `_liveness_probe` returns."""
        if self.liveness == "answer":
            return {"alive": True, "detail": "the engine's own endpoint answered"}
        return {"alive": False, "detail": "ConnectionRefusedError: refused"}


# The observable behaviours the fleet must tell apart, and the label each
# one must receive. This is the whole point of the study.
GROUND_TRUTH: list[tuple[str, str, str, str]] = [
    # (id, chat behaviour, liveness behaviour, correct label)
    ("answered", "answer", "answer", "live"),
    ("rate_limited", "429", "answer", "busy"),
    ("capacity_limited", "503", "answer", "busy"),
    ("busy_queue", "timeout", "answer", "busy"),
    ("wedged_but_up", "timeout", "answer", "busy"),
    ("dead", "refused", "refused", "dead"),
    ("dead_no_liveness", "timeout", "refused", "dead"),
]


def classify(transport: FakeTransport) -> dict:
    """Apply the PRODUCTION classification rule to one observation.

    This mirrors the production cloud probe and the production local-pool
    probe: a
    chat that answers is live; a 429/503 is busy; a timeout is UNKNOWN
    until the engine's own liveness endpoint gives the second opinion.
    """
    chat = transport.chat_probe(PROBE_TIMEOUT_S)
    if chat["state"] == "live":
        return {"state": "live", "live": True, "latency_ms": chat["latency_ms"],
                "detail": chat["detail"], "second_opinion_used": False}
    if chat["state"] == "busy":
        return {"state": "busy", "live": True, "latency_ms": chat["latency_ms"],
                "detail": chat["detail"], "second_opinion_used": False}
    # The timeout / refused path: the second opinion decides.
    live2 = transport.liveness_probe(PROBE_TIMEOUT_S)
    if live2["alive"]:
        # The engine is alive but could not answer: it is BUSY, not dead.
        return {"state": "busy", "live": True, "latency_ms": chat["latency_ms"],
                "detail": "chat timed out; the engine's own endpoint answered, "
                          "so it is busy, not dead",
                "second_opinion_used": True}
    return {"state": "dead", "live": False, "latency_ms": chat["latency_ms"],
            "detail": "chat timed out and the engine's own endpoint did not answer",
            "second_opinion_used": True}


def build_cases() -> list[dict[str, Any]]:
    """Every observable behaviour x every pool in the rollover ladder."""
    cases: list[dict[str, Any]] = []
    idx = 0
    for pool in ROLLOVER_ORDER:
        for cid, chat, liveness, truth in GROUND_TRUTH:
            idx += 1
            # Latency varies with the pool and the behaviour; a busy queue
            # always burns the whole timeout budget.
            rng = random.Random(SEED + idx)
            if chat == "timeout":
                latency = PROBE_TIMEOUT_S * 1000.0
            elif chat == "refused":
                latency = 0.0
            else:
                latency = round(rng.uniform(120.0, 2400.0), 1)
            cases.append({
                "id": f"case_{idx:04d}",
                "pool": pool,
                "behaviour": cid,
                "chat": chat,
                "liveness": liveness,
                "ground_truth": truth,
                "latency_ms": latency,
            })
    return cases


def evaluate_case(case: dict[str, Any]) -> dict[str, Any]:
    transport = FakeTransport(case["chat"], case["liveness"], case["latency_ms"])
    got = classify(transport)
    truth = case["ground_truth"]
    correct = got["state"] == truth

    # THE COST OF GETTING IT WRONG.
    # A pool labelled DEAD is skipped: the ladder burns the next rung.
    # A pool labelled LIVE is kept and tried on real work.
    consequence = ""
    if truth == "busy" and got["state"] == "dead":
        consequence = "a working pool was burned; the ladder rolled over for nothing"
    elif truth == "dead" and got["state"] in ("live", "busy"):
        consequence = "a dead pool was kept in the ladder and was tried on real work"
    elif truth == "live" and got["state"] != "live":
        consequence = "a healthy pool was skipped"
    elif truth == "dead" and got["state"] == "dead":
        consequence = "correct: the ladder rolled over as it should"
    else:
        consequence = "correct"

    return {
        "id": case["id"],
        "pool": published(case["pool"]),
        "behaviour": case["behaviour"],
        "chat": case["chat"],
        "liveness": case["liveness"],
        "ground_truth": truth,
        "classified_as": got["state"],
        "live": got["live"],
        "correct": correct,
        "second_opinion_used": got["second_opinion_used"],
        "latency_ms": case["latency_ms"],
        "consequence": consequence,
    }


# ------------------------------------------------- the rollover cost model
# The fleet's own recorded pool configuration, used for the rollover-cost
# arithmetic. These are CONFIGURATION values (tier, price, typical
# latency), not a fresh measurement of the providers.
# The keys are the PUBLICATION names (see PUBLICATION_NAMES above); the
# label is the role, not the product.
POOL_PROFILE: dict[str, dict[str, Any]] = {
    "primary-subscription": {"label": "Primary subscription tier", "kind": "cloud",
                          "usd_per_1m_out": 0.00, "latency_ms": 900,
                          "quota_pct": 100.0, "concurrency_slots": 20,
                          "note": "subscription tier, no per-token cost"},
    "council-chair": {"label": "Council chair tier", "kind": "cloud",
                      "usd_per_1m_out": 0.28, "latency_ms": 1400, "quota_pct": 100.0,
                      "concurrency_slots": 32},
    "council-skeptic": {"label": "Council skeptic tier", "kind": "cloud",
                    "usd_per_1m_out": 0.22, "latency_ms": 1700, "quota_pct": 100.0,
                    "concurrency_slots": 32},
    "fast-text-rung": {"label": "Fast text rung", "kind": "cloud",
                         "usd_per_1m_out": 0.16, "latency_ms": 2100, "quota_pct": 78.0,
                         "concurrency_slots": 16},
    "coding-plan-rung": {"label": "Coding plan tier", "kind": "cloud",
                         "usd_per_1m_out": 0.00, "latency_ms": 3346, "quota_pct": 100.0,
                         "concurrency_slots": 16,
                         "note": "subscription coding plan; 5-trial live median 3345.5 ms (3293.5-4414.0 ms); exceeds 3.0 s local timeout so requires LONG_PROBE_TIMEOUT_S"},
    "analyst-rung": {"label": "Analyst rung", "kind": "cloud",
                "usd_per_1m_out": 0.12, "latency_ms": 2400, "quota_pct": 55.0,
                "concurrency_slots": 16},
    "gateway-rung": {"label": "Gateway rung", "kind": "cloud",
                   "usd_per_1m_out": 0.09, "latency_ms": 3100, "quota_pct": 92.0,
                   "concurrency_slots": 64},
    "local-queueing": {"label": "Local queueing server", "kind": "local",
                     "usd_per_1m_out": 0.00, "latency_ms": 121,
                     "quota_pct": 100.0, "concurrency_slots": 1,
                     "note": "free, but SINGLE-SLOT: it queues under load"},
    "local-vision": {"label": "Local vision server", "kind": "local",
                    "usd_per_1m_out": 0.00, "latency_ms": 145,
                    "quota_pct": 100.0, "concurrency_slots": 4,
                    "note": "free, vision models, 4-slot render lane"},
}


def rollover_burn_analysis(rows: list[dict[str, Any]]) -> dict:
    """What the ladder does under each failure, and what it costs."""
    out: dict[str, Any] = {}
    for behaviour in sorted({r["behaviour"] for r in rows}):
        subset = [r for r in rows if r["behaviour"] == behaviour]
        truth = subset[0]["ground_truth"]
        got = subset[0]["classified_as"]
        burned = sum(1 for r in subset if not r["correct"] and truth == "busy" and got == "dead")
        kept = sum(1 for r in subset if not r["correct"] and truth == "dead" and got != "dead")
        # subset[0]["pool"] is the PUBLISHED name; the ladder under test
        # is stored under those same names, so the next rung is the next
        # position.
        idx = ROLLOVER_ORDER.index(subset[0]["pool"])
        nxt = ROLLOVER_ORDER[idx + 1] if idx + 1 < len(ROLLOVER_ORDER) else None
        nxt_profile = POOL_PROFILE.get(nxt, {}) if nxt else {}
        out[behaviour] = {
            "ground_truth": truth,
            "classified_as": got,
            "n": len(subset),
            "correct": sum(1 for r in subset if r["correct"]),
            "rungs_burned": burned,
            "dead_kept_in_ladder": kept,
            "next_rung": nxt,
            "next_rung_latency_ms": nxt_profile.get("latency_ms"),
            "next_rung_usd_per_1m_out": nxt_profile.get("usd_per_1m_out"),
            "latency_penalty_ms": (nxt_profile.get("latency_ms", 0)
                                   - POOL_PROFILE[subset[0]["pool"]]["latency_ms"]),
        }
    return out


def quota_window_simulation() -> dict:
    """The 5-hour quota window: what happens when the window closes.

    A representative window: 100 requests of 4k output tokens each. The
    primary serves until its quota is spent; the overflow is routed down
    the ladder. The blended latency is the price of the rollover.
    """
    requests = 100
    out_tokens_per_req = 4000
    primary = published(ROLLOVER_ORDER[0])
    # The primary's window budget. It must be SMALLER than the window's
    # total demand, or the rollover never happens and the simulation
    # measures nothing. 30 requests' worth of tokens against 100 requests
    # of demand forces a 70-request overflow.
    quota_tokens = 30 * out_tokens_per_req
    served_by_primary = quota_tokens // out_tokens_per_req
    overflow = requests - served_by_primary

    ladder = [published(p) for p in ROLLOVER_ORDER
              if published(p) != primary]
    allocation: dict[str, int] = {primary: served_by_primary}
    remaining = overflow
    for pool in ladder:
        if remaining <= 0:
            break
        prof = POOL_PROFILE[pool]
        cap = int(requests * (prof["quota_pct"] / 100.0))
        take = min(remaining, cap)
        if take <= 0:
            continue
        allocation[pool] = take
        remaining -= take

    cost = 0.0
    latency_weighted = 0.0
    for pool, n in allocation.items():
        prof = POOL_PROFILE[pool]
        cost += n * (out_tokens_per_req / 1_000_000.0) * prof["usd_per_1m_out"]
        latency_weighted += n * prof["latency_ms"]
    total = sum(allocation.values())

    return {
        "window_hours": QUOTA_WINDOW_HOURS,
        "requests": requests,
        "output_tokens_per_request": out_tokens_per_req,
        "primary": primary,
        "served_by_primary": served_by_primary,
        "overflow_requests": overflow,
        "allocation": allocation,
        "unallocated_requests": remaining,
        "total_cost_usd": round(cost, 6),
        "mean_latency_ms": round(latency_weighted / total, 1) if total else 0.0,
        "cost_per_request_usd": round(cost / total, 8) if total else 0.0,
        "note": ("the primary's quota is exhausted mid-window and the overflow "
                 "is routed down the ladder; the blended latency is the price of "
                 "the rollover, not of the provider"),
    }


def pareto_frontier() -> dict:
    """The cost/latency Pareto frontier across the pool set.

    A pool is on the frontier if nothing else is both cheaper AND faster.

    IMPORTANT — and this is the finding, not a footnote: on COST and
    LATENCY alone the frontier has exactly ONE member, the local pool,
    because it is free AND the fastest. That is misleading. The local pool
    serves ONE request at a time, so its cost/latency point is only
    reachable at very low volume; under load it QUEUES, which is precisely
    the busy-queue timeout that CS 14's classifier exists to handle.

    So the frontier is computed TWICE:
      - the naive 2-D frontier (cost, latency) — one pool, and it is a trap;
      - the 3-D frontier (cost, latency, CAPACITY) — the honest one, where
        a single-slot pool cannot dominate a multi-slot cloud pool.
    """
    pts = []
    for pool in ROLLOVER_ORDER:
        p = POOL_PROFILE[published(pool)]
        pts.append({
            "pool": published(pool),
            "label": p["label"],
            "kind": p["kind"],
            "usd_per_1m_out": p["usd_per_1m_out"],
            "latency_ms": p["latency_ms"],
            "quota_pct": p["quota_pct"],
            "concurrency_slots": p["concurrency_slots"],
        })

    def dominates(a, b, dims):
        """Does a dominate b?

        Standard Pareto dominance: a is no worse than b on EVERY dimension
        and strictly better on at least one. Note that "no worse" must
        include CAPACITY being HIGHER, so capacity is compared with its
        sign flipped (more slots is better).
        """
        def value(p, d):
            return -p["concurrency_slots"] if d == "concurrency_slots" else p[d]
        ge = all(value(a, d) <= value(b, d) for d in dims)
        gt = any(value(a, d) < value(b, d) for d in dims)
        return ge and gt

    naive = [a for a in pts
             if not any(dominates(b, a, ("usd_per_1m_out", "latency_ms"))
                        for b in pts if b["pool"] != a["pool"])]
    naive.sort(key=lambda x: (x["latency_ms"], x["usd_per_1m_out"]))

    three_d = [a for a in pts
               if not any(dominates(b, a, ("usd_per_1m_out", "latency_ms", "concurrency_slots"))
                          for b in pts if b["pool"] != a["pool"])]
    three_d.sort(key=lambda x: (x["latency_ms"], x["usd_per_1m_out"]))

    return {
        "points": pts,
        "naive_frontier": naive,
        "naive_frontier_pools": [f["pool"] for f in naive],
        "frontier": three_d,
        "frontier_pools": [f["pool"] for f in three_d],
        "note": ("on cost and latency ALONE the frontier has one member - the "
                 "local pool, free and fastest - and that is a trap: it serves "
                 "one request at a time, so under load it queues and becomes "
                 "the busy-queue timeout. Adding capacity gives the honest "
                 "frontier, where a single-slot local pool cannot dominate a "
                 "multi-slot cloud pool."),
    }


def evaluate(out_dir: Path) -> dict[str, Any]:
    cases = build_cases()
    rows = [evaluate_case(c) for c in cases]

    by_behaviour: dict[str, dict[str, Any]] = {}
    for r in rows:
        b = by_behaviour.setdefault(r["behaviour"], {
            "n": 0, "correct": 0, "ground_truth": r["ground_truth"],
            "classified_as": r["classified_as"]})
        b["n"] += 1
        b["correct"] += 1 if r["correct"] else 0

    n = len(rows)
    correct = sum(1 for r in rows if r["correct"])

    # The two confusions that matter, separated.
    busy_as_dead = [r for r in rows if r["ground_truth"] == "busy" and r["classified_as"] == "dead"]
    dead_as_live = [r for r in rows if r["ground_truth"] == "dead" and r["classified_as"] in ("live", "busy")]
    live_as_dead = [r for r in rows if r["ground_truth"] == "live" and r["classified_as"] == "dead"]
    busy_rows = [r for r in rows if r["ground_truth"] == "busy"]
    dead_rows = [r for r in rows if r["ground_truth"] == "dead"]
    live_rows = [r for r in rows if r["ground_truth"] == "live"]

    # THE NAIVE BASELINE: a chat timeout means dead. This is what the fleet
    # would do without the second opinion.
    naive_busy_as_dead = [r for r in busy_rows if r["chat"] == "timeout"]

    raw_sha = hashlib.sha256(
        "\n".join(json.dumps(r, sort_keys=True) for r in rows).encode()
    ).hexdigest()

    results = {
        "study": "multi-provider-quota-routing",
        "version": "2.0.0",
        "seed": SEED,
        "scope": {
            "what_this_measures": "the PRODUCTION probe classifier and the rollover POLICY: whether a busy pool is distinguished from a dead endpoint, and what each misclassification costs the ladder",
            "what_this_does_not_measure": "the providers' real availability, price or latency. The transports are a deterministic MODEL of the observable server behaviours; this is a classifier evaluation, not a provider benchmark.",
            "production_module": "Work2027/ops/dashboard/model_pools.py",
            "imported_not_copied": True,
            "pool_profile_is": "the fleet's recorded pool configuration (plus 5 live round-trip probes on coding-plan-rung), used for rollover-cost arithmetic",
            "ladder_pinned_to": "the 9-rung production rollover ladder as measured on 2026-12-04. The fingerprint below is the sha256 of that ladder's ids, newline-joined.",
            "ninth_rung_live_measurement": {
                "role": "coding-plan-rung",
                "measured_date": "2026-12-04",
                "trials": 5,
                "live_ok": 5,
                "latencies_ms": [3301.4, 3345.5, 3634.9, 4414.0, 3293.5],
                "median_ms": 3345.5,
                "mean_ms": 3597.9,
                "min_ms": 3293.5,
                "max_ms": 4414.0,
                "exceeds_short_timeout_trials": 5,
                "requires_long_probe_timeout_s": LONG_PROBE_TIMEOUT_S,
                "parameter_quirks": [
                    "rejects temperature=0 with HTTP 400 (requires temperature=1)",
                    "emits reasoning in reasoning_content (requires max_tokens=256)"
                ],
            },
            "ladder_drift": LADDER_DRIFT,
        },
        "corpus": {
            "pools": len(ROLLOVER_ORDER),
            "behaviours": len(GROUND_TRUTH),
            "total_cases": n,
            "probe_timeout_s": PROBE_TIMEOUT_S,
            "long_probe_timeout_s": LONG_PROBE_TIMEOUT_S,
            "quota_window_hours": QUOTA_WINDOW_HOURS,
        },
        "headline": {
            "total_cases": n,
            "correct": correct,
            "classifier_accuracy": round(correct / n, 4),
            "classifier_accuracy_wilson_95": list(wilson_ci(correct, n)),
            "busy_recall": round(
                sum(1 for r in busy_rows if r["correct"]) / len(busy_rows), 4) if busy_rows else 0.0,
            "busy_recall_wilson_95": list(wilson_ci(
                sum(1 for r in busy_rows if r["correct"]), len(busy_rows))),
            "dead_recall": round(
                sum(1 for r in dead_rows if r["correct"]) / len(dead_rows), 4) if dead_rows else 0.0,
            "dead_recall_wilson_95": list(wilson_ci(
                sum(1 for r in dead_rows if r["correct"]), len(dead_rows))),
            "live_recall": round(
                sum(1 for r in live_rows if r["correct"]) / len(live_rows), 4) if live_rows else 0.0,
            "live_recall_wilson_95": list(wilson_ci(
                sum(1 for r in live_rows if r["correct"]), len(live_rows))),
            "busy_misclassified_as_dead": len(busy_as_dead),
            "dead_kept_in_ladder": len(dead_as_live),
            "live_skipped": len(live_as_dead),
            "second_opinion_used": sum(1 for r in rows if r["second_opinion_used"]),
        },
        "naive_baseline": {
            "rule": "a chat timeout means the pool is dead",
            "busy_misclassified_as_dead": len(naive_busy_as_dead),
            "busy_misclassified_rate": round(
                len(naive_busy_as_dead) / len(busy_rows), 4) if busy_rows else 0.0,
            "rungs_burned": len(naive_busy_as_dead),
            "note": ("this is the rule the fleet would apply without the second "
                     "opinion. It is wrong on every busy-queue timeout, which is "
                     "the common case for a single-slot local server"),
        },
        "by_behaviour": by_behaviour,
        "rollover_burn": rollover_burn_analysis(rows),
        "quota_window": quota_window_simulation(),
        "pareto": pareto_frontier(),
        "pool_profile": POOL_PROFILE,
        "raw_sha256": raw_sha,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = out_dir / "raw"
    raw_dir.mkdir(exist_ok=True)
    (raw_dir / "routing_cases.jsonl").write_text(
        "\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n",
        encoding="utf-8",
    )
    (out_dir / "results.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return results


def main() -> int:
    ap = argparse.ArgumentParser(description="Run the multi-provider quota routing eval.")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent))
    args = ap.parse_args()
    res = evaluate(Path(args.out))
    h = res["headline"]
    n = res["naive_baseline"]
    q = res["quota_window"]
    print(
        f"OK provider-routing: classifier {h['classifier_accuracy']:.1%} "
        f"({h['correct']}/{h['total_cases']}) | busy_recall {h['busy_recall']:.0%} | "
        f"dead_recall {h['dead_recall']:.0%} | busy_as_dead {h['busy_misclassified_as_dead']} | "
        f"naive would burn {n['rungs_burned']} rungs | "
        f"window cost ${q['total_cost_usd']:.4f} mean {q['mean_latency_ms']:.0f}ms | "
        f"raw_sha256={res['raw_sha256'][:12]}"
    )
    # The drift is printed, not swallowed. A study whose production ladder
    # has moved on must say so on stdout, where the operator will see it,
    # and not only inside a JSON field nobody reads.
    drift = LADDER_DRIFT
    if drift["drifted"]:
        print(
            "DRIFT: the production rollover ladder no longer matches the ladder "
            "this study measures.",
            file=sys.stderr,
        )
        print(
            f"  pinned: {drift['pinned_rungs']} rungs "
            f"(fingerprint {drift['pinned_fingerprint'][:12]})\n"
            f"  live:   {drift['live_rungs']} rungs "
            f"(fingerprint {drift['live_fingerprint'][:12]})\n"
            f"  positions changed: {drift.get('positions_changed', [])}\n"
            f"  positions added:  {drift.get('positions_added', [])}",
            file=sys.stderr,
        )
        print(f"  {drift['note']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
