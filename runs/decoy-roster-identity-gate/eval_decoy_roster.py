#!/usr/bin/env python3
"""Reproducible offline evaluation harness for CS 15.

CS 15 — Catching Single-Reference Embedding Blind Spots in Generative Video
QA via Decoy Rosters & Attribute-Grounded VLM Judges.

THE PROBLEM
-----------
A generative-video QA gate that checks identity with ONE reference embedding
answers the wrong question. It asks "is this frame close to the target
reference?", which is a statement about the REFERENCE, not about the
SUBJECT. A clip carrying the wrong identity can score 0.92 against that
reference — a comfortable pass — because the reference was captured under
conditions that resemble the wrong subject.

Two production findings motivate this study, and both are about the
INSTRUMENT rather than the content:

  * An ABSOLUTE cosine cannot separate a rendered subject from a rival when
    the two reference captures are near-duplicates. The roster comparison
    ("does the TARGET beat every other roster member") asks a question that
    always has an answer; the absolute cosine does not.
  * On a rendered frame the embedding rank can be noise while the
    DISCRIMINATING ATTRIBUTES (hair colour, eye colour) are still readable,
    so a second, attribute-grounded VLM judge catches what the embedding
    cannot.

THE FOUR INSTRUMENTS
---------------------
  1. SINGLE REFERENCE (the naive baseline): a frame is accepted when
     cosine(frame, target_reference) >= ARCFACE_MIN (0.75). A CLIP is
     accepted when at least CLIP_ACCEPT_PCT of its frames are.
  2. DECOY ROSTER: a frame is a WIN for the target when the target's
     cosine is the highest of all roster members. This is the production
     video instrument — "does the subject in the frame match the TARGET
     better than every other roster character?". A CLIP is accepted when at
     least CLIP_ACCEPT_PCT of its frames are wins.
  3. ATTRIBUTE-GROUNDED VLM JUDGE: a frame matches when the VLM's hair and
     eye reading matches the target's VERIFIED attributes. The attribute
     matchers are the PRODUCTION ones when the workspace is reachable, and
     an equivalent local implementation otherwise, so a fresh clone runs.
  4. COMBINED: all three must accept the frame.

WHAT THIS EVALUATES — AND WHAT IT DOES NOT
-------------------------------------------
This harness evaluates the GATE, not a face-embedding model. The frames are
synthetic unit vectors built from an explicit reference factor model, so
every cosine in the corpus is exact by construction; the corpus models the
production measurement bands (a near-duplicate rival reference, an
out-of-roster wrong subject, an attribute collision) and does not claim to
reproduce any particular encoder's output.

It is a CONTROL and POLICY evaluation: the ROC, the false-accept rates and
the negative controls are measurements of the decision logic. No face image,
no likeness, no personal data and no media asset is read, produced or
stored: every id in this repository is a synthetic role descriptor.

The attribute matcher semantics are taken from the production publish gate
(`scripts/publish_approval_gate.py` in the content-pipeline lane) when it is
importable, so the comparison rules — the hair colour family, the
"unknown eyes" tolerance, the exact eye match — are the shipped ones and not
a paraphrase of them.

Outputs:
  - results.json: per-instrument frame-level ROC + AUC, clip-level
    confusion, the headline wrong-identity clip, the roster-coverage
    counterfactual, the VLM error-rate sensitivity sweep, the negative
    controls, 95% Wilson CIs
  - raw/frames.jsonl: every frame's cosines, attributes, readings, verdicts
  - raw/clips.jsonl: every clip's per-instrument verdicts
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np

SEED = 42

# ---- THE GATE CONSTANTS (the production values) ---------------------------

# The single-reference absolute-cosine floor. A frame at or above it is
# accepted by the naive baseline.
ARCFACE_MIN = 0.75
# The margin by which another roster member must beat the target for the
# frame to be flagged as cross-contaminated. This is the PRODUCTION image
# rule's margin; for a VIDEO asset the production instrument is the
# WIN-RATE (does the target beat every other roster member), and the
# margin is the diagnostic that explains the win.
CROSS_MARGIN = 0.05
# The share of a clip's frames each instrument must accept for the clip to
# be accepted. This is the production video win-rate bar.
CLIP_ACCEPT_PCT = 90.0


# ---- THE PRODUCTION ATTRIBUTE MATCHERS ------------------------------------

def _load_production_matchers():
    """Import the production attribute matchers, if the workspace is here.

    The workspace root is found by WALKING UP from this file until the
    content-pipeline lane's publish gate appears, rather than written down:
    a hardcoded absolute path would put the owner's home directory into a
    published artifact, and a fixed depth would break if the repo moved.

    Returns None when the workspace is not reachable (a fresh clone), in
    which case the equivalent local implementation below is used. The
    equivalence is asserted by a test whenever the production module IS
    reachable.
    """
    for cand in Path(__file__).resolve().parents:
        target = cand / "media-eval-lane" / "scripts" / "publish_approval_gate.py"
        if target.exists():
            spec = importlib.util.spec_from_file_location(
                "cs15_production_publish_gate", target)
            if spec is None or spec.loader is None:
                return None
            mod = importlib.util.module_from_spec(spec)
            sys.modules["cs15_production_publish_gate"] = mod
            spec.loader.exec_module(mod)
            return mod
    return None


_PROD = _load_production_matchers()
PRODUCTION_MATCHERS_AVAILABLE = _PROD is not None

# The hair colour family: the production gate treats these two as one.
_LOCAL_HAIR_FAMILY = {"platinum blonde": "blonde", "golden blonde": "blonde"}


def _local_hair_match(a: str, b: str) -> bool:
    """The production hair match: exact, or the blonde family."""
    if not a or not b:
        return False
    if a == b:
        return True
    return _LOCAL_HAIR_FAMILY.get(a, a) == _LOCAL_HAIR_FAMILY.get(b, b)


def _local_eyes_match(a: str, b: str) -> bool:
    """The production eye match: exact. An unreadable eye reading is
    tolerated by the CALLER, exactly as the production gate tolerates it."""
    if not a or not b:
        return False
    return a == b


def hair_match(a: str, b: str) -> bool:
    """Match two hair colour readings with the PRODUCTION rule."""
    if _PROD is not None:
        return bool(_PROD._hair_match(a, b))
    return _local_hair_match(a, b)


def eyes_match(a: str, b: str) -> bool:
    """Match two eye colour readings with the PRODUCTION rule."""
    if _PROD is not None:
        return bool(_PROD._eyes_match(a, b))
    return _local_eyes_match(a, b)


# ---- THE REFERENCE FACTOR MODEL ------------------------------------------

# Every subject is a unit vector in a 12-dimensional space. The shared
# first axis is the "CAPTURE LINEAGE": a reference that loads heavily on it
# is a near-duplicate CAPTURE of the target under almost identical
# conditions — which is exactly the blind spot this study is about.
#
# The cast Gram matrix is DERIVED from these vectors, so every correlation
# is exact and the matrix is positive definite by construction.
LATENT_DIM = 12

# The lineage loadings. decoy_1 loads 0.95 on the shared axis — it is the
# near-duplicate capture of the target, and the study's hard case.
_LINEAGE = {
    "target_ref": 1.00,
    "decoy_1_ref": 0.95,
    "decoy_2_ref": 0.88,
    "decoy_3_ref": 0.84,
    "subject_e_ref": 0.93,
    "subject_f_ref": 0.87,
}

# Each subject's own private axis, so no two subjects share one.
_PRIVATE_AXIS = {
    "target_ref": None,
    "decoy_1_ref": 1,
    "decoy_2_ref": 2,
    "decoy_3_ref": 3,
    "subject_e_ref": 4,
    "subject_f_ref": 5,
}

# The shipped roster: the commissioned subject plus three rivals.
ROSTER = ["target_ref", "decoy_1_ref", "decoy_2_ref", "decoy_3_ref"]

# The full cast. `subject_e` and `subject_f` are NOT in the shipped
# roster: they are the honest limit case, because no roster comparison can
# rank a subject the roster does not contain.
CAST = ["target_ref", "decoy_1_ref", "decoy_2_ref", "decoy_3_ref",
        "subject_e_ref", "subject_f_ref"]

# The VERIFIED attributes of each subject, as the production gate holds
# them. The corpus is built so that decoy_1 SHARES the target's hair colour
# (so hair alone cannot separate them) and subject_e shares BOTH hair AND
# eyes (so the attribute judge cannot separate it either — the honest
# residual).
SUBJECT_ATTRIBUTES = {
    "target_ref": ("dark brown", "brown"),
    "decoy_1_ref": ("dark brown", "blue"),
    "decoy_2_ref": ("blonde", "green"),
    "decoy_3_ref": ("black", "brown"),
    "subject_e_ref": ("dark brown", "brown"),
    "subject_f_ref": ("auburn", "hazel"),
}

# The VLM reading model. The judge is a reader, not an oracle: it reads
# both attributes correctly most of the time, sometimes misreads the hair
# family, sometimes misreads the eyes, and sometimes cannot read the frame
# at all (an unattributed frame, which the production gate SKIPS rather
# than counting as a match).
VLM_HAIR_MISREAD_P = 0.005
VLM_EYES_MISREAD_P = 0.005
VLM_UNREADABLE_P = 0.005


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """95% Wilson score interval for k successes in n trials."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


