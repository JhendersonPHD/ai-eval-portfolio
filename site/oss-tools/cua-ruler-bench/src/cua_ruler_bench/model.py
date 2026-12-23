"""Session model, validation laws and the grounding evaluator.

Laws (house style): strict validation raising ``SessionError`` (CLI exit 64),
case-SENSITIVE Set-of-Marks, strategy/prediction type match, one unified hit
law (``margin <= tolerance``), Decimal HALF_UP rates, deterministic ordering
(elements by id, trials by (strategy, trial_id)), zero clock.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Tuple

__version__ = "0.1.0"

STRATEGIES: Tuple[str, ...] = ("som", "ruler")
DECISION_PASS = "pass"
DECISION_WARN = "warn"
DECISION_BLOCK = "block"
EXIT_CODES = {"pass": 0, "warn": 1, "block": 2}
EXIT_USAGE = 64

DEFAULT_TOLERANCE = 10
DEFAULT_PASS_THRESHOLD = 90.0
DEFAULT_WARN_THRESHOLD = 70.0


class SessionError(ValueError):
    """Invalid session document or invalid evaluator thresholds."""


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _quantize(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class Element:
    """One candidate UI element on the screen."""

    id: str
    mark: str
    label: str
    bbox: Tuple[int, int, int, int]  # x, y, w, h

    @property
    def center(self) -> Tuple[float, float]:
        x, y, w, h = self.bbox
        return (x + w / 2.0, y + h / 2.0)


@dataclass(frozen=True)
class TrialResult:
    """Scored outcome of one trial."""

    trial_id: str
    strategy: str
    target_id: str
    target_mark: str
    prediction: str  # display form (mark string or "(x, y)")
    point: Optional[Tuple[float, float]]  # scored point; None = orphan
    margin: Optional[float]  # px distance to target bbox; None = orphan
    hit: bool
    orphan: bool = False  # som prediction named no mark on the overlay

    @property
    def status(self) -> str:
        return "HIT" if self.hit else "MISS"


@dataclass
class StrategyStats:
    """Per-strategy aggregates. Margins are quantized strings (0.01 HALF_UP)."""

    trials: int = 0
    hits: int = 0
    misses: int = 0
    hit_rate: str = "0.00"
    mean_miss_margin: Optional[str] = None
    median_miss_margin: Optional[str] = None
    worst_miss_margin: Optional[str] = None


@dataclass
class BenchReport:
    """Aggregate result of one session evaluation."""

    suite: str
    viewport: Tuple[int, int]
    elements: List[Element]
    trials: List[TrialResult]
    tolerance: int
    pass_threshold: float
    warn_threshold: float
    stats: Dict[str, StrategyStats]
    total_trials: int
    total_hits: int
    hit_rate: str

    @property
    def decision(self) -> str:
        rate = Decimal(self.hit_rate)
        if rate >= Decimal(str(self.pass_threshold)):
            return DECISION_PASS
        if rate >= Decimal(str(self.warn_threshold)):
            return DECISION_WARN
        return DECISION_BLOCK

    def summary(self) -> Dict[str, Any]:
        return {
            "suite": self.suite,
            "viewport": {"width": self.viewport[0], "height": self.viewport[1]},
            "tolerance": self.tolerance,
            "pass_threshold": self.pass_threshold,
            "warn_threshold": self.warn_threshold,
            "decision": self.decision,
            "totals": {
                "trials": self.total_trials,
                "hits": self.total_hits,
                "hit_rate": self.hit_rate,
            },
            "strategies": {
                s: {
                    "trials": st.trials,
                    "hits": st.hits,
                    "misses": st.misses,
                    "hit_rate": st.hit_rate,
                    "mean_miss_margin": st.mean_miss_margin,
                    "median_miss_margin": st.median_miss_margin,
                    "worst_miss_margin": st.worst_miss_margin,
                }
                for s, st in self.stats.items()
            },
            "trials": [
                {
                    "trial_id": t.trial_id,
                    "strategy": t.strategy,
                    "target": t.target_id,
                    "target_mark": t.target_mark,
                    "prediction": t.prediction,
                    "margin": t.margin,
                    "hit": t.hit,
                    "status": t.status,
                    "orphan": t.orphan,
                }
                for t in self.trials
            ],
        }


def _margin_to_bbox(point: Tuple[float, float], bbox: Tuple[int, int, int, int]) -> float:
    """Euclidean distance from a point to a bbox (0 when inside)."""
    x, y, w, h = bbox
    dx = max(x - point[0], 0.0, point[0] - (x + w))
    dy = max(y - point[1], 0.0, point[1] - (y + h))
    return math.hypot(dx, dy)


def parse_session(raw: Any) -> Dict[str, Any]:
    """Validate the raw session JSON. Raises SessionError on any law breach."""
    if not isinstance(raw, dict):
        raise SessionError("session must be a JSON object")
    suite = raw.get("suite")
    if not isinstance(suite, str) or not suite.strip():
        raise SessionError("suite must be a non-empty string")
    viewport = raw.get("viewport")
    if not isinstance(viewport, dict):
        raise SessionError("viewport must be an object")
    width, height = viewport.get("width"), viewport.get("height")
    if not _is_int(width) or width <= 0:
        raise SessionError("viewport.width must be a positive integer")
    if not _is_int(height) or height <= 0:
        raise SessionError("viewport.height must be a positive integer")

    elements_raw = raw.get("elements")
    if not isinstance(elements_raw, list) or not elements_raw:
        raise SessionError("elements must be a non-empty list")
    elements: List[Element] = []
    seen_ids: set = set()
    seen_marks: set = set()
    for i, el in enumerate(elements_raw):
        if not isinstance(el, dict):
            raise SessionError(f"elements[{i}] must be an object")
        eid, mark = el.get("id"), el.get("mark")
        if not isinstance(eid, str) or not eid.strip():
            raise SessionError(f"elements[{i}].id must be a non-empty string")
        if not isinstance(mark, str) or not mark.strip():
            raise SessionError(f"elements[{i}].mark must be a non-empty string")
        if eid in seen_ids:
            raise SessionError(f"duplicate element id {eid!r}")
        if mark in seen_marks:
            raise SessionError(f"duplicate mark {mark!r}")
        label = el.get("label", "")
        if not isinstance(label, str):
            raise SessionError(f"elements[{i}].label must be a string")
        bbox = el.get("bbox")
        if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
            raise SessionError(f"elements[{i}].bbox must be [x, y, w, h]")
        if not all(_is_int(v) for v in bbox):
            raise SessionError(f"elements[{i}].bbox must be integers (bool rejected)")
        x, y, w, h = bbox
        if x < 0 or y < 0 or w <= 0 or h <= 0:
            raise SessionError(f"elements[{i}].bbox needs x,y >= 0 and w,h > 0")
        seen_ids.add(eid)
        seen_marks.add(mark)
        elements.append(Element(eid, mark, label, (x, y, w, h)))

    trials_raw = raw.get("trials")
    if not isinstance(trials_raw, list):
        raise SessionError("trials must be a list (empty = zero state)")
    seen_trial_ids: set = set()
    trials: List[Dict[str, Any]] = []
    for i, t in enumerate(trials_raw):
        if not isinstance(t, dict):
            raise SessionError(f"trials[{i}] must be an object")
        tid = t.get("trial_id")
        if not isinstance(tid, str) or not tid.strip():
            raise SessionError(f"trials[{i}].trial_id must be a non-empty string")
        if tid in seen_trial_ids:
            raise SessionError(f"duplicate trial_id {tid!r}")
        strategy = t.get("strategy")
        if strategy not in STRATEGIES:
            raise SessionError(f"trials[{i}].strategy must be one of {STRATEGIES}")
        target = t.get("target")
        if not isinstance(target, str) or not target.strip():
            raise SessionError(f"trials[{i}].target must be a non-empty element id")
        seen_trial_ids.add(tid)
        trials.append({"trial_id": tid, "strategy": strategy, "target": target, "prediction": t.get("prediction")})
    return {"suite": suite, "viewport": (width, height), "elements": elements, "trials": trials}


def _rate(hits: int, n: int) -> str:
    if n == 0:
        return "0.00"
    return _quantize(Decimal(hits) * 100 / Decimal(n))


def _stats_for(margins: List[float], trials: int, hits: int) -> StrategyStats:
    stats = StrategyStats(trials=trials, hits=hits, misses=trials - hits, hit_rate=_rate(hits, trials))
    if not margins:
        return stats
    decs = [Decimal(str(m)) for m in margins]
    total = sum(decs, Decimal(0))
    stats.mean_miss_margin = _quantize(total / Decimal(len(decs)))
    ordered = sorted(decs)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        stats.median_miss_margin = _quantize(ordered[mid])
    else:
        stats.median_miss_margin = _quantize((ordered[mid - 1] + ordered[mid]) / 2)
    stats.worst_miss_margin = _quantize(max(decs))
    return stats


def evaluate(
    raw: Any,
    tolerance: int = DEFAULT_TOLERANCE,
    pass_threshold: float = DEFAULT_PASS_THRESHOLD,
    warn_threshold: float = DEFAULT_WARN_THRESHOLD,
) -> BenchReport:
    """Score every trial of a session. Raises SessionError on any law breach."""
    if not _is_int(tolerance) or tolerance < 0:
        raise SessionError("tolerance must be a non-negative integer")
    for name, thr in (("pass_threshold", pass_threshold), ("warn_threshold", warn_threshold)):
        if not _is_num(thr) or not 0.0 <= float(thr) <= 100.0:
            raise SessionError(f"{name} must be a number in 0..100")
    if float(warn_threshold) > float(pass_threshold):
        raise SessionError("warn_threshold must be <= pass_threshold")

    doc = parse_session(raw)
    elements: List[Element] = sorted(doc["elements"], key=lambda el: el.id)
    by_id = {el.id: el for el in elements}
    by_mark = {el.mark: el for el in elements}

    results: List[TrialResult] = []
    for t in doc["trials"]:
        tid, strategy, target_id = t["trial_id"], t["strategy"], t["target"]
        target = by_id.get(target_id)
        if target is None:
            raise SessionError(f"trial {tid!r}: unknown target element {target_id!r}")
        pred = t["prediction"]
        if strategy == "som":
            if not isinstance(pred, str) or not pred.strip():
                raise SessionError(f"trial {tid!r}: som prediction must be a non-empty mark string")
            selected = by_mark.get(pred)  # case-SENSITIVE mark lookup
            if selected is None:
                results.append(
                    TrialResult(tid, strategy, target_id, target.mark, pred, None, None, False, orphan=True)
                )
            else:
                point = selected.center if selected.id != target.id else target.center
                margin = 0.0 if selected.id == target.id else _margin_to_bbox(selected.center, target.bbox)
                results.append(
                    TrialResult(tid, strategy, target_id, target.mark, pred, point, margin, margin <= tolerance)
                )
        else:  # ruler
            if not isinstance(pred, list) or len(pred) != 2 or not all(_is_num(v) for v in pred):
                raise SessionError(f"trial {tid!r}: ruler prediction must be [x, y] numbers")
            point = (float(pred[0]), float(pred[1]))
            margin = _margin_to_bbox(point, target.bbox)
            results.append(
                TrialResult(
                    tid,
                    strategy,
                    target_id,
                    target.mark,
                    f"({point[0]:g}, {point[1]:g})",
                    point,
                    margin,
                    margin <= tolerance,
                )
            )

    results.sort(key=lambda r: (STRATEGIES.index(r.strategy), r.trial_id))

    stats: Dict[str, StrategyStats] = {}
    for s in STRATEGIES:
        rows = [r for r in results if r.strategy == s]
        margins = [r.margin for r in rows if not r.hit and r.margin is not None]
        stats[s] = _stats_for(margins, len(rows), sum(1 for r in rows if r.hit))

    total_hits = sum(1 for r in results if r.hit)
    return BenchReport(
        suite=doc["suite"],
        viewport=doc["viewport"],
        elements=elements,
        trials=results,
        tolerance=tolerance,
        pass_threshold=float(pass_threshold),
        warn_threshold=float(warn_threshold),
        stats=stats,
        total_trials=len(results),
        total_hits=total_hits,
        hit_rate=_rate(total_hits, len(results)),
    )
