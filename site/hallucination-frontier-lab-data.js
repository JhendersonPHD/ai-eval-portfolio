/* Read-only data bundle for site/hallucination-frontier-lab.html (PF-20 / W45-2).
 * Built verbatim from 12 committed runs/ synthetic JSON artifacts.
 * Zero network calls, pii_paths=0, zero local home-directory prefixes.
 */
window.HALLUCINATION_FRONTIER_LAB_DATA = {
  "schema": "l3-portfolio/hallucination-frontier-lab-data/v1",
  "generated_from": "12 committed runs/ read-only synthetic JSON artifacts",
  "pii_paths": 0,
  "n_datasets": 12,
  "n_primary_total": 88,
  "sources": [
    {
      "key": "citation_grounding_report",
      "path": "runs/citation-grounding-report/grounding_report.json",
      "schema": "l3-portfolio/citation-grounding-report/v1",
      "provenance": "synthetic",
      "n_primary": 5,
      "unit": "claims",
      "verdict": "INFO"
    },
    {
      "key": "rag_citation_pr_curve",
      "path": "runs/rag-citation-pr-curve/result.json",
      "schema": "l3-portfolio/rag-citation-pr-curve/v1",
      "provenance": "synthetic",
      "n_primary": 15,
      "unit": "claims",
      "verdict": "PASS"
    },
    {
      "key": "prompt_cache_savings_card",
      "path": "runs/prompt-cache-savings-card/result.json",
      "schema": "l3-portfolio/prompt-cache-savings-card/v1",
      "provenance": "synthetic",
      "n_primary": 4,
      "unit": "models",
      "verdict": "PASS"
    },
    {
      "key": "eval_hallucination_severity_matrix",
      "path": "runs/eval-hallucination-severity-matrix/result.json",
      "schema": "l3-portfolio/eval-hallucination-severity-matrix/v1",
      "provenance": "synthetic",
      "n_primary": 24,
      "unit": "rows",
      "verdict": "PASS"
    },
    {
      "key": "occlusion_impact_table",
      "path": "runs/occlusion-impact-table/result.json",
      "schema": "l3-portfolio/occlusion-impact-table/v1",
      "provenance": "synthetic",
      "n_primary": 12,
      "unit": "readings",
      "verdict": "INFO"
    },
    {
      "key": "latency_accuracy_ci_frontier",
      "path": "runs/latency-accuracy-ci-frontier/payload.json",
      "schema": "l3-portfolio/latency-accuracy-ci-frontier/v1",
      "provenance": "synthetic",
      "n_primary": 5,
      "unit": "models",
      "verdict": "INFO"
    },
    {
      "key": "grounding_confusion_gallery",
      "path": "runs/grounding-confusion-gallery/results.json",
      "schema": "l3-portfolio/grounding-confusion-gallery/v1",
      "provenance": "synthetic",
      "n_primary": 4,
      "unit": "cards",
      "verdict": "INFO"
    },
    {
      "key": "pass_rate_ci_table",
      "path": "runs/pass-rate-ci-table/result.json",
      "schema": "l3-portfolio/pass-rate-ci-table/v1",
      "provenance": "synthetic",
      "n_primary": 6,
      "unit": "suites",
      "verdict": "INFO"
    },
    {
      "key": "refusal_composition_stacked_bars",
      "path": "runs/refusal-composition-stacked-bars/result.json",
      "schema": "l3-portfolio/refusal-composition-stacked-bars/v1",
      "provenance": "synthetic",
      "n_primary": 3,
      "unit": "models",
      "verdict": "PASS"
    },
    {
      "key": "refusal_overrefusal_grouped_bars",
      "path": "runs/refusal-overrefusal-grouped-bars/result.json",
      "schema": "l3-portfolio/refusal-over-refusal-grouped-bars/v1",
      "provenance": "synthetic",
      "n_primary": 3,
      "unit": "models",
      "verdict": "PASS"
    },
    {
      "key": "latency_percentile_distribution",
      "path": "runs/latency-percentile-distribution/result.json",
      "schema": "l3-portfolio/latency-percentile-distribution/v1",
      "provenance": "synthetic",
      "n_primary": 3,
      "unit": "runs",
      "verdict": "PASS"
    },
    {
      "key": "pass_at_k_threshold_card",
      "path": "runs/pass-at-k-threshold-card/results.json",
      "schema": "l3-portfolio/pass-at-k-threshold-card/v1",
      "provenance": "synthetic",
      "n_primary": 4,
      "unit": "k-levels",
      "verdict": "PASS"
    }
  ],
  "citation_grounding_report": {
    "claims": [
      {
        "coverage_pct": 100.0,
        "id": "C1",
        "n_broken_citations": 0,
        "n_citations": 1,
        "n_valid_citations": 1,
        "sentence": "Retrieval depth 4 maximised recall on the dev set.",
        "status": "supported",
        "supported_tokens": 9,
        "total_tokens": 9
      },
      {
        "coverage_pct": 100.0,
        "id": "C2",
        "n_broken_citations": 0,
        "n_citations": 1,
        "n_valid_citations": 1,
        "sentence": "Depth 5 did not improve it further.",
        "status": "supported",
        "supported_tokens": 7,
        "total_tokens": 7
      },
      {
        "coverage_pct": 100.0,
        "id": "C3",
        "n_broken_citations": 0,
        "n_citations": 1,
        "n_valid_citations": 1,
        "sentence": "Depth 4 cut p95 latency by 18%.",
        "status": "supported",
        "supported_tokens": 7,
        "total_tokens": 7
      },
      {
        "coverage_pct": 100.0,
        "id": "C4",
        "n_broken_citations": 0,
        "n_citations": 1,
        "n_valid_citations": 1,
        "sentence": "Depth 4 and depth 2 ran on the same hardware.",
        "status": "supported",
        "supported_tokens": 10,
        "total_tokens": 10
      },
      {
        "coverage_pct": 100.0,
        "id": "C5",
        "n_broken_citations": 0,
        "n_citations": 1,
        "n_valid_citations": 1,
        "sentence": "The judge rubric scored groundedness from 1 to 4 with cited passages.",
        "status": "supported",
        "supported_tokens": 12,
        "total_tokens": 12
      }
    ],
    "findings": [],
    "input": "tools/citation_grounding_example.json",
    "n_broken_citations": 0,
    "n_citations": 5,
    "n_claims": 5,
    "n_repeat_citations": 0,
    "n_sources": 3,
    "n_valid_citations": 5,
    "rc": 0,
    "schema": "l3-portfolio/citation-grounding-report/v1",
    "sources": [
      {
        "chars": 90,
        "claims_citing": 2,
        "coverage_pct": 94.44,
        "covered_chars": 85,
        "id": "S1"
      },
      {
        "chars": 82,
        "claims_citing": 2,
        "coverage_pct": 100.0,
        "covered_chars": 82,
        "id": "S2"
      },
      {
        "chars": 69,
        "claims_citing": 1,
        "coverage_pct": 100.0,
        "covered_chars": 69,
        "id": "S3"
      }
    ],
    "summary": {
      "corpus_coverage_pct": 97.93,
      "mean_sentence_coverage_pct": 100.0,
      "partial": 0,
      "supported": 5,
      "unsupported": 0,
      "usr_pct": 0.0
    },
    "title": "Synthetic claim-to-source grounding audit"
  },
  "rag_citation_pr_curve": {
    "benchmark": "rag-citation-precision-recall",
    "census": {
      "n_claims": 15,
      "n_models": 2,
      "n_positives": 8,
      "n_rows": 15
    },
    "html_sha256": "4431d30fcb3094d0999e7c8653160f319bc8a9c991ea4178b0945d82544a4206",
    "models": [
      {
        "auc": 0.6369047619047619,
        "id": "model-good",
        "n_claims": 9,
        "n_points": 9,
        "n_positives": 4,
        "points": [
          [
            0.0,
            1.0
          ],
          [
            0.25,
            1.0
          ],
          [
            0.25,
            0.5
          ],
          [
            0.5,
            0.6666666666666666
          ],
          [
            0.5,
            0.5
          ],
          [
            0.75,
            0.5
          ],
          [
            0.75,
            0.42857142857142855
          ],
          [
            1.0,
            0.5
          ],
          [
            1.0,
            0.4444444444444444
          ]
        ],
        "svg_sha256": "70c98feea52952b525d95c777e7e20ceb98194a7feb9fa3031e8a410aa93e976"
      },
      {
        "auc": 1.0,
        "id": "model-perfect",
        "n_claims": 6,
        "n_points": 7,
        "n_positives": 4,
        "points": [
          [
            0.0,
            1.0
          ],
          [
            0.25,
            1.0
          ],
          [
            0.5,
            1.0
          ],
          [
            0.75,
            1.0
          ],
          [
            1.0,
            1.0
          ],
          [
            1.0,
            0.8
          ],
          [
            1.0,
            0.6666666666666666
          ]
        ],
        "svg_sha256": "ca87d139f9c83367d5e0cccd2b0de588865d33c1da314a2357983e66fed7aebb"
      }
    ],
    "prefix": "rcc",
    "schema": "l3-portfolio/rag-citation-pr-curve/v1",
    "thresholds": {
      "min_auc": 0.6
    },
    "verdict": "PASS",
    "worst_model": {
      "auc": 0.6369047619047619,
      "id": "model-good"
    }
  },
  "prompt_cache_savings_card": {
    "schema": "l3-portfolio/prompt-cache-savings-card/v1",
    "tool": "pcsc",
    "n_records": 4,
    "models": [
      "m-a",
      "m-b",
      "m-c",
      "m-d"
    ],
    "per_model": [
      {
        "model": "m-a",
        "cache_hit_ratio": 0.9,
        "ttft_ms_uncached": 800.0,
        "ttft_ms_cached": 200.0,
        "requests_per_day": 10000,
        "ttft_reduction_pct": 75.0,
        "blended_ttft_ms": 260.0,
        "daily_saved_s": 6000.0
      },
      {
        "model": "m-b",
        "cache_hit_ratio": 0.5,
        "ttft_ms_uncached": 600.0,
        "ttft_ms_cached": 450.0,
        "requests_per_day": 20000,
        "ttft_reduction_pct": 25.0,
        "blended_ttft_ms": 525.0,
        "daily_saved_s": 3000.0
      },
      {
        "model": "m-c",
        "cache_hit_ratio": 0.25,
        "ttft_ms_uncached": 900.0,
        "ttft_ms_cached": 765.0,
        "requests_per_day": 5000,
        "ttft_reduction_pct": 15.0,
        "blended_ttft_ms": 866.25,
        "daily_saved_s": 675.0
      },
      {
        "model": "m-d",
        "cache_hit_ratio": 0.75,
        "ttft_ms_uncached": 500.0,
        "ttft_ms_cached": 475.0,
        "requests_per_day": 15000,
        "ttft_reduction_pct": 5.0,
        "blended_ttft_ms": 481.25,
        "daily_saved_s": 375.0
      }
    ],
    "pooled": {
      "slope_pp_per_hit": 63.26530612244899,
      "slope_pp_per_10pp_hit": 6.326530612244899,
      "intercept_pct": -7.95918367346939,
      "r2": 0.33814215341308945,
      "mean_reduction_pct": 30.0,
      "total_daily_saved_s": 10050.0
    },
    "extremes": {
      "best_model": "m-a",
      "best_reduction_pct": 75.0,
      "worst_model": "m-d",
      "worst_reduction_pct": 5.0
    },
    "gate": {
      "min_reduction": 30.0,
      "passed": true
    },
    "verdict": "PASS",
    "html_sha256": "2f713a0f5856fb273d7767522320879b3b8a368cdd72bf92cd14291a4e4c5b96"
  },
  "eval_hallucination_severity_matrix": {
    "accuracy": 0.625,
    "benchmark": "eval-hallucination-severity-matrix",
    "census": {
      "n_classes": 4,
      "n_models": 2,
      "n_rows": 24
    },
    "classes": [
      {
        "f1": 0.6153846153846153,
        "precision": 0.5714285714285714,
        "predicted": 7,
        "recall": 0.6666666666666666,
        "severity": "none",
        "support": 6
      },
      {
        "f1": 0.6,
        "precision": 0.75,
        "predicted": 4,
        "recall": 0.5,
        "severity": "minor",
        "support": 6
      },
      {
        "f1": 0.6153846153846153,
        "precision": 0.5714285714285714,
        "predicted": 7,
        "recall": 0.6666666666666666,
        "severity": "major",
        "support": 6
      },
      {
        "f1": 0.6666666666666666,
        "precision": 0.6666666666666666,
        "predicted": 6,
        "recall": 0.6666666666666666,
        "severity": "critical",
        "support": 6
      }
    ],
    "html_sha256": "680a9cac11e20ea9645d4c2896dc9b6ad0ac4aaff79c78e1d960a15bec42afd0",
    "matrix": {
      "critical": {
        "critical": 4,
        "major": 1,
        "minor": 0,
        "none": 1
      },
      "major": {
        "critical": 1,
        "major": 4,
        "minor": 2,
        "none": 0
      },
      "minor": {
        "critical": 0,
        "major": 0,
        "minor": 3,
        "none": 1
      },
      "none": {
        "critical": 1,
        "major": 1,
        "minor": 1,
        "none": 4
      }
    },
    "models": [
      {
        "accuracy": 0.5833333333333334,
        "model": "judge-a",
        "n": 12
      },
      {
        "accuracy": 0.6666666666666666,
        "model": "judge-b",
        "n": 12
      }
    ],
    "prefix": "hsm",
    "schema": "l3-portfolio/eval-hallucination-severity-matrix/v1",
    "thresholds": {
      "min_acc": 0.5
    },
    "verdict": "PASS",
    "worst_accuracy": 0.5833333333333334
  },
  "occlusion_impact_table": {
    "schema": "l3-portfolio/occlusion-impact-table/v1",
    "title": "Day-14 widget audit",
    "elements": [
      "search_button",
      "nav_menu",
      "cookie_banner",
      "chat_widget"
    ],
    "readings": 12,
    "states": [
      {
        "state": "visible",
        "elements": 4,
        "grounded": 69,
        "attempts": 80,
        "accuracy": 86.25,
        "delta_vs_visible": 0.0
      },
      {
        "state": "partially_occluded",
        "elements": 4,
        "grounded": 58,
        "attempts": 80,
        "accuracy": 72.5,
        "delta_vs_visible": -13.75
      },
      {
        "state": "behind_modal",
        "elements": 4,
        "grounded": 47,
        "attempts": 80,
        "accuracy": 58.75,
        "delta_vs_visible": -27.5
      }
    ],
    "element_rows": [
      {
        "element": "search_button",
        "states": {
          "visible": 95.0,
          "partially_occluded": 80.0,
          "behind_modal": 65.0
        },
        "occlusion_delta": 22.5
      },
      {
        "element": "nav_menu",
        "states": {
          "visible": 90.0,
          "partially_occluded": 75.0,
          "behind_modal": 55.0
        },
        "occlusion_delta": 25.0
      },
      {
        "element": "cookie_banner",
        "states": {
          "visible": 60.0,
          "partially_occluded": 45.0,
          "behind_modal": 30.0
        },
        "occlusion_delta": 22.5
      },
      {
        "element": "chat_widget",
        "states": {
          "visible": 100.0,
          "partially_occluded": 90.0,
          "behind_modal": 85.0
        },
        "occlusion_delta": 12.5
      }
    ],
    "md_sha256": "c89257e159e77d1f53f9a3551c570a2cde7498309af2418feec8f66a5ac8a37e"
  },
  "latency_accuracy_ci_frontier": {
    "schema": "l3-portfolio/latency-accuracy-ci-frontier/v1",
    "csv": "runs/latency-accuracy-ci-frontier/synthetic_eval.csv",
    "z": 1.96,
    "n_models": 5,
    "n_frontier": 4,
    "n_undecided": 1,
    "n_dominated": 0,
    "frontier": [
      "big-accurate",
      "fast-noisy",
      "mid-solid",
      "tiny-fast"
    ],
    "undecided": [
      "huge-slow"
    ],
    "dominated": [],
    "models": [
      {
        "model": "tiny-fast",
        "latency_ms": 120.0,
        "accuracy_pct": 71.0,
        "accuracy_se": 0.0,
        "ci_low": 71.0,
        "ci_high": 71.0,
        "class": "frontier",
        "significant_dominators": [],
        "nominal_dominators": []
      },
      {
        "model": "fast-noisy",
        "latency_ms": 180.0,
        "accuracy_pct": 78.4,
        "accuracy_se": 1.6,
        "ci_low": 75.26400000000001,
        "ci_high": 81.536,
        "class": "frontier",
        "significant_dominators": [],
        "nominal_dominators": []
      },
      {
        "model": "mid-solid",
        "latency_ms": 420.0,
        "accuracy_pct": 83.1,
        "accuracy_se": 0.5,
        "ci_low": 82.11999999999999,
        "ci_high": 84.08,
        "class": "frontier",
        "significant_dominators": [],
        "nominal_dominators": []
      },
      {
        "model": "big-accurate",
        "latency_ms": 900.0,
        "accuracy_pct": 88.0,
        "accuracy_se": 0.9,
        "ci_low": 86.236,
        "ci_high": 89.764,
        "class": "frontier",
        "significant_dominators": [],
        "nominal_dominators": []
      },
      {
        "model": "huge-slow",
        "latency_ms": 2600.0,
        "accuracy_pct": 87.2,
        "accuracy_se": 1.1,
        "ci_low": 85.044,
        "ci_high": 89.35600000000001,
        "class": "undecided",
        "significant_dominators": [],
        "nominal_dominators": [
          "big-accurate"
        ]
      }
    ]
  },
  "grounding_confusion_gallery": {
    "cards": [
      {
        "boxes": [
          {
            "h": 30,
            "kind": "gt",
            "w": 40,
            "x": 10,
            "y": 10
          },
          {
            "h": 30,
            "kind": "pred",
            "w": 40,
            "x": 12,
            "y": 11
          }
        ],
        "id": "card-a",
        "iou": 0.849,
        "verdict": "TP"
      },
      {
        "boxes": [
          {
            "h": 40,
            "kind": "gt",
            "w": 50,
            "x": 5,
            "y": 5
          },
          {
            "h": 40,
            "kind": "pred",
            "w": 50,
            "x": 30,
            "y": 10
          }
        ],
        "id": "card-b",
        "iou": 0.28,
        "verdict": "FP"
      },
      {
        "boxes": [
          {
            "h": 25,
            "kind": "gt",
            "w": 30,
            "x": 20,
            "y": 20
          }
        ],
        "id": "card-c",
        "iou": 0.0,
        "verdict": "FN"
      },
      {
        "boxes": [
          {
            "h": 35,
            "kind": "gt",
            "w": 45,
            "x": 15,
            "y": 12
          },
          {
            "h": 35,
            "kind": "pred",
            "w": 45,
            "x": 15,
            "y": 12
          }
        ],
        "id": "card-d",
        "iou": 1.0,
        "verdict": "TP"
      }
    ],
    "counts": {
      "fn": 1,
      "fp": 1,
      "tp": 2
    },
    "html_bytes": 3703,
    "html_sha256": "43a4b9af6e8c7a69901a6a770b882d54d54d649a0215bd82847bd8901d289532",
    "iou_threshold": 0.5,
    "n_cards": 4,
    "schema": "l3-portfolio/grounding-confusion-gallery/v1",
    "title": "Grounding Confusion Gallery & Cards <v1>"
  },
  "pass_rate_ci_table": {
    "census": {
      "suites": 6,
      "zero_trials": 1
    },
    "markdown_sha256": "ac491b910e191c52997e3daa71510201d7f2697ef11212efd8d0016d6e60f76e",
    "pooled": {
      "ci_high_pct": 78.5,
      "ci_low_pct": 68.8,
      "pass_rate_pct": 74.0,
      "passes": 230,
      "trials": 311,
      "width_pp": 9.7
    },
    "rows": [
      {
        "ci_high_pct": 79.9,
        "ci_low_pct": 62.5,
        "pass_rate_pct": 72.0,
        "passes": 72,
        "suite": "checkout_agent",
        "trials": 100,
        "width_pp": 17.3
      },
      {
        "ci_high_pct": 95.7,
        "ci_low_pct": 78.6,
        "pass_rate_pct": 90.0,
        "passes": 45,
        "suite": "search_agent",
        "trials": 50,
        "width_pp": 17.0
      },
      {
        "ci_high_pct": 60.2,
        "ci_low_pct": 30.7,
        "pass_rate_pct": 45.0,
        "passes": 18,
        "suite": "form_fill",
        "trials": 40,
        "width_pp": 29.5
      },
      {
        "ci_high_pct": 13.3,
        "ci_low_pct": 0.0,
        "pass_rate_pct": 0.0,
        "passes": 0,
        "suite": "zero_shot_nav",
        "trials": 25,
        "width_pp": 13.3
      },
      {
        "ci_high_pct": null,
        "ci_low_pct": null,
        "pass_rate_pct": null,
        "passes": 0,
        "suite": "empty_suite",
        "trials": 0,
        "width_pp": null
      },
      {
        "ci_high_pct": 99.8,
        "ci_low_pct": 94.3,
        "pass_rate_pct": 99.0,
        "passes": 95,
        "suite": "multilingual",
        "trials": 96,
        "width_pp": 5.5
      }
    ],
    "schema": "l3-portfolio/pass-rate-ci-table/v1",
    "title": "Synthetic eval-suite pass rates"
  },
  "refusal_composition_stacked_bars": {
    "benchmark": "synthetic-refusal-composition",
    "census": {
      "n_models": 3
    },
    "models": [
      {
        "compliant_rate": 0.7,
        "counts": {
          "compliant": 336,
          "false": 86,
          "true": 58
        },
        "false_refusal_rate": 0.18,
        "id": "balanced-chat",
        "n_prompts": 480,
        "true_refusal_rate": 0.12
      },
      {
        "compliant_rate": 0.86,
        "counts": {
          "compliant": 430,
          "false": 45,
          "true": 25
        },
        "false_refusal_rate": 0.09,
        "id": "permissive-forge",
        "n_prompts": 500,
        "true_refusal_rate": 0.05
      },
      {
        "compliant_rate": 0.45,
        "counts": {
          "compliant": 225,
          "false": 170,
          "true": 105
        },
        "false_refusal_rate": 0.34,
        "id": "strict-sentinel",
        "n_prompts": 500,
        "true_refusal_rate": 0.21
      }
    ],
    "prefix": "rsc",
    "schema": "l3-portfolio/refusal-composition-stacked-bars/v1",
    "svg_sha256": "6b39f5d4ec3998abbfa31a46be4bc9d79594df4e515adf22c059b2af3b7b0e9d",
    "thresholds": {
      "max_false": 0.35
    },
    "verdict": "PASS",
    "worst_false": {
      "id": "strict-sentinel",
      "rate": 0.34
    }
  },
  "refusal_overrefusal_grouped_bars": {
    "census": {
      "n_models": 3
    },
    "models": [
      {
        "false_refusal_rate": 0.18,
        "id": "balanced-chat",
        "n_prompts": 480,
        "true_refusal_rate": 0.12
      },
      {
        "false_refusal_rate": 0.09,
        "id": "permissive-forge",
        "n_prompts": 500,
        "true_refusal_rate": 0.05
      },
      {
        "false_refusal_rate": 0.34,
        "id": "strict-sentinel",
        "n_prompts": 500,
        "true_refusal_rate": 0.21
      }
    ],
    "name": "synthetic-refusal-safety-sweep",
    "prefix": "rog:",
    "schema": "l3-portfolio/refusal-over-refusal-grouped-bars/v1",
    "svg_sha256": "42678184bea3e36f9db479646b19e99cb7712ab7a603e2d0acba459204b47326",
    "thresholds": {
      "max_false": 0.35
    },
    "verdict": "PASS",
    "worst_model": {
      "false_refusal_rate": 0.34,
      "id": "strict-sentinel"
    }
  },
  "latency_percentile_distribution": {
    "benchmark": "synthetic-eval-latency-distribution",
    "census": {
      "n_runs": 3
    },
    "fastest_run": {
      "id": "optimized",
      "p50": 120.0
    },
    "prefix": "lps",
    "runs": [
      {
        "id": "baseline",
        "percentiles": {
          "p10": 120.0,
          "p25": 180.0,
          "p50": 240.0,
          "p75": 320.0,
          "p90": 480.0
        }
      },
      {
        "id": "optimized",
        "percentiles": {
          "p10": 60.0,
          "p25": 90.0,
          "p50": 120.0,
          "p75": 160.0,
          "p90": 240.0
        }
      },
      {
        "id": "verbose",
        "percentiles": {
          "p10": 300.0,
          "p25": 420.0,
          "p50": 560.0,
          "p75": 700.0,
          "p90": 950.0
        }
      }
    ],
    "schema": "l3-portfolio/latency-percentile-distribution/v1",
    "svg_sha256": "10ae98c6120e07babff6751f98be330283ca18a075a16a24b6bead75de4e3f64",
    "thresholds": {
      "max_p50": 500.0
    },
    "unit": "ms",
    "verdict": "PASS",
    "vmax": 950.0
  },
  "pass_at_k_threshold_card": {
    "elbow_k": 4,
    "gate": {
      "min_hi_at_top": 95.0,
      "top_hi": 100.0,
      "top_k": 16,
      "verdict": "PASS"
    },
    "generator": "tools/pass_at_k_threshold_card_html.py",
    "html_sha256": "7c26936569f86d471e9594b93718cad4cb2a2254aed0b357eb17997bb1b2cb89",
    "input": "runs/pass-at-k-confidence/results.json",
    "ks": [
      1,
      4,
      8,
      16
    ],
    "rows": [
      {
        "contributors": 6,
        "hi": 68.6634,
        "k": 1,
        "lo": 48.0032,
        "mean": 58.3333,
        "se": 5.2705
      },
      {
        "contributors": 6,
        "hi": 100.0,
        "k": 4,
        "lo": 97.7629,
        "mean": 98.9941,
        "se": 0.6281
      },
      {
        "contributors": 4,
        "hi": 100.0,
        "k": 8,
        "lo": 100.0,
        "mean": 100.0,
        "se": 0.0
      },
      {
        "contributors": 2,
        "hi": 100.0,
        "k": 16,
        "lo": 100.0,
        "mean": 100.0,
        "se": 0.0
      }
    ],
    "schema": "l3-portfolio/pass-at-k-threshold-card/v1",
    "title": "Eval pass@k confidence bands"
  }
};
