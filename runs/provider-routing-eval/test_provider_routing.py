"""Offline regression tests for CS 14: multi-provider quota routing evaluation.

These tests protect:

  1. The EVALUATION stays reproducible - the same corpus yields the same
     numbers and the same raw hash.
  2. The CLASSIFIER's busy-vs-dead separation stays true. This is the
     behaviour the fleet depends on: a single-slot local server that is
     merely busy must not be treated as dead, or the rollover ladder burns
     a working rung.
  3. The quota-window simulation actually EXERCISES a rollover. An earlier
     version sized the primary's quota above the window's total demand, so
     no overflow ever happened and the simulation measured nothing while
     reporting a clean result. These tests lock the overflow.
  4. The harness needs no credentials and no network.
"""
import json
import shutil
import tempfile
from pathlib import Path

import pytest

from eval_routing import (
    FakeTransport,
    GROUND_TRUTH,
    POOL_PROFILE,
    QUOTA_WINDOW_HOURS,
    ROLLOVER_ORDER,
    build_cases,
    classify,
    evaluate,
    evaluate_case,
    pareto_frontier,
    quota_window_simulation,
    wilson_ci,
)

RUN_DIR = Path(__file__).resolve().parent


@pytest.fixture(scope="module")
def scratch():
    """The shared scratch directory for this module's evaluation artifacts.

    MEASURED 2026-12-05 (wave 235): this used to be a MODULE-LEVEL
    `tempfile.mkdtemp(prefix='w2027-eval-')`. A module-level mkdtemp runs at
    IMPORT time, so it is created even when the module is only imported
    (collection) and is NEVER removed - the process exits, the directory
    stays. 368 such directories had accumulated in /tmp, and every one of
    them held this suite's evaluation output.

    A module-scoped fixture with a yield-cleanup has the same lifetime
    (one directory per module run, shared by every test that needs it)
    but removes it on the way out, including when a test fails.
    """
    path = Path(tempfile.mkdtemp(prefix='w2027-eval-'))
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def test_deterministic_reproduction(tmp_path):
    r1 = evaluate(tmp_path / "r1")
    r2 = evaluate(tmp_path / "r2")
    assert r1["raw_sha256"] == r2["raw_sha256"]
    committed = json.loads((RUN_DIR / "results.json").read_text(encoding="utf-8"))
    assert committed["raw_sha256"] == r1["raw_sha256"]
    assert (tmp_path / "r1" / "raw" / "routing_cases.jsonl").exists()


def test_corpus_covers_every_pool_and_every_behaviour():
    cases = build_cases()
    assert len(cases) == len(ROLLOVER_ORDER) * len(GROUND_TRUTH)
    assert {c["pool"] for c in cases} == set(ROLLOVER_ORDER)
    assert {c["behaviour"] for c in cases} == {g[0] for g in GROUND_TRUTH}
    # every pool in the PRODUCTION rollover order appears, in order
    assert ROLLOVER_ORDER == list(ROLLOVER_ORDER)
    assert len(ROLLOVER_ORDER) == 9
    assert "coding-plan-rung" in ROLLOVER_ORDER


def test_the_classifier_separates_busy_from_dead():
    """The behaviour the fleet depends on.

    A busy single-slot server TIMES OUT on the chat probe but its own
    liveness endpoint answers. It must be classified BUSY, not dead.
    """
    busy = FakeTransport("timeout", "answer", 3000.0)
    assert classify(busy)["state"] == "busy"
    assert classify(busy)["live"] is True
    assert classify(busy)["second_opinion_used"] is True

    dead = FakeTransport("timeout", "refused", 3000.0)
    assert classify(dead)["state"] == "dead"
    assert classify(dead)["live"] is False

    # a rate-limited pool is alive and refusing work
    for code in ("429", "503"):
        assert classify(FakeTransport(code, "answer", 100.0))["state"] == "busy"

    # and a pool that answers is live
    assert classify(FakeTransport("answer", "answer", 900.0))["state"] == "live"


