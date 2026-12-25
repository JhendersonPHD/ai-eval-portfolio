// mobile-cls-weight-a11y-lab-data.js — PF-40 / W85-2 offline data bundle.
// Schema: l3-portfolio/mobile-cls-weight-a11y-lab-data/v1.
// Sources: 14 read-only stdlib CLI auditors in scripts/ (6,714 lines, 274,425 bytes)
// plus reports/contrast-pair-audit.json (W181 fixture) and live PF-40 palette check.
// Note: // line comments only (no block comments anywhere in this file).
// Zero external URLs, zero local home paths, zero raw mailto addresses, zero private IPs.
window.MOBILE_CLS_WEIGHT_A11Y_DATA = {
  "schema": "l3-portfolio/mobile-cls-weight-a11y-lab-data/v1",
  "feature_id": "PF-40",
  "wave": "W85-2",
  "generated_date": "2026-12-25",
  "pii_paths": 0,
  "n_scripts": 14,
  "scripts_lines_total": 6714,
  "scripts_bytes_total": 274425,
  "census_note": {
    "site_html_scanned": 123,
    "includes_untracked_fragment": "site/page.html",
    "mobile_default_pages": 7,
    "contrast_fixture": "reports/contrast-pair-audit.json",
    "contrast_live_source": "PF-40 obsidian palette (live check_contrast_pairs.py run)",
    "resume_print_target": "runs/resume-print/cv.html",
    "note": "Pre-edit live CLI runs read 123 site/ HTML files (including pre-existing untracked 2-line CSS fragment site/page.html); check_mobile_390.py defaults to index.html + 6 case-studies (7 pages, 474 tap targets); check_contrast_pairs.py evaluates both the committed W181 fixture (reports/contrast-pair-audit.json, 8 pairs) and PF-40's obsidian dark palette (9 pairs); check_resume_print_budget.py audits runs/resume-print/cv.html."
  },
  "scripts": [
    {
      "name": "check_mobile_390.py",
      "dir": "scripts",
      "tag": "W55",
      "lines": 1445,
      "bytes": 49851,
      "rc": 0,
      "summary": "Offline 390px overflow & 44px tap-target cascade audit (7 default pages)",
      "cmd": "python3 scripts/check_mobile_390.py --json"
    },
    {
      "name": "check_page_asset_weight.py",
      "dir": "scripts",
      "tag": "W249",
      "lines": 382,
      "bytes": 17814,
      "rc": 1,
      "summary": "Per-page HTML/CSS/JS/image eager vs deferred Core Web Vitals budget",
      "cmd": "python3 scripts/check_page_asset_weight.py --json --quiet"
    },
    {
      "name": "check_asset_budgets.py",
      "dir": "scripts",
      "tag": "W239",
      "lines": 783,
      "bytes": 36753,
      "rc": 1,
      "summary": "Gzipped transfer-size, inline payload & duplicate block budget audit",
      "cmd": "python3 scripts/check_asset_budgets.py --json"
    },
    {
      "name": "check_asset_byte_budget.py",
      "dir": "scripts",
      "tag": "Byte",
      "lines": 447,
      "bytes": 19113,
      "rc": 1,
      "summary": "HTML media attribute & per-element/per-page media byte ceilings",
      "cmd": "python3 scripts/check_asset_byte_budget.py --json"
    },
    {
      "name": "check_img_lazy_loading.py",
      "dir": "scripts",
      "tag": "Lazy",
      "lines": 341,
      "bytes": 15395,
      "rc": 1,
      "summary": "Below-fold lazy-load, async-decode & hero LCP fetchpriority audit",
      "cmd": "python3 scripts/check_img_lazy_loading.py --json"
    },
    {
      "name": "check_img_lazy_cls.py",
      "dir": "scripts",
      "tag": "W345",
      "lines": 273,
      "bytes": 10771,
      "rc": 1,
      "summary": "Image lazy-loading & aspect-ratio CLS dimension audit",
      "cmd": "python3 scripts/check_img_lazy_cls.py --json"
    },
    {
      "name": "check_alt_coverage.py",
      "dir": "scripts",
      "tag": "Alt",
      "lines": 320,
      "bytes": 12892,
      "rc": 1,
      "summary": "Non-empty descriptive alt-text & width/height attribute gate",
      "cmd": "python3 scripts/check_alt_coverage.py --json"
    },
    {
      "name": "check_image_crop_fit.py",
      "dir": "scripts",
      "tag": "W173",
      "lines": 782,
      "bytes": 32968,
      "rc": 2,
      "summary": "Image aspect-ratio, cover crop & contain empty-area waste auditor",
      "cmd": "python3 scripts/check_image_crop_fit.py --json /tmp/crop.json"
    },
    {
      "name": "check_inline_svg_a11y.py",
      "dir": "scripts",
      "tag": "W175",
      "lines": 538,
      "bytes": 22557,
      "rc": 2,
      "summary": "Inline <svg> role, aria-label, title & aria-hidden accessibility audit",
      "cmd": "python3 scripts/check_inline_svg_a11y.py --json /tmp/svg.json"
    },
    {
      "name": "check_table_a11y.py",
      "dir": "scripts",
      "tag": "W341",
      "lines": 195,
      "bytes": 7977,
      "rc": 1,
      "summary": "Table <caption>/aria-label & <th scope> accessibility audit",
      "cmd": "python3 scripts/check_table_a11y.py --json"
    },
    {
      "name": "check_contrast_pairs.py",
      "dir": "scripts",
      "tag": "W181",
      "lines": 304,
      "bytes": 10613,
      "rc": 1,
      "summary": "WCAG 2.2 AA/AAA declared foreground/background pair checker",
      "cmd": "python3 scripts/check_contrast_pairs.py <pairs.md> --json /tmp/contrast.json"
    },
    {
      "name": "check_css_dupes.py",
      "dir": "scripts",
      "tag": "CSS",
      "lines": 336,
      "bytes": 13601,
      "rc": 2,
      "summary": "Corpus-wide unused CSS custom-property (D1) & duplicate block (D2) audit",
      "cmd": "python3 scripts/check_css_dupes.py --json"
    },
    {
      "name": "check_accessibility_labels.py",
      "dir": "scripts",
      "tag": "W326",
      "lines": 247,
      "bytes": 10757,
      "rc": 2,
      "summary": "Accessible-name audit for images, videos, controls & frames",
      "cmd": "python3 scripts/check_accessibility_labels.py --json /tmp/a11y.json"
    },
    {
      "name": "check_resume_print_budget.py",
      "dir": "scripts",
      "tag": "W339",
      "lines": 321,
      "bytes": 13363,
      "rc": 0,
      "summary": "Print CV page-budget, section line estimates & widows/orphans check",
      "cmd": "python3 scripts/check_resume_print_budget.py --json"
    }
  ],
  "mobile_390": {
    "viewport_px": 390,
    "min_tap_px": 44,
    "summary": {
      "by_rule": {},
      "clean": true,
      "hidden_surface_controls_checked": 11,
      "pages": 7,
      "tap_targets_checked": 474,
      "tap_targets_passed": 474,
      "violations": 0
    },
    "pages": [
      {
        "page": "index.html",
        "tap_checked": 262,
        "tap_passed": 262,
        "min_height_px": 44.0,
        "min_width_px": 44.0,
        "hidden_checked": 11,
        "fixed_candidates": 30,
        "clamped": 16,
        "contained": 14,
        "violations": 0
      },
      {
        "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "tap_checked": 37,
        "tap_passed": 37,
        "min_height_px": 46.0,
        "min_width_px": 44.0,
        "hidden_checked": 0,
        "fixed_candidates": 5,
        "clamped": 2,
        "contained": 3,
        "violations": 0
      },
      {
        "page": "case-studies/rdna4-moe-speculative-inference-failover.html",
        "tap_checked": 34,
        "tap_passed": 34,
        "min_height_px": 46.0,
        "min_width_px": 44.0,
        "hidden_checked": 0,
        "fixed_candidates": 4,
        "clamped": 2,
        "contained": 2,
        "violations": 0
      },
      {
        "page": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "tap_checked": 33,
        "tap_passed": 33,
        "min_height_px": 46.0,
        "min_width_px": 44.0,
        "hidden_checked": 0,
        "fixed_candidates": 3,
        "clamped": 2,
        "contained": 1,
        "violations": 0
      },
      {
        "page": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "tap_checked": 35,
        "tap_passed": 35,
        "min_height_px": 46.0,
        "min_width_px": 44.0,
        "hidden_checked": 0,
        "fixed_candidates": 3,
        "clamped": 2,
        "contained": 1,
        "violations": 0
      },
      {
        "page": "case-studies/unified-kv-vulkan-inference-recovery.html",
        "tap_checked": 37,
        "tap_passed": 37,
        "min_height_px": 46.0,
        "min_width_px": 44.0,
        "hidden_checked": 0,
        "fixed_candidates": 3,
        "clamped": 2,
        "contained": 1,
        "violations": 0
      },
      {
        "page": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "tap_checked": 36,
        "tap_passed": 36,
        "min_height_px": 46.0,
        "min_width_px": 44.0,
        "hidden_checked": 0,
        "fixed_candidates": 3,
        "clamped": 2,
        "contained": 1,
        "violations": 0
      }
    ]
  },
  "weights": {
    "page_asset_weight": {
      "max_asset_kb": 250,
      "max_eager_kb": 1024,
      "page_count": 123,
      "refs_total": 637,
      "unresolved_refs": 0,
      "distinct_assets": 298,
      "by_law": {
        "A1": 3,
        "P1": 1
      },
      "findings_count": 4,
      "advisories_count": 46,
      "findings": [
        {
          "page": "index.html",
          "law": "P1",
          "kind": "page_eager_over_budget",
          "asset": "",
          "asset_kind": "html",
          "bytes": 1275222
        },
        {
          "page": "jsonld-social-schema-lab.html",
          "law": "A1",
          "kind": "eager_asset_over_limit",
          "asset": "jsonld-social-schema-lab-data.js",
          "asset_kind": "js",
          "bytes": 280036
        },
        {
          "page": "otel-genai-trace-silent-zombie.html",
          "law": "A1",
          "kind": "eager_asset_over_limit",
          "asset": "ot-span-sim-data.js",
          "asset_kind": "js",
          "bytes": 303564
        },
        {
          "page": "seo-route-budget-observatory.html",
          "law": "A1",
          "kind": "eager_asset_over_limit",
          "asset": "seo-route-budget-observatory-data.js",
          "asset_kind": "js",
          "bytes": 348889
        }
      ],
      "top_pages": [
        {
          "page": "index.html",
          "html": 266422,
          "inline": 71720,
          "css": 208096,
          "js": 245215,
          "image": 555489,
          "video": 0,
          "eager_total": 1275222,
          "deferred_total": 12145349,
          "refs": 53
        },
        {
          "page": "otel-genai-trace-silent-zombie.html",
          "html": 27624,
          "inline": 3147,
          "css": 117135,
          "js": 431798,
          "image": 98653,
          "video": 0,
          "eager_total": 675210,
          "deferred_total": 1179639,
          "refs": 16
        },
        {
          "page": "videos.html",
          "html": 198371,
          "inline": 77027,
          "css": 27351,
          "js": 90626,
          "image": 259078,
          "video": 0,
          "eager_total": 575426,
          "deferred_total": 1444112,
          "refs": 53
        },
        {
          "page": "seo-route-budget-observatory.html",
          "html": 30695,
          "inline": 1186,
          "css": 31089,
          "js": 481644,
          "image": 0,
          "video": 0,
          "eager_total": 543428,
          "deferred_total": 0,
          "refs": 6
        },
        {
          "page": "jsonld-social-schema-lab.html",
          "html": 26777,
          "inline": 1149,
          "css": 28751,
          "js": 392995,
          "image": 0,
          "video": 0,
          "eager_total": 448523,
          "deferred_total": 0,
          "refs": 6
        },
        {
          "page": "a11y-landmark-motion-lab.html",
          "html": 33467,
          "inline": 1083,
          "css": 32661,
          "js": 359827,
          "image": 0,
          "video": 0,
          "eager_total": 425955,
          "deferred_total": 0,
          "refs": 6
        },
        {
          "page": "oss-tools-hub.html",
          "html": 187110,
          "inline": 123376,
          "css": 120424,
          "js": 69532,
          "image": 26144,
          "video": 0,
          "eager_total": 403210,
          "deferred_total": 242258,
          "refs": 19
        },
        {
          "page": "cli-mobile-telemetry-lab.html",
          "html": 29962,
          "inline": 1086,
          "css": 29704,
          "js": 302671,
          "image": 0,
          "video": 0,
          "eager_total": 362337,
          "deferred_total": 0,
          "refs": 6
        },
        {
          "page": "web-governance-eval-lab.html",
          "html": 33721,
          "inline": 1035,
          "css": 33518,
          "js": 280805,
          "image": 0,
          "video": 0,
          "eager_total": 348044,
          "deferred_total": 0,
          "refs": 6
        },
        {
          "page": "semantic-html-csp-lab.html",
          "html": 33507,
          "inline": 1186,
          "css": 32579,
          "js": 279212,
          "image": 0,
          "video": 0,
          "eager_total": 345298,
          "deferred_total": 0,
          "refs": 6
        },
        {
          "page": "adversarial-guardrail-rag-eval.html",
          "html": 12632,
          "inline": 1109,
          "css": 107678,
          "js": 108381,
          "image": 110850,
          "video": 0,
          "eager_total": 339541,
          "deferred_total": 731330,
          "refs": 8
        },
        {
          "page": "eval-drift-judge-bias-explorer.html",
          "html": 12407,
          "inline": 1762,
          "css": 201981,
          "js": 123284,
          "image": 0,
          "video": 0,
          "eager_total": 337672,
          "deferred_total": 0,
          "refs": 6
        },
        {
          "page": "eval-monitor-studio.html",
          "html": 81302,
          "inline": 66892,
          "css": 133580,
          "js": 65498,
          "image": 41812,
          "video": 0,
          "eager_total": 322192,
          "deferred_total": 697564,
          "refs": 7
        },
        {
          "page": "playground.html",
          "html": 112350,
          "inline": 55851,
          "css": 126315,
          "js": 80083,
          "image": 0,
          "video": 0,
          "eager_total": 318748,
          "deferred_total": 0,
          "refs": 5
        },
        {
          "page": "tradeoff-calculator.html",
          "html": 30746,
          "inline": 17776,
          "css": 196691,
          "js": 86770,
          "image": 0,
          "video": 0,
          "eager_total": 314207,
          "deferred_total": 0,
          "refs": 3
        },
        {
          "page": "visual-qa-viewport-lab.html",
          "html": 34736,
          "inline": 960,
          "css": 30102,
          "js": 248332,
          "image": 0,
          "video": 0,
          "eager_total": 313170,
          "deferred_total": 0,
          "refs": 6
        },
        {
          "page": "meta-mcp-tool-discovery-firewall.html",
          "html": 27972,
          "inline": 2154,
          "css": 115008,
          "js": 79002,
          "image": 88460,
          "video": 0,
          "eager_total": 310442,
          "deferred_total": 5707954,
          "refs": 11
        },
        {
          "page": "proof-matrix.html",
          "html": 118266,
          "inline": 7652,
          "css": 103244,
          "js": 86770,
          "image": 0,
          "video": 0,
          "eager_total": 308280,
          "deferred_total": 0,
          "refs": 2
        }
      ]
    },
    "asset_budgets": {
      "budgets": {
        "dup_max_pages": 3,
        "dup_min_kb": 8,
        "max_compression_ratio": 0.6,
        "max_data_uri_attr_kb": 32,
        "max_data_uri_page_kb": 96,
        "max_inline_page_kb": 128,
        "max_inline_script_kb": 80,
        "max_inline_style_kb": 24,
        "max_page_transfer_kb": 192,
        "max_transfer_kb": 96,
        "min_compressible_kb": 8
      },
      "counts": {
        "data_uri_attrs": 5,
        "duplicate_candidate_blocks": 35,
        "external_refs_skipped": 0,
        "html_pages": 123,
        "js_css_files": 167,
        "unresolved_bundle_refs": 0
      },
      "totals": {
        "data_uri_attr_kb": 58.6,
        "inline_raw_kb": 1291.5,
        "js_css_raw_kb": 6486.5,
        "js_css_transfer_kb": 1286.2,
        "ratio": 0.198,
        "worst_data_uri_attr_kb": 58.6,
        "worst_data_uri_payload_kb": 23.0,
        "worst_file_transfer_kb": 75.4,
        "worst_page_transfer_kb": 187.2
      },
      "by_law": {
        "duplicate_inline_block": 1
      },
      "findings": [
        {
          "rule": "duplicate_inline_block",
          "file": "audit.html",
          "detail": "inline <script> block 23.6 KB identical on 7 pages [cebea5187508] > 3; 141.7 KB shipped redundantly (extract to one .js file) -> audit.html, case-studies/qwen4-3toad-mtp-cache-agen"
        }
      ],
      "top_pages": [
        {
          "page": "index.html",
          "page_transfer_kb": 187.2,
          "inline_script_kb": 69.0,
          "inline_style_kb": 1.1,
          "data_uri_kb": 0.0,
          "bundle_refs": 11,
          "inline_blocks": 13
        },
        {
          "page": "otel-genai-trace-silent-zombie.html",
          "page_transfer_kb": 149.8,
          "inline_script_kb": 2.0,
          "inline_style_kb": 1.1,
          "data_uri_kb": 0.0,
          "bundle_refs": 9,
          "inline_blocks": 4
        },
        {
          "page": "oss-tools-hub.html",
          "page_transfer_kb": 118.9,
          "inline_script_kb": 92.6,
          "inline_style_kb": 27.9,
          "data_uri_kb": 0.0,
          "bundle_refs": 17,
          "inline_blocks": 25
        },
        {
          "page": "jepa-vs-llm-eval-translation-matrix.html",
          "page_transfer_kb": 106.8,
          "inline_script_kb": 42.4,
          "inline_style_kb": 18.3,
          "data_uri_kb": 58.6,
          "bundle_refs": 1,
          "inline_blocks": 4
        },
        {
          "page": "cli-mobile-telemetry-lab.html",
          "page_transfer_kb": 90.6,
          "inline_script_kb": 1.1,
          "inline_style_kb": 0.0,
          "data_uri_kb": 0.0,
          "bundle_refs": 6,
          "inline_blocks": 1
        },
        {
          "page": "playground.html",
          "page_transfer_kb": 83.7,
          "inline_script_kb": 54.5,
          "inline_style_kb": 0.0,
          "data_uri_kb": 0.0,
          "bundle_refs": 5,
          "inline_blocks": 5
        },
        {
          "page": "eval-drift-judge-bias-explorer.html",
          "page_transfer_kb": 80.1,
          "inline_script_kb": 1.7,
          "inline_style_kb": 0.0,
          "data_uri_kb": 0.0,
          "bundle_refs": 6,
          "inline_blocks": 2
        },
        {
          "page": "proof-matrix.html",
          "page_transfer_kb": 79.4,
          "inline_script_kb": 7.5,
          "inline_style_kb": 0.0,
          "data_uri_kb": 0.0,
          "bundle_refs": 2,
          "inline_blocks": 4
        },
        {
          "page": "videos.html",
          "page_transfer_kb": 79.1,
          "inline_script_kb": 75.2,
          "inline_style_kb": 0.0,
          "data_uri_kb": 0.0,
          "bundle_refs": 5,
          "inline_blocks": 2
        },
        {
          "page": "jsonld-social-schema-lab.html",
          "page_transfer_kb": 78.9,
          "inline_script_kb": 1.1,
          "inline_style_kb": 0.0,
          "data_uri_kb": 0.0,
          "bundle_refs": 6,
          "inline_blocks": 1
        },
        {
          "page": "tradeoff-calculator.html",
          "page_transfer_kb": 78.9,
          "inline_script_kb": 14.7,
          "inline_style_kb": 2.7,
          "data_uri_kb": 0.0,
          "bundle_refs": 3,
          "inline_blocks": 6
        },
        {
          "page": "eval-monitor-studio.html",
          "page_transfer_kb": 76.8,
          "inline_script_kb": 65.3,
          "inline_style_kb": 0.0,
          "data_uri_kb": 0.0,
          "bundle_refs": 5,
          "inline_blocks": 2
        },
        {
          "page": "recruiter-pack.html",
          "page_transfer_kb": 76.7,
          "inline_script_kb": 5.2,
          "inline_style_kb": 10.4,
          "data_uri_kb": 0.0,
          "bundle_refs": 4,
          "inline_blocks": 6
        },
        {
          "page": "audit.html",
          "page_transfer_kb": 75.9,
          "inline_script_kb": 31.2,
          "inline_style_kb": 7.3,
          "data_uri_kb": 0.0,
          "bundle_refs": 4,
          "inline_blocks": 6
        }
      ]
    },
    "asset_byte_budget": {
      "budgets": {
        "max_image_kb": 256,
        "max_poster_kb": 128,
        "max_video_kb": 12288,
        "max_explainer_kb": 1229,
        "max_page_media_kb": 16384,
        "fold_imgs": 2
      },
      "pages_audited": 123,
      "images_audited": 109,
      "videos_audited": 56,
      "finding_count": 4,
      "clean": false,
      "findings": [
        {
          "page": "mcp-firewall-scan-walkthrough.html",
          "rule": "explainer_oversized_bytes",
          "element": "video[1] src=media/videos/mcp-firewall-scan-h3-hook-12s.mp4",
          "detail": "4693.7 KB > 1229 KB explainer target: mcp-firewall-scan-h3-hook-12s.mp4"
        },
        {
          "page": "meta-mcp-tool-discovery-firewall.html",
          "rule": "explainer_oversized_bytes",
          "element": "video[1] src=media/videos/mcp-firewall-scan-h3-hook-12s.mp4",
          "detail": "4693.7 KB > 1229 KB explainer target: mcp-firewall-scan-h3-hook-12s.mp4"
        },
        {
          "page": "videos.html",
          "rule": "video_missing_dimensions",
          "element": "video[0] src=(none)",
          "detail": "width=None height=None and no inline aspect-ratio reserve"
        },
        {
          "page": "videos.html",
          "rule": "video_missing_poster",
          "element": "video[0] src=(none)",
          "detail": "<video> has no poster attribute"
        }
      ]
    }
  },
  "images": {
    "img_lazy_loading": {
      "pages": 123,
      "imgs": 107,
      "fold_imgs": 3,
      "summary": {
        "findings": 33,
        "errors": 6,
        "advisories": 27,
        "by_law": {
          "L1 below_fold_missing_lazy": 3,
          "L2 below_fold_missing_async_decode": 3,
          "L3 lcp_lazy_risk": 25,
          "L4 hero_missing_fetchpriority": 2
        }
      },
      "clean": false,
      "findings": [
        {
          "page": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
          "line": 86,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/guardrail-injection-precision-recall/roc_pr_chart.png"
        },
        {
          "page": "architecture-map.html",
          "line": 269,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/hooks/agent-zombie-trace-hook-12s.webp"
        },
        {
          "page": "architecture-map.html",
          "line": 269,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/hooks/cua-ruler-bench-hook-12s.webp"
        },
        {
          "page": "architecture-map.html",
          "line": 269,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/hooks/h3-promo-w351-preview-12s.webp"
        },
        {
          "page": "citation-entailment-pareto.html",
          "line": 74,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/citation-entailment-pareto/citation_pareto_chart.png"
        },
        {
          "page": "coding-rl-verifiable-rewards-eval.html",
          "line": 89,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.png"
        },
        {
          "page": "coding-rl-verifiable-rewards-eval.html",
          "line": 93,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.png"
        },
        {
          "page": "h3-social-gallery.html",
          "line": 108,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/social/agent_zombie_trace_looping_corridor_hook.webp"
        },
        {
          "page": "h3-social-gallery.html",
          "line": 109,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/social/cua_ruler_coord_grounding_hook.webp"
        },
        {
          "page": "h3-social-gallery.html",
          "line": 110,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/social/h3_promo_w351.webp"
        },
        {
          "page": "index.html",
          "line": 841,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.svg"
        },
        {
          "page": "index.html",
          "line": 848,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.svg"
        },
        {
          "page": "jepa-vs-llm-eval-translation-matrix.html",
          "line": 1043,
          "law": "L4 hero_missing_fetchpriority",
          "detail": "src=data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD//gAQTGF2YzYwLjMxLjEwMgD/2wBDAA8KCw0LCQ8NDA0REA8RFiUYFhQUFi0gIhslNS84NzQvNDM7QlVIOz9QP"
        },
        {
          "page": "jepa-vs-llm-eval-translation-matrix.html",
          "line": 1051,
          "law": "L4 hero_missing_fetchpriority",
          "detail": "src=data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD//gAQTGF2YzYwLjMxLjEwMgD/2wBDAAsHCAoIBwsKCQoMDAsNEBsSEA8PECEYGRQbJyMpKScjJiUsMT81LC47L"
        },
        {
          "page": "jepa-world-model-latent-prediction-eval.html",
          "line": 86,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/jepa-world-model-eval/chart_jepa_vs_recon.png"
        },
        {
          "page": "jepa-world-model-latent-prediction-eval.html",
          "line": 90,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/jepa-world-model-eval/chart_occlusion_and_flops.png"
        },
        {
          "page": "live-3toad-moe-kv-slo.html",
          "line": 120,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/moe-kv-slo-eval/charts/chart_latency_percentiles.png"
        },
        {
          "page": "live-3toad-moe-kv-slo.html",
          "line": 130,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/moe-kv-slo-eval/charts/chart_concurrency_curve.png"
        },
        {
          "page": "live-3toad-moe-kv-slo.html",
          "line": 141,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/moe-kv-slo-eval/charts/chart_long_context_scaling.png"
        },
        {
          "page": "otel-genai-trace-silent-zombie.html",
          "line": 164,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/otel-genai-trace-eval/charts/chart_query_latency.png"
        },
        {
          "page": "otel-genai-trace-silent-zombie.html",
          "line": 189,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/otel-genai-trace-eval/charts/chart_stall_detector.png"
        },
        {
          "page": "pass-at-k-confidence-bands.html",
          "line": 74,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/pass-at-k-confidence/pass_at_k_confidence.svg"
        },
        {
          "page": "test-time-compute-memory-eval.html",
          "line": 86,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.png"
        },
        {
          "page": "test-time-compute-memory-eval.html",
          "line": 90,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/test-time-compute-memory-eval/charts/ttc_domain_breakdown.png"
        },
        {
          "page": "test-time-compute-memory-eval.html",
          "line": 94,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool_recovery.png"
        },
        {
          "page": "test-time-compute-verifier-eval.html",
          "line": 86,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/test-time-compute-eval/chart_ttc_scaling.png"
        },
        {
          "page": "test-time-compute-verifier-eval.html",
          "line": 90,
          "law": "L3 lcp_lazy_risk",
          "detail": "src=media/charts/test-time-compute-eval/chart_verifier_economics.png"
        },
        {
          "page": "videos.html",
          "line": 83,
          "law": "L1 below_fold_missing_lazy",
          "detail": "src=media/videos/coding-rl-verifiable-rewards-eval-30s.webp loading=eager"
        },
        {
          "page": "videos.html",
          "line": 83,
          "law": "L1 below_fold_missing_lazy",
          "detail": "src=media/videos/cs16-cua-grounding-30s.webp loading=eager"
        },
        {
          "page": "videos.html",
          "line": 83,
          "law": "L1 below_fold_missing_lazy",
          "detail": "src=media/videos/hero-project-overview-30s.webp loading=eager"
        },
        {
          "page": "videos.html",
          "line": 83,
          "law": "L2 below_fold_missing_async_decode",
          "detail": "src=media/videos/coding-rl-verifiable-rewards-eval-30s.webp decoding=sync"
        },
        {
          "page": "videos.html",
          "line": 83,
          "law": "L2 below_fold_missing_async_decode",
          "detail": "src=media/videos/cs16-cua-grounding-30s.webp decoding=sync"
        },
        {
          "page": "videos.html",
          "line": 83,
          "law": "L2 below_fold_missing_async_decode",
          "detail": "src=media/videos/hero-project-overview-30s.webp decoding=sync"
        }
      ]
    },
    "img_lazy_cls": {
      "pages_scanned": 123,
      "skipped": 1,
      "imgs_seen": 109,
      "by_kind": {
        "img_lazy_missing": 5
      },
      "advisories_count": 10,
      "clean": false,
      "findings": [
        {
          "page": "index.html",
          "law": "L1",
          "kind": "img_lazy_missing",
          "line": 928,
          "detail": "<img src=data:image/svg+xml,%3Csvg xmlns='http://www.w...> below the fold without loading"
        },
        {
          "page": "jepa-vs-llm-eval-translation-matrix.html",
          "law": "L1",
          "kind": "img_lazy_missing",
          "line": 1043,
          "detail": "<img src=data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQ...> below the fold without loading"
        },
        {
          "page": "jepa-vs-llm-eval-translation-matrix.html",
          "law": "L1",
          "kind": "img_lazy_missing",
          "line": 1051,
          "detail": "<img src=data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQ...> below the fold without loading"
        },
        {
          "page": "jepa-vs-llm-eval-translation-matrix.html",
          "law": "L1",
          "kind": "img_lazy_missing",
          "line": 1059,
          "detail": "<img src=data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQ...> below the fold without loading"
        },
        {
          "page": "videos.html",
          "law": "L1",
          "kind": "img_lazy_missing",
          "line": 129,
          "detail": "<img src=media/videos/hero-project-overview-30s.webp> below the fold without loading"
        }
      ]
    },
    "alt_coverage": {
      "pages": 123,
      "imgs": 109,
      "min_alt_chars": 12,
      "min_alt_words": 2,
      "summary": {
        "findings": 1,
        "by_law": {
          "C2 alt_empty": 1
        }
      },
      "clean": false,
      "findings": [
        {
          "page": "index.html",
          "line": 928,
          "law": "C2 alt_empty",
          "detail": "src=data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='760' height='440'/%3E"
        }
      ]
    },
    "image_crop_fit": {
      "viewport_px": 1280,
      "max_crop_pct": 20.0,
      "ratio_tolerance": 0.01,
      "pages": 115,
      "images": 109,
      "findings_total": 6,
      "advisories_total": 30,
      "by_law": {
        "C3": 6
      },
      "advisories_by_law": {
        "A3": 12,
        "A1": 5,
        "A2": 13
      },
      "findings": [
        {
          "page": "index.html",
          "src": "media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.svg",
          "waste_pct": 30.98,
          "box_ratio": 1.7273,
          "intrinsic_ratio": 2.5027,
          "code": "C3",
          "detail": "object-fit:contain leaves 31.0% of the box empty"
        },
        {
          "page": "index.html",
          "src": "media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.svg",
          "waste_pct": 24.18,
          "box_ratio": 1.7273,
          "intrinsic_ratio": 2.278,
          "code": "C3",
          "detail": "object-fit:contain leaves 24.2% of the box empty"
        },
        {
          "page": "index.html",
          "src": "media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.sv…",
          "waste_pct": 29.3,
          "box_ratio": 1.7273,
          "intrinsic_ratio": 2.443,
          "code": "C3",
          "detail": "object-fit:contain leaves 29.3% of the box empty"
        },
        {
          "page": "index.html",
          "src": "media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool_r…",
          "waste_pct": 29.3,
          "box_ratio": 1.7273,
          "intrinsic_ratio": 2.443,
          "code": "C3",
          "detail": "object-fit:contain leaves 29.3% of the box empty"
        },
        {
          "page": "index.html",
          "src": "media/charts/guardrail-injection-precision-recall/roc_pr_chart.svg",
          "waste_pct": 27.81,
          "box_ratio": 1.7273,
          "intrinsic_ratio": 2.3927,
          "code": "C3",
          "detail": "object-fit:contain leaves 27.8% of the box empty"
        },
        {
          "page": "index.html",
          "src": "media/charts/citation-entailment-pareto/citation_pareto_chart.svg",
          "waste_pct": 28.63,
          "box_ratio": 1.7273,
          "intrinsic_ratio": 2.4203,
          "code": "C3",
          "detail": "object-fit:contain leaves 28.6% of the box empty"
        }
      ]
    }
  },
  "a11y_print": {
    "inline_svg_a11y": {
      "pages_scanned": 123,
      "pages_with_svgs": 34,
      "svgs_total": 200,
      "svgs_named": 65,
      "svgs_decorative": 134,
      "svgs_violation": 1,
      "findings_total": 1,
      "by_law": {
        "S1": 1
      },
      "findings": [
        {
          "law": "S1",
          "code": "svg_missing_role",
          "page": "architecture-map.html",
          "line": 255,
          "detail": "<svg> at line 255 carries neither role=\"img\" (nor presentation/none) nor aria-hidden=\"true\" — screen-reader behaviour is undefined"
        }
      ]
    },
    "table_a11y": {
      "pages_scanned": 115,
      "tables_total": 227,
      "th_tags_total": 1043,
      "counts": {
        "table_missing_label": 165,
        "th_missing_scope": 587,
        "labelledby_target_missing": 0
      },
      "findings_total": 752,
      "top_pages": [
        {
          "page": "site/eval-pipeline-production.html",
          "missing_label": 9,
          "missing_scope": 43,
          "other": 0,
          "total": 52
        },
        {
          "page": "site/judge-prompt-variant-matrix.html",
          "missing_label": 9,
          "missing_scope": 43,
          "other": 0,
          "total": 52
        },
        {
          "page": "site/decoy-roster-identity-gate.html",
          "missing_label": 9,
          "missing_scope": 41,
          "other": 0,
          "total": 50
        },
        {
          "page": "site/live-3toad-moe-kv-slo.html",
          "missing_label": 7,
          "missing_scope": 39,
          "other": 0,
          "total": 46
        },
        {
          "page": "site/multi-provider-quota-routing.html",
          "missing_label": 8,
          "missing_scope": 26,
          "other": 0,
          "total": 34
        },
        {
          "page": "site/multimodal-judge-comparison.html",
          "missing_label": 7,
          "missing_scope": 26,
          "other": 0,
          "total": 33
        },
        {
          "page": "site/oss-tools-hub.html",
          "missing_label": 7,
          "missing_scope": 25,
          "other": 0,
          "total": 32
        },
        {
          "page": "site/otel-genai-trace-silent-zombie.html",
          "missing_label": 6,
          "missing_scope": 22,
          "other": 0,
          "total": 28
        },
        {
          "page": "site/judge-drift-check-walkthrough.html",
          "missing_label": 6,
          "missing_scope": 19,
          "other": 0,
          "total": 25
        },
        {
          "page": "site/golden-set-construction.html",
          "missing_label": 5,
          "missing_scope": 18,
          "other": 0,
          "total": 23
        },
        {
          "page": "site/tradeoff-calculator.html",
          "missing_label": 3,
          "missing_scope": 19,
          "other": 0,
          "total": 22
        },
        {
          "page": "site/mcp-firewall-scan-walkthrough.html",
          "missing_label": 4,
          "missing_scope": 16,
          "other": 0,
          "total": 20
        },
        {
          "page": "site/vlm-computer-use-grounding.html",
          "missing_label": 5,
          "missing_scope": 15,
          "other": 0,
          "total": 20
        },
        {
          "page": "site/judge-prompt-variant-comparison.html",
          "missing_label": 4,
          "missing_scope": 14,
          "other": 0,
          "total": 18
        },
        {
          "page": "site/lora-eval-on-domain-corpus.html",
          "missing_label": 3,
          "missing_scope": 15,
          "other": 0,
          "total": 18
        }
      ]
    },
    "contrast_pairs": {
      "fixture": {
        "source": "reports/contrast-pair-audit.json (W181 fixture)",
        "pairs": 8,
        "findings_total": 3,
        "advisories_total": 4,
        "by_law": {
          "C1": 1,
          "X1": 2
        },
        "rows": [
          {
            "label": "body on white",
            "fg": "#767676",
            "bg": "#ffffff",
            "role": "text",
            "ratio_display": 4.54,
            "passes_aa": true,
            "passes_aaa": false
          },
          {
            "label": "faint on white",
            "fg": "#999999",
            "bg": "#ffffff",
            "role": "text",
            "ratio_display": 2.85,
            "passes_aa": false,
            "passes_aaa": false
          },
          {
            "label": "white on near-black",
            "fg": "#ffffff",
            "bg": "#0b0f14",
            "role": "text",
            "ratio_display": 19.22,
            "passes_aa": true,
            "passes_aaa": true
          },
          {
            "label": "hero heading",
            "fg": "#949494",
            "bg": "#ffffff",
            "role": "large-text",
            "ratio_display": 3.03,
            "passes_aa": true,
            "passes_aaa": false
          },
          {
            "label": "control boundary",
            "fg": "#949494",
            "bg": "#ffffff",
            "role": "ui",
            "ratio_display": 3.03,
            "passes_aa": true,
            "passes_aaa": null
          },
          {
            "label": "broken hex",
            "fg": "#12345",
            "bg": "#ffffff",
            "role": "text",
            "ratio_display": null,
            "passes_aa": null,
            "passes_aaa": null
          },
          {
            "label": "aaa only",
            "fg": "#5a5a5a",
            "bg": "#ffffff",
            "role": "text",
            "ratio_display": 6.9,
            "passes_aa": true,
            "passes_aaa": false
          },
          {
            "label": "unreadable both",
            "fg": "#zz",
            "bg": "#yy",
            "role": "text",
            "ratio_display": null,
            "passes_aa": null,
            "passes_aaa": null
          }
        ]
      },
      "live_pf40": {
        "source": "PF-40 obsidian palette (live check_contrast_pairs.py)",
        "pairs": 9,
        "findings_total": 1,
        "advisories_total": 0,
        "by_law": {
          "C1": 1
        },
        "rows": [
          {
            "label": "Primary body on obsidian bg",
            "fg": "#eef2f8",
            "bg": "#07090e",
            "role": "text",
            "ratio_display": 17.73,
            "passes_aa": true,
            "passes_aaa": true
          },
          {
            "label": "Secondary text on panel",
            "fg": "#c4cede",
            "bg": "#0e131c",
            "role": "text",
            "ratio_display": 11.72,
            "passes_aa": true,
            "passes_aaa": true
          },
          {
            "label": "Muted label on panel",
            "fg": "#99a9c2",
            "bg": "#0e131c",
            "role": "text",
            "ratio_display": 7.81,
            "passes_aa": true,
            "passes_aaa": true
          },
          {
            "label": "Emerald accent on bg",
            "fg": "#3ee0a8",
            "bg": "#07090e",
            "role": "text",
            "ratio_display": 11.79,
            "passes_aa": true,
            "passes_aaa": true
          },
          {
            "label": "Cyan accent on panel",
            "fg": "#3ad6f2",
            "bg": "#0e131c",
            "role": "text",
            "ratio_display": 10.7,
            "passes_aa": true,
            "passes_aaa": true
          },
          {
            "label": "Amber warning on panel",
            "fg": "#f7b955",
            "bg": "#0e131c",
            "role": "text",
            "ratio_display": 10.66,
            "passes_aa": true,
            "passes_aaa": true
          },
          {
            "label": "Violet accent on panel",
            "fg": "#b794ff",
            "bg": "#0e131c",
            "role": "text",
            "ratio_display": 7.7,
            "passes_aa": true,
            "passes_aaa": true
          },
          {
            "label": "Coral error on panel",
            "fg": "#ff8593",
            "bg": "#0e131c",
            "role": "text",
            "ratio_display": 8.0,
            "passes_aa": true,
            "passes_aaa": true
          },
          {
            "label": "Line border vs panel",
            "fg": "#31425e",
            "bg": "#0e131c",
            "role": "ui",
            "ratio_display": 1.84,
            "passes_aa": false,
            "passes_aaa": null
          }
        ]
      }
    },
    "css_dupes": {
      "css_files": 59,
      "html_files": 123,
      "read_errors": 0,
      "custom_props_declared": 901,
      "var_refs_distinct": 916,
      "by_kind": {
        "custom_prop_unused": 8,
        "duplicate_selector_block": 4
      },
      "findings_total": 12,
      "advisories_total": 1063,
      "clean": false,
      "findings": [
        {
          "page": "a11y-landmark-motion-lab.css",
          "law": "D1",
          "kind": "custom_prop_unused",
          "line": 450,
          "detail": "--primary declared at a11y-landmark-motion-lab.css:450 (also agent-safety-lab.css:409, agent-trajectory-lab.css:417, asset-budget-citatio..."
        },
        {
          "page": "audit-sample-deliverable.html",
          "law": "D2",
          "kind": "duplicate_selector_block",
          "line": 123,
          "detail": ".sr-personal-banner[hidden] repeats its identical block (first at line 34)"
        },
        {
          "page": "cli-mobile-telemetry-lab.css",
          "law": "D2",
          "kind": "duplicate_selector_block",
          "line": 956,
          "detail": ".cmt-panel[hidden] repeats its identical block (first at line 315)"
        },
        {
          "page": "cua-dpr-sticky-explorer.html",
          "law": "D1",
          "kind": "custom_prop_unused",
          "line": 27,
          "detail": "--acc2 declared at cua-dpr-sticky-explorer.html:27; zero var() references corpus-wide"
        },
        {
          "page": "cua-dpr-sticky-explorer.html",
          "law": "D1",
          "kind": "custom_prop_unused",
          "line": 27,
          "detail": "--dpr1 declared at cua-dpr-sticky-explorer.html:27; zero var() references corpus-wide"
        },
        {
          "page": "cua-dpr-sticky-explorer.html",
          "law": "D1",
          "kind": "custom_prop_unused",
          "line": 27,
          "detail": "--dpr15 declared at cua-dpr-sticky-explorer.html:27; zero var() references corpus-wide"
        },
        {
          "page": "cua-dpr-sticky-explorer.html",
          "law": "D1",
          "kind": "custom_prop_unused",
          "line": 27,
          "detail": "--dpr2 declared at cua-dpr-sticky-explorer.html:27; zero var() references corpus-wide"
        },
        {
          "page": "cua-dpr-sticky-explorer.html",
          "law": "D1",
          "kind": "custom_prop_unused",
          "line": 27,
          "detail": "--dpr3 declared at cua-dpr-sticky-explorer.html:27; zero var() references corpus-wide"
        },
        {
          "page": "eval-monitor-studio.css",
          "law": "D2",
          "kind": "duplicate_selector_block",
          "line": 1274,
          "detail": ".ems-meme-card.wide repeats its identical block (first at line 910)"
        },
        {
          "page": "kv-slo-cliff.css",
          "law": "D1",
          "kind": "custom_prop_unused",
          "line": 9,
          "detail": "--ksl-bg declared at kv-slo-cliff.css:9 (also kv-slo-cliff.css:15); zero var() references corpus-wide"
        },
        {
          "page": "landing.css",
          "law": "D1",
          "kind": "custom_prop_unused",
          "line": 39,
          "detail": "--l-glow-em declared at landing.css:39 (also landing.css:63); zero var() references corpus-wide"
        },
        {
          "page": "maf-gates.css",
          "law": "D2",
          "kind": "duplicate_selector_block",
          "line": 101,
          "detail": ".mf-body repeats its identical block (first at line 80)"
        }
      ]
    },
    "accessibility_labels": {
      "pages_audited": 123,
      "counts_by_kind": {
        "video_label_missing": 43
      },
      "total_findings": 43,
      "clean": false,
      "top_pages": [
        {
          "file": "index.html",
          "count": 15
        },
        {
          "file": "architecture-map.html",
          "count": 4
        },
        {
          "file": "meta-mcp-tool-discovery-firewall.html",
          "count": 2
        },
        {
          "file": "adversarial-guardrail-rag-eval.html",
          "count": 1
        },
        {
          "file": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
          "count": 1
        },
        {
          "file": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
          "count": 1
        },
        {
          "file": "case-studies/rdna4-moe-speculative-inference-failover.html",
          "count": 1
        },
        {
          "file": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
          "count": 1
        },
        {
          "file": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
          "count": 1
        },
        {
          "file": "case-studies/unified-kv-vulkan-inference-recovery.html",
          "count": 1
        },
        {
          "file": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
          "count": 1
        },
        {
          "file": "coding-rl-verifiable-rewards-eval.html",
          "count": 1
        }
      ]
    },
    "resume_print_budget": {
      "pages_scanned": 1,
      "pages": [
        "runs/resume-print/cv.html"
      ],
      "counts": {
        "break_inside_missing": 0,
        "oversized_section": 0,
        "widows_orphans_missing": 0
      },
      "budget": {
        "page_lines": 62,
        "line_mm": 4.2,
        "chars_per_line": 95,
        "usable_mm": 261
      },
      "section_estimates": {
        "runs/resume-print/cv.html": {
          "Summary": 4,
          "Experience": 17,
          "Education": 7,
          "Skills": 4
        }
      }
    }
  }
};
