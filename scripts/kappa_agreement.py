#!/usr/bin/env python3
"""Multi-rater Fleiss kappa + all-pairs Cohen kappa over label JSONL.

Long format, one rating per line: {"item_id", "rater", "label"}
(aliases: id/query_id -> item_id, judge/annotator -> rater, prediction/value -> label).
Stdlib only, offline, clockless. Schema `continuous/kappa-agreement/v1`.

Fleiss (1971): P_i = (sum_j n_ij(n_ij-1)) / (n(n-1)) per item, Pbar = mean P_i,
Pe = sum_j p_j^2 from pooled marginals, kappa = (Pbar-Pe)/(1-Pe).
Requires >=2 raters and the SAME number of ratings per item (classic Fleiss).
Cohen (1960) per rater pair: kappa = (Po-Pe)/(1-Pe), Pe from the pair's own marginals.
Pe==1 defined as 1.0 when Po==1 else 0.0. Duplicate (item, rater) is an error.
"""
from __future__ import annotations

import argparse, itertools, json, random, sys
from collections import Counter, defaultdict

SCHEMA = "continuous/kappa-agreement/v1"
_ITEM_KEYS = ("item_id", "id", "query_id")
_RATER_KEYS = ("rater", "judge", "annotator")
_LABEL_KEYS = ("label", "prediction", "value")
_MODES = ("perfect", "noisy", "random")


def _pick(obj, keys, lineno):
    for k in keys:
        if k in obj and obj[k] not in (None, ""):
            return obj[k]
    raise ValueError(f"line {lineno}: missing one of {keys}")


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
            rows.append({
                "item_id": str(_pick(obj, _ITEM_KEYS, lineno)),
                "rater": str(_pick(obj, _RATER_KEYS, lineno)),
                "label": str(_pick(obj, _LABEL_KEYS, lineno)),
            })
    finally:
        if handle is not sys.stdin:
            handle.close()
    return rows


def group_by_item(rows):
    groups, seen = {}, set()
    for r in rows:
        key = (r["item_id"], r["rater"])
        if key in seen:
            raise ValueError(f"duplicate rating for item {r['item_id']!r} rater {r['rater']!r}")
        seen.add(key)
        groups.setdefault(r["item_id"], []).append(r)
    return groups


def _kappa(po, pe):
    if pe == 1.0:
        return 1.0 if po == 1.0 else 0.0
    return (po - pe) / (1.0 - pe)


def _interpret(k):
    if k < 0: return "poor"
    if k < 0.2: return "slight"
    if k < 0.4: return "fair"
    if k < 0.6: return "moderate"
    if k < 0.8: return "substantial"
    return "almost_perfect"


def fleiss_kappa(groups):
    if not groups:
        raise ValueError("no items")
    counts = {iid: Counter(r["label"] for r in rs) for iid, rs in groups.items()}
    ns = {len(rs) for rs in groups.values()}
    if len(ns) != 1:
        raise ValueError(f"Fleiss kappa needs equal ratings per item, got counts {sorted(ns)}")
    n = ns.pop()
    if n < 2:
        raise ValueError("Fleiss kappa needs >=2 ratings per item")
    labels = sorted({lab for c in counts.values() for lab in c})
    total = sum(sum(c.values()) for c in counts.values())
    p_j = {lab: sum(c.get(lab, 0) for c in counts.values()) / total for lab in labels}
    pe = sum(p * p for p in p_j.values())
    p_bar = sum(sum(v * (v - 1) for v in c.values()) / (n * (n - 1)) for c in counts.values()) / len(counts)
    kappa = _kappa(p_bar, pe)
    return {"kappa": kappa, "p_bar": p_bar, "p_e": pe, "n_raters_per_item": n,
            "n_items": len(groups), "labels": labels, "label_marginals": p_j,
            "interpretation": _interpret(kappa)}


def cohen_kappa(pairs):
    if not pairs:
        raise ValueError("no pairs")
    labels = sorted({a for a, _ in pairs} | {b for _, b in pairs})
    po = sum(1 for a, b in pairs if a == b) / len(pairs)
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum((ca.get(l, 0) / len(pairs)) * (cb.get(l, 0) / len(pairs)) for l in labels)
    kappa = _kappa(po, pe)
    return {"kappa": kappa, "p_o": po, "p_e": pe, "n": len(pairs),
            "labels": labels, "interpretation": _interpret(kappa)}


def analyze(rows):
    groups = group_by_item(rows)
    fleiss = fleiss_kappa(groups)
    by_rater = defaultdict(dict)
    for iid, rs in groups.items():
        for r in rs:
            by_rater[r["rater"]][iid] = r["label"]
    pairwise = []
    for a, b in itertools.combinations(sorted(by_rater), 2):
        shared = sorted(set(by_rater[a]) & set(by_rater[b]))
        if shared:
            pairwise.append({"raters": [a, b], **cohen_kappa([(by_rater[a][i], by_rater[b][i]) for i in shared])})
    per_item = []
    for iid in sorted(groups):
        rs = groups[iid]
        counts = Counter(r["label"] for r in rs)
        per_item.append({"item_id": iid, "n_ratings": len(rs), "unanimous": len(counts) == 1,
                         "majority_label": counts.most_common(1)[0][0],
                         "majority_fraction": counts.most_common(1)[0][1] / len(rs)})
    return {"schema": SCHEMA, "fleiss": fleiss, "pairwise_cohen": pairwise,
            "per_item": per_item, "n_ratings": len(rows),
            "raters": sorted(by_rater), "n_items": len(groups)}


def generate(num_items, seed, mode, n_raters=3, labels=("good", "bad", "unsure")):
    if num_items < 1:
        raise ValueError("--generate needs >=1 item")
    if n_raters < 2:
        raise ValueError("--raters needs >=2")
    rng = random.Random(seed)
    rows = []
    for i in range(num_items):
        truth = rng.choice(labels)
        for r in range(n_raters):
            if mode == "perfect":
                lab = truth
            elif mode == "random":
                lab = rng.choice(labels)
            else:
                lab = truth if rng.random() < 0.8 else rng.choice([l for l in labels if l != truth])
            rows.append({"item_id": f"item-{i:04d}", "rater": f"rater-{r}", "label": lab})
    return rows


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Fleiss + pairwise Cohen kappa over label JSONL")
    p.add_argument("input", nargs="?", help="JSONL path, '-' for stdin (default when not generating)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--min-kappa", type=float, default=None, help="exit 2 if Fleiss kappa below this")
    p.add_argument("--generate", type=int, default=None, metavar="N", help="synthetic items (perfect|noisy|random)")
    p.add_argument("--mode", choices=_MODES, default="noisy")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--raters", type=int, default=3)
    args = p.parse_args(argv)
    try:
        rows = generate(args.generate, args.seed, args.mode, args.raters) if args.generate else load_jsonl(args.input or "-")
        result = analyze(rows)
    except (ValueError, OSError) as exc:
        print(f"kappa_agreement: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        f = result["fleiss"]
        print(f"fleiss_kappa={f['kappa']:.4f} p_bar={f['p_bar']:.4f} p_e={f['p_e']:.4f} "
              f"n_items={f['n_items']} n_raters_per_item={f['n_raters_per_item']} interpretation={f['interpretation']}")
        for pair in result["pairwise_cohen"]:
            print(f"cohen {pair['raters'][0]} vs {pair['raters'][1]}: kappa={pair['kappa']:.4f} p_o={pair['p_o']:.4f} p_e={pair['p_e']:.4f} n={pair['n']}")
    if args.min_kappa is not None and result["fleiss"]["kappa"] < args.min_kappa:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
