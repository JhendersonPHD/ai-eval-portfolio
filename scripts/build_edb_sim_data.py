#!/usr/bin/env python3
"""Wave 70 — build site/edb-sim-data.js for the Eval-Drift & Judge-Bias
Explorer (site/eval-drift-judge-bias-explorer.html). Pure stdlib,
deterministic, no network.

Every number is re-derived from committed run artifacts (never invented):

  calibration drift   runs/judge-calibration/judge_calibration.json
                      runs/calibration-reliability/reliability_summary.json
                      runs/ece-calibration-curve/results.json
  position bias       tools/judge_position_bias_example.csv
                      (swap laws identical to tools/judge_position_bias_card_html.py:
                      flip = verdict_ab != verdict_ba; first_wins =
                      #(ab=="a") + #(ba=="b"); ties excluded from slot share)
  rubric sensitivity  tools/rubric_weight_sensitivity_example.csv
                      runs/rubric-weight-sensitivity/results.json
                      (composite = sum(w*s)/sum(w); builder recomputes BOTH
                      scenario composites from raw scores and reconciles
                      against the published results.json — a mismatch aborts)
  rubric disagreement runs/rubric-score-disagreement/results.json

Drift law (disclosed on the page): both calibration snapshots share the
10-bin [0,1) grid. gap(bin) = accuracy - mean_confidence (positive =
underconfident). Snapshot A (judge roster, n=15) stores `gap` already in
that orientation; snapshot B (synthetic, n=204) stores overconfidence
(conf - acc), so gap_B = -overconfidence per bin, null bins skipped.
drift(bin) = gap_A - gap_B where both bins are non-empty. The snapshots
are DIFFERENT corpora — drift is the per-bin delta between the two
calibration studies, not a time series.

Usage:
  python3 scripts/build_edb_sim_data.py            # write data js
  python3 scripts/build_edb_sim_data.py --check    # rc 0 iff bytes match
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from fractions import Fraction
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

SOURCES = {
    "cal_judge_roster": "runs/judge-calibration/judge_calibration.json",
    "cal_reliability": "runs/calibration-reliability/reliability_summary.json",
    "ece_curve": "runs/ece-calibration-curve/results.json",
    "position_bias_csv": "tools/judge_position_bias_example.csv",
    "rubric_csv": "tools/rubric_weight_sensitivity_example.csv",
    "rubric_results": "runs/rubric-weight-sensitivity/results.json",
    "rubric_disagreement": "runs/rubric-score-disagreement/results.json",
}
OUT = "site/edb-sim-data.js"
VERDICTS = ("a", "b", "tie")


def load_json(rel: str):
    with open(REPO / rel, encoding="utf-8") as fh:
        return json.load(fh)


def fnum(x):
    """Float -> round-trippable number or None (null bins in the source)."""
    return None if x is None else round(float(x), 6)


def build_calibration():
    jc = load_json(SOURCES["cal_judge_roster"])
    rel = load_json(SOURCES["cal_reliability"])

    def bins_a():
        # judge_calibration.json: gap = accuracy - mean_score (already oriented)
        out = []
        for b in jc["bins_detail"]:
            out.append({
                "bin": b["bin"],
                "lo": fnum(b["lo"]),
                "hi": fnum(b["hi"]),
                "n": b["n"],
                "positives": b["positives"],
                "accuracy": fnum(b["accuracy"]),
                "confidence": fnum(b["mean_score"]),
                "gap": fnum(b["gap"]),
            })
        return out

    def bins_b():
        # reliability_summary.json: worst_bin direction overconfidence = conf - acc
        out = []
        for b in rel["bin_records"]:
            conf = b.get("mean_confidence")
            acc = b.get("accuracy")
            gap = None if (conf is None or acc is None) else round(
                float(acc) - float(conf), 6)
            out.append({
                "bin": b["index"],
                "lo": fnum(b["lower"]),
                "hi": fnum(b["upper"]),
                "n": b["n"],
                "positives": b["positives"],
                "accuracy": fnum(acc),
                "confidence": fnum(conf),
                "gap": gap,
            })
        return out

    ba, bb = bins_a(), bins_b()
    drift = []
    for a, b in zip(ba, bb):
        if a["gap"] is None or b["gap"] is None:
            drift.append({"bin": a["bin"], "gap_a": a["gap"],
                          "gap_b": b["gap"], "drift": None})
        else:
            drift.append({"bin": a["bin"], "gap_a": a["gap"],
                          "gap_b": b["gap"],
                          "drift": round(a["gap"] - b["gap"], 6)})

    curve = load_json(SOURCES["ece_curve"])
    ece_bins = [{
        "bin": r["bin"],
        "n": r["n"],
        "mean_confidence": fnum(r["mean_confidence"]),
        "accuracy": fnum(r["accuracy"]),
        "gap": fnum(r["gap"]),
        "band": r["band"],
        "wilson_lo": fnum(r["wilson_lo"]),
        "wilson_hi": fnum(r["wilson_hi"]),
        "covers_diagonal": r["interval_covers_diagonal"],
    } for r in curve["bin_rows"]]

    return {
        "law": "gap = accuracy - mean_confidence; drift = gap_A - gap_B "
               "over the shared 10-bin grid; snapshots are different "
               "corpora (n=15 roster vs n=204 synthetic)",
        "snapshot_a": {
            "id": "judge_roster",
            "source": SOURCES["cal_judge_roster"],
            "n": jc["summary"]["n_scored"],
            "ece": fnum(jc["summary"]["ece"]),
            "mce": fnum(jc["summary"]["mce"]),
            "brier": fnum(jc["summary"]["brier"]),
            "worst_bin": jc["summary"]["worst_bin"],
            "bins": ba,
        },
        "snapshot_b": {
            "id": "reliability_synthetic",
            "source": SOURCES["cal_reliability"],
            "n": rel["n"],
            "ece": fnum(rel["ece"]),
            "mce": fnum(rel["mce"]),
            "brier": fnum(rel["brier"]),
            "worst_bin": rel["worst_bin"],
            "bins": bb,
        },
        "drift": drift,
        "ece_delta": fnum(
            jc["summary"]["ece"] - rel["ece"]),  # a - b, signed
        "wilson_overlay": {
            "source": SOURCES["ece_curve"],
            "n_items": curve["n_items"],
            "bins": ece_bins,
        },
    }


def build_position_bias():
    rows = []
    with open(REPO / SOURCES["position_bias_csv"], encoding="utf-8-sig",
              newline="") as fh:
        for r in csv.DictReader(fh):
            rows.append({"pair_id": r["pair_id"],
                         "verdict_ab": r["verdict_ab"],
                         "verdict_ba": r["verdict_ba"]})
    n = len(rows)
    assert n > 0 and all(r["verdict_ab"] in VERDICTS
                         and r["verdict_ba"] in VERDICTS for r in rows)
    ids = [r["pair_id"] for r in rows]
    assert len(set(ids)) == n

    matrix = {a: {b: 0 for b in VERDICTS} for a in VERDICTS}
    flips = 0
    flipped_pairs = []
    for r in rows:
        va, vb = r["verdict_ab"], r["verdict_ba"]
        matrix[va][vb] += 1
        if va != vb:
            flips += 1
            flipped_pairs.append(r["pair_id"])
    # card-tool law, verbatim: first_wins = #(ab=="a") + #(ba=="b")
    first_wins = sum(1 for r in rows if r["verdict_ab"] == "a") + \
        sum(1 for r in rows if r["verdict_ba"] == "b")
    dec_votes = sum(1 for r in rows for v in (r["verdict_ab"], r["verdict_ba"])
                    if v != "tie")
    second_wins = dec_votes - first_wins
    tie_votes = sum(1 for r in rows
                    for v in (r["verdict_ab"], r["verdict_ba"]) if v == "tie")
    flip_rate = Fraction(flips, n)
    tie_rate = Fraction(tie_votes, 2 * n)
    first_share = Fraction(first_wins, dec_votes) if dec_votes else Fraction(0)

    table = sorted(rows, key=lambda r: (r["verdict_ab"] == r["verdict_ba"],
                                        r["pair_id"]))
    return {
        "law": "flip = verdict_ab != verdict_ba; first_wins = #(ab=='a') + "
               "#(ba=='b'); first_share = first_wins / decisive votes; "
               "tie_rate = tie votes across both runs / (2*n); table sorted "
               "flipped-first then pair_id asc "
               "(tools/judge_position_bias_card_html.py)",
        "n_pairs": n,
        "matrix": matrix,
        "flip_rate": float(flip_rate),
        "flip_rate_exact": f"{flip_rate.numerator}/{flip_rate.denominator}",
        "first_share": float(first_share),
        "first_share_exact": f"{first_share.numerator}/{first_share.denominator}",
        "first_wins": first_wins,
        "second_wins": second_wins,
        "decisive_votes": dec_votes,
        "tie_rate": float(tie_rate),
        "tie_rate_exact": f"{tie_rate.numerator}/{tie_rate.denominator}",
        "flipped_pairs": sorted(flipped_pairs),
        "table": table,
    }


def build_rubric():
    scores = {}   # model -> {criterion: score}
    order = []
    with open(REPO / SOURCES["rubric_csv"], encoding="utf-8-sig",
              newline="") as fh:
        for r in csv.DictReader(fh):
            m, c = r["model"], r["criterion"]
            if m not in scores:
                scores[m] = {}
                order.append(m)
            scores[m][c] = float(r["score"])
    res = load_json(SOURCES["rubric_results"])
    criteria = res["criteria"]
    w_base = res["scenarios"]["baseline"]["weights_normalised"]
    w_alt = res["scenarios"]["alternative"]["weights_normalised"]

    def composite(m, w):
        tot = sum(w[c] for c in criteria)
        assert tot > 0
        return sum(w[c] * scores[m][c] for c in criteria) / tot

    def ranks(vals):
        # rank 1 = highest composite; ties -> lower rank number for both?
        # results.json uses dense order; replicate via sorted desc, stable
        srt = sorted(vals.items(), key=lambda kv: (-kv[1], kv[0]))
        return {m: i + 1 for i, (m, _) in enumerate(srt)}

    base = {m: composite(m, w_base) for m in order}
    alt = {m: composite(m, w_alt) for m in order}
    rb, ra = ranks(base), ranks(alt)

    # reconciliation against the published results.json (abort on mismatch)
    pub = {mm["model"]: mm for mm in res["models"]}
    for m in order:
        p = pub[m]
        assert abs(round(base[m], 6) - p["composite_baseline"]) < 1e-6, m
        assert abs(round(alt[m], 6) - p["composite_alt"]) < 1e-6, m
        assert rb[m] == p["rank_baseline"] and ra[m] == p["rank_alt"], m

    dis = load_json(SOURCES["rubric_disagreement"])
    return {
        "law": "composite = sum(w_c * s_c) / sum(w_c); rank 1 = highest; "
               "builder recomputes both scenario composites from raw CSV "
               "scores and reconciles against runs results.json",
        "models": order,
        "criteria": criteria,
        "scores": scores,
        "weights": {"baseline": w_base, "alternative": w_alt},
        "composites_baseline": {m: round(base[m], 6) for m in order},
        "composites_alt": {m: round(alt[m], 6) for m in order},
        "ranks_baseline": rb,
        "ranks_alt": ra,
        "shifts": {m: rb[m] - ra[m] for m in order},
        "results_source": SOURCES["rubric_results"],
        "disagreement": {
            "source": SOURCES["rubric_disagreement"],
            "summary": dis["summary"],
            "items": [{
                "item": it["item"],
                "spread": round(float(it["spread"]), 6),
                "severity": it["severity"],
                "flagged": it["flagged"],
                "scores": it["scores"],
            } for it in dis["items"]],
        },
    }


def build():
    return {
        "schema": "l3-portfolio/edb-sim-data/v1",
        "wave": 70,
        "generated_by": "scripts/build_edb_sim_data.py",
        "sources": SOURCES,
        "calibration": build_calibration(),
        "position_bias": build_position_bias(),
        "rubric": build_rubric(),
    }


def render(payload) -> str:
    body = json.dumps(payload, sort_keys=True, indent=1,
                      ensure_ascii=False)
    return ("// Generated by scripts/build_edb_sim_data.py (wave 70). "
            "Deterministic: same sources -> same bytes.\n"
            "window.__EDB_SIM__ = " + body + ";\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true",
                    help="rc 0 iff the committed data file matches")
    args = ap.parse_args()
    text = render(build())
    out = REPO / OUT
    if args.check:
        cur = out.read_text(encoding="utf-8") if out.exists() else ""
        if cur == text:
            print(f"OK {OUT} matches ({len(text)} bytes)")
            return 0
        print(f"STALE {OUT}: committed {len(cur)} B vs derived {len(text)} B")
        return 1
    out.write_text(text, encoding="utf-8")
    print(f"wrote {OUT} ({len(text)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())