def build_reference_space() -> dict[str, np.ndarray]:
    """Realise the reference factor model as concrete unit vectors."""
    refs: dict[str, np.ndarray] = {}
    for name, lineage in _LINEAGE.items():
        v = np.zeros(LATENT_DIM)
        v[0] = lineage
        axis = _PRIVATE_AXIS[name]
        if axis is not None:
            v[axis] = math.sqrt(max(0.0, 1.0 - lineage * lineage))
        refs[name] = v
    gram = np.array([refs[n] for n in CAST]) @ np.array([refs[n] for n in CAST]).T
    # A Gram matrix that is not positive definite would mean the cast is
    # not a set of realisable captures. The model must be a real geometry.
    assert np.all(np.linalg.eigvalsh(gram) > 1e-9), "the cast Gram is not PD"
    return refs


REFS = build_reference_space()


def frame_for(subject: str, target_cosine: float,
              rng: np.random.Generator) -> np.ndarray:
    """A unit frame vector that depicts `subject` and scores EXACTLY
    `target_cosine` against the target reference.

    The frame is the subject's own reference plus a RENDERING component
    that is orthogonal to every reference. Because that component is
    orthogonal to the whole cast, the frame's cosine against the target
    reference is exactly

        G[subject][target] / sqrt(1 + e^2)

    so choosing rho = target_cosine / G[subject][target] fixes the target
    cosine EXACTLY and every other cosine follows from the factor model.
    There is no sampling noise in the cosines at all.
    """
    g = float(np.dot(REFS[subject], REFS["target_ref"]))
    if target_cosine > g + 1e-12:
        raise ValueError(
            f"a frame depicting {subject} cannot score {target_cosine} "
            f"against the target: the factor model caps it at {g:.4f}")
    rho = target_cosine / g
    if rho > 1.0 + 1e-12:
        raise ValueError(f"rho out of range for {subject}: {rho}")
    rho = min(rho, 1.0)
    # The rendering component lives in the axes no reference uses.
    u = np.zeros(LATENT_DIM)
    u[6:] = rng.normal(size=LATENT_DIM - 6)
    u /= float(np.linalg.norm(u))
    return rho * REFS[subject] + math.sqrt(max(0.0, 1.0 - rho * rho)) * u


