"""Regression tests for the CS 15 decoy-roster identity gate harness.

Every test here is a property the case study's claims depend on. If the
upstream gate or the corpus changes and one of these fails, the case
study's numbers are wrong and the test says so.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import eval_decoy_roster as cs15  # noqa: E402


@pytest.fixture(scope="module")
def corpus():
    rng = np.random.default_rng(cs15.SEED)
    frames, vectors = cs15.build_corpus(rng)
    clips = cs15.build_clips(frames)
    return frames, clips, vectors


@pytest.fixture(scope="module")
def results(tmp_path_factory):
    """The committed artifact, regenerated into a TEMP directory.

    The harness writes `results.json` and `raw/` next to itself by
    default. Running it in the run directory would mutate a committed
    artifact — and `production_matchers_available` legitimately differs
    between the author's workspace and a fresh clone, so the file WOULD
    change. A QA run must never touch a committed artifact.
    """
    out = tmp_path_factory.mktemp("cs15")
    return cs15.evaluate(out)


# ---- the headline claim ---------------------------------------------------

def test_the_single_reference_gate_passes_the_wrong_identity_clip(results):
    """The headline: a wrong-identity clip scores 0.92 against the single
    reference and the naive gate ACCEPTS it."""
    h = results["headline_wrong_identity_clip"]
    assert h["label"] == "wrong"
    assert h["single_reference_median_cosine"] == pytest.approx(0.92, abs=1e-6)
    assert h["single_reference_frames_accepted"] == h["n_frames"] == 8
    assert h["single_reference_clip_accepted"] is True


def test_the_decoy_roster_catches_every_frame_of_that_clip(results):
    """The roster comparison rejects all 8 frames of the same clip."""
    h = results["headline_wrong_identity_clip"]
    assert h["roster_frames_accepted"] == 0
    assert h["roster_clip_accepted"] is False
    assert h["roster_closest_other"] == "decoy_1_ref"
    assert h["roster_median_margin"] < 0


def test_the_attribute_judge_catches_every_frame_of_that_clip(results):
    """The attribute-grounded VLM judge rejects all 8 frames of the same
    clip."""
    h = results["headline_wrong_identity_clip"]
    assert h["attribute_frames_matching"] == 0
    assert h["attribute_clip_accepted"] is False


def test_the_combined_gate_catches_every_frame_of_that_clip(results):
    """The combined gate accepts 0 of the 8 frames."""
    h = results["headline_wrong_identity_clip"]
    assert h["combined_frames_accepted"] == 0
    assert h["combined_clip_accepted"] is False


# ---- the corpus -----------------------------------------------------------

def test_the_corpus_is_the_declared_size(corpus):
    frames, clips, _ = corpus
    assert len(clips) == len(cs15.CLIP_PLAN)
    assert len(frames) == len(cs15.CLIP_PLAN) * cs15.FRAMES_PER_CLIP


def test_every_frame_carries_the_exact_target_cosine_it_declares(corpus):
    """The corpus's cosines are exact by construction, not sampled."""
    frames, _, _ = corpus
    for f in frames:
        assert f["single_reference"]["cosine"] == pytest.approx(
            f["target_cosine"], abs=1e-6)


def test_a_frame_can_never_score_above_the_factor_model_cap():
    """The model refuses an impossible frame rather than faking it."""
    rng = np.random.default_rng(0)
    # subject_f_ref's lineage caps it at 0.87 against the target.
    with pytest.raises(ValueError):
        cs15.frame_for("subject_f_ref", 0.95, rng)


def test_the_cast_gram_is_positive_definite():
    """A non-PD cast would mean the captures are not realisable."""
    gram = np.array([cs15.REFS[n] for n in cs15.CAST])
    gram = gram @ gram.T
    assert np.all(np.linalg.eigvalsh(gram) > 1e-9)


def test_the_near_duplicate_reference_is_actually_near_duplicate():
    """The blind spot is real: the rival reference correlates at 0.95 with
    the target's, so the two carry nearly the same information."""
    g = float(np.dot(cs15.REFS["target_ref"], cs15.REFS["decoy_1_ref"]))
    assert g == pytest.approx(0.95, abs=1e-9)
    assert g > 0.90


# ---- the instruments ------------------------------------------------------

