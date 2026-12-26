// eval-pareto-ci-tiebreak-h3-telemetry-lab-data.js -- PF-59 / W123-2
// Zero-CDN deterministic telemetry snapshot from 8 read-only stdlib CLIs
// (3 outer l3-portfolio scripts + 5 SFW l3-portfolio h3-clips scripts)
// plus H3-CLIP-BITRATE-KEYFRAME-2026-12-25.{json,md}.
// Zero local filesystem paths, zero private IPs, zero block comments.
window.EVAL_PARETO_CI_TIEBREAK_H3_DATA = {
  "schema": "l3-portfolio/eval-pareto-ci-tiebreak-h3-telemetry-lab-data/v1",
  "feature_id": "PF-59",
  "wave": "W123-2",
  "measured_on": "2026-12-25",
  "pii_paths": 0,
  "n_scripts_wired": 8,
  "outer_scripts_wired": 3,
  "h3_scripts_wired": 5,
  "scripts_lines_total": 2784,
  "scripts_bytes_total": 123400,
  "outer_lines_total": 1131,
  "outer_bytes_total": 47848,
  "h3_lines_total": 1653,
  "h3_bytes_total": 75552,
  "reports_lines_total": 458,
  "reports_bytes_total": 19752,
  "search_index_sync": {
    "before": 112,
    "after": 115,
    "added": [
      "picture-svg-srcset-figcaption-a11y-lab.html",
      "og-jsonld-webvitals-rel-heading-css-lab.html",
      "eval-pareto-ci-tiebreak-h3-telemetry-lab.html"
    ]
  },
  "coverage_baseline": {
    "outer_scripts_min_floor": 103,
    "outer_scripts_live_count": 135,
    "inner_scripts_min_floor": 211,
    "inner_scripts_live_count": 220,
    "tools_min_floor": 256,
    "tools_live_count": 372,
    "h3_scripts_min_floor": 70,
    "h3_scripts_live_count": 77
  },
  "provenance": {
    "live_scans": "All 8 read-only stdlib CLIs executed offline against ai-eval-portfolio/runs/ and l3-portfolio/h3-clips/output/ on 2026-12-25 ($0.00 spend), paired with committed H3-CLIP-BITRATE-KEYFRAME-2026-12-25.{json,md}.",
    "synthetic_probes": "Multi-basis USD co-frontier ties, zero-correct never_pays rows, Wilson 95% CI binomial & Student-t replicate cohorts, unbalanced/unused placeholder defects, and interactive slider sweeps are explicitly tagged as synthetic contract probes."
  },
  "clis": [
    {
      "view": "eval-cost-pareto-lab",
      "dir": "l3-portfolio/scripts",
      "name": "eval_cost_pareto_cli.py",
      "wave": "W333",
      "lines": 376,
      "bytes": 14976,
      "provenance": "LIVE SCAN (27 JSONL, 2,199 rows, 220 usable, tokens basis)",
      "role": "Computes cost_per_correct = total_cost / n_correct across right and wrong attempts on a single non-mixed cost basis (usd > tokens > latency_ms), preserving co-frontier ties.",
      "cmd": "python3 l3-portfolio/scripts/eval_cost_pareto_cli.py --scan ai-eval-portfolio/runs"
    },
    {
      "view": "leaderboard-ci-tiebreak-lab",
      "dir": "l3-portfolio/scripts",
      "name": "eval_leaderboard_ci_tiebreak_cli.py",
      "wave": "W332",
      "lines": 473,
      "bytes": 20466,
      "provenance": "LIVE SCAN (221 JSON read, 10 skipped, 18 usable rows, 8 metrics)",
      "role": "Ranks benchmark models with direction-aware ordering and transitive Wilson / Student-t / passthrough 95% CI overlap tie bands so overlapping runs report co-first honestly.",
      "cmd": "python3 l3-portfolio/scripts/eval_leaderboard_ci_tiebreak_cli.py --repo l3-portfolio"
    },
    {
      "view": "prompt-placeholder-audit-lab",
      "dir": "l3-portfolio/scripts",
      "name": "eval_prompt_placeholder_audit_cli.py",
      "wave": "W334",
      "lines": 282,
      "bytes": 12406,
      "provenance": "LIVE SCAN (223 JSON parsed, 8 skipped, 10 templates, 14 findings)",
      "role": "Audits template-keyed prompt strings for str.format brace traps, unbalanced braces, undeclared slots, unused declared variables, and unpinned no-decl contracts (rc 1 on findings).",
      "cmd": "python3 l3-portfolio/scripts/eval_prompt_placeholder_audit_cli.py --scan ai-eval-portfolio/runs"
    },
    {
      "view": "h3-clip-telemetry-lab",
      "dir": "l3-portfolio/h3-clips",
      "name": "h3_clip_bitrate_keyframe_cli.py",
      "wave": "W196",
      "lines": 378,
      "bytes": 17266,
      "provenance": "COMMITTED REPORT (H3-CLIP-BITRATE-KEYFRAME-2026-12-25.json: 10 sidecars, 19 err, 10 warn)",
      "role": "Declared-side media-free SFW gate deriving x264 keyint=250 GOP interval vs 5.0s ceiling, CRF [1,23], and BPP [0.04,0.15] bitrate band vs YouTube height/fps upload ceilings.",
      "cmd": "python3 l3-portfolio/h3-clips/h3_clip_bitrate_keyframe_cli.py --dir l3-portfolio/h3-clips/output --json"
    },
    {
      "view": "h3-clip-telemetry-lab",
      "dir": "l3-portfolio/h3-clips",
      "name": "clip_bitrate_variance_cli.py",
      "wave": "V1-V6",
      "lines": 295,
      "bytes": 12744,
      "provenance": "LIVE SCAN (13 main / 16 all reports vs 1850 kbps +-15% band)",
      "role": "Two-sided ffprobe video-stream bitrate variance gate against the 1850 kbps fleet web-streaming target (V5 isolates _social previews by default; --all-reports includes them).",
      "cmd": "python3 l3-portfolio/h3-clips/clip_bitrate_variance_cli.py --dir l3-portfolio/h3-clips/output --all-reports --json"
    },
    {
      "view": "h3-clip-telemetry-lab",
      "dir": "l3-portfolio/h3-clips",
      "name": "clip_fps_consistency_summary_cli.py",
      "wave": "F1-F6",
      "lines": 357,
      "bytes": 15835,
      "provenance": "LIVE SCAN (10/10 reel families uniform 24/1 across artifact/QA/probe, rc 0)",
      "role": "Cross-tree exact-fraction FPS consistency auditor folding _social/_captions variants into parent reels to catch mixed-rate 24000/1001 vs 24/1 judder.",
      "cmd": "python3 l3-portfolio/h3-clips/clip_fps_consistency_summary_cli.py --dir l3-portfolio/h3-clips/output --json"
    },
    {
      "view": "h3-clip-telemetry-lab",
      "dir": "l3-portfolio/h3-clips",
      "name": "clip_poster_alt_text_cli.py",
      "wave": "P1-P6",
      "lines": 293,
      "bytes": 13772,
      "provenance": "LIVE SCAN (16/16 manifest items missing_alt, 10 prompt drafts, 6 unavailable)",
      "role": "Audits mfqa_gallery.json poster alt-text completeness (20..200 chars, bans filename/stem boilerplate) and emits draft_needs_human prompts from artifact spec.prompt.",
      "cmd": "python3 l3-portfolio/h3-clips/clip_poster_alt_text_cli.py --manifest l3-portfolio/h3-clips/output/mfqa_gallery.json --json"
    },
    {
      "view": "h3-clip-telemetry-lab",
      "dir": "l3-portfolio/h3-clips",
      "name": "clip_asset_slug_hygiene_cli.py",
      "wave": "W193",
      "lines": 330,
      "bytes": 15935,
      "provenance": "LIVE SCAN (16 names: 0 P3 violations, 16 P4 underscore_in_name hygiene, rc 1)",
      "role": "Validates exported SFW showcase asset filenames against ^[a-z0-9]+(?:-[a-z0-9]+)*$ and generates a deterministic kebab-case rename queue.",
      "cmd": "python3 l3-portfolio/h3-clips/clip_asset_slug_hygiene_cli.py --listing l3-portfolio/h3-clips/output/mfqa_gallery.json --json"
    }
  ],
  "pareto": {
    "live_meta": {
      "schema": "l3-portfolio/eval-cost-pareto/v1",
      "files": 27,
      "rows_read": 2199,
      "rows_usable": 220,
      "rows_skipped": 1979,
      "basis": "tokens",
      "unit": "tokens",
      "frontier_count": 1,
      "dominated_count": 4,
      "never_pays_count": 0
    },
    "live_candidates": [
      {
        "candidate": "production_oneline",
        "provenance": "live",
        "correct": 44,
        "n": 44,
        "accuracy": 1.0,
        "cost_total": 78508.0,
        "cpc": 1784.2727,
        "mean_cost": 1784.2727,
        "status": "frontier",
        "dominated_by": []
      },
      {
        "candidate": "production_replicate",
        "provenance": "live",
        "correct": 41,
        "n": 44,
        "accuracy": 0.9318,
        "cost_total": 81413.0,
        "cpc": 1985.6829,
        "mean_cost": 1850.2955,
        "status": "dominated",
        "dominated_by": ["production_oneline"]
      },
      {
        "candidate": "production_strictjson",
        "provenance": "live",
        "correct": 40,
        "n": 44,
        "accuracy": 0.9091,
        "cost_total": 81395.0,
        "cpc": 2034.875,
        "mean_cost": 1849.8864,
        "status": "dominated",
        "dominated_by": ["production_oneline", "production_replicate"]
      },
      {
        "candidate": "neutral_strictjson",
        "provenance": "live",
        "correct": 20,
        "n": 44,
        "accuracy": 0.4545,
        "cost_total": 83488.0,
        "cpc": 4174.4,
        "mean_cost": 1897.4545,
        "status": "dominated",
        "dominated_by": ["production_oneline", "production_replicate", "production_strictjson"]
      },
      {
        "candidate": "neutral_oneline",
        "provenance": "live",
        "correct": 17,
        "n": 44,
        "accuracy": 0.3864,
        "cost_total": 80208.0,
        "cpc": 4718.1176,
        "mean_cost": 1822.9091,
        "status": "dominated",
        "dominated_by": ["neutral_strictjson", "production_oneline", "production_replicate", "production_strictjson"]
      }
    ],
    "synthetic_probes": [
      {
        "candidate": "probe_fast_budget_a",
        "provenance": "synthetic probe",
        "correct": 34,
        "n": 44,
        "accuracy": 0.7727,
        "cost_total": 44200.0,
        "cpc": 1300.0,
        "mean_cost": 1004.5455,
        "status": "co-frontier",
        "note": "Co-frontier twin A: identical (cpc, accuracy) never broken by name."
      },
      {
        "candidate": "probe_fast_budget_b",
        "provenance": "synthetic probe",
        "correct": 34,
        "n": 44,
        "accuracy": 0.7727,
        "cost_total": 44200.0,
        "cpc": 1300.0,
        "mean_cost": 1004.5455,
        "status": "co-frontier",
        "note": "Co-frontier twin B: ties stay co-frontier under W333 dominance law."
      },
      {
        "candidate": "probe_zero_correct",
        "provenance": "synthetic probe",
        "correct": 0,
        "n": 44,
        "accuracy": 0.0,
        "cost_total": 52800.0,
        "cpc": null,
        "mean_cost": 1200.0,
        "status": "never_pays",
        "note": "Zero correct answers => cpc = inf (never_pays bucket, never silently dropped)."
      }
    ],
    "basis_priority": [
      {
        "rank": 1,
        "basis": "usd",
        "unit": "USD",
        "keys": "cost_usd | cost | usd | total_cost | price_usd | spend",
        "rule": "Highest priority; rows lacking USD are skipped rather than mixed with tokens."
      },
      {
        "rank": 2,
        "basis": "tokens",
        "unit": "tokens",
        "keys": "total_tokens | prompt_tokens + output_tokens | usage.*",
        "rule": "Active basis on live runs/ corpus (220 usable rows across 27 JSONL files)."
      },
      {
        "rank": 3,
        "basis": "latency_ms",
        "unit": "ms",
        "keys": "latency_ms | duration_ms | elapsed_ms | wall_ms",
        "rule": "Fallback single basis when neither USD nor token counts appear in any row."
      }
    ]
  },
  "tiebreak": {
    "live_meta": {
      "schema": "l3-portfolio/eval-leaderboard-ci-tiebreak/v1",
      "files_read": 221,
      "files_skipped": 10,
      "rows_usable": 18,
      "metrics_count": 8,
      "z_default": 1.96,
      "citation_wilson": "Wilson, JASA 22(117), 1927",
      "citation_overlap": "Goldstein & Heagerty, Epidemiology 18(4), 2007"
    },
    "wilson_probe": [
      { "model": "model-alpha", "k": 85, "n": 100, "direction": "higher", "provenance": "synthetic probe" },
      { "model": "model-beta", "k": 81, "n": 100, "direction": "higher", "provenance": "synthetic probe" },
      { "model": "model-gamma", "k": 77, "n": 100, "direction": "higher", "provenance": "synthetic probe" },
      { "model": "model-delta", "k": 62, "n": 100, "direction": "higher", "provenance": "synthetic probe" },
      { "model": "model-epsilon", "k": 58, "n": 100, "direction": "higher", "provenance": "synthetic probe" }
    ],
    "student_t_probe": [
      {
        "model": "latency-opt-a",
        "metric": "p95_latency_ms",
        "direction": "lower",
        "scores": [142.0, 148.5, 151.0, 145.5, 149.0],
        "mean": 147.2,
        "df": 4,
        "t95": 2.776,
        "lo": 142.8,
        "hi": 151.6,
        "band": 1,
        "tied": true,
        "provenance": "synthetic probe"
      },
      {
        "model": "latency-opt-b",
        "metric": "p95_latency_ms",
        "direction": "lower",
        "scores": [149.0, 154.0, 150.5, 156.0, 152.5],
        "mean": 152.4,
        "df": 4,
        "t95": 2.776,
        "lo": 148.9,
        "hi": 155.9,
        "band": 1,
        "tied": true,
        "provenance": "synthetic probe"
      },
      {
        "model": "latency-baseline",
        "metric": "p95_latency_ms",
        "direction": "lower",
        "scores": [188.0, 194.0, 190.5, 196.0, 191.5],
        "mean": 192.0,
        "df": 4,
        "t95": 2.776,
        "lo": 188.2,
        "hi": 195.8,
        "band": 2,
        "tied": false,
        "provenance": "synthetic probe"
      }
    ],
    "live_metrics": [
      { "metric": "pearson_r", "direction": "higher", "rank": 1, "model": "gpt-4v", "score": 0.9912, "n": 1, "basis": "point(no interval)", "source": "results.json" },
      { "metric": "pearson_r", "direction": "higher", "rank": 2, "model": "qwen-vl", "score": 0.9841, "n": 1, "basis": "point(no interval)", "source": "results.json" },
      { "metric": "pearson_r", "direction": "higher", "rank": 3, "model": "joycaption-beta", "score": 0.9109, "n": 1, "basis": "point(no interval)", "source": "results.json" },
      { "metric": "spearman_rho", "direction": "higher", "rank": 1, "model": "gpt-4v", "score": 0.9524, "n": 1, "basis": "point(no interval)", "source": "results.json" },
      { "metric": "spearman_rho", "direction": "higher", "rank": 2, "model": "joycaption-beta", "score": 0.8862, "n": 1, "basis": "point(no interval)", "source": "results.json" },
      { "metric": "spearman_rho", "direction": "higher", "rank": 3, "model": "qwen-vl", "score": 0.8571, "n": 1, "basis": "point(no interval)", "source": "results.json" },
      { "metric": "kendall_tau", "direction": "higher", "rank": 1, "model": "gpt-4v", "score": 0.8571, "n": 1, "basis": "point(no interval)", "source": "results.json" },
      { "metric": "kendall_tau", "direction": "higher", "rank": 2, "model": "joycaption-beta", "score": 0.7778, "n": 1, "basis": "point(no interval)", "source": "results.json" },
      { "metric": "kendall_tau", "direction": "higher", "rank": 3, "model": "qwen-vl", "score": 0.7143, "n": 1, "basis": "point(no interval)", "source": "results.json" },
      { "metric": "mae_weighted_final", "direction": "higher", "rank": 1, "model": "gpt-4v", "score": 0.0466, "n": 1, "basis": "point(no interval)", "source": "results.json" },
      { "metric": "mae_weighted_final", "direction": "higher", "rank": 2, "model": "joycaption-beta", "score": 0.034, "n": 1, "basis": "point(no interval)", "source": "results.json" },
      { "metric": "mae_weighted_final", "direction": "higher", "rank": 3, "model": "qwen-vl", "score": 0.0121, "n": 1, "basis": "point(no interval)", "source": "results.json" },
      { "metric": "models", "direction": "higher", "rank": 1, "model": "judge-b", "score": 0.6667, "n": 12, "basis": "point(no interval)", "source": "result.json" },
      { "metric": "models", "direction": "higher", "rank": 2, "model": "judge-a", "score": 0.5833, "n": 12, "basis": "point(no interval)", "source": "result.json" },
      { "metric": "vlm-computer-use-grounding", "direction": "higher", "rank": 1, "model": "vlm-computer-use-grounding", "score": 0.8542, "n": 1, "basis": "point(no interval)", "source": "results.json" },
      { "metric": "lora-domain-eval", "direction": "higher", "rank": 1, "model": "lora-domain-eval", "score": 0.2333, "n": 1, "basis": "point(no interval)", "source": "results.json" }
    ]
  },
  "placeholder": {
    "live_meta": {
      "schema": "l3-portfolio/eval-prompt-placeholder-audit/v1",
      "files_parsed": 223,
      "files_skipped": 8,
      "files_with_findings": 3,
      "templates": 10,
      "slots": 4,
      "ignored_non_template": 21,
      "total_findings": 14,
      "rc": 1,
      "by_kind": {
        "unbalanced": 0,
        "trap": 9,
        "undeclared": 4,
        "unused": 0,
        "no-decl": 1
      }
    },
    "live_findings": [
      { "file": "arm_summaries.json", "kind": "trap", "path": "/0/prompt_text", "detail": "non-field brace group {SAME, CLOSE, DIFFERENT} — double to {{ }} for literal", "provenance": "live" },
      { "file": "arm_summaries.json", "kind": "trap", "path": "/1/prompt_text", "detail": "non-field brace group {\"verdict\": \"SAME|CLOSE|DIFFERENT\", \"score\": <int 0-100>} — str.format trap", "provenance": "live" },
      { "file": "arm_summaries.json", "kind": "trap", "path": "/2/prompt_text", "detail": "non-field brace group {\"verdict\": \"SAME|CLOSE|DIFFERENT\", \"score\": <int 0-100>} — str.format trap", "provenance": "live" },
      { "file": "arm_summaries.json", "kind": "trap", "path": "/3/prompt_text", "detail": "non-field brace group {SAME, CLOSE, DIFFERENT} — double to {{ }} for literal", "provenance": "live" },
      { "file": "arm_summaries.json", "kind": "trap", "path": "/4/prompt_text", "detail": "non-field brace group {\"verdict\": \"SAME|CLOSE|DIFFERENT\", \"score\": <int 0-100>} — str.format trap", "provenance": "live" },
      { "file": "subset_config.json", "kind": "trap", "path": "/arms/0/prompt_text", "detail": "non-field brace group {SAME, CLOSE, DIFFERENT} — double to {{ }} for literal", "provenance": "live" },
      { "file": "subset_config.json", "kind": "trap", "path": "/arms/1/prompt_text", "detail": "non-field brace group {\"verdict\": \"SAME|CLOSE|DIFFERENT\", \"score\": <int 0-100>} — str.format trap", "provenance": "live" },
      { "file": "subset_config.json", "kind": "trap", "path": "/arms/2/prompt_text", "detail": "non-field brace group {\"verdict\": \"SAME|CLOSE|DIFFERENT\", \"score\": <int 0-100>} — str.format trap", "provenance": "live" },
      { "file": "subset_config.json", "kind": "trap", "path": "/arms/3/prompt_text", "detail": "non-field brace group {SAME, CLOSE, DIFFERENT} — double to {{ }} for literal", "provenance": "live" },
      { "file": "results.json", "kind": "undeclared", "path": "/config/retry_prompt_template", "slot": "tool", "detail": "slot {tool} has no declaration in results.json", "provenance": "live" },
      { "file": "results.json", "kind": "undeclared", "path": "/config/retry_prompt_template", "slot": "schema", "detail": "slot {schema} has no declaration in results.json", "provenance": "live" },
      { "file": "results.json", "kind": "undeclared", "path": "/config/retry_prompt_template", "slot": "raw", "detail": "slot {raw} has no declaration in results.json", "provenance": "live" },
      { "file": "results.json", "kind": "undeclared", "path": "/config/retry_prompt_template", "slot": "error", "detail": "slot {error} has no declaration in results.json", "provenance": "live" },
      { "file": "results.json", "kind": "no-decl", "path": "<document>", "detail": "4 slot(s) but no declaration key (variables|input_variables|required_vars|placeholders|*_vars)", "provenance": "live" }
    ],
    "synthetic_probes": [
      { "file": "probe_unbalanced.json", "kind": "unbalanced", "path": "/system_message", "detail": "Synthetic contract probe: unclosed '{context' or stray '}' fails parser before render.", "provenance": "synthetic probe" },
      { "file": "probe_unused.json", "kind": "unused", "path": "<document>", "detail": "Synthetic contract probe: declared variable 'legacy_rubric' unused by any template (renamed placeholder).", "provenance": "synthetic probe" },
      { "file": "probe_escaped_ok.json", "kind": "clean", "path": "/prompt_template", "detail": "Synthetic contract probe: doubled '{{ \"verdict\": \"PASS\" }}' + declared {item} passes rc=0.", "provenance": "synthetic probe" }
    ],
    "laws": [
      { "kind": "unbalanced", "live_hits": 0, "rule": "Opening '{' never closed or stray '}' in template-keyed string." },
      { "kind": "trap", "live_hits": 9, "rule": "Non-field brace group like inline JSON {...}; must double to {{ }} for str.format." },
      { "kind": "undeclared", "live_hits": 4, "rule": "Valid {identifier} slot missing from document declaration keys or --declare." },
      { "kind": "unused", "live_hits": 0, "rule": "Declared variable referenced by zero templates (catches renamed slots)." },
      { "kind": "no-decl", "live_hits": 1, "rule": "Template slots exist with zero declaration source anywhere in JSON document." }
    ]
  },
  "h3": {
    "keyframe_report": {
      "schema": "l3-h3clips/clip-bitrate-keyframe-envelope/v1",
      "report_file": "H3-CLIP-BITRATE-KEYFRAME-2026-12-25.json",
      "sidecars": 10,
      "errors": 19,
      "warnings": 10,
      "clean": 0,
      "keyint_default_frames": 250,
      "gop_ceiling_s": 5.0,
      "crf_floor": 1,
      "crf_ceiling": 23,
      "bpp_lo": 0.04,
      "bpp_hi": 0.15,
      "rows": [
        { "slug": "agent_zombie_trace_looping_corridor_hook", "declared": "1280x704", "fps": 24, "crf": 16, "length_frames": 294, "keyint_frames": 250, "gop_interval_s": 10.417, "bitrate_kbps_lo": 865.075, "bitrate_kbps_hi": 3244.032, "platform_bucket": "480p+ 24-30fps", "platform_ceiling_kbps": 2500, "verdict": "error" },
        { "slug": "cua_ruler_coord_grounding_hook", "declared": "1280x704", "fps": 24, "crf": 16, "length_frames": 294, "keyint_frames": 250, "gop_interval_s": 10.417, "bitrate_kbps_lo": 865.075, "bitrate_kbps_hi": 3244.032, "platform_bucket": "480p+ 24-30fps", "platform_ceiling_kbps": 2500, "verdict": "error" },
        { "slug": "h3_promo_w351", "declared": "1280x720", "fps": 24, "crf": 16, "length_frames": 288, "keyint_frames": 250, "gop_interval_s": 10.417, "bitrate_kbps_lo": 884.736, "bitrate_kbps_hi": 3317.76, "platform_bucket": "720p+ 24-30fps", "platform_ceiling_kbps": 5000, "verdict": "error" },
        { "slug": "h3ve_lipsync_seam_flicker_hud", "declared": "1280x704", "fps": 24, "crf": 16, "length_frames": 294, "keyint_frames": 250, "gop_interval_s": 10.417, "bitrate_kbps_lo": 865.075, "bitrate_kbps_hi": 3244.032, "platform_bucket": "480p+ 24-30fps", "platform_ceiling_kbps": 2500, "verdict": "error" },
        { "slug": "hallucination_claim_red_highlight_hook", "declared": "1280x704", "fps": 24, "crf": 16, "length_frames": 294, "keyint_frames": 250, "gop_interval_s": 10.417, "bitrate_kbps_lo": 865.075, "bitrate_kbps_hi": 3244.032, "platform_bucket": "480p+ 24-30fps", "platform_ceiling_kbps": 2500, "verdict": "error" },
        { "slug": "jepa_occlusion_probe_fog_curtain_trajectory_hook", "declared": "1280x704", "fps": 24, "crf": 16, "length_frames": 294, "keyint_frames": 250, "gop_interval_s": 10.417, "bitrate_kbps_lo": 865.075, "bitrate_kbps_hi": 3244.032, "platform_bucket": "480p+ 24-30fps", "platform_ceiling_kbps": 2500, "verdict": "error" },
        { "slug": "judge_drift_scale_swap_hook", "declared": "1280x704", "fps": 24, "crf": 16, "length_frames": 294, "keyint_frames": 250, "gop_interval_s": 10.417, "bitrate_kbps_lo": 865.075, "bitrate_kbps_hi": 3244.032, "platform_bucket": "480p+ 24-30fps", "platform_ceiling_kbps": 2500, "verdict": "error" },
        { "slug": "kv_slo_latency_cliff_hook", "declared": "1280x704", "fps": 24, "crf": 16, "length_frames": 294, "keyint_frames": 250, "gop_interval_s": 10.417, "bitrate_kbps_lo": 865.075, "bitrate_kbps_hi": 3244.032, "platform_bucket": "480p+ 24-30fps", "platform_ceiling_kbps": 2500, "verdict": "error" },
        { "slug": "mcp_firewall_scan_hook", "declared": "1280x704", "fps": 24, "crf": 16, "length_frames": 294, "keyint_frames": 250, "gop_interval_s": 10.417, "bitrate_kbps_lo": 865.075, "bitrate_kbps_hi": 3244.032, "platform_bucket": "480p+ 24-30fps", "platform_ceiling_kbps": 2500, "verdict": "error" },
        { "slug": "rag_injection_fuzz_amber_chunk_hook", "declared": "1280x704", "fps": 24, "crf": 16, "length_frames": 294, "keyint_frames": 250, "gop_interval_s": 10.417, "bitrate_kbps_lo": 865.075, "bitrate_kbps_hi": 3244.032, "platform_bucket": "480p+ 24-30fps", "platform_ceiling_kbps": 2500, "verdict": "error" }
      ]
    },
    "bitrate_variance": {
      "schema": "l3-clip-bitrate-variance/v1",
      "target_kbps": 1850.0,
      "tol_pct_default": 15.0,
      "main_reports": 13,
      "all_reports": 16,
      "over_target": 7,
      "under_target_all": 3,
      "band_edge": 2,
      "data_missing": 0,
      "rows": [
        { "stem": "cua_ruler_coord_grounding_hook", "social": false, "video_kbps": 4143.3, "variance_pct": 124.0, "container_kbps": 4281.0, "audio_kbps": 128.6, "verdict": "fail", "flag": "over_target" },
        { "stem": "jepa_occlusion_probe_fog_curtain_trajectory_hook", "social": false, "video_kbps": 3753.9, "variance_pct": 102.9, "container_kbps": 3890.8, "audio_kbps": 127.6, "verdict": "fail", "flag": "over_target" },
        { "stem": "hallucination_claim_red_highlight_hook", "social": false, "video_kbps": 2779.3, "variance_pct": 50.2, "container_kbps": 2916.5, "audio_kbps": 127.9, "verdict": "fail", "flag": "over_target" },
        { "stem": "mcp_firewall_scan_hook", "social": false, "video_kbps": 2609.2, "variance_pct": 41.0, "container_kbps": 2745.7, "audio_kbps": 127.5, "verdict": "fail", "flag": "over_target" },
        { "stem": "judge_drift_scale_swap_hook", "social": false, "video_kbps": 2478.2, "variance_pct": 34.0, "container_kbps": 2614.9, "audio_kbps": 127.6, "verdict": "fail", "flag": "over_target" },
        { "stem": "judge_drift_scale_swap_hook_captions", "social": false, "video_kbps": 2392.1, "variance_pct": 29.3, "container_kbps": 2527.2, "audio_kbps": 127.6, "verdict": "fail", "flag": "over_target" },
        { "stem": "rag_injection_fuzz_amber_chunk_hook_captions", "social": false, "video_kbps": 2188.6, "variance_pct": 18.3, "container_kbps": 2323.7, "audio_kbps": 127.7, "verdict": "fail", "flag": "over_target" },
        { "stem": "jepa_occlusion_probe_fog_curtain_trajectory_hook_captions", "social": false, "video_kbps": 1879.8, "variance_pct": 1.6, "container_kbps": 2014.7, "audio_kbps": 127.6, "verdict": "pass", "flag": "clean" },
        { "stem": "h3_promo_w351", "social": false, "video_kbps": 1875.6, "variance_pct": 1.4, "container_kbps": 2010.8, "audio_kbps": 127.8, "verdict": "pass", "flag": "clean" },
        { "stem": "rag_injection_fuzz_amber_chunk_hook", "social": false, "video_kbps": 1867.6, "variance_pct": 1.0, "container_kbps": 2002.8, "audio_kbps": 127.7, "verdict": "pass", "flag": "clean" },
        { "stem": "h3ve_lipsync_seam_flicker_hud", "social": false, "video_kbps": 1863.4, "variance_pct": 0.7, "container_kbps": 2000.4, "audio_kbps": 129.4, "verdict": "pass", "flag": "clean" },
        { "stem": "kv_slo_latency_cliff_hook", "social": false, "video_kbps": 1638.2, "variance_pct": -11.4, "container_kbps": 1775.0, "audio_kbps": 127.8, "verdict": "pass", "flag": "band_edge" },
        { "stem": "agent_zombie_trace_looping_corridor_hook", "social": false, "video_kbps": 1592.6, "variance_pct": -13.9, "container_kbps": 1731.2, "audio_kbps": 129.4, "verdict": "pass", "flag": "band_edge" },
        { "stem": "mcp_firewall_scan_hook_social", "social": true, "video_kbps": 1091.7, "variance_pct": -41.0, "container_kbps": 1194.3, "audio_kbps": 95.7, "verdict": "fail", "flag": "under_target" },
        { "stem": "rag_injection_fuzz_amber_chunk_hook_social", "social": true, "video_kbps": 1030.6, "variance_pct": -44.3, "container_kbps": 1133.3, "audio_kbps": 95.8, "verdict": "fail", "flag": "under_target" },
        { "stem": "agent_zombie_trace_looping_corridor_hook_social", "social": true, "video_kbps": 738.7, "variance_pct": -60.1, "container_kbps": 841.5, "audio_kbps": 95.7, "verdict": "fail", "flag": "under_target" }
      ]
    },
    "fps_summary": {
      "schema": "l3-clip-fps-consistency-summary/v1",
      "families": 10,
      "mixed_rate_reels": 0,
      "uniform": 10,
      "data_missing": 0,
      "single_source": 0,
      "echo_mismatch": 0,
      "fps_law_context": 24.0,
      "rc": 0,
      "rows": [
        { "family": "rag_injection_fuzz_amber_chunk_hook", "sources": 7, "rate": "24", "avg": "24", "verdict": "pass" },
        { "family": "agent_zombie_trace_looping_corridor_hook", "sources": 5, "rate": "24", "avg": "24", "verdict": "pass" },
        { "family": "jepa_occlusion_probe_fog_curtain_trajectory_hook", "sources": 5, "rate": "24", "avg": "24", "verdict": "pass" },
        { "family": "judge_drift_scale_swap_hook", "sources": 5, "rate": "24", "avg": "24", "verdict": "pass" },
        { "family": "mcp_firewall_scan_hook", "sources": 5, "rate": "24", "avg": "24", "verdict": "pass" },
        { "family": "cua_ruler_coord_grounding_hook", "sources": 3, "rate": "24", "avg": "24", "verdict": "pass" },
        { "family": "h3_promo_w351", "sources": 3, "rate": "24", "avg": "24", "verdict": "pass" },
        { "family": "h3ve_lipsync_seam_flicker_hud", "sources": 3, "rate": "24", "avg": "24", "verdict": "pass" },
        { "family": "hallucination_claim_red_highlight_hook", "sources": 3, "rate": "24", "avg": "24", "verdict": "pass" },
        { "family": "kv_slo_latency_cliff_hook", "sources": 3, "rate": "24", "avg": "24", "verdict": "pass" }
      ]
    },
    "poster_alt": {
      "schema": "l3-clip-poster-alt-text/v1",
      "items": 16,
      "pass": 0,
      "fail": 16,
      "drafts_available": 10,
      "draft_unavailable": 6,
      "min_alt_chars": 20,
      "verbose_alt_chars": 150,
      "max_alt_chars": 200,
      "rc": 2
    },
    "slug_hygiene": {
      "schema": "l3-clip-asset-slug-hygiene/v1",
      "names": 16,
      "violation": 0,
      "hygiene": 16,
      "clean": 0,
      "rc": 1,
      "rows": [
        { "name": "agent_zombie_trace_looping_corridor_hook_poster.webp", "suggested": "agent-zombie-trace-looping-corridor-hook-poster.webp", "underscores": 6, "has_draft": true },
        { "name": "agent_zombie_trace_looping_corridor_hook_social_poster.webp", "suggested": "agent-zombie-trace-looping-corridor-hook-social-poster.webp", "underscores": 7, "has_draft": false },
        { "name": "cua_ruler_coord_grounding_hook_poster.webp", "suggested": "cua-ruler-coord-grounding-hook-poster.webp", "underscores": 5, "has_draft": true },
        { "name": "h3_promo_w351_poster.webp", "suggested": "h3-promo-w351-poster.webp", "underscores": 3, "has_draft": true },
        { "name": "h3ve_lipsync_seam_flicker_hud_poster.webp", "suggested": "h3ve-lipsync-seam-flicker-hud-poster.webp", "underscores": 5, "has_draft": true },
        { "name": "hallucination_claim_red_highlight_hook_poster.webp", "suggested": "hallucination-claim-red-highlight-hook-poster.webp", "underscores": 5, "has_draft": true },
        { "name": "jepa_occlusion_probe_fog_curtain_trajectory_hook_captions_poster.webp", "suggested": "jepa-occlusion-probe-fog-curtain-trajectory-hook-captions-poster.webp", "underscores": 8, "has_draft": false },
        { "name": "jepa_occlusion_probe_fog_curtain_trajectory_hook_poster.webp", "suggested": "jepa-occlusion-probe-fog-curtain-trajectory-hook-poster.webp", "underscores": 7, "has_draft": true },
        { "name": "judge_drift_scale_swap_hook_captions_poster.webp", "suggested": "judge-drift-scale-swap-hook-captions-poster.webp", "underscores": 6, "has_draft": false },
        { "name": "judge_drift_scale_swap_hook_poster.webp", "suggested": "judge-drift-scale-swap-hook-poster.webp", "underscores": 5, "has_draft": true },
        { "name": "kv_slo_latency_cliff_hook_poster.webp", "suggested": "kv-slo-latency-cliff-hook-poster.webp", "underscores": 5, "has_draft": true },
        { "name": "mcp_firewall_scan_hook_poster.webp", "suggested": "mcp-firewall-scan-hook-poster.webp", "underscores": 4, "has_draft": true },
        { "name": "mcp_firewall_scan_hook_social_poster.webp", "suggested": "mcp-firewall-scan-hook-social-poster.webp", "underscores": 5, "has_draft": false },
        { "name": "rag_injection_fuzz_amber_chunk_hook_captions_poster.webp", "suggested": "rag-injection-fuzz-amber-chunk-hook-captions-poster.webp", "underscores": 7, "has_draft": false },
        { "name": "rag_injection_fuzz_amber_chunk_hook_poster.webp", "suggested": "rag-injection-fuzz-amber-chunk-hook-poster.webp", "underscores": 6, "has_draft": true },
        { "name": "rag_injection_fuzz_amber_chunk_hook_social_poster.webp", "suggested": "rag-injection-fuzz-amber-chunk-hook-social-poster.webp", "underscores": 7, "has_draft": false }
      ]
    }
  }
};
