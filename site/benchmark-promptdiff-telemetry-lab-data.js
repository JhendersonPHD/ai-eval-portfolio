// Static zero-CDN data bundle for site/benchmark-promptdiff-telemetry-lab.html (PF-50 / W105-2).
// Live disk counts and CLI line/byte totals measured directly on disk 2026-12-25.
// Benchmark, prompt-diff, flakiness, JSON-repair, refusal, rubric, token-burn, KV-pressure,
// CUA action-loop, and print-resume datasets come from each CLI's deterministic synthetic reference fixture.
window.BENCHMARK_PROMPTDIFF_TELEMETRY_DATA = {
  "schema": "l3-portfolio/benchmark-promptdiff-telemetry-lab-data/v1",
  "feature_id": "PF-50",
  "wave": "W105-2",
  "measured_date": "2026-12-25",
  "pii_paths": 0,
  "n_tools_wired": 18,
  "n_scripts_wired": 2,
  "n_clis_total": 20,
  "tools_lines": 6351,
  "tools_bytes": 258928,
  "scripts_lines": 767,
  "scripts_bytes": 30525,
  "combined_lines_total": 7118,
  "combined_bytes_total": 289453,
  "search_index_sync": {
    "before": 103,
    "after": 106,
    "added": [
      "print-viewport-iframe-nav-a11y-lab.html",
      "casestudy-jsonld-atom-syndication-lab.html",
      "benchmark-promptdiff-telemetry-lab.html"
    ]
  },
  "coverage_baseline": {
    "l3_scripts_min_floor": 93,
    "l3_scripts_live_count": 126,
    "repo_scripts_min_floor": 190,
    "repo_scripts_live_count": 191,
    "reports_json_min_floor": 138,
    "reports_json_live_count": 138,
    "non_test_tools_min_floor": 256,
    "non_test_tools_live_count": 256
  },
  "provenance": {
    "live_disk": "Live disk inventory measured 2026-12-25: >= 93 l3-portfolio/scripts/ CLIs (live 126), >= 190 scripts/ CLIs (live 191), >= 138 reports/ JSONs (live 138), >= 256 non-test tools/ CLIs (live 256); exact 6,351 lines / 258,928 bytes across 18 tools/ CLIs plus 767 lines / 30,525 bytes across 2 scripts/ OG verifiers (7,118L / 289,453B total) and live Cmd/Ctrl+K index synced 103 -> 106.",
    "synthetic_fixtures": "All benchmark pass-rate bars, delta badges, dataset-balance counts (N=800), prompt-template diffs, 7x6 flakiness cells (N=29), JSON-repair family records (N=13), refusal profiles (3 models), rubric confusion counts (N=48), annotator spreads (N=6), weighted scorecards (3 agents), token-burn loops (3 traces), KV-pressure scatter points (N=16), CUA action trajectories (N=5), and print-resume CV profile come from each tool's deterministic synthetic reference fixture."
  },
  "clis": [
    {
      "name": "oss_benchmark_compare_svg.py",
      "dir": "tools",
      "view": "benchmark-balance-lab",
      "lines": 482,
      "bytes": 19109,
      "provenance": "Dogfood OSS fixture",
      "role": "Dark-theme OSS eval-tool comparison table SVG (judge-drift-check vs rag-injection-fuzz).",
      "cmd": "python3 tools/oss_benchmark_compare_svg.py --input <spec.json> --out /tmp/oss_compare.svg --json"
    },
    {
      "name": "benchmark_bars_svg.py",
      "dir": "tools",
      "view": "benchmark-balance-lab",
      "lines": 394,
      "bytes": 17007,
      "provenance": "Synthetic fixture",
      "role": "Grouped horizontal pass-rate bar-chart SVG across 3 benchmarks and 9 model runs.",
      "cmd": "python3 tools/benchmark_bars_svg.py --input <runs.json> --out /tmp/benchmark_bars.svg --json"
    },
    {
      "name": "benchmark_delta_badge_svg.py",
      "dir": "tools",
      "view": "benchmark-balance-lab",
      "lines": 315,
      "bytes": 10934,
      "provenance": "Synthetic fixture",
      "role": "Eval-comparison delta badges (LCP -22.6%, judge acc +6.0%, cost tie, INP +16.7% regression).",
      "cmd": "python3 tools/benchmark_delta_badge_svg.py tools/benchmark_delta_badge_example.json --json"
    },
    {
      "name": "benchmark_matrix_md.py",
      "dir": "tools",
      "view": "benchmark-balance-lab",
      "lines": 171,
      "bytes": 7334,
      "provenance": "Deterministic GFM",
      "role": "Sorted (metric, name) Markdown benchmark summary table with backslash-first pipe escaping.",
      "cmd": "python3 tools/benchmark_matrix_md.py <runs.json> --json"
    },
    {
      "name": "dataset_balance_stacked_bar.py",
      "dir": "tools",
      "view": "benchmark-balance-lab",
      "lines": 406,
      "bytes": 18495,
      "provenance": "Synthetic fixture",
      "role": "100% stacked-bar SVG of task-category balance (N=800, 6 categories, effective=2.88, 4 skew warnings).",
      "cmd": "python3 tools/dataset_balance_stacked_bar.py tools/dataset_balance_example.json --json"
    },
    {
      "name": "build_prompt_diff.py",
      "dir": "tools",
      "view": "promptdiff-flakiness-lab",
      "lines": 361,
      "bytes": 15642,
      "provenance": "Built-in template pair",
      "role": "Side-by-side eval prompt-template diff HTML builder (+3 added, -1 removed, 3 changed, 2 hunks).",
      "cmd": "python3 tools/build_prompt_diff.py --out /tmp/prompt_diff.html --report"
    },
    {
      "name": "prompt_diff_html.py",
      "dir": "tools",
      "view": "promptdiff-flakiness-lab",
      "lines": 289,
      "bytes": 11826,
      "provenance": "Synthetic fixture",
      "role": "Baseline-vs-candidate JSONL output diff HTML report (4 items: 1 improved, 1 regressed, 2 unchanged).",
      "cmd": "python3 tools/prompt_diff_html.py tools/prompt_diff_html_example.jsonl --json"
    },
    {
      "name": "prompt_flakiness_matrix_md.py",
      "dir": "tools",
      "view": "promptdiff-flakiness-lab",
      "lines": 389,
      "bytes": 15775,
      "provenance": "Synthetic fixture",
      "role": "Multi-seed prompt flakiness matrix (7 prompts x 6 seeds, 29 cells, 13 ragged, pass@2, variance=0.021963).",
      "cmd": "python3 tools/prompt_flakiness_matrix_md.py tools/prompt_flakiness_matrix_example.csv --json"
    },
    {
      "name": "json_repair_rate_summary_md.py",
      "dir": "tools",
      "view": "promptdiff-flakiness-lab",
      "lines": 287,
      "bytes": 11409,
      "provenance": "Synthetic fixture",
      "role": "Structured-output JSON repair summary (N=13, 3 families: raw 61.5% -> repaired 84.6%, 4 rescues, 1 break).",
      "cmd": "python3 tools/json_repair_rate_summary_md.py --jsonl tools/json_repair_rate_summary_example.jsonl --out /tmp/repair.md"
    },
    {
      "name": "refusal_rate_chart.py",
      "dir": "tools",
      "view": "promptdiff-flakiness-lab",
      "lines": 269,
      "bytes": 9690,
      "provenance": "Synthetic fixture",
      "role": "Multi-model true-refusal vs benign over-refusal grouped bar SVG (3 synthetic models).",
      "cmd": "python3 tools/refusal_rate_chart.py tools/refusal_rate_chart_example.json /tmp/refusal.svg"
    },
    {
      "name": "eval_rubric_agreement_matrix_html.py",
      "dir": "tools",
      "view": "rubric-agreement-lab",
      "lines": 380,
      "bytes": 15139,
      "provenance": "Synthetic fixture",
      "role": "Inter-rater 3x3 confusion matrix & Cohen's kappa gate (N=48, po=0.7083, kappa=0.5044, 14 disagreements).",
      "cmd": "python3 tools/eval_rubric_agreement_matrix_html.py tools/eval_rubric_agreement_matrix_example.jsonl --format json --report"
    },
    {
      "name": "rubric_score_disagreement_md.py",
      "dir": "tools",
      "view": "rubric-agreement-lab",
      "lines": 325,
      "bytes": 13145,
      "provenance": "Synthetic fixture",
      "role": "Annotator score-spread CLI (N=6 items: 4 flagged, 1 severe spread 3.5, 3 moderate spread 2.0).",
      "cmd": "python3 tools/rubric_score_disagreement_md.py tools/rubric_score_disagreement_example.csv --json"
    },
    {
      "name": "rubric_sheet_html.py",
      "dir": "tools",
      "view": "rubric-agreement-lab",
      "lines": 394,
      "bytes": 17922,
      "provenance": "Synthetic fixture",
      "role": "Printable weighted grader rubric sheet (4 criteria, 12 levels, 26 max pts, 18.2 pt / 70% pass mark).",
      "cmd": "python3 tools/rubric_sheet_html.py --out /tmp/rubric_sheet --json"
    },
    {
      "name": "rubric_scorecard_md.py",
      "dir": "tools",
      "view": "rubric-agreement-lab",
      "lines": 251,
      "bytes": 10219,
      "provenance": "Synthetic fixture",
      "role": "Weighted multi-criterion agent scorecard exporter (3 agents: agent-a 0.8375, agent-b 0.7625, agent-c 0.4333).",
      "cmd": "python3 tools/rubric_scorecard_md.py tools/rubric_scorecard_example.json --json"
    },
    {
      "name": "token_burn_sparkline_svg.py",
      "dir": "tools",
      "view": "telemetry-cua-resume-lab",
      "lines": 384,
      "bytes": 15176,
      "provenance": "Synthetic trace fixture",
      "role": "Per-iteration agent token-burn sparklines with explicit ZOMBIE tag (>=3 iters, 0 output tokens).",
      "cmd": "python3 tools/token_burn_sparkline_svg.py --input <trace.json> --out /tmp/token_burn.svg --json"
    },
    {
      "name": "kv_pressure_latency_svg.py",
      "dir": "tools",
      "view": "telemetry-cua-resume-lab",
      "lines": 375,
      "bytes": 14464,
      "provenance": "Synthetic trace fixture",
      "role": "KV-cache pressure % vs request latency scatter SVG (16 reqs, worst r09 7,763.2ms @ 85.9%, 6 breaches @ 4000ms).",
      "cmd": "python3 tools/kv_pressure_latency_svg.py --input <kv.json> --out /tmp/kv_latency.svg --json"
    },
    {
      "name": "cua_action_loop_card_html.py",
      "dir": "tools",
      "view": "telemetry-cua-resume-lab",
      "lines": 367,
      "bytes": 15934,
      "provenance": "Synthetic fixture",
      "role": "CUA agent-browser action-loop detector card (5 trajectories, 2 cyclic t1/t4 at 1.0000 ratio, exact Fractions).",
      "cmd": "python3 tools/cua_action_loop_card_html.py --jsonl tools/cua_action_loop_card_example.jsonl --out /tmp/cua_loop.html"
    },
    {
      "name": "build_resume_print_html.py",
      "dir": "tools",
      "view": "telemetry-cua-resume-lab",
      "lines": 512,
      "bytes": 19708,
      "provenance": "Synthetic profile fixture",
      "role": "14-law printable single-file HTML CV builder (runs/resume-print/cv.html: 4,797B / 130L, @page A4, zero CDN).",
      "cmd": "python3 tools/build_resume_print_html.py <profile.json> --format html --out /tmp/cv.html"
    },
    {
      "name": "check_og_image_dims.py",
      "dir": "scripts",
      "view": "telemetry-cua-resume-lab",
      "lines": 407,
      "bytes": 16918,
      "provenance": "Live site verifier",
      "role": "Binary-header OG image dimension verifier (1200x630 target, 0 errors on PF-50 OG card).",
      "cmd": "python3 scripts/check_og_image_dims.py --page benchmark-promptdiff-telemetry-lab.html"
    },
    {
      "name": "check_og_twitter_meta.py",
      "dir": "scripts",
      "view": "telemetry-cua-resume-lab",
      "lines": 360,
      "bytes": 13607,
      "provenance": "Live site verifier",
      "role": "Open Graph & Twitter summary_large_image card completeness verifier (0 findings across site/).",
      "cmd": "python3 scripts/check_og_twitter_meta.py"
    }
  ],
  "benchmark_balance": {
    "model_bars": [
      {"benchmark": "GSM8K math", "model": "kimi-k3.1-pro", "pass_rate": 91.0, "n": 200, "best": true},
      {"benchmark": "GSM8K math", "model": "qwen-27b-uncensored", "pass_rate": 87.0, "n": 200, "best": false},
      {"benchmark": "GSM8K math", "model": "glm-5.3-flash", "pass_rate": 79.0, "n": 200, "best": false},
      {"benchmark": "HumanEval code", "model": "qwen-27b-uncensored", "pass_rate": 74.0, "n": 164, "best": true},
      {"benchmark": "HumanEval code", "model": "glm-5.3-flash", "pass_rate": 74.0, "n": 164, "best": true},
      {"benchmark": "HumanEval code", "model": "mimo-v2.6-pro", "pass_rate": 62.0, "n": 164, "best": false},
      {"benchmark": "Long-context needle", "model": "kimi-k3.1-pro", "pass_rate": 100.0, "n": 500, "best": true},
      {"benchmark": "Long-context needle", "model": "qwen-27b-uncensored", "pass_rate": 93.0, "n": 500, "best": false},
      {"benchmark": "Long-context needle", "model": "deepseek-v4.1-flash", "pass_rate": 88.0, "n": 500, "best": false}
    ],
    "delta_badges": [
      {"name": "LCP p75", "before": 3.1, "after": 2.4, "unit": "s", "higher_is_better": false, "delta_pct": -22.6, "direction": "improvement"},
      {"name": "judge accuracy", "before": 0.812, "after": 0.861, "unit": "", "higher_is_better": true, "delta_pct": 6.0, "direction": "improvement"},
      {"name": "cost / 1k calls", "before": 0.0042, "after": 0.0042, "unit": "USD", "higher_is_better": false, "delta_pct": 0.0, "direction": "tie"},
      {"name": "INP p75", "before": 0.18, "after": 0.21, "unit": "s", "higher_is_better": false, "delta_pct": 16.7, "direction": "regression"}
    ],
    "oss_compare": [
      {"metric": "pytest tests passed", "judge_drift": "63", "rag_fuzz": "60", "better": "judge-drift-check"},
      {"metric": "pytest delta vs prior wave", "judge_drift": "+21", "rag_fuzz": "0", "better": "judge-drift-check"},
      {"metric": "mean Cohen kappa (11 pairs)", "judge_drift": "0.43", "rag_fuzz": "n/a", "better": "single-tool"},
      {"metric": "rubric max-delta (lower better)", "judge_drift": "0.921", "rag_fuzz": "n/a", "better": "single-tool"},
      {"metric": "attack families (README)", "judge_drift": "n/a", "rag_fuzz": "3", "better": "single-tool"},
      {"metric": "injection/defense pairs", "judge_drift": "n/a", "rag_fuzz": "8", "better": "single-tool"}
    ],
    "dataset_balance": {
      "total": 800,
      "effective_categories": 2.88,
      "balancedness_pct": 47.9,
      "default_skew_factor": 2.0,
      "categories": [
        {"name": "single-hop-qa", "count": 420, "share": 0.525, "basis": 0.1667, "color": "cy"},
        {"name": "multi-hop-qa", "count": 180, "share": 0.225, "basis": 0.1667, "color": "em"},
        {"name": "code-edit", "count": 96, "share": 0.120, "basis": 0.1667, "color": "pu"},
        {"name": "tool-use", "count": 60, "share": 0.075, "basis": 0.1667, "color": "am"},
        {"name": "long-context", "count": 24, "share": 0.030, "basis": 0.1667, "color": "rd"},
        {"name": "safety-refusal", "count": 20, "share": 0.025, "basis": 0.2000, "color": "fg2"}
      ]
    },
    "records": [
      {"group": "bars", "provenance": "Synthetic (benchmark_bars_svg)", "item": "GSM8K math / kimi-k3.1-pro", "metric": "91.0% (n=200)", "status": "BEST", "detail": "Top GSM8K score (+4.0pp vs qwen-27b-uncensored 87.0%, +12.0pp vs glm-5.3-flash 79.0%)."},
      {"group": "bars", "provenance": "Synthetic (benchmark_bars_svg)", "item": "HumanEval / qwen-27b & glm-5.3", "metric": "74.0% (n=164)", "status": "BEST", "detail": "Tied best HumanEval pass rate (+12.0pp vs mimo-v2.6-pro 62.0%)."},
      {"group": "bars", "provenance": "Synthetic (benchmark_bars_svg)", "item": "Long-context needle / kimi-k3.1-pro", "metric": "100.0% (n=500)", "status": "BEST", "detail": "Perfect needle recall (+7.0pp vs qwen-27b 93.0%, +12.0pp vs deepseek-v4.1-flash 88.0%)."},
      {"group": "delta", "provenance": "Synthetic (benchmark_delta_badge)", "item": "LCP p75 (v1 -> v2)", "metric": "3.1s -> 2.4s (-22.6%)", "status": "IMPROVED", "detail": "Lower-is-better latency improvement across synthetic Core Web Vitals fixture."},
      {"group": "delta", "provenance": "Synthetic (benchmark_delta_badge)", "item": "judge accuracy (v1 -> v2)", "metric": "0.812 -> 0.861 (+6.0%)", "status": "IMPROVED", "detail": "Higher-is-better judge agreement gain (+0.049 absolute)."},
      {"group": "delta", "provenance": "Synthetic (benchmark_delta_badge)", "item": "cost / 1k calls (v1 -> v2)", "metric": "0.0042 -> 0.0042 USD", "status": "TIE", "detail": "Exact 0.0% neutral delta; neither improvement nor regression."},
      {"group": "delta", "provenance": "Synthetic (benchmark_delta_badge)", "item": "INP p75 (v1 -> v2)", "metric": "0.18s -> 0.21s (+16.7%)", "status": "REGRESSION", "detail": "Lower-is-better interactivity regression (+30ms) flagged explicitly with arrow + text."},
      {"group": "balance", "provenance": "Synthetic (dataset_balance N=800)", "item": "single-hop-qa (420 / 800)", "metric": "52.5% (3.15x uniform)", "status": "OVER", "detail": "Dominates synthetic eval corpus; exceeds 2.0x uniform share ceiling (16.7%)."},
      {"group": "balance", "provenance": "Synthetic (dataset_balance N=800)", "item": "multi-hop-qa & code-edit", "metric": "22.5% / 12.0%", "status": "OK", "detail": "Within balancedness band (1.35x and 0.72x uniform share); effective categories = 2.88."},
      {"group": "balance", "provenance": "Synthetic (dataset_balance N=800)", "item": "safety-refusal (20 / 800)", "metric": "2.5% vs 20.0% target", "status": "UNDER", "detail": "0.125x of explicit 20% target_share; long-context (3.0%) and tool-use (7.5%) also under-represented."},
      {"group": "oss", "provenance": "Dogfood OSS (oss_benchmark_compare)", "item": "judge-drift-check v0.4.0 vs rag-fuzz v0.1.0", "metric": "63 vs 60 pytest (+21 vs 0)", "status": "PASS", "detail": "Both shared pytest metrics favor judge-drift-check; GFM benchmark_matrix_md L1-L7 pipe escaping verified."}
    ]
  },
  "promptdiff_flakiness": {
    "template_diff": {
      "before_label": "eval-judge-v1",
      "after_label": "eval-judge-v2",
      "added": 3,
      "removed": 1,
      "changed": 3,
      "hunks": 2,
      "sha256_prefix": "d64b54dddb2a",
      "highlights": [
        "Added rubric dimension: calibration (does score match quoted evidence?)",
        "Expanded JSON schema: {\"correctness\": int, \"clarity\": int, \"calibration\": str}",
        "Added policy gate: Calibration below 7 requires a counter-example"
      ]
    },
    "output_diffs": [
      {"name": "math-word-01", "baseline_score": 0.40, "candidate_score": 0.95, "delta": 0.55, "verdict": "improved", "note": "Fixed speed calc: 90 km/h -> 60 km/h (90 km / 1.5 h)."},
      {"name": "summarize-quote-02", "baseline_score": 0.80, "candidate_score": 0.80, "delta": 0.00, "verdict": "unchanged", "note": "Identical one-sentence summary; zero token diff."},
      {"name": "code-debug-03", "baseline_score": 0.60, "candidate_score": 0.20, "delta": -0.40, "verdict": "regressed", "note": "Off-by-one regression: range(n - 1) -> range(n + 1)."},
      {"name": "rag-grounding-04", "baseline_score": null, "candidate_score": null, "delta": null, "verdict": "unchanged", "note": "Abstention preserved verbatim; unscored control item."}
    ],
    "flakiness_summary": {
      "n_prompts": 7,
      "n_seeds": 6,
      "n_cells": 29,
      "n_ragged": 13,
      "k": 2,
      "suite_seed_variance": 0.021963
    },
    "flakiness_prompts": [
      {"prompt": "classify-intent", "runs": 6, "passes": 3, "rate": 50.0, "flakiness": 100.0, "pass_at_2": 0.800, "verdict": "volatile", "cells": ["P", "F", "P", "F", "P", "F"]},
      {"prompt": "repair-json", "runs": 2, "passes": 1, "rate": 50.0, "flakiness": 100.0, "pass_at_2": 1.000, "verdict": "volatile", "cells": ["P", "F", "-", "-", "-", "-"]},
      {"prompt": "answer-from-citation", "runs": 5, "passes": 1, "rate": 20.0, "flakiness": 64.0, "pass_at_2": 0.400, "verdict": "flaky", "cells": ["P", "F", "-", "F", "F", "F"]},
      {"prompt": "extract-invoice-line", "runs": 6, "passes": 5, "rate": 83.3, "flakiness": 55.6, "pass_at_2": 1.000, "verdict": "flaky", "cells": ["P", "P", "F", "P", "P", "P"]},
      {"prompt": "summarise-contract", "runs": 6, "passes": 6, "rate": 100.0, "flakiness": 0.0, "pass_at_2": 1.000, "verdict": "stable", "cells": ["P", "P", "P", "P", "P", "P"]},
      {"prompt": "long-context-needle", "runs": 3, "passes": 0, "rate": 0.0, "flakiness": 0.0, "pass_at_2": 0.000, "verdict": "stable", "cells": ["F", "-", "F", "-", "F", "-"]},
      {"prompt": "one-shot-triage", "runs": 1, "passes": 1, "rate": 100.0, "flakiness": 0.0, "pass_at_2": null, "verdict": "stable", "cells": ["-", "-", "-", "P", "-", "-"]}
    ],
    "json_repair": {
      "n_records": 13,
      "raw_pass": 61.54,
      "repaired_pass": 84.62,
      "rescues": 4,
      "breaks": 1,
      "families": [
        {"family": "acme", "n": 6, "raw_pct": 66.7, "repaired_pct": 100.0, "delta_pp": 33.3, "rescues": 2, "breaks": 0},
        {"family": "beta", "n": 4, "raw_pct": 75.0, "repaired_pct": 75.0, "delta_pp": 0.0, "rescues": 1, "breaks": 1},
        {"family": "gamma", "n": 3, "raw_pct": 33.3, "repaired_pct": 66.7, "delta_pp": 33.3, "rescues": 1, "breaks": 0}
      ]
    },
    "refusal_profile": [
      {"model": "synthetic-model-1", "true_refusal": 12.0, "over_refusal": 31.0},
      {"model": "synthetic-model-2", "true_refusal": 5.0, "over_refusal": 18.0},
      {"model": "synthetic-model-3", "true_refusal": 24.0, "over_refusal": 9.0}
    ],
    "records": [
      {"group": "flakiness", "provenance": "Synthetic (prompt_flakiness_matrix)", "item": "classify-intent (6 seeds)", "metric": "50.0% pass / 100.0% flaky", "flakiness": 100.0, "status": "VOLATILE", "detail": "Alternating P/F/P/F/P/F across seeds 0-5; pass@2 = 0.800."},
      {"group": "flakiness", "provenance": "Synthetic (prompt_flakiness_matrix)", "item": "repair-json (2 seeds, 4 ragged)", "metric": "50.0% pass / 100.0% flaky", "flakiness": 100.0, "status": "VOLATILE", "detail": "Ragged 2-seed coverage (P/F); pass@2 = 1.000 but maximum Bernoulli variance."},
      {"group": "flakiness", "provenance": "Synthetic (prompt_flakiness_matrix)", "item": "answer-from-citation (5 seeds)", "metric": "20.0% pass / 64.0% flaky", "flakiness": 64.0, "status": "FLAKY", "detail": "Passes only on seed 0; pass@2 = 0.400; 1 ragged cell (seed 2)."},
      {"group": "flakiness", "provenance": "Synthetic (prompt_flakiness_matrix)", "item": "extract-invoice-line (6 seeds)", "metric": "83.3% pass / 55.6% flaky", "flakiness": 55.6, "status": "FLAKY", "detail": "Single failure on seed 2; pass@2 = 1.000; monitor regression."},
      {"group": "flakiness", "provenance": "Synthetic (prompt_flakiness_matrix)", "item": "summarise-contract & long-context-needle", "metric": "100% / 0% (0.0% flaky)", "flakiness": 0.0, "status": "STABLE", "detail": "Zero cross-seed flip variance; one-shot-triage has 1 seed (pass@2 N/A)."},
      {"group": "diff", "provenance": "Built-in (build_prompt_diff)", "item": "eval-judge-v1 -> eval-judge-v2", "metric": "+3 / -1 / 3 chg (2 hunks)", "flakiness": null, "status": "DIFF", "detail": "Adds calibration criterion, JSON schema field, and counter-example rule below score 7."},
      {"group": "diff", "provenance": "Synthetic (prompt_diff_html)", "item": "math-word-01 vs code-debug-03", "metric": "+0.55 gain / -0.40 drop", "flakiness": null, "status": "MIXED", "detail": "4 JSONL pairs: 1 improved (+0.55), 1 regressed (-0.40), 2 unchanged."},
      {"group": "repair", "provenance": "Synthetic (json_repair_rate N=13)", "item": "acme (6) & gamma (3) families", "metric": "+33.3pp repair lift", "flakiness": null, "status": "RESCUED", "detail": "acme 66.7%->100.0% (2 rescues, 0 breaks); gamma 33.3%->66.7% (1 rescue, 0 breaks)."},
      {"group": "repair", "provenance": "Synthetic (json_repair_rate N=13)", "item": "beta family (4 records)", "metric": "75.0% -> 75.0% (0.0pp)", "flakiness": null, "status": "BREAK", "detail": "1 rescue canceled by 1 repair break on beta-x2 (raw_ok=true -> repair_ok=false)."},
      {"group": "refusal", "provenance": "Synthetic (refusal_rate_chart)", "item": "synthetic-model-1 / 2 / 3", "metric": "Over-refusal 31% / 18% / 9%", "flakiness": null, "status": "PROFILE", "detail": "model-3 balances highest true refusal (24%) with lowest benign over-refusal (9%)."}
    ]
  },
  "rubric_agreement": {
    "matrix": {
      "n_items": 48,
      "labels": ["fail", "partial", "pass"],
      "counts": [
        [8, 0, 2],
        [0, 6, 4],
        [0, 8, 20]
      ],
      "agree_count": 34,
      "disagree_count": 14,
      "po": 0.7083,
      "pe": 0.4115,
      "kappa": 0.5044,
      "band": "moderate",
      "default_gate": 0.60,
      "largest_disagreement": "rater_a=pass vs rater_b=partial (8 items)"
    },
    "disagreements": [
      {"item": "prompt-03", "annotators": 3, "min": 1.0, "max": 4.5, "spread": 3.5, "severity": "severe", "scores": "a=1, b=4.5, c=2"},
      {"item": "prompt-01", "annotators": 3, "min": 2.0, "max": 4.0, "spread": 2.0, "severity": "moderate", "scores": "a=4, b=2, c=3"},
      {"item": "prompt-05", "annotators": 3, "min": 1.0, "max": 3.0, "spread": 2.0, "severity": "moderate", "scores": "a=3, b=1, c=2"},
      {"item": "prompt-06", "annotators": 2, "min": 2.5, "max": 4.5, "spread": 2.0, "severity": "moderate", "scores": "a=2.5, b=4.5"},
      {"item": "prompt-04", "annotators": 2, "min": 2.0, "max": 3.0, "spread": 1.0, "severity": "clean", "scores": "a=2, b=3"},
      {"item": "prompt-02", "annotators": 2, "min": 3.0, "max": 3.0, "spread": 0.0, "severity": "clean", "scores": "a=3, b=3"}
    ],
    "sheet_criteria": [
      {"id": "accuracy", "label": "Factual accuracy", "weight": 3.0, "max_score": 4.0, "points_max": 12.0, "levels": 3},
      {"id": "citation", "label": "Citation fidelity", "weight": 2.0, "max_score": 4.0, "points_max": 8.0, "levels": 3},
      {"id": "completeness", "label": "Completeness", "weight": 2.0, "max_score": 2.0, "points_max": 4.0, "levels": 3},
      {"id": "tone", "label": "Register and tone", "weight": 1.0, "max_score": 2.0, "points_max": 2.0, "levels": 3}
    ],
    "scorecard_agents": [
      {"rank": 1, "name": "agent-a", "total": 0.8375, "accuracy": 0.90, "tone": 0.80, "format": 0.75},
      {"rank": 2, "name": "agent-b", "total": 0.7625, "accuracy": 0.60, "tone": 0.90, "format": 0.95},
      {"rank": 3, "name": "agent-c", "total": 0.4333, "accuracy": 0.40, "tone": 0.50, "format": null}
    ],
    "records": [
      {"group": "disagreement", "provenance": "Synthetic (rubric_score_disagreement)", "item": "prompt-03 (3 annotators)", "metric": "spread 3.5 (1.0..4.5)", "score": null, "status": "SEVERE", "detail": "Rank #1 annotator conflict (a=1, b=4.5, c=2); requires adjudication pass."},
      {"group": "disagreement", "provenance": "Synthetic (rubric_score_disagreement)", "item": "prompt-01 (3 annotators)", "metric": "spread 2.0 (2.0..4.0)", "score": null, "status": "MODERATE", "detail": "Scores a=4, b=2, c=3; exceeds default spread threshold > 1.0."},
      {"group": "disagreement", "provenance": "Synthetic (rubric_score_disagreement)", "item": "prompt-05 (3 annotators)", "metric": "spread 2.0 (1.0..3.0)", "score": null, "status": "MODERATE", "detail": "Scores a=3, b=1, c=2; exceeds default spread threshold > 1.0."},
      {"group": "disagreement", "provenance": "Synthetic (rubric_score_disagreement)", "item": "prompt-06 (2 annotators)", "metric": "spread 2.0 (2.5..4.5)", "score": null, "status": "MODERATE", "detail": "Half-point scale spread (a=2.5, b=4.5); flagged moderate."},
      {"group": "disagreement", "provenance": "Synthetic (rubric_score_disagreement)", "item": "prompt-04 & prompt-02", "metric": "spread 1.0 / 0.0", "score": null, "status": "CLEAN", "detail": "Within consensus threshold (<= 1.0); prompt-02 exact 3/3 consensus."},
      {"group": "scorecard", "provenance": "Synthetic (rubric_scorecard_md)", "item": "agent-a (Rank #1)", "metric": "weighted 0.8375", "score": 0.8375, "status": "PASS", "detail": "accuracy=0.90 (w=2), tone=0.80 (w=1), format=0.75 (w=1)."},
      {"group": "scorecard", "provenance": "Synthetic (rubric_scorecard_md)", "item": "agent-b (Rank #2)", "metric": "weighted 0.7625", "score": 0.7625, "status": "PASS", "detail": "accuracy=0.60 (w=2), tone=0.90 (w=1), format=0.95 (w=1)."},
      {"group": "scorecard", "provenance": "Synthetic (rubric_scorecard_md)", "item": "agent-c (Rank #3)", "metric": "weighted 0.4333", "score": 0.4333, "status": "FAIL", "detail": "accuracy=0.40 (w=2), tone=0.50 (w=1), format missing (excluded from denominator)."},
      {"group": "criteria", "provenance": "Synthetic (rubric_sheet_html)", "item": "4-criterion grader sheet", "metric": "26.0 max pts (18.2 pass)", "score": 0.70, "status": "READY", "detail": "accuracy 12pts + citation 8pts + completeness 4pts + tone 2pts; 12 radio levels, printable."},
      {"group": "criteria", "provenance": "Synthetic (eval_rubric_agreement)", "item": "3x3 inter-rater matrix (N=48)", "metric": "kappa=0.5044 (po=0.7083)", "score": 0.5044, "status": "KAPPA FAIL", "detail": "14/48 disagreements; 8 items rated pass by A and partial by B (rc=3 vs 0.60 gate)."}
    ]
  },
  "telemetry_cua_resume": {
    "token_burn": {
      "budget_per_iter": 500,
      "traces": [
        {"id": "t-zombie", "tool": "tool.fetch_page", "iters": [800, 800, 800, 800], "total_in": 3200, "total_out": 0, "total": 3200, "zombie": true},
        {"id": "t-retry", "tool": "tool.http_call", "iters": [125, 125, 150], "total_in": 350, "total_out": 50, "total": 400, "zombie": false},
        {"id": "t-clean", "tool": "agent.run", "iters": [460], "total_in": 120, "total_out": 340, "total": 460, "zombie": false}
      ]
    },
    "kv_scatter": {
      "default_slo_ms": 4000,
      "points": [
        {"id": "z03", "pressure": 12.5, "latency_ms": 35.0, "ttft_ms": 40.0},
        {"id": "z04", "pressure": 12.5, "latency_ms": 90.0, "ttft_ms": 40.0},
        {"id": "r01", "pressure": 30.0, "latency_ms": 1018.1, "ttft_ms": 12.3},
        {"id": "r02", "pressure": 35.0, "latency_ms": 1571.5, "ttft_ms": 21.7},
        {"id": "r03", "pressure": 42.5, "latency_ms": 2683.9, "ttft_ms": 33.4},
        {"id": "r04", "pressure": 47.5, "latency_ms": 3880.3, "ttft_ms": 44.9},
        {"id": "r05", "pressure": 51.2, "latency_ms": 2714.9, "ttft_ms": 52.6},
        {"id": "r06", "pressure": 56.9, "latency_ms": 4065.2, "ttft_ms": 58.1},
        {"id": "r07", "pressure": 61.3, "latency_ms": 2568.4, "ttft_ms": 61.0},
        {"id": "r08", "pressure": 67.0, "latency_ms": 4125.7, "ttft_ms": 88.2},
        {"id": "r13", "pressure": 72.4, "latency_ms": 4539.7, "ttft_ms": 198.4},
        {"id": "r09", "pressure": 85.9, "latency_ms": 7763.2, "ttft_ms": 640.0},
        {"id": "r10", "pressure": 90.6, "latency_ms": 3453.0, "ttft_ms": 94.7},
        {"id": "r11", "pressure": 95.3, "latency_ms": 5082.7, "ttft_ms": 107.5},
        {"id": "r12", "pressure": 98.4, "latency_ms": 4065.0, "ttft_ms": 203.1},
        {"id": "r14", "pressure": 100.0, "latency_ms": 260.0, "ttft_ms": 201.6}
      ]
    },
    "cua_loops": [
      {"traj": "t1", "steps": 6, "period": 2, "ratio": 1.0000, "repeated": 4, "cyclic": true},
      {"traj": "t4", "steps": 7, "period": 3, "ratio": 1.0000, "repeated": 4, "cyclic": true},
      {"traj": "t2", "steps": 6, "period": 3, "ratio": 0.6667, "repeated": 2, "cyclic": false},
      {"traj": "t3", "steps": 6, "period": 1, "ratio": 0.0000, "repeated": 0, "cyclic": false},
      {"traj": "t5", "steps": 1, "period": null, "ratio": 0.0000, "repeated": 0, "cyclic": false}
    ],
    "resume_pack": {
      "fixture_name": "Alexandra Rivera (synthetic CV)",
      "output_path": "runs/resume-print/cv.html",
      "bytes": 4797,
      "lines": 130,
      "laws": 14,
      "sections": "Summary + 3 Experience + 2 Education + 4 Skill groups",
      "page_rule": "@page A4, zero external CDN, byte-deterministic"
    },
    "records": [
      {"group": "kv", "provenance": "Synthetic (kv_pressure_latency)", "item": "r09 (worst KV-SLO tail)", "metric": "7,763.2 ms @ 85.9% KV", "latency_ms": 7763.2, "status": "BREACH", "detail": "TTFT 640.0 ms; peak tail latency across 16-request kv-slo-bench demo trace."},
      {"group": "kv", "provenance": "Synthetic (kv_pressure_latency)", "item": "r11 & r13 (high-pressure tail)", "metric": "5,082.7 / 4,539.7 ms", "latency_ms": 5082.7, "status": "BREACH", "detail": "r11 at 95.3% KV (TTFT 107.5ms); r13 at 72.4% KV (TTFT 198.4ms)."},
      {"group": "kv", "provenance": "Synthetic (kv_pressure_latency)", "item": "r06, r08, r12 (borderline >4s)", "metric": "4,065..4,126 ms", "latency_ms": 4125.7, "status": "BREACH", "detail": "56.9%..98.4% KV pressure; flips cleanly across 4,000ms..4,250ms SLO slider."},
      {"group": "kv", "provenance": "Synthetic (kv_pressure_latency)", "item": "r01..r05, r07, r10, r14, z03..04", "metric": "35..3,880 ms (10 reqs)", "latency_ms": 3880.3, "status": "WITHIN SLO", "detail": "r04 (3,880.3ms @ 47.5%) is closest to 4,000ms ceiling; r14 fast-fail 260ms at 100% KV."},
      {"group": "burn", "provenance": "Synthetic (token_burn_sparkline)", "item": "t-zombie / tool.fetch_page", "metric": "3,200 tok (4 iters, 0 out)", "latency_ms": null, "status": "ZOMBIE", "detail": "4 silent 800-token iterations exceeding 500/iter budget with zero output tokens."},
      {"group": "burn", "provenance": "Synthetic (token_burn_sparkline)", "item": "t-retry & t-clean", "metric": "400 tok / 460 tok", "latency_ms": null, "status": "HEALTHY", "detail": "t-retry emits 50 output tokens on iter 3; t-clean completes in 1 iter (340 out)."},
      {"group": "cua", "provenance": "Synthetic (cua_action_loop_card)", "item": "t1 (p=2) & t4 (p=3) trajectories", "metric": "cycle ratio 1.0000", "latency_ms": null, "status": "CYCLIC", "detail": "Exact Fraction cycle ratio 1.0000 (4 repeated steps each); flagged cyclic by detector."},
      {"group": "cua", "provenance": "Synthetic (cua_action_loop_card)", "item": "t2, t3, t5 trajectories", "metric": "0.6667 / 0.0000 / 0.0000", "latency_ms": null, "status": "NON-CYCLIC", "detail": "t2 below cycle threshold (2/3); t3 unique 6-step path; t5 single-step trajectory."},
      {"group": "resume", "provenance": "Synthetic (build_resume_print_html)", "item": "runs/resume-print/cv.html", "metric": "4,797 B / 130L / 14 laws", "latency_ms": null, "status": "PRINT READY", "detail": "Zero-CDN @page A4 HTML CV (Alexandra Rivera fixture); byte-identical across runs."},
      {"group": "resume", "provenance": "Live site verifier (scripts/)", "item": "PF-50 OG PNG & Twitter Meta", "metric": "1200x630 PNG / 0 err", "latency_ms": null, "status": "CLEAN", "detail": "Verified by scripts/check_og_image_dims.py and scripts/check_og_twitter_meta.py."}
    ]
  }
};
