// landmark-font-og-print-anchor-governance-lab-data.js -- PF-61 / W127-2
// Zero-CDN deterministic telemetry snapshot from 5 remaining unwired inner
// scripts (W202 check_landmark_roles_unique, W203 check_font_preload_parity,
// W204 check_og_asset_declaration_parity, W340 check_print_css_coverage,
// W341 check_heading_id_anchors) plus 2 OG meta gates (check_og_image_dims,
// check_og_twitter_meta) and 8 committed W202-W204 & heading-anchor-audit
// reports. Zero local filesystem paths, zero private IPs, zero block comments.
window.LANDMARK_FONT_OG_PRINT_ANCHOR_DATA = {
  "schema": "l3-portfolio/landmark-font-og-print-anchor-governance-lab-data/v1",
  "feature_id": "PF-61",
  "wave": "W127-2",
  "measured_on": "2026-12-25",
  "pii_paths": 0,
  "n_core_scripts_wired": 5,
  "n_scripts_wired": 7,
  "n_reports_wired": 8,
  "core_scripts_lines_total": 2854,
  "core_scripts_bytes_total": 124045,
  "scripts_lines_total": 3621,
  "scripts_bytes_total": 154570,
  "reports_lines_total": 18731,
  "reports_bytes_total": 787321,
  "coverage_baseline": {
    "inner_scripts_min_floor": 220,
    "inner_scripts_live_count": 221,
    "tools_min_floor": 259,
    "tools_live_count": 374,
    "outer_scripts_min_floor": 103,
    "outer_scripts_live_count": 135
  },
  "provenance": {
    "live_scans": "Committed reports W202-LANDMARK-ROLES-UNIQUE-2026-12-26.{json,md}, W203-FONT-PRELOAD-PARITY-2026-12-26.{json,md}, W204-OG-ASSET-PARITY-2026-12-26.{json,md}, and heading-anchor-audit.{json,md} (8 files, 18,731 lines, 787,321 bytes / 768.9 KB) paired with live offline read-only scans of check_print_css_coverage.py (W340), check_og_image_dims.py (W101), and check_og_twitter_meta.py (W343) on 2026-12-25 ($0.00 spend).",
    "synthetic_probes": "Zero-hit error laws (W202 E1/A1/A2, W203 E1/E2/F1/F2/A1/A2, W204 E1/E2/A1/A2, W340 P2/A1/A2/A3, W341 E1/E2/A3) and interactive unicode-range, shared-asset split, print-remediation, and anchor-coverage sweeps are explicitly tagged as synthetic contract probes."
  },
  "clis": [
    {
      "view": "landmark-roles-unique-lab",
      "dir": "scripts",
      "name": "check_landmark_roles_unique.py",
      "wave": "W202",
      "core": true,
      "lines": 639,
      "bytes": 28857,
      "provenance": "COMMITTED REPORT (W202-LANDMARK-ROLES-UNIQUE-2026-12-26.json: 141 files, 873 landmarks, 678 judged, 40 repeat pages, 0 E1/A1/A2, rc=0)",
      "role": "Walks site/ HTML recursively using HTML-AAM context scoping to enforce E1 spoken_label_collision on non-nav repeated roles, A1 generic_role_restatement, and A2 dangling_labelledby while censusing W268 L7 and W145 U1 shadows.",
      "cmd": "python3 scripts/check_landmark_roles_unique.py --root site"
    },
    {
      "view": "font-preload-parity-lab",
      "dir": "scripts",
      "name": "check_font_preload_parity.py",
      "wave": "W203",
      "core": true,
      "lines": 751,
      "bytes": 31690,
      "provenance": "COMMITTED REPORT (W203-FONT-PRELOAD-PARITY-2026-12-26.json: 78 CSS, 141 HTML, 0 @font-face, 0 preloads, 0 findings, rc=0)",
      "role": "Parses every CSS stylesheet and inline <style> block for @font-face declarations to verify local file existence (E1), format()/extension parity (E2), external/preload shadows (F1/F2), unicode-range overlaps (A1), and lone non-default descriptors (A2).",
      "cmd": "python3 scripts/check_font_preload_parity.py --root site"
    },
    {
      "view": "og-asset-parity-lab",
      "dir": "scripts",
      "name": "check_og_asset_declaration_parity.py",
      "wave": "W204",
      "core": true,
      "lines": 535,
      "bytes": 22045,
      "provenance": "COMMITTED REPORT (W204-OG-ASSET-PARITY-2026-12-26.json: 142 pages, 142 instances, 97 assets, 9 reused, 70 sniffed, 0 E1/E2/A1/A2, rc=0)",
      "role": "Groups site-wide og:image declarations by resolved local asset to verify magic-byte MIME truth (E1 declared_type_mismatch), cross-page hint conflicts (E2), and partial hint/type splits across reused assets (A1/A2).",
      "cmd": "python3 scripts/check_og_asset_declaration_parity.py --root site"
    },
    {
      "view": "og-asset-parity-lab",
      "dir": "scripts",
      "name": "check_og_image_dims.py",
      "wave": "W101",
      "core": false,
      "lines": 407,
      "bytes": 16918,
      "provenance": "LIVE GATE (PF-61 1200x630 PNG clean_strict, 0 G1-G9 findings, SFW token guard active)",
      "role": "Header-only stdlib binary dimension probe (PNG/JPEG/WebP/GIF/SVG) enforcing G1-G5 hard social-card laws and G6-G9 1200x630 hi-res / 1.91:1 aspect advisories.",
      "cmd": "python3 scripts/check_og_image_dims.py --page landmark-font-og-print-anchor-governance-lab.html --strict-advisories"
    },
    {
      "view": "og-asset-parity-lab",
      "dir": "scripts",
      "name": "check_og_twitter_meta.py",
      "wave": "W343",
      "core": false,
      "lines": 360,
      "bytes": 13607,
      "provenance": "LIVE GATE (site-wide Open Graph, Twitter Card & absolute canonical M1-M4 parity clean)",
      "role": "Verifies M1 og:title/description/image completeness, M2 valid twitter:card token, M3 resolvable card image, and M4 absolute <link rel=canonical> across every HTML document.",
      "cmd": "python3 scripts/check_og_twitter_meta.py --json"
    },
    {
      "view": "print-css-coverage-lab",
      "dir": "scripts",
      "name": "check_print_css_coverage.py",
      "wave": "W340",
      "core": true,
      "lines": 470,
      "bytes": 20729,
      "provenance": "LIVE SCAN (143 HTML pages, 140 covered = 97.9%, 80 CSS / 79 print-carrying, 3 P1 uncovered, 0 P2, 101 A4 shared-sheet)",
      "role": "Builds the site-wide <link rel=stylesheet> and local @import graph with CSS media-list evaluation to track sheet-to-page @media print provenance (P1 uncovered, P2 dead media route, A1 orphan sheet, A2 dead media, A3 missing link, A4 shared-sheet-only).",
      "cmd": "python3 scripts/check_print_css_coverage.py --root site"
    },
    {
      "view": "heading-anchor-space-lab",
      "dir": "scripts",
      "name": "check_heading_id_anchors.py",
      "wave": "W341",
      "core": true,
      "lines": 459,
      "bytes": 20724,
      "provenance": "COMMITTED REPORT (heading-anchor-audit.json: 141 pages, 1,988 headings, 115 explicit IDs = 5.8%, 0 E1/E2, 1,873 A1, 6 A2)",
      "role": "Audits the effective heading anchor space (explicit id else GitHub-slugger output) for authored duplicates (E1), malformed/CSS-unsafe IDs (E2), unaddressable headings (A1), latent regeneration slug collisions (A2), and case-variant anchors (A3).",
      "cmd": "python3 scripts/check_heading_id_anchors.py --root site --json"
    }
  ],
  "reports": [
    { "name": "W202-LANDMARK-ROLES-UNIQUE-2026-12-26.json", "lines": 546, "bytes": 8178, "wave": "W202" },
    { "name": "W202-LANDMARK-ROLES-UNIQUE-2026-12-26.md", "lines": 49, "bytes": 2978, "wave": "W202" },
    { "name": "W203-FONT-PRELOAD-PARITY-2026-12-26.json", "lines": 40, "bytes": 875, "wave": "W203" },
    { "name": "W203-FONT-PRELOAD-PARITY-2026-12-26.md", "lines": 41, "bytes": 977, "wave": "W203" },
    { "name": "W204-OG-ASSET-PARITY-2026-12-26.json", "lines": 24, "bytes": 503, "wave": "W204" },
    { "name": "W204-OG-ASSET-PARITY-2026-12-26.md", "lines": 40, "bytes": 2167, "wave": "W204" },
    { "name": "heading-anchor-audit.json", "lines": 17869, "bytes": 752245, "wave": "W341" },
    { "name": "heading-anchor-audit.md", "lines": 122, "bytes": 19398, "wave": "W341" }
  ],
  "w202": {
    "report_meta": {
      "schema": "l3-portfolio/landmark-roles-unique/v1",
      "report_file": "W202-LANDMARK-ROLES-UNIQUE-2026-12-26.json",
      "files_scanned_report": 141,
      "files_scanned_live": 143,
      "landmarks_total_report": 873,
      "landmarks_judged_report": 678,
      "landmarks_generic_unnamed": 195,
      "landmarks_exempt": 0,
      "pages_with_landmarks": 134,
      "pages_with_repeated_role": 40,
      "named_region_landmarks": 213,
      "search_landmarks": 0,
      "exact_byte_duplicate_pairs_w268_l7": 1,
      "nav_spoken_pairs_w145_u1": 0,
      "errors": 0,
      "advisories": 0,
      "rc": 0
    },
    "role_counts": [
      { "role": "region", "count": 213, "scope": "Named <section> or role=region", "note": "Only named sections expose region role per HTML-AAM; 195 unnamed sections remain generic." },
      { "role": "navigation", "count": 151, "scope": "Unconditional <nav> or role=navigation", "note": "Spoken nav collisions are censused as W145 U1 shadow (0 pairs); W202 checks A1/A2." },
      { "role": "main", "count": 120, "scope": "Unconditional <main> or role=main", "note": "Primary content landmark on 120 pages; single-instance discipline held cleanly." },
      { "role": "contentinfo", "count": 111, "scope": "Top-level <footer> outside sectioning", "note": "Footers nested inside article/section/main/nav/aside demote to generic per HTML-AAM." },
      { "role": "banner", "count": 81, "scope": "Top-level <header> outside sectioning", "note": "Page banners outside sectioning roots; 0 spoken collisions or generic restatements." },
      { "role": "complementary", "count": 2, "scope": "Top-level <aside> outside sectioning", "note": "2 complementary landmarks across site/; both uniquely labeled with purpose." },
      { "role": "form", "count": 0, "scope": "Named <form> or role=form", "note": "Unnamed forms remain generic per HTML-AAM; no unnamed-form landmark noise." },
      { "role": "search", "count": 0, "scope": "<search> element or role=search", "note": "Supports HTML <search> and role=search identically; site search uses Cmd+K dialog." }
    ],
    "repeat_pages": [
      { "page": "oss-tools-hub.html", "landmarks": 16, "nav": 0, "region": 16, "repeats": "region x16" },
      { "page": "index.html", "landmarks": 15, "nav": 4, "region": 8, "repeats": "navigation x4, region x8" },
      { "page": "audit-sprint.html", "landmarks": 12, "nav": 2, "region": 8, "repeats": "navigation x2, region x8" },
      { "page": "recruiter-pack.html", "landmarks": 12, "nav": 2, "region": 8, "repeats": "navigation x2, region x8" },
      { "page": "release-gate-sim.html", "landmarks": 12, "nav": 2, "region": 7, "repeats": "navigation x2, region x7" },
      { "page": "eval-monitor-studio.html", "landmarks": 11, "nav": 3, "region": 5, "repeats": "navigation x3, region x5" },
      { "page": "case-studies/rdna4-moe-speculative-inference-failover.html", "landmarks": 11, "nav": 3, "region": 6, "repeats": "navigation x3, region x6" },
      { "page": "case-studies/streaming-voice-vision-taint-a11y-verification.html", "landmarks": 11, "nav": 3, "region": 6, "repeats": "navigation x3, region x6" },
      { "page": "case-studies/zero-flicker-viseme-motion-graph-avatar.html", "landmarks": 11, "nav": 3, "region": 6, "repeats": "navigation x3, region x6" },
      { "page": "pass-at-k-confidence-bands.html", "landmarks": 10, "nav": 2, "region": 5, "repeats": "navigation x2, region x5" },
      { "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html", "landmarks": 10, "nav": 3, "region": 4, "repeats": "navigation x3, region x4" },
      { "page": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html", "landmarks": 10, "nav": 3, "region": 4, "repeats": "navigation x3, region x4" },
      { "page": "case-studies/unified-kv-vulkan-inference-recovery.html", "landmarks": 10, "nav": 3, "region": 5, "repeats": "navigation x3, region x5" },
      { "page": "adversarial-guardrail-rag-eval.html", "landmarks": 9, "nav": 2, "region": 4, "repeats": "navigation x2, region x4" },
      { "page": "coding-rl-verifiable-rewards-eval.html", "landmarks": 9, "nav": 2, "region": 4, "repeats": "navigation x2, region x4" },
      { "page": "proof-matrix.html", "landmarks": 9, "nav": 0, "region": 6, "repeats": "region x6" },
      { "page": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html", "landmarks": 8, "nav": 2, "region": 3, "repeats": "navigation x2, region x3" },
      { "page": "citation-entailment-pareto.html", "landmarks": 8, "nav": 2, "region": 3, "repeats": "navigation x2, region x3" },
      { "page": "client-kit.html", "landmarks": 8, "nav": 2, "region": 3, "repeats": "navigation x2, region x3" },
      { "page": "kappa-calculator.html", "landmarks": 8, "nav": 0, "region": 4, "repeats": "region x4" }
    ],
    "laws": [
      { "code": "E1", "name": "spoken_label_collision", "kind": "error", "report_count": 0, "rule": "Two+ same-role non-nav landmarks whose labels differ in bytes but fold to the identical AT spoken phrase (re.sub([^a-z0-9]+, space))." },
      { "code": "A1", "name": "generic_role_restatement", "kind": "advisory", "report_count": 0, "rule": "Named landmark whose spoken label only restates its role (e.g. aria-label=\"Navigation\" or \"Sidebar\"); must state purpose." },
      { "code": "A2", "name": "dangling_labelledby", "kind": "advisory", "report_count": 0, "rule": "aria-labelledby references an id missing from the document, silently degrading the computed accessible name." }
    ],
    "synthetic_probes": [
      { "code": "E1", "name": "probe_region_case_punct_collision", "detail": "Synthetic contract probe: <section aria-label=\"Contact Forms\"> + <section aria-label=\"contact--forms\"> bypasses byte-exact W268 L7 yet collides in AT speech." },
      { "code": "A1", "name": "probe_generic_nav_restatement", "detail": "Synthetic contract probe: <nav aria-label=\"Navigation\"> adds zero distinguishability because screen readers already announce navigation." },
      { "code": "A2", "name": "probe_dangling_labelledby_ref", "detail": "Synthetic contract probe: <aside aria-labelledby=\"missing-heading-id\"> silently loses its accessible name at runtime." },
      { "code": "PF-61", "name": "pf61_dogfood_landmarks", "detail": "Dogfooded on this page: purpose-named primary navigation, single main, banner, contentinfo, and uniquely labeled Printable Site Governance Brief (0 E1/A1/A2)." }
    ]
  },
  "w203": {
    "report_meta": {
      "schema": "l3-portfolio/font-face-parity/v1",
      "report_file": "W203-FONT-PRELOAD-PARITY-2026-12-26.json",
      "css_files_scanned_report": 78,
      "css_files_scanned_live": 80,
      "html_files_scanned_report": 141,
      "html_files_scanned_live": 143,
      "font_faces_total": 0,
      "styles_with_faces": 0,
      "families": 0,
      "faces_local_src": 0,
      "faces_local_src_missing": 0,
      "faces_external_src": 0,
      "faces_data_src": 0,
      "faces_with_unicode_range": 0,
      "faces_with_format_hint": 0,
      "preload_tags_total": 0,
      "preload_font_tags": 0,
      "preload_orphans_w266_f1": 0,
      "external_src_faces_w_third_party": 0,
      "errors": 0,
      "advisories": 0,
      "rc": 0
    },
    "laws": [
      { "code": "E1", "name": "url_missing", "kind": "error", "report_count": 0, "owner": "W203", "rule": "First local @font-face src url() resolves to a missing file on disk, silently falling back at paint time." },
      { "code": "E2", "name": "family_format_mismatch", "kind": "error", "report_count": 0, "owner": "W203", "rule": "Single format() hint disagrees with src file extension (e.g. format(\"woff2\") on .woff), causing UAs to skip the source." },
      { "code": "F1", "name": "external_source", "kind": "shadow/advisory", "report_count": 0, "owner": "check_third_party_origins.py", "rule": "External-origin font URL (https://...) censused here and owned by third-party origin policy." },
      { "code": "F2", "name": "preload_without_face", "kind": "shadow/advisory", "report_count": 0, "owner": "font_preload_coverage_cli.py", "rule": "<link rel=preload as=font> href matches no @font-face src in corpus (guaranteed wasted fetch; W266 F1 shadow)." },
      { "code": "A1", "name": "unicode_range_overlap", "kind": "advisory", "report_count": 0, "owner": "W203", "rule": "Two faces in the same family+style+weight declare intersecting unicode-range spans; later cascade rule shadows earlier subset." },
      { "code": "A2", "name": "family_descriptor_mismatch", "kind": "advisory", "report_count": 0, "owner": "W203", "rule": "Sole face in a family declares non-default weight/style (e.g. 700 italic only), leaving normal text unable to select it." }
    ],
    "corpus_surfaces": [
      { "surface": "External CSS stylesheets (*.css)", "count": 78, "live": 80, "faces": 0, "verdict": "System-font stack (0 KB webfonts)" },
      { "surface": "HTML inline <style> blocks (*.html)", "count": 141, "live": 143, "faces": 0, "verdict": "Zero @font-face or font preloads" },
      { "surface": "Link preload tags (<link rel=preload>)", "count": 0, "live": 0, "faces": 0, "verdict": "Zero double-download or orphan risk" },
      { "surface": "Third-party font CDNs (F1 shadow)", "count": 0, "live": 0, "faces": 0, "verdict": "100% offline zero-CDN compliance" }
    ],
    "synthetic_probes": [
      { "code": "E1", "name": "probe_missing_woff2_src", "detail": "Synthetic contract probe: src: url(\"../fonts/missing.woff2\") format(\"woff2\") fails disk resolution -> E1 rc=1." },
      { "code": "E2", "name": "probe_format_ext_mismatch", "detail": "Synthetic contract probe: src: url(\"body.woff\") format(\"woff2\") mismatches .woff vs woff2 -> E2 rc=1." },
      { "code": "A1", "name": "probe_unicode_subset_collision", "detail": "Synthetic contract probe: Latin U+0000-00FF overlapping Extended subset U+0080-017F triggers A1 cascade shadowing." },
      { "code": "A2", "name": "probe_lone_bold_family", "detail": "Synthetic contract probe: Single @font-face at font-weight:700 with no 400 sibling leaves default body text unstyled." }
    ]
  },
  "w204": {
    "report_meta": {
      "schema": "l3-portfolio/og-image-asset-parity/v1",
      "report_file": "W204-OG-ASSET-PARITY-2026-12-26.json",
      "pages_scanned_report": 142,
      "pages_scanned_live": 143,
      "og_image_instances_report": 142,
      "distinct_local_assets_report": 97,
      "distinct_local_assets_live": 98,
      "reused_ge2_pages": 9,
      "instances_external": 0,
      "instances_missing_local": 0,
      "declared_type_total_report": 70,
      "declared_hint_pairs_total_report": 70,
      "assets_decoded_dims_report": 97,
      "assets_sniff_known_report": 70,
      "findings": 0,
      "advisories": 0,
      "rc": 0
    },
    "reused_assets": [
      { "asset": "media/reel-poster.webp", "pages": 36, "mime": "image/webp", "pairs": "none x36", "types": "none x36", "note": "Shared portfolio reel poster across 36 study/demo pages; consistent zero-split declaration." },
      { "asset": "media/videos/eval-monitor-studio-30s.webp", "pages": 3, "mime": "image/webp", "pairs": "none x3", "types": "none x3", "note": "Shared across 3 eval-monitor surfaces; zero conflict." },
      { "asset": "media/videos/otel-genai-trace-silent-zombie-30s.webp", "pages": 3, "mime": "image/webp", "pairs": "none x3", "types": "none x3", "note": "Shared across 3 OTel zombie-trace surfaces; zero conflict." },
      { "asset": "media/videos/adversarial-guardrail-rag-eval-30s.webp", "pages": 2, "mime": "image/webp", "pairs": "none x2", "types": "none x2", "note": "Shared across 2 RAG guardrail pages; zero conflict." },
      { "asset": "media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.webp", "pages": 2, "mime": "image/webp", "pairs": "none x2", "types": "none x2", "note": "Shared across 2 multimodal injection guardrail pages; zero conflict." },
      { "asset": "media/videos/eval-benchmark-reproducibility-30s.webp", "pages": 2, "mime": "image/webp", "pairs": "none x2", "types": "none x2", "note": "Shared across 2 reproducibility surfaces; zero conflict." },
      { "asset": "media/videos/jepa-world-model-latent-prediction-eval-30s.webp", "pages": 2, "mime": "image/webp", "pairs": "none x2", "types": "none x2", "note": "Shared across 2 JEPA world-model pages; zero conflict." },
      { "asset": "media/videos/rdna4-moe-speculative-inference-failover-30s.webp", "pages": 2, "mime": "image/webp", "pairs": "none x2", "types": "none x2", "note": "Shared across 2 RDNA4 MoE inference pages; zero conflict." },
      { "asset": "media/videos/zero-flicker-viseme-motion-graph-avatar-30s.webp", "pages": 2, "mime": "image/webp", "pairs": "none x2", "types": "none x2", "note": "Shared across 2 H3 viseme avatar pages; zero conflict." }
    ],
    "laws": [
      { "code": "E1", "name": "declared_type_mismatch", "kind": "error", "report_count": 0, "rule": "Page declares og:image:type whose normalized MIME differs from the local file's magic-byte signature (PNG/JPEG/WebP/GIF/SVG)." },
      { "code": "E2", "name": "shared_asset_hint_conflict", "kind": "error", "report_count": 0, "rule": "Two+ pages reference the same local asset with disagreeing og:image:width+height pairs or disagreeing og:image:type values." },
      { "code": "A1", "name": "shared_asset_hint_split", "kind": "advisory", "report_count": 0, "rule": "Asset reused by >=2 pages carries complete width+height hints on some pages but omits them on siblings." },
      { "code": "A2", "name": "shared_asset_type_split", "kind": "advisory", "report_count": 0, "rule": "Asset reused by >=2 pages declares og:image:type on some pages but omits it on siblings." }
    ],
    "synthetic_probes": [
      { "code": "E1", "name": "probe_png_declared_as_jpeg", "detail": "Synthetic contract probe: PNG magic bytes \\x89PNG declared as og:image:type=image/jpeg trips E1 declared_type_mismatch." },
      { "code": "E2", "name": "probe_shared_asset_dim_conflict", "detail": "Synthetic contract probe: Page A declares 1200x630 while Page B declares 1280x720 for the same file -> E2 rc=1." },
      { "code": "A1/A2", "name": "probe_partial_reel_poster_split", "detail": "Synthetic contract probe: Declaring hints on 1..35 of 36 media/reel-poster.webp pages raises A1/A2 split until all 36 align." },
      { "code": "PF-61", "name": "pf61_og_png_magic_parity", "detail": "Dogfooded on this page: dedicated 1200x630 PNG card with og:image:type=image/png matching magic bytes (0 E1/E2/A1/A2, W101 clean_strict, W343 M1-M4 clean)." }
    ]
  },
  "w340": {
    "live_meta": {
      "schema": "l3-portfolio/print-css-coverage/v1",
      "html_pages": 143,
      "css_files": 80,
      "css_with_print_rules": 79,
      "css_without_print_rules": 1,
      "pages_covered": 140,
      "pages_uncovered": 3,
      "pages_dead_routes": 0,
      "coverage_pct": 97.9,
      "findings": 3,
      "advisories": 101,
      "by_status": {
        "covered_sheet": 101,
        "covered_inline_and_sheet": 21,
        "covered_inline": 18,
        "uncovered": 3,
        "dead_routes_only": 0
      },
      "by_law": {
        "P1_page_print_uncovered": 3,
        "P2_print_source_dead": 0
      },
      "by_advisory": {
        "A1_orphan_print_sheet": 0,
        "A2_dead_media_sheet": 0,
        "A3_missing_sheet_link": 0,
        "A4_shared_sheet_only": 101
      }
    },
    "uncovered_pages": [
      { "page": "jepa-collapse-curve-demo.html", "law": "P1_page_print_uncovered", "detail": "Zero @media print rules in inline <style> or any reachable linked/imported stylesheet." },
      { "page": "judge-drift-rubric-tiebreak-explorer.html", "law": "P1_page_print_uncovered", "detail": "Zero @media print rules in inline <style> or any reachable linked/imported stylesheet." },
      { "page": "oss-tools/status.html", "law": "P1_page_print_uncovered", "detail": "Zero @media print rules in inline <style> or any reachable linked/imported stylesheet." }
    ],
    "top_sheets": [
      { "sheet": "style.css", "print_blocks": 35, "first_line": 244, "linked_by": 64, "imported_by": 0, "role": "Primary shared portfolio stylesheet (64-page print blast radius)." },
      { "sheet": "site-search.css", "print_blocks": 4, "first_line": 130, "linked_by": 58, "imported_by": 0, "role": "Global Cmd+K search overlay suppression in @media print (58 pages)." },
      { "sheet": "hook12.css", "print_blocks": 1, "first_line": 9, "linked_by": 13, "imported_by": 0, "role": "Shared 12s hook strip print rule across 13 walkthrough pages." },
      { "sheet": "landing.css", "print_blocks": 34, "first_line": 137, "linked_by": 4, "imported_by": 0, "role": "Landing/sprint white-paper print sheet across 4 flagship pages." },
      { "sheet": "meta-mcp-firewall-sim.css", "print_blocks": 6, "first_line": 11, "linked_by": 1, "imported_by": 0, "role": "Dedicated interactive simulator print sheet (6 blocks)." },
      { "sheet": "maf-gates.css", "print_blocks": 5, "first_line": 75, "linked_by": 1, "imported_by": 0, "role": "Dedicated multi-agent falsification gates print sheet (5 blocks)." },
      { "sheet": "playground.css", "print_blocks": 5, "first_line": 130, "linked_by": 1, "imported_by": 0, "role": "Dedicated playground hub print sheet (5 blocks)." },
      { "sheet": "72 dedicated lab & study sheets", "print_blocks": 288, "first_line": 0, "linked_by": 72, "imported_by": 0, "role": "Dedicated 1:1 lab stylesheets (1-4 @media print blocks each; 0 orphans)." },
      { "sheet": "hglt.css", "print_blocks": 0, "first_line": 0, "linked_by": 1, "imported_by": 0, "role": "Sole non-print CSS file (1 of 80 stylesheets); paired page covered elsewhere." }
    ],
    "laws": [
      { "code": "P1", "name": "page_print_uncovered", "kind": "error", "live_count": 3, "rule": "Page's reachable print scope (inline <style> + print-eligible linked sheets + local @import closure) has zero @media print rules." },
      { "code": "P2", "name": "print_source_dead", "kind": "error", "live_count": 0, "rule": "Page has @media print rules, but every source carrying them is routed away from print (e.g. media=\"screen\" or media=\"not print\")." },
      { "code": "A1", "name": "orphan_print_sheet", "kind": "advisory", "live_count": 0, "rule": "A *.css file under site/ contains @media print blocks that no page links and no reachable @import chain imports." },
      { "code": "A2", "name": "dead_media_sheet", "kind": "advisory", "live_count": 0, "rule": "Print-carrying sheet routed away from print via media attribute; recorded even when another source covers the page." },
      { "code": "A3", "name": "missing_sheet_link", "kind": "advisory", "live_count": 0, "rule": "Local <link rel=stylesheet> or @import href points to a missing file on disk." },
      { "code": "A4", "name": "shared_sheet_only", "kind": "advisory", "live_count": 101, "rule": "Page has no inline print rules and relies solely on linked/imported sheets (flags shared-sheet blast radius)." }
    ],
    "synthetic_probes": [
      { "code": "P2", "name": "probe_screen_only_print_sheet", "detail": "Synthetic contract probe: <link rel=\"stylesheet\" href=\"app.css\" media=\"screen\"> hides app.css @media print rules from paper -> P2 rc=1." },
      { "code": "A1", "name": "probe_orphan_print_css", "detail": "Synthetic contract probe: Unlinked legacy-print.css carrying @media print triggers A1 orphan_print_sheet." },
      { "code": "A3", "name": "probe_missing_stylesheet_href", "detail": "Synthetic contract probe: <link rel=\"stylesheet\" href=\"absent.css\"> discloses phantom coverage via A3." },
      { "code": "PF-61", "name": "pf61_whitepaper_print_brief", "detail": "Dogfooded on this page: dedicated print-eligible stylesheet with @page letter margin 0.45in + W170 white-paper contrast tokens (<=2-page brief)." }
    ]
  },
  "w341": {
    "report_meta": {
      "schema": "l3-portfolio/heading-id-anchors/v1",
      "report_file": "heading-anchor-audit.json",
      "pages_report": 141,
      "pages_live": 143,
      "headings_report": 1988,
      "headings_live": 2026,
      "explicit_ids_report": 115,
      "coverage_pct_report": 5.8,
      "pages_with_explicit_ids": 47,
      "errors": 0,
      "advisories_report": 1879,
      "a1_unaddressable_report": 1873,
      "a2_latent_collisions_report": 6,
      "a3_case_variant_report": 0,
      "rc": 0
    },
    "a2_collisions": [
      { "page": "audit-sample-deliverable.html", "anchor": "1-executive-defect-cost-scorecard", "count": 3, "tag": "h2", "lines": "196, 237, 275", "text": "1. Executive Defect & Cost Scorecard" },
      { "page": "audit-sample-deliverable.html", "anchor": "2-top-5-falsified-silent-failure-modes-offline-repro-harnesses", "count": 3, "tag": "h2", "lines": "196, 237, 275", "text": "2. Top-5 Falsified Silent Failure Modes & Offline Repro Harnesses" },
      { "page": "audit-sample-deliverable.html", "anchor": "3-before-after-p95-latency-token-waterfall", "count": 3, "tag": "h2", "lines": "217, 257, 293", "text": "3. Before / After P95 Latency & Token Waterfall" },
      { "page": "audit-sample-deliverable.html", "anchor": "4-three-copy-paste-ci-regression-gates", "count": 3, "tag": "h2", "lines": "217, 257, 293", "text": "4. Three Copy-Paste CI Regression Gates" },
      { "page": "index.html", "anchor": "unified-kv-vulkan-inference-swap-wedge-auto-recovery", "count": 2, "tag": "h3", "lines": "491, 996", "text": "Unified-KV Vulkan Inference & Swap-Wedge Auto-Recovery" },
      { "page": "viewport-hitbox-margin-card.html", "anchor": "viewport-hit-box-margin-card", "count": 2, "tag": "h1", "lines": "64, 80", "text": "Viewport hit-box margin card" }
    ],
    "top_heading_pages": [
      { "page": "index.html", "headings": 125, "explicit": 5, "derived": 120, "a2": 1 },
      { "page": "playground.html", "headings": 86, "explicit": 0, "derived": 86, "a2": 0 },
      { "page": "videos.html", "headings": 52, "explicit": 2, "derived": 50, "a2": 0 },
      { "page": "interview-mode.html", "headings": 42, "explicit": 0, "derived": 42, "a2": 0 },
      { "page": "audit-sample-deliverable.html", "headings": 38, "explicit": 0, "derived": 38, "a2": 4 },
      { "page": "proof-matrix.html", "headings": 30, "explicit": 0, "derived": 30, "a2": 0 },
      { "page": "oss-tools-hub.html", "headings": 29, "explicit": 8, "derived": 21, "a2": 0 },
      { "page": "audit.html", "headings": 23, "explicit": 0, "derived": 23, "a2": 0 },
      { "page": "eval-pipeline-production.html", "headings": 22, "explicit": 0, "derived": 22, "a2": 0 },
      { "page": "decoy-roster-identity-gate.html", "headings": 21, "explicit": 0, "derived": 21, "a2": 0 },
      { "page": "multi-agent-falsification-gates.html", "headings": 21, "explicit": 0, "derived": 21, "a2": 0 },
      { "page": "audit-sprint.html", "headings": 20, "explicit": 8, "derived": 12, "a2": 0 }
    ],
    "top_explicit_pages": [
      { "page": "audit-sprint.html", "headings": 20, "explicit": 8, "pct": 40.0 },
      { "page": "oss-tools-hub.html", "headings": 29, "explicit": 8, "pct": 27.6 },
      { "page": "release-gate-sim.html", "headings": 16, "explicit": 7, "pct": 43.8 },
      { "page": "eval-tier-cards.html", "headings": 7, "explicit": 6, "pct": 85.7 },
      { "page": "index.html", "headings": 125, "explicit": 5, "pct": 4.0 },
      { "page": "adversarial-guardrail-rag-eval.html", "headings": 5, "explicit": 4, "pct": 80.0 },
      { "page": "architecture.html", "headings": 13, "explicit": 4, "pct": 30.8 },
      { "page": "coding-rl-verifiable-rewards-eval.html", "headings": 5, "explicit": 4, "pct": 80.0 }
    ],
    "laws": [
      { "code": "E1", "name": "heading_anchor_duplicate", "kind": "error", "report_count": 0, "rule": "Two+ headings share one effective anchor and at least one carries an explicit id (authored-vs-authored or authored-vs-derived collision)." },
      { "code": "E2", "name": "malformed_heading_anchor", "kind": "error", "report_count": 0, "rule": "Explicit heading id is empty, contains whitespace/non-ASCII/URL-danger chars, or starts with a leading digit (#9lives)." },
      { "code": "A1", "name": "unaddressable_heading", "kind": "advisory", "report_count": 1873, "rule": "Heading has no explicit id; drives the per-page Deep Dive anchor coverage ratio (115/1,988 = 5.8%)." },
      { "code": "A2", "name": "latent_slug_collision", "kind": "advisory", "report_count": 6, "rule": "Two+ id-less headings slugify identically — harmless in raw HTML, breaks when TOC/Markdown/Deep-Dive generators run." },
      { "code": "A3", "name": "case_variant_anchor", "kind": "advisory", "report_count": 0, "rule": "Explicit id outside [a-z][a-z0-9_-]* (camelCase/uppercase) or case-fold collision that rots when slugifiers lowercase." }
    ],
    "synthetic_probes": [
      { "code": "E1", "name": "probe_authored_vs_derived_clash", "detail": "Synthetic contract probe: <h2 id=\"summary\"> plus an id-less <h2>Summary</h2> collide on effective anchor #summary -> E1 rc=1." },
      { "code": "E2", "name": "probe_leading_digit_anchor", "detail": "Synthetic contract probe: <h2 id=\"1-overview\"> fails bare CSS selector lookup without escaping -> E2 rc=1." },
      { "code": "A3", "name": "probe_camelcase_link_rot", "detail": "Synthetic contract probe: <h2 id=\"DeepDive\"> lowercases to #deepdive in Markdown/TOC exports -> A3 link-rot advisory." },
      { "code": "PF-61", "name": "pf61_100pct_explicit_anchors", "detail": "Dogfooded on this page: 100.0% of <h1>/<h2>/<h3> headings declare unique lowercase [a-z][a-z0-9_-]* ids (0 E1/E2/A1/A2/A3 even under --strict)." }
    ]
  }
};
