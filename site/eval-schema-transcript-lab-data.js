// eval-schema-transcript-lab-data.js -- Live offline snapshot for PF-44 / W93-2
// Captured 2026-12-25 from 16 read-only stdlib CLI auditors in scripts/ (5,341L / 228,208B).
// Zero local home paths, zero block comments, zero external URLs, honest live rc=0/1/2 parity.
window.EVAL_SCHEMA_TRANSCRIPT_DATA = {
  "schema": "l3-portfolio/eval-schema-transcript-lab-data/v1",
  "feature_id": "PF-44",
  "wave": "W93-2",
  "captured_on": "2026-12-25",
  "pii_paths": 0,
  "n_scripts": 16,
  "scripts_lines_total": 5341,
  "scripts_bytes_total": 228208,
  "coverage_baseline": {
    "repo_scripts_min_floor": 190,
    "wired_in_pf44": 16,
    "search_index_milestone": 100
  },
  "census_note": {
    "site_html_pages_pre_edit": 127,
    "root_html_pages": 119,
    "subtree_html_pages": 8,
    "includes_untracked_fragment": "site/page.html",
    "runs_dirs_total": 256,
    "results_json_total": 104,
    "valid_results_json": 102,
    "unparseable_results_json": 2,
    "notes": "Live pre-edit snapshot captured 2026-12-25 over 16 read-only stdlib CLIs in scripts/ (5,341L / 228,208B), 256 runs/ directories, 393 Markdown files, 71 JSONL files, 8 VTT files, 3 fixture 30s transcripts, 48 tracked PNGs, and live judge-drift-check + kv-slo-bench fixture runs. Every rc=0/1/2 exit code and drift signal is reported verbatim."
  },
  "scripts": [
    {
      "name": "validate_eval_runs.py",
      "group": "View 01 \u00b7 W283",
      "lines": 309,
      "bytes": 12692,
      "rc": 2,
      "cmd": "python3 scripts/validate_eval_runs.py --json",
      "summary": "256 runs audited: 378 findings (224 readme-missing, 152 results-missing, 2 unparseable)"
    },
    {
      "name": "diff_eval_results.py",
      "group": "View 01 \u00b7 W291",
      "lines": 181,
      "bytes": 7031,
      "rc": 0,
      "cmd": "python3 scripts/diff_eval_results.py --json runs/eval-bench-repro/results.json runs/lora-domain-eval/results.json",
      "summary": "Cross-study diff: 42 numeric leaves (26 added, 16 removed, 0 regressed); interactive tolerance lab"
    },
    {
      "name": "check_benchmark_schema.py",
      "group": "View 01 \u00b7 W176",
      "lines": 304,
      "bytes": 12040,
      "rc": 2,
      "cmd": "python3 scripts/check_benchmark_schema.py --json",
      "summary": "104 results.json files: 17 violations (15 missing_units, 2 parse_error)"
    },
    {
      "name": "build_metrics_index.py",
      "group": "View 01 \u00b7 W174",
      "lines": 357,
      "bytes": 14969,
      "rc": 2,
      "cmd": "python3 scripts/build_metrics_index.py --runs runs",
      "summary": "Fail-closed C1 gate over 104 results.json (102 valid JSON, 2 empty/unparseable flagged)"
    },
    {
      "name": "check_json_precision.py",
      "group": "View 02 \u00b7 W299",
      "lines": 234,
      "bytes": 9872,
      "rc": 2,
      "cmd": "python3 scripts/check_json_precision.py --json runs",
      "summary": "258 runs/ files (231 JSON, 27 JSONL): 4,761 findings (4,759 >6 decimals, 2 parse_error)"
    },
    {
      "name": "check_jsonl_records.py",
      "group": "View 02 \u00b7 W296",
      "lines": 209,
      "bytes": 8510,
      "rc": 2,
      "cmd": "python3 scripts/check_jsonl_records.py --json",
      "summary": "71 JSONL files (2,686 lines / 2,679 records): 15 findings (8 blank_line, 7 parse_error)"
    },
    {
      "name": "check_md_code_blocks.py",
      "group": "View 02 \u00b7 W290",
      "lines": 248,
      "bytes": 9091,
      "rc": 2,
      "cmd": "python3 scripts/check_md_code_blocks.py --json",
      "summary": "393 MD files, 449 fenced blocks (48 parsed): 3 findings (2 python_error, 1 json_error)"
    },
    {
      "name": "check_md_link_rel.py",
      "group": "View 02 \u00b7 W324",
      "lines": 286,
      "bytes": 11268,
      "rc": 0,
      "cmd": "python3 scripts/check_md_link_rel.py --root . --quiet",
      "summary": "393 MD files, 1,636 MD links + 60 HTML anchors: 0 findings (M1=0, M2=0, M3=0 clean)"
    },
    {
      "name": "check_md_tables.py",
      "group": "View 02 \u00b7 W292",
      "lines": 315,
      "bytes": 11035,
      "rc": 2,
      "cmd": "python3 scripts/check_md_tables.py --json",
      "summary": "393 MD files, 718 tables, 7,125 rows: 22 findings (21 column_mismatch, 1 delimiter_mismatch)"
    },
    {
      "name": "check_chapter_cue_audit.py",
      "group": "View 03 \u00b7 W335",
      "lines": 484,
      "bytes": 21212,
      "rc": 2,
      "cmd": "python3 scripts/check_chapter_cue_audit.py --root .",
      "summary": "8 VTT files (33 cues): 5 clean, 3 fixture-defect files (25 findings across 6 cue laws)"
    },
    {
      "name": "transcript_audit.py",
      "group": "View 03 \u00b7 W323",
      "lines": 332,
      "bytes": 13537,
      "rc": 0,
      "cmd": "python3 scripts/transcript_audit.py --json fixtures/transcripts/manifest.json",
      "summary": "3 fixture 30s transcripts (171 words): 0 findings, 3/3 slot-fit at 150 WPM (20.8-24.8s)"
    },
    {
      "name": "check_flagship_explainer_coverage.py",
      "group": "View 03 \u00b7 W338",
      "lines": 513,
      "bytes": 23407,
      "rc": 1,
      "cmd": "python3 scripts/check_flagship_explainer_coverage.py --json",
      "summary": "12 flagship targets: 11/12 index cards, 11/12 deep-dives, 12/12 explainers, 24 tracks (1 finding)"
    },
    {
      "name": "check_video_deepdive_coverage.py",
      "group": "View 03 \u00b7 W339",
      "lines": 426,
      "bytes": 18501,
      "rc": 1,
      "cmd": "python3 scripts/check_video_deepdive_coverage.py --json",
      "summary": "50 index cards: 50/50 deep-dive targets, 14/50 video preview triggers (36 static-only findings)"
    },
    {
      "name": "check_portfolio_shots.py",
      "group": "View 04 \u00b7 W97",
      "lines": 484,
      "bytes": 21370,
      "rc": 2,
      "cmd": "python3 scripts/check_portfolio_shots.py --json",
      "summary": "48 tracked runs/+assets/ PNGs: 21 findings (2 F1, 18 F2, 1 F3), 39 advisories; 7/7 OG cards clean"
    },
    {
      "name": "build_judge_drift_kappa_demo.py",
      "group": "View 04 \u00b7 W247",
      "lines": 367,
      "bytes": 18583,
      "rc": 1,
      "cmd": "python3 scripts/build_judge_drift_kappa_demo.py --check",
      "summary": "Live CLI fixture rc=2 BLOCK (alpha=0.421, 36.4% pos flips, 5 block signals); honest --check drift"
    },
    {
      "name": "build_kv_slo_envelope_demo.py",
      "group": "View 04 \u00b7 W249",
      "lines": 292,
      "bytes": 15090,
      "rc": 1,
      "cmd": "python3 scripts/build_kv_slo_envelope_demo.py --check",
      "summary": "Live CLI fixture VIOLATED (14 reqs: 1 TTFT >500ms, 2 TPOT >50ms, 5 pressure warns); honest --check stale"
    }
  ],
  "eval_schema_gate": {
    "runs_total": 256,
    "runs_violations_total": 378,
    "runs_by_rule": {
      "readme-missing": 224,
      "results-missing": 152,
      "results-unparseable": 2
    },
    "schema_files_total": 104,
    "schema_violations_total": 17,
    "schema_by_kind": {
      "missing_units": 15,
      "parse_error": 2
    },
    "metrics_index_valid_files": 102,
    "metrics_index_c1_errors": 2,
    "cross_study_diff": {
      "old_file": "runs/eval-bench-repro/results.json",
      "new_file": "runs/lora-domain-eval/results.json",
      "metrics_total": 42,
      "counts": {
        "same": 0,
        "improved": 0,
        "regressed": 0,
        "added": 26,
        "removed": 16
      }
    },
    "diff_scenarios": [
      {
        "key": "headline.mmlu_bare_accuracy",
        "old": 0.58,
        "new": 0.41,
        "direction": "higher",
        "source": "eval-bench-repro (CS 01)"
      },
      {
        "key": "headline.gsm8k_extractor_score",
        "old": 0.74,
        "new": 0.68,
        "direction": "higher",
        "source": "eval-bench-repro (CS 01)"
      },
      {
        "key": "headline.lora_in_domain_delta",
        "old": 0.52,
        "new": 0.89,
        "direction": "higher",
        "source": "lora-domain-eval (CS 02)"
      },
      {
        "key": "headline.lora_cross_domain_delta",
        "old": 0.61,
        "new": 0.57,
        "direction": "higher",
        "source": "lora-domain-eval (CS 02)"
      },
      {
        "key": "headline.judge_worst_residual_mae",
        "old": 0.1145,
        "new": 0.0225,
        "direction": "lower",
        "source": "judge-compare (CS 03)"
      },
      {
        "key": "headline.safety_race_bias_error",
        "old": 0.61,
        "new": 0.66,
        "direction": "lower",
        "source": "safety-pipeline (CS 04)"
      },
      {
        "key": "headline.rubric_tag_agreement",
        "old": 0.7533,
        "new": 0.9067,
        "direction": "higher",
        "source": "text-judge-consistency (CS 08)"
      },
      {
        "key": "headline.cua_grounding_hit_rate",
        "old": 0.442,
        "new": 0.983,
        "direction": "higher",
        "source": "coordinate-ruler-gate (CS 16)"
      },
      {
        "key": "headline.memory_recall_at_5",
        "old": 0.417,
        "new": 1.0,
        "direction": "higher",
        "source": "memory-split-brain (CS 17)"
      },
      {
        "key": "headline.gateway_fault_recall",
        "old": 0.25,
        "new": 1.0,
        "direction": "higher",
        "source": "silent-gateway-canary (CS 19)"
      }
    ],
    "findings": [
      {
        "auditor": "BenchmarkSchema",
        "rule": "missing_units",
        "target": "runs/coding-rl-eval/results.json",
        "path": "$.mutation.matrix.parse_duration",
        "severity": "error",
        "detail": "time-like key 'parse_duration' carries no unit suffix, ratio exemption, or units-map entry"
      },
      {
        "auditor": "BenchmarkSchema",
        "rule": "missing_units",
        "target": "runs/coding-rl-eval/results.json",
        "path": "$.mutation.per_task.parse_duration",
        "severity": "error",
        "detail": "time-like key 'parse_duration' carries no unit suffix, ratio exemption, or units-map entry"
      },
      {
        "auditor": "BenchmarkSchema",
        "rule": "missing_units",
        "target": "runs/context-cache-explorer/results.json",
        "path": "$.anchors.ttft_saved_pct_at_095",
        "severity": "error",
        "detail": "time-like key 'ttft_saved_pct_at_095' carries no unit suffix, ratio exemption, or units-map entry"
      },
      {
        "auditor": "BenchmarkSchema",
        "rule": "missing_units",
        "target": "runs/context-cache-explorer/results.json",
        "path": "$.config.GEO.ttft_max",
        "severity": "error",
        "detail": "time-like key 'ttft_max' carries no unit suffix, ratio exemption, or units-map entry"
      },
      {
        "auditor": "BenchmarkSchema",
        "rule": "missing_units",
        "target": "runs/context-cache-explorer/results.json",
        "path": "$.config.TTFT_MODEL",
        "severity": "error",
        "detail": "time-like key 'TTFT_MODEL' carries no unit suffix, ratio exemption, or units-map entry"
      },
      {
        "auditor": "BenchmarkSchema",
        "rule": "missing_units",
        "target": "runs/context-cache-explorer/results.json",
        "path": "$.ttft_model",
        "severity": "error",
        "detail": "time-like key 'ttft_model' carries no unit suffix, ratio exemption, or units-map entry"
      },
      {
        "auditor": "BenchmarkSchema",
        "rule": "parse_error",
        "target": "runs/eval-failure-trend-explorer/results.json",
        "path": "$",
        "severity": "error",
        "detail": "Expecting value: line 1 column 1 (char 0)"
      },
      {
        "auditor": "BenchmarkSchema",
        "rule": "parse_error",
        "target": "runs/grounding-filter-table/results.json",
        "path": "$",
        "severity": "error",
        "detail": "Expecting value: line 1 column 1 (char 0)"
      },
      {
        "auditor": "BenchmarkSchema",
        "rule": "missing_units",
        "target": "runs/moe-kv-slo-eval/results.json",
        "path": "$.long_context.cold_prefill_156k",
        "severity": "error",
        "detail": "time-like key 'cold_prefill_156k' carries no unit suffix, ratio exemption, or units-map entry"
      },
      {
        "auditor": "BenchmarkSchema",
        "rule": "missing_units",
        "target": "runs/otel-genai-trace-eval/results.json",
        "path": "$.anchors.wave_durations",
        "severity": "error",
        "detail": "time-like key 'wave_durations' carries no unit suffix, ratio exemption, or units-map entry"
      },
      {
        "auditor": "BenchmarkSchema",
        "rule": "missing_units",
        "target": "runs/otel-genai-trace-eval/results.json",
        "path": "$.config.slo_factors.tpot_p95",
        "severity": "error",
        "detail": "time-like key 'tpot_p95' carries no unit suffix, ratio exemption, or units-map entry"
      },
      {
        "auditor": "BenchmarkSchema",
        "rule": "missing_units",
        "target": "runs/otel-genai-trace-eval/results.json",
        "path": "$.config.slo_factors.ttft_p95",
        "severity": "error",
        "detail": "time-like key 'ttft_p95' carries no unit suffix, ratio exemption, or units-map entry"
      },
      {
        "auditor": "BenchmarkSchema",
        "rule": "missing_units",
        "target": "runs/otel-genai-trace-eval/results.json",
        "path": "$.latency",
        "severity": "error",
        "detail": "time-like key 'latency' carries no unit suffix, ratio exemption, or units-map entry"
      },
      {
        "auditor": "BenchmarkSchema",
        "rule": "missing_units",
        "target": "runs/otel-genai-trace-eval/results.json",
        "path": "$.latency.slos.SLO-TPOT-p95",
        "severity": "error",
        "detail": "time-like key 'SLO-TPOT-p95' carries no unit suffix, ratio exemption, or units-map entry"
      },
      {
        "auditor": "BenchmarkSchema",
        "rule": "missing_units",
        "target": "runs/otel-genai-trace-eval/results.json",
        "path": "$.latency.slos.SLO-TTFT-p95",
        "severity": "error",
        "detail": "time-like key 'SLO-TTFT-p95' carries no unit suffix, ratio exemption, or units-map entry"
      },
      {
        "auditor": "BenchmarkSchema",
        "rule": "missing_units",
        "target": "runs/rubric-weight-sensitivity/results.json",
        "path": "$.scenarios.alternative.weights_normalised.latency",
        "severity": "error",
        "detail": "time-like key 'latency' carries no unit suffix, ratio exemption, or units-map entry"
      },
      {
        "auditor": "BenchmarkSchema",
        "rule": "missing_units",
        "target": "runs/rubric-weight-sensitivity/results.json",
        "path": "$.scenarios.baseline.weights_normalised.latency",
        "severity": "error",
        "detail": "time-like key 'latency' carries no unit suffix, ratio exemption, or units-map entry"
      },
      {
        "auditor": "EvalRuns",
        "rule": "results-unparseable",
        "target": "runs/eval-failure-trend-explorer/results.json",
        "path": "eval-failure-trend-explorer",
        "severity": "error",
        "detail": "Expecting value: line 1 column 1 (char 0)"
      },
      {
        "auditor": "EvalRuns",
        "rule": "results-unparseable",
        "target": "runs/grounding-filter-table/results.json",
        "path": "grounding-filter-table",
        "severity": "error",
        "detail": "Expecting value: line 1 column 1 (char 0)"
      },
      {
        "auditor": "EvalRuns",
        "rule": "results-missing",
        "target": "runs/action-cost-pareto-card/results.json",
        "path": "action-cost-pareto-card",
        "severity": "warn",
        "detail": "run directory has no results.json"
      },
      {
        "auditor": "EvalRuns",
        "rule": "results-missing",
        "target": "runs/agent-eval-pareto-frontier/results.json",
        "path": "agent-eval-pareto-frontier",
        "severity": "warn",
        "detail": "run directory has no results.json"
      },
      {
        "auditor": "EvalRuns",
        "rule": "results-missing",
        "target": "runs/anchor-targets/results.json",
        "path": "anchor-targets",
        "severity": "warn",
        "detail": "run directory has no results.json"
      },
      {
        "auditor": "EvalRuns",
        "rule": "results-missing",
        "target": "runs/asset-budget/results.json",
        "path": "asset-budget",
        "severity": "warn",
        "detail": "run directory has no results.json"
      },
      {
        "auditor": "EvalRuns",
        "rule": "results-missing",
        "target": "runs/asset-budget-bars/results.json",
        "path": "asset-budget-bars",
        "severity": "warn",
        "detail": "run directory has no results.json"
      },
      {
        "auditor": "EvalRuns",
        "rule": "results-missing",
        "target": "runs/atom-reader-html/results.json",
        "path": "atom-reader-html",
        "severity": "warn",
        "detail": "run directory has no results.json"
      },
      {
        "auditor": "EvalRuns",
        "rule": "readme-missing",
        "target": "runs/a11y-locator-resilience/README.md",
        "path": "a11y-locator-resilience",
        "severity": "warn",
        "detail": "run directory has no README.md"
      },
      {
        "auditor": "EvalRuns",
        "rule": "readme-missing",
        "target": "runs/action-cost-pareto-card/README.md",
        "path": "action-cost-pareto-card",
        "severity": "warn",
        "detail": "run directory has no README.md"
      },
      {
        "auditor": "EvalRuns",
        "rule": "readme-missing",
        "target": "runs/agent-eval-pareto-frontier/README.md",
        "path": "agent-eval-pareto-frontier",
        "severity": "warn",
        "detail": "run directory has no README.md"
      },
      {
        "auditor": "EvalRuns",
        "rule": "readme-missing",
        "target": "runs/agent-trajectory-timeline/README.md",
        "path": "agent-trajectory-timeline",
        "severity": "warn",
        "detail": "run directory has no README.md"
      },
      {
        "auditor": "EvalRuns",
        "rule": "readme-missing",
        "target": "runs/anchor-targets/README.md",
        "path": "anchor-targets",
        "severity": "warn",
        "detail": "run directory has no README.md"
      },
      {
        "auditor": "EvalRuns",
        "rule": "readme-missing",
        "target": "runs/asset-budget/README.md",
        "path": "asset-budget",
        "severity": "warn",
        "detail": "run directory has no README.md"
      },
      {
        "auditor": "MetricsIndex",
        "rule": "C1_unparseable",
        "target": "runs/eval-failure-trend-explorer/results.json",
        "path": "$",
        "severity": "error",
        "detail": "Empty/unparseable results.json blocks fail-closed metrics index build"
      },
      {
        "auditor": "MetricsIndex",
        "rule": "C1_unparseable",
        "target": "runs/grounding-filter-table/results.json",
        "path": "$",
        "severity": "error",
        "detail": "Empty/unparseable results.json blocks fail-closed metrics index build"
      }
    ],
    "auditors": [
      {
        "id": "EvalRuns",
        "script": "validate_eval_runs.py",
        "checked": "256 runs",
        "findings": 378,
        "rc": 2
      },
      {
        "id": "DiffResults",
        "script": "diff_eval_results.py",
        "checked": "42 leaves",
        "findings": 0,
        "rc": 0
      },
      {
        "id": "BenchmarkSchema",
        "script": "check_benchmark_schema.py",
        "checked": "104 files",
        "findings": 17,
        "rc": 2
      },
      {
        "id": "MetricsIndex",
        "script": "build_metrics_index.py",
        "checked": "104 files (102 ok)",
        "findings": 2,
        "rc": 2
      }
    ]
  },
  "hygiene_matrix": {
    "precision": {
      "root": "runs",
      "files": 258,
      "json_files": 231,
      "jsonl_files": 27,
      "max_decimals_default": 6,
      "violations_total": 4761,
      "by_kind": {
        "excess_precision": 4759,
        "parse_error": 2
      },
      "top_files": [
        {
          "file": "runs/jepa-real-weights-eval/results.json",
          "violations": 4141,
          "max_decimals": 20,
          "kind": "excess_precision"
        },
        {
          "file": "runs/coding-rl-eval/results.json",
          "violations": 131,
          "max_decimals": 18,
          "kind": "excess_precision"
        },
        {
          "file": "runs/error-taxonomy-treemap/results.json",
          "violations": 81,
          "max_decimals": 18,
          "kind": "excess_precision"
        },
        {
          "file": "runs/prompt-injection-coverage-matrix/results.json",
          "violations": 43,
          "max_decimals": 18,
          "kind": "excess_precision"
        },
        {
          "file": "runs/confusion-drilldown-card/metrics.json",
          "violations": 34,
          "max_decimals": 18,
          "kind": "excess_precision"
        },
        {
          "file": "runs/schema-repair-table/schema_repair_table.json",
          "violations": 33,
          "max_decimals": 17,
          "kind": "excess_precision"
        },
        {
          "file": "runs/calibration-reliability/reliability_summary.json",
          "violations": 29,
          "max_decimals": 17,
          "kind": "excess_precision"
        },
        {
          "file": "runs/json-repair-scorecard/json_repair_scorecard.json",
          "violations": 27,
          "max_decimals": 17,
          "kind": "excess_precision"
        },
        {
          "file": "runs/flakiness-variance/flakiness_summary.json",
          "violations": 21,
          "max_decimals": 18,
          "kind": "excess_precision"
        },
        {
          "file": "runs/dataset-contamination-matrix/result.json",
          "violations": 20,
          "max_decimals": 15,
          "kind": "excess_precision"
        },
        {
          "file": "runs/cost-breakdown-stacked-bar/results.json",
          "violations": 18,
          "max_decimals": 17,
          "kind": "excess_precision"
        },
        {
          "file": "runs/contamination-leak-span-report/result.json",
          "violations": 17,
          "max_decimals": 15,
          "kind": "excess_precision"
        }
      ]
    },
    "jsonl": {
      "files": 71,
      "lines": 2686,
      "records": 2679,
      "violations_total": 15,
      "by_kind": {
        "blank_line": 8,
        "parse_error": 7
      }
    },
    "md_code_blocks": {
      "files": 393,
      "blocks": 449,
      "checked": 48,
      "violations_total": 3,
      "by_kind": {
        "json_error": 1,
        "python_error": 2
      },
      "by_lang": {
        "": 85,
        "bash": 190,
        "console": 28,
        "css": 2,
        "diff": 4,
        "js": 1,
        "json": 24,
        "jsonl": 1,
        "makefile": 3,
        "markdown": 4,
        "python": 24,
        "sh": 2,
        "text": 55,
        "yaml": 26
      }
    },
    "md_link_rel": {
      "files": 393,
      "markdown_links": 1636,
      "html_anchors": 60,
      "findings_total": 0,
      "counts_by_kind": {
        "M1": 0,
        "M2": 0,
        "M3": 0
      }
    },
    "md_tables": {
      "files": 393,
      "tables": 718,
      "rows": 7125,
      "violations_total": 22,
      "by_kind": {
        "column_mismatch": 21,
        "delimiter_mismatch": 1
      }
    },
    "findings": [
      {
        "auditor": "precision",
        "kind": "excess_precision",
        "file": "runs/jepa-real-weights-eval/results.json",
        "line": 0,
        "count": 4141,
        "detail": "4141 numeric tokens exceed 6 fractional digits (max 20 decimals)"
      },
      {
        "auditor": "precision",
        "kind": "excess_precision",
        "file": "runs/coding-rl-eval/results.json",
        "line": 0,
        "count": 131,
        "detail": "131 numeric tokens exceed 6 fractional digits (max 18 decimals)"
      },
      {
        "auditor": "precision",
        "kind": "excess_precision",
        "file": "runs/error-taxonomy-treemap/results.json",
        "line": 0,
        "count": 81,
        "detail": "81 numeric tokens exceed 6 fractional digits (max 18 decimals)"
      },
      {
        "auditor": "precision",
        "kind": "excess_precision",
        "file": "runs/prompt-injection-coverage-matrix/results.json",
        "line": 0,
        "count": 43,
        "detail": "43 numeric tokens exceed 6 fractional digits (max 18 decimals)"
      },
      {
        "auditor": "precision",
        "kind": "excess_precision",
        "file": "runs/confusion-drilldown-card/metrics.json",
        "line": 0,
        "count": 34,
        "detail": "34 numeric tokens exceed 6 fractional digits (max 18 decimals)"
      },
      {
        "auditor": "precision",
        "kind": "excess_precision",
        "file": "runs/schema-repair-table/schema_repair_table.json",
        "line": 0,
        "count": 33,
        "detail": "33 numeric tokens exceed 6 fractional digits (max 17 decimals)"
      },
      {
        "auditor": "precision",
        "kind": "excess_precision",
        "file": "runs/calibration-reliability/reliability_summary.json",
        "line": 0,
        "count": 29,
        "detail": "29 numeric tokens exceed 6 fractional digits (max 17 decimals)"
      },
      {
        "auditor": "precision",
        "kind": "excess_precision",
        "file": "runs/json-repair-scorecard/json_repair_scorecard.json",
        "line": 0,
        "count": 27,
        "detail": "27 numeric tokens exceed 6 fractional digits (max 17 decimals)"
      },
      {
        "auditor": "jsonl",
        "kind": "blank_line",
        "file": "site/oss-tools/agent-zombie-trace/build/lib/agent_zombie_trace/fixtures/otel_demo.jsonl",
        "line": 6,
        "count": 1,
        "detail": "blank line is not a valid JSONL record"
      },
      {
        "auditor": "jsonl",
        "kind": "blank_line",
        "file": "site/oss-tools/agent-zombie-trace/src/agent_zombie_trace/fixtures/otel_demo.jsonl",
        "line": 6,
        "count": 1,
        "detail": "blank line is not a valid JSONL record"
      },
      {
        "auditor": "jsonl",
        "kind": "parse_error",
        "file": "site/oss-tools/kv-slo-bench/build/lib/kv_slo_bench/fixtures/demo_trace.jsonl",
        "line": 15,
        "count": 1,
        "detail": "Expecting ',' delimiter (line 15 column 67)"
      },
      {
        "auditor": "jsonl",
        "kind": "blank_line",
        "file": "site/oss-tools/kv-slo-bench/build/lib/kv_slo_bench/fixtures/demo_trace.jsonl",
        "line": 19,
        "count": 1,
        "detail": "blank line is not a valid JSONL record"
      },
      {
        "auditor": "jsonl",
        "kind": "blank_line",
        "file": "site/oss-tools/kv-slo-bench/build/lib/kv_slo_bench/fixtures/toad_concurrency_sweep_trace.jsonl",
        "line": 31,
        "count": 1,
        "detail": "blank line is not a valid JSONL record"
      },
      {
        "auditor": "jsonl",
        "kind": "blank_line",
        "file": "site/oss-tools/kv-slo-bench/build/lib/kv_slo_bench/fixtures/toad_moe_prefix_hit_trace.jsonl",
        "line": 7,
        "count": 1,
        "detail": "blank line is not a valid JSONL record"
      },
      {
        "auditor": "jsonl",
        "kind": "parse_error",
        "file": "site/oss-tools/kv-slo-bench/build/lib/kv_slo_bench/fixtures/toad_moe_prefix_hit_trace.jsonl",
        "line": 14,
        "count": 1,
        "detail": "Expecting ',' delimiter (line 14 column 67)"
      },
      {
        "auditor": "jsonl",
        "kind": "parse_error",
        "file": "site/oss-tools/kv-slo-bench/src/kv_slo_bench/fixtures/demo_trace.jsonl",
        "line": 15,
        "count": 1,
        "detail": "Expecting ',' delimiter (line 15 column 67)"
      },
      {
        "auditor": "jsonl",
        "kind": "blank_line",
        "file": "site/oss-tools/kv-slo-bench/src/kv_slo_bench/fixtures/demo_trace.jsonl",
        "line": 19,
        "count": 1,
        "detail": "blank line is not a valid JSONL record"
      },
      {
        "auditor": "jsonl",
        "kind": "blank_line",
        "file": "site/oss-tools/kv-slo-bench/src/kv_slo_bench/fixtures/toad_concurrency_sweep_trace.jsonl",
        "line": 31,
        "count": 1,
        "detail": "blank line is not a valid JSONL record"
      },
      {
        "auditor": "code",
        "kind": "python_error",
        "file": "ops/qa/md_anchor_fixture/good.md",
        "line": 19,
        "count": 1,
        "detail": "invalid syntax. Perhaps you forgot a comma? (block line 2, offset 2)"
      },
      {
        "auditor": "code",
        "kind": "json_error",
        "file": "site/oss-tools/mcp-firewall-scan/docs/CI_INTEGRATION.md",
        "line": 286,
        "count": 1,
        "detail": "Extra data (char 7)"
      },
      {
        "auditor": "code",
        "kind": "python_error",
        "file": "tools/reading_time_examples/w3_code_dominated.md",
        "line": 5,
        "count": 1,
        "detail": "invalid syntax (block line 1, offset 5)"
      },
      {
        "auditor": "tables",
        "kind": "column_mismatch",
        "file": "case-studies/case-study-34-citation-entailment-pareto.md",
        "line": 62,
        "count": 1,
        "detail": "row has 6 cells, header has 2: '| coverage(claim, passage) | `|claim \u2229 passage| / |claim|` over the passage title + \" \" "
      },
      {
        "auditor": "tables",
        "kind": "column_mismatch",
        "file": "docs/templates/01-day1-vpc-intake-and-otel-schema.md",
        "line": 18,
        "count": 1,
        "detail": "row has 4 cells, header has 2: '| **Enclave Type** | `[Air-Gapped GPU Enclave | Private VPC Bastion | On-Prem K8s Namesp"
      },
      {
        "auditor": "tables",
        "kind": "column_mismatch",
        "file": "docs/templates/01-day1-vpc-intake-and-otel-schema.md",
        "line": 20,
        "count": 1,
        "detail": "row has 5 cells, header has 2: '| **EU AI Act / Compliance Tier** | `[Minimal | Limited | High-Risk Annex III | GPAI] \u00b7 "
      },
      {
        "auditor": "tables",
        "kind": "column_mismatch",
        "file": "docs/templates/03-judge-calibration-and-degeneracy-gate.md",
        "line": 17,
        "count": 1,
        "detail": "row has 7 cells, header has 5: '| **Signed Residual ($\\\\hat{y}_i - y_i$), $\\\\text{MAE}$, $r$, $\\\\rho$** | Continuous qua"
      },
      {
        "auditor": "tables",
        "kind": "delimiter_mismatch",
        "file": "docs/templates/05-owasp-agentic-redteam-and-release-gates.md",
        "line": 60,
        "count": 1,
        "detail": "delimiter row has 6 cells, header has 8: '| Exception ID | Gate / Slice | Severity | Disposition (`Accept Risk | Defer v"
      },
      {
        "auditor": "tables",
        "kind": "column_mismatch",
        "file": "docs/templates/05-owasp-agentic-redteam-and-release-gates.md",
        "line": 61,
        "count": 1,
        "detail": "row has 7 cells, header has 8: '| `EX-001` | `[Gate / Slice]` | `[P1 | P2]` | `[Disposition]` | `[YYYY-MM-DD]` | `[Name,"
      },
      {
        "auditor": "tables",
        "kind": "column_mismatch",
        "file": "reports/color-token-contrast-audit-2026-12-24.md",
        "line": 65,
        "count": 1,
        "detail": "row has 1 cells, header has 3: '.cs24-toggle,.cs24-tab,.cs24-chip,.av-tab,.kv-meter-bar {border-color: var(--print-line)"
      },
      {
        "auditor": "tables",
        "kind": "column_mismatch",
        "file": "reports/color-token-contrast-audit-2026-12-24.md",
        "line": 67,
        "count": 1,
        "detail": "row has 1 cells, header has 3: '.cs24-toggle,.cs24-tab,.cs24-chip,.av-tab,.kv-meter-bar {color: var(--print-ink)!importa"
      },
      {
        "auditor": "tables",
        "kind": "column_mismatch",
        "file": "reports/color-token-contrast-audit-2026-12-24.md",
        "line": 69,
        "count": 1,
        "detail": "row has 1 cells, header has 3: '.cs24-toggle *,.cs24-tab *,.cs24-chip *,.av-tab *,.kv-meter-bar * {color: var(--print-in"
      },
      {
        "auditor": "tables",
        "kind": "column_mismatch",
        "file": "reports/dark-token-parity-audit.md",
        "line": 32,
        "count": 1,
        "detail": "row has 4 cells, header has 6: '| `site/eval-monitor-studio.css` | 19 | `--s-bg-pattern` | `radial-gradient(960px 440px "
      },
      {
        "auditor": "link_rel",
        "kind": "clean_pass",
        "file": "393 Markdown files",
        "line": 0,
        "count": 0,
        "detail": "0 findings across 1636 Markdown links and 60 HTML anchors (M1=0, M2=0, M3=0)"
      }
    ],
    "auditors": [
      {
        "id": "precision",
        "script": "check_json_precision.py",
        "checked": "258 runs/ files",
        "findings": 4761,
        "rc": 2
      },
      {
        "id": "jsonl",
        "script": "check_jsonl_records.py",
        "checked": "71 files / 2679 recs",
        "findings": 15,
        "rc": 2
      },
      {
        "id": "code",
        "script": "check_md_code_blocks.py",
        "checked": "449 blocks (48 parsed)",
        "findings": 3,
        "rc": 2
      },
      {
        "id": "link_rel",
        "script": "check_md_link_rel.py",
        "checked": "1636 links + 60 <a>",
        "findings": 0,
        "rc": 0
      },
      {
        "id": "tables",
        "script": "check_md_tables.py",
        "checked": "718 tables / 7125 rows",
        "findings": 22,
        "rc": 2
      }
    ]
  },
  "transcript_video_deck": {
    "chapter_cue": {
      "n_files": 8,
      "n_clean": 5,
      "n_findings": 25,
      "total_cues": 33,
      "by_kind": {
        "chapter_gap": 5,
        "cue_overlap": 6,
        "malformed_cue": 7,
        "non_monotonic_cue": 2,
        "non_monotonic_end": 3,
        "nonpositive_duration": 2
      },
      "files": [
        {
          "source": "fixtures/chapter_audit/bad/bad.vtt",
          "clean": false,
          "cues": 6,
          "findings": 9,
          "sample_kind": "chapter_gap"
        },
        {
          "source": "fixtures/chapter_audit/good/good.vtt",
          "clean": true,
          "cues": 5,
          "findings": 0,
          "sample_kind": "clean"
        },
        {
          "source": "fixtures/intro-chapters.vtt",
          "clean": true,
          "cues": 5,
          "findings": 0,
          "sample_kind": "clean"
        },
        {
          "source": "fixtures/transcripts/eval-30s.vtt",
          "clean": true,
          "cues": 3,
          "findings": 0,
          "sample_kind": "clean"
        },
        {
          "source": "fixtures/transcripts/intro-30s.vtt",
          "clean": true,
          "cues": 3,
          "findings": 0,
          "sample_kind": "clean"
        },
        {
          "source": "fixtures/transcripts/redteam-30s.vtt",
          "clean": true,
          "cues": 3,
          "findings": 0,
          "sample_kind": "clean"
        },
        {
          "source": "fixtures/vtt-syntax/clean.vtt",
          "clean": false,
          "cues": 3,
          "findings": 5,
          "sample_kind": "chapter_gap"
        },
        {
          "source": "fixtures/vtt-syntax/defects.vtt",
          "clean": false,
          "cues": 5,
          "findings": 11,
          "sample_kind": "chapter_gap"
        }
      ]
    },
    "transcript_audit": {
      "manifest": "fixtures/transcripts/manifest.json",
      "transcripts_count": 3,
      "words_total": 171,
      "findings_total": 0,
      "ref_wpm": 150,
      "slot_s": 30.0,
      "slot_tolerance_s": 2.0,
      "entries": [
        {
          "slug": "intro-30s",
          "title": "Portfolio intro \u2014 what this site is (fixture)",
          "source": "fixtures/transcripts/intro-30s.vtt",
          "words": 52,
          "sentences": 6,
          "avg_sentence_words": 8.67,
          "flesch_ease": 51.6,
          "filler_total": 0,
          "filler_rate": 0.0,
          "slot_s": 30.0,
          "est_150_s": 20.8,
          "slot_fits": true,
          "target_hits": [
            "portfolio"
          ],
          "targets_missing": [
            "evaluations",
            "traceability"
          ],
          "top_keyword": "line"
        },
        {
          "slug": "redteam-30s",
          "title": "Red-team study \u2014 the three-layer harness (fixture)",
          "source": "fixtures/transcripts/redteam-30s.vtt",
          "words": 57,
          "sentences": 5,
          "avg_sentence_words": 11.4,
          "flesch_ease": 57.2,
          "filler_total": 0,
          "filler_rate": 0.0,
          "slot_s": 30.0,
          "est_150_s": 22.8,
          "slot_fits": true,
          "target_hits": [
            "red-team",
            "judge"
          ],
          "targets_missing": [
            "harness",
            "traceability"
          ],
          "top_keyword": "ledger"
        },
        {
          "slug": "eval-30s",
          "title": "Evaluation pipeline \u2014 evidence over vibes (fixture)",
          "source": "fixtures/transcripts/eval-30s.vtt",
          "words": 62,
          "sentences": 7,
          "avg_sentence_words": 8.86,
          "flesch_ease": 47.7,
          "filler_total": 1,
          "filler_rate": 1.61,
          "slot_s": 30.0,
          "est_150_s": 24.8,
          "slot_fits": true,
          "target_hits": [
            "judge",
            "evidence"
          ],
          "targets_missing": [
            "evaluations"
          ],
          "top_keyword": "exact"
        }
      ]
    },
    "flagship_coverage": {
      "targets_audited": 12,
      "targets_with_card": 11,
      "targets_with_deepdive": 11,
      "targets_with_explainer": 12,
      "registry_tracks": 24,
      "finding_count": 1,
      "missing_target": "eval-monitor-studio.html"
    },
    "video_deepdive": {
      "cards_audited": 50,
      "cards_with_video_trigger": 14,
      "cards_with_deepdive": 50,
      "finding_count": 36
    },
    "rows": [
      {
        "category": "transcript",
        "target": "fixtures/transcripts/intro-30s.vtt",
        "status": "clean",
        "metric": "52w \u00b7 20.8s @150wpm \u00b7 FK 51.6",
        "detail": "Filler 0.0/100w; hits=portfolio; missing=evaluations,traceability"
      },
      {
        "category": "transcript",
        "target": "fixtures/transcripts/redteam-30s.vtt",
        "status": "clean",
        "metric": "57w \u00b7 22.8s @150wpm \u00b7 FK 57.2",
        "detail": "Filler 0.0/100w; hits=red-team,judge; missing=harness,traceability"
      },
      {
        "category": "transcript",
        "target": "fixtures/transcripts/eval-30s.vtt",
        "status": "clean",
        "metric": "62w \u00b7 24.8s @150wpm \u00b7 FK 47.7",
        "detail": "Filler 1.61/100w; hits=judge,evidence; missing=evaluations"
      },
      {
        "category": "chapter_cue",
        "target": "fixtures/chapter_audit/bad/bad.vtt",
        "status": "finding",
        "metric": "9 findings (chapter_gap)",
        "detail": "Fixture defect sweep: 9 findings starting with chapter_gap"
      },
      {
        "category": "chapter_cue",
        "target": "fixtures/chapter_audit/good/good.vtt",
        "status": "clean",
        "metric": "0 findings (clean)",
        "detail": "Clean WebVTT cue schedule"
      },
      {
        "category": "chapter_cue",
        "target": "fixtures/intro-chapters.vtt",
        "status": "clean",
        "metric": "0 findings (clean)",
        "detail": "Clean WebVTT cue schedule"
      },
      {
        "category": "chapter_cue",
        "target": "fixtures/transcripts/eval-30s.vtt",
        "status": "clean",
        "metric": "0 findings (clean)",
        "detail": "Clean WebVTT cue schedule"
      },
      {
        "category": "chapter_cue",
        "target": "fixtures/transcripts/intro-30s.vtt",
        "status": "clean",
        "metric": "0 findings (clean)",
        "detail": "Clean WebVTT cue schedule"
      },
      {
        "category": "chapter_cue",
        "target": "fixtures/transcripts/redteam-30s.vtt",
        "status": "clean",
        "metric": "0 findings (clean)",
        "detail": "Clean WebVTT cue schedule"
      },
      {
        "category": "chapter_cue",
        "target": "fixtures/vtt-syntax/clean.vtt",
        "status": "finding",
        "metric": "5 findings (chapter_gap)",
        "detail": "Fixture defect sweep: 5 findings starting with chapter_gap"
      },
      {
        "category": "chapter_cue",
        "target": "fixtures/vtt-syntax/defects.vtt",
        "status": "finding",
        "metric": "11 findings (chapter_gap)",
        "detail": "Fixture defect sweep: 11 findings starting with chapter_gap"
      },
      {
        "category": "flagship",
        "target": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "status": "clean",
        "metric": "card=Y \u00b7 dive=Y \u00b7 expl=Y",
        "detail": "1 video ref(s)"
      },
      {
        "category": "flagship",
        "target": "case-studies/rdna4-moe-speculative-inference-failover.html",
        "status": "clean",
        "metric": "card=Y \u00b7 dive=Y \u00b7 expl=Y",
        "detail": "1 video ref(s)"
      },
      {
        "category": "flagship",
        "target": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "status": "clean",
        "metric": "card=Y \u00b7 dive=Y \u00b7 expl=Y",
        "detail": "1 video ref(s)"
      },
      {
        "category": "flagship",
        "target": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "status": "clean",
        "metric": "card=Y \u00b7 dive=Y \u00b7 expl=Y",
        "detail": "1 video ref(s)"
      },
      {
        "category": "flagship",
        "target": "case-studies/unified-kv-vulkan-inference-recovery.html",
        "status": "clean",
        "metric": "card=Y \u00b7 dive=Y \u00b7 expl=Y",
        "detail": "1 video ref(s)"
      },
      {
        "category": "flagship",
        "target": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "status": "clean",
        "metric": "card=Y \u00b7 dive=Y \u00b7 expl=Y",
        "detail": "1 video ref(s)"
      },
      {
        "category": "flagship",
        "target": "eval-monitor-studio.html",
        "status": "finding",
        "metric": "card=N \u00b7 dive=N \u00b7 expl=Y",
        "detail": "flagship_card_missing on index.html"
      },
      {
        "category": "flagship",
        "target": "jepa-world-model-latent-prediction-eval.html",
        "status": "clean",
        "metric": "card=Y \u00b7 dive=Y \u00b7 expl=Y",
        "detail": "1 video ref(s)"
      },
      {
        "category": "flagship",
        "target": "jepa-vs-llm-eval-translation-matrix.html",
        "status": "clean",
        "metric": "card=Y \u00b7 dive=Y \u00b7 expl=Y",
        "detail": "1 video ref(s)"
      },
      {
        "category": "flagship",
        "target": "adversarial-guardrail-rag-eval.html",
        "status": "clean",
        "metric": "card=Y \u00b7 dive=Y \u00b7 expl=Y",
        "detail": "1 video ref(s)"
      },
      {
        "category": "flagship",
        "target": "coding-rl-verifiable-rewards-eval.html",
        "status": "clean",
        "metric": "card=Y \u00b7 dive=Y \u00b7 expl=Y",
        "detail": "1 video ref(s)"
      },
      {
        "category": "flagship",
        "target": "safety-eval-pipeline.html",
        "status": "clean",
        "metric": "card=Y \u00b7 dive=Y \u00b7 expl=Y",
        "detail": "1 video ref(s)"
      },
      {
        "category": "video_card",
        "target": "5 Ways JEPA World Models Break LLM Eval Playbooks",
        "status": "finding",
        "metric": "video_trigger_missing",
        "detail": "card exposes no <video> and no data-video/data-preview trigger"
      },
      {
        "category": "video_card",
        "target": "A Safety Eval Pipeline: Toxicity, Bias, Refusal",
        "status": "finding",
        "metric": "video_trigger_missing",
        "detail": "card exposes no <video> and no data-video/data-preview trigger"
      },
      {
        "category": "video_card",
        "target": "Adversarial Guardrail Taxonomy, Multi-Hop RAG Conflict Entailment & Bounded Live Probe",
        "status": "finding",
        "metric": "video_trigger_missing",
        "detail": "card exposes no <video> and no data-video/data-preview trigger"
      },
      {
        "category": "video_card",
        "target": "Adversarial Prompt & Multimodal Injection Guardrails: Precision\u2013Recall vs Hard Negatives",
        "status": "finding",
        "metric": "video_trigger_missing",
        "detail": "card exposes no <video> and no data-video/data-preview trigger"
      },
      {
        "category": "video_card",
        "target": "Auditing a Production Eval Gate Against Negatives",
        "status": "finding",
        "metric": "video_trigger_missing",
        "detail": "card exposes no <video> and no data-video/data-preview trigger"
      },
      {
        "category": "video_card",
        "target": "Building a Negative-Enriched Golden Set and Wiring It Into a Runnable Gate",
        "status": "finding",
        "metric": "video_trigger_missing",
        "detail": "card exposes no <video> and no data-video/data-preview trigger"
      },
      {
        "category": "video_card",
        "target": "Can Your Judge Make the Same Call Twice? (And How to Catch a Degenerate One)",
        "status": "finding",
        "metric": "video_trigger_missing",
        "detail": "card exposes no <video> and no data-video/data-preview trigger"
      },
      {
        "category": "video_card",
        "target": "Catching Single-Reference Embedding Blind Spots in Generative Video QA via Decoy Rosters & Attribute-Grounded VLM Judges",
        "status": "finding",
        "metric": "video_trigger_missing",
        "detail": "card exposes no <video> and no data-video/data-preview trigger"
      }
    ],
    "auditors": [
      {
        "id": "ChapterCue",
        "script": "check_chapter_cue_audit.py",
        "checked": "8 VTT / 33 cues",
        "findings": 25,
        "rc": 2
      },
      {
        "id": "Transcript",
        "script": "transcript_audit.py",
        "checked": "3 scripts / 171w",
        "findings": 0,
        "rc": 0
      },
      {
        "id": "FlagshipExp",
        "script": "check_flagship_explainer_coverage.py",
        "checked": "12 targets / 24 tracks",
        "findings": 1,
        "rc": 1
      },
      {
        "id": "VideoDeepDive",
        "script": "check_video_deepdive_coverage.py",
        "checked": "50 cards (14 video)",
        "findings": 36,
        "rc": 1
      }
    ]
  },
  "judge_kv_shots": {
    "judge_drift": {
      "check_rc": 1,
      "cli_rc": 2,
      "decision": "block",
      "score": 204,
      "counts": {
        "checkpoints": 2,
        "flip_pairs": 11,
        "flips": 4,
        "items": 6,
        "judgments": 43,
        "raters": 3,
        "signals_block": 5,
        "signals_warn": 0
      },
      "reliability": {
        "alpha": 0.42056074766355145,
        "band": "unreliable",
        "pairable_items": 6,
        "raters": 3
      },
      "position_flip_rate": 0.3636,
      "position_flips": 4,
      "position_pairs": 11,
      "agreement": [
        {
          "alpha": 0.7272727272727273,
          "kappa": 0.7058823529411765,
          "rater_a": "human-marco",
          "rater_b": "judge-alpha",
          "shared_items": 5
        },
        {
          "alpha": 0.25,
          "kappa": 0.25,
          "rater_a": "human-marco",
          "rater_b": "judge-beta",
          "shared_items": 6
        },
        {
          "alpha": 0.3793103448275862,
          "kappa": 0.33333333333333326,
          "rater_a": "judge-alpha",
          "rater_b": "judge-beta",
          "shared_items": 5
        }
      ],
      "rubrics": [
        {
          "alpha": 0.42056074766355145,
          "alpha_delta": null,
          "band": "unreliable",
          "pairable_items": 6,
          "raters": 3,
          "variant": "ab-order"
        },
        {
          "alpha": 0.4301470588235293,
          "alpha_delta": 0.009586311159977878,
          "band": "unreliable",
          "pairable_items": 6,
          "raters": 3,
          "variant": "ba-order"
        },
        {
          "alpha": -0.1588785046728971,
          "alpha_delta": -0.5794392523364486,
          "band": "unreliable",
          "pairable_items": 6,
          "raters": 3,
          "variant": "file-order"
        },
        {
          "alpha": -0.5,
          "alpha_delta": -0.9205607476635514,
          "band": "unreliable",
          "pairable_items": 5,
          "raters": 3,
          "variant": "drop-ties"
        }
      ],
      "checkpoints": [
        {
          "alpha": -0.1588785046728971,
          "alpha_drift": null,
          "flip_pairs": 11,
          "flip_rate": 0.36363636363636365,
          "flips": 4,
          "judgments": 28,
          "mean_longer_win_rate": 0.5833333333333334,
          "name": "baseline",
          "pairable_items": 6,
          "raters": 3
        },
        {
          "alpha": 1.0,
          "alpha_drift": 1.158878504672897,
          "flip_pairs": 6,
          "flip_rate": 0.0,
          "flips": 0,
          "judgments": 15,
          "mean_longer_win_rate": 1.0,
          "name": "run-2",
          "pairable_items": 3,
          "raters": 3
        }
      ]
    },
    "kv_slo": {
      "check_rc": 1,
      "verdict": "VIOLATED",
      "slo": {
        "pressure_warn_pct": 80.0,
        "tpot_slo_ms": 50.0,
        "ttft_slo_ms": 500.0
      },
      "summary": {
        "blank_lines": 1,
        "prefix_degraded": true,
        "pressure_warnings": 5,
        "rejected": 4,
        "requests": 14,
        "tpot_ms": {
          "max": 61.3,
          "mean": 39.4,
          "n": 13,
          "p50": 39.8,
          "p95": 61.3,
          "p99": 61.3
        },
        "tpot_violations": 2,
        "ttft_ms": {
          "max": 640.0,
          "mean": 129.8,
          "n": 14,
          "p50": 61.0,
          "p95": 640.0,
          "p99": 640.0
        },
        "ttft_violations": 1
      },
      "rejected_count": 4,
      "hosts": [
        {
          "host": "firetoad",
          "pressure_warnings": 2,
          "requests": 4,
          "tpot_mean_ms": 36.0,
          "tpot_violations": 0,
          "ttft_mean_ms": 94.0,
          "ttft_violations": 0
        },
        {
          "host": "kingboo",
          "pressure_warnings": 1,
          "requests": 3,
          "tpot_mean_ms": 40.0,
          "tpot_violations": 1,
          "ttft_mean_ms": 67.3,
          "ttft_violations": 0
        },
        {
          "host": "mario",
          "pressure_warnings": 1,
          "requests": 3,
          "tpot_mean_ms": 44.7,
          "tpot_violations": 1,
          "ttft_mean_ms": 112.1,
          "ttft_violations": 0
        },
        {
          "host": "windtoad",
          "pressure_warnings": 1,
          "requests": 4,
          "tpot_mean_ms": 37.5,
          "tpot_violations": 0,
          "ttft_mean_ms": 225.8,
          "ttft_violations": 1
        }
      ],
      "prefix_buckets": [
        {
          "bucket": 1,
          "mean_hit_rate": 0.8,
          "requests": 3
        },
        {
          "bucket": 2,
          "mean_hit_rate": 0.8,
          "requests": 4
        },
        {
          "bucket": 3,
          "mean_hit_rate": 0.8,
          "requests": 3
        },
        {
          "bucket": 4,
          "mean_hit_rate": 0.2355,
          "requests": 4
        }
      ],
      "rows": [
        {
          "cached_tokens": 600,
          "host": "firetoad",
          "kv_pressure_pct": 35.0,
          "latency_ms": 1571.5,
          "model": "qwen4-35b-a3b",
          "output_tokens": 64,
          "prefix_hit_rate": 0.8,
          "pressure_warning": false,
          "prompt_tokens": 750,
          "request_id": "r02",
          "tpot_ms": 24.6,
          "tpot_violation": false,
          "ttft_ms": 21.7,
          "ttft_violation": false
        },
        {
          "cached_tokens": 1280,
          "host": "firetoad",
          "kv_pressure_pct": 56.9,
          "latency_ms": 4065.2,
          "model": "qwen4-35b-a3b",
          "output_tokens": 112,
          "prefix_hit_rate": 0.8,
          "pressure_warning": false,
          "prompt_tokens": 1600,
          "request_id": "r06",
          "tpot_ms": 36.1,
          "tpot_violation": false,
          "ttft_ms": 58.1,
          "ttft_violation": false
        },
        {
          "cached_tokens": 1032,
          "host": "firetoad",
          "kv_pressure_pct": 90.6,
          "latency_ms": 3453.0,
          "model": "qwen4-35b-a3b",
          "output_tokens": 72,
          "prefix_hit_rate": 0.172,
          "pressure_warning": true,
          "prompt_tokens": 6000,
          "request_id": "r10",
          "tpot_ms": 47.3,
          "tpot_violation": false,
          "ttft_ms": 94.7,
          "ttft_violation": false
        },
        {
          "cached_tokens": 2400,
          "host": "firetoad",
          "kv_pressure_pct": 100.0,
          "latency_ms": 260.0,
          "model": "qwen4-35b-a3b",
          "output_tokens": 1,
          "prefix_hit_rate": 0.8,
          "pressure_warning": true,
          "prompt_tokens": 3000,
          "request_id": "r14",
          "tpot_ms": null,
          "tpot_violation": false,
          "ttft_ms": 201.6,
          "ttft_violation": false
        },
        {
          "cached_tokens": 800,
          "host": "kingboo",
          "kv_pressure_pct": 42.5,
          "latency_ms": 2683.9,
          "model": "qwen4-35b-a3b",
          "output_tokens": 96,
          "prefix_hit_rate": 0.8,
          "pressure_warning": false,
          "prompt_tokens": 1000,
          "request_id": "r03",
          "tpot_ms": 27.9,
          "tpot_violation": false,
          "ttft_ms": 33.4,
          "ttft_violation": false
        },
        {
          "cached_tokens": 1440,
          "host": "kingboo",
          "kv_pressure_pct": 61.3,
          "latency_ms": 2568.4,
          "model": "qwen4-35b-a3b",
          "output_tokens": 64,
          "prefix_hit_rate": 0.8,
          "pressure_warning": false,
          "prompt_tokens": 1800,
          "request_id": "r07",
          "tpot_ms": 39.8,
          "tpot_violation": false,
          "ttft_ms": 61.0,
          "ttft_violation": false
        },
        {
          "cached_tokens": 0,
          "host": "kingboo",
          "kv_pressure_pct": 95.3,
          "latency_ms": 5082.65,
          "model": "qwen4-35b-a3b",
          "output_tokens": 96,
          "prefix_hit_rate": 0.0,
          "pressure_warning": true,
          "prompt_tokens": 10000,
          "request_id": "r11",
          "tpot_ms": 52.37,
          "tpot_violation": true,
          "ttft_ms": 107.5,
          "ttft_violation": false
        },
        {
          "cached_tokens": 960,
          "host": "mario",
          "kv_pressure_pct": 47.5,
          "latency_ms": 3880.3,
          "model": "qwen4-35b-a3b",
          "output_tokens": 128,
          "prefix_hit_rate": 0.8,
          "pressure_warning": false,
          "prompt_tokens": 1200,
          "request_id": "r04",
          "tpot_ms": 30.2,
          "tpot_violation": false,
          "ttft_ms": 44.9,
          "ttft_violation": false
        },
        {
          "cached_tokens": 1600,
          "host": "mario",
          "kv_pressure_pct": 67.0,
          "latency_ms": 4125.7,
          "model": "qwen4-35b-a3b",
          "output_tokens": 96,
          "prefix_hit_rate": 0.8,
          "pressure_warning": false,
          "prompt_tokens": 2000,
          "request_id": "r08",
          "tpot_ms": 42.5,
          "tpot_violation": false,
          "ttft_ms": 88.2,
          "ttft_violation": false
        },
        {
          "cached_tokens": 2100,
          "host": "mario",
          "kv_pressure_pct": 98.4,
          "latency_ms": 4065.0,
          "model": "qwen4-35b-a3b",
          "output_tokens": 64,
          "prefix_hit_rate": 0.42,
          "pressure_warning": true,
          "prompt_tokens": 5000,
          "request_id": "r12",
          "tpot_ms": 61.3,
          "tpot_violation": true,
          "ttft_ms": 203.1,
          "ttft_violation": false
        },
        {
          "cached_tokens": 400,
          "host": "windtoad",
          "kv_pressure_pct": 30.0,
          "latency_ms": 1018.1,
          "model": "qwen4-35b-a3b",
          "output_tokens": 48,
          "prefix_hit_rate": 0.8,
          "pressure_warning": false,
          "prompt_tokens": 500,
          "request_id": "r01",
          "tpot_ms": 21.4,
          "tpot_violation": false,
          "ttft_ms": 12.3,
          "ttft_violation": false
        },
        {
          "cached_tokens": 1120,
          "host": "windtoad",
          "kv_pressure_pct": 51.2,
          "latency_ms": 2714.9,
          "model": "qwen4-35b-a3b",
          "output_tokens": 80,
          "prefix_hit_rate": 0.8,
          "pressure_warning": false,
          "prompt_tokens": 1400,
          "request_id": "r05",
          "tpot_ms": 33.7,
          "tpot_violation": false,
          "ttft_ms": 52.6,
          "ttft_violation": false
        },
        {
          "cached_tokens": 2800,
          "host": "windtoad",
          "kv_pressure_pct": 85.9,
          "latency_ms": 7763.2,
          "model": "qwen4-35b-a3b",
          "output_tokens": 160,
          "prefix_hit_rate": 0.35,
          "pressure_warning": true,
          "prompt_tokens": 8000,
          "request_id": "r09",
          "tpot_ms": 44.8,
          "tpot_violation": false,
          "ttft_ms": 640.0,
          "ttft_violation": true
        },
        {
          "cached_tokens": 1920,
          "host": "windtoad",
          "kv_pressure_pct": 72.4,
          "latency_ms": 4539.7,
          "model": "qwen4-35b-a3b",
          "output_tokens": 88,
          "prefix_hit_rate": 0.8,
          "pressure_warning": false,
          "prompt_tokens": 2400,
          "request_id": "r13",
          "tpot_ms": 49.9,
          "tpot_violation": false,
          "ttft_ms": 198.4,
          "ttft_violation": false
        }
      ]
    },
    "portfolio_shots": {
      "default_rows": 48,
      "default_findings": 21,
      "default_by_finding": {
        "F1": 2,
        "F2": 18,
        "F3": 1
      },
      "default_advisories": 39,
      "default_by_advisory": {
        "A1": 2,
        "A2": 14,
        "A4": 14,
        "A5": 9
      },
      "og_sample_count": 7,
      "og_sample_clean": 7,
      "og_rows": [
        {
          "path": "site/media/social/og/benchmark-repro-oss-lab.png",
          "bytes": 61049,
          "width": 1200,
          "height": 630,
          "aspect": 1.9048,
          "colors": 2067,
          "contrast": 17.73,
          "status": "clean"
        },
        {
          "path": "site/media/social/og/index.png",
          "bytes": 89255,
          "width": 1200,
          "height": 630,
          "aspect": 1.9048,
          "colors": 3137,
          "contrast": 17.28,
          "status": "clean"
        },
        {
          "path": "site/media/social/og/jsonld-sitemap-readability-lab.png",
          "bytes": 54354,
          "width": 1200,
          "height": 630,
          "aspect": 1.9048,
          "colors": 2218,
          "contrast": 17.73,
          "status": "clean"
        },
        {
          "path": "site/media/social/og/mobile-cls-weight-a11y-lab.png",
          "bytes": 77511,
          "width": 1200,
          "height": 630,
          "aspect": 1.9048,
          "colors": 3216,
          "contrast": 17.73,
          "status": "clean"
        },
        {
          "path": "site/media/social/og/print-checklist.png",
          "bytes": 85978,
          "width": 1200,
          "height": 630,
          "aspect": 1.9048,
          "colors": 3246,
          "contrast": 18.27,
          "status": "clean"
        },
        {
          "path": "site/media/social/og/responsive-srcset-fieldset-lab.png",
          "bytes": 65347,
          "width": 1200,
          "height": 630,
          "aspect": 1.9048,
          "colors": 2043,
          "contrast": 17.73,
          "status": "clean"
        },
        {
          "path": "site/media/social/og/video-og-link-aspect-lab.png",
          "bytes": 58540,
          "width": 1200,
          "height": 630,
          "aspect": 1.9048,
          "colors": 1952,
          "contrast": 17.73,
          "status": "clean"
        }
      ],
      "top_findings": [
        {
          "code": "F1",
          "path": "runs/wave386-walkthrough-cards/mobile-390.png",
          "detail": "2231121 bytes >= 524288"
        },
        {
          "code": "F1",
          "path": "runs/wave391-jepa-walkthrough/desktop-1280.png",
          "detail": "616179 bytes >= 524288"
        },
        {
          "code": "F2",
          "path": "runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.png",
          "detail": "1952x1312 over 1920px dimension cap"
        },
        {
          "code": "F2",
          "path": "runs/jepa-real-weights-eval/jepa_clutter_temporal_comparison.png",
          "detail": "2239x1233 over 1920px dimension cap"
        },
        {
          "code": "F2",
          "path": "runs/jepa-real-weights-eval/jepa_occlusion_rankme_anisotropy.png",
          "detail": "2239x1233 over 1920px dimension cap"
        },
        {
          "code": "F2",
          "path": "runs/jepa-world-model-eval/chart_jepa_vs_recon.png",
          "detail": "2160x1476 over 1920px dimension cap"
        },
        {
          "code": "F2",
          "path": "runs/jepa-world-model-eval/chart_occlusion_and_flops.png",
          "detail": "2016x756 over 1920px dimension cap"
        },
        {
          "code": "F2",
          "path": "runs/moe-kv-slo-eval/charts/chart_latency_percentiles.png",
          "detail": "2700x828 over 1920px dimension cap"
        },
        {
          "code": "F2",
          "path": "runs/test-time-compute-eval/chart_ttc_scaling.png",
          "detail": "2232x1512 over 1920px dimension cap"
        },
        {
          "code": "F2",
          "path": "runs/test-time-compute-eval/chart_verifier_economics.png",
          "detail": "2088x828 over 1920px dimension cap"
        }
      ]
    },
    "rows": [
      {
        "surface": "kv_slo",
        "item": "r02 (firetoad)",
        "status": "clean",
        "metric": "TTFT 21.7ms \u00b7 TPOT 24.6ms \u00b7 KV 35.0%",
        "detail": "prompt=750 cached=600 hit=80.0% model=qwen4-35b-a3b"
      },
      {
        "surface": "kv_slo",
        "item": "r06 (firetoad)",
        "status": "clean",
        "metric": "TTFT 58.1ms \u00b7 TPOT 36.1ms \u00b7 KV 56.9%",
        "detail": "prompt=1600 cached=1280 hit=80.0% model=qwen4-35b-a3b"
      },
      {
        "surface": "kv_slo",
        "item": "r10 (firetoad)",
        "status": "warn",
        "metric": "TTFT 94.7ms \u00b7 TPOT 47.3ms \u00b7 KV 90.6%",
        "detail": "prompt=6000 cached=1032 hit=17.2% model=qwen4-35b-a3b"
      },
      {
        "surface": "kv_slo",
        "item": "r14 (firetoad)",
        "status": "warn",
        "metric": "TTFT 201.6ms \u00b7 TPOT Nonems \u00b7 KV 100.0%",
        "detail": "prompt=3000 cached=2400 hit=80.0% model=qwen4-35b-a3b"
      },
      {
        "surface": "kv_slo",
        "item": "r03 (kingboo)",
        "status": "clean",
        "metric": "TTFT 33.4ms \u00b7 TPOT 27.9ms \u00b7 KV 42.5%",
        "detail": "prompt=1000 cached=800 hit=80.0% model=qwen4-35b-a3b"
      },
      {
        "surface": "kv_slo",
        "item": "r07 (kingboo)",
        "status": "clean",
        "metric": "TTFT 61.0ms \u00b7 TPOT 39.8ms \u00b7 KV 61.3%",
        "detail": "prompt=1800 cached=1440 hit=80.0% model=qwen4-35b-a3b"
      },
      {
        "surface": "kv_slo",
        "item": "r11 (kingboo)",
        "status": "violation",
        "metric": "TTFT 107.5ms \u00b7 TPOT 52.37ms \u00b7 KV 95.3%",
        "detail": "prompt=10000 cached=0 hit=0.0% model=qwen4-35b-a3b"
      },
      {
        "surface": "kv_slo",
        "item": "r04 (mario)",
        "status": "clean",
        "metric": "TTFT 44.9ms \u00b7 TPOT 30.2ms \u00b7 KV 47.5%",
        "detail": "prompt=1200 cached=960 hit=80.0% model=qwen4-35b-a3b"
      },
      {
        "surface": "kv_slo",
        "item": "r08 (mario)",
        "status": "clean",
        "metric": "TTFT 88.2ms \u00b7 TPOT 42.5ms \u00b7 KV 67.0%",
        "detail": "prompt=2000 cached=1600 hit=80.0% model=qwen4-35b-a3b"
      },
      {
        "surface": "kv_slo",
        "item": "r12 (mario)",
        "status": "violation",
        "metric": "TTFT 203.1ms \u00b7 TPOT 61.3ms \u00b7 KV 98.4%",
        "detail": "prompt=5000 cached=2100 hit=42.0% model=qwen4-35b-a3b"
      },
      {
        "surface": "kv_slo",
        "item": "r01 (windtoad)",
        "status": "clean",
        "metric": "TTFT 12.3ms \u00b7 TPOT 21.4ms \u00b7 KV 30.0%",
        "detail": "prompt=500 cached=400 hit=80.0% model=qwen4-35b-a3b"
      },
      {
        "surface": "kv_slo",
        "item": "r05 (windtoad)",
        "status": "clean",
        "metric": "TTFT 52.6ms \u00b7 TPOT 33.7ms \u00b7 KV 51.2%",
        "detail": "prompt=1400 cached=1120 hit=80.0% model=qwen4-35b-a3b"
      },
      {
        "surface": "kv_slo",
        "item": "r09 (windtoad)",
        "status": "violation",
        "metric": "TTFT 640.0ms \u00b7 TPOT 44.8ms \u00b7 KV 85.9%",
        "detail": "prompt=8000 cached=2800 hit=35.0% model=qwen4-35b-a3b"
      },
      {
        "surface": "kv_slo",
        "item": "r13 (windtoad)",
        "status": "clean",
        "metric": "TTFT 198.4ms \u00b7 TPOT 49.9ms \u00b7 KV 72.4%",
        "detail": "prompt=2400 cached=1920 hit=80.0% model=qwen4-35b-a3b"
      },
      {
        "surface": "judge_drift",
        "item": "human-marco vs judge-alpha",
        "status": "clean",
        "metric": "kappa=0.706 \u00b7 alpha=0.727 (n=5)",
        "detail": "Pairwise inter-rater reliability from judge-drift-check --fixture"
      },
      {
        "surface": "judge_drift",
        "item": "human-marco vs judge-beta",
        "status": "violation",
        "metric": "kappa=0.250 \u00b7 alpha=0.250 (n=6)",
        "detail": "Pairwise inter-rater reliability from judge-drift-check --fixture"
      },
      {
        "surface": "judge_drift",
        "item": "judge-alpha vs judge-beta",
        "status": "violation",
        "metric": "kappa=0.333 \u00b7 alpha=0.379 (n=5)",
        "detail": "Pairwise inter-rater reliability from judge-drift-check --fixture"
      },
      {
        "surface": "judge_drift",
        "item": "rubric:ab-order",
        "status": "violation",
        "metric": "alpha=0.421 (unreliable)",
        "detail": "alpha_delta=baseline across 6 pairable items"
      },
      {
        "surface": "judge_drift",
        "item": "rubric:ba-order",
        "status": "violation",
        "metric": "alpha=0.430 (unreliable)",
        "detail": "alpha_delta=0.009586311159977878 across 6 pairable items"
      },
      {
        "surface": "judge_drift",
        "item": "rubric:file-order",
        "status": "violation",
        "metric": "alpha=-0.159 (unreliable)",
        "detail": "alpha_delta=-0.5794392523364486 across 6 pairable items"
      },
      {
        "surface": "judge_drift",
        "item": "rubric:drop-ties",
        "status": "violation",
        "metric": "alpha=-0.500 (unreliable)",
        "detail": "alpha_delta=-0.9205607476635514 across 5 pairable items"
      },
      {
        "surface": "portfolio_shots",
        "item": "runs/wave386-walkthrough-cards/mobile-390.png",
        "status": "violation",
        "metric": "F1",
        "detail": "2231121 bytes >= 524288"
      },
      {
        "surface": "portfolio_shots",
        "item": "runs/wave391-jepa-walkthrough/desktop-1280.png",
        "status": "violation",
        "metric": "F1",
        "detail": "616179 bytes >= 524288"
      },
      {
        "surface": "portfolio_shots",
        "item": "runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.png",
        "status": "violation",
        "metric": "F2",
        "detail": "1952x1312 over 1920px dimension cap"
      },
      {
        "surface": "portfolio_shots",
        "item": "runs/jepa-real-weights-eval/jepa_clutter_temporal_comparison.png",
        "status": "violation",
        "metric": "F2",
        "detail": "2239x1233 over 1920px dimension cap"
      },
      {
        "surface": "portfolio_shots",
        "item": "runs/jepa-real-weights-eval/jepa_occlusion_rankme_anisotropy.png",
        "status": "violation",
        "metric": "F2",
        "detail": "2239x1233 over 1920px dimension cap"
      },
      {
        "surface": "portfolio_shots",
        "item": "runs/jepa-world-model-eval/chart_jepa_vs_recon.png",
        "status": "violation",
        "metric": "F2",
        "detail": "2160x1476 over 1920px dimension cap"
      },
      {
        "surface": "portfolio_shots",
        "item": "site/media/social/og/benchmark-repro-oss-lab.png",
        "status": "clean",
        "metric": "1200x630 \u00b7 59.6 KB \u00b7 17.73:1",
        "detail": "OG social card passes F1-F5 dimensions, byte cap, and WCAG contrast floor"
      },
      {
        "surface": "portfolio_shots",
        "item": "site/media/social/og/index.png",
        "status": "clean",
        "metric": "1200x630 \u00b7 87.2 KB \u00b7 17.28:1",
        "detail": "OG social card passes F1-F5 dimensions, byte cap, and WCAG contrast floor"
      },
      {
        "surface": "portfolio_shots",
        "item": "site/media/social/og/jsonld-sitemap-readability-lab.png",
        "status": "clean",
        "metric": "1200x630 \u00b7 53.1 KB \u00b7 17.73:1",
        "detail": "OG social card passes F1-F5 dimensions, byte cap, and WCAG contrast floor"
      },
      {
        "surface": "portfolio_shots",
        "item": "site/media/social/og/mobile-cls-weight-a11y-lab.png",
        "status": "clean",
        "metric": "1200x630 \u00b7 75.7 KB \u00b7 17.73:1",
        "detail": "OG social card passes F1-F5 dimensions, byte cap, and WCAG contrast floor"
      }
    ]
  }
};
