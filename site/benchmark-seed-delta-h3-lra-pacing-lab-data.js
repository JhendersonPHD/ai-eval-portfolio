// Static zero-CDN telemetry dataset for site/benchmark-seed-delta-h3-lra-pacing-lab.html (PF-62 / W129-2).
// Generated offline ($0.00 spend) from tools/check_benchmark_seed_fields.py (W342),
// tools/build_eval_delta_summary_md.py (W343), scripts/jsonld_node_summary_cli.py (W344 schema v2 / 5a040e3),
// reports/{benchmark-seed-fields-audit,eval-delta-summary-audit,jsonld-inventory}.{json,md},
// and 4 SFW h3-clips CLIs (W813 caption CPS, W814 audio peak/LRA, safe-title, transition pacing).
// Zero absolute host paths, zero RFC1918/CGNAT IPs, line comments only.
window.BENCHMARK_SEED_DELTA_H3_DATA = {
  "schema": "l3-portfolio/benchmark-seed-delta-h3-lra-pacing-lab-data/v1",
  "feature_id": "PF-62",
  "wave": "W129-2",
  "generated_date": "2026-12-25",
  "spend_usd": 0.0,
  "pii_paths": 0,
  "n_clis_wired": 7,
  "n_tools_wired": 2,
  "n_scripts_wired": 1,
  "n_h3_wired": 4,
  "n_reports_wired": 6,
  "tools_lines_total": 769,
  "tools_bytes_total": 34159,
  "scripts_lines_total": 516,
  "scripts_bytes_total": 22184,
  "h3_lines_total": 2577,
  "h3_bytes_total": 120952,
  "all_clis_lines_total": 3862,
  "all_clis_bytes_total": 177295,
  "reports_lines_total": 6756,
  "reports_bytes_total": 236655,
  "search_sync": {
    "previous_count": 115,
    "new_count": 118,
    "added_labs": [
      "table-wrap-grid-lazy-button-type-lab.html",
      "landmark-font-og-print-anchor-governance-lab.html",
      "benchmark-seed-delta-h3-lra-pacing-lab.html"
    ]
  },
  "coverage_baseline": {
    "tools_min_floor": 255,
    "tools_live_count": 374,
    "inner_scripts_min_floor": 220,
    "inner_scripts_live_count": 222,
    "h3_clips_min_floor": 70,
    "h3_clips_live_count": 79
  },
  "provenance": {
    "w344_dedup_note": "Disk-verified deduplication: tools/list_jsonld_types_md.py (7e92d6b) was reverted cleanly in 80bfa22 and folded into scripts/jsonld_node_summary_cli.py (W344 schema v2, commit 5a040e3) with --types allow-list, explicit page args, and filters key.",
    "synthetic_probes": "Zero-hit error laws (W343 G2/G3/G4/A3, W344 N1 unparseable, W813 cue_under_hold/overlap, H3-TP seam_gap) and interactive threshold/LRA sweeps are explicitly labeled synthetic contract probes."
  },
  "clis": [
    {
      "wave": "W342",
      "view_id": "benchmark-seed-fields-lab",
      "bucket": "tools",
      "name": "check_benchmark_seed_fields.py",
      "rel_path": "tools/check_benchmark_seed_fields.py",
      "lines": 326,
      "bytes": 14220,
      "summary": "Declared-provenance gate for runs/ JSON manifests (E0 unparseable, E1 seed, E2 model, E3 sample-n, E4 malformed; A1 null_seed_with_policy, A2 non_dict_manifest).",
      "cmd": "python3 tools/check_benchmark_seed_fields.py --root runs --json"
    },
    {
      "wave": "W343",
      "view_id": "eval-delta-summary-lab",
      "bucket": "tools",
      "name": "build_eval_delta_summary_md.py",
      "rel_path": "tools/build_eval_delta_summary_md.py",
      "lines": 443,
      "bytes": 19939,
      "summary": "Deterministic baseline vs candidate benchmark JSON comparator emitting GFM delta tables + JSON sidecar (G1 regression >5%, G2 unpaired, G3 non-finite, G4 zero-baseline; A1-A3).",
      "cmd": "python3 tools/build_eval_delta_summary_md.py --baseline runs/text-judge-consistency/results_hosted_loose.json --candidate runs/text-judge-consistency/results_hosted_strict.json --title \"hosted judge: loose vs strict\" --json"
    },
    {
      "wave": "W344",
      "view_id": "jsonld-slice-v2-lab",
      "bucket": "scripts",
      "name": "jsonld_node_summary_cli.py",
      "rel_path": "scripts/jsonld_node_summary_cli.py",
      "lines": 516,
      "bytes": 22184,
      "summary": "Schema v2 site-wide JSON-LD @type census & slice CLI (5a040e3; deduped fork 7e92d6b reverted in 80bfa22): --types allow-list, explicit page args, declared vs embedded depth walk, filters key.",
      "cmd": "python3 scripts/jsonld_node_summary_cli.py --types WebApplication --json"
    },
    {
      "wave": "W813",
      "view_id": "h3-cps-lra-safe-pacing-lab",
      "bucket": "h3-clips",
      "name": "clip_caption_cps_budget_cli.py",
      "rel_path": "h3-clips/clip_caption_cps_budget_cli.py",
      "lines": 709,
      "bytes": 30321,
      "summary": "SFW H3 SRT caption CPS budget + Netflix 2-frame gap (0.083s) + W813 P9 min-hold (0.833s / 20f@24fps) & corpus mean-CPS auditor.",
      "cmd": "python3 ../h3-clips/clip_caption_cps_budget_cli.py --json"
    },
    {
      "wave": "W814",
      "view_id": "h3-cps-lra-safe-pacing-lab",
      "bucket": "h3-clips",
      "name": "clip_audio_peak_margin_cli.py",
      "rel_path": "h3-clips/clip_audio_peak_margin_cli.py",
      "lines": 609,
      "bytes": 29969,
      "summary": "SFW H3 audio true-peak (-0.5 dBFS), loudness window (-18..-9 LUFS), sibling drift parity & W814 P9 10.0 LU MaxLRA dynamics-band gate.",
      "cmd": "python3 ../h3-clips/clip_audio_peak_margin_cli.py --json"
    },
    {
      "wave": "H3-ST",
      "view_id": "h3-cps-lra-safe-pacing-lab",
      "bucket": "h3-clips",
      "name": "clip_aspect_safe_title_cli.py",
      "rel_path": "h3-clips/clip_aspect_safe_title_cli.py",
      "lines": 613,
      "bytes": 29594,
      "summary": "SFW H3 16:9 / 9:16 cross-aspect safe-title margin (5%/6%), lower-third band, center-offset & collision auditor.",
      "cmd": "python3 ../h3-clips/clip_aspect_safe_title_cli.py --json"
    },
    {
      "wave": "H3-TP",
      "view_id": "h3-cps-lra-safe-pacing-lab",
      "bucket": "h3-clips",
      "name": "clip_transition_pacing_cli.py",
      "rel_path": "h3-clips/clip_transition_pacing_cli.py",
      "lines": 646,
      "bytes": 31068,
      "summary": "SFW H3 shot-duration cadence, 2.0s hook cap, 1.0s jump-cut floor, cadence slope (<=0.25 s/shot) & P9 seam-continuity auditor.",
      "cmd": "python3 ../h3-clips/clip_transition_pacing_cli.py --json"
    }
  ],
  "reports": [
    {
      "wave": "W342",
      "name": "benchmark-seed-fields-audit.json",
      "rel_path": "reports/benchmark-seed-fields-audit.json",
      "lines": 2831,
      "bytes": 81938
    },
    {
      "wave": "W342",
      "name": "benchmark-seed-fields-audit.md",
      "rel_path": "reports/benchmark-seed-fields-audit.md",
      "lines": 588,
      "bytes": 57167
    },
    {
      "wave": "W343",
      "name": "eval-delta-summary-audit.json",
      "rel_path": "reports/eval-delta-summary-audit.json",
      "lines": 714,
      "bytes": 16347
    },
    {
      "wave": "W343",
      "name": "eval-delta-summary-audit.md",
      "rel_path": "reports/eval-delta-summary-audit.md",
      "lines": 108,
      "bytes": 8106
    },
    {
      "wave": "W344-v1",
      "name": "jsonld-inventory.json",
      "rel_path": "reports/jsonld-inventory.json",
      "lines": 2257,
      "bytes": 50289
    },
    {
      "wave": "W344-v1",
      "name": "jsonld-inventory.md",
      "rel_path": "reports/jsonld-inventory.md",
      "lines": 258,
      "bytes": 22808
    }
  ],
  "w342": {
    "report_meta": {
      "schema": "l3-portfolio/benchmark-seed-fields/v1",
      "files_scanned": 231,
      "manifests": 213,
      "unparseable": 2,
      "findings_total": 564,
      "errors_total": 542,
      "advisories_total": 22,
      "unique_files_with_findings": 212,
      "by_code": {
        "A1": 21,
        "A2": 1,
        "E0": 2,
        "E1": 169,
        "E2": 174,
        "E3": 194,
        "E4": 3
      }
    },
    "laws": [
      {
        "code": "E0",
        "severity": "error",
        "name": "unparseable_json",
        "count": 2,
        "rule": "Every JSON file under runs/ must parse as valid JSON; HTML error pages or truncated files fail closed."
      },
      {
        "code": "E1",
        "severity": "error",
        "name": "seed_missing",
        "count": 169,
        "rule": "Eval manifest must declare a seed-like key anywhere in tree or top-level seed_policy disclosure."
      },
      {
        "code": "E2",
        "severity": "error",
        "name": "model_missing",
        "count": 174,
        "rule": "Eval manifest must declare a model-like identifier key carrying a non-empty model string."
      },
      {
        "code": "E3",
        "severity": "error",
        "name": "sample_n_missing",
        "count": 194,
        "rule": "Eval manifest must declare a positive sample count (n_items/sample_size/samples array)."
      },
      {
        "code": "E4",
        "severity": "error",
        "name": "malformed_value",
        "count": 3,
        "rule": "Seed must be non-negative int (not bool/float/<0); model cannot be bare count; sample_n > 0."
      },
      {
        "code": "A1",
        "severity": "advisory",
        "name": "null_seed_with_policy",
        "count": 21,
        "rule": "Null seed explicitly disclosed by top-level seed_policy string (promoted to error under --strict)."
      },
      {
        "code": "A2",
        "severity": "advisory",
        "name": "non_dict_manifest",
        "count": 1,
        "rule": "Top-level JSON is a list/scalar rather than an object; promoted to error under --strict."
      }
    ],
    "top_manifests": [
      {
        "file": "eval-failure-trend-explorer/results.json",
        "codes": [
          "E0"
        ],
        "total": 1,
        "errors": 1,
        "advisories": 0,
        "sample_message": "not valid JSON: JSONDecodeError: Expecting value: line 1 column 1 (char 0)"
      },
      {
        "file": "eval-pipeline-production/arm_summaries.json",
        "codes": [
          "A2"
        ],
        "total": 1,
        "errors": 0,
        "advisories": 1,
        "sample_message": "top-level list of 5 items"
      },
      {
        "file": "grounding-filter-table/results.json",
        "codes": [
          "E0"
        ],
        "total": 1,
        "errors": 1,
        "advisories": 0,
        "sample_message": "not valid JSON: JSONDecodeError: Expecting value: line 1 column 1 (char 0)"
      },
      {
        "file": "pareto-frontier/pareto_summary.json",
        "codes": [
          "E1",
          "E3",
          "E4"
        ],
        "total": 3,
        "errors": 3,
        "advisories": 0,
        "sample_message": "no seed-like key and no seed_policy disclosure anywhere in the tree"
      },
      {
        "file": "rag-chunk-curve/results.json",
        "codes": [
          "E1",
          "E3",
          "E4"
        ],
        "total": 3,
        "errors": 3,
        "advisories": 0,
        "sample_message": "no seed-like key and no seed_policy disclosure anywhere in the tree"
      },
      {
        "file": "runtime-accuracy-scatter/results.json",
        "codes": [
          "E1",
          "E3",
          "E4"
        ],
        "total": 3,
        "errors": 3,
        "advisories": 0,
        "sample_message": "no seed-like key and no seed_policy disclosure anywhere in the tree"
      },
      {
        "file": "context-cache-explorer/results.json",
        "codes": [
          "A1",
          "E2",
          "E3"
        ],
        "total": 4,
        "errors": 2,
        "advisories": 2,
        "sample_message": "config.SEED=null disclosed by ['seed_policy', 'config.SEED_POLICY']"
      },
      {
        "file": "mobile-390-full-w242/results.json",
        "codes": [
          "A1",
          "E2",
          "E3"
        ],
        "total": 4,
        "errors": 2,
        "advisories": 2,
        "sample_message": "config.SEED=null disclosed by ['config.SEED_POLICY', 'seed_policy']"
      },
      {
        "file": "mobile-390-playwright-w242/results.json",
        "codes": [
          "A1",
          "E2",
          "E3"
        ],
        "total": 4,
        "errors": 2,
        "advisories": 2,
        "sample_message": "config.SEED=null disclosed by ['config.SEED_POLICY', 'seed_policy']"
      },
      {
        "file": "mobile-390-playwright/results.json",
        "codes": [
          "A1",
          "E2",
          "E3"
        ],
        "total": 4,
        "errors": 2,
        "advisories": 2,
        "sample_message": "config.SEED=null disclosed by ['config.SEED_POLICY', 'seed_policy']"
      },
      {
        "file": "moe-kv-slo-eval/telemetry/live-capture-2026-12-18.json",
        "codes": [
          "A1",
          "E2",
          "E3"
        ],
        "total": 4,
        "errors": 2,
        "advisories": 2,
        "sample_message": "config.seed=null disclosed by ['seed_policy']"
      },
      {
        "file": "visual-qa-error-taxonomy-treemap/results.json",
        "codes": [
          "A1",
          "E2",
          "E3"
        ],
        "total": 4,
        "errors": 2,
        "advisories": 2,
        "sample_message": "config.SEED=null disclosed by ['config.SEED_POLICY', 'seed_policy']"
      },
      {
        "file": "visual-qa-playwright/results.json",
        "codes": [
          "A1",
          "E2",
          "E3"
        ],
        "total": 4,
        "errors": 2,
        "advisories": 2,
        "sample_message": "config.SEED=null disclosed by ['config.SEED_POLICY', 'seed_policy']"
      },
      {
        "file": "visual-qa-rag-chunk-curve/results.json",
        "codes": [
          "A1",
          "E2",
          "E3"
        ],
        "total": 4,
        "errors": 2,
        "advisories": 2,
        "sample_message": "config.SEED=null disclosed by ['config.SEED_POLICY', 'seed_policy']"
      },
      {
        "file": "visual-qa-w377/results.json",
        "codes": [
          "A1",
          "E2",
          "E3"
        ],
        "total": 4,
        "errors": 2,
        "advisories": 2,
        "sample_message": "config.SEED=null disclosed by ['config.SEED_POLICY', 'seed_policy']"
      },
      {
        "file": "a11y-locator-resilience/results.json",
        "codes": [
          "E1",
          "E2",
          "E3"
        ],
        "total": 3,
        "errors": 3,
        "advisories": 0,
        "sample_message": "no seed-like key and no seed_policy disclosure anywhere in the tree"
      },
      {
        "file": "action-cost-pareto-card/result.json",
        "codes": [
          "E1",
          "E2",
          "E3"
        ],
        "total": 3,
        "errors": 3,
        "advisories": 0,
        "sample_message": "no seed-like key and no seed_policy disclosure anywhere in the tree"
      },
      {
        "file": "adversarial-guardrail-rag-eval/live_replay_fixture.json",
        "codes": [
          "E1",
          "E2",
          "E3"
        ],
        "total": 3,
        "errors": 3,
        "advisories": 0,
        "sample_message": "no seed-like key and no seed_policy disclosure anywhere in the tree"
      },
      {
        "file": "agent-eval-pareto-frontier/result.json",
        "codes": [
          "E1",
          "E2",
          "E3"
        ],
        "total": 3,
        "errors": 3,
        "advisories": 0,
        "sample_message": "no seed-like key and no seed_policy disclosure anywhere in the tree"
      },
      {
        "file": "agent-trajectory-timeline/results.json",
        "codes": [
          "E1",
          "E2",
          "E3"
        ],
        "total": 3,
        "errors": 3,
        "advisories": 0,
        "sample_message": "no seed-like key and no seed_policy disclosure anywhere in the tree"
      }
    ],
    "probes": [
      {
        "id": "probe_clean_manifest",
        "code": "PASS",
        "kind": "synthetic_probe",
        "detail": "Manifest declaring seed=42, model=qwen4-35b-a3b, sample_n=50 -> 0 E0-E4 / 0 A1-A2 (rc=0)."
      },
      {
        "id": "probe_strict_a1_promotion",
        "code": "A1->ERR",
        "kind": "synthetic_probe",
        "detail": "--strict promotes all 21 null_seed_with_policy (A1) + 1 non_dict_manifest (A2) findings into blocking errors (542 -> 564)."
      }
    ]
  },
  "w343": {
    "report_meta": {
      "schema": "l3-portfolio/eval-delta-summary-md/v1",
      "title": "hosted judge: loose vs strict",
      "baseline": "runs/text-judge-consistency/results_hosted_loose.json",
      "candidate": "runs/text-judge-consistency/results_hosted_strict.json",
      "threshold_pct": 5.0,
      "improve_pct": 5.0,
      "noise_pct": 0.5,
      "counts": {
        "paired": 46,
        "added": 0,
        "removed": 0,
        "regressions": 6,
        "improvements": 31,
        "noise": 7
      },
      "rc": 1
    },
    "laws": [
      {
        "code": "G1",
        "severity": "error",
        "name": "regression",
        "count": 6,
        "rule": "Metric regressed past --threshold-pct (default +-5.0%) in the worse direction."
      },
      {
        "code": "G2",
        "severity": "error",
        "name": "unpaired_metric",
        "count": 0,
        "rule": "Metric present in only baseline or candidate JSON (structural drift; 0 live in hosted pair)."
      },
      {
        "code": "G3",
        "severity": "error",
        "name": "non_finite",
        "count": 0,
        "rule": "NaN or Inf metric scalar encountered (rejected fail-closed; synthetic contract probe)."
      },
      {
        "code": "G4",
        "severity": "error",
        "name": "zero_baseline_drift",
        "count": 0,
        "rule": "Baseline == 0 with non-zero candidate delta (percent undefined; synthetic contract probe)."
      },
      {
        "code": "A1",
        "severity": "advisory",
        "name": "improvement",
        "count": 31,
        "rule": "Metric improved past --improve-pct (default +-5.0%) in the better direction."
      },
      {
        "code": "A2",
        "severity": "advisory",
        "name": "noise_or_equal",
        "count": 7,
        "rule": "Metric within +-0.5% noise band or exact zero delta (7 equal rows live)."
      },
      {
        "code": "A3",
        "severity": "advisory",
        "name": "abs_swing",
        "count": 0,
        "rule": "Absolute swing exceeds --abs-flag despite small relative shift (synthetic contract probe)."
      }
    ],
    "rows": [
      {
        "key": "usage.truncated",
        "baseline": 15.0,
        "candidate": 1.0,
        "delta": -14.0,
        "direction": "higher",
        "pct": -93.33,
        "status": "REGRESSION"
      },
      {
        "key": "usage.reasoning_tokens",
        "baseline": 99237.0,
        "candidate": 44243.0,
        "delta": -54994.0,
        "direction": "higher",
        "pct": -55.42,
        "status": "REGRESSION"
      },
      {
        "key": "usage.completion_tokens",
        "baseline": 115829.0,
        "candidate": 57521.0,
        "delta": -58308.0,
        "direction": "higher",
        "pct": -50.34,
        "status": "REGRESSION"
      },
      {
        "key": "usage.http_429",
        "baseline": 17.0,
        "candidate": 14.0,
        "delta": -3.0,
        "direction": "higher",
        "pct": -17.65,
        "status": "REGRESSION"
      },
      {
        "key": "usage.prompt_tokens",
        "baseline": 31427.0,
        "candidate": 27522.0,
        "delta": -3905.0,
        "direction": "higher",
        "pct": -12.43,
        "status": "REGRESSION"
      },
      {
        "key": "usage.calls",
        "baseline": 165.0,
        "candidate": 151.0,
        "delta": -14.0,
        "direction": "higher",
        "pct": -8.48,
        "status": "REGRESSION"
      },
      {
        "key": "per_question.q2.exact_match_3runs_rate",
        "baseline": 0.12,
        "candidate": 0.56,
        "delta": 0.44,
        "direction": "higher",
        "pct": 366.67,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q2.exact_match_3runs_rate_complete",
        "baseline": 0.12,
        "candidate": 0.56,
        "delta": 0.44,
        "direction": "higher",
        "pct": 366.67,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q4.exact_match_3runs_rate",
        "baseline": 0.14,
        "candidate": 0.34,
        "delta": 0.2,
        "direction": "higher",
        "pct": 142.86,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q4.exact_match_3runs_rate_complete",
        "baseline": 0.14,
        "candidate": 0.34,
        "delta": 0.2,
        "direction": "higher",
        "pct": 142.86,
        "status": "IMPROVED"
      },
      {
        "key": "usage.parse_errors",
        "baseline": 15.0,
        "candidate": 1.0,
        "delta": -14.0,
        "direction": "lower",
        "pct": -93.33,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q3.exact_match_3runs_rate",
        "baseline": 0.44,
        "candidate": 0.82,
        "delta": 0.38,
        "direction": "higher",
        "pct": 86.36,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q3.exact_match_3runs_rate_complete",
        "baseline": 0.44,
        "candidate": 0.82,
        "delta": 0.38,
        "direction": "higher",
        "pct": 86.36,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q3.drift_count",
        "baseline": 28.0,
        "candidate": 9.0,
        "delta": -19.0,
        "direction": "lower",
        "pct": -67.86,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q3.drift_count_complete",
        "baseline": 28.0,
        "candidate": 9.0,
        "delta": -19.0,
        "direction": "lower",
        "pct": -67.86,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q1.drift_count",
        "baseline": 21.0,
        "candidate": 7.0,
        "delta": -14.0,
        "direction": "lower",
        "pct": -66.67,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q1.drift_count_complete",
        "baseline": 21.0,
        "candidate": 7.0,
        "delta": -14.0,
        "direction": "lower",
        "pct": -66.67,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q5_same.drift_count",
        "baseline": 24.0,
        "candidate": 10.0,
        "delta": -14.0,
        "direction": "lower",
        "pct": -58.33,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q5_same.drift_count_complete",
        "baseline": 24.0,
        "candidate": 10.0,
        "delta": -14.0,
        "direction": "lower",
        "pct": -58.33,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q5_same.exact_match_3runs_rate",
        "baseline": 0.52,
        "candidate": 0.8,
        "delta": 0.28,
        "direction": "higher",
        "pct": 53.85,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q5_same.exact_match_3runs_rate_complete",
        "baseline": 0.52,
        "candidate": 0.8,
        "delta": 0.28,
        "direction": "higher",
        "pct": 53.85,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q2.mean_jaccard_run1_vs_run2",
        "baseline": 0.541,
        "candidate": 0.812,
        "delta": 0.271,
        "direction": "higher",
        "pct": 50.09,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q2.mean_jaccard_run1_vs_run2_complete",
        "baseline": 0.541,
        "candidate": 0.812,
        "delta": 0.271,
        "direction": "higher",
        "pct": 50.09,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q2.drift_count",
        "baseline": 44.0,
        "candidate": 22.0,
        "delta": -22.0,
        "direction": "lower",
        "pct": -50.0,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q2.drift_count_complete",
        "baseline": 44.0,
        "candidate": 22.0,
        "delta": -22.0,
        "direction": "lower",
        "pct": -50.0,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q1.exact_match_3runs_rate",
        "baseline": 0.58,
        "candidate": 0.86,
        "delta": 0.28,
        "direction": "higher",
        "pct": 48.28,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q1.exact_match_3runs_rate_complete",
        "baseline": 0.58,
        "candidate": 0.86,
        "delta": 0.28,
        "direction": "higher",
        "pct": 48.28,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q5_same.po_overall_pairs",
        "baseline": 0.68,
        "candidate": 0.867,
        "delta": 0.187,
        "direction": "higher",
        "pct": 27.5,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q5_same.po_overall_pairs_complete",
        "baseline": 0.68,
        "candidate": 0.867,
        "delta": 0.187,
        "direction": "higher",
        "pct": 27.5,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q4.mean_jaccard_run1_vs_run2",
        "baseline": 0.687,
        "candidate": 0.86,
        "delta": 0.173,
        "direction": "higher",
        "pct": 25.18,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q4.mean_jaccard_run1_vs_run2_complete",
        "baseline": 0.687,
        "candidate": 0.86,
        "delta": 0.173,
        "direction": "higher",
        "pct": 25.18,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q4.drift_count",
        "baseline": 43.0,
        "candidate": 33.0,
        "delta": -10.0,
        "direction": "lower",
        "pct": -23.26,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q4.drift_count_complete",
        "baseline": 43.0,
        "candidate": 33.0,
        "delta": -10.0,
        "direction": "lower",
        "pct": -23.26,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q3.mean_jaccard_run1_vs_run2",
        "baseline": 0.781,
        "candidate": 0.937,
        "delta": 0.156,
        "direction": "higher",
        "pct": 19.97,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q3.mean_jaccard_run1_vs_run2_complete",
        "baseline": 0.781,
        "candidate": 0.937,
        "delta": 0.156,
        "direction": "higher",
        "pct": 19.97,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q5_same.kappa_overall_pairs",
        "baseline": 0.317,
        "candidate": 0.373,
        "delta": 0.056,
        "direction": "higher",
        "pct": 17.67,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q5_same.kappa_overall_pairs_complete",
        "baseline": 0.317,
        "candidate": 0.373,
        "delta": 0.056,
        "direction": "higher",
        "pct": 17.67,
        "status": "IMPROVED"
      },
      {
        "key": "per_question.q1.mean_jaccard_run1_vs_run2",
        "baseline": 0.912,
        "candidate": 0.903,
        "delta": -0.009,
        "direction": "higher",
        "pct": -0.99,
        "status": "MOVED"
      },
      {
        "key": "per_question.q1.mean_jaccard_run1_vs_run2_complete",
        "baseline": 0.912,
        "candidate": 0.903,
        "delta": -0.009,
        "direction": "higher",
        "pct": -0.99,
        "status": "MOVED"
      },
      {
        "key": "failed_items",
        "baseline": 0.0,
        "candidate": 0.0,
        "delta": 0.0,
        "direction": "lower",
        "pct": null,
        "status": "EQUAL"
      },
      {
        "key": "usage.http_errors",
        "baseline": 0.0,
        "candidate": 0.0,
        "delta": 0.0,
        "direction": "lower",
        "pct": null,
        "status": "EQUAL"
      },
      {
        "key": "complete_case_items",
        "baseline": 50.0,
        "candidate": 50.0,
        "delta": 0.0,
        "direction": "higher",
        "pct": 0.0,
        "status": "EQUAL"
      },
      {
        "key": "max_tokens",
        "baseline": 1200.0,
        "candidate": 1200.0,
        "delta": 0.0,
        "direction": "higher",
        "pct": 0.0,
        "status": "EQUAL"
      },
      {
        "key": "n_items",
        "baseline": 50.0,
        "candidate": 50.0,
        "delta": 0.0,
        "direction": "higher",
        "pct": 0.0,
        "status": "EQUAL"
      },
      {
        "key": "runs",
        "baseline": 3.0,
        "candidate": 3.0,
        "delta": 0.0,
        "direction": "higher",
        "pct": 0.0,
        "status": "EQUAL"
      },
      {
        "key": "temperature",
        "baseline": 0.2,
        "candidate": 0.2,
        "delta": 0.0,
        "direction": "higher",
        "pct": 0.0,
        "status": "EQUAL"
      }
    ],
    "findings": [
      {
        "code": "G1",
        "kind": "regression",
        "key": "usage.calls",
        "detail": "higher-is-better moved -8.48% past \u00b15%"
      },
      {
        "code": "G1",
        "kind": "regression",
        "key": "usage.completion_tokens",
        "detail": "higher-is-better moved -50.34% past \u00b15%"
      },
      {
        "code": "G1",
        "kind": "regression",
        "key": "usage.http_429",
        "detail": "higher-is-better moved -17.65% past \u00b15%"
      },
      {
        "code": "G1",
        "kind": "regression",
        "key": "usage.prompt_tokens",
        "detail": "higher-is-better moved -12.43% past \u00b15%"
      },
      {
        "code": "G1",
        "kind": "regression",
        "key": "usage.reasoning_tokens",
        "detail": "higher-is-better moved -55.42% past \u00b15%"
      },
      {
        "code": "G1",
        "kind": "regression",
        "key": "usage.truncated",
        "detail": "higher-is-better moved -93.33% past \u00b15%"
      }
    ],
    "probes": [
      {
        "id": "probe_g2_unpaired",
        "code": "G2",
        "kind": "synthetic_probe",
        "detail": "Candidate adds/drops a metric leaf key -> structural drift finding G2, rc=1."
      },
      {
        "id": "probe_g3_non_finite",
        "code": "G3",
        "kind": "synthetic_probe",
        "detail": "NaN or Infinity numeric value -> fail-closed G3 finding, rc=1."
      },
      {
        "id": "probe_g4_zero_baseline",
        "code": "G4",
        "kind": "synthetic_probe",
        "detail": "Baseline=0.0 -> candidate=0.15 produces undefined percent -> G4 finding."
      }
    ]
  },
  "w344": {
    "v1_inventory_meta": {
      "schema": "l3-portfolio/jsonld-inventory/v1",
      "pages_scanned": 88,
      "ld_blocks": 91,
      "nodes": 132,
      "type_count": 16,
      "pages_without_ld": 12,
      "parse_errors": 0
    },
    "v2_live_baseline": {
      "schema": "ai-eval-portfolio/jsonld-node-summary/v2",
      "commit_ref": "5a040e3",
      "reverted_fork": "7e92d6b -> 80bfa22",
      "pages_scanned": 144,
      "pages_with_nodes": 132,
      "fragments_skipped": 1,
      "blocks": 147,
      "blocks_unparseable": 0,
      "nodes": 666,
      "declared": 188,
      "embedded": 478,
      "type_count": 26,
      "filters_default": {
        "types": [],
        "pages": []
      }
    },
    "type_rollup": [
      {
        "type": "Person",
        "nodes": 143,
        "declared": 1,
        "embedded": 142,
        "page_count": 113,
        "sample_pages": [
          "a11y-landmark-motion-lab.html",
          "adversarial-guardrail-rag-eval.html",
          "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html"
        ]
      },
      {
        "type": "ListItem",
        "nodes": 123,
        "declared": 0,
        "embedded": 123,
        "page_count": 4,
        "sample_pages": [
          "index.html",
          "jepa-occlusion-probe-walkthrough.html",
          "judge-drift-check-walkthrough.html"
        ]
      },
      {
        "type": "VideoObject",
        "nodes": 99,
        "declared": 52,
        "embedded": 47,
        "page_count": 17,
        "sample_pages": [
          "agent-zombie-trace-walkthrough.html",
          "architecture-map.html",
          "coordinate-ruler-perceptual-gate.html"
        ]
      },
      {
        "type": "CreativeWork",
        "nodes": 62,
        "declared": 0,
        "embedded": 62,
        "page_count": 2,
        "sample_pages": [
          "agent-index.html",
          "index.html"
        ]
      },
      {
        "type": "WebApplication",
        "nodes": 62,
        "declared": 62,
        "embedded": 0,
        "page_count": 62,
        "sample_pages": [
          "a11y-landmark-motion-lab.html",
          "agent-safety-lab.html",
          "agent-trajectory-lab.html"
        ]
      },
      {
        "type": "Offer",
        "nodes": 53,
        "declared": 0,
        "embedded": 53,
        "page_count": 46,
        "sample_pages": [
          "a11y-landmark-motion-lab.html",
          "asset-budget-citation-lab.html",
          "audit-sample-deliverable.html"
        ]
      },
      {
        "type": "TechArticle",
        "nodes": 47,
        "declared": 47,
        "embedded": 0,
        "page_count": 47,
        "sample_pages": [
          "adversarial-guardrail-rag-eval.html",
          "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
          "architecture.html"
        ]
      },
      {
        "type": "WebSite",
        "nodes": 18,
        "declared": 1,
        "embedded": 17,
        "page_count": 17,
        "sample_pages": [
          "agent-safety-lab.html",
          "agent-trajectory-lab.html",
          "benchmark-playgrounds.html"
        ]
      },
      {
        "type": "Service",
        "nodes": 12,
        "declared": 4,
        "embedded": 8,
        "page_count": 4,
        "sample_pages": [
          "audit-sample-deliverable.html",
          "audit-sow.html",
          "audit-sprint.html"
        ]
      },
      {
        "type": "SoftwareApplication",
        "nodes": 7,
        "declared": 7,
        "embedded": 0,
        "page_count": 7,
        "sample_pages": [
          "agent-zombie-trace-walkthrough.html",
          "cua-ruler-bench-walkthrough.html",
          "h3-video-eval-walkthrough.html"
        ]
      },
      {
        "type": "CollectionPage",
        "nodes": 5,
        "declared": 3,
        "embedded": 2,
        "page_count": 5,
        "sample_pages": [
          "index.html",
          "oss-tools-hub.html",
          "rag-attack-matrix.html"
        ]
      },
      {
        "type": "CollegeOrUniversity",
        "nodes": 5,
        "declared": 0,
        "embedded": 5,
        "page_count": 1,
        "sample_pages": [
          "index.html"
        ]
      },
      {
        "type": "EducationalOccupationalCredential",
        "nodes": 5,
        "declared": 0,
        "embedded": 5,
        "page_count": 1,
        "sample_pages": [
          "index.html"
        ]
      },
      {
        "type": "Answer",
        "nodes": 3,
        "declared": 0,
        "embedded": 3,
        "page_count": 1,
        "sample_pages": [
          "eval-tier-cards.html"
        ]
      },
      {
        "type": "ItemList",
        "nodes": 3,
        "declared": 1,
        "embedded": 2,
        "page_count": 2,
        "sample_pages": [
          "index.html",
          "videos.html"
        ]
      },
      {
        "type": "Question",
        "nodes": 3,
        "declared": 0,
        "embedded": 3,
        "page_count": 1,
        "sample_pages": [
          "eval-tier-cards.html"
        ]
      },
      {
        "type": "Article",
        "nodes": 2,
        "declared": 2,
        "embedded": 0,
        "page_count": 2,
        "sample_pages": [
          "rag-attack-matrix.html",
          "rag-fuzz-multiturn-demo.html"
        ]
      },
      {
        "type": "BreadcrumbList",
        "nodes": 2,
        "declared": 2,
        "embedded": 0,
        "page_count": 2,
        "sample_pages": [
          "jepa-occlusion-probe-walkthrough.html",
          "judge-drift-check-walkthrough.html"
        ]
      },
      {
        "type": "OfferCatalog",
        "nodes": 2,
        "declared": 1,
        "embedded": 1,
        "page_count": 2,
        "sample_pages": [
          "audit-sprint.html",
          "audit.html"
        ]
      },
      {
        "type": "Organization",
        "nodes": 2,
        "declared": 0,
        "embedded": 2,
        "page_count": 2,
        "sample_pages": [
          "case-studies/qwen4-3toad-mtp-cache-agent914.html",
          "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html"
        ]
      },
      {
        "type": "QuantitativeValue",
        "nodes": 2,
        "declared": 0,
        "embedded": 2,
        "page_count": 1,
        "sample_pages": [
          "audit-sprint.html"
        ]
      },
      {
        "type": "WebPage",
        "nodes": 2,
        "declared": 2,
        "embedded": 0,
        "page_count": 2,
        "sample_pages": [
          "h3-clip-showcase.html",
          "h3-social-gallery.html"
        ]
      },
      {
        "type": "FAQPage",
        "nodes": 1,
        "declared": 1,
        "embedded": 0,
        "page_count": 1,
        "sample_pages": [
          "eval-tier-cards.html"
        ]
      },
      {
        "type": "ProfilePage",
        "nodes": 1,
        "declared": 1,
        "embedded": 0,
        "page_count": 1,
        "sample_pages": [
          "agent-index.html"
        ]
      },
      {
        "type": "SoftwareSourceCode",
        "nodes": 1,
        "declared": 1,
        "embedded": 0,
        "page_count": 1,
        "sample_pages": [
          "index.html"
        ]
      },
      {
        "type": "UnitPriceSpecification",
        "nodes": 1,
        "declared": 0,
        "embedded": 1,
        "page_count": 1,
        "sample_pages": [
          "audit-sprint.html"
        ]
      }
    ],
    "top_pages": [
      {
        "page": "index.html",
        "blocks": 6,
        "nodes": 154,
        "declared": 30,
        "embedded": 124,
        "type_count": 10,
        "types": [
          "CollectionPage",
          "CollegeOrUniversity",
          "CreativeWork",
          "EducationalOccupationalCredential",
          "ItemList",
          "ListItem"
        ]
      },
      {
        "page": "videos.html",
        "blocks": 1,
        "nodes": 98,
        "declared": 1,
        "embedded": 97,
        "type_count": 6,
        "types": [
          "CollectionPage",
          "ItemList",
          "ListItem",
          "Person",
          "VideoObject",
          "WebSite"
        ]
      },
      {
        "page": "agent-index.html",
        "blocks": 1,
        "nodes": 29,
        "declared": 1,
        "embedded": 28,
        "type_count": 3,
        "types": [
          "CreativeWork",
          "Person",
          "ProfilePage"
        ]
      },
      {
        "page": "audit.html",
        "blocks": 1,
        "nodes": 14,
        "declared": 1,
        "embedded": 13,
        "type_count": 4,
        "types": [
          "Offer",
          "OfferCatalog",
          "Person",
          "Service"
        ]
      },
      {
        "page": "audit-sprint.html",
        "blocks": 1,
        "nodes": 12,
        "declared": 2,
        "embedded": 10,
        "type_count": 6,
        "types": [
          "Offer",
          "OfferCatalog",
          "Person",
          "QuantitativeValue",
          "Service",
          "UnitPriceSpecification"
        ]
      },
      {
        "page": "h3-social-gallery.html",
        "blocks": 2,
        "nodes": 11,
        "declared": 11,
        "embedded": 0,
        "type_count": 2,
        "types": [
          "VideoObject",
          "WebPage"
        ]
      },
      {
        "page": "eval-tier-cards.html",
        "blocks": 1,
        "nodes": 7,
        "declared": 1,
        "embedded": 6,
        "type_count": 3,
        "types": [
          "Answer",
          "FAQPage",
          "Question"
        ]
      },
      {
        "page": "jepa-occlusion-probe-walkthrough.html",
        "blocks": 3,
        "nodes": 5,
        "declared": 3,
        "embedded": 2,
        "type_count": 4,
        "types": [
          "BreadcrumbList",
          "ListItem",
          "SoftwareApplication",
          "VideoObject"
        ]
      },
      {
        "page": "judge-drift-check-walkthrough.html",
        "blocks": 3,
        "nodes": 5,
        "declared": 3,
        "embedded": 2,
        "type_count": 4,
        "types": [
          "BreadcrumbList",
          "ListItem",
          "SoftwareApplication",
          "VideoObject"
        ]
      },
      {
        "page": "architecture-map.html",
        "blocks": 1,
        "nodes": 4,
        "declared": 4,
        "embedded": 0,
        "type_count": 1,
        "types": [
          "VideoObject"
        ]
      },
      {
        "page": "coordinate-ruler-perceptual-gate.html",
        "blocks": 2,
        "nodes": 4,
        "declared": 2,
        "embedded": 2,
        "type_count": 3,
        "types": [
          "Person",
          "TechArticle",
          "VideoObject"
        ]
      },
      {
        "page": "rag-attack-matrix.html",
        "blocks": 2,
        "nodes": 4,
        "declared": 2,
        "embedded": 2,
        "type_count": 4,
        "types": [
          "Article",
          "CollectionPage",
          "Person",
          "VideoObject"
        ]
      },
      {
        "page": "a11y-landmark-motion-lab.html",
        "blocks": 1,
        "nodes": 3,
        "declared": 1,
        "embedded": 2,
        "type_count": 3,
        "types": [
          "Offer",
          "Person",
          "WebApplication"
        ]
      },
      {
        "page": "agent-safety-lab.html",
        "blocks": 1,
        "nodes": 3,
        "declared": 1,
        "embedded": 2,
        "type_count": 3,
        "types": [
          "Person",
          "WebApplication",
          "WebSite"
        ]
      }
    ],
    "probes": [
      {
        "id": "probe_v2_types_filter",
        "code": "SLICE",
        "kind": "synthetic_probe",
        "detail": "--types WebApplication,VideoObject populates filters.types and narrows rollup to selected schema.org types."
      },
      {
        "id": "probe_v2_n1_unparseable",
        "code": "N1",
        "kind": "synthetic_probe",
        "detail": "Malformed JSON-LD script block triggers N1 unparseable finding (0 live across 147 blocks)."
      }
    ]
  },
  "h3": {
    "caption_cps": {
      "schema": "l3-clip-caption-cps-budget/v1",
      "rc": 1,
      "cps_max": 20.0,
      "audience": "adult",
      "min_gap_s": 0.0833,
      "min_hold_s": 0.8333,
      "totals": {
        "cues": 21,
        "cps_over_budget": 3,
        "zero_duration": 0,
        "parse_error": 0,
        "cue_overlap": 0,
        "tight_gap": 18,
        "cue_under_hold": 0
      },
      "cps_census": {
        "n_valid_cues": 21,
        "cps_min": 12.0,
        "cps_median": 18.0,
        "cps_max": 44.0,
        "cps_mean": 19.655714,
        "max_mean_cps": 20.0,
        "audience": "adult"
      },
      "cue_gaps": {
        "n_gaps": 18,
        "min_gap_s": 0.0,
        "median_gap_s": 0.0,
        "max_gap_s": 0.0,
        "overlaps": 0,
        "tight_gaps": 18,
        "min_gap_s_law": 0.08333333333333333
      },
      "cue_hold": {
        "min_hold_s_law": 0.8333333333333334,
        "n_under_hold": 0,
        "under_hold_dur_min": null,
        "under_hold_dur_max": null
      },
      "files": [
        {
          "name": "jepa_fog_curtain.srt",
          "cues": 7,
          "cps_over_budget": 1,
          "tight_gap": 6,
          "cue_under_hold": 0,
          "worst_cps": 42.0,
          "rows": [
            {
              "index": "7",
              "start_s": 11.0,
              "end_s": 12.0,
              "dur_s": 1.0,
              "chars": 42,
              "cps": 42.0,
              "over_by": 22.0,
              "finding_kinds": [
                "cps_over_budget",
                "tight_gap"
              ]
            },
            {
              "index": "4",
              "start_s": 5.5,
              "end_s": 7.5,
              "dur_s": 2.0,
              "chars": 40,
              "cps": 20.0,
              "over_by": null,
              "finding_kinds": [
                "tight_gap"
              ]
            },
            {
              "index": "6",
              "start_s": 9.5,
              "end_s": 11.0,
              "dur_s": 1.5,
              "chars": 28,
              "cps": 18.67,
              "over_by": null,
              "finding_kinds": [
                "tight_gap"
              ]
            },
            {
              "index": "3",
              "start_s": 3.5,
              "end_s": 5.5,
              "dur_s": 2.0,
              "chars": 34,
              "cps": 17.0,
              "over_by": null,
              "finding_kinds": [
                "tight_gap"
              ]
            },
            {
              "index": "5",
              "start_s": 7.5,
              "end_s": 9.5,
              "dur_s": 2.0,
              "chars": 30,
              "cps": 15.0,
              "over_by": null,
              "finding_kinds": [
                "tight_gap"
              ]
            },
            {
              "index": "1",
              "start_s": 0.0,
              "end_s": 1.5,
              "dur_s": 1.5,
              "chars": 22,
              "cps": 14.67,
              "over_by": null,
              "finding_kinds": []
            },
            {
              "index": "2",
              "start_s": 1.5,
              "end_s": 3.5,
              "dur_s": 2.0,
              "chars": 24,
              "cps": 12.0,
              "over_by": null,
              "finding_kinds": [
                "tight_gap"
              ]
            }
          ]
        },
        {
          "name": "judge_scale_swap.srt",
          "cues": 8,
          "cps_over_budget": 1,
          "tight_gap": 7,
          "cue_under_hold": 0,
          "worst_cps": 44.0,
          "rows": [
            {
              "index": "8",
              "start_s": 11.0,
              "end_s": 12.0,
              "dur_s": 1.0,
              "chars": 44,
              "cps": 44.0,
              "over_by": 24.0,
              "finding_kinds": [
                "cps_over_budget",
                "tight_gap"
              ]
            },
            {
              "index": "2",
              "start_s": 1.4,
              "end_s": 2.6,
              "dur_s": 1.2,
              "chars": 23,
              "cps": 19.17,
              "over_by": null,
              "finding_kinds": [
                "tight_gap"
              ]
            },
            {
              "index": "3",
              "start_s": 2.6,
              "end_s": 3.6,
              "dur_s": 1.0,
              "chars": 19,
              "cps": 19.0,
              "over_by": null,
              "finding_kinds": [
                "tight_gap"
              ]
            },
            {
              "index": "7",
              "start_s": 9.0,
              "end_s": 11.0,
              "dur_s": 2.0,
              "chars": 38,
              "cps": 19.0,
              "over_by": null,
              "finding_kinds": [
                "tight_gap"
              ]
            },
            {
              "index": "5",
              "start_s": 5.5,
              "end_s": 7.5,
              "dur_s": 2.0,
              "chars": 36,
              "cps": 18.0,
              "over_by": null,
              "finding_kinds": [
                "tight_gap"
              ]
            },
            {
              "index": "1",
              "start_s": 0.0,
              "end_s": 1.4,
              "dur_s": 1.4,
              "chars": 25,
              "cps": 17.86,
              "over_by": null,
              "finding_kinds": []
            },
            {
              "index": "4",
              "start_s": 3.6,
              "end_s": 5.5,
              "dur_s": 1.9,
              "chars": 33,
              "cps": 17.37,
              "over_by": null,
              "finding_kinds": [
                "tight_gap"
              ]
            },
            {
              "index": "6",
              "start_s": 7.5,
              "end_s": 9.0,
              "dur_s": 1.5,
              "chars": 26,
              "cps": 17.33,
              "over_by": null,
              "finding_kinds": [
                "tight_gap"
              ]
            }
          ]
        },
        {
          "name": "rag_amber_chunk.srt",
          "cues": 6,
          "cps_over_budget": 1,
          "tight_gap": 5,
          "cue_under_hold": 0,
          "worst_cps": 21.5,
          "rows": [
            {
              "index": "6",
              "start_s": 10.0,
              "end_s": 12.0,
              "dur_s": 2.0,
              "chars": 43,
              "cps": 21.5,
              "over_by": 1.5,
              "finding_kinds": [
                "cps_over_budget",
                "tight_gap"
              ]
            },
            {
              "index": "4",
              "start_s": 7.5,
              "end_s": 9.0,
              "dur_s": 1.5,
              "chars": 30,
              "cps": 20.0,
              "over_by": null,
              "finding_kinds": [
                "tight_gap"
              ]
            },
            {
              "index": "5",
              "start_s": 9.0,
              "end_s": 10.0,
              "dur_s": 1.0,
              "chars": 18,
              "cps": 18.0,
              "over_by": null,
              "finding_kinds": [
                "tight_gap"
              ]
            },
            {
              "index": "2",
              "start_s": 2.0,
              "end_s": 4.5,
              "dur_s": 2.5,
              "chars": 38,
              "cps": 15.2,
              "over_by": null,
              "finding_kinds": [
                "tight_gap"
              ]
            },
            {
              "index": "1",
              "start_s": 0.0,
              "end_s": 2.0,
              "dur_s": 2.0,
              "chars": 30,
              "cps": 15.0,
              "over_by": null,
              "finding_kinds": []
            },
            {
              "index": "3",
              "start_s": 4.5,
              "end_s": 7.5,
              "dur_s": 3.0,
              "chars": 36,
              "cps": 12.0,
              "over_by": null,
              "finding_kinds": [
                "tight_gap"
              ]
            }
          ]
        }
      ]
    },
    "audio_lra": {
      "schema": "l3-clip-audio-peak-margin/v1",
      "rc": 1,
      "knobs": {
        "peak_max": -0.5,
        "loudness_lo": -18.0,
        "loudness_hi": -9.0,
        "tight_db": 0.5,
        "max_lra_lu": 10.0,
        "parity_tolerance_db": 0.5
      },
      "totals": {
        "clips": 16,
        "over_or_data": 6,
        "tight": 6,
        "declared_silence": 0,
        "ok": 4,
        "queue_rows": 6
      },
      "lra": {
        "n_measured": 16,
        "n_out_of_band": 4,
        "n_missing": 0,
        "distribution": {
          "n_valid": 16,
          "min": 0.9,
          "median": 4.1,
          "max": 12.7,
          "mean": 5.881
        },
        "max_lra_lu": 10.0
      },
      "margin_census": {
        "peak_margin_db": {
          "n_valid": 16,
          "min": -0.4,
          "median": 1.45,
          "max": 27.5,
          "mean": 5.7
        },
        "lo_margin_lufs": {
          "n_valid": 16,
          "min": -25.7,
          "median": 4.7,
          "max": 7.3,
          "mean": -0.244
        },
        "hi_margin_lufs": {
          "n_valid": 16,
          "min": 1.7,
          "median": 4.3,
          "max": 34.7,
          "mean": 9.244
        },
        "binding": {
          "n_valid": 16,
          "min": -25.7,
          "median": 0.0,
          "max": 2.3,
          "mean": -3.562
        },
        "binding_by_limit": {
          "peak_ceiling": 11,
          "loudness_low": 5,
          "loudness_high": 0
        }
      },
      "sibling_parity_census": {
        "n_families": 10,
        "n_singleton": 5,
        "n_multi": 5,
        "n_pairs": 7,
        "tp_drift": {
          "n_valid": 5,
          "min": 0.0,
          "median": 0.1,
          "max": 0.5,
          "mean": 0.2
        },
        "i_drift": {
          "n_valid": 5,
          "min": 0.0,
          "median": 0.0,
          "max": 0.1,
          "mean": 0.02
        }
      },
      "corpus_findings": [
        {
          "kind": "mean_binding_margin_skew",
          "mean_binding_margin": -3.562,
          "floor": 0.0
        }
      ],
      "rows": [
        {
          "stem": "judge_drift_scale_swap_hook",
          "i_lufs": -43.7,
          "lra_lu": 4.1,
          "true_peak_dbfs": -28.0,
          "peak_margin_db": 27.5,
          "binding_limit": "loudness_low",
          "binding_margin": -25.7,
          "verdict": "over",
          "finding_kinds": [
            "loudness_low"
          ]
        },
        {
          "stem": "judge_drift_scale_swap_hook_captions",
          "i_lufs": -43.7,
          "lra_lu": 4.1,
          "true_peak_dbfs": -28.0,
          "peak_margin_db": 27.5,
          "binding_limit": "loudness_low",
          "binding_margin": -25.7,
          "verdict": "over",
          "finding_kinds": [
            "loudness_low"
          ]
        },
        {
          "stem": "cua_ruler_coord_grounding_hook",
          "i_lufs": -26.0,
          "lra_lu": 9.5,
          "true_peak_dbfs": -12.5,
          "peak_margin_db": 12.0,
          "binding_limit": "loudness_low",
          "binding_margin": -8.0,
          "verdict": "over",
          "finding_kinds": [
            "loudness_low"
          ]
        },
        {
          "stem": "agent_zombie_trace_looping_corridor_hook",
          "i_lufs": -20.2,
          "lra_lu": 0.9,
          "true_peak_dbfs": -9.0,
          "peak_margin_db": 8.5,
          "binding_limit": "loudness_low",
          "binding_margin": -2.2,
          "verdict": "over",
          "finding_kinds": [
            "loudness_low"
          ]
        },
        {
          "stem": "agent_zombie_trace_looping_corridor_hook_social",
          "i_lufs": -20.2,
          "lra_lu": 0.9,
          "true_peak_dbfs": -9.4,
          "peak_margin_db": 8.9,
          "binding_limit": "loudness_low",
          "binding_margin": -2.2,
          "verdict": "over",
          "finding_kinds": [
            "loudness_low"
          ]
        },
        {
          "stem": "kv_slo_latency_cliff_hook",
          "i_lufs": -13.3,
          "lra_lu": 10.6,
          "true_peak_dbfs": -0.1,
          "peak_margin_db": -0.4,
          "binding_limit": "peak_ceiling",
          "binding_margin": -0.4,
          "verdict": "over",
          "finding_kinds": [
            "true_peak_over",
            "lra_out_of_band"
          ]
        },
        {
          "stem": "jepa_occlusion_probe_fog_curtain_trajectory_hook",
          "i_lufs": -12.1,
          "lra_lu": 2.4,
          "true_peak_dbfs": -0.5,
          "peak_margin_db": 0.0,
          "binding_limit": "peak_ceiling",
          "binding_margin": 0.0,
          "verdict": "tight",
          "finding_kinds": []
        },
        {
          "stem": "jepa_occlusion_probe_fog_curtain_trajectory_hook_captions",
          "i_lufs": -12.1,
          "lra_lu": 2.4,
          "true_peak_dbfs": -0.5,
          "peak_margin_db": 0.0,
          "binding_limit": "peak_ceiling",
          "binding_margin": 0.0,
          "verdict": "tight",
          "finding_kinds": []
        },
        {
          "stem": "rag_injection_fuzz_amber_chunk_hook",
          "i_lufs": -10.7,
          "lra_lu": 12.7,
          "true_peak_dbfs": -0.5,
          "peak_margin_db": 0.0,
          "binding_limit": "peak_ceiling",
          "binding_margin": 0.0,
          "verdict": "tight",
          "finding_kinds": [
            "lra_out_of_band"
          ]
        },
        {
          "stem": "rag_injection_fuzz_amber_chunk_hook_captions",
          "i_lufs": -10.7,
          "lra_lu": 12.7,
          "true_peak_dbfs": -0.5,
          "peak_margin_db": 0.0,
          "binding_limit": "peak_ceiling",
          "binding_margin": 0.0,
          "verdict": "tight",
          "finding_kinds": [
            "lra_out_of_band"
          ]
        },
        {
          "stem": "h3_promo_w351",
          "i_lufs": -14.6,
          "lra_lu": 4.9,
          "true_peak_dbfs": -0.6,
          "peak_margin_db": 0.1,
          "binding_limit": "peak_ceiling",
          "binding_margin": 0.1,
          "verdict": "tight",
          "finding_kinds": []
        },
        {
          "stem": "rag_injection_fuzz_amber_chunk_hook_social",
          "i_lufs": -10.8,
          "lra_lu": 12.7,
          "true_peak_dbfs": -0.6,
          "peak_margin_db": 0.1,
          "binding_limit": "peak_ceiling",
          "binding_margin": 0.1,
          "verdict": "tight",
          "finding_kinds": [
            "lra_out_of_band"
          ]
        },
        {
          "stem": "h3ve_lipsync_seam_flicker_hud",
          "i_lufs": -13.3,
          "lra_lu": 7.8,
          "true_peak_dbfs": -1.8,
          "peak_margin_db": 1.3,
          "binding_limit": "peak_ceiling",
          "binding_margin": 1.3,
          "verdict": "ok",
          "finding_kinds": []
        },
        {
          "stem": "hallucination_claim_red_highlight_hook",
          "i_lufs": -16.3,
          "lra_lu": 1.6,
          "true_peak_dbfs": -2.1,
          "peak_margin_db": 1.6,
          "binding_limit": "peak_ceiling",
          "binding_margin": 1.6,
          "verdict": "ok",
          "finding_kinds": []
        },
        {
          "stem": "mcp_firewall_scan_hook_social",
          "i_lufs": -12.1,
          "lra_lu": 3.4,
          "true_peak_dbfs": -2.3,
          "peak_margin_db": 1.8,
          "binding_limit": "peak_ceiling",
          "binding_margin": 1.8,
          "verdict": "ok",
          "finding_kinds": []
        },
        {
          "stem": "mcp_firewall_scan_hook",
          "i_lufs": -12.1,
          "lra_lu": 3.4,
          "true_peak_dbfs": -2.8,
          "peak_margin_db": 2.3,
          "binding_limit": "peak_ceiling",
          "binding_margin": 2.3,
          "verdict": "ok",
          "finding_kinds": []
        }
      ]
    },
    "safe_title": {
      "schema": "l3-clip-aspect-safe-title/v1",
      "rc": 1,
      "totals": {
        "chrome": 1,
        "elements": 4,
        "findings": 1,
        "findings_by_kind": {
          "cross_aspect_margin_breach": 1
        },
        "queue_rows": 1,
        "rc": 1,
        "title_family": 3
      },
      "mean_margin": 30.386,
      "margin_census": {
        "bottom": {
          "max": 86.111,
          "mean": 43.025,
          "median": 35.0,
          "min": 7.963,
          "n_valid": 3
        },
        "left": {
          "max": 83.333,
          "mean": 33.526,
          "median": 12.037,
          "min": 5.208,
          "n_valid": 3
        },
        "right": {
          "max": 12.037,
          "mean": 7.832,
          "median": 6.25,
          "min": 5.208,
          "n_valid": 3
        },
        "top": {
          "max": 75.0,
          "mean": 37.16,
          "median": 30.0,
          "min": 6.481,
          "n_valid": 3
        }
      },
      "center_offset_census": {
        "center_offset_pct": {
          "max": 0.0,
          "mean": 0.0,
          "median": 0.0,
          "min": 0.0,
          "n_valid": 2
        }
      },
      "band_heights": {
        "height_census": {
          "height_pct": {
            "max": 35.0,
            "mean": 19.815,
            "median": 17.037,
            "min": 7.408,
            "n_valid": 3
          }
        },
        "max_band_height_pct": 40.0,
        "n_measured": 3,
        "n_missing": 0,
        "n_too_tall": 0
      },
      "findings": [
        {
          "box": "caption_band_16x9",
          "delta": 0.792,
          "kind": "cross_aspect_margin_breach",
          "target": 6.0,
          "value": 5.208
        }
      ],
      "elements": [
        {
          "box_id": "caption_band_16x9",
          "target": "16x9",
          "kind": "caption",
          "family": "lower_third",
          "verdict": "cross_breach",
          "center_offset_pct": 0.0,
          "margins_pct": {
            "bottom": 7.963,
            "left": 5.208,
            "right": 5.208,
            "top": 75.0
          }
        },
        {
          "box_id": "logo_badge_16x9",
          "target": "16x9",
          "kind": "logo",
          "family": "title_card",
          "verdict": "ok",
          "center_offset_pct": null,
          "margins_pct": {
            "bottom": 86.111,
            "left": 83.333,
            "right": 6.25,
            "top": 6.481
          }
        },
        {
          "box_id": "caption_band_9x16",
          "target": "9x16",
          "kind": "caption",
          "family": "lower_third",
          "verdict": "ok",
          "center_offset_pct": 0.0,
          "margins_pct": {
            "bottom": 35.0,
            "left": 12.037,
            "right": 12.037,
            "top": 30.0
          }
        },
        {
          "box_id": "ui_progress_9x16",
          "target": "9x16",
          "kind": "ui",
          "family": null,
          "verdict": "chrome",
          "center_offset_pct": null,
          "margins_pct": null
        }
      ]
    },
    "transition_pacing": {
      "schema": "l3-clip-transition-pacing/v1",
      "rc": 0,
      "totals": {
        "presets": 2,
        "shots": 13,
        "presets_over": 0,
        "presets_data_missing": 0,
        "presets_no_shots": 0,
        "presets_ok": 2,
        "jump_cut_class_advisories": 5,
        "queue_rows": 0
      },
      "knobs": {
        "presets": "shot_list_presets.PRESETS (registry)",
        "hook_max_s": 2.0,
        "jump_floor_s": 1.0,
        "jump_class_s": 1.5,
        "spread_ratio": 3.0,
        "min_mean_span_s": 1.5,
        "max_cadence_slope_s": 0.25,
        "seam_tolerance_s": 0.05
      },
      "span_census": {
        "span_s": {
          "n_valid": 13,
          "min": 1.0,
          "median": 2.0,
          "max": 3.0,
          "mean": 1.846
        },
        "jump_interval_s": {
          "n_valid": 5,
          "min": 1.0,
          "median": 1.5,
          "max": 1.5,
          "mean": 1.3
        },
        "band_tally": {
          "below_floor": 0,
          "jump_class": 5,
          "standard": 8
        }
      },
      "cadence_slope_census": {
        "n_valid": 2,
        "min": -0.171,
        "median": -0.13,
        "max": -0.089,
        "mean": -0.13
      },
      "seams": {
        "n_pairs": 11,
        "n_contiguous": 11,
        "n_gaps": 0,
        "n_overlaps": 0,
        "n_missing": 0,
        "seam_tolerance_s": 0.05,
        "delta_census": {
          "n_valid": 11,
          "min": 0.0,
          "median": 0.0,
          "max": 0.0,
          "mean": 0.0
        }
      },
      "rows": [
        {
          "preset": "rag-injection-fuzz",
          "shots": 6,
          "duration_s": 12.0,
          "fps": 24.0,
          "hook_span_s": 2.0,
          "mean_span_s": 2.0,
          "min_span_s": 1.0,
          "max_span_s": 3.0,
          "spread_ratio": 1.0,
          "cadence_slope_s_per_shot": -0.171,
          "verdict": "ok",
          "jump_cut_class_count": 2
        },
        {
          "preset": "jepa-occlusion-probe",
          "shots": 7,
          "duration_s": 12.0,
          "fps": 24.0,
          "hook_span_s": 1.5,
          "mean_span_s": 1.714,
          "min_span_s": 1.0,
          "max_span_s": 2.0,
          "spread_ratio": 0.583,
          "cadence_slope_s_per_shot": -0.089,
          "verdict": "ok",
          "jump_cut_class_count": 3
        }
      ]
    }
  }
};
