// Static zero-CDN data bundle for site/og-jsonld-webvitals-rel-heading-css-lab.html (PF-58 / W121-2).
// Live disk counts, 7 read-only scripts/ CLI line/byte totals (2,522L / 106,231B), and live
// pre-PF-58 site-audit censuses measured 2026-12-25 across 141 HTML pages and 77 CSS files.
// Zero-hit laws (W330 X3 duration_conflict, W337 E1/E2/A2/A3, W338 F1/F2/A3) and interactive
// duration/budget/cap probes are explicitly labeled as synthetic contract probes.
window.OG_JSONLD_WEBVITALS_REL_HEADING_CSS_DATA = {
  "schema": "l3-portfolio/og-jsonld-webvitals-rel-heading-css-lab-data/v1",
  "feature_id": "PF-58",
  "wave": "W121-2",
  "measured_date": "2026-12-25",
  "pii_paths": 0,
  "n_scripts_wired": 7,
  "scripts_lines_total": 2522,
  "scripts_bytes_total": 106231,
  "coverage_baseline": {
    "inner_scripts_min_floor": 211,
    "inner_scripts_live_count": 216,
    "tools_min_floor": 256,
    "tools_live_count": 372,
    "outer_scripts_min_floor": 103,
    "outer_scripts_live_count": 135,
    "site_html_baseline_pre_pf58": 141,
    "site_css_baseline_pre_pf58": 77
  },
  "provenance": {
    "live_site": "Live disk and site scans measured 2026-12-25 across the pre-PF-58 141-page site/ corpus and 77 CSS stylesheets (>= 211 inner scripts/ CLIs [live 216+], >= 256 tools/ CLIs [live 372], >= 103 outer l3-portfolio/scripts/ CLIs [live 135]): W330 og_jsonld_parity_cli (141 scanned, 133 public sitemap-mapped, 8 draft, 0 unmapped locs; 25 og:video pages, 17 VideoObject pages / 99 nodes, 4 pages with both -> 24 blocking findings [3 X1 og_video_unpaired, 21 X2 video_card_without_schema], 0 X3 duration_conflict, 14 X4 poster_stale advisories, 0 twitter:player tags), W331 webvitals_budget_emitter_cli (141 pages, default 300 KiB total / 125 KiB script -> 76 findings [53 script_over_budget, 23 total_over_budget], 78/141 pass both, maxima total 1269 / image 543 / script 492 / document 263 / stylesheet 204 KiB; --ratchet +10% emits 1396 KiB total / 542 KiB script budget.json; 140 third-party count = 1 canonical HTTPS link per page, 0 CDN assets), W337 check_ext_link_rel (141 pages, 2,687 anchors, 213 target=_blank across 36 pages, 82 external plain, 0 E1/E2 blocking findings, 213 A1 noopener_only advisories), W335 check_heading_jump_report (141 files, 2 h1->h3 jumps across 2 files, 4 no_h1 census files, h6 never used), W338 check_css_var_usage (77 CSS files, 1,223 declared CSS tokens, 98 outside-CSS tokens, 11,190 reference sites [10,454 local / 726 cross-file across 17 files / 10 outside-CSS / 0 dangling], 0 F1/F2 findings, 736 advisories, 4 dead-in-CSS tokens), plus check_og_image_dims (95 unique assets, PF-58 1200x630 PNG clean_strict) and check_og_twitter_meta (141 scanned, 1 fragment skipped, 0 M1-M4 errors).",
    "synthetic_probes": "Every zero-hit contract law (W330 X3 duration_conflict, W337 E1/E2/A2/A3, W338 F1/F2/A3), the View 01 interactive og:video:duration seconds vs ISO-8601 VideoObject window probe, the View 02 interactive total KiB ceiling sweep, the View 03 blank-link advisory cap sweep, and the View 04 cross-file coupling cap sweep are explicitly labeled as deterministic synthetic contract probes."
  },
  "clis": [
    {
      "name": "og_jsonld_parity_cli.py",
      "dir": "scripts",
      "wave": "W330",
      "view": "og-jsonld-parity-lab",
      "lines": 427,
      "bytes": 20438,
      "provenance": "Live W330 scan (133 public / 8 draft: 3 X1, 21 X2, 0 X3, 14 X4)",
      "role": "Cross-namespace parity between OpenGraph/Twitter video cards (og:video, og:video:duration, og:image) and same-page schema.org VideoObject JSON-LD (contentUrl, embedUrl, duration, thumbnailUrl).",
      "cmd": "python3 scripts/og_jsonld_parity_cli.py --site site --sitemap site/sitemap.xml --quiet"
    },
    {
      "name": "check_og_image_dims.py",
      "dir": "scripts",
      "wave": "W405",
      "view": "og-jsonld-parity-lab",
      "lines": 407,
      "bytes": 16918,
      "provenance": "Live binary header probe (95 unique assets; PF-58 1200x630 PNG clean_strict)",
      "role": "Strict SFW binary-header image dimension verifier (PNG IHDR, WebP VP8/VP8X, JPEG SOF, SVG viewBox) enforcing G1-G9 hi-res 1200x630, ratio ~1.91:1, and crawler-safe extension laws.",
      "cmd": "python3 scripts/check_og_image_dims.py --page og-jsonld-webvitals-rel-heading-css-lab.html"
    },
    {
      "name": "check_og_twitter_meta.py",
      "dir": "scripts",
      "wave": "W343",
      "view": "og-jsonld-parity-lab",
      "lines": 360,
      "bytes": 13607,
      "provenance": "Live W343 scan (141 scanned, 1 fragment skipped, 0 M1-M4 errors, clean=true)",
      "role": "Verifies Open Graph (og:title, og:description, og:image), Twitter card validity (M2/M3), and absolute HTTPS canonical links (M4) with rc-neutral fallback advisories.",
      "cmd": "python3 scripts/check_og_twitter_meta.py"
    },
    {
      "name": "webvitals_budget_emitter_cli.py",
      "dir": "scripts",
      "wave": "W331",
      "view": "webvitals-budget-lab",
      "lines": 288,
      "bytes": 13423,
      "provenance": "Live W331 scan (141p: 76 default findings; --ratchet emits 1396 KiB budget.json)",
      "role": "Reuses W249 eager/deferred classification to bucket per-page HTML/CSS/JS/image/media/font bytes into Lighthouse resourceSizes and emit a machine-readable budget.json artifact.",
      "cmd": "python3 scripts/webvitals_budget_emitter_cli.py --site site --ratchet --json"
    },
    {
      "name": "check_ext_link_rel.py",
      "dir": "scripts",
      "wave": "W337",
      "view": "ext-rel-heading-jump-lab",
      "lines": 340,
      "bytes": 13886,
      "provenance": "Live W337 scan (141p, 2,687 anchors, 213 blank: 0 E1/E2, 213 A1 noopener_only)",
      "role": "Classifies every target=_blank anchor across the noopener x noreferrer pair matrix (both, noopener_only, noreferrer_only, neither, conflict), catching duplicate tokens (E2) and non-canonical casing (A3).",
      "cmd": "python3 scripts/check_ext_link_rel.py --root site"
    },
    {
      "name": "check_heading_jump_report.py",
      "dir": "scripts",
      "wave": "W335",
      "view": "ext-rel-heading-jump-lab",
      "lines": 299,
      "bytes": 11073,
      "provenance": "Live W335 scan (141 files: 2 h1->h3 jumps, 4 no_h1 census files, h6=0)",
      "role": "Corpus-level h1-h6 heading jump pair report (J1) and heading-level usage census (L1), isolating skipped levels while deferring no_h1 pages to census-only.",
      "cmd": "python3 scripts/check_heading_jump_report.py --root site --json"
    },
    {
      "name": "check_css_var_usage.py",
      "dir": "scripts",
      "wave": "W338",
      "view": "css-var-usage-graph-lab",
      "lines": 401,
      "bytes": 16886,
      "provenance": "Live W338 scan (77 CSS, 1,223 tokens, 11,190 refs: 0 F1/F2, 726 A1, 10 A2)",
      "role": "Per-file declared-vs-referenced CSS custom-property ledger resolving var(--x) sites across local, cross-file (A1), HTML/JS outside-CSS (A2), fallback-only (A3), dangling (F1), and conditional @media/@supports scope gaps (F2).",
      "cmd": "python3 scripts/check_css_var_usage.py --root site"
    }
  ],
  "og_parity": {
    "census": {
      "pages_scanned": 141,
      "public_pages": 133,
      "draft_pages": 8,
      "unmapped_locs": 0,
      "pages_with_og_video": 25,
      "pages_with_video_nodes": 17,
      "pages_with_both": 4,
      "pages_with_og_video_duration": 0,
      "pages_with_twitter_player": 0,
      "declared_videos_public": 25,
      "video_nodes_public": 99,
      "blocking": 24,
      "advisory": 14,
      "x1_count": 3,
      "x2_count": 21,
      "x3_count": 0,
      "x4_count": 14,
      "og_twitter_clean": true,
      "og_twitter_advisories": 33,
      "og_unique_assets": 95
    },
    "laws": [
      {
        "code": "X1",
        "name": "og_video_unpaired",
        "severity": "error",
        "live_hits": 3,
        "provenance": "Live site-audit (W330)",
        "detail": "Declared og:video basename matches no VideoObject contentUrl or embedUrl on the same page (overhaul clip-mismatch hazard)."
      },
      {
        "code": "X2",
        "name": "video_card_without_schema",
        "severity": "error",
        "live_hits": 21,
        "provenance": "Live site-audit (W330)",
        "detail": "Public page declares og:video or og:video:secure_url but emits zero VideoObject JSON-LD nodes."
      },
      {
        "code": "X3",
        "name": "duration_conflict",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe (0 live og:video:duration tags)",
        "detail": "Integer og:video:duration seconds falls outside the [min, max] ISO-8601 duration band of same-page VideoObject nodes."
      },
      {
        "code": "X4",
        "name": "poster_stale",
        "severity": "advisory",
        "live_hits": 14,
        "provenance": "Live site-audit (W330 advisory)",
        "detail": "Page og:image basename differs from VideoObject thumbnailUrl (expected for branded 1200x630 social PNG cards; rc=1 only under --strict)."
      },
      {
        "code": "TAXIS",
        "name": "twitter_player_census",
        "severity": "census",
        "live_hits": 0,
        "provenance": "Live site-audit (W330 census)",
        "detail": "Counts pages carrying twitter:player so future player-card rollouts cannot silently desync from VideoObject embedUrl."
      }
    ],
    "both_pages": [
      {
        "page": "index.html",
        "declared_videos": 1,
        "video_nodes": 25,
        "status": "PAIRED",
        "law": "X4 advisory only",
        "detail": "og:video basename matches one of 25 VideoObject nodes; branded OG card differs from thumbnailUrl (X4)."
      },
      {
        "page": "coordinate-ruler-perceptual-gate.html",
        "declared_videos": 1,
        "video_nodes": 1,
        "status": "X1 UNPAIRED",
        "law": "X1 + X4",
        "detail": "og:video basename cs16-cua-grounding-30s.mp4 matches no VideoObject contentUrl/embedUrl on this page."
      },
      {
        "page": "mcp-firewall-scan-walkthrough.html",
        "declared_videos": 1,
        "video_nodes": 1,
        "status": "X1 UNPAIRED",
        "law": "X1 + X4",
        "detail": "og:video basename mcp-firewall-scan-h3-hook-12s.mp4 matches no VideoObject contentUrl/embedUrl on this page."
      },
      {
        "page": "otel-genai-trace-silent-zombie.html",
        "declared_videos": 1,
        "video_nodes": 1,
        "status": "X1 UNPAIRED",
        "law": "X1 + X4",
        "detail": "og:video basename otel-genai-trace-silent-zombie-30s.mp4 matches no VideoObject contentUrl/embedUrl on this page."
      }
    ],
    "x2_pages": [
      "adversarial-guardrail-rag-eval.html",
      "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
      "case-studies/qwen4-3toad-mtp-cache-agent914.html",
      "case-studies/rdna4-moe-speculative-inference-failover.html",
      "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
      "case-studies/streaming-voice-vision-taint-a11y-verification.html",
      "case-studies/unified-kv-vulkan-inference-recovery.html",
      "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
      "coding-rl-verifiable-rewards-eval.html",
      "eval-benchmark-reproducibility.html",
      "eval-monitor-studio.html",
      "eval-pipeline-production.html",
      "jepa-vs-llm-eval-translation-matrix.html",
      "jepa-world-model-latent-prediction-eval.html",
      "lora-eval-on-domain-corpus.html",
      "meta-mcp-tool-discovery-firewall.html",
      "multi-agent-falsification-gates.html",
      "proof-matrix.html",
      "safety-eval-pipeline.html",
      "test-time-compute-memory-eval.html",
      "test-time-compute-verifier-eval.html"
    ],
    "x4_pages": [
      "agent-zombie-trace-walkthrough.html",
      "architecture-map.html",
      "coordinate-ruler-perceptual-gate.html",
      "index.html",
      "jepa-occlusion-probe-walkthrough.html",
      "judge-drift-check-walkthrough.html",
      "judge-drift-kappa-demo.html",
      "kv-slo-simulator.html",
      "mcp-firewall-scan-walkthrough.html",
      "oss-tools-hub.html",
      "otel-genai-trace-silent-zombie.html",
      "rag-attack-matrix.html",
      "rag-injection-fuzz-walkthrough.html",
      "videos.html"
    ],
    "duration_probe_nodes": [
      {
        "label": "Hook Clip (PT12S)",
        "iso": "PT12S",
        "seconds": 12
      },
      {
        "label": "Explainer (PT30S)",
        "iso": "PT30S",
        "seconds": 30
      },
      {
        "label": "Intro Reel (PT97S)",
        "iso": "PT1M37S",
        "seconds": 97
      }
    ]
  },
  "webvitals": {
    "summary": {
      "page_count": 141,
      "default_total_kb": 300,
      "default_script_kb": 125,
      "default_findings_total": 76,
      "script_over_budget": 53,
      "total_over_budget": 23,
      "pages_pass_total_300": 118,
      "pages_pass_script_125": 88,
      "pages_pass_both": 78,
      "third_party_requests_total": 140,
      "third_party_max_per_page": 1,
      "third_party_note": "1 per page from absolute https:// canonical <link>; 0 external CDN scripts, CSS, images, or fonts.",
      "ratchet_margin": 0.1
    },
    "categories": [
      {
        "resourceType": "document",
        "max_kb": 263,
        "ratchet_kb": 290,
        "default_kb": null,
        "note": "Page HTML document bytes (peak: index.html)"
      },
      {
        "resourceType": "stylesheet",
        "max_kb": 204,
        "ratchet_kb": 225,
        "default_kb": null,
        "note": "Eager CSS bytes (peak: index.html)"
      },
      {
        "resourceType": "script",
        "max_kb": 492,
        "ratchet_kb": 542,
        "default_kb": 125,
        "note": "Eager JS bytes (peak: seo-route-budget-observatory.html)"
      },
      {
        "resourceType": "image",
        "max_kb": 543,
        "ratchet_kb": 598,
        "default_kb": null,
        "note": "Eager above-fold images (peak: index.html)"
      },
      {
        "resourceType": "media",
        "max_kb": 0,
        "ratchet_kb": 0,
        "default_kb": null,
        "note": "0 KiB eager media (preload=none enforced site-wide)"
      },
      {
        "resourceType": "font",
        "max_kb": 0,
        "ratchet_kb": 0,
        "default_kb": null,
        "note": "0 KiB webfont bloat (system font stack)"
      },
      {
        "resourceType": "other",
        "max_kb": 0,
        "ratchet_kb": 0,
        "default_kb": null,
        "note": "0 KiB unclassified eager payloads"
      },
      {
        "resourceType": "total",
        "max_kb": 1269,
        "ratchet_kb": 1396,
        "default_kb": 300,
        "note": "Full eager navigation transfer (peak: index.html)"
      }
    ],
    "pages": [
      {
        "page": "index.html",
        "doc": 263,
        "css": 204,
        "js": 261,
        "img": 543,
        "total": 1269,
        "tp": 1,
        "group": "over"
      },
      {
        "page": "otel-genai-trace-silent-zombie.html",
        "doc": 27,
        "css": 115,
        "js": 422,
        "img": 97,
        "total": 660,
        "tp": 1,
        "group": "over"
      },
      {
        "page": "videos.html",
        "doc": 194,
        "css": 27,
        "js": 110,
        "img": 254,
        "total": 584,
        "tp": 1,
        "group": "over"
      },
      {
        "page": "seo-route-budget-observatory.html",
        "doc": 30,
        "css": 31,
        "js": 492,
        "img": 0,
        "total": 553,
        "tp": 1,
        "group": "over"
      },
      {
        "page": "jsonld-social-schema-lab.html",
        "doc": 27,
        "css": 29,
        "js": 406,
        "img": 0,
        "total": 460,
        "tp": 1,
        "group": "over"
      },
      {
        "page": "a11y-landmark-motion-lab.html",
        "doc": 33,
        "css": 32,
        "js": 373,
        "img": 0,
        "total": 438,
        "tp": 1,
        "group": "over"
      },
      {
        "page": "oss-tools-hub.html",
        "doc": 183,
        "css": 118,
        "js": 68,
        "img": 26,
        "total": 394,
        "tp": 1,
        "group": "over"
      },
      {
        "page": "cli-mobile-telemetry-lab.html",
        "doc": 30,
        "css": 30,
        "js": 317,
        "img": 0,
        "total": 376,
        "tp": 1,
        "group": "over"
      },
      {
        "page": "web-governance-eval-lab.html",
        "doc": 33,
        "css": 33,
        "js": 296,
        "img": 0,
        "total": 362,
        "tp": 1,
        "group": "over"
      },
      {
        "page": "semantic-html-csp-lab.html",
        "doc": 33,
        "css": 32,
        "js": 295,
        "img": 0,
        "total": 359,
        "tp": 1,
        "group": "over"
      },
      {
        "page": "playground.html",
        "doc": 133,
        "css": 124,
        "js": 100,
        "img": 0,
        "total": 356,
        "tp": 1,
        "group": "over"
      },
      {
        "page": "adversarial-guardrail-rag-eval.html",
        "doc": 13,
        "css": 106,
        "js": 106,
        "img": 109,
        "total": 332,
        "tp": 1,
        "group": "over"
      },
      {
        "page": "eval-drift-judge-bias-explorer.html",
        "doc": 13,
        "css": 198,
        "js": 121,
        "img": 0,
        "total": 330,
        "tp": 1,
        "group": "over"
      },
      {
        "page": "visual-qa-viewport-lab.html",
        "doc": 34,
        "css": 30,
        "js": 264,
        "img": 0,
        "total": 328,
        "tp": 1,
        "group": "over"
      },
      {
        "page": "asset-budget-citation-lab.html",
        "doc": 31,
        "css": 32,
        "js": 254,
        "img": 0,
        "total": 316,
        "tp": 1,
        "group": "over"
      },
      {
        "page": "case-study-taxonomy-lab.html",
        "doc": 33,
        "css": 32,
        "js": 252,
        "img": 0,
        "total": 316,
        "tp": 1,
        "group": "over"
      },
      {
        "page": "decoy-roster-identity-gate.html",
        "doc": 33,
        "css": 101,
        "js": 0,
        "img": 0,
        "total": 134,
        "tp": 1,
        "group": "clean"
      },
      {
        "page": "multi-provider-quota-routing.html",
        "doc": 32,
        "css": 101,
        "js": 0,
        "img": 0,
        "total": 133,
        "tp": 1,
        "group": "clean"
      },
      {
        "page": "rag-fuzz-playground.html",
        "doc": 6,
        "css": 107,
        "js": 22,
        "img": 0,
        "total": 133,
        "tp": 1,
        "group": "clean"
      },
      {
        "page": "judge-prompt-variant-matrix.html",
        "doc": 31,
        "css": 101,
        "js": 0,
        "img": 0,
        "total": 131,
        "tp": 1,
        "group": "clean"
      }
    ]
  },
  "rel_heading": {
    "rel_summary": {
      "pages": 141,
      "anchors": 2687,
      "blank_links": 213,
      "pages_with_blank": 36,
      "external_plain_links": 82,
      "findings": 0,
      "advisories": 213,
      "rel_class": {
        "both": 0,
        "noopener_only": 213,
        "noreferrer_only": 0,
        "neither": 0,
        "conflict": 0
      },
      "clean": true
    },
    "rel_laws": [
      {
        "code": "E1",
        "name": "blank_neither_keyword",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe (0 live)",
        "detail": "target=_blank carries neither noopener nor noreferrer (tabnabbing vector)."
      },
      {
        "code": "E2",
        "name": "rel_duplicate_token",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe (0 live)",
        "detail": "Duplicate rel token multiset (e.g. rel=\"noopener noopener\") hides authoring intent."
      },
      {
        "code": "A1",
        "name": "noopener_only",
        "severity": "advisory",
        "live_hits": 213,
        "provenance": "Live site-audit (W337, 36 pages)",
        "detail": "window.opener is severed, but Referer header still leaks page path to third-party origins."
      },
      {
        "code": "A2",
        "name": "noreferrer_only",
        "severity": "advisory",
        "live_hits": 0,
        "provenance": "Synthetic contract probe (0 live)",
        "detail": "Spec-safe (noreferrer implies noopener), tracked separately from literal noopener pairs."
      },
      {
        "code": "A3",
        "name": "rel_token_case",
        "severity": "advisory",
        "live_hits": 0,
        "provenance": "Synthetic contract probe (0 live)",
        "detail": "Non-lowercase rel token casing (works per WHATWG, non-canonical house style)."
      }
    ],
    "top_blank_pages": [
      {
        "page": "proof-matrix.html",
        "anchors": 150,
        "blank": 33,
        "external_plain": 0
      },
      {
        "page": "index.html",
        "anchors": 317,
        "blank": 21,
        "external_plain": 0
      },
      {
        "page": "agent-index.html",
        "anchors": 60,
        "blank": 8,
        "external_plain": 2
      },
      {
        "page": "interview-mode.html",
        "anchors": 62,
        "blank": 8,
        "external_plain": 0
      },
      {
        "page": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "anchors": 28,
        "blank": 5,
        "external_plain": 0
      },
      {
        "page": "meta-mcp-tool-discovery-firewall.html",
        "anchors": 17,
        "blank": 5,
        "external_plain": 0
      },
      {
        "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "anchors": 31,
        "blank": 4,
        "external_plain": 0
      },
      {
        "page": "case-studies/rdna4-moe-speculative-inference-failover.html",
        "anchors": 26,
        "blank": 4,
        "external_plain": 0
      },
      {
        "page": "coordinate-ruler-perceptual-gate.html",
        "anchors": 16,
        "blank": 4,
        "external_plain": 0
      }
    ],
    "heading_summary": {
      "files": 141,
      "files_with_jumps": 2,
      "jumps": 2,
      "no_h1_files": 4,
      "levels_never_used": [
        6
      ]
    },
    "level_usage": [
      {
        "level": "h1",
        "files": 137
      },
      {
        "level": "h2",
        "files": 134
      },
      {
        "level": "h3",
        "files": 104
      },
      {
        "level": "h4",
        "files": 5
      },
      {
        "level": "h5",
        "files": 2
      },
      {
        "level": "h6",
        "files": 0
      }
    ],
    "heading_jumps": [
      {
        "file": "multi-agent-falsification-gates.html",
        "pair": "h1->h3",
        "line": 94,
        "headings": 21,
        "text": "Interactive - the claim-vs-verifier evidence graph",
        "absent": "h5, h6"
      },
      {
        "file": "rag-fuzz-multiturn-demo.html",
        "pair": "h1->h3",
        "line": 97,
        "headings": 10,
        "text": "The fuzz bench WARN / rc 1",
        "absent": "h2, h6"
      }
    ],
    "no_h1_files": [
      "h3-seam-lipsync-explorer.html",
      "kv-slo-cliff-explorer.html",
      "page.html",
      "rag-fuzz-payload-matrix-explorer.html"
    ]
  },
  "css_vars": {
    "summary": {
      "css_files": 77,
      "declared_tokens_css": 1223,
      "declared_tokens_outside_css": 98,
      "reference_sites": 11190,
      "local_sites": 10454,
      "cross_file_sites": 726,
      "outside_css_sites": 10,
      "dangling_sites": 0,
      "cross_file_sheets": 17,
      "local_only_sheets": 59,
      "findings": 0,
      "advisories": 736,
      "dead_in_css_tokens": 4,
      "clean": true
    },
    "laws": [
      {
        "code": "F1",
        "name": "dangling_no_fallback",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe (0 live)",
        "detail": "var(--x) declared on no surface and carrying no fallback -> invalid at computed-value time."
      },
      {
        "code": "F2",
        "name": "conditional_scope_gap",
        "severity": "error",
        "live_hits": 0,
        "provenance": "Synthetic contract probe (0 live)",
        "detail": "Token declared only inside @media/@supports/@container while referenced unconditionally outside."
      },
      {
        "code": "A1",
        "name": "resolved_cross_file",
        "severity": "advisory",
        "live_hits": 726,
        "provenance": "Live site-audit (W338, 17 sheets)",
        "detail": "Reference satisfied only by another CSS file (silent co-load order dependency)."
      },
      {
        "code": "A2",
        "name": "declared_outside_css",
        "severity": "advisory",
        "live_hits": 10,
        "provenance": "Live site-audit (W338, 3 sheets)",
        "detail": "Reference satisfied only by HTML style= attribute or JS setProperty (runtime coupling)."
      },
      {
        "code": "A3",
        "name": "fallback_only",
        "severity": "advisory",
        "live_hits": 0,
        "provenance": "Synthetic contract probe (0 live)",
        "detail": "Dangling CSS var carrying a fallback value (renders fallback, never design token)."
      }
    ],
    "cross_file_sheets": [
      {
        "file": "meta-mcp-firewall-sim.css",
        "declared": 0,
        "referenced": 15,
        "local": 0,
        "cross_file": 114,
        "outside_css": 0
      },
      {
        "file": "playground.css",
        "declared": 0,
        "referenced": 17,
        "local": 0,
        "cross_file": 110,
        "outside_css": 0
      },
      {
        "file": "ot-span.css",
        "declared": 1,
        "referenced": 16,
        "local": 1,
        "cross_file": 105,
        "outside_css": 0
      },
      {
        "file": "edb.css",
        "declared": 0,
        "referenced": 10,
        "local": 0,
        "cross_file": 66,
        "outside_css": 1
      },
      {
        "file": "gf-atk.css",
        "declared": 0,
        "referenced": 12,
        "local": 0,
        "cross_file": 58,
        "outside_css": 2
      },
      {
        "file": "oss-suite-launcher.css",
        "declared": 0,
        "referenced": 13,
        "local": 0,
        "cross_file": 52,
        "outside_css": 0
      },
      {
        "file": "rag-fuzz-playground.css",
        "declared": 0,
        "referenced": 10,
        "local": 0,
        "cross_file": 47,
        "outside_css": 0
      },
      {
        "file": "h3t.css",
        "declared": 0,
        "referenced": 13,
        "local": 0,
        "cross_file": 45,
        "outside_css": 0
      },
      {
        "file": "ztb.css",
        "declared": 0,
        "referenced": 11,
        "local": 0,
        "cross_file": 31,
        "outside_css": 0
      },
      {
        "file": "hglt.css",
        "declared": 0,
        "referenced": 11,
        "local": 0,
        "cross_file": 27,
        "outside_css": 0
      },
      {
        "file": "azt-card.css",
        "declared": 1,
        "referenced": 12,
        "local": 3,
        "cross_file": 18,
        "outside_css": 0
      },
      {
        "file": "joc.css",
        "declared": 0,
        "referenced": 7,
        "local": 0,
        "cross_file": 17,
        "outside_css": 0
      }
    ],
    "outside_css_refs": [
      {
        "file": "landing.css",
        "token": "--gx",
        "line": 312,
        "detail": "Resolved via inline HTML/JS cursor coordinate setProperty."
      },
      {
        "file": "landing.css",
        "token": "--gy",
        "line": 312,
        "detail": "Resolved via inline HTML/JS cursor coordinate setProperty."
      },
      {
        "file": "landing.css",
        "token": "--span",
        "line": 502,
        "detail": "Resolved via HTML grid-item inline style attribute."
      },
      {
        "file": "landing.css",
        "token": "--rspan",
        "line": 502,
        "detail": "Resolved via HTML grid-item inline style attribute."
      },
      {
        "file": "landing.css",
        "token": "--w",
        "line": 1177,
        "detail": "Resolved via HTML metric-bar width inline style attribute."
      },
      {
        "file": "eval-monitor-studio.css",
        "token": "--ems-stage-w",
        "line": 1202,
        "detail": "Resolved via JS stage-width runtime setProperty."
      },
      {
        "file": "eval-monitor-studio.css",
        "token": "--ems-stage-delay",
        "line": 1208,
        "detail": "Resolved via JS stagger-delay runtime setProperty."
      },
      {
        "file": "gf-atk.css",
        "token": "--bad",
        "line": 43,
        "detail": "2 sites resolved via HTML style block color token."
      },
      {
        "file": "edb.css",
        "token": "--bad",
        "line": 65,
        "detail": "1 site resolved via HTML style block color token."
      }
    ],
    "dead_tokens": [
      {
        "token": "--cyan",
        "files": 1,
        "sample_location": "client-kit.css:278",
        "detail": "Declared in CSS, 0 var(--cyan) references across all 77 CSS files."
      },
      {
        "token": "--ksl-bg",
        "files": 1,
        "sample_location": "kv-slo-cliff.css:9,15",
        "detail": "Declared twice in kv-slo-cliff.css, 0 CSS var() consumers."
      },
      {
        "token": "--l-glow-em",
        "files": 1,
        "sample_location": "landing.css:39,63",
        "detail": "Declared in light/dark landing.css blocks, 0 CSS var() consumers."
      },
      {
        "token": "--primary",
        "files": 38,
        "sample_location": "38 lab sheets (e.g. videos-hub.css:563)",
        "detail": "Legacy print/accent alias declared in 38 stylesheets with 0 CSS var(--primary) calls."
      }
    ],
    "top_local_sheets": [
      {
        "file": "landing.css",
        "declared": 37,
        "referenced": 42,
        "local": 747,
        "cross_file": 1,
        "outside_css": 5
      },
      {
        "file": "eval-monitor-studio.css",
        "declared": 23,
        "referenced": 25,
        "local": 272,
        "cross_file": 0,
        "outside_css": 2
      },
      {
        "file": "calibration-pareto-lab.css",
        "declared": 24,
        "referenced": 23,
        "local": 196,
        "cross_file": 0,
        "outside_css": 0
      },
      {
        "file": "client-kit.css",
        "declared": 24,
        "referenced": 22,
        "local": 179,
        "cross_file": 0,
        "outside_css": 0
      },
      {
        "file": "asset-budget-citation-lab.css",
        "declared": 23,
        "referenced": 22,
        "local": 174,
        "cross_file": 0,
        "outside_css": 0
      },
      {
        "file": "static-site-observatory.css",
        "declared": 23,
        "referenced": 22,
        "local": 174,
        "cross_file": 0,
        "outside_css": 0
      }
    ]
  }
};