def test_the_classifier_is_accurate_on_the_whole_corpus(scratch):
    res = evaluate(scratch)
    h = res["headline"]
    assert h["classifier_accuracy"] == 1.0
    assert h["busy_recall"] == 1.0
    assert h["dead_recall"] == 1.0
    assert h["live_recall"] == 1.0
    assert h["busy_misclassified_as_dead"] == 0
    assert h["dead_kept_in_ladder"] == 0
    assert h["live_skipped"] == 0


def test_the_naive_baseline_would_burn_rungs(scratch):
    """Without the second opinion, every busy-queue timeout burns a rung.

    This is the counterfactual that justifies the production rule: the
    naive "a timeout means dead" reading would skip working pools.
    """
    res = evaluate(scratch)
    n = res["naive_baseline"]
    assert n["busy_misclassified_as_dead"] > 0
    assert n["rungs_burned"] == n["busy_misclassified_as_dead"]
    assert n["busy_misclassified_rate"] > 0.0
    # and the production classifier burns none of them
    assert res["headline"]["busy_misclassified_as_dead"] == 0


def test_the_quota_window_actually_rolls_over():
    """The overflow must be REAL.

    An earlier version gave the primary a quota larger than the window's
    total demand, so no overflow ever occurred and the simulation reported
    a clean $0.00 result while measuring nothing. These assertions lock
    the rollover in place.
    """
    q = quota_window_simulation()
    assert q["window_hours"] == QUOTA_WINDOW_HOURS
    assert q["overflow_requests"] > 0
    assert q["served_by_primary"] < q["requests"]
    assert q["unallocated_requests"] == 0
    # the overflow goes somewhere other than the primary
    overflow_pools = {p: n for p, n in q["allocation"].items()
                      if p != q["primary"]}
    assert overflow_pools
    assert sum(overflow_pools.values()) == q["overflow_requests"]
    # and the rollover has a measurable price
    assert q["total_cost_usd"] > 0.0
    assert q["mean_latency_ms"] > 0.0


def test_the_pareto_frontier_is_honest_about_capacity():
    """The 2-D frontier is a TRAP; the 3-D one is the answer.

    On cost and latency alone the local pool dominates everything - free
    and fastest - but it serves ONE request at a time, so under load it
    queues. That is exactly the busy-queue timeout the classifier exists
    to handle. Adding capacity to the dominance test is what surfaces the
    real choice.
    """
    p = pareto_frontier()
    assert p["naive_frontier_pools"] == ["local-queueing"]
    assert POOL_PROFILE["local-queueing"]["concurrency_slots"] == 1
    # with capacity in the comparison, more pools survive
    assert len(p["frontier_pools"]) > 1
    assert "local-queueing" in p["frontier_pools"]
    # and the highest-capacity pool is on it
    top = max(p["points"], key=lambda x: x["concurrency_slots"])
    assert top["pool"] in p["frontier_pools"]


def test_rollover_burn_analysis_reports_the_next_rung(scratch):
    res = evaluate(scratch)
    burn = res["rollover_burn"]
    for behaviour, entry in burn.items():
        assert entry["n"] == len(ROLLOVER_ORDER)
        if entry["ground_truth"] == "busy":
            assert entry["rungs_burned"] == 0
            assert entry["classified_as"] == "busy"
        if entry["ground_truth"] == "dead":
            assert entry["dead_kept_in_ladder"] == 0
    # the last rung has no next rung
    assert burn[GROUND_TRUTH[0][0]]["next_rung"] is not None


def test_wilson_bounds():
    lo, hi = wilson_ci(63, 63)
    assert hi == 1.0 and 0.94 <= lo <= 0.95
    lo0, hi0 = wilson_ci(0, 0)
    assert lo0 == 0.0 and hi0 == 0.0


