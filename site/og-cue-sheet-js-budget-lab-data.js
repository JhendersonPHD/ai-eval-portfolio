// Generated read-only data bundle for site/og-cue-sheet-js-budget-lab.html (PF-37 / W79-2).
// Sources: 4 committed reports/*.json snapshots (1 live, 3 fixtures; 4,021 bytes) +
//          11 live read-only CLI snapshots + metadata for 12 stdlib CLI auditors (6,800 lines).
// Note: site/**/*.html census (120) includes untracked fragment site/page.html (skipped by head/OG checks => 119).
window.OG_CUE_JS_BUDGET_DATA = {
  "schema": "l3-portfolio/og-cue-sheet-js-budget-lab-data/v1",
  "wave": "W79-2",
  "feature_id": "PF-37",
  "pii_paths": 0,
  "n_datasets": 4,
  "n_site_audit": 1,
  "n_synthetic_fixture": 3,
  "findings_total": 9,
  "advisories_total": 3,
  "sources_total_bytes": 4021,
  "n_parity_scripts": 12,
  "parity_scripts_lines_total": 6853,
  "parity_scripts_bytes_total": 287357,
  "census_note": {
    "site_html_files_scanned": 120,
    "includes_untracked_fragment": "site/page.html",
    "fragment_note": "120 site/**/*.html files include untracked 2-line CSS fragment site/page.html (skipped by head/OG/loading audits => 119 pages with <head>/og:image; 112 sitemap-listed public pages).",
    "pages_with_head": 119,
    "sitemap_public_pages": 112
  },
  "og_card_audit": {
    "schema": "l3-portfolio/og-card/v1",
    "census": {
      "og_title_present": 1,
      "og_title_len": 74,
      "og_description_present": 1,
      "og_description_len": 91,
      "og_image_present": 1,
      "og_image_dims_present": 0,
      "canonical_present": 1,
      "canonical_len": 34
    },
    "findings": [
      {
        "law": "og_canonical_not_https",
        "line": 9,
        "stat": "http://example.com/case-studies/99",
        "detail": "canonical URL is not https"
      },
      {
        "law": "og_image_dims_missing",
        "line": 8,
        "stat": "assets/og-card.webp",
        "detail": "og:image has no width/height — specify both (CLS + crawler rendering)"
      },
      {
        "law": "og_title_oversized",
        "line": 6,
        "stat": "Case Study 99 — Rooftop Confetti Launcher Telemetry and Wind Tunnel Report",
        "detail": "og:title is 74 chars (> 60) — trim to the essentials"
      }
    ],
    "advisories": [],
    "by_law": {
      "og_canonical_not_https": 1,
      "og_image_dims_missing": 1,
      "og_title_oversized": 1
    },
    "by_code": {},
    "rc": 1
  },
  "og_twitter_meta": {
    "schema": "l3-portfolio/og-twitter-meta/v1",
    "site": "site",
    "pages_scanned": 60,
    "skipped": 1,
    "findings": [],
    "advisories": [
      {
        "page": "audit-scope-estimator.html",
        "kind": "twitter_image_fallback",
        "line": 12,
        "detail": "twitter:image absent; X falls back to og:image"
      },
      {
        "page": "eval-cost-estimator.html",
        "kind": "twitter_image_fallback",
        "line": 12,
        "detail": "twitter:image absent; X falls back to og:image"
      }
    ],
    "by_kind": {
      "twitter_image_fallback": 2
    },
    "clean": true
  },
  "chapter_cue_clean": {
    "advisories": [],
    "advisories_total": 0,
    "by_law": {},
    "chapters": 4,
    "clip_duration_s": 30.0,
    "findings": [],
    "findings_total": 0,
    "min_chapter_s": 2.0,
    "rows": [
      {
        "duration_s": 7.5,
        "end_s": 7.5,
        "index": 0,
        "start_s": 0.0,
        "title": "Hook"
      },
      {
        "duration_s": 7.5,
        "end_s": 15.0,
        "index": 1,
        "start_s": 7.5,
        "title": "Problem"
      },
      {
        "duration_s": 7.5,
        "end_s": 22.5,
        "index": 2,
        "start_s": 15.0,
        "title": "Method"
      },
      {
        "duration_s": 7.5,
        "end_s": 30.0,
        "index": 3,
        "start_s": 22.5,
        "title": "Result"
      }
    ],
    "schema": "l3-portfolio/chapter-cue-sheet/v1",
    "tol_s": 0.0
  },
  "chapter_cue_defects": {
    "advisories": [
      {
        "detail": "duplicate title 'Hook'",
        "index": 1,
        "law": "A2"
      }
    ],
    "advisories_total": 1,
    "by_law": {
      "D1": 1,
      "G1": 1,
      "M1": 1,
      "N1": 1,
      "O1": 2
    },
    "chapters": 4,
    "clip_duration_s": 30.0,
    "findings": [
      {
        "detail": "end 31.000 exceeds clip duration 30.000",
        "index": 3,
        "law": "D1",
        "seconds": 1.0
      },
      {
        "detail": "1.500s uncovered after previous end 7.500",
        "index": 1,
        "law": "G1",
        "seconds": 1.5
      },
      {
        "detail": "start 12.000 precedes previous start 14.000",
        "index": 3,
        "law": "M1",
        "seconds": 2.0
      },
      {
        "detail": "duration 0.000s is not positive",
        "index": 2,
        "law": "N1",
        "seconds": 0.0
      },
      {
        "detail": "1.000s overlaps previous end 15.000",
        "index": 2,
        "law": "O1",
        "seconds": 1.0
      },
      {
        "detail": "2.000s overlaps previous end 14.000",
        "index": 3,
        "law": "O1",
        "seconds": 2.0
      }
    ],
    "findings_total": 6,
    "min_chapter_s": 2.0,
    "rows": [
      {
        "duration_s": 7.5,
        "end_s": 7.5,
        "index": 0,
        "start_s": 0.0,
        "title": "Hook"
      },
      {
        "duration_s": 6.0,
        "end_s": 15.0,
        "index": 1,
        "start_s": 9.0,
        "title": "Hook"
      },
      {
        "duration_s": 0.0,
        "end_s": 14.0,
        "index": 2,
        "start_s": 14.0,
        "title": "Stutter"
      },
      {
        "duration_s": 19.0,
        "end_s": 31.0,
        "index": 3,
        "start_s": 12.0,
        "title": "Result"
      }
    ],
    "schema": "l3-portfolio/chapter-cue-sheet/v1",
    "tol_s": 0.0
  },
  "parity_scripts": [
    {
      "name": "og_image_element_context_cli.py",
      "group": "../scripts",
      "tag": "W160",
      "lines": 802,
      "bytes": 33365,
      "purpose": "Audits og:image declarations by HTML element context (live <head> vs inert template/script/noscript).",
      "command": "python3 ../scripts/og_image_element_context_cli.py --root site --json"
    },
    {
      "name": "html_og_card_dims_cli.py",
      "group": "../scripts",
      "tag": "W133",
      "lines": 471,
      "bytes": 18048,
      "purpose": "Verifies declared og:image width/height/type against on-disk image file headers (PNG/WebP/JPEG/GIF).",
      "command": "python3 ../scripts/html_og_card_dims_cli.py --root site --json"
    },
    {
      "name": "html_img_lazy_audit_cli.py",
      "group": "../scripts",
      "tag": "W113-L",
      "lines": 325,
      "bytes": 12770,
      "purpose": "Checks loading/decoding/fetchpriority attributes across <img> tags to protect LCP heroes and lazy-load below-fold images.",
      "command": "python3 ../scripts/html_img_lazy_audit_cli.py --root site --json"
    },
    {
      "name": "html_inline_js_size_cli.py",
      "group": "../scripts",
      "tag": "W283",
      "lines": 741,
      "bytes": 31893,
      "purpose": "Ranks pages by inline <script> byte weight, separating executing JS blocks from non-executing data blocks.",
      "command": "python3 ../scripts/html_inline_js_size_cli.py --root site --top 20"
    },
    {
      "name": "portfolio_script_defer_cli.py",
      "group": "../scripts",
      "tag": "W279",
      "lines": 554,
      "bytes": 23854,
      "purpose": "Audits <script src> loading attributes (defer/async/module) and flags parser-blocking classic scripts (S1-S5).",
      "command": "python3 ../scripts/portfolio_script_defer_cli.py --root site"
    },
    {
      "name": "portfolio_img_budget_cli.py",
      "group": "../scripts",
      "tag": "W124",
      "lines": 755,
      "bytes": 30302,
      "purpose": "Measures image byte budgets (256 KiB cap), bytes-per-pixel efficiency (E2), and AVIF conversion upside (A1).",
      "command": "python3 ../scripts/portfolio_img_budget_cli.py --root site --budget-kib 256 --json"
    },
    {
      "name": "portfolio_inline_js_cli.py",
      "group": "../scripts",
      "tag": "W272",
      "lines": 625,
      "bytes": 25991,
      "purpose": "Enforces inline JS block (8 KiB) and page (14 KiB) budgets plus duplicate-block byte waste detection (J1-J3, A3).",
      "command": "python3 ../scripts/portfolio_inline_js_cli.py --root site --json"
    },
    {
      "name": "portfolio_poster_ratio_cli.py",
      "group": "../scripts",
      "tag": "W122",
      "lines": 626,
      "bytes": 25938,
      "purpose": "Verifies local <video poster> raster headers against the 16:9 target aspect ratio (2.0% tolerance).",
      "command": "python3 ../scripts/portfolio_poster_ratio_cli.py --root site --target-ratio 16:9 --tolerance-pct 2 --json"
    },
    {
      "name": "portfolio_canvas_dpr_cli.py",
      "group": "../scripts",
      "tag": "W127",
      "lines": 720,
      "bytes": 31655,
      "purpose": "Audits <canvas> backing-store width/height scaling, DPR caps, and resize awareness across HTML/CSS/JS.",
      "command": "python3 ../scripts/portfolio_canvas_dpr_cli.py --root site --json"
    },
    {
      "name": "check_img_loading_attrs.py",
      "group": "scripts",
      "tag": "W113",
      "lines": 580,
      "bytes": 25920,
      "purpose": "Checks image loading/decoding attribute legality and reserved-box aspect-ratio drift (L5 CLS protection).",
      "command": "python3 scripts/check_img_loading_attrs.py --root site --json"
    },
    {
      "name": "check_social_card_completeness.py",
      "group": "scripts",
      "tag": "W248",
      "lines": 316,
      "bytes": 15164,
      "purpose": "Checks sitemap-listed public pages for complete OG, Twitter card, and canonical metadata plus shared-image advisories (X1) and the X3 carded-page-off-sitemap advisory.",
      "command": "python3 scripts/check_social_card_completeness.py --site site --sitemap site/sitemap.xml --json"
    },
    {
      "name": "check_chapter_cue_sheet.py",
      "group": "scripts",
      "tag": "W183",
      "lines": 338,
      "bytes": 12457,
      "purpose": "Validates video-chapter cue sheets against clip duration for duration overrun (D1), gaps (G1), ordering (M1), zero-length (N1), overlaps (O1), and duplicate titles (A2).",
      "command": "python3 scripts/check_chapter_cue_sheet.py reports/chapter-cue-sheet-defects.json --quiet"
    }
  ],
  "live_cli_snapshots": {
    "og_image_element_context_w160": {
      "counts": {
        "files": 120,
        "pages_with_og_image_domain": 119,
        "pages_inert_card_only": 0,
        "decls_total": 313,
        "decls_live": 313,
        "decls_inert": 0,
        "errors": 0,
        "advisories": 0,
        "unreadable": 0
      },
      "census": {
        "context_hist": {
          "live": 313
        },
        "role_hist": {
          "alt": 53,
          "height": 47,
          "image": 119,
          "type": 47,
          "width": 47
        },
        "placement_hist": {
          "in_head": 313
        },
        "twitter_mirror_hist": {
          "twitter:card": 119,
          "twitter:image": 108,
          "twitter:image:alt": 47
        },
        "law_hist": {}
      },
      "law_counts": {},
      "rc_note": "rc=3 reflects non-context keyword scan hits (0 context errors, 0 advisories, 0 inert declarations)"
    },
    "html_og_card_dims_w133": {
      "census": {
        "data_urls": 0,
        "decoded_headers": 111,
        "external": 8,
        "html_files": 120,
        "local": 111,
        "missing": 0,
        "og_images": 119,
        "undecodable": 0
      },
      "counts": {
        "advisories": 132,
        "errors": 0
      },
      "by_law": {
        "A1_no_declared_dims": 66,
        "A2_not_recommended_canvas": 66
      },
      "sample": [
        {
          "path": "adversarial-guardrail-rag-eval.html",
          "law": "A1_no_declared_dims",
          "level": "advisory",
          "line": 13,
          "detail": "og:image https://jonathonhendersonphd.com/media/videos/adversarial-guardrail-rag-eval-30s.webp (1280x720) ships no og:image:width/og:image:height"
        },
        {
          "path": "adversarial-guardrail-rag-eval.html",
          "law": "A2_not_recommended_canvas",
          "level": "advisory",
          "line": 13,
          "detail": "decoded 1280x720, recommended social-card canvas is 1200x630 for https://jonathonhendersonphd.com/media/videos/adversarial-guardrail-rag-eval-30s.webp"
        },
        {
          "path": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
          "law": "A1_no_declared_dims",
          "level": "advisory",
          "line": 13,
          "detail": "og:image https://jonathonhendersonphd.com/media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.webp (1280x720) ships no og:image:width/og:image:height"
        },
        {
          "path": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
          "law": "A2_not_recommended_canvas",
          "level": "advisory",
          "line": 13,
          "detail": "decoded 1280x720, recommended social-card canvas is 1200x630 for https://jonathonhendersonphd.com/media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.webp"
        },
        {
          "path": "agent-index.html",
          "law": "A1_no_declared_dims",
          "level": "advisory",
          "line": 13,
          "detail": "og:image https://jonathonhendersonphd.com/media/reel-poster.webp (1280x720) ships no og:image:width/og:image:height"
        },
        {
          "path": "agent-index.html",
          "law": "A2_not_recommended_canvas",
          "level": "advisory",
          "line": 13,
          "detail": "decoded 1280x720, recommended social-card canvas is 1200x630 for https://jonathonhendersonphd.com/media/reel-poster.webp"
        },
        {
          "path": "agent-zombie-trace-walkthrough.html",
          "law": "A1_no_declared_dims",
          "level": "advisory",
          "line": 13,
          "detail": "og:image https://jonathonhendersonphd.com/media/videos/otel-genai-trace-silent-zombie-30s.webp (1280x720) ships no og:image:width/og:image:height"
        },
        {
          "path": "agent-zombie-trace-walkthrough.html",
          "law": "A2_not_recommended_canvas",
          "level": "advisory",
          "line": 13,
          "detail": "decoded 1280x720, recommended social-card canvas is 1200x630 for https://jonathonhendersonphd.com/media/videos/otel-genai-trace-silent-zombie-30s.webp"
        },
        {
          "path": "agent-zombie-trace-waterfall-demo.html",
          "law": "A1_no_declared_dims",
          "level": "advisory",
          "line": 13,
          "detail": "og:image https://jonathonhendersonphd.com/media/videos/otel-genai-trace-silent-zombie-30s.webp (1280x720) ships no og:image:width/og:image:height"
        },
        {
          "path": "agent-zombie-trace-waterfall-demo.html",
          "law": "A2_not_recommended_canvas",
          "level": "advisory",
          "line": 13,
          "detail": "decoded 1280x720, recommended social-card canvas is 1200x630 for https://jonathonhendersonphd.com/media/videos/otel-genai-trace-silent-zombie-30s.webp"
        },
        {
          "path": "architecture.html",
          "law": "A1_no_declared_dims",
          "level": "advisory",
          "line": 1,
          "detail": "og:image https://jonathonhendersonphd.com/media/reel-poster.webp (1280x720) ships no og:image:width/og:image:height"
        },
        {
          "path": "architecture.html",
          "law": "A2_not_recommended_canvas",
          "level": "advisory",
          "line": 1,
          "detail": "decoded 1280x720, recommended social-card canvas is 1200x630 for https://jonathonhendersonphd.com/media/reel-poster.webp"
        },
        {
          "path": "audit-sample-deliverable.html",
          "law": "A1_no_declared_dims",
          "level": "advisory",
          "line": 13,
          "detail": "og:image https://jonathonhendersonphd.com/media/reel-poster.webp (1280x720) ships no og:image:width/og:image:height"
        },
        {
          "path": "audit-sample-deliverable.html",
          "law": "A2_not_recommended_canvas",
          "level": "advisory",
          "line": 13,
          "detail": "decoded 1280x720, recommended social-card canvas is 1200x630 for https://jonathonhendersonphd.com/media/reel-poster.webp"
        },
        {
          "path": "audit-scope-estimator.html",
          "law": "A1_no_declared_dims",
          "level": "advisory",
          "line": 12,
          "detail": "og:image https://jonathonhendersonphd.com/media/reel-poster.webp (1280x720) ships no og:image:width/og:image:height"
        },
        {
          "path": "audit-scope-estimator.html",
          "law": "A2_not_recommended_canvas",
          "level": "advisory",
          "line": 12,
          "detail": "decoded 1280x720, recommended social-card canvas is 1200x630 for https://jonathonhendersonphd.com/media/reel-poster.webp"
        },
        {
          "path": "audit-sow.html",
          "law": "A1_no_declared_dims",
          "level": "advisory",
          "line": 13,
          "detail": "og:image https://jonathonhendersonphd.com/media/reel-poster.webp (1280x720) ships no og:image:width/og:image:height"
        },
        {
          "path": "audit-sow.html",
          "law": "A2_not_recommended_canvas",
          "level": "advisory",
          "line": 13,
          "detail": "decoded 1280x720, recommended social-card canvas is 1200x630 for https://jonathonhendersonphd.com/media/reel-poster.webp"
        },
        {
          "path": "audit-sprint.html",
          "law": "A1_no_declared_dims",
          "level": "advisory",
          "line": 13,
          "detail": "og:image https://jonathonhendersonphd.com/media/reel-poster.webp (1280x720) ships no og:image:width/og:image:height"
        },
        {
          "path": "audit-sprint.html",
          "law": "A2_not_recommended_canvas",
          "level": "advisory",
          "line": 13,
          "detail": "decoded 1280x720, recommended social-card canvas is 1200x630 for https://jonathonhendersonphd.com/media/reel-poster.webp"
        }
      ]
    },
    "social_card_completeness_w248": {
      "sitemap_locs": 112,
      "unmapped_locs": 0,
      "public_pages_count": 112,
      "by_law": {
        "C1": 0,
        "C2": 0,
        "C3": 0,
        "C4": 0,
        "C5": 0
      },
      "findings_count": 0,
      "advisories_count": 9,
      "shared_groups": [
        {
          "law": "X1",
          "kind": "og_image_shared",
          "count": 36,
          "value": "https://jonathonhendersonphd.com/media/reel-poster.webp",
          "pages_preview": [
            "agent-index.html",
            "architecture.html",
            "audit-sample-deliverable.html",
            "audit-scope-estimator.html"
          ]
        },
        {
          "law": "X1",
          "kind": "og_image_shared",
          "count": 2,
          "value": "https://jonathonhendersonphd.com/media/videos/adversarial-guardrail-rag-eval-30s.webp",
          "pages_preview": [
            "adversarial-guardrail-rag-eval.html",
            "rag-attack-matrix.html"
          ]
        },
        {
          "law": "X1",
          "kind": "og_image_shared",
          "count": 2,
          "value": "https://jonathonhendersonphd.com/media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.webp",
          "pages_preview": [
            "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
            "rag-fuzz-playground.html"
          ]
        },
        {
          "law": "X1",
          "kind": "og_image_shared",
          "count": 2,
          "value": "https://jonathonhendersonphd.com/media/videos/eval-benchmark-reproducibility-30s.webp",
          "pages_preview": [
            "eval-benchmark-reproducibility.html",
            "judge-drift-kappa-demo.html"
          ]
        },
        {
          "law": "X1",
          "kind": "og_image_shared",
          "count": 3,
          "value": "https://jonathonhendersonphd.com/media/videos/eval-monitor-studio-30s.webp",
          "pages_preview": [
            "eval-monitor-studio.html",
            "judge-drift-check-walkthrough.html",
            "rag-injection-fuzz-walkthrough.html"
          ]
        },
        {
          "law": "X1",
          "kind": "og_image_shared",
          "count": 2,
          "value": "https://jonathonhendersonphd.com/media/videos/jepa-world-model-latent-prediction-eval-30s.webp",
          "pages_preview": [
            "jepa-occlusion-probe-walkthrough.html",
            "jepa-world-model-latent-prediction-eval.html"
          ]
        },
        {
          "law": "X1",
          "kind": "og_image_shared",
          "count": 3,
          "value": "https://jonathonhendersonphd.com/media/videos/otel-genai-trace-silent-zombie-30s.webp",
          "pages_preview": [
            "agent-zombie-trace-walkthrough.html",
            "agent-zombie-trace-waterfall-demo.html",
            "otel-genai-trace-silent-zombie.html"
          ]
        },
        {
          "law": "X1",
          "kind": "og_image_shared",
          "count": 2,
          "value": "https://jonathonhendersonphd.com/media/videos/rdna4-moe-speculative-inference-failover-30s.webp",
          "pages_preview": [
            "case-studies/rdna4-moe-speculative-inference-failover.html",
            "kv-slo-simulator.html"
          ]
        },
        {
          "law": "X1",
          "kind": "og_image_shared",
          "count": 2,
          "value": "https://jonathonhendersonphd.com/media/videos/zero-flicker-viseme-motion-graph-avatar-30s.webp",
          "pages_preview": [
            "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
            "h3-clip-showcase.html"
          ]
        }
      ],
      "clean": true
    },
    "html_img_lazy_audit": {
      "census": {
        "html_files": 120,
        "img_tags": 109,
        "lazy": 94,
        "eager": 6,
        "no_loading_attr": 9,
        "decoding_async": 101,
        "decoding_sync": 6,
        "decoding_auto": 0,
        "no_decoding_attr": 2,
        "fetchpriority_set": 7,
        "external_src": 5,
        "heroes": 15
      },
      "counts": {
        "errors": 17,
        "advisories": 2,
        "total": 19
      },
      "by_law": {
        "L2_hero_lazy": 11,
        "L1_lazy_missing": 6,
        "A1_no_decoding": 2
      },
      "findings": [
        {
          "level": "error",
          "law": "L2_hero_lazy",
          "path": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
          "line": 86,
          "detail": "the first content <img> is loading=\"lazy\" - if it is the LCP hero, lazy defers its paint; use eager + fetchpriority"
        },
        {
          "level": "error",
          "law": "L2_hero_lazy",
          "path": "architecture-map.html",
          "line": 269,
          "detail": "the first content <img> is loading=\"lazy\" - if it is the LCP hero, lazy defers its paint; use eager + fetchpriority"
        },
        {
          "level": "error",
          "law": "L2_hero_lazy",
          "path": "citation-entailment-pareto.html",
          "line": 74,
          "detail": "the first content <img> is loading=\"lazy\" - if it is the LCP hero, lazy defers its paint; use eager + fetchpriority"
        },
        {
          "level": "error",
          "law": "L2_hero_lazy",
          "path": "coding-rl-verifiable-rewards-eval.html",
          "line": 89,
          "detail": "the first content <img> is loading=\"lazy\" - if it is the LCP hero, lazy defers its paint; use eager + fetchpriority"
        },
        {
          "level": "error",
          "law": "L2_hero_lazy",
          "path": "h3-social-gallery.html",
          "line": 108,
          "detail": "the first content <img> is loading=\"lazy\" - if it is the LCP hero, lazy defers its paint; use eager + fetchpriority"
        },
        {
          "level": "error",
          "law": "L1_lazy_missing",
          "path": "index.html",
          "line": 928,
          "detail": "non-hero <img> has no loading attribute - below-the-fold images should ship loading=\"lazy\""
        },
        {
          "level": "error",
          "law": "L1_lazy_missing",
          "path": "jepa-vs-llm-eval-translation-matrix.html",
          "line": 1035,
          "detail": "non-hero <img> has no loading attribute - below-the-fold images should ship loading=\"lazy\""
        },
        {
          "level": "advisory",
          "law": "A1_no_decoding",
          "path": "jepa-vs-llm-eval-translation-matrix.html",
          "line": 1035,
          "detail": "<img> omits decoding (async is the usual choice for content photos)"
        },
        {
          "level": "error",
          "law": "L1_lazy_missing",
          "path": "jepa-vs-llm-eval-translation-matrix.html",
          "line": 1043,
          "detail": "non-hero <img> has no loading attribute - below-the-fold images should ship loading=\"lazy\""
        },
        {
          "level": "error",
          "law": "L1_lazy_missing",
          "path": "jepa-vs-llm-eval-translation-matrix.html",
          "line": 1051,
          "detail": "non-hero <img> has no loading attribute - below-the-fold images should ship loading=\"lazy\""
        },
        {
          "level": "error",
          "law": "L1_lazy_missing",
          "path": "jepa-vs-llm-eval-translation-matrix.html",
          "line": 1059,
          "detail": "non-hero <img> has no loading attribute - below-the-fold images should ship loading=\"lazy\""
        },
        {
          "level": "error",
          "law": "L2_hero_lazy",
          "path": "jepa-vs-llm-eval-translation-matrix.html",
          "line": 1158,
          "detail": "the first content <img> is loading=\"lazy\" - if it is the LCP hero, lazy defers its paint; use eager + fetchpriority"
        },
        {
          "level": "error",
          "law": "L2_hero_lazy",
          "path": "jepa-world-model-latent-prediction-eval.html",
          "line": 86,
          "detail": "the first content <img> is loading=\"lazy\" - if it is the LCP hero, lazy defers its paint; use eager + fetchpriority"
        },
        {
          "level": "error",
          "law": "L2_hero_lazy",
          "path": "live-3toad-moe-kv-slo.html",
          "line": 120,
          "detail": "the first content <img> is loading=\"lazy\" - if it is the LCP hero, lazy defers its paint; use eager + fetchpriority"
        },
        {
          "level": "error",
          "law": "L2_hero_lazy",
          "path": "pass-at-k-confidence-bands.html",
          "line": 74,
          "detail": "the first content <img> is loading=\"lazy\" - if it is the LCP hero, lazy defers its paint; use eager + fetchpriority"
        },
        {
          "level": "error",
          "law": "L2_hero_lazy",
          "path": "test-time-compute-memory-eval.html",
          "line": 86,
          "detail": "the first content <img> is loading=\"lazy\" - if it is the LCP hero, lazy defers its paint; use eager + fetchpriority"
        },
        {
          "level": "error",
          "law": "L2_hero_lazy",
          "path": "test-time-compute-verifier-eval.html",
          "line": 86,
          "detail": "the first content <img> is loading=\"lazy\" - if it is the LCP hero, lazy defers its paint; use eager + fetchpriority"
        },
        {
          "level": "error",
          "law": "L1_lazy_missing",
          "path": "videos.html",
          "line": 129,
          "detail": "non-hero <img> has no loading attribute - below-the-fold images should ship loading=\"lazy\""
        },
        {
          "level": "advisory",
          "law": "A1_no_decoding",
          "path": "videos.html",
          "line": 129,
          "detail": "<img> omits decoding (async is the usual choice for content photos)"
        }
      ]
    },
    "img_loading_attrs_w113": {
      "pages": 120,
      "imgs": 107,
      "fragments_skipped": 1,
      "errors": 9,
      "advisories": 18,
      "by_law": {
        "A1": 10,
        "A2": 1,
        "A3": 3,
        "A5": 4,
        "L5": 9
      },
      "clean": false,
      "error_list": [
        {
          "law": "L5",
          "page": "index.html",
          "line": 834,
          "detail": "<img media/charts/coding-rl-eval/charts/reward_hac...> reserves 760x440 (ratio 1.727) but the file is 936x374 (ratio 2.503); dev 31.0% > 5% -> CLS after decode"
        },
        {
          "law": "L5",
          "page": "index.html",
          "line": 841,
          "detail": "<img media/charts/coding-rl-eval/charts/mutation_k...> reserves 760x440 (ratio 1.727) but the file is 976x429 (ratio 2.275); dev 24.1% > 5% -> CLS after decode"
        },
        {
          "law": "L5",
          "page": "index.html",
          "line": 855,
          "detail": "<img media/charts/jepa-world-model-eval/chart_jepa...> reserves 760x440 (ratio 1.727) but the file is 864x590 (ratio 1.464); dev 18.0% > 5% -> CLS after decode"
        },
        {
          "law": "L5",
          "page": "index.html",
          "line": 862,
          "detail": "<img media/charts/moe-kv-slo-eval/charts/chart_con...> reserves 760x440 (ratio 1.727) but the file is 576x360 (ratio 1.600); dev 8.0% > 5% -> CLS after decode"
        },
        {
          "law": "L5",
          "page": "index.html",
          "line": 876,
          "detail": "<img media/charts/test-time-compute-memory-eval/ch...> reserves 760x440 (ratio 1.727) but the file is 944x386 (ratio 2.446); dev 29.4% > 5% -> CLS after decode"
        },
        {
          "law": "L5",
          "page": "index.html",
          "line": 883,
          "detail": "<img media/charts/test-time-compute-memory-eval/ch...> reserves 760x440 (ratio 1.727) but the file is 944x386 (ratio 2.446); dev 29.4% > 5% -> CLS after decode"
        },
        {
          "law": "L5",
          "page": "index.html",
          "line": 897,
          "detail": "<img media/charts/guardrail-injection-precision-re...> reserves 760x440 (ratio 1.727) but the file is 792x331 (ratio 2.393); dev 27.8% > 5% -> CLS after decode"
        },
        {
          "law": "L5",
          "page": "index.html",
          "line": 904,
          "detail": "<img media/charts/adversarial-guardrail-rag-eval/g...> reserves 760x440 (ratio 1.727) but the file is 878x590 (ratio 1.488); dev 16.1% > 5% -> CLS after decode"
        },
        {
          "law": "L5",
          "page": "index.html",
          "line": 911,
          "detail": "<img media/charts/citation-entailment-pareto/citat...> reserves 760x440 (ratio 1.727) but the file is 835x346 (ratio 2.413); dev 28.4% > 5% -> CLS after decode"
        }
      ]
    },
    "portfolio_img_budget_w124": {
      "census": {
        "a1_conversion_upside_bytes": 867533,
        "a3_duplicate_bytes": 0,
        "budget_kib": 256,
        "by_format": {
          "ico": {
            "bytes": 5328,
            "files": 1
          },
          "jpeg": {
            "bytes": 203831,
            "files": 1
          },
          "png": {
            "bytes": 6090682,
            "files": 68
          },
          "webp": {
            "bytes": 1744020,
            "files": 48
          }
        },
        "e1_excess_bytes": 272726,
        "e2_excess_bytes": 4816,
        "hash_dedup_enabled": true,
        "image_files": 118,
        "largest_bytes": 334951,
        "median_bytes": 53325,
        "over_budget": 4,
        "reclaimable_bytes": 4816,
        "reclaimable_pct": 0.06,
        "total_bytes": 8043861,
        "total_human": "7.67 MiB",
        "vectors_skipped": 16,
        "with_dimensions": 118,
        "without_dimensions": 0
      },
      "by_law": {
        "A1_modern_format_candidate": 5,
        "E1_over_byte_budget": 4,
        "E2_inefficient_bytes_per_pixel": 1
      },
      "errors": [
        {
          "bytes_at_fault": 72807,
          "detail": "327.1 KiB > 256 KiB budget (+71.1 KiB, png, 1200x630 pixels)",
          "law": "E1_over_byte_budget",
          "path": "media/social/og/oss-tools-status.png"
        },
        {
          "bytes_at_fault": 70311,
          "detail": "324.7 KiB > 256 KiB budget (+68.7 KiB, png, 1200x630 pixels)",
          "law": "E1_over_byte_budget",
          "path": "media/social/og/oss-tools-hub.png"
        },
        {
          "bytes_at_fault": 68122,
          "detail": "322.5 KiB > 256 KiB budget (+66.5 KiB, png, 1200x630 pixels)",
          "law": "E1_over_byte_budget",
          "path": "media/social/og/mcp-firewall-scan-walkthrough.png"
        },
        {
          "bytes_at_fault": 61486,
          "detail": "316.0 KiB > 256 KiB budget (+60.0 KiB, png, 1200x630 pixels)",
          "law": "E1_over_byte_budget",
          "path": "media/social/og/oss-tools-rag-attack-matrix.png"
        },
        {
          "bytes_at_fault": 4816,
          "detail": "5.2 KiB at 20.812 B/px vs ico target 2.000 B/px -> est. 4.7 KiB reclaimable (16x16)",
          "law": "E2_inefficient_bytes_per_pixel",
          "path": "favicon.ico"
        }
      ],
      "advisories": [
        {
          "bytes_at_fault": 208951,
          "detail": "png -> AVIF target ratio est. 204.1 KiB reclaimable (1200x630, 0.443 B/px)",
          "law": "A1_modern_format_candidate",
          "path": "media/social/og/oss-tools-status.png"
        },
        {
          "bytes_at_fault": 206455,
          "detail": "png -> AVIF target ratio est. 201.6 KiB reclaimable (1200x630, 0.440 B/px)",
          "law": "A1_modern_format_candidate",
          "path": "media/social/og/oss-tools-hub.png"
        },
        {
          "bytes_at_fault": 204266,
          "detail": "png -> AVIF target ratio est. 199.5 KiB reclaimable (1200x630, 0.437 B/px)",
          "law": "A1_modern_format_candidate",
          "path": "media/social/og/mcp-firewall-scan-walkthrough.png"
        },
        {
          "bytes_at_fault": 197630,
          "detail": "png -> AVIF target ratio est. 193.0 KiB reclaimable (1200x630, 0.428 B/px)",
          "law": "A1_modern_format_candidate",
          "path": "media/social/og/oss-tools-rag-attack-matrix.png"
        },
        {
          "bytes_at_fault": 50231,
          "detail": "png -> AVIF target ratio est. 49.1 KiB reclaimable (1200x630, 0.233 B/px)",
          "law": "A1_modern_format_candidate",
          "path": "media/social/og/rag-grounding-lab.png"
        }
      ],
      "top_ranking": [
        {
          "bpp": 0.443,
          "bytes": 334951,
          "excess_bytes": 0,
          "format": "png",
          "frames": 1,
          "human": "327.1 KiB",
          "path": "media/social/og/oss-tools-status.png",
          "pixels": 756000
        },
        {
          "bpp": 0.44,
          "bytes": 332455,
          "excess_bytes": 0,
          "format": "png",
          "frames": 1,
          "human": "324.7 KiB",
          "path": "media/social/og/oss-tools-hub.png",
          "pixels": 756000
        },
        {
          "bpp": 0.437,
          "bytes": 330266,
          "excess_bytes": 0,
          "format": "png",
          "frames": 1,
          "human": "322.5 KiB",
          "path": "media/social/og/mcp-firewall-scan-walkthrough.png",
          "pixels": 756000
        },
        {
          "bpp": 0.428,
          "bytes": 323630,
          "excess_bytes": 0,
          "format": "png",
          "frames": 1,
          "human": "316.0 KiB",
          "path": "media/social/og/oss-tools-rag-attack-matrix.png",
          "pixels": 756000
        }
      ]
    },
    "portfolio_poster_ratio_w122": {
      "census": {
        "by_format": {
          "webp": 34
        },
        "candidates_scanned": 3,
        "candidates_unreferenced": 2,
        "deviation_pct_max": 2.5,
        "escaping_refs": 0,
        "external_or_inline_refs": 0,
        "files_judged": 34,
        "files_matching": 33,
        "files_missing": 0,
        "files_off_ratio": 1,
        "headers_unparseable": 0,
        "html_pages_scanned": 120,
        "non_raster_named_poster": 0,
        "posters_referenced": 55,
        "unique_files": 34,
        "video_tags": 56
      },
      "counts": {
        "advisories": 2,
        "errors": 1
      },
      "target_ratio": "1.777778",
      "tolerance_pct": 2.0,
      "errors": [
        {
          "detail": "832x480 = 1.7333, 2.50% off 1.7778 (tolerance 2.0%); referenced by mcp-firewall-scan-walkthrough.html:209 (+1 more ref)",
          "law": "E1",
          "line": null,
          "path": "media/videos/mcp-firewall-scan-h3-hook-12s.webp"
        }
      ],
      "advisories": [
        {
          "detail": "poster-named media file referenced by no <video> poster attribute",
          "law": "A1",
          "line": null,
          "path": "media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.jpg"
        },
        {
          "detail": "poster-named media file referenced by no <video> poster attribute",
          "law": "A1",
          "line": null,
          "path": "media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.webp"
        }
      ]
    },
    "portfolio_canvas_dpr_w127": {
      "census": {
        "a1_dpr_uncapped": 0,
        "a2_no_handler": 0,
        "a3_not_resize_aware": 0,
        "canvas_elements": 3,
        "canvas_non_2d_only": 0,
        "canvas_with_handler": 3,
        "canvas_with_id": 3,
        "canvas_without_id": 0,
        "contexts_2d": 3,
        "contexts_non_2d": 0,
        "created_canvas_files": 0,
        "created_canvases_judged": 0,
        "css_blobs": 115,
        "css_files": 56,
        "css_scaled_canvases": 3,
        "dpr_read_files": 2,
        "e1_static_backing": 1,
        "e2_no_dpr": 0,
        "e3_no_transform": 0,
        "handler_files": 2,
        "source_files": 222
      },
      "findings": [
        {
          "canvas": "hero-constellation",
          "detail": "handler draws to the canvas but never assigns its width/height, so the backing store stays at the attribute size and the bitmap is resampled. CSS scales the box: landing.css: body.landing-page #hero-constellation { width:100% }",
          "file": "landing.js",
          "law": "E1_canvas_backing_store_static",
          "level": "error",
          "line": 97,
          "page": "index.html"
        }
      ]
    },
    "html_inline_js_size_w283": {
      "pages": 120,
      "pages_with_inline_js": 116,
      "executing_blocks": 171,
      "data_blocks": 142,
      "external_scripts": 238,
      "corpus_exec_bytes": 569648,
      "corpus_data_bytes": 503361,
      "corpus_total_bytes": 1073009,
      "corpus_wire_bytes": 332675,
      "findings_by_code": {
        "S3": 65,
        "S1": 22
      },
      "verdict": "WATCH",
      "top_pages": [
        {
          "page": "site/oss-tools-hub.html",
          "exec_bytes": 56764,
          "data_bytes": 38051,
          "total_bytes": 94815,
          "wire_bytes": 27166,
          "largest_bytes": 12715,
          "largest_pct": 22.4,
          "exec_pct_of_corpus": 10.0,
          "cum_exec_pct": 10.0,
          "exec_blocks": 8,
          "data_blocks": 8
        },
        {
          "page": "site/case-studies/streaming-voice-vision-taint-a11y-verification.html",
          "exec_bytes": 44860,
          "data_bytes": 1266,
          "total_bytes": 46126,
          "wire_bytes": 13550,
          "largest_bytes": 24189,
          "largest_pct": 53.9,
          "exec_pct_of_corpus": 7.9,
          "cum_exec_pct": 17.8,
          "exec_blocks": 4,
          "data_blocks": 1
        },
        {
          "page": "site/jepa-vs-llm-eval-translation-matrix.html",
          "exec_bytes": 42460,
          "data_bytes": 945,
          "total_bytes": 43405,
          "wire_bytes": 12591,
          "largest_bytes": 42186,
          "largest_pct": 99.4,
          "exec_pct_of_corpus": 7.5,
          "cum_exec_pct": 25.3,
          "exec_blocks": 2,
          "data_blocks": 1
        },
        {
          "page": "site/case-studies/unified-kv-vulkan-inference-recovery.html",
          "exec_bytes": 36715,
          "data_bytes": 1082,
          "total_bytes": 37797,
          "wire_bytes": 10204,
          "largest_bytes": 24189,
          "largest_pct": 65.9,
          "exec_pct_of_corpus": 6.4,
          "cum_exec_pct": 31.7,
          "exec_blocks": 4,
          "data_blocks": 1
        },
        {
          "page": "site/case-studies/zero-flicker-viseme-motion-graph-avatar.html",
          "exec_bytes": 36392,
          "data_bytes": 1142,
          "total_bytes": 37534,
          "wire_bytes": 10652,
          "largest_bytes": 24189,
          "largest_pct": 66.5,
          "exec_pct_of_corpus": 6.4,
          "cum_exec_pct": 38.1,
          "exec_blocks": 4,
          "data_blocks": 1
        },
        {
          "page": "site/audit-sow.html",
          "exec_bytes": 32214,
          "data_bytes": 480,
          "total_bytes": 32694,
          "wire_bytes": 10296,
          "largest_bytes": 31284,
          "largest_pct": 97.1,
          "exec_pct_of_corpus": 5.7,
          "cum_exec_pct": 43.8,
          "exec_blocks": 3,
          "data_blocks": 1
        },
        {
          "page": "site/audit.html",
          "exec_bytes": 28961,
          "data_bytes": 2978,
          "total_bytes": 31939,
          "wire_bytes": 8981,
          "largest_bytes": 24189,
          "largest_pct": 83.5,
          "exec_pct_of_corpus": 5.1,
          "cum_exec_pct": 48.9,
          "exec_blocks": 4,
          "data_blocks": 1
        },
        {
          "page": "site/case-studies/rdna4-moe-speculative-inference-failover.html",
          "exec_bytes": 28786,
          "data_bytes": 1200,
          "total_bytes": 29986,
          "wire_bytes": 8393,
          "largest_bytes": 24189,
          "largest_pct": 84.0,
          "exec_pct_of_corpus": 5.1,
          "cum_exec_pct": 53.9,
          "exec_blocks": 4,
          "data_blocks": 1
        },
        {
          "page": "site/case-studies/qwen4-3toad-mtp-cache-agent914.html",
          "exec_bytes": 25980,
          "data_bytes": 1338,
          "total_bytes": 27318,
          "wire_bytes": 7605,
          "largest_bytes": 24189,
          "largest_pct": 93.1,
          "exec_pct_of_corpus": 4.6,
          "cum_exec_pct": 58.5,
          "exec_blocks": 3,
          "data_blocks": 1
        },
        {
          "page": "site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
          "exec_bytes": 25617,
          "data_bytes": 1062,
          "total_bytes": 26679,
          "wire_bytes": 7342,
          "largest_bytes": 24189,
          "largest_pct": 94.4,
          "exec_pct_of_corpus": 4.5,
          "cum_exec_pct": 63.0,
          "exec_blocks": 3,
          "data_blocks": 1
        },
        {
          "page": "site/audit-scope-estimator.html",
          "exec_bytes": 15348,
          "data_bytes": 402,
          "total_bytes": 15750,
          "wire_bytes": 5070,
          "largest_bytes": 9475,
          "largest_pct": 61.7,
          "exec_pct_of_corpus": 2.7,
          "cum_exec_pct": 65.7,
          "exec_blocks": 2,
          "data_blocks": 1
        },
        {
          "page": "site/architecture-map.html",
          "exec_bytes": 14245,
          "data_bytes": 2077,
          "total_bytes": 16322,
          "wire_bytes": 4029,
          "largest_bytes": 14245,
          "largest_pct": 100.0,
          "exec_pct_of_corpus": 2.5,
          "cum_exec_pct": 68.2,
          "exec_blocks": 1,
          "data_blocks": 1
        }
      ]
    },
    "portfolio_inline_js_w272": {
      "pages_scanned": 120,
      "pages_with_inline_js": 79,
      "pages_with_errors": 19,
      "executed_blocks": 171,
      "data_blocks": 142,
      "js_bytes_total": 569648,
      "data_bytes_total": 503361,
      "redundant_bytes_distributed": 168274,
      "findings_by_code": {
        "A3": 6,
        "J1": 25,
        "J2": 11,
        "J3": 3
      },
      "budgets": {
        "dup_min": 2048,
        "max_block": 8192,
        "max_page": 14336
      },
      "duplicates": [
        {
          "bytes": 24189,
          "count": 7,
          "pages": [
            "audit.html",
            "case-studies/qwen4-3toad-mtp-cache-agent914.html",
            "case-studies/rdna4-moe-speculative-inference-failover.html",
            "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
            "case-studies/streaming-voice-vision-taint-a11y-verification.html",
            "case-studies/unified-kv-vulkan-inference-recovery.html",
            "case-studies/zero-flicker-viseme-motion-graph-avatar.html"
          ],
          "waste_bytes": 145134
        },
        {
          "bytes": 12715,
          "count": 2,
          "pages": [
            "judge-drift-rubric-tiebreak-explorer.html",
            "oss-tools-hub.html"
          ],
          "waste_bytes": 12715
        },
        {
          "bytes": 10425,
          "count": 2,
          "pages": [
            "jepa-collapse-curve-demo.html",
            "oss-tools-hub.html"
          ],
          "waste_bytes": 10425
        }
      ]
    },
    "portfolio_script_defer_w279": {
      "pages": 120,
      "pages_with_head": 119,
      "totals": {
        "async": 0,
        "blocking": 91,
        "body": 325,
        "classic": 409,
        "data": 142,
        "defer": 147,
        "head": 84,
        "inert": 0,
        "inline": 171,
        "module": 0,
        "nomodule": 0,
        "scripts": 409,
        "with_src": 238
      },
      "blocking_src_count": 69,
      "findings_by_code": {
        "S2": 91
      },
      "findings_total": 91,
      "verdict": "WARN",
      "top_blocking_srcs": [
        {
          "src": "site-search-index.js",
          "count": 12,
          "pages": 12,
          "worst": "body",
          "kind": "local"
        },
        {
          "src": "site-search.js",
          "count": 12,
          "pages": 12,
          "worst": "body",
          "kind": "local"
        },
        {
          "src": "a11y-landmark-motion-lab-data.js",
          "count": 1,
          "pages": 1,
          "worst": "body",
          "kind": "local"
        },
        {
          "src": "a11y-landmark-motion-lab.js",
          "count": 1,
          "pages": 1,
          "worst": "body",
          "kind": "local"
        },
        {
          "src": "agent-safety-lab-data.js",
          "count": 1,
          "pages": 1,
          "worst": "body",
          "kind": "local"
        },
        {
          "src": "agent-safety-lab.js",
          "count": 1,
          "pages": 1,
          "worst": "body",
          "kind": "local"
        },
        {
          "src": "agent-trajectory-lab-data.js",
          "count": 1,
          "pages": 1,
          "worst": "body",
          "kind": "local"
        },
        {
          "src": "agent-trajectory-lab.js",
          "count": 1,
          "pages": 1,
          "worst": "body",
          "kind": "local"
        },
        {
          "src": "asset-budget-citation-lab-data.js",
          "count": 1,
          "pages": 1,
          "worst": "body",
          "kind": "local"
        },
        {
          "src": "asset-budget-citation-lab.js",
          "count": 1,
          "pages": 1,
          "worst": "body",
          "kind": "local"
        },
        {
          "src": "benchmark-playgrounds-data.js",
          "count": 1,
          "pages": 1,
          "worst": "body",
          "kind": "local"
        },
        {
          "src": "benchmark-playgrounds.js",
          "count": 1,
          "pages": 1,
          "worst": "body",
          "kind": "local"
        },
        {
          "src": "calibration-pareto-lab-data.js",
          "count": 1,
          "pages": 1,
          "worst": "body",
          "kind": "local"
        },
        {
          "src": "calibration-pareto-lab.js",
          "count": 1,
          "pages": 1,
          "worst": "body",
          "kind": "local"
        },
        {
          "src": "case-study-taxonomy-lab-data.js",
          "count": 1,
          "pages": 1,
          "worst": "body",
          "kind": "local"
        },
        {
          "src": "case-study-taxonomy-lab.js",
          "count": 1,
          "pages": 1,
          "worst": "body",
          "kind": "local"
        }
      ]
    }
  }
};
