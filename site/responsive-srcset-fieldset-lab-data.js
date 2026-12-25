// responsive-srcset-fieldset-lab-data.js -- PF-42 / W89-2 read-only data bundle.
// Generated offline 2026-12-25 from 6 l3-portfolio scripts, 8 repo scripts, and 4 reports.
// Pure JSON literal assigned to window.RESPONSIVE_SRCSET_FIELDSET_DATA; line comments only.
window.RESPONSIVE_SRCSET_FIELDSET_DATA = {
  "schema": "l3-portfolio/responsive-srcset-fieldset-lab-data/v1",
  "feature_id": "PF-42",
  "wave": "W89-2",
  "snapshot_date": "2026-12-25",
  "pii_paths": 0,
  "n_scripts": 14,
  "n_l3_scripts": 6,
  "n_repo_scripts": 8,
  "n_reports": 4,
  "scripts_lines_total": 7377,
  "scripts_bytes_total": 301845,
  "l3_scripts_lines_total": 5042,
  "l3_scripts_bytes_total": 207831,
  "repo_scripts_lines_total": 2335,
  "repo_scripts_bytes_total": 94014,
  "reports_bytes_total": 9091,
  "coverage_baseline": {
    "l3_scripts_live_count": 83,
    "l3_scripts_min_floor": 81,
    "reports_json_live_count": 138,
    "reports_json_min_floor": 138
  },
  "census_note": {
    "includes_untracked_fragment": "site/page.html",
    "site_html_scanned": 125,
    "synthetic_corpora": [
      "W164 og-card descriptors (6 cards)",
      "W166 srcset/sizes (7 imgs)",
      "W167 <picture> WebP/AVIF (6 pictures)"
    ],
    "note": "Live pre-edit snapshot 2026-12-25. W311, W314, W165 and all 8 scripts/ auditors ran live against site/ (125 HTML files incl. pre-existing untracked fragment site/page.html). Because site/ currently holds 0 srcset/sizes, 0 <picture>, and 0 og-card descriptors (rc=2 InputLaw), W164/W166/W167 results come from deterministic synthetic corpora executed directly through those CLIs."
  },
  "srcset_webp": {
    "w166_synth": {
      "rc": 1,
      "errors": 6,
      "advisories": 2,
      "elements_total": 7,
      "candidates_total": 17,
      "width_candidates": 14,
      "density_candidates": 3,
      "sizes_auto": 2
    },
    "w167_synth": {
      "rc": 1,
      "errors": 6,
      "advisories": 5,
      "pictures_audited": 6,
      "modern_branches": 8,
      "branch_dimension_mismatch": 1,
      "duplicate_branch_urls": 1
    },
    "candidates": [
      {
        "w": 400,
        "avif_kb": 18,
        "webp_kb": 29,
        "png_kb": 96
      },
      {
        "w": 800,
        "avif_kb": 42,
        "webp_kb": 68,
        "png_kb": 218
      },
      {
        "w": 1200,
        "avif_kb": 74,
        "webp_kb": 116,
        "png_kb": 384
      },
      {
        "w": 1600,
        "avif_kb": 112,
        "webp_kb": 174,
        "png_kb": 572
      }
    ],
    "scenarios": [
      {
        "id": "w166-clean-w",
        "tool": "W166",
        "file": "clean_w.html",
        "pattern": "srcset 400w/800w/1200w/1600w + 3-tier sizes",
        "errors": 0,
        "advisories": 0,
        "laws": [
          "PASS"
        ],
        "status": "clean",
        "detail": "All 4 width candidates unique, positive, paired with unconditional 1120px fallback."
      },
      {
        "id": "w166-clean-x",
        "tool": "W166",
        "file": "clean_x.html",
        "pattern": "srcset 1x, 2x avatar density descriptors",
        "errors": 0,
        "advisories": 0,
        "laws": [
          "PASS"
        ],
        "status": "clean",
        "detail": "Explicit 1x and 2x pixel-density descriptors with reserved 96x96 box."
      },
      {
        "id": "w166-clean-auto",
        "tool": "W166",
        "file": "clean_auto_lazy.html",
        "pattern": "loading=lazy + sizes=auto + 400w/800w",
        "errors": 0,
        "advisories": 0,
        "laws": [
          "PASS"
        ],
        "status": "clean",
        "detail": "HTML sizes=auto paired legally with loading=lazy and width descriptors."
      },
      {
        "id": "w166-bad-zero-dup",
        "tool": "W166",
        "file": "bad_dup_and_zero_w.html",
        "pattern": "srcset 0w, 800w, 800w + sizes=100vw",
        "errors": 2,
        "advisories": 0,
        "laws": [
          "E1",
          "E3"
        ],
        "status": "error",
        "detail": "Zero width descriptor 0w (E1) and duplicate 800w candidate (E3)."
      },
      {
        "id": "w166-bad-pct-mix",
        "tool": "W166",
        "file": "bad_sizes_pct_and_mixed.html",
        "pattern": "srcset 400w + 2x mixed, sizes (max-width:600px) 50%",
        "errors": 4,
        "advisories": 0,
        "laws": [
          "E11",
          "E5",
          "E6",
          "E7"
        ],
        "status": "error",
        "detail": "Mixed w/x descriptors (E5/E6), percentage length 50% (E7), missing unconditional fallback (E11)."
      },
      {
        "id": "w166-adv-eager",
        "tool": "W166",
        "file": "adv_auto_eager_and_no_sizes.html",
        "pattern": "eager sizes=auto + width srcset missing sizes",
        "errors": 0,
        "advisories": 2,
        "laws": [
          "A1",
          "A5"
        ],
        "status": "advisory",
        "detail": "sizes=auto without loading=lazy (A1) and width srcset defaulting to 100vw (A5)."
      },
      {
        "id": "w167-clean-avif",
        "tool": "W167",
        "file": "clean_avif_webp.html",
        "pattern": "<picture> AVIF + WebP + PNG 640x360 + alt",
        "errors": 0,
        "advisories": 0,
        "laws": [
          "PASS"
        ],
        "status": "clean",
        "detail": "AVIF->WebP->PNG format order with locked 640x360 box and descriptive fallback alt."
      },
      {
        "id": "w167-adv-webp",
        "tool": "W167",
        "file": "adv_webp_no_avif_implicit_dims.html",
        "pattern": "<picture> WebP (implicit dims) + JPG 1280x720",
        "errors": 0,
        "advisories": 2,
        "laws": [
          "A1",
          "A3"
        ],
        "status": "advisory",
        "detail": "Implicit source dims (A1) and missing smaller AVIF branch (A3)."
      },
      {
        "id": "w167-bad-mismatch",
        "tool": "W167",
        "file": "bad_dim_mismatch.html",
        "pattern": "<picture> WebP 800x600 vs PNG 1200x630",
        "errors": 1,
        "advisories": 1,
        "laws": [
          "A3",
          "E3"
        ],
        "status": "error",
        "detail": "Branch box 800x600 disagrees with fallback 1200x630 (E3) + no AVIF (A3)."
      },
      {
        "id": "w167-bad-alt-dims",
        "tool": "W167",
        "file": "bad_missing_alt_and_fb_dims.html",
        "pattern": "<picture> WebP 640x360 + bare <img> (no alt/dims)",
        "errors": 2,
        "advisories": 1,
        "laws": [
          "A3",
          "E4",
          "E5"
        ],
        "status": "error",
        "detail": "Fallback <img> missing width/height (E4) and accessible alt name (E5) + no AVIF (A3)."
      },
      {
        "id": "w167-bad-order",
        "tool": "W167",
        "file": "bad_unreachable_order.html",
        "pattern": "<picture> PNG before WebP branch",
        "errors": 0,
        "advisories": 1,
        "laws": [
          "A3"
        ],
        "status": "advisory",
        "detail": "PNG-first ordering is owned by W139 A2 (zero double-fire on W167); W167 emits A3 no-AVIF advisory."
      },
      {
        "id": "w167-bad-dup-dim",
        "tool": "W167",
        "file": "bad_dup_url_and_invalid_dim.html",
        "pattern": "<picture> width=640px + partial width + dup URL",
        "errors": 3,
        "advisories": 0,
        "laws": [
          "E1",
          "E2",
          "E7"
        ],
        "status": "error",
        "detail": "Invalid unit width='640px' (E1), half-box height absent (E2), duplicate URL across branches (E7)."
      }
    ]
  },
  "og_aspect": {
    "w164_synth": {
      "rc": 1,
      "cards_total": 6,
      "cards_clean": 1,
      "cards_with_errors": 3,
      "errors": 5,
      "advisories": 13,
      "critical_elements": 12,
      "critical_inside_safe_rect": 9,
      "critical_outside_safe_rect": 3
    },
    "cards": [
      {
        "name": "pf42-responsive-lab",
        "image": "og/responsive-srcset-fieldset-lab.png",
        "width": 1200,
        "height": 630,
        "elements": [
          {
            "role": "title",
            "x": 80,
            "y": 140,
            "w": 840,
            "h": 120
          },
          {
            "role": "logo",
            "x": 1000,
            "y": 80,
            "w": 110,
            "h": 110
          },
          {
            "role": "subtitle",
            "x": 80,
            "y": 286,
            "w": 860,
            "h": 64
          }
        ],
        "errors": 0,
        "advisories": 3,
        "error_codes": [],
        "advisory_codes": [
          "A1"
        ],
        "details": [
          "A1 (logo): outside the 1:1 square crop (right 195.0px) \u2014 dropped by the X small-card fallback and square thumbnails",
          "A1 (subtitle): outside the 1:1 square crop (left 205.0px, right 25.0px) \u2014 dropped by the X small-card fallback and square thumbnails",
          "A1 (title): outside the 1:1 square crop (left 205.0px, right 5.0px) \u2014 dropped by the X small-card fallback and square thumbnails"
        ]
      },
      {
        "name": "pf42-square-safe-badge",
        "image": "og/square-safe.png",
        "width": 1200,
        "height": 630,
        "elements": [
          {
            "role": "title",
            "x": 310,
            "y": 160,
            "w": 580,
            "h": 120
          },
          {
            "role": "logo",
            "x": 540,
            "y": 420,
            "w": 120,
            "h": 120
          }
        ],
        "errors": 0,
        "advisories": 0,
        "error_codes": [],
        "advisory_codes": [],
        "details": []
      },
      {
        "name": "x-2to1-top-crop",
        "image": "og/x-top-clip.png",
        "width": 1200,
        "height": 630,
        "elements": [
          {
            "role": "title",
            "x": 80,
            "y": 8,
            "w": 860,
            "h": 96
          },
          {
            "role": "logo",
            "x": 1020,
            "y": 80,
            "w": 96,
            "h": 96
          }
        ],
        "errors": 2,
        "advisories": 2,
        "error_codes": [
          "E2",
          "E5"
        ],
        "advisory_codes": [
          "A1"
        ],
        "details": [
          "A1 (logo): outside the 1:1 square crop (right 201.0px) \u2014 dropped by the X small-card fallback and square thumbnails",
          "A1 (title): outside the 1:1 square crop (left 205.0px, right 25.0px) \u2014 dropped by the X small-card fallback and square thumbnails",
          "E2 (title): cut by x_2to1 (top 7.0px)",
          "E5 (title): outside the 60px safe margin by top 52.0px"
        ]
      },
      {
        "name": "outer-margin-bleed",
        "image": "og/margin-bleed.png",
        "width": 1200,
        "height": 630,
        "elements": [
          {
            "role": "title",
            "x": 28,
            "y": 180,
            "w": 880,
            "h": 110
          },
          {
            "role": "logo",
            "x": 1060,
            "y": 32,
            "w": 100,
            "h": 100
          }
        ],
        "errors": 2,
        "advisories": 2,
        "error_codes": [
          "E5"
        ],
        "advisory_codes": [
          "A1"
        ],
        "details": [
          "A1 (logo): outside the 1:1 square crop (right 245.0px) \u2014 dropped by the X small-card fallback and square thumbnails",
          "E5 (logo): outside the 60px safe margin by top 28.0px, right 20.0px",
          "A1 (title): outside the 1:1 square crop (left 257.0px) \u2014 dropped by the X small-card fallback and square thumbnails",
          "E5 (title): outside the 60px safe margin by left 32.0px"
        ]
      },
      {
        "name": "title-logo-overlap",
        "image": "og/overlap.png",
        "width": 1200,
        "height": 630,
        "elements": [
          {
            "role": "title",
            "x": 80,
            "y": 160,
            "w": 920,
            "h": 110
          },
          {
            "role": "logo",
            "x": 920,
            "y": 180,
            "w": 140,
            "h": 110
          }
        ],
        "errors": 1,
        "advisories": 2,
        "error_codes": [
          "E4"
        ],
        "advisory_codes": [
          "A1"
        ],
        "details": [
          "A1 (logo): outside the 1:1 square crop (right 145.0px) \u2014 dropped by the X small-card fallback and square thumbnails",
          "A1 (title): outside the 1:1 square crop (left 205.0px, right 85.0px) \u2014 dropped by the X small-card fallback and square thumbnails",
          "E4 (title+logo): logo (920,180)-(1060,290) overlaps title (80,160)-(1000,270)"
        ]
      },
      {
        "name": "tiny-title-nonstandard-16x9",
        "image": "og/nonstd-16x9.png",
        "width": 1280,
        "height": 720,
        "elements": [
          {
            "role": "title",
            "x": 90,
            "y": 240,
            "w": 760,
            "h": 34
          },
          {
            "role": "logo",
            "x": 1080,
            "y": 90,
            "w": 100,
            "h": 100
          }
        ],
        "errors": 0,
        "advisories": 4,
        "error_codes": [],
        "advisory_codes": [
          "A1",
          "A3",
          "A5"
        ],
        "details": [
          "A5 (-): canvas 1280x720 is ratio 1.778, not 1.91:1 \u2014 the crop model below assumes the standard card",
          "A1 (logo): outside the 1:1 square crop (right 180.0px) \u2014 dropped by the X small-card fallback and square thumbnails",
          "A1 (title): outside the 1:1 square crop (left 190.0px) \u2014 dropped by the X small-card fallback and square thumbnails",
          "A3 (title): title box is 34px tall (< 44px at 1200 wide renders near 13px on a phone)"
        ]
      }
    ],
    "w165_live": {
      "rc": 1,
      "files_scanned": 125,
      "media_total": 165,
      "img_total": 109,
      "video_total": 56,
      "protected": 164,
      "unprotected": 1,
      "errors": 1,
      "advisories": 78,
      "a1_redundant": 39,
      "a2_pins_without_auto": 39,
      "error_items": [
        {
          "code": "E1",
          "law": "E1_no_reserved_box",
          "file": "site/videos.html",
          "line": 106,
          "tag": "video",
          "detail": "no usable width+height pair and no unconditional CSS aspect-ratio: the box is reserved only after the bytes land"
        }
      ]
    }
  },
  "skip_fieldset": {
    "w311_live": {
      "rc": 0,
      "pages": 125,
      "main_pages": 103,
      "claims": 89,
      "first_focusable_ok": 88,
      "dangling": 0,
      "errors": 0,
      "advisories": 90,
      "k5_count": 89,
      "k7_count": 1,
      "k7_findings": [
        {
          "code": "K7",
          "detail": "2 claims resolve to 2 different ids",
          "law": "multiple skip claims resolve to different targets",
          "page": "site/client-kit.html",
          "severity": "ADV",
          "value": "ck-diagnostic,ck-main"
        }
      ],
      "k5_sample": [
        {
          "code": "K5",
          "detail": "target <main> carries no tabindex; Safari/VoiceOver keep focus put (live-bug law)",
          "law": "skip target not programmatically focusable (no tabindex)",
          "page": "site/a11y-landmark-motion-lab.html",
          "severity": "ADV",
          "value": "#alm-main"
        },
        {
          "code": "K5",
          "detail": "target <main> carries no tabindex; Safari/VoiceOver keep focus put (live-bug law)",
          "law": "skip target not programmatically focusable (no tabindex)",
          "page": "site/adversarial-guardrail-rag-eval.html",
          "severity": "ADV",
          "value": "#main"
        },
        {
          "code": "K5",
          "detail": "target <main> carries no tabindex; Safari/VoiceOver keep focus put (live-bug law)",
          "law": "skip target not programmatically focusable (no tabindex)",
          "page": "site/adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
          "severity": "ADV",
          "value": "#main"
        },
        {
          "code": "K5",
          "detail": "target <main> carries no tabindex; Safari/VoiceOver keep focus put (live-bug law)",
          "law": "skip target not programmatically focusable (no tabindex)",
          "page": "site/agent-index.html",
          "severity": "ADV",
          "value": "#main"
        },
        {
          "code": "K5",
          "detail": "target <main> carries no tabindex; Safari/VoiceOver keep focus put (live-bug law)",
          "law": "skip target not programmatically focusable (no tabindex)",
          "page": "site/agent-safety-lab.html",
          "severity": "ADV",
          "value": "#asl-main"
        },
        {
          "code": "K5",
          "detail": "target <main> carries no tabindex; Safari/VoiceOver keep focus put (live-bug law)",
          "law": "skip target not programmatically focusable (no tabindex)",
          "page": "site/agent-trajectory-lab.html",
          "severity": "ADV",
          "value": "#atl-main"
        },
        {
          "code": "K5",
          "detail": "target <main> carries no tabindex; Safari/VoiceOver keep focus put (live-bug law)",
          "law": "skip target not programmatically focusable (no tabindex)",
          "page": "site/architecture.html",
          "severity": "ADV",
          "value": "#main"
        },
        {
          "code": "K5",
          "detail": "target <main> carries no tabindex; Safari/VoiceOver keep focus put (live-bug law)",
          "law": "skip target not programmatically focusable (no tabindex)",
          "page": "site/asset-budget-citation-lab.html",
          "severity": "ADV",
          "value": "#abc-main"
        },
        {
          "code": "K5",
          "detail": "target <main> carries no tabindex; Safari/VoiceOver keep focus put (live-bug law)",
          "law": "skip target not programmatically focusable (no tabindex)",
          "page": "site/audit-sample-deliverable.html",
          "severity": "ADV",
          "value": "#main"
        },
        {
          "code": "K5",
          "detail": "target <main> carries no tabindex; Safari/VoiceOver keep focus put (live-bug law)",
          "law": "skip target not programmatically focusable (no tabindex)",
          "page": "site/audit-sow.html",
          "severity": "ADV",
          "value": "#main"
        },
        {
          "code": "K5",
          "detail": "target <main> carries no tabindex; Safari/VoiceOver keep focus put (live-bug law)",
          "law": "skip target not programmatically focusable (no tabindex)",
          "page": "site/audit-sprint.html",
          "severity": "ADV",
          "value": "#main"
        },
        {
          "code": "K5",
          "detail": "target <main> carries no tabindex; Safari/VoiceOver keep focus put (live-bug law)",
          "law": "skip target not programmatically focusable (no tabindex)",
          "page": "site/audit.html",
          "severity": "ADV",
          "value": "#main"
        }
      ]
    },
    "w314_live": {
      "rc": 0,
      "verdict": "REVIEW",
      "files_with_groups": 12,
      "fieldsets": 35,
      "named_fieldsets": 35,
      "controls": 110,
      "errors": 0,
      "advisories": 8,
      "orphan_legends": 8,
      "findings": [
        {
          "aria_named": false,
          "code": "L7",
          "controls": 0,
          "detail": "parent is <div>, not a fieldset or optgroup",
          "excerpt": "clip",
          "law": "legend used outside a fieldset or optgroup; invalid context per HTML 4.10.16",
          "line": 79,
          "page": "h3-seam-lipsync-explorer.html",
          "severity": "advisory"
        },
        {
          "aria_named": false,
          "code": "L7",
          "controls": 0,
          "detail": "parent is <div>, not a fieldset or optgroup",
          "excerpt": "mouth shift d (frames)",
          "law": "legend used outside a fieldset or optgroup; invalid context per HTML 4.10.16",
          "line": 80,
          "page": "h3-seam-lipsync-explorer.html",
          "severity": "advisory"
        },
        {
          "aria_named": false,
          "code": "L7",
          "controls": 0,
          "detail": "parent is <div>, not a fieldset or optgroup",
          "excerpt": "xcorr window max_lag",
          "law": "legend used outside a fieldset or optgroup; invalid context per HTML 4.10.16",
          "line": 83,
          "page": "h3-seam-lipsync-explorer.html",
          "severity": "advisory"
        },
        {
          "aria_named": false,
          "code": "L7",
          "controls": 0,
          "detail": "parent is <div>, not a fieldset or optgroup",
          "excerpt": "seam sigma",
          "law": "legend used outside a fieldset or optgroup; invalid context per HTML 4.10.16",
          "line": 86,
          "page": "h3-seam-lipsync-explorer.html",
          "severity": "advisory"
        },
        {
          "aria_named": false,
          "code": "L7",
          "controls": 0,
          "detail": "parent is <div>, not a fieldset or optgroup",
          "excerpt": "clip",
          "law": "legend used outside a fieldset or optgroup; invalid context per HTML 4.10.16",
          "line": 1208,
          "page": "oss-tools-hub.html",
          "severity": "advisory"
        },
        {
          "aria_named": false,
          "code": "L7",
          "controls": 0,
          "detail": "parent is <div>, not a fieldset or optgroup",
          "excerpt": "mouth shift d (frames)",
          "law": "legend used outside a fieldset or optgroup; invalid context per HTML 4.10.16",
          "line": 1209,
          "page": "oss-tools-hub.html",
          "severity": "advisory"
        },
        {
          "aria_named": false,
          "code": "L7",
          "controls": 0,
          "detail": "parent is <div>, not a fieldset or optgroup",
          "excerpt": "xcorr window max_lag",
          "law": "legend used outside a fieldset or optgroup; invalid context per HTML 4.10.16",
          "line": 1212,
          "page": "oss-tools-hub.html",
          "severity": "advisory"
        },
        {
          "aria_named": false,
          "code": "L7",
          "controls": 0,
          "detail": "parent is <div>, not a fieldset or optgroup",
          "excerpt": "seam sigma",
          "law": "legend used outside a fieldset or optgroup; invalid context per HTML 4.10.16",
          "line": 1215,
          "page": "oss-tools-hub.html",
          "severity": "advisory"
        }
      ]
    }
  },
  "reports_deck": {
    "reports": [
      {
        "name": "css-custom-props.json",
        "bytes": 489,
        "schema": "l3-portfolio/css-custom-props/v1",
        "scope": "4 CSS / 60 HTML",
        "errors": 1,
        "advisories": 0,
        "summary": "114 declared, 113 referenced (3767 var() refs); 1 U1 unused (--l-glow-em in landing.css:31,55)",
        "raw_metrics": {
          "declaration_sites": 311,
          "distinct_declared": 114,
          "referenced_distinct": 113,
          "var_refs_total": 3767,
          "unused_prop": "--l-glow-em"
        }
      },
      {
        "name": "media-mime-ext-check.json",
        "bytes": 5483,
        "schema": "l3-portfolio/media-mime-ext-check/v1",
        "scope": "134 files in site/media",
        "errors": 0,
        "advisories": 16,
        "summary": "132/132 magic bytes matched (0 errors); 15 A4 text-sniffed SVG + 1 A5 skipped json",
        "raw_metrics": {
          "jpeg": 1,
          "mp4": 47,
          "png": 21,
          "svg": 15,
          "webp": 48
        }
      },
      {
        "name": "page-h1-uniqueness.json",
        "bytes": 2039,
        "schema": "l3-portfolio/page-h1-uniqueness/v1",
        "scope": "89 HTML (88 judged)",
        "errors": 5,
        "advisories": 1,
        "summary": "83 single-H1 OK; 3 E1 missing H1 + 2 E2 multiple H1 + 1 A5 fragment (page.html)",
        "raw_metrics": {
          "pages_with_one_h1": 83,
          "pages_missing_h1": 3,
          "pages_multiple_h1": 2,
          "fragments_skipped": 1
        }
      },
      {
        "name": "release-notes.json",
        "bytes": 1080,
        "schema": "l3-portfolio/changelog/v1",
        "scope": "5 records / 2 months",
        "errors": 3,
        "advisories": 1,
        "summary": "4 valid; 3 findings (bad_date L4, duplicate L3, json_invalid L6) + 1 thin advisory L5",
        "raw_metrics": {
          "records_total": 5,
          "records_valid": 4,
          "records_thin": 1,
          "months": 2,
          "feature": 1,
          "video": 0,
          "study": 1,
          "fix": 1,
          "infra": 0
        }
      }
    ],
    "top_weight_pages": [
      {
        "asset_bytes": 13175638,
        "asset_kb": 12866.8,
        "page": "index.html",
        "violations": 0
      },
      {
        "asset_bytes": 5939394,
        "asset_kb": 5800.2,
        "page": "meta-mcp-tool-discovery-firewall.html",
        "violations": 0
      },
      {
        "asset_bytes": 5235525,
        "asset_kb": 5112.8,
        "page": "mcp-firewall-scan-walkthrough.html",
        "violations": 0
      },
      {
        "asset_bytes": 2509526,
        "asset_kb": 2450.7,
        "page": "architecture-map.html",
        "violations": 0
      },
      {
        "asset_bytes": 1928912,
        "asset_kb": 1883.7,
        "page": "videos.html",
        "violations": 0
      },
      {
        "asset_bytes": 1423051,
        "asset_kb": 1389.7,
        "page": "otel-genai-trace-silent-zombie.html",
        "violations": 0
      },
      {
        "asset_bytes": 1190528,
        "asset_kb": 1162.6,
        "page": "jepa-vs-llm-eval-translation-matrix.html",
        "violations": 2
      },
      {
        "asset_bytes": 1141978,
        "asset_kb": 1115.2,
        "page": "jepa-world-model-latent-prediction-eval.html",
        "violations": 2
      },
      {
        "asset_bytes": 1102634,
        "asset_kb": 1076.8,
        "page": "multi-agent-falsification-gates.html",
        "violations": 0
      },
      {
        "asset_bytes": 1082479,
        "asset_kb": 1057.1,
        "page": "coding-rl-verifiable-rewards-eval.html",
        "violations": 0
      }
    ],
    "page_weight_summary": {
      "pages_checked": 125,
      "heaviest_page_kb": 12866.8,
      "violation_count": 11,
      "max_dim_px": 1920
    },
    "repo_audits": {
      "html_media": {
        "advisories": 3,
        "by_rule": {
          "inline_svg_missing_viewbox": 4,
          "inline_svg_oversized": 3,
          "page_missing_breakpoints": 6
        },
        "clean": false,
        "errors": 10,
        "imgs": 109,
        "inline_svgs": 200,
        "pages": 125
      },
      "open_graph_meta": {
        "files": 125,
        "present": {
          "canonical": 124,
          "og_description": 124,
          "og_title": 124,
          "twitter_card": 124
        },
        "violations_count": 4
      },
      "svg_charts": {
        "files": 92,
        "violations_count": 42,
        "by_kind": {
          "missing_desc": 22,
          "missing_title": 19,
          "missing_viewbox": 1
        }
      },
      "svg_contrast": {
        "files": 16,
        "pass": 1,
        "fail": 15,
        "error": 0,
        "violations": 57
      },
      "css_usage": {
        "html_files": 125,
        "css_files": 81,
        "style_attributes": 573,
        "used_classes": 3780,
        "defined_classes": 5138,
        "unused_count": 1395,
        "orphan_count": 37
      },
      "asset_filenames": {
        "files": 186,
        "violations": 0
      },
      "asset_refs": {
        "files_scanned": 125,
        "refs_scanned": 435,
        "violations": 0
      }
    }
  },
  "scripts": [
    {
      "name": "html_skip_link_target_cli.py",
      "scope": "l3-portfolio/scripts/",
      "wave": "W311",
      "view": "skip-fieldset",
      "lines": 546,
      "bytes": 22289,
      "rc": 0,
      "summary": "125 pages, 89 claims, 0 errors, 90 adv (89 K5, 1 K7)",
      "desc": "Skip-link target contract auditor (K1-K9): verifies first-focusable claim, live visible target, and Safari/VoiceOver tabindex focusability.",
      "cmd": "python3 ../scripts/html_skip_link_target_cli.py --root site --json-out /tmp/w311.json --quiet"
    },
    {
      "name": "html_fieldset_legend_audit_cli.py",
      "scope": "l3-portfolio/scripts/",
      "wave": "W314",
      "view": "skip-fieldset",
      "lines": 945,
      "bytes": 37320,
      "rc": 0,
      "summary": "12 files, 35/35 fieldsets named, 0 errors, 8 live L7 orphan legends",
      "desc": "WHATWG HTML 4.10.16 <fieldset>/<legend> pairing auditor (L1-L7): flags anonymous fieldsets, non-first legends, and orphan <legend> outside fieldset.",
      "cmd": "python3 ../scripts/html_fieldset_legend_audit_cli.py --root site --json-out /tmp/w314.json --quiet"
    },
    {
      "name": "og_card_safe_margin_cli.py",
      "scope": "l3-portfolio/scripts/",
      "wave": "W164",
      "view": "og-aspect-lock",
      "lines": 698,
      "bytes": 29144,
      "rc": 2,
      "summary": "site/ 0 og-card descriptors (rc=2 InputLaw); synth 6 cards: 5 err, 13 adv",
      "desc": "OG card safe-margin & social-crop auditor (E1-E5, A1-A5): checks title/logo boxes against 60px safe margin, X 2:1, LinkedIn 627, Square 1:1 & 8px corners.",
      "cmd": "python3 ../scripts/og_card_safe_margin_cli.py --root <og-descriptors-dir> --safe-margin 60"
    },
    {
      "name": "media_aspect_ratio_lock_cli.py",
      "scope": "l3-portfolio/scripts/",
      "wave": "W165",
      "view": "og-aspect-lock",
      "lines": 1005,
      "bytes": 39717,
      "rc": 1,
      "summary": "125 pages, 165 media (164 locked), 1 E1 error (videos.html:106), 78 adv",
      "desc": "Media reserved-box & CSS aspect-ratio lock auditor (E1-E5, A1-A5): checks integer width+height pairs and CSS aspect-ratio auto semantics on <img>/<video>.",
      "cmd": "python3 ../scripts/media_aspect_ratio_lock_cli.py --root site --json-out /tmp/w165.json --quiet"
    },
    {
      "name": "responsive_srcset_descriptor_cli.py",
      "scope": "l3-portfolio/scripts/",
      "wave": "W166",
      "view": "srcset-webp",
      "lines": 1042,
      "bytes": 44449,
      "rc": 2,
      "summary": "site/ 0 srcset/sizes (rc=2 InputLaw); synth 7 imgs: 6 err, 2 adv",
      "desc": "WHATWG srcset w/x descriptor grammar & sizes pairing auditor (E1-E14, A1-A5): validates width/density uniqueness, sizes math functions, and sizes=auto+lazy.",
      "cmd": "python3 ../scripts/responsive_srcset_descriptor_cli.py --root <srcset-corpus-dir>"
    },
    {
      "name": "thumbnail_webp_fallback_cli.py",
      "scope": "l3-portfolio/scripts/",
      "wave": "W167",
      "view": "srcset-webp",
      "lines": 806,
      "bytes": 34912,
      "rc": 2,
      "summary": "site/ 0 <picture> (rc=2 InputLaw); synth 6 pictures: 6 err, 5 adv",
      "desc": "<picture> AVIF/WebP modern-source vs fallback <img> geometry & alt parity auditor (E1-E7, A1-A4): flags mismatched boxes, missing alt, and unreachable branches.",
      "cmd": "python3 ../scripts/thumbnail_webp_fallback_cli.py --root <picture-corpus-dir>"
    },
    {
      "name": "check_html_media.py",
      "scope": "scripts/",
      "wave": "W58",
      "view": "reports-weight-deck",
      "lines": 565,
      "bytes": 24652,
      "rc": 1,
      "summary": "125 pages, 109 imgs, 200 SVGs, 10 err, 3 adv",
      "desc": "Responsive @media breakpoint, image aspect-ratio drift, and inline-SVG viewBox/byte-budget auditor across all site/ HTML pages.",
      "cmd": "python3 scripts/check_html_media.py --json"
    },
    {
      "name": "check_open_graph_meta.py",
      "scope": "scripts/",
      "wave": "W260",
      "view": "reports-weight-deck",
      "lines": 269,
      "bytes": 10102,
      "rc": 2,
      "summary": "125 pages, 124/125 complete, 4 violations on untracked page.html only",
      "desc": "Open Graph (og:title, og:description), Twitter Card, and canonical <link> completeness auditor across all site/ HTML pages.",
      "cmd": "python3 scripts/check_open_graph_meta.py --json"
    },
    {
      "name": "check_svg_charts.py",
      "scope": "scripts/",
      "wave": "W289",
      "view": "reports-weight-deck",
      "lines": 195,
      "bytes": 7006,
      "rc": 2,
      "summary": "92 SVGs, 42 violations (22 desc, 19 title, 1 viewBox)",
      "desc": "Standalone SVG chart accessibility checker verifying <title>, <desc>, and positive viewBox across portfolio SVG assets.",
      "cmd": "python3 scripts/check_svg_charts.py --json"
    },
    {
      "name": "check_svg_contrast.py",
      "scope": "scripts/",
      "wave": "W173",
      "view": "reports-weight-deck",
      "lines": 336,
      "bytes": 13309,
      "rc": 2,
      "summary": "16 site SVGs: 1 PASS, 15 FAIL, 57 violations",
      "desc": "Standalone SVG WCAG AA (4.5:1) / AAA (7.0:1) text and SC 1.4.11 non-text contrast + <title>/<desc> validator.",
      "cmd": "python3 scripts/check_svg_contrast.py --root site --json"
    },
    {
      "name": "check_css_usage.py",
      "scope": "scripts/",
      "wave": "W262",
      "view": "reports-weight-deck",
      "lines": 296,
      "bytes": 11985,
      "rc": 2,
      "summary": "125 HTML, 81 CSS, 573 style= attrs, 1395 unused, 37 orphan",
      "desc": "Inline style= attribute, defined-vs-used CSS class, unused-class, and orphan-class spotter across HTML and CSS trees.",
      "cmd": "python3 scripts/check_css_usage.py --json"
    },
    {
      "name": "check_asset_filenames.py",
      "scope": "scripts/",
      "wave": "W288",
      "view": "reports-weight-deck",
      "lines": 159,
      "bytes": 6880,
      "rc": 0,
      "summary": "186 site/media files scanned, 0 violations (clean)",
      "desc": "Static-asset filename hygiene auditor enforcing zero spaces, ASCII-only segments, and zero same-directory case collisions under site/media.",
      "cmd": "python3 scripts/check_asset_filenames.py site/media --json"
    },
    {
      "name": "check_asset_refs.py",
      "scope": "scripts/",
      "wave": "W265",
      "view": "reports-weight-deck",
      "lines": 203,
      "bytes": 8310,
      "rc": 0,
      "summary": "125 pages, 435 refs scanned, 0 violations (clean)",
      "desc": "Local asset reference and cache-busting version-query hygiene auditor scanning all stylesheet/script/media links across site/.",
      "cmd": "python3 scripts/check_asset_refs.py --json"
    },
    {
      "name": "check_page_weight.py",
      "scope": "scripts/",
      "wave": "W257",
      "view": "reports-weight-deck",
      "lines": 312,
      "bytes": 11770,
      "rc": 2,
      "summary": "125 pages, heaviest 12866.8 KB, 11 oversized-pixel violations",
      "desc": "Page-weight (20,480 KB), image-byte (256 KB), and intrinsic pixel-dimension (1920 px) budget auditor across site/.",
      "cmd": "python3 scripts/check_page_weight.py --json"
    }
  ]
};
