"""Session laws, RankMe, drift math, and the decision ladder.

Laws (all strict; a breach raises SessionError, which the CLI maps to rc 64):
  - suite: non-empty string; probes: non-empty list of dicts.
  - probe keys: probe_id, model_label, occlusion, cosine REQUIRED;
    spectrum OPTIONAL; extras tolerated and never scored.
  - occlusion: int in RATES (0..80 step 10); bool rejected.
  - cosine: finite number in [-1, 1]; bool rejected.
  - spectrum: list of >= 2 finite positive numbers (bool rejected),
    non-increasing (an increase beyond 1e-12 is rejected).
  - probe_id globally unique; (model_label, occlusion) unique per model.
  - drift = 1 - cosine (ROUND_HALF_UP 0.01); eff_rank = RankMe effective
    rank of the spectrum (ROUND_HALF_UP 0.01), None without a spectrum.
  - per-model decision from the WORST observed occlusion:
    pass iff cos_end >= pass_cos and (ratio is None or ratio >= pass_ratio);
    warn iff cos_end >= warn_cos and (ratio is None or ratio >= warn_ratio);
    else block. ratio = eff_rank(max occlusion) / eff_rank(0), None when
    either spectrum is missing or the ladder never reaches above 0.
  - overall decision = the worst per-model decision.
Ordering: models sorted by label, probes within a model by occlusion;
input order never matters. No clock, no randomness.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Tuple

RATES: Tuple[int, ...] = tuple(range(0, 81, 10))
DEFAULT_PASS_COS = 0.80
DEFAULT_WARN_COS = 0.60
DEFAULT_PASS_RATIO = 0.60
DEFAULT_WARN_RATIO = 0.35
EXIT_CODES: Dict[int, str] = {0: "pass", 1: "warn", 2: "block"}
EXIT_USAGE = 64
DECISION_ORDER = ("pass", "warn", "block")
_REQUIRED = ("probe_id", "model_label", "occlusion", "cosine")


class SessionError(ValueError):
    """Any breach of the session laws (CLI rc 64)."""


def _q2(value: float) -> float:
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _num(value: Any, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SessionError(f"{where}: expected a number, got {value!r}")
    out = float(value)
    if not math.isfinite(out):
        raise SessionError(f"{where}: expected a finite number, got {value!r}")
    return out


def _text(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SessionError(f"{where}: expected a non-empty string, got {value!r}")
    return value.strip()


def rankme(spectrum: List[float]) -> float:
    """RankMe effective rank: exp(shannon entropy) of the normalized
    squared spectrum (Garrido et al. 2023, arXiv 2303.07276).

    A uniform spectrum of length n returns n; a collapsed spectrum
    (one dominant value) approaches 1.
    """
    energies = [s * s for s in spectrum]
    total = sum(energies)
    if total <= 0.0:
        raise SessionError("spectrum: total energy must be positive")
    probs = [e / total for e in energies if e > 0.0]
    entropy = -sum(p * math.log(p) for p in probs)
    return math.exp(entropy)


@dataclass(frozen=True)
class Probe:
    probe_id: str
    model_label: str
    occlusion: int
    cosine: float
    spectrum: Optional[Tuple[float, ...]]
    drift: Optional[float]          # 1 - cosine, q2; always present here
    eff_rank: Optional[float]       # RankMe, q2; None without a spectrum


@dataclass(frozen=True)
class ModelStats:
    model_label: str
    probes: Tuple[Probe, ...]       # sorted by occlusion ASC
    cos_end: Optional[float]        # cosine at the worst observed occlusion
    drift_worst: Optional[float]
    eff_rank_end: Optional[float]
    eff_rank_base: Optional[float]  # at occlusion 0
    rank_ratio: Optional[float]     # eff_rank_end / eff_rank_base, q2
    decision: str


@dataclass(frozen=True)
class BenchReport:
    suite: str
    probes: Tuple[Probe, ...]       # sorted by (model_label, occlusion)
    models: Tuple[ModelStats, ...]  # sorted by model_label
    decision: str
    pass_cos: float
    warn_cos: float
    pass_ratio: float
    warn_ratio: float


def _validate_thresholds(
    pass_cos: float, warn_cos: float, pass_ratio: float, warn_ratio: float
) -> None:
    for name, value in (
        ("pass_cos", pass_cos), ("warn_cos", warn_cos),
        ("pass_ratio", pass_ratio), ("warn_ratio", warn_ratio),
    ):
        v = _num(value, name)
        if not (0.0 <= v <= 1.0):
            raise SessionError(f"{name}: expected a number in [0, 1], got {v!r}")
    if warn_cos > pass_cos:
        raise SessionError("warn_cos must be <= pass_cos")
    if warn_ratio > pass_ratio:
        raise SessionError("warn_ratio must be <= pass_ratio")


def _parse_probe(raw: Any, index: int) -> Dict[str, Any]:
    where = f"probes[{index}]"
    if not isinstance(raw, dict):
        raise SessionError(f"{where}: expected an object, got {type(raw).__name__}")
    for key in _REQUIRED:
        if key not in raw:
            raise SessionError(f"{where}: missing required key '{key}'")
    probe_id = _text(raw["probe_id"], f"{where}.probe_id")
    model_label = _text(raw["model_label"], f"{where}.model_label")
    occlusion = raw["occlusion"]
    if isinstance(occlusion, bool) or not isinstance(occlusion, int):
        raise SessionError(f"{where}.occlusion: expected an int, got {occlusion!r}")
    if occlusion not in RATES:
        raise SessionError(f"{where}.occlusion: {occlusion} not in RATES {RATES}")
    cosine = _num(raw["cosine"], f"{where}.cosine")
    if not (-1.0 <= cosine <= 1.0):
        raise SessionError(f"{where}.cosine: {cosine} outside [-1, 1]")
    spectrum: Optional[Tuple[float, ...]] = None
    if "spectrum" in raw and raw["spectrum"] is not None:
        spec = raw["spectrum"]
        if not isinstance(spec, list) or len(spec) < 2:
            raise SessionError(f"{where}.spectrum: expected a list of >= 2 numbers")
        values = [_num(v, f"{where}.spectrum[{i}]") for i, v in enumerate(spec)]
        if any(v <= 0.0 for v in values):
            raise SessionError(f"{where}.spectrum: every value must be > 0")
        for i in range(len(values) - 1):
            if values[i + 1] > values[i] + 1e-12:
                raise SessionError(
                    f"{where}.spectrum: not non-increasing at index {i + 1}"
                )
        spectrum = tuple(values)
    return {
        "probe_id": probe_id,
        "model_label": model_label,
        "occlusion": occlusion,
        "cosine": cosine,
        "spectrum": spectrum,
    }


def _model_decision(
    stats_probes: List[Probe], pass_cos: float, warn_cos: float,
    pass_ratio: float, warn_ratio: float,
) -> Tuple[Optional[float], Optional[float], Optional[float], Optional[float], Optional[float], str]:
    worst = max(p.occlusion for p in stats_probes)
    end = next(p for p in stats_probes if p.occlusion == worst)
    cos_end = end.cosine
    eff_end = end.eff_rank
    eff_base: Optional[float] = None
    if worst > 0:
        base = next((p for p in stats_probes if p.occlusion == 0), None)
        eff_base = base.eff_rank if base is not None else None
    ratio: Optional[float] = None
    if eff_end is not None and eff_base not in (None, 0.0):
        ratio = _q2(eff_end / eff_base)
    if cos_end >= pass_cos and (ratio is None or ratio >= pass_ratio):
        decision = "pass"
    elif cos_end >= warn_cos and (ratio is None or ratio >= warn_ratio):
        decision = "warn"
    else:
        decision = "block"
    return cos_end, end.drift, eff_end, eff_base, ratio, decision


def evaluate(
    raw: Dict[str, Any],
    pass_cos: float = DEFAULT_PASS_COS,
    warn_cos: float = DEFAULT_WARN_COS,
    pass_ratio: float = DEFAULT_PASS_RATIO,
    warn_ratio: float = DEFAULT_WARN_RATIO,
) -> BenchReport:
    """Parse + validate a session dict and score it. Pure; no clock."""
    if not isinstance(raw, dict):
        raise SessionError(f"session: expected an object, got {type(raw).__name__}")
    if "suite" not in raw:
        raise SessionError("session: missing required key 'suite'")
    suite = _text(raw["suite"], "session.suite")
    if "probes" not in raw:
        raise SessionError("session: missing required key 'probes'")
    raw_probes = raw["probes"]
    if not isinstance(raw_probes, list) or not raw_probes:
        raise SessionError("session.probes: expected a non-empty list")
    _validate_thresholds(pass_cos, warn_cos, pass_ratio, warn_ratio)

    parsed = [_parse_probe(rp, i) for i, rp in enumerate(raw_probes)]
    seen_ids: Dict[str, int] = {}
    seen_pairs: Dict[Tuple[str, int], int] = {}
    for p in parsed:
        if p["probe_id"] in seen_ids:
            raise SessionError(f"probes: duplicate probe_id '{p['probe_id']}'")
        seen_ids[p["probe_id"]] = 1
        pair = (p["model_label"], p["occlusion"])
        if pair in seen_pairs:
            raise SessionError(
                f"probes: duplicate (model_label, occlusion) {pair!r}"
            )
        seen_pairs[pair] = 1

    probes: List[Probe] = [
        Probe(
            probe_id=p["probe_id"],
            model_label=p["model_label"],
            occlusion=p["occlusion"],
            cosine=p["cosine"],
            spectrum=p["spectrum"],
            drift=_q2(1.0 - p["cosine"]),
            eff_rank=None if p["spectrum"] is None else _q2(rankme(list(p["spectrum"]))),
        )
        for p in parsed
    ]
    probes.sort(key=lambda p: (p.model_label, p.occlusion))

    models: List[ModelStats] = []
    by_label: Dict[str, List[Probe]] = {}
    for p in probes:
        by_label.setdefault(p.model_label, []).append(p)
    for label in sorted(by_label):
        stats_probes = by_label[label]
        cos_end, drift_worst, eff_end, eff_base, ratio, decision = _model_decision(
            stats_probes, pass_cos, warn_cos, pass_ratio, warn_ratio
        )
        models.append(
            ModelStats(
                model_label=label,
                probes=tuple(stats_probes),
                cos_end=cos_end,
                drift_worst=drift_worst,
                eff_rank_end=eff_end,
                eff_rank_base=eff_base,
                rank_ratio=ratio,
                decision=decision,
            )
        )

    worst_decision = max(
        (m.decision for m in models), key=lambda d: DECISION_ORDER.index(d)
    )
    return BenchReport(
        suite=suite,
        probes=tuple(probes),
        models=tuple(models),
        decision=worst_decision,
        pass_cos=pass_cos,
        warn_cos=warn_cos,
        pass_ratio=pass_ratio,
        warn_ratio=warn_ratio,
    )