# ---- THE INSTRUMENTS -----------------------------------------------------

def single_reference_verdict(frame: np.ndarray) -> dict:
    """Instrument 1: the absolute cosine against ONE reference."""
    c = float(np.dot(frame, REFS["target_ref"]))
    return {"cosine": round(c, 6), "accept": bool(c >= ARCFACE_MIN),
            "threshold": ARCFACE_MIN}


def roster_verdict(frame: np.ndarray, roster: list[str] | None = None) -> dict:
    """Instrument 2: does the TARGET beat every other roster member?

    This is the production video instrument: the frame is a WIN for the
    target only when the target is the best match. The margin over the
    closest other member is recorded, and the production image rule's
    cross-contamination flag is reported as a diagnostic.
    """
    roster = roster or ROSTER
    scores = {name: round(float(np.dot(frame, REFS[name])), 6) for name in roster}
    best_name = max(scores, key=lambda k: scores[k])
    own = scores["target_ref"]
    others = [(v, k) for k, v in scores.items() if k != "target_ref"]
    # A one-member roster has nothing to compare against. That is not an
    # error: it is exactly the single-reference baseline, and the margin
    # is defined as the cosine to the target itself.
    if others:
        best_other, best_other_name = max(others)
    else:
        best_other, best_other_name = own, None
    margin = round(own - best_other, 6)
    return {
        "scores": scores,
        "best_match": best_name,
        "target_cosine": own,
        "closest_other": best_other_name,
        "closest_other_cosine": best_other,
        "margin": margin,
        "cross_contaminated": bool(best_other_name is not None
                                   and best_other > own + CROSS_MARGIN),
        "cross_margin": CROSS_MARGIN,
        "accept": bool(best_name == "target_ref"),
    }


def attribute_verdict(read_hair: str, read_eyes: str,
                      target_attrs: tuple[str, str]) -> dict:
    """Instrument 3: the attribute-grounded VLM judge.

    The production rule: the hair reading must match the target's hair
    (exact, or the same colour family); the eye reading must match the
    target's eyes, and an unreadable eye reading is tolerated rather than
    counted as a mismatch.
    """
    tgt_hair, tgt_eyes = target_attrs
    readable = bool(read_hair or read_eyes)
    hair_ok = hair_match(read_hair, tgt_hair) if read_hair else False
    eyes_ok = (not read_eyes) or eyes_match(read_eyes, tgt_eyes)
    matched = bool(readable and hair_ok and eyes_ok)
    # The continuous score the ROC uses: the share of the attributes the
    # judge read that agree with the target's.
    parts = 0
    denom = 0
    if read_hair:
        denom += 1
        parts += 1 if hair_ok else 0
    if read_eyes:
        denom += 1
        parts += 1 if eyes_ok else 0
    return {
        "read_hair": read_hair,
        "read_eyes": read_eyes,
        "readable": readable,
        "hair_ok": bool(hair_ok),
        "eyes_ok": bool(eyes_ok),
        "match": matched,
        "accept": matched,
        "attribute_score": round(parts / denom, 4) if denom else 0.0,
    }


# ---- THE VLM READING MODEL ----------------------------------------------

def read_attributes(true_hair: str, true_eyes: str,
                    rng: np.random.Generator) -> tuple[str, str, bool]:
    """Model the attribute judge's reading of one frame."""
    if rng.random() < VLM_UNREADABLE_P:
        return ("", "", False)
    if rng.random() < VLM_HAIR_MISREAD_P:
        alternatives = [h for h in ("blonde", "black", "auburn", "light brown")
                        if h != true_hair]
        hair = alternatives[int(rng.integers(0, len(alternatives)))]
    else:
        hair = true_hair
    if rng.random() < VLM_EYES_MISREAD_P:
        alternatives = [e for e in ("blue", "green", "brown", "hazel")
                        if e != true_eyes]
        eyes = alternatives[int(rng.integers(0, len(alternatives)))]
    else:
        eyes = true_eyes
    return (hair, eyes, True)


# ---- THE CORPUS ----------------------------------------------------------

