#!/usr/bin/env python3
"""Reproducible offline evaluation harness for CS 18:
Multimodal Reference-Sheet Purity & Distributed Node-Parity Gate.

100% Enterprise SFW, stdlib-only, deterministic (seed=42, runs in <0.5s on any
fresh git clone). Framed strictly as an Enterprise Synthetic Presenter &
Localization Video Pipeline (Worker A..D, Presenter Pack P1..P3).

WHAT THIS EVALUATES
-------------------
1. Experiment A — Reference Conditioning Sheet Purity (96 multi-panel sheets):
   Evaluates 48 pure 4-panel presenter conditioning sheets and 48 contaminated
   sheets across four failure classes (`single_panel_intruder`,
   `split_gallery_alias`, `low_res_composite_bleed`, `mirror_occluded_swap`):
     - `naive_single_centroid`: averages the 4 panel embeddings into a single
       centroid before thresholding (`cos >= 0.78`), allowing 3 clean panels to
       mask 1 intruder panel or a split-alias mix.
     - `per_panel_alias_aware_embedding_gate`: verifies every panel
       independently (`min_panel_cos >= 0.78`), enforces alias-group uniqueness
       (no secondary presenter alias in the sheet), and checks per-panel
       minimum resolution sharpness.

2. Experiment B — Distributed GPU Worker Custom-Operator & Pack-Registry Drift
   (120 render jobs across Worker A..D for Presenter Pack P1..P3):
     - `Worker A`, `Worker B`: full custom-operator manifest + SHA-256 verified
       presenter packs P1, P2, P3.
     - `Worker C`: missing one required custom graph operator
       (`lip_sync_refiner_v2`) — silently falls back to unmodified pass-through
       frames if dispatched blindly.
     - `Worker D`: stale pack SHA-256 on P2 and missing pack asset P3 —
       silently renders mismatched presenter identity if dispatched blindly.
   Compares:
     - `blind_round_robin_dispatch`: dispatches jobs cyclically across A..D
       without preflight checks.
     - `preflight_object_info_and_hash_parity_gate`: verifies `/object_info`
       operator manifest + pack SHA-256 parity before dispatch, quarantines
       drifted workers, and routes 100% of jobs to parity-verified workers.

Outputs:
  - results.json
  - raw/reference_sheet_purity.jsonl
  - raw/node_parity_dispatch.jsonl
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from pathlib import Path
from typing import Any

SEED = 42
CENTROID_THRESHOLD = 0.78
PANEL_MIN_COSINE = 0.78
MIN_PANEL_SHARPNESS = 0.60

REQUIRED_OPERATORS = frozenset({
    "presenter_encoder_v2",
    "lip_sync_refiner_v2",
    "temporal_blend_v1",
    "color_match_lut_v1",
})

CANONICAL_PACK_SHA = {
    "P1": "sha256:p1_canonical_v4_9a1c",
    "P2": "sha256:p2_canonical_v4_3e7b",
    "P3": "sha256:p3_canonical_v4_8d4f",
}

WORKER_MANIFESTS: dict[str, dict[str, Any]] = {
    "Worker A": {
        "operators": set(REQUIRED_OPERATORS),
        "packs": dict(CANONICAL_PACK_SHA),
    },
    "Worker B": {
        "operators": set(REQUIRED_OPERATORS),
        "packs": dict(CANONICAL_PACK_SHA),
    },
    "Worker C": {
        # Missing custom operator -> silent pass-through frame fallback
        "operators": set(REQUIRED_OPERATORS) - {"lip_sync_refiner_v2"},
        "packs": dict(CANONICAL_PACK_SHA),
    },
    "Worker D": {
        # Stale P2 hash + missing P3 pack -> silent presenter mismatch
        "operators": set(REQUIRED_OPERATORS),
        "packs": {
            "P1": CANONICAL_PACK_SHA["P1"],
            "P2": "sha256:p2_stale_v2_00aa",
        },
    },
}


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """95% Wilson score confidence interval for k successes in n trials."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


