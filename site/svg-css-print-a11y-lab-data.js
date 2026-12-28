// Generated read-only data bundle for site/svg-css-print-a11y-lab.html (PF-38 / W81-2).
// Exact sanitized parity with 4 read-only reports JSON snapshots (7,902 bytes)
// plus 11 live deterministic CLI census snapshots across 11 stdlib auditors (5,952 lines).
// Zero external URLs, zero local paths, zero RFC1918/CGNAT IPs, zero raw mailto.
window.SVG_CSS_PRINT_A11Y_DATA = {
  "schema": "l3-portfolio/svg-css-print-a11y-lab-data/v1",
  "wave": "W81-2",
  "feature_id": "PF-38",
  "pii_paths": 0,
  "n_datasets": 4,
  "n_site_audit": 0,
  "n_synthetic_fixture": 4,
  "findings_total": 14,
  "advisories_total": 5,
  "sources_total_bytes": 7902,
  "n_parity_scripts": 11,
  "parity_scripts_lines_total": 5966,
  "parity_scripts_bytes_total": 256621,
  "census_note": {
    "html_files_scanned": 121,
    "includes_untracked_fragment": "site/page.html",
    "css_files_scanned": 57,
    "js_files_scanned": 104,
    "note": "Pre-edit live CLI snapshots read 121 site/**/*.html files including the pre-existing untracked 2-line CSS fragment site/page.html (which triggers T1/M1 in dup_desc and 1 missing-icon count in favicon_link)."
  },
  "color_contrast_audit": {
    "schema": "l3-portfolio/color-contrast/v1",
    "census": {
      "tokens_seen": 6,
      "pairs_seen": 4,
      "pairs_computed": 3,
      "aa_pass": 2,
      "aaa_pass": 1
    },
    "findings": [
      {
        "law": "pair_below_aa",
        "line": 24,
        "detail": ".footer: var(--fg-dim) on var(--bg-page) => 3.91:1, below AA (4.5:1) for normal text"
      },
      {
        "law": "pair_below_aaa",
        "line": 19,
        "detail": ".card: var(--fg-muted) on var(--bg-surface) => 6.86:1, passes AA but is below AAA (7.0:1) for normal text"
      },
      {
        "law": "pair_undefined_var",
        "line": 28,
        "detail": ".badge: color var(--fg-ghost) references --fg-ghost; the contrast ratio cannot be computed"
      }
    ],
    "advisories": [
      {
        "law": "pair_passes_aaa",
        "line": 14,
        "detail": ".page: var(--fg-primary) on var(--bg-page) => 16.02:1, passes AAA (>= 7.0:1) for normal text"
      }
    ],
    "by_law": {
      "pair_below_aa": 1,
      "pair_below_aaa": 1,
      "pair_undefined_var": 1
    },
    "by_code": {
      "pair_passes_aaa": 1
    },
    "rc": 1
  },
  "heading_outline_audit": {
    "by_law": {
      "O1": 0,
      "O2": 1,
      "O3": 1
    },
    "files": [
      {
        "file": "tools/heading_outline_example.html",
        "findings": [
          {
            "detail": "section anchor '#method' repeats (first at line 9)",
            "file": "tools/heading_outline_example.html",
            "kind": "anchor_collision",
            "law": "O3",
            "line": 10
          },
          {
            "detail": "h2 -> h4: heading level jumps more than one",
            "file": "tools/heading_outline_example.html",
            "kind": "level_skip",
            "law": "O2",
            "line": 11
          }
        ],
        "headings": 6,
        "outline": [
          "- [Portfolio Heading Outline Example](#portfolio-heading-outline-example)",
          "  - [Method](#method)",
          "  - [Method](#method)",
          "      - [Results](#results)",
          "    - [Custom Anchor Section](#custom-anchor)",
          "  - [Conclusion](#conclusion)"
        ],
        "stats": {
          "anchor_collision": 1,
          "first_heading_not_h1": 0,
          "headings_total": 6,
          "level_skip": 1
        }
      }
    ],
    "files_scanned": 1,
    "findings": [
      {
        "detail": "section anchor '#method' repeats (first at line 9)",
        "file": "tools/heading_outline_example.html",
        "kind": "anchor_collision",
        "law": "O3",
        "line": 10
      },
      {
        "detail": "h2 -> h4: heading level jumps more than one",
        "file": "tools/heading_outline_example.html",
        "kind": "level_skip",
        "law": "O2",
        "line": 11
      }
    ],
    "headings_total": 6,
    "read_errors": [],
    "schema": "l3-portfolio/heading-outline/v1"
  },
  "print_media_rules_audit": {
    "advisories": [
      {
        "detail": "1 print-matching @media block(s) contain no declarations",
        "file": "fixtures/print-media/defects.css",
        "kind": "print_scope_empty",
        "line": 0,
        "selector": ""
      },
      {
        "detail": "chrome is hidden with visibility: hidden, which still occupies its layout box and prints as blank space; use display: none",
        "file": "fixtures/print-media/defects.css",
        "kind": "chrome_visibility_only",
        "line": 0,
        "selector": ""
      },
      {
        "detail": "chrome is hidden outside any @media block, so it is hidden on screen too; that does not satisfy the print laws",
        "file": "fixtures/print-media/defects.css",
        "kind": "chrome_hidden_globally",
        "line": 2,
        "selector": ".site-nav"
      },
      {
        "detail": "a heading guard uses the legacy page-break-after spelling; browsers alias it to break-after, but break-after is the documented property",
        "file": "fixtures/print-media/defects.css",
        "kind": "legacy_page_break_alias",
        "line": 0,
        "selector": ""
      }
    ],
    "by_kind": {
      "at_rule_unbalanced": 2,
      "chrome_hidden_globally": 1,
      "chrome_visibility_only": 1,
      "declaration_malformed": 1,
      "fragmentation_invalid": 2,
      "legacy_page_break_alias": 1,
      "nav_not_hidden": 1,
      "orphans_missing": 1,
      "print_scope_empty": 1,
      "video_not_hidden": 1,
      "widows_missing": 1
    },
    "config": {
      "nav_tokens": [
        "nav",
        "navbar",
        "site-nav",
        "site-header",
        "menu",
        "breadcrumb",
        "breadcrumbs",
        "skip-link",
        "topbar",
        "pagination",
        "pager"
      ],
      "video_tokens": [
        "video",
        "player",
        "video-card",
        "video-chrome",
        "vp-video",
        "poster",
        "controls",
        "deep-dive",
        "drawer",
        "lightbox"
      ]
    },
    "counts": {
      "advisories": 4,
      "errors": 0,
      "files": 3,
      "findings": 9
    },
    "errors": [],
    "files": [
      {
        "file": "fixtures/print-media/clean.css",
        "media_blocks": 1,
        "print_blocks": 1,
        "print_rules": 5,
        "top_level_rules": 3
      },
      {
        "file": "fixtures/print-media/defects.css",
        "media_blocks": 6,
        "print_blocks": 3,
        "print_rules": 7,
        "top_level_rules": 1
      },
      {
        "file": "fixtures/print-media/unbalanced.css",
        "media_blocks": 1,
        "print_blocks": 1,
        "print_rules": 2,
        "top_level_rules": 0
      }
    ],
    "findings": [
      {
        "detail": "print scope never sets display: none on a navigation selector",
        "file": "fixtures/print-media/defects.css",
        "kind": "nav_not_hidden",
        "line": 0,
        "selector": ""
      },
      {
        "detail": "orphans: '0' is not a positive integer",
        "file": "fixtures/print-media/defects.css",
        "kind": "fragmentation_invalid",
        "line": 28,
        "selector": "p"
      },
      {
        "detail": "widows: '-1' is not a positive integer",
        "file": "fixtures/print-media/defects.css",
        "kind": "fragmentation_invalid",
        "line": 28,
        "selector": "p"
      },
      {
        "detail": "declaration 'orphans 3' has no property name",
        "file": "fixtures/print-media/defects.css",
        "kind": "declaration_malformed",
        "line": 29,
        "selector": "q"
      },
      {
        "detail": "braces do not balance, so the print scope cannot be delimited",
        "file": "fixtures/print-media/unbalanced.css",
        "kind": "at_rule_unbalanced",
        "line": 0,
        "selector": ""
      },
      {
        "detail": "@media print block does not close",
        "file": "fixtures/print-media/unbalanced.css",
        "kind": "at_rule_unbalanced",
        "line": 1,
        "selector": ""
      },
      {
        "detail": "print scope never sets display: none on a video/player selector",
        "file": "fixtures/print-media/unbalanced.css",
        "kind": "video_not_hidden",
        "line": 0,
        "selector": ""
      },
      {
        "detail": "print scope declares no orphans; the initial value is 2 and an explicit guard is what survives a tall block",
        "file": "fixtures/print-media/unbalanced.css",
        "kind": "orphans_missing",
        "line": 0,
        "selector": ""
      },
      {
        "detail": "print scope declares no widows; the initial value is 2 and an explicit guard is what survives a tall block",
        "file": "fixtures/print-media/unbalanced.css",
        "kind": "widows_missing",
        "line": 0,
        "selector": ""
      }
    ],
    "schema": "l3-portfolio/print-media-rules/v1"
  },
  "dialog_focus_trap_clean": {
    "advisories": [],
    "advisories_total": 0,
    "by_law": {},
    "dialogs": 1,
    "findings": [],
    "findings_total": 0,
    "page_reports": [
      {
        "advisories": [],
        "dialogs": 1,
        "file": "clean.html",
        "findings": [],
        "rows": [
          {
            "aria_label": "",
            "aria_modal": "true",
            "close_controls": 1,
            "focusable_descendants": 3,
            "id": "deep-drawer",
            "index": 0,
            "labelled_by": "deep-title",
            "line": 3,
            "role": "dialog",
            "tag": "aside"
          }
        ]
      }
    ],
    "pages": 1,
    "schema": "l3-portfolio/dialog-focus-trap/v1"
  },
  "parity_scripts": [
    {
      "name": "svg_aria_label_hygiene_cli.py",
      "dir": "../scripts",
      "wave": "W161",
      "lines": 999,
      "bytes": 41811,
      "purpose": "SVG accessible-name binding & decorative intent hygiene",
      "command": "python3 ../scripts/svg_aria_label_hygiene_cli.py --root site --json"
    },
    {
      "name": "css_unused_var_audit_cli.py",
      "dir": "../scripts",
      "wave": "W306",
      "lines": 669,
      "bytes": 31016,
      "purpose": "Dead CSS custom-property & depth-0 declaration audit",
      "command": "python3 ../scripts/css_unused_var_audit_cli.py --root site --json"
    },
    {
      "name": "html_iframe_sandbox_audit_cli.py",
      "dir": "../scripts",
      "wave": "W158",
      "lines": 366,
      "bytes": 16034,
      "purpose": "Iframe title/sandbox/loading/referrer trust contract",
      "command": "python3 ../scripts/html_iframe_sandbox_audit_cli.py --root site --json"
    },
    {
      "name": "html_landmark_role_cli.py",
      "dir": "../scripts",
      "wave": "W142",
      "lines": 573,
      "bytes": 26084,
      "purpose": "Landmark role vs native tag & named-region audit",
      "command": "python3 ../scripts/html_landmark_role_cli.py --root site --json-out /tmp/landmark-role.json --quiet"
    },
    {
      "name": "html_landmark_count_cli.py",
      "dir": "../scripts",
      "wave": "W141",
      "lines": 541,
      "bytes": 23417,
      "purpose": "Landmark-count census & AN1-AN5 anomaly detector",
      "command": "python3 ../scripts/html_landmark_count_cli.py --root site --json-out /tmp/landmark-count.json --quiet"
    },
    {
      "name": "html_favicon_link_audit_cli.py",
      "dir": "../scripts",
      "wave": "W159",
      "lines": 365,
      "bytes": 15074,
      "purpose": "Favicon link type/sizes/ico-fallback contract audit",
      "command": "python3 ../scripts/html_favicon_link_audit_cli.py --root site --json"
    },
    {
      "name": "portfolio_css_fontstack_cli.py",
      "dir": "../scripts",
      "wave": "W275",
      "lines": 540,
      "bytes": 21500,
      "purpose": "CSS font-family stack & generic fallback census",
      "command": "python3 ../scripts/portfolio_css_fontstack_cli.py --root site --include-html --json"
    },
    {
      "name": "portfolio_dup_desc_cli.py",
      "dir": "../scripts",
      "wave": "W274",
      "lines": 528,
      "bytes": 22184,
      "purpose": "Duplicate/missing <title> & meta-description length audit",
      "command": "python3 ../scripts/portfolio_dup_desc_cli.py --root site --json"
    },
    {
      "name": "check_color_token_contrast.py",
      "dir": "scripts",
      "wave": "WCAG",
      "lines": 764,
      "bytes": 33284,
      "purpose": "CSS custom-property color pair WCAG 2.1 contrast audit",
      "command": "python3 scripts/check_color_token_contrast.py --root site --json"
    },
    {
      "name": "check_svg_viewbox_budget.py",
      "dir": "scripts",
      "wave": "SVG",
      "lines": 302,
      "bytes": 12408,
      "purpose": "SVG static viewBox & inline/file byte-budget audit",
      "command": "python3 scripts/check_svg_viewbox_budget.py --root site --json"
    },
    {
      "name": "check_site_audit_rollup.py",
      "dir": "scripts",
      "wave": "ROLLUP",
      "lines": 319,
      "bytes": 13809,
      "purpose": "Combined 6-member read-only site-audit rollup gate",
      "command": "python3 scripts/check_site_audit_rollup.py --root site --json"
    }
  ],
  "live_cli_snapshots": {
    "svg_aria_w161": {
      "verdict": "CLEAN",
      "exit_code": 0,
      "errors": 0,
      "advisories": 0,
      "census": {
        "html_files_with_svg": 35,
        "name_attrs_on_exposed_primitives": 15,
        "name_attrs_on_primitives": 0,
        "svg_in_template": 0,
        "svg_live": 200,
        "svg_live_unnamed": 0,
        "svg_total": 200,
        "title_in_unrendered_subtree": 0,
        "title_on_descendant": 0,
        "title_on_svg_root": 10,
        "title_tags": 10
      },
      "census_hist": {
        "context": {
          "live": 200
        },
        "decorative_claim": {
          "(no decorative claim)": 66,
          "aria-hidden=true": 134
        },
        "name_source": {
          "(none at open)": 134,
          "aria-label": 66
        },
        "role": {
          "(none)": 134,
          "group": 1,
          "img": 65
        },
        "title_parent": {
          "svg/svg-root": 10
        }
      },
      "law_counts": {
        "H1": 0,
        "H2": 0,
        "H3": 0,
        "H4": 0,
        "H5": 0,
        "H6": 0,
        "H7": 0,
        "H8": 0
      }
    },
    "svg_viewbox_budget": {
      "clean": true,
      "svg_files": 16,
      "svg_file_bytes": 813626,
      "inline_blocks": 212,
      "inline_chars": 204102,
      "max_file_bytes": 120000,
      "max_inline_chars": 15000,
      "summary": {
        "advisories": 9,
        "by_law": {
          "over_budget": 3,
          "viewbox_runtime": 4,
          "viewbox_templated": 2
        },
        "errors": 0,
        "findings": 9
      },
      "findings": [
        {
          "detail": "16799 chars > budget 15000",
          "law": "over_budget",
          "severity": "advisory",
          "where": "architecture-map.html:255"
        },
        {
          "detail": "no static viewBox; set at runtime",
          "law": "viewbox_runtime",
          "severity": "advisory",
          "where": "jepa-collapse-curve-demo.html:91"
        },
        {
          "detail": "viewBox=\"0 0 ' + W + ' ' + H + '\" is JS-templated; not statically verifiable",
          "law": "viewbox_templated",
          "severity": "advisory",
          "where": "kv-slo-cliff-explorer.html:150"
        },
        {
          "detail": "151920 bytes > budget 120000",
          "law": "over_budget",
          "severity": "advisory",
          "where": "media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.svg"
        },
        {
          "detail": "120375 bytes > budget 120000",
          "law": "over_budget",
          "severity": "advisory",
          "where": "media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.svg"
        },
        {
          "detail": "viewBox=\"0 0 ' + W + ' ' + H + '\" is JS-templated; not statically verifiable",
          "law": "viewbox_templated",
          "severity": "advisory",
          "where": "oss-tools-hub.html:1494"
        },
        {
          "detail": "no static viewBox; set at runtime",
          "law": "viewbox_runtime",
          "severity": "advisory",
          "where": "oss-tools-hub.html:323"
        },
        {
          "detail": "no static viewBox; set at runtime",
          "law": "viewbox_runtime",
          "severity": "advisory",
          "where": "oss-tools-hub.html:324"
        },
        {
          "detail": "no static viewBox; set at runtime",
          "law": "viewbox_runtime",
          "severity": "advisory",
          "where": "oss-tools-hub.html:604"
        }
      ]
    },
    "css_unused_var_w306": {
      "rc": 1,
      "counts": {
        "errors": 7,
        "advisories": 25,
        "total": 32,
        "declared": 858,
        "dead": 7,
        "live": 851,
        "registered": 0,
        "registered_unreferenced": 0
      },
      "by_law": {
        "U1_dead_token": 7,
        "A4_depth0_declaration": 25
      },
      "census": {
        "css_files": 57,
        "html_files": 121,
        "js_files": 104,
        "skipped": 0,
        "decl_total": 1240,
        "depth0": 25,
        "var_refs": 10627,
        "name_refs": 70,
        "js_refs": 162,
        "js_loose": 654,
        "style_blocks": 59,
        "style_attrs": 572,
        "depth0_tokens": [
          "--cyan",
          "--primary"
        ]
      },
      "dead_tokens": [
        {
          "token": "--acc2",
          "path": "cua-dpr-sticky-explorer.html",
          "line": 27,
          "detail": "'--acc2' is declared 1x and never referenced after cluster pruning; zero var() hits anywhere in CSS, HTML or JS. First declaration: cua-dpr-sticky-explorer.html:27."
        },
        {
          "token": "--dpr1",
          "path": "cua-dpr-sticky-explorer.html",
          "line": 27,
          "detail": "'--dpr1' is declared 1x and never referenced after cluster pruning; zero var() hits anywhere in CSS, HTML or JS. First declaration: cua-dpr-sticky-explorer.html:27."
        },
        {
          "token": "--dpr15",
          "path": "cua-dpr-sticky-explorer.html",
          "line": 27,
          "detail": "'--dpr15' is declared 1x and never referenced after cluster pruning; zero var() hits anywhere in CSS, HTML or JS. First declaration: cua-dpr-sticky-explorer.html:27."
        },
        {
          "token": "--dpr2",
          "path": "cua-dpr-sticky-explorer.html",
          "line": 27,
          "detail": "'--dpr2' is declared 1x and never referenced after cluster pruning; zero var() hits anywhere in CSS, HTML or JS. First declaration: cua-dpr-sticky-explorer.html:27."
        },
        {
          "token": "--dpr3",
          "path": "cua-dpr-sticky-explorer.html",
          "line": 27,
          "detail": "'--dpr3' is declared 1x and never referenced after cluster pruning; zero var() hits anywhere in CSS, HTML or JS. First declaration: cua-dpr-sticky-explorer.html:27."
        },
        {
          "token": "--ksl-bg",
          "path": "kv-slo-cliff.css",
          "line": 9,
          "detail": "'--ksl-bg' is declared 2x and never referenced after cluster pruning; zero var() hits anywhere in CSS, HTML or JS. First declaration: kv-slo-cliff.css:9."
        },
        {
          "token": "--l-glow-em",
          "path": "landing.css",
          "line": 39,
          "detail": "'--l-glow-em' is declared 2x and never referenced after cluster pruning; zero var() hits anywhere in CSS, HTML or JS. First declaration: landing.css:39."
        }
      ],
      "depth0_count": 25,
      "depth0_sample": [
        {
          "token": "--primary",
          "path": "a11y-landmark-motion-lab.css",
          "line": 450
        },
        {
          "token": "--primary",
          "path": "agent-safety-lab.css",
          "line": 409
        },
        {
          "token": "--primary",
          "path": "agent-trajectory-lab.css",
          "line": 417
        },
        {
          "token": "--primary",
          "path": "asset-budget-citation-lab.css",
          "line": 460
        },
        {
          "token": "--primary",
          "path": "benchmark-playgrounds.css",
          "line": 409
        },
        {
          "token": "--primary",
          "path": "calibration-pareto-lab.css",
          "line": 445
        },
        {
          "token": "--primary",
          "path": "case-study-readability-lab.css",
          "line": 417
        },
        {
          "token": "--primary",
          "path": "case-study-taxonomy-lab.css",
          "line": 458
        },
        {
          "token": "--primary",
          "path": "cli-mobile-telemetry-lab.css",
          "line": 434
        },
        {
          "token": "--primary",
          "path": "client-kit.css",
          "line": 266
        }
      ]
    },
    "css_fontstack_w275": {
      "verdict": "WARN",
      "decls_total": 783,
      "distinct_stacks": 65,
      "files_scanned": 178,
      "generics": {
        "monospace": 35,
        "sans-serif": 9,
        "system-ui": 9,
        "ui-monospace": 38
      },
      "errors": 0,
      "warnings": 665,
      "advisories": 1,
      "by_code": {
        "F2": 662,
        "F4": 3,
        "F3": 1
      },
      "top_stacks": [
        {
          "stack": "var(--mono)",
          "count": 202
        },
        {
          "stack": "var(--l-mono)",
          "count": 94
        },
        {
          "stack": "var(--mono,ui-monospace,monospace)",
          "count": 51
        },
        {
          "stack": "var(--abc-mono)",
          "count": 22
        },
        {
          "stack": "var(--ck-mono)",
          "count": 22
        },
        {
          "stack": "var(--shc-mono)",
          "count": 21
        },
        {
          "stack": "var(--alm-mono)",
          "count": 20
        },
        {
          "stack": "var(--srb-mono)",
          "count": 20
        }
      ]
    },
    "color_token_contrast": {
      "rc": 1,
      "sheets": 57,
      "pages": 121,
      "blocks": 7411,
      "declarations": 29275,
      "tokens_declared": 801,
      "pairs_measured": 1577,
      "errors": 818,
      "advisories": 31,
      "finding_codes": {
        "E1": 374,
        "E2": 419,
        "E3": 25,
        "A1": 28,
        "A2": 3
      },
      "unresolved_reasons": {
        "no_background_in_block": 18620,
        "unsupported-function:color-mix": 2638,
        "gradient": 614,
        "keyword:none": 442,
        "transparent": 314,
        "keyword:inherit": 77,
        "keyword:currentColor": 54
      },
      "themes": [],
      "sample_errors": [
        {
          "code": "E1",
          "where": "a11y-landmark-motion-lab.css:154",
          "detail": ".alm-nav-links a[aria-current=\"page\"] [base] color=#3ad6f2 on #3ad6f2/0.14 -> 1.00:1 (floor 4.5:1)"
        },
        {
          "code": "E2",
          "where": "a11y-landmark-motion-lab.css:155",
          "detail": ".alm-nav-links a[aria-current=\"page\"] [base] border-color=#3ad6f2 on #3ad6f2/0.14 -> 1.00:1 (floor 3.0:1)"
        },
        {
          "code": "E1",
          "where": "a11y-landmark-motion-lab.css:172",
          "detail": ".alm-offline-pill [base] color=#3ee0a8 on #3ee0a8/0.14 -> 1.00:1 (floor 4.5:1)"
        },
        {
          "code": "E1",
          "where": "a11y-landmark-motion-lab.css:383",
          "detail": ".alm-badge--audit [base] color=#3ee0a8 on #3ee0a8/0.14 -> 1.00:1 (floor 4.5:1)"
        },
        {
          "code": "E2",
          "where": "site-search.css:352",
          "detail": ".ss-cat-pill[aria-pressed=\"true\"] [base] border-color=#3ee0a8 on #3ee0a8 -> 1.00:1 (floor 3.0:1)"
        },
        {
          "code": "E2",
          "where": "style.css:96",
          "detail": ".btn.p [base] border-color=#1d4ed8 on #1d4ed8 -> 1.00:1 (floor 3.0:1)"
        },
        {
          "code": "E1",
          "where": "agent-safety-lab.css:137",
          "detail": ".asl-nav a[aria-current=\"page\"] [base] color=#3ad6f2 on #3ad6f2/0.14 -> 1.00:1 (floor 4.5:1)"
        },
        {
          "code": "E2",
          "where": "agent-trajectory-lab.css:136",
          "detail": ".atl-nav a:hover [base] border-color=#233046 on #131a25 -> 1.32:1 (floor 3.0:1)"
        }
      ],
      "methodology_note": "Static regex scorer measures alpha-tinted pills (e.g. rgba 0.14) against raw tint RGB without compositing over dark #0e131c base, inflating uncomposited 1.00:1 E1/E2 counts."
    },
    "iframe_sandbox": {
      "files_scanned": 121,
      "pages_with_iframes": 0,
      "iframes_total": 0,
      "remote_iframes": 0,
      "sandboxed": 0,
      "clean_pages": 121,
      "returncode": 0
    },
    "landmark_role": {
      "pages_scanned": 121,
      "pages_with_findings": 47,
      "gate_errors": 1,
      "counts": {
        "C1": 74,
        "R1": 0,
        "R2": 22,
        "R3": 1,
        "R4": 0,
        "R5": 0,
        "R6": 0
      },
      "per_role": {
        "banner": 60,
        "complementary": 5,
        "contentinfo": 90,
        "main": 99,
        "navigation": 130,
        "region": 322
      },
      "r3_findings": [
        {
          "code": "R3",
          "page": "architecture-map.html",
          "line": 243,
          "element": "<aside role=\"region\" named>",
          "law": "mismatched_role_for_tag",
          "detail": "<aside> implies a 'complementary' landmark but role=\"region\" overrides it — the accessibility tree follows the role while the source reads as the tag, so the declaration contradicts itself (use <section> for region, or drop the role to keep complementary)."
        }
      ],
      "r2_sample": [
        {
          "code": "R2",
          "page": "audit-sow.html",
          "line": 192,
          "element": "<div role=\"region\" named>"
        },
        {
          "code": "R2",
          "page": "case-studies/rdna4-moe-speculative-inference-failover.html",
          "line": 99,
          "element": "<div role=\"region\" named>"
        },
        {
          "code": "R2",
          "page": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
          "line": 121,
          "element": "<div role=\"region\" named>"
        },
        {
          "code": "R2",
          "page": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
          "line": 121,
          "element": "<div role=\"region\" named>"
        },
        {
          "code": "R2",
          "page": "index.html",
          "line": 422,
          "element": "<div role=\"region\" named>"
        },
        {
          "code": "R2",
          "page": "index.html",
          "line": 1185,
          "element": "<div role=\"navigation\" named>"
        },
        {
          "code": "R2",
          "page": "index.html",
          "line": 1220,
          "element": "<div role=\"region\" named>"
        },
        {
          "code": "R2",
          "page": "index.html",
          "line": 1243,
          "element": "<div role=\"region\" named>"
        }
      ]
    },
    "landmark_count": {
      "pages": 121,
      "verdict": "ANOMALIES",
      "pages_with_landmark": {
        "header": 60,
        "nav": 95,
        "main": 99,
        "footer": 90,
        "region": 81,
        "aside": 4
      },
      "aggregate": {
        "header": {
          "landmark": 60,
          "scoped": 37,
          "tag": 97,
          "role": 0
        },
        "nav": {
          "landmark": 130,
          "scoped": 0,
          "tag": 129,
          "role": 1
        },
        "main": {
          "landmark": 99,
          "scoped": 0,
          "tag": 99,
          "role": 0
        },
        "footer": {
          "landmark": 90,
          "scoped": 8,
          "tag": 98,
          "role": 0
        },
        "aside": {
          "landmark": 5,
          "scoped": 30,
          "tag": 35,
          "role": 0
        },
        "search": {
          "landmark": 0,
          "scoped": 0,
          "tag": 0,
          "role": 0
        },
        "region": {
          "landmark": 321,
          "scoped": 0,
          "tag": 300,
          "role": 21
        }
      },
      "anomalies_by_code": {
        "AN2": 61,
        "AN1": 22,
        "AN3": 31,
        "AN4": 8
      }
    },
    "favicon_link": {
      "rc": 0,
      "pages_without_icon_links": 1,
      "census": {
        "html_files": 121,
        "pages_with_icon_links": 120,
        "icon_links": 176,
        "by_kind": {
          "icon": 176,
          "apple": 0,
          "mask": 0
        },
        "ext": {
          ".ico": 56,
          ".svg": 120
        },
        "with_type": 120,
        "without_type": 56,
        "external": 0,
        "empty_href": 0,
        "sizes_set": 56
      },
      "counts": {
        "errors": 0,
        "advisories": 184,
        "total": 184
      },
      "by_law": {
        "A3_svg_missing_sizes_any": 120,
        "A2_no_ico_fallback": 64
      }
    },
    "dup_desc": {
      "verdict": "FAIL",
      "errors": 1,
      "warnings": 1,
      "advisories": 213,
      "by_id": {
        "T1": 1,
        "M1": 1,
        "L1": 100,
        "L2": 113
      },
      "error_pages": [
        {
          "id": "T1",
          "level": "error",
          "page": "page.html",
          "detail": "page has no <title> before <body>"
        },
        {
          "id": "M1",
          "level": "warning",
          "page": "page.html",
          "detail": "no <meta name=description>"
        }
      ]
    },
    "site_audit_rollup": {
      "rc": 1,
      "clean": false,
      "combined": {
        "advisories": 11,
        "failed": 42
      },
      "members": [
        {
          "member": "internal-links",
          "label": "in-page href/src resolution across site/*.html",
          "rc": 0,
          "failed": 0,
          "advisories": 0,
          "counts": {
            "pages": 121,
            "refs_checked": 2760,
            "refs_total": 3376
          },
          "census": {
            "broken": 0
          }
        },
        {
          "member": "heading-skip",
          "label": "anchor targets that skip heading levels (S1/S2/S3)",
          "rc": 1,
          "failed": 41,
          "advisories": 0,
          "counts": {
            "pages": 113,
            "scanned": 112
          },
          "census": {
            "H1": 3,
            "H2": 2,
            "H3": 2,
            "S1": 34
          }
        },
        {
          "member": "xml-feeds",
          "label": "well-formedness of XML/atom/rss payloads",
          "rc": 0,
          "failed": 0,
          "advisories": 0,
          "counts": {
            "entries": {
              "feed.xml": 45,
              "sitemap.xml": 113
            },
            "files": 2
          },
          "census": {}
        },
        {
          "member": "feed-parity",
          "label": "feed URLs vs pages on disk (coverage / orphans)",
          "rc": 0,
          "failed": 0,
          "advisories": 2,
          "counts": {
            "documents": 2,
            "pages_covered": 107,
            "pages_on_disk": 113
          },
          "census": {
            "A1_external_host": 2
          }
        },
        {
          "member": "robots-sitemap",
          "label": "robots groups vs sitemap-announced URLs",
          "rc": 0,
          "failed": 0,
          "advisories": 3,
          "counts": {
            "declared_sitemaps": 1,
            "documents": 1
          },
          "census": {}
        },
        {
          "member": "word-budget",
          "label": "case-study reading time vs word budget",
          "rc": 1,
          "failed": 1,
          "advisories": 6,
          "counts": {
            "pages": 6,
            "prose_words": 10267
          },
          "census": {
            "A2_no_reading_time_claim": 6,
            "B2_over_word_budget": 1
          }
        }
      ]
    }
  }
};