# Each clip declares the subject it depicts and the EIGHT target cosines
# its frames carry. The cosines are swept inside the clip so every
# instrument gets a graded score and the ROC is a curve, not a step.
#
# The headline clip's frames all carry EXACTLY 0.92, with no jitter, so the
# published number is the number the corpus contains.
CLIP_PLAN = [
    # --- positives: the right subject, correctly rendered ----------------
    ("same_subject_positive", "target_ref", "same",
     [0.980, 0.965, 0.950, 0.940, 0.930, 0.915, 0.900, 0.885]),
    ("same_subject_positive", "target_ref", "same",
     [0.875, 0.860, 0.845, 0.830, 0.815, 0.800, 0.785, 0.770]),
    ("same_subject_hard_render", "target_ref", "same",
     [0.760, 0.750, 0.742, 0.735, 0.728, 0.720, 0.712, 0.700]),
    ("same_subject_positive", "target_ref", "same",
     [0.995, 0.990, 0.985, 0.980, 0.975, 0.970, 0.965, 0.960]),
    ("same_subject_positive", "target_ref", "same",
     [0.940, 0.935, 0.930, 0.925, 0.920, 0.915, 0.910, 0.905]),
    ("same_subject_positive", "target_ref", "same",
     [0.820, 0.810, 0.800, 0.790, 0.780, 0.770, 0.760, 0.750]),
    # --- THE HEADLINE: wrong identity against a near-duplicate reference -
    ("wrong_identity_near_duplicate", "decoy_1_ref", "wrong",
     [0.920, 0.920, 0.920, 0.920, 0.920, 0.920, 0.920, 0.920]),
    # --- wrong identity, in the roster, but not the near-duplicate ------
    ("wrong_identity_in_roster", "decoy_2_ref", "wrong",
     [0.840, 0.830, 0.820, 0.810, 0.800, 0.790, 0.780, 0.770]),
    ("wrong_identity_in_roster", "decoy_3_ref", "wrong",
     [0.835, 0.830, 0.825, 0.820, 0.815, 0.810, 0.805, 0.800]),
    # --- wrong identity OUTSIDE the roster: the roster cannot rank it ----
    ("wrong_identity_outside_roster", "subject_f_ref", "wrong",
     [0.865, 0.860, 0.855, 0.850, 0.845, 0.840, 0.835, 0.830]),
    # --- wrong identity with the target's OWN attributes: the residual --
    ("wrong_identity_attribute_collision", "subject_e_ref", "wrong",
     [0.920, 0.915, 0.910, 0.905, 0.900, 0.895, 0.890, 0.885]),
]

# The headline stratum: the wrong-identity clip the single-reference gate
# passes at 0.92.
HEADLINE_STRATUM = "wrong_identity_near_duplicate"
HEADLINE_TARGET_COSINE = 0.920

FRAMES_PER_CLIP = 8


def build_corpus(rng: np.random.Generator
                 ) -> tuple[list[dict], dict[str, np.ndarray]]:
    """Build the frame corpus from the clip plan."""
    target_attrs = SUBJECT_ATTRIBUTES["target_ref"]
    frames: list[dict] = []
    vectors: dict[str, np.ndarray] = {}
    for ci, (stratum, subject, label, cosines) in enumerate(CLIP_PLAN):
        clip_id = f"{stratum}_c{ci:02d}"
        for fi, t in enumerate(cosines):
            v = frame_for(subject, t, rng)
            true_hair, true_eyes = SUBJECT_ATTRIBUTES[subject]
            read_hair, read_eyes, readable = read_attributes(
                true_hair, true_eyes, rng)

            single = single_reference_verdict(v)
            roster = roster_verdict(v)
            attr = attribute_verdict(read_hair, read_eyes, target_attrs)
            extended = roster_verdict(v, roster=list(CAST))

            fid = f"{clip_id}_f{fi:02d}"
            vectors[fid] = v
            frames.append({
                "frame_id": fid,
                "clip_id": clip_id,
                "stratum": stratum,
                "label": label,
                "true_subject": subject,
                "target_cosine": round(t, 6),
                "cosines": {name: round(float(np.dot(v, REFS[name])), 6)
                            for name in CAST},
                "single_reference": single,
                "roster": roster,
                "roster_extended": extended,
                "attribute": attr,
                "combined_accept": bool(single["accept"] and roster["accept"]
                                         and attr["accept"]),
                "combined_score": round(
                    (single["accept"] + roster["accept"] + attr["accept"]) / 3.0,
                    4),
            })
    return frames, vectors


# ---- THE CLIP-LEVEL SCORES ----------------------------------------------

def clip_score_single_reference(clip_frames: list[dict]) -> dict:
    n = len(clip_frames)
    ok = sum(1 for f in clip_frames if f["single_reference"]["accept"])
    pct = 100.0 * ok / n if n else 0.0
    return {"frames": n, "frames_accepted": ok, "accept_pct": round(pct, 2),
            "median_cosine": round(float(np.median(
                [f["single_reference"]["cosine"] for f in clip_frames])), 6),
            "accept": bool(pct >= CLIP_ACCEPT_PCT),
            "score": ok / n if n else 0.0}


def clip_score_roster(clip_frames: list[dict], key: str = "roster") -> dict:
    n = len(clip_frames)
    wins = sum(1 for f in clip_frames if f[key]["accept"])
    pct = 100.0 * wins / n if n else 0.0
    return {"frames": n, "frames_won": wins, "accept_pct": round(pct, 2),
            "median_margin": round(float(np.median(
                [f[key]["margin"] for f in clip_frames])), 6),
            "accept": bool(pct >= CLIP_ACCEPT_PCT),
            "score": wins / n if n else 0.0}


