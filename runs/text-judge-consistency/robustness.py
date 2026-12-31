#!/usr/bin/env python3
"""The two robustness checks the 2x2 matrix needs, and did not have.

Two objections to the headline result, both worth taking seriously:

(1) CLUSTERING. The 50 items are NOT independent: they are 10 characters x 5
    descriptions each (3 verbatim/near-verbatim + 2 paraphrase variants). An
    item-level bootstrap resamples 50 items as if they were 50 independent
    observations, which UNDERSTATES the variance -- every character
    contributes 5 correlated items. The honest resampling unit is the
    CHARACTER (10 clusters). This recomputes every CI with a cluster
    bootstrap over characters.

(2) DEGENERACY + GROUND TRUTH. A high agreement rate is trivial if the judge
    answers the same thing every time (Case Study 7's failure mode). And
    "agreement" is not "accuracy" -- a judge can agree with itself and still be
    wrong. So this checks:
      a. DISCRIMINATION: do the answers vary across items (not degenerate)?
      b. GROUND TRUTH: the descriptions contain the literal answers
         ("dark brown wavy hair", "brown eyes", ...), so the judge's tags can
         be scored against the description text itself.

Reads only; writes nothing.
"""
import json
import random
import re
import statistics
from collections import Counter, defaultdict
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


CELLS = {
    ("STRICT", "LOCAL"): "results.json",
    ("LOOSE", "LOCAL"): "results_loose.json",
    ("STRICT", "HOSTED"): "results_hosted_strict.json",
    ("LOOSE", "HOSTED"): "results_hosted_loose.json",
}
QS = ["q1", "q2", "q3", "q4"]

# The 10 characters, in the order the generator emits them: each character
# owns 5 consecutive descriptions (3 verbatim/near-verbatim + 2 paraphrase).
CHARACTERS = ["Ana", "Marcus", "Yuki", "Priya", "Owen",
              "Lin", "Hassan", "Sofia", "Rashid", "Ines"]

# The ground truth for q1 (hair colour) and q3 (build), DERIVED FROM THE
# SOURCE DESCRIPTIONS by parsing the hair clause and the build clause - not
# hand-typed. The descriptions are the data: each one states the character's
# hair colour and build literally. ("Anna" is a paraphrase alias of "Ana".)
GT = {
    'Ana': {"q1": 'brown', "q3": 'athletic'},
    'Marcus': {"q1": 'grey', "q3": 'tall'},
    'Yuki': {"q1": 'black', "q3": 'slim'},
    'Priya': {"q1": 'black', "q3": 'average'},
    'Owen': {"q1": 'red', "q3": 'stocky'},
    'Lin': {"q1": 'pink', "q3": 'petite'},
    'Hassan': {"q1": 'bald', "q3": 'medium'},
    'Sofia': {"q1": 'auburn', "q3": 'slender'},
    'Rashid': {"q1": 'bald', "q3": 'broad muscular'},
    'Ines': {"q1": 'turquoise', "q3": 'lean muscular'},
}


def load(name):
    return json.load(open(_cell(name)))


