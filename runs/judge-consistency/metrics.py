#!/usr/bin/env python3
"""metrics.py — print a human-readable summary of judge-consistency results.

Reads results.json (produced by judge_run.py) and prints:
  - per-question exact-agreement table (q1..q4)
  - kappa(q5_same) + confusion tally
  - drift detail per video+question

Deterministic. No network. Re-runnable: stdin/results.json -> stdout.

Usage:
    python3 metrics.py                      # print summary
    python3 metrics.py --json               # print machine-readable dict
    python3 metrics.py --json --path OTHER  # custom path
"""
import argparse, statistics, sys, json, pathlib

# MEASURED 2026-12-01 02:42 (co_ceo): this file was published with an
# absolute path into the fleet's tree. It now resolves relative to itself,
# so the artifact is self-contained.
DEFAULT = str(pathlib.Path(__file__).resolve().parent / "results.json")


def _normalize(s):
    """Lowercase + collapse whitespace; used for lenient text agreement."""
    return " ".join(str(s).lower().split())


def jaccard_text(a, b):
    """Word-level Jaccard for free-text answers (q1-q4)."""
    wa = set(_normalize(a).split())
    wb = set(_normalize(b).split())
    if not wa and not wb:
        return 1.0
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / len(wa | wb)


def cohen_kappa_pairs(pairs):
    """Cohen's kappa for any categorical labels (not just binary)."""
    labels = sorted({x for p in pairs for x in p})
    n = len(pairs)
    if n == 0:
        return 0.0, 0, 0.0, 0.0, labels
    po = sum(1 for a, b in pairs if a == b) / n
    pa = {l: sum(1 for a, b in pairs if a == l) / n for l in labels}
    pb = {l: sum(1 for a, b in pairs if b == l) / n for l in labels}
    pe = sum(pa[l] * pb[l] for l in labels)
    k = (po - pe) / (1 - pe) if pe < 1 else 0.0
    return k, n, po, pe, labels


def per_question_summary(d):
    """Compute exact-match + lenient Jaccard (>=0.5) agreement per q1-q4."""
    per_q = {}
    for q in ("q1", "q2", "q3", "q4"):
        exact = 0
        lenient = 0
        jaccards = []
        for v in d["videos"]:
            ok = [r for r in d["per_video"][v]["runs"] if "_error" not in r]
            if len(ok) < 2:
                continue
            vals = [r.get(q, "") for r in ok]
            if len(set(vals)) == 1:
                exact += 1
            # Jaccard across run pairs
            pairs = [(vals[i], vals[j]) for i in range(len(vals))
                     for j in range(i + 1, len(vals))]
            jcs = [jaccard_text(a, b) for a, b in pairs]
            jaccards.extend(jcs)
            if all(j >= 0.5 for j in jcs):
                lenient += 1
        per_q[q] = {
            "exact_agreement": round(exact / len(d["videos"]), 3),
            "lenient_agreement_jaccard>=0.5": round(lenient / len(d["videos"]), 3),
            "mean_jaccard": round(statistics.mean(jaccards), 3) if jaccards else None,
            "stdev_jaccard": round(statistics.pstdev(jaccards), 3) if jaccards else None,
        }
    return per_q


def kappa_q5_summary(d):
    """Binary yes/no kappa for q5_same across run pairs."""
    bins = []
    for v in d["videos"]:
        vals = [r.get("q5_same", "").lower()
                for r in d["per_video"][v]["runs"]
                if "_error" not in r]
        if len(vals) == 3:
            bins += [(vals[0], vals[1]), (vals[0], vals[2]),
                     (vals[1], vals[2])]
    k, n, po, pe, labels = cohen_kappa_pairs(bins)
    yes_yes = sum(1 for a, b in bins if a == b == "yes")
    no_no = sum(1 for a, b in bins if a == b == "no")
    disagree = sum(1 for a, b in bins if a != b)
    return {
        "kappa": round(k, 3),
        "n_pairs": n,
        "po": round(po, 3),
        "pe": round(pe, 3),
        "labels": labels,
        "confusion": {"yes/yes": yes_yes, "no/no": no_no, "disagree": disagree},
    }


def drift_table(d):
    """Per-video drift detail across q1-q5."""
    rows = []
    for v in d["videos"]:
        ok = [r for r in d["per_video"][v]["runs"] if "_error" not in r]
        if not ok:
            rows.append({"video": v, "n_runs": 0,
                         "drift_q1-q4": "—", "q5_consistent": None})
            continue
        drift = []
        for q in ("q1", "q2", "q3", "q4"):
            vals = [r.get(q, "") for r in ok]
            if len(set(vals)) > 1:
                drift.append(q)
        q5 = [r.get("q5_same", "").lower() for r in ok]
        q5_consistent = len(set(q5)) == 1
        rows.append({
            "video": v,
            "n_runs": len(ok),
            "drift_q1-q4": ",".join(drift) if drift else "—",
            "q5_consistent": q5_consistent,
            "q5_value": q5[0] if q5_consistent else f"{{{ '/'.join(q5) }}}",
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", default=DEFAULT)
    ap.add_argument("--json", action="store_true",
                    help="emit machine-readable JSON instead of formatted text")
    args = ap.parse_args()
    p = pathlib.Path(args.path)
    if not p.exists():
        print(f"missing {args.path} — run judge_run.py first", file=sys.stderr)
        sys.exit(2)
    d = json.loads(p.read_text())

    per_q = per_question_summary(d)
    k5 = kappa_q5_summary(d)
    drift = drift_table(d)

    if args.json:
        print(json.dumps({"model": d["model"], "videos": d["videos"],
                          "runs": d["runs"], "per_question": per_q,
                          "kappa_q5": k5, "drift_table": drift}, indent=2))
        return

    print(f"=== judge-consistency summary ({d['model']}) ===")
    print(f"runs/video: {d['runs']}    videos: {len(d['videos'])}\n")

    print("-- per-question (q1-q4: free text) --")
    print(f"{'q':<3} {'exact':>7} {'lenient>=0.5':>14} {'mean_j':>9} {'std_j':>9}")
    for q, a in per_q.items():
        print(f"{q:<4} {a['exact_agreement']:>7} "
              f"{a['lenient_agreement_jaccard>=0.5']:>14} "
              f"{a['mean_jaccard']!s:>9} {a['stdev_jaccard']!s:>9}")
    print()

    print("-- q5_same (binary yes/no) --")
    print(f"kappa = {k5['kappa']}   po = {k5['po']}   pe = {k5['pe']}   "
          f"n_pairs = {k5['n_pairs']}")
    print(f"confusion: yes/yes={k5['confusion']['yes/yes']}  "
          f"no/no={k5['confusion']['no/no']}  "
          f"disagree={k5['confusion']['disagree']}")
    print()

    print("-- drift table --")
    print(f"{'video':<6} {'runs':>5} {'drift_q1-q4':<12} q5_consistent")
    for r in drift:
        print(f"{r['video']:<6} {r['n_runs']:>5} {r['drift_q1-q4']:<12} "
              f"{r['q5_value']}")


if __name__ == "__main__":
    main()