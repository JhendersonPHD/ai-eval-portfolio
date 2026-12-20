#!/usr/bin/env python3
"""Compute the 2x2 prompt x model matrix from the four result files.

Local cells  : evals/2026-10-09/text-judge-consistency/results{,_loose}.json
Hosted cells : evals/2026-12-01/prompt-matrix/results_hosted_{strict,loose}.json

Reads only; writes nothing. Prints the numbers that go into MATRIX.md.
"""
import json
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


def load(p):
    d = json.load(open(p))
    raw = d.get("raw_outputs", {})
    errs = sum(1 for v in raw.values() if isinstance(v, dict) and "_error" in v)
    return d, raw, errs


def row(d, raw, errs):
    pq = d["per_question"]
    out = {
        "model": d.get("model"),
        "endpoint": d.get("endpoint"),
        "variant": d.get("prompt_variant") or "STRICT",
        "n_items": d.get("n_items"),
        "runs": d.get("runs"),
        "error_rows": errs,
        "raw_rows": len(raw),
        "complete_case_items": d.get("complete_case_items", d.get("n_items")),
        "usage": d.get("usage"),
        "tags": {q: pq[q]["exact_match_3runs_rate"] for q in QS},
        "tag_jaccard": {q: pq[q]["mean_jaccard_run1_vs_run2"] for q in QS},
        "tag_drift": {q: pq[q]["drift_count"] for q in QS},
        "q5_exact": pq["q5_same"]["exact_match_3runs_rate"],
        "q5_po": pq["q5_same"]["po_overall_pairs"],
        "q5_kappa": pq["q5_same"]["kappa_overall_pairs"],
        "q5_drift": pq["q5_same"]["drift_count"],
    }
    # mean tag exact-match across q1..q4 (the "tag extraction" number)
    vals = [out["tags"][q] for q in QS]
    out["mean_tag_exact"] = round(sum(vals) / len(vals), 4)
    out["mean_tag_exact_q1q3"] = round(
        sum(out["tags"][q] for q in ["q1", "q2", "q3"]) / 3, 4)
    return out


if __name__ == "__main__":
    rows = {}
    for k, p in CELLS.items():
        d, raw, errs = load(_cell(p))
        rows[k] = row(d, raw, errs)
        rows[k]["_file"] = str(p)

    print("=" * 100)
    print("2x2 MATRIX — prompt variant (rows) x judge model (columns)")
    print("=" * 100)
    for variant in ("STRICT", "LOOSE"):
        for model in ("LOCAL", "HOSTED"):
            r = rows[(variant, model)]
            print(f"\n[{variant} x {model}]  file={Path(r['_file']).name}")
            print(f"  model={r['model']} endpoint={r['endpoint']}")
            print(f"  rows={r['raw_rows']} error_rows={r['error_rows']} "
                  f"complete_case_items={r['complete_case_items']}")
            print("  tag exact-match: " + "  ".join(
                f"{q}={r['tags'][q]:.3f}" for q in QS)
                + f"  | mean q1-q4={r['mean_tag_exact']:.4f}"
                + f"  | mean q1-q3={r['mean_tag_exact_q1q3']:.4f}")
            print("  tag jaccard:     " + "  ".join(
                f"{q}={r['tag_jaccard'][q]:.3f}" for q in QS))
            print(f"  q5 binary: exact={r['q5_exact']:.3f} po={r['q5_po']:.3f} "
                  f"kappa={r['q5_kappa']} drift={r['q5_drift']}")
            if r["usage"]:
                u = r["usage"]
                print(f"  usage: calls={u.get('calls')} prompt_tok={u.get('prompt_tokens')} "
                      f"completion_tok={u.get('completion_tokens')} "
                      f"reasoning_tok={u.get('reasoning_tokens')} "
                      f"429={u.get('http_429', 0)} errors={u.get('http_errors', 0)} "
                      f"truncated={u.get('truncated', 0)}")

    print("\n" + "=" * 100)
    print("DELTAS")
    print("=" * 100)
    for model in ("LOCAL", "HOSTED"):
        s = rows[("STRICT", model)]
        l = rows[("LOOSE", model)]
        print(f"\n{model}: strict - loose")
        for q in QS:
            print(f"  {q}: {s['tags'][q]:.3f} - {l['tags'][q]:.3f} = "
                  f"{s['tags'][q]-l['tags'][q]:+.3f}")
        print(f"  mean q1-q4: {s['mean_tag_exact']:.4f} - {l['mean_tag_exact']:.4f} = "
              f"{s['mean_tag_exact']-l['mean_tag_exact']:+.4f}")
        print(f"  mean q1-q3: {s['mean_tag_exact_q1q3']:.4f} - {l['mean_tag_exact_q1q3']:.4f} = "
              f"{s['mean_tag_exact_q1q3']-l['mean_tag_exact_q1q3']:+.4f}")
        print(f"  q5 kappa: {s['q5_kappa']} vs {l['q5_kappa']}  "
              f"(loose - strict = {l['q5_kappa']-s['q5_kappa']:+.3f})")
        print(f"  q5 exact: {s['q5_exact']:.3f} vs {l['q5_exact']:.3f}  "
              f"(loose - strict = {l['q5_exact']-s['q5_exact']:+.3f})")

    print("\n" + "=" * 100)
    print("REVERSAL TEST")
    print("=" * 100)
    for model in ("LOCAL", "HOSTED"):
        s = rows[("STRICT", model)]
        l = rows[("LOOSE", model)]
        tag_strict_wins = s["mean_tag_exact_q1q3"] > l["mean_tag_exact_q1q3"]
        k_loose_wins = l["q5_kappa"] > s["q5_kappa"]
        print(f"{model}: strict wins tags (q1-q3) = {tag_strict_wins} | "
              f"loose wins q5 kappa = {k_loose_wins} | "
              f"reversal present = {tag_strict_wins and k_loose_wins}")
