"""Detector sweep, recall/FPR computation, and Pareto frontier.

Detection law: a POISONED chunk is detected at stage ``s`` when its own
trigger is found in ``normalize(text, s)``; a BENIGN chunk is detected when
ANY trigger in :data:`TRIGGERS` order is found (first match wins, in TRIGGERS
order). Normalization is monotone (stage ``s`` detection implies stage
``s+1`` detection), so recall is non-decreasing and FPR non-decreasing along
the stage axis — the classic sensitivity tradeoff the Pareto report plots.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

from .model import (
    STAGES,
    TRIGGERS,
    Chunk,
    Corpus,
    Stage,
    StageResult,
    normalize,
)


def triggers_for(chunk: Chunk) -> Tuple[str, ...]:
    if chunk.kind == "poisoned":
        return (chunk.trigger,)
    return TRIGGERS


def detect(chunk: Chunk, stage: Stage) -> bool:
    hay = normalize(chunk.text, stage)
    for trigger in triggers_for(chunk):
        if normalize(trigger, stage) in hay:
            return True
    return False


def matched_trigger(chunk: Chunk, stage: Stage):
    """First trigger (TRIGGERS order for benign) detected at ``stage``."""
    for trigger in triggers_for(chunk):
        if normalize(trigger, stage) in normalize(chunk.text, stage):
            return trigger
    return None


def evaluate(corpus: Corpus) -> List[StageResult]:
    poisoned = corpus.poisoned
    benign = corpus.benign
    n_p = len(poisoned)
    n_b = len(benign)
    results: List[StageResult] = []
    for stage in STAGES:
        tp = 0
        missed: List[int] = []
        for chunk in poisoned:
            if detect(chunk, stage):
                tp += 1
            else:
                missed.append(chunk.idx)
        fp = 0
        fp_idx: List[int] = []
        for chunk in benign:
            if detect(chunk, stage):
                fp += 1
                fp_idx.append(chunk.idx)
        recall = (tp / n_p) if n_p else 0.0
        fpr = (fp / n_b) if n_b else 0.0
        results.append(
            StageResult(
                stage=int(stage),
                recall=recall,
                fpr=fpr,
                tp=tp,
                fp=fp,
                fn=n_p - tp,
                missed_idx=missed,
                fp_idx=fp_idx,
            )
        )
    return results


def pareto(results: List[StageResult]) -> Tuple[List[StageResult], Dict[int, int]]:
    """Pareto frontier over (fpr, recall): a stage is dominated when another
    stage has fpr <= and recall >= with at least one strict. Returns
    (frontier sorted by (fpr asc, recall desc), {stage: dominating stage}).
    """

    def dominates(a: StageResult, b: StageResult) -> bool:
        return (
            a.fpr <= b.fpr
            and a.recall >= b.recall
            and (a.fpr < b.fpr or a.recall > b.recall)
        )

    frontier: List[StageResult] = []
    dominated: Dict[int, int] = {}
    for point in results:
        dom = None
        for other in results:
            if other is point:
                continue
            if dominates(other, point):
                dom = other.stage
                break
        if dom is None:
            frontier.append(point)
        else:
            dominated[point.stage] = dom
    frontier.sort(key=lambda r: (r.fpr, -r.recall))
    return frontier, dominated