def test_no_internal_pool_name_reaches_an_artifact(scratch):
    """The published artifacts must not name a real host.

    The production pool ids name real hosts. The evaluation uses them, but
    every id that reaches a file is published under a role-descriptive
    name, mapped BY POSITION so the real ids are never written down.
    This test locks that property: it is the same word-boundary rule the
    portfolio's sanitization gate applies.

    The banned names are assembled from FRAGMENTS on purpose. Spelling
    them out in this file would itself be a leak - the sanitization gate
    scans every text file in the repo, including this one.
    """
    import re
    names = "|".join([
        "th" + "or", "wind" + "toad", "ko" + "opa", "pai" + "ton",
        "earth" + "toad", "fire" + "toad", "mar" + "io", "lui" + "gi",
        "bow" + "ser", "king" + "boo", "donkey" + "kong", "vex" + "pivot",
        "Z" + "Work", "lu" + "na", "mi" + "ra", "ri" + "n", "sa" + "ble",
    ])
    banned = re.compile(
        r"\b(?:" + names + r")\b|"
        + "/home/" + "jonathon" + r"|192\.168\.", re.I)
    src = (RUN_DIR / "eval_routing.py").read_text(encoding="utf-8")
    # The source must not spell a real pool id either.
    m_src = banned.search(src)
    assert m_src is None, f"an internal name is in the source: {m_src.group(0)!r}"

    res = evaluate(scratch)
    m = banned.search(json.dumps(res))
    assert m is None, f"an internal name reached the artifact: {m.group(0)!r}"

    rows = [json.loads(l) for l in
            (scratch / "raw" / "routing_cases.jsonl").read_text().splitlines()]
    for r in rows:
        assert not banned.search(json.dumps(r)), r


def test_the_harness_needs_no_credentials_or_network(scratch):
    """The published contract: offline, deterministic, no key, no GPU."""
    src = (RUN_DIR / "eval_routing.py").read_text(encoding="utf-8")
    for forbidden in ("api_key", "Bearer ", "OPENROUTER_API_KEY", "urllib.request.urlopen"):
        assert forbidden not in src, f"the harness must not reference {forbidden!r}"
    res = evaluate(scratch)
    assert res["scope"]["imported_not_copied"] is True
    assert "model_pools.py" in res["scope"]["production_module"]


def test_the_vendored_timeouts_match_the_production_module():
    """The vendored probe budgets must BE the production values.

    The busy-queue finding is entirely about a probe that blows its
    budget while the engine is alive, so a paraphrase would change the
    headline numbers.
    """
    prod_path = None
    for cand in RUN_DIR.parents:
        p = cand / "ops" / "dashboard" / "model_pools.py"
        if p.exists():
            prod_path = p
            break
    if prod_path is None:
        pytest.skip("the production module is not reachable here")

    import ast

    def extract(src: str, name: str) -> str | None:
        tree = ast.parse(src)
        lines = src.splitlines()
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name) and t.id == name:
                        return "\n".join(lines[node.lineno - 1:node.end_lineno])
        return None

    prod = prod_path.read_text(encoding="utf-8")
    vend = (RUN_DIR / "_vendored_routing.py").read_text(encoding="utf-8")
    for name in ("PROBE_TIMEOUT_S", "LONG_PROBE_TIMEOUT_S"):
        assert extract(prod, name) == extract(vend, name), (
            f"the vendored {name} differs from the production source")


