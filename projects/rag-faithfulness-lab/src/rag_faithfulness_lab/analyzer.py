"""Deterministic citation-support judging + metrics.

Method (offline, explainable, no model calls):
  1. Split an answer into sentences; extract citation markers ``[D3.2]``.
  2. A cited claim is SUPPORTED iff, for at least one cited corpus sentence:
     - lexical ratio = |claim content tokens ∩ target tokens| / |claim tokens|
       >= SUPPORT_THRESHOLD, AND
     - numeric fidelity: every number-bearing token of the claim appears in
       the target sentence (catches 412 -> 418 drift that lexical overlap
       alone would forgive).
  3. Metrics come from the HAND-LABELED gold (dataset truth); the analyzer
     additionally reports its own precision/recall against gold, so judge
     agreement is measured, not assumed.

Confusion matrix (cited claims only): gold supported/unsupported x predicted
supported/unsupported -> TP/FP/FN/TN. Uncited assertions are reported
separately as coverage misses (they are neither TP nor FN).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from rag_faithfulness_lab.corpus import CASES, CORPUS, PROFILES

SUPPORT_THRESHOLD = 0.34

_STOPWORDS = frozenset(
    """
    a an the of at in on and to for by was were is are it its this that with
    from every each most has have had be been do does did not no nor so than
    then when while into over under between against using use
    """
    .split()
)

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9.\-]*")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[a-z\])])\.\s+")
_CITE_RE = re.compile(r"\[D(\d+)\.(\d+)\]")


def _tokens(text: str) -> set[str]:
    stripped = (t.rstrip(".-") for t in _TOKEN_RE.findall(text.lower()))
    return {t for t in stripped if len(t) >= 3 and t not in _STOPWORDS}


def _numbers(text: str) -> set[str]:
    return {t.rstrip(".-") for t in _TOKEN_RE.findall(text.lower()) if any(c.isdigit() for c in t)}


@dataclass
class Claim:
    """One answer sentence plus its parsed citations."""

    sentence: str
    cites: tuple[tuple[str, int], ...]  # (doc_id, sentence_no) pairs


def parse_claims(answer: str) -> list[Claim]:
    """Split an answer into sentences and extract ``[D<n>.<m>]`` citations.

    The stored ``sentence`` text has citation markers stripped, so they
    pollute neither the lexical ratio nor the numeric-fidelity set.
    """
    parts = [p.strip() for p in _SENTENCE_SPLIT_RE.split(answer.strip()) if p.strip()]
    claims = []
    for part in parts:
        cites = tuple((f"D{d}", int(n)) for d, n in _CITE_RE.findall(part))
        bare = _CITE_RE.sub("", part).strip()
        if bare.endswith("."):
            bare = bare[:-1].rstrip()
        claims.append(Claim(sentence=bare, cites=cites))
    return claims


def corpus_text(doc_id: str, number: int) -> str:
    return CORPUS[doc_id]["sentences"][number - 1]


def support_ratio(claim: str, target: str) -> float:
    """Lexical overlap ratio of the claim's content tokens against target."""
    ct = _tokens(claim)
    if not ct:
        return 0.0
    return len(ct & _tokens(target)) / len(ct)


def judge_claim(claim: Claim) -> tuple[bool, float, Optional[str]]:
    """Return (supported, best_ratio, best_cite_id) for one parsed claim.

    A claim is supported when ANY cited sentence passes both checks
    (short-circuited). Otherwise the strongest lexical evidence is
    returned (supported=False) for the report's explanation column.
    Uncited claims are (False, 0.0, None) — coverage misses, judged
    separately by the metrics, not by this function's boolean.
    """
    if not claim.cites:
        return False, 0.0, None
    best = (0.0, None)
    for doc_id, number in claim.cites:
        target = corpus_text(doc_id, number)
        ratio = support_ratio(claim.sentence, target)
        numbers_ok = _numbers(claim.sentence) <= _numbers(target)
        if numbers_ok and ratio >= SUPPORT_THRESHOLD:
            return True, ratio, f"{doc_id}.{number}"
        if ratio > best[0]:
            best = (ratio, f"{doc_id}.{number}")
    return False, best[0], best[1]


def _band(score: float) -> str:
    """Map a composite score onto the portfolio's five bands."""
    if score >= 0.95:
        return "ceiling"
    if score >= 0.80:
        return "strong"
    if score >= 0.60:
        return "developing"
    if score >= 0.40:
        return "weak"
    return "breaking"


def analyze_profile(profile: str) -> dict:
    """Score one answer profile across all cases.

    Returns per-case judgements plus aggregate metrics computed from the
    hand-labeled gold, and analyzer-vs-gold agreement (precision/recall).
    """
    per_case = []
    tp = fp = fn = tn = 0
    gold_supported = gold_unsupported = cited = total_sentences = 0
    pred_tp = pred_fp = pred_fn = pred_tn = 0

    for case in CASES:
        answer = case["answers"][profile]
        gold = case["gold"][profile]
        claims = parse_claims(answer)
        assert len(claims) == len(gold), f"gold/answer misalignment in {case['id']}"
        rows = []
        for claim, g in zip(claims, gold):
            supported_pred, ratio, cite_id = judge_claim(claim)
            if g is None:  # uncited assertion
                rows.append(
                    {
                        "sentence": claim.sentence,
                        "gold": None,
                        "predicted": None,
                        "ratio": ratio,
                        "cite": cite_id,
                        "status": "uncited",
                    }
                )
                total_sentences += 1
                cited += 1 if claim.cites else 0
                continue
            total_sentences += 1
            cited += 1 if claim.cites else 0
            if g:
                gold_supported += 1
            else:
                gold_unsupported += 1
            # confusion matrix on cited claims (gold x predicted)
            if g and supported_pred:
                tp += 1
                pred_tp += 1
            elif g and not supported_pred:
                fn += 1
                pred_fn += 1
            elif not g and supported_pred:
                fp += 1
                pred_fp += 1
            else:
                tn += 1
                pred_tn += 1
            rows.append(
                {
                    "sentence": claim.sentence,
                    "gold": g,
                    "predicted": supported_pred,
                    "ratio": round(ratio, 4),
                    "cite": cite_id,
                    "status": "supported" if g else ("number-or-lexical-drift" if claim.cites else "uncited"),
                }
            )
        per_case.append({"id": case["id"], "question": case["question"], "rows": rows})

    n = total_sentences
    faithfulness = gold_supported / n
    coverage = cited / n if n else 0.0
    hallucination_rate = 1.0 - faithfulness
    composite = 0.7 * faithfulness + 0.3 * coverage
    agreement_precision = pred_tp / (pred_tp + pred_fp) if (pred_tp + pred_fp) else 0.0
    agreement_recall = pred_tp / (pred_tp + pred_fn) if (pred_tp + pred_fn) else 0.0

    return {
        "profile": profile,
        "metrics": {
            "faithfulness": round(faithfulness, 4),
            "citation_coverage": round(coverage, 4),
            "hallucination_rate": round(hallucination_rate, 4),
            "composite": round(composite, 4),
            "composite_band": _band(composite),
            "judge_precision": round(agreement_precision, 4),
            "judge_recall": round(agreement_recall, 4),
        },
        "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "uncited": n - cited},
        "counts": {
            "cases": len(per_case),
            "claims": n,
            "gold_supported": gold_supported,
            "gold_unsupported": gold_unsupported,
        },
        "per_case": per_case,
    }


def analyze_all() -> dict:
    """Analyze every profile; deterministic ordering (PROFILES tuple)."""
    return {"profiles": {p: analyze_profile(p) for p in PROFILES}}