def test_the_single_reference_gate_has_a_hundred_percent_false_accept_rate(results):
    """The naive gate accepts EVERY wrong clip in the corpus."""
    cl = results["clip_level"]["single_reference"]
    assert cl["false_accept"] == cl["false_accept"] + cl["true_reject"]
    assert cl["false_accept_rate"] == 1.0
    assert cl["true_reject"] == 0


def test_the_roster_beats_the_single_reference_on_the_roc(results):
    """The roster's AUC is materially above the single reference's."""
    assert results["roc"]["roster"]["auc"] > results["roc"]["single_reference"]["auc"]
    assert results["roc"]["combined"]["auc"] > results["roc"]["roster"]["auc"]


def test_the_combined_gate_has_zero_false_accepts(results):
    cl = results["clip_level"]["combined"]
    assert cl["false_accept"] == 0
    assert cl["false_accept_rate"] == 0.0


def test_the_roster_keeps_every_true_positive(results):
    """The roster does not buy its false-accept reduction with rejections:
    it accepts every correct clip."""
    cl = results["clip_level"]["roster"]
    assert cl["false_reject"] == 0
    assert cl["sensitivity"] == 1.0


def test_the_combined_gate_trades_sensitivity_for_the_zero_false_accept(results):
    """The honest cost of the combined gate: the hard render (a correct
    subject rendered below the absolute threshold) is rejected."""
    cl = results["clip_level"]["combined"]
    assert cl["false_accept"] == 0
    assert cl["false_reject"] == 1
    hard = results["per_stratum_clips"]["same_subject_hard_render"]
    assert hard["roster_accepted"] == 1
    assert hard["single_reference_accepted"] == 0


# ---- the roster-coverage counterfactual -----------------------------------

def test_the_roster_coverage_counterfactual_closes_the_blind_spot(results):
    """The structural claim: the shipped roster misses exactly the clips
    whose subject is NOT in it, and an extended roster catches them all."""
    cov = results["roster_coverage_counterfactual"]
    missed = [d for d in cov["per_clip"] if d["shipped_roster_accept"]]
    assert missed, "the shipped roster must miss something for the test to mean"
    for d in missed:
        assert d["in_shipped_roster"] is False
        assert d["extended_roster_accept"] is False
    assert cov["extended_roster_missed"] == 0
    assert cov["extended_roster_members"] == cs15.CAST


def test_the_roster_coverage_note_is_present_and_honest(results):
    """The fragility of the attribute judge on the colliding subject is
    stated in the artifact, not hidden."""
    note = results["roster_coverage_counterfactual"]["fragility_note"]
    assert "VERIFIED" in note
    assert "roster coverage" in note.lower()


# ---- the negative controls ------------------------------------------------

def test_the_degenerate_judge_control_passes(results):
    """An always-accept judge accepts the wrong clip: the study's judge is
    not trivially permissive."""
    c = results["negative_controls"]["degenerate_always_accept_judge"]
    assert c["passed"] is True
    assert c["frames_accepted"] == c["frames_total"] == 8


def test_the_roster_without_the_near_duplicate_control_passes(results):
    """The load-bearing control: the SAME ranking algorithm on a roster
    that lacks the rival the clip depicts ACCEPTS the wrong clip. So the
    decoy roster's power comes from WHICH decoys are in it."""
    c = results["negative_controls"]["roster_without_the_near_duplicate"]
    assert c["passed"] is True
    assert c["frames_where_target_wins"] == c["frames_total"] == 8
    assert c["clip_accepted"] is True
    assert "decoy_1_ref" not in c["roster"]


def test_the_single_member_roster_control_passes(results):
    """A one-member roster IS the baseline frame for frame, so the DECOYS
    are what change the verdict."""
    c = results["negative_controls"]["single_member_roster_equals_baseline"]
    assert c["passed"] is True
    assert c["frames_agreeing_with_baseline"] == c["frames_total"] == 8
    assert c["single_reference_accept"] is True
    assert c["full_roster_accept"] is False


# ---- the VLM sensitivity --------------------------------------------------

