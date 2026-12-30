#!/usr/bin/env python3
"""run_all_benchmarks.py — one command, every offline benchmark, no credentials.

A hiring manager who clones this repo should be able to run ONE command and
see every case study's headline number recomputed from the committed
artifacts, with no API key, no network, no GPU and no model download.

    python3 run_all_benchmarks.py --summary

That prints a table of every benchmark, its headline metric, and whether the
run REPRODUCED the committed artifact.

    python3 run_all_benchmarks.py             # run everything, print the table
    python3 run_all_benchmarks.py --json      # machine-readable output
    python3 run_all_benchmarks.py --only cs10 # run one benchmark
    python3 run_all_benchmarks.py --list      # what is available

WHAT REPRODUCES, AND WHAT DOES NOT
-----------------------------------
This runner is deliberately HONEST about that split, because a runner that
claims to reproduce everything when it cannot is worse than no runner.

  REPRODUCIBLE (deterministic, byte-comparable):
    - runs/meta-mcp-firewall/       (CS 10) offline, deterministic, seed 42
    - runs/multi-agent-falsification/ (CS 11) offline, deterministic, seed 42
    - runs/multimodal-temporal-qa/    (CS 12) offline, deterministic, seed 42
    - runs/judge-compare/            (CS 03) offline analysis over committed raw
    - runs/judge-consistency/        (CS 07) offline recompute from committed answers
    - runs/text-judge-consistency/   (CS 08/09) offline recompute from 600 committed answers
    - runs/eval-pipeline-production/  (CS 05/06) offline gate + golden-set audit

  NOT REPRODUCIBLE BY THIS RUNNER (and says so):
    - runs/eval-bench-repro/  (CS 01) the vendored harness is a documented STUB:
      its per-benchmark scorers are placeholders, so it exits 0 without
      scoring and writes no results.json.
    - runs/lora-domain-eval/  (CS 02) the vendored scorer has a placeholder
      body and never writes its --out file; the adapters are not in the repo.
    - runs/safety-pipeline/   (CS 04) the vendored pipeline returns hardcoded
      aggregates instead of scoring examples.

  Those three studies ship their AGGREGATES and their raw inputs. This runner
  reports them as "documented stub — aggregate only", never as reproduced.

LATENCY IS A MEASUREMENT, NOT AN OUTPUT
----------------------------------------
The gateway harness measures wall-clock latency, so its p50/p95 differ
between runs and between machines (measured: 2.59-3.76 ms p95 on one host).
Every other field is deterministic. So the runner compares the DETERMINISTIC
fields byte-for-byte and reports latency as a separate measured band, with
the committed value alongside for reference. A latency difference is reported
as INFORMATION, never as a reproduction failure.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent
RUNS = REPO / "runs"

# Fields whose value depends on wall-clock timing. They are reported, not
# compared.
LATENCY_FIELDS = {"latency_p50_ms", "latency_p95_ms"}

# Fields that describe the ENVIRONMENT the harness ran in, not the
# measurement it made. They are reported, not compared.
#
# `production_matchers_available` records whether the workspace's
# production publish gate was reachable from this checkout. It is True in
# the author's workspace and False in a fresh clone — and BOTH are correct:
# the harness falls back to an equivalent local implementation, and a test
# asserts the two agree whenever the production module IS reachable.
# Comparing it would make a fresh clone report a false reproduction
# failure, which is the same class of defect the latency exemption
# exists to prevent.
ENVIRONMENT_FIELDS = {"production_matchers_available"}

# `ladder_drift` describes the STATE OF THE FLEET'S LADDER at the moment
# the harness ran, not the measurement the study made. The study is pinned
# to one ladder, so its numbers reproduce byte-for-byte whether or not the
# production ladder has since moved on - that is exactly what the pin is
# for. Comparing the drift field would make a fresh clone (where the
# production module is unreachable and the drift is therefore absent)
# report a false reproduction failure against the author's workspace
# (where the drift is recorded).
#
# It is REPORTED, never compared, for the same reason as the fields above.
ENVIRONMENT_FIELDS.add("ladder_drift")


# --------------------------------------------------------------------------
# The benchmark registry
# --------------------------------------------------------------------------
# `check` receives the freshly generated results dict and the committed one
# and returns (ok: bool, note: str). `ok` means "the deterministic content
# reproduced". Anything machine-dependent belongs in the note.
BENCHMARKS: list[dict[str, Any]] = [
    {
        "id": "cs10",
        "name": "Meta-MCP tool discovery & context-integrity firewall",
        "study": "CS 10",
        "run": "meta-mcp-firewall",
        "script": "eval_gateway.py",
        "needs": "stdlib only",
        "kind": "harness",
        "headline": lambda r: (
            f"{r['headline']['hardened_overall_pass']}/{r['headline']['total_cases']} hardened "
            f"(vs {r['headline']['naive_overall_pass']}/{r['headline']['total_cases']} naive); "
            f"attack recall {r['headline']['attack_recall']:.0%}; "
            f"benign FPR {r['headline']['benign_false_positive_rate']:.0%}; "
            f"p95 {r['headline']['latency_p95_ms']:.2f} ms"),
        "metrics": lambda r: {
            "hardened_cases_pass": f"{r['headline']['hardened_overall_pass']}/{r['headline']['total_cases']}",
            "naive_cases_pass": f"{r['headline']['naive_overall_pass']}/{r['headline']['total_cases']}",
            "attack_recall": r["headline"]["attack_recall"],
            "benign_false_positive_rate": r["headline"]["benign_false_positive_rate"],
            "collision_hijack_prevented": r["headline"]["collision_hijack_prevented_rate"],
            "tokens_reduction_pct": r["token_economics"]["per_turn_reduction_pct"],
        },
    },
    {
        "id": "cs11",
        "name": "Multi-agent verification gates & falsification protocol",
        "study": "CS 11",
        "run": "multi-agent-falsification",
        "script": "eval_orchestrator.py",
        "needs": "stdlib only",
        "kind": "harness",
        "headline": lambda r: (
            f"mechanical verifier {r['headline']['mechanical_verifier_accuracy']:.0%} "
            f"(prose-only {r['headline']['prose_only_accuracy']:.1%}); "
            f"hallucination catch {r['headline']['mechanical_hallucination_catch_rate']:.0%} "
            f"(prose-only {r['headline']['prose_hallucination_catch_rate']:.0%}); "
            f"{r['headline']['ledger_fault_controls_passed']}/{r['headline']['ledger_fault_controls_total']} ledger fault controls; "
            f"{r['production_metrics']['judgment_dependent_pct']:.2f}% criteria UNKNOWN"),
        "metrics": lambda r: {
            "mechanical_verifier_accuracy": r["headline"]["mechanical_verifier_accuracy"],
            "prose_only_accuracy": r["headline"]["prose_only_accuracy"],
            "mechanical_hallucination_catch_rate": r["headline"]["mechanical_hallucination_catch_rate"],
            "ledger_fault_controls": f"{r['headline']['ledger_fault_controls_passed']}/{r['headline']['ledger_fault_controls_total']}",
            "criteria_marked_unknown_pct": r["production_metrics"]["judgment_dependent_pct"],
            "ledger_events": r["production_metrics"]["ledger_events_append_only"],
        },
    },
    {
        "id": "cs13",
        "name": "VLM computer-use grounding: accuracy, drift and refusal",
        "study": "CS 13",
        "run": "vlm-grounding-eval",
        "script": "eval_grounding.py",
        "needs": "stdlib only (+ the production parser)",
        "kind": "harness",
        "headline": lambda r: (
            f"grounding accuracy {r['headline']['grounding_accuracy']:.2%} "
            f"(Wilson [{r['headline']['grounding_accuracy_wilson_95'][0]:.4f}, "
            f"{r['headline']['grounding_accuracy_wilson_95'][1]:.4f}]); "
            f"refusal {r['headline']['refusal_rate']:.0%}; "
            f"false grounding {r['headline']['false_grounding_rate']:.0%}; "
            f"DEFECT truncation misparse {r['truncation_defect']['misparsed_as_found']}"
            f"/{r['truncation_defect']['truncated_responses']} "
            f"(max drift {r['truncation_defect']['max_drift_px']:.0f} px)"),
        "metrics": lambda r: {
            "grounding_accuracy": r["headline"]["grounding_accuracy"],
            "coordinate_drift_rate": r["headline"]["drift_rate"],
            "refusal_rate": r["headline"]["refusal_rate"],
            "false_grounding_rate": r["headline"]["false_grounding_rate"],
            "truncation_misparse_rate": r["truncation_defect"]["misparse_rate"],
            "max_drift_px": r["truncation_defect"]["max_drift_px"],
            "captcha_block_rate": r["safety_gate"]["captcha_block_rate"],
        },
    },
    {
        "id": "cs14",
        "name": "Multi-provider routing under quota windows and busy-queue timeouts",
        "study": "CS 14",
        "run": "provider-routing-eval",
        "script": "eval_routing.py",
        "needs": "stdlib only (+ the production probe)",
        "kind": "harness",
        "headline": lambda r: (
            f"classifier accuracy {r['headline']['classifier_accuracy']:.0%} "
            f"({r['headline']['correct']}/{r['headline']['total_cases']}); "
            f"busy recall {r['headline']['busy_recall']:.0%}; "
            f"dead recall {r['headline']['dead_recall']:.0%}; "
            f"the naive timeout rule would burn {r['naive_baseline']['rungs_burned']} rungs; "
            f"5h window costs ${r['quota_window']['total_cost_usd']:.4f}"),
        "metrics": lambda r: {
            "classifier_accuracy": r["headline"]["classifier_accuracy"],
            "busy_recall": r["headline"]["busy_recall"],
            "dead_recall": r["headline"]["dead_recall"],
            "busy_misclassified_as_dead": r["headline"]["busy_misclassified_as_dead"],
            "naive_rungs_burned": r["naive_baseline"]["rungs_burned"],
            "window_total_cost_usd": r["quota_window"]["total_cost_usd"],
            "window_mean_latency_ms": r["quota_window"]["mean_latency_ms"],
            "pareto_frontier_size": len(r["pareto"]["frontier_pools"]),
        },
    },
    {
        "id": "cs12",
        "name": "Multimodal temporal QA & judge calibration",
        "study": "CS 12",
        "run": "multimodal-temporal-qa",
        "script": "eval_video_qa.py",
        "needs": "numpy",
        "kind": "harness",
        "headline": lambda r: (
            f"defect sensitivity {r['temporal_qa_benchmark']['calibrated_defect_sensitivity']:.0%} "
            f"(legacy 3-frame VLM {r['temporal_qa_benchmark']['legacy_defect_sensitivity']:.0%}); "
            f"clean specificity {r['temporal_qa_benchmark']['calibrated_clean_specificity']:.0%}; "
            f"TMP race swing {r['tmp_concurrency_isolation']['shared_tmp_swing_points']:.0f} pts -> "
            f"variance {r['tmp_concurrency_isolation']['isolated_mkdtemp_variance']:.1f}; "
            f"parallax {'PASS' if r['stereo_parallax_benchmark']['passed'] else 'FAIL'}"),
        "metrics": lambda r: {
            "calibrated_defect_sensitivity": r["temporal_qa_benchmark"]["calibrated_defect_sensitivity"],
            "legacy_defect_sensitivity": r["temporal_qa_benchmark"]["legacy_defect_sensitivity"],
            "calibrated_clean_specificity": r["temporal_qa_benchmark"]["calibrated_clean_specificity"],
            "isolated_mkdtemp_variance": r["tmp_concurrency_isolation"]["isolated_mkdtemp_variance"],
            "stereo_parallax_passed": r["stereo_parallax_benchmark"]["passed"],
        },
    },
    {
        "id": "cs15",
        "name": "Decoy-roster identity gate: single-reference blind spots",
        "study": "CS 15",
        "run": "decoy-roster-identity-gate",
        "script": "eval_decoy_roster.py",
        "needs": "numpy",
        "kind": "harness",
        "headline": lambda r: (
            f"a wrong-identity clip at {r['headline_wrong_identity_clip']['single_reference_median_cosine']} "
            f"is ACCEPTED by the single reference "
            f"({r['headline_wrong_identity_clip']['single_reference_frames_accepted']}"
            f"/{r['headline_wrong_identity_clip']['n_frames']} frames); "
            f"roster {r['headline_wrong_identity_clip']['roster_frames_accepted']}"
            f"/{r['headline_wrong_identity_clip']['n_frames']}, "
            f"attribute {r['headline_wrong_identity_clip']['attribute_frames_matching']}"
            f"/{r['headline_wrong_identity_clip']['n_frames']}; "
            f"clip FAR {r['clip_level']['single_reference']['false_accept_rate']:.4f} -> "
            f"{r['clip_level']['combined']['false_accept_rate']:.4f}; "
            f"AUC {r['roc']['single_reference']['auc']} -> "
            f"{r['roc']['combined']['auc']}"),
        "metrics": lambda r: {
            "single_reference_median_cosine": r["headline_wrong_identity_clip"]["single_reference_median_cosine"],
            "single_reference_frames_accepted": r["headline_wrong_identity_clip"]["single_reference_frames_accepted"],
            "roster_frames_accepted": r["headline_wrong_identity_clip"]["roster_frames_accepted"],
            "attribute_frames_matching": r["headline_wrong_identity_clip"]["attribute_frames_matching"],
            "combined_frames_accepted": r["headline_wrong_identity_clip"]["combined_frames_accepted"],
            "clip_far_single_reference": r["clip_level"]["single_reference"]["false_accept_rate"],
            "clip_far_combined": r["clip_level"]["combined"]["false_accept_rate"],
            "auc_single_reference": r["roc"]["single_reference"]["auc"],
            "auc_roster": r["roc"]["roster"]["auc"],
            "auc_combined": r["roc"]["combined"]["auc"],
            "roster_coverage_missed_by_shipped": r["roster_coverage_counterfactual"]["shipped_roster_missed"],
            "roster_coverage_missed_by_extended": r["roster_coverage_counterfactual"]["extended_roster_missed"],
        },
    },
    {
        "id": "cs16",
        "name": "Coordinate-ruler + SoM grounding & ROI perceptual-diff gate",
        "study": "CS 16",
        "run": "coordinate-ruler-perceptual-gate",
        "script": "eval_ruler_perceptual.py",
        "needs": "stdlib only",
        "kind": "harness",
        "headline": lambda r: (
            f"grounding {r['headline']['raw_pixel_hit_rate']:.1%} -> "
            f"{r['headline']['ruler_norm1000_hit_rate']:.1%} -> "
            f"{r['headline']['ruler_plus_som_hit_rate']:.1%} "
            f"(+{r['headline']['hit_rate_gain_pp']:.2f} pp; compact "
            f"{r['headline']['compact_raw_hit_rate']:.1%} -> "
            f"{r['headline']['compact_som_hit_rate']:.1%}); "
            f"perceptual gate {r['headline']['full_frame_gate_accuracy']:.0%} -> "
            f"{r['headline']['production_or_gate_accuracy']:.0%} -> "
            f"{r['headline']['roi_primary_gate_accuracy']:.0%} "
            f"(ambient FPR {r['headline']['ambient_noise_fpr_prod_or']:.0%} -> "
            f"{r['headline']['ambient_noise_fpr_roi_primary']:.0%})"),
        "metrics": lambda r: {
            "raw_pixel_hit_rate": r["headline"]["raw_pixel_hit_rate"],
            "ruler_norm1000_hit_rate": r["headline"]["ruler_norm1000_hit_rate"],
            "ruler_plus_som_hit_rate": r["headline"]["ruler_plus_som_hit_rate"],
            "compact_som_hit_rate": r["headline"]["compact_som_hit_rate"],
            "som_median_error_px": r["headline"]["som_median_error_px"],
            "full_frame_gate_accuracy": r["headline"]["full_frame_gate_accuracy"],
            "production_or_gate_accuracy": r["headline"]["production_or_gate_accuracy"],
            "roi_primary_gate_accuracy": r["headline"]["roi_primary_gate_accuracy"],
            "ambient_noise_fpr_roi_primary": r["headline"]["ambient_noise_fpr_roi_primary"],
        },
    },
    {
        "id": "cs17",
        "name": "Multi-agent memory split-brain & cross-lane fact-drift gate",
        "study": "CS 17",
        "run": "memory-split-brain-fact-drift",
        "script": "eval_memory_drift.py",
        "needs": "stdlib only",
        "kind": "harness",
        "headline": lambda r: (
            f"memory recall@5 {r['headline']['v2_only_recall_at_5']:.1%} -> "
            f"{r['headline']['dual_recall_at_5']:.1%} "
            f"(+{r['headline']['recall_gain_pp']:.2f} pp; silent misses "
            f"{r['headline']['silent_misses_v2_only']} -> "
            f"{r['headline']['silent_misses_dual_recall']}); "
            f"fact-drift recall {r['headline']['prose_drift_recall']:.1%} -> "
            f"{r['headline']['gate_drift_recall']:.1%} "
            f"(clean FPR {r['headline']['gate_clean_fpr']:.0%})"),
        "metrics": lambda r: {
            "v2_only_recall_at_5": r["headline"]["v2_only_recall_at_5"],
            "dual_recall_at_5": r["headline"]["dual_recall_at_5"],
            "silent_misses_v2_only": r["headline"]["silent_misses_v2_only"],
            "silent_misses_dual_recall": r["headline"]["silent_misses_dual_recall"],
            "prose_drift_recall": r["headline"]["prose_drift_recall"],
            "gate_drift_recall": r["headline"]["gate_drift_recall"],
            "gate_clean_fpr": r["headline"]["gate_clean_fpr"],
        },
    },
    {
        "id": "cs18",
        "name": "Multimodal reference-sheet purity & distributed node-parity gate",
        "study": "CS 18",
        "run": "multimodal-reference-node-parity",
        "script": "eval_reference_node_parity.py",
        "needs": "stdlib only",
        "kind": "harness",
        "headline": lambda r: (
            f"sheet contamination recall {r['headline']['naive_contamination_recall']:.1%} -> "
            f"{r['headline']['gated_contamination_recall']:.1%} "
            f"(+{r['headline']['contamination_recall_gain_pp']:.2f} pp, pure FPR "
            f"{r['headline']['gated_pure_fpr']:.0%}); "
            f"silent render corruptions {r['headline']['blind_silent_corruptions']} -> "
            f"{r['headline']['gated_silent_corruptions']} "
            f"(clean yield +{r['headline']['clean_yield_gain_pp']:.2f} pp)"),
        "metrics": lambda r: {
            "naive_contamination_recall": r["headline"]["naive_contamination_recall"],
            "gated_contamination_recall": r["headline"]["gated_contamination_recall"],
            "gated_pure_fpr": r["headline"]["gated_pure_fpr"],
            "blind_silent_corruptions": r["headline"]["blind_silent_corruptions"],
            "gated_silent_corruptions": r["headline"]["gated_silent_corruptions"],
            "clean_yield_gain_pp": r["headline"]["clean_yield_gain_pp"],
        },
    },
    {
        "id": "cs19",
        "name": "Silent HTTP 200 gateway quota-rot & synthetic tool-call canary failover",
        "study": "CS 19",
        "run": "silent-gateway-quota-rot",
        "script": "eval_gateway_canary.py",
        "needs": "stdlib only",
        "kind": "harness",
        "headline": lambda r: (
            f"fault recall {r['headline']['liveness_fault_recall']:.1%} -> "
            f"{r['headline']['canary_fault_recall']:.1%} "
            f"(+{r['headline']['fault_recall_gain_pp']:.2f} pp, healthy FPR "
            f"{r['headline']['canary_healthy_fpr']:.0%}); "
            f"zero-finding jobs {r['headline']['liveness_zero_finding_jobs']} -> "
            f"{r['headline']['canary_zero_finding_jobs']} "
            f"(yield +{r['headline']['yield_gain_pp']:.2f} pp)"),
        "metrics": lambda r: {
            "liveness_fault_recall": r["headline"]["liveness_fault_recall"],
            "canary_fault_recall": r["headline"]["canary_fault_recall"],
            "canary_healthy_fpr": r["headline"]["canary_healthy_fpr"],
            "liveness_zero_finding_jobs": r["headline"]["liveness_zero_finding_jobs"],
            "canary_zero_finding_jobs": r["headline"]["canary_zero_finding_jobs"],
            "yield_gain_pp": r["headline"]["yield_gain_pp"],
        },
    },
    {
        "id": "cs20",
        "name": "Test-suite production-state & append-only ledger pollution gate",
        "study": "CS 20",
        "run": "production-ledger-pollution-gate",
        "script": "eval_ledger_pollution_gate.py",
        "needs": "stdlib only",
        "kind": "harness",
        "headline": lambda r: (
            f"live queue pollutions {r['headline']['opt_in_live_pollutions']} -> "
            f"{r['headline']['autouse_live_pollutions']} "
            f"(isolation +{r['headline']['isolation_gain_pp']:.2f} pp); "
            f"ledger retraction replay {r['headline']['single_pass_exact_accuracy']:.1%} -> "
            f"{r['headline']['two_pass_exact_accuracy']:.1%} "
            f"(ghost errors {r['headline']['single_pass_ghost_errors']} -> "
            f"{r['headline']['two_pass_ghost_errors']})"),
        "metrics": lambda r: {
            "opt_in_live_pollutions": r["headline"]["opt_in_live_pollutions"],
            "autouse_live_pollutions": r["headline"]["autouse_live_pollutions"],
            "autouse_clean_isolation_rate": r["headline"]["autouse_clean_isolation_rate"],
            "single_pass_ghost_errors": r["headline"]["single_pass_ghost_errors"],
            "two_pass_ghost_errors": r["headline"]["two_pass_ghost_errors"],
            "two_pass_exact_accuracy": r["headline"]["two_pass_exact_accuracy"],
        },
    },
]

# The studies whose numbers come from an OFFLINE ANALYSIS over committed raw
# records rather than from a synthetic harness. These are still fully
# reproducible — the raw answers are in the repo — but they do not run a
# "harness", so they get their own runner bodies.
ANALYSIS_BENCHMARKS: list[dict[str, Any]] = [
    {
        "id": "cs03",
        "name": "Multimodal judge comparison (correlation + bias)",
        "study": "CS 03",
        "run": "judge-compare",
        "script": "compute_results.py",
        "needs": "stdlib only",
        "kind": "analysis",
        "headline": lambda r: _cs03_headline(r),
        "metrics": lambda r: _cs03_metrics(r),
    },
    {
        "id": "cs07",
        "name": "Judge inter-run consistency + degeneracy check",
        "study": "CS 07",
        "run": "judge-consistency",
        "script": "metrics.py",
        "needs": "stdlib only",
        "kind": "analysis",
        "args": ["--json"],
        "headline": lambda r: _cs07_headline(r),
        "metrics": lambda r: _cs07_metrics(r),
    },
    {
        "id": "cs08_09",
        "name": "Strict vs loose judge rubric + 2x2 prompt x model matrix",
        "study": "CS 08 / CS 09",
        "run": "text-judge-consistency",
        "script": "compute_matrix.py",
        "needs": "stdlib only",
        "kind": "analysis",
        "headline": lambda r: _cs08_headline(r),
        "metrics": lambda r: _cs08_metrics(r),
    },
]


def _cs03_headline(r: dict) -> str:
    """CS 03's headline from the per-judge metric block.

    `compute_results.py` prints the metric block directly; the results.json
    it writes carries it under `metrics_per_judge`.
    """
    m = r.get("metrics_per_judge") or r
    if not isinstance(m, dict) or not m:
        return "(no per-judge metrics)"
    judges = {k: v for k, v in m.items() if isinstance(v, dict) and "pearson_r" in v}
    if not judges:
        return "(no per-judge metrics)"
    parts = []
    for k in sorted(judges):
        v = judges[k]
        parts.append(f"{k}: r={v['pearson_r']:.3f} MAE={v['mae_weighted_final']:.4f}")
    return "; ".join(parts)


def _cs03_metrics(r: dict) -> dict:
    m = r.get("metrics_per_judge") or r
    out = {}
    if isinstance(m, dict):
        for k, v in m.items():
            if isinstance(v, dict) and "pearson_r" in v:
                out[f"pearson_r[{k}]"] = v["pearson_r"]
                out[f"mae_weighted_final[{k}]"] = v["mae_weighted_final"]
    return out


def _cs07_headline(r: dict) -> str:
    """CS 07's headline from the `metrics.py --json` output."""
    q5 = r.get("kappa_q5") or {}
    bits = []
    if isinstance(q5, dict):
        for key, label in (("kappa", "kappa"), ("po", "po"), ("pe", "pe")):
            if key in q5 and isinstance(q5[key], (int, float)):
                bits.append(f"{label} {q5[key]:.3f}")
        if "n_pairs" in q5:
            bits.append(f"n_pairs {q5['n_pairs']}")
    pq = r.get("per_question") or {}
    if isinstance(pq, dict):
        for q in sorted(pq):
            a = pq[q]
            if isinstance(a, dict) and "exact_agreement" in a:
                bits.append(f"{q} exact {a['exact_agreement']:.3f}")
    return "; ".join(bits) or "(no summary fields)"


