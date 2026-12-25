// casestudy-jsonld-atom-syndication-lab-data.js -- PF-49 / W103-2 offline dataset.
// Read-only measurements across 18 tools Python CLIs (8,331 lines / 339,949 bytes) plus
// 2 scripts OG verifiers (767 lines / 30,525 bytes; 20 CLIs / 9,098 lines total).
// Live site/ scans executed 2026-12-25; synthetic reference fixtures explicitly labeled.
// Zero local user-home paths, zero RFC1918/CGNAT IPs, zero external URLs.
window.CASESTUDY_JSONLD_ATOM_DATA = {
  "schema": "l3-portfolio/casestudy-jsonld-atom-syndication-lab-data/v1",
  "feature_id": "PF-49",
  "wave": "W103-2",
  "snapshot_date": "2026-12-25",
  "pii_paths": 0,
  "n_tools_wired": 18,
  "n_scripts_wired": 2,
  "n_clis_total": 20,
  "tools_lines": 8331,
  "tools_bytes": 339949,
  "scripts_lines": 767,
  "scripts_bytes": 30525,
  "combined_lines_total": 9098,
  "combined_bytes_total": 370474,
  "coverage_baseline": {
    "l3_scripts_min_floor": 93,
    "l3_scripts_live_count": 191,
    "repo_scripts_min_floor": 190,
    "repo_scripts_live_count": 191,
    "reports_json_min_floor": 138,
    "reports_json_live_count": 138,
    "non_test_tools_min_floor": 256,
    "non_test_tools_live_count": 256
  },
  "provenance": {
    "live_site_scans": "Executed directly on disk 2026-12-25 across site/ (132 HTML pages, 49 Article/TechArticle JSON-LD pages, 2 BreadcrumbList blocks, 124 sitemap URLs, 45 Atom feed entries) and case-studies/ + site/case-studies/ (39 documents, 89,603 words).",
    "synthetic_fixtures": "Deterministic synthetic reference fixtures modeling TechArticle 21-law escaping & duplicate_id, BreadcrumbList M1/M2/P1/U1 defects, platform OG aspect-ratio boundaries, CSS-only filter index catalogs, case_study_metric_bars_svg before/after rows, and RSS/Atom + sitemap/robots fault vectors."
  },
  "clis": [
    {
      "name": "build_case_study_jsonld.py",
      "dir": "tools",
      "view": "jsonld-schema-lab",
      "lines": 911,
      "bytes": 40278,
      "role": "TechArticle JSON-LD emitter (21 laws, \\u003c escape, self-roundtrip)",
      "cmd": "python3 tools/build_case_study_jsonld.py --json descriptor.json",
      "provenance": "Synthetic descriptor fixture"
    },
    {
      "name": "check_article_ld.py",
      "dir": "tools",
      "view": "jsonld-schema-lab",
      "lines": 452,
      "bytes": 15570,
      "role": "Article/TechArticle JSON-LD validator (headline, date, author, image)",
      "cmd": "python3 tools/check_article_ld.py --json --quiet site/case-studies/streaming-voice-vision-taint-a11y-verification.html",
      "provenance": "Live site/ scan (49 pages)"
    },
    {
      "name": "check_breadcrumb_list.py",
      "dir": "tools",
      "view": "jsonld-schema-lab",
      "lines": 321,
      "bytes": 11577,
      "role": "BreadcrumbList JSON-LD validator (M1/M2/P1/P2/U1/N1 + A1)",
      "cmd": "python3 tools/check_breadcrumb_list.py --json --quiet breadcrumb.json",
      "provenance": "Live site/ blocks (2/2 clean) + synthetic"
    },
    {
      "name": "build_case_study_og_card_html.py",
      "dir": "tools",
      "view": "og-social-studio-lab",
      "lines": 550,
      "bytes": 19693,
      "role": "Case-study OG/Twitter meta + zero-CDN preview-card builder (14 laws)",
      "cmd": "python3 tools/build_case_study_og_card_html.py --format json manifest.json",
      "provenance": "Synthetic manifest fixture"
    },
    {
      "name": "og_preview_card_html.py",
      "dir": "tools",
      "view": "og-social-studio-lab",
      "lines": 816,
      "bytes": 34276,
      "role": "Multi-platform OG unfurl preview mockup (Twitter/LinkedIn/Facebook, 19 laws)",
      "cmd": "python3 tools/og_preview_card_html.py --json descriptor.json",
      "provenance": "Synthetic descriptor fixture"
    },
    {
      "name": "check_og_card_lengths.py",
      "dir": "tools",
      "view": "og-social-studio-lab",
      "lines": 523,
      "bytes": 23386,
      "role": "Per-platform OG/Twitter length matrix & URL-scheme gate (L1-L3/U1-U2/C1)",
      "cmd": "python3 tools/check_og_card_lengths.py --root site --json --quiet",
      "provenance": "Live site/ scan (132 pages, 823 rows)"
    },
    {
      "name": "build_og_meta.py",
      "dir": "tools",
      "view": "og-social-studio-lab",
      "lines": 163,
      "bytes": 6002,
      "role": "OpenGraph + Twitter meta-tag block builder (wave 312)",
      "cmd": "python3 tools/build_og_meta.py --report descriptor.json",
      "provenance": "Synthetic descriptor fixture"
    },
    {
      "name": "check_og_image_dims.py",
      "dir": "scripts",
      "view": "og-social-studio-lab",
      "lines": 407,
      "bytes": 16918,
      "role": "Live og:image 1200x630 / 1.91:1 dimension & existence verifier",
      "cmd": "python3 scripts/check_og_image_dims.py --page casestudy-jsonld-atom-syndication-lab.html",
      "provenance": "Live site/ scan (86 unique OG assets)"
    },
    {
      "name": "check_og_twitter_meta.py",
      "dir": "scripts",
      "view": "og-social-studio-lab",
      "lines": 360,
      "bytes": 13607,
      "role": "Live twitter:card validity & twitter:image resolution verifier",
      "cmd": "python3 scripts/check_og_twitter_meta.py",
      "provenance": "Live site/ scan (132 pages, 0 findings)"
    },
    {
      "name": "build_case_study_md_html.py",
      "dir": "tools",
      "view": "markdown-template-deck-lab",
      "lines": 527,
      "bytes": 19345,
      "role": "Case-study Markdown -> zero-JS obsidian-dark HTML renderer (14 laws)",
      "cmd": "python3 tools/build_case_study_md_html.py --format json case-studies/case-study-24-fishstream-ttfa-wcag.md",
      "provenance": "Live case-studies Markdown runs (rc=0)"
    },
    {
      "name": "build_case_study_filter_index.py",
      "dir": "tools",
      "view": "markdown-template-deck-lab",
      "lines": 428,
      "bytes": 16306,
      "role": "CSS-only zero-JS case-study tag filter catalog builder (14 laws)",
      "cmd": "python3 tools/build_case_study_filter_index.py --format json manifest.json",
      "provenance": "Synthetic tag manifest fixture"
    },
    {
      "name": "case_study_template.py",
      "dir": "tools",
      "view": "markdown-template-deck-lab",
      "lines": 450,
      "bytes": 25785,
      "role": "Mandatory case-study evidence block registry & idempotent injector",
      "cmd": "python3 tools/case_study_template.py --list",
      "provenance": "Live registry (7 flagship studies)"
    },
    {
      "name": "case_study_stats.py",
      "dir": "tools",
      "view": "markdown-template-deck-lab",
      "lines": 206,
      "bytes": 7380,
      "role": "Fast stdlib word-count, heading & link census across case studies",
      "cmd": "python3 tools/case_study_stats.py --json",
      "provenance": "Live corpus scan (39 docs, 89,603 words)"
    },
    {
      "name": "case_study_metric_bars_svg.py",
      "dir": "tools",
      "view": "markdown-template-deck-lab",
      "lines": 393,
      "bytes": 15613,
      "role": "Before/after normalized inline-SVG metric bars (1..8 rows, BETTER/WORSE/FLAT)",
      "cmd": "python3 tools/case_study_metric_bars_svg.py spec.json --json",
      "provenance": "Synthetic metric-bars fixture"
    },
    {
      "name": "check_feed_items.py",
      "dir": "tools",
      "view": "atom-sitemap-parity-lab",
      "lines": 854,
      "bytes": 35979,
      "role": "RSS 2.0 / Atom 1.0 feed item validator & HTML/MD previewer",
      "cmd": "python3 tools/check_feed_items.py --json site/feed.xml",
      "provenance": "Live site/feed.xml (45 items, 0 violations)"
    },
    {
      "name": "build_atom_reader_html.py",
      "dir": "tools",
      "view": "atom-sitemap-parity-lab",
      "lines": 517,
      "bytes": 17953,
      "role": "Atom XML -> printable zero-CDN HTML reader preview",
      "cmd": "python3 tools/build_atom_reader_html.py --format json site/feed.xml",
      "provenance": "Live site/feed.xml (45 items, 5 >400c)"
    },
    {
      "name": "build_atom_entries.py",
      "dir": "tools",
      "view": "atom-sitemap-parity-lab",
      "lines": 188,
      "bytes": 7632,
      "role": "Release manifest JSON -> deterministic Atom <entry> XML generator",
      "cmd": "python3 tools/build_atom_entries.py --report manifest.json",
      "provenance": "Synthetic release manifest fixture"
    },
    {
      "name": "check_sitemap_lastmod_priority.py",
      "dir": "tools",
      "view": "atom-sitemap-parity-lab",
      "lines": 411,
      "bytes": 16286,
      "role": "Sitemap XML drift auditor (L1-L3/D1/H1/M1-M2/P1-P2 + A1-A5)",
      "cmd": "python3 tools/check_sitemap_lastmod_priority.py --file site/sitemap.xml --as-of 2026-12-25 --max-age-days 30 --json",
      "provenance": "Live site/sitemap.xml (124+ URLs, 0 err)"
    },
    {
      "name": "build_site_sitemap_robots.py",
      "dir": "tools",
      "view": "atom-sitemap-parity-lab",
      "lines": 409,
      "bytes": 18681,
      "role": "Route manifest JSON -> deterministic sitemap.xml + robots.txt (14 laws)",
      "cmd": "python3 tools/build_site_sitemap_robots.py --format json spec.json",
      "provenance": "Synthetic route manifest fixture"
    },
    {
      "name": "build_sitemap_xml.py",
      "dir": "tools",
      "view": "atom-sitemap-parity-lab",
      "lines": 212,
      "bytes": 8207,
      "role": "Route manifest JSON -> canonical sitemap.xml generator (wave 313)",
      "cmd": "python3 tools/build_sitemap_xml.py --report manifest.json",
      "provenance": "Synthetic route manifest fixture"
    }
  ],
  "jsonld_schema": {
    "live_article_pages": 49,
    "live_article_clean": 1,
    "live_article_findings_total": 66,
    "live_article_advisories_total": 4,
    "live_breadcrumb_blocks": 2,
    "live_breadcrumb_clean": 2,
    "article_law_totals": [
      { "law": "date_published_missing", "code": "D1", "count": 33, "severity": "error", "detail": "Article/TechArticle node omits RFC 3339 datePublished" },
      { "law": "image_missing", "code": "I1", "count": 22, "severity": "error", "detail": "Article/TechArticle node omits absolute https image URL" },
      { "law": "headline_oversized", "code": "H2", "count": 8, "severity": "error", "detail": "Headline exceeds 110-char Google Article rich-result ceiling" },
      { "law": "author_missing", "code": "A1", "count": 3, "severity": "error", "detail": "Article node omits structured Person/Organization author.name" },
      { "law": "headline_short", "code": "W1", "count": 4, "severity": "advisory", "detail": "Headline below 20-char clarity advisory band (rc-neutral)" }
    ],
    "records": [
      { "group": "article", "source": "Live site/ scan", "target": "case-studies/streaming-voice-vision-taint-a11y-verification.html", "schema_type": "TechArticle", "headline_len": 102, "findings": 0, "laws": "CLEAN (rc=0)", "severity": "ok", "detail": "Only 1/49 live Article pages currently clean across headline, datePublished, author, and image." },
      { "group": "article", "source": "Live site/ scan", "target": "adversarial-guardrail-rag-eval.html", "schema_type": "TechArticle", "headline_len": 94, "findings": 1, "laws": "image_missing", "severity": "err", "detail": "Headline 94c OK; missing structured image field triggers rc=1." },
      { "group": "article", "source": "Live site/ scan", "target": "coding-rl-verifiable-rewards-eval.html", "schema_type": "TechArticle", "headline_len": 76, "findings": 1, "laws": "image_missing", "severity": "err", "detail": "Headline 76c OK; requires explicit absolute https image URL." },
      { "group": "article", "source": "Live site/ scan", "target": "architecture.html", "schema_type": "Article", "headline_len": 65, "findings": 2, "laws": "date_published_missing, image_missing", "severity": "err", "detail": "Headline 65c OK; lacks both datePublished and image." },
      { "group": "article", "source": "Live site/ scan", "target": "case-studies/qwen4-3toad-mtp-cache-agent914.html", "schema_type": "TechArticle", "headline_len": 184, "findings": 2, "laws": "headline_oversized, image_missing", "severity": "err", "detail": "184-char headline exceeds 110c cap by 74 chars; image also omitted." },
      { "group": "article", "source": "Live site/ scan", "target": "case-studies/rdna4-moe-speculative-inference-failover.html", "schema_type": "TechArticle", "headline_len": 152, "findings": 2, "laws": "headline_oversized, image_missing", "severity": "err", "detail": "152-char headline exceeds 110c cap by 42 chars; image missing." },
      { "group": "article", "source": "Live site/ scan", "target": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html", "schema_type": "TechArticle", "headline_len": 146, "findings": 2, "laws": "headline_oversized, image_missing", "severity": "err", "detail": "146-char headline exceeds 110c cap by 36 chars; image missing." },
      { "group": "article", "source": "Live site/ scan", "target": "case-studies/unified-kv-vulkan-inference-recovery.html", "schema_type": "TechArticle", "headline_len": 138, "findings": 2, "laws": "date_published_missing, headline_oversized", "severity": "err", "detail": "138-char headline exceeds 110c cap by 28 chars; datePublished absent." },
      { "group": "article", "source": "Live site/ scan", "target": "case-studies/zero-flicker-viseme-motion-graph-avatar.html", "schema_type": "TechArticle", "headline_len": 131, "findings": 2, "laws": "headline_oversized, image_missing", "severity": "err", "detail": "131-char headline exceeds 110c cap by 21 chars; image absent." },
      { "group": "article", "source": "Live site/ scan", "target": "eval-benchmark-reproducibility.html", "schema_type": "TechArticle", "headline_len": 63, "findings": 1, "laws": "date_published_missing", "severity": "err", "detail": "Headline 63c OK; missing RFC 3339 datePublished." },
      { "group": "breadcrumb", "source": "Live site/ scan", "target": "jepa-occlusion-probe-walkthrough.html", "schema_type": "BreadcrumbList", "headline_len": 0, "findings": 0, "laws": "CLEAN (2/2 HTTPS)", "severity": "ok", "detail": "Contiguous positions 1->2, both items https://, non-empty names." },
      { "group": "breadcrumb", "source": "Live site/ scan", "target": "judge-drift-check-walkthrough.html", "schema_type": "BreadcrumbList", "headline_len": 0, "findings": 0, "laws": "CLEAN (2/2 HTTPS)", "severity": "ok", "detail": "Contiguous positions 1->2, both items https://, 0 findings, 0 advisories." },
      { "group": "synthetic", "source": "Synthetic reference fixture", "target": "build_case_study_jsonld: </script> raw-text escape", "schema_type": "TechArticle (Law 8+9)", "headline_len": 78, "findings": 0, "laws": "ROUNDTRIP PASS (\\u003c)", "severity": "ok", "detail": "Replaces < with \\u003c without HTML-escaping & or /; self-re-parses via json.loads." },
      { "group": "synthetic", "source": "Synthetic reference fixture", "target": "build_case_study_jsonld: duplicate_id collision", "schema_type": "TechArticle (Law 15)", "headline_len": 84, "findings": 1, "laws": "duplicate_id", "severity": "err", "detail": "Two studies sharing one canonical @id URL overwrite each other in JSON-LD graph merge." },
      { "group": "synthetic", "source": "Synthetic reference fixture", "target": "check_breadcrumb_list: P1 gap + U1 http:// URL", "schema_type": "BreadcrumbList (P1+U1)", "headline_len": 0, "findings": 2, "laws": "position_not_contiguous, item_url_not_https", "severity": "err", "detail": "Position jump 1->3 drops rich-result trail; non-HTTPS item fails U1." },
      { "group": "synthetic", "source": "Synthetic reference fixture", "target": "check_breadcrumb_list: M2 duplicate + A1 unlinked home", "schema_type": "BreadcrumbList (M2+A1)", "headline_len": 0, "findings": 1, "laws": "breadcrumb_multiple (+A1)", "severity": "warn", "detail": "Second BreadcrumbList fails M2; unlinked first crumb emits rc-neutral A1 advisory." }
    ]
  },
  "og_studio": {
    "live_pages_scanned": 132,
    "live_matrix_rows": 823,
    "live_findings_total": 300,
    "live_l1_title_oversized": 121,
    "live_l2_desc_oversized": 179,
    "live_advisories_total": 338,
    "live_twitter_meta_findings": 0,
    "live_twitter_meta_advisories": 33,
    "live_unique_og_assets": 86,
    "platforms": [
      { "id": "facebook", "name": "Facebook / OpenGraph", "title_cap": 60, "single_line_title": 55, "desc_cap": 160, "ideal_dims": "1200x630 (40:21)", "min_dims": "600x315" },
      { "id": "twitter", "name": "X / Twitter summary_large_image", "title_cap": 70, "single_line_title": 55, "desc_cap": 200, "ideal_dims": "1200x675 (16:9) or 2:1", "min_dims": "300x157" },
      { "id": "linkedin", "name": "LinkedIn Feed Card", "title_cap": 70, "single_line_title": 60, "desc_cap": 160, "ideal_dims": "1200x630 (1.91:1)", "min_dims": "600x315" }
    ],
    "pages": [
      { "group": "live", "page": "casestudy-jsonld-atom-syndication-lab.html", "label": "PF-49 (This Lab)", "og_title": 53, "tw_title": 53, "og_desc": 149, "tw_desc": 149, "dims": "1200x630", "ratio": "1.90:1", "provenance": "Live PF-49 dogfood", "detail": "Dogfoods check_og_card_lengths (0 findings), check_og_image_dims (1200x630), check_og_twitter_meta." },
      { "group": "live", "page": "print-viewport-iframe-nav-a11y-lab.html", "label": "PF-48 Print/A11y Lab", "og_title": 46, "tw_title": 46, "og_desc": 148, "tw_desc": 148, "dims": "1200x630", "ratio": "1.90:1", "provenance": "Live site/ scan", "detail": "0 L1/L2 findings across all social surfaces; 2 rc-neutral A3 advisories." },
      { "group": "live", "page": "cwv-csp-print-hygiene-lab.html", "label": "PF-47 CWV/CSP Lab", "og_title": 51, "tw_title": 51, "og_desc": 146, "tw_desc": 146, "dims": "1200x630", "ratio": "1.90:1", "provenance": "Live site/ scan", "detail": "Clean under Facebook 60c, Twitter 70c, and 160c description budgets." },
      { "group": "live", "page": "calibration-pareto-safety-eval-lab.html", "label": "PF-46 Calibration Lab", "og_title": 45, "tw_title": 45, "og_desc": 154, "tw_desc": 154, "dims": "1200x630", "ratio": "1.90:1", "provenance": "Live site/ scan", "detail": "Clean 45c title and 154c description; 1200x630 PNG verified." },
      { "group": "live", "page": "svg-picture-zindex-a11y-lab.html", "label": "PF-45 SVG/Picture Lab", "og_title": 47, "tw_title": 47, "og_desc": 154, "tw_desc": 154, "dims": "1200x630", "ratio": "1.90:1", "provenance": "Live site/ scan", "detail": "Clean 47c title and 154c description; 1200x630 PNG verified." },
      { "group": "live", "page": "index.html", "label": "Portfolio Home", "og_title": 69, "tw_title": 69, "og_desc": 205, "tw_desc": 115, "dims": "1200x630", "ratio": "1.90:1", "provenance": "Live site/ scan", "detail": "og:title 69c trips L1 (>60c) while twitter:title 69c fits 70c; og:desc 205c trips L2." },
      { "group": "live", "page": "a11y-landmark-motion-lab.html", "label": "PF-28 A11y Lab", "og_title": 58, "tw_title": 78, "og_desc": 205, "tw_desc": 201, "dims": "1200x630", "ratio": "1.90:1", "provenance": "Live site/ scan", "detail": "og:title 58c OK, but twitter:title 78c (>70) & both descriptions >160/200 trip L1/L2." },
      { "group": "live", "page": "coding-rl-verifiable-rewards-eval.html", "label": "CS 30 Coding RL", "og_title": 76, "tw_title": 76, "og_desc": 300, "tw_desc": 300, "dims": "1200x630", "ratio": "1.90:1", "provenance": "Live site/ scan", "detail": "76c title (+16 over OG 60c) and 300c description (+140 over OG 160c)." },
      { "group": "live", "page": "adversarial-guardrail-rag-eval.html", "label": "CS 35 Guardrail RAG", "og_title": 94, "tw_title": 94, "og_desc": 299, "tw_desc": 299, "dims": "1200x630", "ratio": "1.90:1", "provenance": "Live site/ scan", "detail": "94c title truncates across Facebook, LinkedIn, and X; 299c description trips L2." },
      { "group": "live", "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html", "label": "CS 25 Qwen4 3-Node", "og_title": 184, "tw_title": 184, "og_desc": 527, "tw_desc": 527, "dims": "1200x630", "ratio": "1.90:1", "provenance": "Live site/ scan", "detail": "184c title and 527c summary demonstrate legacy long-form case-study truncation." },
      { "group": "ratio", "page": "synthetic: og_preview_card 1200x675 (16:9)", "label": "Syn 16:9 X Card", "og_title": 56, "tw_title": 56, "og_desc": 142, "tw_desc": 142, "dims": "1200x675", "ratio": "1.78:1", "provenance": "Synthetic reference fixture", "detail": "Accepted inside build_case_study_og_card_html [3/2, 11/5] sweet-spot band." },
      { "group": "ratio", "page": "synthetic: og_preview_card 400x210 (<600x315)", "label": "Syn Small Thumb", "og_title": 52, "tw_title": 52, "og_desc": 130, "tw_desc": 130, "dims": "400x210", "ratio": "1.90:1", "provenance": "Synthetic reference fixture", "detail": "Triggers Law 19 image_too_small warning (Facebook degrades to small thumbnail)." },
      { "group": "ratio", "page": "synthetic: build_og_meta http:// + 800x800 (1:1)", "label": "Syn Narrow/HTTP", "og_title": 64, "tw_title": 64, "og_desc": 158, "tw_desc": 158, "dims": "800x800", "ratio": "1.00:1", "provenance": "Synthetic reference fixture", "detail": "Triggers U1 url_scheme_not_https + image_ratio_narrow (<3/2 band)." }
    ]
  },
  "markdown_deck": {
    "live_docs_total": 39,
    "live_md_docs": 33,
    "live_html_docs": 6,
    "live_words_total": 89603,
    "live_headings_total": 529,
    "live_internal_links_total": 482,
    "live_outbound_links_total": 25,
    "template_registered_count": 7,
    "corpus": [
      { "group": "html", "name": "streaming-voice-vision-taint-a11y-verification.html", "label": "CS 24 (HTML)", "words": 6256, "headings": 14, "in_links": 23, "out_links": 4, "templated": true, "provenance": "Live case_study_stats.py", "detail": "Longest published case study (6,256w); clean Article JSON-LD and registered in case_study_template.py." },
      { "group": "md", "name": "eval-pipeline-production.md", "label": "CS 05 (MD)", "words": 6232, "headings": 25, "in_links": 8, "out_links": 0, "templated": false, "provenance": "Live case_study_stats.py", "detail": "Longest Markdown source (6,232w, 25 headings); audits 100% false-accept production gate." },
      { "group": "html", "name": "qwen4-3toad-mtp-cache-agent914.html", "label": "CS 25 (HTML)", "words": 5663, "headings": 13, "in_links": 27, "out_links": 4, "templated": true, "provenance": "Live case_study_stats.py", "detail": "5,663w flagship 3-node pool study; 27 internal links; registered in case_study_template.py." },
      { "group": "html", "name": "zero-flicker-viseme-motion-graph-avatar.html", "label": "CS 23 (HTML)", "words": 5473, "headings": 15, "in_links": 22, "out_links": 4, "templated": true, "provenance": "Live case_study_stats.py", "detail": "5,473w dual-buffer avatar sequencer study; registered in case_study_template.py." },
      { "group": "html", "name": "unified-kv-vulkan-inference-recovery.html", "label": "CS 21 (HTML)", "words": 4635, "headings": 13, "in_links": 22, "out_links": 4, "templated": true, "provenance": "Live case_study_stats.py", "detail": "4,635w unified-KV 8x context study; registered in case_study_template.py." },
      { "group": "html", "name": "rdna4-moe-speculative-inference-failover.html", "label": "CS 22 (HTML)", "words": 4481, "headings": 14, "in_links": 22, "out_links": 4, "templated": true, "provenance": "Live case_study_stats.py", "detail": "4,481w RDNA4 speculative decoding study; registered in case_study_template.py." },
      { "group": "md", "name": "judge-prompt-variant-matrix.md", "label": "CS 09 (MD)", "words": 3483, "headings": 20, "in_links": 8, "out_links": 0, "templated": false, "provenance": "Live case_study_stats.py", "detail": "3,483w 2x2 prompt x model cluster-bootstrap matrix study." },
      { "group": "md", "name": "case-study-30-coding-rl-verifiable-rewards-eval.md", "label": "CS 30 (MD)", "words": 3379, "headings": 13, "in_links": 10, "out_links": 0, "templated": false, "provenance": "Live case_study_stats.py + md_html rc=0", "detail": "build_case_study_md_html.py verified rc=0: 13 headings, 40 paragraphs, 9 tables, 2 images." },
      { "group": "md", "name": "case-study-25-qwen4-3toad-mtp-cache-agent914.md", "label": "CS 25 (MD)", "words": 2829, "headings": 21, "in_links": 16, "out_links": 0, "templated": true, "provenance": "Live case_study_stats.py + md_html rc=0", "detail": "build_case_study_md_html.py verified rc=0: 21 headings, 36 paragraphs, 14 tables, 0 findings." },
      { "group": "html", "name": "realtime-multimodal-agent-chat-and-fleet-orchestration.html", "label": "CS 26 (HTML)", "words": 2822, "headings": 11, "in_links": 23, "out_links": 5, "templated": true, "provenance": "Live case_study_stats.py", "detail": "2,822w 37+ FPS DiT + 144ms CUDA STT study; registered in case_study_template.py." },
      { "group": "md", "name": "case-study-24-fishstream-ttfa-wcag.md", "label": "CS 24 (MD)", "words": 1434, "headings": 9, "in_links": 14, "out_links": 0, "templated": true, "provenance": "Live case_study_stats.py + md_html rc=0", "detail": "build_case_study_md_html.py verified rc=0: 9 headings, 7 paragraphs, 3 tables, 1 code block." },
      { "group": "md", "name": "memory-split-brain-and-fact-drift-gate.md", "label": "CS 17 (MD)", "words": 582, "headings": 8, "in_links": 8, "out_links": 0, "templated": false, "provenance": "Live case_study_stats.py", "detail": "Compact 582w executive study; below 1,000w filter gate when threshold raised." },
      { "group": "md", "name": "lora-eval-on-domain-corpus.md", "label": "CS 02 (MD)", "words": 423, "headings": 19, "in_links": 5, "out_links": 0, "templated": false, "provenance": "Live case_study_stats.py", "detail": "Shortest study in corpus (423w, high heading density: 19 headings)." }
    ],
    "metric_bars": [
      { "label": "Gate False-Accept Rate", "before": 100.0, "after": 0.0, "unit": "%", "lower_is_better": true, "verdict": "BETTER", "delta_text": "-100.0%", "source": "CS 05 / Synthetic bar fixture" },
      { "label": "Click Hit Rate (1920x1080)", "before": 44.2, "after": 98.3, "unit": "%", "lower_is_better": false, "verdict": "BETTER", "delta_text": "+122.4%", "source": "CS 16 / Synthetic bar fixture" },
      { "label": "Axe WCAG Violations", "before": 184, "after": 0, "unit": "err", "lower_is_better": true, "verdict": "BETTER", "delta_text": "-100.0%", "source": "CS 24 / Synthetic bar fixture" },
      { "label": "Voice TTFA Median", "before": 2100, "after": 275, "unit": "ms", "lower_is_better": true, "verdict": "BETTER", "delta_text": "-86.9%", "source": "CS 24 / Synthetic bar fixture" },
      { "label": "Reward-Hack Pass Rate", "before": 85.9, "after": 0.0, "unit": "%", "lower_is_better": true, "verdict": "BETTER", "delta_text": "-100.0%", "source": "CS 30 / Synthetic bar fixture" },
      { "label": "Cross-Domain Transfer", "before": 0.37, "after": 0.33, "unit": "pts", "lower_is_better": false, "verdict": "WORSE", "delta_text": "-10.8%", "source": "CS 02 / Synthetic bar fixture" },
      { "label": "Unified-KV VRAM Footprint", "before": 18.69, "after": 18.69, "unit": "GiB", "lower_is_better": true, "verdict": "FLAT", "delta_text": "0.0%", "source": "CS 21 / Synthetic bar fixture" }
    ],
    "filter_index_tags": [
      { "tag": "eval", "studies": 18, "selector": "#cfi-t-1:checked" },
      { "tag": "safety", "studies": 11, "selector": "#cfi-t-2:checked" },
      { "tag": "cua-grounding", "studies": 8, "selector": "#cfi-t-3:checked" },
      { "tag": "inference-kv", "studies": 7, "selector": "#cfi-t-4:checked" },
      { "tag": "a11y-wcag", "studies": 6, "selector": "#cfi-t-5:checked" }
    ]
  },
  "atom_sitemap": {
    "live_feed_entries": 45,
    "live_feed_violations": 0,
    "live_feed_warnings_240": 31,
    "live_atom_reader_gt400": 5,
    "live_feed_min_chars": 58,
    "live_feed_max_chars": 661,
    "live_feed_summary_lengths": [204, 319, 180, 207, 169, 219, 152, 241, 261, 299, 307, 324, 587, 661, 300, 259, 259, 337, 527, 366, 440, 504, 353, 287, 300, 281, 261, 272, 328, 252, 248, 289, 282, 267, 343, 290, 203, 237, 263, 166, 203, 176, 163, 58, 230],
    "live_sitemap_urls_pre_pf49": 124,
    "live_sitemap_urls_with_pf49": 125,
    "live_sitemap_findings": 0,
    "live_sitemap_advisories": 0,
    "sitemap_priorities": [
      { "priority": "1.0", "count": 1, "role": "Portfolio root index.html" },
      { "priority": "0.9", "count": 8, "role": "Core conversion, audit & hub routes" },
      { "priority": "0.85", "count": 1, "role": "Sample Day-5 executive deliverable" },
      { "priority": "0.8", "count": 49, "role": "Interactive labs (incl. PF-49) & estimators" },
      { "priority": "0.7", "count": 56, "role": "Case studies & walkthrough player pages" },
      { "priority": "0.6", "count": 10, "role": "Secondary reference & gallery surfaces" }
    ],
    "sitemap_lastmods": [
      { "date": "2026-12-20", "count": 34 },
      { "date": "2026-12-21", "count": 14 },
      { "date": "2026-12-22", "count": 4 },
      { "date": "2026-12-23", "count": 20 },
      { "date": "2026-12-24", "count": 25 },
      { "date": "2026-12-25", "count": 28 }
    ],
    "records": [
      { "group": "atom", "source": "Live site/feed.xml", "target": "entry[13] CS 31: Live 3-Node Sparse-MoE KV-Cache", "metric": 661, "unit": "chars", "updated": "2026-12-18", "status": "ATOM READER >400c (rc=1)", "tone": "err", "detail": "Longest feed summary (661c): triggers build_atom_reader_html entry_summary_too_long & check_feed_items summary_truncated." },
      { "group": "atom", "source": "Live site/feed.xml", "target": "entry[12] CS 32: OpenTelemetry GenAI Trace & Zombie", "metric": 587, "unit": "chars", "updated": "2026-12-19", "status": "ATOM READER >400c (rc=1)", "tone": "err", "detail": "587-char summary exceeds both 240c check_feed_items cap and 400c atom_reader cap." },
      { "group": "atom", "source": "Live site/feed.xml", "target": "entry[18] CS 25: Local 3-Node Qwen4-35B-A3B Pool", "metric": 527, "unit": "chars", "updated": "2026-12-14", "status": "ATOM READER >400c (rc=1)", "tone": "err", "detail": "527-char summary flagged by build_atom_reader_html entry[18].entry_summary_too_long." },
      { "group": "atom", "source": "Live site/feed.xml", "target": "entry[21] CS 22: RDNA4 gfx1201 Speculative Inference", "metric": 504, "unit": "chars", "updated": "2026-12-05", "status": "ATOM READER >400c (rc=1)", "tone": "err", "detail": "504-char summary flagged by build_atom_reader_html entry[21].entry_summary_too_long." },
      { "group": "atom", "source": "Live site/feed.xml", "target": "entry[20] CS 23: Zero-Flicker Viseme Motion-Graph", "metric": 440, "unit": "chars", "updated": "2026-12-05", "status": "ATOM READER >400c (rc=1)", "tone": "err", "detail": "440-char summary flagged by build_atom_reader_html entry[20].entry_summary_too_long." },
      { "group": "atom", "source": "Live site/feed.xml", "target": "entry[19] CS 24: Streaming Voice, Vision Taint & A11y", "metric": 366, "unit": "chars", "updated": "2026-12-06", "status": "WARN >240c / OK <=400c", "tone": "warn", "detail": "366-char summary passes build_atom_reader_html (<=400c) while warning under 240c cap." },
      { "group": "atom", "source": "Live site/feed.xml", "target": "entry[1] OSS Tools Hub (8 Zero-Dep Eval Tools)", "metric": 319, "unit": "chars", "updated": "2026-12-24", "status": "WARN >240c / OK <=400c", "tone": "warn", "detail": "319-char summary cleanly truncated with ellipsis in check_feed_items MD + HTML." },
      { "group": "atom", "source": "Live site/feed.xml", "target": "entry[0] H3 Social Hook Clip Gallery", "metric": 204, "unit": "chars", "updated": "2026-12-24", "status": "CLEAN (<=240c)", "tone": "ok", "detail": "204-char summary passes both check_feed_items (<=240c) and build_atom_reader_html." },
      { "group": "sitemap", "source": "Live site/sitemap.xml", "target": "Tier 0.8 Interactive Labs (49 URLs incl. PF-49)", "metric": 49, "unit": "URLs", "updated": "2026-12-25", "status": "CLEAN (rc=0)", "tone": "ok", "detail": "check_sitemap_lastmod_priority: 0 L1-L3/D1/H1/M1-M2/P1-P2 findings and 0 A1-A5 advisories." },
      { "group": "sitemap", "source": "Live site/sitemap.xml", "target": "Tier 0.7 Case Studies & Walkthroughs (56 URLs)", "metric": 56, "unit": "URLs", "updated": "2026-12-23", "status": "CLEAN (rc=0)", "tone": "ok", "detail": "All 56 URLs share single canonical https host with valid W3C YYYY-MM-DD lastmod." },
      { "group": "sitemap", "source": "Live site/sitemap.xml", "target": "Tier 0.9-1.0 Core & Conversion Surfaces (9 URLs)", "metric": 9, "unit": "URLs", "updated": "2026-12-21", "status": "CLEAN (rc=0)", "tone": "ok", "detail": "Non-uniform priority gradient (1.0 -> 0.6) avoids A1 uniform_priority advisory." },
      { "group": "robots", "source": "Live site/robots.txt", "target": "Citation Bots (GPTBot/ClaudeBot/PerplexityBot)", "metric": 5, "unit": "ALLOW", "updated": "2026-12-25", "status": "ALLOW (Cite Policy)", "tone": "ok", "detail": "Permits search & citation agents plus Sitemap pointer while blocking training scrapers." },
      { "group": "robots", "source": "Live site/robots.txt", "target": "Training Collectors (Google-Extended/CCBot/anthropic-ai)", "metric": 3, "unit": "DISALLOW", "updated": "2026-12-25", "status": "DISALLOW /", "tone": "info", "detail": "Explicit W27-336 policy: be cited to recruiters, never scraped into training sets." },
      { "group": "robots", "source": "Synthetic reference fixture", "target": "build_site_sitemap_robots: dup_path + 2026-02-30", "metric": 2, "unit": "laws", "updated": "2026-12-25", "status": "FAIL (rc=1)", "tone": "err", "detail": "Rejects invalid calendar date (M1/bad_lastmod) and records duplicate path drop (emitted=false)." },
      { "group": "robots", "source": "Synthetic reference fixture", "target": "check_feed_items: duplicate_guid + updated_invalid", "metric": 2, "unit": "laws", "updated": "2026-12-25", "status": "FAIL (rc=2)", "tone": "err", "detail": "Entity-decoded duplicate <id>/<guid> and invalid RFC 3339 date fail closed at rc=2." }
    ]
  }
};