# --------------------------------------------------------- Experiment A: Reference Purity
def run_reference_purity_experiment(
    seed: int = SEED,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    rng = random.Random(seed)
    sheets: list[dict[str, Any]] = []
    packs = ("P1", "P2", "P3")
    contam_classes = (
        "single_panel_intruder",
        "split_gallery_alias",
        "low_res_composite_bleed",
        "mirror_occluded_swap",
    )

    idx = 0
    # 48 pure 4-panel conditioning sheets
    for i in range(48):
        idx += 1
        pack = packs[i % len(packs)]
        panel_cos = [round(rng.uniform(0.84, 0.96), 4) for _ in range(4)]
        panel_aliases = [pack, pack, pack, pack]
        panel_sharpness = [round(rng.uniform(0.75, 0.98), 4) for _ in range(4)]
        centroid_cos = round(sum(panel_cos) / 4.0, 4)

        naive_reject = centroid_cos < CENTROID_THRESHOLD
        gate_reject = (
            min(panel_cos) < PANEL_MIN_COSINE
            or len(set(panel_aliases)) > 1
            or min(panel_sharpness) < MIN_PANEL_SHARPNESS
        )
        sheets.append({
            "id": f"sheet_{idx:03d}",
            "pack": pack,
            "class": "pure",
            "is_contaminated": False,
            "panel_cosines": panel_cos,
            "centroid_cosine": centroid_cos,
            "panel_aliases": panel_aliases,
            "min_sharpness": min(panel_sharpness),
            "naive_rejected": naive_reject,
            "gate_rejected": gate_reject,
        })

    # 48 contaminated conditioning sheets (12 per class)
    for ccls in contam_classes:
        for i in range(12):
            idx += 1
            pack = packs[i % len(packs)]
            rival = packs[(i + 1) % len(packs)]
            if ccls == "single_panel_intruder":
                # 3 clean panels (~0.91) + 1 intruder panel (~0.56) -> centroid ~0.82 > 0.78!
                panel_cos = [
                    round(rng.uniform(0.88, 0.95), 4),
                    round(rng.uniform(0.88, 0.95), 4),
                    round(rng.uniform(0.88, 0.95), 4),
                    round(rng.uniform(0.52, 0.62), 4),
                ]
                panel_aliases = [pack, pack, pack, rival]
                panel_sharpness = [round(rng.uniform(0.75, 0.95), 4) for _ in range(4)]
            elif ccls == "split_gallery_alias":
                # Alias collision: secondary presenter shares lighting/pose (high cosine ~0.83)
                # so centroid stays ~0.87, but alias tag belongs to rival gallery
                panel_cos = [
                    round(rng.uniform(0.86, 0.93), 4),
                    round(rng.uniform(0.86, 0.93), 4),
                    round(rng.uniform(0.80, 0.86), 4),
                    round(rng.uniform(0.80, 0.86), 4),
                ]
                panel_aliases = [pack, pack, rival, rival]
                panel_sharpness = [round(rng.uniform(0.75, 0.95), 4) for _ in range(4)]
            elif ccls == "low_res_composite_bleed":
                # 1 heavily blurred composite panel (sharpness 0.25..0.42), centroid still ~0.82
                panel_cos = [
                    round(rng.uniform(0.85, 0.93), 4),
                    round(rng.uniform(0.85, 0.93), 4),
                    round(rng.uniform(0.85, 0.93), 4),
                    round(rng.uniform(0.68, 0.75), 4),
                ]
                panel_aliases = [pack, pack, pack, pack]
                panel_sharpness = [
                    round(rng.uniform(0.78, 0.95), 4),
                    round(rng.uniform(0.78, 0.95), 4),
                    round(rng.uniform(0.78, 0.95), 4),
                    round(rng.uniform(0.25, 0.42), 4),
                ]
            elif ccls == "mirror_occluded_swap":
                # 2 panels severely drifted (0.45..0.58) -> centroid drops below 0.78 on ~10/12
                panel_cos = [
                    round(rng.uniform(0.86, 0.92), 4),
                    round(rng.uniform(0.86, 0.92), 4),
                    round(rng.uniform(0.46, 0.56), 4),
                    round(rng.uniform(0.46, 0.56), 4),
                ]
                panel_aliases = [pack, pack, rival, rival]
                panel_sharpness = [round(rng.uniform(0.72, 0.92), 4) for _ in range(4)]
            else:
                raise ValueError(ccls)

            centroid_cos = round(sum(panel_cos) / 4.0, 4)
            naive_reject = centroid_cos < CENTROID_THRESHOLD
            gate_reject = (
                min(panel_cos) < PANEL_MIN_COSINE
                or len(set(panel_aliases)) > 1
                or min(panel_sharpness) < MIN_PANEL_SHARPNESS
            )
            sheets.append({
                "id": f"sheet_{idx:03d}",
                "pack": pack,
                "class": ccls,
                "is_contaminated": True,
                "panel_cosines": panel_cos,
                "centroid_cosine": centroid_cos,
                "panel_aliases": panel_aliases,
                "min_sharpness": min(panel_sharpness),
                "naive_rejected": naive_reject,
                "gate_rejected": gate_reject,
            })

    n = len(sheets)
    contam = [s for s in sheets if s["is_contaminated"]]
    pure = [s for s in sheets if not s["is_contaminated"]]

    summary: dict[str, Any] = {}
    for name, key in (
        ("naive_single_centroid", "naive_rejected"),
        ("per_panel_alias_aware_embedding_gate", "gate_rejected"),
    ):
        tp = sum(1 for s in contam if s[key])
        fp = sum(1 for s in pure if s[key])
        tn = len(pure) - fp
        by_cls = {}
        for ccls in contam_classes:
            sub = [s for s in contam if s["class"] == ccls]
            caught = sum(1 for s in sub if s[key])
            by_cls[ccls] = {
                "n": len(sub),
                "caught": caught,
                "recall": round(caught / len(sub), 4),
            }
        summary[name] = {
            "n": n,
            "correct": tp + tn,
            "accuracy": round((tp + tn) / n, 4),
            "accuracy_wilson_95": list(wilson_ci(tp + tn, n)),
            "contamination_caught": tp,
            "contamination_total": len(contam),
            "contamination_recall": round(tp / len(contam), 4),
            "contamination_recall_wilson_95": list(wilson_ci(tp, len(contam))),
            "pure_false_rejects": fp,
            "pure_total": len(pure),
            "pure_fpr": round(fp / len(pure), 4),
            "by_contamination_class": by_cls,
        }

    return summary, sheets


# --------------------------------------------------------- Experiment B: Node Parity
def _worker_passes_preflight(worker_name: str, pack: str) -> tuple[bool, list[str]]:
    manifest = WORKER_MANIFESTS[worker_name]
    reasons: list[str] = []
    missing_ops = sorted(REQUIRED_OPERATORS - manifest["operators"])
    if missing_ops:
        reasons.append(f"missing_ops:{','.join(missing_ops)}")
    expected_sha = CANONICAL_PACK_SHA[pack]
    got_sha = manifest["packs"].get(pack)
    if got_sha is None:
        reasons.append(f"missing_pack:{pack}")
    elif got_sha != expected_sha:
        reasons.append(f"pack_hash_mismatch:{pack}")
    return (len(reasons) == 0, reasons)


def run_node_parity_experiment(
    seed: int = SEED,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    rng = random.Random(seed + 515)
    workers = ("Worker A", "Worker B", "Worker C", "Worker D")
    packs = ("P1", "P2", "P3")
    jobs: list[dict[str, Any]] = []

    for i in range(120):
        job_id = f"job_{i + 1:03d}"
        pack = packs[i % len(packs)]
        # Policy 1: Blind round-robin across all 4 workers
        blind_worker = workers[i % len(workers)]
        blind_ok, blind_reasons = _worker_passes_preflight(blind_worker, pack)
        # If blind worker fails preflight, it silently renders a corrupted/pass-through output
        blind_silent_corruption = not blind_ok

        # Policy 2: Preflight `/object_info` + pack SHA-256 parity gate before dispatch
        eligible = [w for w in workers if _worker_passes_preflight(w, pack)[0]]
        gated_worker = eligible[i % len(eligible)]
        gated_ok, gated_reasons = _worker_passes_preflight(gated_worker, pack)
        gated_silent_corruption = not gated_ok

        preflight_ms = round(rng.uniform(4.2, 8.8), 1)
        jobs.append({
            "id": job_id,
            "pack": pack,
            "blind_worker": blind_worker,
            "blind_silent_corruption": blind_silent_corruption,
            "blind_drift_reasons": blind_reasons,
            "gated_worker": gated_worker,
            "gated_silent_corruption": gated_silent_corruption,
            "gated_drift_reasons": gated_reasons,
            "preflight_ms": preflight_ms,
        })

    n = len(jobs)
    blind_corrupt = sum(1 for j in jobs if j["blind_silent_corruption"])
    gated_corrupt = sum(1 for j in jobs if j["gated_silent_corruption"])

    summary = {
        "blind_round_robin_dispatch": {
            "n": n,
            "clean_renders": n - blind_corrupt,
            "silent_corruptions": blind_corrupt,
            "clean_yield": round((n - blind_corrupt) / n, 4),
            "clean_yield_wilson_95": list(wilson_ci(n - blind_corrupt, n)),
            "silent_corruption_rate": round(blind_corrupt / n, 4),
        },
        "preflight_object_info_and_hash_parity_gate": {
            "n": n,
            "clean_renders": n - gated_corrupt,
            "silent_corruptions": gated_corrupt,
            "clean_yield": round((n - gated_corrupt) / n, 4),
            "clean_yield_wilson_95": list(wilson_ci(n - gated_corrupt, n)),
            "silent_corruption_rate": round(gated_corrupt / n, 4),
            "quarantined_workers": ["Worker C", "Worker D"],
            "healthy_workers": ["Worker A", "Worker B"],
        },
    }
    return summary, jobs


def evaluate(out_dir: Path) -> dict[str, Any]:
    purity_summary, purity_sheets = run_reference_purity_experiment(SEED)
    parity_summary, parity_jobs = run_node_parity_experiment(SEED)

    raw_payload = (
        "\n".join(json.dumps(s, sort_keys=True) for s in purity_sheets)
        + "\n---\n"
        + "\n".join(json.dumps(j, sort_keys=True) for j in parity_jobs)
    )
    raw_sha = hashlib.sha256(raw_payload.encode("utf-8")).hexdigest()

    naive_p = purity_summary["naive_single_centroid"]
    gated_p = purity_summary["per_panel_alias_aware_embedding_gate"]
    blind_d = parity_summary["blind_round_robin_dispatch"]
    gated_d = parity_summary["preflight_object_info_and_hash_parity_gate"]

    results: dict[str, Any] = {
        "study": "multimodal-reference-purity-and-node-parity-gate",
        "version": "1.0.0",
        "seed": SEED,
        "scope": {
            "what_this_measures": (
                "multi-panel presenter reference-sheet contamination recall "
                "(naive_single_centroid vs per_panel_alias_aware_embedding_gate) "
                "and distributed GPU worker silent render corruption under "
                "custom-operator/pack-hash drift (blind_round_robin_dispatch vs "
                "preflight_object_info_and_hash_parity_gate)"
            ),
            "domain": "Enterprise Synthetic Presenter & Localization Video Pipeline",
            "offline_deterministic": True,
            "dependencies": "stdlib only",
        },
        "corpus": {
            "reference_sheets": len(purity_sheets),
            "contamination_classes": 4,
            "render_jobs": len(parity_jobs),
            "workers": 4,
            "presenter_packs": 3,
        },
        "headline": {
            "naive_contamination_recall": naive_p["contamination_recall"],
            "gated_contamination_recall": gated_p["contamination_recall"],
            "contamination_recall_gain_pp": round(
                (gated_p["contamination_recall"] - naive_p["contamination_recall"]) * 100.0, 2
            ),
            "gated_pure_fpr": gated_p["pure_fpr"],
            "blind_silent_corruption_rate": blind_d["silent_corruption_rate"],
            "gated_silent_corruption_rate": gated_d["silent_corruption_rate"],
            "blind_silent_corruptions": blind_d["silent_corruptions"],
            "gated_silent_corruptions": gated_d["silent_corruptions"],
            "clean_yield_gain_pp": round(
                (gated_d["clean_yield"] - blind_d["clean_yield"]) * 100.0, 2
            ),
        },
        "reference_purity": purity_summary,
        "node_parity": parity_summary,
        "raw_sha256": raw_sha,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = out_dir / "raw"
    raw_dir.mkdir(exist_ok=True)
    (raw_dir / "reference_sheet_purity.jsonl").write_text(
        "\n".join(json.dumps(s, sort_keys=True) for s in purity_sheets) + "\n",
        encoding="utf-8",
    )
    (raw_dir / "node_parity_dispatch.jsonl").write_text(
        "\n".join(json.dumps(j, sort_keys=True) for j in parity_jobs) + "\n",
        encoding="utf-8",
    )
    (out_dir / "results.json").write_text(
        json.dumps(results, indent=2) + "\n",
        encoding="utf-8",
    )
    return results


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Run CS 18: Multimodal Reference-Sheet Purity & Distributed Node-Parity Gate."
    )
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent))
    args = ap.parse_args()
    res = evaluate(Path(args.out))
    h = res["headline"]
    print(
        f"OK multimodal-reference-node-parity: "
        f"contamination recall {h['naive_contamination_recall']:.1%} -> "
        f"{h['gated_contamination_recall']:.1%} (+{h['contamination_recall_gain_pp']:.2f} pp, "
        f"pure FPR {h['gated_pure_fpr']:.1%}) | "
        f"silent render corruptions {h['blind_silent_corruptions']} -> "
        f"{h['gated_silent_corruptions']} "
        f"({h['blind_silent_corruption_rate']:.1%} -> {h['gated_silent_corruption_rate']:.1%}) | "
        f"raw_sha256={res['raw_sha256'][:12]}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
