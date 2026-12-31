#!/usr/bin/env python3
"""Kendall tau-b and Spearman rank correlation over JSONL rubric scores.

Input: one record per item, ``{"prediction": <number>, "gold": <number>}``
(aliases: pred/y_pred/model_score/predicted for the model score;
gold/reference/human/y_true/label/y/rubric_score for the reference score).
Optional ``slice`` (string or object, keyed as sorted ``k=v`` pairs joined
by ``;``) reports the same metrics per slice. Scores may be any finite
number (rubric points, ratings, probabilities); bools rejected.

Kendall tau-b is tie-corrected: ``(C-D)/sqrt((C+D+Tx)(C+D+Ty))`` where Tx/Ty
count pairs tied only in x/y. Spearman rho is Pearson correlation of
average (mid) ranks. Constant input => 0.0 for both (undefined denominator).
``--min-tau-b`` exits 2 iff overall (or any slice) tau-b is below the floor.
Schema ``continuous/rank-correlation/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import sys

SCHEMA = "continuous/rank-correlation/v1"
_PRED_KEYS = ("prediction", "pred", "y_pred", "model_score", "predicted")
_GOLD_KEYS = ("gold", "reference", "human", "y_true", "label", "y", "rubric_score")


def _number(value: object, lineno: int, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"line {lineno}: {field} must be a finite number, got {value!r}")
    return float(value)


def _slice_key(value: object, lineno: int) -> str:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, dict) and value:
        return ";".join(f"{k}={value[k]}" for k in sorted(value, key=str))
    raise ValueError(f"line {lineno}: slice must be a non-empty string or object, got {value!r}")


def load_jsonl(path: str) -> list[tuple[float, float, str | None]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        records = []
        for lineno, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected object")
            pred = next((obj[k] for k in _PRED_KEYS if k in obj), None)
            gold = next((obj[k] for k in _GOLD_KEYS if k in obj), None)
            if pred is None or gold is None:
                raise ValueError(f"line {lineno}: missing prediction and/or gold score")
            key = _slice_key(obj["slice"], lineno) if "slice" in obj else None
            records.append((_number(pred, lineno, "prediction"),
                            _number(gold, lineno, "gold"), key))
        if not records:
            raise ValueError("no records")
        return records
    finally:
        if path != "-":
            handle.close()


def kendall_tau_b(xs: list[float], ys: list[float]) -> dict:
    concordant = discordant = ties_x = ties_y = ties_both = 0
    for i in range(len(xs)):
        for j in range(i + 1, len(xs)):
            dx = (xs[i] > xs[j]) - (xs[i] < xs[j])
            dy = (ys[i] > ys[j]) - (ys[i] < ys[j])
            if dx == 0 and dy == 0:
                ties_both += 1
            elif dx == 0:
                ties_x += 1
            elif dy == 0:
                ties_y += 1
            elif dx == dy:
                concordant += 1
            else:
                discordant += 1
    denom = math.sqrt((concordant + discordant + ties_x) * (concordant + discordant + ties_y))
    return {"kendall_tau_b": (concordant - discordant) / denom if denom else 0.0,
            "concordant": concordant, "discordant": discordant,
            "ties_x": ties_x, "ties_y": ties_y, "ties_both": ties_both}


def _average_ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        mid = (i + j) / 2 + 1  # 1-based average rank for the tie group
        for k in range(i, j + 1):
            ranks[order[k]] = mid
        i = j + 1
    return ranks


def spearman_rho(xs: list[float], ys: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    rx, ry = _average_ranks(xs), _average_ranks(ys)
    mx = sum(rx) / len(rx)
    my = sum(ry) / len(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    denom = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return cov / denom if denom else 0.0


def _metrics(pairs: list[tuple[float, float]]) -> dict:
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    return {"n": len(pairs), **kendall_tau_b(xs, ys), "spearman_rho": spearman_rho(xs, ys)}


def analyze(records: list[tuple[float, float, str | None]]) -> dict:
    if not records:
        raise ValueError("no records")
    overall = [(p, g) for p, g, _ in records]
    by_slice: dict[str, list[tuple[float, float]]] = {}
    for pred, gold, key in records:
        if key is not None:
            by_slice.setdefault(key, []).append((pred, gold))
    return {"schema": SCHEMA, "overall": _metrics(overall),
            "slices": {k: _metrics(v) for k, v in sorted(by_slice.items())}}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Kendall tau-b / Spearman rank correlation over JSONL rubric scores")
    p.add_argument("--input", required=True, help="JSONL {prediction, gold} (or - for stdin)")
    p.add_argument("--min-tau-b", type=float, default=None, help="exit 2 iff any tau-b below this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        result = analyze(load_jsonl(args.input))
    except (OSError, ValueError) as exc:
        print(f"rank-corr: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        o = result["overall"]
        print(f"overall: n={o['n']} kendall_tau_b={o['kendall_tau_b']:.4f} spearman_rho={o['spearman_rho']:.4f} "
              f"C={o['concordant']} D={o['discordant']} ties_x={o['ties_x']} ties_y={o['ties_y']}")
        for name, m in result["slices"].items():
            print(f"  {name}: n={m['n']} kendall_tau_b={m['kendall_tau_b']:.4f} spearman_rho={m['spearman_rho']:.4f}")
    if args.min_tau_b is not None:
        values = [m["kendall_tau_b"] for m in result["slices"].values()] or [result["overall"]["kendall_tau_b"]]
        if min(values) < args.min_tau_b:
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