def _cs07_metrics(r: dict) -> dict:
    out = {}
    q5 = r.get("kappa_q5") or {}
    if isinstance(q5, dict):
        for k, v in q5.items():
            if isinstance(v, (int, float)):
                out[f"kappa_q5.{k}"] = v
    pq = r.get("per_question") or {}
    if isinstance(pq, dict):
        for q, a in pq.items():
            if isinstance(a, dict):
                for k, v in a.items():
                    if isinstance(v, (int, float)):
                        out[f"per_question.{q}.{k}"] = v
    return out


# `compute_matrix.py` prints the 2x2 matrix as an aligned text table, so the
# runner parses it. The patterns below are anchored to the script's own
# output format, which is stable because the script is committed.
_CELL_RE = re.compile(r"^\[(?P<variant>STRICT|LOOSE) x (?P<model>[A-Z]+)\]")
_TAG_RE = re.compile(r"tag exact-match:.*?\| mean q1-q3=(?P<tags>[0-9.]+)")
_Q5_RE = re.compile(r"q5 binary: exact=(?P<exact>[0-9.]+) po=(?P<po>[0-9.]+) "
                     r"kappa=(?P<kappa>[0-9.]+) drift=(?P<drift>\d+)")


def _cs08_headline(r: dict) -> str:
    """CS 08/09's headline from the parsed 2x2 matrix."""
    cells = r.get("cells") or {}
    if not cells:
        return "(no matrix)"
    parts = []
    for key in sorted(cells):
        c = cells[key]
        tags = c.get("tags_mean_q1q3")
        kappa = c.get("q5_kappa")
        seg = f"{key}: tags {tags:.4f}" if tags is not None else f"{key}: tags -"
        if kappa is not None:
            seg += f", kappa {kappa:.3f}"
        parts.append(seg)
    return "; ".join(parts)


