#!/usr/bin/env python3
"""Sensitivity checks on the hosted cells before publishing the headline.

(1) TRUNCATION: the loose hosted variant hit max_tokens 15 times (strict: 1).
    If the truncated rows are dragging the loose cell down, the headline
    "reversal does not replicate" could be an artifact. Recompute the loose
    hosted metrics with the truncated rows removed.
(2) NOISE: bootstrap the strict-vs-loose kappa difference so the report can
    say whether a 0.056 gap is signal or noise.

Reads only; writes nothing.
"""
import json
import random
import statistics
from pathlib import Path

BASE = Path(__file__).resolve().parent

def _cell(name):
    """Resolve a result file: the flat published layout first, then the dated
    source tree the run was made in."""
    flat = BASE / name
    if flat.exists():
        return flat
    for dated in ("2026-10-09/text-judge-consistency", "2026-12-01/prompt-matrix"):
        cand = BASE / dated / name
        if cand.exists():
            return cand
    raise FileNotFoundError(name)

HOST_S = _cell("results_hosted_strict.json")
HOST_L = _cell("results_hosted_loose.json")
LOC_S = _cell("results.json")
LOC_L = _cell("results_loose.json")
QS = ["q1", "q2", "q3", "q4"]


def kappa(pairs):
    n = len(pairs)
    if not n:
        return None
    po = sum(1 for a, b in pairs if a == b) / n
    ay = sum(1 for a, b in pairs if a == "yes")
    by = sum(1 for a, b in pairs if b == "yes")
    pe = (ay * by + (n - ay) * (n - by)) / (n * n)
    if pe == 1.0:
        return 1.0
    return (po - pe) / (1 - pe)


def item_rows(d):
    """-> {idx: {run: parsed}}"""
    out = {}
    for k, v in d["raw_outputs"].items():
        i, r = k.split("-")
        out.setdefault(int(i), {})[int(r)] = v
    return out


def metrics(rows, keep_idx):
    """Complete-case metrics over the kept item indices."""
    tags = {q: 0 for q in QS}
    n = 0
    pairs = []
    for i in keep_idx:
        rr = rows.get(i, {})
        if len(rr) != 3 or any("_error" in v for v in rr.values()):
            continue
        n += 1
        for q in QS:
            vs = [rr[r].get(q, "") for r in sorted(rr)]
            if len(set(vs)) == 1:
                tags[q] += 1
        vs = [rr[r].get("q5_same", "") for r in sorted(rr)]
        pairs += [(vs[0], vs[1]), (vs[0], vs[2]), (vs[1], vs[2])]
    return {
        "n": n,
        "tags": {q: tags[q] / n if n else None for q in QS},
        "mean_q1q3": sum(tags[q] for q in ["q1", "q2", "q3"]) / 3 / n if n else None,
        "mean_q1q4": sum(tags[q] for q in QS) / 4 / n if n else None,
        "kappa": kappa(pairs),
        "po": sum(1 for a, b in pairs if a == b) / len(pairs) if pairs else None,
    }


def truncated_idx(d):
    """Items where any run's response hit the token cap (finish_reason=length).

    The cap is detected from the JSON summary counter, not per row, because
    per-row finish_reason is not stored. We instead detect the SYMPTOM: a
    response whose q5_evidence is empty or whose text ends mid-JSON.
    """
    # the raw json does not store finish_reason per row; detect via the
    # truncated counter and by checking for suspiciously short evidence
    bad = set()
    for k, v in d["raw_outputs"].items():
        if "_error" in v:
            continue
        ev = (v.get("q5_evidence") or "").strip()
        if not ev:
            bad.add(int(k.split("-")[0]))
    return sorted(bad)


print("=" * 96)
print("(1) TRUNCATION SENSITIVITY — hosted cells")
print("=" * 96)
for label, path in (("STRICT", HOST_S), ("LOOSE", HOST_L)):
    d = json.load(open(path))
    rows = item_rows(d)
    allidx = sorted(rows)
    sus = truncated_idx(d)
    m_all = metrics(rows, allidx)
    m_ex = metrics(rows, [i for i in allidx if i not in set(sus)])
    print(f"\n{label}: usage.truncated={d['usage'].get('truncated')} "
          f"rows_with_empty_evidence={len(sus)}")
    print(f"  ALL items      n={m_all['n']:3d} q1={m_all['tags']['q1']:.3f} "
          f"q2={m_all['tags']['q2']:.3f} q3={m_all['tags']['q3']:.3f} "
          f"q4={m_all['tags']['q4']:.3f} mean_q1q3={m_all['mean_q1q3']:.4f} "
          f"kappa={m_all['kappa']:.3f}")
    print(f"  EXCLUDING sus  n={m_ex['n']:3d} q1={m_ex['tags']['q1']:.3f} "
          f"q2={m_ex['tags']['q2']:.3f} q3={m_ex['tags']['q3']:.3f} "
          f"q4={m_ex['tags']['q4']:.3f} mean_q1q3={m_ex['mean_q1q3']:.4f} "
          f"kappa={m_ex['kappa']:.3f}")

