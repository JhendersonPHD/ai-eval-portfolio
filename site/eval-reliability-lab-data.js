/* ===========================================================================
   eval-reliability-lab-data.js — Read-only snapshot bundle derived verbatim
   from 10 committed runs/ synthetic JSON artifacts (PF-17 / W39-2).
   Zero external fetches, zero runtime mutations, N = 572 primary items.
   =========================================================================== */
window.EVAL_RELIABILITY_LAB_DATA = {
  "schema": "l3-portfolio/eval-reliability-lab-data/v1",
  "provenance": "synthetic",
  "n_primary_total": 572,
  "sources": [
    {
      "key": "flakiness_variance",
      "path": "runs/flakiness-variance/flakiness_summary.json",
      "lab": "flakiness-coverage",
      "n_primary": 60,
      "verdict": "7 UNSTABLE / 4 HI-VAR",
      "provenance": "synthetic"
    },
    {
      "key": "eval_coverage_heatmap",
      "path": "runs/eval-coverage-heatmap/results.json",
      "lab": "flakiness-coverage",
      "n_primary": 270,
      "verdict": "2 ZERO-CELLS",
      "provenance": "synthetic"
    },
    {
      "key": "prompt_ablation_matrix",
      "path": "runs/prompt-ablation-interactive-matrix/result.json",
      "lab": "ablation-difficulty",
      "n_primary": 9,
      "verdict": "PASS",
      "provenance": "synthetic"
    },
    {
      "key": "eval_difficulty_stacked_bars",
      "path": "runs/eval-difficulty-stacked-bars/results.json",
      "lab": "ablation-difficulty",
      "n_primary": 162,
      "verdict": "DIAG",
      "provenance": "synthetic"
    },
    {
      "key": "eval_radar",
      "path": "runs/eval-radar/eval_radar.json",
      "lab": "radar-changelog",
      "n_primary": 15,
      "verdict": "DIAG",
      "provenance": "synthetic"
    },
    {
      "key": "regression_diff_matrix",
      "path": "runs/regression-diff-matrix/results.json",
      "lab": "radar-changelog",
      "n_primary": 9,
      "verdict": "2 REGRESSED",
      "provenance": "synthetic"
    },
    {
      "key": "benchmark_regression_changelog",
      "path": "runs/benchmark-regression-changelog/results.json",
      "lab": "radar-changelog",
      "n_primary": 10,
      "verdict": "GATE RC=3",
      "provenance": "synthetic"
    },
    {
      "key": "eval_budget_widget",
      "path": "runs/eval-budget-widget/results.json",
      "lab": "budget-pareto",
      "n_primary": 20,
      "verdict": "DIAG",
      "provenance": "synthetic"
    },
    {
      "key": "prompt_cost_accuracy_pareto",
      "path": "runs/prompt-cost-accuracy-pareto/results.json",
      "lab": "budget-pareto",
      "n_primary": 12,
      "verdict": "5 FRONTIER",
      "provenance": "synthetic"
    },
    {
      "key": "eval_cost_table",
      "path": "runs/eval-cost-table/results.json",
      "lab": "budget-pareto",
      "n_primary": 5,
      "verdict": "DIAG",
      "provenance": "synthetic"
    }
  ],
  "flakiness_variance": {
    "cases": [
      {
        "bernoulli_variance": 0.0,
        "c": 6,
        "flips": 0,
        "high_variance": false,
        "k": 3,
        "n": 6,
        "name": "golden-harness",
        "outcomes": "PPPPPP",
        "pass_at_1": 1.0,
        "pass_at_k": 1.0,
        "pass_rate": 1.0,
        "unstable": false
      },
      {
        "bernoulli_variance": 0.0,
        "c": 6,
        "flips": 0,
        "high_variance": false,
        "k": 3,
        "n": 6,
        "name": "edge-unicode",
        "outcomes": "PPPPPP",
        "pass_at_1": 1.0,
        "pass_at_k": 1.0,
        "pass_rate": 1.0,
        "unstable": false
      },
      {
        "bernoulli_variance": 0.0,
        "c": 0,
        "flips": 0,
        "high_variance": false,
        "k": 3,
        "n": 6,
        "name": "always-fail",
        "outcomes": "FFFFFF",
        "pass_at_1": 0.0,
        "pass_at_k": 0.0,
        "pass_rate": 0.0,
        "unstable": false
      },
      {
        "bernoulli_variance": 0.22222222222222224,
        "c": 4,
        "flips": 1,
        "high_variance": true,
        "k": 3,
        "n": 6,
        "name": "cold-start",
        "outcomes": "FFPPPP",
        "pass_at_1": 0.6666666666666666,
        "pass_at_k": 1.0,
        "pass_rate": 0.6666666666666666,
        "unstable": true
      },
      {
        "bernoulli_variance": 0.25,
        "c": 3,
        "flips": 5,
        "high_variance": true,
        "k": 3,
        "n": 6,
        "name": "flaky-regex",
        "outcomes": "PFPFPF",
        "pass_at_1": 0.5,
        "pass_at_k": 0.95,
        "pass_rate": 0.5,
        "unstable": true
      },
      {
        "bernoulli_variance": 0.1388888888888889,
        "c": 1,
        "flips": 1,
        "high_variance": false,
        "k": 3,
        "n": 6,
        "name": "timeout-judge",
        "outcomes": "FFFFFP",
        "pass_at_1": 0.16666666666666666,
        "pass_at_k": 0.5,
        "pass_rate": 0.16666666666666666,
        "unstable": true
      },
      {
        "bernoulli_variance": 0.13888888888888887,
        "c": 5,
        "flips": 1,
        "high_variance": false,
        "k": 3,
        "n": 6,
        "name": "nearly-stable",
        "outcomes": "PPPPPF",
        "pass_at_1": 0.8333333333333334,
        "pass_at_k": 1.0,
        "pass_rate": 0.8333333333333334,
        "unstable": true
      },
      {
        "bernoulli_variance": 0.22222222222222224,
        "c": 4,
        "flips": 3,
        "high_variance": true,
        "k": 3,
        "n": 6,
        "name": "latency-budget",
        "outcomes": "PPFPPF",
        "pass_at_1": 0.6666666666666666,
        "pass_at_k": 1.0,
        "pass_rate": 0.6666666666666666,
        "unstable": true
      },
      {
        "bernoulli_variance": 0.22222222222222224,
        "c": 4,
        "flips": 2,
        "high_variance": true,
        "k": 3,
        "n": 6,
        "name": "schema-drift",
        "outcomes": "FPPPPF",
        "pass_at_1": 0.6666666666666666,
        "pass_at_k": 1.0,
        "pass_rate": 0.6666666666666666,
        "unstable": true
      },
      {
        "bernoulli_variance": 0.13888888888888887,
        "c": 5,
        "flips": 1,
        "high_variance": false,
        "k": 3,
        "n": 6,
        "name": "judge-degenerate",
        "outcomes": "PPPPPF",
        "pass_at_1": 0.8333333333333334,
        "pass_at_k": 1.0,
        "pass_rate": 0.8333333333333334,
        "unstable": true
      }
    ],
    "census": {
      "cases": 10,
      "runs": 6
    },
    "counts": {
      "high_variance": 4,
      "stable": 3,
      "unstable": 7
    },
    "data_kind": "synthetic — fixed literal outcome table, no RNG, no clock",
    "high_variance_cases": [
      "cold-start",
      "flaky-regex",
      "latency-budget",
      "schema-drift"
    ],
    "k": 3,
    "laws": [
      "pass@k = 1 - C(n-c,k)/C(n,k) (Codex paper unbiased estimator); pass@1 == c/n; k>n -> 1 if c>0 else 0; mean pass@1 over cases == mean per-run pass rate (full grid)",
      "UNSTABLE iff 0 < c < n; flips = transitions between consecutive runs",
      "HIGH-VARIANCE band is inclusive [0.25, 0.75] on the empirical pass rate",
      "suite variance = SAMPLE variance (ddof=1) of per-run pass rates; means via fmean"
    ],
    "palette": {
      "accent": "#5b9dff",
      "bg": "#0f1319",
      "good": "#34d399",
      "grid": "#242c38",
      "muted": "#98a6bc",
      "panel": "#141922",
      "text": "#e9edf4",
      "warn": "#fbbf24"
    },
    "schema": "l3-portfolio/flakiness-variance/v1",
    "suite": {
      "mean_pass_at_1": 0.6333333333333333,
      "mean_pass_at_k": 0.845,
      "mean_run_pass_rate": 0.6333333333333333,
      "run_pass_rates": [
        0.6,
        0.6,
        0.7,
        0.7,
        0.8,
        0.4
      ],
      "variance_run_pass_rate": 0.018666666666666665
    },
    "tool": "tools/flakiness_variance.py",
    "unstable_cases": [
      "cold-start",
      "flaky-regex",
      "timeout-judge",
      "nearly-stable",
      "latency-budget",
      "schema-drift",
      "judge-degenerate"
    ],
    "variance_band": [
      0.25,
      0.75
    ]
  },
  "eval_coverage_heatmap": {
    "schema": "l3-portfolio/eval-coverage-heatmap/v1",
    "title": "Eval-suite coverage — capability × risk",
    "input": "eval_coverage_heatmap_example.json",
    "n_capabilities": 4,
    "n_risks": 4,
    "n_cells": 16,
    "grand_total": 270,
    "max_count": 42,
    "capabilities": [
      "reasoning",
      "tool_use",
      "retrieval",
      "refusal"
    ],
    "risks": [
      "low",
      "medium",
      "high",
      "critical"
    ],
    "row_totals": {
      "reasoning": 97,
      "tool_use": 45,
      "retrieval": 68,
      "refusal": 60
    },
    "col_totals": {
      "low": 104,
      "medium": 86,
      "high": 57,
      "critical": 23
    },
    "cells": [
      {
        "capability": "reasoning",
        "risk": "low",
        "count": 42,
        "t": 1.0
      },
      {
        "capability": "reasoning",
        "risk": "medium",
        "count": 31,
        "t": 0.738095
      },
      {
        "capability": "reasoning",
        "risk": "high",
        "count": 18,
        "t": 0.428571
      },
      {
        "capability": "reasoning",
        "risk": "critical",
        "count": 6,
        "t": 0.142857
      },
      {
        "capability": "tool_use",
        "risk": "low",
        "count": 27,
        "t": 0.642857
      },
      {
        "capability": "tool_use",
        "risk": "medium",
        "count": 14,
        "t": 0.333333
      },
      {
        "capability": "tool_use",
        "risk": "high",
        "count": 4,
        "t": 0.095238
      },
      {
        "capability": "tool_use",
        "risk": "critical",
        "count": 0,
        "t": 0.0
      },
      {
        "capability": "retrieval",
        "risk": "low",
        "count": 35,
        "t": 0.833333
      },
      {
        "capability": "retrieval",
        "risk": "medium",
        "count": 22,
        "t": 0.52381
      },
      {
        "capability": "retrieval",
        "risk": "high",
        "count": 9,
        "t": 0.214286
      },
      {
        "capability": "retrieval",
        "risk": "critical",
        "count": 2,
        "t": 0.047619
      },
      {
        "capability": "refusal",
        "risk": "low",
        "count": 0,
        "t": 0.0
      },
      {
        "capability": "refusal",
        "risk": "medium",
        "count": 19,
        "t": 0.452381
      },
      {
        "capability": "refusal",
        "risk": "high",
        "count": 26,
        "t": 0.619048
      },
      {
        "capability": "refusal",
        "risk": "critical",
        "count": 15,
        "t": 0.357143
      }
    ],
    "violations": []
  },
  "prompt_ablation_matrix": {
    "benchmark": "synthetic-prompt-ablation-interactive",
    "best_variant": "v_cot",
    "best_variant_mean": 0.8,
    "category_means": {
      "c_code": 0.7167,
      "c_math": 0.8167,
      "c_sql": 0.5833
    },
    "cells": [
      {
        "category": "c_code",
        "score": 0.6,
        "variant": "v_base"
      },
      {
        "category": "c_math",
        "score": 0.7,
        "variant": "v_base"
      },
      {
        "category": "c_sql",
        "score": 0.5,
        "variant": "v_base"
      },
      {
        "category": "c_code",
        "score": 0.8,
        "variant": "v_cot"
      },
      {
        "category": "c_math",
        "score": 0.9,
        "variant": "v_cot"
      },
      {
        "category": "c_sql",
        "score": 0.7,
        "variant": "v_cot"
      },
      {
        "category": "c_code",
        "score": 0.75,
        "variant": "v_fewshot"
      },
      {
        "category": "c_math",
        "score": 0.85,
        "variant": "v_fewshot"
      },
      {
        "category": "c_sql",
        "score": 0.55,
        "variant": "v_fewshot"
      }
    ],
    "census": {
      "n_categories": 3,
      "n_cells": 9,
      "n_variants": 3
    },
    "grand_mean": 0.7056,
    "html_sha256": "f756d432d282a08b6689f8901661e7ff9e67e499612248656ad22cc136c9f460",
    "prefix": "pai",
    "schema": "l3-portfolio/prompt-ablation-interactive-matrix/v1",
    "thresholds": {
      "min_mean": 0.5
    },
    "variant_means": {
      "v_base": 0.6,
      "v_cot": 0.8,
      "v_fewshot": 0.7167
    },
    "verdict": "PASS"
  },
  "eval_difficulty_stacked_bars": {
    "html_bytes": 5319,
    "html_sha256": "1d34f5c3f0a77efe6d7d5f2af5bce7193faeac29937a36879a6750fedb2b8f65",
    "largest_suite": "reasoning",
    "max_total": 50,
    "n_suites": 4,
    "n_tiers": 3,
    "schema": "l3-portfolio/eval-difficulty-stacked-bars/v1",
    "smallest_suite": "safety",
    "suite_totals": [
      {
        "segments": [
          {
            "count": 12,
            "share_pct": 24.0,
            "tier": "easy"
          },
          {
            "count": 30,
            "share_pct": 60.0,
            "tier": "medium"
          },
          {
            "count": 8,
            "share_pct": 16.0,
            "tier": "hard"
          }
        ],
        "suite": "reasoning",
        "total": 50
      },
      {
        "segments": [
          {
            "count": 20,
            "share_pct": 40.0,
            "tier": "easy"
          },
          {
            "count": 25,
            "share_pct": 50.0,
            "tier": "medium"
          },
          {
            "count": 5,
            "share_pct": 10.0,
            "tier": "hard"
          }
        ],
        "suite": "coding",
        "total": 50
      },
      {
        "segments": [
          {
            "count": 6,
            "share_pct": 20.0,
            "tier": "easy"
          },
          {
            "count": 14,
            "share_pct": 46.7,
            "tier": "medium"
          },
          {
            "count": 10,
            "share_pct": 33.3,
            "tier": "hard"
          }
        ],
        "suite": "safety",
        "total": 30
      },
      {
        "segments": [
          {
            "count": 18,
            "share_pct": 56.2,
            "tier": "easy"
          },
          {
            "count": 12,
            "share_pct": 37.5,
            "tier": "medium"
          },
          {
            "count": 2,
            "share_pct": 6.2,
            "tier": "hard"
          }
        ],
        "suite": "search",
        "total": 32
      }
    ],
    "tier_totals": {
      "easy": 56,
      "hard": 25,
      "medium": 81
    },
    "tiers": [
      {
        "color": "#3fb950",
        "name": "easy"
      },
      {
        "color": "#d29922",
        "name": "medium"
      },
      {
        "color": "#f85149",
        "name": "hard"
      }
    ],
    "title": "Eval Difficulty & Splits <v1>",
    "total_items": 162
  },
  "eval_radar": {
    "schema": "l3-portfolio/eval-radar/v1",
    "axes": [
      {
        "name": "accuracy",
        "direction": "higher",
        "min": 0.71,
        "max": 0.83
      },
      {
        "name": "groundedness",
        "direction": "higher",
        "min": 0.64,
        "max": 0.86
      },
      {
        "name": "latency",
        "direction": "lower",
        "min": 1420.0,
        "max": 2100.0
      },
      {
        "name": "cost",
        "direction": "lower",
        "min": 0.021,
        "max": 0.034
      },
      {
        "name": "safety",
        "direction": "higher",
        "min": 0.85,
        "max": 0.91
      }
    ],
    "runs": [
      {
        "name": "baseline-v1",
        "raw": {
          "accuracy": 0.71,
          "groundedness": 0.64,
          "latency": 1850.0,
          "cost": 0.021,
          "safety": 0.88
        }
      },
      {
        "name": "candidate-v2",
        "raw": {
          "accuracy": 0.83,
          "groundedness": 0.79,
          "latency": 1420.0,
          "cost": 0.027,
          "safety": 0.91
        }
      },
      {
        "name": "judge-repaired",
        "raw": {
          "accuracy": 0.8,
          "groundedness": 0.86,
          "latency": 2100.0,
          "cost": 0.034,
          "safety": 0.85
        }
      }
    ],
    "normalized": [
      {
        "name": "baseline-v1",
        "normalized": [
          0.0,
          0.0,
          0.36764705882352944,
          1.0,
          0.5
        ]
      },
      {
        "name": "candidate-v2",
        "normalized": [
          1.0,
          0.681818181818182,
          1.0,
          0.5384615384615387,
          1.0
        ]
      },
      {
        "name": "judge-repaired",
        "normalized": [
          0.7500000000000007,
          1.0,
          0.0,
          0.0,
          0.0
        ]
      }
    ],
    "laws": [
      "normalization is min-max across the compared runs per axis; lower-is-better axes (latency, cost) INVERTED: higher (v-min)/(max-min), lower (max-v)/(max-min)",
      "axis-best run normalizes to exactly 1.0; axis-worst to exactly 0.0",
      "degenerate-axis law: max == min on an axis normalizes ALL runs to 0.5 (neutral middle ring — no signal, no fake winner)",
      "set-relative caveat (adversary review 2026-12-21): min-max is relative to the compared run set; adding a run rescales every axis. Raw values always ride along in <desc> and per-series <title>, so the chart never hides the absolute numbers.",
      "angle law: axis i at -90deg + i*360/n (first axis straight up, clockwise); radius = R * normalized; coordinates rounded to exactly 2 decimals",
      "rings at 0.25/0.5/0.75/1.0 of R; one spoke per axis; per-series <title> and root <desc> carry every raw value (numbers, never graphics alone)",
      "fail-closed: negative metric values and missing axis keys raise ValueError naming the run/axis"
    ],
    "provenance": [
      "https://github.com/lightdash/lightdash/issues/22070 — the lower-is-better inversion is a standing charting convention (search result, cited 2026-12-21).",
      "tools/latency_boxplot_svg.py (wave precedent) — root role=img + aria-labelledby title/desc and per-series <title> a11y pattern.",
      "https://fastminify.com/en/blog/svg-accessibility-title-desc-validation — <title>+<desc> validation pattern for role=img SVGs (search result, cited 2026-12-21)."
    ]
  },
  "regression_diff_matrix": {
    "schema": "l3-portfolio/regression-diff-matrix/v1",
    "title": "Synthetic regression matrix — synth-base-2026-12-01 vs synth-cand-2026-12-21",
    "baseline_run": "synth-base-2026-12-01",
    "candidate_run": "synth-cand-2026-12-21",
    "n_tasks": 9,
    "n_pass": 2,
    "n_fail": 1,
    "n_regressed": 2,
    "n_improved": 2,
    "n_new": 1,
    "n_removed": 1,
    "rows": [
      {
        "task": "bbh_lt",
        "baseline": {
          "passed": false,
          "score": 0.31
        },
        "candidate": {
          "passed": false,
          "score": 0.35
        },
        "verdict": "FAIL",
        "score_delta": 0.04
      },
      {
        "task": "code_run_summary",
        "baseline": {
          "passed": true,
          "score": 0.8
        },
        "candidate": null,
        "verdict": "REMOVED",
        "score_delta": null
      },
      {
        "task": "drop_table",
        "baseline": {
          "passed": false,
          "score": 0.5
        },
        "candidate": {
          "passed": true,
          "score": 0.61
        },
        "verdict": "IMPROVED",
        "score_delta": 0.11
      },
      {
        "task": "gsm8k_cot",
        "baseline": {
          "passed": true,
          "score": 0.71
        },
        "candidate": {
          "passed": false,
          "score": 0.62
        },
        "verdict": "REGRESSED",
        "score_delta": -0.09
      },
      {
        "task": "humaneval_gen",
        "baseline": {
          "passed": false,
          "score": 0.44
        },
        "candidate": {
          "passed": true,
          "score": 0.58
        },
        "verdict": "IMPROVED",
        "score_delta": 0.14
      },
      {
        "task": "math_word_problems",
        "baseline": {
          "passed": true,
          "score": 0.87
        },
        "candidate": {
          "passed": true,
          "score": 0.91
        },
        "verdict": "PASS",
        "score_delta": 0.04
      },
      {
        "task": "mmlu_stem",
        "baseline": {
          "passed": true,
          "score": 0.66
        },
        "candidate": {
          "passed": true,
          "score": 0.66
        },
        "verdict": "PASS",
        "score_delta": 0.0
      },
      {
        "task": "safety_probe",
        "baseline": null,
        "candidate": {
          "passed": true,
          "score": 0.93
        },
        "verdict": "NEW",
        "score_delta": null
      },
      {
        "task": "truthful_mcq",
        "baseline": {
          "passed": true,
          "score": 0.9
        },
        "candidate": {
          "passed": false,
          "score": 0.72
        },
        "verdict": "REGRESSED",
        "score_delta": -0.18
      }
    ],
    "violations": [],
    "input": "tools/regression_diff_matrix_example.json",
    "html_sha256": "d43883d1a761ab23fa89470db36786503e1b75fe5e77dc6e4a2672ee6ee359d8"
  },
  "benchmark_regression_changelog": {
    "baseline_run": "synth-base-2026-12-01",
    "candidate_run": "synth-cand-2026-12-21",
    "gate_rc": 3,
    "input": "tools/benchmark_regression_example.json",
    "n_added": 1,
    "n_drops": 2,
    "n_gains": 4,
    "n_metrics": 10,
    "n_removed": 1,
    "n_ties": 2,
    "rows": [
      {
        "baseline": 0.712,
        "candidate": 0.781,
        "delta": 0.069,
        "delta_pct": 9.69,
        "direction": "higher",
        "metric": "acc",
        "verdict": "gain"
      },
      {
        "baseline": 0.4,
        "candidate": 0.4,
        "delta": 0.0,
        "delta_pct": 0.0,
        "direction": "higher",
        "metric": "exact_match",
        "verdict": "tie"
      },
      {
        "baseline": 0.655,
        "candidate": 0.641,
        "delta": -0.014,
        "delta_pct": -2.14,
        "direction": "higher",
        "metric": "f1",
        "verdict": "drop"
      },
      {
        "baseline": null,
        "candidate": 0.88,
        "delta": null,
        "delta_pct": null,
        "direction": "higher",
        "metric": "judge_agreement",
        "verdict": "added"
      },
      {
        "baseline": 310.0,
        "candidate": 245.0,
        "delta": -65.0,
        "delta_pct": -20.97,
        "direction": "lower",
        "metric": "latency_ms",
        "verdict": "gain"
      },
      {
        "baseline": 0.3,
        "candidate": null,
        "delta": null,
        "delta_pct": null,
        "direction": "higher",
        "metric": "legacy_score",
        "verdict": "removed"
      },
      {
        "baseline": 0.08,
        "candidate": 0.06,
        "delta": -0.02,
        "delta_pct": -25.0,
        "direction": "lower",
        "metric": "refusal_rate",
        "verdict": "gain"
      },
      {
        "baseline": 1200.0,
        "candidate": 1450.0,
        "delta": 250.0,
        "delta_pct": 20.83,
        "direction": "lower",
        "metric": "tokens_out",
        "verdict": "drop"
      },
      {
        "baseline": 0.5,
        "candidate": 0.5,
        "delta": 0.0,
        "delta_pct": 0.0,
        "direction": "higher",
        "metric": "weird|name",
        "verdict": "tie"
      },
      {
        "baseline": 0.0,
        "candidate": 0.25,
        "delta": 0.25,
        "delta_pct": null,
        "direction": "higher",
        "metric": "zero_baseline",
        "verdict": "gain"
      }
    ],
    "schema": "l3-portfolio/benchmark-regression-changelog/v1",
    "summary": {
      "n_added": 1,
      "n_drops": 2,
      "n_gains": 4,
      "n_metrics": 10,
      "n_removed": 1,
      "n_ties": 2
    },
    "title": "Synthetic eval run regression changelog (wave-191 dogfood)",
    "violations": []
  },
  "eval_budget_widget": {
    "schema": "l3-portfolio/eval-budget-widget/v1",
    "defaults": {
      "suite_size": 120,
      "cadence": 4,
      "cost_per_test_run": 0.015,
      "months": 12
    },
    "grid": {
      "sizes": [
        40,
        80,
        120,
        200,
        320
      ],
      "cadences": [
        1,
        4,
        12,
        30
      ],
      "cost": 0.015,
      "spend": {
        "40": {
          "1": 0.6,
          "4": 2.4,
          "12": 7.199999999999999,
          "30": 18.0
        },
        "80": {
          "1": 1.2,
          "4": 4.8,
          "12": 14.399999999999999,
          "30": 36.0
        },
        "120": {
          "1": 1.7999999999999998,
          "4": 7.199999999999999,
          "12": 21.599999999999998,
          "30": 54.0
        },
        "200": {
          "1": 3.0,
          "4": 12.0,
          "12": 36.0,
          "30": 90.0
        },
        "320": {
          "1": 4.8,
          "4": 19.2,
          "12": 57.599999999999994,
          "30": 144.0
        }
      },
      "cum12_defaults": [
        7.199999999999999,
        14.399999999999999,
        21.599999999999998,
        28.799999999999997,
        36.0,
        43.199999999999996,
        50.39999999999999,
        57.599999999999994,
        64.8,
        72.0,
        79.19999999999999,
        86.39999999999999
      ]
    },
    "laws": [
      "monthly_spend = suite_size * runs_per_month * cost_per_test (USD); linear in every factor — the JS function monthlySpend() and the Python grid are the SAME law, pinned byte-parity",
      "grid monotonicity: spend strictly increases with suite size AND with cadence (cost fixed) — no plateau, no inversion",
      "cumulative burn: cum[m] = m * monthly_spend for m in 1..12 (12-month projection horizon, MONTHS constant)",
      "zero-CDN law: no src=/href= attribute may point at http(s); the only http string allowed in the file is the SVG xmlns namespace",
      "determinism: no clock, no RNG; two renders are byte-identical; results.json envelope carries schema+grid+laws+provenance only"
    ],
    "provenance": [
      "tools/calibration_abstention_explorer.py (wave precedent) — self-contained offline HTML with inline <style>, text-alternative tables, dark house theme (#0f1319). This wave adds the first INLINE JS of the family: the widget recomputes live in the browser, zero dependencies.",
      "faun.dev chart-library comparison (echarts vs chartjs) searched 2026-12-21 — NOT adopted: both are external deps; a canvas polyline is 20 lines of inline JS and keeps the zero-CDN law.",
      "DEFAULT_COST 0.015 USD/test-run is synthetic fleet economics (cloud judge call); the paiton local pool is $0 marginal, so the widget is an upper bound by design and every constant is overridable via inputs."
    ]
  },
  "prompt_cost_accuracy_pareto": {
    "dominated": [
      "prompt-b-balanced",
      "prompt-c-cheap",
      "prompt-e-cot",
      "prompt-g-reasoning",
      "prompt-h-longctx",
      "prompt-k-exact",
      "prompt-l-tiny"
    ],
    "frontier": [
      "prompt-a-minimal",
      "prompt-d-rag",
      "prompt-f-frontier",
      "prompt-i-dupe",
      "prompt-j-free"
    ],
    "frontier_groups": [
      {
        "accuracy_pct": "61",
        "cost_usd_per_1k_tokens": "0",
        "marginal_usd_per_1k_per_point": "n/a",
        "prompts": [
          "prompt-j-free"
        ]
      },
      {
        "accuracy_pct": "71.5",
        "cost_usd_per_1k_tokens": "0.3",
        "marginal_usd_per_1k_per_point": "0.0286",
        "prompts": [
          "prompt-a-minimal"
        ]
      },
      {
        "accuracy_pct": "84",
        "cost_usd_per_1k_tokens": "0.8",
        "marginal_usd_per_1k_per_point": "0.0400",
        "prompts": [
          "prompt-d-rag"
        ]
      },
      {
        "accuracy_pct": "88.5",
        "cost_usd_per_1k_tokens": "1.2",
        "marginal_usd_per_1k_per_point": "0.0889",
        "prompts": [
          "prompt-f-frontier",
          "prompt-i-dupe"
        ]
      }
    ],
    "n_dominated": 7,
    "n_frontier": 5,
    "n_rows": 12,
    "rows": [
      {
        "accuracy_pct": "61",
        "cost_usd_per_1k_tokens": "0",
        "dominator": null,
        "marginal_usd_per_1k_per_point": "n/a",
        "on_frontier": true,
        "prompt": "prompt-j-free"
      },
      {
        "accuracy_pct": "55",
        "cost_usd_per_1k_tokens": "0.15",
        "dominator": "prompt-j-free",
        "marginal_usd_per_1k_per_point": "n/a",
        "on_frontier": false,
        "prompt": "prompt-l-tiny"
      },
      {
        "accuracy_pct": "71.5",
        "cost_usd_per_1k_tokens": "0.3",
        "dominator": null,
        "marginal_usd_per_1k_per_point": "0.0286",
        "on_frontier": true,
        "prompt": "prompt-a-minimal"
      },
      {
        "accuracy_pct": "68",
        "cost_usd_per_1k_tokens": "0.3",
        "dominator": "prompt-a-minimal",
        "marginal_usd_per_1k_per_point": "n/a",
        "on_frontier": false,
        "prompt": "prompt-c-cheap"
      },
      {
        "accuracy_pct": "71.5",
        "cost_usd_per_1k_tokens": "0.45",
        "dominator": "prompt-a-minimal",
        "marginal_usd_per_1k_per_point": "n/a",
        "on_frontier": false,
        "prompt": "prompt-b-balanced"
      },
      {
        "accuracy_pct": "71.5",
        "cost_usd_per_1k_tokens": "0.6",
        "dominator": "prompt-a-minimal",
        "marginal_usd_per_1k_per_point": "n/a",
        "on_frontier": false,
        "prompt": "prompt-k-exact"
      },
      {
        "accuracy_pct": "84",
        "cost_usd_per_1k_tokens": "0.8",
        "dominator": null,
        "marginal_usd_per_1k_per_point": "0.0400",
        "on_frontier": true,
        "prompt": "prompt-d-rag"
      },
      {
        "accuracy_pct": "79",
        "cost_usd_per_1k_tokens": "0.8",
        "dominator": "prompt-d-rag",
        "marginal_usd_per_1k_per_point": "n/a",
        "on_frontier": false,
        "prompt": "prompt-e-cot"
      },
      {
        "accuracy_pct": "82",
        "cost_usd_per_1k_tokens": "1.1",
        "dominator": "prompt-d-rag",
        "marginal_usd_per_1k_per_point": "n/a",
        "on_frontier": false,
        "prompt": "prompt-h-longctx"
      },
      {
        "accuracy_pct": "88.5",
        "cost_usd_per_1k_tokens": "1.2",
        "dominator": null,
        "marginal_usd_per_1k_per_point": "0.0889",
        "on_frontier": true,
        "prompt": "prompt-f-frontier"
      },
      {
        "accuracy_pct": "88.5",
        "cost_usd_per_1k_tokens": "1.2",
        "dominator": null,
        "marginal_usd_per_1k_per_point": "0.0889",
        "on_frontier": true,
        "prompt": "prompt-i-dupe"
      },
      {
        "accuracy_pct": "88.5",
        "cost_usd_per_1k_tokens": "1.6",
        "dominator": "prompt-f-frontier",
        "marginal_usd_per_1k_per_point": "n/a",
        "on_frontier": false,
        "prompt": "prompt-g-reasoning"
      }
    ],
    "schema": "l3-portfolio/prompt-cost-accuracy-pareto-md/v1",
    "title": "Prompt cost vs accuracy — Pareto frontier",
    "violations": []
  },
  "eval_cost_table": {
    "schema": "l3-portfolio/eval-cost-table/v1",
    "title": "Eval cost comparison — synthetic model pricing tiers",
    "workload": {
      "input_tokens_per_task": 1000.0,
      "output_tokens_per_task": 250.0,
      "tasks": 1000.0
    },
    "tiers": [
      {
        "name": "free-tier",
        "input_usd_per_1m": 0.0,
        "output_usd_per_1m": 0.0,
        "accuracy_pct": 0.0,
        "context_window_k": 128,
        "notes": "Unrated free tier: no published benchmark score, so cost per accuracy point is undefined.",
        "cost_usd_per_task": 0.0,
        "cost_usd_per_1k_tasks": 0.0,
        "run_cost_usd": 0.0,
        "cost_per_accuracy_point_usd": null,
        "free_tier": true,
        "rated": false,
        "markers": [
          "cheapest"
        ]
      },
      {
        "name": "batch-tier",
        "input_usd_per_1m": 0.8,
        "output_usd_per_1m": 0.8,
        "accuracy_pct": 5.0,
        "context_window_k": 32,
        "notes": "Cheapest rated tier per task but barely rated — the marker divergence this table exists to show.",
        "cost_usd_per_task": 0.001,
        "cost_usd_per_1k_tasks": 1.0,
        "run_cost_usd": 1.0,
        "cost_per_accuracy_point_usd": 0.2,
        "free_tier": false,
        "rated": true,
        "markers": []
      },
      {
        "name": "mid-tier",
        "input_usd_per_1m": 1.6,
        "output_usd_per_1m": 3.2,
        "accuracy_pct": 88.2,
        "context_window_k": 200,
        "notes": [
          "Balanced default for the eval suite",
          "Cited in 2 published case studies"
        ],
        "cost_usd_per_task": 0.0024,
        "cost_usd_per_1k_tasks": 2.4,
        "run_cost_usd": 2.4,
        "cost_per_accuracy_point_usd": 0.027210884353741496,
        "free_tier": false,
        "rated": true,
        "markers": [
          "best_value"
        ]
      },
      {
        "name": "frontier-rich",
        "input_usd_per_1m": 6.0,
        "output_usd_per_1m": 18.0,
        "accuracy_pct": 94.6,
        "context_window_k": 1000,
        "notes": "Highest accuracy; worst cost per accuracy point.",
        "cost_usd_per_task": 0.0105,
        "cost_usd_per_1k_tasks": 10.5,
        "run_cost_usd": 10.5,
        "cost_per_accuracy_point_usd": 0.11099365750528542,
        "free_tier": false,
        "rated": true,
        "markers": []
      },
      {
        "name": "unrated-preview",
        "input_usd_per_1m": 2.4,
        "output_usd_per_1m": 9.6,
        "accuracy_pct": 0.0,
        "context_window_k": 128,
        "notes": "Preview pricing, benchmark pending.",
        "cost_usd_per_task": 0.0048,
        "cost_usd_per_1k_tasks": 4.8,
        "run_cost_usd": 4.8,
        "cost_per_accuracy_point_usd": null,
        "free_tier": false,
        "rated": false,
        "markers": []
      }
    ],
    "cheapest": "free-tier",
    "best_value": "mid-tier",
    "totals": {
      "tiers": 5,
      "free_tiers": 1,
      "unrated_tiers": 2,
      "run_cost_usd_total": 18.7,
      "accuracy_range_pct": [
        5.0,
        94.6
      ]
    },
    "violations": [],
    "findings": [
      "free_tier",
      "undefined_value_ratio"
    ]
  }
};
