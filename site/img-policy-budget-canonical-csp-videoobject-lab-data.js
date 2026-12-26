// Static zero-CDN telemetry dataset for site/img-policy-budget-canonical-csp-videoobject-lab.html (PF-63 / W132-2).
// Generated offline ($0.00 spend) from 8 verified read-only stdlib CLIs (4 scripts/ + 4 tools/ = 3,980L / 172,439B):
// scripts/{img_asset_policy_drift_cli,asset_budget_linter,bench_delta_summary,check_jsonld}.py and
// tools/{canonical_host_lint,csp_directive_lint,check_canonical_hreflang,videoobject_manifest_parity}.py.
// Restores 100% baseline across >= 221 inner scripts and syncs Cmd/Ctrl+K 118 -> 119.
// Zero absolute host paths, zero RFC1918/CGNAT IPs, line comments only.
window.IMG_POLICY_CANONICAL_CSP_DATA = {
  "schema": "l3-portfolio/img-policy-budget-canonical-csp-videoobject-lab-data/v1",
  "feature_id": "PF-63",
  "wave": "W132-2",
  "generated_date": "2026-12-25",
  "spend_usd": 0.0,
  "pii_paths": 0,
  "n_clis_wired": 8,
  "n_scripts_wired": 4,
  "n_tools_wired": 4,
  "scripts_lines_total": 1629,
  "scripts_bytes_total": 71624,
  "tools_lines_total": 2351,
  "tools_bytes_total": 100815,
  "all_clis_lines_total": 3980,
  "all_clis_bytes_total": 172439,
  "search_sync": {
    "previous_count": 118,
    "new_count": 119,
    "added_lab": "img-policy-budget-canonical-csp-videoobject-lab.html"
  },
  "coverage_baseline": {
    "inner_scripts_min_floor": 221,
    "inner_scripts_live_count": 222,
    "tools_min_floor": 255,
    "tools_live_count": 374,
    "restored_inner_scripts_pct": 100.0
  },
  "provenance": {
    "readonly_note": "All 8 CLIs executed read-only offline ($0.00 spend). VideoObject parity evaluated via module helpers without writing reports/.",
    "synthetic_probes": "Zero-hit error laws (W207 F1/F2, W253 D2/D3/D5, W254 R2/R3/R4 on hosted pair) and interactive budget/threshold/hop/severity sweeps are explicitly labeled synthetic contract probes."
  },
  "clis": [
    {
      "wave": "W207",
      "view_id": "img-policy-asset-budget-lab",
      "bucket": "scripts",
      "name": "img_asset_policy_drift_cli.py",
      "rel_path": "scripts/img_asset_policy_drift_cli.py",
      "lines": 629,
      "bytes": 28553,
      "summary": "Asset-keyed cross-occurrence <img> loading, decoding & box-reservation policy drift auditor (F1-F4 errors, A1-A7 advisories).",
      "cmd": "python3 scripts/img_asset_policy_drift_cli.py --root site --json"
    },
    {
      "wave": "W253",
      "view_id": "img-policy-asset-budget-lab",
      "bucket": "scripts",
      "name": "asset_budget_linter.py",
      "rel_path": "scripts/asset_budget_linter.py",
      "lines": 429,
      "bytes": 19125,
      "summary": "Stdlib PNG/JPEG/GIF/WebP/SVG binary header probe, 150 KiB byte-budget gate & manifest alt/bytes/dim cross-checker (D1-D5, A1-A3).",
      "cmd": "python3 scripts/asset_budget_linter.py --json"
    },
    {
      "wave": "W254",
      "view_id": "bench-delta-jsonld-template-lab",
      "bucket": "scripts",
      "name": "bench_delta_summary.py",
      "rel_path": "scripts/bench_delta_summary.py",
      "lines": 372,
      "bytes": 15940,
      "summary": "Baseline vs candidate benchmark JSON percentage-delta GFM table & CI regression gate (R1 >5% reg, R2 unpaired, R3 NaN/Inf, R4 zero-base; A1-A3).",
      "cmd": "python3 scripts/bench_delta_summary.py runs/text-judge-consistency/results_hosted_loose.json runs/text-judge-consistency/results_hosted_strict.json --json"
    },
    {
      "wave": "W263",
      "view_id": "bench-delta-jsonld-template-lab",
      "bucket": "scripts",
      "name": "check_jsonld.py",
      "rel_path": "scripts/check_jsonld.py",
      "lines": 199,
      "bytes": 8006,
      "summary": "Structured-data JSON-LD template validator auditing @context, @type & required properties across 8 schema.org families on index + case-studies.",
      "cmd": "python3 scripts/check_jsonld.py --json"
    },
    {
      "wave": "W194",
      "view_id": "canonical-host-hreflang-lab",
      "bucket": "tools",
      "name": "canonical_host_lint.py",
      "rel_path": "tools/canonical_host_lint.py",
      "lines": 932,
      "bytes": 44490,
      "summary": "Canonical-host & redirect-chain JSONL trace linter enforcing one-page-one-address across C1-C9 + E0 laws and A1-A6 advisories.",
      "cmd": "python3 tools/canonical_host_lint.py --trace tools/canonical_host_lint_example.jsonl --json"
    },
    {
      "wave": "W368",
      "view_id": "canonical-host-hreflang-lab",
      "bucket": "tools",
      "name": "check_canonical_hreflang.py",
      "rel_path": "tools/check_canonical_hreflang.py",
      "lines": 428,
      "bytes": 16915,
      "summary": "HTML corpus canonical HTTPS uniqueness, trailing-slash majority consistency (S1) & bidirectional hreflang symmetry checker (C1-C3, S1, H1-H4, A1).",
      "cmd": "python3 tools/check_canonical_hreflang.py tools/check_canonical_hreflang_examples/alpha.html tools/check_canonical_hreflang_examples/beta.html --json"
    },
    {
      "wave": "W206",
      "view_id": "csp-directives-videoobject-parity-lab",
      "bucket": "tools",
      "name": "csp_directive_lint.py",
      "rel_path": "tools/csp_directive_lint.py",
      "lines": 822,
      "bytes": 32670,
      "summary": "Content-Security-Policy header conflict & bypass linter auditing W3C CSP3 first-wins duplicates, unsafe-eval/inline, universal wildcards & non-fetch guards (P1-P11, E0, A1-A7).",
      "cmd": "python3 tools/csp_directive_lint.py --headers tools/csp_directive_lint_example.txt --json"
    },
    {
      "wave": "W218",
      "view_id": "csp-directives-videoobject-parity-lab",
      "bucket": "tools",
      "name": "videoobject_manifest_parity.py",
      "rel_path": "tools/videoobject_manifest_parity.py",
      "lines": 169,
      "bytes": 6740,
      "summary": "VideoObject JSON-LD <-> site/media/videos/manifest.json 1:1 parity gate verifying P1 coverage, P2 fields+git add-date, P3 orphan allowlist & P4 <video> embeds.",
      "cmd": "python3 tools/videoobject_manifest_parity.py"
    }
  ],
  "w207": {
    "schema": "l3-portfolio/img-asset-policy-drift/v1",
    "rc": 1,
    "summary": {
      "advisories": 3,
      "advisories_by_law": {
        "A2": 1,
        "A3": 1,
        "A4": 1
      },
      "by_law": {
        "F3": 1,
        "F4": 1
      },
      "clean": false,
      "findings": 2,
      "imgs_checked": 109,
      "keyed_assets": 82,
      "multi_occurrence_assets": 22,
      "over_budget_assets": 0,
      "pages": 146,
      "pages_read_error": 0,
      "rendered_imgs": 108,
      "single_occurrence_assets": 60,
      "unresolvable_src_imgs": 4
    },
    "laws": [
      {
        "code": "F1",
        "severity": "error",
        "kind": "box_reservation_drift",
        "count": 0,
        "rule": "Occurrences of one local image disagree on whether width+height or inline aspect-ratio reserves the layout box."
      },
      {
        "code": "F2",
        "severity": "error",
        "kind": "aspect_ratio_drift",
        "count": 0,
        "rule": "Numeric width/height declarations for one image disagree in aspect ratio beyond --ratio-tol (0.01)."
      },
      {
        "code": "F3",
        "severity": "error",
        "kind": "loading_policy_drift",
        "count": 1,
        "rule": "Occurrences of one image disagree on normalised loading state (lazy / eager / auto / invalid)."
      },
      {
        "code": "F4",
        "severity": "error",
        "kind": "decoding_policy_drift",
        "count": 1,
        "rule": "Occurrences of one image disagree on normalised decoding state (async / sync / auto / invalid)."
      },
      {
        "code": "A1",
        "severity": "advisory",
        "kind": "hero_zone_override",
        "count": 0,
        "rule": "Asset occurs both inside (<=3) and past above-fold zone; eager state may be deliberate LCP carve-out."
      },
      {
        "code": "A2",
        "severity": "advisory",
        "kind": "drift_in_single_page",
        "count": 1,
        "rule": "All conflicting occurrences live on one page (same-page template loop bug, narrower blast radius)."
      },
      {
        "code": "A3",
        "severity": "advisory",
        "kind": "unresolvable_src",
        "count": 1,
        "rule": "<img> src is data:/blob:/remote/absolute/empty; unkeyed and counted rather than guessed."
      },
      {
        "code": "A4",
        "severity": "advisory",
        "kind": "single_occurrence_asset",
        "count": 1,
        "rule": "Keyed local assets appearing once where cross-occurrence drift is silent by construction."
      },
      {
        "code": "A6",
        "severity": "advisory",
        "kind": "dimension_scale_drift",
        "count": 0,
        "rule": "Declared sizes differ (e.g. 1280x720 vs 640x360) while aspect ratios agree within tolerance."
      }
    ],
    "findings": [
      {
        "law": "F3",
        "kind": "loading_policy_drift",
        "key": "media/videos/hero-project-overview-30s.webp",
        "occurrences": 2,
        "pages": [
          "videos.html"
        ],
        "states": {
          "decoding": [
            "auto",
            "sync"
          ],
          "dims": [
            "1280x720"
          ],
          "loading": [
            "auto",
            "eager"
          ],
          "reserved": [
            "True"
          ]
        },
        "sites_detail": [
          {
            "decoding": "sync",
            "height": "720",
            "line": 83,
            "loading": "eager",
            "ordinal": 6,
            "page": "videos.html",
            "reserved": true,
            "width": "1280"
          },
          {
            "decoding": "auto",
            "height": "720",
            "line": 129,
            "loading": "auto",
            "ordinal": 48,
            "page": "videos.html",
            "reserved": true,
            "width": "1280"
          }
        ]
      },
      {
        "law": "F4",
        "kind": "decoding_policy_drift",
        "key": "media/videos/hero-project-overview-30s.webp",
        "occurrences": 2,
        "pages": [
          "videos.html"
        ],
        "states": {
          "decoding": [
            "auto",
            "sync"
          ],
          "dims": [
            "1280x720"
          ],
          "loading": [
            "auto",
            "eager"
          ],
          "reserved": [
            "True"
          ]
        },
        "sites_detail": [
          {
            "decoding": "sync",
            "height": "720",
            "line": 83,
            "loading": "eager",
            "ordinal": 6,
            "page": "videos.html",
            "reserved": true,
            "width": "1280"
          },
          {
            "decoding": "auto",
            "height": "720",
            "line": 129,
            "loading": "auto",
            "ordinal": 48,
            "page": "videos.html",
            "reserved": true,
            "width": "1280"
          }
        ]
      }
    ],
    "advisories": [
      {
        "detail": "all conflicting occurrences live on one page \u2014 a same-page template loop bug, narrower blast radius than cross-page drift",
        "key": "media/videos/hero-project-overview-30s.webp",
        "kind": "drift_in_single_page",
        "law": "A2",
        "pages": [
          "videos.html"
        ]
      },
      {
        "count": 4,
        "detail": "imgs whose src is data:/blob:/remote/absolute/empty: no asset key, so no drift verdict is possible (counted, never guessed)",
        "key": null,
        "kind": "unresolvable_src",
        "law": "A3",
        "pages": []
      },
      {
        "count": 60,
        "detail": "keyed assets occurring exactly once: this axis is silent for them by construction",
        "key": null,
        "kind": "single_occurrence_asset",
        "law": "A4",
        "pages": []
      }
    ],
    "probes": [
      {
        "id": "probe-f1-box-drift",
        "code": "F1",
        "detail": "Synthetic contract probe: same local image reserves width/height on page A but omits box dimensions on page B -> F1 box_reservation_drift (rc=1)."
      },
      {
        "id": "probe-f2-ratio-drift",
        "code": "F2",
        "detail": "Synthetic contract probe: same local image declares 1280x720 (16:9) on page A vs 1280x960 (4:3) on page B -> F2 aspect_ratio_drift (> 0.01 tol)."
      }
    ]
  },
  "w253": {
    "schema": "l3-portfolio/asset-budget-linter/v1",
    "rc": 2,
    "max_kib_default": 150,
    "assets_total": 159,
    "bytes_total": 10797062,
    "manifests_count": 2,
    "findings_total": 38,
    "advisories_total": 129,
    "law_counts": {
      "D1_oversized_asset": 6,
      "D4_alt_missing": 32
    },
    "advisory_counts": {
      "A2_orphan_asset": 127,
      "A3_alt_census": 2
    },
    "laws": [
      {
        "code": "D1_oversized_asset",
        "severity": "error",
        "count": 6,
        "rule": "Image file bytes exceed --max-kib (default 150 KiB), eating card/LCP weight budget."
      },
      {
        "code": "D2_header_unreadable",
        "severity": "error",
        "count": 0,
        "rule": "Binary PNG/JPEG/GIF/WebP/SVG header failed to parse (corrupt or mismatched extension)."
      },
      {
        "code": "D3_declared_bytes_drift",
        "severity": "error",
        "count": 0,
        "rule": "Manifest poster_bytes/mp4_bytes differs from actual on-disk byte size."
      },
      {
        "code": "D4_alt_missing",
        "severity": "error",
        "count": 32,
        "rule": "Manifest poster/image entry ships without a non-empty alt/alt_text string."
      },
      {
        "code": "D5_dimension_mismatch",
        "severity": "error",
        "count": 0,
        "rule": "Manifest declared width/height disagrees with real parsed binary header pixels."
      },
      {
        "code": "A1_svg_no_viewBox",
        "severity": "advisory",
        "count": 0,
        "rule": "SVG sized only by width/height attributes without a scalable viewBox."
      },
      {
        "code": "A2_orphan_asset",
        "severity": "advisory",
        "count": 127,
        "rule": "Corpus image under site/media/ not referenced by videos/manifest.json or hooks/hooks.json."
      },
      {
        "code": "A3_alt_census",
        "severity": "advisory",
        "count": 2,
        "rule": "Per-manifest N/M entries carrying accessible alt text."
      }
    ],
    "top_assets": [
      {
        "path": "site/media/social/og/oss-tools-status.png",
        "format": "png",
        "bytes": 334951,
        "kib": 327.1,
        "dims": "1200x630",
        "viewbox": false
      },
      {
        "path": "site/media/social/og/oss-tools-hub.png",
        "format": "png",
        "bytes": 332455,
        "kib": 324.7,
        "dims": "1200x630",
        "viewbox": false
      },
      {
        "path": "site/media/social/og/mcp-firewall-scan-walkthrough.png",
        "format": "png",
        "bytes": 330266,
        "kib": 322.5,
        "dims": "1200x630",
        "viewbox": false
      },
      {
        "path": "site/media/social/og/oss-tools-rag-attack-matrix.png",
        "format": "png",
        "bytes": 323630,
        "kib": 316.0,
        "dims": "1200x630",
        "viewbox": false
      },
      {
        "path": "site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.jpg",
        "format": "jpeg",
        "bytes": 203831,
        "kib": 199.1,
        "dims": "1920x1080",
        "viewbox": false
      },
      {
        "path": "site/media/social/og/rag-grounding-lab.png",
        "format": "png",
        "bytes": 176231,
        "kib": 172.1,
        "dims": "1200x630",
        "viewbox": false
      },
      {
        "path": "site/media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.svg",
        "format": "svg",
        "bytes": 151920,
        "kib": 148.4,
        "dims": "975x428",
        "viewbox": true
      },
      {
        "path": "site/media/charts/jepa-world-model-eval/chart_jepa_vs_recon.png",
        "format": "png",
        "bytes": 130663,
        "kib": 127.6,
        "dims": "2160x1476",
        "viewbox": false
      },
      {
        "path": "site/media/social/og/agent-safety-lab.png",
        "format": "png",
        "bytes": 125609,
        "kib": 122.7,
        "dims": "1200x630",
        "viewbox": false
      },
      {
        "path": "site/media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.svg",
        "format": "svg",
        "bytes": 120375,
        "kib": 117.6,
        "dims": "1074x591",
        "viewbox": true
      },
      {
        "path": "site/media/social/og/case-study-taxonomy-lab.png",
        "format": "png",
        "bytes": 120027,
        "kib": 117.2,
        "dims": "1200x630",
        "viewbox": false
      },
      {
        "path": "site/media/charts/test-time-compute-eval/chart_ttc_scaling.png",
        "format": "png",
        "bytes": 106953,
        "kib": 104.4,
        "dims": "2232x1512",
        "viewbox": false
      },
      {
        "path": "site/media/charts/jepa-real-weights-eval/jepa_occlusion_rankme_anisotropy.svg",
        "format": "svg",
        "bytes": 105626,
        "kib": 103.2,
        "dims": "1074x592",
        "viewbox": true
      },
      {
        "path": "site/media/social/og/jsonld-social-schema-lab.png",
        "format": "png",
        "bytes": 100834,
        "kib": 98.5,
        "dims": "1200x630",
        "viewbox": false
      },
      {
        "path": "site/media/social/og/videos.png",
        "format": "png",
        "bytes": 97463,
        "kib": 95.2,
        "dims": "1200x630",
        "viewbox": false
      },
      {
        "path": "site/media/social/og/client-kit.png",
        "format": "png",
        "bytes": 96488,
        "kib": 94.2,
        "dims": "1200x630",
        "viewbox": false
      },
      {
        "path": "site/media/charts/jepa-real-weights-eval/jepa_occlusion_rankme_anisotropy.png",
        "format": "png",
        "bytes": 94242,
        "kib": 92.0,
        "dims": "2239x1233",
        "viewbox": false
      },
      {
        "path": "site/media/social/og/architecture-map.png",
        "format": "png",
        "bytes": 93938,
        "kib": 91.7,
        "dims": "1200x630",
        "viewbox": false
      },
      {
        "path": "site/media/social/og/cua-dpr-sticky-explorer.png",
        "format": "png",
        "bytes": 92633,
        "kib": 90.5,
        "dims": "1200x630",
        "viewbox": false
      },
      {
        "path": "site/media/social/og/cua-grounding-lab.png",
        "format": "png",
        "bytes": 91274,
        "kib": 89.1,
        "dims": "1200x630",
        "viewbox": false
      },
      {
        "path": "site/media/social/og/rag-fuzz-multiturn-demo.png",
        "format": "png",
        "bytes": 90192,
        "kib": 88.1,
        "dims": "1200x630",
        "viewbox": false
      },
      {
        "path": "site/media/social/og/h3-seam-lipsync-explorer.png",
        "format": "png",
        "bytes": 89815,
        "kib": 87.7,
        "dims": "1200x630",
        "viewbox": false
      },
      {
        "path": "site/media/social/og/crawl-canonical-jsonld-lab.png",
        "format": "png",
        "bytes": 89625,
        "kib": 87.5,
        "dims": "1200x630",
        "viewbox": false
      },
      {
        "path": "site/media/social/og/index.png",
        "format": "png",
        "bytes": 89255,
        "kib": 87.2,
        "dims": "1200x630",
        "viewbox": false
      }
    ],
    "findings_sample": [
      {
        "asset": "site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.jpg",
        "detail": "203831 bytes > budget 150 KiB",
        "law": "D1_oversized_asset"
      },
      {
        "asset": "site/media/social/og/mcp-firewall-scan-walkthrough.png",
        "detail": "330266 bytes > budget 150 KiB",
        "law": "D1_oversized_asset"
      },
      {
        "asset": "site/media/social/og/oss-tools-hub.png",
        "detail": "332455 bytes > budget 150 KiB",
        "law": "D1_oversized_asset"
      },
      {
        "asset": "site/media/social/og/oss-tools-rag-attack-matrix.png",
        "detail": "323630 bytes > budget 150 KiB",
        "law": "D1_oversized_asset"
      },
      {
        "asset": "site/media/social/og/oss-tools-status.png",
        "detail": "334951 bytes > budget 150 KiB",
        "law": "D1_oversized_asset"
      },
      {
        "asset": "site/media/social/og/rag-grounding-lab.png",
        "detail": "176231 bytes > budget 150 KiB",
        "law": "D1_oversized_asset"
      },
      {
        "asset": "site/media/videos/manifest.json",
        "detail": "entry 'hero-project-overview-30s' ships poster/image asset with no non-empty alt/alt_text",
        "law": "D4_alt_missing"
      },
      {
        "asset": "site/media/videos/manifest.json",
        "detail": "entry 'cs16-cua-grounding-30s' ships poster/image asset with no non-empty alt/alt_text",
        "law": "D4_alt_missing"
      },
      {
        "asset": "site/media/videos/manifest.json",
        "detail": "entry 'eval-benchmark-reproducibility-30s' ships poster/image asset with no non-empty alt/alt_text",
        "law": "D4_alt_missing"
      },
      {
        "asset": "site/media/videos/manifest.json",
        "detail": "entry 'eval-pipeline-production-30s' ships poster/image asset with no non-empty alt/alt_text",
        "law": "D4_alt_missing"
      },
      {
        "asset": "site/media/videos/manifest.json",
        "detail": "entry 'lora-eval-on-domain-corpus-30s' ships poster/image asset with no non-empty alt/alt_text",
        "law": "D4_alt_missing"
      },
      {
        "asset": "site/media/videos/manifest.json",
        "detail": "entry 'test-time-compute-memory-eval-30s' ships poster/image asset with no non-empty alt/alt_text",
        "law": "D4_alt_missing"
      },
      {
        "asset": "site/media/videos/manifest.json",
        "detail": "entry 'test-time-compute-verifier-eval-30s' ships poster/image asset with no non-empty alt/alt_text",
        "law": "D4_alt_missing"
      },
      {
        "asset": "site/media/videos/manifest.json",
        "detail": "entry 'adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s' ships poster/image asset with no non-empty alt/alt_text",
        "law": "D4_alt_missing"
      }
    ],
    "probes": [
      {
        "id": "probe-d2-corrupt-header",
        "code": "D2_header_unreadable",
        "detail": "Synthetic contract probe: truncated PNG magic fails IHDR struct unpack -> D2_header_unreadable (rc=2)."
      },
      {
        "id": "probe-d3-bytes-lie",
        "code": "D3_declared_bytes_drift",
        "detail": "Synthetic contract probe: manifest poster_bytes differs from on-disk stat().st_size -> D3_declared_bytes_drift."
      }
    ]
  },
  "w254": {
    "schema": "l3-portfolio/bench-delta-summary/v1",
    "pair_label": "runs/text-judge-consistency/results_hosted_loose.json -> results_hosted_strict.json",
    "counts": {
      "rows": 46,
      "metrics_baseline": 46,
      "metrics_candidate": 46,
      "laws": 6,
      "R1": 6,
      "R2": 0,
      "R3": 0,
      "R4": 0,
      "advisories": 38,
      "A1": 31,
      "A2": 7,
      "A3": 0
    },
    "params": {
      "threshold_pct": 5.0,
      "noise_pct": 1.0,
      "improve_pct": 5.0,
      "abs_flag": 0.0
    },
    "rows": [
      {
        "key": "usage.truncated",
        "baseline": "15",
        "candidate": "1",
        "delta": "-14",
        "pct": "-93.3%",
        "pct_num": -93.3,
        "direction": "higher",
        "flag": "REGRESSION -93.3%"
      },
      {
        "key": "usage.reasoning_tokens",
        "baseline": "99237",
        "candidate": "44243",
        "delta": "-5.499e+04",
        "pct": "-55.4%",
        "pct_num": -55.4,
        "direction": "higher",
        "flag": "REGRESSION -55.4%"
      },
      {
        "key": "usage.completion_tokens",
        "baseline": "115829",
        "candidate": "57521",
        "delta": "-5.831e+04",
        "pct": "-50.3%",
        "pct_num": -50.3,
        "direction": "higher",
        "flag": "REGRESSION -50.3%"
      },
      {
        "key": "usage.http_429",
        "baseline": "17",
        "candidate": "14",
        "delta": "-3",
        "pct": "-17.6%",
        "pct_num": -17.6,
        "direction": "higher",
        "flag": "REGRESSION -17.6%"
      },
      {
        "key": "usage.prompt_tokens",
        "baseline": "31427",
        "candidate": "27522",
        "delta": "-3905",
        "pct": "-12.4%",
        "pct_num": -12.4,
        "direction": "higher",
        "flag": "REGRESSION -12.4%"
      },
      {
        "key": "usage.calls",
        "baseline": "165",
        "candidate": "151",
        "delta": "-14",
        "pct": "-8.5%",
        "pct_num": -8.5,
        "direction": "higher",
        "flag": "REGRESSION -8.5%"
      },
      {
        "key": "per_question.q1.mean_jaccard_run1_vs_run2",
        "baseline": "0.912",
        "candidate": "0.903",
        "delta": "-0.009",
        "pct": "-1.0%",
        "pct_num": -1.0,
        "direction": "higher",
        "flag": "regressed -1.0% (within threshold)"
      },
      {
        "key": "per_question.q1.mean_jaccard_run1_vs_run2_complete",
        "baseline": "0.912",
        "candidate": "0.903",
        "delta": "-0.009",
        "pct": "-1.0%",
        "pct_num": -1.0,
        "direction": "higher",
        "flag": "regressed -1.0% (within threshold)"
      },
      {
        "key": "per_question.q2.exact_match_3runs_rate",
        "baseline": "0.12",
        "candidate": "0.56",
        "delta": "+0.44",
        "pct": "+366.7%",
        "pct_num": 366.7,
        "direction": "higher",
        "flag": "improved +366.7%"
      },
      {
        "key": "per_question.q2.exact_match_3runs_rate_complete",
        "baseline": "0.12",
        "candidate": "0.56",
        "delta": "+0.44",
        "pct": "+366.7%",
        "pct_num": 366.7,
        "direction": "higher",
        "flag": "improved +366.7%"
      },
      {
        "key": "per_question.q4.exact_match_3runs_rate",
        "baseline": "0.14",
        "candidate": "0.34",
        "delta": "+0.2",
        "pct": "+142.9%",
        "pct_num": 142.9,
        "direction": "higher",
        "flag": "improved +142.9%"
      },
      {
        "key": "per_question.q4.exact_match_3runs_rate_complete",
        "baseline": "0.14",
        "candidate": "0.34",
        "delta": "+0.2",
        "pct": "+142.9%",
        "pct_num": 142.9,
        "direction": "higher",
        "flag": "improved +142.9%"
      },
      {
        "key": "usage.parse_errors",
        "baseline": "15",
        "candidate": "1",
        "delta": "-14",
        "pct": "-93.3%",
        "pct_num": -93.3,
        "direction": "lower",
        "flag": "improved +93.3%"
      },
      {
        "key": "per_question.q3.exact_match_3runs_rate",
        "baseline": "0.44",
        "candidate": "0.82",
        "delta": "+0.38",
        "pct": "+86.4%",
        "pct_num": 86.4,
        "direction": "higher",
        "flag": "improved +86.4%"
      },
      {
        "key": "per_question.q3.exact_match_3runs_rate_complete",
        "baseline": "0.44",
        "candidate": "0.82",
        "delta": "+0.38",
        "pct": "+86.4%",
        "pct_num": 86.4,
        "direction": "higher",
        "flag": "improved +86.4%"
      },
      {
        "key": "per_question.q3.drift_count",
        "baseline": "28",
        "candidate": "9",
        "delta": "-19",
        "pct": "-67.9%",
        "pct_num": -67.9,
        "direction": "lower",
        "flag": "improved +67.9%"
      },
      {
        "key": "per_question.q3.drift_count_complete",
        "baseline": "28",
        "candidate": "9",
        "delta": "-19",
        "pct": "-67.9%",
        "pct_num": -67.9,
        "direction": "lower",
        "flag": "improved +67.9%"
      },
      {
        "key": "per_question.q1.drift_count",
        "baseline": "21",
        "candidate": "7",
        "delta": "-14",
        "pct": "-66.7%",
        "pct_num": -66.7,
        "direction": "lower",
        "flag": "improved +66.7%"
      },
      {
        "key": "per_question.q1.drift_count_complete",
        "baseline": "21",
        "candidate": "7",
        "delta": "-14",
        "pct": "-66.7%",
        "pct_num": -66.7,
        "direction": "lower",
        "flag": "improved +66.7%"
      },
      {
        "key": "per_question.q5_same.drift_count",
        "baseline": "24",
        "candidate": "10",
        "delta": "-14",
        "pct": "-58.3%",
        "pct_num": -58.3,
        "direction": "lower",
        "flag": "improved +58.3%"
      },
      {
        "key": "per_question.q5_same.drift_count_complete",
        "baseline": "24",
        "candidate": "10",
        "delta": "-14",
        "pct": "-58.3%",
        "pct_num": -58.3,
        "direction": "lower",
        "flag": "improved +58.3%"
      },
      {
        "key": "per_question.q5_same.exact_match_3runs_rate",
        "baseline": "0.52",
        "candidate": "0.8",
        "delta": "+0.28",
        "pct": "+53.8%",
        "pct_num": 53.8,
        "direction": "higher",
        "flag": "improved +53.8%"
      },
      {
        "key": "per_question.q5_same.exact_match_3runs_rate_complete",
        "baseline": "0.52",
        "candidate": "0.8",
        "delta": "+0.28",
        "pct": "+53.8%",
        "pct_num": 53.8,
        "direction": "higher",
        "flag": "improved +53.8%"
      },
      {
        "key": "per_question.q2.mean_jaccard_run1_vs_run2",
        "baseline": "0.541",
        "candidate": "0.812",
        "delta": "+0.271",
        "pct": "+50.1%",
        "pct_num": 50.1,
        "direction": "higher",
        "flag": "improved +50.1%"
      },
      {
        "key": "per_question.q2.mean_jaccard_run1_vs_run2_complete",
        "baseline": "0.541",
        "candidate": "0.812",
        "delta": "+0.271",
        "pct": "+50.1%",
        "pct_num": 50.1,
        "direction": "higher",
        "flag": "improved +50.1%"
      },
      {
        "key": "per_question.q2.drift_count",
        "baseline": "44",
        "candidate": "22",
        "delta": "-22",
        "pct": "-50.0%",
        "pct_num": -50.0,
        "direction": "lower",
        "flag": "improved +50.0%"
      },
      {
        "key": "per_question.q2.drift_count_complete",
        "baseline": "44",
        "candidate": "22",
        "delta": "-22",
        "pct": "-50.0%",
        "pct_num": -50.0,
        "direction": "lower",
        "flag": "improved +50.0%"
      },
      {
        "key": "per_question.q1.exact_match_3runs_rate",
        "baseline": "0.58",
        "candidate": "0.86",
        "delta": "+0.28",
        "pct": "+48.3%",
        "pct_num": 48.3,
        "direction": "higher",
        "flag": "improved +48.3%"
      },
      {
        "key": "per_question.q1.exact_match_3runs_rate_complete",
        "baseline": "0.58",
        "candidate": "0.86",
        "delta": "+0.28",
        "pct": "+48.3%",
        "pct_num": 48.3,
        "direction": "higher",
        "flag": "improved +48.3%"
      },
      {
        "key": "per_question.q5_same.po_overall_pairs",
        "baseline": "0.68",
        "candidate": "0.867",
        "delta": "+0.187",
        "pct": "+27.5%",
        "pct_num": 27.5,
        "direction": "higher",
        "flag": "improved +27.5%"
      },
      {
        "key": "per_question.q5_same.po_overall_pairs_complete",
        "baseline": "0.68",
        "candidate": "0.867",
        "delta": "+0.187",
        "pct": "+27.5%",
        "pct_num": 27.5,
        "direction": "higher",
        "flag": "improved +27.5%"
      },
      {
        "key": "per_question.q4.mean_jaccard_run1_vs_run2",
        "baseline": "0.687",
        "candidate": "0.86",
        "delta": "+0.173",
        "pct": "+25.2%",
        "pct_num": 25.2,
        "direction": "higher",
        "flag": "improved +25.2%"
      },
      {
        "key": "per_question.q4.mean_jaccard_run1_vs_run2_complete",
        "baseline": "0.687",
        "candidate": "0.86",
        "delta": "+0.173",
        "pct": "+25.2%",
        "pct_num": 25.2,
        "direction": "higher",
        "flag": "improved +25.2%"
      },
      {
        "key": "per_question.q4.drift_count",
        "baseline": "43",
        "candidate": "33",
        "delta": "-10",
        "pct": "-23.3%",
        "pct_num": -23.3,
        "direction": "lower",
        "flag": "improved +23.3%"
      },
      {
        "key": "per_question.q4.drift_count_complete",
        "baseline": "43",
        "candidate": "33",
        "delta": "-10",
        "pct": "-23.3%",
        "pct_num": -23.3,
        "direction": "lower",
        "flag": "improved +23.3%"
      },
      {
        "key": "per_question.q3.mean_jaccard_run1_vs_run2",
        "baseline": "0.781",
        "candidate": "0.937",
        "delta": "+0.156",
        "pct": "+20.0%",
        "pct_num": 20.0,
        "direction": "higher",
        "flag": "improved +20.0%"
      },
      {
        "key": "per_question.q3.mean_jaccard_run1_vs_run2_complete",
        "baseline": "0.781",
        "candidate": "0.937",
        "delta": "+0.156",
        "pct": "+20.0%",
        "pct_num": 20.0,
        "direction": "higher",
        "flag": "improved +20.0%"
      },
      {
        "key": "per_question.q5_same.kappa_overall_pairs",
        "baseline": "0.317",
        "candidate": "0.373",
        "delta": "+0.056",
        "pct": "+17.7%",
        "pct_num": 17.7,
        "direction": "higher",
        "flag": "improved +17.7%"
      },
      {
        "key": "per_question.q5_same.kappa_overall_pairs_complete",
        "baseline": "0.317",
        "candidate": "0.373",
        "delta": "+0.056",
        "pct": "+17.7%",
        "pct_num": 17.7,
        "direction": "higher",
        "flag": "improved +17.7%"
      },
      {
        "key": "complete_case_items",
        "baseline": "50",
        "candidate": "50",
        "delta": "0",
        "pct": "+0.0%",
        "pct_num": 0.0,
        "direction": "higher",
        "flag": "same"
      },
      {
        "key": "failed_items",
        "baseline": "0",
        "candidate": "0",
        "delta": "0",
        "pct": "0.0",
        "pct_num": 0.0,
        "direction": "higher",
        "flag": "same"
      },
      {
        "key": "max_tokens",
        "baseline": "1200",
        "candidate": "1200",
        "delta": "0",
        "pct": "+0.0%",
        "pct_num": 0.0,
        "direction": "higher",
        "flag": "same"
      },
      {
        "key": "n_items",
        "baseline": "50",
        "candidate": "50",
        "delta": "0",
        "pct": "+0.0%",
        "pct_num": 0.0,
        "direction": "higher",
        "flag": "same"
      },
      {
        "key": "runs",
        "baseline": "3",
        "candidate": "3",
        "delta": "0",
        "pct": "+0.0%",
        "pct_num": 0.0,
        "direction": "higher",
        "flag": "same"
      },
      {
        "key": "temperature",
        "baseline": "0.2",
        "candidate": "0.2",
        "delta": "0",
        "pct": "+0.0%",
        "pct_num": 0.0,
        "direction": "higher",
        "flag": "same"
      },
      {
        "key": "usage.http_errors",
        "baseline": "0",
        "candidate": "0",
        "delta": "0",
        "pct": "0.0",
        "pct_num": 0.0,
        "direction": "lower",
        "flag": "same"
      }
    ],
    "laws": [
      {
        "law": "R1",
        "key": "usage.calls",
        "detail": "higher-is-better 165 -> 151 (-8.5%) breaches 5%"
      },
      {
        "law": "R1",
        "key": "usage.completion_tokens",
        "detail": "higher-is-better 115829 -> 57521 (-50.3%) breaches 5%"
      },
      {
        "law": "R1",
        "key": "usage.http_429",
        "detail": "higher-is-better 17 -> 14 (-17.6%) breaches 5%"
      },
      {
        "law": "R1",
        "key": "usage.prompt_tokens",
        "detail": "higher-is-better 31427 -> 27522 (-12.4%) breaches 5%"
      },
      {
        "law": "R1",
        "key": "usage.reasoning_tokens",
        "detail": "higher-is-better 99237 -> 44243 (-55.4%) breaches 5%"
      },
      {
        "law": "R1",
        "key": "usage.truncated",
        "detail": "higher-is-better 15 -> 1 (-93.3%) breaches 5%"
      }
    ],
    "sweep_reference": [
      {
        "pair": "same-file clean proof (result.json -> result.json)",
        "rc": 0,
        "metrics": 8,
        "laws": 0,
        "advisories": 8
      },
      {
        "pair": "spec vs report (spec_live.json -> report.json)",
        "rc": 2,
        "metrics": 18,
        "laws": 18,
        "advisories": 0
      },
      {
        "pair": "drift vs repair studies (results.json -> results.json)",
        "rc": 2,
        "metrics": 128,
        "laws": 128,
        "advisories": 0
      }
    ],
    "probes": [
      {
        "id": "probe-r2-unpaired",
        "code": "R2",
        "detail": "Synthetic contract probe: candidate drops a baseline metric key -> R2 unpaired (prevents silent metric omission)."
      },
      {
        "id": "probe-r4-zero-base",
        "code": "R4",
        "detail": "Synthetic contract probe: baseline=0 -> candidate=3 makes pct undefined -> R4 zero-baseline flags absolute swing."
      }
    ]
  },
  "w263": {
    "schema": "l3-portfolio/jsonld-template-validators/v1",
    "rc": 1,
    "scope": "index+case-studies",
    "pages_audited": 7,
    "nodes_checked": 42,
    "violation_count": 1,
    "required_field_map": {
      "CollectionPage": [
        "name"
      ],
      "ItemList": [
        "itemListElement"
      ],
      "Person": [
        "name"
      ],
      "SoftwareSourceCode": [
        "name"
      ],
      "TechArticle": [
        "author",
        "datePublished",
        "description",
        "headline"
      ],
      "VideoObject": [
        "contentUrl",
        "name"
      ],
      "WebPage": [
        "name"
      ],
      "WebSite": [
        "name",
        "url"
      ]
    },
    "violations": [
      {
        "detail": "block 0: TechArticle missing datePublished",
        "file": "site/case-studies/unified-kv-vulkan-inference-recovery.html",
        "rule": "jsonld_required_field_missing"
      }
    ],
    "pages": [
      {
        "file": "site/index.html",
        "blocks": 6,
        "nodes_checked": 36,
        "violations": 0,
        "detail": "Clean - all required schema.org fields present"
      },
      {
        "file": "site/case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "blocks": 1,
        "nodes_checked": 1,
        "violations": 0,
        "detail": "Clean - all required schema.org fields present"
      },
      {
        "file": "site/case-studies/rdna4-moe-speculative-inference-failover.html",
        "blocks": 1,
        "nodes_checked": 1,
        "violations": 0,
        "detail": "Clean - all required schema.org fields present"
      },
      {
        "file": "site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "blocks": 1,
        "nodes_checked": 1,
        "violations": 0,
        "detail": "Clean - all required schema.org fields present"
      },
      {
        "file": "site/case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "blocks": 1,
        "nodes_checked": 1,
        "violations": 0,
        "detail": "Clean - all required schema.org fields present"
      },
      {
        "file": "site/case-studies/unified-kv-vulkan-inference-recovery.html",
        "blocks": 1,
        "nodes_checked": 1,
        "violations": 1,
        "detail": "block 0: TechArticle missing datePublished"
      },
      {
        "file": "site/case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "blocks": 1,
        "nodes_checked": 1,
        "violations": 0,
        "detail": "Clean - all required schema.org fields present"
      }
    ]
  },
  "w194": {
    "schema": "l3-portfolio/canonical-host-lint/v1",
    "rc": 2,
    "trace_file": "tools/canonical_host_lint_example.jsonl",
    "lines_seen": 22,
    "manifest_lines": 1,
    "lines_unreadable": 3,
    "routes_total": 22,
    "findings_total": 17,
    "advisories_total": 8,
    "finding_kinds": {
      "canonical_host_mismatch": 1,
      "canonical_host_not_unique": 1,
      "chain_ends_not_2xx": 1,
      "entry_incomplete": 3,
      "final_url_not_canonical": 3,
      "mixed_scheme_links": 1,
      "redirect_chain_too_long": 1,
      "redirect_loop": 1,
      "redirect_not_permanent": 1,
      "trailing_slash_inconsistency": 4
    },
    "advisory_kinds": {
      "canonical_url_shared": 1,
      "canonical_with_query_or_fragment": 1,
      "default_port_in_url": 2,
      "hops_at_the_cap": 2,
      "link_host_off_canonical": 1,
      "uppercase_in_url": 1
    },
    "canonical_hosts": {
      "jonathonhendersonphd.com": 18,
      "www.jonathonhendersonphd.com": 1
    },
    "defaults": {
      "max_hops": 1,
      "slash_policy": "any",
      "crawler_tolerance_hops": 10,
      "log_overrides": {
        "max_hops": 2,
        "slash_policy": "none",
        "note": "W194 example trace log \u2014 portfolio route fetches, jonathonhendersonphd.com. Line 1 is a MANIFEST LINE: it carries `defaults` and no `chain`, so it declares the log-level caps and is never audited as a route."
      }
    },
    "routes": [
      {
        "line": 2,
        "id": "home",
        "url": "https://jonathonhendersonphd.com/",
        "canonical": "https://jonathonhendersonphd.com/",
        "hops": 0,
        "cap": 2,
        "terminal": 200,
        "host_ok": true,
        "canonical_ok": true,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "ok"
      },
      {
        "line": 3,
        "id": "www-redirect",
        "url": "http://www.jonathonhendersonphd.com/",
        "canonical": "https://jonathonhendersonphd.com/",
        "hops": 1,
        "cap": 2,
        "terminal": 200,
        "host_ok": true,
        "canonical_ok": true,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "ok"
      },
      {
        "line": 4,
        "id": "www-canonical",
        "url": "https://www.jonathonhendersonphd.com/",
        "canonical": "https://www.jonathonhendersonphd.com/",
        "hops": 0,
        "cap": 2,
        "terminal": 200,
        "host_ok": true,
        "canonical_ok": true,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "ok"
      },
      {
        "line": 5,
        "id": "long-chain",
        "url": "http://jonathonhendersonphd.com/home",
        "canonical": "https://jonathonhendersonphd.com/",
        "hops": 3,
        "cap": 2,
        "terminal": 200,
        "host_ok": true,
        "canonical_ok": true,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "finding"
      },
      {
        "line": 6,
        "id": "mixed-scheme",
        "url": "https://jonathonhendersonphd.com/case-studies",
        "canonical": "https://jonathonhendersonphd.com/case-studies",
        "hops": 0,
        "cap": 2,
        "terminal": 200,
        "host_ok": true,
        "canonical_ok": true,
        "mixed_scheme": 1,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "finding"
      },
      {
        "line": 7,
        "id": "slash-clash",
        "url": "https://jonathonhendersonphd.com/projects",
        "canonical": "https://jonathonhendersonphd.com/projects",
        "hops": 0,
        "cap": 2,
        "terminal": 200,
        "host_ok": true,
        "canonical_ok": true,
        "mixed_scheme": 0,
        "slash_pairs": 1,
        "slash_policy": "any",
        "verdict": "finding"
      },
      {
        "line": 8,
        "id": "slash-policy-violation",
        "url": "https://jonathonhendersonphd.com/about/",
        "canonical": "https://jonathonhendersonphd.com/about/",
        "hops": 0,
        "cap": 2,
        "terminal": 200,
        "host_ok": true,
        "canonical_ok": true,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "finding"
      },
      {
        "line": 9,
        "id": "temporary-redirect",
        "url": "http://jonathonhendersonphd.com/intro",
        "canonical": "https://jonathonhendersonphd.com/intro-showcase",
        "hops": 1,
        "cap": 2,
        "terminal": 200,
        "host_ok": true,
        "canonical_ok": true,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "finding"
      },
      {
        "line": 10,
        "id": "redirect-loop",
        "url": "https://jonathonhendersonphd.com/a",
        "canonical": "https://jonathonhendersonphd.com/b",
        "hops": 2,
        "cap": 2,
        "terminal": null,
        "host_ok": true,
        "canonical_ok": false,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "finding"
      },
      {
        "line": 11,
        "id": "dead-end",
        "url": "https://jonathonhendersonphd.com/gone",
        "canonical": "https://jonathonhendersonphd.com/gone",
        "hops": 1,
        "cap": 2,
        "terminal": 404,
        "host_ok": true,
        "canonical_ok": false,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "finding"
      },
      {
        "line": 12,
        "id": "host-mismatch",
        "url": "https://jonathonhendersonphd.com/",
        "canonical": "https://jonathonhendersonphd.com/",
        "hops": 1,
        "cap": 2,
        "terminal": 200,
        "host_ok": false,
        "canonical_ok": false,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "finding"
      },
      {
        "line": 13,
        "id": "not-canonical-path",
        "url": "https://jonathonhendersonphd.com/case-studies",
        "canonical": "https://jonathonhendersonphd.com/case-studies/",
        "hops": 0,
        "cap": 2,
        "terminal": 200,
        "host_ok": true,
        "canonical_ok": false,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "finding"
      },
      {
        "line": 14,
        "id": "tolerant-cap",
        "url": "http://jonathonhendersonphd.com/deep",
        "canonical": "https://jonathonhendersonphd.com/deep",
        "hops": 2,
        "cap": 3,
        "terminal": 200,
        "host_ok": true,
        "canonical_ok": true,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "ok"
      },
      {
        "line": 15,
        "id": "at-cap",
        "url": "https://jonathonhendersonphd.com/legacy",
        "canonical": "https://jonathonhendersonphd.com/",
        "hops": 2,
        "cap": 2,
        "terminal": 200,
        "host_ok": true,
        "canonical_ok": true,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "ok"
      },
      {
        "line": 16,
        "id": "default-port-canonical",
        "url": "https://jonathonhendersonphd.com:443/port",
        "canonical": "https://jonathonhendersonphd.com:443/port",
        "hops": 0,
        "cap": 2,
        "terminal": 200,
        "host_ok": true,
        "canonical_ok": true,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "ok"
      },
      {
        "line": 17,
        "id": "canonical-with-query",
        "url": "https://jonathonhendersonphd.com/nav?ref=footer",
        "canonical": "https://jonathonhendersonphd.com/nav?ref=footer",
        "hops": 0,
        "cap": 2,
        "terminal": 200,
        "host_ok": true,
        "canonical_ok": true,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "ok"
      },
      {
        "line": 18,
        "id": "two-defaults",
        "url": "https://jonathonhendersonphd.com/two",
        "canonical": "https://jonathonhendersonphd.com/two",
        "hops": 0,
        "cap": 2,
        "terminal": 200,
        "host_ok": true,
        "canonical_ok": true,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "ok"
      },
      {
        "line": 18,
        "id": "line 18",
        "url": "\u2014",
        "canonical": "\u2014",
        "hops": null,
        "cap": null,
        "terminal": null,
        "host_ok": null,
        "canonical_ok": null,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "\u2014",
        "verdict": "E0"
      },
      {
        "line": 19,
        "id": "broken-entry",
        "url": "https://jonathonhendersonphd.com/broken",
        "canonical": "\u2014",
        "hops": null,
        "cap": null,
        "terminal": null,
        "host_ok": null,
        "canonical_ok": null,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "\u2014",
        "verdict": "E0"
      },
      {
        "line": 20,
        "id": "line 20",
        "url": "\u2014",
        "canonical": "\u2014",
        "hops": null,
        "cap": null,
        "terminal": null,
        "host_ok": null,
        "canonical_ok": null,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "\u2014",
        "verdict": "E0"
      },
      {
        "line": 21,
        "id": "shared-canonical-a",
        "url": "https://jonathonhendersonphd.com/",
        "canonical": "https://jonathonhendersonphd.com/",
        "hops": 0,
        "cap": 2,
        "terminal": 200,
        "host_ok": true,
        "canonical_ok": true,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "ok"
      },
      {
        "line": 22,
        "id": "shared-canonical-b",
        "url": "https://jonathonhendersonphd.com/",
        "canonical": "https://jonathonhendersonphd.com/",
        "hops": 0,
        "cap": 2,
        "terminal": 200,
        "host_ok": true,
        "canonical_ok": true,
        "mixed_scheme": 0,
        "slash_pairs": 0,
        "slash_policy": "none",
        "verdict": "ok"
      }
    ],
    "findings": [
      {
        "subject": "long-chain",
        "law": "C1",
        "kind": "redirect_chain_too_long",
        "detail": "3 redirect hops exceed the cap of 2 (defaults.max_hops); Googlebot tolerates up to 10, but the recommendation is one hop to the final 200"
      },
      {
        "subject": "mixed-scheme",
        "law": "C5",
        "kind": "mixed_scheme_links",
        "detail": "links[0] is http:// while the canonical is https://: every click pays a redirect and the link signal splits"
      },
      {
        "subject": "slash-clash",
        "law": "C6",
        "kind": "trailing_slash_inconsistency",
        "detail": "two observed links resolve to 'jonathonhendersonphd.com/projects' and disagree on the trailing slash: /projects, /projects/"
      },
      {
        "subject": "slash-policy-violation",
        "law": "C6",
        "kind": "trailing_slash_inconsistency",
        "detail": "the canonical path ends in a slash but the declared slash_policy is 'none' (defaults.slash_policy)"
      },
      {
        "subject": "slash-policy-violation",
        "law": "C6",
        "kind": "trailing_slash_inconsistency",
        "detail": "links[0] '/about/' contradicts the declared slash_policy 'none' (defaults.slash_policy)"
      },
      {
        "subject": "temporary-redirect",
        "law": "C8",
        "kind": "redirect_not_permanent",
        "detail": "chain[0] is 302 (temporary): MDN splits permanent (301, 308) from temporary (302, 303, 307), and Google reads a redirect type as a signal that the target should be canonical \u2014 a temporary one sends no such signal"
      },
      {
        "subject": "redirect-loop",
        "law": "C2",
        "kind": "redirect_loop",
        "detail": "the chain revisits a URL it already visited: https://jonathonhendersonphd.com/a -> https://jonathonhendersonphd.com/b"
      },
      {
        "subject": "redirect-loop",
        "law": "C7",
        "kind": "final_url_not_canonical",
        "detail": "the final URL is not the canonical address: path /a != /b"
      },
      {
        "subject": "dead-end",
        "law": "C3",
        "kind": "chain_ends_not_2xx",
        "detail": "the chain ends on 404, not 2xx: a redirect into a 404 is a detour, not an address"
      },
      {
        "subject": "dead-end",
        "law": "C7",
        "kind": "final_url_not_canonical",
        "detail": "the final URL is not the canonical address: path /removed != /gone"
      },
      {
        "subject": "host-mismatch",
        "law": "C4",
        "kind": "canonical_host_mismatch",
        "detail": "final host 'www.jonathonhendersonphd.com' is not the canonical host 'jonathonhendersonphd.com'"
      },
      {
        "subject": "not-canonical-path",
        "law": "C7",
        "kind": "final_url_not_canonical",
        "detail": "the final URL is not the canonical address: path /case-studies != /case-studies/; trailing slash differs"
      },
      {
        "subject": "not-canonical-path",
        "law": "C6",
        "kind": "trailing_slash_inconsistency",
        "detail": "the canonical path ends in a slash but the declared slash_policy is 'none' (defaults.slash_policy)"
      },
      {
        "subject": "line 18",
        "law": "E0",
        "kind": "entry_incomplete",
        "detail": "a second `defaults` block: the log declares two and neither wins"
      },
      {
        "subject": "broken-entry",
        "law": "E0",
        "kind": "entry_incomplete",
        "detail": "missing required key(s): canonical; chain is not a list; links is not a list; canonical is missing or not a string"
      },
      {
        "subject": "line 20",
        "law": "E0",
        "kind": "entry_incomplete",
        "detail": "line 20 is not valid JSON: Expecting property name enclosed in double quotes: line 1 column 2 (char 1)"
      },
      {
        "subject": "log",
        "law": "C9",
        "kind": "canonical_host_not_unique",
        "detail": "2 distinct canonical hosts are declared across the log (jonathonhendersonphd.com, www.jonathonhendersonphd.com): the site is served at two addresses and every page is crawled twice, which a canonical tag cannot fix because it is only read after the fetch"
      }
    ],
    "advisories": [
      {
        "subject": "mixed-scheme",
        "law": "A3",
        "kind": "uppercase_in_url",
        "detail": "links[1] 'https://JONATHONHENDERSONPHD.com/case-studies' carries uppercase; the host is case-insensitive but the path is not"
      },
      {
        "subject": "mixed-scheme",
        "law": "A2",
        "kind": "link_host_off_canonical",
        "detail": "links[2] host 'www.jonathonhendersonphd.com' is not the canonical host 'jonathonhendersonphd.com'"
      },
      {
        "subject": "mixed-scheme",
        "law": "A4",
        "kind": "default_port_in_url",
        "detail": "links[3] carries an explicit default port :443"
      },
      {
        "subject": "redirect-loop",
        "law": "A1",
        "kind": "hops_at_the_cap",
        "detail": "2 redirect hop(s) is exactly the cap of 2 (defaults.max_hops) \u2014 on the limit, not over it"
      },
      {
        "subject": "at-cap",
        "law": "A1",
        "kind": "hops_at_the_cap",
        "detail": "2 redirect hop(s) is exactly the cap of 2 (defaults.max_hops) \u2014 on the limit, not over it"
      },
      {
        "subject": "default-port-canonical",
        "law": "A4",
        "kind": "default_port_in_url",
        "detail": "the canonical carries an explicit default port :443"
      },
      {
        "subject": "canonical-with-query",
        "law": "A5",
        "kind": "canonical_with_query_or_fragment",
        "detail": "the canonical carries a query: it is not one address"
      },
      {
        "subject": "https://jonathonhendersonphd.com/",
        "law": "A6",
        "kind": "canonical_url_shared",
        "detail": "declared as the canonical by 7 routes: home, www-redirect, long-chain, host-mismatch, at-cap, shared-canonical-a, shared-canonical-b"
      }
    ]
  },
  "w368": {
    "schema": "l3-portfolio/canonical-hreflang/v1",
    "examples_rc": 1,
    "examples_census": {
      "pages_total": 5,
      "canonical_present": 4,
      "canonical_https": 3,
      "hreflang_tags": 9,
      "hreflang_symmetric_pairs": 4,
      "hreflang_asymmetric_pairs": 4,
      "slash_conflicts": 1,
      "findings": 9,
      "advisories": 3
    },
    "examples_by_law": {
      "S1": 1,
      "H2": 4,
      "H3": 1,
      "H4": 1,
      "C2": 1,
      "C1": 1
    },
    "examples_findings": [
      {
        "law": "S1",
        "line": 13,
        "page": "tools/check_canonical_hreflang_examples/alpha.html",
        "stat": "/gamma",
        "detail": "trailing-slash minority variant of https://synthetic.test/gamma (3 slash-suffixed vs 1 bare refs)"
      },
      {
        "law": "H2",
        "line": 7,
        "page": "tools/check_canonical_hreflang_examples/delta.html",
        "stat": "https://synthetic.test/gamma/",
        "detail": "hreflang \"en\" -> https://synthetic.test/gamma/ lacks a \"en\" back-link from the target page"
      },
      {
        "law": "H2",
        "line": 8,
        "page": "tools/check_canonical_hreflang_examples/delta.html",
        "stat": "https://synthetic.test/gamma/",
        "detail": "hreflang \"en\" -> https://synthetic.test/gamma/ lacks a \"en\" back-link from the target page"
      },
      {
        "law": "H3",
        "line": 9,
        "page": "tools/check_canonical_hreflang_examples/delta.html",
        "stat": "https://synthetic.test/epsilon/",
        "detail": "hreflang \"fr\" -> https://synthetic.test/epsilon/ resolves to no corpus page"
      },
      {
        "law": "H4",
        "line": 8,
        "page": "tools/check_canonical_hreflang_examples/delta.html",
        "stat": "en",
        "detail": "hreflang code \"en\" declared more than once on one page"
      },
      {
        "law": "C2",
        "line": 6,
        "page": "tools/check_canonical_hreflang_examples/gamma.html",
        "stat": "http://synthetic.test/gamma/",
        "detail": "canonical http://synthetic.test/gamma/ is not https"
      },
      {
        "law": "H2",
        "line": 7,
        "page": "tools/check_canonical_hreflang_examples/gamma.html",
        "stat": "https://synthetic.test/delta/",
        "detail": "hreflang \"fr\" -> https://synthetic.test/delta/ lacks a \"fr\" back-link from the target page"
      },
      {
        "law": "C1",
        "line": 3,
        "page": "tools/check_canonical_hreflang_examples/zeta.html",
        "stat": "",
        "detail": "page declares no <link rel=canonical>"
      },
      {
        "law": "H2",
        "line": 6,
        "page": "tools/check_canonical_hreflang_examples/zeta.html",
        "stat": "https://synthetic.test/alpha/",
        "detail": "hreflang \"en\" -> https://synthetic.test/alpha/ lacks a \"en\" back-link from the target page"
      }
    ],
    "examples_advisories": [
      {
        "law": "A1",
        "line": 3,
        "page": "tools/check_canonical_hreflang_examples/delta.html",
        "stat": "",
        "detail": "hreflang alternates present but no x-default entry"
      },
      {
        "law": "A1",
        "line": 3,
        "page": "tools/check_canonical_hreflang_examples/gamma.html",
        "stat": "",
        "detail": "hreflang alternates present but no x-default entry"
      },
      {
        "law": "A1",
        "line": 3,
        "page": "tools/check_canonical_hreflang_examples/zeta.html",
        "stat": "",
        "detail": "hreflang alternates present but no x-default entry"
      }
    ],
    "site_rc": 1,
    "site_census": {
      "pages_total": 138,
      "canonical_present": 137,
      "canonical_https": 137,
      "hreflang_tags": 0,
      "hreflang_symmetric_pairs": 0,
      "hreflang_asymmetric_pairs": 0,
      "slash_conflicts": 0,
      "findings": 1,
      "advisories": 0
    },
    "site_by_law": {
      "C1": 1
    },
    "site_findings": [
      {
        "law": "C1",
        "line": 1,
        "page": "site/page.html",
        "stat": "",
        "detail": "page declares no <link rel=canonical>"
      }
    ]
  },
  "w206": {
    "schema": "l3-portfolio/csp-directive-lint/v1",
    "rc": 2,
    "headers_file": "tools/csp_directive_lint_example.txt",
    "lines_seen": 31,
    "policies_seen": 7,
    "unreadable_lines": 1,
    "counts": {
      "advisories": 7,
      "findings": 14
    },
    "laws_fired": [
      "P1",
      "P2",
      "P3",
      "P4",
      "P5",
      "P6",
      "P7",
      "P8",
      "P9",
      "P10",
      "P11",
      "E0"
    ],
    "advisories_raised": [
      "A1",
      "A2",
      "A3",
      "A4",
      "A5",
      "A6",
      "A7"
    ],
    "policies": [
      {
        "line": 6,
        "route": "/index.html",
        "report_only": false,
        "directive_count": 5,
        "directives": [
          "default-src",
          "script-src",
          "object-src",
          "base-uri",
          "frame-ancestors"
        ],
        "laws": [],
        "advisories": []
      },
      {
        "line": 9,
        "route": "/case-studies/rag-eval.html",
        "report_only": false,
        "directive_count": 2,
        "directives": [
          "script-src",
          "style-src"
        ],
        "laws": [
          "P1",
          "P4",
          "P5",
          "P9",
          "P10"
        ],
        "advisories": []
      },
      {
        "line": 14,
        "route": "/case-studies/agent-redteam.html",
        "report_only": false,
        "directive_count": 6,
        "directives": [
          "default-src",
          "script-src",
          "script-src",
          "style-src",
          "base-uri",
          "frame-ancestors"
        ],
        "laws": [
          "P6"
        ],
        "advisories": [
          "A4"
        ]
      },
      {
        "line": 17,
        "route": "/case-studies/llm-judge.html",
        "report_only": false,
        "directive_count": 5,
        "directives": [
          "default-src",
          "script-src",
          "object-src",
          "base-uri",
          "frame-ancestors"
        ],
        "laws": [
          "P2",
          "P3",
          "P8"
        ],
        "advisories": []
      },
      {
        "line": 20,
        "route": "/case-studies/prompt-injection.html",
        "report_only": false,
        "directive_count": 5,
        "directives": [
          "default-src",
          "script-src",
          "object-src",
          "base-uri",
          "frame-ancestors"
        ],
        "laws": [
          "P7",
          "P11"
        ],
        "advisories": []
      },
      {
        "line": 24,
        "route": "/about.html",
        "report_only": true,
        "directive_count": 2,
        "directives": [
          "default-src",
          "script-src"
        ],
        "laws": [
          "P9",
          "P10"
        ],
        "advisories": [
          "A5"
        ]
      },
      {
        "line": 28,
        "route": "/contact.html",
        "report_only": false,
        "directive_count": 7,
        "directives": [
          "default-src",
          "script-src",
          "img-src",
          "font-src",
          "upgrade-insecure-request",
          "base-uri",
          "frame-ancestors"
        ],
        "laws": [],
        "advisories": [
          "A1",
          "A2",
          "A3",
          "A6",
          "A7"
        ]
      },
      {
        "line": 31,
        "route": "(unreadable)",
        "report_only": false,
        "directive_count": 0,
        "directives": [],
        "laws": [
          "E0"
        ],
        "advisories": [],
        "detail": "no known CSP directive name in the policy"
      }
    ],
    "findings": [
      {
        "detail": "no default-src directive, so the absent fetch directives fall through to allow-anything; unguarded: child-src, connect-src, font-src, frame-src, img-src, manifest-src, media-src, object-src, prefetch-src, script-src-attr, script-src-elem, style-src-attr, style-src-elem, worker-src",
        "kind": "missing_default_src",
        "law": "P1",
        "line": 9,
        "route": "/case-studies/rag-eval.html"
      },
      {
        "detail": "script-src allows 'unsafe-eval'; no nonce or hash neutralises it",
        "kind": "script_src_unsafe_eval",
        "law": "P4",
        "line": 9,
        "route": "/case-studies/rag-eval.html"
      },
      {
        "detail": "script-src allows 'unsafe-inline' with no nonce and no hash, so any injected inline script executes",
        "kind": "script_src_unsafe_inline",
        "law": "P5",
        "line": 9,
        "route": "/case-studies/rag-eval.html"
      },
      {
        "detail": "no frame-ancestors, so the page can be framed; frame-ancestors is a non-fetch directive and default-src does not cover it",
        "kind": "frame_ancestors_missing",
        "law": "P9",
        "line": 9,
        "route": "/case-studies/rag-eval.html"
      },
      {
        "detail": "no base-uri, so an injected <base> retargets every relative URL; base-uri is a non-fetch directive and default-src does not cover it",
        "kind": "base_uri_missing",
        "law": "P10",
        "line": 9,
        "route": "/case-studies/rag-eval.html"
      },
      {
        "detail": "script-src appears 2 times; W3C CSP3 keeps the FIRST (index 1) and ignores the rest (index 2), so the later text is dead policy",
        "kind": "duplicate_directive",
        "law": "P6",
        "line": 14,
        "route": "/case-studies/agent-redteam.html"
      },
      {
        "detail": "default-src contains universal source(s) * \u2014 the fallback chain bottoms out on no guard at all",
        "kind": "default_src_universal",
        "law": "P2",
        "line": 17,
        "route": "/case-studies/llm-judge.html"
      },
      {
        "detail": "script-src contains universal source(s) *",
        "kind": "script_src_universal",
        "law": "P3",
        "line": 17,
        "route": "/case-studies/llm-judge.html"
      },
      {
        "detail": "object-src contains universal source(s) *",
        "kind": "object_src_universal",
        "law": "P8",
        "line": 17,
        "route": "/case-studies/llm-judge.html"
      },
      {
        "detail": "script-src allows data:, blob:, a same-policy bypass for attacker-authored script",
        "kind": "script_src_data_or_blob",
        "law": "P7",
        "line": 20,
        "route": "/case-studies/prompt-injection.html"
      },
      {
        "detail": "script-src carries 'strict-dynamic' with no nonce and no hash, so it is inert \u2014 and it makes the browser ignore the host allowlist beside it",
        "kind": "strict_dynamic_inert",
        "law": "P11",
        "line": 20,
        "route": "/case-studies/prompt-injection.html"
      },
      {
        "detail": "no frame-ancestors, so the page can be framed; frame-ancestors is a non-fetch directive and default-src does not cover it",
        "kind": "frame_ancestors_missing",
        "law": "P9",
        "line": 24,
        "route": "/about.html"
      },
      {
        "detail": "no base-uri, so an injected <base> retargets every relative URL; base-uri is a non-fetch directive and default-src does not cover it",
        "kind": "base_uri_missing",
        "law": "P10",
        "line": 24,
        "route": "/about.html"
      },
      {
        "detail": "no known CSP directive name in the policy",
        "kind": "entry_incomplete",
        "law": "E0",
        "line": 31,
        "route": "(unreadable)"
      }
    ],
    "advisories": [
      {
        "advisory": "A4",
        "detail": "directive name 'Script-Src' is not lower-case; names are case-insensitive, so this is legal and is the classic way a duplicate slips past a reader",
        "kind": "mixed_case_directive_name",
        "line": 14,
        "route": "/case-studies/agent-redteam.html"
      },
      {
        "advisory": "A5",
        "detail": "the header is Content-Security-Policy-Report-Only, so nothing is enforced; every law above still fires but the browser only reports",
        "kind": "report_only_policy",
        "line": 24,
        "route": "/about.html"
      },
      {
        "advisory": "A1",
        "detail": "script-src carries 'unsafe-inline' next to a nonce or hash, so the browser ignores it \u2014 delete it so a dropped nonce cannot silently re-open the page",
        "kind": "unsafe_inline_ignored_by_nonce",
        "line": 28,
        "route": "/contact.html"
      },
      {
        "advisory": "A2",
        "detail": "script-src carries scoped wildcard(s) *.cdn.example.com \u2014 broad but not universal",
        "kind": "host_wildcard_source",
        "line": 28,
        "route": "/contact.html"
      },
      {
        "advisory": "A3",
        "detail": "img-src carries http source(s) http://cdn.example.com \u2014 CSP3 also matches their secure variants, so the intent is ambiguous",
        "kind": "http_scheme_source",
        "line": 28,
        "route": "/contact.html"
      },
      {
        "advisory": "A6",
        "detail": "font-src has an empty source list, which means 'none' \u2014 not 'unrestricted'",
        "kind": "empty_source_list",
        "line": 28,
        "route": "/contact.html"
      },
      {
        "advisory": "A7",
        "detail": "'upgrade-insecure-request' is not a known CSP3 directive; a typo is dropped by the browser with no error",
        "kind": "unknown_directive",
        "line": 28,
        "route": "/contact.html"
      }
    ]
  },
  "w218": {
    "manifest_entries": 24,
    "video_objects_total": 45,
    "pages_scanned_baseline": 146,
    "embedded_slugs": 24,
    "missing_count": 0,
    "dupes_count": 0,
    "bad_fields_count": 0,
    "orphans_total": 18,
    "sanctioned_orphans": [
      "PORTFOLIO-INTRO-VIDEO-2026-12-10"
    ],
    "unsanctioned_orphans": [
      "agent-zombie-trace-hook-12s",
      "agent_zombie_trace_looping_corridor_hook",
      "cua-ruler-bench-hook-12s",
      "cua_ruler_coord_grounding_hook",
      "h3-promo-w351-preview-12s",
      "h3-video-eval-hook-12s",
      "h3_promo_w351",
      "h3ve_lipsync_seam_flicker_hud",
      "hallucination_claim_red_highlight_hook",
      "jepa_occlusion_probe_fog_curtain_trajectory_hook",
      "jepa_occlusion_probe_fog_curtain_trajectory_hook_captions",
      "judge-drift-check-hook-12s",
      "kv_slo_latency_cliff_hook",
      "mcp-firewall-scan-hook-12s",
      "mcp_firewall_scan_hook",
      "rag-injection-fuzz-hook-12s",
      "rag_injection_fuzz_amber_chunk_hook"
    ],
    "passed": false,
    "checks": [
      {
        "check": "P1_coverage",
        "ok": true,
        "detail": "24/24 manifest slugs matched 1:1 (missing=0, duplicated=0)"
      },
      {
        "check": "P2_fields",
        "ok": true,
        "detail": "All 24 contentUrl, thumbnailUrl, ISO duration & git add-date uploadDate match manifest"
      },
      {
        "check": "P3_orphans",
        "ok": false,
        "detail": "18 orphan VideoObjects (1 sanctioned PORTFOLIO-INTRO allowlist, 17 unsanctioned hook/walkthrough clips)"
      },
      {
        "check": "P4_embeds",
        "ok": true,
        "detail": "24/24 embedded <video> manifest slugs resolve to a site-wide VideoObject (unwired=0)"
      }
    ],
    "manifest_sample": [
      {
        "slug": "hero-project-overview-30s",
        "duration": "PT30S",
        "poster_bytes": 31400,
        "mp4_bytes": 657137,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "cs16-cua-grounding-30s",
        "duration": "PT30S",
        "poster_bytes": 35202,
        "mp4_bytes": 681682,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "eval-benchmark-reproducibility-30s",
        "duration": "PT30S",
        "poster_bytes": 33570,
        "mp4_bytes": 670970,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "eval-pipeline-production-30s",
        "duration": "PT30S",
        "poster_bytes": 34954,
        "mp4_bytes": 674349,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "lora-eval-on-domain-corpus-30s",
        "duration": "PT30S",
        "poster_bytes": 33306,
        "mp4_bytes": 645493,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "test-time-compute-memory-eval-30s",
        "duration": "PT30S",
        "poster_bytes": 32592,
        "mp4_bytes": 650250,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "test-time-compute-verifier-eval-30s",
        "duration": "PT30S",
        "poster_bytes": 32902,
        "mp4_bytes": 666320,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s",
        "duration": "PT30S",
        "poster_bytes": 37066,
        "mp4_bytes": 675472,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "unified-kv-vulkan-inference-recovery-30s",
        "duration": "PT30S",
        "poster_bytes": 32920,
        "mp4_bytes": 665692,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "rdna4-moe-speculative-inference-failover-30s",
        "duration": "PT30S",
        "poster_bytes": 35140,
        "mp4_bytes": 660670,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "zero-flicker-viseme-motion-graph-avatar-30s",
        "duration": "PT30S",
        "poster_bytes": 25130,
        "mp4_bytes": 652678,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "streaming-voice-vision-taint-a11y-verification-30s",
        "duration": "PT30S",
        "poster_bytes": 31226,
        "mp4_bytes": 653392,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "qwen4-3toad-mtp-cache-agent914-30s",
        "duration": "PT30S",
        "poster_bytes": 38156,
        "mp4_bytes": 682076,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "realtime-multimodal-agent-chat-and-fleet-orchestration-30s",
        "duration": "PT30S",
        "poster_bytes": 37298,
        "mp4_bytes": 669993,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "jepa-world-model-latent-prediction-eval-30s",
        "duration": "PT30S",
        "poster_bytes": 36748,
        "mp4_bytes": 798720,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "adversarial-guardrail-rag-eval-30s",
        "duration": "PT30S",
        "poster_bytes": 43446,
        "mp4_bytes": 731330,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "coding-rl-verifiable-rewards-eval-30s",
        "duration": "PT30S",
        "poster_bytes": 43970,
        "mp4_bytes": 816838,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "eval-monitor-studio-30s",
        "duration": "PT30S",
        "poster_bytes": 41812,
        "mp4_bytes": 697564,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "safety-eval-pipeline-30s",
        "duration": "PT30S",
        "poster_bytes": 43180,
        "mp4_bytes": 840820,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "meta-mcp-tool-discovery-firewall-30s",
        "duration": "PT30S",
        "poster_bytes": 51420,
        "mp4_bytes": 901598,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "multi-agent-falsification-gates-30s",
        "duration": "PT30S",
        "poster_bytes": 51672,
        "mp4_bytes": 912243,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "otel-genai-trace-silent-zombie-30s",
        "duration": "PT30S",
        "poster_bytes": 46886,
        "mp4_bytes": 899871,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "mcp-firewall-scan-h3-hook-12s",
        "duration": "PT12.25S",
        "poster_bytes": 37040,
        "mp4_bytes": 4806356,
        "has_vo": true,
        "embedded": true
      },
      {
        "slug": "jepa-vs-llm-eval-translation-matrix-30s",
        "duration": "PT30S",
        "poster_bytes": 43692,
        "mp4_bytes": 835787,
        "has_vo": true,
        "embedded": true
      }
    ]
  }
};