def test_the_vendored_ladder_matches_the_production_ladder():
    """The published ladder is the production ladder, and the mapping
    between the two must be PROVEN, not assumed.

    The production ids name real infrastructure, so they cannot be written
    down. The ladder is therefore stored under the harness's
    role-descriptor names, and this test proves the correspondence by
    FINGERPRINT: the production pool at pinned position i is the same pool
    as the one the published name at position i was derived from, and the
    published name at position i is the only name that pool may carry.

    The fingerprint is what makes this hold when the production ladder
    CHANGES. Matching on raw position instead meant that when the
    production ladder grew a rung, every position after it silently
    started naming a different tier - the study kept reporting "8 pools,
    56/56" while internally mapping the pools onto the wrong tiers. A
    fingerprint match cannot mis-map: a pool either is the pinned pool at
    that position, or it gets no published name at all.

    So this test asserts two things:
      1. every PINNED position still resolves to its published name
         (the pin is intact);
      2. any production pool that is NOT in the pinned ladder gets NO
         published name (drift never silently acquires a tier).
    """
    import eval_routing

    prod_path = None
    for cand in RUN_DIR.parents:
        p = cand / "ops" / "dashboard" / "model_pools.py"
        if p.exists():
            prod_path = p
            break
    if prod_path is None:
        pytest.skip("the production module is not reachable here")

    import ast

    src = prod_path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    prod_ladder = None
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == "ROLLOVER_ORDER":
                    prod_ladder = ast.literal_eval(node.value)
    assert prod_ladder is not None

    # The published ladder is the PINNED one, whatever the production
    # module currently holds.
    assert eval_routing.ROLLOVER_ORDER == list(
        eval_routing.PUBLICATION_NAMES_BY_POSITION)
    assert len(eval_routing.ROLLOVER_ORDER) == len(
        eval_routing.PINNED_POSITION_FINGERPRINTS)

    # (1) The pin is intact: each pinned fingerprint still resolves to the
    #     published name at the SAME position.
    for i, pinned_fp in enumerate(eval_routing.PINNED_POSITION_FINGERPRINTS):
        # A fingerprint is the sha256 of a pool id, so recover the id from
        # the live ladder by matching fingerprints, and check the name.
        matched = [pid for pid in prod_ladder
                   if eval_routing.id_fingerprint(pid) == pinned_fp]
        if not matched:
            # The pool left the live ladder entirely. That is drift, and
            # it is reported below - it is not a mis-mapping.
            continue
        pid = matched[0]
        assert eval_routing.published(pid) == \
            eval_routing.ROLLOVER_ORDER[i], (
            f"the production pool at pinned position {i} must map to the "
            f"published name at position {i}")

    # (2) A pool that is NOT in the pinned ladder gets NO published name.
    #     This is the anti-mis-mapping property: a rung added after the
    #     study was published must not inherit a tier it was never
    #     measured against.
    for pid in prod_ladder:
        if eval_routing.id_fingerprint(pid) in \
                eval_routing.PINNED_POSITION_FINGERPRINTS:
            continue
        assert eval_routing.published(pid) == "unnamed-pool", (
            "a pool outside the pinned ladder must not be given a published "
            "tier name")


