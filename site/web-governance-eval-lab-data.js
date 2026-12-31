/* Static zero-CDN data bundle for site/web-governance-eval-lab.html (PF-23 / W51-2).
 * Verbatim read-only snapshot of 13 committed runs/ artifacts (5 site-audit + 8 synthetic).
 * Zero local home-dir paths (pii_paths=0), zero RFC1918 private IPs.
 */
window.WEB_GOVERNANCE_EVAL_LAB_DATA = {
  "schema": "l3-portfolio/web-governance-eval-lab-data/v1",
  "wave": "W51-2",
  "id": "PF-23",
  "pii_paths": 0,
  "n_datasets": 13,
  "n_site_audit": 5,
  "n_synthetic": 8,
  "sources": [
    {
      "key": "asset_budget",
      "path": "runs/asset-budget/report.json",
      "provenance": "site-audit",
      "n_primary": 106,
      "description": "Site asset-budget census (HTML, CSS, JS, JSON, IMG, SVG)"
    },
    {
      "key": "asset_budget_bars",
      "path": "runs/asset-budget-bars/report.json",
      "provenance": "synthetic",
      "n_primary": 8,
      "description": "Fixture page asset-budget ceiling bars"
    },
    {
      "key": "html_meta",
      "path": "runs/html-meta/report.json",
      "provenance": "site-audit",
      "n_primary": 197,
      "description": "Live HTML title, description, OG & canonical metadata audit"
    },
    {
      "key": "css_contrast",
      "path": "runs/css-contrast/report.json",
      "provenance": "synthetic",
      "n_primary": 12,
      "description": "WCAG AA/AAA token contrast audit fixture"
    },
    {
      "key": "svg_a11y",
      "path": "runs/svg-a11y/report.json",
      "provenance": "site-audit",
      "n_primary": 114,
      "description": "Live inline-SVG accessible name & role=img audit"
    },
    {
      "key": "svg_aria_enhancer",
      "path": "runs/svg-aria-enhancer/results.json",
      "provenance": "synthetic",
      "n_primary": 3,
      "description": "SVG ARIA role/title/desc patcher fixture"
    },
    {
      "key": "form_field_label_auditor",
      "path": "runs/form-field-label-auditor/result.json",
      "provenance": "synthetic",
      "n_primary": 9,
      "description": "CUA form-field label & duplicate-ID auditor fixture"
    },
    {
      "key": "robots_sim",
      "path": "runs/robots-sim/report.json",
      "provenance": "site-audit",
      "n_primary": 12,
      "description": "Robots.txt crawl-rule simulator across live & fixture policies"
    },
    {
      "key": "sitemap_freshness",
      "path": "runs/sitemap-freshness/report.json",
      "provenance": "synthetic",
      "n_primary": 17,
      "description": "Sitemap lastmod, canonical prefix & duplicate URL fixture"
    },
    {
      "key": "jsonld_fields",
      "path": "runs/jsonld-fields/report.json",
      "provenance": "site-audit",
      "n_primary": 63,
      "description": "JSON-LD schema audit (fixture + live site runs)"
    },
    {
      "key": "shortcut_cheat_sheet",
      "path": "runs/shortcut-cheat-sheet/results.json",
      "provenance": "synthetic",
      "n_primary": 19,
      "description": "Keyboard shortcut chord, conflict & WCAG 2.1.4 character-key map"
    },
    {
      "key": "control_evidence_matrix",
      "path": "runs/control-evidence-matrix/results.json",
      "provenance": "synthetic",
      "n_primary": 28,
      "description": "Grant policy NIST-style control-to-evidence coverage matrix"
    },
    {
      "key": "grant_timeline",
      "path": "runs/grant-timeline/results.json",
      "provenance": "synthetic",
      "n_primary": 13,
      "description": "Grant award statutory deadlines (2 CFR 200.344) & retention timeline"
    }
  ],
  "parity_clis": [
    {
      "id": "table-header",
      "script": "scripts/portfolio_table_header_cli.py",
      "label": "Table Header Structure Audit",
      "command": "python3 scripts/portfolio_table_header_cli.py --root site --top 15",
      "scope": "Audits <thead>, header rows, scope/section consistency & headers= resolution (read-only)."
    },
    {
      "id": "meta-desc-len",
      "script": "scripts/portfolio_meta_desc_len_cli.py",
      "label": "Meta Description Length & Duplicate Gate",
      "command": "python3 scripts/portfolio_meta_desc_len_cli.py --root site --min-chars 50 --max-chars 160",
      "scope": "Flags missing, duplicate, near-duplicate, and out-of-band meta descriptions (read-only)."
    },
    {
      "id": "inline-svg-title",
      "script": "scripts/portfolio_inline_svg_title_cli.py",
      "label": "Inline-SVG Accessible Name Audit",
      "command": "python3 scripts/portfolio_inline_svg_title_cli.py --root site",
      "scope": "Verifies inline <svg> root accessible names (<title>/aria-label/aria-labelledby) and role=img."
    },
    {
      "id": "media-orphan",
      "script": "scripts/portfolio_media_orphan_cli.py",
      "label": "Media Orphan & Dead-Reference Audit",
      "command": "python3 scripts/portfolio_media_orphan_cli.py --root site/media --corpus site",
      "scope": "Path-resolved orphan and dead-reference audit across site/media assets (read-only)."
    }
  ],
  "asset_budget": {
    "schema": "l3-portfolio/check-asset-budget/v1",
    "totals": {
      "rows": 106,
      "within": 66,
      "over": 40,
      "unbudgeted": 0,
      "budgeted_rows": 106,
      "bytes": 5011279,
      "budget": 9650176,
      "pass_pct": 62.3
    },
    "kinds": [
      {
        "kind": "css",
        "rows": 4,
        "bytes": 196489,
        "over": 3
      },
      {
        "kind": "html",
        "rows": 56,
        "bytes": 2317127,
        "over": 24
      },
      {
        "kind": "img",
        "rows": 26,
        "bytes": 1370829,
        "over": 0
      },
      {
        "kind": "js",
        "rows": 5,
        "bytes": 331590,
        "over": 0
      },
      {
        "kind": "json",
        "rows": 1,
        "bytes": 1669,
        "over": 0
      },
      {
        "kind": "svg",
        "rows": 14,
        "bytes": 793575,
        "over": 13
      }
    ],
    "rows": [
      {
        "asset": "site/adversarial-guardrail-rag-eval.html",
        "kind": "html",
        "bytes": 10174,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 33.1
      },
      {
        "asset": "site/adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
        "kind": "html",
        "bytes": 10081,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 32.8
      },
      {
        "asset": "site/agent-index.html",
        "kind": "html",
        "bytes": 51353,
        "budget": 30720,
        "verdict": "over",
        "over_by": 20633,
        "ratio": 167.2
      },
      {
        "asset": "site/app.js",
        "kind": "js",
        "bytes": 86177,
        "budget": 204800,
        "verdict": "within",
        "over_by": 0,
        "ratio": 42.1
      },
      {
        "asset": "site/architecture.html",
        "kind": "html",
        "bytes": 66479,
        "budget": 30720,
        "verdict": "over",
        "over_by": 35759,
        "ratio": 216.4
      },
      {
        "asset": "site/architecture.js",
        "kind": "js",
        "bytes": 25185,
        "budget": 204800,
        "verdict": "within",
        "over_by": 0,
        "ratio": 12.3
      },
      {
        "asset": "site/audit-sample-deliverable.html",
        "kind": "html",
        "bytes": 69623,
        "budget": 30720,
        "verdict": "over",
        "over_by": 38903,
        "ratio": 226.6
      },
      {
        "asset": "site/audit-scope-estimator.html",
        "kind": "html",
        "bytes": 16596,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 54.0
      },
      {
        "asset": "site/audit-sow.html",
        "kind": "html",
        "bytes": 69195,
        "budget": 30720,
        "verdict": "over",
        "over_by": 38475,
        "ratio": 225.2
      },
      {
        "asset": "site/audit-sprint.html",
        "kind": "html",
        "bytes": 30923,
        "budget": 30720,
        "verdict": "over",
        "over_by": 203,
        "ratio": 100.7
      },
      {
        "asset": "site/audit.html",
        "kind": "html",
        "bytes": 59743,
        "budget": 30720,
        "verdict": "over",
        "over_by": 29023,
        "ratio": 194.5
      },
      {
        "asset": "site/case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "kind": "html",
        "bytes": 83524,
        "budget": 30720,
        "verdict": "over",
        "over_by": 52804,
        "ratio": 271.9
      },
      {
        "asset": "site/case-studies/rdna4-moe-speculative-inference-failover.html",
        "kind": "html",
        "bytes": 72666,
        "budget": 30720,
        "verdict": "over",
        "over_by": 41946,
        "ratio": 236.5
      },
      {
        "asset": "site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "kind": "html",
        "bytes": 48625,
        "budget": 30720,
        "verdict": "over",
        "over_by": 17905,
        "ratio": 158.3
      },
      {
        "asset": "site/case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "kind": "html",
        "bytes": 89663,
        "budget": 30720,
        "verdict": "over",
        "over_by": 58943,
        "ratio": 291.9
      },
      {
        "asset": "site/case-studies/unified-kv-vulkan-inference-recovery.html",
        "kind": "html",
        "bytes": 70227,
        "budget": 30720,
        "verdict": "over",
        "over_by": 39507,
        "ratio": 228.6
      },
      {
        "asset": "site/case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "kind": "html",
        "bytes": 84717,
        "budget": 30720,
        "verdict": "over",
        "over_by": 53997,
        "ratio": 275.8
      },
      {
        "asset": "site/citation-entailment-pareto.html",
        "kind": "html",
        "bytes": 9575,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 31.2
      },
      {
        "asset": "site/coding-rl-verifiable-rewards-eval.html",
        "kind": "html",
        "bytes": 10586,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 34.5
      },
      {
        "asset": "site/coordinate-ruler-perceptual-gate.html",
        "kind": "html",
        "bytes": 31994,
        "budget": 30720,
        "verdict": "over",
        "over_by": 1274,
        "ratio": 104.1
      },
      {
        "asset": "site/decoy-roster-identity-gate.html",
        "kind": "html",
        "bytes": 33453,
        "budget": 30720,
        "verdict": "over",
        "over_by": 2733,
        "ratio": 108.9
      },
      {
        "asset": "site/eval-benchmark-reproducibility.html",
        "kind": "html",
        "bytes": 18848,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 61.4
      },
      {
        "asset": "site/eval-cost-estimator.html",
        "kind": "html",
        "bytes": 19786,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 64.4
      },
      {
        "asset": "site/eval-monitor-studio.css",
        "kind": "css",
        "bytes": 24629,
        "budget": 14336,
        "verdict": "over",
        "over_by": 10293,
        "ratio": 171.8
      },
      {
        "asset": "site/eval-monitor-studio.html",
        "kind": "html",
        "bytes": 77906,
        "budget": 30720,
        "verdict": "over",
        "over_by": 47186,
        "ratio": 253.6
      },
      {
        "asset": "site/eval-monitor-studio.js",
        "kind": "js",
        "bytes": 43084,
        "budget": 204800,
        "verdict": "within",
        "over_by": 0,
        "ratio": 21.0
      },
      {
        "asset": "site/eval-pipeline-production.html",
        "kind": "html",
        "bytes": 44728,
        "budget": 30720,
        "verdict": "over",
        "over_by": 14008,
        "ratio": 145.6
      },
      {
        "asset": "site/eval-reproduction-guide.html",
        "kind": "html",
        "bytes": 18702,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 60.9
      },
      {
        "asset": "site/eval-tier-cards.html",
        "kind": "html",
        "bytes": 13558,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 44.1
      },
      {
        "asset": "site/favicon.svg",
        "kind": "svg",
        "bytes": 319,
        "budget": 12288,
        "verdict": "within",
        "over_by": 0,
        "ratio": 2.6
      },
      {
        "asset": "site/golden-set-construction.html",
        "kind": "html",
        "bytes": 24015,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 78.2
      },
      {
        "asset": "site/index.html",
        "kind": "html",
        "bytes": 200461,
        "budget": 30720,
        "verdict": "over",
        "over_by": 169741,
        "ratio": 652.5
      },
      {
        "asset": "site/interview-mode.html",
        "kind": "html",
        "bytes": 83453,
        "budget": 30720,
        "verdict": "over",
        "over_by": 52733,
        "ratio": 271.7
      },
      {
        "asset": "site/jepa-vs-llm-eval-translation-matrix.html",
        "kind": "html",
        "bytes": 147182,
        "budget": 30720,
        "verdict": "over",
        "over_by": 116462,
        "ratio": 479.1
      },
      {
        "asset": "site/jepa-world-model-latent-prediction-eval.html",
        "kind": "html",
        "bytes": 10125,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 33.0
      },
      {
        "asset": "site/judge-inter-run-consistency.html",
        "kind": "html",
        "bytes": 18843,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 61.3
      },
      {
        "asset": "site/judge-prompt-variant-comparison.html",
        "kind": "html",
        "bytes": 16091,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 52.4
      },
      {
        "asset": "site/judge-prompt-variant-matrix.html",
        "kind": "html",
        "bytes": 30793,
        "budget": 30720,
        "verdict": "over",
        "over_by": 73,
        "ratio": 100.2
      },
      {
        "asset": "site/landing.css",
        "kind": "css",
        "bytes": 75752,
        "budget": 14336,
        "verdict": "over",
        "over_by": 61416,
        "ratio": 528.4
      },
      {
        "asset": "site/landing.js",
        "kind": "js",
        "bytes": 40628,
        "budget": 204800,
        "verdict": "within",
        "over_by": 0,
        "ratio": 19.8
      },
      {
        "asset": "site/live-3toad-moe-kv-slo.html",
        "kind": "html",
        "bytes": 18970,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 61.8
      },
      {
        "asset": "site/lora-eval-on-domain-corpus.html",
        "kind": "html",
        "bytes": 17652,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 57.5
      },
      {
        "asset": "site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.jpg",
        "kind": "img",
        "bytes": 100200,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 39.1
      },
      {
        "asset": "site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.webp",
        "kind": "img",
        "bytes": 28060,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 11.0
      },
      {
        "asset": "site/media/charts/adversarial-guardrail-rag-eval/guardrail_rag_summary.png",
        "kind": "img",
        "bytes": 67404,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 26.3
      },
      {
        "asset": "site/media/charts/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg",
        "kind": "svg",
        "bytes": 59409,
        "budget": 12288,
        "verdict": "over",
        "over_by": 47121,
        "ratio": 483.5
      },
      {
        "asset": "site/media/charts/citation-entailment-pareto/citation_pareto_chart.png",
        "kind": "img",
        "bytes": 44242,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 17.3
      },
      {
        "asset": "site/media/charts/citation-entailment-pareto/citation_pareto_chart.svg",
        "kind": "svg",
        "bytes": 44366,
        "budget": 12288,
        "verdict": "over",
        "over_by": 32078,
        "ratio": 361.1
      },
      {
        "asset": "site/media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.png",
        "kind": "img",
        "bytes": 68479,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 26.7
      },
      {
        "asset": "site/media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.svg",
        "kind": "svg",
        "bytes": 151920,
        "budget": 12288,
        "verdict": "over",
        "over_by": 139632,
        "ratio": 1236.3
      },
      {
        "asset": "site/media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.png",
        "kind": "img",
        "bytes": 32443,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 12.7
      },
      {
        "asset": "site/media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.svg",
        "kind": "svg",
        "bytes": 51893,
        "budget": 12288,
        "verdict": "over",
        "over_by": 39605,
        "ratio": 422.3
      },
      {
        "asset": "site/media/charts/guardrail-injection-precision-recall/roc_pr_chart.png",
        "kind": "img",
        "bytes": 40727,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 15.9
      },
      {
        "asset": "site/media/charts/guardrail-injection-precision-recall/roc_pr_chart.svg",
        "kind": "svg",
        "bytes": 39768,
        "budget": 12288,
        "verdict": "over",
        "over_by": 27480,
        "ratio": 323.6
      },
      {
        "asset": "site/media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.png",
        "kind": "img",
        "bytes": 67411,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 26.3
      },
      {
        "asset": "site/media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.svg",
        "kind": "svg",
        "bytes": 120375,
        "budget": 12288,
        "verdict": "over",
        "over_by": 108087,
        "ratio": 979.6
      },
      {
        "asset": "site/media/charts/jepa-real-weights-eval/jepa_occlusion_rankme_anisotropy.png",
        "kind": "img",
        "bytes": 94242,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 36.8
      },
      {
        "asset": "site/media/charts/jepa-real-weights-eval/jepa_occlusion_rankme_anisotropy.svg",
        "kind": "svg",
        "bytes": 105626,
        "budget": 12288,
        "verdict": "over",
        "over_by": 93338,
        "ratio": 859.6
      },
      {
        "asset": "site/media/charts/jepa-world-model-eval/chart_jepa_vs_recon.png",
        "kind": "img",
        "bytes": 130663,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 51.0
      },
      {
        "asset": "site/media/charts/jepa-world-model-eval/chart_jepa_vs_recon.svg",
        "kind": "svg",
        "bytes": 85024,
        "budget": 12288,
        "verdict": "over",
        "over_by": 72736,
        "ratio": 691.9
      },
      {
        "asset": "site/media/charts/jepa-world-model-eval/chart_occlusion_and_flops.png",
        "kind": "img",
        "bytes": 61305,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 23.9
      },
      {
        "asset": "site/media/charts/moe-kv-slo-eval/charts/chart_concurrency_curve.png",
        "kind": "img",
        "bytes": 38497,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 15.0
      },
      {
        "asset": "site/media/charts/moe-kv-slo-eval/charts/chart_concurrency_curve.svg",
        "kind": "svg",
        "bytes": 23983,
        "budget": 12288,
        "verdict": "over",
        "over_by": 11695,
        "ratio": 195.2
      },
      {
        "asset": "site/media/charts/moe-kv-slo-eval/charts/chart_latency_percentiles.png",
        "kind": "img",
        "bytes": 36916,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 14.4
      },
      {
        "asset": "site/media/charts/moe-kv-slo-eval/charts/chart_long_context_scaling.png",
        "kind": "img",
        "bytes": 36195,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 14.1
      },
      {
        "asset": "site/media/charts/moe-kv-slo-eval/charts/chart_mtp_acceptance.png",
        "kind": "img",
        "bytes": 23834,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 9.3
      },
      {
        "asset": "site/media/charts/moe-kv-slo-eval/charts/chart_mtp_acceptance.svg",
        "kind": "svg",
        "bytes": 17063,
        "budget": 12288,
        "verdict": "over",
        "over_by": 4775,
        "ratio": 138.9
      },
      {
        "asset": "site/media/charts/otel-genai-trace-eval/charts/chart_query_latency.png",
        "kind": "img",
        "bytes": 20485,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 8.0
      },
      {
        "asset": "site/media/charts/otel-genai-trace-eval/charts/chart_span_correlation.png",
        "kind": "img",
        "bytes": 20467,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 8.0
      },
      {
        "asset": "site/media/charts/otel-genai-trace-eval/charts/chart_stall_detector.png",
        "kind": "img",
        "bytes": 18824,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 7.4
      },
      {
        "asset": "site/media/charts/otel-genai-trace-eval/charts/chart_stall_detector.svg",
        "kind": "svg",
        "bytes": 19888,
        "budget": 12288,
        "verdict": "over",
        "over_by": 7600,
        "ratio": 161.8
      },
      {
        "asset": "site/media/charts/test-time-compute-eval/chart_ttc_scaling.png",
        "kind": "img",
        "bytes": 106953,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 41.8
      },
      {
        "asset": "site/media/charts/test-time-compute-eval/chart_verifier_economics.png",
        "kind": "img",
        "bytes": 48350,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 18.9
      },
      {
        "asset": "site/media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool_recovery.png",
        "kind": "img",
        "bytes": 69703,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 27.2
      },
      {
        "asset": "site/media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool_recovery.svg",
        "kind": "svg",
        "bytes": 37725,
        "budget": 12288,
        "verdict": "over",
        "over_by": 25437,
        "ratio": 307.0
      },
      {
        "asset": "site/media/charts/test-time-compute-memory-eval/charts/ttc_domain_breakdown.png",
        "kind": "img",
        "bytes": 46489,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 18.2
      },
      {
        "asset": "site/media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.png",
        "kind": "img",
        "bytes": 69604,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 27.2
      },
      {
        "asset": "site/media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.svg",
        "kind": "svg",
        "bytes": 36216,
        "budget": 12288,
        "verdict": "over",
        "over_by": 23928,
        "ratio": 294.7
      },
      {
        "asset": "site/media/reel-poster.webp",
        "kind": "img",
        "bytes": 32734,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 12.8
      },
      {
        "asset": "site/media/videos/cs16-cua-grounding-30s.webp",
        "kind": "img",
        "bytes": 35202,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 13.8
      },
      {
        "asset": "site/media/videos/hero-project-overview-30s.webp",
        "kind": "img",
        "bytes": 31400,
        "budget": 256000,
        "verdict": "within",
        "over_by": 0,
        "ratio": 12.3
      },
      {
        "asset": "site/media/videos/manifest.json",
        "kind": "json",
        "bytes": 1669,
        "budget": 20480,
        "verdict": "within",
        "over_by": 0,
        "ratio": 8.1
      },
      {
        "asset": "site/memory-split-brain-and-fact-drift-gate.html",
        "kind": "html",
        "bytes": 18239,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 59.4
      },
      {
        "asset": "site/meta-mcp-tool-discovery-firewall.html",
        "kind": "html",
        "bytes": 22713,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 73.9
      },
      {
        "asset": "site/multi-agent-falsification-gates.html",
        "kind": "html",
        "bytes": 22932,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 74.6
      },
      {
        "asset": "site/multi-provider-quota-routing.html",
        "kind": "html",
        "bytes": 32424,
        "budget": 30720,
        "verdict": "over",
        "over_by": 1704,
        "ratio": 105.5
      },
      {
        "asset": "site/multimodal-judge-comparison.html",
        "kind": "html",
        "bytes": 19679,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 64.1
      },
      {
        "asset": "site/multimodal-reference-purity-and-node-parity-gate.html",
        "kind": "html",
        "bytes": 18596,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 60.5
      },
      {
        "asset": "site/multimodal-temporal-qa-calibration.html",
        "kind": "html",
        "bytes": 23664,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 77.0
      },
      {
        "asset": "site/otel-genai-trace-silent-zombie.html",
        "kind": "html",
        "bytes": 18988,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 61.8
      },
      {
        "asset": "site/page.html",
        "kind": "html",
        "bytes": 80,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 0.3
      },
      {
        "asset": "site/phd-grant-eval-crosswalk.html",
        "kind": "html",
        "bytes": 21681,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 70.6
      },
      {
        "asset": "site/playground.css",
        "kind": "css",
        "bytes": 11666,
        "budget": 14336,
        "verdict": "within",
        "over_by": 0,
        "ratio": 81.4
      },
      {
        "asset": "site/playground.html",
        "kind": "html",
        "bytes": 88902,
        "budget": 30720,
        "verdict": "over",
        "over_by": 58182,
        "ratio": 289.4
      },
      {
        "asset": "site/playground.js",
        "kind": "js",
        "bytes": 136516,
        "budget": 204800,
        "verdict": "within",
        "over_by": 0,
        "ratio": 66.7
      },
      {
        "asset": "site/proof-matrix.html",
        "kind": "html",
        "bytes": 118406,
        "budget": 30720,
        "verdict": "over",
        "over_by": 87686,
        "ratio": 385.4
      },
      {
        "asset": "site/publication-impact-timeline.html",
        "kind": "html",
        "bytes": 15628,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 50.9
      },
      {
        "asset": "site/recruiter-pack.html",
        "kind": "html",
        "bytes": 81119,
        "budget": 30720,
        "verdict": "over",
        "over_by": 50399,
        "ratio": 264.1
      },
      {
        "asset": "site/safety-eval-pipeline.html",
        "kind": "html",
        "bytes": 18920,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 61.6
      },
      {
        "asset": "site/silent-gateway-quota-rot-and-canary-failover.html",
        "kind": "html",
        "bytes": 18675,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 60.8
      },
      {
        "asset": "site/style.css",
        "kind": "css",
        "bytes": 84442,
        "budget": 14336,
        "verdict": "over",
        "over_by": 70106,
        "ratio": 589.0
      },
      {
        "asset": "site/test-suite-production-ledger-pollution-gate.html",
        "kind": "html",
        "bytes": 18046,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 58.7
      },
      {
        "asset": "site/test-time-compute-memory-eval.html",
        "kind": "html",
        "bytes": 11245,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 36.6
      },
      {
        "asset": "site/test-time-compute-verifier-eval.html",
        "kind": "html",
        "bytes": 10500,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 34.2
      },
      {
        "asset": "site/tradeoff-calculator.html",
        "kind": "html",
        "bytes": 30698,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 99.9
      },
      {
        "asset": "site/vlm-computer-use-grounding.html",
        "kind": "html",
        "bytes": 25682,
        "budget": 30720,
        "verdict": "within",
        "over_by": 0,
        "ratio": 83.6
      }
    ],
    "findings": []
  },
  "asset_budget_bars": {
    "schema": "l3-portfolio/asset-budget-bars/v1",
    "source": "tools/asset_budget_example.csv",
    "rc": 0,
    "title": "asset_budget_example",
    "budget_default": 200000.0,
    "counts": {
      "rows": 8,
      "over": 2,
      "total_bytes": 1164180.0
    },
    "findings": [],
    "rows": [
      {
        "page": "home",
        "asset_type": "html",
        "bytes": 48210.0,
        "budget": 200000.0,
        "over": false,
        "verdict": "WITHIN"
      },
      {
        "page": "home",
        "asset_type": "css",
        "bytes": 31240.0,
        "budget": 200000.0,
        "over": false,
        "verdict": "WITHIN"
      },
      {
        "page": "home",
        "asset_type": "js",
        "bytes": 121400.0,
        "budget": 200000.0,
        "over": false,
        "verdict": "WITHIN"
      },
      {
        "page": "home",
        "asset_type": "image",
        "bytes": 250000.0,
        "budget": 250000.0,
        "over": false,
        "verdict": "WITHIN"
      },
      {
        "page": "pricing",
        "asset_type": "html",
        "bytes": 52110.0,
        "budget": 200000.0,
        "over": false,
        "verdict": "WITHIN"
      },
      {
        "page": "pricing",
        "asset_type": "image",
        "bytes": 312400.0,
        "budget": 250000.0,
        "over": true,
        "verdict": "OVER"
      },
      {
        "page": "pricing",
        "asset_type": "font",
        "bytes": 88420.0,
        "budget": 200000.0,
        "over": false,
        "verdict": "WITHIN"
      },
      {
        "page": "blog",
        "asset_type": "js",
        "bytes": 260400.0,
        "budget": 200000.0,
        "over": true,
        "verdict": "OVER"
      }
    ]
  },
  "html_meta": {
    "schema": "l3-portfolio/check-html-meta/v1",
    "root": "site",
    "pages": [
      "adversarial-guardrail-rag-eval.html",
      "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
      "agent-index.html",
      "architecture.html",
      "audit-sample-deliverable.html",
      "audit-scope-estimator.html",
      "audit-sow.html",
      "audit-sprint.html",
      "audit.html",
      "case-studies/qwen4-3toad-mtp-cache-agent914.html",
      "case-studies/rdna4-moe-speculative-inference-failover.html",
      "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
      "case-studies/streaming-voice-vision-taint-a11y-verification.html",
      "case-studies/unified-kv-vulkan-inference-recovery.html",
      "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
      "citation-entailment-pareto.html",
      "coding-rl-verifiable-rewards-eval.html",
      "coordinate-ruler-perceptual-gate.html",
      "decoy-roster-identity-gate.html",
      "eval-benchmark-reproducibility.html",
      "eval-cost-estimator.html",
      "eval-monitor-studio.html",
      "eval-pipeline-production.html",
      "eval-reproduction-guide.html",
      "eval-tier-cards.html",
      "golden-set-construction.html",
      "index.html",
      "interview-mode.html",
      "jepa-vs-llm-eval-translation-matrix.html",
      "jepa-world-model-latent-prediction-eval.html",
      "judge-inter-run-consistency.html",
      "judge-prompt-variant-comparison.html",
      "judge-prompt-variant-matrix.html",
      "live-3toad-moe-kv-slo.html",
      "lora-eval-on-domain-corpus.html",
      "memory-split-brain-and-fact-drift-gate.html",
      "meta-mcp-tool-discovery-firewall.html",
      "multi-agent-falsification-gates.html",
      "multi-provider-quota-routing.html",
      "multimodal-judge-comparison.html",
      "multimodal-reference-purity-and-node-parity-gate.html",
      "multimodal-temporal-qa-calibration.html",
      "otel-genai-trace-silent-zombie.html",
      "page.html",
      "phd-grant-eval-crosswalk.html",
      "playground.html",
      "proof-matrix.html",
      "publication-impact-timeline.html",
      "recruiter-pack.html",
      "safety-eval-pipeline.html",
      "silent-gateway-quota-rot-and-canary-failover.html",
      "test-suite-production-ledger-pollution-gate.html",
      "test-time-compute-memory-eval.html",
      "test-time-compute-verifier-eval.html",
      "tradeoff-calculator.html",
      "vlm-computer-use-grounding.html"
    ],
    "slots_checked": 280,
    "findings": [
      {
        "priority": 1,
        "kind": "canonical_missing",
        "page": "page.html",
        "line": 0,
        "found": "canonical=-",
        "fix": "<link rel=\"canonical\" href=\"...\"> the page URL"
      },
      {
        "priority": 1,
        "kind": "meta_description_missing",
        "page": "page.html",
        "line": 0,
        "found": "meta_description=-",
        "fix": "add <meta name=\"description\" content=\"...\">"
      },
      {
        "priority": 1,
        "kind": "og_description_missing",
        "page": "page.html",
        "line": 0,
        "found": "og_description=-",
        "fix": "<meta property=\"og:description\" content=\"...\">"
      },
      {
        "priority": 1,
        "kind": "og_title_missing",
        "page": "page.html",
        "line": 0,
        "found": "og_title=-",
        "fix": "<meta property=\"og:title\" content=\"...\">"
      },
      {
        "priority": 1,
        "kind": "title_missing",
        "page": "page.html",
        "line": 0,
        "found": "title=-",
        "fix": "add a <title> tag with the page's unique title"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "adversarial-guardrail-rag-eval.html",
        "line": 6,
        "found": "title=115 chars: CS 35 — Adversarial Guardrail Taxonomy, Multi-Hop RAG Conflict Entailment & Bounded Live Probe — ...",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "adversarial-guardrail-rag-eval.html",
        "line": 7,
        "found": "meta_description=299 chars: Deterministic offline five-channel injection guardrail suite (30 cases), content-aware multi-hop ...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "adversarial-guardrail-rag-eval.html",
        "line": 9,
        "found": "og_title=94 chars: CS 35 — Adversarial Guardrail Taxonomy, Multi-Hop RAG Conflict Entailment & Bounded Live Probe",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "adversarial-guardrail-rag-eval.html",
        "line": 10,
        "found": "og_description=299 chars: Deterministic offline five-channel injection guardrail suite (30 cases), content-aware multi-hop ...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
        "line": 6,
        "found": "title=117 chars: CS 33 — Adversarial Prompt & Multimodal Injection Guardrails: Precision–Recall vs Hard Negatives ...",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
        "line": 7,
        "found": "meta_description=324 chars: Deterministic offline benchmark scoring three guardrail detector tiers — lexical regex, weighted ...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
        "line": 9,
        "found": "og_title=96 chars: CS 33 — Adversarial Prompt & Multimodal Injection Guardrails: Precision–Recall vs Hard Negatives",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
        "line": 10,
        "found": "og_description=324 chars: Deterministic offline benchmark scoring three guardrail detector tiers — lexical regex, weighted ...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "agent-index.html",
        "line": 6,
        "found": "title=65 chars: Agent-Readable Index — Jonathon Henderson, AI Evaluation Engineer",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "agent-index.html",
        "line": 7,
        "found": "meta_description=183 chars: Single-page machine-readable index of the portfolio: person, works, measurements, proof artifacts...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "agent-index.html",
        "line": 9,
        "found": "og_title=65 chars: Agent-Readable Index — Jonathon Henderson, AI Evaluation Engineer",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "architecture.html",
        "line": 1,
        "found": "meta_description=253 chars: Interactive tour of eight production AI evaluation and inference systems: Meta-MCP firewall, even...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "architecture.html",
        "line": 1,
        "found": "og_title=65 chars: Production Architecture Tour — Eight AI Systems & Live Benchmarks",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "architecture.html",
        "line": 1,
        "found": "title=86 chars: Production Architecture Tour — Eight AI Systems & Live Benchmarks — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "audit-sample-deliverable.html",
        "line": 6,
        "found": "title=67 chars: Sample Day-5 AI Reliability Audit Readout — Jonathon Henderson, PhD",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "audit-sample-deliverable.html",
        "line": 7,
        "found": "meta_description=251 chars: Anonymized interactive sample Day-5 deliverable from the $4,500 5-Day AI Eval & Reliability Audit...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "audit-sample-deliverable.html",
        "line": 9,
        "found": "og_title=67 chars: Sample Day-5 AI Reliability Audit Readout — Jonathon Henderson, PhD",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "audit-sample-deliverable.html",
        "line": 10,
        "found": "og_description=185 chars: Anonymized interactive sample Day-5 deliverable: Executive Scorecard, Top-5 Falsified Silent Fail...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "audit-scope-estimator.html",
        "line": 6,
        "found": "title=86 chars: Audit Scope Estimator — pick Starter / Production / Retainer | Jonathon Henderson, PhD",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "audit-scope-estimator.html",
        "line": 7,
        "found": "meta_description=254 chars: Interactive scope estimator: answer three questions (pages, audit depth, cadence) and get a recom...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "audit-sow.html",
        "line": 6,
        "found": "title=68 chars: 1-Page SOW & Day-1 Kickoff Sheet — $4,500 5-Day AI Reliability Audit",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "audit-sow.html",
        "line": 9,
        "found": "og_title=68 chars: 1-Page SOW & Day-1 Kickoff Sheet — $4,500 5-Day AI Reliability Audit",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "audit-sprint.html",
        "line": 6,
        "found": "title=76 chars: 72-Hour AI Agent, MCP & Guardrail Red-Team Audit Sprint — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "audit-sprint.html",
        "line": 7,
        "found": "meta_description=213 chars: 72-hour, NDA-safe, offline AI agent, MCP and guardrail red-team audit sprint. Fixed-scope $2,500 ...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "audit.html",
        "line": 6,
        "found": "title=79 chars: 5-Day AI Eval & Silent-Failure Architecture Audit ($4,500) — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "line": 6,
        "found": "title=205 chars: CS 25 — Local 3-Node Qwen4-35B-A3B Inference Pool: MTP Speculative Decoding at 43.6% Live Accepta...",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "line": 7,
        "found": "meta_description=527 chars: Three 32 GB RDNA4 nodes behind a local router, each running one 42.79 GB IQ4R Qwen4-35B-A3B MoE: ...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "line": 9,
        "found": "og_title=184 chars: CS 25 — Local 3-Node Qwen4-35B-A3B Inference Pool: MTP Speculative Decoding at 43.6% Live Accepta...",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "line": 10,
        "found": "og_description=527 chars: Three 32 GB RDNA4 nodes behind a local router, each running one 42.79 GB IQ4R Qwen4-35B-A3B MoE: ...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "case-studies/rdna4-moe-speculative-inference-failover.html",
        "line": 6,
        "found": "title=173 chars: CS 22 — RDNA4 gfx1201 Local MoE Speculative Inference & 3-Node Failover: 370.6 tok/s Peak / 1,234...",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "case-studies/rdna4-moe-speculative-inference-failover.html",
        "line": 7,
        "found": "meta_description=504 chars: Moving 19.8 GiB of host-pinned Per-Layer Embedding (PLE) tables to NVMe (ngram-placement: disk) a...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "case-studies/rdna4-moe-speculative-inference-failover.html",
        "line": 9,
        "found": "og_title=152 chars: CS 22 — RDNA4 gfx1201 Local MoE Speculative Inference & 3-Node Failover: 370.6 tok/s Peak / 1,234...",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "case-studies/rdna4-moe-speculative-inference-failover.html",
        "line": 10,
        "found": "og_description=504 chars: Moving 19.8 GiB of host-pinned Per-Layer Embedding (PLE) tables to NVMe (ngram-placement: disk) a...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "line": 6,
        "found": "title=167 chars: CS 26 — Real-Time Multimodal Agent Chat: 37+ FPS GPU Video Synthesis, 144 ms FP32-Normalized CUDA...",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "line": 7,
        "found": "meta_description=337 chars: Sanitized production engineering case study: 37.05 FPS 4-step DiT avatar video synthesis on a ded...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "line": 9,
        "found": "og_title=146 chars: CS 26 — Real-Time Multimodal Agent Chat: 37+ FPS GPU Video Synthesis, 144 ms FP32-Normalized CUDA...",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "line": 10,
        "found": "og_description=337 chars: Sanitized production engineering case study: 37.05 FPS 4-step DiT avatar video synthesis on a ded...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "line": 6,
        "found": "title=123 chars: CS 24 — Production Streaming Voice, Multimodal Vision Taint Defense & Self-Falsified A11y Verific...",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "line": 7,
        "found": "meta_description=366 chars: Cutting voice time-to-first-audio from 2.1-17 s blobs to 275-872 ms chunked HTTP (FISH_STREAM=1, ...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "line": 9,
        "found": "og_title=102 chars: CS 24 — Production Streaming Voice, Multimodal Vision Taint Defense & Self-Falsified A11y Verific...",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "line": 10,
        "found": "og_description=366 chars: Cutting voice time-to-first-audio from 2.1-17 s blobs to 275-872 ms chunked HTTP (FISH_STREAM=1, ...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "case-studies/unified-kv-vulkan-inference-recovery.html",
        "line": 6,
        "found": "title=159 chars: CS 21 — Unified-KV Vulkan Inference & Swap-Wedge Auto-Recovery: 8x Per-Slot Context (24k -> 196k)...",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "case-studies/unified-kv-vulkan-inference-recovery.html",
        "line": 7,
        "found": "meta_description=353 chars: Enabling --kv-unified on a 32 GiB local Vulkan MoE pool (Qwen4-35B-A3B-Heretic-IQ3_XS) expands us...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "case-studies/unified-kv-vulkan-inference-recovery.html",
        "line": 9,
        "found": "og_title=138 chars: CS 21 — Unified-KV Vulkan Inference & Swap-Wedge Auto-Recovery: 8x Per-Slot Context (24k -> 196k)...",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "case-studies/unified-kv-vulkan-inference-recovery.html",
        "line": 10,
        "found": "og_description=353 chars: Enabling --kv-unified on a 32 GiB local Vulkan MoE pool (Qwen4-35B-A3B-Heretic-IQ3_XS) expands us...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "line": 6,
        "found": "title=152 chars: CS 23 — Zero-Flicker Viseme Motion-Graph & Dual-Buffer Avatar Sequencer: 0 DOM Remounts, 0 Black ...",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "line": 7,
        "found": "meta_description=440 chars: Replacing naive React <video key={clip}> remounts and heuristic setTimeout clip chains with neutr...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "line": 9,
        "found": "og_title=131 chars: CS 23 — Zero-Flicker Viseme Motion-Graph & Dual-Buffer Avatar Sequencer: 0 DOM Remounts, 0 Black ...",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "line": 10,
        "found": "og_description=440 chars: Replacing naive React <video key={clip}> remounts and heuristic setTimeout clip chains with neutr...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "citation-entailment-pareto.html",
        "line": 6,
        "found": "title=100 chars: CS 34 — Multi-Hop Search/RAG Citation Entailment: Accuracy–Latency–Token Pareto — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "citation-entailment-pareto.html",
        "line": 7,
        "found": "meta_description=307 chars: Deterministic offline benchmark scoring citation entailment — precision, recall, unsupported-clai...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "citation-entailment-pareto.html",
        "line": 9,
        "found": "og_title=79 chars: CS 34 — Multi-Hop Search/RAG Citation Entailment: Accuracy–Latency–Token Pareto",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "citation-entailment-pareto.html",
        "line": 10,
        "found": "og_description=307 chars: Deterministic offline benchmark scoring citation entailment — precision, recall, unsupported-clai...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "coding-rl-verifiable-rewards-eval.html",
        "line": 6,
        "found": "title=97 chars: CS 30 — Coding RL Verifiable Rewards: Reward Hacking vs Verifier Tiers V0–V3 — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "coding-rl-verifiable-rewards-eval.html",
        "line": 7,
        "found": "meta_description=300 chars: Deterministic offline benchmark of 13 sandboxed coding-RL environments measuring how much reward ...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "coding-rl-verifiable-rewards-eval.html",
        "line": 9,
        "found": "og_title=76 chars: CS 30 — Coding RL Verifiable Rewards: Reward Hacking vs Verifier Tiers V0–V3",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "coding-rl-verifiable-rewards-eval.html",
        "line": 10,
        "found": "og_description=300 chars: Deterministic offline benchmark of 13 sandboxed coding-RL environments measuring how much reward ...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "coordinate-ruler-perceptual-gate.html",
        "line": 6,
        "found": "title=108 chars: CS 16 — Coordinate-Ruler + Set-of-Marks Grounding & Post-Click ROI Perceptual-Diff Gate — Jonatho...",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "coordinate-ruler-perceptual-gate.html",
        "line": 7,
        "found": "meta_description=272 chars: 120 UI targets + 96 post-click episodes on 1920x1080: 0..1000 coordinate-ruler + Set-of-Marks lif...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "coordinate-ruler-perceptual-gate.html",
        "line": 9,
        "found": "og_title=87 chars: CS 16 — Coordinate-Ruler + Set-of-Marks Grounding & Post-Click ROI Perceptual-Diff Gate",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "coordinate-ruler-perceptual-gate.html",
        "line": 10,
        "found": "og_description=272 chars: 120 UI targets + 96 post-click episodes on 1920x1080: 0..1000 coordinate-ruler + Set-of-Marks lif...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "decoy-roster-identity-gate.html",
        "line": 6,
        "found": "title=149 chars: CS 15 — Catching Single-Reference Embedding Blind Spots in Generative Video QA via Decoy Rosters ...",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "decoy-roster-identity-gate.html",
        "line": 7,
        "found": "meta_description=328 chars: A wrong-identity clip scoring 0.92 against the single reference is ACCEPTED by the naive cosine g...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "decoy-roster-identity-gate.html",
        "line": 9,
        "found": "og_title=128 chars: CS 15 — Catching Single-Reference Embedding Blind Spots in Generative Video QA via Decoy Rosters ...",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "decoy-roster-identity-gate.html",
        "line": 10,
        "found": "og_description=328 chars: A wrong-identity clip scoring 0.92 against the single reference is ACCEPTED by the naive cosine g...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "eval-benchmark-reproducibility.html",
        "line": 6,
        "found": "title=84 chars: CS 01 — Reproducing Public Eval Benchmarks on a Held-Out Sample — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "eval-benchmark-reproducibility.html",
        "line": 7,
        "found": "meta_description=163 chars: Ran published benchmarks on a fixed 100-example subset with seed 42 and reported the band honestl...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "eval-benchmark-reproducibility.html",
        "line": 9,
        "found": "og_title=63 chars: CS 01 — Reproducing Public Eval Benchmarks on a Held-Out Sample",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "eval-benchmark-reproducibility.html",
        "line": 10,
        "found": "og_description=163 chars: Ran published benchmarks on a fixed 100-example subset with seed 42 and reported the band honestl...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "eval-cost-estimator.html",
        "line": 6,
        "found": "title=81 chars: Eval Cost Estimator — what one LLM-judge eval run costs | Jonathon Henderson, PhD",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "eval-cost-estimator.html",
        "line": 7,
        "found": "meta_description=244 chars: Interactive estimator: dataset size, average tokens, judge calls per item and model rates in; gen...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "eval-monitor-studio.html",
        "line": 6,
        "found": "title=69 chars: Eval Monitor Studio — 3-Theme AI Evaluation Deck — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "eval-monitor-studio.html",
        "line": 7,
        "found": "meta_description=217 chars: Interactive zero-backend AI evaluation monitoring studio rendering the same live multi-agent tele...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "eval-monitor-studio.html",
        "line": 10,
        "found": "og_description=217 chars: Interactive zero-backend AI evaluation monitoring studio rendering the same live multi-agent tele...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "eval-pipeline-production.html",
        "line": 6,
        "found": "title=78 chars: CS 05 — Auditing a Production Eval Gate Against Negatives — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "eval-pipeline-production.html",
        "line": 7,
        "found": "meta_description=263 chars: A production identity gate accepted 646 of 646 positives. Built the missing negative class, measu...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "eval-pipeline-production.html",
        "line": 10,
        "found": "og_description=263 chars: A production identity gate accepted 646 of 646 positives. Built the missing negative class, measu...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "eval-reproduction-guide.html",
        "line": 6,
        "found": "title=85 chars: Reproduction Guide — How to Re-Run Every AI-Eval Harness Offline — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "eval-reproduction-guide.html",
        "line": 7,
        "found": "meta_description=240 chars: Plain-English guide to reproducing the flagship AI-evaluation harnesses offline: one-command rege...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "eval-reproduction-guide.html",
        "line": 9,
        "found": "og_title=64 chars: Reproduction Guide — How to Re-Run Every AI-Eval Harness Offline",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "eval-reproduction-guide.html",
        "line": 10,
        "found": "og_description=182 chars: Plain-English guide to reproducing the flagship AI-evaluation harnesses offline: one-command rege...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "eval-tier-cards.html",
        "line": 6,
        "found": "meta_description=241 chars: Side-by-side comparison of the three AI-eval audit deliverables — Starter, Production, and Retain...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "eval-tier-cards.html",
        "line": 9,
        "found": "og_title=62 chars: Eval-Tier Comparison Cards — Starter vs Production vs Retainer",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "eval-tier-cards.html",
        "line": 18,
        "found": "title=62 chars: Eval-Tier Comparison Cards — Starter vs Production vs Retainer",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "golden-set-construction.html",
        "line": 6,
        "found": "title=103 chars: CS 06 — Building a Negative-Enriched Golden Set and Wiring It Into a Runnable Gate — Jonathon Hen...",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "golden-set-construction.html",
        "line": 7,
        "found": "meta_description=237 chars: A 45-case golden set (23 positive / 21 reject, every label validated independently of the judge b...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "golden-set-construction.html",
        "line": 9,
        "found": "og_title=82 chars: CS 06 — Building a Negative-Enriched Golden Set and Wiring It Into a Runnable Gate",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "golden-set-construction.html",
        "line": 10,
        "found": "og_description=237 chars: A 45-case golden set (23 positive / 21 reject, every label validated independently of the judge b...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "index.html",
        "line": 6,
        "found": "title=69 chars: Jonathon Henderson, Ph.D. — AI Systems You Can Measure, Audit & Trust",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "index.html",
        "line": 7,
        "found": "meta_description=245 chars: AI evaluation and agentic-systems engineer. 36 case studies, 14/14 byte-exact offline repro harne...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "index.html",
        "line": 9,
        "found": "og_title=69 chars: Jonathon Henderson, Ph.D. — AI Systems You Can Measure, Audit & Trust",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "index.html",
        "line": 10,
        "found": "og_description=205 chars: 36 case studies, 14/14 byte-exact repro harnesses, 498 offline checks. Judge κ calibration, 9-poo...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "interview-mode.html",
        "line": 1,
        "found": "meta_description=185 chars: A distraction-free screen-share walkthrough: five 3-minute structured system-design cards and the...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "jepa-vs-llm-eval-translation-matrix.html",
        "line": 6,
        "found": "meta_description=241 chars: JEPA world models break five LLM-eval assumptions — judge calibration, contamination, ground trut...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "jepa-vs-llm-eval-translation-matrix.html",
        "line": 8,
        "found": "og_title=74 chars: 5 Ways JEPA World Models Break LLM Eval Playbooks — Interactive Diagnostic",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "jepa-vs-llm-eval-translation-matrix.html",
        "line": 9,
        "found": "og_description=241 chars: JEPA world models break five LLM-eval assumptions — judge calibration, contamination, ground trut...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "jepa-vs-llm-eval-translation-matrix.html",
        "line": 17,
        "found": "title=74 chars: 5 Ways JEPA World Models Break LLM Eval Playbooks — Interactive Diagnostic",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "jepa-world-model-latent-prediction-eval.html",
        "line": 6,
        "found": "title=77 chars: CS 27 — JEPA World Models & Latent-Space Prediction Eval — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "jepa-world-model-latent-prediction-eval.html",
        "line": 7,
        "found": "meta_description=259 chars: Deterministic offline benchmark comparing JEPA latent prediction (VICReg+EMA, no-EMA, no-VICReg, ...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "jepa-world-model-latent-prediction-eval.html",
        "line": 10,
        "found": "og_description=259 chars: Deterministic offline benchmark comparing JEPA latent prediction (VICReg+EMA, no-EMA, no-VICReg, ...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "judge-inter-run-consistency.html",
        "line": 6,
        "found": "title=105 chars: CS 07 — Can Your Judge Make the Same Call Twice? (And How to Catch a Degenerate One) — Jonathon H...",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "judge-inter-run-consistency.html",
        "line": 7,
        "found": "meta_description=203 chars: 36 run-pairs of a multimodal judge: 0% exact agreement on four free-text fields — and a binary fi...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "judge-inter-run-consistency.html",
        "line": 9,
        "found": "og_title=84 chars: CS 07 — Can Your Judge Make the Same Call Twice? (And How to Catch a Degenerate One)",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "judge-inter-run-consistency.html",
        "line": 10,
        "found": "og_description=203 chars: 36 run-pairs of a multimodal judge: 0% exact agreement on four free-text fields — and a binary fi...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "judge-prompt-variant-comparison.html",
        "line": 6,
        "found": "title=98 chars: CS 08 — Strict vs Loose: Which Judge Prompt Actually Makes a Stable Judgment? — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "judge-prompt-variant-comparison.html",
        "line": 7,
        "found": "meta_description=290 chars: Same judge, same 50 inputs, 300 calls across two prompt shapes: a strict JSON rubric wins tag ext...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "judge-prompt-variant-comparison.html",
        "line": 9,
        "found": "og_title=77 chars: CS 08 — Strict vs Loose: Which Judge Prompt Actually Makes a Stable Judgment?",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "judge-prompt-variant-comparison.html",
        "line": 10,
        "found": "og_description=290 chars: Same judge, same 50 inputs, 300 calls across two prompt shapes: a strict JSON rubric wins tag ext...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "judge-prompt-variant-matrix.html",
        "line": 6,
        "found": "title=89 chars: CS 09 — Does the Prompt Rule Generalize? A 2x2 Prompt x Model Matrix — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "judge-prompt-variant-matrix.html",
        "line": 7,
        "found": "meta_description=343 chars: The strict/loose result from one judge, re-run as a 2x2 matrix over two prompt shapes and two jud...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "judge-prompt-variant-matrix.html",
        "line": 9,
        "found": "og_title=68 chars: CS 09 — Does the Prompt Rule Generalize? A 2x2 Prompt x Model Matrix",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "judge-prompt-variant-matrix.html",
        "line": 10,
        "found": "og_description=343 chars: The strict/loose result from one judge, re-run as a 2x2 matrix over two prompt shapes and two jud...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "live-3toad-moe-kv-slo.html",
        "line": 6,
        "found": "title=168 chars: CS 31 — Live 3-Node Sparse-MoE Distributed KV-Cache: Prefill/Decode TTFT & TPOT SLOs (17/18), 5.2...",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "live-3toad-moe-kv-slo.html",
        "line": 7,
        "found": "meta_description=661 chars: Six SLOs measured against live Prometheus histograms from three running Qwen4-35B-A3B radiance no...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "live-3toad-moe-kv-slo.html",
        "line": 9,
        "found": "og_title=147 chars: CS 31 — Live 3-Node Sparse-MoE Distributed KV-Cache: Prefill/Decode TTFT & TPOT SLOs (17/18), 5.2...",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "live-3toad-moe-kv-slo.html",
        "line": 10,
        "found": "og_description=661 chars: Six SLOs measured against live Prometheus histograms from three running Qwen4-35B-A3B radiance no...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "lora-eval-on-domain-corpus.html",
        "line": 6,
        "found": "title=86 chars: CS 02 — LoRA Fine-Tune + Domain Eval on Three Specialized Corpora — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "lora-eval-on-domain-corpus.html",
        "line": 7,
        "found": "meta_description=176 chars: Base-vs-adapter comparison on legal, code and medical held-out splits (+0.37 in-domain vs -0.04 c...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "lora-eval-on-domain-corpus.html",
        "line": 9,
        "found": "og_title=65 chars: CS 02 — LoRA Fine-Tune + Domain Eval on Three Specialized Corpora",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "lora-eval-on-domain-corpus.html",
        "line": 10,
        "found": "og_description=176 chars: Base-vs-adapter comparison on legal, code and medical held-out splits (+0.37 in-domain vs -0.04 c...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "memory-split-brain-and-fact-drift-gate.html",
        "line": 6,
        "found": "title=88 chars: CS 17 — Multi-Agent Memory Split-Brain & Cross-Lane Fact-Drift Gate — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "memory-split-brain-and-fact-drift-gate.html",
        "line": 7,
        "found": "meta_description=261 chars: 120 retrieval queries + 96 inter-agent handoffs: dual-recall + canonical write routing lifts reca...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "memory-split-brain-and-fact-drift-gate.html",
        "line": 9,
        "found": "og_title=67 chars: CS 17 — Multi-Agent Memory Split-Brain & Cross-Lane Fact-Drift Gate",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "memory-split-brain-and-fact-drift-gate.html",
        "line": 10,
        "found": "og_description=261 chars: 120 retrieval queries + 96 inter-agent handoffs: dual-recall + canonical write routing lifts reca...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "meta-mcp-tool-discovery-firewall.html",
        "line": 6,
        "found": "title=92 chars: CS 10 — Meta-MCP Tool Discovery & Context-Integrity Firewall Evaluation — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "meta-mcp-tool-discovery-firewall.html",
        "line": 7,
        "found": "meta_description=267 chars: Evaluated a 23-server / 292-tool Meta-MCP gateway against 60 adversarial and negative-control cas...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "meta-mcp-tool-discovery-firewall.html",
        "line": 9,
        "found": "og_title=71 chars: CS 10 — Meta-MCP Tool Discovery & Context-Integrity Firewall Evaluation",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "meta-mcp-tool-discovery-firewall.html",
        "line": 10,
        "found": "og_description=267 chars: Evaluated a 23-server / 292-tool Meta-MCP gateway against 60 adversarial and negative-control cas...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "multi-agent-falsification-gates.html",
        "line": 6,
        "found": "title=109 chars: CS 11 — Multi-Agent Verification Gates & Falsification Protocol vs Silent Hallucinations — Jonath...",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "multi-agent-falsification-gates.html",
        "line": 7,
        "found": "meta_description=282 chars: Replaced prose-only LLM supervision (which rejected completed work 23x in a row) with a mechanica...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "multi-agent-falsification-gates.html",
        "line": 9,
        "found": "og_title=88 chars: CS 11 — Multi-Agent Verification Gates & Falsification Protocol vs Silent Hallucinations",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "multi-agent-falsification-gates.html",
        "line": 10,
        "found": "og_description=282 chars: Replaced prose-only LLM supervision (which rejected completed work 23x in a row) with a mechanica...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "multi-provider-quota-routing.html",
        "line": 6,
        "found": "title=95 chars: CS 14 — Multi-Provider Routing Under Quota Windows and Busy-Queue Timeouts — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "multi-provider-quota-routing.html",
        "line": 7,
        "found": "meta_description=252 chars: The PRODUCTION probe classifier scores 63/63 across 9 pools (incl. the live-measured coding-plan ...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "multi-provider-quota-routing.html",
        "line": 9,
        "found": "og_title=74 chars: CS 14 — Multi-Provider Routing Under Quota Windows and Busy-Queue Timeouts",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "multi-provider-quota-routing.html",
        "line": 10,
        "found": "og_description=252 chars: The PRODUCTION probe classifier scores 63/63 across 9 pools (incl. the live-measured coding-plan ...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "multimodal-judge-comparison.html",
        "line": 7,
        "found": "meta_description=203 chars: Chose a vision judge on evidence: qwen-vl won jointly on correlation and error (Pearson r = 0.984...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "multimodal-judge-comparison.html",
        "line": 10,
        "found": "og_description=203 chars: Chose a vision judge on evidence: qwen-vl won jointly on correlation and error (Pearson r = 0.984...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "multimodal-reference-purity-and-node-parity-gate.html",
        "line": 6,
        "found": "title=93 chars: CS 18 — Multimodal Reference-Sheet Purity & Distributed Node-Parity Gate — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "multimodal-reference-purity-and-node-parity-gate.html",
        "line": 7,
        "found": "meta_description=281 chars: Enterprise synthetic-presenter pipeline (96 multi-panel sheets + 120 GPU worker jobs across Worke...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "multimodal-reference-purity-and-node-parity-gate.html",
        "line": 9,
        "found": "og_title=72 chars: CS 18 — Multimodal Reference-Sheet Purity & Distributed Node-Parity Gate",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "multimodal-reference-purity-and-node-parity-gate.html",
        "line": 10,
        "found": "og_description=281 chars: Enterprise synthetic-presenter pipeline (96 multi-panel sheets + 120 GPU worker jobs across Worke...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "multimodal-temporal-qa-calibration.html",
        "line": 6,
        "found": "title=108 chars: CS 12 — Identity Consistency & Temporal Drift Evaluation for Generative Video Pipelines — Jonatho...",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "multimodal-temporal-qa-calibration.html",
        "line": 7,
        "found": "meta_description=289 chars: Exposed a +50-point identical-clip score swing caused by a shared-TMP concurrency race, eliminate...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "multimodal-temporal-qa-calibration.html",
        "line": 9,
        "found": "og_title=87 chars: CS 12 — Identity Consistency & Temporal Drift Evaluation for Generative Video Pipelines",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "multimodal-temporal-qa-calibration.html",
        "line": 10,
        "found": "og_description=289 chars: Exposed a +50-point identical-clip score swing caused by a shared-TMP concurrency race, eliminate...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "otel-genai-trace-silent-zombie.html",
        "line": 6,
        "found": "title=212 chars: CS 32 — OpenTelemetry GenAI Trace, Span-Correlation & Silent-Zombie Stall Detection: 296 Wave Spa...",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "otel-genai-trace-silent-zombie.html",
        "line": 7,
        "found": "meta_description=587 chars: An OTel-shaped span tree derived from real 24/7 fleet telemetry: 296 wave roots, 310 children, 7 ...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "otel-genai-trace-silent-zombie.html",
        "line": 9,
        "found": "og_title=191 chars: CS 32 — OpenTelemetry GenAI Trace, Span-Correlation & Silent-Zombie Stall Detection: 296 Wave Spa...",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "otel-genai-trace-silent-zombie.html",
        "line": 10,
        "found": "og_description=587 chars: An OTel-shaped span tree derived from real 24/7 fleet telemetry: 296 wave roots, 310 children, 7 ...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "phd-grant-eval-crosswalk.html",
        "line": 6,
        "found": "meta_description=299 chars: Obsidian-styled crosswalk mapping Ph.D. research and federal/state grant reporting rigor — IRB pr...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "phd-grant-eval-crosswalk.html",
        "line": 10,
        "found": "og_description=227 chars: Obsidian-styled crosswalk mapping Ph.D. research and federal/state grant reporting rigor onto the...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "playground.html",
        "line": 1,
        "found": "meta_description=319 chars: An interactive, zero-backend playground over three real evaluation harnesses: toggle a strict vs ...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "playground.html",
        "line": 1,
        "found": "og_title=66 chars: Eval Playground — Judge Rubric, Firewall and Threshold Sensitivity",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "playground.html",
        "line": 1,
        "found": "title=92 chars: Eval Playground — Live Judge Rubric, Firewall and Threshold Sensitivity — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "proof-matrix.html",
        "line": 1,
        "found": "meta_description=208 chars: Five Staff+ AI-evaluation interview pillars mapped to the case studies that answer them, with the...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "publication-impact-timeline.html",
        "line": 6,
        "found": "meta_description=305 chars: Recruiter-ready publication & impact timeline: Ph.D. research training (University of Oregon), 2 ...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "publication-impact-timeline.html",
        "line": 9,
        "found": "og_title=70 chars: Publication & Impact Timeline — Research, Grant Rigor, AI Eval Systems",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "publication-impact-timeline.html",
        "line": 10,
        "found": "og_description=215 chars: Recruiter-ready timeline: Ph.D. research training, NSF-funded faculty years, 8 years of grant com...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "publication-impact-timeline.html",
        "line": 18,
        "found": "title=70 chars: Publication & Impact Timeline — Research, Grant Rigor, AI Eval Systems",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "recruiter-pack.html",
        "line": 1,
        "found": "meta_description=346 chars: 60-second hiring-committee briefing mapping 36 quantified AI evaluation, multi-agent orchestratio...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "recruiter-pack.html",
        "line": 1,
        "found": "og_description=346 chars: 60-second hiring-committee briefing mapping 36 quantified AI evaluation, multi-agent orchestratio...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "recruiter-pack.html",
        "line": 1,
        "found": "og_title=70 chars: Executive Recruiter Pack — Key Flagship Projects to 2026 Hiring Rubric",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "recruiter-pack.html",
        "line": 1,
        "found": "title=91 chars: Executive Recruiter Pack — Key Flagship Projects to 2026 Hiring Rubric — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "safety-eval-pipeline.html",
        "line": 6,
        "found": "title=76 chars: CS 04 — A Safety Eval Pipeline: Toxicity, Bias, Refusal — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "safety-eval-pipeline.html",
        "line": 7,
        "found": "meta_description=166 chars: Per-axis reporting (0.085 toxicity, 0.61 aggregate CrowS-Pairs bias) recovered a race-axis failur...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "safety-eval-pipeline.html",
        "line": 10,
        "found": "og_description=166 chars: Per-axis reporting (0.085 toxicity, 0.61 aggregate CrowS-Pairs bias) recovered a race-axis failur...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "silent-gateway-quota-rot-and-canary-failover.html",
        "line": 6,
        "found": "title=100 chars: CS 19 — Silent HTTP 200 Gateway Quota-Rot & Synthetic Tool-Call Canary Failover — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "silent-gateway-quota-rot-and-canary-failover.html",
        "line": 7,
        "found": "meta_description=300 chars: 120 health windows + 96 autonomous research jobs across Pool A..D: /health HTTP 200 liveness prob...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "silent-gateway-quota-rot-and-canary-failover.html",
        "line": 9,
        "found": "og_title=79 chars: CS 19 — Silent HTTP 200 Gateway Quota-Rot & Synthetic Tool-Call Canary Failover",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "silent-gateway-quota-rot-and-canary-failover.html",
        "line": 10,
        "found": "og_description=300 chars: 120 health windows + 96 autonomous research jobs across Pool A..D: /health HTTP 200 liveness prob...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "test-suite-production-ledger-pollution-gate.html",
        "line": 6,
        "found": "title=92 chars: CS 20 — Test-Suite Production-State & Append-Only Ledger Pollution Gate — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "test-suite-production-ledger-pollution-gate.html",
        "line": 7,
        "found": "meta_description=287 chars: 96 safety-gate test invocations + 120 append-only ledger replays: autouse scratch-path redirect +...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "test-suite-production-ledger-pollution-gate.html",
        "line": 9,
        "found": "og_title=71 chars: CS 20 — Test-Suite Production-State & Append-Only Ledger Pollution Gate",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "test-suite-production-ledger-pollution-gate.html",
        "line": 10,
        "found": "og_description=287 chars: 96 safety-gate test invocations + 120 append-only ledger replays: autouse scratch-path redirect +...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "test-time-compute-memory-eval.html",
        "line": 6,
        "found": "title=117 chars: CS 36 — Test-Time Compute Scaling Frontiers & Long-Horizon Agentic Memory Decay on Qwen4-35B-A3B ...",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "test-time-compute-memory-eval.html",
        "line": 7,
        "found": "meta_description=261 chars: Live Qwen4-35B-A3B evaluation (307 completions, 559,927 tokens, $0.00 spend, bit-for-bit offline ...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "test-time-compute-memory-eval.html",
        "line": 9,
        "found": "og_title=96 chars: CS 36 — Test-Time Compute Scaling Frontiers & Long-Horizon Agentic Memory Decay on Qwen4-35B-A3B",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "test-time-compute-memory-eval.html",
        "line": 10,
        "found": "og_description=261 chars: Live Qwen4-35B-A3B evaluation (307 completions, 559,927 tokens, $0.00 spend, bit-for-bit offline ...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "test-time-compute-verifier-eval.html",
        "line": 6,
        "found": "title=86 chars: CS 28 — Test-Time Compute Scaling: Best-of-N & Verifier Economics — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "test-time-compute-verifier-eval.html",
        "line": 7,
        "found": "meta_description=259 chars: Deterministic offline benchmark comparing pass@1, majority-vote self-consistency, oracle Best-of-...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "test-time-compute-verifier-eval.html",
        "line": 9,
        "found": "og_title=65 chars: CS 28 — Test-Time Compute Scaling: Best-of-N & Verifier Economics",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "test-time-compute-verifier-eval.html",
        "line": 10,
        "found": "og_description=259 chars: Deterministic offline benchmark comparing pass@1, majority-vote self-consistency, oracle Best-of-...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "tradeoff-calculator.html",
        "line": 6,
        "found": "title=97 chars: Measured Throughput & Guardrail Precision Tradeoffs — Interactive Calculator — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "tradeoff-calculator.html",
        "line": 7,
        "found": "meta_description=187 chars: Zero-dependency interactive calculator: explore measured 3-toad inference throughput vs latency a...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "tradeoff-calculator.html",
        "line": 9,
        "found": "og_title=76 chars: Measured Throughput & Guardrail Precision Tradeoffs — Interactive Calculator",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "tradeoff-calculator.html",
        "line": 10,
        "found": "og_description=167 chars: Explore measured 3-toad inference throughput vs latency and guardrail precision vs false-block tr...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "title_too_long",
        "page": "vlm-computer-use-grounding.html",
        "line": 6,
        "found": "title=96 chars: CS 13 — VLM Computer-Use Grounding: Coordinate Accuracy, Drift, and Refusal — Jonathon Henderson",
        "fix": "shorten <title> to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "meta_description_too_long",
        "page": "vlm-computer-use-grounding.html",
        "line": 7,
        "found": "meta_description=248 chars: 240 cases against the PRODUCTION grounding parser: 85.42% grounding accuracy (Wilson [0.7973, 0.8...",
        "fix": "shorten the meta description to <= 160 characters"
      },
      {
        "priority": 2,
        "kind": "og_title_too_long",
        "page": "vlm-computer-use-grounding.html",
        "line": 9,
        "found": "og_title=75 chars: CS 13 — VLM Computer-Use Grounding: Coordinate Accuracy, Drift, and Refusal",
        "fix": "shorten og:title to <= 60 characters"
      },
      {
        "priority": 2,
        "kind": "og_description_too_long",
        "page": "vlm-computer-use-grounding.html",
        "line": 10,
        "found": "og_description=248 chars: 240 cases against the PRODUCTION grounding parser: 85.42% grounding accuracy (Wilson [0.7973, 0.8...",
        "fix": "shorten og:description to <= 160 characters"
      },
      {
        "priority": 3,
        "kind": "title_duplicate",
        "page": "eval-reproduction-guide.html",
        "line": 87,
        "found": "title x2 lines 6,87",
        "fix": "keep ONE <title> per page (first occurrence wins)"
      }
    ],
    "counts_by_kind": {
      "canonical_missing": 1,
      "meta_description_missing": 1,
      "og_description_missing": 1,
      "og_title_missing": 1,
      "title_missing": 1,
      "title_too_long": 51,
      "meta_description_too_long": 53,
      "og_title_too_long": 43,
      "og_description_too_long": 44,
      "title_duplicate": 1
    },
    "counts_by_priority": {
      "P1": 5,
      "P2": 191,
      "P3": 1
    }
  },
  "css_contrast": {
    "schema": "l3-portfolio/check-css-contrast/v1",
    "root": "ops/qa/css_contrast_fixture",
    "pages": 2,
    "tokens": 12,
    "findings": [
      {
        "priority": 1,
        "page": "bad.json",
        "line": 1,
        "kind": "contrast_aa_fail",
        "token": "body-text",
        "found": "fg=#777777 bg=#ffffff ratio=4.48:1 large=no exempt=no",
        "fix": "darken/lighten fg or bg until AA passes [needs >= 4.50:1, delta 0.02]"
      },
      {
        "priority": 1,
        "page": "bad.json",
        "line": 1,
        "kind": "contrast_aaa_fail",
        "token": "body-text",
        "found": "fg=#777777 bg=#ffffff ratio=4.48:1 large=no exempt=no",
        "fix": "darken/lighten fg or bg until AAA passes [needs >= 7.00:1, delta 2.52]"
      },
      {
        "priority": 1,
        "page": "bad.json",
        "line": 2,
        "kind": "contrast_aa_fail",
        "token": "muted",
        "found": "fg=#999999 bg=#ffffff ratio=2.85:1 large=no exempt=no",
        "fix": "darken/lighten fg or bg until AA passes [needs >= 4.50:1, delta 1.65]"
      },
      {
        "priority": 1,
        "page": "bad.json",
        "line": 2,
        "kind": "contrast_aaa_fail",
        "token": "muted",
        "found": "fg=#999999 bg=#ffffff ratio=2.85:1 large=no exempt=no",
        "fix": "darken/lighten fg or bg until AAA passes [needs >= 7.00:1, delta 4.15]"
      },
      {
        "priority": 1,
        "page": "bad.json",
        "line": 5,
        "kind": "token_unreadable",
        "token": "faded",
        "found": "fg='#zzzzzz' bg='#ffffff'",
        "fix": "fix the hex: #rgb or #rrggbb required [bad hex]"
      },
      {
        "priority": 1,
        "page": "bad.json",
        "line": 7,
        "kind": "token_unreadable",
        "token": "no-bg",
        "found": "fg='#123456' bg=None",
        "fix": "fix the hex: #rgb or #rrggbb required [bad hex]"
      },
      {
        "priority": 1,
        "page": "bad.json",
        "line": 8,
        "kind": "contrast_aa_large_fail",
        "token": "big-label",
        "found": "fg=#aaaaaa bg=#ffffff ratio=2.32:1 large=yes exempt=no",
        "fix": "darken/lighten fg or bg until AA-large passes [needs >= 3.00:1, delta 0.68]"
      },
      {
        "priority": 1,
        "page": "bad.json",
        "line": 8,
        "kind": "contrast_aaa_large_fail",
        "token": "big-label",
        "found": "fg=#aaaaaa bg=#ffffff ratio=2.32:1 large=yes exempt=no",
        "fix": "darken/lighten fg or bg until AAA-large passes [needs >= 4.50:1, delta 2.18]"
      },
      {
        "priority": 2,
        "page": "bad.json",
        "line": 1,
        "kind": "contrast_large_text_only",
        "token": "body-text",
        "found": "fg=#777777 bg=#ffffff ratio=4.48:1 large=no exempt=no",
        "fix": "large-text escape: passes >= 3.00:1 as large text only"
      },
      {
        "priority": 3,
        "page": "bad.json",
        "line": 6,
        "kind": "exempt_still_passing",
        "token": "ghost",
        "found": "fg=#000000 bg=#ffffff ratio=21.00:1 large=no exempt=yes",
        "fix": "exempt yet passes normal AA+AAA - reconsider exemption [passes 21.00:1]"
      }
    ],
    "counts_by_kind": {
      "contrast_aa_fail": 2,
      "contrast_aaa_fail": 2,
      "token_unreadable": 2,
      "contrast_aa_large_fail": 1,
      "contrast_aaa_large_fail": 1,
      "contrast_large_text_only": 1,
      "exempt_still_passing": 1
    },
    "counts_by_priority": {
      "1": 8,
      "2": 1,
      "3": 1
    }
  },
  "svg_a11y": {
    "schema": "l3-portfolio/check-svg-a11y/v1",
    "root": "site",
    "pages": [
      "adversarial-guardrail-rag-eval.html",
      "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
      "agent-index.html",
      "architecture.html",
      "audit-sample-deliverable.html",
      "audit-scope-estimator.html",
      "audit-sow.html",
      "audit-sprint.html",
      "audit.html",
      "case-studies/qwen4-3toad-mtp-cache-agent914.html",
      "case-studies/rdna4-moe-speculative-inference-failover.html",
      "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
      "case-studies/streaming-voice-vision-taint-a11y-verification.html",
      "case-studies/unified-kv-vulkan-inference-recovery.html",
      "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
      "citation-entailment-pareto.html",
      "coding-rl-verifiable-rewards-eval.html",
      "coordinate-ruler-perceptual-gate.html",
      "decoy-roster-identity-gate.html",
      "eval-benchmark-reproducibility.html",
      "eval-cost-estimator.html",
      "eval-monitor-studio.html",
      "eval-pipeline-production.html",
      "eval-reproduction-guide.html",
      "eval-tier-cards.html",
      "favicon.svg",
      "golden-set-construction.html",
      "index.html",
      "interview-mode.html",
      "jepa-vs-llm-eval-translation-matrix.html",
      "jepa-world-model-latent-prediction-eval.html",
      "judge-inter-run-consistency.html",
      "judge-prompt-variant-comparison.html",
      "judge-prompt-variant-matrix.html",
      "live-3toad-moe-kv-slo.html",
      "lora-eval-on-domain-corpus.html",
      "media/charts/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg",
      "media/charts/citation-entailment-pareto/citation_pareto_chart.svg",
      "media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.svg",
      "media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.svg",
      "media/charts/guardrail-injection-precision-recall/roc_pr_chart.svg",
      "media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.svg",
      "media/charts/jepa-real-weights-eval/jepa_occlusion_rankme_anisotropy.svg",
      "media/charts/jepa-world-model-eval/chart_jepa_vs_recon.svg",
      "media/charts/moe-kv-slo-eval/charts/chart_concurrency_curve.svg",
      "media/charts/moe-kv-slo-eval/charts/chart_mtp_acceptance.svg",
      "media/charts/otel-genai-trace-eval/charts/chart_stall_detector.svg",
      "media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool_recovery.svg",
      "media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.svg",
      "memory-split-brain-and-fact-drift-gate.html",
      "meta-mcp-tool-discovery-firewall.html",
      "multi-agent-falsification-gates.html",
      "multi-provider-quota-routing.html",
      "multimodal-judge-comparison.html",
      "multimodal-reference-purity-and-node-parity-gate.html",
      "multimodal-temporal-qa-calibration.html",
      "otel-genai-trace-silent-zombie.html",
      "page.html",
      "phd-grant-eval-crosswalk.html",
      "playground.html",
      "proof-matrix.html",
      "publication-impact-timeline.html",
      "recruiter-pack.html",
      "safety-eval-pipeline.html",
      "silent-gateway-quota-rot-and-canary-failover.html",
      "test-suite-production-ledger-pollution-gate.html",
      "test-time-compute-memory-eval.html",
      "test-time-compute-verifier-eval.html",
      "tradeoff-calculator.html",
      "vlm-computer-use-grounding.html"
    ],
    "svgs": 114,
    "findings": [
      {
        "priority": 1,
        "kind": "svg_missing_accessible_name",
        "page": "favicon.svg",
        "line": 1,
        "found": "role=- aria-label=- title=no viewBox=0 0 32 32",
        "fix": "add a <title> child or a non-blank aria-label to the <svg>"
      },
      {
        "priority": 1,
        "kind": "svg_missing_role_img",
        "page": "favicon.svg",
        "line": 1,
        "found": "role=- aria-label=- title=no viewBox=0 0 32 32",
        "fix": "add role=\"img\" to the <svg> (or aria-hidden=\"true\" if decorative)"
      },
      {
        "priority": 1,
        "kind": "svg_missing_accessible_name",
        "page": "index.html",
        "line": 177,
        "found": "role=- aria-label=- title=no viewBox=0 0 24 24",
        "fix": "add a <title> child or a non-blank aria-label to the <svg>"
      },
      {
        "priority": 1,
        "kind": "svg_missing_role_img",
        "page": "index.html",
        "line": 177,
        "found": "role=- aria-label=- title=no viewBox=0 0 24 24",
        "fix": "add role=\"img\" to the <svg> (or aria-hidden=\"true\" if decorative)"
      },
      {
        "priority": 1,
        "kind": "svg_missing_accessible_name",
        "page": "index.html",
        "line": 186,
        "found": "role=- aria-label=- title=no viewBox=0 0 24 24",
        "fix": "add a <title> child or a non-blank aria-label to the <svg>"
      },
      {
        "priority": 1,
        "kind": "svg_missing_role_img",
        "page": "index.html",
        "line": 186,
        "found": "role=- aria-label=- title=no viewBox=0 0 24 24",
        "fix": "add role=\"img\" to the <svg> (or aria-hidden=\"true\" if decorative)"
      },
      {
        "priority": 1,
        "kind": "svg_missing_accessible_name",
        "page": "index.html",
        "line": 195,
        "found": "role=- aria-label=- title=no viewBox=0 0 24 24",
        "fix": "add a <title> child or a non-blank aria-label to the <svg>"
      },
      {
        "priority": 1,
        "kind": "svg_missing_role_img",
        "page": "index.html",
        "line": 195,
        "found": "role=- aria-label=- title=no viewBox=0 0 24 24",
        "fix": "add role=\"img\" to the <svg> (or aria-hidden=\"true\" if decorative)"
      },
      {
        "priority": 1,
        "kind": "svg_missing_accessible_name",
        "page": "index.html",
        "line": 204,
        "found": "role=- aria-label=- title=no viewBox=0 0 24 24",
        "fix": "add a <title> child or a non-blank aria-label to the <svg>"
      },
      {
        "priority": 1,
        "kind": "svg_missing_role_img",
        "page": "index.html",
        "line": 204,
        "found": "role=- aria-label=- title=no viewBox=0 0 24 24",
        "fix": "add role=\"img\" to the <svg> (or aria-hidden=\"true\" if decorative)"
      },
      {
        "priority": 1,
        "kind": "svg_missing_accessible_name",
        "page": "index.html",
        "line": 755,
        "found": "role=- aria-label=- title=no viewBox=0 0 24 24",
        "fix": "add a <title> child or a non-blank aria-label to the <svg>"
      },
      {
        "priority": 1,
        "kind": "svg_missing_role_img",
        "page": "index.html",
        "line": 755,
        "found": "role=- aria-label=- title=no viewBox=0 0 24 24",
        "fix": "add role=\"img\" to the <svg> (or aria-hidden=\"true\" if decorative)"
      },
      {
        "priority": 1,
        "kind": "svg_missing_accessible_name",
        "page": "index.html",
        "line": 766,
        "found": "role=- aria-label=- title=no viewBox=0 0 24 24",
        "fix": "add a <title> child or a non-blank aria-label to the <svg>"
      },
      {
        "priority": 1,
        "kind": "svg_missing_role_img",
        "page": "index.html",
        "line": 766,
        "found": "role=- aria-label=- title=no viewBox=0 0 24 24",
        "fix": "add role=\"img\" to the <svg> (or aria-hidden=\"true\" if decorative)"
      },
      {
        "priority": 1,
        "kind": "svg_missing_accessible_name",
        "page": "index.html",
        "line": 777,
        "found": "role=- aria-label=- title=no viewBox=0 0 24 24",
        "fix": "add a <title> child or a non-blank aria-label to the <svg>"
      },
      {
        "priority": 1,
        "kind": "svg_missing_role_img",
        "page": "index.html",
        "line": 777,
        "found": "role=- aria-label=- title=no viewBox=0 0 24 24",
        "fix": "add role=\"img\" to the <svg> (or aria-hidden=\"true\" if decorative)"
      },
      {
        "priority": 1,
        "kind": "svg_missing_accessible_name",
        "page": "index.html",
        "line": 927,
        "found": "role=- aria-label=- title=no viewBox=0 0 64 64",
        "fix": "add a <title> child or a non-blank aria-label to the <svg>"
      },
      {
        "priority": 1,
        "kind": "svg_missing_role_img",
        "page": "index.html",
        "line": 927,
        "found": "role=- aria-label=- title=no viewBox=0 0 64 64",
        "fix": "add role=\"img\" to the <svg> (or aria-hidden=\"true\" if decorative)"
      }
    ],
    "counts_by_kind": {
      "svg_missing_accessible_name": 9,
      "svg_missing_role_img": 9
    },
    "counts_by_priority": {
      "P1": 18
    }
  },
  "svg_aria_enhancer": {
    "schema": "l3-portfolio/svg-aria-enhancer/v1",
    "n_svgs": 3,
    "violations": {
      "role": 3,
      "title": 3,
      "desc": 3
    },
    "total_violations": 9,
    "patched_svgs": 3,
    "per_svg": [
      {
        "index": 1,
        "id": "chart-sales",
        "violations": [
          "role",
          "title",
          "desc"
        ],
        "title_source": "figcaption",
        "desc_source": "figcaption"
      },
      {
        "index": 2,
        "id": null,
        "violations": [
          "role",
          "title",
          "desc"
        ],
        "title_source": "aria-label",
        "desc_source": "auto"
      },
      {
        "index": 3,
        "id": null,
        "violations": [
          "role",
          "title",
          "desc"
        ],
        "title_source": "fallback",
        "desc_source": "auto"
      }
    ],
    "bytes": 1223
  },
  "form_field_label_auditor": {
    "schema": "l3-portfolio/form-field-label-auditor/v1",
    "title": "CUA form-field label auditor",
    "census": {
      "controls": 9,
      "labeled": 6,
      "unlabeled": 3,
      "elements_with_ids": 4,
      "duplicate_ids": 1,
      "duplicate_occurrences": 2
    },
    "unlabeled": [
      {
        "line": 9,
        "tag": "input",
        "type": "tel",
        "id": ""
      },
      {
        "line": 15,
        "tag": "textarea",
        "type": "text",
        "id": ""
      },
      {
        "line": 16,
        "tag": "input",
        "type": "image",
        "id": ""
      }
    ],
    "duplicate_ids": [
      {
        "id": "dup-panel",
        "count": 2,
        "lines": [
          19,
          20
        ]
      }
    ],
    "verdict": "FAIL",
    "markdown_sha256": "99bc2ab32c659f6ec8e5a653caafc5be21c670bf16e4c734614a9b52c370c6b7"
  },
  "robots_sim": {
    "schema": "l3-portfolio/check-robots-sim/v1",
    "tool": "check_robots_sim",
    "rc": 2,
    "user_agent": "*",
    "robots": [
      {
        "file": "site/robots.txt",
        "unreadable": false,
        "empty": false,
        "groups": 9,
        "sitemaps": [
          {
            "url": "https://jonathonhendersonphd.com/sitemap.xml",
            "line": 41
          }
        ],
        "malformed": [],
        "unknown_fields": [],
        "ignored_fields": [],
        "rows": [
          {
            "url": "https://jonathonhendersonphd.com/",
            "verdict": "allowed",
            "rule": "Allow: /",
            "group": "*",
            "rule_line": 13
          },
          {
            "url": "https://jonathonhendersonphd.com/architecture.html",
            "verdict": "allowed",
            "rule": "Allow: /",
            "group": "*",
            "rule_line": 13
          },
          {
            "url": "https://vexpivot.com/",
            "verdict": "allowed",
            "rule": "Allow: /",
            "group": "*",
            "rule_line": 13
          },
          {
            "url": "https://vexpivot.com/admin",
            "verdict": "allowed",
            "rule": "Allow: /",
            "group": "*",
            "rule_line": 13
          },
          {
            "url": "https://vexpivot.com/admin/settings",
            "verdict": "allowed",
            "rule": "Allow: /",
            "group": "*",
            "rule_line": 13
          },
          {
            "url": "https://vexpivot.com/sitemap.xml",
            "verdict": "allowed",
            "rule": "Allow: /",
            "group": "*",
            "rule_line": 13
          }
        ]
      },
      {
        "file": "runs/site-sitemap-robots/robots.txt",
        "unreadable": false,
        "empty": false,
        "groups": 1,
        "sitemaps": [
          {
            "url": "https://vexpivot.com/sitemap.xml",
            "line": 5
          }
        ],
        "malformed": [],
        "unknown_fields": [],
        "ignored_fields": [],
        "rows": [
          {
            "url": "https://jonathonhendersonphd.com/",
            "verdict": "allowed",
            "rule": "Allow: /",
            "group": "*",
            "rule_line": 2
          },
          {
            "url": "https://jonathonhendersonphd.com/architecture.html",
            "verdict": "allowed",
            "rule": "Allow: /",
            "group": "*",
            "rule_line": 2
          },
          {
            "url": "https://vexpivot.com/",
            "verdict": "allowed",
            "rule": "Allow: /",
            "group": "*",
            "rule_line": 2
          },
          {
            "url": "https://vexpivot.com/admin",
            "verdict": "blocked",
            "rule": "Disallow: /admin",
            "group": "*",
            "rule_line": 3
          },
          {
            "url": "https://vexpivot.com/admin/settings",
            "verdict": "blocked",
            "rule": "Disallow: /admin",
            "group": "*",
            "rule_line": 3
          },
          {
            "url": "https://vexpivot.com/sitemap.xml",
            "verdict": "allowed",
            "rule": "Allow: /",
            "group": "*",
            "rule_line": 2
          }
        ]
      }
    ],
    "totals": {
      "robots": 2,
      "urls": 6,
      "allowed": 10,
      "blocked": 2,
      "fallback": 0,
      "findings": 0,
      "findings_by_kind": {},
      "findings_by_priority": {}
    }
  },
  "sitemap_freshness": {
    "tool": "check_sitemap_freshness",
    "schema": "l3-portfolio/check-sitemap-freshness/v1",
    "files": [
      "bad_dates.xml",
      "bad_prefix.xml",
      "dup.xml",
      "good.xml"
    ],
    "total_locs": 17,
    "canonical_prefix": "https://example.com",
    "canonical_prefix_source": "derived",
    "as_of": "2026-12-15",
    "as_of_source": "derived-max-lastmod",
    "stale_days": 90,
    "findings": [
      {
        "priority": 1,
        "file": "bad_dates.xml",
        "line": 4,
        "kind": "malformed_lastmod",
        "found": "https://example.com/a | lastmod=not-a-date"
      },
      {
        "priority": 1,
        "file": "bad_dates.xml",
        "line": 8,
        "kind": "malformed_lastmod",
        "found": "https://example.com/b | lastmod=2026-13-01"
      },
      {
        "priority": 1,
        "file": "bad_dates.xml",
        "line": 12,
        "kind": "malformed_lastmod",
        "found": "https://example.com/c | lastmod="
      },
      {
        "priority": 1,
        "file": "bad_prefix.xml",
        "line": 12,
        "kind": "off_canonical_prefix",
        "found": "http://example.com/b"
      },
      {
        "priority": 1,
        "file": "bad_prefix.xml",
        "line": 16,
        "kind": "off_canonical_prefix",
        "found": "https://www.example.com/c"
      },
      {
        "priority": 1,
        "file": "dup.xml",
        "line": 12,
        "kind": "duplicate_loc",
        "found": "https://example.com/ (x2, lines 4,12)"
      },
      {
        "priority": 1,
        "file": "dup.xml",
        "line": 16,
        "kind": "duplicate_loc",
        "found": "https://example.com/about (x2, lines 8,16)"
      },
      {
        "priority": 2,
        "file": "bad_dates.xml",
        "line": 16,
        "kind": "missing_lastmod",
        "found": "https://example.com/d"
      },
      {
        "priority": 2,
        "file": "bad_dates.xml",
        "line": 19,
        "kind": "stale_lastmod",
        "found": "https://example.com/e lastmod 2026-01-05 (344d old)"
      }
    ],
    "totals": {
      "findings": 9,
      "by_priority": {
        "1": 7,
        "2": 2
      },
      "by_kind": {
        "duplicate_loc": 2,
        "malformed_lastmod": 3,
        "missing_lastmod": 1,
        "off_canonical_prefix": 2,
        "stale_lastmod": 1
      }
    },
    "rc": 2
  },
  "jsonld_fields": {
    "tool": "ops/qa/check_jsonld_fields.py",
    "wave": 334,
    "runs": [
      {
        "root": "ops/qa/jsonld_fixture",
        "pages": 2,
        "blocks": 8,
        "counts_by_kind": {
          "canonical_mismatch": 1,
          "faq_question_missing_name": 1,
          "jsonld_invalid": 1,
          "jsonld_no_type": 1,
          "missing_context": 1,
          "missing_key": 3
        },
        "counts_by_priority": {
          "P1": 3,
          "P2": 4,
          "P3": 1
        },
        "table": "runs/jsonld-fields/fix_table.md",
        "rc": 2
      },
      {
        "root": "site",
        "pages": 56,
        "blocks": 55,
        "counts_by_kind": {
          "missing_context": 9,
          "missing_key": 11
        },
        "counts_by_priority": {
          "P2": 11,
          "P3": 9
        },
        "table": "runs/jsonld-fields/live_table.md",
        "rc": 2
      }
    ],
    "determinism": "live table byte-identical across two renders (cmp clean); tool has NO clock",
    "live_notes": "56 pages / 55 ld+json blocks. ZERO jsonld_invalid, ZERO canonical_mismatch, ZERO jsonld_no_type live - every block parses and every canonical matches a declared url/@id. Real debt: 11 missing_key (Service.provider/description x2-3 nodes in @graph blocks on audit pages) + 9 missing_context (blocks lacking @context, all on single-line pages)."
  },
  "shortcut_cheat_sheet": {
    "app": "VexPivot",
    "character_key_count": 2,
    "character_key_shortcuts": [
      "Go to agenda",
      "Go to inbox"
    ],
    "conflict_count": 0,
    "group_counts": {
      "Editor": 4,
      "Focus timer": 5,
      "Global": 6,
      "Unfreeze": 4
    },
    "groups": [
      "Global",
      "Unfreeze",
      "Focus timer",
      "Editor"
    ],
    "input": "tools/shortcut_cheat_sheet_example.json",
    "modifiers": [
      "Control",
      "Alt",
      "Shift",
      "Meta"
    ],
    "n_chords": 19,
    "n_groups": 4,
    "n_keys": 20,
    "n_shortcuts": 19,
    "remedies": [
      "off",
      "remap",
      "focus"
    ],
    "rows": [
      {
        "action": "Close panel",
        "character_key": false,
        "chord": "Escape",
        "conflicts_with": [],
        "group": "Global",
        "note": "",
        "remedy": null,
        "scope": "global",
        "spoken": "Escape",
        "steps": [
          [
            "Escape"
          ]
        ]
      },
      {
        "action": "Jump to next overdue item",
        "character_key": false,
        "chord": "Alt then ArrowDown",
        "conflicts_with": [],
        "group": "Global",
        "note": "List form: a sequence of two steps.",
        "remedy": null,
        "scope": "global",
        "spoken": "Alt then ArrowDown",
        "steps": [
          [
            "Alt"
          ],
          [
            "ArrowDown"
          ]
        ]
      },
      {
        "action": "New task",
        "character_key": false,
        "chord": "Control+Shift+N",
        "conflicts_with": [],
        "group": "Global",
        "note": "",
        "remedy": null,
        "scope": "global",
        "spoken": "Control plus Shift plus N",
        "steps": [
          [
            "Control",
            "Shift",
            "N"
          ]
        ]
      },
      {
        "action": "Open command palette",
        "character_key": false,
        "chord": "Control+K",
        "conflicts_with": [],
        "group": "Global",
        "note": "Works from any screen, including while a modal is open.",
        "remedy": null,
        "scope": "global",
        "spoken": "Control plus K",
        "steps": [
          [
            "Control",
            "K"
          ]
        ]
      },
      {
        "action": "Open help",
        "character_key": false,
        "chord": "F1",
        "conflicts_with": [],
        "group": "Global",
        "note": "",
        "remedy": null,
        "scope": "global",
        "spoken": "F1",
        "steps": [
          [
            "F1"
          ]
        ]
      },
      {
        "action": "Search everything",
        "character_key": false,
        "chord": "Control+Alt+F",
        "conflicts_with": [],
        "group": "Global",
        "note": "",
        "remedy": null,
        "scope": "global",
        "spoken": "Control plus Alt plus F",
        "steps": [
          [
            "Control",
            "Alt",
            "F"
          ]
        ]
      },
      {
        "action": "Pick the smallest next action",
        "character_key": false,
        "chord": "Control+Shift+U",
        "conflicts_with": [],
        "group": "Unfreeze",
        "note": "",
        "remedy": null,
        "scope": "global",
        "spoken": "Control plus Shift plus U",
        "steps": [
          [
            "Control",
            "Shift",
            "U"
          ]
        ]
      },
      {
        "action": "Skip this step",
        "character_key": false,
        "chord": "Alt+S",
        "conflicts_with": [],
        "group": "Unfreeze",
        "note": "",
        "remedy": null,
        "scope": "unfreeze-panel",
        "spoken": "Alt plus S",
        "steps": [
          [
            "Alt",
            "S"
          ]
        ]
      },
      {
        "action": "Start the 3-minute unfreeze step",
        "character_key": false,
        "chord": "Control+Enter",
        "conflicts_with": [],
        "group": "Unfreeze",
        "note": "The one shortcut the owner is asked to remember.",
        "remedy": null,
        "scope": "global",
        "spoken": "Control plus Enter",
        "steps": [
          [
            "Control",
            "Enter"
          ]
        ]
      },
      {
        "action": "Toggle tapping mode",
        "character_key": false,
        "chord": "Alt+T",
        "conflicts_with": [],
        "group": "Unfreeze",
        "note": "",
        "remedy": null,
        "scope": "unfreeze-panel",
        "spoken": "Alt plus T",
        "steps": [
          [
            "Alt",
            "T"
          ]
        ]
      },
      {
        "action": "Go to agenda",
        "character_key": true,
        "chord": "G then A",
        "conflicts_with": [],
        "group": "Focus timer",
        "note": "Two bare characters in sequence — still a character-key shortcut.",
        "remedy": "remap",
        "scope": "global",
        "spoken": "G then A",
        "steps": [
          [
            "G"
          ],
          [
            "A"
          ]
        ]
      },
      {
        "action": "Go to inbox",
        "character_key": true,
        "chord": "G then I",
        "conflicts_with": [],
        "group": "Focus timer",
        "note": "",
        "remedy": "focus",
        "scope": "global",
        "spoken": "G then I",
        "steps": [
          [
            "G"
          ],
          [
            "I"
          ]
        ]
      },
      {
        "action": "Log the block",
        "character_key": false,
        "chord": "Control+Shift+L",
        "conflicts_with": [],
        "group": "Focus timer",
        "note": "",
        "remedy": null,
        "scope": "timer",
        "spoken": "Control plus Shift plus L",
        "steps": [
          [
            "Control",
            "Shift",
            "L"
          ]
        ]
      },
      {
        "action": "Pause or resume timer",
        "character_key": false,
        "chord": "Space",
        "conflicts_with": [],
        "group": "Focus timer",
        "note": "The space key, spelled canonically as a single space.",
        "remedy": null,
        "scope": "timer",
        "spoken": "Space",
        "steps": [
          [
            " "
          ]
        ]
      },
      {
        "action": "Start focus timer",
        "character_key": false,
        "chord": "Control+Shift+F",
        "conflicts_with": [],
        "group": "Focus timer",
        "note": "",
        "remedy": null,
        "scope": "global",
        "spoken": "Control plus Shift plus F",
        "steps": [
          [
            "Control",
            "Shift",
            "F"
          ]
        ]
      },
      {
        "action": "Insert literal plus",
        "character_key": false,
        "chord": "Control+Shift++",
        "conflicts_with": [],
        "group": "Editor",
        "note": "One simultaneous chord whose last key is a literal +; the string form would split it.",
        "remedy": null,
        "scope": "editor",
        "spoken": "Control plus Shift plus +",
        "steps": [
          [
            "Control",
            "Shift",
            "+"
          ]
        ]
      },
      {
        "action": "Open command palette (editor)",
        "character_key": false,
        "chord": "Control+K",
        "conflicts_with": [],
        "group": "Editor",
        "note": "Same chord as the global one, different scope — shadows, not a conflict.",
        "remedy": null,
        "scope": "editor",
        "spoken": "Control plus K",
        "steps": [
          [
            "Control",
            "K"
          ]
        ]
      },
      {
        "action": "Save draft",
        "character_key": false,
        "chord": "Control+Shift+S",
        "conflicts_with": [],
        "group": "Editor",
        "note": "Declared out of order; renders in the fixed modifier order.",
        "remedy": null,
        "scope": "editor",
        "spoken": "Control plus Shift plus S",
        "steps": [
          [
            "Control",
            "Shift",
            "S"
          ]
        ]
      },
      {
        "action": "Toggle word wrap",
        "character_key": false,
        "chord": "Alt+Z",
        "conflicts_with": [],
        "group": "Editor",
        "note": "",
        "remedy": null,
        "scope": "editor",
        "spoken": "Alt plus Z",
        "steps": [
          [
            "Alt",
            "Z"
          ]
        ]
      }
    ],
    "schema": "l3-portfolio/shortcut-cheat-sheet/v1",
    "title": "VexPivot keyboard shortcut reference",
    "violations": []
  },
  "control_evidence_matrix": {
    "artifacts": [
      "ssp.pdf",
      "scan-report.json",
      "config-export.yaml",
      "training-log.csv"
    ],
    "cells": 28,
    "column_totals": [
      {
        "artifact": "ssp.pdf",
        "missing": 8,
        "not_applicable": 2,
        "partial": 1,
        "present": 6
      },
      {
        "artifact": "scan-report.json",
        "missing": 4,
        "not_applicable": 0,
        "partial": 2,
        "present": 6
      },
      {
        "artifact": "config-export.yaml",
        "missing": 9,
        "not_applicable": 0,
        "partial": 0,
        "present": 7
      },
      {
        "artifact": "training-log.csv",
        "missing": 7,
        "not_applicable": 3,
        "partial": 0,
        "present": 5
      }
    ],
    "controls": [
      "AC-2",
      "AU-6",
      "CM-7",
      "IA-2",
      "RA-5",
      "SI-4",
      "AT-2"
    ],
    "coverage": 0.4,
    "input": "tools/control_evidence_matrix_example.json",
    "n_artifacts": 4,
    "n_controls": 7,
    "n_records": 18,
    "rows": [
      {
        "completeness": 0.6666666666666666,
        "control": "AC-2",
        "counts": {
          "missing": 1,
          "not_applicable": 1,
          "partial": 0,
          "present": 2
        },
        "statuses": [
          "present",
          "missing",
          "present",
          "not_applicable"
        ],
        "verdict": "at_risk"
      },
      {
        "completeness": 0.25,
        "control": "AU-6",
        "counts": {
          "missing": 2,
          "not_applicable": 0,
          "partial": 1,
          "present": 1
        },
        "statuses": [
          "partial",
          "present",
          "missing",
          "missing"
        ],
        "verdict": "at_risk"
      },
      {
        "completeness": 0.25,
        "control": "CM-7",
        "counts": {
          "missing": 2,
          "not_applicable": 0,
          "partial": 1,
          "present": 1
        },
        "statuses": [
          "missing",
          "partial",
          "present",
          "missing"
        ],
        "verdict": "at_risk"
      },
      {
        "completeness": 1.0,
        "control": "IA-2",
        "counts": {
          "missing": 0,
          "not_applicable": 0,
          "partial": 0,
          "present": 4
        },
        "statuses": [
          "present",
          "present",
          "present",
          "present"
        ],
        "verdict": "ready"
      },
      {
        "completeness": 0.25,
        "control": "RA-5",
        "counts": {
          "missing": 3,
          "not_applicable": 0,
          "partial": 0,
          "present": 1
        },
        "statuses": [
          "missing",
          "present",
          "missing",
          "missing"
        ],
        "verdict": "at_risk"
      },
      {
        "completeness": 0.0,
        "control": "SI-4",
        "counts": {
          "missing": 1,
          "not_applicable": 2,
          "partial": 1,
          "present": 0
        },
        "statuses": [
          "not_applicable",
          "partial",
          "missing",
          "not_applicable"
        ],
        "verdict": "at_risk"
      },
      {
        "completeness": 0.25,
        "control": "AT-2",
        "counts": {
          "missing": 3,
          "not_applicable": 0,
          "partial": 0,
          "present": 1
        },
        "statuses": [
          "missing",
          "missing",
          "missing",
          "present"
        ],
        "verdict": "at_risk"
      }
    ],
    "schema": "l3-portfolio/control-evidence-matrix/v1",
    "status_totals": {
      "missing": 12,
      "not_applicable": 3,
      "partial": 3,
      "present": 10
    },
    "statuses": [
      "present",
      "partial",
      "missing",
      "not_applicable"
    ],
    "title": "Grant policy control-to-evidence coverage matrix",
    "verdict_counts": {
      "at_risk": 6,
      "ready": 1
    },
    "violations": [],
    "weakest_artifact": "config-export.yaml",
    "worst_control": "SI-4"
  },
  "grant_timeline": {
    "award": {
      "id": "FA-2024-0117",
      "title": "Regional Broadband Resilience Program",
      "agency": "State Department of Commerce",
      "role": "recipient",
      "period_start": "2024-01-15",
      "period_end": "2025-12-31"
    },
    "as_of": "2026-12-21",
    "n_events": 13,
    "n_milestones": 7,
    "n_verifications": 6,
    "n_placed": 13,
    "n_unplaceable": 0,
    "n_overdue": 1,
    "overdue_ids": [
      "m-inventory"
    ],
    "status_counts": {
      "pending": 1,
      "verified": 6,
      "missing": 0
    },
    "derived_deadlines": [
      {
        "id": "m-final",
        "milestone_type": "report",
        "statutory_ref": "2 CFR 200.344(b)",
        "cap_days": 120,
        "latest_allowed": "2026-04-30",
        "declared_due": "2026-04-24",
        "slack_days": 6
      },
      {
        "id": "m-liquidate",
        "milestone_type": "liquidation",
        "statutory_ref": "2 CFR 200.344(c)",
        "cap_days": 120,
        "latest_allowed": "2026-04-30",
        "declared_due": "2026-04-10",
        "slack_days": 20
      },
      {
        "id": "m-closeout",
        "milestone_type": "agency_closeout",
        "statutory_ref": "2 CFR 200.344(h)",
        "cap_days": 365,
        "latest_allowed": "2026-12-31",
        "declared_due": "2026-11-20",
        "slack_days": 41
      }
    ],
    "retention": {
      "derived_until": "2029-04-24",
      "declared_until": "2029-04-24",
      "hold": false,
      "reference": "2 CFR 200.334"
    },
    "unplaceable": [],
    "violations": [],
    "n_violations": 0,
    "input": "grant_timeline_example.json"
  },
  "n_primary_total": 601
};
