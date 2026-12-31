// cwv-csp-print-hygiene-lab-data.js -- PF-47 / W99-2 static dataset.
// Read-only verified census of 18 tools/ Python CLIs (8,674 lines / 358,322 bytes
// across >= 256 non-test tools) plus live site/ scans and synthetic fixtures.
// Strict // line comments only, zero PII paths, zero RFC1918/CGNAT IPs.
window.CWV_CSP_PRINT_HYGIENE_DATA = {
  "schema": "l3-portfolio/cwv-csp-print-hygiene-lab-data/v1",
  "feature_id": "PF-47",
  "wave": "W99-2",
  "verified_date": "2026-12-25",
  "pii_paths": 0,
  "n_tools_wired": 18,
  "tools_lines_total": 8674,
  "tools_bytes_total": 358322,
  "coverage_baseline": {
    "tools_py_min_floor": 256,
    "tools_py_live_non_test": 256,
    "wired_tools_count": 18,
    "cmd_k_entries_before": 100,
    "cmd_k_entries_after": 103
  },
  "provenance": {
    "disk_census": "Exact line counts, byte sizes, and >= 256 non-test tool floor measured directly on disk 2026-12-25 across tools/ Python CLIs.",
    "live_site_audits": "check_preload_font_budget.py (130 site HTML pages, 0 findings, 1 advisory), check_robots_crawl_traps.py (site/robots.txt: 9 groups, 0 traps), and check_print_media_rules.py (66 site CSS files, 305 findings, 8 advisories) executed live against site/ on 2026-12-25.",
    "synthetic_fixtures": "CWV budget snapshots, CSP spec, security-header profiles, print/motion/contrast/focus examples, inline-SVG examples, VTT syntax fixtures, webmanifest examples, reading-level drafts, latency-tail CSV, and pass-rate sparkline CSV come verbatim from each tool's deterministic synthetic reference fixture under tools/ or fixtures/."
  },
  "cwv_svg_font": {
    "budgets": {
      "lcp_ms": 2500,
      "cls": 0.10,
      "inp_ms": 200,
      "bytes": 500000
    },
    "single_audit": {
      "lcp_ms": 2400,
      "lcp_band": "GOOD",
      "cls": 0.04,
      "cls_band": "GOOD",
      "inp_ms": 180,
      "inp_band": "GOOD",
      "verdict": "ON-BUDGET",
      "good_count": 3,
      "over_count": 0
    },
    "snapshots": [
      {
        "label": "2026-12-14 desktop (pre-optimize)",
        "short": "Dec 14 Desktop",
        "lcp_ms": 3100,
        "cls": 0.18,
        "inp_ms": 240,
        "bytes": 612000,
        "on_budget_default": false,
        "pass_cells_default": 0,
        "provenance": "Synthetic fixture (tools/cwv_budget_scorecard_example.json)"
      },
      {
        "label": "2026-12-21 desktop (post-cache)",
        "short": "Dec 21 Desktop",
        "lcp_ms": 2400,
        "cls": 0.04,
        "inp_ms": 180,
        "bytes": 486000,
        "on_budget_default": true,
        "pass_cells_default": 4,
        "provenance": "Synthetic fixture (tools/cwv_budget_scorecard_example.json)"
      },
      {
        "label": "2026-12-21 mobile 390px",
        "short": "Dec 21 Mobile 390",
        "lcp_ms": 2480,
        "cls": 0.06,
        "inp_ms": 195,
        "bytes": 491000,
        "on_budget_default": true,
        "pass_cells_default": 4,
        "provenance": "Synthetic fixture (tools/cwv_budget_scorecard_example.json)"
      }
    ],
    "inline_svg_budget": {
      "max_svg_bytes": 4096,
      "max_page_svg_bytes": 16384,
      "icon_bytes": 1024,
      "documents": [
        {
          "name": "clean.html",
          "svgs": 4,
          "svg_bytes": 453,
          "max_single_bytes": 234,
          "findings": 0,
          "advisories": 5,
          "status": "PASS",
          "detail": "4 inline SVGs (453B total, max 234B) — all valid viewBox & aria"
        },
        {
          "name": "defective.html",
          "svgs": 11,
          "svg_bytes": 16511,
          "max_single_bytes": 9890,
          "findings": 8,
          "advisories": 13,
          "status": "FAIL",
          "detail": "16,511B > 16,384B page cap (D7); 9,890B single SVG > 4,096B (D5); D1-D8 laws triggered"
        }
      ],
      "bars": [
        { "label": "clean #1 (L8)", "doc": "clean.html", "bytes": 100, "law": "OK" },
        { "label": "clean #2 (L11)", "doc": "clean.html", "bytes": 234, "law": "OK" },
        { "label": "clean #3 (L18)", "doc": "clean.html", "bytes": 119, "law": "OK" },
        { "label": "def #1-6 (L8-25)", "doc": "defective.html", "bytes": 529, "law": "D1-D4/D8" },
        { "label": "def #7 (L28)", "doc": "defective.html", "bytes": 158, "law": "OK" },
        { "label": "def #8 (L35)", "doc": "defective.html", "bytes": 3493, "law": "NEAR CAP" },
        { "label": "def #9 (L66)", "doc": "defective.html", "bytes": 9890, "law": "D5 OVER" },
        { "label": "def #10 (L186)", "doc": "defective.html", "bytes": 2424, "law": "D7 PAGE" },
        { "label": "def #11 (L223)", "doc": "defective.html", "bytes": 75, "law": "D6 UNCLOSED" }
      ],
      "findings_list": [
        { "law": "D1", "kind": "svg_missing_viewbox", "line": 8, "detail": "Inline <svg> missing viewBox cannot scale cleanly" },
        { "law": "D2", "kind": "svg_invalid_viewbox", "line": 14, "detail": "viewBox='bad' is not four finite numbers" },
        { "law": "D3", "kind": "svg_nonpositive_viewbox", "line": 11, "detail": "viewBox='0 0 0 10' has width=0.0 (draws nothing)" },
        { "law": "D4", "kind": "svg_missing_aria", "line": 8, "detail": "Non-decorative <svg> lacks accessible name" },
        { "law": "D5", "kind": "svg_over_budget", "line": 66, "detail": "9,890B exceeds --max-svg-bytes 4,096B" },
        { "law": "D6", "kind": "svg_unclosed", "line": 223, "detail": "Malformed <svg> with no matching </svg>" },
        { "law": "D7", "kind": "page_over_budget", "line": 0, "detail": "16,511B page inline SVG exceeds 16,384B cap" },
        { "law": "D8", "kind": "svg_duplicate_id", "line": 20, "detail": "Duplicate id='grad' collides across host document" }
      ]
    },
    "preload_font_live": {
      "pages_scanned": 130,
      "findings": 0,
      "advisories": 1,
      "hero_budget_kb": 300,
      "font_budget_kb": 150,
      "font_bytes_site": 0,
      "advisory_detail": "jepa-vs-llm-eval-translation-matrix.html: inline data:image/jpeg hero candidate has unmeasurable file bytes (hero_budget_unknown)",
      "provenance": "Live site/ audit (check_preload_font_budget.py, 2026-12-25)"
    }
  },
  "csp_headers_robots": {
    "csp_policy": {
      "site": "ai-eval-portfolio",
      "strict": true,
      "directives_count": 12,
      "violations": 0,
      "warnings": 0,
      "header": "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; manifest-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; upgrade-insecure-requests",
      "directives": [
        { "name": "default-src", "sources": "'self'", "role": "Same-origin default fallback for zero-build static assets" },
        { "name": "script-src", "sources": "'self'", "role": "Zero inline scripts, zero unsafe-eval, zero third-party CDNs" },
        { "name": "style-src", "sources": "'self'", "role": "External local stylesheets only (zero inline style= sinks)" },
        { "name": "img-src", "sources": "'self' data:", "role": "Local WebP/PNG assets plus data-URI inline previews" },
        { "name": "font-src", "sources": "'self'", "role": "System font stack only; blocks remote Google Fonts leaks" },
        { "name": "connect-src", "sources": "'self'", "role": "Zero telemetry beacons or outbound XHR/fetch origins" },
        { "name": "manifest-src", "sources": "'self'", "role": "Local webmanifest origin lock" },
        { "name": "object-src", "sources": "'none'", "role": "Disables legacy plugin/Flash object embeds" },
        { "name": "frame-ancestors", "sources": "'none'", "role": "Clickjacking shield superseding X-Frame-Options" },
        { "name": "base-uri", "sources": "'self'", "role": "Blocks injected <base href> relative-URL hijacking" },
        { "name": "form-action", "sources": "'self'", "role": "Restricts form submissions to same-origin endpoints" },
        { "name": "upgrade-insecure-requests", "sources": "(flag)", "role": "Upgrades any legacy HTTP subresource request to HTTPS" }
      ]
    },
    "security_headers": {
      "files": 3,
      "sites_total": 10,
      "findings_total": 14,
      "advisories_total": 8,
      "profiles": [
        { "name": "portfolio-clean", "file": "fixtures/security-headers/clean.json", "findings": 0, "advisories": 0, "issue": "Strict CSP + HSTS preload + nosniff clean" },
        { "name": "explainer-clean", "file": "fixtures/security-headers/clean.json", "findings": 0, "advisories": 0, "issue": "Clean static explainer sub-path policy" },
        { "name": "ignored-inline", "file": "fixtures/security-headers/defects.json", "findings": 0, "advisories": 3, "issue": "unsafe_inline_ignored + HSTS/XFO advisories" },
        { "name": "inline-scripts", "file": "fixtures/security-headers/defects.json", "findings": 1, "advisories": 1, "issue": "script_src_unsafe_inline + unsafe_eval_present" },
        { "name": "preload-incomplete", "file": "fixtures/security-headers/defects.json", "findings": 1, "advisories": 2, "issue": "hsts_preload_incomplete + max-age advisories" },
        { "name": "framable", "file": "fixtures/security-headers/defects.json", "findings": 2, "advisories": 1, "issue": "frame_ancestors_missing + HSTS max-age too low" },
        { "name": "report-only-only", "file": "fixtures/security-headers/defects.json", "findings": 2, "advisories": 0, "issue": "csp_report_only without enforcing CSP + nosniff_missing" },
        { "name": "no-policy-at-all", "file": "fixtures/security-headers/defects.json", "findings": 2, "advisories": 0, "issue": "csp_missing + hsts_missing" },
        { "name": "wildcard-ancestors", "file": "fixtures/security-headers/defects.json", "findings": 3, "advisories": 1, "issue": "frame_ancestors_wildcard + script_src_wildcard + HSTS zero" },
        { "name": "duplicate-and-malformed", "file": "fixtures/security-headers/defects.json", "findings": 3, "advisories": 0, "issue": "csp_directive_duplicate + malformed + hsts_max_age_invalid" }
      ]
    },
    "robots_crawl_traps": {
      "live_site_robots": {
        "name": "site/robots.txt (LIVE)",
        "groups": 9,
        "rules": 9,
        "site_wide_disallow": false,
        "sitemaps": 1,
        "findings": 0,
        "laws": "CLEAN (rc=0)",
        "detail": "9 UA groups (* + GPTBot/ClaudeBot/PerplexityBot allow + CCBot/Google-Extended/anthropic-ai disallow), HTTPS sitemap declared"
      },
      "drafts": [
        {
          "name": "site/robots.txt (LIVE)",
          "source": "Live site/robots.txt",
          "groups": 9,
          "rules": 9,
          "findings": 0,
          "laws": "CLEAN",
          "detail": "HTTPS https://jonathonhendersonphd.com/sitemap.xml; zero crawl traps"
        },
        {
          "name": "clean.txt",
          "source": "tools/robots_crawl_trap_examples/clean.txt",
          "groups": 2,
          "rules": 3,
          "findings": 0,
          "laws": "CLEAN",
          "detail": "Synthetic clean draft with * + badbot groups and HTTPS sitemap"
        },
        {
          "name": "missing_sitemap.txt",
          "source": "tools/robots_crawl_trap_examples/missing_sitemap.txt",
          "groups": 1,
          "rules": 1,
          "findings": 1,
          "laws": "T5",
          "detail": "Missing Sitemap: directive forces crawler discovery fallback"
        },
        {
          "name": "trap.txt",
          "source": "tools/robots_crawl_trap_examples/trap.txt",
          "groups": 1,
          "rules": 3,
          "findings": 7,
          "laws": "T1,T2,T3,T4x2,T6,T7",
          "detail": "Disallow: / traps entire site; blocked/relative/HTTP/duplicate sitemaps + orphan rule"
        }
      ]
    }
  },
  "print_motion_contrast_focus": {
    "print_media": {
      "fixture_files": 3,
      "fixture_findings": 9,
      "fixture_advisories": 4,
      "live_css_files": 66,
      "live_findings": 305,
      "live_advisories": 8,
      "live_breakdown": [
        { "kind": "orphans_missing", "count": 65 },
        { "kind": "widows_missing", "count": 65 },
        { "kind": "video_not_hidden", "count": 62 },
        { "kind": "heading_guard_missing", "count": 59 },
        { "kind": "nav_not_hidden", "count": 27 },
        { "kind": "chrome_not_hidden", "count": 26 },
        { "kind": "print_media_missing", "count": 1 }
      ]
    },
    "reduced_motion": {
      "file": "tools/check_reduced_motion_example.css",
      "rules_seen": 8,
      "motion_rules": 5,
      "reduced_blocks": 1,
      "keyframes_seen": 2,
      "findings_count": 4,
      "advisories_count": 1,
      "laws": [
        { "law": "R1", "count": 1, "kind": "animation_without_reduced_motion", "detail": ".float-badge animation lacks reduced-motion fallback (L16)" },
        { "law": "R2", "count": 2, "kind": "transition_without_reduced_motion", "detail": ".hero (L19) & .slide2 (L22) transitions lack reduced-motion reset" },
        { "law": "R3", "count": 1, "kind": "reduced_motion_query_malformed", "detail": "(prefers-reduced-motion) missing ': reduce' colon (L36)" },
        { "law": "A1", "count": 1, "kind": "keyframes_unreferenced", "detail": "@keyframes unused-anim never referenced (advisory, L28)" }
      ]
    },
    "contrast_pairs": [
      { "source": "legible.json", "pair": "text / bg", "axis": "chart_text", "ratio": 16.27, "target_label": "4.5:1 AA", "status_default": "PASS AAA", "detail": "High-contrast chart label on dark obsidian canvas" },
      { "source": "color_contrast.css", "pair": ".page (--fg-primary / --bg-page)", "axis": "css_token", "ratio": 16.02, "target_label": "7.0:1 AAA", "status_default": "PASS AAA", "detail": "Primary body token passes WCAG AAA (>= 7.0:1)" },
      { "source": "legible.json", "pair": "ours / bg", "axis": "chart_series", "ratio": 9.22, "target_label": "3.0:1 UI", "status_default": "PASS AAA", "detail": "Primary benchmark series clearly legible against canvas" },
      { "source": "legible.json", "pair": "ablation / bg", "axis": "chart_text", "ratio": 7.57, "target_label": "4.5:1 AA", "status_default": "PASS AAA", "detail": "Ablation series label exceeds AAA text contrast" },
      { "source": "color_contrast.css", "pair": ".card (--fg-muted / --bg-surface)", "axis": "css_token", "ratio": 6.86, "target_label": "4.5:1 AA", "status_default": "PASS AA", "detail": "Passes AA (4.5:1), just below AAA (7.0:1)" },
      { "source": "legible.json", "pair": "baseline / bg", "axis": "chart_series", "ratio": 6.00, "target_label": "3.0:1 UI", "status_default": "PASS AA", "detail": "Baseline curve passes non-text and AA contrast" },
      { "source": "single_series.json", "pair": "only / bg", "axis": "chart_series", "ratio": 5.81, "target_label": "3.0:1 UI", "status_default": "PASS AA", "detail": "Single-series clean palette passes 3:1 & 4.5:1" },
      { "source": "color_contrast.css", "pair": ".footer (--fg-dim / --bg-page)", "axis": "css_token", "ratio": 3.91, "target_label": "4.5:1 AA", "status_default": "FAIL AA", "detail": "Below 4.5:1 normal-text AA floor (passes 3.0:1 UI only)" },
      { "source": "defective.json", "pair": "text / bg (defective)", "axis": "chart_text", "ratio": 1.80, "target_label": "4.5:1 AA", "status_default": "FAIL C3", "detail": "C3 text_below_aa: illegible chart axis text" },
      { "source": "defective.json", "pair": "baseline / bg (defective)", "axis": "chart_series", "ratio": 1.57, "target_label": "3.0:1 UI", "status_default": "FAIL C1", "detail": "C1 series_below_non_text + C4 duplicate colour with ours" },
      { "source": "defective.json", "pair": "ablation / bg (defective)", "axis": "chart_series", "ratio": 1.24, "target_label": "3.0:1 UI", "status_default": "FAIL C1", "detail": "C1 series_below_non_text: vanishes on light surface" }
    ],
    "focus_order": {
      "file": "tools/check_focus_order_example.html",
      "elements_seen": 17,
      "anchors_seen": 2,
      "findings": [
        { "law": "K1", "kind": "positive_tabindex", "line": 18, "detail": "tabindex='3' > 0 scrambles natural DOM tab order" },
        { "law": "K2", "kind": "card_click_no_button_semantics", "line": 20, "detail": "<article onclick> unreachable by keyboard (missing button role + tabindex)" },
        { "law": "K3", "kind": "anchor_missing_href", "line": 26, "detail": "<a> without href is neither focusable nor a valid link" },
        { "law": "K4", "kind": "skip_nav_missing", "line": 26, "detail": "No skip-nav anchor resolving to existing landmark id (WCAG 2.4.1)" }
      ],
      "advisories": [
        { "law": "A1", "kind": "redundant_tabindex_zero", "line": 30, "detail": "tabindex='0' redundant on natively focusable <button>" }
      ]
    },
    "focus_outline": {
      "file": "tools/focus_outline_example.css",
      "total_rules": 10,
      "ok_count": 5,
      "flagged_count": 5,
      "rules": [
        { "line": 4, "selector": ".skip-link", "kind": "outline:none", "verdict": "ok", "replacement": ".skip-link:focus" },
        { "line": 8, "selector": "a", "kind": "outline:none", "verdict": "flagged", "replacement": "none" },
        { "line": 11, "selector": ".tab:focus-visible", "kind": "outline:none", "verdict": "ok", "replacement": "self:box-shadow" },
        { "line": 14, "selector": ".card:hover", "kind": "outline:none", "verdict": "flagged", "replacement": "none" },
        { "line": 22, "selector": ".mark", "kind": "outline:none", "verdict": "flagged", "replacement": "none" },
        { "line": 22, "selector": ".skip-link", "kind": "outline:none", "verdict": "ok", "replacement": ".skip-link:focus" },
        { "line": 26, "selector": ".mob", "kind": "outline:none", "verdict": "ok", "replacement": ".mob:focus" },
        { "line": 32, "selector": ".mob2", "kind": "outline-style:none", "verdict": "flagged", "replacement": "none" },
        { "line": 37, "selector": ".q", "kind": "outline:none", "verdict": "ok", "replacement": ".q:focus" },
        { "line": 41, "selector": ".w0", "kind": "outline-width:0", "verdict": "flagged", "replacement": "none" }
      ]
    }
  },
  "vtt_manifest_read_trend": {
    "vtt_syntax": {
      "files": 2,
      "cues": 8,
      "findings": 15,
      "advisories": 4,
      "docs": [
        { "file": "fixtures/vtt-syntax/clean.vtt", "header": "WEBVTT", "blocks": 5, "cues": 3, "findings": 0, "advisories": 0, "status": "PASS" },
        { "file": "fixtures/vtt-syntax/defects.vtt", "header": "WEBVTTX", "blocks": 7, "cues": 5, "findings": 15, "advisories": 4, "status": "FAIL" }
      ]
    },
    "webmanifest": {
      "files": 3,
      "findings": 10,
      "advisories": 4,
      "docs": [
        { "file": "installable.webmanifest", "icons": 3, "required": "192x192, 512x512", "satisfied": "2/2", "findings": 0, "status": "PASS" },
        { "file": "defective.webmanifest", "icons": 6, "required": "192x192, 512x512", "satisfied": "1/2", "findings": 7, "status": "FAIL" },
        { "file": "no_manifest_members.webmanifest", "icons": 0, "required": "192x192, 512x512", "satisfied": "0/2", "findings": 3, "status": "FAIL" }
      ]
    },
    "reading_level": {
      "files": 3,
      "findings": 6,
      "docs": [
        { "file": "clean.md", "avg_words": 8.75, "longest_words": 15, "passive_pct": 0.0, "jargon_pct": 0.0, "findings": 0, "laws": "CLEAN" },
        { "file": "defective.md", "avg_words": 12.67, "longest_words": 40, "passive_pct": 33.3, "jargon_pct": 5.26, "findings": 5, "laws": "J1x2,J2,P1,S1" },
        { "file": "no_prose.md", "avg_words": 0.0, "longest_words": 0, "passive_pct": 0.0, "jargon_pct": 0.0, "findings": 1, "laws": "X1" }
      ]
    },
    "latency_tail": {
      "source": "tools/latency_tail_regression_diff_card_example.csv",
      "total_rows": 260,
      "tools_compared": 6,
      "tools_unpaired": 1,
      "unpaired_tool": "ocr-extract",
      "default_tolerance_pct": 10,
      "default_regression_count": 3,
      "rows": [
        { "tool": "browser-click", "n_base": 20, "n_cand": 20, "p50_base": 209, "p50_cand": 289, "p50_pct": 38.3, "p95_base": 218, "p95_cand": 298, "p95_pct": 36.7, "p99_base": 219, "p99_cand": 299, "p99_pct": 36.5 },
        { "tool": "vision-screenshot", "n_base": 20, "n_cand": 20, "p50_base": 509, "p50_cand": 509, "p50_pct": 0.0, "p95_base": 518, "p95_cand": 518, "p95_pct": 0.0, "p99_base": 519, "p99_cand": 600, "p99_pct": 15.6 },
        { "tool": "file-read", "n_base": 20, "n_cand": 20, "p50_base": 91, "p50_cand": 101, "p50_pct": 11.0, "p95_base": 100, "p95_cand": 110, "p95_pct": 10.0, "p99_base": 101, "p99_cand": 111, "p99_pct": 9.9 },
        { "tool": "shell-exec", "n_base": 20, "n_cand": 20, "p50_base": 309, "p50_cand": 340, "p50_pct": 10.0, "p95_base": 318, "p95_cand": 345, "p95_pct": 8.5, "p99_base": 319, "p99_cand": 345, "p99_pct": 8.2 },
        { "tool": "browser-navigate", "n_base": 20, "n_cand": 20, "p50_base": 109, "p50_cand": 113, "p50_pct": 3.7, "p95_base": 118, "p95_cand": 122, "p95_pct": 3.4, "p99_base": 119, "p99_cand": 123, "p99_pct": 3.4 },
        { "tool": "http-fetch", "n_base": 20, "n_cand": 20, "p50_base": 159, "p50_cand": 129, "p50_pct": -18.9, "p95_base": 168, "p95_cand": 138, "p95_pct": -17.9, "p99_base": 169, "p99_cand": 139, "p99_pct": -17.8 }
      ]
    },
    "pass_rate_trend": {
      "n_runs": 8,
      "delta_pp": -7.2,
      "noise_pp": 4.942,
      "noise_floor_pp": 0.556,
      "verdict": "within noise",
      "move_is_real": false,
      "best": { "run": "r03", "rate": 95.6 },
      "worst": { "run": "r07", "rate": 83.3 },
      "runs": [
        { "run": "r01", "passed": 171, "total": 180, "rate": 95.0 },
        { "run": "r02", "passed": 169, "total": 180, "rate": 93.9 },
        { "run": "r03", "passed": 172, "total": 180, "rate": 95.6 },
        { "run": "r04", "passed": 166, "total": 180, "rate": 92.2 },
        { "run": "r05", "passed": 160, "total": 180, "rate": 88.9 },
        { "run": "r06", "passed": 164, "total": 180, "rate": 91.1 },
        { "run": "r07", "passed": 150, "total": 180, "rate": 83.3 },
        { "run": "r08", "passed": 158, "total": 180, "rate": 87.8 }
      ]
    }
  },
  "tools": [
    {
      "name": "cwv_budget_scorecard_html.py",
      "view": "Tab 1: CWV, SVG & Font",
      "lines": 308,
      "bytes": 11981,
      "rc": 0,
      "cmd": "python3 tools/cwv_budget_scorecard_html.py tools/cwv_budget_scorecard_example.json --json",
      "summary": "3 synthetic CWV snapshots (2/3 on-budget, 8/12 pass cells; Dec 14 over vs Dec 21 desktop/mobile clean)"
    },
    {
      "name": "core_web_vitals_budget_md.py",
      "view": "Tab 1: CWV, SVG & Font",
      "lines": 237,
      "bytes": 8058,
      "rc": 0,
      "cmd": "python3 tools/core_web_vitals_budget_md.py tools/core_web_vitals_budget_example.json --json",
      "summary": "Single-origin CWV audit: LCP 2400ms GOOD, CLS 0.04 GOOD, INP 180ms GOOD (3/3 ON-BUDGET)"
    },
    {
      "name": "check_inline_svg_budget.py",
      "view": "Tab 1: CWV, SVG & Font",
      "lines": 616,
      "bytes": 26204,
      "rc": 2,
      "cmd": "python3 tools/check_inline_svg_budget.py --json tools/inline_svg_budget_examples/clean.html tools/inline_svg_budget_examples/defective.html",
      "summary": "clean.html (4 SVGs, 453B, 0 finds) vs defective.html (11 SVGs, 16,511B > 16KB cap, 8 finds D1-D8)"
    },
    {
      "name": "check_preload_font_budget.py",
      "view": "Tab 1: CWV, SVG & Font",
      "lines": 420,
      "bytes": 16806,
      "rc": 0,
      "cmd": "python3 tools/check_preload_font_budget.py --json",
      "summary": "Live site/ scan: 130 HTML pages, 0 findings, 0B webfont bloat, 1 advisory (data-URI hero)"
    },
    {
      "name": "build_csp_policy.py",
      "view": "Tab 2: CSP, Headers & Robots",
      "lines": 615,
      "bytes": 23697,
      "rc": 0,
      "cmd": "python3 tools/build_csp_policy.py --json tools/csp_policy_example.json",
      "summary": "Strict static-site CSP header: 12 directives, 0 violations, 0 warnings"
    },
    {
      "name": "check_security_headers.py",
      "view": "Tab 2: CSP, Headers & Robots",
      "lines": 509,
      "bytes": 22201,
      "rc": 2,
      "cmd": "python3 tools/check_security_headers.py --root fixtures/security-headers --json",
      "summary": "10 synthetic site profiles (3 files): 2 clean, 8 defective/advisory (14 findings, 8 advisories)"
    },
    {
      "name": "check_robots_crawl_traps.py",
      "view": "Tab 2: CSP, Headers & Robots",
      "lines": 471,
      "bytes": 20268,
      "rc": 0,
      "cmd": "python3 tools/check_robots_crawl_traps.py --json site/robots.txt",
      "summary": "Live site/robots.txt CLEAN (9 UA groups, 0 findings) vs 3 synthetic drafts (8 findings T1-T7)"
    },
    {
      "name": "check_print_media_rules.py",
      "view": "Tab 3: Print, Motion & Focus",
      "lines": 599,
      "bytes": 23607,
      "rc": 2,
      "cmd": "python3 tools/check_print_media_rules.py --root fixtures/print-media --json",
      "summary": "3 fixture CSS files (9 findings, 4 adv); live site/ 66 CSS files (305 findings, 8 adv)"
    },
    {
      "name": "check_reduced_motion.py",
      "view": "Tab 3: Print, Motion & Focus",
      "lines": 389,
      "bytes": 15466,
      "rc": 1,
      "cmd": "python3 tools/check_reduced_motion.py --json tools/check_reduced_motion_example.css",
      "summary": "8 CSS rules (5 motion, 1 reduced block): 4 findings (R1, R2x2, R3) + 1 A1 advisory"
    },
    {
      "name": "check_chart_palette_contrast.py",
      "view": "Tab 3: Print, Motion & Focus",
      "lines": 501,
      "bytes": 23141,
      "rc": 2,
      "cmd": "python3 tools/check_chart_palette_contrast.py --json --root tools/chart_palette_examples",
      "summary": "3 JSON palettes (12 pairs): legible/single clean (up to 16.27:1), defective 8 findings (X1/C1/C3/C4)"
    },
    {
      "name": "check_color_contrast.py",
      "view": "Tab 3: Print, Motion & Focus",
      "lines": 346,
      "bytes": 12231,
      "rc": 1,
      "cmd": "python3 tools/check_color_contrast.py --json tools/check_color_contrast_example.css",
      "summary": "6 tokens / 4 pairs: .page 16.02:1 AAA, .card 6.86:1 AA, .footer 3.91:1 fail, .badge undefined var"
    },
    {
      "name": "check_focus_order.py",
      "view": "Tab 3: Print, Motion & Focus",
      "lines": 294,
      "bytes": 11968,
      "rc": 1,
      "cmd": "python3 tools/check_focus_order.py --json tools/check_focus_order_example.html",
      "summary": "17 elements / 2 anchors: 4 findings (K1 tabindex=3, K2 onclick card, K3 no href, K4 no skip-nav)"
    },
    {
      "name": "focus_outline_verifier.py",
      "view": "Tab 3: Print, Motion & Focus",
      "lines": 288,
      "bytes": 9740,
      "rc": 2,
      "cmd": "python3 tools/focus_outline_verifier.py --css tools/focus_outline_example.css",
      "summary": "10 outline-removal rules: 5 ok (:focus/:focus-visible replacement), 5 flagged WCAG 2.4.7 defects"
    },
    {
      "name": "check_vtt_syntax.py",
      "view": "Tab 4: VTT, Manifest & Trend",
      "lines": 473,
      "bytes": 20409,
      "rc": 2,
      "cmd": "python3 tools/check_vtt_syntax.py --root fixtures/vtt-syntax --json",
      "summary": "2 WebVTT fixtures (8 cues): clean.vtt 0 findings vs defects.vtt 15 findings & 4 advisories"
    },
    {
      "name": "check_webmanifest_consistency.py",
      "view": "Tab 4: VTT, Manifest & Trend",
      "lines": 562,
      "bytes": 25742,
      "rc": 2,
      "cmd": "python3 tools/check_webmanifest_consistency.py --json --root tools/webmanifest_examples",
      "summary": "3 manifests: installable.webmanifest PASS (192/512) vs defective & empty (10 findings, 4 advisories)"
    },
    {
      "name": "check_reading_level_score.py",
      "view": "Tab 4: VTT, Manifest & Trend",
      "lines": 725,
      "bytes": 31867,
      "rc": 2,
      "cmd": "python3 tools/check_reading_level_score.py --json tools/reading_level_examples/clean.md tools/reading_level_examples/defective.md tools/reading_level_examples/no_prose.md",
      "summary": "3 MD drafts: clean.md (8.75w/sent, 0% passive) vs defective.md (40w max, 33.3% passive, 5 finds)"
    },
    {
      "name": "latency_tail_regression_diff_card_html.py",
      "view": "Tab 4: VTT, Manifest & Trend",
      "lines": 722,
      "bytes": 29423,
      "rc": 3,
      "cmd": "python3 tools/latency_tail_regression_diff_card_html.py --format json tools/latency_tail_regression_diff_card_example.csv",
      "summary": "260 rows (6 paired + 1 unpaired): 3 tail regressions >10% (browser-click +36.5%, vision-screenshot +15.6%, file-read +10.0%)"
    },
    {
      "name": "pass_rate_trend_sparkline_card_html.py",
      "view": "Tab 4: VTT, Manifest & Trend",
      "lines": 599,
      "bytes": 25513,
      "rc": 0,
      "cmd": "python3 tools/pass_rate_trend_sparkline_card_html.py --json tools/pass_rate_trend_sparkline_card_example.csv",
      "summary": "8 eval runs (r01 95.0% -> r08 87.8%, -7.2pp vs 4.94pp MAD noise -> within noise, move_is_real=false)"
    }
  ]
};
