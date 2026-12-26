// table-wrap-grid-lazy-button-type-lab-data.js -- PF-60 / W125-2
// Zero-CDN deterministic telemetry snapshot from 6 read-only stdlib CLIs
// (W199 check_table_scroll_wrap, W339 check_table_grid_semantics_cli,
// W200 check_img_lazy_policy, W201 check_button_type_attr,
// W101 check_og_image_dims, W343 check_og_twitter_meta) plus committed
// W199/W200/W201 reports. Zero local filesystem paths, zero private IPs,
// zero block comments.
window.TABLE_WRAP_GRID_LAZY_BUTTON_TYPE_DATA = {
  "schema": "l3-portfolio/table-wrap-grid-lazy-button-type-lab-data/v1",
  "feature_id": "PF-60",
  "wave": "W125-2",
  "measured_on": "2026-12-25",
  "pii_paths": 0,
  "n_scripts_wired": 6,
  "n_reports_wired": 6,
  "scripts_lines_total": 2831,
  "scripts_bytes_total": 118400,
  "reports_lines_total": 1258,
  "reports_bytes_total": 54708,
  "coverage_baseline": {
    "inner_scripts_min_floor": 220,
    "inner_scripts_live_count": 221,
    "tools_min_floor": 259,
    "tools_live_count": 374,
    "outer_scripts_min_floor": 103,
    "outer_scripts_live_count": 135
  },
  "provenance": {
    "live_scans": "Committed reports W199-TABLE-SCROLL-WRAP-2026-12-25.{json,md}, W200-IMG-LAZY-POLICY-2026-12-25.{json,md}, and W201-BUTTON-TYPE-ATTR-2026-12-26.{json,md} paired with live offline read-only scans of check_table_grid_semantics_cli.py (W339), check_og_image_dims.py (W101), and check_og_twitter_meta.py (W343) on 2026-12-25 ($0.00 spend).",
    "synthetic_probes": "Zero-hit error laws (W199 W1/A2, W339 G1-G4/A1-A2, W200 E1/E2/A1/A3, W201 B2/A2/A3) and interactive rowspan/budget/remediation sweeps are explicitly tagged as synthetic contract probes."
  },
  "clis": [
    {
      "view": "table-scroll-wrap-lab",
      "dir": "scripts",
      "name": "check_table_scroll_wrap.py",
      "wave": "W199",
      "lines": 535,
      "bytes": 21109,
      "provenance": "COMMITTED REPORT (W199-TABLE-SCROLL-WRAP-2026-12-25.json: 139 files, 372 tables, 68 wide, 0 W1, 68 A1)",
      "role": "Walks site/ HTML files recursively, inspects linked stylesheets and inline styles for overflow-x:auto/scroll ancestors on wide tables (>=6 cols or >=640px), and audits keyboard tabindex focusability (A1) and table-level overflow anti-patterns (A2).",
      "cmd": "python3 scripts/check_table_scroll_wrap.py --root site --json"
    },
    {
      "view": "table-grid-semantics-lab",
      "dir": "scripts",
      "name": "check_table_grid_semantics_cli.py",
      "wave": "W339",
      "lines": 493,
      "bytes": 21815,
      "provenance": "LIVE SCAN (143 files, 390 tables, 211 data tables, 1,807 th, 5,357 td, 0 G1-G4, 178 advisories)",
      "role": "Builds the WHATWG 2D rowspan/colspan placement grid per table to enforce G1 th_no_data_cells, G2 span_invalid (1..50 / collision), G3 rowspan_overrun clamping, and G4 headers_cross_table while censusing A1-A4 advisories.",
      "cmd": "python3 scripts/check_table_grid_semantics_cli.py --root site"
    },
    {
      "view": "img-lazy-policy-lab",
      "dir": "scripts",
      "name": "check_img_lazy_policy.py",
      "wave": "W200",
      "lines": 532,
      "bytes": 23094,
      "provenance": "COMMITTED REPORT (W200-IMG-LAZY-POLICY-2026-12-25.json: 140 files, 109 imgs, 4 debt imgs, 138.6 KB, rc=0)",
      "role": "Resolves on-disk bytes of eager below-fold <img> assets (ordinal >= fold_imgs=3) against 200 KB page (E1) and 150 KB single-asset (E2) budgets while tracking unreserved boxes (A1), far-below-fold recovery (A2), and uncounted sources (A3).",
      "cmd": "python3 scripts/check_img_lazy_policy.py --root site --strict-advisories"
    },
    {
      "view": "img-lazy-policy-lab",
      "dir": "scripts",
      "name": "check_og_image_dims.py",
      "wave": "W101",
      "lines": 407,
      "bytes": 16918,
      "provenance": "LIVE GATE (PF-60 1200x630 PNG clean_strict, 0 G1-G9 findings, SFW token guard active)",
      "role": "Header-only stdlib binary dimension probe (PNG/JPEG/WebP/GIF/SVG) enforcing G1-G5 hard social-card laws and G6-G9 1200x630 hi-res / 1.91:1 aspect advisories.",
      "cmd": "python3 scripts/check_og_image_dims.py --page table-wrap-grid-lazy-button-type-lab.html --strict-advisories"
    },
    {
      "view": "img-lazy-policy-lab",
      "dir": "scripts",
      "name": "check_og_twitter_meta.py",
      "wave": "W343",
      "lines": 360,
      "bytes": 13607,
      "provenance": "LIVE GATE (site-wide Open Graph, Twitter Card & absolute canonical M1-M4 parity clean)",
      "role": "Verifies M1 og:title/description/image completeness, M2 valid twitter:card token, M3 resolvable card image, and M4 absolute <link rel=canonical> across every HTML document.",
      "cmd": "python3 scripts/check_og_twitter_meta.py --json"
    },
    {
      "view": "button-type-audit-lab",
      "dir": "scripts",
      "name": "check_button_type_attr.py",
      "wave": "W201",
      "lines": 504,
      "bytes": 21857,
      "provenance": "COMMITTED REPORT (W201-BUTTON-TYPE-ATTR-2026-12-26.json: 140 files, 2,623 buttons, 38 B1, 38 A1, rc=1)",
      "role": "Enforces explicit HTML <button type> against the WHATWG implicit-submit default (B1 missing/empty, B2 invalid token) and audits form association (A1 submit without form, A2 ghost form=, A3 duplicate type).",
      "cmd": "python3 scripts/check_button_type_attr.py --root site"
    }
  ],
  "reports": [
    { "name": "W199-TABLE-SCROLL-WRAP-2026-12-25.json", "lines": 429, "bytes": 15441, "wave": "W199" },
    { "name": "W199-TABLE-SCROLL-WRAP-2026-12-25.md", "lines": 77, "bytes": 11822, "wave": "W199" },
    { "name": "W200-IMG-LAZY-POLICY-2026-12-25.json", "lines": 37, "bytes": 697, "wave": "W200" },
    { "name": "W200-IMG-LAZY-POLICY-2026-12-25.md", "lines": 27, "bytes": 1105, "wave": "W200" },
    { "name": "W201-BUTTON-TYPE-ATTR-2026-12-26.json", "lines": 608, "bytes": 15877, "wave": "W201" },
    { "name": "W201-BUTTON-TYPE-ATTR-2026-12-26.md", "lines": 80, "bytes": 9766, "wave": "W201" }
  ],
  "w199": {
    "report_meta": {
      "schema": "l3-portfolio/table-scroll-wrap/v1",
      "report_file": "W199-TABLE-SCROLL-WRAP-2026-12-25.json",
      "files_scanned_report": 139,
      "files_scanned_live": 142,
      "tables_total_report": 372,
      "tables_total_live": 390,
      "tables_wide": 68,
      "tables_wrapped": 68,
      "tables_exempt_presentation": 0,
      "w1_errors": 0,
      "a1_advisories": 68,
      "a2_advisories": 0,
      "unique_pages_a1": 33,
      "unique_wrapper_classes": 19,
      "min_cols_default": 6,
      "min_width_px_default": 640
    },
    "min_cols_sweep": [
      { "min_cols": 4, "wide": 297, "wrapped": 246, "w1": 51, "a1": 245, "focusable": 1 },
      { "min_cols": 5, "wide": 210, "wrapped": 201, "w1": 9, "a1": 200, "focusable": 1 },
      { "min_cols": 6, "wide": 68, "wrapped": 68, "w1": 0, "a1": 68, "focusable": 0 },
      { "min_cols": 7, "wide": 17, "wrapped": 17, "w1": 0, "a1": 17, "focusable": 0 },
      { "min_cols": 8, "wide": 8, "wrapped": 8, "w1": 0, "a1": 8, "focusable": 0 },
      { "min_cols": 9, "wide": 4, "wrapped": 4, "w1": 0, "a1": 4, "focusable": 0 },
      { "min_cols": 10, "wide": 4, "wrapped": 4, "w1": 0, "a1": 4, "focusable": 0 }
    ],
    "wrapper_classes": [
      { "cls": "tw", "count": 23, "pages": 14, "note": "Shared case-study scroll wrapper across 14 study and tool pages." },
      { "cls": "cps-table-scroll", "count": 5, "pages": 1, "note": "calibration-pareto-safety-eval-lab.html (5 wide tables)." },
      { "cls": "jsr-table-scroll", "count": 5, "pages": 1, "note": "jsonld-sitemap-readability-lab.html (5 wide tables)." },
      { "cls": "bro-table-scroll", "count": 4, "pages": 1, "note": "benchmark-repro-oss-lab.html (4 wide tables)." },
      { "cls": "csa-table-wrap", "count": 4, "pages": 1, "note": "casestudy-jsonld-atom-syndication-lab.html (4 wide tables)." },
      { "cls": "ccp-table-scroll", "count": 4, "pages": 1, "note": "cwv-csp-print-hygiene-lab.html (4 wide tables)." },
      { "cls": "pvi-table-scroll", "count": 4, "pages": 1, "note": "print-viewport-iframe-nav-a11y-lab.html (4 wide tables)." },
      { "cls": "rsf-table-scroll", "count": 4, "pages": 1, "note": "responsive-srcset-fieldset-lab.html (4 wide tables)." },
      { "cls": "spz-table-scroll", "count": 3, "pages": 1, "note": "svg-picture-zindex-a11y-lab.html (3 wide tables)." },
      { "cls": "est-table-scroll", "count": 2, "pages": 1, "note": "eval-schema-transcript-lab.html (2 wide tables)." },
      { "cls": "rifpm-wrap", "count": 2, "pages": 2, "note": "oss-tools-hub.html + rag-fuzz-payload-matrix-explorer.html." },
      { "cls": "other-singletons (8)", "count": 8, "pages": 8, "note": "cck-table-scroll, csr-table-scroll, oc-wrap, table-scroll, jss-table-scroll, mfb-table-scroll, mca-table-scroll, table-wrap." }
    ],
    "top_pages": [
      { "page": "calibration-pareto-safety-eval-lab.html", "a1": 5, "cls": "cps-table-scroll", "lines": "166, 266, 286, 367, 471" },
      { "page": "jsonld-sitemap-readability-lab.html", "a1": 5, "cls": "jsr-table-scroll", "lines": "167, 187, 269, 368, 388" },
      { "page": "benchmark-repro-oss-lab.html", "a1": 4, "cls": "bro-table-scroll", "lines": "166, 247, 330, 415" },
      { "page": "casestudy-jsonld-atom-syndication-lab.html", "a1": 4, "cls": "csa-table-wrap", "lines": "169, 252, 336, 420" },
      { "page": "cwv-csp-print-hygiene-lab.html", "a1": 4, "cls": "ccp-table-scroll", "lines": "166, 266, 364, 465" },
      { "page": "live-3toad-moe-kv-slo.html", "a1": 4, "cls": "tw", "lines": "107, 123, 144, 154" },
      { "page": "print-viewport-iframe-nav-a11y-lab.html", "a1": 4, "cls": "pvi-table-scroll", "lines": "166, 266, 365, 467" },
      { "page": "responsive-srcset-fieldset-lab.html", "a1": 4, "cls": "rsf-table-scroll", "lines": "166, 247, 328, 431" },
      { "page": "decoy-roster-identity-gate.html", "a1": 3, "cls": "tw", "lines": "172 (x3)" },
      { "page": "eval-pipeline-production.html", "a1": 3, "cls": "tw", "lines": "165, 292 (x2)" },
      { "page": "svg-picture-zindex-a11y-lab.html", "a1": 3, "cls": "spz-table-scroll", "lines": "167, 187, 267" },
      { "page": "eval-schema-transcript-lab.html", "a1": 2, "cls": "est-table-scroll", "lines": "167, 269" },
      { "page": "judge-prompt-variant-matrix.html", "a1": 2, "cls": "tw", "lines": "171 (x2)" },
      { "page": "tradeoff-calculator.html", "a1": 2, "cls": "tw", "lines": "145, 185" },
      { "page": "index.html", "a1": 1, "cls": "oc-wrap", "lines": "1306" },
      { "page": "jepa-vs-llm-eval-translation-matrix.html", "a1": 1, "cls": "table-scroll", "lines": "1113" },
      { "page": "oss-tools-hub.html", "a1": 1, "cls": "rifpm-wrap", "lines": "1660" },
      { "page": "oss-tools/status.html", "a1": 1, "cls": "table-wrap", "lines": "48" },
      { "page": "audit.html", "a1": 1, "cls": "tw", "lines": "457" },
      { "page": "14 other single-table pages", "a1": 14, "cls": "tw / lab-scroll", "lines": "1 wide table each (total 68 A1)" }
    ],
    "synthetic_probes": [
      { "law": "W1", "name": "unwrapped_wide_table", "severity": "error (rc=1)", "metric": "cols>=6 or px>=640", "detail": "Synthetic contract probe: wide <table> without any CSS overflow-x:auto/scroll ancestor crushes mobile cells or causes horizontal overflow." },
      { "law": "A2", "name": "overflow_declared_on_table", "severity": "advisory", "metric": "overflow on <table>", "detail": "Synthetic contract probe: putting overflow-x:auto directly on <table> scrolls <caption> out of view and never waives W1." },
      { "law": "PF-60", "name": "twg-table-wrap tabindex=0", "severity": "pass (dogfood)", "metric": "0 W1 / 0 A1 / 0 A2", "detail": "Dogfooded on this page: every accessible table twin sits inside <div class=\"twg-table-wrap\" tabindex=\"0\"> for keyboard scrolling (WCAG 2.1.1)." }
    ]
  },
  "w339": {
    "live_meta": {
      "schema": "l3-portfolio/table-grid-semantics/v1",
      "html_files": 143,
      "tables": 390,
      "data_tables": 211,
      "th_cells": 1807,
      "td_cells": 5357,
      "findings": 0,
      "advisories": 178,
      "a3_all_header_table": 168,
      "a4_th_binds_only_headers": 10,
      "a1_presentational_exempt": 0,
      "a2_span_census": 0,
      "clean": true
    },
    "laws": [
      { "code": "G1", "name": "th_no_data_cells", "kind": "error", "live_count": 0, "rule": "A <th> whose explicit or implicit WHATWG scope range is completely empty (axe th-has-data-cells, WCAG 1.3.1)." },
      { "code": "G2", "name": "span_invalid", "kind": "error", "live_count": 0, "rule": "colspan=/rowspan= outside 1..50 (0, negative, non-numeric, >50) or overlapping an already-occupied grid cell." },
      { "code": "G3", "name": "rowspan_overrun", "kind": "error", "live_count": 0, "rule": "rowspan extends past the table's final row (r + rs > nrows), silently clamped by browsers." },
      { "code": "G4", "name": "headers_cross_table", "kind": "error", "live_count": 0, "rule": "headers= token resolves to a <th id=...> belonging to a different <table> (binds nothing in AT)." },
      { "code": "A1", "name": "presentational_exempt", "kind": "advisory", "live_count": 0, "rule": "role=presentation/none waives G1 binding only; G2-G4 markup integrity laws remain active." },
      { "code": "A2", "name": "span_census", "kind": "advisory", "live_count": 0, "rule": "Counts spanned cells per table (currently 0 across live site/ until spanned headers are authored)." },
      { "code": "A3", "name": "all_header_table", "kind": "advisory", "live_count": 168, "rule": "Data-less static table (only <th> in raw HTML before JS hydration); G1 skipped and reconciled." },
      { "code": "A4", "name": "th_binds_only_headers", "kind": "advisory", "live_count": 10, "rule": "W3C H63 corner <th> whose column holds only row-label <th> cells and 0 <td> cells." }
    ],
    "a4_live_hits": [
      { "page": "agent-index.html", "table": 0, "line": 289, "detail": "th scope=implicit heads 3 th labels and 0 td cells (H63 simple-table pattern)." },
      { "page": "index.html", "table": 6, "line": 1312, "detail": "th scope=col heads 5 th labels and 0 td cells (H63 simple-table pattern)." },
      { "page": "kappa-calculator.html", "table": 0, "line": 116, "detail": "th scope=col heads 2 th labels and 0 td cells (H63 simple-table pattern)." },
      { "page": "oss-tools-hub.html", "table": 0, "line": 230, "detail": "th scope=col heads 8 th labels and 0 td cells (H63 simple-table pattern)." },
      { "page": "oss-tools-hub.html", "table": 8, "line": 1661, "detail": "th scope=implicit heads 7 th labels and 0 td cells (H63 simple-table pattern)." },
      { "page": "oss-tools/rag-injection-fuzz/rag-attack-matrix.html", "table": 0, "line": 43, "detail": "2 corner th scope=implicit headers each head 8 th labels and 0 td cells." },
      { "page": "rag-fuzz-payload-matrix-explorer.html", "table": 0, "line": 79, "detail": "th scope=implicit heads 7 th labels and 0 td cells (H63 simple-table pattern)." },
      { "page": "viewport-hitbox-margin-card.html", "table": 0, "line": 118, "detail": "th scope=col heads 9 th labels and 0 td cells (H63 simple-table pattern)." },
      { "page": "viewport-hitbox-margin-card.html", "table": 1, "line": 139, "detail": "th scope=col heads 6 th labels and 0 td cells (H63 simple-table pattern)." }
    ],
    "top_th_pages": [
      { "page": "jsonld-sitemap-readability-lab.html", "tables": 11, "th": 53, "td": 93 },
      { "page": "calibration-pareto-safety-eval-lab.html", "tables": 10, "th": 51, "td": 90 },
      { "page": "svg-picture-zindex-a11y-lab.html", "tables": 10, "th": 49, "td": 72 },
      { "page": "eval-schema-transcript-lab.html", "tables": 10, "th": 48, "td": 93 },
      { "page": "print-viewport-iframe-nav-a11y-lab.html", "tables": 10, "th": 48, "td": 84 },
      { "page": "cwv-csp-print-hygiene-lab.html", "tables": 10, "th": 46, "td": 90 },
      { "page": "index.html", "tables": 8, "th": 44, "td": 286 },
      { "page": "eval-pipeline-production.html", "tables": 9, "th": 43, "td": 212 },
      { "page": "judge-prompt-variant-matrix.html", "tables": 9, "th": 43, "td": 164 },
      { "page": "oss-tools-hub.html", "tables": 9, "th": 42, "td": 150 }
    ],
    "synthetic_probes": [
      { "code": "G1", "name": "probe_rowspan_shift_dead_th", "detail": "Synthetic contract probe: rowspan=3 in col 0 shifts row 1-2 cells right, leaving an extra trailing <th scope=col> with 0 cells below it." },
      { "code": "G2", "name": "probe_colspan_zero_clamp", "detail": "Synthetic contract probe: colspan=\"0\" or rowspan=\"99\" triggers WHATWG clamping (0 -> 1, >50 -> 50) and loses author merge." },
      { "code": "G3", "name": "probe_rowspan_overrun", "detail": "Synthetic contract probe: rowspan=\"5\" starting at row 2 of a 4-row table overruns (1+5 > 4) and is clamped to row 4." },
      { "code": "G4", "name": "probe_cross_table_headers", "detail": "Synthetic contract probe: <td headers=\"t1-h1\"> inside table #2 resolves to a <th> in table #1 and binds nothing in AT." }
    ]
  },
  "w200": {
    "report_meta": {
      "schema": "l3-portfolio/img-lazy-policy/v1",
      "report_file": "W200-IMG-LAZY-POLICY-2026-12-25.json",
      "files_scanned_report": 140,
      "files_scanned_live": 142,
      "imgs_total": 109,
      "pages_with_imgs": 15,
      "fold_imgs": 3,
      "max_eager_kb_default": 200.0,
      "max_single_eager_kb_default": 150.0,
      "eager_debt_imgs": 4,
      "eager_debt_bytes": 141972,
      "eager_debt_kb": 138.6,
      "errors": 0,
      "advisories": 2,
      "a2_far_below_fold": 2,
      "sfw_refused_pages": 0,
      "rc": 0
    },
    "videos_imgs": [
      { "ordinal": 0, "line": 83, "src": "media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.webp", "bytes": 72326, "kb": 70.6, "zone": "above-fold", "eager": true, "box_ok": true, "law": "hero-exempt" },
      { "ordinal": 1, "line": 83, "src": "media/reel-poster.webp", "bytes": 32734, "kb": 32.0, "zone": "above-fold", "eager": true, "box_ok": true, "law": "hero-exempt" },
      { "ordinal": 2, "line": 83, "src": "media/videos/adversarial-guardrail-rag-eval-30s.webp", "bytes": 43446, "kb": 42.4, "zone": "above-fold", "eager": true, "box_ok": true, "law": "hero-exempt" },
      { "ordinal": 3, "line": 83, "src": "media/videos/coding-rl-verifiable-rewards-eval-30s.webp", "bytes": 43970, "kb": 42.9, "zone": "below-fold", "eager": true, "box_ok": true, "law": "debt-counted" },
      { "ordinal": 4, "line": 83, "src": "media/videos/cs16-cua-grounding-30s.webp", "bytes": 35202, "kb": 34.4, "zone": "below-fold", "eager": true, "box_ok": true, "law": "debt-counted" },
      { "ordinal": 5, "line": 83, "src": "media/videos/hero-project-overview-30s.webp", "bytes": 31400, "kb": 30.7, "zone": "far-below-fold", "eager": true, "box_ok": true, "law": "A2" },
      { "ordinal": 47, "line": 129, "src": "media/videos/hero-project-overview-30s.webp", "bytes": 31400, "kb": 30.7, "zone": "far-below-fold", "eager": true, "box_ok": true, "law": "A2" }
    ],
    "img_pages": [
      { "page": "videos.html", "imgs": 48, "lazy": 41, "debt_imgs": 4, "debt_bytes": 141972 },
      { "page": "h3-social-gallery.html", "imgs": 13, "lazy": 13, "debt_imgs": 0, "debt_bytes": 0 },
      { "page": "index.html", "imgs": 13, "lazy": 11, "debt_imgs": 0, "debt_bytes": 0 },
      { "page": "architecture-map.html", "imgs": 9, "lazy": 9, "debt_imgs": 0, "debt_bytes": 0 },
      { "page": "jepa-vs-llm-eval-translation-matrix.html", "imgs": 6, "lazy": 2, "debt_imgs": 0, "debt_bytes": 0 },
      { "page": "live-3toad-moe-kv-slo.html", "imgs": 4, "lazy": 4, "debt_imgs": 0, "debt_bytes": 0 },
      { "page": "otel-genai-trace-silent-zombie.html", "imgs": 3, "lazy": 2, "debt_imgs": 0, "debt_bytes": 0 },
      { "page": "test-time-compute-memory-eval.html", "imgs": 3, "lazy": 3, "debt_imgs": 0, "debt_bytes": 0 },
      { "page": "coding-rl-verifiable-rewards-eval.html", "imgs": 2, "lazy": 2, "debt_imgs": 0, "debt_bytes": 0 },
      { "page": "jepa-world-model-latent-prediction-eval.html", "imgs": 2, "lazy": 2, "debt_imgs": 0, "debt_bytes": 0 },
      { "page": "test-time-compute-verifier-eval.html", "imgs": 2, "lazy": 2, "debt_imgs": 0, "debt_bytes": 0 },
      { "page": "adversarial-guardrail-rag-eval.html", "imgs": 1, "lazy": 0, "debt_imgs": 0, "debt_bytes": 0 },
      { "page": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html", "imgs": 1, "lazy": 1, "debt_imgs": 0, "debt_bytes": 0 },
      { "page": "citation-entailment-pareto.html", "imgs": 1, "lazy": 1, "debt_imgs": 0, "debt_bytes": 0 },
      { "page": "pass-at-k-confidence-bands.html", "imgs": 1, "lazy": 1, "debt_imgs": 0, "debt_bytes": 0 }
    ],
    "synthetic_probes": [
      { "law": "E1", "name": "eager_below_fold_byte_debt", "detail": "Synthetic contract probe: summed below-fold eager image bytes > --max-eager-kb (default 200 KB) fails rc=1; slide budget to <=130 KB to see videos.html breach E1." },
      { "law": "E2", "name": "fat_eager_below_fold_asset", "detail": "Synthetic contract probe: single below-fold eager asset > 150 KB (e.g. uncompressed 240 KB PNG gallery card) starves critical path." },
      { "law": "A1", "name": "debt_image_box_unreserved", "detail": "Synthetic contract probe: eager below-fold image missing width/height costs bytes now AND triggers CLS shift on paint." },
      { "law": "A3", "name": "uncounted_below_fold_asset", "detail": "Synthetic contract probe: missing local file or remote URL cannot be byte-sized and raises A3 so budget gaps never hide." }
    ]
  },
  "w201": {
    "report_meta": {
      "schema": "l3-portfolio/button-type/v1",
      "report_file": "W201-BUTTON-TYPE-ATTR-2026-12-26.json",
      "files_scanned_report": 140,
      "files_scanned_live": 142,
      "buttons_total_report": 2623,
      "buttons_total_live": 2684,
      "buttons_in_form": 2,
      "buttons_exempt": 0,
      "nested_forms_ignored": 0,
      "pages_with_buttons_report": 126,
      "pages_with_buttons_live": 128,
      "affected_pages": 29,
      "b1_errors": 38,
      "b2_errors": 0,
      "a1_advisories": 38,
      "a2_advisories": 0,
      "a3_advisories": 0,
      "rc": 1
    },
    "laws": [
      { "code": "B1", "name": "implicit_submit_type", "kind": "error", "live_count": 38, "rule": "Missing or empty <button type> defaults to submit per WHATWG spec; silently arms if moved inside a <form>." },
      { "code": "B2", "name": "invalid_type_token", "kind": "error", "live_count": 0, "rule": "Present type outside {button, submit, reset} (e.g. sumbit/btn) silently falls back to submit." },
      { "code": "A1", "name": "submit_semantics_without_form", "kind": "advisory", "live_count": 38, "rule": "Computed submit button with no form owner (dead semantics on a JS-driven control; declare type=\"button\")." },
      { "code": "A2", "name": "ghost_form_reference", "kind": "advisory", "live_count": 0, "rule": "form=\"ID\" attribute empty or matches no <form id=...> in the document." },
      { "code": "A3", "name": "duplicate_type_attribute", "kind": "advisory", "live_count": 0, "rule": "Multiple type attributes on one <button>; HTML keeps the first and discards subsequent tokens." }
    ],
    "pages_ranked": [
      { "page": "phd-grant-eval-crosswalk.html", "b1": 6, "a1": 6, "buttons": 6, "in_form": 0, "lines": "188-193", "tier": "multi" },
      { "page": "jepa-vs-llm-eval-translation-matrix.html", "b1": 5, "a1": 5, "buttons": 17, "in_form": 0, "lines": "859, 864, 869, 874, 879", "tier": "multi" },
      { "page": "playground.html", "b1": 1, "a1": 1, "buttons": 62, "in_form": 0, "lines": "8", "tier": "single" },
      { "page": "proof-matrix.html", "b1": 1, "a1": 1, "buttons": 31, "in_form": 0, "lines": "12", "tier": "single" },
      { "page": "interview-mode.html", "b1": 1, "a1": 1, "buttons": 28, "in_form": 0, "lines": "7", "tier": "single" },
      { "page": "architecture.html", "b1": 1, "a1": 1, "buttons": 25, "in_form": 0, "lines": "7", "tier": "single" },
      { "page": "audit.html", "b1": 1, "a1": 1, "buttons": 7, "in_form": 0, "lines": "216", "tier": "single" },
      { "page": "agent-index.html", "b1": 1, "a1": 1, "buttons": 1, "in_form": 0, "lines": "259", "tier": "single" },
      { "page": "coordinate-ruler-perceptual-gate.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "76", "tier": "single" },
      { "page": "decoy-roster-identity-gate.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "58", "tier": "single" },
      { "page": "eval-benchmark-reproducibility.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "63", "tier": "single" },
      { "page": "eval-pipeline-production.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "63", "tier": "single" },
      { "page": "eval-reproduction-guide.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "58", "tier": "single" },
      { "page": "golden-set-construction.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "58", "tier": "single" },
      { "page": "judge-inter-run-consistency.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "59", "tier": "single" },
      { "page": "judge-prompt-variant-comparison.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "58", "tier": "single" },
      { "page": "judge-prompt-variant-matrix.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "58", "tier": "single" },
      { "page": "lora-eval-on-domain-corpus.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "63", "tier": "single" },
      { "page": "memory-split-brain-and-fact-drift-gate.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "58", "tier": "single" },
      { "page": "meta-mcp-tool-discovery-firewall.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "65", "tier": "single" },
      { "page": "multi-agent-falsification-gates.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "64", "tier": "single" },
      { "page": "multi-provider-quota-routing.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "58", "tier": "single" },
      { "page": "multimodal-judge-comparison.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "58", "tier": "single" },
      { "page": "multimodal-reference-purity-and-node-parity-gate.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "58", "tier": "single" },
      { "page": "multimodal-temporal-qa-calibration.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "58", "tier": "single" },
      { "page": "safety-eval-pipeline.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "63", "tier": "single" },
      { "page": "silent-gateway-quota-rot-and-canary-failover.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "58", "tier": "single" },
      { "page": "test-suite-production-ledger-pollution-gate.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "58", "tier": "single" },
      { "page": "vlm-computer-use-grounding.html", "b1": 1, "a1": 1, "buttons": 2, "in_form": 0, "lines": "58", "tier": "single" }
    ],
    "synthetic_probes": [
      { "code": "B1-form", "name": "probe_untyped_in_form", "detail": "Synthetic contract probe: <form><button>Cancel</button></form> silently submits the form on Enter key (reactstrap #382 / click-ui #1092)." },
      { "code": "B2", "name": "probe_invalid_type_typo", "detail": "Synthetic contract probe: <button type=\"sumbit\"> falls back to submit; browser ignores the typo token." },
      { "code": "A2", "name": "probe_ghost_form_attr", "detail": "Synthetic contract probe: <button form=\"missing-id\"> fails ID lookup; WHATWG treats form= as unspecified." },
      { "code": "A3", "name": "probe_duplicate_type_attr", "detail": "Synthetic contract probe: <button type=\"button\" type=\"submit\"> retains the first token and flags dead duplicate markup." }
    ]
  }
};