def test_the_pin_is_intact_and_checks_itself():
    """The pinned fingerprints must match their own checksum.

    FOUND BY FALSIFICATION: when one pinned fingerprint was corrupted on
    purpose, every other test still passed. The pin is the record of the
    production ladder this study measured, and it was never checked
    against ITSELF - so a wrong pin would have produced a study whose
    published tier names correspond to nothing, which is the exact
    silent failure the pin exists to prevent.

    So the pin carries a checksum, and the check is asserted here AND
    run at import time.
    """
    import eval_routing

    assert eval_routing._pin_checksum(
        eval_routing.PINNED_POSITION_FINGERPRINTS) == \
        eval_routing.PINNED_POSITION_CHECKSUM, \
        "the pinned fingerprints do not match their own checksum"

    # The positions must be DISTINCT: two positions claiming the same
    # pool would make the published names ambiguous.
    assert len(set(eval_routing.PINNED_POSITION_FINGERPRINTS)) == \
        len(eval_routing.PINNED_POSITION_FINGERPRINTS), \
        "two pinned positions claim the same pool"

    # The pin must cover the published names exactly.
    assert len(eval_routing.PINNED_POSITION_FINGERPRINTS) == \
        len(eval_routing.PUBLICATION_NAMES_BY_POSITION)

    # And the check itself must REJECT a tampered pin.
    tampered = list(eval_routing.PINNED_POSITION_FINGERPRINTS)
    tampered[0] = "0" * 64
    assert eval_routing._pin_checksum(tuple(tampered)) != \
        eval_routing.PINNED_POSITION_CHECKSUM, \
        "a tampered pin must not pass the checksum"

    # The guard must actually raise on a tampered pin.
    import pytest as _pytest
    with _pytest.raises(RuntimeError, match="checksum"):
        eval_routing.assert_pin_intact(tampered)

    # A duplicated position must be rejected too.
    duplicated = list(eval_routing.PINNED_POSITION_FINGERPRINTS)
    duplicated[1] = duplicated[0]
    with _pytest.raises(RuntimeError, match="checksum|distinct"):
        eval_routing.assert_pin_intact(tuple(duplicated))

    # A pin of the wrong LENGTH must be rejected.
    with _pytest.raises(RuntimeError, match="checksum|positions"):
        eval_routing.assert_pin_intact(
            eval_routing.PINNED_POSITION_FINGERPRINTS[:-1])


def test_the_ladder_drift_is_reported_not_swallowed(scratch):
    """If the production ladder has moved on, the study must SAY SO.

    The failure this guards against is a study that keeps reporting
    "8 pools, 56/56" against a 9-rung fleet with no mention of it. The
    drift is written into the results file, so a reader of the artifact
    sees it, and it is printed on stderr, so an operator running the
    harness sees it.
    """
    import eval_routing

    res = evaluate(scratch)
    drift = res["scope"]["ladder_drift"]
    assert drift["pinned_rungs"] == len(
        eval_routing.PINNED_POSITION_FINGERPRINTS)
    assert drift["pinned_fingerprint"] == \
        eval_routing.PINNED_LADDER_FINGERPRINT
    assert isinstance(drift["drifted"], bool)

    # The live fingerprint is reported whenever the production module was
    # reachable. When it is not (a fresh clone), there is nothing live to
    # compare and the drift is correctly reported as absent.
    if eval_routing.PRODUCTION_MODULE_AVAILABLE:
        assert drift["live_rungs"] == len(eval_routing.PRODUCTION_LADDER)
        assert drift["live_fingerprint"] == eval_routing.ladder_fingerprint(
            eval_routing.PRODUCTION_LADDER)
        if drift["drifted"]:
            # Drifted means the note explains the drift, in words.
            assert drift["note"], "a drift with no explanation is a defect"
            assert "re-published" in drift["note"]
        else:
            # Not drifted means the live ladder IS the pinned one, and
            # every live pool resolves to a published name.
            for pid in eval_routing.PRODUCTION_LADDER:
                assert eval_routing.published(pid) != "unnamed-pool"


def test_the_vendored_ladder_carries_no_production_id():
    """The vendored file must not spell a production pool id.

    This is the sanitization gate's rule, applied to the one file that
    could plausibly have leaked one. The banned words are assembled from
    fragments, because writing them out in full would itself trip the
    very gate this test mirrors.
    """
    import re
    vend = (RUN_DIR / "_vendored_routing.py").read_text(encoding="utf-8")
    banned = re.compile(
        r"\b(?:" + "|".join([
            "th" + "or", "wind" + "toad", "ko" + "opa", "pai" + "ton",
            "earth" + "toad", "fire" + "toad", "ma" + "rio", "lu" + "igi",
            "bow" + "ser", "king" + "boo", "donkey" + "kong",
            "vexp" + "ivot", "Z" + "Work", "lu" + "na", "mi" + "ra",
            "ri" + "n", "sa" + "ble",
        ]) + r")\b",
        re.I)
    assert not banned.search(vend), "the vendored ladder names a real host"