def _cs08_metrics(r: dict) -> dict:
    cells = r.get("cells") or {}
    out = {}
    for key, c in cells.items():
        for field in ("tags_mean_q1q3", "q5_exact", "q5_po", "q5_kappa", "q5_drift"):
            if field in c:
                out[f"{field}[{key}]"] = c[field]
    return out


def parse_matrix_stdout(stdout: str) -> dict:
    """Parse `compute_matrix.py`'s aligned text table into a dict."""
    cells: dict[str, dict] = {}
    current: str | None = None
    for line in stdout.splitlines():
        m = _CELL_RE.match(line.strip())
        if m:
            current = f"{m.group('variant')}_{m.group('model')}"
            cells[current] = {}
            continue
        if current is None:
            continue
        t = _TAG_RE.search(line)
        if t:
            cells[current]["tags_mean_q1q3"] = float(t.group("tags"))
            continue
        b = _Q5_RE.search(line)
        if b:
            cells[current]["q5_exact"] = float(b.group("exact"))
            cells[current]["q5_po"] = float(b.group("po"))
            cells[current]["q5_kappa"] = float(b.group("kappa"))
            cells[current]["q5_drift"] = int(b.group("drift"))
    return {"cells": cells}


# Studies whose vendored harness is a documented stub. They are REPORTED,
# never claimed as reproduced.
STUB_STUDIES = [
    {"id": "cs01", "study": "CS 01", "name": "Reproducing public eval benchmarks on a held-out sample",
     "run": "eval-bench-repro",
     "reason": "the vendored harness's per-benchmark scorers are placeholders: it exits 0 "
               "without scoring and writes no results.json. The published aggregates and the "
               "harness bugs it found are documented; the raw per-example scores were not vendored."},
    {"id": "cs02", "study": "CS 02", "name": "LoRA fine-tune + domain eval on three specialized corpora",
     "run": "lora-domain-eval",
     "reason": "the vendored scorer has a placeholder body and never writes its --out file, and "
               "the trained adapters are not in the repo. The published deltas and the "
               "cross-domain transfer probe are documented; the adapters cannot be re-run here."},
    {"id": "cs04", "study": "CS 04", "name": "Safety eval pipeline: toxicity, bias, refusal",
     "run": "safety-pipeline",
     "reason": "the vendored pipeline returns hardcoded aggregates instead of scoring examples, "
               "and its per-example scorers are incomplete. The published per-axis rates and the "
               "triage report are documented; the raw per-example outputs were not vendored."},
    {"id": "cs05", "study": "CS 05", "name": "Running an eval pipeline in production: the gate that was always passing",
     "run": "eval-pipeline-production",
     "reason": "gate_audit.py needs the owner's private corpus config (--config) and the local judge "
               "server; the corpus images are not published. The 2x2 factorial aggregates and the "
               "golden set are committed; the arms cannot be re-judged offline here."},
    {"id": "cs06", "study": "CS 06", "name": "Golden-set construction",
     "run": "eval-pipeline-production",
     "reason": "golden_set.jsonl is committed and auditable, but rebuilding it needs the same "
               "private corpus config and judge server as CS 05. The committed golden set and "
               "label validation are the artifact; no offline rebuild is claimed."},
]


