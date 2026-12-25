/* Auto-generated offline data bundle for site/benchmark-playgrounds.html.
 * Read-only derivation from committed runs/ & tools/ fixtures.
 * Zero external network calls. All 4 datasets are explicitly labeled SYNTHETIC.
 */
window.BENCHMARK_PLAYGROUNDS_DATA = {
  "schema": "l3-portfolio/benchmark-playgrounds-data/v1",
  "generated_from": [
    "runs/pass-at-k-curve/pass_at_k_curve.json",
    "runs/agent-eval-pareto-frontier/result.json",
    "tools/agent_eval_pareto_frontier.py",
    "tools/calibration_abstention_explorer.py",
    "runs/grounding-iou-calibration/curve.html",
    "runs/rag-chunk-overlap-recall/curve.html",
    "runs/failure-taxonomy-treemap/failure_taxonomy_treemap.json"
  ],
  "pass_at_k": {
    "provenance": "synthetic",
    "provenance_label": "SYNTHETIC \u00b7 N = 3 problems / 12 trials",
    "source": "runs/pass-at-k-curve/pass_at_k_curve.json",
    "cli": "python3 tools/pass_at_k_curve_svg.py tools/pass_at_k_example.json --out runs/pass-at-k-curve/pass_at_k_curve.svg --html-out runs/pass-at-k-curve/pass_at_k_curve.html --summary-out runs/pass-at-k-curve/pass_at_k_curve.json",
    "title": "Eval pass@k binomial curve (synthetic)",
    "summary": {
      "n_problems": 3,
      "total_trials": 12,
      "mean_pass_at_1": 63.8889,
      "max_k": 6
    },
    "curve": [
      {
        "k": 1,
        "mean": 63.8889,
        "contributors": 3
      },
      {
        "k": 2,
        "mean": 97.7778,
        "contributors": 3
      },
      {
        "k": 3,
        "mean": 100.0,
        "contributors": 2
      },
      {
        "k": 4,
        "mean": 100.0,
        "contributors": 2
      },
      {
        "k": 5,
        "mean": 100.0,
        "contributors": 1
      },
      {
        "k": 6,
        "mean": 100.0,
        "contributors": 1
      }
    ],
    "problems": [
      {
        "name": "arithmetic",
        "n_trials": 4,
        "n_correct": 3,
        "pass_at_1": 75.0,
        "curve": {
          "1": 75.0,
          "2": 100.0,
          "3": 100.0,
          "4": 100.0
        }
      },
      {
        "name": "sorting",
        "n_trials": 6,
        "n_correct": 4,
        "pass_at_1": 66.6667,
        "curve": {
          "1": 66.6667,
          "2": 93.3333,
          "3": 100.0,
          "4": 100.0,
          "5": 100.0,
          "6": 100.0
        }
      },
      {
        "name": "regex",
        "n_trials": 2,
        "n_correct": 1,
        "pass_at_1": 50.0,
        "curve": {
          "1": 50.0,
          "2": 100.0
        }
      }
    ],
    "caveat": "Small synthetic fixture (n=2..6 trials per problem). Use the sample-size simulator slider below to inspect how Wilson 95% confidence bands narrow at realistic eval budgets."
  },
  "pareto": {
    "provenance": "synthetic",
    "provenance_label": "SYNTHETIC \u00b7 N = 8 agent configs",
    "source": "runs/agent-eval-pareto-frontier/result.json",
    "cli": "python3 tools/agent_eval_pareto_frontier.py tools/agent_eval_pareto_frontier_example.json --min-pass 0.50 --json",
    "benchmark": "agent-eval-cost-accuracy-pareto",
    "census": {
      "n_configs": 8,
      "n_dominated": 2,
      "n_frontier": 6
    },
    "thresholds": {
      "min_pass": 0.5
    },
    "verdict": "PASS",
    "best_frontier_pass": 0.91,
    "svg_sha256": "2d45751d49cf93b7858379722d1a28a75ceb58a458c296731039e96a921b3eea",
    "configs": [
      {
        "cost": 1.6,
        "dominated_by": [],
        "id": "agent-base",
        "on_frontier": true,
        "pass_rate": 0.78,
        "tokens": 4800
      },
      {
        "cost": 3.6,
        "dominated_by": [
          "agent-pro",
          "agent-twin"
        ],
        "id": "agent-bloated",
        "on_frontier": false,
        "pass_rate": 0.8,
        "tokens": 14400
      },
      {
        "cost": 5.2,
        "dominated_by": [
          "agent-base",
          "agent-bloated",
          "agent-max",
          "agent-pro",
          "agent-twin"
        ],
        "id": "agent-heavy-low",
        "on_frontier": false,
        "pass_rate": 0.7,
        "tokens": 21000
      },
      {
        "cost": 0.85,
        "dominated_by": [],
        "id": "agent-lite",
        "on_frontier": true,
        "pass_rate": 0.66,
        "tokens": 2400
      },
      {
        "cost": 4.8,
        "dominated_by": [],
        "id": "agent-max",
        "on_frontier": true,
        "pass_rate": 0.91,
        "tokens": 19200
      },
      {
        "cost": 0.4,
        "dominated_by": [],
        "id": "agent-mini",
        "on_frontier": true,
        "pass_rate": 0.62,
        "tokens": 1200
      },
      {
        "cost": 2.4,
        "dominated_by": [],
        "id": "agent-pro",
        "on_frontier": true,
        "pass_rate": 0.86,
        "tokens": 9600
      },
      {
        "cost": 2.4,
        "dominated_by": [],
        "id": "agent-twin",
        "on_frontier": true,
        "pass_rate": 0.86,
        "tokens": 9600
      }
    ],
    "frontier": [
      {
        "cost": 0.4,
        "id": "agent-mini",
        "pass_rate": 0.62
      },
      {
        "cost": 0.85,
        "id": "agent-lite",
        "pass_rate": 0.66
      },
      {
        "cost": 1.6,
        "id": "agent-base",
        "pass_rate": 0.78
      },
      {
        "cost": 2.4,
        "id": "agent-pro",
        "pass_rate": 0.86
      },
      {
        "cost": 2.4,
        "id": "agent-twin",
        "pass_rate": 0.86
      },
      {
        "cost": 4.8,
        "id": "agent-max",
        "pass_rate": 0.91
      }
    ],
    "caveat": "Tie law preserved: agent-pro and agent-twin share ($2.40, 86%) so neither dominates the other and both remain on the Pareto frontier."
  },
  "calibration": {
    "provenance": "synthetic",
    "provenance_label": "SYNTHETIC \u00b7 N = 240 items (or N = 48 IoU records)",
    "source": "tools/calibration_abstention_explorer.py + runs/grounding-iou-calibration/curve.html",
    "cli": "python3 tools/calibration_abstention_explorer.py --out runs/calibration-abstention",
    "cli_giou": "python3 tools/grounding_iou_calibration_curve_html.py tools/grounding_iou_calibration_curve_example.json --iou-threshold 0.50 --max-ece 0.05",
    "n_items": 240,
    "n_bins": 10,
    "blind_confidence": 0.9,
    "levels": [
      {
        "level": 0,
        "p": 0.05,
        "n": 24,
        "correct": 1
      },
      {
        "level": 1,
        "p": 0.15,
        "n": 24,
        "correct": 4
      },
      {
        "level": 2,
        "p": 0.25,
        "n": 24,
        "correct": 6
      },
      {
        "level": 3,
        "p": 0.35,
        "n": 24,
        "correct": 8
      },
      {
        "level": 4,
        "p": 0.45,
        "n": 24,
        "correct": 11
      },
      {
        "level": 5,
        "p": 0.55,
        "n": 24,
        "correct": 13
      },
      {
        "level": 6,
        "p": 0.65,
        "n": 24,
        "correct": 16
      },
      {
        "level": 7,
        "p": 0.75,
        "n": 24,
        "correct": 18
      },
      {
        "level": 8,
        "p": 0.85,
        "n": 24,
        "correct": 20
      },
      {
        "level": 9,
        "p": 0.95,
        "n": 24,
        "correct": 23
      }
    ],
    "systems": [
      {
        "id": "calibrated",
        "label": "Calibrated",
        "formula": "conf = p",
        "n": 240,
        "description": "Confidence matches true level probability p_k = (k + 0.5) / 10."
      },
      {
        "id": "overconfident",
        "label": "Overconfident",
        "formula": "conf = 0.5 + 0.5 \u00d7 p",
        "n": 240,
        "description": "Rank-preserving linear squeeze: same risk-coverage ordering, inflated ECE (0.2500)."
      },
      {
        "id": "blind",
        "label": "Confidence-blind",
        "formula": "conf = 0.90 (constant)",
        "n": 240,
        "description": "Flat 0.90 confidence yields all-or-nothing abstention and ECE 0.4000."
      },
      {
        "id": "grounding_iou",
        "label": "Grounding IoU (N=48)",
        "formula": "IoU \u2265 0.5000 \u00b7 max-ECE \u2264 0.0500",
        "n": 48,
        "description": "Bin-level grounding fixture from runs/grounding-iou-calibration/curve.html: 12 records at conf 0.95 score 0/12 correct (raw ECE 0.5479 FAIL).",
        "bins": [
          {
            "bin": 0,
            "range": "0.0000\u20130.1000",
            "n": 0,
            "correct": 0,
            "mean_confidence": 0.0,
            "accuracy": 0.0,
            "weight": 0.0,
            "gap": 0.0
          },
          {
            "bin": 1,
            "range": "0.1000\u20130.2000",
            "n": 0,
            "correct": 0,
            "mean_confidence": 0.0,
            "accuracy": 0.0,
            "weight": 0.0,
            "gap": 0.0
          },
          {
            "bin": 2,
            "range": "0.2000\u20130.3000",
            "n": 10,
            "correct": 10,
            "mean_confidence": 0.25,
            "accuracy": 1.0,
            "weight": 0.2083,
            "gap": 0.75
          },
          {
            "bin": 3,
            "range": "0.3000\u20130.4000",
            "n": 0,
            "correct": 0,
            "mean_confidence": 0.0,
            "accuracy": 0.0,
            "weight": 0.0,
            "gap": 0.0
          },
          {
            "bin": 4,
            "range": "0.4000\u20130.5000",
            "n": 0,
            "correct": 0,
            "mean_confidence": 0.0,
            "accuracy": 0.0,
            "weight": 0.0,
            "gap": 0.0
          },
          {
            "bin": 5,
            "range": "0.5000\u20130.6000",
            "n": 10,
            "correct": 10,
            "mean_confidence": 0.5,
            "accuracy": 1.0,
            "weight": 0.2083,
            "gap": 0.5
          },
          {
            "bin": 6,
            "range": "0.6000\u20130.7000",
            "n": 0,
            "correct": 0,
            "mean_confidence": 0.0,
            "accuracy": 0.0,
            "weight": 0.0,
            "gap": 0.0
          },
          {
            "bin": 7,
            "range": "0.7000\u20130.8000",
            "n": 0,
            "correct": 0,
            "mean_confidence": 0.0,
            "accuracy": 0.0,
            "weight": 0.0,
            "gap": 0.0
          },
          {
            "bin": 8,
            "range": "0.8000\u20130.9000",
            "n": 16,
            "correct": 16,
            "mean_confidence": 0.85,
            "accuracy": 1.0,
            "weight": 0.3333,
            "gap": 0.15
          },
          {
            "bin": 9,
            "range": "0.9000\u20131.0000",
            "n": 12,
            "correct": 0,
            "mean_confidence": 0.95,
            "accuracy": 0.0,
            "weight": 0.25,
            "gap": 0.95
          }
        ],
        "iou_threshold": 0.5,
        "max_ece": 0.05
      }
    ],
    "caveat": "Both corpora are disclosed synthetic fixtures, not live model outputs. Calibrated and overconfident share identical risk-coverage rankings because linear scaling is monotone."
  },
  "rag_failure": {
    "provenance": "synthetic",
    "provenance_label": "SYNTHETIC \u00b7 N = 12 RAG configs \u00b7 N = 88 failure records",
    "source": "runs/rag-chunk-overlap-recall/curve.html + runs/failure-taxonomy-treemap/failure_taxonomy_treemap.json",
    "cli_rag": "python3 tools/rag_chunk_overlap_recall_curve_html.py --csv tools/rag_chunk_overlap_recall_curve_example.csv --top-k 5 --min-recall 0.80",
    "cli_treemap": "python3 tools/failure_taxonomy_treemap_svg.py tools/failure_taxonomy_example.json --out runs/failure-taxonomy-treemap/failure_taxonomy_treemap.svg --summary-out runs/failure-taxonomy-treemap/failure_taxonomy_treemap.json",
    "rag": {
      "top_k": 5,
      "default_min_recall": 0.8,
      "n_configs": 12,
      "findings": [
        "zero_overlap"
      ],
      "configs": [
        {
          "chunk_size": 256,
          "overlap": 0,
          "recall_at_k": 0.62,
          "token_cost": 768,
          "recall_per_1k": 0.8073
        },
        {
          "chunk_size": 256,
          "overlap": 32,
          "recall_at_k": 0.71,
          "token_cost": 896,
          "recall_per_1k": 0.7924
        },
        {
          "chunk_size": 256,
          "overlap": 64,
          "recall_at_k": 0.74,
          "token_cost": 960,
          "recall_per_1k": 0.7708
        },
        {
          "chunk_size": 256,
          "overlap": 128,
          "recall_at_k": 0.69,
          "token_cost": 1024,
          "recall_per_1k": 0.6738
        },
        {
          "chunk_size": 512,
          "overlap": 0,
          "recall_at_k": 0.7,
          "token_cost": 1408,
          "recall_per_1k": 0.4972
        },
        {
          "chunk_size": 512,
          "overlap": 32,
          "recall_at_k": 0.81,
          "token_cost": 1600,
          "recall_per_1k": 0.5063
        },
        {
          "chunk_size": 512,
          "overlap": 64,
          "recall_at_k": 0.86,
          "token_cost": 1664,
          "recall_per_1k": 0.5168
        },
        {
          "chunk_size": 512,
          "overlap": 128,
          "recall_at_k": 0.83,
          "token_cost": 1728,
          "recall_per_1k": 0.4803
        },
        {
          "chunk_size": 1024,
          "overlap": 0,
          "recall_at_k": 0.74,
          "token_cost": 2560,
          "recall_per_1k": 0.2891
        },
        {
          "chunk_size": 1024,
          "overlap": 32,
          "recall_at_k": 0.83,
          "token_cost": 2816,
          "recall_per_1k": 0.2947
        },
        {
          "chunk_size": 1024,
          "overlap": 64,
          "recall_at_k": 0.85,
          "token_cost": 2880,
          "recall_per_1k": 0.2951
        },
        {
          "chunk_size": 1024,
          "overlap": 128,
          "recall_at_k": 0.8,
          "token_cost": 2944,
          "recall_per_1k": 0.2717
        }
      ]
    },
    "failures": {
      "title": "Eval failure taxonomy (synthetic)",
      "total": 88,
      "n_categories": 6,
      "top_name": "hallucination",
      "top_pct": 38.6364,
      "categories": [
        {
          "name": "hallucination",
          "count": 34,
          "pct": 38.6364,
          "mitigation": "Enforce citation-entailment grading, abstention thresholds, and retrieval grounding checks."
        },
        {
          "name": "tool_misuse",
          "count": 21,
          "pct": 23.8636,
          "mitigation": "Tighten JSON schema validation, add strict tool-name allowlists, and test negative controls."
        },
        {
          "name": "timeout",
          "count": 14,
          "pct": 15.9091,
          "mitigation": "Split TTFT queue wait vs generation latency; tune concurrency caps and failover probes."
        },
        {
          "name": "refusal",
          "count": 9,
          "pct": 10.2273,
          "mitigation": "Audit benign hard-negatives and quoted-refusal canaries to separate safety blocks from drift."
        },
        {
          "name": "formatting",
          "count": 7,
          "pct": 7.9545,
          "mitigation": "Use constrained decoding or strict parser retry gates instead of regex fallbacks."
        },
        {
          "name": "other",
          "count": 3,
          "pct": 3.4091,
          "mitigation": "Route uncategorized failures into triage queues for taxonomy expansion."
        }
      ]
    },
    "caveat": "Zero-overlap chunking (0 tokens) triggers the advisory finding zero_overlap in the source tool; failure counts are a synthetic taxonomy fixture totaling 88 records."
  }
};