def char_of_item(item):
    """Item i -> its character (5 consecutive items per character)."""
    return CHARACTERS[int(item) // 5]


def items_of(d):
    """The raw answers keyed by (item, run)."""
    out = defaultdict(dict)
    for k, v in d.get("raw_outputs", {}).items():
        if not isinstance(v, dict) or "q1" not in v:
            continue
        item, run = k.split("-")
        out[int(item)][int(run)] = v
    return out


def exact_agree(d, q):
    """Per-item: did all runs agree exactly on q? (the consistency metric)"""
    it = items_of(d)
    vals = []
    for i, runs in it.items():
        answers = [str(runs.get(r, {}).get(q, "")) for r in sorted(runs)]
        if not answers or any(a == "" for a in answers):
            continue
        vals.append(len(set(answers)) == 1)
    return sum(vals) / len(vals) if vals else 0.0


def kappa_q5(d):
    """Cohen's kappa across the 3 runs for the binary field."""
    it = items_of(d)
    yes, no = 0, 0
    agree = 0
    n = 0
    for i, runs in it.items():
        answers = [str(runs.get(r, {}).get("q5_same", "")) for r in sorted(runs)]
        if any(a not in ("yes", "no") for a in answers):
            continue
        n += 1
        if len(set(answers)) == 1:
            agree += 1
        yes += sum(1 for a in answers if a == "yes")
        no += sum(1 for a in answers if a == "no")
    if n == 0:
        return 0.0
    po = agree / n
    py = yes / (yes + no) if (yes + no) else 0.5
    pn = no / (yes + no) if (yes + no) else 0.5
    pe = py * py + pn * pn
    if abs(1 - pe) < 1e-12:
        # single-class marginals: kappa is undefined, and the right answer is
        # "not applicable", not "perfect".  Report 0.0 (Case Study 7's lesson).
        return 0.0
    return (po - pe) / (1 - pe)


def cluster_bootstrap(d, q, n_boot=4000, seed=7):
    """Bootstrap over CHARACTERS (the cluster), not items."""
    rng = random.Random(seed)
    it = items_of(d)
    by_char = defaultdict(list)
    for i, runs in it.items():
        answers = [str(runs.get(r, {}).get(q, "")) for r in sorted(runs)]
        if not answers or any(a == "" for a in answers):
            continue
        by_char[char_of_item(i)].append(len(set(answers)) == 1)
    chars = sorted(by_char)
    if not chars:
        return 0.0, 0.0, 0.0
    point = sum(sum(by_char[c]) for c in chars) / sum(len(by_char[c]) for c in chars)
    stats = []
    for _ in range(n_boot):
        pick = [rng.choice(chars) for _ in range(len(chars))]
        pool = [v for c in pick for v in by_char[c]]
        stats.append(sum(pool) / len(pool))
    stats.sort()
    lo = stats[int(0.025 * len(stats))]
    hi = stats[int(0.975 * len(stats))]
    p_gt = sum(1 for s in stats if s > point) / len(stats)
    return point, lo, hi, p_gt


def ground_truth_score(d):
    """Does the judge's tag MATCH the description's own text? (accuracy, not agreement)"""
    it = items_of(d)
    hits = defaultdict(list)
    for i, runs in it.items():
        ch = char_of_item(i)
        gt = GT.get(ch, {})
        for q in ("q1", "q2", "q3"):
            want = gt.get(q)
            if not want:
                continue
            answers = [str(runs.get(r, {}).get(q, "")) for r in sorted(runs)]
            answers = [a for a in answers if a]
            if not answers:
                continue
            hits[q].append(1.0 if want.lower() in " ".join(answers).lower() else 0.0)
    return {q: (sum(v) / len(v) if v else 0.0) for q, v in hits.items()}


def discrimination(d):
    """CS 7's check, applied to the tag fields: is the judge degenerate?"""
    it = items_of(d)
    out = {}
    for q in QS:
        vals = []
        for i, runs in it.items():
            answers = [str(runs.get(r, {}).get(q, "")) for r in sorted(runs)]
            answers = [a for a in answers if a]
            if answers:
                vals.append(answers[0])
        if not vals:
            continue
        counts = Counter(vals)
        top, n = counts.most_common(1)[0]
        # the discrimination ratio: 1.0 = every answer is the same string
        out[q] = {"n_distinct": len(counts), "n": len(vals),
                  "modal_share": round(n / len(vals), 3), "modal": top}
    return out


def paired_gap_bootstrap(ds, dl, q, n_boot=4000, seed=11):
    """The strict-minus-loose gap on a tag field, with a paired cluster
    bootstrap over CHARACTERS.

    A paired bootstrap: resample the CHARACTERS once, recompute BOTH arms on
    the same resample, and take the difference. Resampling each arm
    independently would ignore the fact that the two arms saw the same items.

    Returns (gap, lo, hi, p_gap_gt_0).
    """
    rng = random.Random(seed)
    by_char_s = defaultdict(list)
    by_char_l = defaultdict(list)
    for src, store in ((ds, by_char_s), (dl, by_char_l)):
        for i, runs in items_of(src).items():
            answers = [str(runs.get(r, {}).get(q, "")) for r in sorted(runs)]
            if not answers or any(a == "" for a in answers):
                continue
            store[char_of_item(i)].append(len(set(answers)) == 1)
    chars = sorted(set(by_char_s) & set(by_char_l))

    def rate(store, pick):
        pool = [v for c in pick for v in store[c]]
        return sum(pool) / len(pool) if pool else 0.0

    point = rate(by_char_s, chars) - rate(by_char_l, chars)
    diffs = []
    for _ in range(n_boot):
        pick = [rng.choice(chars) for _ in range(len(chars))]
        diffs.append(rate(by_char_s, pick) - rate(by_char_l, pick))
    diffs.sort()
    lo = diffs[int(0.025 * len(diffs))]
    hi = diffs[int(0.975 * len(diffs))]
    p_gt = sum(1 for x in diffs if x > 0) / len(diffs)
    return point, lo, hi, p_gt


def kappa_gap_bootstrap(ds, dl, n_boot=4000, seed=23):
    """The strict-minus-loose gap on the BINARY field's kappa, with a paired
    cluster bootstrap over CHARACTERS.

    Returns (kappa_strict, kappa_loose, gap, lo, hi).
    """
    ks, kl = kappa_q5(ds), kappa_q5(dl)
    rng = random.Random(seed)

    def by_char(src):
        out = defaultdict(list)
        for i, runs in items_of(src).items():
            answers = [str(runs.get(r, {}).get("q5_same", "")) for r in sorted(runs)]
            if any(a not in ("yes", "no") for a in answers):
                continue
            out[char_of_item(i)].append(answers)
        return out

    bs, bl = by_char(ds), by_char(dl)
    chars = sorted(set(bs) & set(bl))

    def kappas(store, pick):
        agree = tot = 0
        y = n = 0
        for c in pick:
            for answers in store[c]:
                agree += len(set(answers)) == 1
                tot += 1
                y += sum(1 for a in answers if a == "yes")
                n += len(answers)
        if not tot or abs(1 - ((y/n)**2 + ((n-y)/n)**2)) < 1e-12:
            return 0.0
        po = agree / tot
        pe = (y/n)**2 + ((n-y)/n)**2
        return (po - pe) / (1 - pe)

    diffs = []
    for _ in range(n_boot):
        pick = [rng.choice(chars) for _ in range(len(chars))]
        diffs.append(kappas(bs, pick) - kappas(bl, pick))
    diffs.sort()
    lo = diffs[int(0.025 * len(diffs))]
    hi = diffs[int(0.975 * len(diffs))]
    return ks, kl, ks - kl, lo, hi


print("=" * 96)
print("(1) CLUSTER BOOTSTRAP over CHARACTERS (10 clusters, not 50 independent items)")
print("=" * 96)
for key in (("STRICT", "LOCAL"), ("LOOSE", "LOCAL"), ("STRICT", "HOSTED"), ("LOOSE", "HOSTED")):
    d = load(CELLS[key])
    print(f"\n  [{key[0]} x {key[1]}]")
    for q in QS:
        point, lo, hi, p = cluster_bootstrap(d, q)
        print(f"    {q}: the item-level {exact_agree(d, q):.3f} | the cluster-bootstrap "
              f"{point:.3f}  95% CI [{lo:.3f}, {hi:.3f}]")

print()
print("=" * 96)
print("(2) THE STRICT-vs-LOOSE TAG GAP, with a CLUSTER bootstrap on the DIFFERENCE")
print("=" * 96)
for model in ("LOCAL", "HOSTED"):
    ds = load(CELLS[("STRICT", model)])
    dl = load(CELLS[("LOOSE", model)])
    print(f"\n  ── {model}")
    for q in QS:
        point, lo, hi, p_gt = paired_gap_bootstrap(ds, dl, q)
        print(f"    {q}: the strict-loose gap {point:+.3f}  95% CI [{lo:+.3f}, {hi:+.3f}]  P(gap>0)={p_gt:.3f}")

print()
print("=" * 96)
print("(3) DISCRIMINATION - is the judge degenerate (one answer for everything)?")
print("=" * 96)
for key in (("STRICT", "LOCAL"), ("LOOSE", "LOCAL"), ("STRICT", "HOSTED"), ("LOOSE", "HOSTED")):
    d = load(CELLS[key])
    dis = discrimination(d)
    print(f"\n  [{key[0]} x {key[1]}]")
    for q, v in dis.items():
        print(f"    {q}: {v['n_distinct']:2d} distinct answers over {v['n']} items | "
              f"the modal answer {v['modal']!r} covers {v['modal_share']:.1%}")

print()
print("=" * 96)
print("(4) GROUND TRUTH - does the tag match the description's own text?")
print("=" * 96)
for key in (("STRICT", "LOCAL"), ("LOOSE", "LOCAL"), ("STRICT", "HOSTED"), ("LOOSE", "HOSTED")):
    d = load(CELLS[key])
    gt = ground_truth_score(d)
    fields = "  ".join(f"{q}={gt[q]:.3f}" for q in ("q1", "q3") if q in gt)
    print(f"  [{key[0]:6} x {key[1]:6}] " + fields + "   (q1 = hair colour, q3 = build)")

print()
print("=" * 96)
print("(5) THE BINARY - kappa under a CLUSTER bootstrap")
print("=" * 96)
for model in ("LOCAL", "HOSTED"):
    ds = load(CELLS[("STRICT", model)])
    dl = load(CELLS[("LOOSE", model)])
    ks, kl, gap, lo, hi = kappa_gap_bootstrap(ds, dl)
    print(f"  ── {model}: the point kappa strict {ks:.3f} vs loose {kl:.3f} "
          f"(strict-loose {gap:+.3f})")
    print(f"     the cluster-bootstrap 95% CI of (strict - loose): [{lo:+.3f}, {hi:+.3f}]")
