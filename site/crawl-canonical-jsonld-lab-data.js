/* Auto-generated read-only data bundle for site/crawl-canonical-jsonld-lab.html (PF-36 / W77-2).
 * Sources: 8 committed reports/*.json (4 live site-audit + 4 synthetic fixtures) + 9 read-only stdlib CLIs.
 * Zero network, zero PII, zero local home paths. */
window.CRAWL_CANONICAL_JSONLD_DATA = {
  "schema": "l3-portfolio/crawl-canonical-jsonld-lab-data/v1",
  "wave": "W77-2",
  "feature_id": "PF-36",
  "as_of": "2026-12-25",
  "pii_paths": 0,
  "n_datasets": 8,
  "n_site_audit": 4,
  "n_synthetic_fixture": 4,
  "robots_sitemap_alignment": {
    "schema": "l3-portfolio/robots-sitemap-alignment/v1",
    "host": "jonathonhendersonphd.com",
    "robots": "robots.txt",
    "groups": [
      {
        "line": 12,
        "agents": [
          "*"
        ],
        "rules": 1
      },
      {
        "line": 16,
        "agents": [
          "gptbot"
        ],
        "rules": 1
      },
      {
        "line": 19,
        "agents": [
          "oai-searchbot"
        ],
        "rules": 1
      },
      {
        "line": 22,
        "agents": [
          "claudebot"
        ],
        "rules": 1
      },
      {
        "line": 25,
        "agents": [
          "claude-searchbot"
        ],
        "rules": 1
      },
      {
        "line": 28,
        "agents": [
          "perplexitybot"
        ],
        "rules": 1
      },
      {
        "line": 32,
        "agents": [
          "google-extended"
        ],
        "rules": 1
      },
      {
        "line": 35,
        "agents": [
          "ccbot"
        ],
        "rules": 1
      },
      {
        "line": 38,
        "agents": [
          "anthropic-ai"
        ],
        "rules": 1
      }
    ],
    "googlebot_group": {
      "line": 12,
      "agents": [
        "*"
      ]
    },
    "declared_sitemaps": [
      {
        "url": "https://jonathonhendersonphd.com/sitemap.xml",
        "line": 41
      }
    ],
    "documents": [
      {
        "path": "site/sitemap.xml",
        "root": "urlset",
        "urlset_locs": 81,
        "index_locs": 0,
        "asset_urls": 48
      }
    ],
    "announced_urls": 129,
    "counts": {
      "S1": 0,
      "S2": 0,
      "S3": 0,
      "advisories": 3
    },
    "findings": [],
    "advisories": [
      {
        "kind": "A5_named_agent_blocked",
        "line": 32,
        "detail": "group [google-extended] blocks 129/129 announced URLs \u2014 deliberate crawler policy, not a defect",
        "group": "google-extended",
        "blocked": 129,
        "total_urls": 129
      },
      {
        "kind": "A5_named_agent_blocked",
        "line": 35,
        "detail": "group [ccbot] blocks 129/129 announced URLs \u2014 deliberate crawler policy, not a defect",
        "group": "ccbot",
        "blocked": 129,
        "total_urls": 129
      },
      {
        "kind": "A5_named_agent_blocked",
        "line": 38,
        "detail": "group [anthropic-ai] blocks 129/129 announced URLs \u2014 deliberate crawler policy, not a defect",
        "group": "anthropic-ai",
        "blocked": 129,
        "total_urls": 129
      }
    ]
  },
  "robots_crawl_traps": {
    "advisories": [],
    "documents": [
      {
        "groups": 2,
        "name": "clean.txt",
        "rules": 3,
        "site_wide_disallow": false,
        "sitemaps": [
          "https://jonathonhendersonphd.com/sitemap.xml"
        ],
        "user_agents": [
          "*",
          "badbot"
        ]
      },
      {
        "groups": 1,
        "name": "missing_sitemap.txt",
        "rules": 1,
        "site_wide_disallow": false,
        "sitemaps": [],
        "user_agents": [
          "*"
        ]
      },
      {
        "groups": 1,
        "name": "trap.txt",
        "rules": 3,
        "site_wide_disallow": true,
        "sitemaps": [
          "https://example.com/private/sitemap.xml",
          "/relative/sitemap.xml",
          "http://example.com/sitemap.xml",
          "http://example.com/sitemap.xml"
        ],
        "user_agents": [
          "*"
        ]
      }
    ],
    "exit_code": 2,
    "findings": [
      {
        "detail": "no Sitemap: directive: crawlers must guess or read the sitemap from elsewhere",
        "file": "missing_sitemap.txt",
        "kind": "sitemap_missing",
        "law": "T5",
        "line": 0
      },
      {
        "detail": "Disallow: / for User-agent: * blocks the whole site; blocked URLs can still be indexed without being crawled, so snippets break too",
        "file": "trap.txt",
        "kind": "site_wide_disallow",
        "law": "T1",
        "line": 9
      },
      {
        "detail": "Sitemap: https://example.com/private/sitemap.xml is declared while path '/private/sitemap.xml' is disallowed for User-agent: *: the file forbids the fetch it advertises",
        "file": "trap.txt",
        "kind": "sitemap_blocked",
        "law": "T2",
        "line": 15
      },
      {
        "detail": "Sitemap: /relative/sitemap.xml is not a fully qualified URL; the spec requires protocol and host",
        "file": "trap.txt",
        "kind": "sitemap_not_absolute",
        "law": "T3",
        "line": 17
      },
      {
        "detail": "Sitemap: http://example.com/sitemap.xml uses scheme 'http', not https",
        "file": "trap.txt",
        "kind": "sitemap_not_https",
        "law": "T4",
        "line": 19
      },
      {
        "detail": "Sitemap: http://example.com/sitemap.xml uses scheme 'http', not https",
        "file": "trap.txt",
        "kind": "sitemap_not_https",
        "law": "T4",
        "line": 21
      },
      {
        "detail": "Sitemap: http://example.com/sitemap.xml already declared on line 19",
        "file": "trap.txt",
        "kind": "sitemap_duplicate",
        "law": "T6",
        "line": 21
      },
      {
        "detail": "disallow: /orphan/ appears before any User-agent line, so it is in no group and is silently ignored",
        "file": "trap.txt",
        "kind": "rule_outside_group",
        "law": "T7",
        "line": 5
      }
    ],
    "schema": "l3-portfolio/robots-crawl-traps/v1"
  },
  "canonical_hreflang": {
    "schema": "l3-portfolio/canonical-hreflang/v1",
    "census": {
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
    "findings": [
      {
        "law": "S1",
        "line": 13,
        "stat": "/gamma",
        "detail": "trailing-slash minority variant of https://synthetic.test/gamma (3 slash-suffixed vs 1 bare refs)",
        "page": "tools/check_canonical_hreflang_examples/alpha.html"
      },
      {
        "law": "H2",
        "line": 7,
        "stat": "https://synthetic.test/gamma/",
        "detail": "hreflang \"en\" -> https://synthetic.test/gamma/ lacks a \"en\" back-link from the target page",
        "page": "tools/check_canonical_hreflang_examples/delta.html"
      },
      {
        "law": "H2",
        "line": 8,
        "stat": "https://synthetic.test/gamma/",
        "detail": "hreflang \"en\" -> https://synthetic.test/gamma/ lacks a \"en\" back-link from the target page",
        "page": "tools/check_canonical_hreflang_examples/delta.html"
      },
      {
        "law": "H3",
        "line": 9,
        "stat": "https://synthetic.test/epsilon/",
        "detail": "hreflang \"fr\" -> https://synthetic.test/epsilon/ resolves to no corpus page",
        "page": "tools/check_canonical_hreflang_examples/delta.html"
      },
      {
        "law": "H4",
        "line": 8,
        "stat": "en",
        "detail": "hreflang code \"en\" declared more than once on one page",
        "page": "tools/check_canonical_hreflang_examples/delta.html"
      },
      {
        "law": "C2",
        "line": 6,
        "stat": "http://synthetic.test/gamma/",
        "detail": "canonical http://synthetic.test/gamma/ is not https",
        "page": "tools/check_canonical_hreflang_examples/gamma.html"
      },
      {
        "law": "H2",
        "line": 7,
        "stat": "https://synthetic.test/delta/",
        "detail": "hreflang \"fr\" -> https://synthetic.test/delta/ lacks a \"fr\" back-link from the target page",
        "page": "tools/check_canonical_hreflang_examples/gamma.html"
      },
      {
        "law": "C1",
        "line": 3,
        "stat": "",
        "detail": "page declares no <link rel=canonical>",
        "page": "tools/check_canonical_hreflang_examples/zeta.html"
      },
      {
        "law": "H2",
        "line": 6,
        "stat": "https://synthetic.test/alpha/",
        "detail": "hreflang \"en\" -> https://synthetic.test/alpha/ lacks a \"en\" back-link from the target page",
        "page": "tools/check_canonical_hreflang_examples/zeta.html"
      }
    ],
    "advisories": [
      {
        "law": "A1",
        "line": 3,
        "stat": "",
        "detail": "hreflang alternates present but no x-default entry",
        "page": "tools/check_canonical_hreflang_examples/delta.html"
      },
      {
        "law": "A1",
        "line": 3,
        "stat": "",
        "detail": "hreflang alternates present but no x-default entry",
        "page": "tools/check_canonical_hreflang_examples/gamma.html"
      },
      {
        "law": "A1",
        "line": 3,
        "stat": "",
        "detail": "hreflang alternates present but no x-default entry",
        "page": "tools/check_canonical_hreflang_examples/zeta.html"
      }
    ],
    "by_law": {
      "S1": 1,
      "H2": 4,
      "H3": 1,
      "H4": 1,
      "C2": 1,
      "C1": 1
    },
    "by_code": {
      "/gamma": 1,
      "https://synthetic.test/gamma/": 2,
      "https://synthetic.test/epsilon/": 1,
      "en": 1,
      "http://synthetic.test/gamma/": 1,
      "https://synthetic.test/delta/": 1,
      "https://synthetic.test/alpha/": 1
    },
    "rc": 1
  },
  "sitemap_lastmod_priority": {
    "advisories": [],
    "as_of": "2026-12-23",
    "by_kind": {},
    "counts": {
      "advisories": 0,
      "entries": 59,
      "files": 1,
      "findings": 0,
      "unique_urls": 59
    },
    "files": [
      {
        "entries": 59,
        "file": "site/sitemap.xml",
        "kind": "urlset",
        "root_ns": "http://www.sitemaps.org/schemas/sitemap/0.9"
      }
    ],
    "findings": [],
    "max_age_days": 0,
    "schema": "l3-portfolio/sitemap-lastmod-priority/v1"
  },
  "article_ld": {
    "schema": "l3-portfolio/article-ld/v1",
    "census": {
      "nodes_total": 4,
      "nodes_clean": 2,
      "headline_present": 4,
      "date_published_valid": 3,
      "author_present": 4,
      "author_named": 3,
      "image_present": 4,
      "findings": 4,
      "advisories": 1
    },
    "findings": [
      {
        "law": "author_not_named",
        "line": 12,
        "stat": "Jonathon Henderson",
        "detail": "author lacks a Person/Organization name"
      },
      {
        "law": "date_published_missing",
        "line": 12,
        "stat": "",
        "detail": "node has no datePublished"
      },
      {
        "law": "headline_oversized",
        "line": 9,
        "stat": "Eval harness parity: 30-second visual explainers cut bounce 22 percent across the portfolio case-study corpus (Q4)",
        "detail": "headline is 114 chars (> 110) \u2014 Google truncates near 110"
      },
      {
        "law": "ld_json_invalid",
        "line": 18,
        "stat": "{\"@context\":\"https://schema.org\",\"@type\":\"Article\",\"headline\u2026",
        "detail": "ld+json block is not valid JSON"
      }
    ],
    "advisories": [
      {
        "law": "headline_short",
        "line": 15,
        "stat": "AI Eval",
        "detail": "headline is 7 chars (< 40) \u2014 a thin card"
      }
    ],
    "by_law": {
      "author_not_named": 1,
      "date_published_missing": 1,
      "headline_oversized": 1,
      "ld_json_invalid": 1
    },
    "by_code": {
      "headline_short": 1
    },
    "rc": 1
  },
  "breadcrumb_list": {
    "schema": "l3-portfolio/breadcrumb-list/v1",
    "census": {
      "breadcrumb_lists": 2,
      "elements": 5,
      "positions_present": 5,
      "https_items": 2,
      "names_present": 4
    },
    "findings": [
      {
        "law": "breadcrumb_multiple",
        "line": 13,
        "list": 2,
        "element": 0,
        "detail": "second-or-later BreadcrumbList; a page exposes one trail"
      },
      {
        "law": "item_url_not_https",
        "line": 9,
        "list": 1,
        "element": 3,
        "detail": "item URL \"http://jonathonhendersonphd.com/tools/eval-cost-estimator.html\" does not start with https://; rich results want absolute https URLs"
      },
      {
        "law": "name_missing",
        "line": 16,
        "list": 2,
        "element": 2,
        "detail": "ListItem has no non-empty name; the trail segment is invisible to users"
      },
      {
        "law": "position_not_contiguous",
        "line": 9,
        "list": 1,
        "element": 3,
        "detail": "position 4 at document index 3; positions must run 1..N contiguously"
      }
    ],
    "advisories": [
      {
        "law": "first_item_missing_url",
        "line": 15,
        "list": 2,
        "element": 1,
        "detail": "first breadcrumb carries no item URL; a plain-text home is common but unlinked"
      }
    ],
    "by_law": {
      "breadcrumb_multiple": 1,
      "item_url_not_https": 1,
      "name_missing": 1,
      "position_not_contiguous": 1
    },
    "by_code": {
      "first_item_missing_url": 1
    },
    "rc": 1
  },
  "md_link_rel": {
    "counts_by_kind": {
      "M1": 0,
      "M2": 0,
      "M3": 0
    },
    "files_scanned": 201,
    "findings": [],
    "html_anchors": 39,
    "markdown_links": 1518,
    "root": ".",
    "schema": "l3-portfolio/md-link-rel/v1"
  },
  "leak_allowlist": {
    "schema": "l3-portfolio/leak-allowlist/v1",
    "allowlist": []
  },
  "sources_total_bytes": 12274,
  "findings_total": 25,
  "advisories_total": 8,
  "live_cli_snapshots": {
    "canonical_https_w308": {
      "schema": "l3-portfolio/html-canonical-https/v1",
      "census": {
        "pages_scanned": 119,
        "pages_with_canonical": 118,
        "canonical_total": 118,
        "canonical_empty": 0,
        "canonical_https": 118,
        "canonical_nonhttps": 0,
        "tracking_canonicals": 0,
        "bare_delim_canonicals": 0,
        "refs_active_http": 0,
        "refs_passive_http": 0,
        "refs_proto_rel": 0,
        "anchors_http": 0,
        "pages_https_identity": 118,
        "pages_insecure_active": 0,
        "pages_insecure_passive": 0,
        "ports_seen": []
      },
      "counts": {
        "errors": 0,
        "advisories": 0,
        "total": 0
      },
      "rc": 0,
      "pages_missing_canonical": [],
      "pages_nonhttps_canonical": []
    },
    "jsonld_type_coverage_w307": {
      "schema": "l3-portfolio/jsonld-type-coverage/v1",
      "census": {
        "pages_scanned": 119,
        "pages_with_ld": 106,
        "blocks_total": 121,
        "blocks_unparseable": 0,
        "typed_nodes": 588,
        "contexts_seen": 121,
        "videos": 56,
        "videos_src": 55,
        "iframes": 0,
        "pages_with_video": 35,
        "pages_video_covered": 15,
        "type_nodes": {
          "Answer": 3,
          "Article": 2,
          "BreadcrumbList": 2,
          "CollectionPage": 5,
          "CollegeOrUniversity": 5,
          "CreativeWork": 62,
          "EducationalOccupationalCredential": 5,
          "FAQPage": 1,
          "ItemList": 3,
          "ListItem": 123,
          "Offer": 27,
          "OfferCatalog": 2,
          "Organization": 2,
          "Person": 117,
          "ProfilePage": 1,
          "QuantitativeValue": 2,
          "Question": 3,
          "Service": 12,
          "SoftwareApplication": 7,
          "SoftwareSourceCode": 1,
          "TechArticle": 47,
          "UnitPriceSpecification": 1,
          "VideoObject": 99,
          "WebApplication": 36,
          "WebPage": 2,
          "WebSite": 18
        }
      },
      "counts": {
        "errors": 0,
        "advisories": 20,
        "total": 20
      },
      "rc": 0,
      "advisories": [
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "adversarial-guardrail-rag-eval.html",
          "line": 63,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
          "line": 64,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
          "line": 144,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "case-studies/rdna4-moe-speculative-inference-failover.html",
          "line": 112,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
          "line": 129,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
          "line": 133,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "case-studies/unified-kv-vulkan-inference-recovery.html",
          "line": 122,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
          "line": 129,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "coding-rl-verifiable-rewards-eval.html",
          "line": 66,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "eval-benchmark-reproducibility.html",
          "line": 83,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "eval-monitor-studio.html",
          "line": 71,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "eval-pipeline-production.html",
          "line": 83,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "jepa-vs-llm-eval-translation-matrix.html",
          "line": 836,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "jepa-world-model-latent-prediction-eval.html",
          "line": 65,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "lora-eval-on-domain-corpus.html",
          "line": 83,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "meta-mcp-tool-discovery-firewall.html",
          "line": 86,
          "detail": "page renders 2 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "multi-agent-falsification-gates.html",
          "line": 85,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "safety-eval-pipeline.html",
          "line": 84,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "test-time-compute-memory-eval.html",
          "line": 64,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        },
        {
          "law": "G1_video_without_VideoObject",
          "level": "ADVISORY",
          "path": "test-time-compute-verifier-eval.html",
          "line": 64,
          "detail": "page renders 1 real <video> (src present) but declares zero VideoObject nodes \u2014 the rich result is impossible while the player is visible; embeds via <iframe> are counted separately, never law'd"
        }
      ]
    },
    "canonical_slash": {
      "schema": "l3-portfolio/html-canonical-slash-audit/v1",
      "files_scanned": 119,
      "canonical_tags": 118,
      "dominant_host": "jonathonhendersonphd.com",
      "dominant_scheme": "https",
      "dominant_style": "file",
      "style_counts": {
        "file": 117,
        "slash": 1
      },
      "scheme_counts": {
        "https": 118
      },
      "errors": 0,
      "advisories": 1,
      "findings": [
        {
          "code": "A2_slash_style_minority",
          "detail": "style slash differs from corpus dominant file (https://jonathonhendersonphd.com/)",
          "file": "index.html",
          "line": 8,
          "severity": "advisory",
          "suggestion": "pick one trailing-slash style and redirect the other"
        }
      ]
    },
    "canonical_self": {
      "schema": "l3-portfolio/canonical-self-derivation/v1",
      "pages": 119,
      "tags_total": 118,
      "pages_without_canonical": 1,
      "counts": {
        "E1": 0,
        "E2": 0,
        "E3": 0,
        "E4": 0,
        "E5": 0
      },
      "advisories": 0,
      "gate_errors": 0
    },
    "canonical_link_parity": {
      "schema": "l3-portfolio/canonical-link-parity/v1",
      "pages_scanned": 119,
      "census": {
        "broken": 8,
        "edges": 1188,
        "external": 291,
        "non_html": 129,
        "same_page": 164,
        "self_abs": 4,
        "skip_scheme": 16
      },
      "verdict": "WARN",
      "errors": 0,
      "advisories": 67,
      "counts_by_id": {
        "C2": 57,
        "C5": 10
      },
      "sample_findings": [
        {
          "id": "C2",
          "level": "advisory",
          "location": "adversarial-guardrail-rag-eval.html:116",
          "detail": "link `proof-matrix.html?study=cs-35` carries a query, addressing a non-canonical variant of /proof-matrix.html"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "adversarial-guardrail-rag-eval.html:54",
          "detail": "link `playground.html?case=cs35` carries a query, addressing a non-canonical variant of /playground.html"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html:51",
          "detail": "link `playground.html?case=cs33` carries a query, addressing a non-canonical variant of /playground.html"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html:98",
          "detail": "link `proof-matrix.html?study=cs-33` carries a query, addressing a non-canonical variant of /proof-matrix.html"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "audit-sample-deliverable.html:179",
          "detail": "link `audit-sow.html?preset=cua-coding` carries a query, addressing a non-canonical variant of /audit-sow.html"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:54",
          "detail": "link `../playground.html?case=cs26` carries a query, addressing a non-canonical variant of /playground.html"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "case-studies/streaming-voice-vision-taint-a11y-verification.html:429",
          "detail": "link `../proof-matrix.html?study=cs-24` carries a query, addressing a non-canonical variant of /proof-matrix.html"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "case-studies/streaming-voice-vision-taint-a11y-verification.html:87",
          "detail": "link `../playground.html?case=cs24` carries a query, addressing a non-canonical variant of /playground.html"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "citation-entailment-pareto.html:46",
          "detail": "link `playground.html?case=cs34` carries a query, addressing a non-canonical variant of /playground.html"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "citation-entailment-pareto.html:86",
          "detail": "link `proof-matrix.html?study=cs-34` carries a query, addressing a non-canonical variant of /proof-matrix.html"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "client-kit.html:172",
          "detail": "link `audit-sow.html?preset=regulated-rag` carries a query, addressing a non-canonical variant of /audit-sow.html"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "coding-rl-verifiable-rewards-eval.html:120",
          "detail": "link `proof-matrix.html?study=cs-30` carries a query, addressing a non-canonical variant of /proof-matrix.html"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "coding-rl-verifiable-rewards-eval.html:52",
          "detail": "link `playground.html?case=cs30` carries a query, addressing a non-canonical variant of /playground.html"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "index.html:1243",
          "detail": "link `audit-sow.html?preset=multi-router` carries a query, addressing a non-canonical variant of /audit-sow.html"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "index.html:1243",
          "detail": "link `playground.html?case=cs24` carries a query, addressing a non-canonical variant of /playground.html"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "index.html:1243",
          "detail": "link `playground.html?case=cs26` carries a query, addressing a non-canonical variant of /playground.html"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "interview-mode.html:11",
          "detail": "link `index.html?bench=cs14&mode=pareto#home-bench-explorer` carries a query, addressing a non-canonical variant of /"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "interview-mode.html:11",
          "detail": "link `index.html?bench=cs16&mode=classes#home-bench-explorer` carries a query, addressing a non-canonical variant of /"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "interview-mode.html:11",
          "detail": "link `index.html?chapter=ch1#intro-showcase` carries a query, addressing a non-canonical variant of /"
        },
        {
          "id": "C2",
          "level": "advisory",
          "location": "interview-mode.html:11",
          "detail": "link `index.html?chapter=ch2#intro-showcase` carries a query, addressing a non-canonical variant of /"
        }
      ]
    },
    "jsonld_types_census": {
      "schema": "l3-portfolio/jsonld-types-census/v1",
      "blocks": 121,
      "canonical_rollup": {
        "Article": 47,
        "CivicOrganization": 5,
        "CreativeWork": 230,
        "EducationalOrganization": 5,
        "Intangible": 170,
        "ItemList": 4,
        "MediaObject": 99,
        "Organization": 5,
        "PriceSpecification": 1,
        "PropertyValue": 2,
        "SiteContentElement": 1,
        "SoftwareApplication": 36,
        "StructuredValue": 1,
        "Thing": 588,
        "WebContent": 9,
        "WebPage": 7,
        "Website": 18
      },
      "verdict": "PASS",
      "errors": 0,
      "advisories": 1,
      "warnings": 0,
      "findings": [
        {
          "id": "X2",
          "level": "advisory",
          "page": "audit-sprint.html:$.@graph[0].hasOfferCatalog",
          "detail": "node at $.@graph[0].hasOfferCatalog carries schema.org-ish properties but no @type x1"
        }
      ]
    },
    "robots_canonical": {
      "schema": "l3-portfolio/robots-canonical/v1",
      "pages_scanned": 111,
      "canonical_count": 110,
      "sitemaps": [
        "https://jonathonhendersonphd.com/sitemap.xml"
      ],
      "findings_count": 0,
      "advisories_count": 1,
      "advisories": [
        {
          "source": "site/page.html",
          "rule": "canonical_missing",
          "detail": "page carries no <link rel=canonical>"
        }
      ],
      "counts": {
        "robots_sitemap_host_mismatch": 0,
        "robots_sitemap_scheme": 0,
        "canonical_host_mismatch": 0,
        "canonical_duplicate": 0,
        "canonical_missing": 1
      }
    },
    "sitemap_lastmod_sources": {
      "schema": "l3-portfolio/sitemap-lastmod-sources/v1",
      "clean": true,
      "entries_count": 111,
      "by_law": {},
      "today": "2026-12-25"
    },
    "jsonld_inventory": {
      "schema": "l3-portfolio/jsonld-inventory/v1",
      "pages_scanned": 118,
      "ld_blocks": 121,
      "nodes": 162,
      "pages_without_ld": [
        "cua-dpr-sticky-explorer.html",
        "h3-seam-lipsync-explorer.html",
        "jepa-collapse-curve-demo.html",
        "judge-drift-rubric-tiebreak-explorer.html",
        "kv-slo-cliff-explorer.html",
        "kv-slo-envelope-demo.html",
        "oss-tools/rag-injection-fuzz/rag-attack-matrix.html",
        "oss-tools/status.html",
        "print-checklist.html",
        "rag-fuzz-payload-matrix-explorer.html",
        "rag-fuzz-playground.html",
        "ztb-flame.html"
      ],
      "parse_errors": [],
      "clean": true
    }
  },
  "n_parity_scripts": 9,
  "parity_scripts_lines_total": 3905,
  "parity_scripts_bytes_total": 173552,
  "parity_scripts": [
    {
      "name": "html_canonical_https_audit_cli.py",
      "group": "../scripts",
      "tag": "W308",
      "lines": 539,
      "bytes": 25663,
      "purpose": "Canonical HTTPS substance & mixed-content audit",
      "command": "python3 ../scripts/html_canonical_https_audit_cli.py --root site --json"
    },
    {
      "name": "jsonld_type_coverage_cli.py",
      "group": "../scripts",
      "tag": "W307",
      "lines": 504,
      "bytes": 22485,
      "purpose": "JSON-LD @context/@type requirements & VideoObject coverage",
      "command": "python3 ../scripts/jsonld_type_coverage_cli.py --root site --json"
    },
    {
      "name": "html_canonical_slash_cli.py",
      "group": "../scripts",
      "tag": "W142",
      "lines": 388,
      "bytes": 16817,
      "purpose": "Canonical scheme, host & trailing-slash consistency",
      "command": "python3 ../scripts/html_canonical_slash_cli.py --root site --json"
    },
    {
      "name": "html_canonical_self_cli.py",
      "group": "../scripts",
      "tag": "Self",
      "lines": 466,
      "bytes": 21483,
      "purpose": "Canonical self-derivation audit (E1-E5)",
      "command": "python3 ../scripts/html_canonical_self_cli.py --root site --quiet"
    },
    {
      "name": "portfolio_canonical_tag_cli.py",
      "group": "../scripts",
      "tag": "W277",
      "lines": 570,
      "bytes": 24246,
      "purpose": "Canonical internal link parity & query-string audit",
      "command": "python3 ../scripts/portfolio_canonical_tag_cli.py --root site --json"
    },
    {
      "name": "portfolio_jsonld_types_cli.py",
      "group": "../scripts",
      "tag": "W273",
      "lines": 588,
      "bytes": 27392,
      "purpose": "JSON-LD @type hierarchy census & X2 check",
      "command": "python3 ../scripts/portfolio_jsonld_types_cli.py --root site --json"
    },
    {
      "name": "check_robots_canonical.py",
      "group": "scripts",
      "tag": "Robots",
      "lines": 214,
      "bytes": 8566,
      "purpose": "robots.txt & canonical-domain consistency",
      "command": "python3 scripts/check_robots_canonical.py --site site --robots site/robots.txt --json"
    },
    {
      "name": "check_sitemap_lastmod_sources.py",
      "group": "scripts",
      "tag": "Sitemap",
      "lines": 338,
      "bytes": 14861,
      "purpose": "Sitemap lastmod vs source freshness audit",
      "command": "python3 scripts/check_sitemap_lastmod_sources.py --site site --sitemap site/sitemap.xml --json"
    },
    {
      "name": "check_jsonld_inventory.py",
      "group": "scripts",
      "tag": "W246",
      "lines": 298,
      "bytes": 12039,
      "purpose": "JSON-LD structured-data inventory (page x node)",
      "command": "python3 scripts/check_jsonld_inventory.py --site-root site --json"
    }
  ],
  "robots_policy_groups": [
    {
      "agent": "*",
      "policy": "allow",
      "role": "General search engines & citing agents",
      "line": 12,
      "allowed_urls": 129,
      "blocked_urls": 0
    },
    {
      "agent": "gptbot",
      "policy": "allow",
      "role": "Search / citation crawler",
      "line": 16,
      "allowed_urls": 129,
      "blocked_urls": 0
    },
    {
      "agent": "oai-searchbot",
      "policy": "allow",
      "role": "Search / citation crawler",
      "line": 19,
      "allowed_urls": 129,
      "blocked_urls": 0
    },
    {
      "agent": "claudebot",
      "policy": "allow",
      "role": "Search / citation crawler",
      "line": 22,
      "allowed_urls": 129,
      "blocked_urls": 0
    },
    {
      "agent": "claude-searchbot",
      "policy": "allow",
      "role": "Search / citation crawler",
      "line": 25,
      "allowed_urls": 129,
      "blocked_urls": 0
    },
    {
      "agent": "perplexitybot",
      "policy": "allow",
      "role": "Search / citation crawler",
      "line": 28,
      "allowed_urls": 129,
      "blocked_urls": 0
    },
    {
      "agent": "google-extended",
      "policy": "block",
      "role": "Training-corpus collector (A5 advisory)",
      "line": 32,
      "allowed_urls": 0,
      "blocked_urls": 129
    },
    {
      "agent": "ccbot",
      "policy": "block",
      "role": "Training-corpus collector (A5 advisory)",
      "line": 35,
      "allowed_urls": 0,
      "blocked_urls": 129
    },
    {
      "agent": "anthropic-ai",
      "policy": "block",
      "role": "Training-corpus collector (A5 advisory)",
      "line": 38,
      "allowed_urls": 0,
      "blocked_urls": 129
    }
  ]
};
