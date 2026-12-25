/* Generated read-only from 8 committed runs/ synthetic fixtures
 * (plus raw seed/rubric CSV rows under tools/) for PF-10 / W25-2.
 * Zero network calls, zero secrets, deterministic JSON payload. */
window.RELEASE_GATE_SIM_DATA = {
  "schema": "l3-portfolio/release-gate-sim-data/v1",
  "provenance": "synthetic",
  "provenance_note": "All eight source datasets under runs/ are deterministic offline SYNTHETIC fixtures (shipped as CI smoke examples alongside tools/*.py). No live production credentials, API calls, or customer telemetry are included.",
  "sources": [
    {
      "id": "release_gate",
      "path": "runs/release-readiness-gate/results.json",
      "schema": "l3-portfolio/release-readiness-gate/v1",
      "n_label": "13 checklist items (4 gates)",
      "provenance": "synthetic",
      "tool_cmd": "python3 tools/release_readiness_gate_html.py tools/release_readiness_gate_example.json --json"
    },
    {
      "id": "benchmark_waterfall",
      "path": "runs/benchmark-delta-waterfall/results.json",
      "schema": "l3-portfolio/benchmark-delta-waterfall/v1",
      "n_label": "5 benchmark tasks",
      "provenance": "synthetic",
      "tool_cmd": "python3 tools/benchmark_delta_waterfall_html.py tools/benchmark_delta_waterfall_example.csv --json"
    },
    {
      "id": "seed_variance",
      "path": "runs/seed-variance-boxplot/results.json",
      "schema": "l3-portfolio/csv-seed-variance-boxplot/v1",
      "n_label": "4 models x 5 seeds (N = 20)",
      "provenance": "synthetic",
      "tool_cmd": "python3 tools/csv_seed_variance_boxplot_html.py tools/csv_seed_variance_boxplot_example.csv --json"
    },
    {
      "id": "rubric_sensitivity",
      "path": "runs/rubric-weight-sensitivity/results.json",
      "schema": "l3-portfolio/rubric-weight-sensitivity-slope/v1",
      "n_label": "5 models x 4 criteria (N = 20)",
      "provenance": "synthetic",
      "tool_cmd": "python3 tools/rubric_weight_sensitivity_slope_html.py tools/rubric_weight_sensitivity_example.csv --json"
    },
    {
      "id": "trace_latency",
      "path": "runs/trace-latency-waterfall/trace_latency_waterfall.json",
      "schema": "l3-portfolio/trace-latency-waterfall/v1",
      "n_label": "3 traces (8 spans)",
      "provenance": "synthetic",
      "tool_cmd": "python3 tools/trace_latency_waterfall_svg.py tools/trace_latency_waterfall_example.jsonl --json"
    },
    {
      "id": "cost_breakdown",
      "path": "runs/cost-breakdown-stacked-bar/results.json",
      "schema": "l3-portfolio/cost-breakdown-stacked-bar/v1",
      "n_label": "4 suites x 5 components (16 rows)",
      "provenance": "synthetic",
      "tool_cmd": "python3 tools/cost_breakdown_stacked_bar.py tools/cost_breakdown_stacked_bar_example.csv --json"
    },
    {
      "id": "split_leakage",
      "path": "runs/split-leakage-audit/audit.json",
      "schema": "l3-portfolio/split-leakage-audit-md/v1",
      "n_label": "6 eval / 6 train records",
      "provenance": "synthetic",
      "tool_cmd": "python3 tools/split_leakage_audit_md.py tools/split_leakage_audit_train_example.jsonl tools/split_leakage_audit_eval_example.jsonl --json"
    },
    {
      "id": "contamination_spans",
      "path": "runs/contamination-leak-span-report/result.json",
      "schema": "l3-portfolio/contamination-leak-span-report/v1",
      "n_label": "3 records / 6 pairs",
      "provenance": "synthetic",
      "tool_cmd": "python3 tools/contamination_leak_span_report.py tools/contamination_leak_span_example.jsonl --max-contaminated 2 --json"
    }
  ],
  "release_gate": {
    "schema": "l3-portfolio/release-readiness-gate/v1",
    "title": "Release readiness gate",
    "release": "2026.12.2",
    "as_of": "2026-12-21",
    "verdict": "conditional-go",
    "verdict_word": "CONDITIONAL GO",
    "verdict_reason": "1 blocking item(s) not passing but covered by a signed waiver: no-crit-defects. Extend hypercare.",
    "counts": {
      "gates": 4,
      "items": 13,
      "blocking": 8,
      "advisory": 5,
      "blocking_counted": 8,
      "blocking_pass": 7,
      "blocking_waived": 1,
      "blocking_bare": 0,
      "advisory_counted": 5,
      "advisory_pass": 3,
      "rollback_items": 1,
      "rollback_failing": 0
    },
    "advisory_readiness_pct": 60.0,
    "gates": [
      {
        "id": "scope",
        "name": "Scope and change control",
        "items": [
          {
            "id": "scope-frozen",
            "label": "Release scope frozen and matches the approved change record",
            "blocking": true,
            "status": "pass",
            "evidence": "change ticket CHG-4412",
            "rollback": false,
            "waiver": null,
            "waiver_valid": false,
            "gate": "scope"
          },
          {
            "id": "risks-owned",
            "label": "Known risks listed, each with an owner and a mitigation",
            "blocking": true,
            "status": "pass",
            "evidence": "risk log RL-118",
            "rollback": false,
            "waiver": null,
            "waiver_valid": false,
            "gate": "scope"
          },
          {
            "id": "release-notes",
            "label": "Release notes drafted for internal and external audiences",
            "blocking": false,
            "status": "pass",
            "evidence": "draft notes v3",
            "rollback": false,
            "waiver": null,
            "waiver_valid": false,
            "gate": "scope"
          },
          {
            "id": "flags-defined",
            "label": "Feature flags defined for risky changes, default states agreed",
            "blocking": false,
            "status": "fail",
            "evidence": "flag config reviewed",
            "rollback": false,
            "waiver": null,
            "waiver_valid": false,
            "gate": "scope"
          }
        ]
      },
      {
        "id": "functional",
        "name": "Functional quality",
        "items": [
          {
            "id": "regression",
            "label": "Full regression passed on the release candidate build",
            "blocking": true,
            "status": "pass",
            "evidence": "pipeline run 4412",
            "rollback": false,
            "waiver": null,
            "waiver_valid": false,
            "gate": "functional"
          },
          {
            "id": "no-crit-defects",
            "label": "Zero open critical or high defects, or each one waived",
            "blocking": true,
            "status": "fail",
            "evidence": "defect query DQ-77",
            "rollback": false,
            "waiver": {
              "owner": "R. Okafor",
              "mitigation": "Hotfix branch staged; defect is confined to the legacy export path",
              "expires": "2027-01-09",
              "valid": true,
              "horizon_days": 19
            },
            "waiver_valid": true,
            "gate": "functional"
          },
          {
            "id": "contract-tests",
            "label": "API and contract tests pass for every changed service",
            "blocking": true,
            "status": "pass",
            "evidence": "pipeline run 4413",
            "rollback": false,
            "waiver": null,
            "waiver_valid": false,
            "gate": "functional"
          },
          {
            "id": "device-matrix",
            "label": "Cross-browser and device matrix run on the release candidate",
            "blocking": false,
            "status": "pending",
            "evidence": "grid report pending",
            "rollback": false,
            "waiver": null,
            "waiver_valid": false,
            "gate": "functional"
          }
        ]
      },
      {
        "id": "security",
        "name": "Security",
        "items": [
          {
            "id": "scans-clean",
            "label": "SAST, DAST and dependency scans with no unresolved critical or high findings",
            "blocking": true,
            "status": "pass",
            "evidence": "scan reports SR-902",
            "rollback": false,
            "waiver": null,
            "waiver_valid": false,
            "gate": "security"
          },
          {
            "id": "secrets-rotated",
            "label": "Secrets rotated where changed; no secrets in code or configuration",
            "blocking": true,
            "status": "pass",
            "evidence": "scan and vault log",
            "rollback": false,
            "waiver": null,
            "waiver_valid": false,
            "gate": "security"
          },
          {
            "id": "sbom",
            "label": "Third-party components have acceptable licences and are supported",
            "blocking": false,
            "status": "pass",
            "evidence": "SBOM 2026-12",
            "rollback": false,
            "waiver": null,
            "waiver_valid": false,
            "gate": "security"
          }
        ]
      },
      {
        "id": "recovery",
        "name": "Recovery",
        "items": [
          {
            "id": "rollback-tested",
            "label": "Rollback path tested end to end on a production-like environment",
            "blocking": true,
            "status": "pass",
            "evidence": "rollback drill RD-31",
            "rollback": true,
            "waiver": null,
            "waiver_valid": false,
            "gate": "recovery"
          },
          {
            "id": "hypercare-plan",
            "label": "Hypercare roster and comms plan agreed",
            "blocking": false,
            "status": "pass",
            "evidence": "roster v2",
            "rollback": false,
            "waiver": null,
            "waiver_valid": false,
            "gate": "recovery"
          }
        ]
      }
    ]
  },
  "benchmark_waterfall": {
    "schema": "l3-portfolio/benchmark-delta-waterfall/v1",
    "title": "Benchmark delta waterfall: baseline -> candidate",
    "n_tasks": 5,
    "baseline_total": 2.01,
    "candidate_total": 2.11,
    "net_delta": 0.1,
    "net_pct": 5.0,
    "n_improved": 3,
    "n_regressed": 1,
    "n_tie": 1,
    "worst": {
      "task": "hallucination_rate",
      "delta": 0.02,
      "direction": "regression"
    },
    "best": {
      "task": "retrieval_f1",
      "delta": 0.13,
      "direction": "improvement"
    },
    "trap": {
      "flagged": true,
      "note": "The net is +0.100 but 1 task regressed, hiding 0.020 of movement behind the positive total. Read the per-task bars, not just the net.",
      "n_regressed": 1,
      "hidden_magnitude": 0.02
    },
    "axis": {
      "lo": 2.0022,
      "hi": 2.1478,
      "ticks": [
        2.025,
        2.05,
        2.075,
        2.1,
        2.125
      ],
      "step": 0.025,
      "zero_in_range": false,
      "unit": "cumulative score total"
    },
    "gate_rc": 3,
    "tasks": [
      {
        "task": "retrieval_f1",
        "baseline": 0.71,
        "candidate": 0.84,
        "higher_is_better": true,
        "delta": 0.13,
        "direction": "improvement",
        "glyph": "up",
        "cum_before": 2.01,
        "cum_after": 2.14,
        "delta_pct": 18.3,
        "share_of_net": 130.0
      },
      {
        "task": "citation_recall",
        "baseline": 0.62,
        "candidate": 0.58,
        "higher_is_better": false,
        "delta": -0.04,
        "direction": "improvement",
        "glyph": "down",
        "cum_before": 2.14,
        "cum_after": 2.1,
        "delta_pct": -6.5,
        "share_of_net": -40.0
      },
      {
        "task": "refusal_rate",
        "baseline": 0.04,
        "candidate": 0.03,
        "higher_is_better": false,
        "delta": -0.01,
        "direction": "improvement",
        "glyph": "down",
        "cum_before": 2.1,
        "cum_after": 2.09,
        "delta_pct": -25.0,
        "share_of_net": -10.0
      },
      {
        "task": "hallucination_rate",
        "baseline": 0.09,
        "candidate": 0.11,
        "higher_is_better": false,
        "delta": 0.02,
        "direction": "regression",
        "glyph": "up",
        "cum_before": 2.09,
        "cum_after": 2.11,
        "delta_pct": 22.2,
        "share_of_net": 20.0
      },
      {
        "task": "latency_score",
        "baseline": 0.55,
        "candidate": 0.55,
        "higher_is_better": true,
        "delta": 0.0,
        "direction": "tie",
        "glyph": "tie",
        "cum_before": 2.11,
        "cum_after": 2.11,
        "delta_pct": 0.0,
        "share_of_net": 0.0
      }
    ]
  },
  "seed_variance": {
    "schema": "l3-portfolio/csv-seed-variance-boxplot/v1",
    "title": "Multi-seed benchmark score variance",
    "n_models": 4,
    "n_rows": 20,
    "n_seeds_total": 20,
    "widest_spread_model": "gpt-fixture-c",
    "narrowest_spread_model": "gpt-fixture-d",
    "median_rank": [
      "gpt-fixture-d",
      "gpt-fixture-b",
      "gpt-fixture-a",
      "gpt-fixture-c"
    ],
    "models": [
      {
        "model": "gpt-fixture-a",
        "n_seeds": 5,
        "min": 69.8,
        "q1": 71.4,
        "median": 72.0,
        "q3": 73.2,
        "max": 74.6,
        "iqr": 1.8,
        "spread": 4.8,
        "points": [
          {
            "seed": 0,
            "score": 71.4
          },
          {
            "seed": 1,
            "score": 73.2
          },
          {
            "seed": 2,
            "score": 69.8
          },
          {
            "seed": 3,
            "score": 74.6
          },
          {
            "seed": 4,
            "score": 72.0
          }
        ]
      },
      {
        "model": "gpt-fixture-b",
        "n_seeds": 5,
        "min": 79.6,
        "q1": 80.2,
        "median": 81.0,
        "q3": 81.8,
        "max": 82.4,
        "iqr": 1.6,
        "spread": 2.8,
        "points": [
          {
            "seed": 0,
            "score": 81.0
          },
          {
            "seed": 1,
            "score": 80.2
          },
          {
            "seed": 2,
            "score": 82.4
          },
          {
            "seed": 3,
            "score": 79.6
          },
          {
            "seed": 4,
            "score": 81.8
          }
        ]
      },
      {
        "model": "gpt-fixture-c",
        "n_seeds": 5,
        "min": 58.5,
        "q1": 61.0,
        "median": 64.0,
        "q3": 66.3,
        "max": 70.2,
        "iqr": 5.3,
        "spread": 11.7,
        "points": [
          {
            "seed": 0,
            "score": 64.0
          },
          {
            "seed": 1,
            "score": 58.5
          },
          {
            "seed": 2,
            "score": 70.2
          },
          {
            "seed": 3,
            "score": 61.0
          },
          {
            "seed": 4,
            "score": 66.3
          }
        ]
      },
      {
        "model": "gpt-fixture-d",
        "n_seeds": 5,
        "min": 88.0,
        "q1": 88.0,
        "median": 88.0,
        "q3": 88.0,
        "max": 88.0,
        "iqr": 0.0,
        "spread": 0.0,
        "points": [
          {
            "seed": 0,
            "score": 88.0
          },
          {
            "seed": 1,
            "score": 88.0
          },
          {
            "seed": 2,
            "score": 88.0
          },
          {
            "seed": 3,
            "score": 88.0
          },
          {
            "seed": 4,
            "score": 88.0
          }
        ]
      }
    ]
  },
  "rubric_sensitivity": {
    "schema": "l3-portfolio/rubric-weight-sensitivity-slope/v1",
    "n_models": 5,
    "n_criteria": 4,
    "criteria": [
      "accuracy",
      "latency",
      "cost",
      "format"
    ],
    "scenarios": {
      "baseline": {
        "name": "baseline",
        "weights_normalised": {
          "accuracy": 0.25,
          "latency": 0.25,
          "cost": 0.25,
          "format": 0.25
        }
      },
      "alternative": {
        "name": "alternative",
        "weights_normalised": {
          "accuracy": 0.25,
          "latency": 0.0,
          "cost": 0.75,
          "format": 0.0
        }
      }
    },
    "max_abs_shift": 4,
    "findings": [],
    "models": [
      {
        "model": "alpha",
        "composite_baseline": 0.625,
        "composite_alt": 0.3875,
        "delta_composite": -0.2375,
        "rank_baseline": 4,
        "rank_alt": 5,
        "shift": -1,
        "band": "regressed",
        "scores": {
          "accuracy": 0.95,
          "latency": 0.7,
          "cost": 0.2,
          "format": 0.65
        }
      },
      {
        "model": "bravo",
        "composite_baseline": 0.675,
        "composite_alt": 0.85,
        "delta_composite": 0.175,
        "rank_baseline": 3,
        "rank_alt": 2,
        "shift": 1,
        "band": "improved",
        "scores": {
          "accuracy": 0.7,
          "latency": 0.6,
          "cost": 0.9,
          "format": 0.5
        }
      },
      {
        "model": "charlie",
        "composite_baseline": 0.725,
        "composite_alt": 0.65,
        "delta_composite": -0.075,
        "rank_baseline": 2,
        "rank_alt": 3,
        "shift": -1,
        "band": "regressed",
        "scores": {
          "accuracy": 0.8,
          "latency": 0.8,
          "cost": 0.6,
          "format": 0.7
        }
      },
      {
        "model": "delta",
        "composite_baseline": 0.6,
        "composite_alt": 0.875,
        "delta_composite": 0.275,
        "rank_baseline": 5,
        "rank_alt": 1,
        "shift": 4,
        "band": "improved",
        "scores": {
          "accuracy": 0.5,
          "latency": 0.4,
          "cost": 1.0,
          "format": 0.5
        }
      },
      {
        "model": "echo",
        "composite_baseline": 0.8,
        "composite_alt": 0.6,
        "delta_composite": -0.2,
        "rank_baseline": 1,
        "rank_alt": 4,
        "shift": -3,
        "band": "regressed",
        "scores": {
          "accuracy": 0.9,
          "latency": 0.9,
          "cost": 0.5,
          "format": 0.9
        }
      }
    ]
  },
  "trace_latency": {
    "schema": "l3-portfolio/trace-latency-waterfall/v1",
    "title": "Agent trace latency waterfall",
    "summary": {
      "n_traces": 3,
      "p50_ms": 780.0,
      "p95_ms": 850.0,
      "max_ms": 850.0
    },
    "baseline_ref_ms": 780.0,
    "baseline_ref_trace": "agent-search",
    "candidate_p95_ms": 850.0,
    "candidate_p95_trace": "agent-debate",
    "traces_detail": [
      {
        "trace": "agent-debate",
        "total_ms": 850.0,
        "n_spans": 4,
        "spans": [
          {
            "span": "plan",
            "start_ms": 0.0,
            "dur_ms": 150.0,
            "end_ms": 150.0
          },
          {
            "span": "tool_a",
            "start_ms": 150.0,
            "dur_ms": 250.0,
            "end_ms": 400.0
          },
          {
            "span": "tool_b",
            "start_ms": 200.0,
            "dur_ms": 150.0,
            "end_ms": 350.0
          },
          {
            "span": "synth",
            "start_ms": 550.0,
            "dur_ms": 300.0,
            "end_ms": 850.0
          }
        ]
      },
      {
        "trace": "agent-search",
        "total_ms": 780.0,
        "n_spans": 3,
        "spans": [
          {
            "span": "retrieval",
            "start_ms": 0.0,
            "dur_ms": 320.0,
            "end_ms": 320.0
          },
          {
            "span": "rerank",
            "start_ms": 340.0,
            "dur_ms": 180.0,
            "end_ms": 520.0
          },
          {
            "span": "answer",
            "start_ms": 520.0,
            "dur_ms": 260.0,
            "end_ms": 780.0
          }
        ]
      },
      {
        "trace": "agent-quick",
        "total_ms": 210.0,
        "n_spans": 1,
        "spans": [
          {
            "span": "direct",
            "start_ms": 0.0,
            "dur_ms": 210.0,
            "end_ms": 210.0
          }
        ]
      }
    ],
    "violations": []
  },
  "cost_breakdown": {
    "schema": "l3-portfolio/cost-breakdown-stacked-bar/v1",
    "n_suites": 4,
    "n_components": 5,
    "n_rows": 16,
    "grand_total": 76.1,
    "max_suite_total": 32.4,
    "baseline_budget_usd": 60.0,
    "components": [
      "input_tokens",
      "output_tokens",
      "judge_calls",
      "compute",
      "storage"
    ],
    "component_totals": {
      "input_tokens": 14.1,
      "output_tokens": 19.4,
      "judge_calls": 33.7,
      "compute": 7.6,
      "storage": 1.3
    },
    "suites": [
      {
        "suite": "rag-eval",
        "total": 25.0,
        "shares": {
          "input_tokens": 0.168,
          "output_tokens": 0.272,
          "judge_calls": 0.46,
          "compute": 0.084,
          "storage": 0.016
        },
        "segments": [
          {
            "component": "input_tokens",
            "cost": 4.2,
            "start": 0.0,
            "share": 0.168
          },
          {
            "component": "output_tokens",
            "cost": 6.8,
            "start": 4.2,
            "share": 0.272
          },
          {
            "component": "judge_calls",
            "cost": 11.5,
            "start": 11.0,
            "share": 0.46
          },
          {
            "component": "compute",
            "cost": 2.1,
            "start": 22.5,
            "share": 0.084
          },
          {
            "component": "storage",
            "cost": 0.4,
            "start": 24.6,
            "share": 0.016
          }
        ]
      },
      {
        "suite": "citation-grounding",
        "total": 16.7,
        "shares": {
          "input_tokens": 0.18562874251497008,
          "output_tokens": 0.2634730538922156,
          "judge_calls": 0.4730538922155689,
          "compute": 0.07784431137724551,
          "storage": 0.0
        },
        "segments": [
          {
            "component": "input_tokens",
            "cost": 3.1,
            "start": 0.0,
            "share": 0.18562874251497008
          },
          {
            "component": "output_tokens",
            "cost": 4.4,
            "start": 3.1,
            "share": 0.2634730538922156
          },
          {
            "component": "judge_calls",
            "cost": 7.9,
            "start": 7.5,
            "share": 0.4730538922155689
          },
          {
            "component": "compute",
            "cost": 1.3,
            "start": 15.4,
            "share": 0.07784431137724551
          },
          {
            "component": "storage",
            "cost": 0.0,
            "start": 16.7,
            "share": 0.0
          }
        ]
      },
      {
        "suite": "adversarial-redteam",
        "total": 32.4,
        "shares": {
          "input_tokens": 0.1728395061728395,
          "output_tokens": 0.25308641975308643,
          "judge_calls": 0.44135802469135804,
          "compute": 0.10493827160493828,
          "storage": 0.02777777777777778
        },
        "segments": [
          {
            "component": "input_tokens",
            "cost": 5.6,
            "start": 0.0,
            "share": 0.1728395061728395
          },
          {
            "component": "output_tokens",
            "cost": 8.2,
            "start": 5.6,
            "share": 0.25308641975308643
          },
          {
            "component": "judge_calls",
            "cost": 14.3,
            "start": 13.8,
            "share": 0.44135802469135804
          },
          {
            "component": "compute",
            "cost": 3.4,
            "start": 28.1,
            "share": 0.10493827160493828
          },
          {
            "component": "storage",
            "cost": 0.9,
            "start": 31.5,
            "share": 0.02777777777777778
          }
        ]
      },
      {
        "suite": "golden-set-build",
        "total": 2.0,
        "shares": {
          "input_tokens": 0.6,
          "output_tokens": 0.0,
          "judge_calls": 0.0,
          "compute": 0.4,
          "storage": 0.0
        },
        "segments": [
          {
            "component": "input_tokens",
            "cost": 1.2,
            "start": 0.0,
            "share": 0.6
          },
          {
            "component": "output_tokens",
            "cost": 0.0,
            "start": 1.2,
            "share": 0.0
          },
          {
            "component": "judge_calls",
            "cost": 0.0,
            "start": 1.2,
            "share": 0.0
          },
          {
            "component": "compute",
            "cost": 0.8,
            "start": 1.2,
            "share": 0.4
          },
          {
            "component": "storage",
            "cost": 0.0,
            "start": 2.0,
            "share": 0.0
          }
        ]
      }
    ]
  },
  "split_leakage": {
    "schema": "l3-portfolio/split-leakage-audit-md/v1",
    "total_eval": 6,
    "total_train": 6,
    "counts": {
      "contained": 1,
      "exact": 2,
      "normalized": 1
    },
    "rates": {
      "contained": 0.16666666666666666,
      "exact": 0.3333333333333333,
      "normalized": 0.16666666666666666
    },
    "overall_rate": 0.6666666666666666,
    "intra_eval_duplicates": 2,
    "leaked": [
      {
        "containment_ratio": 1.0,
        "eval_excerpt": "A train travels 90 km in 1.5 hours. What is its average spee\u2026",
        "eval_id": "e-01",
        "eval_line": 1,
        "eval_norm_len": 62,
        "hidden_matches": 0,
        "tier": "exact",
        "train_ids": [
          "t-01",
          "t-06"
        ],
        "train_lines": [
          1,
          6
        ],
        "train_norm_len": 62
      },
      {
        "containment_ratio": 1.0,
        "eval_excerpt": "a train TRAVELS 90 km in 1.5 hours. what is its average spee\u2026",
        "eval_id": "e-02",
        "eval_line": 2,
        "eval_norm_len": 62,
        "hidden_matches": 0,
        "tier": "normalized",
        "train_ids": [
          "t-01",
          "t-06"
        ],
        "train_lines": [
          1,
          6
        ],
        "train_norm_len": 62
      },
      {
        "containment_ratio": 0.7692307692307693,
        "eval_excerpt": "Quantify the effect of test set contamination on generative\u2026",
        "eval_id": "e-03",
        "eval_line": 3,
        "eval_norm_len": 80,
        "hidden_matches": 0,
        "tier": "contained",
        "train_ids": [
          "t-04"
        ],
        "train_lines": [
          4
        ],
        "train_norm_len": 104
      },
      {
        "containment_ratio": 1.0,
        "eval_excerpt": "short",
        "eval_id": "e-05",
        "eval_line": 5,
        "eval_norm_len": 5,
        "hidden_matches": 0,
        "tier": "exact",
        "train_ids": [
          "t-05"
        ],
        "train_lines": [
          5
        ],
        "train_norm_len": 5
      }
    ],
    "violations": [
      {
        "detail": "line does not parse as JSON",
        "kind": "bad_json",
        "line": 7,
        "split": "eval"
      },
      {
        "detail": "no string text field",
        "kind": "missing_text",
        "line": 8,
        "split": "eval"
      },
      {
        "detail": "text normalises to empty",
        "kind": "empty_text",
        "line": 9,
        "split": "eval"
      }
    ]
  },
  "contamination_spans": {
    "schema": "l3-portfolio/contamination-leak-span-report/v1",
    "gate": "PASS",
    "max_contaminated": 2,
    "threshold": 10.0,
    "summary": {
      "clean": 3,
      "contaminated": 2,
      "light": 1,
      "n_pairs": 6,
      "n_records": 3,
      "worst_pair": {
        "corpus": "web-corpus",
        "name": "math-word-problem-01",
        "pct": 42.10526315789473,
        "verdict": "contaminated"
      }
    },
    "records": [
      {
        "name": "math-word-problem-01",
        "pairs": [
          {
            "bucket": "tail",
            "corpus": "book-corpus",
            "max_overlap_pct": 5.263157894736842,
            "overlaps": {
              "1": {
                "matched": 3,
                "pct": 15.789473684210526,
                "total": 19
              },
              "2": {
                "matched": 1,
                "pct": 5.263157894736842,
                "total": 19
              },
              "3": {
                "matched": 0,
                "pct": 0.0,
                "total": 18
              },
              "4": {
                "matched": 0,
                "pct": 0.0,
                "total": 17
              }
            },
            "streak_frac": 0.85,
            "streak_len": 2,
            "streak_start": 17,
            "streak_tokens": [
              "of",
              "the"
            ],
            "verdict": "light"
          },
          {
            "bucket": "head",
            "corpus": "web-corpus",
            "max_overlap_pct": 42.10526315789473,
            "overlaps": {
              "1": {
                "matched": 10,
                "pct": 52.63157894736842,
                "total": 19
              },
              "2": {
                "matched": 8,
                "pct": 42.10526315789473,
                "total": 19
              },
              "3": {
                "matched": 7,
                "pct": 38.88888888888889,
                "total": 18
              },
              "4": {
                "matched": 6,
                "pct": 35.294117647058826,
                "total": 17
              }
            },
            "streak_frac": 0.0,
            "streak_len": 9,
            "streak_start": 0,
            "streak_tokens": [
              "a",
              "train",
              "travels",
              "90",
              "km",
              "in",
              "1",
              "5",
              "hours"
            ],
            "verdict": "contaminated"
          }
        ],
        "worst_pair": {
          "corpus": "web-corpus",
          "pct": 42.10526315789473,
          "verdict": "contaminated"
        }
      },
      {
        "name": "recipe-with-pipes",
        "pairs": [
          {
            "bucket": "mid",
            "corpus": "cookbook",
            "max_overlap_pct": 30.76923076923077,
            "overlaps": {
              "1": {
                "matched": 10,
                "pct": 71.42857142857143,
                "total": 14
              },
              "2": {
                "matched": 4,
                "pct": 30.76923076923077,
                "total": 13
              },
              "3": {
                "matched": 2,
                "pct": 16.666666666666664,
                "total": 12
              },
              "4": {
                "matched": 1,
                "pct": 9.090909090909092,
                "total": 11
              }
            },
            "streak_frac": 0.357,
            "streak_len": 4,
            "streak_start": 5,
            "streak_tokens": [
              "bake",
              "at",
              "180",
              "degrees"
            ],
            "verdict": "contaminated"
          },
          {
            "bucket": "-",
            "corpus": "zester",
            "max_overlap_pct": 0.0,
            "overlaps": {
              "1": {
                "matched": 0,
                "pct": 0.0,
                "total": 14
              },
              "2": {
                "matched": 0,
                "pct": 0.0,
                "total": 13
              },
              "3": {
                "matched": 0,
                "pct": 0.0,
                "total": 12
              },
              "4": {
                "matched": 0,
                "pct": 0.0,
                "total": 11
              }
            },
            "streak_frac": null,
            "streak_len": 0,
            "streak_start": 0,
            "streak_tokens": [],
            "verdict": "clean"
          }
        ],
        "worst_pair": {
          "corpus": "cookbook",
          "pct": 30.76923076923077,
          "verdict": "contaminated"
        }
      },
      {
        "name": "clean-paraphrase",
        "pairs": [
          {
            "bucket": "head",
            "corpus": "handbook",
            "max_overlap_pct": 0.0,
            "overlaps": {
              "1": {
                "matched": 5,
                "pct": 38.46153846153847,
                "total": 13
              },
              "2": {
                "matched": 0,
                "pct": 0.0,
                "total": 12
              },
              "3": {
                "matched": 0,
                "pct": 0.0,
                "total": 11
              },
              "4": {
                "matched": 0,
                "pct": 0.0,
                "total": 10
              }
            },
            "streak_frac": 0.231,
            "streak_len": 1,
            "streak_start": 3,
            "streak_tokens": [
              "growth"
            ],
            "verdict": "clean"
          },
          {
            "bucket": "-",
            "corpus": "zester",
            "max_overlap_pct": 0.0,
            "overlaps": {
              "1": {
                "matched": 0,
                "pct": 0.0,
                "total": 13
              },
              "2": {
                "matched": 0,
                "pct": 0.0,
                "total": 12
              },
              "3": {
                "matched": 0,
                "pct": 0.0,
                "total": 11
              },
              "4": {
                "matched": 0,
                "pct": 0.0,
                "total": 10
              }
            },
            "streak_frac": null,
            "streak_len": 0,
            "streak_start": 0,
            "streak_tokens": [],
            "verdict": "clean"
          }
        ],
        "worst_pair": {
          "corpus": "handbook",
          "pct": 0.0,
          "verdict": "clean"
        }
      }
    ]
  }
};