print("\n" + "=" * 96)
print("(2) BOOTSTRAP — is the strict-vs-loose kappa gap signal or noise?")
print("=" * 96)
random.seed(20261201)
for label, sp, lp in (("LOCAL", LOC_S, LOC_L), ("HOSTED", HOST_S, HOST_L)):
    ds = json.load(open(sp))
    dl = json.load(open(lp))
    rs, rl = item_rows(ds), item_rows(dl)
    idx = sorted(set(rs) & set(rl))

    def item_pairs(rows, i):
        rr = rows.get(i, {})
        if len(rr) != 3 or any("_error" in v for v in rr.values()):
            return None
        vs = [rr[r].get("q5_same", "") for r in sorted(rr)]
        return [(vs[0], vs[1]), (vs[0], vs[2]), (vs[1], vs[2])]

    sp_ = {i: item_pairs(rs, i) for i in idx}
    lp_ = {i: item_pairs(rl, i) for i in idx}
    valid = [i for i in idx if sp_[i] and lp_[i]]
    k_s = kappa([p for i in valid for p in sp_[i]])
    k_l = kappa([p for i in valid for p in lp_[i]])
    diffs = []
    for _ in range(2000):
        samp = [random.choice(valid) for _ in valid]
        ps = [p for i in samp for p in sp_[i]]
        pl = [p for i in samp for p in lp_[i]]
        a, b = kappa(ps), kappa(pl)
        if a is not None and b is not None:
            diffs.append(a - b)
    diffs.sort()
    lo = diffs[int(0.025 * len(diffs))]
    hi = diffs[int(0.975 * len(diffs))]
    frac = sum(1 for x in diffs if x > 0) / len(diffs)
    print(f"\n{label} (n_items={len(valid)}, 2000 bootstrap resamples)")
    print(f"  kappa strict={k_s:.3f}  loose={k_l:.3f}  "
          f"strict-loose={k_s-k_l:+.3f}")
    print(f"  95% CI of (strict - loose): [{lo:+.3f}, {hi:+.3f}]  "
          f"P(strict > loose) = {frac:.3f}")

print("\n" + "=" * 96)
print("(3) BOOTSTRAP — mean q1-q3 tag exact-match gap (strict - loose)")
print("=" * 96)
for label, sp, lp in (("LOCAL", LOC_S, LOC_L), ("HOSTED", HOST_S, HOST_L)):
    ds = json.load(open(sp))
    dl = json.load(open(lp))
    rs, rl = item_rows(ds), item_rows(dl)
    idx = sorted(set(rs) & set(rl))

    def item_tag_hit(rows, i):
        rr = rows.get(i, {})
        if len(rr) != 3 or any("_error" in v for v in rr.values()):
            return None
        hits = []
        for q in ["q1", "q2", "q3"]:
            vs = [rr[r].get(q, "") for r in sorted(rr)]
            hits.append(1 if len(set(vs)) == 1 else 0)
        return sum(hits)

    s_h = {i: item_tag_hit(rs, i) for i in idx}
    l_h = {i: item_tag_hit(rl, i) for i in idx}
    valid = [i for i in idx if s_h[i] is not None and l_h[i] is not None]
    diffs = []
    for _ in range(2000):
        samp = [random.choice(valid) for _ in valid]
        a = sum(s_h[i] for i in samp) / len(samp)
        b = sum(l_h[i] for i in samp) / len(samp)
        diffs.append((a - b) / 3)
    diffs.sort()
    lo = diffs[int(0.025 * len(diffs))]
    hi = diffs[int(0.975 * len(diffs))]
    obs = (sum(s_h[i] for i in valid) - sum(l_h[i] for i in valid)) / len(valid) / 3
    frac = sum(1 for x in diffs if x > 0) / len(diffs)
    print(f"\n{label} (n_items={len(valid)})")
    print(f"  observed mean q1-q3 gap (strict - loose) = {obs:+.4f}")
    print(f"  95% CI [{lo:+.4f}, {hi:+.4f}]  P(gap > 0) = {frac:.3f}")