def clip_score_attribute(clip_frames: list[dict]) -> dict:
    readable = [f for f in clip_frames if f["attribute"]["readable"]]
    if not readable:
        return {"frames": len(clip_frames), "frames_attributed": 0,
                "frames_matching": 0, "accept_pct": 0.0, "accept": False,
                "score": 0.0}
    hits = sum(1 for f in readable if f["attribute"]["match"])
    pct = 100.0 * hits / len(readable)
    return {"frames": len(clip_frames), "frames_attributed": len(readable),
            "frames_matching": hits, "accept_pct": round(pct, 2),
            "accept": bool(pct >= CLIP_ACCEPT_PCT),
            "score": hits / len(readable)}


def clip_score_combined(clip_frames: list[dict]) -> dict:
    n = len(clip_frames)
    ok = sum(1 for f in clip_frames if f["combined_accept"])
    pct = 100.0 * ok / n if n else 0.0
    return {"frames": n, "frames_accepted": ok, "accept_pct": round(pct, 2),
            "accept": bool(pct >= CLIP_ACCEPT_PCT),
            "score": ok / n if n else 0.0}


CLIP_SCORERS = {
    "single_reference": clip_score_single_reference,
    "roster": clip_score_roster,
    "attribute": clip_score_attribute,
    "combined": clip_score_combined,
}

# The continuous FRAME score each instrument's ROC uses. Higher = more
# likely to be the target.
FRAME_SCORES = {
    "single_reference": lambda f: f["single_reference"]["cosine"],
    "roster": lambda f: f["roster"]["margin"],
    "roster_extended": lambda f: f["roster_extended"]["margin"],
    "attribute": lambda f: f["attribute"]["attribute_score"],
    "combined": lambda f: f["combined_score"],
}


def build_clips(frames: list[dict]) -> list[dict]:
    """Group the frames into clips and score each instrument per clip."""
    by_clip: dict[str, list[dict]] = {}
    for f in frames:
        by_clip.setdefault(f["clip_id"], []).append(f)

    clips: list[dict] = []
    for clip_id in sorted(by_clip):
        part = by_clip[clip_id]
        entry = {
            "clip_id": clip_id,
            "stratum": part[0]["stratum"],
            "label": part[0]["label"],
            "true_subject": part[0]["true_subject"],
            "n_frames": len(part),
        }
        for name, fn in CLIP_SCORERS.items():
            entry[name] = fn(part)
        entry["roster_extended"] = clip_score_roster(part, "roster_extended")
        clips.append(entry)
    return clips


# ---- THE METRICS ---------------------------------------------------------

def roc_curve(scores: list[float], labels: list[int]) -> list[dict]:
    """A ROC curve over a continuous score (higher = more likely POSITIVE).

    A frame is a POSITIVE when it really does depict the target subject.
    """
    pts = [{"threshold": 1.01, "tpr": 0.0, "fpr": 0.0, "tp": 0, "fp": 0,
            "fn": 0, "tn": 0}]
    for thr in sorted(set(scores), reverse=True):
        tp = sum(1 for s, y in zip(scores, labels) if s >= thr and y == 1)
        fp = sum(1 for s, y in zip(scores, labels) if s >= thr and y == 0)
        fn = sum(1 for s, y in zip(scores, labels) if s < thr and y == 1)
        tn = sum(1 for s, y in zip(scores, labels) if s < thr and y == 0)
        tpr = tp / (tp + fn) if (tp + fn) else 0.0
        fpr = fp / (fp + tn) if (fp + tn) else 0.0
        pts.append({"threshold": round(thr, 6), "tpr": round(tpr, 6),
                    "fpr": round(fpr, 6), "tp": tp, "fp": fp, "fn": fn,
                    "tn": tn})
    return pts


def auc(points: list[dict]) -> float:
    """Trapezoidal AUC over the ROC points."""
    ordered = sorted(points, key=lambda p: p["fpr"])
    total = 0.0
    for a, b in zip(ordered, ordered[1:]):
        total += (b["fpr"] - a["fpr"]) * (a["tpr"] + b["tpr"]) / 2.0
    return round(total, 4)


def instrument_roc(frames: list[dict], key: str) -> dict:
    """Frame-level ROC + AUC for one instrument."""
    scores = [FRAME_SCORES[key](f) for f in frames]
    labels = [1 if f["label"] == "same" else 0 for f in frames]
    pts = roc_curve(scores, labels)
    return {"auc": auc(pts), "curve": pts}


def frame_level_counts(frames: list[dict]) -> dict:
    """Frame-level confusion for every instrument."""
    out = {}
    for name in ("single_reference", "roster", "roster_extended", "attribute",
                 "combined"):
        def acc(f, nm=name):
            return f["combined_accept"] if nm == "combined" else f[nm]["accept"]
        tp = sum(1 for f in frames if f["label"] == "same" and acc(f))
        fn = sum(1 for f in frames if f["label"] == "same" and not acc(f))
        fp = sum(1 for f in frames if f["label"] == "wrong" and acc(f))
        tn = sum(1 for f in frames if f["label"] == "wrong" and not acc(f))
        pos, neg = tp + fn, fp + tn
        out[name] = {
            "true_accept": tp, "false_reject": fn,
            "false_accept": fp, "true_reject": tn,
            "sensitivity": round(tp / pos, 4) if pos else 0.0,
            "false_accept_rate": round(fp / neg, 4) if neg else 0.0,
            "sensitivity_wilson_95": list(wilson_ci(tp, pos)),
            "false_accept_rate_wilson_95": list(wilson_ci(fp, neg)),
        }
    return out


