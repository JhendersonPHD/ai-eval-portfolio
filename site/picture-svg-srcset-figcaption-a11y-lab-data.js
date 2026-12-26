// Static zero-CDN data bundle for site/picture-svg-srcset-figcaption-a11y-lab.html (PF-57 / W119-2).
// Live disk counts, 7 scripts/ CLI line/byte totals, 8 W194..W198 JSON/MD report metrics, and live
// site-audit censuses measured 2026-12-25. Zero-hit laws (W194 O1-O5/A1-A2, W195 R1-R6/A1-A3,
// W336 R1-R3, W197 R1-R5 on site/, W198 F1-F4/C2/L2) and viewport/format simulation probes are
// explicitly tagged as synthetic contract probes.
window.PICTURE_SVG_SRCSET_FIGCAPTION_DATA = {
  "schema": "l3-portfolio/picture-svg-srcset-figcaption-a11y-lab-data/v1",
  "feature_id": "PF-57",
  "wave": "W119-2",
  "measured_date": "2026-12-25",
  "pii_paths": 0,
  "n_scripts_wired": 7,
  "n_reports_wired": 8,
  "scripts_lines_total": 2858,
  "scripts_bytes_total": 119051,
  "reports_lines_total": 652,
  "reports_bytes_total": 19555,
  "coverage_baseline": {
    "inner_scripts_min_floor": 211,
    "inner_scripts_live_count": 213,
    "tools_min_floor": 256,
    "tools_live_count": 372,
    "outer_scripts_min_floor": 103,
    "outer_scripts_live_count": 135,
    "reports_json_live_count": 144,
    "site_html_baseline_pre_pf57": 140,
    "site_css_baseline_pre_pf57": 76
  },
  "provenance": {
    "live_site": "Live disk and site scans measured 2026-12-25 across the pre-PF-57 140-page site/ corpus (>= 211 inner scripts/ CLIs [live 213], >= 256 tools/ CLIs [live 372], >= 103 outer l3-portfolio/scripts/ CLIs [live 135]): W194 picture_source_fallback_cli (137 HTML at report capture: 0 <picture>, 0 <source>, 100.0% ordered rate, 0 O1-O5/A1-A2), W195 svg_role_title_conformance_cli (140 pages, 200 static SVGs: 61 named, 134 decorative, 4 undeclared, 1 other, 0 R1-R6/A1-A3), W336 check_svg_title_a11y (140 pages, 200 static + 12 runtime <svg> roots inside <script> CDATA across 3 pages = 212 raw roots, 0 R1/R2/R3 violations), W197 responsive_srcset_sizes_cli (site/ 140 pages / 164 img+source tags / 0 srcset / 0 sizes / 0 findings; cross-corpus tools/ 33 pages / 36 tags / 14 srcset / 10 sizes -> rc 1 with 2 live R1 density+sizes errors + delegated W104 X3=4/X4=4/X5=1), and W198 check_figcaption_bounds (140 pages, 287 <figure>, 286 <figcaption>, min 44 / p50 99 / p90 165 / max 495 chars; 0 F1-F4 placement breaches; 55 live C1 glued-word errors across 15 pages, 5 live L1 >300c editorial errors, 1 A1 unnamed figure).",
    "synthetic_probes": "Every zero-hit contract law (W194 O1-O5/A1-A2, W195 R1-R6/A1-A3, W336 R1-R3, W197 R2-R5 on site/, W198 F1-F4/C2/L2), the 6 <picture> format-ladder test cases in View 01, and the 8 responsive viewport x DPR candidate selection rows in View 03 are explicitly labeled as deterministic synthetic contract probes."
  },
  "clis": [
    {
      "name": "picture_source_fallback_cli.py",
      "dir": "scripts",
      "wave": "W194",
      "view": "picture-format-ladder-lab",
      "lines": 442,
      "bytes": 17596,
      "provenance": "Live W194 report (137 HTML: 0 <picture>, 100.0% ordered, 0 O1-O5/A1-A2)",
      "role": "Verifies <picture> modern-first codec rank ladders (avif 0 -> jxl 1 -> webp 2 -> heic/heif 3 -> fallback 9), generic shadowing (O2), img-last order (O3), explicit dims (O4), resource presence (O5), and A1/A2 advisories.",
      "cmd": "python3 scripts/picture_source_fallback_cli.py --root site --json"
    },
    {
      "name": "svg_role_title_conformance_cli.py",
      "dir": "scripts",
      "wave": "W195",
      "view": "svg-role-title-conformance-lab",
      "lines": 516,
      "bytes": 23283,
      "provenance": "Live W195 report (140p, 200 SVGs: 61 named, 134 decorative, 4 undeclared, 0 err)",
      "role": "Audits contradictory inline-SVG role/title/aria-hidden contracts and <use href> shadow-tree name resolution across R1-R6 errors and A1-A3 advisories.",
      "cmd": "python3 scripts/svg_role_title_conformance_cli.py --root site --strict"
    },
    {
      "name": "check_svg_title_a11y.py",
      "dir": "scripts",
      "wave": "W336",
      "view": "svg-role-title-conformance-lab",
      "lines": 333,
      "bytes": 13641,
      "provenance": "Live W336 scan (140p: 200 static + 12 runtime <svg> in <script> CDATA, 0 R1-R3)",
      "role": "Scans inline <svg> roots built inside <script> CDATA invisible to html.parser static audits, enforcing R1 unnamed, R2 decorative contradiction, and R3 split-tag coverage gaps.",
      "cmd": "python3 scripts/check_svg_title_a11y.py --root site --json"
    },
    {
      "name": "responsive_srcset_sizes_cli.py",
      "dir": "scripts",
      "wave": "W197",
      "view": "responsive-srcset-sizes-matrix-lab",
      "lines": 394,
      "bytes": 16823,
      "provenance": "Live W197 report (site/ 140p clean; tools/ 33p -> 2 live R1 errors)",
      "role": "Audits sizes-with-density/bare descriptor mismatches (R1) and WHATWG sizes=\"auto\" preconditions (R2 lazy, R3 leading auto, R4 picture img parity, R5 dims) while delegating X3-X5 to W104.",
      "cmd": "python3 scripts/responsive_srcset_sizes_cli.py --root site --json"
    },
    {
      "name": "check_og_image_dims.py",
      "dir": "scripts",
      "wave": "W405",
      "view": "responsive-srcset-sizes-matrix-lab",
      "lines": 407,
      "bytes": 16918,
      "provenance": "Live binary header probe (PNG IHDR / WebP VP8 / JPEG SOF / SVG viewBox)",
      "role": "Strict SFW binary-header image dimension verifier enforcing G1-G9 hi-res (1200x630), aspect ratio (~1.91:1), and crawler-safe extension laws on PF-57 and site/.",
      "cmd": "python3 scripts/check_og_image_dims.py --page picture-svg-srcset-figcaption-a11y-lab.html"
    },
    {
      "name": "check_figcaption_bounds.py",
      "dir": "scripts",
      "wave": "W198",
      "view": "figcaption-bounds-readability-lab",
      "lines": 406,
      "bytes": 17183,
      "provenance": "Live W198 report (287 figures, 286 captions: 0 F1-F4, 55 C1, 5 L1, 1 A1)",
      "role": "Audits WHATWG <figure>/<figcaption> content-model placement (F1-F4), adjacent-element glued-word boundaries (C1/C2), and flag-driven editorial length ceilings (L1/L2) + A1.",
      "cmd": "python3 scripts/check_figcaption_bounds.py --root site --json"
    },
    {
      "name": "check_og_twitter_meta.py",
      "dir": "scripts",
      "wave": "W343",
      "view": "figcaption-bounds-readability-lab",
      "lines": 360,
      "bytes": 13607,
      "provenance": "Live site meta completeness gate (M1-M4 clean across site/)",
      "role": "Verifies Open Graph (og:title, og:description, og:image), Twitter card validity (M2/M3), and absolute HTTPS canonical links (M4) across all published HTML pages.",
      "cmd": "python3 scripts/check_og_twitter_meta.py"
    }
  ],
  "reports": [
    {
      "name": "W194-PICTURE-SOURCE-FALLBACK.json",
      "dir": "reports",
      "lines": 37,
      "bytes": 559,
      "schema": "l3-portfolio/picture-source-fallback/v1",
      "summary": "137 HTML files, 0 <picture>, 100.0% ordered rate, 13 ranked MIME subtypes, clean_strict=true"
    },
    {
      "name": "W194-PICTURE-SOURCE-FALLBACK.md",
      "dir": "reports",
      "lines": 38,
      "bytes": 968,
      "schema": "Markdown twin (W194)",
      "summary": "Format ladder table (avif 0 -> jxl 1 -> webp 2 -> heic/heif 3 -> fallback 9) and O1-O5/A1-A2 census"
    },
    {
      "name": "W195-svg-role-title-conformance.json",
      "dir": "reports",
      "lines": 337,
      "bytes": 6978,
      "schema": "l3-portfolio/svg-role-title-conformance/v1",
      "summary": "140 pages (34 with SVGs), 200 SVGs (61 named / 134 decorative / 4 undeclared / 1 other), 0 findings"
    },
    {
      "name": "W195-svg-role-title-conformance.md",
      "dir": "reports",
      "lines": 19,
      "bytes": 1716,
      "schema": "Markdown twin (W195)",
      "summary": "Zero conformance-matrix findings across all 9 laws (R1-R6 errors, A1-A3 advisories)"
    },
    {
      "name": "W197-RESPONSIVE-SRCSET-SIZES-2026-12-25.json",
      "dir": "reports",
      "lines": 22,
      "bytes": 444,
      "schema": "l3-portfolio/responsive-srcset-sizes/v1",
      "summary": "140 HTML files, 164 img/source tags, 0 srcset/sizes/auto, 0 delegated W104 X3-X5, clean_strict=true"
    },
    {
      "name": "W197-RESPONSIVE-SRCSET-SIZES-2026-12-25.md",
      "dir": "reports",
      "lines": 37,
      "bytes": 2219,
      "schema": "Markdown twin (W197)",
      "summary": "Documents site/ clean baseline plus cross-corpus tools/ proof (33 files, 2 R1 errors, X3=4/X4=4/X5=1)"
    },
    {
      "name": "W198-FIGCAPTION-BOUNDS-2026-12-25.json",
      "dir": "reports",
      "lines": 112,
      "bytes": 3694,
      "schema": "l3-portfolio/figcaption-bounds-report/v1",
      "summary": "140 files, 287 figures, 286 captions (44/99/165/495c), 0 F1-F4, 55 C1, 5 L1, 1 A1, rc=1"
    },
    {
      "name": "W198-FIGCAPTION-BOUNDS-2026-12-25.md",
      "dir": "reports",
      "lines": 50,
      "bytes": 2977,
      "schema": "Markdown twin (W198)",
      "summary": "Full breakdown of C1 glued boundaries (index 24, arch-map 18, 13 pages x1) and 5 L1 captions >300 chars"
    }
  ],
  "picture_ladder": {
    "w194_census": {
      "html_files": 137,
      "pictures": 0,
      "sources": 0,
      "fallback_imgs": 0,
      "ordered_picture_pct": 100.0,
      "errors": 0,
      "advisories": 0,
      "clean": true,
      "clean_strict": true
    },
    "ladder": [
      { "subtype": "avif", "mime": "image/avif", "rank": 0, "tier": "Next-gen (served 1st)", "savings_note": "Highest compression; must precede jxl, webp, and legacy fallbacks." },
      { "subtype": "jxl", "mime": "image/jxl", "rank": 1, "tier": "Next-gen (rank 1)", "savings_note": "JPEG XL progressive/lossless modern codec; ranked directly behind avif." },
      { "subtype": "webp", "mime": "image/webp", "rank": 2, "tier": "Broad modern (rank 2)", "savings_note": "Universal modern browser support; beats png/jpeg fallback weight." },
      { "subtype": "heic", "mime": "image/heic", "rank": 3, "tier": "Platform modern (rank 3)", "savings_note": "Apple HEIF container codec; ranked after webp and before legacy formats." },
      { "subtype": "heif", "mime": "image/heif", "rank": 3, "tier": "Platform modern (rank 3)", "savings_note": "HEIF sibling to heic; shares rank 3 in W194 FORMAT_RANK." },
      { "subtype": "apng", "mime": "image/apng", "rank": 9, "tier": "Universal fallback (rank 9)", "savings_note": "Animated PNG fallback tier; must never precede rank 0-3 sources." },
      { "subtype": "bmp", "mime": "image/bmp", "rank": 9, "tier": "Universal fallback (rank 9)", "savings_note": "Uncompressed legacy raster; universal fallback tier." },
      { "subtype": "gif", "mime": "image/gif", "rank": 9, "tier": "Universal fallback (rank 9)", "savings_note": "Legacy 8-bit raster fallback; universal tier." },
      { "subtype": "jpeg", "mime": "image/jpeg", "rank": 9, "tier": "Universal fallback (rank 9)", "savings_note": "Canonical photo fallback codec for final <img>." },
      { "subtype": "jpg", "mime": "image/jpg", "rank": 9, "tier": "Universal fallback (rank 9)", "savings_note": "Legacy alias ranked identically to jpeg at rank 9." },
      { "subtype": "png", "mime": "image/png", "rank": 9, "tier": "Universal fallback (rank 9)", "savings_note": "Lossless UI/chart fallback codec for final <img>." },
      { "subtype": "svg+xml", "mime": "image/svg+xml", "rank": 9, "tier": "Universal fallback (rank 9)", "savings_note": "Vector MIME in W194 ladder; ranked at universal tier 9." },
      { "subtype": "tiff", "mime": "image/tiff", "rank": 9, "tier": "Universal fallback (rank 9)", "savings_note": "Archival raster format; universal fallback tier." }
    ],
    "laws": [
      { "code": "O1", "slug": "modern_source_ladder_inverted", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Lower-rank (better) codec listed after a higher-rank source (e.g. avif after webp); first-match browsers never reach it." },
      { "code": "O2", "slug": "generic_source_precedes_modern", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Catch-all <source> (no type= or generic wildcard image MIME) placed before a narrower modern source shadows the entire ladder." },
      { "code": "O3", "slug": "img_fallback_not_last", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Missing <img>, multiple <img> children, or <source> elements appearing after <img> violate WHATWG tree order." },
      { "code": "O4", "slug": "img_missing_explicit_dimensions", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Fallback <img> omits positive integer width= and height=, risking layout shift (CLS) on every format swap." },
      { "code": "O5", "slug": "source_without_resource", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "<source> declares neither srcset= nor src=; dead markup that silently breaks matching." },
      { "code": "A1", "slug": "img_missing_alt", "severity": "advisory", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Fallback <img> omits alt= entirely (advisory presence check; content quality stays with alt auditors)." },
      { "code": "A2", "slug": "source_type_unranked", "severity": "advisory", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Source type= is outside FORMAT_RANK (e.g. image/x-custom); ranked conservatively as universal 9." }
    ],
    "probes": [
      { "id": "probe-clean-ladder", "label": "avif(0) -> jxl(1) -> webp(2) -> img.png", "law": "PASS", "severity": "PASS", "min_rank": 0, "provenance": "Synthetic contract probe", "detail": "Strictly non-decreasing codec rank order, img last with explicit 1200x630 width/height and alt." },
      { "id": "probe-o1-inverted", "label": "webp(2) -> avif(0) -> img.png", "law": "O1", "severity": "ERROR", "min_rank": 0, "provenance": "Synthetic contract probe", "detail": "image/avif (rank 0) listed after image/webp (rank 2): WebP-capable browsers never fetch AVIF." },
      { "id": "probe-o2-generic", "label": "<source srcset> (none) -> avif(0)", "law": "O2", "severity": "ERROR", "min_rank": 0, "provenance": "Synthetic contract probe", "detail": "Generic type-less <source> wins every first-match evaluation and shadows the modern avif source." },
      { "id": "probe-o3-img-first", "label": "<img> placed before <source type=webp>", "law": "O3", "severity": "ERROR", "min_rank": 2, "provenance": "Synthetic contract probe", "detail": "1 <source> follows fallback <img>; WHATWG places <img> last inside <picture>." },
      { "id": "probe-o4-no-dims", "label": "avif(0) -> <img src='hero.png' alt='...'>", "law": "O4", "severity": "ERROR", "min_rank": 0, "provenance": "Synthetic contract probe", "detail": "Fallback <img> lacks explicit positive integer width/height attributes, causing CLS reflow." },
      { "id": "probe-o5-empty-src", "label": "<source type='image/webp'> (no srcset)", "law": "O5", "severity": "ERROR", "min_rank": 2, "provenance": "Synthetic contract probe", "detail": "Resource-less <source> matches image/webp with no srcset=/src= candidate to decode." }
    ]
  },
  "svg_conformance": {
    "w195_totals": {
      "pages": 140,
      "pages_with_svgs": 34,
      "svgs": 200,
      "named": 61,
      "decorative": 134,
      "undeclared": 4,
      "other": 1,
      "errors": 0,
      "advisories": 0,
      "failing": 0
    },
    "w336_totals": {
      "pages": 140,
      "static_roots": 200,
      "runtime_roots": 12,
      "raw_total_roots": 212,
      "runtime_decorative": 0,
      "runtime_pages": 3,
      "violations": 0,
      "r1": 0,
      "r2": 0,
      "r3": 0
    },
    "laws": [
      { "cli": "W195", "code": "R1", "slug": "decorative_but_named", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "aria-hidden or role=presentation/none SVG also carries <title>/aria-label that AT can never announce." },
      { "cli": "W195", "code": "R2", "slug": "role_img_and_aria_hidden", "severity": "advisory", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "role=\"img\" combined with aria-hidden=\"true\"; contradictory contracts where aria-hidden always wins." },
      { "cli": "W195", "code": "R3", "slug": "use_only_shadow_title", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Informative SVG relies solely on a <title> inside a <symbol>/<g> reached via <use href> shadow tree." },
      { "cli": "W195", "code": "R4", "slug": "undeclared_title_only", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "<title> or aria-labelledby present with neither role nor aria-hidden; informative intent left undeclared." },
      { "cli": "W195", "code": "R5", "slug": "role_token_not_registered", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Unregistered role token (role=\"image\"/\"graphics\"/\"svg\") is ignored and falls back to implicit graphics-document." },
      { "cli": "W195", "code": "R6", "slug": "dangling_use_reference", "severity": "error", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "<use href=\"#id\"> targets an id absent from the page; sprite renders nothing and resolves no shadow name." },
      { "cli": "W195", "code": "A1", "slug": "shadow_title_with_own_name", "severity": "advisory", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Shadow <title> present via <use> even though the referencing <svg> already declares its own accessible name." },
      { "cli": "W195", "code": "A2", "slug": "focusable_true_on_informative", "severity": "advisory", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "focusable=\"true\" on an informative SVG triggers legacy IE keyboard tab stops; prefer tabindex=\"-1\"." },
      { "cli": "W195", "code": "A3", "slug": "role_not_canonically_written", "severity": "advisory", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Valid role token with odd case/padding; UAs match, but literal [role=\"img\"] CSS selectors and greps miss it." },
      { "cli": "W336", "code": "R1", "slug": "runtime_unnamed", "severity": "error", "live_hits": 0, "provenance": "Live W336 CDATA scan", "detail": "Runtime <svg> built inside <script> CDATA is not decorative and lacks <title>, aria-label, or aria-labelledby." },
      { "cli": "W336", "code": "R2", "slug": "runtime_contradiction", "severity": "error", "live_hits": 0, "provenance": "Live W336 CDATA scan", "detail": "Runtime <svg> inside <script> claims decorative (aria-hidden/presentation) while asserting role=\"img\" or a name." },
      { "cli": "W336", "code": "R3", "slug": "runtime_unparsed", "severity": "advisory", "live_hits": 0, "provenance": "Live W336 CDATA scan", "detail": "<svg occurrence in <script> splits its opening tag across JS fragments (>4,000c scan window); coverage gap." }
    ],
    "top_static_pages": [
      { "file": "site/index.html", "svgs": 71, "named": 3, "decorative": 68, "undeclared": 0, "other": 0, "findings": 0 },
      { "file": "site/videos.html", "svgs": 47, "named": 0, "decorative": 47, "undeclared": 0, "other": 0, "findings": 0 },
      { "file": "site/case-studies/qwen4-3toad-mtp-cache-agent914.html", "svgs": 8, "named": 5, "decorative": 3, "undeclared": 0, "other": 0, "findings": 0 },
      { "file": "site/h3-video-eval-walkthrough.html", "svgs": 7, "named": 7, "decorative": 0, "undeclared": 0, "other": 0, "findings": 0 },
      { "file": "site/case-studies/rdna4-moe-speculative-inference-failover.html", "svgs": 7, "named": 4, "decorative": 3, "undeclared": 0, "other": 0, "findings": 0 },
      { "file": "site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html", "svgs": 6, "named": 3, "decorative": 3, "undeclared": 0, "other": 0, "findings": 0 },
      { "file": "site/case-studies/streaming-voice-vision-taint-a11y-verification.html", "svgs": 6, "named": 3, "decorative": 3, "undeclared": 0, "other": 0, "findings": 0 },
      { "file": "site/case-studies/unified-kv-vulkan-inference-recovery.html", "svgs": 6, "named": 3, "decorative": 3, "undeclared": 0, "other": 0, "findings": 0 },
      { "file": "site/case-studies/zero-flicker-viseme-motion-graph-avatar.html", "svgs": 6, "named": 3, "decorative": 3, "undeclared": 0, "other": 0, "findings": 0 },
      { "file": "site/cua-ruler-bench-walkthrough.html", "svgs": 4, "named": 4, "decorative": 0, "undeclared": 0, "other": 0, "findings": 0 },
      { "file": "site/jepa-vs-llm-eval-translation-matrix.html", "svgs": 4, "named": 3, "decorative": 1, "undeclared": 0, "other": 0, "findings": 0 },
      { "file": "site/oss-tools-hub.html", "svgs": 4, "named": 4, "decorative": 0, "undeclared": 0, "other": 0, "findings": 0 },
      { "file": "site/architecture.html", "svgs": 2, "named": 0, "decorative": 0, "undeclared": 2, "other": 0, "findings": 0 },
      { "file": "site/recruiter-pack.html", "svgs": 2, "named": 0, "decorative": 0, "undeclared": 2, "other": 0, "findings": 0 },
      { "file": "site/architecture-map.html", "svgs": 1, "named": 0, "decorative": 0, "undeclared": 0, "other": 1, "findings": 0 }
    ],
    "runtime_cdata_pages": [
      { "file": "site/jepa-vs-llm-eval-translation-matrix.html", "static_roots": 4, "runtime_roots": 10, "named": 10, "decorative": 0, "lines": "1261..1455", "findings": 0, "detail": "10 Failure/Fix inline SVGs built in <script> CDATA; all 10 declare role=\"img\" + descriptive aria-label." },
      { "file": "site/kv-slo-cliff-explorer.html", "static_roots": 0, "runtime_roots": 1, "named": 1, "decorative": 0, "lines": "150", "findings": 0, "detail": "Dynamic TPOT latency percentile chart SVG in <script>; declares role=\"img\" + aria-label (0 static SVGs)." },
      { "file": "site/oss-tools-hub.html", "static_roots": 4, "runtime_roots": 1, "named": 1, "decorative": 0, "lines": "1494", "findings": 0, "detail": "Embedded KV SLO percentile chart SVG in <script> CDATA; declares role=\"img\" + aria-label." }
    ]
  },
  "srcset_sizes": {
    "w197_site": {
      "root": "site",
      "html_files": 140,
      "img_source_tags": 164,
      "srcset_tags": 0,
      "sizes_tags": 0,
      "auto_sizes_tags": 0,
      "errors": 0,
      "advisories": 0,
      "delegated_x3": 0,
      "delegated_x4": 0,
      "delegated_x5": 0,
      "clean": true
    },
    "w197_tools": {
      "root": "tools",
      "html_files": 33,
      "img_source_tags": 36,
      "srcset_tags": 14,
      "sizes_tags": 10,
      "auto_sizes_tags": 0,
      "errors": 2,
      "advisories": 0,
      "r1_errors": 2,
      "delegated_x3": 4,
      "delegated_x4": 4,
      "delegated_x5": 1,
      "rc": 1,
      "clean": false
    },
    "laws": [
      { "code": "R1", "slug": "sizes_without_width_descriptors", "severity": "error", "site_hits": 0, "tools_hits": 2, "provenance": "Live W197 tools/ proof", "detail": "sizes present while srcset uses density (1x/2x) or bare candidates; WHATWG requires width (w) descriptors on every candidate." },
      { "code": "R2", "slug": "sizes_auto_without_lazy", "severity": "error", "site_hits": 0, "tools_hits": 0, "provenance": "Synthetic contract probe", "detail": "sizes=\"auto\" requires the owning <img> to declare loading=\"lazy\"; eager auto-sizes are spec-invalid." },
      { "code": "R3", "slug": "sizes_auto_not_leading", "severity": "error", "site_hits": 0, "tools_hits": 0, "provenance": "Synthetic contract probe", "detail": "auto must be exact 'auto' or 'auto,'-prefixed with zero leading/trailing whitespace and no media query before auto." },
      { "code": "R4", "slug": "picture_img_sizes_not_auto", "severity": "error", "site_hits": 0, "tools_hits": 0, "provenance": "Synthetic contract probe", "detail": "A <picture> <source> using sizes=\"auto\" requires its sibling fallback <img> to also carry an auto-led sizes attribute." },
      { "code": "R5", "slug": "sizes_auto_without_dimensions", "severity": "advisory", "site_hits": 0, "tools_hits": 0, "provenance": "Synthetic contract probe", "detail": "sizes=\"auto\" without width/height triggers contain-intrinsic-size: 300px 150px fallback layout box." },
      { "code": "X3", "slug": "widths_not_ascending (W104)", "severity": "delegated", "site_hits": 0, "tools_hits": 4, "provenance": "Delegated to W104", "detail": "Strictly-ascending w descriptors stay owned by W104 check_srcset_width_audit.py (4 hits in tools/, 0 in site/)." },
      { "code": "X4", "slug": "srcset_without_sizes (W104)", "severity": "delegated", "site_hits": 0, "tools_hits": 4, "provenance": "Delegated to W104", "detail": "Width-descriptor srcset missing sizes stays owned by W104 (4 hits in tools/, 0 in site/)." },
      { "code": "X5", "slug": "sizes_invalid (W104)", "severity": "delegated", "site_hits": 0, "tools_hits": 1, "provenance": "Delegated to W104", "detail": "Source-size grammar stays owned by W104 sizes_error() (1 hit in tools/, 0 in site/)." }
    ],
    "cross_corpus_rows": [
      { "corpus": "site/ (Live Portfolio)", "where": "140 HTML / 164 tags", "law": "CLEAN (rc=0)", "severity": "PASS", "detail": "0 srcset, 0 sizes, 0 auto; 0 R1-R5 findings and 0 delegated W104 X3/X4/X5." },
      { "corpus": "tools/ (Cross-Corpus Proof)", "where": "check_srcset_example.html:20", "law": "R1 ERROR (rc=1)", "severity": "ERROR", "detail": "sizes present while 2 of 2 candidates carry density descriptors (W104 only emitted rc-neutral Y1)." },
      { "corpus": "tools/ (Cross-Corpus Proof)", "where": "srcset_example.html:21", "law": "R1 ERROR (rc=1)", "severity": "ERROR", "detail": "sizes present over 1x/2x density candidate list; proves W197 R1 owns a real unguarded axis." },
      { "corpus": "tools/ (Delegated W104)", "where": "33 HTML / 36 tags", "law": "X3=4 · X4=4 · X5=1", "severity": "DELEGATED", "detail": "W197 imports W104 parse_srcset/sizes_error/sfw_scan and reports delegated tallies without re-owning them." }
    ],
    "candidate_widths": [400, 800, 1200, 1600],
    "viewport_matrix": [
      { "profile": "Mobile 390px @ 1x", "vw": 390, "dpr": 1, "slot_rule": "100vw", "slot_px": 390, "needed_px": 390, "picked_w": 400, "provenance": "Synthetic viewport matrix" },
      { "profile": "Mobile 390px @ 2x", "vw": 390, "dpr": 2, "slot_rule": "100vw", "slot_px": 390, "needed_px": 780, "picked_w": 800, "provenance": "Synthetic viewport matrix" },
      { "profile": "Tablet 768px @ 1x", "vw": 768, "dpr": 1, "slot_rule": "100vw", "slot_px": 768, "needed_px": 768, "picked_w": 800, "provenance": "Synthetic viewport matrix" },
      { "profile": "Tablet 768px @ 2x", "vw": 768, "dpr": 2, "slot_rule": "100vw", "slot_px": 768, "needed_px": 1536, "picked_w": 1600, "provenance": "Synthetic viewport matrix" },
      { "profile": "Laptop 1024px @ 1x", "vw": 1024, "dpr": 1, "slot_rule": "50vw", "slot_px": 512, "needed_px": 512, "picked_w": 800, "provenance": "Synthetic viewport matrix" },
      { "profile": "Laptop 1024px @ 2x", "vw": 1024, "dpr": 2, "slot_rule": "50vw", "slot_px": 512, "needed_px": 1024, "picked_w": 1200, "provenance": "Synthetic viewport matrix" },
      { "profile": "Desktop 1440px @ 1x", "vw": 1440, "dpr": 1, "slot_rule": "50vw", "slot_px": 720, "needed_px": 720, "picked_w": 800, "provenance": "Synthetic viewport matrix" },
      { "profile": "Desktop 1440px @ 2x", "vw": 1440, "dpr": 2, "slot_rule": "50vw", "slot_px": 720, "needed_px": 1440, "picked_w": 1600, "provenance": "Synthetic viewport matrix" }
    ]
  },
  "figcaption_bounds": {
    "w198_live": {
      "html_files": 140,
      "figures": 287,
      "captions": 286,
      "min_chars": 44,
      "p50_chars": 99,
      "p90_chars": 165,
      "max_chars": 495,
      "default_max_flag": 300,
      "default_min_flag": 20,
      "errors": 60,
      "advisories": 1,
      "placement_breaches": 0,
      "pages_with_findings": 18,
      "by_law": { "A1": 1, "C1": 55, "L1": 5 },
      "rc": 1
    },
    "laws": [
      { "axis": "placement", "code": "F1", "slug": "figcaption_outside_figure", "severity": "error", "live_hits": 0, "provenance": "Live W198 (0/287 PASS)", "detail": "<figcaption> parent is not <figure>; violates WHATWG grouping-content model." },
      { "axis": "placement", "code": "F2", "slug": "figure_multiple_captions", "severity": "error", "live_hits": 0, "provenance": "Live W198 (0/287 PASS)", "detail": "<figure> carries more than one <figcaption>; content model allows at most one." },
      { "axis": "placement", "code": "F3", "slug": "caption_not_first_or_last", "severity": "error", "live_hits": 0, "provenance": "Live W198 (0/287 PASS)", "detail": "<figcaption> is neither the first nor last direct element child of <figure>." },
      { "axis": "placement", "code": "F4", "slug": "caption_empty", "severity": "error", "live_hits": 0, "provenance": "Live W198 (0/287 PASS)", "detail": "Normalised <figcaption> text is empty; dead accessible caption element." },
      { "axis": "clarity", "code": "C1", "slug": "caption_glued_words", "severity": "error", "live_hits": 55, "provenance": "Live W198 site defect", "detail": "Adjacent inline elements join alphanumeric-to-alphanumeric with zero whitespace in textContent (55 hits / 15 pages)." },
      { "axis": "clarity", "code": "C2", "slug": "caption_text_duplicated_in_page", "severity": "advisory", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Two <figcaption> elements on the same page share identical normalised text." },
      { "axis": "length", "code": "L1", "slug": "caption_over_max_chars", "severity": "error", "live_hits": 5, "provenance": "Live W198 editorial flag", "detail": "Normalised caption exceeds --max-chars (default 300c editorial lane ceiling, NOT an HTML standard)." },
      { "axis": "length", "code": "L2", "slug": "caption_under_min_chars", "severity": "advisory", "live_hits": 0, "provenance": "Synthetic contract probe", "detail": "Normalised caption shorter than --min-chars (default 20c editorial floor; live min is 44c)." },
      { "axis": "advisory", "code": "A1", "slug": "figure_without_caption", "severity": "advisory", "live_hits": 1, "provenance": "Live W198 site advisory", "detail": "Legal <figure> with no <figcaption> child (architecture-map.html:254, 1 child element, unnamed)." }
    ],
    "glued_and_advisory_pages": [
      { "page": "index.html", "law": "C1", "count": 24, "severity": "ERROR", "detail": "<a>slug</a><span>meta</span><button>Play...</button> joins tokens without whitespace across 24 figure cards." },
      { "page": "architecture-map.html", "law": "C1", "count": 18, "severity": "ERROR", "detail": "18 glued boundaries on diagram-player caption cards (e.g. '31 KiB poster' + 'Play in the diagram player')." },
      { "page": "architecture-map.html:254", "law": "A1", "count": 1, "severity": "ADVISORY", "detail": "<figure> with 1 child element and no <figcaption> (spec-legal, unnamed figure)." },
      { "page": "agent-zombie-trace-walkthrough.html:109", "law": "C1", "count": 1, "severity": "ERROR", "detail": "<span>...OpenTelemetry GenAI traces</span><span>12 s...</span> reads as 'GenAI traces12 s' in textContent." },
      { "page": "12 walkthrough / demo pages (x1 each)", "law": "C1", "count": 12, "severity": "ERROR", "detail": "coordinate-ruler, cua-ruler, h3-video, jepa-occlusion, judge-drift (x2), kv-slo, mcp-firewall, oss-tools-hub, otel-genai, rag-attack, rag-injection." }
    ],
    "l1_captions": [
      { "where": "case-studies/qwen4-3toad-mtp-cache-agent914.html:330", "chars": 495, "delta_300": 195, "detail": "Longest live caption in corpus (495 chars); clears when --max-chars >= 500." },
      { "where": "case-studies/qwen4-3toad-mtp-cache-agent914.html:139", "chars": 475, "delta_300": 175, "detail": "Multi-sentence telemetry figure caption (475 chars) on Qwen4 3-Toad case study." },
      { "where": "case-studies/qwen4-3toad-mtp-cache-agent914.html:255", "chars": 426, "delta_300": 126, "detail": "Cache eviction waterfall figure caption (426 chars) on Qwen4 3-Toad case study." },
      { "where": "case-studies/rdna4-moe-speculative-inference-failover.html:193", "chars": 348, "delta_300": 48, "detail": "RDNA4 MoE failover chart caption (348 chars); 48 chars over default 300c editorial ceiling." },
      { "where": "case-studies/zero-flicker-viseme-motion-graph-avatar.html:210", "chars": 328, "delta_300": 28, "detail": "Viseme motion-graph figure caption (328 chars); 28 chars over default 300c editorial ceiling." }
    ]
  }
};
