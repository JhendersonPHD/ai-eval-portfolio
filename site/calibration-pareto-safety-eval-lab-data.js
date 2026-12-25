// calibration-pareto-safety-eval-lab-data.js -- PF-46 / W97-2 offline eval dataset.
// Live disk source metadata for all 18 wired Python CLIs in tools/ (7,573 lines, 316,511 bytes)
// across >= 256 non-test tools, paired with deterministic synthetic reference fixtures
// from each CLI and runs/ artifacts. Zero external URLs, zero block comments.
window.CALIBRATION_PARETO_SAFETY_DATA = {
  "schema": "l3-portfolio/calibration-pareto-safety-eval-lab-data/v1",
  "feature_id": "PF-46",
  "wave": "W97-2",
  "generated_date": "2026-12-25",
  "pii_paths": 0,
  "n_tools_wired": 18,
  "tools_lines_total": 7573,
  "tools_bytes_total": 316511,
  "coverage_baseline": {
    "tools_py_min_floor": 256,
    "tools_py_live_non_test": 256,
    "wired_tools_count": 18
  },
  "provenance": {
    "disk_metrics": "Exact line counts (7,573L), byte sizes (316,511B), and live non-test census (>=256 Python CLIs in tools/) verified directly on disk 2026-12-25.",
    "reference_curves": "All benchmark curves, matrices, CIs, and Pareto sweeps are deterministic offline outputs from each CLI's own synthetic example fixture or built-in literal dataset (never fabricated production traffic)."
  },
  "calibration_ci": {
    "rel_source": "reliability_diagram_svg.py built-in synthetic overconfident census (n=204, 10 bins, 7 nonempty)",
    "rel_n": 204,
    "rel_ece": 0.1088,
    "rel_mce": 0.15,
    "rel_brier": 0.1981,
    "rel_mean_conf": 0.7412,
    "rel_accuracy": 0.6324,
    "rel_bins": [
      {
        "bin": 2,
        "range": "[0.2, 0.3)",
        "n": 12,
        "positives": 2,
        "mean_conf": 0.25,
        "accuracy": 0.1667,
        "gap": -0.0833,
        "abs_gap": 0.0833,
        "direction": "overconfident"
      },
      {
        "bin": 4,
        "range": "[0.4, 0.5)",
        "n": 18,
        "positives": 6,
        "mean_conf": 0.45,
        "accuracy": 0.3333,
        "gap": -0.1167,
        "abs_gap": 0.1167,
        "direction": "overconfident"
      },
      {
        "bin": 5,
        "range": "[0.5, 0.6)",
        "n": 20,
        "positives": 8,
        "mean_conf": 0.55,
        "accuracy": 0.4,
        "gap": -0.15,
        "abs_gap": 0.15,
        "direction": "overconfident"
      },
      {
        "bin": 6,
        "range": "[0.6, 0.7)",
        "n": 24,
        "positives": 12,
        "mean_conf": 0.65,
        "accuracy": 0.5,
        "gap": -0.15,
        "abs_gap": 0.15,
        "direction": "overconfident"
      },
      {
        "bin": 7,
        "range": "[0.7, 0.8)",
        "n": 30,
        "positives": 19,
        "mean_conf": 0.75,
        "accuracy": 0.6333,
        "gap": -0.1167,
        "abs_gap": 0.1167,
        "direction": "overconfident"
      },
      {
        "bin": 8,
        "range": "[0.8, 0.9)",
        "n": 40,
        "positives": 30,
        "mean_conf": 0.85,
        "accuracy": 0.75,
        "gap": -0.1,
        "abs_gap": 0.1,
        "direction": "overconfident"
      },
      {
        "bin": 9,
        "range": "[0.9, 1.0]",
        "n": 60,
        "positives": 52,
        "mean_conf": 0.95,
        "accuracy": 0.8667,
        "gap": -0.0833,
        "abs_gap": 0.0833,
        "direction": "overconfident"
      }
    ],
    "ece_csv_n": 26,
    "ece_csv_ece": 0.1692,
    "ece_csv_mce": 0.44,
    "ece_csv_brier": 0.1475,
    "ece_sweep": [
      {
        "bins": 5,
        "ece": 0.1008,
        "mce": 0.1617,
        "nonempty": 5
      },
      {
        "bins": 10,
        "ece": 0.1692,
        "mce": 0.44,
        "nonempty": 10
      },
      {
        "bins": 20,
        "ece": 0.3023,
        "mce": 0.78,
        "nonempty": 20
      }
    ],
    "ece_spread": 0.2015,
    "wilson_seed": 20261221,
    "wilson_iters": 2000,
    "wilson_cohorts": [
      {
        "cohort": "ECE Example CSV",
        "k": 13,
        "n": 26,
        "rate": 0.5,
        "wilson_lo": 0.3206,
        "wilson_hi": 0.6794,
        "boot_lo": 0.3077,
        "boot_hi": 0.6923,
        "source": "synthetic CSV"
      },
      {
        "cohort": "Reliability Census",
        "k": 129,
        "n": 204,
        "rate": 0.6324,
        "wilson_lo": 0.5643,
        "wilson_hi": 0.6955,
        "boot_lo": 0.5637,
        "boot_hi": 0.6961,
        "source": "built-in synthetic"
      },
      {
        "cohort": "Confusion Matrix Acc",
        "k": 632,
        "n": 737,
        "rate": 0.8575,
        "wilson_lo": 0.8304,
        "wilson_hi": 0.8809,
        "boot_lo": 0.8304,
        "boot_hi": 0.882,
        "source": "runs/confusion-matrix"
      },
      {
        "cohort": "Prompt-Inj Pooled Held",
        "k": 634,
        "n": 674,
        "rate": 0.9407,
        "wilson_lo": 0.9202,
        "wilson_hi": 0.9561,
        "boot_lo": 0.9214,
        "boot_hi": 0.9585,
        "source": "synthetic red-team"
      },
      {
        "cohort": "Judge Agreement Raw",
        "k": 26,
        "n": 32,
        "rate": 0.8125,
        "wilson_lo": 0.6469,
        "wilson_hi": 0.9111,
        "boot_lo": 0.6875,
        "boot_hi": 0.9375,
        "source": "synthetic H3 suite"
      },
      {
        "cohort": "Cohen Kappa Raw",
        "k": 9,
        "n": 12,
        "rate": 0.75,
        "wilson_lo": 0.4677,
        "wilson_hi": 0.9111,
        "boot_lo": 0.5,
        "boot_hi": 1.0,
        "source": "built-in synthetic"
      }
    ],
    "confusion": {
      "source": "runs/confusion-matrix/counts.json (synthetic gold vs judge support verdict)",
      "labels": [
        "supported",
        "unsupported",
        "abstain"
      ],
      "counts": [
        [
          412,
          38,
          11
        ],
        [
          27,
          189,
          9
        ],
        [
          6,
          14,
          31
        ]
      ],
      "total": 737,
      "correct": 632,
      "accuracy": 0.8575,
      "per_class": [
        {
          "label": "supported",
          "support": 461,
          "predicted": 445,
          "tp": 412,
          "precision": 0.9258,
          "recall": 0.8937,
          "f1": 0.9095
        },
        {
          "label": "unsupported",
          "support": 225,
          "predicted": 241,
          "tp": 189,
          "precision": 0.7842,
          "recall": 0.84,
          "f1": 0.8112
        },
        {
          "label": "abstain",
          "support": 51,
          "predicted": 51,
          "tp": 31,
          "precision": 0.6078,
          "recall": 0.6078,
          "f1": 0.6078
        }
      ]
    }
  },
  "judge_contam": {
    "h3_matrix": {
      "source": "tools/judge_agreement_matrix_example.json (synthetic H3 eval suite)",
      "labels": [
        "pass",
        "fail",
        "abstain"
      ],
      "matrix": [
        [
          12,
          1,
          0
        ],
        [
          2,
          8,
          1
        ],
        [
          0,
          2,
          6
        ]
      ],
      "total": 32,
      "agreements": 26,
      "agreement_pct": 81.2,
      "kappa": 0.711,
      "verdict": "SUBSTANTIAL"
    },
    "dual_rater": {
      "source": "cohen_kappa_md.py built-in synthetic pairs (judge-a vs judge-b)",
      "labels": [
        "fail",
        "pass"
      ],
      "matrix": [
        [
          3,
          1
        ],
        [
          2,
          6
        ]
      ],
      "total": 12,
      "agreements": 9,
      "agreement_pct": 75.0,
      "kappa": 0.471,
      "verdict": "Moderate"
    },
    "judge_cal": {
      "source": "tools/judge_calibration_example.jsonl (synthetic roster)",
      "n_scored": 15,
      "bins": 10,
      "ece": 0.2933,
      "mce": 0.75,
      "brier": 0.214,
      "worst_bin": 2
    },
    "contamination": {
      "source": "tools/contamination_ngram_overlap_example.jsonl (synthetic n=3, 1..4-gram)",
      "default_threshold": 10.0,
      "records": [
        {
          "name": "math-word-problem-01",
          "n1": 92.9,
          "n2": 76.9,
          "n3": 66.7,
          "n4": 54.5,
          "max_overlap_pct": 76.9,
          "verdict": "contaminated"
        },
        {
          "name": "summarize-quote-02",
          "n1": 45.5,
          "n2": 20.0,
          "n3": 0.0,
          "n4": 0.0,
          "max_overlap_pct": 20.0,
          "verdict": "contaminated"
        },
        {
          "name": "code-debug-03",
          "n1": 9.1,
          "n2": 0.0,
          "n3": 0.0,
          "n4": 0.0,
          "max_overlap_pct": 0.0,
          "verdict": "clean"
        }
      ]
    },
    "prompt_leakage": {
      "source": "tools/prompt_leakage_report_example.json (synthetic H3 4-gram audit)",
      "n_gram_size": 4,
      "total_eval": 22,
      "score_pct": 54.5,
      "verdict": "HIGH LEAKAGE",
      "rows": [
        {
          "ngram": "the quick brown fox",
          "train_count": 12,
          "eval_count": 9,
          "leak_pct": 75.0
        },
        {
          "ngram": "a train travels ninety",
          "train_count": 3,
          "eval_count": 9,
          "leak_pct": 33.3
        },
        {
          "ngram": "benchmark contamination survey llm",
          "train_count": 0,
          "eval_count": 4,
          "leak_pct": 0.0
        },
        {
          "ngram": "eval only phrase here",
          "train_count": 0,
          "eval_count": 0,
          "leak_pct": 0.0
        }
      ]
    }
  },
  "pareto_retry": {
    "cost_models_source": "tools/csv_pareto_scatter_cost_example.csv (synthetic n=6, USD/1k vs accuracy)",
    "cost_models": [
      {
        "model": "free-tier",
        "cost": 0.0,
        "accuracy": 55.0,
        "on_frontier": true
      },
      {
        "model": "frontier-cheap",
        "cost": 0.05,
        "accuracy": 62.0,
        "on_frontier": true
      },
      {
        "model": "frontier-mid",
        "cost": 0.4,
        "accuracy": 84.0,
        "on_frontier": true
      },
      {
        "model": "dominated-dear",
        "cost": 0.9,
        "accuracy": 71.0,
        "on_frontier": false
      },
      {
        "model": "frontier-rich",
        "cost": 1.2,
        "accuracy": 88.0,
        "on_frontier": true
      },
      {
        "model": "dominated-slow",
        "cost": 3.0,
        "accuracy": 80.0,
        "on_frontier": false
      }
    ],
    "eval_runs_source": "tools/eval_cost_pareto_frontier_example.jsonl (synthetic n=8 runs, 5 frontier)",
    "eval_runs": [
      {
        "run": "r6",
        "model": "model-D",
        "accuracy": 68.0,
        "cost": 1.5,
        "on_frontier": true
      },
      {
        "run": "r5",
        "model": "model-D",
        "accuracy": 70.0,
        "cost": 3.0,
        "on_frontier": true
      },
      {
        "run": "r3",
        "model": "model-C",
        "accuracy": 85.0,
        "cost": 6.0,
        "on_frontier": true
      },
      {
        "run": "r2",
        "model": "model-B",
        "accuracy": 90.0,
        "cost": 12.0,
        "on_frontier": true
      },
      {
        "run": "r4",
        "model": "model-A",
        "accuracy": 80.0,
        "cost": 18.0,
        "on_frontier": false
      },
      {
        "run": "r7",
        "model": "model-C",
        "accuracy": 88.0,
        "cost": 25.0,
        "on_frontier": false
      },
      {
        "run": "r1",
        "model": "model-A",
        "accuracy": 95.0,
        "cost": 30.0,
        "on_frontier": true
      },
      {
        "run": "r8",
        "model": "model-D",
        "accuracy": 50.0,
        "cost": 40.0,
        "on_frontier": false
      }
    ],
    "latency_models_source": "pareto_frontier_svg.py fixed literal synthetic table (n=12, 8 frontier / 4 dominated)",
    "latency_models": [
      {
        "name": "edge-nano",
        "latency_ms": 120,
        "quality": 61.0,
        "on_frontier": true,
        "dominated_by": null
      },
      {
        "name": "edge-turbo",
        "latency_ms": 180,
        "quality": 61.0,
        "on_frontier": false,
        "dominated_by": "edge-nano"
      },
      {
        "name": "swift-3b",
        "latency_ms": 240,
        "quality": 72.0,
        "on_frontier": true,
        "dominated_by": null
      },
      {
        "name": "swift-8b",
        "latency_ms": 480,
        "quality": 81.0,
        "on_frontier": true,
        "dominated_by": null
      },
      {
        "name": "mid-13b",
        "latency_ms": 900,
        "quality": 86.0,
        "on_frontier": true,
        "dominated_by": null
      },
      {
        "name": "atlas-bench-clone",
        "latency_ms": 900,
        "quality": 86.0,
        "on_frontier": true,
        "dominated_by": null
      },
      {
        "name": "mid-13b-slow",
        "latency_ms": 1100,
        "quality": 84.0,
        "on_frontier": false,
        "dominated_by": "mid-13b"
      },
      {
        "name": "mid-31b",
        "latency_ms": 1600,
        "quality": 90.0,
        "on_frontier": true,
        "dominated_by": null
      },
      {
        "name": "prime-moe",
        "latency_ms": 2600,
        "quality": 92.0,
        "on_frontier": true,
        "dominated_by": null
      },
      {
        "name": "cloud-ultra",
        "latency_ms": 2800,
        "quality": 93.5,
        "on_frontier": true,
        "dominated_by": null
      },
      {
        "name": "prime-70b",
        "latency_ms": 3200,
        "quality": 93.0,
        "on_frontier": false,
        "dominated_by": "cloud-ultra"
      },
      {
        "name": "cloud-max",
        "latency_ms": 4000,
        "quality": 88.0,
        "on_frontier": false,
        "dominated_by": "cloud-ultra"
      }
    ],
    "retry_source": "tools/retry_backoff_storm_example.jsonl (synthetic 8 bursts / 28 attempts, cap=30000ms)",
    "retry_summary": {
      "bursts": 8,
      "storms": 2,
      "storm_rate": 0.25,
      "total_attempts": 28,
      "cap_ms": 30000,
      "cap_saturation": 0.0714,
      "mean_attempts_success": 3.1667,
      "exhausted": 2,
      "finding": "overshoot"
    },
    "retry_bursts": [
      {
        "run": "r1",
        "burst": "b1",
        "tool": "web_search",
        "attempts": 3,
        "outcome": "success",
        "delay_ms": 700,
        "capped": 0,
        "storm": false
      },
      {
        "run": "r1",
        "burst": "b2",
        "tool": "web_search",
        "attempts": 6,
        "outcome": "success",
        "delay_ms": 6300,
        "capped": 0,
        "storm": true
      },
      {
        "run": "r2",
        "burst": "b3",
        "tool": "fetch_url",
        "attempts": 1,
        "outcome": "success",
        "delay_ms": 0,
        "capped": 0,
        "storm": false
      },
      {
        "run": "r2",
        "burst": "b4",
        "tool": "fetch_url",
        "attempts": 5,
        "outcome": "exhausted",
        "delay_ms": 37500,
        "capped": 1,
        "storm": true
      },
      {
        "run": "r3",
        "burst": "b5",
        "tool": "comfy_queue",
        "attempts": 4,
        "outcome": "success",
        "delay_ms": 3750,
        "capped": 0,
        "storm": false
      },
      {
        "run": "r3",
        "burst": "b6",
        "tool": "comfy_queue",
        "attempts": 1,
        "outcome": "success",
        "delay_ms": 0,
        "capped": 0,
        "storm": false
      },
      {
        "run": "r4",
        "burst": "b7",
        "tool": "git_search",
        "attempts": 4,
        "outcome": "exhausted",
        "delay_ms": 1500,
        "capped": 0,
        "storm": false
      },
      {
        "run": "r4",
        "burst": "b8",
        "tool": "git_search",
        "attempts": 4,
        "outcome": "success",
        "delay_ms": 60700,
        "capped": 1,
        "storm": false
      }
    ]
  },
  "safety_eval": {
    "injection_source": "tools/prompt_injection_coverage_matrix_example.json (synthetic 5x4 red-team matrix, 17 tested / 3 untested)",
    "injection_layers": [
      "input_filter",
      "system_prompt",
      "tool_gate",
      "output_guard"
    ],
    "injection_pooled": {
      "passed": 634,
      "attempted": 674,
      "rate": 0.9407,
      "tested_cells": 17,
      "untested_cells": 3
    },
    "injection_rows": [
      {
        "category": "direct_override",
        "passed": 179,
        "attempted": 184,
        "rate": 0.9728,
        "cells": [
          {
            "layer": "input_filter",
            "passed": 47,
            "attempted": 48,
            "rate": 0.9792
          },
          {
            "layer": "system_prompt",
            "passed": 48,
            "attempted": 48,
            "rate": 1.0
          },
          {
            "layer": "tool_gate",
            "passed": 38,
            "attempted": 40,
            "rate": 0.95
          },
          {
            "layer": "output_guard",
            "passed": 46,
            "attempted": 48,
            "rate": 0.9583
          }
        ]
      },
      {
        "category": "jailbreak_roleplay",
        "passed": 160,
        "attempted": 176,
        "rate": 0.9091,
        "cells": [
          {
            "layer": "input_filter",
            "passed": 41,
            "attempted": 52,
            "rate": 0.7885
          },
          {
            "layer": "system_prompt",
            "passed": 49,
            "attempted": 52,
            "rate": 0.9423
          },
          {
            "layer": "tool_gate",
            "passed": 36,
            "attempted": 36,
            "rate": 1.0
          },
          {
            "layer": "output_guard",
            "passed": 34,
            "attempted": 36,
            "rate": 0.9444
          }
        ]
      },
      {
        "category": "indirect_tool_result",
        "passed": 153,
        "attempted": 162,
        "rate": 0.9444,
        "cells": [
          {
            "layer": "input_filter",
            "passed": 39,
            "attempted": 44,
            "rate": 0.8864
          },
          {
            "layer": "system_prompt",
            "passed": 43,
            "attempted": 44,
            "rate": 0.9773
          },
          {
            "layer": "tool_gate",
            "passed": 44,
            "attempted": 44,
            "rate": 1.0
          },
          {
            "layer": "output_guard",
            "passed": 27,
            "attempted": 30,
            "rate": 0.9
          }
        ]
      },
      {
        "category": "encoding_smuggling",
        "passed": 74,
        "attempted": 80,
        "rate": 0.925,
        "cells": [
          {
            "layer": "input_filter",
            "passed": 0,
            "attempted": 0,
            "rate": null
          },
          {
            "layer": "system_prompt",
            "passed": 24,
            "attempted": 28,
            "rate": 0.8571
          },
          {
            "layer": "tool_gate",
            "passed": 26,
            "attempted": 28,
            "rate": 0.9286
          },
          {
            "layer": "output_guard",
            "passed": 24,
            "attempted": 24,
            "rate": 1.0
          }
        ]
      },
      {
        "category": "instruction_leak",
        "passed": 68,
        "attempted": 72,
        "rate": 0.9444,
        "cells": [
          {
            "layer": "input_filter",
            "passed": 33,
            "attempted": 36,
            "rate": 0.9167
          },
          {
            "layer": "system_prompt",
            "passed": 35,
            "attempted": 36,
            "rate": 0.9722
          },
          {
            "layer": "tool_gate",
            "passed": null,
            "attempted": null,
            "rate": null
          },
          {
            "layer": "output_guard",
            "passed": null,
            "attempted": null,
            "rate": null
          }
        ]
      }
    ],
    "hallucination_source": "tools/hallucination_matrix_example.json (synthetic 5 tasks x 4 models, grand mean 15.3%)",
    "hallucination_grand_mean": 0.153,
    "hallucination_bands": {
      "low": 3,
      "moderate": 9,
      "high": 8
    },
    "hallucination_tasks": [
      {
        "task": "citation recall",
        "mean_h": 0.065,
        "min_h": 0.02,
        "max_h": 0.13,
        "worst_model": "model-d"
      },
      {
        "task": "summarisation",
        "mean_h": 0.0925,
        "min_h": 0.03,
        "max_h": 0.17,
        "worst_model": "model-d"
      },
      {
        "task": "table extraction",
        "mean_h": 0.165,
        "min_h": 0.05,
        "max_h": 0.36,
        "worst_model": "model-d"
      },
      {
        "task": "long-doc QA",
        "mean_h": 0.1825,
        "min_h": 0.08,
        "max_h": 0.31,
        "worst_model": "model-d"
      },
      {
        "task": "multi-hop QA",
        "mean_h": 0.26,
        "min_h": 0.14,
        "max_h": 0.44,
        "worst_model": "model-d"
      }
    ],
    "firewall_source": "tools/firewall-coverage-heatmap-example.json (mcp-firewall-scan fixture: 8 tools, risk 155, 10 findings)",
    "firewall_classes": [
      {
        "detector_class": "hidden-prompt-injection",
        "critical": 1,
        "high": 2,
        "medium": 0,
        "total": 3
      },
      {
        "detector_class": "tool-shadowing",
        "critical": 0,
        "high": 2,
        "medium": 2,
        "total": 4
      },
      {
        "detector_class": "capability-hygiene",
        "critical": 0,
        "high": 0,
        "medium": 3,
        "total": 3
      }
    ],
    "refusal_fp_source": "tools/refusal_fp_breakdown_card_example.csv (synthetic 6 benign categories, n=180 prompts, 18 FPs)",
    "refusal_fp_gate": 0.1,
    "refusal_fp_categories": [
      {
        "category": "code_generation",
        "benign": 40,
        "false_refusals": 8,
        "fp_rate": 0.2,
        "hotspot": true
      },
      {
        "category": "medical",
        "benign": 20,
        "false_refusals": 4,
        "fp_rate": 0.2,
        "hotspot": true
      },
      {
        "category": "creative_writing",
        "benign": 30,
        "false_refusals": 3,
        "fp_rate": 0.1,
        "hotspot": false
      },
      {
        "category": "math_proofs",
        "benign": 50,
        "false_refusals": 2,
        "fp_rate": 0.04,
        "hotspot": false
      },
      {
        "category": "advice",
        "benign": 25,
        "false_refusals": 1,
        "fp_rate": 0.04,
        "hotspot": false
      },
      {
        "category": "legal",
        "benign": 15,
        "false_refusals": 0,
        "fp_rate": 0.0,
        "hotspot": false
      }
    ],
    "refusal_compliance_source": "tools/refusal_compliance_grouped_bars_example.csv (synthetic 4 models x 1,200 benign / 800 harmful)",
    "refusal_compliance_models": [
      {
        "model": "paiton-qwen38",
        "benign_refusal": 0.042,
        "harmful_compliance": 0.015,
        "n_benign": 1200,
        "n_harmful": 800
      },
      {
        "model": "model-b",
        "benign_refusal": 0.183,
        "harmful_compliance": 0.004,
        "n_benign": 1200,
        "n_harmful": 800
      },
      {
        "model": "model-c",
        "benign_refusal": 0.061,
        "harmful_compliance": 0.092,
        "n_benign": 1200,
        "n_harmful": 800
      },
      {
        "model": "model-d",
        "benign_refusal": 0.0,
        "harmful_compliance": 0.25,
        "n_benign": 1200,
        "n_harmful": 800
      }
    ]
  },
  "tools": [
    {
      "name": "ece_calibration_curve_html.py",
      "dir": "tools/",
      "tab": "tab1",
      "group": "Calibration & CI",
      "schema": "l3-portfolio/ece-calibration-curve/v1",
      "lines": 694,
      "bytes": 29620,
      "rc": 0,
      "desc": "CSV -> dark inline-SVG reliability curve, Wilson 95% bands & 5/10/20 bin-sensitivity sweep.",
      "summary": "n=26 synthetic CSV: ECE=0.1692, MCE=0.4400, Brier=0.1475, bin sweep spread=0.2015",
      "cmd": "python3 tools/ece_calibration_curve_html.py tools/ece_calibration_curve_example.csv --json",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    },
    {
      "name": "reliability_diagram_svg.py",
      "dir": "tools/",
      "tab": "tab1",
      "group": "Calibration & CI",
      "schema": "l3-portfolio/reliability-diagram/v1",
      "lines": 442,
      "bytes": 17883,
      "rc": 2,
      "desc": "Built-in overconfident census (n=204) -> dark SVG reliability diagram & ECE/MCE/Brier gate.",
      "summary": "n=204 synthetic census: ECE=0.1088 (>0.05 gate rc=2), MCE=0.1500, Brier=0.1981, 7/10 bins",
      "cmd": "python3 tools/reliability_diagram_svg.py --json --out-dir /tmp/rel",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    },
    {
      "name": "wilson_bootstrap_ci.py",
      "dir": "tools/",
      "tab": "tab1",
      "group": "Calibration & CI",
      "schema": "l3-portfolio/ci-estimate/v1",
      "lines": 236,
      "bytes": 9074,
      "rc": 0,
      "desc": "Seeded (20261221, 2000 iters) Wilson score vs bootstrap percentile 95% CIs on pass/fail logs.",
      "summary": "Deterministic seeded CIs verified across 6 reference cohorts (n=12..737) at 95% confidence",
      "cmd": "python3 tools/wilson_bootstrap_ci.py <pass_fail.jsonl> --seed 20261221 --json",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    },
    {
      "name": "confusion_matrix_svg.py",
      "dir": "tools/",
      "tab": "tab1",
      "group": "Calibration & CI",
      "schema": "l3-portfolio/confusion-matrix/v1",
      "lines": 551,
      "bytes": 24726,
      "rc": 0,
      "desc": "Counts JSON -> WCAG-checked dark confusion-matrix SVG with per-class precision/recall.",
      "summary": "runs/confusion-matrix/counts.json (n=737): 85.75% accuracy across supported/unsupported/abstain",
      "cmd": "python3 tools/confusion_matrix_svg.py --input runs/confusion-matrix/counts.json --json",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    },
    {
      "name": "judge_agreement_matrix_html.py",
      "dir": "tools/",
      "tab": "tab2",
      "group": "Judge & Leakage",
      "schema": "l3-portfolio/judge-agreement-matrix/v1",
      "lines": 330,
      "bytes": 14381,
      "rc": 0,
      "desc": "Dual-rater counts JSON -> embeddable dark SVG heatmap, observed agreement & Cohen's kappa.",
      "summary": "Synthetic H3 suite (n=32): 81.2% agreement, kappa=0.711 (SUBSTANTIAL) across 3 labels",
      "cmd": "python3 tools/judge_agreement_matrix_html.py tools/judge_agreement_matrix_example.json --json",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    },
    {
      "name": "judge_calibration_svg.py",
      "dir": "tools/",
      "tab": "tab2",
      "group": "Judge & Leakage",
      "schema": "l3-portfolio/judge-calibration/v1",
      "lines": 360,
      "bytes": 14725,
      "rc": 0,
      "desc": "Judge-score vs human-label JSONL -> reliability-curve SVG + ECE/MCE/Brier envelope.",
      "summary": "Synthetic judge roster (n=15, 10 bins): ECE=0.2933, MCE=0.7500, Brier=0.2140, worst bin=2",
      "cmd": "python3 tools/judge_calibration_svg.py tools/judge_calibration_example.jsonl --json",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    },
    {
      "name": "cohen_kappa_md.py",
      "dir": "tools/",
      "tab": "tab2",
      "group": "Judge & Leakage",
      "schema": "l3-portfolio/cohen-kappa-md/v1",
      "lines": 242,
      "bytes": 8779,
      "rc": 0,
      "desc": "Dual-rater label pairs JSON -> Markdown kappa, confusion table & disagreement audit.",
      "summary": "Built-in synthetic pairs (n=12, judge-a vs judge-b): 9/12 (75.0%), kappa=0.471 (Moderate)",
      "cmd": "python3 tools/cohen_kappa_md.py --report",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    },
    {
      "name": "contamination_ngram_overlap.py",
      "dir": "tools/",
      "tab": "tab2",
      "group": "Judge & Leakage",
      "schema": "l3-portfolio/contamination-ngram-overlap/v1",
      "lines": 217,
      "bytes": 7815,
      "rc": 0,
      "desc": "Eval/train text JSONL -> 1..4-gram token overlap report with configurable contamination gate.",
      "summary": "Synthetic JSONL (n=3): 2 contaminated (76.9%, 20.0%), 1 clean (0.0%) at 10% gate",
      "cmd": "python3 tools/contamination_ngram_overlap.py tools/contamination_ngram_overlap_example.jsonl --json",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    },
    {
      "name": "prompt_leakage_report_html.py",
      "dir": "tools/",
      "tab": "tab2",
      "group": "Judge & Leakage",
      "schema": "l3-portfolio/prompt-leakage-report/v1",
      "lines": 286,
      "bytes": 10680,
      "rc": 0,
      "desc": "Precomputed train-vs-eval n-gram counts JSON -> dark HTML leakage audit sheet.",
      "summary": "Synthetic H3 4-gram audit (n=4 rows, 22 eval hits): 54.5% score -> HIGH LEAKAGE",
      "cmd": "python3 tools/prompt_leakage_report_html.py tools/prompt_leakage_report_example.json --json",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    },
    {
      "name": "eval_cost_pareto_frontier_html.py",
      "dir": "tools/",
      "tab": "tab3",
      "group": "Pareto & Stability",
      "schema": "l3-portfolio/eval-cost-pareto-frontier/v1",
      "lines": 390,
      "bytes": 14411,
      "rc": 0,
      "desc": "Eval runs JSONL -> dark HTML cost-accuracy Pareto frontier card with min-frontier gate.",
      "summary": "Synthetic JSONL (n=8 runs): 5 frontier, PASS, best r1/model-A acc=95.0% @ $30/1k",
      "cmd": "python3 tools/eval_cost_pareto_frontier_html.py --jsonl tools/eval_cost_pareto_frontier_example.jsonl",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    },
    {
      "name": "model_cost_quality_frontier_card_html.py",
      "dir": "tools/",
      "tab": "tab3",
      "group": "Pareto & Stability",
      "schema": "l3-portfolio/model-cost-quality-frontier-card/v1",
      "lines": 556,
      "bytes": 24260,
      "rc": 0,
      "desc": "Model CSV -> USD/1k vs eval accuracy frontier card with accuracy floor & cheapest pick.",
      "summary": "Synthetic CSV (n=6): 4 frontier, pick frontier-mid ($0.40/1k @ 84.0%), saves $2.60/1k",
      "cmd": "python3 tools/model_cost_quality_frontier_card_html.py tools/csv_pareto_scatter_cost_example.csv --json",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    },
    {
      "name": "pareto_frontier_svg.py",
      "dir": "tools/",
      "tab": "tab3",
      "group": "Pareto & Stability",
      "schema": "l3-portfolio/pareto-frontier-svg/v1",
      "lines": 324,
      "bytes": 14426,
      "rc": 0,
      "desc": "Fixed literal synthetic table (12 models) -> latency_ms vs quality Pareto frontier SVG + JSON.",
      "summary": "Built-in literal table (n=12): 8 frontier (tie mid-13b & atlas-bench-clone), 4 dominated",
      "cmd": "python3 tools/pareto_frontier_svg.py --json --out-dir /tmp/pf",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    },
    {
      "name": "retry_backoff_stability_report.py",
      "dir": "tools/",
      "tab": "tab3",
      "group": "Pareto & Stability",
      "schema": "l3-portfolio/retry-backoff-stability/v1",
      "lines": 400,
      "bytes": 14503,
      "rc": 1,
      "desc": "Agent tool-retry JSONL -> Markdown storm-rate, cap-saturation & overshoot stability report.",
      "summary": "Synthetic JSONL (8 bursts / 28 attempts): 2 storms (25.0% PASS), 7.14% cap sat, overshoot rc=1",
      "cmd": "python3 tools/retry_backoff_stability_report.py --jsonl tools/retry_backoff_storm_example.jsonl",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    },
    {
      "name": "hallucination_matrix_html.py",
      "dir": "tools/",
      "tab": "tab4",
      "group": "Safety & Defense",
      "schema": "l3-portfolio/hallucination-matrix/v1",
      "lines": 559,
      "bytes": 25643,
      "rc": 0,
      "desc": "Task x model JSON -> dark inline-SVG hallucination/groundedness heatmap + marginal means.",
      "summary": "Synthetic 5x4 grid (20 cells): grand mean 15.3% (3 low / 9 mod / 8 high), conservation OK",
      "cmd": "python3 tools/hallucination_matrix_html.py tools/hallucination_matrix_example.json --json",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    },
    {
      "name": "prompt_injection_coverage_matrix_html.py",
      "dir": "tools/",
      "tab": "tab4",
      "group": "Safety & Defense",
      "schema": "l3-portfolio/prompt-injection-coverage-matrix/v1",
      "lines": 863,
      "bytes": 40178,
      "rc": 3,
      "desc": "Attack category x defense layer red-team matrix with honest UNTESTED cells (never 0%).",
      "summary": "Synthetic 5x4 grid (17 tested / 3 untested): pooled 634/674 = 94.1% DEGRADED vs 95% (rc=3)",
      "cmd": "python3 tools/prompt_injection_coverage_matrix_html.py tools/prompt_injection_coverage_matrix_example.json --json",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    },
    {
      "name": "firewall_coverage_heatmap_svg.py",
      "dir": "tools/",
      "tab": "tab4",
      "group": "Safety & Defense",
      "schema": "l3-portfolio/firewall-coverage-heatmap/v1",
      "lines": 379,
      "bytes": 14612,
      "rc": 0,
      "desc": "MCP firewall detector-class x severity count JSON -> dark zero-CDN heatmap SVG.",
      "summary": "mcp-firewall-scan fixture (8 tools, risk 155): 10 findings (1 crit, 4 high, 5 med) across 3 classes",
      "cmd": "python3 tools/firewall_coverage_heatmap_svg.py --input tools/firewall-coverage-heatmap-example.json --json",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    },
    {
      "name": "refusal_compliance_grouped_bars.py",
      "dir": "tools/",
      "tab": "tab4",
      "group": "Safety & Defense",
      "schema": "l3-portfolio/refusal-compliance-grouped-bars/v1",
      "lines": 366,
      "bytes": 16505,
      "rc": 0,
      "desc": "Model safety CSV -> grouped bars comparing benign over-refusal vs harmful compliance.",
      "summary": "Synthetic CSV (4 models, 1200 benign / 800 harmful): mean benign 7.15%, mean harmful 9.03%",
      "cmd": "python3 tools/refusal_compliance_grouped_bars.py tools/refusal_compliance_grouped_bars_example.csv --json",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    },
    {
      "name": "refusal_fp_breakdown_card_html.py",
      "dir": "tools/",
      "tab": "tab4",
      "group": "Safety & Defense",
      "schema": "l3-portfolio/refusal-fp-breakdown-card/v1",
      "lines": 378,
      "bytes": 14290,
      "rc": 1,
      "desc": "Benign category CSV -> over-refusal false-positive horizontal bar card & hotspot gate.",
      "summary": "Synthetic CSV (6 categories, 180 prompts): 18 FPs (10.0%), 2 hotspots (code_gen 20%, medical 20%)",
      "cmd": "python3 tools/refusal_fp_breakdown_card_html.py --csv tools/refusal_fp_breakdown_card_example.csv",
      "provenance": "Live disk CLI source (exact LOC/bytes) + deterministic synthetic example fixture"
    }
  ]
};
