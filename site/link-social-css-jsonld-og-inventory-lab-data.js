// Static zero-CDN data bundle for site/link-social-css-jsonld-og-inventory-lab.html (PF-55 / W115-2).
// Live disk counts, 9 scripts/ CLI line/byte totals, W185 OG inventory report metadata, and live site-audit
// censuses measured 2026-12-25. Failure-law rows with 0 live hits (W325 B1-B3/E1-E3/A3/A5, W326 E1-E3/A1-A4,
// W327 E1-E3/A1-A2) and overhaul simulation items are explicitly tagged as synthetic contract probes.
window.LINK_SOCIAL_CSS_JSONLD_OG_DATA = {
  "schema": "l3-portfolio/link-social-css-jsonld-og-inventory-lab-data/v1",
  "feature_id": "PF-55",
  "wave": "W115-2",
  "measured_date": "2026-12-25",
  "pii_paths": 0,
  "n_scripts_wired": 9,
  "n_reports_wired": 2,
  "scripts_lines_total": 4380,
  "scripts_bytes_total": 188772,
  "reports_bytes_total": 101661,
  "coverage_baseline": {
    "inner_scripts_min_floor": 201,
    "inner_scripts_live_count": 205,
    "inner_scripts_coverage_pct": 100.0,
    "tools_min_floor": 256,
    "tools_live_count": 372,
    "outer_scripts_min_floor": 100,
    "outer_scripts_live_count": 205,
    "reports_json_min_floor": 138,
    "reports_json_live_count": 140,
    "site_html_baseline_pre_pf55": 138,
    "site_css_baseline_pre_pf55": 74
  },
  "provenance": {
    "live_site": "Live disk and site scans measured 2026-12-25 over the pre-PF-55 138-page / 74-CSS site baseline (>= 201 inner scripts/ CLIs [live 205 = 100% baseline], >= 256 tools/ CLIs [live 372]): W325 internal_link_anchor_integrity_cli (3,730 true refs vs 3,747 regex [17 A1 phantom], 4,137 true IDs vs 4,147 regex [9 A2 phantom], 312 ok #frags, 8 live B4 dir_index_missing on architecture-map.html:280, 2 live A4 data-cs-source outside served root), W264 canonical_url_audit_cli (137/138 canonicals, 0 K4 collisions, 1 K1 on owner-gated site/page.html), W255 docs_link_heading_audit (41 MD files: 8 docs + 33 case-studies, 1,153 file-relative links, 523 headings, 0 L1-L3/A1), W326 social_card_declaration_integrity_cli (130 sitemap-public / 8 non-public, 58 judged declared pairs, 0 E1-E3 errors, 0 A1-A4 advisories, 0 phantom social tags), W185 reports/W185-OG-IMAGE-DIMENSION-INVENTORY.{json,md} (136 instances, 91 unique assets, 64 PNG 1200x630 matched, 71 WebP 1280x720 + 1 WebP 1280x704, 0 lies, max 334,951 B), W327 css_second_tier_weight_cli (138 pages, 262 sheets walked, max depth 1, 0 second-tier bytes, 0 E1-E3/A1-A2), W328 jsonld_summary_table_cli (137 HTML pages, 125 with nodes, 140 blocks, 0 unparseable, 645 typed nodes [181 declared / 464 embedded], 26 types: 10 contract + 16 census), check_og_image_dims (138 pages, 137 tags, 92 assets, 1 G1 on site/page.html), and check_og_twitter_meta (138 pages, 1 skipped fragment, 0 findings, 33 fallback advisories).",
    "synthetic_probes": "Every zero-hit failure law (W325 B1-B3/E1-E3/A3/A5, W326 E1-E3/A1-A4, W264 K2-K7, W255 L1-L3/A1, and W327 E1-E3/A1-A2) plus the 6 CSS second-tier overhaul candidate probes in View 03 are explicitly labeled as deterministic synthetic contract probes modeling what each gate blocks when regressions land."
  },
  "clis": [
    {
      "name": "internal_link_anchor_integrity_cli.py",
      "dir": "scripts",
      "wave": "W325",
      "view": "link-anchor-canonical-docs-lab",
      "lines": 743,
      "bytes": 32487,
      "provenance": "Live site scan (138p: 3,730 true vs 3,747 regex refs, 8 B4, 28 adv)",
      "role": "HTMLParser start-tag link/anchor authenticity auditor separating real refs/IDs from <script>/comment phantoms (B1-B4/E1-E3 errors, A1-A5 advisories).",
      "cmd": "python3 scripts/internal_link_anchor_integrity_cli.py --root site --json"
    },
    {
      "name": "canonical_url_audit_cli.py",
      "dir": "scripts",
      "wave": "W264",
      "view": "link-anchor-canonical-docs-lab",
      "lines": 417,
      "bytes": 17674,
      "provenance": "Live site scan (137/138 canonicals, 0 K4 collisions, 1 K1 page.html)",
      "role": "Cross-page rel=canonical integrity auditor enforcing absolute HTTPS (K2), single tag (K3), zero cross-page collisions (K4), and target existence (K6).",
      "cmd": "python3 scripts/canonical_url_audit_cli.py --root site --json"
    },
    {
      "name": "docs_link_heading_audit.py",
      "dir": "scripts",
      "wave": "W255",
      "view": "link-anchor-canonical-docs-lab",
      "lines": 255,
      "bytes": 10021,
      "provenance": "Live docs+case-studies scan (41 MD, 1,153 links, 523 headings, 0 err)",
      "role": "Fence-safe Markdown relative-link (L1/L2) and ATX heading-jump (L3/A1) auditor across docs/ and case-studies/.",
      "cmd": "python3 scripts/docs_link_heading_audit.py --json"
    },
    {
      "name": "social_card_declaration_integrity_cli.py",
      "dir": "scripts",
      "wave": "W326",
      "view": "social-card-og-inventory-lab",
      "lines": 675,
      "bytes": 29191,
      "provenance": "Live site scan (130 public, 58 pairs judged, 0 E1-E3 / 0 A1-A4)",
      "role": "Declaration-truth social card auditor comparing og:image:width/height hints against decoded header pixels (E1), dangling hints (E2), placeholders (E3), and A1-A4.",
      "cmd": "python3 scripts/social_card_declaration_integrity_cli.py --root site --strict --json"
    },
    {
      "name": "og_image_dimension_report_cli.py",
      "dir": "scripts",
      "wave": "W185",
      "view": "social-card-og-inventory-lab",
      "lines": 389,
      "bytes": 17429,
      "provenance": "Live W185 report (136 instances / 91 assets / 0 lies / 70,711B JSON)",
      "role": "Deterministic SFW og:image cross-page inventory generator joining declared hints against W405 header-decoded pixels, aspect ratio, and file bytes.",
      "cmd": "python3 scripts/og_image_dimension_report_cli.py --root site --quiet"
    },
    {
      "name": "check_og_image_dims.py",
      "dir": "scripts",
      "wave": "W405",
      "view": "social-card-og-inventory-lab",
      "lines": 407,
      "bytes": 16918,
      "provenance": "Live site scan (138p, 137 tags, 92 assets, 1 G1 page.html)",
      "role": "Strict SFW binary-header dimension probe (PNG IHDR, JPEG SOF, GIF, WebP, SVG) enforcing G1-G9 Facebook/X hi-res and aspect floors.",
      "cmd": "python3 scripts/check_og_image_dims.py --page link-social-css-jsonld-og-inventory-lab.html"
    },
    {
      "name": "check_og_twitter_meta.py",
      "dir": "scripts",
      "wave": "W343",
      "view": "social-card-og-inventory-lab",
      "lines": 360,
      "bytes": 13607,
      "provenance": "Live site scan (138p, 1 skipped fragment, 0 findings, 33 fallbacks)",
      "role": "Open Graph, Twitter card, and absolute canonical completeness gate (M1-M4) with explicit fallback advisory counts.",
      "cmd": "python3 scripts/check_og_twitter_meta.py"
    },
    {
      "name": "css_second_tier_weight_cli.py",
      "dir": "scripts",
      "wave": "W327",
      "view": "css-tier2-weight-budget-lab",
      "lines": 590,
      "bytes": 27380,
      "provenance": "Live site scan (138p, 262 sheets walked, 0 B tier-2, 0 findings)",
      "role": "CSS second-tier @import and url() byte-budget and critical-chain auditor catching hidden bytes >250 KiB (E1), deep chains >4 (E2), cycles (E3), 404s (A1), and late @import (A2).",
      "cmd": "python3 scripts/css_second_tier_weight_cli.py --root site --strict --json"
    },
    {
      "name": "jsonld_summary_table_cli.py",
      "dir": "scripts",
      "wave": "W328",
      "view": "jsonld-two-tier-readiness-lab",
      "lines": 544,
      "bytes": 24065,
      "provenance": "Live site scan (137p, 140 blocks, 645 nodes, 26 types, 324 rows)",
      "role": "Two-tier Google Search Central JSON-LD readiness aggregator scoring required and recommended property fill per (page x @type) and (site x @type).",
      "cmd": "python3 scripts/jsonld_summary_table_cli.py --root site --json"
    }
  ],
  "reports": [
    {
      "name": "W185-OG-IMAGE-DIMENSION-INVENTORY.json",
      "dir": "reports",
      "lines": 2537,
      "bytes": 70711,
      "schema": "l3-portfolio/og-image-dimension-report/v1",
      "summary": "136 instances / 91 unique assets / 64 PNG 1200x630 matched / 0 lies / max 334,951 B"
    },
    {
      "name": "W185-OG-IMAGE-DIMENSION-INVENTORY.md",
      "dir": "reports",
      "lines": 278,
      "bytes": 30950,
      "schema": "Markdown inventory twin",
      "summary": "Regenerable per-page + unique-asset dimension matrix with zero law duplication"
    }
  ],
  "link_canonical_docs": {
    "w325_census": {
      "pages": 138,
      "true_refs": 3730,
      "regex_collector_refs": 3747,
      "phantom_refs": 17,
      "true_ids": 4137,
      "regex_collector_ids": 4147,
      "phantom_ids": 9,
      "ok_fragment": 312,
      "js_concat_skipped": 30,
      "data_attr_excluded_w100": 1,
      "skip_https": 432,
      "skip_fragment": 182,
      "skip_mailto": 16,
      "skip_data": 5,
      "errors_total": 8,
      "advisories_total": 28,
      "law_counts": { "B1": 0, "B2": 0, "B3": 0, "B4": 8, "E1": 0, "E2": 0, "E3": 0 },
      "advisory_counts": { "A1": 17, "A2": 9, "A3": 0, "A4": 2, "A5": 0 }
    },
    "w264_canonical": {
      "pages": 138,
      "with_canonical": 137,
      "distinct_canonicals": 137,
      "collisions": 0,
      "findings": 1,
      "finding_page": "site/page.html",
      "finding_law": "K1 canonical_missing (owner-gated)"
    },
    "w255_docs": {
      "files": 41,
      "docs_files": 8,
      "case_study_files": 33,
      "file_relative_links": 1153,
      "docs_links": 827,
      "case_study_links": 326,
      "headings": 523,
      "docs_headings": 74,
      "case_study_headings": 449,
      "findings": 0,
      "advisories": 0
    },
    "w325_laws": [
      { "code": "B1", "slug": "broken_file", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "File-class start-tag ref resolves to nothing on disk under raw or percent-decoded path." },
      { "code": "B2", "slug": "root_escape", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Resolved target escapes served site/ root via ../ traversal; breaks when deployed." },
      { "code": "B3", "slug": "broken_fragment", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "#fragment targets an HTML page lacking a matching true id or legacy <a name>." },
      { "code": "B4", "slug": "dir_index_missing", "severity": "error", "live_hits": 8, "provenance": "Live W325 site scan", "detail": "href targets a directory with no index.html (8 oss-tools subdir links on architecture-map.html:280)." },
      { "code": "E1", "slug": "asset_dir_target", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Non-href asset attr (src/poster/cite/srcset/action) points at a directory browsers cannot load." },
      { "code": "E2", "slug": "case_mismatch_target", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Target missing under exact case but present under differing case (breaks Linux static hosts)." },
      { "code": "E3", "slug": "fragment_phantom_target", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "#fragment id exists only inside <script>/comment rawtext, fooling regex collectors." },
      { "code": "A1", "slug": "phantom_ref", "severity": "advisory", "live_hits": 17, "provenance": "Live W325 site scan", "detail": "Ref-shaped string inside <script>/<style> rawtext or comment (architecture-map.html 2, oss-tools-hub.html 15)." },
      { "code": "A2", "slug": "phantom_id", "severity": "advisory", "live_hits": 9, "provenance": "Live W325 site scan", "detail": "id-shaped literal in <script> rawtext (unified-kv-vulkan 5, oss-tools-hub 3, rag-attack-matrix 1)." },
      { "code": "A3", "slug": "js_literal_unresolved", "severity": "advisory", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Non-concatenated URL literal in inline <script> resolves nowhere (30 concat exprs safely skipped)." },
      { "code": "A4", "slug": "data_path_outside_served_root", "severity": "advisory", "live_hits": 2, "provenance": "Live W325 site scan", "detail": "data-cs-source path exists at repo root (runs/ JSON) but is unreachable from served site/ root." },
      { "code": "A5", "slug": "data_path_unresolved", "severity": "advisory", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Single-token data-* path attribute resolves nowhere (1 data-intro-src W100-excluded)." }
    ],
    "live_findings_and_advisories": [
      { "law": "B4", "severity": "ERROR", "page": "architecture-map.html:280", "target": "oss-tools/agent-zombie-trace/", "detail": "Directory href missing oss-tools/agent-zombie-trace/index.html." },
      { "law": "B4", "severity": "ERROR", "page": "architecture-map.html:280", "target": "oss-tools/cua-ruler-bench/", "detail": "Directory href missing oss-tools/cua-ruler-bench/index.html." },
      { "law": "B4", "severity": "ERROR", "page": "architecture-map.html:280", "target": "oss-tools/h3-video-eval/", "detail": "Directory href missing oss-tools/h3-video-eval/index.html." },
      { "law": "B4", "severity": "ERROR", "page": "architecture-map.html:280", "target": "oss-tools/jepa-occlusion-probe/", "detail": "Directory href missing oss-tools/jepa-occlusion-probe/index.html." },
      { "law": "B4", "severity": "ERROR", "page": "architecture-map.html:280", "target": "oss-tools/judge-drift-check/", "detail": "Directory href missing oss-tools/judge-drift-check/index.html." },
      { "law": "B4", "severity": "ERROR", "page": "architecture-map.html:280", "target": "oss-tools/kv-slo-bench/", "detail": "Directory href missing oss-tools/kv-slo-bench/index.html." },
      { "law": "B4", "severity": "ERROR", "page": "architecture-map.html:280", "target": "oss-tools/mcp-firewall-scan/", "detail": "Directory href missing oss-tools/mcp-firewall-scan/index.html." },
      { "law": "B4", "severity": "ERROR", "page": "architecture-map.html:280", "target": "oss-tools/rag-injection-fuzz/", "detail": "Directory href missing oss-tools/rag-injection-fuzz/index.html." },
      { "law": "A1", "severity": "ADVISORY", "page": "architecture-map.html:348,393", "target": "2 rawtext:script href literals", "detail": "Phantom refs inside inline script excluded from true start-tag count." },
      { "law": "A1/A2", "severity": "ADVISORY", "page": "oss-tools-hub.html", "target": "15 A1 refs + 3 A2 ids", "detail": "Inline script template literals counted as phantom census, not broken links." },
      { "law": "A2", "severity": "ADVISORY", "page": "case-studies/unified-kv-vulkan-inference-recovery.html", "target": "5 rawtext:script id literals", "detail": "Dynamic kv-slot- IDs in inline script separated from true DOM IDs." },
      { "law": "A2", "severity": "ADVISORY", "page": "rag-attack-matrix.html:136", "target": "1 rawtext:script id literal (mx-chip-)", "detail": "Inline script ID prefix excluded from fragment-target resolution." },
      { "law": "A4", "severity": "ADVISORY", "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html:624", "target": "runs/moe-kv-slo-eval/results.json", "detail": "data-cs-source resolves under repo root but outside served site/ root." },
      { "law": "A4", "severity": "ADVISORY", "page": "pass-at-k-confidence-bands.html:103", "target": "runs/pass-at-k-confidence/results.json", "detail": "data-cs-source resolves under repo root but outside served site/ root." }
    ],
    "canonical_docs_rows": [
      { "gate": "W264 Canonical Coverage", "scope": "site/ HTML (138p)", "metric": "137 / 138 canonicals", "status": "1 K1 (page.html)", "detail": "137 distinct absolute HTTPS canonicals; only owner-gated site/page.html omits rel=canonical." },
      { "gate": "W264 K4 Collision Guard", "scope": "Cross-page normalised URLs", "metric": "0 collisions", "status": "PASS", "detail": "No two pages claim the same normalised canonical URL; 0 K2/K3/K5/K6/K7 findings." },
      { "gate": "W255 docs/ Markdown", "scope": "docs/ MD (8 files)", "metric": "827 links · 74 headings", "status": "PASS (0 err)", "detail": "Fence-safe CommonMark link and ATX heading audit: 0 L1/L2/L3 findings, 0 A1 advisories." },
      { "gate": "W255 case-studies/ Markdown", "scope": "case-studies/ MD (33 files)", "metric": "326 links · 449 headings", "status": "PASS (0 err)", "detail": "Every relative link resolves inside repo root with monotonic ATX heading hierarchy." },
      { "gate": "PF-55 Dogfood Parity", "scope": "link-social-css-jsonld-og-inventory-lab.html", "metric": "0 B1-E3 · 0 A1-A5 · 1 canonical", "status": "DOGFOOD CLEAN", "detail": "Zero inline scripts or phantom refs; absolute HTTPS canonical and 0 broken local links." }
    ]
  },
  "social_og": {
    "w326_census": {
      "pages_scanned": 138,
      "public_pages": 130,
      "non_public_pages": 8,
      "sitemap_used": true,
      "declared_pairs": 58,
      "asset_judged": 58,
      "asset_unjudged": 0,
      "hint_no_image": 0,
      "placeholder_hits": 0,
      "alt_surfaces": 122,
      "phantom_social_tags": 0,
      "body_meta_tags": 0,
      "findings": 0,
      "advisories": 0
    },
    "w185_inventory": {
      "pages_scanned": 137,
      "pages_with_og_image": 136,
      "og_image_instances": 136,
      "unique_assets": 91,
      "assets_resolved": 136,
      "assets_missing": 0,
      "assets_undecoded": 0,
      "with_declared_wh": 64,
      "without_declared_wh": 72,
      "hint_matches": 64,
      "hint_mismatches": 0,
      "hint_unjudged": 72,
      "with_declared_type": 64,
      "with_declared_alt": 70,
      "max_asset_bytes": 334951,
      "png_instances": 64,
      "webp_instances": 72,
      "size_1200x630": 64,
      "size_1280x720": 71,
      "size_1280x704": 1
    },
    "w405_w343_live": {
      "og_dims_pages": 138,
      "og_dims_tags": 137,
      "og_dims_unique_assets": 92,
      "og_dims_errors": 1,
      "og_dims_error_note": "G1 og_meta_missing on owner-gated site/page.html",
      "twitter_pages_scanned": 138,
      "twitter_skipped": 1,
      "twitter_findings": 0,
      "twitter_advisories": 33,
      "twitter_fallback_split": "11 title / 11 description / 11 image"
    },
    "w326_laws": [
      { "code": "E1", "slug": "declared_dims_mismatch", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Declared og:image:width/height contradicts header-decoded pixels; crawlers reserve the wrong box (0 lies live)." },
      { "code": "E2", "slug": "dangling_social_hint", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "og:image:width, height, or alt carries a value while og:image itself is absent or blank." },
      { "code": "E3", "slug": "placeholder_declaration", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Required share surface contains template residue (TODO, lorem ipsum, {{curly}}, example.com, localhost)." },
      { "code": "A1", "slug": "same_value_pair", "severity": "advisory", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Normalized og:title equals normalized og:description, rendering two identical rows in social cards." },
      { "code": "A2", "slug": "orphan_alt", "severity": "advisory", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "twitter:image:alt carries text while neither og:image nor twitter:image declares an image." },
      { "code": "A3", "slug": "og_image_alt_oversized", "severity": "advisory", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "og:image:alt exceeds the 420-character Open Graph / X truncation cap." },
      { "code": "A4", "slug": "meta_outside_head", "severity": "advisory", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "og:/twitter: meta or rel=canonical appears after </head>, breaking WHATWG placement and head-slicers." }
    ],
    "w185_buckets": [
      { "bucket": "1200x630 PNG (1.9048:1)", "instances": 64, "unique": 64, "declared_wh": 64, "hint_truth": "64 / 64 MATCH (0 lies)", "detail": "Hi-res Open Graph spec cards with declared width/height, image/png type, and alt text." },
      { "bucket": "1280x720 WebP (1.7778:1)", "instances": 71, "unique": 26, "declared_wh": 0, "hint_truth": "71 unjudged (no w/h hint)", "detail": "16:9 video posters and shared reel-poster.webp (36 pages); all decode cleanly via W405 VP8 probe." },
      { "bucket": "1280x704 WebP (1.8182:1)", "instances": 1, "unique": 1, "declared_wh": 0, "hint_truth": "1 unjudged (h3-social-gallery)", "detail": "media/social/agent_zombie_trace_looping_corridor_hook.webp (10,624 B)." },
      { "bucket": "Missing / Undecoded Assets", "instances": 0, "unique": 0, "declared_wh": 0, "hint_truth": "0 missing · 0 undecoded", "detail": "136 / 136 og:image URLs resolve locally under site/ with zero SFW hits (rc=0)." },
      { "bucket": "W343 Twitter Fallback Advisories", "instances": 33, "unique": 11, "declared_wh": 0, "hint_truth": "0 M1-M4 errors", "detail": "11 pages rely on X's og:title / og:description / og:image fallback (valid card rendering)." },
      { "bucket": "PF-55 New OG Card", "instances": 1, "unique": 1, "declared_wh": 1, "hint_truth": "1200x630 PNG MATCH", "detail": "media/social/og/link-social-css-jsonld-og-inventory-lab.png (<256 KiB, declared type+w/h+alt)." }
    ],
    "top_og_assets": [
      { "asset": "media/social/og/oss-tools-status.png", "dims": "1200x630", "bytes": 334951, "kb": 327.1, "pages": 1, "hint": "MATCH" },
      { "asset": "media/social/og/oss-tools-hub.png", "dims": "1200x630", "bytes": 332455, "kb": 324.7, "pages": 1, "hint": "MATCH" },
      { "asset": "media/social/og/mcp-firewall-scan-walkthrough.png", "dims": "1200x630", "bytes": 330266, "kb": 322.5, "pages": 1, "hint": "MATCH" },
      { "asset": "media/social/og/oss-tools-rag-attack-matrix.png", "dims": "1200x630", "bytes": 323630, "kb": 316.0, "pages": 1, "hint": "MATCH" },
      { "asset": "media/social/og/rag-grounding-lab.png", "dims": "1200x630", "bytes": 176231, "kb": 172.1, "pages": 1, "hint": "MATCH" },
      { "asset": "media/social/og/agent-safety-lab.png", "dims": "1200x630", "bytes": 125609, "kb": 122.7, "pages": 1, "hint": "MATCH" },
      { "asset": "media/social/og/case-study-taxonomy-lab.png", "dims": "1200x630", "bytes": 120027, "kb": 117.2, "pages": 1, "hint": "MATCH" },
      { "asset": "media/social/og/jsonld-social-schema-lab.png", "dims": "1200x630", "bytes": 100834, "kb": 98.5, "pages": 1, "hint": "MATCH" },
      { "asset": "media/videos/otel-genai-trace-silent-zombie-30s.webp", "dims": "1280x720", "bytes": 46886, "kb": 45.8, "pages": 3, "hint": "UNJUDGED" },
      { "asset": "media/reel-poster.webp", "dims": "1280x720", "bytes": 32734, "kb": 32.0, "pages": 36, "hint": "UNJUDGED" }
    ]
  },
  "css_tier2": {
    "w327_census": {
      "pages": 138,
      "css_files_on_disk": 74,
      "first_tier_css_bytes_total": 1276428,
      "sheets_walked": 262,
      "chain_max_depth": 1,
      "pages_with_second_tier": 0,
      "second_tier_bytes_total": 0,
      "external": 0,
      "data": 0,
      "fragment": 0,
      "unresolved": 0,
      "max_asset_kb_default": 250,
      "max_depth_default": 4,
      "errors": 0,
      "advisories": 0,
      "clean": true
    },
    "w327_laws": [
      { "code": "E1", "slug": "second_tier_over_budget", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Asset reached via @import or url() strictly exceeds --max-asset-kb (default 250 KiB; exact equality passes)." },
      { "code": "E2", "slug": "import_chain_too_deep", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "CSS @import chain depth exceeds --max-depth (default 4 hops), serializing critical-request fetches and hurting LCP." },
      { "code": "E3", "slug": "import_cycle", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "@import edge re-enters an ancestor stylesheet on the active chain; browsers cut the cycle and silently alter cascade." },
      { "code": "A1", "slug": "unresolved_target", "severity": "advisory", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "@import or url() resolves to no local file under sheet-dir or site-root bases (silent CSS 404; data:/#frag exempt)." },
      { "code": "A2", "slug": "late_import_ignored", "severity": "advisory", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "@import placed after a style rule or non-@charset/@layer at-rule; browsers ignore the entire rule per CSS spec." }
    ],
    "overhaul_probes": [
      { "id": "probe-font-subset", "label": "Inter-Subset.woff2 (@font-face)", "kind": "font", "kb": 92, "depth": 2, "law": "E1", "provenance": "Synthetic overhaul probe", "detail": "Subset Latin WOFF2 font pulled via @font-face url(); passes default 250 KiB budget." },
      { "id": "probe-font-full", "label": "Variable-Full.woff2 (@font-face)", "kind": "font", "kb": 295, "depth": 2, "law": "E1", "provenance": "Synthetic overhaul probe", "detail": "Full unsubset variable font pulled inside CSS; invisible to HTML-only W249, caught by W327 E1 > 250 KiB." },
      { "id": "probe-bg-poster", "label": "hero-poster-2x.png (background url)", "kind": "image", "kb": 340, "depth": 2, "law": "E1", "provenance": "Synthetic overhaul probe", "detail": "Uncompressed CSS background-image poster hidden from <img> tag scanners; trips W327 E1." },
      { "id": "probe-deep-chain", "label": "a -> b -> c -> d -> e.css (@import)", "kind": "css", "kb": 18, "depth": 5, "law": "E2", "provenance": "Synthetic overhaul probe", "detail": "5-hop serialized @import chain exceeds --max-depth 4 (Lighthouse critical-request-chains regression)." },
      { "id": "probe-cycle", "label": "tokens.css -> theme.css -> tokens.css", "kind": "css", "kb": 12, "depth": 3, "law": "E3", "provenance": "Synthetic overhaul probe", "detail": "Circular @import re-entry cuts cascade order silently; blocked by W327 E3." },
      { "id": "probe-late-imp", "label": "body{} then @import 'grid.css'", "kind": "css", "kb": 24, "depth": 2, "law": "A2", "provenance": "Synthetic overhaul probe", "detail": "Late @import after a qualified rule is ignored by every browser; flagged by W327 A2." }
    ],
    "top_first_tier_sheets": [
      { "sheet": "style.css", "bytes": 103244, "kb": 100.8, "tier2_bytes": 0, "depth": 1, "detail": "Primary shared portfolio stylesheet (0 @import, 0 url())." },
      { "sheet": "landing.css", "bytes": 93447, "kb": 91.3, "tier2_bytes": 0, "depth": 1, "detail": "Portfolio home landing stylesheet (0 @import, 0 url())." },
      { "sheet": "eval-monitor-studio.css", "bytes": 30336, "kb": 29.6, "tier2_bytes": 0, "depth": 1, "detail": "Eval Monitor Studio multi-skin stylesheet (0 second-tier bytes)." },
      { "sheet": "client-kit.css", "bytes": 25614, "kb": 25.0, "tier2_bytes": 0, "depth": 1, "detail": "Executive Client & Recruiter Kit stylesheet (0 second-tier bytes)." },
      { "sheet": "web-governance-eval-lab.css", "bytes": 22113, "kb": 21.6, "tier2_bytes": 0, "depth": 1, "detail": "PF-23 Web Governance Lab stylesheet (0 second-tier bytes)." },
      { "sheet": "a11y-landmark-motion-lab.css", "bytes": 21256, "kb": 20.8, "tier2_bytes": 0, "depth": 1, "detail": "PF-28 A11y Landmark & Motion Lab stylesheet (0 second-tier bytes)." },
      { "sheet": "media-video-qa-lab.css", "bytes": 21234, "kb": 20.7, "tier2_bytes": 0, "depth": 1, "detail": "PF-27 Media & Video QA Lab stylesheet (0 second-tier bytes)." },
      { "sheet": "static-site-observatory.css", "bytes": 21180, "kb": 20.7, "tier2_bytes": 0, "depth": 1, "detail": "PF-26 Static Site Observatory stylesheet (0 second-tier bytes)." }
    ]
  },
  "jsonld_readiness": {
    "w328_census": {
      "pages_scanned": 137,
      "pages_with_nodes": 125,
      "blocks": 140,
      "blocks_unparseable": 0,
      "nodes": 645,
      "declared": 181,
      "embedded": 464,
      "total_types": 26,
      "grounded_types": 10,
      "unmapped_types": 16,
      "page_rows_total": 324
    },
    "contract_type_rows": [
      { "type": "SoftwareApplication", "family": "SoftwareApplication", "doc": "software-app", "nodes": 7, "pages": 7, "declared": 7, "embedded": 0, "req_hit": 7, "req_slots": 21, "req_pct": 33.3, "rec_hit": 14, "rec_slots": 14, "rec_pct": 100.0, "gaps": "offers x7, rating_or_review x7" },
      { "type": "WebApplication", "family": "SoftwareApplication", "doc": "software-app", "nodes": 55, "pages": 55, "declared": 55, "embedded": 0, "req_hit": 90, "req_slots": 165, "req_pct": 54.5, "rec_hit": 106, "rec_slots": 110, "rec_pct": 96.4, "gaps": "offers x20, rating_or_review x55, applicationCategory x1, operatingSystem x3" },
      { "type": "ListItem", "family": "ListItem", "doc": "breadcrumb", "nodes": 123, "pages": 4, "declared": 0, "embedded": 123, "req_hit": 250, "req_slots": 369, "req_pct": 67.8, "rec_hit": 0, "rec_slots": 0, "rec_pct": null, "gaps": "name x47, item x72" },
      { "type": "Organization", "family": "Person/Organization", "doc": "profile-page", "nodes": 2, "pages": 2, "declared": 0, "embedded": 2, "req_hit": 2, "req_slots": 2, "req_pct": 100.0, "rec_hit": 0, "rec_slots": 4, "rec_pct": 0.0, "gaps": "alternateName x2, agentInteractionStatistic x2" },
      { "type": "Person", "family": "Person/Organization", "doc": "profile-page", "nodes": 136, "pages": 106, "declared": 1, "embedded": 135, "req_hit": 136, "req_slots": 136, "req_pct": 100.0, "rec_hit": 0, "rec_slots": 272, "rec_pct": 0.0, "gaps": "alternateName x136, agentInteractionStatistic x136" },
      { "type": "ProfilePage", "family": "ProfilePage", "doc": "profile-page", "nodes": 1, "pages": 1, "declared": 1, "embedded": 0, "req_hit": 1, "req_slots": 1, "req_pct": 100.0, "rec_hit": 0, "rec_slots": 2, "rec_pct": 0.0, "gaps": "dateCreated x1, dateModified x1" },
      { "type": "VideoObject", "family": "VideoObject", "doc": "video", "nodes": 99, "pages": 17, "declared": 52, "embedded": 47, "req_hit": 297, "req_slots": 297, "req_pct": 100.0, "rec_hit": 297, "rec_slots": 297, "rec_pct": 100.0, "gaps": "none" },
      { "type": "BreadcrumbList", "family": "BreadcrumbList", "doc": "breadcrumb", "nodes": 2, "pages": 2, "declared": 2, "embedded": 0, "req_hit": 2, "req_slots": 2, "req_pct": 100.0, "rec_hit": 0, "rec_slots": 0, "rec_pct": null, "gaps": "none" },
      { "type": "Article", "family": "Article family", "doc": "article", "nodes": 2, "pages": 2, "declared": 2, "embedded": 0, "req_hit": 0, "req_slots": 0, "req_pct": null, "rec_hit": 4, "rec_slots": 8, "rec_pct": 50.0, "gaps": "dateModified x2, datePublished x2" },
      { "type": "TechArticle", "family": "Article family", "doc": "article", "nodes": 47, "pages": 47, "declared": 47, "embedded": 0, "req_hit": 0, "req_slots": 0, "req_pct": null, "rec_hit": 138, "rec_slots": 188, "rec_pct": 73.4, "gaps": "author x3, dateModified x16, datePublished x31" }
    ],
    "worst_page_rows": [
      { "page": "agent-zombie-trace-waterfall-demo.html", "type": "WebApplication", "nodes": 1, "dec_emb": "1/0", "req_pct": 33.3, "rec_pct": 0.0, "gaps": "offers x1, rating_or_review x1, applicationCategory x1, operatingSystem x1" },
      { "page": "agent-safety-lab.html", "type": "WebApplication", "nodes": 1, "dec_emb": "1/0", "req_pct": 33.3, "rec_pct": 100.0, "gaps": "offers x1, rating_or_review x1" },
      { "page": "agent-zombie-trace-walkthrough.html", "type": "SoftwareApplication", "nodes": 1, "dec_emb": "1/0", "req_pct": 33.3, "rec_pct": 100.0, "gaps": "offers x1, rating_or_review x1" },
      { "page": "cua-ruler-bench-walkthrough.html", "type": "SoftwareApplication", "nodes": 1, "dec_emb": "1/0", "req_pct": 33.3, "rec_pct": 100.0, "gaps": "offers x1, rating_or_review x1" },
      { "page": "h3-video-eval-walkthrough.html", "type": "SoftwareApplication", "nodes": 1, "dec_emb": "1/0", "req_pct": 33.3, "rec_pct": 100.0, "gaps": "offers x1, rating_or_review x1" },
      { "page": "index.html", "type": "ListItem", "nodes": 72, "dec_emb": "0/72", "req_pct": 66.7, "rec_pct": null, "gaps": "item x72" },
      { "page": "videos.html", "type": "ListItem", "nodes": 47, "dec_emb": "0/47", "req_pct": 66.7, "rec_pct": null, "gaps": "name x47" },
      { "page": "dom-action-replay-validator.html", "type": "TechArticle", "nodes": 1, "dec_emb": "1/0", "req_pct": null, "rec_pct": 25.0, "gaps": "author x1, dateModified x1, datePublished x1" },
      { "page": "grounding-pareto-frontier.html", "type": "TechArticle", "nodes": 1, "dec_emb": "1/0", "req_pct": null, "rec_pct": 25.0, "gaps": "author x1, dateModified x1, datePublished x1" },
      { "page": "viewport-hitbox-margin-card.html", "type": "TechArticle", "nodes": 1, "dec_emb": "1/0", "req_pct": null, "rec_pct": 25.0, "gaps": "author x1, dateModified x1, datePublished x1" },
      { "page": "agent-index.html", "type": "ProfilePage", "nodes": 1, "dec_emb": "1/0", "req_pct": 100.0, "rec_pct": 0.0, "gaps": "dateCreated x1, dateModified x1" },
      { "page": "architecture-map.html (17/17 VideoObject)", "type": "VideoObject", "nodes": 4, "dec_emb": "4/0", "req_pct": 100.0, "rec_pct": 100.0, "gaps": "none (all 99 VideoObjects 100% req + 100% rec)" }
    ],
    "unmapped_census_rows": [
      { "type": "CreativeWork", "nodes": 62, "pages": 2, "declared": 0, "embedded": 62 },
      { "type": "Offer", "nodes": 46, "pages": 39, "declared": 0, "embedded": 46 },
      { "type": "WebSite", "nodes": 18, "pages": 17, "declared": 1, "embedded": 17 },
      { "type": "Service", "nodes": 12, "pages": 4, "declared": 4, "embedded": 8 },
      { "type": "CollectionPage", "nodes": 5, "pages": 5, "declared": 3, "embedded": 2 },
      { "type": "CollegeOrUniversity", "nodes": 5, "pages": 1, "declared": 0, "embedded": 5 },
      { "type": "EducationalOccupationalCredential", "nodes": 5, "pages": 1, "declared": 0, "embedded": 5 },
      { "type": "Answer", "nodes": 3, "pages": 1, "declared": 0, "embedded": 3 },
      { "type": "ItemList", "nodes": 3, "pages": 2, "declared": 1, "embedded": 2 },
      { "type": "Question", "nodes": 3, "pages": 1, "declared": 0, "embedded": 3 },
      { "type": "OfferCatalog", "nodes": 2, "pages": 2, "declared": 1, "embedded": 1 },
      { "type": "QuantitativeValue", "nodes": 2, "pages": 1, "declared": 0, "embedded": 2 },
      { "type": "WebPage", "nodes": 2, "pages": 2, "declared": 2, "embedded": 0 },
      { "type": "FAQPage", "nodes": 1, "pages": 1, "declared": 1, "embedded": 0 },
      { "type": "SoftwareSourceCode", "nodes": 1, "pages": 1, "declared": 1, "embedded": 0 },
      { "type": "UnitPriceSpecification", "nodes": 1, "pages": 1, "declared": 0, "embedded": 1 }
    ]
  }
};