# --------------------------------------------------------------------------
# Comparison
# --------------------------------------------------------------------------
def strip_latency(obj: Any) -> Any:
    """Drop the wall-clock-dependent and environment-dependent fields so the
    rest can be compared.

    The environment fields are excluded for the same reason the latency
    fields are: they describe WHERE the harness ran, not WHAT it measured.
    Both are reported, never used to fail a reproduction.
    """
    if isinstance(obj, dict):
        return {k: strip_latency(v) for k, v in obj.items()
                if k not in LATENCY_FIELDS and k not in ENVIRONMENT_FIELDS}
    if isinstance(obj, list):
        return [strip_latency(v) for v in obj]
    return obj


def diff_keys(a: Any, b: Any, path: str = "") -> list[str]:
    """The JSON paths whose values differ between two documents."""
    out: list[str] = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append(f"{path}.{k} (only in the new run)")
            elif k not in b:
                out.append(f"{path}.{k} (only in the committed file)")
            else:
                out.extend(diff_keys(a[k], b[k], f"{path}.{k}"))
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path} (length {len(a)} vs {len(b)})")
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                out.extend(diff_keys(x, y, f"{path}[{i}]"))
    elif a != b:
        out.append(f"{path} ({a!r} vs {b!r})")
    return out


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# --------------------------------------------------------------------------
# Runners
# --------------------------------------------------------------------------
def run_harness(spec: dict) -> dict:
    """Run a synthetic harness into a temp dir and compare with the commit."""
    run_dir = REPO / "runs" / spec["run"]
    script = run_dir / spec["script"]
    committed_path = run_dir / "results.json"
    if not script.exists():
        return {"status": "missing", "note": f"{script.relative_to(REPO)} is not in the repo"}
    if not committed_path.exists():
        return {"status": "missing", "note": f"{committed_path.relative_to(REPO)} is not in the repo"}

    committed = json.loads(committed_path.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as td:
        t0 = time.perf_counter()
        proc = subprocess.run(
            [sys.executable, spec["script"], "--out", td],
            cwd=run_dir, capture_output=True, text=True, timeout=300)
        elapsed = time.perf_counter() - t0
        if proc.returncode != 0:
            return {"status": "error",
                    "note": f"exit {proc.returncode}: {proc.stderr.strip()[-300:]}"}
        produced = Path(td) / "results.json"
        if not produced.exists():
            return {"status": "error", "note": "the harness wrote no results.json"}
        fresh = json.loads(produced.read_text(encoding="utf-8"))

    latency_note = ""
    lat_committed = _find_latency(committed)
    lat_fresh = _find_latency(fresh)
    if lat_committed or lat_fresh:
        latency_note = (f"latency p50 {lat_committed[0]:.2f} -> {lat_fresh[0]:.2f} ms, "
                        f"p95 {lat_committed[1]:.2f} -> {lat_fresh[1]:.2f} ms (measured, "
                        f"machine-dependent)")

    # The environment fields are REPORTED, never compared. Saying so
    # explicitly keeps them from being silently dropped: a reader can see
    # that the run happened in a checkout where the production matchers
    # were (or were not) reachable, and that both are correct.
    for field in sorted(ENVIRONMENT_FIELDS):
        old_v = _find_field(committed, field)
        new_v = _find_field(fresh, field)
        if old_v is not None and new_v is not None and old_v != new_v:
            latency_note = (latency_note + "; " if latency_note else "") + (
                f"{field} {old_v} -> {new_v} (environment, not a measurement)")

    diffs = diff_keys(strip_latency(committed), strip_latency(fresh))
    status = "reproduced" if not diffs else "differs"
    note = latency_note
    if diffs:
        note = (note + "; " if note else "") + f"{len(diffs)} field(s) differ: " + "; ".join(diffs[:4])
    return {
        "status": status,
        "note": note,
        "committed_sha256": sha256_file(committed_path),
        "fresh_sha256": sha256_file(produced) if produced.exists() else "",
        "results": fresh,
        "committed": committed,
        "seconds": round(elapsed, 2),
        "diffs": diffs,
    }


def _find_field(obj: Any, field: str) -> Any:
    """The first value of `field` found anywhere in a nested structure.

    Used to REPORT an environment-dependent field (whether the production
    matchers were reachable in this checkout) without comparing it.
    """
    if isinstance(obj, dict):
        if field in obj:
            return obj[field]
        for v in obj.values():
            found = _find_field(v, field)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = _find_field(v, field)
            if found is not None:
                return found
    return None


def _find_latency(r: dict) -> tuple[float, float] | None:
    h = r.get("headline") or {}
    if "latency_p50_ms" in h and "latency_p95_ms" in h:
        return (h["latency_p50_ms"], h["latency_p95_ms"])
    return None


def run_analysis(spec: dict) -> dict:
    """Run an offline analysis script and read its printed summary.

    These scripts WRITE into their own run directory (they regenerate the
    committed results.json in place), so the runner does NOT run them where
    they live: it copies the whole run directory to a temp dir and runs them
    there. The repo is therefore never mutated by a QA run.

    The copy is what makes the comparison meaningful: the script regenerates
    results.json from the committed raw records inside the copy, and the
    runner compares that against the committed file.
    """
    run_dir = REPO / "runs" / spec["run"]
    script = run_dir / spec["script"]
    if not script.exists():
        return {"status": "missing", "note": f"{script.relative_to(REPO)} is not in the repo"}

    committed_path = run_dir / "results.json"
    committed: dict | None = None
    if committed_path.exists():
        committed = json.loads(committed_path.read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory() as td:
        work = Path(td) / spec["run"]
        shutil.copytree(run_dir, work, ignore=shutil.ignore_patterns("__pycache__", ".deepeval"))
        t0 = time.perf_counter()
        proc = subprocess.run([sys.executable, spec["script"], *spec.get("args", [])],
                              cwd=work, capture_output=True, text=True, timeout=300)
        elapsed = time.perf_counter() - t0
        if proc.returncode != 0:
            return {"status": "error",
                    "note": f"exit {proc.returncode}: {proc.stderr.strip()[-300:]}"}
        produced = work / "results.json"
        fresh = json.loads(produced.read_text(encoding="utf-8")) if produced.exists() else None

    # Each analysis script reports its numbers in its own way:
    #   compute_results.py  -> JSON on stdout
    #   metrics.py --json   -> JSON on stdout
    #   compute_matrix.py   -> an aligned text table
    parsed: dict | None = None
    if spec["id"] == "cs08_09":
        parsed = parse_matrix_stdout(proc.stdout)
    else:
        parsed = _parse_analysis_stdout(proc.stdout)
    if parsed is None:
        parsed = fresh

    diffs: list[str] = []
    if committed is not None and fresh is not None:
        diffs = diff_keys(strip_latency(committed), strip_latency(fresh))

    note = "offline recompute over the committed raw records"
    if diffs:
        note += f"; {len(diffs)} field(s) differ: " + "; ".join(diffs[:4])

    return {
        "status": "reproduced" if (committed is not None and fresh is not None and not diffs)
                  else ("differs" if diffs else "ran"),
        "note": note,
        "summary": parsed,
        "results": fresh,
        "committed": committed,
        "seconds": round(elapsed, 2),
        "diffs": diffs,
    }


def _parse_analysis_stdout(stdout: str) -> dict | None:
    """Pull a JSON object out of an analysis script's stdout."""
    depth = 0
    start = -1
    for i, ch in enumerate(stdout):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and start >= 0:
                blob = stdout[start:i + 1]
                try:
                    return json.loads(blob)
                except json.JSONDecodeError:
                    start = -1
    return None


# --------------------------------------------------------------------------
# Reporting
# --------------------------------------------------------------------------
def _only_ids(only: str | None) -> set[str] | None:
    """Normalize --only: comma-separated ids, cs08/cs09 alias cs08_09."""
    if not only:
        return None
    ids = set()
    for raw in only.split(","):
        raw = raw.strip()
        if raw in ("cs08", "cs09"):
            raw = "cs08_09"
        if raw:
            ids.add(raw)
    return ids or None


def run_all(only: str | None = None) -> list[dict]:
    rows: list[dict] = []
    wanted = _only_ids(only)

    for spec in BENCHMARKS:
        if wanted is not None and spec["id"] not in wanted:
            continue
        out = run_harness(spec)
        rows.append({"spec": spec, "out": out, "kind": "harness"})

    for spec in ANALYSIS_BENCHMARKS:
        if wanted is not None and spec["id"] not in wanted:
            continue
        out = run_analysis(spec)
        rows.append({"spec": spec, "out": out, "kind": "analysis"})

    if wanted is None or wanted & {s["id"] for s in STUB_STUDIES}:
        for spec in STUB_STUDIES:
            if wanted is not None and spec["id"] not in wanted:
                continue
            rows.append({"spec": spec, "out": {"status": "not-reproducible",
                                              "note": spec["reason"]},
                         "kind": "stub"})

    return rows


def build_row(spec: dict, out: dict) -> dict:
    """Turn one benchmark's outcome into the row the summary prints."""
    headline = ""
    metrics: dict = {}
    # The ANALYSIS benchmarks report their numbers on stdout (parsed into
    # `summary`); the HARNESS benchmarks report them in the results file
    # (`results`). Prefer whichever this spec actually produced.
    for key in ("summary", "results"):
        payload = out.get(key)
        if payload is None or not isinstance(payload, dict):
            continue
        if "headline" in spec:
            try:
                h = spec["headline"](payload)
                if h and h != "(no summary fields)" and h != "(no matrix)":
                    headline = headline or h
            except Exception as e:  # a malformed artifact must not kill the run
                headline = headline or f"(could not format: {e})"
        if "metrics" in spec:
            try:
                metrics = spec["metrics"](payload) or metrics
            except Exception:
                pass
    return {
        "id": spec["id"],
        "study": spec["study"],
        "name": spec["name"],
        "run": f"runs/{spec['run']}/",
        "status": out.get("status", "unknown"),
        "note": out.get("note", ""),
        "headline": headline,
        "seconds": out.get("seconds"),
        "metrics": metrics,
    }


def print_summary(rows: list[dict]) -> None:
    width = 92
    print("=" * width)
    print("OFFLINE BENCHMARK RUNNER — every number recomputed from the committed artifacts")
    print("no API key · no network · no GPU · no model download")
    print("=" * width)
    for r in rows:
        mark = {
            "reproduced": "REPRODUCED",
            "ran": "RECOMPUTED",
            "differs": "DIFFERS",
            "not-reproducible": "STUB (aggregate only)",
            "missing": "MISSING",
            "error": "ERROR",
        }.get(r["status"], r["status"].upper())
        print()
        print(f"[{r['study']}] {r['name']}")
        print(f"  status  : {mark}")
        if r["headline"]:
            print(f"  headline: {r['headline']}")
        print(f"  artifact: {r['run']}")
        if r["seconds"] is not None:
            print(f"  runtime : {r['seconds']}s")
        if r["note"]:
            for i, line in enumerate(_wrap(r["note"], width - 12)):
                print(f"  {'note' if i == 0 else '     '}: {line}")
    print()
    print("=" * width)
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print("SUMMARY: " + " · ".join(f"{v} {k}" for k, v in sorted(counts.items())))
    print("=" * width)


def _wrap(text: str, width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        if len(cur) + len(w) + 1 > width:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return lines or [""]


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Run every offline benchmark in this repo and check it against the committed artifacts.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""examples:
  python3 run_all_benchmarks.py --summary     the table (default)
  python3 run_all_benchmarks.py --json        machine-readable
  python3 run_all_benchmarks.py --only cs10   one benchmark
  python3 run_all_benchmarks.py --list        what is available
""")
    ap.add_argument("--summary", action="store_true",
                    help="print the human-readable table (the default)")
    ap.add_argument("--json", action="store_true",
                    help="print the results as JSON")
    ap.add_argument("--only", metavar="ID",
                    help="run one benchmark by id (cs10, cs11, cs12, cs03, cs07, cs08_09)")
    ap.add_argument("--list", action="store_true",
                    help="list the available benchmarks and exit")
    args = ap.parse_args()

    if args.list:
        print("Available benchmarks:")
        for spec in BENCHMARKS + ANALYSIS_BENCHMARKS:
            print(f"  {spec['id']:<8} {spec['study']:<12} {spec['name']}  ({spec['needs']})")
        print("\nDocumented stubs (reported, never claimed as reproduced):")
        for spec in STUB_STUDIES:
            print(f"  {spec['id']:<8} {spec['study']:<12} {spec['name']}")
        return 0

    if args.only:
        wanted = _only_ids(args.only)
        known = {s["id"] for s in BENCHMARKS + ANALYSIS_BENCHMARKS + STUB_STUDIES}
        unknown = sorted(wanted - known)
        if unknown:
            print(f"unknown benchmark id(s): {', '.join(unknown)}", file=sys.stderr)
            print("available: " + ", ".join(sorted(known)), file=sys.stderr)
            return 2

    raw = run_all(args.only)
    rows = [build_row(item["spec"], item["out"]) for item in raw]

    if args.json:
        print(json.dumps({"benchmarks": rows}, indent=2, sort_keys=True))
    else:
        print_summary(rows)

    # A hard failure is a non-zero exit: a run that ERRORED or DIFFERS is not
    # a clean run. A documented stub is not a failure - it is a known,
    # disclosed limitation.
    bad = [r for r in rows if r["status"] in ("error", "differs", "missing")]
    if bad:
        print()
        print(f"FAIL: {len(bad)} benchmark(s) did not reproduce:")
        for r in bad:
            print(f"  - {r['study']} ({r['id']}): {r['status']} — {r['note'][:160]}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
