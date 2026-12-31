/* Static offline data bundle for site/inference-economics-lab.html (PF-14 / W33-2).
 * Derived read-only from 8 committed runs/ JSON artifacts. Zero network calls.
 */
window.INFERENCE_ECONOMICS_LAB_DATA = {
  "schema": "l3-portfolio/inference-economics-lab-data/v1",
  "provenance": "mixed_synthetic_and_matrix_diff",
  "sources": [
    {
      "path": "runs/latency-cost-scatter/results.json",
      "schema": "l3-portfolio/latency-cost-scatter/v1",
      "provenance": "synthetic",
      "n_primary": 20
    },
    {
      "path": "runs/latency-throughput-frontier-card/results.json",
      "schema": "l3-portfolio/latency-throughput-frontier-card/v1",
      "provenance": "synthetic",
      "n_primary": 15
    },
    {
      "path": "runs/latency-sla-percentile-card/card.json",
      "schema": "l3-portfolio/latency-sla-percentile-card/v1",
      "provenance": "synthetic",
      "n_primary": 9
    },
    {
      "path": "runs/context-cache-explorer/results.json",
      "schema": "l3-portfolio/context-cache-explorer/v1",
      "provenance": "synthetic",
      "n_primary": 20
    },
    {
      "path": "runs/eval-cost-savings-card/results.json",
      "schema": "l3-portfolio/eval-cost-savings-card/v1",
      "provenance": "synthetic",
      "n_primary": 5
    },
    {
      "path": "runs/oss-benchmark-diff/diff-table.json",
      "schema": "l3-portfolio/oss-benchmark-diff-export/v1",
      "provenance": "matrix_diff",
      "n_primary": 16
    },
    {
      "path": "runs/eval-failure-cluster-browser/results.json",
      "schema": "l3-portfolio/eval-failure-cluster-browser/v1",
      "provenance": "synthetic",
      "n_primary": 9
    },
    {
      "path": "runs/eval-failure-trend-explorer/results.json",
      "schema": "l3-portfolio/eval-failure-trend-explorer/v1",
      "provenance": "synthetic",
      "n_primary": 12
    }
  ],
  "latency_cost_scatter": {
    "schema": "l3-portfolio/latency-cost-scatter/v1",
    "synthetic": true,
    "axes": {
      "x": "throughput_tok_per_s (linear)",
      "y": "cost_usd_per_mtok (log10)",
      "size": "accuracy_pct (radius, monotone)",
      "colour": "efficiency frontier membership (3-objective dominance)"
    },
    "tiers": [
      "frontier",
      "mid",
      "open",
      "edge"
    ],
    "models": [
      {
        "name": "reasoning-slow",
        "tier": "frontier",
        "throughput_tok_per_s": 24.0,
        "cost_usd_per_mtok": 22.0,
        "accuracy_pct": 93.0,
        "acc_per_usd": 4.2273,
        "frontier": true
      },
      {
        "name": "frontier-xl",
        "tier": "frontier",
        "throughput_tok_per_s": 42.0,
        "cost_usd_per_mtok": 18.0,
        "accuracy_pct": 91.5,
        "acc_per_usd": 5.0833,
        "frontier": true
      },
      {
        "name": "frontier-pro",
        "tier": "frontier",
        "throughput_tok_per_s": 58.0,
        "cost_usd_per_mtok": 12.5,
        "accuracy_pct": 89.0,
        "acc_per_usd": 7.12,
        "frontier": false
      },
      {
        "name": "frontier-fast",
        "tier": "frontier",
        "throughput_tok_per_s": 96.0,
        "cost_usd_per_mtok": 5.0,
        "accuracy_pct": 86.5,
        "acc_per_usd": 17.3,
        "frontier": true
      },
      {
        "name": "speculative-xl",
        "tier": "frontier",
        "throughput_tok_per_s": 140.0,
        "cost_usd_per_mtok": 9.0,
        "accuracy_pct": 90.5,
        "acc_per_usd": 10.0556,
        "frontier": true
      },
      {
        "name": "legacy-xl",
        "tier": "frontier",
        "throughput_tok_per_s": 30.0,
        "cost_usd_per_mtok": 25.0,
        "accuracy_pct": 88.0,
        "acc_per_usd": 3.52,
        "frontier": false
      },
      {
        "name": "mid-balanced",
        "tier": "mid",
        "throughput_tok_per_s": 120.0,
        "cost_usd_per_mtok": 2.2,
        "accuracy_pct": 82.0,
        "acc_per_usd": 37.2727,
        "frontier": true
      },
      {
        "name": "mid-cheap",
        "tier": "mid",
        "throughput_tok_per_s": 165.0,
        "cost_usd_per_mtok": 0.9,
        "accuracy_pct": 78.5,
        "acc_per_usd": 87.2222,
        "frontier": false
      },
      {
        "name": "mid-premium",
        "tier": "mid",
        "throughput_tok_per_s": 80.0,
        "cost_usd_per_mtok": 3.4,
        "accuracy_pct": 79.0,
        "acc_per_usd": 23.2353,
        "frontier": false
      },
      {
        "name": "open-dense-32b",
        "tier": "open",
        "throughput_tok_per_s": 88.0,
        "cost_usd_per_mtok": 0.55,
        "accuracy_pct": 80.5,
        "acc_per_usd": 146.3636,
        "frontier": true
      },
      {
        "name": "open-moe-35b-a3b",
        "tier": "open",
        "throughput_tok_per_s": 240.0,
        "cost_usd_per_mtok": 0.35,
        "accuracy_pct": 79.5,
        "acc_per_usd": 227.1429,
        "frontier": true
      },
      {
        "name": "long-ctx-70b",
        "tier": "open",
        "throughput_tok_per_s": 60.0,
        "cost_usd_per_mtok": 1.2,
        "accuracy_pct": 84.0,
        "acc_per_usd": 70.0,
        "frontier": true
      },
      {
        "name": "batch-econ",
        "tier": "open",
        "throughput_tok_per_s": 45.0,
        "cost_usd_per_mtok": 0.12,
        "accuracy_pct": 72.0,
        "acc_per_usd": 600.0,
        "frontier": true
      },
      {
        "name": "distilled-14b",
        "tier": "open",
        "throughput_tok_per_s": 190.0,
        "cost_usd_per_mtok": 0.25,
        "accuracy_pct": 74.0,
        "acc_per_usd": 296.0,
        "frontier": true
      },
      {
        "name": "open-dense-13b",
        "tier": "open",
        "throughput_tok_per_s": 150.0,
        "cost_usd_per_mtok": 0.3,
        "accuracy_pct": 70.0,
        "acc_per_usd": 233.3333,
        "frontier": false
      },
      {
        "name": "small-instruct-8b",
        "tier": "open",
        "throughput_tok_per_s": 310.0,
        "cost_usd_per_mtok": 0.18,
        "accuracy_pct": 71.0,
        "acc_per_usd": 394.4444,
        "frontier": true
      },
      {
        "name": "chat-tuned-7b",
        "tier": "open",
        "throughput_tok_per_s": 210.0,
        "cost_usd_per_mtok": 0.2,
        "accuracy_pct": 68.0,
        "acc_per_usd": 340.0,
        "frontier": false
      },
      {
        "name": "small-instruct-3b",
        "tier": "open",
        "throughput_tok_per_s": 520.0,
        "cost_usd_per_mtok": 0.08,
        "accuracy_pct": 63.5,
        "acc_per_usd": 793.75,
        "frontier": true
      },
      {
        "name": "edge-3b-q4",
        "tier": "edge",
        "throughput_tok_per_s": 400.0,
        "cost_usd_per_mtok": 0.1,
        "accuracy_pct": 55.0,
        "acc_per_usd": 550.0,
        "frontier": false
      },
      {
        "name": "edge-1b",
        "tier": "edge",
        "throughput_tok_per_s": 780.0,
        "cost_usd_per_mtok": 0.04,
        "accuracy_pct": 52.0,
        "acc_per_usd": 1300.0,
        "frontier": true
      }
    ],
    "frontier": [
      "edge-1b",
      "small-instruct-3b",
      "batch-econ",
      "small-instruct-8b",
      "distilled-14b",
      "open-moe-35b-a3b",
      "open-dense-32b",
      "long-ctx-70b",
      "mid-balanced",
      "frontier-fast",
      "speculative-xl",
      "frontier-xl",
      "reasoning-slow"
    ],
    "dominated": [
      "chat-tuned-7b",
      "edge-3b-q4",
      "frontier-pro",
      "legacy-xl",
      "mid-cheap",
      "mid-premium",
      "open-dense-13b"
    ],
    "anchors": {
      "n_models": 20,
      "n_frontier": 13,
      "cheapest": "edge-1b",
      "fastest": "edge-1b",
      "most_accurate": "reasoning-slow",
      "best_acc_per_usd": "edge-1b",
      "cost_spread_x": 625.0,
      "throughput_spread_x": 32.5
    }
  },
  "latency_throughput_frontier": {
    "schema": "l3-portfolio/latency-throughput-frontier-card/v1",
    "csv": "latency_throughput_frontier_card_example.csv",
    "slo_ms": 250.0,
    "n_runs": 15,
    "n_models": 4,
    "models": [
      {
        "model": "frontier-xl",
        "configs": [
          {
            "config": "bs1",
            "latency_ms": 412.0,
            "throughput_tok_s": 96.0,
            "on_frontier": false,
            "within_slo": false
          },
          {
            "config": "bs8",
            "latency_ms": 268.0,
            "throughput_tok_s": 214.0,
            "on_frontier": false,
            "within_slo": false
          },
          {
            "config": "bs32",
            "latency_ms": 251.0,
            "throughput_tok_s": 318.0,
            "on_frontier": true,
            "within_slo": false
          },
          {
            "config": "bs64",
            "latency_ms": 389.0,
            "throughput_tok_s": 352.0,
            "on_frontier": true,
            "within_slo": false
          }
        ],
        "n_configs": 4,
        "n_frontier": 2,
        "n_within_slo": 0,
        "meets_slo": false,
        "slo_config": null,
        "slo_throughput": null,
        "slo_latency_ms": null,
        "headroom_ms": null,
        "tok_per_ms": null,
        "rank": null
      },
      {
        "model": "mid-moe",
        "configs": [
          {
            "config": "bs1",
            "latency_ms": 188.0,
            "throughput_tok_s": 142.0,
            "on_frontier": false,
            "within_slo": true
          },
          {
            "config": "bs8",
            "latency_ms": 141.0,
            "throughput_tok_s": 318.0,
            "on_frontier": true,
            "within_slo": true
          },
          {
            "config": "bs32",
            "latency_ms": 196.0,
            "throughput_tok_s": 441.0,
            "on_frontier": true,
            "within_slo": true
          },
          {
            "config": "bs64",
            "latency_ms": 274.0,
            "throughput_tok_s": 512.0,
            "on_frontier": true,
            "within_slo": false
          }
        ],
        "n_configs": 4,
        "n_frontier": 3,
        "n_within_slo": 3,
        "meets_slo": true,
        "slo_config": "bs32",
        "slo_throughput": 441.0,
        "slo_latency_ms": 196.0,
        "headroom_ms": 54.0,
        "tok_per_ms": 2.25,
        "rank": 1
      },
      {
        "model": "edge-nano",
        "configs": [
          {
            "config": "bs1",
            "latency_ms": 96.0,
            "throughput_tok_s": 58.0,
            "on_frontier": false,
            "within_slo": true
          },
          {
            "config": "bs8",
            "latency_ms": 71.0,
            "throughput_tok_s": 121.0,
            "on_frontier": true,
            "within_slo": true
          },
          {
            "config": "bs32",
            "latency_ms": 84.0,
            "throughput_tok_s": 163.0,
            "on_frontier": true,
            "within_slo": true
          }
        ],
        "n_configs": 3,
        "n_frontier": 2,
        "n_within_slo": 3,
        "meets_slo": true,
        "slo_config": "bs32",
        "slo_throughput": 163.0,
        "slo_latency_ms": 84.0,
        "headroom_ms": 166.0,
        "tok_per_ms": 1.940476,
        "rank": 3
      },
      {
        "model": "open-32b",
        "configs": [
          {
            "config": "bs1",
            "latency_ms": 318.0,
            "throughput_tok_s": 88.0,
            "on_frontier": false,
            "within_slo": false
          },
          {
            "config": "bs8",
            "latency_ms": 205.0,
            "throughput_tok_s": 196.0,
            "on_frontier": false,
            "within_slo": true
          },
          {
            "config": "bs32",
            "latency_ms": 171.0,
            "throughput_tok_s": 287.0,
            "on_frontier": true,
            "within_slo": true
          },
          {
            "config": "bs64",
            "latency_ms": 250.0,
            "throughput_tok_s": 331.0,
            "on_frontier": true,
            "within_slo": true
          }
        ],
        "n_configs": 4,
        "n_frontier": 2,
        "n_within_slo": 3,
        "meets_slo": true,
        "slo_config": "bs64",
        "slo_throughput": 331.0,
        "slo_latency_ms": 250.0,
        "headroom_ms": 0.0,
        "tok_per_ms": 1.324,
        "rank": 2
      }
    ],
    "champion": "mid-moe",
    "findings": [
      "dominated_configs_present",
      "unmet_models_present"
    ]
  },
  "latency_sla": {
    "schema": "l3-portfolio/latency-sla-percentile-card/v1",
    "title": "Eval latency percentile SLA card",
    "source": "tools/latency_sla_percentile_card_example.csv",
    "total_rows": 10,
    "rendered_count": 9,
    "breach_count": 2,
    "verdict": "BREACH",
    "detail": "2 of 9 measured rows exceed their SLA ceiling; worst is chat-completions·p99 110 ms over",
    "endpoints": [
      "chat-completions",
      "embeddings",
      "rerank"
    ],
    "thin_tail": 100,
    "thin_tail_rows": [
      [
        6,
        "embeddings",
        "p99"
      ]
    ],
    "findings": [
      {
        "kind": "duplicate_row",
        "row": 10
      }
    ],
    "worst": {
      "endpoint": "chat-completions",
      "headroom_ms": -110.0,
      "percentile": "p99",
      "row": 3
    },
    "rows": [
      {
        "breach": false,
        "context": {
          "concurrency": 8.0,
          "model": "qwen4-35b-a3b",
          "region": "us-east",
          "run_id": "w133",
          "samples": 1200.0
        },
        "endpoint": "chat-completions",
        "headroom_ms": 188.0,
        "headroom_pct": 31.333333333333332,
        "measured_ms": 412.0,
        "percentile": "p50",
        "percentile_value": 50.0,
        "row": 1,
        "sla_ms": 600.0,
        "thin_tail": false
      },
      {
        "breach": false,
        "context": {
          "concurrency": 8.0,
          "model": "qwen4-35b-a3b",
          "region": "us-east",
          "run_id": "w133",
          "samples": 1200.0
        },
        "endpoint": "chat-completions",
        "headroom_ms": 0.0,
        "headroom_pct": 0.0,
        "measured_ms": 600.0,
        "percentile": "p95",
        "percentile_value": 95.0,
        "row": 2,
        "sla_ms": 600.0,
        "thin_tail": false
      },
      {
        "breach": true,
        "context": {
          "concurrency": 8.0,
          "model": "qwen4-35b-a3b",
          "region": "us-east",
          "run_id": "w133",
          "samples": 1200.0
        },
        "endpoint": "chat-completions",
        "headroom_ms": -110.0,
        "headroom_pct": -6.111111111111111,
        "measured_ms": 1910.0,
        "percentile": "p99",
        "percentile_value": 99.0,
        "row": 3,
        "sla_ms": 1800.0,
        "thin_tail": false
      },
      {
        "breach": false,
        "context": {
          "concurrency": 16.0,
          "model": "bge-m3",
          "region": "us-east",
          "run_id": "w133",
          "samples": 1200.0
        },
        "endpoint": "embeddings",
        "headroom_ms": 61.5,
        "headroom_pct": 41.0,
        "measured_ms": 88.5,
        "percentile": "p50",
        "percentile_value": 50.0,
        "row": 4,
        "sla_ms": 150.0,
        "thin_tail": false
      },
      {
        "breach": false,
        "context": {
          "concurrency": 16.0,
          "model": "bge-m3",
          "region": "us-east",
          "run_id": "w133",
          "samples": 1200.0
        },
        "endpoint": "embeddings",
        "headroom_ms": 10.0,
        "headroom_pct": 6.666666666666667,
        "measured_ms": 140.0,
        "percentile": "p95",
        "percentile_value": 95.0,
        "row": 5,
        "sla_ms": 150.0,
        "thin_tail": false
      },
      {
        "breach": true,
        "context": {
          "concurrency": 16.0,
          "model": "bge-m3",
          "region": "us-east",
          "run_id": "w133",
          "samples": 60.0
        },
        "endpoint": "embeddings",
        "headroom_ms": -40.0,
        "headroom_pct": -20.0,
        "measured_ms": 240.0,
        "percentile": "p99",
        "percentile_value": 99.0,
        "row": 6,
        "sla_ms": 200.0,
        "thin_tail": true
      },
      {
        "breach": false,
        "context": {
          "concurrency": 4.0,
          "model": "bge-reranker",
          "region": "us-east",
          "run_id": "w133",
          "samples": 900.0
        },
        "endpoint": "rerank",
        "headroom_ms": 45.0,
        "headroom_pct": 56.25,
        "measured_ms": 35.0,
        "percentile": "p50",
        "percentile_value": 50.0,
        "row": 7,
        "sla_ms": 80.0,
        "thin_tail": false
      },
      {
        "breach": false,
        "context": {
          "concurrency": 4.0,
          "model": "bge-reranker",
          "region": "us-east",
          "run_id": "w133",
          "samples": 900.0
        },
        "endpoint": "rerank",
        "headroom_ms": 19.0,
        "headroom_pct": 23.75,
        "measured_ms": 61.0,
        "percentile": "p95",
        "percentile_value": 95.0,
        "row": 8,
        "sla_ms": 80.0,
        "thin_tail": false
      },
      {
        "breach": false,
        "context": {
          "concurrency": 4.0,
          "model": "bge-reranker",
          "region": "us-east",
          "run_id": "w133",
          "samples": 900.0
        },
        "endpoint": "rerank",
        "headroom_ms": 0.1,
        "headroom_pct": 0.125,
        "measured_ms": 79.9,
        "percentile": "p99",
        "percentile_value": 99.0,
        "row": 9,
        "sla_ms": 80.0,
        "thin_tail": false
      }
    ]
  },
  "context_cache": {
    "schema": "l3-portfolio/context-cache-explorer/v1",
    "nature": "SYNTHETIC disclosed model - reproducible by formula, not a new measurement",
    "workload": {
      "input_tokens_per_prompt": 8000,
      "output_tokens_per_prompt": 500,
      "prompts_per_batch": 1000
    },
    "pricing_usd_per_mtok": {
      "input": 3.0,
      "cache_read": 0.75,
      "output": 15.0
    },
    "ttft_model": {
      "floor_ms": 150.0,
      "prefill_ms": 850.0
    },
    "ttft_formula": "ttft_ms(h) = floor_ms + prefill_ms * (1 - h)",
    "cost_formula": "cost(h) = prompts * ((1-h)*in_tok*P_in + h*in_tok*P_cache + out_tok*P_out) / 1e6",
    "anchors": {
      "cost_usd_at_0": 31.5,
      "cost_usd_at_095": 14.4,
      "cost_saved_usd_at_095": 17.1,
      "cost_saved_pct_at_095": 54.2857,
      "ttft_ms_at_0": 1000.0,
      "ttft_ms_at_095": 192.5,
      "ttft_saved_ms_at_095": 807.5,
      "ttft_saved_pct_at_095": 80.75
    },
    "curve": [
      {
        "i": 0,
        "hit_ratio_pct": 0,
        "hit_ratio": 0.0,
        "cost_usd": 31.5,
        "ttft_ms": 1000.0,
        "cost_saved_usd": 0.0,
        "cost_saved_pct": 0.0,
        "ttft_saved_ms": 0.0,
        "ttft_saved_pct": 0.0
      },
      {
        "i": 1,
        "hit_ratio_pct": 5,
        "hit_ratio": 0.05,
        "cost_usd": 30.6,
        "ttft_ms": 957.5,
        "cost_saved_usd": 0.9,
        "cost_saved_pct": 2.8571,
        "ttft_saved_ms": 42.5,
        "ttft_saved_pct": 4.25
      },
      {
        "i": 2,
        "hit_ratio_pct": 10,
        "hit_ratio": 0.1,
        "cost_usd": 29.7,
        "ttft_ms": 915.0,
        "cost_saved_usd": 1.8,
        "cost_saved_pct": 5.7143,
        "ttft_saved_ms": 85.0,
        "ttft_saved_pct": 8.5
      },
      {
        "i": 3,
        "hit_ratio_pct": 15,
        "hit_ratio": 0.15,
        "cost_usd": 28.8,
        "ttft_ms": 872.5,
        "cost_saved_usd": 2.7,
        "cost_saved_pct": 8.5714,
        "ttft_saved_ms": 127.5,
        "ttft_saved_pct": 12.75
      },
      {
        "i": 4,
        "hit_ratio_pct": 20,
        "hit_ratio": 0.2,
        "cost_usd": 27.9,
        "ttft_ms": 830.0,
        "cost_saved_usd": 3.6,
        "cost_saved_pct": 11.4286,
        "ttft_saved_ms": 170.0,
        "ttft_saved_pct": 17.0
      },
      {
        "i": 5,
        "hit_ratio_pct": 25,
        "hit_ratio": 0.25,
        "cost_usd": 27.0,
        "ttft_ms": 787.5,
        "cost_saved_usd": 4.5,
        "cost_saved_pct": 14.2857,
        "ttft_saved_ms": 212.5,
        "ttft_saved_pct": 21.25
      },
      {
        "i": 6,
        "hit_ratio_pct": 30,
        "hit_ratio": 0.3,
        "cost_usd": 26.1,
        "ttft_ms": 745.0,
        "cost_saved_usd": 5.4,
        "cost_saved_pct": 17.1429,
        "ttft_saved_ms": 255.0,
        "ttft_saved_pct": 25.5
      },
      {
        "i": 7,
        "hit_ratio_pct": 35,
        "hit_ratio": 0.35,
        "cost_usd": 25.2,
        "ttft_ms": 702.5,
        "cost_saved_usd": 6.3,
        "cost_saved_pct": 20.0,
        "ttft_saved_ms": 297.5,
        "ttft_saved_pct": 29.75
      },
      {
        "i": 8,
        "hit_ratio_pct": 40,
        "hit_ratio": 0.4,
        "cost_usd": 24.3,
        "ttft_ms": 660.0,
        "cost_saved_usd": 7.2,
        "cost_saved_pct": 22.8571,
        "ttft_saved_ms": 340.0,
        "ttft_saved_pct": 34.0
      },
      {
        "i": 9,
        "hit_ratio_pct": 45,
        "hit_ratio": 0.45,
        "cost_usd": 23.4,
        "ttft_ms": 617.5,
        "cost_saved_usd": 8.1,
        "cost_saved_pct": 25.7143,
        "ttft_saved_ms": 382.5,
        "ttft_saved_pct": 38.25
      },
      {
        "i": 10,
        "hit_ratio_pct": 50,
        "hit_ratio": 0.5,
        "cost_usd": 22.5,
        "ttft_ms": 575.0,
        "cost_saved_usd": 9.0,
        "cost_saved_pct": 28.5714,
        "ttft_saved_ms": 425.0,
        "ttft_saved_pct": 42.5
      },
      {
        "i": 11,
        "hit_ratio_pct": 55,
        "hit_ratio": 0.55,
        "cost_usd": 21.6,
        "ttft_ms": 532.5,
        "cost_saved_usd": 9.9,
        "cost_saved_pct": 31.4286,
        "ttft_saved_ms": 467.5,
        "ttft_saved_pct": 46.75
      },
      {
        "i": 12,
        "hit_ratio_pct": 60,
        "hit_ratio": 0.6,
        "cost_usd": 20.7,
        "ttft_ms": 490.0,
        "cost_saved_usd": 10.8,
        "cost_saved_pct": 34.2857,
        "ttft_saved_ms": 510.0,
        "ttft_saved_pct": 51.0
      },
      {
        "i": 13,
        "hit_ratio_pct": 65,
        "hit_ratio": 0.65,
        "cost_usd": 19.8,
        "ttft_ms": 447.5,
        "cost_saved_usd": 11.7,
        "cost_saved_pct": 37.1429,
        "ttft_saved_ms": 552.5,
        "ttft_saved_pct": 55.25
      },
      {
        "i": 14,
        "hit_ratio_pct": 70,
        "hit_ratio": 0.7,
        "cost_usd": 18.9,
        "ttft_ms": 405.0,
        "cost_saved_usd": 12.6,
        "cost_saved_pct": 40.0,
        "ttft_saved_ms": 595.0,
        "ttft_saved_pct": 59.5
      },
      {
        "i": 15,
        "hit_ratio_pct": 75,
        "hit_ratio": 0.75,
        "cost_usd": 18.0,
        "ttft_ms": 362.5,
        "cost_saved_usd": 13.5,
        "cost_saved_pct": 42.8571,
        "ttft_saved_ms": 637.5,
        "ttft_saved_pct": 63.75
      },
      {
        "i": 16,
        "hit_ratio_pct": 80,
        "hit_ratio": 0.8,
        "cost_usd": 17.1,
        "ttft_ms": 320.0,
        "cost_saved_usd": 14.4,
        "cost_saved_pct": 45.7143,
        "ttft_saved_ms": 680.0,
        "ttft_saved_pct": 68.0
      },
      {
        "i": 17,
        "hit_ratio_pct": 85,
        "hit_ratio": 0.85,
        "cost_usd": 16.2,
        "ttft_ms": 277.5,
        "cost_saved_usd": 15.3,
        "cost_saved_pct": 48.5714,
        "ttft_saved_ms": 722.5,
        "ttft_saved_pct": 72.25
      },
      {
        "i": 18,
        "hit_ratio_pct": 90,
        "hit_ratio": 0.9,
        "cost_usd": 15.3,
        "ttft_ms": 235.0,
        "cost_saved_usd": 16.2,
        "cost_saved_pct": 51.4286,
        "ttft_saved_ms": 765.0,
        "ttft_saved_pct": 76.5
      },
      {
        "i": 19,
        "hit_ratio_pct": 95,
        "hit_ratio": 0.95,
        "cost_usd": 14.4,
        "ttft_ms": 192.5,
        "cost_saved_usd": 17.1,
        "cost_saved_pct": 54.2857,
        "ttft_saved_ms": 807.5,
        "ttft_saved_pct": 80.75
      }
    ]
  },
  "cost_savings": {
    "schema": "l3-portfolio/eval-cost-savings-card/v1",
    "title": "Eval-cost savings: prompt cache vs model routing (1000 synthetic tasks)",
    "workload": {
      "input_tokens_per_task": 1200,
      "output_tokens_per_task": 300,
      "tasks": 1000
    },
    "pricing": {
      "input_usd_per_1m": 1.6,
      "output_usd_per_1m": 3.2
    },
    "totals": {
      "baseline_cost_usd": 2.88,
      "baseline_cost_usd_raw": 2.88,
      "input_tokens": 1200000,
      "output_tokens": 300000
    },
    "composition_order": [
      "cache",
      "route"
    ],
    "best_strategy": "cache-then-route",
    "savings_rank": [
      "cache-then-route",
      "route-cheap-70",
      "prompt-cache-60",
      "baseline",
      "no-lever"
    ],
    "cards": [
      {
        "accuracy_delta_pct": null,
        "blended_input_usd_per_1m": 1.6,
        "blended_input_usd_per_1m_raw": 1.5999999999999999,
        "cache_hit_pct": 0.0,
        "cached_input_usd_ratio": 1.0,
        "cost_usd": 2.88,
        "cost_usd_raw": 2.88,
        "degenerate": false,
        "doc_index": 0,
        "input_tokens": 1200000,
        "is_baseline": true,
        "name": "baseline",
        "output_tokens": 300000,
        "per_task_usd": 0.0029,
        "per_task_usd_raw": 0.0028799999999999997,
        "route_hit_pct": 0.0,
        "routed_input_usd_ratio": 1.0,
        "routed_output_usd_ratio": 1.0,
        "savings_pct": 0.0,
        "savings_pct_raw": 0.0,
        "savings_usd": 0.0,
        "savings_usd_raw": 0.0,
        "verdict": ""
      },
      {
        "accuracy_delta_pct": null,
        "blended_input_usd_per_1m": 0.88,
        "blended_input_usd_per_1m_raw": 0.88,
        "cache_hit_pct": 60.0,
        "cached_input_usd_ratio": 0.25,
        "cost_usd": 2.02,
        "cost_usd_raw": 2.016,
        "degenerate": false,
        "doc_index": 1,
        "input_tokens": 1200000,
        "is_baseline": false,
        "name": "prompt-cache-60",
        "output_tokens": 300000,
        "per_task_usd": 0.002,
        "per_task_usd_raw": 0.002016,
        "route_hit_pct": 0.0,
        "routed_input_usd_ratio": 1.0,
        "routed_output_usd_ratio": 1.0,
        "savings_pct": 30.0,
        "savings_pct_raw": 30.0,
        "savings_usd": 0.86,
        "savings_usd_raw": 0.8639999999999999,
        "verdict": ""
      },
      {
        "accuracy_delta_pct": -1.2,
        "blended_input_usd_per_1m": 0.928,
        "blended_input_usd_per_1m_raw": 0.9280000000000002,
        "cache_hit_pct": 0.0,
        "cached_input_usd_ratio": 1.0,
        "cost_usd": 1.74,
        "cost_usd_raw": 1.7376,
        "degenerate": false,
        "doc_index": 2,
        "input_tokens": 1200000,
        "is_baseline": false,
        "name": "route-cheap-70",
        "output_tokens": 300000,
        "per_task_usd": 0.0017,
        "per_task_usd_raw": 0.0017376,
        "route_hit_pct": 70.0,
        "routed_input_usd_ratio": 0.4,
        "routed_output_usd_ratio": 0.5,
        "savings_pct": 39.7,
        "savings_pct_raw": 39.666666666666664,
        "savings_usd": 1.14,
        "savings_usd_raw": 1.1423999999999999,
        "verdict": ""
      },
      {
        "accuracy_delta_pct": -1.2,
        "blended_input_usd_per_1m": 0.5104,
        "blended_input_usd_per_1m_raw": 0.5104000000000001,
        "cache_hit_pct": 60.0,
        "cached_input_usd_ratio": 0.25,
        "cost_usd": 1.24,
        "cost_usd_raw": 1.2364800000000002,
        "degenerate": false,
        "doc_index": 3,
        "input_tokens": 1200000,
        "is_baseline": false,
        "name": "cache-then-route",
        "output_tokens": 300000,
        "per_task_usd": 0.0012,
        "per_task_usd_raw": 0.0012364800000000003,
        "route_hit_pct": 70.0,
        "routed_input_usd_ratio": 0.4,
        "routed_output_usd_ratio": 0.5,
        "savings_pct": 57.1,
        "savings_pct_raw": 57.066666666666656,
        "savings_usd": 1.64,
        "savings_usd_raw": 1.6435199999999996,
        "verdict": "BEST"
      },
      {
        "accuracy_delta_pct": null,
        "blended_input_usd_per_1m": 1.6,
        "blended_input_usd_per_1m_raw": 1.5999999999999999,
        "cache_hit_pct": 0.0,
        "cached_input_usd_ratio": 1.0,
        "cost_usd": 2.88,
        "cost_usd_raw": 2.88,
        "degenerate": true,
        "doc_index": 4,
        "input_tokens": 1200000,
        "is_baseline": false,
        "name": "no-lever",
        "output_tokens": 300000,
        "per_task_usd": 0.0029,
        "per_task_usd_raw": 0.0028799999999999997,
        "route_hit_pct": 0.0,
        "routed_input_usd_ratio": 1.0,
        "routed_output_usd_ratio": 1.0,
        "savings_pct": 0.0,
        "savings_pct_raw": 0.0,
        "savings_usd": 0.0,
        "savings_usd_raw": 0.0,
        "verdict": ""
      }
    ]
  },
  "oss_diff": {
    "schema": "l3-portfolio/oss-benchmark-diff-export/v1",
    "columns": [
      "baseline_label",
      "candidate_label",
      "tool",
      "key",
      "label",
      "baseline_value",
      "candidate_value",
      "delta",
      "status"
    ],
    "rows": [
      {
        "baseline_label": "wave-440 matrix",
        "candidate_label": "wave-441 matrix",
        "tool": "agent-zombie-trace",
        "key": "pytest_passed",
        "label": "pytest tests passed",
        "baseline_value": 81,
        "candidate_value": 93,
        "delta": 12,
        "status": "improved"
      },
      {
        "baseline_label": "wave-440 matrix",
        "candidate_label": "wave-441 matrix",
        "tool": "h3-video-eval",
        "key": "pytest_passed",
        "label": "pytest tests passed",
        "baseline_value": 32,
        "candidate_value": 72,
        "delta": 40,
        "status": "improved"
      },
      {
        "baseline_label": "wave-440 matrix",
        "candidate_label": "wave-441 matrix",
        "tool": "jepa-occlusion-probe",
        "key": "pytest_passed",
        "label": "pytest tests passed",
        "baseline_value": 46,
        "candidate_value": 79,
        "delta": 33,
        "status": "improved"
      },
      {
        "baseline_label": "wave-440 matrix",
        "candidate_label": "wave-441 matrix",
        "tool": "judge-drift-check",
        "key": "pytest_passed",
        "label": "pytest tests passed",
        "baseline_value": 63,
        "candidate_value": 91,
        "delta": 28,
        "status": "improved"
      },
      {
        "baseline_label": "wave-440 matrix",
        "candidate_label": "wave-441 matrix",
        "tool": "kv-slo-bench",
        "key": "pytest_passed",
        "label": "pytest tests passed",
        "baseline_value": 41,
        "candidate_value": 51,
        "delta": 10,
        "status": "improved"
      },
      {
        "baseline_label": "wave-440 matrix",
        "candidate_label": "wave-441 matrix",
        "tool": "agent-zombie-trace",
        "key": "pytest_failed",
        "label": "pytest tests failed",
        "baseline_value": 0,
        "candidate_value": 0,
        "delta": 0,
        "status": "tie"
      },
      {
        "baseline_label": "wave-440 matrix",
        "candidate_label": "wave-441 matrix",
        "tool": "cua-ruler-bench",
        "key": "pytest_failed",
        "label": "pytest tests failed",
        "baseline_value": 0,
        "candidate_value": 0,
        "delta": 0,
        "status": "tie"
      },
      {
        "baseline_label": "wave-440 matrix",
        "candidate_label": "wave-441 matrix",
        "tool": "cua-ruler-bench",
        "key": "pytest_passed",
        "label": "pytest tests passed",
        "baseline_value": 51,
        "candidate_value": 51,
        "delta": 0,
        "status": "tie"
      },
      {
        "baseline_label": "wave-440 matrix",
        "candidate_label": "wave-441 matrix",
        "tool": "h3-video-eval",
        "key": "pytest_failed",
        "label": "pytest tests failed",
        "baseline_value": 0,
        "candidate_value": 0,
        "delta": 0,
        "status": "tie"
      },
      {
        "baseline_label": "wave-440 matrix",
        "candidate_label": "wave-441 matrix",
        "tool": "jepa-occlusion-probe",
        "key": "pytest_failed",
        "label": "pytest tests failed",
        "baseline_value": 0,
        "candidate_value": 0,
        "delta": 0,
        "status": "tie"
      },
      {
        "baseline_label": "wave-440 matrix",
        "candidate_label": "wave-441 matrix",
        "tool": "judge-drift-check",
        "key": "pytest_failed",
        "label": "pytest tests failed",
        "baseline_value": 0,
        "candidate_value": 0,
        "delta": 0,
        "status": "tie"
      },
      {
        "baseline_label": "wave-440 matrix",
        "candidate_label": "wave-441 matrix",
        "tool": "kv-slo-bench",
        "key": "pytest_failed",
        "label": "pytest tests failed",
        "baseline_value": 0,
        "candidate_value": 0,
        "delta": 0,
        "status": "tie"
      },
      {
        "baseline_label": "wave-440 matrix",
        "candidate_label": "wave-441 matrix",
        "tool": "mcp-firewall-scan",
        "key": "pytest_failed",
        "label": "pytest tests failed",
        "baseline_value": 0,
        "candidate_value": 0,
        "delta": 0,
        "status": "tie"
      },
      {
        "baseline_label": "wave-440 matrix",
        "candidate_label": "wave-441 matrix",
        "tool": "mcp-firewall-scan",
        "key": "pytest_passed",
        "label": "pytest tests passed",
        "baseline_value": 23,
        "candidate_value": 23,
        "delta": 0,
        "status": "tie"
      },
      {
        "baseline_label": "wave-440 matrix",
        "candidate_label": "wave-441 matrix",
        "tool": "rag-injection-fuzz",
        "key": "pytest_failed",
        "label": "pytest tests failed",
        "baseline_value": 0,
        "candidate_value": 0,
        "delta": 0,
        "status": "tie"
      },
      {
        "baseline_label": "wave-440 matrix",
        "candidate_label": "wave-441 matrix",
        "tool": "rag-injection-fuzz",
        "key": "pytest_passed",
        "label": "pytest tests passed",
        "baseline_value": 60,
        "candidate_value": 60,
        "delta": 0,
        "status": "tie"
      }
    ]
  },
  "failure_clusters": {
    "schema": "l3-portfolio/eval-failure-cluster-browser/v1",
    "title": "Grounding Failure Explorer <demo & drilldown>",
    "version": "1.0.0",
    "mode": "explicit",
    "n_records": 9,
    "clusters": [
      {
        "failure_class": "hallucinated_total",
        "count": 3,
        "sev": {
          "high": 1,
          "med": 1,
          "low": 1
        },
        "share_pct": 33.3
      },
      {
        "failure_class": "missed_cue",
        "count": 2,
        "sev": {
          "high": 1,
          "med": 0,
          "low": 1
        },
        "share_pct": 22.2
      },
      {
        "failure_class": "bbox_drift",
        "count": 2,
        "sev": {
          "high": 0,
          "med": 1,
          "low": 1
        },
        "share_pct": 22.2
      },
      {
        "failure_class": "over_confident",
        "count": 2,
        "sev": {
          "high": 1,
          "med": 1,
          "low": 0
        },
        "share_pct": 22.2
      }
    ],
    "severity_census": {
      "high": 3,
      "med": 3,
      "low": 3
    },
    "model_census": {
      "qwen3-vl-7b": 3,
      "glm-5.3-flash": 3,
      "kimi-k3": 3
    }
  },
  "failure_trends": {
    "schema": "l3-portfolio/eval-failure-trend-explorer/v1",
    "title": "Trend <b>& explorer</b>",
    "mode": "explicit",
    "n_records": 12,
    "n_runs": 3,
    "n_classes": 3,
    "runs": [
      "r0",
      "r1",
      "r2"
    ],
    "classes": [
      "hallucinated_total",
      "missed_cue",
      "bbox_drift"
    ],
    "matrix": {
      "hallucinated_total": {
        "r0": 2,
        "r1": 1,
        "r2": 1
      },
      "missed_cue": {
        "r0": 1,
        "r1": 2,
        "r2": 1
      },
      "bbox_drift": {
        "r0": 1,
        "r1": 1,
        "r2": 2
      }
    },
    "deltas": {
      "hallucinated_total": {
        "first": 2,
        "last": 1,
        "delta": -1,
        "verdict": "IMPROVED"
      },
      "missed_cue": {
        "first": 1,
        "last": 1,
        "delta": 0,
        "verdict": "FLAT"
      },
      "bbox_drift": {
        "first": 1,
        "last": 2,
        "delta": 1,
        "verdict": "REGRESSED"
      }
    },
    "run_totals": {
      "r0": 4,
      "r1": 4,
      "r2": 4
    }
  }
};
