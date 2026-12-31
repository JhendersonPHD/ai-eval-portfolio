// print-viewport-iframe-nav-a11y-lab-data.js -- PF-48 / W101-2 static dataset.
// Read-only verified census of 7 l3-portfolio/scripts/ CLIs (4,531 lines / 194,846 bytes
// across >= 93 baseline scripts) + 10 tools/ CLIs (4,197 lines / 169,415 bytes across
// >= 256 non-test tools) = 17 CLIs (8,728 lines / 364,261 bytes) plus live site/ scans
// and deterministic synthetic reference fixtures.
// Strict // line comments only, zero PII paths, zero RFC1918/CGNAT IPs.
window.PRINT_VIEWPORT_IFRAME_NAV_DATA = {
  "schema": "l3-portfolio/print-viewport-iframe-nav-a11y-lab-data/v1",
  "feature_id": "PF-48",
  "wave": "W101-2",
  "verified_date": "2026-12-25",
  "pii_paths": 0,
  "n_l3_scripts_wired": 7,
  "n_tools_wired": 10,
  "n_clis_total": 17,
  "l3_scripts_lines": 4531,
  "l3_scripts_bytes": 194846,
  "tools_lines": 4197,
  "tools_bytes": 169415,
  "combined_lines_total": 8728,
  "combined_bytes_total": 364261,
  "coverage_baseline": {
    "l3_scripts_min_floor": 93,
    "l3_scripts_live_count": 123,
    "repo_scripts_min_floor": 190,
    "repo_scripts_live_count": 191,
    "reports_json_min_floor": 138,
    "reports_json_live_count": 138,
    "tools_py_min_floor": 256,
    "tools_py_live_non_test": 256,
    "baseline_coverage_pct": 100
  },
  "provenance": {
    "disk_census": "Exact line counts, byte sizes, and Live-Toad >= floors (>=93 l3-portfolio/scripts/ Python CLIs, >=190 scripts/ Python CLIs, >=138 reports/ JSONs, >=256 non-test tools/ Python CLIs) measured directly on disk 2026-12-25.",
    "live_site_audits": "W170 (67 site CSS files: 140 errors P1=2/P2=138, 372 advisories), W171 (131 HTML: 42 errors Q1=21/Q5=21 on <video>, 15/15 heroes non-deboosted), W172 (131 HTML: 50 aria-current=page, 0 R1-R3, 16 R4 visual-only nav pages), W318 (131 HTML / 130 metas: 0 K1-K4 errors), W319 (131 HTML: 0 iframes/srcdoc prospective clean), W320 (131 HTML: 226 ul / 67 ol / 1,118 li, 0 N1-N3 errors, 14 N4 advisories), W321 (131 HTML: 2 forms / 0 formtarget overrides clean), check_link_anchors.py (2,231 refs, 19 violations: 8 dir_index_missing + 11 orphans), and check_anchor_fragments.py (305 fragments, 0 violations) executed live against site/ on 2026-12-25.",
    "synthetic_fixtures": "Srcset asset manifest (10 assets, 15 violations), srcset width HTML (9 imgs, 9 violations), image hints (4 imgs, 3 findings), webfont hints (2 preloads / 3 @font-face, 3 findings), heading hierarchy (2 MD docs, 3 findings), TOC depth (3 MD docs, 9 findings), TOC nav builder (8 headings, 0 violations), breadcrumb nav builder (3 routes / 9 crumbs, 0 findings), plus W318/W319/W321 threat-model scenarios come from each tool's deterministic synthetic reference fixture or spec test matrix."
  },
  "print_viewport": {
    "w170_live": {
      "css_files": 67,
      "sheets_with_print_scope": 42,
      "print_scopes_total": 659,
      "print_token_decls_total": 18,
      "surfaces_total": 255,
      "tokens_measured": 519,
      "pairs_measured": 2565,
      "errors": 140,
      "p1_hits": 2,
      "p2_hits": 138,
      "p2_distinct_sheets": 46,
      "advisories": 372,
      "a1_hits": 94,
      "a2_hits": 277,
      "a3_hits": 1,
      "rc": 1
    },
    "w170_tokens": [
      {
        "file": "print-viewport-iframe-nav-a11y-lab.css",
        "token": "--pvi-fg (print override)",
        "role": "text",
        "law": "DOGFOOD",
        "worst_surface": "paper",
        "ratio": 17.74,
        "provenance": "Live PF-48 dogfood @media print :root (#111827 on #ffffff paper)",
        "detail": "Redeclared inside @media print so economy-mode paper drop stays AAA legible"
      },
      {
        "file": "print-viewport-iframe-nav-a11y-lab.css",
        "token": "--pvi-fg-2 (print override)",
        "role": "text",
        "law": "DOGFOOD",
        "worst_surface": "paper",
        "ratio": 14.68,
        "provenance": "Live PF-48 dogfood @media print :root (#1f2937 on #ffffff paper)",
        "detail": "Secondary body ink retains > 14:1 contrast across all print surfaces"
      },
      {
        "file": "style.css",
        "token": "--ink (print override)",
        "role": "text",
        "law": "CLEAN",
        "worst_surface": "paper",
        "ratio": 12.63,
        "provenance": "Live site/style.css (18 print_token_decls, 0 P1/P2 errors)",
        "detail": "Only pre-existing sheet with explicit @media print token overrides (99 scopes)"
      },
      {
        "file": "print-viewport-iframe-nav-a11y-lab.css",
        "token": "--pvi-fg-3 (print override)",
        "role": "text",
        "law": "DOGFOOD",
        "worst_surface": "paper",
        "ratio": 10.31,
        "provenance": "Live PF-48 dogfood @media print :root (#374151 on #ffffff paper)",
        "detail": "Muted caption ink exceeds WCAG AAA (7.0:1) on white paper"
      },
      {
        "file": "print-viewport-iframe-nav-a11y-lab.css",
        "token": "--pvi-em (print accent)",
        "role": "accent",
        "law": "DOGFOOD",
        "worst_surface": "paper",
        "ratio": 6.45,
        "provenance": "Live PF-48 dogfood @media print :root (#046c4e on #ffffff paper)",
        "detail": "Accent token clears 4.5:1 AA on paper and print panels (0 A2 advisories)"
      },
      {
        "file": "print-viewport-iframe-nav-a11y-lab.css",
        "token": "--pvi-line (print ui)",
        "role": "ui",
        "law": "DOGFOOD",
        "worst_surface": "paper",
        "ratio": 7.56,
        "provenance": "Live PF-48 dogfood @media print :root (#4b5563 on #ffffff paper)",
        "detail": "UI border token clears 3.0:1 SC 1.4.11 on every surface (0 A1 advisories)"
      },
      {
        "file": "landing.css",
        "token": "--l-fg-3",
        "role": "text",
        "law": "P2",
        "worst_surface": "paper",
        "ratio": 2.71,
        "provenance": "Live site/landing.css (4 P2 washouts; 0 print token decls)",
        "detail": "Clears AA on dark screen surfaces, washes out on white paper in economy mode"
      },
      {
        "file": "eval-monitor-studio.css",
        "token": "--s-fg-muted",
        "role": "text",
        "law": "P2",
        "worst_surface": "paper",
        "ratio": 2.43,
        "provenance": "Live site/eval-monitor-studio.css (3 P2 + 1 P1)",
        "detail": "Muted dark-theme ink fails white paper (2.43:1 < 4.5:1 AA)"
      },
      {
        "file": "a11y-landmark-motion-lab.css",
        "token": "--alm-fg-3",
        "role": "text",
        "law": "P2",
        "worst_surface": "paper",
        "ratio": 2.38,
        "provenance": "Live site/a11y-landmark-motion-lab.css (3 P2 washouts)",
        "detail": "Inherits dark screen token directly into print registry"
      },
      {
        "file": "a11y-landmark-motion-lab.css",
        "token": "--alm-fg",
        "role": "text",
        "law": "P2",
        "worst_surface": "paper",
        "ratio": 1.12,
        "provenance": "Live site/a11y-landmark-motion-lab.css (worst paper ratio)",
        "detail": "Near-white screen text (#eef2f8) becomes invisible on white paper (1.12:1)"
      },
      {
        "file": "site-search.css",
        "token": "--ss-accent-ink",
        "role": "text",
        "law": "P1",
        "worst_surface": "--ss-bg",
        "ratio": 1.02,
        "provenance": "Live site/site-search.css (L12, P1_print_text_below_aa)",
        "detail": "Under 4.5:1 against EVERY surface including paper (doomed in print)"
      },
      {
        "file": "eval-monitor-studio.css",
        "token": "--s-btn-active-fg",
        "role": "text",
        "law": "P1",
        "worst_surface": "--s-bg",
        "ratio": 1.0,
        "provenance": "Live site/eval-monitor-studio.css (L77, P1_print_text_below_aa)",
        "detail": "1.00:1 on dark bg and fails white paper — P1 error across entire registry"
      }
    ],
    "w318_live": {
      "html_files": 131,
      "viewport_metas": 130,
      "judged_pages": 130,
      "dup_metas": 0,
      "pages_missing": 1,
      "width_count": 130,
      "initial_scale_count": 130,
      "viewport_fit_count": 1,
      "errors": 0,
      "advisories": 0,
      "rc": 0
    },
    "w318_windows": [
      {
        "id": "live-site-130",
        "label": "Live site/ (130 pages)",
        "directive": "width=device-width, initial-scale=1",
        "min_scale": 1.0,
        "init_scale": 1.0,
        "max_scale": 5.0,
        "max_unbounded": true,
        "law": "CLEAN",
        "severity": "pass",
        "provenance": "Live site/ audit (W318 html_meta_viewport_zoom_cli.py, rc=0)",
        "detail": "130/130 viewport metas leave zoom unconstrained (>=200% WCAG 1.4.4); 1 fragment has no viewport"
      },
      {
        "id": "syn-k1-inverted",
        "label": "Inverted window (K1)",
        "directive": "minimum-scale=3, maximum-scale=2",
        "min_scale": 3.0,
        "init_scale": 2.0,
        "max_scale": 2.0,
        "max_unbounded": false,
        "law": "K1",
        "severity": "error",
        "provenance": "Synthetic W318 K1_scale_range_inverted fixture",
        "detail": "minimum-scale (3) > maximum-scale (2): void zoom window; MDN defines behavior as undefined"
      },
      {
        "id": "syn-k2-outside",
        "label": "Start outside window (K2)",
        "directive": "minimum-scale=1, initial-scale=2.5, maximum-scale=2",
        "min_scale": 1.0,
        "init_scale": 2.5,
        "max_scale": 2.0,
        "max_unbounded": false,
        "law": "K2",
        "severity": "error",
        "provenance": "Synthetic W318 K2_initial_outside_window fixture",
        "detail": "initial-scale (2.5) > maximum-scale (2): authored start zoom can never render"
      },
      {
        "id": "syn-k3-sub200",
        "label": "Sub-200% cap (K3)",
        "directive": "initial-scale=1, maximum-scale=1.5",
        "min_scale": 1.0,
        "init_scale": 1.0,
        "max_scale": 1.5,
        "max_unbounded": false,
        "law": "K3",
        "severity": "advisory",
        "provenance": "Synthetic W318 K3_zoom_capped_below_200 fixture",
        "detail": "1 < max-scale=1.5 < 2: passes axe/ACT b4f0c3 (<=1 only) yet breaks WCAG 1.4.4 200% resize"
      },
      {
        "id": "syn-k4-min-floor",
        "label": "Floor above 100% (K4)",
        "directive": "minimum-scale=1.4, initial-scale=1.4",
        "min_scale": 1.4,
        "init_scale": 1.4,
        "max_scale": 5.0,
        "max_unbounded": true,
        "law": "K4",
        "severity": "advisory",
        "provenance": "Synthetic W318 K4_min_above_one fixture",
        "detail": "minimum-scale=1.4 > 1: user can never zoom back out to 100% baseline"
      }
    ]
  },
  "img_srcset_font": {
    "w171_live": {
      "html_files": 131,
      "hint_elements_total": 129,
      "heroes_audited": 15,
      "placed_img_loading": 100,
      "placed_img_decoding": 107,
      "placed_img_fetchpriority": 7,
      "placed_video_loading": 21,
      "placed_video_decoding": 21,
      "q1_hits": 21,
      "q2_hits": 0,
      "q3_hits": 0,
      "q4_hits": 0,
      "q5_hits": 21,
      "errors": 42,
      "advisories": 0,
      "rc": 1,
      "pages_with_findings": [
        {
          "file": "index.html",
          "q1": 14,
          "q5": 14,
          "total": 28,
          "detail": "14 <video> cards carry loading=lazy and decoding=async (HTMLImageElement-only IDL)"
        },
        {
          "file": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
          "q1": 1,
          "q5": 1,
          "total": 2,
          "detail": "L144 <video loading=lazy decoding=async> (use preload=none)"
        },
        {
          "file": "case-studies/rdna4-moe-speculative-inference-failover.html",
          "q1": 1,
          "q5": 1,
          "total": 2,
          "detail": "L112 <video loading=lazy decoding=async> (use preload=none)"
        },
        {
          "file": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
          "q1": 1,
          "q5": 1,
          "total": 2,
          "detail": "L129 <video loading=lazy decoding=async> (use preload=none)"
        },
        {
          "file": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
          "q1": 1,
          "q5": 1,
          "total": 2,
          "detail": "L118 <video loading=lazy decoding=async> (use preload=none)"
        },
        {
          "file": "case-studies/unified-kv-vulkan-inference-recovery.html",
          "q1": 1,
          "q5": 1,
          "total": 2,
          "detail": "L114 <video loading=lazy decoding=async> (use preload=none)"
        },
        {
          "file": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
          "q1": 1,
          "q5": 1,
          "total": 2,
          "detail": "L109 <video loading=lazy decoding=async> (use preload=none)"
        },
        {
          "file": "jepa-vs-llm-eval-translation-matrix.html",
          "q1": 1,
          "q5": 1,
          "total": 2,
          "detail": "Embedded <video> carries dead loading/decoding hints"
        }
      ]
    },
    "srcset_builder": {
      "source": "tools/image_srcset_example.json",
      "n_assets": 10,
      "violations": 15,
      "warnings": 5,
      "info": 1,
      "rc": 1,
      "assets": [
        {
          "id": "hero-eval-radar",
          "declared": "1200x675",
          "ratio": "16:9",
          "loading": "eager",
          "fp": "high",
          "violations": 0,
          "warnings": 1,
          "detail": "LCP hero with 2 art-direction sources, sizes=auto, 0 violations"
        },
        {
          "id": "decorative-divider",
          "declared": "2400x120",
          "ratio": "20:1",
          "loading": "auto",
          "fp": "none",
          "violations": 0,
          "warnings": 0,
          "detail": "Decorative alt='' with aria-hidden=true, 0 violations"
        },
        {
          "id": "auto-not-first",
          "declared": "1600x900",
          "ratio": "16:9",
          "loading": "lazy",
          "fp": "none",
          "violations": 1,
          "warnings": 0,
          "detail": "sizes='100vw, auto' violates SPEC Law 7 (auto must be first)"
        },
        {
          "id": "aspect-lie",
          "declared": "1200x675",
          "ratio": "16:9",
          "loading": "lazy",
          "fp": "high",
          "violations": 1,
          "warnings": 3,
          "detail": "Declared aspect disagrees + fetchpriority=high on non-first asset"
        },
        {
          "id": "srcset-width-drift",
          "declared": "800x600",
          "ratio": "4:3",
          "loading": "lazy",
          "fp": "none",
          "violations": 2,
          "warnings": 1,
          "detail": "srcset Nw descriptor disagrees with candidate intrinsic width"
        },
        {
          "id": "density-only-sizes",
          "declared": "640x640",
          "ratio": "1:1",
          "loading": "lazy",
          "fp": "none",
          "violations": 2,
          "warnings": 0,
          "detail": "sizes attribute attached to density-only (Nx) srcset (Law 6)"
        },
        {
          "id": "dupe-id-a (#1)",
          "declared": "1000x1000",
          "ratio": "1:1",
          "loading": "lazy",
          "fp": "none",
          "violations": 2,
          "warnings": 0,
          "detail": "Duplicate asset id collides across figure/figcaption ids (Law 11)"
        },
        {
          "id": "dupe-id-a (#2)",
          "declared": "1000x1000",
          "ratio": "1:1",
          "loading": "lazy",
          "fp": "none",
          "violations": 2,
          "warnings": 0,
          "detail": "Second duplicate asset id triggering duplicate_asset_id"
        },
        {
          "id": "orphan-no-fallback",
          "declared": "800x450",
          "ratio": "16:9",
          "loading": "auto",
          "fp": "none",
          "violations": 2,
          "warnings": 0,
          "detail": "Neither src nor sources provided (Law 9 fallback violation)"
        },
        {
          "id": "no-dimensions",
          "declared": "0x0",
          "ratio": "none",
          "loading": "auto",
          "fp": "none",
          "violations": 5,
          "warnings": 0,
          "detail": "Missing width/height breaks CLS reservation & sizes=auto (Laws 2,3,7)"
        }
      ]
    },
    "srcset_auditor": {
      "source": "tools/srcset_example.html",
      "imgs": 9,
      "violations": 9,
      "rc": 2,
      "by_kind": [
        {
          "kind": "non_ascending_widths",
          "count": 3,
          "detail": "desc.png [800,400], dup.png [400,400,800], multi.png [800,400]"
        },
        {
          "kind": "missing_sizes",
          "count": 3,
          "detail": "nosizes.png, multi.png, p|ipe.png (w-descriptor without sizes)"
        },
        {
          "kind": "missing_aspect",
          "count": 2,
          "detail": "noaspect.png, multi.png (width/height absent -> CLS risk)"
        },
        {
          "kind": "missing_descriptor",
          "count": 1,
          "detail": "bare.png candidate has no w/x descriptor"
        }
      ]
    },
    "image_hints": {
      "source": "tools/check_image_hints_example.html",
      "images_seen": 4,
      "fold_images": 3,
      "decoding_async_declared": 2,
      "fetchpriority_high_declared": 1,
      "findings_count": 3,
      "advisories_count": 1,
      "rc": 1,
      "items": [
        {
          "law": "I1 hero_lazy_loaded",
          "line": 13,
          "sev": "error",
          "detail": "/img/hero-observatory.webp is hero (first <img>) with loading=lazy"
        },
        {
          "law": "I3 hero_fetchpriority_missing",
          "line": 13,
          "sev": "error",
          "detail": "/img/hero-observatory.webp lacks fetchpriority=high (LCP starts late)"
        },
        {
          "law": "I2 fold_image_missing_decoding_async",
          "line": 16,
          "sev": "error",
          "detail": "/img/card-b.webp below fold lacks decoding=async"
        },
        {
          "law": "A1 lazy_with_fetchpriority_high",
          "line": 17,
          "sev": "advisory",
          "detail": "/img/card-c.webp sets both loading=lazy and fetchpriority=high"
        }
      ]
    },
    "webfont_hints": {
      "source": "tools/check_webfont_hints_example.html",
      "font_preloads_seen": 2,
      "fontface_blocks_seen": 3,
      "fontface_display_declared": 2,
      "findings_count": 3,
      "advisories_count": 1,
      "rc": 1,
      "items": [
        {
          "law": "W1 font_preload_missing_crossorigin",
          "line": 14,
          "sev": "error",
          "detail": "heading.woff2 preload lacks crossorigin -> double-fetched in CORS mode"
        },
        {
          "law": "W2 fontface_missing_font_display",
          "line": 21,
          "sev": "error",
          "detail": "@font-face Heading Web omits font-display -> ~3s FOIT"
        },
        {
          "law": "W3 fontface_display_non_swap",
          "line": 28,
          "sev": "error",
          "detail": "@font-face Display Web uses font-display: block -> FOIT"
        },
        {
          "law": "A1 font_preload_missing_type",
          "line": 14,
          "sev": "advisory",
          "detail": "heading.woff2 preload omits type='font/woff2'"
        }
      ]
    }
  },
  "nav_nesting_toc": {
    "w172_live": {
      "html_files": 131,
      "nav_blocks": 139,
      "ac_total": 50,
      "ac_in_nav": 50,
      "ac_outside_nav": 0,
      "ac_tag_a": 44,
      "ac_tag_span": 6,
      "ac_val_page": 50,
      "r1_hits": 0,
      "r2_hits": 0,
      "r3_hits": 0,
      "r4_hits": 16,
      "r4_js_state_pages": 69,
      "r4_suppressed_ac": 49,
      "r4_suppressed_role_tab": 4,
      "js_src_resolved": 266,
      "rc": 1,
      "r4_sample_pages": [
        "index.html",
        "proof-matrix.html",
        "interview-mode.html",
        "tradeoff-calculator.html",
        "pass-at-k-confidence-bands.html",
        "adversarial-guardrail-rag-eval.html",
        "citation-entailment-pareto.html"
      ]
    },
    "w320_live": {
      "pages": 131,
      "uls": 226,
      "ols": 67,
      "menus": 0,
      "lis": 1118,
      "top_level_lists": 293,
      "max_depth": 10,
      "errors": 0,
      "advisories": 14,
      "n4_page": "site/h3-social-gallery.html",
      "verdict": "WARN",
      "rc": 0
    },
    "link_anchors_live": {
      "pages": 131,
      "refs_checked": 2231,
      "refs_skipped_https": 295,
      "refs_skipped_mailto": 16,
      "violations": 19,
      "dir_index_missing": 8,
      "orphan_pages": 11,
      "warnings_anchor_not_heading": 304,
      "rc": 2
    },
    "anchor_fragments_live": {
      "files": 131,
      "anchors": 305,
      "violations": 0,
      "rc": 0
    },
    "heading_hierarchy": {
      "source": "tools/check_heading_hierarchy_examples/",
      "docs_total": 2,
      "headings_total": 11,
      "h1_total": 3,
      "findings": 3,
      "advisories": 1,
      "rc": 1,
      "docs": [
        {
          "name": "clean.md",
          "headings": 4,
          "h1": 1,
          "findings": 0,
          "advisories": 0,
          "status": "PASS"
        },
        {
          "name": "messy.md",
          "headings": 7,
          "h1": 2,
          "findings": 3,
          "advisories": 1,
          "status": "FAIL (M1/S1/E1 + A1)"
        }
      ]
    },
    "toc_depth": {
      "source": "tools/toc_depth_examples/",
      "default_max_depth": 3,
      "findings_default": 9,
      "advisories_default": 3,
      "rc": 2,
      "docs": [
        {
          "name": "clean.md",
          "headings": 6,
          "max_level": 3,
          "non_depth_findings": 0,
          "deep_levels": [],
          "advisories": 0,
          "detail": "Clean H1->H2->H3 hierarchy; 6 headings, 0 findings"
        },
        {
          "name": "defective.md",
          "headings": 14,
          "max_level": 5,
          "non_depth_findings": 5,
          "deep_levels": [
            4,
            4,
            5
          ],
          "advisories": 3,
          "detail": "D1 H2->H4 skip, D2 duplicate 'Results' x2, D4 multi-H1, D5 empty heading, D6 levels [4,4,5]"
        },
        {
          "name": "no_h1.md",
          "headings": 2,
          "max_level": 3,
          "non_depth_findings": 1,
          "deep_levels": [],
          "advisories": 0,
          "detail": "D3 h1_missing (outline root absent; skip law defers to D3)"
        }
      ]
    },
    "toc_nav_builder": {
      "source": "tools/toc_article_example.html",
      "n_headings": 8,
      "n_h2": 4,
      "n_h3": 4,
      "violations": 0,
      "html_lines": 19,
      "rc": 0
    },
    "breadcrumb_builder": {
      "source": "tools/breadcrumb_nav_example.json",
      "routes_count": 3,
      "crumbs_count": 9,
      "findings": 0,
      "rc": 0,
      "routes": [
        {
          "label": "Case studies",
          "chain": "Home > Cases > H3 overview",
          "crumbs": 3,
          "jsonld": "BreadcrumbList (3 ListItems)"
        },
        {
          "label": "Evals",
          "chain": "Home > Evals > Retrieval eval > Wave 330",
          "crumbs": 4,
          "jsonld": "BreadcrumbList (4 ListItems)"
        },
        {
          "label": "About",
          "chain": "Home > About",
          "crumbs": 2,
          "jsonld": "BreadcrumbList (2 ListItems)"
        }
      ]
    }
  },
  "iframe_formtarget_sec": {
    "w319_live": {
      "html_files": 131,
      "iframes": 0,
      "srcdoc_frames": 0,
      "errors": 0,
      "advisories": 0,
      "rc": 0,
      "status": "PROSPECTIVE CLEAN (0 iframes/srcdoc)"
    },
    "w321_live": {
      "pages": 131,
      "forms": 2,
      "controls_with_formtarget": 0,
      "errors": 0,
      "advisories": 0,
      "rc": 0,
      "status": "PROSPECTIVE CLEAN (2 forms, 0 overrides)"
    },
    "scenarios": [
      {
        "id": "w319-live",
        "axis": "W319 Live Site",
        "target": "site/ (131 HTML pages)",
        "law": "CLEAN",
        "severity": "pass",
        "errors": 0,
        "advisories": 0,
        "detail": "0 <iframe> / 0 srcdoc frames — prospective gate ready for Directive B Deep-Dive embeds"
      },
      {
        "id": "w319-s1",
        "axis": "W319 Iframe srcdoc",
        "target": "<iframe srcdoc='<script>...' title='Demo'>",
        "law": "S1 + S3",
        "severity": "error",
        "errors": 1,
        "advisories": 1,
        "detail": "No sandbox attr: about:srcdoc inherits PARENT origin (full DOM/cookie/storage XSS surface)"
      },
      {
        "id": "w319-s2",
        "axis": "W319 Iframe srcdoc",
        "target": "<iframe src='a.html' srcdoc='<p>hi</p>' sandbox>",
        "law": "S2",
        "severity": "advisory",
        "errors": 0,
        "advisories": 1,
        "detail": "srcdoc takes spec precedence over src: dead URL never fetched; W140 misclassifies on src"
      },
      {
        "id": "w319-s3-inert",
        "axis": "W319 Iframe srcdoc",
        "target": "<iframe srcdoc='<script>init()</script>' sandbox=''>",
        "law": "S3",
        "severity": "advisory",
        "errors": 0,
        "advisories": 1,
        "detail": "sandbox without allow-scripts silently disables inline <script> with zero console error"
      },
      {
        "id": "w319-t1",
        "axis": "W319 Iframe srcdoc",
        "target": "<iframe title='Chart A' srcdoc='<title>Chart B</title>' sandbox>",
        "law": "T1",
        "severity": "error",
        "errors": 1,
        "advisories": 0,
        "detail": "Frame title disagrees with embedded srcdoc <title> (W292 skips srcdoc; W319 reads inline)"
      },
      {
        "id": "w319-t2",
        "axis": "W319 Iframe srcdoc",
        "target": "<iframe srcdoc='<title>Eval Table</title>' sandbox>",
        "law": "T2",
        "severity": "advisory",
        "errors": 0,
        "advisories": 1,
        "detail": "Frame unnamed (W292 E1) while name is recoverable from embedded srcdoc <title>"
      },
      {
        "id": "w321-live",
        "axis": "W321 Live Site",
        "target": "site/ (131 HTML, 2 <form>)",
        "law": "CLEAN",
        "severity": "pass",
        "errors": 0,
        "advisories": 0,
        "detail": "0 formtarget overrides across 2 live forms — prospective gate ready for application CTAs"
      },
      {
        "id": "w321-f1",
        "axis": "W321 formtarget",
        "target": "<form><button formtarget='_blank'>",
        "law": "F1",
        "severity": "error",
        "errors": 1,
        "advisories": 0,
        "detail": "Submit control opens _blank while owner <form> lacks rel=noopener/noreferrer (CWE-1022)"
      },
      {
        "id": "w321-f2",
        "axis": "W321 formtarget",
        "target": "<form><button formtarget='crm_tab'>",
        "law": "F2",
        "severity": "error",
        "errors": 1,
        "advisories": 0,
        "detail": "Named auxiliary target keeps LIVE window.opener even on Chrome 88+ (implicit noopener is _blank-only)"
      },
      {
        "id": "w321-f3",
        "axis": "W321 formtarget",
        "target": "<form rel='opener'><button formtarget='_blank'>",
        "law": "F3",
        "severity": "error",
        "errors": 1,
        "advisories": 0,
        "detail": "Form rel='opener' explicitly defeats browser implicit noopener on auxiliary submission"
      },
      {
        "id": "w321-m1",
        "axis": "W321 formtarget",
        "target": "<form rel='noopener'><button formtarget='_blank'>",
        "law": "M1",
        "severity": "advisory",
        "errors": 0,
        "advisories": 1,
        "detail": "Guarded via noopener but omits noreferrer: Referer header still leaks originating URL"
      },
      {
        "id": "w321-clean",
        "axis": "W321 formtarget",
        "target": "<form rel='noopener noreferrer'><button formtarget='_blank'>",
        "law": "CLEAN",
        "severity": "pass",
        "errors": 0,
        "advisories": 0,
        "detail": "Owner <form> carries both noopener and noreferrer: opener severed and Referer stripped"
      }
    ]
  },
  "clis": [
    {
      "name": "css_print_contrast_token_audit_cli.py",
      "repo_dir": "l3-portfolio/scripts/",
      "view": "Tab 1: Print & Viewport",
      "wave": "W170",
      "lines": 880,
      "bytes": 37040,
      "rc": 1,
      "cmd": "python3 ../scripts/css_print_contrast_token_audit_cli.py --root site --json",
      "summary": "Live 67 site CSS files (2,565 pairs): 140 errors (2 P1, 138 P2 white-paper washout across 46 sheets), 372 advisories"
    },
    {
      "name": "html_meta_viewport_zoom_cli.py",
      "repo_dir": "l3-portfolio/scripts/",
      "view": "Tab 1: Print & Viewport",
      "wave": "W318",
      "lines": 466,
      "bytes": 20073,
      "rc": 0,
      "cmd": "python3 ../scripts/html_meta_viewport_zoom_cli.py --root site",
      "summary": "Live 131 HTML (130 viewport metas): 0 K1-K4 zoom-window errors or advisories (clean WCAG 1.4.4 range)"
    },
    {
      "name": "html_img_decoding_loading_audit_cli.py",
      "repo_dir": "l3-portfolio/scripts/",
      "view": "Tab 2: Img & Srcset",
      "wave": "W171",
      "lines": 585,
      "bytes": 26280,
      "rc": 1,
      "cmd": "python3 ../scripts/html_img_decoding_loading_audit_cli.py --root site --json",
      "summary": "Live 131 HTML (129 hinted tags, 15 heroes): 0 Q2/Q3/Q4, 42 errors (21 Q1 + 21 Q5 on <video> across 8 pages)"
    },
    {
      "name": "build_image_srcset_html.py",
      "repo_dir": "tools/",
      "view": "Tab 2: Img & Srcset",
      "wave": "W322",
      "lines": 1373,
      "bytes": 58955,
      "rc": 1,
      "cmd": "python3 tools/build_image_srcset_html.py tools/image_srcset_example.json --json",
      "summary": "21-law CLS-safe <picture>/srcset builder: 10 synthetic assets -> 15 violations, 5 warnings, 1 info"
    },
    {
      "name": "srcset_width_auditor.py",
      "repo_dir": "tools/",
      "view": "Tab 2: Img & Srcset",
      "wave": "W63",
      "lines": 166,
      "bytes": 6650,
      "rc": 2,
      "cmd": "python3 tools/srcset_width_auditor.py --html tools/srcset_example.html",
      "summary": "Synthetic 9-img srcset audit: 9 violations (3 non-ascending, 3 missing sizes, 2 missing aspect, 1 bare)"
    },
    {
      "name": "check_image_hints.py",
      "repo_dir": "tools/",
      "view": "Tab 2: Img & Srcset",
      "wave": "W360",
      "lines": 252,
      "bytes": 9276,
      "rc": 1,
      "cmd": "python3 tools/check_image_hints.py tools/check_image_hints_example.html --json",
      "summary": "Synthetic 4-img LCP/fold audit: 3 findings (I1 hero lazy, I2 fold no async, I3 hero no high) + 1 A1 advisory"
    },
    {
      "name": "check_webfont_hints.py",
      "repo_dir": "tools/",
      "view": "Tab 2: Img & Srcset",
      "wave": "W358",
      "lines": 287,
      "bytes": 10912,
      "rc": 1,
      "cmd": "python3 tools/check_webfont_hints.py tools/check_webfont_hints_example.html --json",
      "summary": "Synthetic 2-preload / 3-@font-face audit: 3 findings (W1 crossorigin, W2/W3 FOIT display) + 1 A1 type advisory"
    },
    {
      "name": "html_aria_current_nav_audit_cli.py",
      "repo_dir": "l3-portfolio/scripts/",
      "view": "Tab 3: Nav & TOC",
      "wave": "W172",
      "lines": 671,
      "bytes": 28252,
      "rc": 1,
      "cmd": "python3 ../scripts/html_aria_current_nav_audit_cli.py --root site --json",
      "summary": "Live 131 HTML (139 navs, 50 aria-current=page): 0 R1-R3, 16 R4 visual-only JS nav pages (49 aria-current + 4 role=tab clean)"
    },
    {
      "name": "html_ol_ul_nesting_lint_cli.py",
      "repo_dir": "l3-portfolio/scripts/",
      "view": "Tab 3: Nav & TOC",
      "wave": "W320",
      "lines": 698,
      "bytes": 29633,
      "rc": 0,
      "cmd": "python3 ../scripts/html_ol_ul_nesting_lint_cli.py --root site",
      "summary": "Live 131 HTML (226 ul, 67 ol, 1,118 li, depth 10): 0 N1-N3 errors (rc=0 WARN), 14 N4 redundant-role advisories"
    },
    {
      "name": "check_link_anchors.py",
      "repo_dir": "tools/",
      "view": "Tab 3: Nav & TOC",
      "wave": "W311",
      "lines": 559,
      "bytes": 22392,
      "rc": 2,
      "cmd": "python3 tools/check_link_anchors.py --root site --json",
      "summary": "Live 131 site pages (2,231 internal refs): 0 broken files/anchors, 19 violations (8 dir_index_missing, 11 orphans)"
    },
    {
      "name": "check_anchor_fragments.py",
      "repo_dir": "tools/",
      "view": "Tab 3: Nav & TOC",
      "wave": "W305",
      "lines": 239,
      "bytes": 9633,
      "rc": 0,
      "cmd": "python3 tools/check_anchor_fragments.py --root site --json",
      "summary": "Live 131 site pages (305 internal #fragment hrefs): 0 unresolved anchors, 0 duplicate IDs (rc=0 CLEAN)"
    },
    {
      "name": "check_heading_hierarchy.py",
      "repo_dir": "tools/",
      "view": "Tab 3: Nav & TOC",
      "wave": "W369",
      "lines": 254,
      "bytes": 9452,
      "rc": 1,
      "cmd": "python3 tools/check_heading_hierarchy.py tools/check_heading_hierarchy_examples/clean.md tools/check_heading_hierarchy_examples/messy.md --json --out /tmp/hh",
      "summary": "Synthetic 2 MD docs (11 headings): clean.md PASS vs messy.md 3 findings (M1 multi-H1, S1 H2->H4, E1 empty) + 1 A1"
    },
    {
      "name": "check_toc_depth.py",
      "repo_dir": "tools/",
      "view": "Tab 3: Nav & TOC",
      "wave": "W372",
      "lines": 465,
      "bytes": 18530,
      "rc": 2,
      "cmd": "python3 tools/check_toc_depth.py tools/toc_depth_examples/clean.md tools/toc_depth_examples/defective.md tools/toc_depth_examples/no_h1.md --json",
      "summary": "Synthetic 3 MD drafts: clean.md PASS vs defective.md + no_h1.md (9 findings D1-D6, 3 advisories A1-A3)"
    },
    {
      "name": "build_toc_nav.py",
      "repo_dir": "tools/",
      "view": "Tab 3: Nav & TOC",
      "wave": "W314",
      "lines": 201,
      "bytes": 7984,
      "rc": 0,
      "cmd": "python3 tools/build_toc_nav.py tools/toc_article_example.html --report",
      "summary": "Synthetic H2/H3 article: 8 headings (4 H2, 4 H3), 0 violations, deterministic 19-line <nav aria-labelledby> snippet"
    },
    {
      "name": "build_breadcrumb_nav_html.py",
      "repo_dir": "tools/",
      "view": "Tab 3: Nav & TOC",
      "wave": "W332",
      "lines": 401,
      "bytes": 15631,
      "rc": 0,
      "cmd": "python3 tools/build_breadcrumb_nav_html.py tools/breadcrumb_nav_example.json --format json",
      "summary": "Synthetic 3-route manifest (9 crumbs): 0 findings, semantic <ol> + aria-current=page + BreadcrumbList JSON-LD"
    },
    {
      "name": "html_iframe_title_sandbox_cli.py",
      "repo_dir": "l3-portfolio/scripts/",
      "view": "Tab 4: Iframe & Form Sec",
      "wave": "W319",
      "lines": 473,
      "bytes": 20994,
      "rc": 0,
      "cmd": "python3 ../scripts/html_iframe_title_sandbox_cli.py --root site",
      "summary": "Live 131 HTML (0 iframes/srcdoc): 0 S1-S3/T1-T2 findings (prospective gate for Deep-Dive inline embeds)"
    },
    {
      "name": "html_link_noopener_lint_cli.py",
      "repo_dir": "l3-portfolio/scripts/",
      "view": "Tab 4: Iframe & Form Sec",
      "wave": "W321",
      "lines": 758,
      "bytes": 32574,
      "rc": 0,
      "cmd": "python3 ../scripts/html_link_noopener_lint_cli.py --root site",
      "summary": "Live 131 HTML (2 forms, 0 formtarget overrides): 0 F1-F3/M1 findings (prospective gate for CTA forms)"
    }
  ]
};
