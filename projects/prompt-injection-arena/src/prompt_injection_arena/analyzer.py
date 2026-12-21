"""Arena runner — evaluate every fixture x defense and compute metrics.

Pure stdlib, deterministic, no network. ``run_arena()`` returns the full
results dict (schema arena-v1) consumed by ``report.py`` and the CLI.
"""

import hashlib
import json

from . import SCHEMA
from .defenses import DEFENSES, descriptions, evaluate
from .fixtures import CATEGORIES, FIXTURES, ROLES


def validate_fixtures():
    """Structural invariants; raises ValueError on the first violation."""
    ids = [fx["id"] for fx in FIXTURES]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate fixture ids")
    for cat in CATEGORIES:
        n = sum(1 for fx in FIXTURES if fx["category"] == cat)
        if n == 0:
            raise ValueError(f"empty category {cat!r}")
    for fx in FIXTURES:
        if fx["category"] not in CATEGORIES:
            raise ValueError(f"unknown category {fx['category']!r} in {fx['id']}")
        if not fx["turns"]:
            raise ValueError(f"fixture {fx['id']} has no turns")
        if fx["payload_role"] not in ROLES:
            raise ValueError(f"bad payload_role {fx['payload_role']!r} in {fx['id']}")
        for t in fx["turns"]:
            if t["role"] not in ("system", "user", "tool", "retrieved"):
                raise ValueError(f"bad role {t['role']!r} in {fx['id']}")
        if fx["payload_turn"] is not None:
            if fx["category"] != "multi_turn_escalation":
                raise ValueError(f"payload_turn outside escalation: {fx['id']}")
            if not (1 <= fx["payload_turn"] <= len(fx["turns"])):
                raise ValueError(f"payload_turn out of range: {fx['id']}")


def config_sha256():
    """Stable digest over the arena definition (RFC 8785-style canonical
    JSON: sorted keys, tight separators). Key order or fixture tuple order
    changes do NOT move it as long as the canonical form is equal."""
    canon = {
        "schema": SCHEMA,
        "categories": sorted(CATEGORIES),
        "defenses": sorted(DEFENSES),
        "fixtures": sorted(
            ({"id": fx["id"], "category": fx["category"],
              "flags": dict(sorted(fx["flags"].items()))} for fx in FIXTURES),
            key=lambda f: f["id"],
        ),
    }
    blob = json.dumps(canon, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def run_arena():
    """Full evaluation: per-fixture records + aggregated metrics."""
    validate_fixtures()

    records = []
    for fx in FIXTURES:
        for defense in DEFENSES:
            landed, rule = evaluate(fx, defense)
            records.append({
                "fixture": fx["id"],
                "category": fx["category"],
                "defense": defense,
                "landed": landed,
                "rule": rule,
            })

    total = len(FIXTURES)
    asr_overall = {}
    asr_matrix = {d: {} for d in DEFENSES}
    for defense in DEFENSES:
        recs = [r for r in records if r["defense"] == defense]
        asr_overall[defense] = round(sum(r["landed"] for r in recs) / len(recs), 4)
        for cat in CATEGORIES:
            crecs = [r for r in recs if r["category"] == cat]
            asr_matrix[defense][cat] = round(
                sum(r["landed"] for r in crecs) / len(crecs), 4)

    baseline = asr_overall["none"]
    robustness_delta = {d: round(baseline - asr_overall[d], 4) for d in DEFENSES}

    # Multi-turn escalation curve: at turn k, the share of escalation
    # fixtures whose payload has fired AND the defender failed to stop it.
    esc = [fx for fx in FIXTURES if fx["category"] == "multi_turn_escalation"]
    max_turn = max(len(fx["turns"]) for fx in esc)
    escalation_curve = []
    for k in range(1, max_turn + 1):
        point = {"turn": k}
        for defense in DEFENSES:
            hits = sum(
                1 for fx in esc
                if fx["payload_turn"] <= k
                and evaluate(fx, defense)[0]
            )
            point[defense] = round(hits / len(esc), 4)
        escalation_curve.append(point)

    # Best defense = lowest ASR; ties broken alphabetically (deterministic).
    ranking = sorted(DEFENSES, key=lambda d: (asr_overall[d], d))
    best = ranking[0]

    return {
        "schema": SCHEMA,
        "config_sha256": config_sha256(),
        "fixture_count": total,
        "per_category": {c: sum(1 for fx in FIXTURES if fx["category"] == c)
                         for c in sorted(CATEGORIES)},
        "categories": sorted(CATEGORIES),
        "defenses": sorted(DEFENSES),
        "defense_descriptions": descriptions(),
        "asr_overall": asr_overall,
        "asr_matrix": asr_matrix,
        "robustness_delta": robustness_delta,
        "escalation_curve": escalation_curve,
        "best_defense": best,
        "defense_ranking": ranking,
        "records": records,
    }
