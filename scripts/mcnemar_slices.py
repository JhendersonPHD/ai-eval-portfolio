#!/usr/bin/env python3
"""McNemar paired test over long-format binary JSONL, overall + per slice.

Rows: {"item_id", "model", "correct"} (aliases: id/query_id, system/method,
ok/correct_bool). Exactly two distinct models required; duplicate
(item_id, model) is an error. Reports discordant counts b (A only), c (B only),
exact two-sided binomial p, chi-square p with/without continuity correction,
odds ratio b/c with Wald log CI (0.5 correction when a discordant count is 0).
--generate emits seeded paired long-format rows with hard/easy slices.
Schema: continuous/mcnemar-slices/v1. Stdlib only, offline.
"""
from __future__ import annotations

import argparse, json, math, random, sys
from collections import defaultdict

SCHEMA = "continuous/mcnemar-slices/v1"
_ITEM_KEYS = ("item_id", "id", "query_id")
_MODEL_KEYS = ("model", "system", "method")
_CORRECT_KEYS = ("correct", "ok", "correct_bool")
_MODES = ("a_better", "equal", "b_better")


def _pick(obj, keys, lineno):
    for k in keys:
        if k in obj and obj[k] not in (None, ""):
            return obj[k]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def _flag(value, lineno, field):
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)) and value in (0, 1):
        return int(value)
    if isinstance(value, str) and value.strip().lower() in ("true", "false", "1", "0", "yes", "no"):
        return 1 if value.strip().lower() in ("true", "1", "yes") else 0
    raise ValueError(f"line {lineno}: {field} must be bool/0/1")


def _slice_key(obj, lineno):
    if "slice" not in obj or obj["slice"] is None:
        return None
    v = obj["slice"]
    if isinstance(v, str):
        return v
    if isinstance(v, dict):
        return ";".join(f"{k}={v[k]}" for k in sorted(v))
    raise ValueError(f"line {lineno}: slice must be string or object")


def load_jsonl(path):
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    rows = []
    try:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: bad JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected object")
            rows.append({"item_id": str(_pick(obj, _ITEM_KEYS, lineno)),
                         "model": str(_pick(obj, _MODEL_KEYS, lineno)),
                         "correct": _flag(_pick(obj, _CORRECT_KEYS, lineno), lineno, "correct"),
                         "slice": _slice_key(obj, lineno)})
    finally:
        if handle is not sys.stdin:
            handle.close()
    return rows


def _exact_p(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2.0 * sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n))


def _chi2_p(b, c, corrected):
    n = b + c
    if n == 0:
        return 0.0, 1.0
    stat = ((abs(b - c) - (1 if corrected else 0)) ** 2) / n if corrected else (b - c) ** 2 / n
    return stat, math.erfc(math.sqrt(stat / 2.0))


def _odds_ratio(b, c):
    bb, cc = (b + 0.5, c + 0.5) if b == 0 or c == 0 else (float(b), float(c))
    or_ = bb / cc
    se = math.sqrt(1.0 / bb + 1.0 / cc)
    lo = math.exp(math.log(or_) - 1.96 * se)
    hi = math.exp(math.log(or_) + 1.96 * se)
    return or_, lo, hi


def _test(b, c, alpha):
    stat, p_chi2 = _chi2_p(b, c, False)
    stat_c, p_chi2_c = _chi2_p(b, c, True)
    p_exact = _exact_p(b, c)
    or_, lo, hi = _odds_ratio(b, c)
    return {"b": b, "c": c, "discordant": b + c, "p_exact": p_exact,
            "chi2": stat, "p_chi2": p_chi2, "chi2_corrected": stat_c, "p_chi2_corrected": p_chi2_c,
            "odds_ratio": or_, "odds_ratio_ci95": [lo, hi], "significant": p_exact < alpha}


def analyze(rows, alpha=0.05):
    if not rows:
        raise ValueError("no rows")
    models = sorted({r["model"] for r in rows})
    if len(models) != 2:
        raise ValueError(f"need exactly 2 models, got {models}")
    by_item, seen = {}, set()
    for r in rows:
        key = (r["item_id"], r["model"])
        if key in seen:
            raise ValueError(f"duplicate rating for item {r['item_id']!r} model {r['model']!r}")
        seen.add(key)
        by_item.setdefault(r["item_id"], {})[r["model"]] = r
    pairs = []
    for iid, entry in sorted(by_item.items()):
        if set(entry) != set(models):
            raise ValueError(f"item {iid!r} missing a model: {sorted(entry)}")
        pairs.append((entry[models[0]]["correct"], entry[models[1]]["correct"], entry[models[0]].get("slice")))
    def _bc(ps):
        return (sum(1 for a, b, _ in ps if a == 1 and b == 0),
                sum(1 for a, b, _ in ps if a == 0 and b == 1))
    b, c = _bc(pairs)
    slices = {}
    for key in sorted({s for _, _, s in pairs if s is not None}):
        slices[key] = _test(*_bc([p for p in pairs if p[2] == key]), alpha)
    return {"schema": SCHEMA, "models": models, "n_items": len(pairs),
            "n_a_correct": sum(1 for a, _, _ in pairs if a), "n_b_correct": sum(1 for _, b, _ in pairs if b),
            "overall": _test(b, c, alpha), "slices": slices, "alpha": alpha}


def generate(num_items, seed, mode):
    if num_items < 1:
        raise ValueError("--generate needs >=1 item")
    rng = random.Random(seed)
    rows = []
    for i in range(num_items):
        slice_ = "hard" if rng.random() < 0.3 else "easy"
        base = 0.35 if slice_ == "hard" else 0.85
        a = rng.random() < base
        if mode == "equal":
            b = rng.random() < base
        elif mode == "a_better":
            b = a and rng.random() < 0.85
        else:  # b_better
            b = rng.random() < (0.95 if slice_ == "easy" else 0.6)
            a = b and rng.random() < 0.85
        for model, correct in (("model-a", a), ("model-b", b)):
            rows.append({"item_id": f"item-{i:04d}", "model": model, "correct": int(correct), "slice": slice_})
    return rows


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="McNemar test, long-format binary JSONL + slices")
    p.add_argument("input", nargs="?", help="JSONL path, '-' for stdin (default when not generating)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--alpha", type=float, default=0.05)
    p.add_argument("--generate", type=int, default=None, metavar="N")
    p.add_argument("--mode", choices=_MODES, default="a_better")
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args(argv)
    try:
        rows = generate(args.generate, args.seed, args.mode) if args.generate else load_jsonl(args.input or "-")
        result = analyze(rows, alpha=args.alpha)
    except (ValueError, OSError) as exc:
        print(f"mcnemar_slices: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        o = result["overall"]
        print(f"models={result['models']} n_items={result['n_items']} b={o['b']} c={o['c']} "
              f"p_exact={o['p_exact']:.4f} p_chi2={o['p_chi2']:.4f} p_chi2_corrected={o['p_chi2_corrected']:.4f} "
              f"odds_ratio={o['odds_ratio']:.3f} ci95=[{o['odds_ratio_ci95'][0]:.3f},{o['odds_ratio_ci95'][1]:.3f}] significant={o['significant']}")
        for name, s in result["slices"].items():
            print(f"slice {name}: b={s['b']} c={s['c']} p_exact={s['p_exact']:.4f} significant={s['significant']}")
    return 2 if result["overall"]["significant"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