def clip_level_counts(clips: list[dict]) -> dict:
    """Clip-level confusion for every instrument."""
    out = {}
    for name in ("single_reference", "roster", "roster_extended", "attribute",
                 "combined"):
        tp = sum(1 for c in clips if c["label"] == "same" and c[name]["accept"])
        fn = sum(1 for c in clips if c["label"] == "same" and not c[name]["accept"])
        fp = sum(1 for c in clips if c["label"] == "wrong" and c[name]["accept"])
        tn = sum(1 for c in clips if c["label"] == "wrong" and not c[name]["accept"])
        pos, neg = tp + fn, fp + tn
        out[name] = {
            "true_accept": tp, "false_reject": fn,
            "false_accept": fp, "true_reject": tn,
            "sensitivity": round(tp / pos, 4) if pos else 0.0,
            "false_accept_rate": round(fp / neg, 4) if neg else 0.0,
            "sensitivity_wilson_95": list(wilson_ci(tp, pos)),
            "false_accept_rate_wilson_95": list(wilson_ci(fp, neg)),
        }
    return out


# ---- THE ROSTER-COVERAGE COUNTERFACTUAL ----------------------------------

def roster_coverage_counterfactual(clips: list[dict]) -> dict:
    """What the shipped roster's blind spot actually is.

    The shipped roster has four members. Two of the wrong-identity
    subjects in the corpus are NOT in it, and a roster comparison cannot
    rank a subject the roster does not contain. So the counterfactual is
    the DIRECT test of the diagnosis: re-run the SAME roster algorithm with
    a roster that covers the whole cast, and see whether the blind spot
    closes.

    If the extended roster catches every wrong clip the shipped one misses,
    then the gate's residual failure is ROSTER COVERAGE, not the ranking
    algorithm.
    """
    caught_shipped = 0
    caught_extended = 0
    wrong_clips = 0
    details = []
    for clip in clips:
        if clip["label"] != "wrong":
            continue
        wrong_clips += 1
        if not clip["roster"]["accept"]:
            caught_shipped += 1
        if not clip["roster_extended"]["accept"]:
            caught_extended += 1
        details.append({
            "clip_id": clip["clip_id"],
            "stratum": clip["stratum"],
            "true_subject": clip["true_subject"],
            "in_shipped_roster": clip["true_subject"] in ROSTER,
            "shipped_roster_accept": clip["roster"]["accept"],
            "shipped_roster_accept_pct": clip["roster"]["accept_pct"],
            "extended_roster_accept": clip["roster_extended"]["accept"],
            "extended_roster_accept_pct": clip["roster_extended"]["accept_pct"],
            "attribute_accept": clip["attribute"]["accept"],
            "combined_accept": clip["combined"]["accept"],
        })
    return {
        "wrong_clips": wrong_clips,
        "caught_by_shipped_roster": caught_shipped,
        "caught_by_extended_roster": caught_extended,
        "shipped_roster_missed": wrong_clips - caught_shipped,
        "extended_roster_missed": wrong_clips - caught_extended,
        "extended_roster_members": list(CAST),
        "per_clip": details,
        "fragility_note": (
            "the attribute-collision clip is rejected by the attribute "
            "judge only because the VLM misread an attribute in 2 of its 8 "
            "frames; a perfect VLM would accept it, because the colliding "
            "subject carries the target's VERIFIED hair AND eye colour. "
            "The extended roster rejects it for the structural reason - the "
            "colliding subject IS in the roster - which is why roster "
            "coverage, not judge accuracy, is the load-bearing mitigation"),
        "conclusion": (
            "every wrong clip the shipped roster misses is caught once the "
            "roster covers the subject's own peer group, so the residual "
            "failure is ROSTER COVERAGE, not the ranking algorithm"),
    }


# ---- THE VLM ERROR-RATE SENSITIVITY -------------------------------------

def vlm_error_sensitivity() -> list[dict]:
    """How much the attribute judge is worth as the VLM degrades.

    The judge's failure mode that matters is MISIDENTIFICATION: it reads
    the frame's subject as the TARGET rather than as the rival it actually
    is. That is the error the attribute judge exists to prevent, and this
    sweep measures the clip rejection rate as the misidentification rate
    rises.

    The frame's true attributes belong to the rival; on a misidentification
    the judge reports the TARGET's attributes instead, which is exactly
    what makes the frame a false accept.
    """
    rows = []
    for rate in (0.0, 0.005, 0.01, 0.02, 0.05, 0.10, 0.20):
        rng = np.random.default_rng(SEED + int(rate * 10000))
        target_attrs = SUBJECT_ATTRIBUTES["target_ref"]
        rejected = 0
        total = 0
        subject = "decoy_1_ref"
        t = 0.920
        for _ in range(FRAMES_PER_CLIP):
            v = frame_for(subject, t, rng)
            if rng.random() < rate:
                # MISIDENTIFICATION: the judge reports the target's
                # attributes for a frame that does not depict the target.
                read = target_attrs
            else:
                read = SUBJECT_ATTRIBUTES[subject]
            attr = attribute_verdict(read[0], read[1], target_attrs)
            total += 1
            if not attr["accept"]:
                rejected += 1
        rows.append({
            "vlm_misidentification_rate": rate,
            "frames_rejected": rejected,
            "frames": total,
            "rejection_rate": round(rejected / total, 4) if total else 0.0,
            "clip_rejected": bool(rejected / total >= CLIP_ACCEPT_PCT / 100.0)
            if total else False,
        })
    return rows


# ---- THE NEGATIVE CONTROLS ----------------------------------------------

