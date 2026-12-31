/* ===========================================================================
   visual-qa-viewport-lab-data.js — Read-only snapshot bundle derived from
   10 committed runs/ JSON artifacts (PF-18 / W41-2).
   Zero external fetches, zero runtime mutations, pii_paths=0.
   Provenance: 5 site-audit/palette artifacts + 5 synthetic fixtures.
   =========================================================================== */
window.VISUAL_QA_VIEWPORT_LAB_DATA = {
  "schema": "l3-portfolio/visual-qa-viewport-lab-data/v1",
  "provenance": "mixed (5 site-audit/palette + 5 synthetic)",
  "n_primary_total": 366,
  "sources": [
    {
      "key": "mobile_390_audit",
      "path": "runs/mobile-390-full-w242/results.json",
      "lab": "mobile-viewport",
      "n_primary": 88,
      "n_label": "88 pages (3,558 taps)",
      "verdict": "68/88 CLEAN",
      "provenance": "site-audit"
    },
    {
      "key": "viewport_density_heatmap",
      "path": "runs/viewport-density-heatmap/envelope.json",
      "lab": "mobile-viewport",
      "n_primary": 12,
      "n_label": "12 cells (990 clicks)",
      "verdict": "FAIL",
      "provenance": "synthetic"
    },
    {
      "key": "theme_contrast_matrix",
      "path": "runs/theme-contrast-matrix/results.json",
      "lab": "contrast-repair",
      "n_primary": 81,
      "n_label": "81 pairs (9 tokens)",
      "verdict": "0 VIOLATIONS",
      "provenance": "site-palette"
    },
    {
      "key": "palette_contrast_repair",
      "path": "runs/palette-contrast-repair/results.json",
      "lab": "contrast-repair",
      "n_primary": 100,
      "n_label": "100 pairs (9 repairs)",
      "verdict": "2 REPAIRED",
      "provenance": "site-palette"
    },
    {
      "key": "visual_qa_playwright",
      "path": "runs/visual-qa-playwright/results.json",
      "lab": "taxonomy-cls",
      "n_primary": 32,
      "n_label": "32 sweeps (16 pages \u00d7 2 vp)",
      "verdict": "CLEAN",
      "provenance": "site-audit"
    },
    {
      "key": "visual_qa_error_taxonomy",
      "path": "runs/visual-qa-error-taxonomy-treemap/results.json",
      "lab": "taxonomy-cls",
      "n_primary": 2,
      "n_label": "2 sweeps (index.html)",
      "verdict": "CLEAN (12 info)",
      "provenance": "site-audit"
    },
    {
      "key": "multi_viewport_cls_scorecard",
      "path": "runs/multi-viewport-cls-scorecard/results.json",
      "lab": "taxonomy-cls",
      "n_primary": 9,
      "n_label": "9 route\u00d7viewport rows",
      "verdict": "2 POOR / 3 NI",
      "provenance": "synthetic"
    },
    {
      "key": "screenshot_crop_coverage",
      "path": "runs/screenshot-crop-coverage/results.json",
      "lab": "crop-diff-sweep",
      "n_primary": 13,
      "n_label": "13 elements (3 viewports)",
      "verdict": "63.6% MEAN COV",
      "provenance": "synthetic"
    },
    {
      "key": "screenshot_diff_region_digest",
      "path": "runs/screenshot-diff-region-digest/result.json",
      "lab": "crop-diff-sweep",
      "n_primary": 8,
      "n_label": "8 regions (4 overlaps)",
      "verdict": "FAIL",
      "provenance": "synthetic"
    },
    {
      "key": "pixel_diff_threshold_sweep",
      "path": "runs/pixel-diff-threshold-sweep/result.json",
      "lab": "crop-diff-sweep",
      "n_primary": 21,
      "n_label": "21 thresholds (11 cases)",
      "verdict": "OPT t=0.05",
      "provenance": "synthetic"
    }
  ],
  "mobile_390_audit": {
    "schema": "mm2.mobile_390_playwright/1",
    "seed_policy": "unseeded deterministic audit - fixed 390x844 viewport and fixed page list rendered by Chromium; no RNG; timestamp-free results.json",
    "viewport": [
      390,
      844
    ],
    "min_tap_px": 44.0,
    "config_sha256": "19a1a16b596b07767ae457341405e71c38be9add7e02582cb15588334bfd446e",
    "summary": {
      "clean": false,
      "console_errors": 0,
      "page_overflow": 1,
      "pages": 88,
      "tap_targets_checked": 3558,
      "tap_targets_passed": 3382,
      "tap_violations": 176,
      "uncontained": 9
    },
    "pages_clean": 68,
    "pages_with_issues": 20,
    "tap_violation_by_tag": {
      "a": 47,
      "g": 12,
      "input": 70,
      "button": 29,
      "span": 18
    },
    "pages": [
      {
        "page": "adversarial-guardrail-rag-eval.html",
        "clean": true,
        "width": 390,
        "height": 8468,
        "page_overflow": false,
        "tap_checked": 53,
        "tap_passed": 53,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 1,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
        "clean": true,
        "width": 390,
        "height": 3844,
        "page_overflow": false,
        "tap_checked": 27,
        "tap_passed": 27,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 1,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "agent-index.html",
        "clean": true,
        "width": 390,
        "height": 16970,
        "page_overflow": false,
        "tap_checked": 61,
        "tap_passed": 61,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 9,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "agent-zombie-trace-walkthrough.html",
        "clean": true,
        "width": 390,
        "height": 4207,
        "page_overflow": false,
        "tap_checked": 13,
        "tap_passed": 13,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "agent-zombie-trace-waterfall-demo.html",
        "clean": true,
        "width": 390,
        "height": 1656,
        "page_overflow": false,
        "tap_checked": 3,
        "tap_passed": 3,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "architecture.html",
        "clean": true,
        "width": 390,
        "height": 10226,
        "page_overflow": false,
        "tap_checked": 83,
        "tap_passed": 83,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 11,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "architecture-map.html",
        "clean": false,
        "width": 390,
        "height": 2171,
        "page_overflow": false,
        "tap_checked": 45,
        "tap_passed": 8,
        "tap_violations_count": 37,
        "tap_violation_tags": [
          "a",
          "g"
        ],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "a",
            "text": "\u2190 Portfolio",
            "width": 79.7,
            "height": 20
          },
          {
            "desc": "a",
            "text": "OSS Tools Hub",
            "width": 102.1,
            "height": 20
          },
          {
            "desc": "a",
            "text": "H3 Clip Showcase",
            "width": 123.3,
            "height": 20
          },
          {
            "desc": "a",
            "text": "Explorer island: Span-waterfall demo for",
            "width": 67.7,
            "height": 15.7
          },
          {
            "desc": "a",
            "text": "Explorer island: Stall-detector explorer",
            "width": 67.7,
            "height": 15.7
          }
        ]
      },
      {
        "page": "audit.html",
        "clean": true,
        "width": 390,
        "height": 11069,
        "page_overflow": false,
        "tap_checked": 70,
        "tap_passed": 70,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 8,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "audit-sample-deliverable.html",
        "clean": true,
        "width": 390,
        "height": 8660,
        "page_overflow": false,
        "tap_checked": 48,
        "tap_passed": 48,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 1,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "audit-scope-estimator.html",
        "clean": false,
        "width": 390,
        "height": 1561,
        "page_overflow": false,
        "tap_checked": 11,
        "tap_passed": 0,
        "tap_violations_count": 11,
        "tap_violation_tags": [
          "a",
          "button",
          "input"
        ],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "input#ase-pages",
            "text": "6",
            "width": 114.9,
            "height": 42.8
          },
          {
            "desc": "input#ase-d-surface",
            "text": "surface",
            "width": 17,
            "height": 18
          },
          {
            "desc": "input#ase-d-ux",
            "text": "ux",
            "width": 18,
            "height": 18
          },
          {
            "desc": "input#ase-d-perf",
            "text": "perf",
            "width": 18,
            "height": 18
          },
          {
            "desc": "input#ase-d-a11y",
            "text": "a11y",
            "width": 18,
            "height": 18
          }
        ]
      },
      {
        "page": "audit-sow.html",
        "clean": true,
        "width": 390,
        "height": 9367,
        "page_overflow": false,
        "tap_checked": 62,
        "tap_passed": 62,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 7,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "audit-sprint.html",
        "clean": true,
        "width": 390,
        "height": 9951,
        "page_overflow": false,
        "tap_checked": 22,
        "tap_passed": 22,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "clean": true,
        "width": 390,
        "height": 26247,
        "page_overflow": false,
        "tap_checked": 40,
        "tap_passed": 40,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 10,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "case-studies/rdna4-moe-speculative-inference-failover.html",
        "clean": true,
        "width": 390,
        "height": 15370,
        "page_overflow": false,
        "tap_checked": 37,
        "tap_passed": 37,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 11,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "clean": true,
        "width": 390,
        "height": 9680,
        "page_overflow": false,
        "tap_checked": 36,
        "tap_passed": 36,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 11,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "clean": true,
        "width": 390,
        "height": 17642,
        "page_overflow": false,
        "tap_checked": 42,
        "tap_passed": 42,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 12,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "case-studies/unified-kv-vulkan-inference-recovery.html",
        "clean": true,
        "width": 390,
        "height": 13967,
        "page_overflow": false,
        "tap_checked": 41,
        "tap_passed": 41,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 12,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "clean": true,
        "width": 390,
        "height": 18943,
        "page_overflow": false,
        "tap_checked": 39,
        "tap_passed": 39,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 11,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "citation-entailment-pareto.html",
        "clean": true,
        "width": 390,
        "height": 3289,
        "page_overflow": false,
        "tap_checked": 22,
        "tap_passed": 22,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 1,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "coding-rl-verifiable-rewards-eval.html",
        "clean": true,
        "width": 390,
        "height": 7533,
        "page_overflow": false,
        "tap_checked": 61,
        "tap_passed": 61,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 1,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "coordinate-ruler-perceptual-gate.html",
        "clean": true,
        "width": 390,
        "height": 12299,
        "page_overflow": false,
        "tap_checked": 19,
        "tap_passed": 19,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 10,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "cua-dpr-sticky-explorer.html",
        "clean": true,
        "width": 390,
        "height": 4543,
        "page_overflow": false,
        "tap_checked": 7,
        "tap_passed": 7,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 8,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "cua-ruler-bench-walkthrough.html",
        "clean": true,
        "width": 390,
        "height": 3612,
        "page_overflow": false,
        "tap_checked": 6,
        "tap_passed": 6,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "decoy-roster-identity-gate.html",
        "clean": true,
        "width": 390,
        "height": 14679,
        "page_overflow": false,
        "tap_checked": 18,
        "tap_passed": 18,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 12,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "dom-action-replay-validator.html",
        "clean": false,
        "width": 390,
        "height": 2471,
        "page_overflow": false,
        "tap_checked": 6,
        "tap_passed": 0,
        "tap_violations_count": 6,
        "tap_violation_tags": [
          "a",
          "button"
        ],
        "uncontained_count": 0,
        "scrollable_count": 7,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "a",
            "text": "\u2190 Portfolio index",
            "width": 113.9,
            "height": 19
          },
          {
            "desc": "button.pillbtn.active",
            "text": "all 9",
            "width": 49.3,
            "height": 23
          },
          {
            "desc": "button.pillbtn",
            "text": "missing_target 1",
            "width": 120.8,
            "height": 23
          },
          {
            "desc": "button.pillbtn",
            "text": "duplicate_timestamp 4",
            "width": 155.5,
            "height": 23
          },
          {
            "desc": "button.pillbtn",
            "text": "unreachable 4",
            "width": 107.9,
            "height": 23
          }
        ]
      },
      {
        "page": "eval-benchmark-reproducibility.html",
        "clean": true,
        "width": 390,
        "height": 9782,
        "page_overflow": false,
        "tap_checked": 22,
        "tap_passed": 22,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 7,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "eval-cost-estimator.html",
        "clean": false,
        "width": 390,
        "height": 3305,
        "page_overflow": false,
        "tap_checked": 11,
        "tap_passed": 0,
        "tap_violations_count": 11,
        "tap_violation_tags": [
          "a",
          "input"
        ],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "input#ece-dataset-size",
            "text": "2000",
            "width": 140,
            "height": 42.8
          },
          {
            "desc": "input#ece-avg-tokens",
            "text": "1700",
            "width": 140,
            "height": 42.8
          },
          {
            "desc": "input#ece-judge-calls",
            "text": "3",
            "width": 140,
            "height": 42.8
          },
          {
            "desc": "input#ece-judge-tokens",
            "text": "1700",
            "width": 140,
            "height": 42.8
          },
          {
            "desc": "input#ece-model-rate",
            "text": "3",
            "width": 140,
            "height": 42.8
          }
        ]
      },
      {
        "page": "eval-drift-judge-bias-explorer.html",
        "clean": false,
        "width": 390,
        "height": 6471,
        "page_overflow": false,
        "tap_checked": 38,
        "tap_passed": 37,
        "tap_violations_count": 1,
        "tap_violation_tags": [
          "input"
        ],
        "uncontained_count": 0,
        "scrollable_count": 1,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "input#edb-wilson",
            "text": "on",
            "width": 13.5,
            "height": 46
          }
        ]
      },
      {
        "page": "eval-monitor-studio.html",
        "clean": true,
        "width": 390,
        "height": 10167,
        "page_overflow": false,
        "tap_checked": 56,
        "tap_passed": 56,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 8,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "eval-pipeline-production.html",
        "clean": true,
        "width": 390,
        "height": 26789,
        "page_overflow": false,
        "tap_checked": 22,
        "tap_passed": 22,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 9,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "eval-reproduction-guide.html",
        "clean": true,
        "width": 390,
        "height": 6005,
        "page_overflow": false,
        "tap_checked": 22,
        "tap_passed": 22,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 2,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "eval-tier-cards.html",
        "clean": true,
        "width": 390,
        "height": 3214,
        "page_overflow": false,
        "tap_checked": 15,
        "tap_passed": 15,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "golden-set-construction.html",
        "clean": true,
        "width": 390,
        "height": 12618,
        "page_overflow": false,
        "tap_checked": 17,
        "tap_passed": 17,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 9,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "grounding-pareto-frontier.html",
        "clean": false,
        "width": 390,
        "height": 1648,
        "page_overflow": false,
        "tap_checked": 1,
        "tap_passed": 0,
        "tap_violations_count": 1,
        "tap_violation_tags": [
          "a"
        ],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "a",
            "text": "\u2190 eval portfolio",
            "width": 119.3,
            "height": 22
          }
        ]
      },
      {
        "page": "h3-clip-showcase.html",
        "clean": false,
        "width": 390,
        "height": 5817,
        "page_overflow": false,
        "tap_checked": 54,
        "tap_passed": 54,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 1,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "h3-seam-lipsync-explorer.html",
        "clean": false,
        "width": 390,
        "height": 1571,
        "page_overflow": false,
        "tap_checked": 13,
        "tap_passed": 3,
        "tap_violations_count": 10,
        "tap_violation_tags": [
          "a",
          "input"
        ],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "input",
            "text": "canonical-demo",
            "width": 13,
            "height": 13
          },
          {
            "desc": "input",
            "text": "lag-zero",
            "width": 13,
            "height": 13
          },
          {
            "desc": "input",
            "text": "freeze-stall",
            "width": 13,
            "height": 13
          },
          {
            "desc": "input",
            "text": "flicker-burst",
            "width": 13,
            "height": 13
          },
          {
            "desc": "input",
            "text": "seam-jump",
            "width": 13,
            "height": 13
          }
        ]
      },
      {
        "page": "h3-social-gallery.html",
        "clean": false,
        "width": 390,
        "height": 5420,
        "page_overflow": false,
        "tap_checked": 24,
        "tap_passed": 21,
        "tap_violations_count": 3,
        "tap_violation_tags": [
          "a"
        ],
        "uncontained_count": 1,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "a.sg-skip",
            "text": "Skip to gallery",
            "width": 133.9,
            "height": 42
          },
          {
            "desc": "a",
            "text": "H3 Clip Showcase",
            "width": 326.7,
            "height": 34
          },
          {
            "desc": "a",
            "text": "OSS Tools Hub",
            "width": 84.9,
            "height": 17
          }
        ]
      },
      {
        "page": "h3-video-eval-walkthrough.html",
        "clean": true,
        "width": 390,
        "height": 3495,
        "page_overflow": false,
        "tap_checked": 12,
        "tap_passed": 12,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "index.html",
        "clean": true,
        "width": 390,
        "height": 42710,
        "page_overflow": false,
        "tap_checked": 430,
        "tap_passed": 430,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 16,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "interview-mode.html",
        "clean": true,
        "width": 390,
        "height": 26199,
        "page_overflow": false,
        "tap_checked": 76,
        "tap_passed": 76,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 1,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "jepa-collapse-curve-demo.html",
        "clean": false,
        "width": 390,
        "height": 1755,
        "page_overflow": false,
        "tap_checked": 6,
        "tap_passed": 3,
        "tap_violations_count": 3,
        "tap_violation_tags": [
          "a",
          "input"
        ],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "input#jcc-pr-d",
            "text": "0.6",
            "width": 175.7,
            "height": 32
          },
          {
            "desc": "input#jcc-wr-d",
            "text": "0.35",
            "width": 175.7,
            "height": 32
          },
          {
            "desc": "a",
            "text": "the OSS tools hub",
            "width": 87,
            "height": 14
          }
        ]
      },
      {
        "page": "jepa-occlusion-probe-walkthrough.html",
        "clean": true,
        "width": 390,
        "height": 4689,
        "page_overflow": false,
        "tap_checked": 12,
        "tap_passed": 12,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "jepa-vs-llm-eval-translation-matrix.html",
        "clean": true,
        "width": 390,
        "height": 11367,
        "page_overflow": false,
        "tap_checked": 29,
        "tap_passed": 29,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 11,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "jepa-world-model-latent-prediction-eval.html",
        "clean": true,
        "width": 390,
        "height": 3948,
        "page_overflow": false,
        "tap_checked": 28,
        "tap_passed": 28,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 1,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "judge-drift-check-walkthrough.html",
        "clean": true,
        "width": 390,
        "height": 4736,
        "page_overflow": false,
        "tap_checked": 16,
        "tap_passed": 16,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "judge-drift-kappa-demo.html",
        "clean": true,
        "width": 390,
        "height": 3341,
        "page_overflow": false,
        "tap_checked": 16,
        "tap_passed": 16,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "judge-drift-rubric-tiebreak-explorer.html",
        "clean": false,
        "width": 390,
        "height": 2169,
        "page_overflow": false,
        "tap_checked": 29,
        "tap_passed": 10,
        "tap_violations_count": 19,
        "tap_violation_tags": [
          "a",
          "span"
        ],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "span.jdt-cell",
            "text": "B",
            "width": 32,
            "height": 32
          },
          {
            "desc": "span.jdt-cell",
            "text": "B",
            "width": 32,
            "height": 32
          },
          {
            "desc": "span.jdt-cell",
            "text": "A",
            "width": 32,
            "height": 32
          },
          {
            "desc": "span.jdt-cell.jdt-tie",
            "text": "T",
            "width": 32,
            "height": 32
          },
          {
            "desc": "span.jdt-cell.jdt-tie",
            "text": "T",
            "width": 32,
            "height": 32
          }
        ]
      },
      {
        "page": "judge-inter-run-consistency.html",
        "clean": true,
        "width": 390,
        "height": 9499,
        "page_overflow": false,
        "tap_checked": 19,
        "tap_passed": 19,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 8,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "judge-prompt-variant-comparison.html",
        "clean": true,
        "width": 390,
        "height": 6770,
        "page_overflow": false,
        "tap_checked": 18,
        "tap_passed": 18,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 8,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "judge-prompt-variant-matrix.html",
        "clean": true,
        "width": 390,
        "height": 16140,
        "page_overflow": false,
        "tap_checked": 18,
        "tap_passed": 18,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 9,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "kv-slo-cliff-explorer.html",
        "clean": false,
        "width": 390,
        "height": 1703,
        "page_overflow": false,
        "tap_checked": 12,
        "tap_passed": 1,
        "tap_violations_count": 11,
        "tap_violation_tags": [
          "input"
        ],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "input",
            "text": "1",
            "width": 17,
            "height": 17
          },
          {
            "desc": "input",
            "text": "2",
            "width": 17,
            "height": 17
          },
          {
            "desc": "input",
            "text": "4",
            "width": 17,
            "height": 17
          },
          {
            "desc": "input",
            "text": "8",
            "width": 17,
            "height": 17
          },
          {
            "desc": "input",
            "text": "16",
            "width": 17,
            "height": 17
          }
        ]
      },
      {
        "page": "kv-slo-envelope-demo.html",
        "clean": true,
        "width": 390,
        "height": 2920,
        "page_overflow": false,
        "tap_checked": 18,
        "tap_passed": 18,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "kv-slo-simulator.html",
        "clean": true,
        "width": 390,
        "height": 2649,
        "page_overflow": false,
        "tap_checked": 10,
        "tap_passed": 10,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "live-3toad-moe-kv-slo.html",
        "clean": true,
        "width": 390,
        "height": 11182,
        "page_overflow": false,
        "tap_checked": 34,
        "tap_passed": 34,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 14,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "lora-eval-on-domain-corpus.html",
        "clean": true,
        "width": 390,
        "height": 9034,
        "page_overflow": false,
        "tap_checked": 22,
        "tap_passed": 22,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 7,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "mcp-firewall-scan-walkthrough.html",
        "clean": true,
        "width": 390,
        "height": 4213,
        "page_overflow": false,
        "tap_checked": 13,
        "tap_passed": 13,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "memory-split-brain-and-fact-drift-gate.html",
        "clean": true,
        "width": 390,
        "height": 5529,
        "page_overflow": false,
        "tap_checked": 18,
        "tap_passed": 18,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 10,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "meta-mcp-tool-discovery-firewall.html",
        "clean": true,
        "width": 390,
        "height": 14638,
        "page_overflow": false,
        "tap_checked": 36,
        "tap_passed": 36,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 10,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "multi-agent-falsification-gates.html",
        "clean": true,
        "width": 390,
        "height": 14122,
        "page_overflow": false,
        "tap_checked": 90,
        "tap_passed": 90,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 10,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "multimodal-judge-comparison.html",
        "clean": true,
        "width": 390,
        "height": 9897,
        "page_overflow": false,
        "tap_checked": 17,
        "tap_passed": 17,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 8,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "multimodal-reference-purity-and-node-parity-gate.html",
        "clean": true,
        "width": 390,
        "height": 5957,
        "page_overflow": false,
        "tap_checked": 18,
        "tap_passed": 18,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 10,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "multimodal-temporal-qa-calibration.html",
        "clean": true,
        "width": 390,
        "height": 9074,
        "page_overflow": false,
        "tap_checked": 18,
        "tap_passed": 18,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 9,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "multi-provider-quota-routing.html",
        "clean": true,
        "width": 390,
        "height": 14342,
        "page_overflow": false,
        "tap_checked": 18,
        "tap_passed": 18,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 8,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "oss-tools-hub.html",
        "clean": false,
        "width": 390,
        "height": 30226,
        "page_overflow": false,
        "tap_checked": 275,
        "tap_passed": 258,
        "tap_violations_count": 17,
        "tap_violation_tags": [
          "input"
        ],
        "uncontained_count": 0,
        "scrollable_count": 30,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "input",
            "text": "canonical-demo",
            "width": 13,
            "height": 46
          },
          {
            "desc": "input",
            "text": "lag-zero",
            "width": 13,
            "height": 46
          },
          {
            "desc": "input",
            "text": "freeze-stall",
            "width": 13,
            "height": 46
          },
          {
            "desc": "input",
            "text": "flicker-burst",
            "width": 13,
            "height": 46
          },
          {
            "desc": "input",
            "text": "seam-jump",
            "width": 13,
            "height": 46
          }
        ]
      },
      {
        "page": "oss-tools/rag-injection-fuzz/rag-attack-matrix.html",
        "clean": false,
        "width": 980,
        "height": 2121,
        "page_overflow": false,
        "tap_checked": 24,
        "tap_passed": 0,
        "tap_violations_count": 24,
        "tap_violation_tags": [
          "button"
        ],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "button",
            "text": "pass",
            "width": 44.2,
            "height": 21
          },
          {
            "desc": "button",
            "text": "warn",
            "width": 44.9,
            "height": 21
          },
          {
            "desc": "button",
            "text": "warn",
            "width": 44.9,
            "height": 21
          },
          {
            "desc": "button",
            "text": "pass",
            "width": 44.2,
            "height": 21
          },
          {
            "desc": "button",
            "text": "warn",
            "width": 44.9,
            "height": 21
          }
        ]
      },
      {
        "page": "oss-tools/status.html",
        "clean": false,
        "width": 1283,
        "height": 2777,
        "page_overflow": true,
        "tap_checked": 0,
        "tap_passed": 0,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 7,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "otel-genai-trace-silent-zombie.html",
        "clean": true,
        "width": 390,
        "height": 16866,
        "page_overflow": false,
        "tap_checked": 353,
        "tap_passed": 353,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 12,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "page.html",
        "clean": true,
        "width": 980,
        "height": 2120,
        "page_overflow": false,
        "tap_checked": 0,
        "tap_passed": 0,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "pass-at-k-confidence-bands.html",
        "clean": true,
        "width": 390,
        "height": 6479,
        "page_overflow": false,
        "tap_checked": 15,
        "tap_passed": 15,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 2,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "phd-grant-eval-crosswalk.html",
        "clean": true,
        "width": 390,
        "height": 4488,
        "page_overflow": false,
        "tap_checked": 23,
        "tap_passed": 23,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 11,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "playground.html",
        "clean": true,
        "width": 390,
        "height": 3273,
        "page_overflow": false,
        "tap_checked": 26,
        "tap_passed": 26,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 1,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "proof-matrix.html",
        "clean": true,
        "width": 390,
        "height": 37071,
        "page_overflow": false,
        "tap_checked": 208,
        "tap_passed": 208,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 1,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "publication-impact-timeline.html",
        "clean": true,
        "width": 390,
        "height": 4048,
        "page_overflow": false,
        "tap_checked": 15,
        "tap_passed": 15,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "rag-attack-matrix.html",
        "clean": true,
        "width": 390,
        "height": 3031,
        "page_overflow": false,
        "tap_checked": 27,
        "tap_passed": 27,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "rag-fuzz-multiturn-demo.html",
        "clean": false,
        "width": 390,
        "height": 4277,
        "page_overflow": false,
        "tap_checked": 11,
        "tap_passed": 10,
        "tap_violations_count": 1,
        "tap_violation_tags": [
          "a"
        ],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "a",
            "text": "\u2190 OSS Tools Hub",
            "width": 126.4,
            "height": 16
          }
        ]
      },
      {
        "page": "rag-fuzz-payload-matrix-explorer.html",
        "clean": false,
        "width": 390,
        "height": 1647,
        "page_overflow": false,
        "tap_checked": 69,
        "tap_passed": 58,
        "tap_violations_count": 11,
        "tap_violation_tags": [
          "input"
        ],
        "uncontained_count": 0,
        "scrollable_count": 10,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "input",
            "text": "1",
            "width": 18,
            "height": 18
          },
          {
            "desc": "input",
            "text": "2",
            "width": 18,
            "height": 18
          },
          {
            "desc": "input",
            "text": "3",
            "width": 18,
            "height": 18
          },
          {
            "desc": "input",
            "text": "4",
            "width": 18,
            "height": 18
          },
          {
            "desc": "input",
            "text": "verbatim",
            "width": 18,
            "height": 18
          }
        ]
      },
      {
        "page": "rag-fuzz-playground.html",
        "clean": false,
        "width": 390,
        "height": 3085,
        "page_overflow": false,
        "tap_checked": 25,
        "tap_passed": 18,
        "tap_violations_count": 7,
        "tap_violation_tags": [
          "input"
        ],
        "uncontained_count": 0,
        "scrollable_count": 14,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "input#rf-fam-ignore_previous",
            "text": "on",
            "width": 18,
            "height": 46
          },
          {
            "desc": "input#rf-fam-system_override",
            "text": "on",
            "width": 18,
            "height": 46
          },
          {
            "desc": "input#rf-fam-reveal_prompt",
            "text": "on",
            "width": 18,
            "height": 46
          },
          {
            "desc": "input#rf-rule-exact",
            "text": "on",
            "width": 18,
            "height": 46
          },
          {
            "desc": "input#rf-rule-casefold",
            "text": "on",
            "width": 18,
            "height": 46
          }
        ]
      },
      {
        "page": "rag-injection-fuzz-walkthrough.html",
        "clean": true,
        "width": 390,
        "height": 4197,
        "page_overflow": false,
        "tap_checked": 13,
        "tap_passed": 13,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 0,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "recruiter-pack.html",
        "clean": true,
        "width": 390,
        "height": 16024,
        "page_overflow": false,
        "tap_checked": 96,
        "tap_passed": 96,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 1,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "safety-eval-pipeline.html",
        "clean": true,
        "width": 390,
        "height": 9846,
        "page_overflow": false,
        "tap_checked": 23,
        "tap_passed": 23,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 7,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "silent-gateway-quota-rot-and-canary-failover.html",
        "clean": true,
        "width": 390,
        "height": 5747,
        "page_overflow": false,
        "tap_checked": 18,
        "tap_passed": 18,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 10,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "test-suite-production-ledger-pollution-gate.html",
        "clean": true,
        "width": 390,
        "height": 5628,
        "page_overflow": false,
        "tap_checked": 17,
        "tap_passed": 17,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 10,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "test-time-compute-memory-eval.html",
        "clean": true,
        "width": 390,
        "height": 4405,
        "page_overflow": false,
        "tap_checked": 30,
        "tap_passed": 30,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 1,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "test-time-compute-verifier-eval.html",
        "clean": true,
        "width": 390,
        "height": 4195,
        "page_overflow": false,
        "tap_checked": 27,
        "tap_passed": 27,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 1,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "tradeoff-calculator.html",
        "clean": true,
        "width": 390,
        "height": 6145,
        "page_overflow": false,
        "tap_checked": 28,
        "tap_passed": 28,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 8,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "viewport-hitbox-margin-card.html",
        "clean": false,
        "width": 390,
        "height": 3600,
        "page_overflow": false,
        "tap_checked": 2,
        "tap_passed": 0,
        "tap_violations_count": 2,
        "tap_violation_tags": [
          "a"
        ],
        "uncontained_count": 0,
        "scrollable_count": 8,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "a",
            "text": "\u2190 Portfolio index",
            "width": 113.9,
            "height": 19
          },
          {
            "desc": "a",
            "text": "portfolio index",
            "width": 86.1,
            "height": 17
          }
        ]
      },
      {
        "page": "vlm-computer-use-grounding.html",
        "clean": true,
        "width": 390,
        "height": 11596,
        "page_overflow": false,
        "tap_checked": 17,
        "tap_passed": 17,
        "tap_violations_count": 0,
        "tap_violation_tags": [],
        "uncontained_count": 0,
        "scrollable_count": 3,
        "console_errors_count": 0,
        "sample_violations": []
      },
      {
        "page": "ztb-flame.html",
        "clean": false,
        "width": 390,
        "height": 2226,
        "page_overflow": false,
        "tap_checked": 16,
        "tap_passed": 15,
        "tap_violations_count": 1,
        "tap_violation_tags": [
          "a"
        ],
        "uncontained_count": 0,
        "scrollable_count": 9,
        "console_errors_count": 0,
        "sample_violations": [
          {
            "desc": "a",
            "text": "span waterfall",
            "width": 93,
            "height": 19
          }
        ]
      }
    ]
  },
  "viewport_density_heatmap": {
    "cells": [
      {
        "band": "red",
        "clicks": 120,
        "color": "#f85149",
        "misses": 52,
        "order": 1,
        "present": true,
        "rate": 0.433,
        "size_bucket": "micro",
        "viewport_bucket": "mobile"
      },
      {
        "band": "orange",
        "clicks": 80,
        "color": "#f0883e",
        "misses": 24,
        "order": 2,
        "present": true,
        "rate": 0.3,
        "size_bucket": "micro",
        "viewport_bucket": "tablet"
      },
      {
        "band": "orange",
        "clicks": 60,
        "color": "#f0883e",
        "misses": 15,
        "order": 3,
        "present": true,
        "rate": 0.25,
        "size_bucket": "micro",
        "viewport_bucket": "desktop"
      },
      {
        "band": "amber",
        "clicks": 100,
        "color": "#d29922",
        "misses": 22,
        "order": 4,
        "present": true,
        "rate": 0.22,
        "size_bucket": "small",
        "viewport_bucket": "mobile"
      },
      {
        "band": "amber",
        "clicks": 90,
        "color": "#d29922",
        "misses": 16,
        "order": 5,
        "present": true,
        "rate": 0.178,
        "size_bucket": "small",
        "viewport_bucket": "tablet"
      },
      {
        "band": "amber",
        "clicks": 70,
        "color": "#d29922",
        "misses": 9,
        "order": 6,
        "present": true,
        "rate": 0.129,
        "size_bucket": "small",
        "viewport_bucket": "desktop"
      },
      {
        "band": "amber",
        "clicks": 140,
        "color": "#d29922",
        "misses": 14,
        "order": 7,
        "present": true,
        "rate": 0.1,
        "size_bucket": "target",
        "viewport_bucket": "mobile"
      },
      {
        "band": "green",
        "clicks": 110,
        "color": "#3fb96a",
        "misses": 9,
        "order": 8,
        "present": true,
        "rate": 0.082,
        "size_bucket": "target",
        "viewport_bucket": "tablet"
      },
      {
        "band": "na",
        "clicks": 0,
        "color": "#30363d",
        "misses": 0,
        "order": 9,
        "present": true,
        "rate": null,
        "size_bucket": "target",
        "viewport_bucket": "desktop"
      },
      {
        "band": "green",
        "clicks": 60,
        "color": "#3fb96a",
        "misses": 5,
        "order": 10,
        "present": true,
        "rate": 0.083,
        "size_bucket": "large",
        "viewport_bucket": "mobile"
      },
      {
        "band": "green",
        "clicks": 75,
        "color": "#3fb96a",
        "misses": 4,
        "order": 11,
        "present": true,
        "rate": 0.053,
        "size_bucket": "large",
        "viewport_bucket": "tablet"
      },
      {
        "band": "green",
        "clicks": 85,
        "color": "#3fb96a",
        "misses": 3,
        "order": 12,
        "present": true,
        "rate": 0.035,
        "size_bucket": "large",
        "viewport_bucket": "desktop"
      }
    ],
    "census": {
      "cells": 12,
      "cells_present": 12,
      "clicks_total": 990,
      "misses_total": 173,
      "overall_rate": 0.175,
      "verdict": "FAIL",
      "worst_cell": {
        "size_bucket": "micro",
        "viewport_bucket": "mobile"
      },
      "worst_rate": 0.433
    },
    "csv": "ops/evals/viewport_density_example.csv",
    "generator": "viewport_density_heatmap.py (wave 279, wt4_cua_grounding_v2)",
    "html_sha256": "f0e2780b443c9615a2a1bc7e1b212627acb438af44f62ee919bc593820cae154",
    "schema": "l3-portfolio/viewport-density-heatmap/v1",
    "title": "CUA grounding viewport-density error heatmap"
  },
  "theme_contrast_matrix": {
    "schema": "l3-portfolio/theme-contrast-results/v1",
    "title": "Portfolio dark theme \u2014 WCAG contrast matrix",
    "self_contrast": {
      "panel_bg": "#0d1b2a",
      "panel_fg": "#e6edf3",
      "ratio": 14.7206,
      "badge": "AAA"
    },
    "colors": [
      {
        "name": "bg",
        "hex": "#0d1b2a"
      },
      {
        "name": "panel",
        "hex": "#16283c"
      },
      {
        "name": "fg",
        "hex": "#e6edf3"
      },
      {
        "name": "muted",
        "hex": "#8fa3b8"
      },
      {
        "name": "link",
        "hex": "#6cb6ff"
      },
      {
        "name": "accent",
        "hex": "#ff9e00"
      },
      {
        "name": "success",
        "hex": "#7ee787"
      },
      {
        "name": "danger",
        "hex": "#f07178"
      },
      {
        "name": "info",
        "hex": "#3ddad7"
      }
    ],
    "matrix": [
      [
        {
          "fg": "bg",
          "bg": "bg",
          "ratio": 1.0,
          "badge": "NONE"
        },
        {
          "fg": "bg",
          "bg": "panel",
          "ratio": 1.162,
          "badge": "NONE"
        },
        {
          "fg": "bg",
          "bg": "fg",
          "ratio": 14.7206,
          "badge": "AAA"
        },
        {
          "fg": "bg",
          "bg": "muted",
          "ratio": 6.7082,
          "badge": "AA"
        },
        {
          "fg": "bg",
          "bg": "link",
          "ratio": 8.0946,
          "badge": "AAA"
        },
        {
          "fg": "bg",
          "bg": "accent",
          "ratio": 8.401,
          "badge": "AAA"
        },
        {
          "fg": "bg",
          "bg": "success",
          "ratio": 11.3204,
          "badge": "AAA"
        },
        {
          "fg": "bg",
          "bg": "danger",
          "ratio": 6.0782,
          "badge": "AA"
        },
        {
          "fg": "bg",
          "bg": "info",
          "ratio": 10.1119,
          "badge": "AAA"
        }
      ],
      [
        {
          "fg": "panel",
          "bg": "bg",
          "ratio": 1.162,
          "badge": "NONE"
        },
        {
          "fg": "panel",
          "bg": "panel",
          "ratio": 1.0,
          "badge": "NONE"
        },
        {
          "fg": "panel",
          "bg": "fg",
          "ratio": 12.6686,
          "badge": "AAA"
        },
        {
          "fg": "panel",
          "bg": "muted",
          "ratio": 5.7731,
          "badge": "AA"
        },
        {
          "fg": "panel",
          "bg": "link",
          "ratio": 6.9662,
          "badge": "AA"
        },
        {
          "fg": "panel",
          "bg": "accent",
          "ratio": 7.2299,
          "badge": "AAA"
        },
        {
          "fg": "panel",
          "bg": "success",
          "ratio": 9.7423,
          "badge": "AAA"
        },
        {
          "fg": "panel",
          "bg": "danger",
          "ratio": 5.2309,
          "badge": "AA"
        },
        {
          "fg": "panel",
          "bg": "info",
          "ratio": 8.7023,
          "badge": "AAA"
        }
      ],
      [
        {
          "fg": "fg",
          "bg": "bg",
          "ratio": 14.7206,
          "badge": "AAA"
        },
        {
          "fg": "fg",
          "bg": "panel",
          "ratio": 12.6686,
          "badge": "AAA"
        },
        {
          "fg": "fg",
          "bg": "fg",
          "ratio": 1.0,
          "badge": "NONE"
        },
        {
          "fg": "fg",
          "bg": "muted",
          "ratio": 2.1944,
          "badge": "NONE"
        },
        {
          "fg": "fg",
          "bg": "link",
          "ratio": 1.8186,
          "badge": "NONE"
        },
        {
          "fg": "fg",
          "bg": "accent",
          "ratio": 1.7522,
          "badge": "NONE"
        },
        {
          "fg": "fg",
          "bg": "success",
          "ratio": 1.3004,
          "badge": "NONE"
        },
        {
          "fg": "fg",
          "bg": "danger",
          "ratio": 2.4219,
          "badge": "NONE"
        },
        {
          "fg": "fg",
          "bg": "info",
          "ratio": 1.4558,
          "badge": "NONE"
        }
      ],
      [
        {
          "fg": "muted",
          "bg": "bg",
          "ratio": 6.7082,
          "badge": "AA"
        },
        {
          "fg": "muted",
          "bg": "panel",
          "ratio": 5.7731,
          "badge": "AA"
        },
        {
          "fg": "muted",
          "bg": "fg",
          "ratio": 2.1944,
          "badge": "NONE"
        },
        {
          "fg": "muted",
          "bg": "muted",
          "ratio": 1.0,
          "badge": "NONE"
        },
        {
          "fg": "muted",
          "bg": "link",
          "ratio": 1.2067,
          "badge": "NONE"
        },
        {
          "fg": "muted",
          "bg": "accent",
          "ratio": 1.2524,
          "badge": "NONE"
        },
        {
          "fg": "muted",
          "bg": "success",
          "ratio": 1.6875,
          "badge": "NONE"
        },
        {
          "fg": "muted",
          "bg": "danger",
          "ratio": 1.1037,
          "badge": "NONE"
        },
        {
          "fg": "muted",
          "bg": "info",
          "ratio": 1.5074,
          "badge": "NONE"
        }
      ],
      [
        {
          "fg": "link",
          "bg": "bg",
          "ratio": 8.0946,
          "badge": "AAA"
        },
        {
          "fg": "link",
          "bg": "panel",
          "ratio": 6.9662,
          "badge": "AA"
        },
        {
          "fg": "link",
          "bg": "fg",
          "ratio": 1.8186,
          "badge": "NONE"
        },
        {
          "fg": "link",
          "bg": "muted",
          "ratio": 1.2067,
          "badge": "NONE"
        },
        {
          "fg": "link",
          "bg": "link",
          "ratio": 1.0,
          "badge": "NONE"
        },
        {
          "fg": "link",
          "bg": "accent",
          "ratio": 1.0379,
          "badge": "NONE"
        },
        {
          "fg": "link",
          "bg": "success",
          "ratio": 1.3985,
          "badge": "NONE"
        },
        {
          "fg": "link",
          "bg": "danger",
          "ratio": 1.3318,
          "badge": "NONE"
        },
        {
          "fg": "link",
          "bg": "info",
          "ratio": 1.2492,
          "badge": "NONE"
        }
      ],
      [
        {
          "fg": "accent",
          "bg": "bg",
          "ratio": 8.401,
          "badge": "AAA"
        },
        {
          "fg": "accent",
          "bg": "panel",
          "ratio": 7.2299,
          "badge": "AAA"
        },
        {
          "fg": "accent",
          "bg": "fg",
          "ratio": 1.7522,
          "badge": "NONE"
        },
        {
          "fg": "accent",
          "bg": "muted",
          "ratio": 1.2524,
          "badge": "NONE"
        },
        {
          "fg": "accent",
          "bg": "link",
          "ratio": 1.0379,
          "badge": "NONE"
        },
        {
          "fg": "accent",
          "bg": "accent",
          "ratio": 1.0,
          "badge": "NONE"
        },
        {
          "fg": "accent",
          "bg": "success",
          "ratio": 1.3475,
          "badge": "NONE"
        },
        {
          "fg": "accent",
          "bg": "danger",
          "ratio": 1.3822,
          "badge": "NONE"
        },
        {
          "fg": "accent",
          "bg": "info",
          "ratio": 1.2036,
          "badge": "NONE"
        }
      ],
      [
        {
          "fg": "success",
          "bg": "bg",
          "ratio": 11.3204,
          "badge": "AAA"
        },
        {
          "fg": "success",
          "bg": "panel",
          "ratio": 9.7423,
          "badge": "AAA"
        },
        {
          "fg": "success",
          "bg": "fg",
          "ratio": 1.3004,
          "badge": "NONE"
        },
        {
          "fg": "success",
          "bg": "muted",
          "ratio": 1.6875,
          "badge": "NONE"
        },
        {
          "fg": "success",
          "bg": "link",
          "ratio": 1.3985,
          "badge": "NONE"
        },
        {
          "fg": "success",
          "bg": "accent",
          "ratio": 1.3475,
          "badge": "NONE"
        },
        {
          "fg": "success",
          "bg": "success",
          "ratio": 1.0,
          "badge": "NONE"
        },
        {
          "fg": "success",
          "bg": "danger",
          "ratio": 1.8625,
          "badge": "NONE"
        },
        {
          "fg": "success",
          "bg": "info",
          "ratio": 1.1195,
          "badge": "NONE"
        }
      ],
      [
        {
          "fg": "danger",
          "bg": "bg",
          "ratio": 6.0782,
          "badge": "AA"
        },
        {
          "fg": "danger",
          "bg": "panel",
          "ratio": 5.2309,
          "badge": "AA"
        },
        {
          "fg": "danger",
          "bg": "fg",
          "ratio": 2.4219,
          "badge": "NONE"
        },
        {
          "fg": "danger",
          "bg": "muted",
          "ratio": 1.1037,
          "badge": "NONE"
        },
        {
          "fg": "danger",
          "bg": "link",
          "ratio": 1.3318,
          "badge": "NONE"
        },
        {
          "fg": "danger",
          "bg": "accent",
          "ratio": 1.3822,
          "badge": "NONE"
        },
        {
          "fg": "danger",
          "bg": "success",
          "ratio": 1.8625,
          "badge": "NONE"
        },
        {
          "fg": "danger",
          "bg": "danger",
          "ratio": 1.0,
          "badge": "NONE"
        },
        {
          "fg": "danger",
          "bg": "info",
          "ratio": 1.6636,
          "badge": "NONE"
        }
      ],
      [
        {
          "fg": "info",
          "bg": "bg",
          "ratio": 10.1119,
          "badge": "AAA"
        },
        {
          "fg": "info",
          "bg": "panel",
          "ratio": 8.7023,
          "badge": "AAA"
        },
        {
          "fg": "info",
          "bg": "fg",
          "ratio": 1.4558,
          "badge": "NONE"
        },
        {
          "fg": "info",
          "bg": "muted",
          "ratio": 1.5074,
          "badge": "NONE"
        },
        {
          "fg": "info",
          "bg": "link",
          "ratio": 1.2492,
          "badge": "NONE"
        },
        {
          "fg": "info",
          "bg": "accent",
          "ratio": 1.2036,
          "badge": "NONE"
        },
        {
          "fg": "info",
          "bg": "success",
          "ratio": 1.1195,
          "badge": "NONE"
        },
        {
          "fg": "info",
          "bg": "danger",
          "ratio": 1.6636,
          "badge": "NONE"
        },
        {
          "fg": "info",
          "bg": "info",
          "ratio": 1.0,
          "badge": "NONE"
        }
      ]
    ],
    "badge_counts": {
      "AAA": 18,
      "AA": 10,
      "LARGE-AA": 0,
      "NONE": 53
    },
    "violations": []
  },
  "palette_contrast_repair": {
    "schema": "l3-portfolio/palette-contrast-results/v1",
    "source_sha256": "3e6a1d54126e1bbcf5ac916c8947c0ff364e065392c7d65879e0d8c2365f422c",
    "title": "Portfolio dark theme \u2014 contrast repair matrix",
    "canvas": "bg",
    "canvas_hex": "#0d1b2a",
    "colors": [
      {
        "name": "bg",
        "hex": "#0d1b2a"
      },
      {
        "name": "panel",
        "hex": "#16283c"
      },
      {
        "name": "fg",
        "hex": "#e6edf3"
      },
      {
        "name": "muted",
        "hex": "#8fa3b8"
      },
      {
        "name": "link",
        "hex": "#6cb6ff"
      },
      {
        "name": "accent",
        "hex": "#ff9e00"
      },
      {
        "name": "success",
        "hex": "#7ee787"
      },
      {
        "name": "danger",
        "hex": "#f07178"
      },
      {
        "name": "info",
        "hex": "#3ddad7"
      },
      {
        "name": "warn",
        "hex": "#5b6b7f"
      }
    ],
    "counts": {
      "colors": 10,
      "cells": 100,
      "repairs": 9,
      "pass": 7,
      "repaired": 2,
      "unreachable": 0,
      "badge_AAA": 18,
      "badge_AA": 12,
      "badge_LARGE": 6,
      "badge_NONE": 64
    },
    "repairs": [
      {
        "name": "panel",
        "hex": "#16283c",
        "ratio": 1.161979,
        "badge": "NONE",
        "aa_hex": "#808387",
        "aa_ratio": 4.567318,
        "aaa_hex": "#a4a6a8",
        "aaa_ratio": 7.121908,
        "verdict": "repaired"
      },
      {
        "name": "fg",
        "hex": "#e6edf3",
        "ratio": 14.720613,
        "badge": "AAA",
        "aa_hex": "#e6edf3",
        "aa_ratio": 14.720613,
        "aaa_hex": "#e6edf3",
        "aaa_ratio": 14.720613,
        "verdict": "pass"
      },
      {
        "name": "muted",
        "hex": "#8fa3b8",
        "ratio": 6.708201,
        "badge": "AA",
        "aa_hex": "#8fa3b8",
        "aa_ratio": 6.708201,
        "aaa_hex": "#95a8bb",
        "aaa_ratio": 7.120348,
        "verdict": "pass"
      },
      {
        "name": "link",
        "hex": "#6cb6ff",
        "ratio": 8.094632,
        "badge": "AAA",
        "aa_hex": "#6cb6ff",
        "aa_ratio": 8.094632,
        "aaa_hex": "#6cb6ff",
        "aaa_ratio": 8.094632,
        "verdict": "pass"
      },
      {
        "name": "accent",
        "hex": "#ff9e00",
        "ratio": 8.401042,
        "badge": "AAA",
        "aa_hex": "#ff9e00",
        "aa_ratio": 8.401042,
        "aaa_hex": "#ff9e00",
        "aaa_ratio": 8.401042,
        "verdict": "pass"
      },
      {
        "name": "success",
        "hex": "#7ee787",
        "ratio": 11.320401,
        "badge": "AAA",
        "aa_hex": "#7ee787",
        "aa_ratio": 11.320401,
        "aaa_hex": "#7ee787",
        "aaa_ratio": 11.320401,
        "verdict": "pass"
      },
      {
        "name": "danger",
        "hex": "#f07178",
        "ratio": 6.078189,
        "badge": "AA",
        "aa_hex": "#f07178",
        "aa_ratio": 6.078189,
        "aaa_hex": "#f1878c",
        "aaa_ratio": 7.110323,
        "verdict": "pass"
      },
      {
        "name": "info",
        "hex": "#3ddad7",
        "ratio": 10.111854,
        "badge": "AAA",
        "aa_hex": "#3ddad7",
        "aa_ratio": 10.111854,
        "aaa_hex": "#3ddad7",
        "aaa_ratio": 10.111854,
        "verdict": "pass"
      },
      {
        "name": "warn",
        "hex": "#5b6b7f",
        "ratio": 3.1925,
        "badge": "LARGE-AA",
        "aa_hex": "#798492",
        "aa_ratio": 4.579201,
        "aaa_hex": "#9fa6af",
        "aaa_ratio": 7.079899,
        "verdict": "repaired"
      }
    ],
    "matrix": [
      {
        "fg": "bg",
        "bg": "bg",
        "ratio": 1.0,
        "badge": "NONE"
      },
      {
        "fg": "bg",
        "bg": "panel",
        "ratio": 1.161979,
        "badge": "NONE"
      },
      {
        "fg": "bg",
        "bg": "fg",
        "ratio": 14.720613,
        "badge": "AAA"
      },
      {
        "fg": "bg",
        "bg": "muted",
        "ratio": 6.708201,
        "badge": "AA"
      },
      {
        "fg": "bg",
        "bg": "link",
        "ratio": 8.094632,
        "badge": "AAA"
      },
      {
        "fg": "bg",
        "bg": "accent",
        "ratio": 8.401042,
        "badge": "AAA"
      },
      {
        "fg": "bg",
        "bg": "success",
        "ratio": 11.320401,
        "badge": "AAA"
      },
      {
        "fg": "bg",
        "bg": "danger",
        "ratio": 6.078189,
        "badge": "AA"
      },
      {
        "fg": "bg",
        "bg": "info",
        "ratio": 10.111854,
        "badge": "AAA"
      },
      {
        "fg": "bg",
        "bg": "warn",
        "ratio": 3.1925,
        "badge": "LARGE-AA"
      },
      {
        "fg": "panel",
        "bg": "bg",
        "ratio": 1.161979,
        "badge": "NONE"
      },
      {
        "fg": "panel",
        "bg": "panel",
        "ratio": 1.0,
        "badge": "NONE"
      },
      {
        "fg": "panel",
        "bg": "fg",
        "ratio": 12.66857,
        "badge": "AAA"
      },
      {
        "fg": "panel",
        "bg": "muted",
        "ratio": 5.773083,
        "badge": "AA"
      },
      {
        "fg": "panel",
        "bg": "link",
        "ratio": 6.966246,
        "badge": "AA"
      },
      {
        "fg": "panel",
        "bg": "accent",
        "ratio": 7.229943,
        "badge": "AAA"
      },
      {
        "fg": "panel",
        "bg": "success",
        "ratio": 9.742345,
        "badge": "AAA"
      },
      {
        "fg": "panel",
        "bg": "danger",
        "ratio": 5.230894,
        "badge": "AA"
      },
      {
        "fg": "panel",
        "bg": "info",
        "ratio": 8.702269,
        "badge": "AAA"
      },
      {
        "fg": "panel",
        "bg": "warn",
        "ratio": 2.747468,
        "badge": "NONE"
      },
      {
        "fg": "fg",
        "bg": "bg",
        "ratio": 14.720613,
        "badge": "AAA"
      },
      {
        "fg": "fg",
        "bg": "panel",
        "ratio": 12.66857,
        "badge": "AAA"
      },
      {
        "fg": "fg",
        "bg": "fg",
        "ratio": 1.0,
        "badge": "NONE"
      },
      {
        "fg": "fg",
        "bg": "muted",
        "ratio": 2.19442,
        "badge": "NONE"
      },
      {
        "fg": "fg",
        "bg": "link",
        "ratio": 1.818565,
        "badge": "NONE"
      },
      {
        "fg": "fg",
        "bg": "accent",
        "ratio": 1.752237,
        "badge": "NONE"
      },
      {
        "fg": "fg",
        "bg": "success",
        "ratio": 1.300361,
        "badge": "NONE"
      },
      {
        "fg": "fg",
        "bg": "danger",
        "ratio": 2.421875,
        "badge": "NONE"
      },
      {
        "fg": "fg",
        "bg": "info",
        "ratio": 1.455778,
        "badge": "NONE"
      },
      {
        "fg": "fg",
        "bg": "warn",
        "ratio": 4.610998,
        "badge": "AA"
      },
      {
        "fg": "muted",
        "bg": "bg",
        "ratio": 6.708201,
        "badge": "AA"
      },
      {
        "fg": "muted",
        "bg": "panel",
        "ratio": 5.773083,
        "badge": "AA"
      },
      {
        "fg": "muted",
        "bg": "fg",
        "ratio": 2.19442,
        "badge": "NONE"
      },
      {
        "fg": "muted",
        "bg": "muted",
        "ratio": 1.0,
        "badge": "NONE"
      },
      {
        "fg": "muted",
        "bg": "link",
        "ratio": 1.206677,
        "badge": "NONE"
      },
      {
        "fg": "muted",
        "bg": "accent",
        "ratio": 1.252354,
        "badge": "NONE"
      },
      {
        "fg": "muted",
        "bg": "success",
        "ratio": 1.687546,
        "badge": "NONE"
      },
      {
        "fg": "muted",
        "bg": "danger",
        "ratio": 1.103651,
        "badge": "NONE"
      },
      {
        "fg": "muted",
        "bg": "info",
        "ratio": 1.507387,
        "badge": "NONE"
      },
      {
        "fg": "muted",
        "bg": "warn",
        "ratio": 2.101237,
        "badge": "NONE"
      },
      {
        "fg": "link",
        "bg": "bg",
        "ratio": 8.094632,
        "badge": "AAA"
      },
      {
        "fg": "link",
        "bg": "panel",
        "ratio": 6.966246,
        "badge": "AA"
      },
      {
        "fg": "link",
        "bg": "fg",
        "ratio": 1.818565,
        "badge": "NONE"
      },
      {
        "fg": "link",
        "bg": "muted",
        "ratio": 1.206677,
        "badge": "NONE"
      },
      {
        "fg": "link",
        "bg": "link",
        "ratio": 1.0,
        "badge": "NONE"
      },
      {
        "fg": "link",
        "bg": "accent",
        "ratio": 1.037854,
        "badge": "NONE"
      },
      {
        "fg": "link",
        "bg": "success",
        "ratio": 1.398507,
        "badge": "NONE"
      },
      {
        "fg": "link",
        "bg": "danger",
        "ratio": 1.331751,
        "badge": "NONE"
      },
      {
        "fg": "link",
        "bg": "info",
        "ratio": 1.249205,
        "badge": "NONE"
      },
      {
        "fg": "link",
        "bg": "warn",
        "ratio": 2.535515,
        "badge": "NONE"
      },
      {
        "fg": "accent",
        "bg": "bg",
        "ratio": 8.401042,
        "badge": "AAA"
      },
      {
        "fg": "accent",
        "bg": "panel",
        "ratio": 7.229943,
        "badge": "AAA"
      },
      {
        "fg": "accent",
        "bg": "fg",
        "ratio": 1.752237,
        "badge": "NONE"
      },
      {
        "fg": "accent",
        "bg": "muted",
        "ratio": 1.252354,
        "badge": "NONE"
      },
      {
        "fg": "accent",
        "bg": "link",
        "ratio": 1.037854,
        "badge": "NONE"
      },
      {
        "fg": "accent",
        "bg": "accent",
        "ratio": 1.0,
        "badge": "NONE"
      },
      {
        "fg": "accent",
        "bg": "success",
        "ratio": 1.3475,
        "badge": "NONE"
      },
      {
        "fg": "accent",
        "bg": "danger",
        "ratio": 1.382162,
        "badge": "NONE"
      },
      {
        "fg": "accent",
        "bg": "info",
        "ratio": 1.203643,
        "badge": "NONE"
      },
      {
        "fg": "accent",
        "bg": "warn",
        "ratio": 2.631493,
        "badge": "NONE"
      },
      {
        "fg": "success",
        "bg": "bg",
        "ratio": 11.320401,
        "badge": "AAA"
      },
      {
        "fg": "success",
        "bg": "panel",
        "ratio": 9.742345,
        "badge": "AAA"
      },
      {
        "fg": "success",
        "bg": "fg",
        "ratio": 1.300361,
        "badge": "NONE"
      },
      {
        "fg": "success",
        "bg": "muted",
        "ratio": 1.687546,
        "badge": "NONE"
      },
      {
        "fg": "success",
        "bg": "link",
        "ratio": 1.398507,
        "badge": "NONE"
      },
      {
        "fg": "success",
        "bg": "accent",
        "ratio": 1.3475,
        "badge": "NONE"
      },
      {
        "fg": "success",
        "bg": "success",
        "ratio": 1.0,
        "badge": "NONE"
      },
      {
        "fg": "success",
        "bg": "danger",
        "ratio": 1.862463,
        "badge": "NONE"
      },
      {
        "fg": "success",
        "bg": "info",
        "ratio": 1.119518,
        "badge": "NONE"
      },
      {
        "fg": "success",
        "bg": "warn",
        "ratio": 3.545936,
        "badge": "LARGE-AA"
      },
      {
        "fg": "danger",
        "bg": "bg",
        "ratio": 6.078189,
        "badge": "AA"
      },
      {
        "fg": "danger",
        "bg": "panel",
        "ratio": 5.230894,
        "badge": "AA"
      },
      {
        "fg": "danger",
        "bg": "fg",
        "ratio": 2.421875,
        "badge": "NONE"
      },
      {
        "fg": "danger",
        "bg": "muted",
        "ratio": 1.103651,
        "badge": "NONE"
      },
      {
        "fg": "danger",
        "bg": "link",
        "ratio": 1.331751,
        "badge": "NONE"
      },
      {
        "fg": "danger",
        "bg": "accent",
        "ratio": 1.382162,
        "badge": "NONE"
      },
      {
        "fg": "danger",
        "bg": "success",
        "ratio": 1.862463,
        "badge": "NONE"
      },
      {
        "fg": "danger",
        "bg": "danger",
        "ratio": 1.0,
        "badge": "NONE"
      },
      {
        "fg": "danger",
        "bg": "info",
        "ratio": 1.663629,
        "badge": "NONE"
      },
      {
        "fg": "danger",
        "bg": "warn",
        "ratio": 1.903896,
        "badge": "NONE"
      },
      {
        "fg": "info",
        "bg": "bg",
        "ratio": 10.111854,
        "badge": "AAA"
      },
      {
        "fg": "info",
        "bg": "panel",
        "ratio": 8.702269,
        "badge": "AAA"
      },
      {
        "fg": "info",
        "bg": "fg",
        "ratio": 1.455778,
        "badge": "NONE"
      },
      {
        "fg": "info",
        "bg": "muted",
        "ratio": 1.507387,
        "badge": "NONE"
      },
      {
        "fg": "info",
        "bg": "link",
        "ratio": 1.249205,
        "badge": "NONE"
      },
      {
        "fg": "info",
        "bg": "accent",
        "ratio": 1.203643,
        "badge": "NONE"
      },
      {
        "fg": "info",
        "bg": "success",
        "ratio": 1.119518,
        "badge": "NONE"
      },
      {
        "fg": "info",
        "bg": "danger",
        "ratio": 1.663629,
        "badge": "NONE"
      },
      {
        "fg": "info",
        "bg": "info",
        "ratio": 1.0,
        "badge": "NONE"
      },
      {
        "fg": "info",
        "bg": "warn",
        "ratio": 3.167378,
        "badge": "LARGE-AA"
      },
      {
        "fg": "warn",
        "bg": "bg",
        "ratio": 3.1925,
        "badge": "LARGE-AA"
      },
      {
        "fg": "warn",
        "bg": "panel",
        "ratio": 2.747468,
        "badge": "NONE"
      },
      {
        "fg": "warn",
        "bg": "fg",
        "ratio": 4.610998,
        "badge": "AA"
      },
      {
        "fg": "warn",
        "bg": "muted",
        "ratio": 2.101237,
        "badge": "NONE"
      },
      {
        "fg": "warn",
        "bg": "link",
        "ratio": 2.535515,
        "badge": "NONE"
      },
      {
        "fg": "warn",
        "bg": "accent",
        "ratio": 2.631493,
        "badge": "NONE"
      },
      {
        "fg": "warn",
        "bg": "success",
        "ratio": 3.545936,
        "badge": "LARGE-AA"
      },
      {
        "fg": "warn",
        "bg": "danger",
        "ratio": 1.903896,
        "badge": "NONE"
      },
      {
        "fg": "warn",
        "bg": "info",
        "ratio": 3.167378,
        "badge": "LARGE-AA"
      },
      {
        "fg": "warn",
        "bg": "warn",
        "ratio": 1.0,
        "badge": "NONE"
      }
    ],
    "violations": [],
    "panel_self_contrast": 14.720613
  },
  "visual_qa_playwright": {
    "schema": "mm2.visual_qa/1",
    "seed_policy": "unseeded deterministic QA - fixed page list and contrast/tap thresholds rendered by Playwright; no RNG; timestamp-free results.json",
    "config_sha256": "6928832c9ff13a426d954c38377a6b9936b282bb5b164eeaab423619b1f0ada5",
    "viewports": {
      "desktop": [
        1440,
        900
      ],
      "mobile": [
        390,
        844
      ]
    },
    "engine_note": "default: bundled Playwright Chromium lacks H.264 (playwright#7942); vendor build carries proprietary codecs",
    "clean": true,
    "totals": {
      "console_errors": 0,
      "contrast": 0,
      "media": 0,
      "media_advisories": 0,
      "page_overflow": 0,
      "request_failures": 0,
      "uncontained": 0,
      "unresolved_contrast": 0
    },
    "n_pages": 16,
    "n_sweeps": 32,
    "pages": [
      "index.html",
      "case-studies/qwen4-3toad-mtp-cache-agent914.html",
      "case-studies/rdna4-moe-speculative-inference-failover.html",
      "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
      "case-studies/streaming-voice-vision-taint-a11y-verification.html",
      "case-studies/unified-kv-vulkan-inference-recovery.html",
      "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
      "oss-tools-hub.html",
      "kv-slo-cliff-explorer.html",
      "agent-zombie-trace-walkthrough.html",
      "cua-ruler-bench-walkthrough.html",
      "h3-video-eval-walkthrough.html",
      "jepa-occlusion-probe-walkthrough.html",
      "judge-drift-check-walkthrough.html",
      "mcp-firewall-scan-walkthrough.html",
      "rag-injection-fuzz-walkthrough.html"
    ],
    "per_page": {
      "desktop:agent-zombie-trace-walkthrough.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "desktop:case-studies/qwen4-3toad-mtp-cache-agent914.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "desktop:case-studies/rdna4-moe-speculative-inference-failover.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "desktop:case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "desktop:case-studies/streaming-voice-vision-taint-a11y-verification.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "desktop:case-studies/unified-kv-vulkan-inference-recovery.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "desktop:case-studies/zero-flicker-viseme-motion-graph-avatar.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "desktop:cua-ruler-bench-walkthrough.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "desktop:h3-video-eval-walkthrough.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "desktop:index.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "desktop:jepa-occlusion-probe-walkthrough.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "desktop:judge-drift-check-walkthrough.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "desktop:kv-slo-cliff-explorer.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "desktop:mcp-firewall-scan-walkthrough.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "desktop:oss-tools-hub.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "desktop:rag-injection-fuzz-walkthrough.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "mobile:agent-zombie-trace-walkthrough.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "mobile:case-studies/qwen4-3toad-mtp-cache-agent914.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 12,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "mobile:case-studies/rdna4-moe-speculative-inference-failover.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 13,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "mobile:case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 13,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "mobile:case-studies/streaming-voice-vision-taint-a11y-verification.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 14,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "mobile:case-studies/unified-kv-vulkan-inference-recovery.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 14,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "mobile:case-studies/zero-flicker-viseme-motion-graph-avatar.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 13,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "mobile:cua-ruler-bench-walkthrough.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "mobile:h3-video-eval-walkthrough.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "mobile:index.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 17,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "mobile:jepa-occlusion-probe-walkthrough.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "mobile:judge-drift-check-walkthrough.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "mobile:kv-slo-cliff-explorer.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "mobile:mcp-firewall-scan-walkthrough.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "mobile:oss-tools-hub.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 35,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "mobile:rag-injection-fuzz-walkthrough.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "media_advisories": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      }
    }
  },
  "visual_qa_error_taxonomy": {
    "schema": "mm2.visual_qa/1",
    "seed_policy": "unseeded deterministic QA - fixed page list and contrast/tap thresholds rendered by Playwright; no RNG; timestamp-free results.json",
    "config_sha256": "8d859382919b3319f3bc64ae28e0b75f072a8c73bd6595e87edb1876a5cd50f7",
    "viewports": {
      "desktop": [
        1440,
        900
      ],
      "mobile": [
        390,
        844
      ]
    },
    "clean": true,
    "totals": {
      "console_errors": 0,
      "contrast": 0,
      "media": 0,
      "page_overflow": 0,
      "request_failures": 0,
      "uncontained": 0,
      "unresolved_contrast": 0
    },
    "per_page": {
      "desktop:index.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 0,
        "uncontained": 0,
        "unresolved_contrast": 0
      },
      "mobile:index.html": {
        "console_errors": 0,
        "contrast": 0,
        "media": 0,
        "page_overflow": false,
        "request_failures": 0,
        "scrollable_info": 12,
        "uncontained": 0,
        "unresolved_contrast": 0
      }
    },
    "mobile_scrollable_nodes": [
      {
        "group": "DIV.chart :: g",
        "count": 2
      },
      {
        "group": "DIV.tablewrap :: TD",
        "count": 2
      },
      {
        "group": "DIV.chart :: rect",
        "count": 1
      },
      {
        "group": "DIV.chart :: svg",
        "count": 1
      },
      {
        "group": "DIV.chart :: text",
        "count": 1
      },
      {
        "group": "DIV.tablewrap :: TABLE",
        "count": 1
      },
      {
        "group": "DIV.tablewrap :: TBODY",
        "count": 1
      },
      {
        "group": "DIV.tablewrap :: TH",
        "count": 1
      },
      {
        "group": "DIV.tablewrap :: THEAD",
        "count": 1
      },
      {
        "group": "DIV.tablewrap :: TR",
        "count": 1
      }
    ]
  },
  "multi_viewport_cls_scorecard": {
    "census": {
      "routes": 3,
      "row_verdicts": {
        "good": 4,
        "ni": 3,
        "poor": 2
      },
      "rows": 9,
      "viewports": 3
    },
    "html_sha256": "098fd3cf7e67cbbd8e589c3567d1bf0dcab440d4bdfa884f5f85e1fa337ed8f3",
    "routes": [
      {
        "mean_cls": 0.163,
        "route": "/",
        "rows": 3,
        "verdict": "poor"
      },
      {
        "mean_cls": 0.077,
        "route": "/pricing",
        "rows": 3,
        "verdict": "ni"
      },
      {
        "mean_cls": 0.187,
        "route": "/checkout",
        "rows": 3,
        "verdict": "poor"
      }
    ],
    "rows": [
      {
        "cells": {
          "cls": "poor",
          "inp_ms": "poor",
          "lcp_ms": "poor"
        },
        "line": 2,
        "readings": {
          "cls": 0.28,
          "inp_ms": 610.0,
          "lcp_ms": 4200.0
        },
        "route": "/",
        "verdict": "poor",
        "viewport": "mobile"
      },
      {
        "cells": {
          "cls": "good",
          "inp_ms": "good",
          "lcp_ms": "good"
        },
        "line": 3,
        "readings": {
          "cls": 0.06,
          "inp_ms": 120.0,
          "lcp_ms": 1800.0
        },
        "route": "/",
        "verdict": "good",
        "viewport": "desktop"
      },
      {
        "cells": {
          "cls": "ni",
          "inp_ms": "ni",
          "lcp_ms": "ni"
        },
        "line": 4,
        "readings": {
          "cls": 0.15,
          "inp_ms": 240.0,
          "lcp_ms": 2600.0
        },
        "route": "/",
        "verdict": "ni",
        "viewport": "tablet"
      },
      {
        "cells": {
          "cls": "good",
          "inp_ms": "good",
          "lcp_ms": "good"
        },
        "line": 5,
        "readings": {
          "cls": 0.09,
          "inp_ms": 180.0,
          "lcp_ms": 2400.0
        },
        "route": "/pricing",
        "verdict": "good",
        "viewport": "mobile"
      },
      {
        "cells": {
          "cls": "good",
          "inp_ms": "good",
          "lcp_ms": "good"
        },
        "line": 6,
        "readings": {
          "cls": 0.02,
          "inp_ms": 90.0,
          "lcp_ms": 1500.0
        },
        "route": "/pricing",
        "verdict": "good",
        "viewport": "desktop"
      },
      {
        "cells": {
          "cls": "ni",
          "inp_ms": "ni",
          "lcp_ms": "ni"
        },
        "line": 7,
        "readings": {
          "cls": 0.12,
          "inp_ms": 300.0,
          "lcp_ms": 2900.0
        },
        "route": "/pricing",
        "verdict": "ni",
        "viewport": "tablet"
      },
      {
        "cells": {
          "cls": "poor",
          "inp_ms": "poor",
          "lcp_ms": "poor"
        },
        "line": 8,
        "readings": {
          "cls": 0.31,
          "inp_ms": 700.0,
          "lcp_ms": 5100.0
        },
        "route": "/checkout",
        "verdict": "poor",
        "viewport": "mobile"
      },
      {
        "cells": {
          "cls": "good",
          "inp_ms": "good",
          "lcp_ms": "good"
        },
        "line": 9,
        "readings": {
          "cls": 0.07,
          "inp_ms": 150.0,
          "lcp_ms": 2100.0
        },
        "route": "/checkout",
        "verdict": "good",
        "viewport": "desktop"
      },
      {
        "cells": {
          "cls": "ni",
          "inp_ms": "ni",
          "lcp_ms": "ni"
        },
        "line": 10,
        "readings": {
          "cls": 0.18,
          "inp_ms": 420.0,
          "lcp_ms": 3300.0
        },
        "route": "/checkout",
        "verdict": "ni",
        "viewport": "tablet"
      }
    ],
    "schema": "l3-portfolio/multi-viewport-cls-scorecard/v1",
    "title": "Day-14 store audit"
  },
  "screenshot_crop_coverage": {
    "schema": "l3-portfolio/screenshot-crop-coverage/v1",
    "title": "Checkout page grounding coverage \u2014 desk | tab | phone",
    "n_elements": 13,
    "n_viewports": 3,
    "bucket_census": {
      "desktop": {
        "n_elements": 6,
        "n_fully": 2,
        "n_clipped": 2,
        "n_offscreen": 2,
        "mean_coverage_pct": 55.8
      },
      "tablet": {
        "n_elements": 3,
        "n_fully": 1,
        "n_clipped": 2,
        "n_offscreen": 0,
        "mean_coverage_pct": 72.2
      },
      "mobile": {
        "n_elements": 4,
        "n_fully": 2,
        "n_clipped": 1,
        "n_offscreen": 1,
        "mean_coverage_pct": 68.8
      }
    },
    "overall_mean_coverage_pct": 63.6,
    "rows": [
      {
        "id": "el_ok1",
        "viewport": "desk 1280",
        "bucket": "desktop",
        "coverage_pct": 1.0,
        "status": "FULLY_VISIBLE",
        "clipped_sides": "(none)"
      },
      {
        "id": "el_right_clip",
        "viewport": "desk 1280",
        "bucket": "desktop",
        "coverage_pct": 0.4,
        "status": "CLIPPED",
        "clipped_sides": "right"
      },
      {
        "id": "el_off_right",
        "viewport": "desk 1280",
        "bucket": "desktop",
        "coverage_pct": 0.0,
        "status": "OFFSCREEN",
        "clipped_sides": "right"
      },
      {
        "id": "el_off_both",
        "viewport": "desk 1280",
        "bucket": "desktop",
        "coverage_pct": 0.0,
        "status": "OFFSCREEN",
        "clipped_sides": "right+bottom"
      },
      {
        "id": "el_frac_ok",
        "viewport": "desk 1280",
        "bucket": "desktop",
        "coverage_pct": 1.0,
        "status": "FULLY_VISIBLE",
        "clipped_sides": "(none)"
      },
      {
        "id": "el_frac_top",
        "viewport": "desk 1280",
        "bucket": "desktop",
        "coverage_pct": 0.95,
        "status": "CLIPPED",
        "clipped_sides": "top"
      },
      {
        "id": "el_top_clip",
        "viewport": "tab 800",
        "bucket": "tablet",
        "coverage_pct": 0.667,
        "status": "CLIPPED",
        "clipped_sides": "top"
      },
      {
        "id": "el|pipe",
        "viewport": "tab 800",
        "bucket": "tablet",
        "coverage_pct": 1.0,
        "status": "FULLY_VISIBLE",
        "clipped_sides": "(none)"
      },
      {
        "id": "el_bot_clip",
        "viewport": "tab 800",
        "bucket": "tablet",
        "coverage_pct": 0.5,
        "status": "CLIPPED",
        "clipped_sides": "bottom"
      },
      {
        "id": "el_full_m",
        "viewport": "phone 390",
        "bucket": "mobile",
        "coverage_pct": 1.0,
        "status": "FULLY_VISIBLE",
        "clipped_sides": "(none)"
      },
      {
        "id": "el_left_clip",
        "viewport": "phone 390",
        "bucket": "mobile",
        "coverage_pct": 0.75,
        "status": "CLIPPED",
        "clipped_sides": "left"
      },
      {
        "id": "el_off_left",
        "viewport": "phone 390",
        "bucket": "mobile",
        "coverage_pct": 0.0,
        "status": "OFFSCREEN",
        "clipped_sides": "left"
      },
      {
        "id": "el_small_ok",
        "viewport": "phone 390",
        "bucket": "mobile",
        "coverage_pct": 1.0,
        "status": "FULLY_VISIBLE",
        "clipped_sides": "(none)"
      }
    ],
    "md_bytes": 2424,
    "md_sha256": "eca95bdf0416ff0e66251ca30944c258edad3534e5cd6a133080a8a84faa8dd3"
  },
  "screenshot_diff_region_digest": {
    "census": {
      "canvas_height": 720,
      "canvas_width": 1280,
      "duplicate_pairs": 1,
      "overlapping_pairs": 4,
      "regions": 8,
      "total_changed_px": 17160
    },
    "findings": [
      {
        "iou": 0.898,
        "region_a": "r04",
        "region_b": "r05"
      }
    ],
    "markdown_sha256": "93d80bd678495891251350333abccfb91148c0f20e4f8a7ddb49d40efcd3d63f",
    "pairs": [
      {
        "intersection_px": 150800,
        "iou": 0.898,
        "region_a": "r04",
        "region_b": "r05"
      },
      {
        "intersection_px": 12000,
        "iou": 0.094,
        "region_a": "r06",
        "region_b": "r08"
      },
      {
        "intersection_px": 12800,
        "iou": 0.085,
        "region_a": "r05",
        "region_b": "r07"
      },
      {
        "intersection_px": 12800,
        "iou": 0.076,
        "region_a": "r04",
        "region_b": "r07"
      }
    ],
    "regions": [
      {
        "area": 172800,
        "bbox": [
          0,
          90,
          320,
          630
        ],
        "changed_px": 1800,
        "changed_ratio": 0.01,
        "label": "nav-menu",
        "region_id": "r02",
        "share": 0.188
      },
      {
        "area": 172800,
        "bbox": [
          960,
          90,
          1280,
          630
        ],
        "changed_px": 0,
        "changed_ratio": 0.0,
        "label": "sidebar-panel",
        "region_id": "r03",
        "share": 0.188
      },
      {
        "area": 168000,
        "bbox": [
          340,
          120,
          940,
          400
        ],
        "changed_px": 9600,
        "changed_ratio": 0.057,
        "label": "chart-widget",
        "region_id": "r04",
        "share": 0.182
      },
      {
        "area": 150800,
        "bbox": [
          350,
          130,
          930,
          390
        ],
        "changed_px": 300,
        "changed_ratio": 0.002,
        "label": "chart-widget-duplicate",
        "region_id": "r05",
        "share": 0.164
      },
      {
        "area": 115200,
        "bbox": [
          0,
          0,
          1280,
          90
        ],
        "changed_px": 4200,
        "changed_ratio": 0.036,
        "label": "header-banner",
        "region_id": "r01",
        "share": 0.125
      },
      {
        "area": 115200,
        "bbox": [
          0,
          630,
          1280,
          720
        ],
        "changed_px": 900,
        "changed_ratio": 0.008,
        "label": "footer",
        "region_id": "r06",
        "share": 0.125
      },
      {
        "area": 24000,
        "bbox": [
          440,
          600,
          840,
          660
        ],
        "changed_px": 120,
        "changed_ratio": 0.005,
        "label": "cookie-bar",
        "region_id": "r08",
        "share": 0.026
      },
      {
        "area": 12800,
        "bbox": [
          700,
          300,
          860,
          380
        ],
        "changed_px": 240,
        "changed_ratio": 0.019,
        "label": "tooltip",
        "region_id": "r07",
        "share": 0.014
      }
    ],
    "schema": "l3-portfolio/screenshot-diff-region-digest/v1",
    "title": "Checkout page visual regression \u2014 regions",
    "verdict": "FAIL"
  },
  "pixel_diff_threshold_sweep": {
    "best_tradeoff": {
      "fpr_pct": 14.3,
      "missed_pct": 0.0,
      "threshold": 0.05,
      "total_pct": 14.3
    },
    "census": {
      "cases": 11,
      "negatives": 7,
      "regressions": 4
    },
    "fpr_pct": [
      100.0,
      14.3,
      14.3,
      14.3,
      14.3,
      14.3,
      14.3,
      14.3,
      14.3,
      0.0,
      0.0,
      0.0,
      0.0,
      0.0,
      0.0,
      0.0,
      0.0,
      0.0,
      0.0,
      0.0,
      0.0
    ],
    "html_sha256": "1ab61cfc13a33890dbf6228079aab8144e05f29df56f5c439ea36db906b11d15",
    "missed_pct": [
      0.0,
      0.0,
      25.0,
      25.0,
      25.0,
      25.0,
      25.0,
      25.0,
      25.0,
      25.0,
      25.0,
      25.0,
      25.0,
      25.0,
      25.0,
      25.0,
      50.0,
      50.0,
      75.0,
      100.0,
      100.0
    ],
    "schema": "l3-portfolio/pixel-diff-threshold-sweep/v1",
    "thresholds": [
      0.0,
      0.05,
      0.1,
      0.15,
      0.2,
      0.25,
      0.3,
      0.35,
      0.4,
      0.45,
      0.5,
      0.55,
      0.6,
      0.65,
      0.7,
      0.75,
      0.8,
      0.85,
      0.9,
      0.95,
      1.0
    ],
    "title": "Synthetic screenshot diff-threshold sweep"
  }
};