def test_the_attribute_judge_degrades_as_the_vlm_degrades(results):
    """As the VLM misidentifies more often, the attribute judge stops
    rejecting the wrong clip. The sweep must show that, not hide it."""
    rows = results["vlm_error_rate_sensitivity"]
    rejected = [r["frames_rejected"] for r in rows]
    assert rejected[0] == rows[0]["frames"] == 8
    assert rejected[-1] < rejected[0]
    assert rows[-1]["clip_rejected"] is False


# ---- the production matchers ----------------------------------------------

def test_the_local_matchers_match_the_production_ones_when_available():
    """When the production publish gate is reachable, the local fallbacks
    must behave identically to it."""
    if not cs15.PRODUCTION_MATCHERS_AVAILABLE:
        pytest.skip("the production publish gate is not reachable here")
    pairs = [("dark brown", "dark brown"), ("blonde", "golden blonde"),
             ("blonde", "black"), ("brown", "brown"), ("", "brown")]
    for a, b in pairs:
        assert cs15.hair_match(a, b) == cs15._PROD._hair_match(a, b)
        assert cs15.eyes_match(a, b) == cs15._PROD._eyes_match(a, b)


def test_the_blonde_family_is_one_family():
    """The production hair rule treats the blonde shades as one."""
    assert cs15.hair_match("platinum blonde", "golden blonde") is True
    assert cs15.hair_match("blonde", "dark brown") is False


# ---- the artifact ---------------------------------------------------------

def test_the_harness_round_trips_byte_for_byte(tmp_path):
    """Re-running the harness must reproduce the committed artifact exactly.

    The ONE field allowed to differ is `production_matchers_available`,
    which records whether the workspace's production publish gate was
    reachable from this checkout. It is True in the author's workspace and
    False in a fresh clone, and BOTH are correct — the harness falls back
    to an equivalent local implementation. Every MEASURED value must be
    identical.
    """
    committed = HERE / "results.json"
    out = tmp_path / "out"
    proc = subprocess.run(
        [sys.executable, "eval_decoy_roster.py", "--out", str(out)],
        cwd=HERE, capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stderr
    fresh = json.loads((out / "results.json").read_text(encoding="utf-8"))
    old = json.loads(committed.read_text(encoding="utf-8"))

    def strip(obj):
        if isinstance(obj, dict):
            return {k: strip(v) for k, v in obj.items()
                    if k != "production_matchers_available"}
        if isinstance(obj, list):
            return [strip(v) for v in obj]
        return obj

    assert strip(fresh) == strip(old)
    # The committed artifact records the state of the workspace it was
    # generated in; the fresh run records this one.
    assert fresh["scope"]["production_matchers_available"] is not None


def test_the_raw_artifacts_match_their_recorded_hashes():
    """The published hashes are the hashes of the shipped rows."""
    import hashlib
    res = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    frames = [json.loads(line) for line in
              (HERE / "raw" / "frames.jsonl").read_text(encoding="utf-8").splitlines()]
    clips = [json.loads(line) for line in
             (HERE / "raw" / "clips.jsonl").read_text(encoding="utf-8").splitlines()]
    raw_sha = hashlib.sha256(
        "\n".join(json.dumps(f, sort_keys=True) for f in frames).encode()
    ).hexdigest()
    clip_sha = hashlib.sha256(
        "\n".join(json.dumps(c, sort_keys=True) for c in clips).encode()
    ).hexdigest()
    assert raw_sha == res["raw_sha256"]
    assert clip_sha == res["clip_sha256"]


def test_the_harness_needs_no_credentials_or_network():
    """No key, no URL, no socket. The harness must run offline."""
    source = (HERE / "eval_decoy_roster.py").read_text(encoding="utf-8")
    for banned in ("http://", "https://", "urllib", "requests", "socket",
                   "api_key", "API_KEY"):
        assert banned not in source, f"{banned} appears in the harness"


def test_the_artifacts_are_byte_identical_to_a_second_run(tmp_path):
    """The raw rows are reproducible too, not just the aggregate."""
    out = tmp_path / "out"
    proc = subprocess.run(
        [sys.executable, "eval_decoy_roster.py", "--out", str(out)],
        cwd=HERE, capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stderr
    for name in ("raw/frames.jsonl", "raw/clips.jsonl"):
        assert (out / name).read_bytes() == (HERE / name).read_bytes()