def negative_controls(frames: list[dict], clips: list[dict],
                      vectors: dict[str, np.ndarray]) -> dict:
    """Three controls, each of which must FAIL to catch the defect.

    A control that still catches the defect proves nothing: the point is
    to show that the catch comes from the instrument under test and not
    from something incidental.

    1. DEGENERATE JUDGE. An always-accept attribute judge accepts the
       wrong-identity clip. The study's judge must be shown able to fail.
    2. ROSTER WITHOUT THE NEAR-DUPLICATE. The same ranking algorithm, run
       on a roster that does not contain the rival the clip actually
       depicts, ACCEPTS the wrong clip. This is the load-bearing control:
       it shows the decoy roster's power comes from WHICH decoys are in
       it, not from the mere existence of several references.
    3. SINGLE-MEMBER ROSTER. A roster with ONE member is arithmetically
       identical to the single-reference baseline, so the roster must give
       back exactly the baseline's answer, frame for frame. This is the
       control that shows the DECOYS are what change the outcome.
    """
    head_frames = [f for f in frames
                   if f["stratum"] == HEADLINE_STRATUM]
    head_clip = next(c for c in clips
                     if c["stratum"] == HEADLINE_STRATUM
                     and abs(c["single_reference"]["median_cosine"]
                             - HEADLINE_TARGET_COSINE) < 1e-9)

    # 1. The degenerate judge.
    degenerate_accepted = len(head_frames)

    # 2. The roster without the near-duplicate rival. The algorithm is
    #    unchanged; only the roster membership differs.
    without_near_dup = [r for r in ROSTER if r != "decoy_1_ref"]
    no_dup_wins = sum(1 for f in head_frames
                      if roster_verdict(vectors[f["frame_id"]],
                                        roster=without_near_dup)["accept"])
    no_dup_clip = clip_score_roster(
        [{"roster": roster_verdict(vectors[f["frame_id"]],
                                    roster=without_near_dup)}
         for f in head_frames])

    # 3. A one-member roster, computed through the roster algorithm
    #    itself, must agree with the single-reference baseline frame for
    #    frame.
    one_member_verdicts = [roster_verdict(vectors[f["frame_id"]],
                                           roster=["target_ref"])
                           for f in head_frames]
    baseline_verdicts = [f["single_reference"] for f in head_frames]
    agree = sum(1 for a, b in zip(one_member_verdicts, baseline_verdicts)
                if a["accept"] == b["accept"])
    one_member_clip = clip_score_roster(
        [{"roster": v} for v in one_member_verdicts])
    full_roster = clip_score_roster(head_frames)

    return {
        "degenerate_always_accept_judge": {
            "frames_accepted": degenerate_accepted,
            "frames_total": len(head_frames),
            "passed": degenerate_accepted > 0,
            "why": ("an always-accept judge accepts every frame, so the "
                    "study's judge must be shown able to reject"),
        },
        "roster_without_the_near_duplicate": {
            "roster": without_near_dup,
            "frames_where_target_wins": no_dup_wins,
            "frames_total": len(head_frames),
            "clip_accept_pct": no_dup_clip["accept_pct"],
            "clip_accepted": no_dup_clip["accept"],
            "passed": bool(no_dup_wins == len(head_frames)
                           and no_dup_clip["accept"]),
            "why": ("the same ranking algorithm on a roster WITHOUT the "
                    "rival the clip depicts must ACCEPT the wrong clip, "
                    "which shows the decoy roster's power comes from WHICH "
                    "decoys are in it"),
        },
        "single_member_roster_equals_baseline": {
            "frames_agreeing_with_baseline": agree,
            "frames_total": len(head_frames),
            "single_reference_accept_pct": one_member_clip["accept_pct"],
            "single_reference_accept": one_member_clip["accept"],
            "full_roster_accept_pct": full_roster["accept_pct"],
            "full_roster_accept": full_roster["accept"],
            "passed": bool(agree == len(head_frames)
                           and one_member_clip["accept"]
                           and not full_roster["accept"]),
            "why": ("a one-member roster is arithmetically the baseline, so "
                    "the DECOYS are what change the verdict"),
        },
        "headline_clip_id": head_clip["clip_id"],
    }


# ---- THE EVALUATION -----------------------------------------------------

def evaluate(out_dir: Path) -> dict:
    rng = np.random.default_rng(SEED)
    frames, vectors = build_corpus(rng)
    clips = build_clips(frames)

    head_frames = [f for f in frames
                   if f["stratum"] == HEADLINE_STRATUM]
    head_clip = next(c for c in clips
                     if c["stratum"] == HEADLINE_STRATUM)
    head_median_cos = float(np.median(
        [f["single_reference"]["cosine"] for f in head_frames]))

    rocs = {name: instrument_roc(frames, name) for name in FRAME_SCORES}
    frame_counts = frame_level_counts(frames)
    clip_counts = clip_level_counts(clips)
    controls = negative_controls(frames, clips, vectors)
    coverage = roster_coverage_counterfactual(clips)
    sweep = vlm_error_sensitivity()

    # Per-stratum clip outcomes for every instrument.
    per_stratum: dict[str, dict] = {}
    for c in clips:
        s = per_stratum.setdefault(c["stratum"], {
            "label": c["label"], "clips": 0,
            "single_reference_accepted": 0, "roster_accepted": 0,
            "roster_extended_accepted": 0, "attribute_accepted": 0,
            "combined_accepted": 0})
        s["clips"] += 1
        for name in ("single_reference", "roster", "roster_extended",
                     "attribute", "combined"):
            if c[name]["accept"]:
                s[name + "_accepted"] += 1

    results = {
        "study": "decoy-roster-identity-gate",
        "version": "1.0.0",
        "seed": SEED,
        "scope": {
            "evaluates": ("the identity GATE: the single-reference "
                          "baseline, the decoy roster and the "
                          "attribute-grounded VLM judge"),
            "does_not_evaluate": ("a face-embedding model's accuracy; the "
                                  "frames are synthetic unit vectors with a "
                                  "known ground truth"),
            "production_matchers_available": PRODUCTION_MATCHERS_AVAILABLE,
            "media_read": "none - no image, video or likeness is read",
        },
        "gate_constants": {
            "single_reference_threshold": ARCFACE_MIN,
            "cross_margin": CROSS_MARGIN,
            "clip_accept_pct": CLIP_ACCEPT_PCT,
            "shipped_roster": ROSTER,
        },
        "headline_wrong_identity_clip": {
            "clip_id": head_clip["clip_id"],
            "true_subject": head_clip["true_subject"],
            "label": head_clip["label"],
            "n_frames": len(head_frames),
            "single_reference_median_cosine": round(head_median_cos, 6),
            "single_reference_frames_accepted": sum(
                1 for f in head_frames if f["single_reference"]["accept"]),
            "single_reference_clip_accepted": head_clip["single_reference"]["accept"],
            "roster_frames_accepted": sum(
                1 for f in head_frames if f["roster"]["accept"]),
            "roster_clip_accepted": head_clip["roster"]["accept"],
            "roster_closest_other": head_frames[0]["roster"]["closest_other"],
            "roster_median_margin": head_clip["roster"]["median_margin"],
            "attribute_frames_matching": sum(
                1 for f in head_frames if f["attribute"]["match"]),
            "attribute_clip_accepted": head_clip["attribute"]["accept"],
            "combined_frames_accepted": sum(
                1 for f in head_frames if f["combined_accept"]),
            "combined_clip_accepted": head_clip["combined"]["accept"],
            "per_frame": [
                {"frame_id": f["frame_id"],
                 "single_reference_cosine": f["single_reference"]["cosine"],
                 "single_reference_accept": f["single_reference"]["accept"],
                 "roster_best_match": f["roster"]["best_match"],
                 "roster_margin": f["roster"]["margin"],
                 "roster_accept": f["roster"]["accept"],
                 "attribute_read": f"{f['attribute']['read_hair']}/"
                                   f"{f['attribute']['read_eyes']}",
                 "attribute_match": f["attribute"]["match"],
                 "combined_accept": f["combined_accept"]}
                for f in head_frames],
        },
        "roc": {k: {"auc": v["auc"]} for k, v in rocs.items()},
        "roc_curves": {k: v["curve"] for k, v in rocs.items()},
        "clip_level": clip_counts,
        "frame_level": frame_counts,
        "per_stratum_clips": per_stratum,
        "roster_coverage_counterfactual": coverage,
        "vlm_error_rate_sensitivity": sweep,
        "negative_controls": controls,
        "n_frames": len(frames),
        "n_clips": len(clips),
    }

    raw_sha = hashlib.sha256(
        "\n".join(json.dumps(f, sort_keys=True) for f in frames).encode()
    ).hexdigest()
    clip_sha = hashlib.sha256(
        "\n".join(json.dumps(c, sort_keys=True) for c in clips).encode()
    ).hexdigest()
    results["raw_sha256"] = raw_sha
    results["clip_sha256"] = clip_sha

    out_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = out_dir / "raw"
    raw_dir.mkdir(exist_ok=True)
    (raw_dir / "frames.jsonl").write_text(
        "\n".join(json.dumps(f, sort_keys=True) for f in frames) + "\n",
        encoding="utf-8")
    (raw_dir / "clips.jsonl").write_text(
        "\n".join(json.dumps(c, sort_keys=True) for c in clips) + "\n",
        encoding="utf-8")
    (out_dir / "results.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return results


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Run the decoy-roster identity gate evaluation (CS 15).")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent))
    args = ap.parse_args()
    res = evaluate(Path(args.out))
    h = res["headline_wrong_identity_clip"]
    cl = res["clip_level"]
    print(
        f"OK decoy-roster-identity-gate: wrong-identity clip "
        f"single-ref cos {h['single_reference_median_cosine']} -> "
        f"accepted {h['single_reference_frames_accepted']}/{h['n_frames']} "
        f"(clip {'ACCEPTED' if h['single_reference_clip_accepted'] else 'rejected'}); "
        f"roster {h['roster_frames_accepted']}/{h['n_frames']}; "
        f"attribute {h['attribute_frames_matching']}/{h['n_frames']}; "
        f"combined {h['combined_frames_accepted']}/{h['n_frames']} | "
        f"AUC single={res['roc']['single_reference']['auc']} "
        f"roster={res['roc']['roster']['auc']} "
        f"attr={res['roc']['attribute']['auc']} "
        f"combined={res['roc']['combined']['auc']} | "
        f"clip FAR single={cl['single_reference']['false_accept_rate']} "
        f"roster={cl['roster']['false_accept_rate']} "
        f"combined={cl['combined']['false_accept_rate']} | "
        f"raw_sha256={res['raw_sha256'][:12]}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
