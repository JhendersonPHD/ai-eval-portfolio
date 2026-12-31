// jsonld-sitemap-readability-lab-data.js -- PF-43 / W91-2 read-only live audit snapshot.
// Captured 2026-12-25 across 16 stdlib CLI auditors in scripts/ (5,386 lines, 224,501 bytes; W416 widened check_case_study_readability.py EXEC_RE).
// Pure JSON data assignment; zero network calls, zero local filesystem paths, zero PII.
window.JSONLD_SITEMAP_READABILITY_DATA = {
  "schema": "l3-portfolio/jsonld-sitemap-readability-lab-data/v1",
  "feature_id": "PF-43",
  "wave": "W91-2",
  "generated_date": "2026-12-25",
  "pii_paths": 0,
  "n_scripts": 16,
  "scripts_lines_total": 5386,
  "scripts_bytes_total": 224501,
  "coverage_baseline": {
    "repo_scripts_min_floor": 190,
    "wired_in_pf43": 16
  },
  "census_note": {
    "snapshot_date": "2026-12-25",
    "pages_scanned_all": 126,
    "pages_scanned_root": 118,
    "pages_scanned_subtree": 8,
    "includes_untracked_fragment": "site/page.html"
  },
  "jsonld_matrix": {
    "pages_scanned": 126,
    "blocks_total": 128,
    "typed_nodes": 169,
    "graphs_total": 19,
    "unparsable_blocks": 0,
    "breadcrumb": {
      "pages_with_nav": 6,
      "pages_with_jsonld": 2,
      "crumbs_total": 22,
      "findings": 10,
      "advisories": 118,
      "by_law": {
        "B1": 6,
        "B6": 4
      }
    },
    "person": {
      "canonical_name": "Jonathon Henderson",
      "canonical_url": "https://jonathonhendersonphd.com/",
      "name_variants": {
        "Jonathon Henderson": 67,
        "Jonathon Henderson, Ph.D.": 31,
        "Jonathon Henderson, PhD": 18
      },
      "findings": 58,
      "by_law": {
        "S3": 45,
        "S1": 13
      }
    },
    "videoobject": {
      "videoobjects": 99,
      "manifest_entries": 24,
      "findings": 52,
      "advisories": 71,
      "rules": {
        "V12 duplicate_video_node": 52
      },
      "advisory_rules": {
        "A2 uploaddate_timezone_missing": 71
      }
    },
    "anchor_smoke": {
      "refs_total": 2994,
      "fragments_checked": 300,
      "broken": 0,
      "ids_total": 3491,
      "dup_ids": 0,
      "jsonld_findings": 0
    },
    "auditors": [
      {
        "id": "Breadcrumb",
        "script": "check_breadcrumb_jsonld.py",
        "checked": 22,
        "findings": 10,
        "advisories": 118,
        "rc": 2
      },
      {
        "id": "Person",
        "script": "check_person_jsonld.py",
        "checked": 116,
        "findings": 58,
        "advisories": 0,
        "rc": 2
      },
      {
        "id": "VideoObject",
        "script": "check_videoobject_jsonld.py",
        "checked": 99,
        "findings": 52,
        "advisories": 71,
        "rc": 1
      },
      {
        "id": "Anchor",
        "script": "check_anchor_jsonld.py",
        "checked": 300,
        "findings": 0,
        "advisories": 0,
        "rc": 0
      }
    ],
    "findings": [
      {
        "auditor": "Breadcrumb",
        "law": "B1",
        "code": "breadcrumb_jsonld_missing",
        "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "severity": "error",
        "detail": "3 visible crumb(s) (Home, Case Studies, CS 25 \u2014 Local 3-Node Qwen4 Inference Pool) but no BreadcrumbList JSON-LD node"
      },
      {
        "auditor": "Breadcrumb",
        "law": "B1",
        "code": "breadcrumb_jsonld_missing",
        "page": "case-studies/rdna4-moe-speculative-inference-failover.html",
        "severity": "error",
        "detail": "3 visible crumb(s) (Home, Case Studies, CS 22 \u2014 RDNA4 MoE Speculative Inference & Failover) but no BreadcrumbList JSON-LD node"
      },
      {
        "auditor": "Breadcrumb",
        "law": "B1",
        "code": "breadcrumb_jsonld_missing",
        "page": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "severity": "error",
        "detail": "3 visible crumb(s) (Home, Case Studies, CS 26 \u2014 Real-Time Multimodal Agent Chat) but no BreadcrumbList JSON-LD node"
      },
      {
        "auditor": "Breadcrumb",
        "law": "B1",
        "code": "breadcrumb_jsonld_missing",
        "page": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "severity": "error",
        "detail": "3 visible crumb(s) (Home, Case Studies, CS 24 \u2014 Streaming Voice, Vision Taint & Self-Falsified A11y) but no BreadcrumbList JSON-LD node"
      },
      {
        "auditor": "Breadcrumb",
        "law": "B1",
        "code": "breadcrumb_jsonld_missing",
        "page": "case-studies/unified-kv-vulkan-inference-recovery.html",
        "severity": "error",
        "detail": "3 visible crumb(s) (Home, Case Studies, CS 21 \u2014 Unified-KV Vulkan Inference & Swap-Wedge Auto-Recovery) but no BreadcrumbList JSON-LD node"
      },
      {
        "auditor": "Breadcrumb",
        "law": "B1",
        "code": "breadcrumb_jsonld_missing",
        "page": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "severity": "error",
        "detail": "3 visible crumb(s) (Home, Case Studies, CS 23 \u2014 Zero-Flicker Viseme Motion-Graph Avatar) but no BreadcrumbList JSON-LD node"
      },
      {
        "auditor": "Breadcrumb",
        "law": "B6",
        "code": "item_url_unresolved",
        "page": "jepa-occlusion-probe-walkthrough.html",
        "severity": "error",
        "detail": "crumb 0 url 'https://jonathonhendersonphd.com/oss-tools-hub.html' resolves to no file under the root"
      },
      {
        "auditor": "Breadcrumb",
        "law": "B6",
        "code": "item_url_unresolved",
        "page": "jepa-occlusion-probe-walkthrough.html",
        "severity": "error",
        "detail": "crumb 1 url 'https://jonathonhendersonphd.com/jepa-occlusion-probe-walkthrough.html' resolves to no file under the root"
      },
      {
        "auditor": "Breadcrumb",
        "law": "B6",
        "code": "item_url_unresolved",
        "page": "judge-drift-check-walkthrough.html",
        "severity": "error",
        "detail": "crumb 0 url 'https://jonathonhendersonphd.com/oss-tools-hub.html' resolves to no file under the root"
      },
      {
        "auditor": "Breadcrumb",
        "law": "B6",
        "code": "item_url_unresolved",
        "page": "judge-drift-check-walkthrough.html",
        "severity": "error",
        "detail": "crumb 1 url 'https://jonathonhendersonphd.com/judge-drift-check-walkthrough.html' resolves to no file under the root"
      },
      {
        "auditor": "Person",
        "law": "S1",
        "code": "person_url_drift",
        "page": "adversarial-guardrail-rag-eval.html",
        "severity": "error",
        "detail": "Person url None is missing/blank or not the canonical root https://jonathonhendersonphd.com/"
      },
      {
        "auditor": "Person",
        "law": "S1",
        "code": "person_url_drift",
        "page": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
        "severity": "error",
        "detail": "Person url None is missing/blank or not the canonical root https://jonathonhendersonphd.com/"
      },
      {
        "auditor": "Person",
        "law": "S1",
        "code": "person_url_drift",
        "page": "citation-entailment-pareto.html",
        "severity": "error",
        "detail": "Person url None is missing/blank or not the canonical root https://jonathonhendersonphd.com/"
      },
      {
        "auditor": "Person",
        "law": "S1",
        "code": "person_url_drift",
        "page": "coding-rl-verifiable-rewards-eval.html",
        "severity": "error",
        "detail": "Person url None is missing/blank or not the canonical root https://jonathonhendersonphd.com/"
      },
      {
        "auditor": "Person",
        "law": "S1",
        "code": "person_url_drift",
        "page": "jepa-world-model-latent-prediction-eval.html",
        "severity": "error",
        "detail": "Person url None is missing/blank or not the canonical root https://jonathonhendersonphd.com/"
      },
      {
        "auditor": "Person",
        "law": "S1",
        "code": "person_url_drift",
        "page": "live-3toad-moe-kv-slo.html",
        "severity": "error",
        "detail": "Person url None is missing/blank or not the canonical root https://jonathonhendersonphd.com/"
      },
      {
        "auditor": "Person",
        "law": "S3",
        "code": "person_name_drift",
        "page": "a11y-landmark-motion-lab.html",
        "severity": "error",
        "detail": "Person name(s) ['Jonathon Henderson, Ph.D.'] drift from canonical 'Jonathon Henderson'"
      },
      {
        "auditor": "Person",
        "law": "S3",
        "code": "person_name_drift",
        "page": "adversarial-guardrail-rag-eval.html",
        "severity": "error",
        "detail": "Person name(s) ['Jonathon Henderson, PhD'] drift from canonical 'Jonathon Henderson'"
      },
      {
        "auditor": "Person",
        "law": "S3",
        "code": "person_name_drift",
        "page": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
        "severity": "error",
        "detail": "Person name(s) ['Jonathon Henderson, PhD'] drift from canonical 'Jonathon Henderson'"
      },
      {
        "auditor": "Person",
        "law": "S3",
        "code": "person_name_drift",
        "page": "agent-safety-lab.html",
        "severity": "error",
        "detail": "Person name(s) ['Jonathon Henderson, Ph.D.'] drift from canonical 'Jonathon Henderson'"
      },
      {
        "auditor": "Person",
        "law": "S3",
        "code": "person_name_drift",
        "page": "agent-trajectory-lab.html",
        "severity": "error",
        "detail": "Person name(s) ['Jonathon Henderson, Ph.D.'] drift from canonical 'Jonathon Henderson'"
      },
      {
        "auditor": "Person",
        "law": "S3",
        "code": "person_name_drift",
        "page": "asset-budget-citation-lab.html",
        "severity": "error",
        "detail": "Person name(s) ['Jonathon Henderson, Ph.D.'] drift from canonical 'Jonathon Henderson'"
      },
      {
        "auditor": "VideoObject",
        "law": "V12",
        "code": "duplicate_video_node",
        "page": "architecture-map.html",
        "severity": "error",
        "detail": "media 'agent-zombie-trace-hook-12s.mp4' is already declared by agent-zombie-trace-walkthrough.html#0$.@graph[1], architecture-map.html#0$.@g..."
      },
      {
        "auditor": "VideoObject",
        "law": "V12",
        "code": "duplicate_video_node",
        "page": "cua-ruler-bench-walkthrough.html",
        "severity": "error",
        "detail": "media 'cua-ruler-bench-hook-12s.mp4' is already declared by coordinate-ruler-perceptual-gate.html#1$, cua-ruler-bench-walkthrough.html#0$.@g..."
      },
      {
        "auditor": "VideoObject",
        "law": "V12",
        "code": "duplicate_video_node",
        "page": "h3-video-eval-walkthrough.html",
        "severity": "error",
        "detail": "media 'h3-video-eval-hook-12s.mp4' is already declared by architecture-map.html#0$.@graph[2], h3-video-eval-walkthrough.html#0$.@graph[1], v..."
      },
      {
        "auditor": "VideoObject",
        "law": "V12",
        "code": "duplicate_video_node",
        "page": "judge-drift-kappa-demo.html",
        "severity": "error",
        "detail": "media 'judge-drift-check-hook-12s.mp4' is already declared by judge-drift-check-walkthrough.html#2$.@graph[0], judge-drift-kappa-demo.html#0..."
      },
      {
        "auditor": "VideoObject",
        "law": "V12",
        "code": "duplicate_video_node",
        "page": "mcp-firewall-scan-walkthrough.html",
        "severity": "error",
        "detail": "media 'mcp-firewall-scan-hook-12s.mp4' is already declared by architecture-map.html#0$.@graph[3], mcp-firewall-scan-walkthrough.html#0$.@gra..."
      },
      {
        "auditor": "VideoObject",
        "law": "V12",
        "code": "duplicate_video_node",
        "page": "oss-tools-hub.html",
        "severity": "error",
        "detail": "media 'mcp-firewall-scan-hook-12s.mp4' is already declared by architecture-map.html#0$.@graph[3], mcp-firewall-scan-walkthrough.html#0$.@gra..."
      },
      {
        "auditor": "VideoObject",
        "law": "V12",
        "code": "duplicate_video_node",
        "page": "otel-genai-trace-silent-zombie.html",
        "severity": "error",
        "detail": "media 'agent-zombie-trace-hook-12s.mp4' is already declared by agent-zombie-trace-walkthrough.html#0$.@graph[1], architecture-map.html#0$.@g..."
      },
      {
        "auditor": "VideoObject",
        "law": "V12",
        "code": "duplicate_video_node",
        "page": "rag-injection-fuzz-walkthrough.html",
        "severity": "error",
        "detail": "media 'rag-injection-fuzz-hook-12s.mp4' is already declared by rag-attack-matrix.html#1$, rag-injection-fuzz-walkthrough.html#0$.@graph[1], ..."
      },
      {
        "auditor": "Anchor",
        "law": "PASS",
        "code": "anchor_jsonld_clean",
        "page": "site/ (126 HTML pages)",
        "severity": "clean",
        "detail": "300/300 fragment refs resolved, 0 dup IDs across 3,491 IDs, 128/128 JSON-LD blocks valid (169 typed nodes, 19 @graph)"
      }
    ]
  },
  "sitemap_meta": {
    "sitemap_locs": 118,
    "disk_pages": 126,
    "stale_urls": 0,
    "orphan_count": 8,
    "orphans": [
      "judge-drift-rubric-tiebreak-explorer.html",
      "kv-slo-cliff-explorer.html",
      "oss-tools/rag-injection-fuzz/rag-attack-matrix.html",
      "oss-tools/status.html",
      "page.html",
      "print-checklist.html",
      "rag-fuzz-multiturn-demo.html",
      "ztb-flame.html"
    ],
    "lastmod_reference_date": "2026-12-25",
    "lastmod_l4_stale": 64,
    "lastmod_u5_uncovered": 8,
    "lastmod_series": [
      {
        "date": "2026-12-20",
        "count": 34
      },
      {
        "date": "2026-12-21",
        "count": 14
      },
      {
        "date": "2026-12-22",
        "count": 4
      },
      {
        "date": "2026-12-23",
        "count": 20
      },
      {
        "date": "2026-12-24",
        "count": 25
      },
      {
        "date": "2026-12-25",
        "count": 21
      }
    ],
    "meta_budgets": {
      "max_title_chars": 60,
      "min_title_chars": 15,
      "max_description_chars": 160,
      "min_description_chars": 50,
      "near_dup_threshold": 0.85
    },
    "meta_finding_count": 276,
    "meta_error_count": 2,
    "meta_by_rule": {
      "description_missing": 1,
      "description_too_long": 117,
      "description_too_short": 1,
      "og_description_mismatch": 52,
      "og_description_missing": 1,
      "title_missing": 1,
      "title_too_long": 103
    },
    "max_title_chars_seen": 212,
    "max_description_chars_seen": 661,
    "seo_stats": {
      "canonical_ok": 125,
      "descriptions_ok": 125,
      "jsonld_blocks": 128,
      "jsonld_ok_blocks": 128,
      "pages": 126,
      "title_duplicates": 0,
      "titles_unique": 125
    },
    "page_lengths": [
      {
        "page": "a11y-landmark-motion-lab.html",
        "t": 79,
        "d": 311
      },
      {
        "page": "adversarial-guardrail-rag-eval.html",
        "t": 115,
        "d": 299
      },
      {
        "page": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
        "t": 117,
        "d": 324
      },
      {
        "page": "agent-index.html",
        "t": 65,
        "d": 183
      },
      {
        "page": "agent-safety-lab.html",
        "t": 70,
        "d": 283
      },
      {
        "page": "agent-trajectory-lab.html",
        "t": 79,
        "d": 348
      },
      {
        "page": "agent-zombie-trace-walkthrough.html",
        "t": 107,
        "d": 403
      },
      {
        "page": "agent-zombie-trace-waterfall-demo.html",
        "t": 72,
        "d": 161
      },
      {
        "page": "architecture-map.html",
        "t": 95,
        "d": 434
      },
      {
        "page": "architecture.html",
        "t": 86,
        "d": 253
      },
      {
        "page": "asset-budget-citation-lab.html",
        "t": 98,
        "d": 379
      },
      {
        "page": "audit-sample-deliverable.html",
        "t": 67,
        "d": 251
      },
      {
        "page": "audit-scope-estimator.html",
        "t": 86,
        "d": 254
      },
      {
        "page": "audit-sow.html",
        "t": 68,
        "d": 154
      },
      {
        "page": "audit-sprint.html",
        "t": 76,
        "d": 213
      },
      {
        "page": "audit.html",
        "t": 79,
        "d": 116
      },
      {
        "page": "benchmark-playgrounds.html",
        "t": 101,
        "d": 333
      },
      {
        "page": "benchmark-repro-oss-lab.html",
        "t": 66,
        "d": 298
      },
      {
        "page": "calibration-pareto-lab.html",
        "t": 84,
        "d": 430
      },
      {
        "page": "canonical-csp-keyboard-lab.html",
        "t": 85,
        "d": 388
      },
      {
        "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "t": 205,
        "d": 527
      },
      {
        "page": "case-studies/rdna4-moe-speculative-inference-failover.html",
        "t": 173,
        "d": 504
      },
      {
        "page": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "t": 167,
        "d": 337
      },
      {
        "page": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "t": 123,
        "d": 366
      },
      {
        "page": "case-studies/unified-kv-vulkan-inference-recovery.html",
        "t": 159,
        "d": 353
      },
      {
        "page": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "t": 152,
        "d": 440
      },
      {
        "page": "case-study-readability-lab.html",
        "t": 79,
        "d": 346
      },
      {
        "page": "case-study-taxonomy-lab.html",
        "t": 98,
        "d": 187
      },
      {
        "page": "citation-entailment-pareto.html",
        "t": 100,
        "d": 307
      },
      {
        "page": "cli-mobile-telemetry-lab.html",
        "t": 84,
        "d": 182
      },
      {
        "page": "client-kit.html",
        "t": 71,
        "d": 153
      },
      {
        "page": "coding-rl-verifiable-rewards-eval.html",
        "t": 97,
        "d": 300
      },
      {
        "page": "coordinate-ruler-perceptual-gate.html",
        "t": 108,
        "d": 272
      },
      {
        "page": "crawl-canonical-jsonld-lab.html",
        "t": 76,
        "d": 382
      },
      {
        "page": "cua-dpr-sticky-explorer.html",
        "t": 85,
        "d": 210
      },
      {
        "page": "cua-grounding-lab.html",
        "t": 83,
        "d": 318
      },
      {
        "page": "cua-ruler-bench-walkthrough.html",
        "t": 92,
        "d": 402
      },
      {
        "page": "decoy-roster-identity-gate.html",
        "t": 149,
        "d": 328
      },
      {
        "page": "dom-action-replay-validator.html",
        "t": 38,
        "d": 239
      },
      {
        "page": "eval-benchmark-reproducibility.html",
        "t": 84,
        "d": 163
      },
      {
        "page": "eval-cost-estimator.html",
        "t": 81,
        "d": 244
      },
      {
        "page": "eval-drift-judge-bias-explorer.html",
        "t": 108,
        "d": 252
      },
      {
        "page": "eval-monitor-studio.html",
        "t": 69,
        "d": 217
      },
      {
        "page": "eval-pipeline-production.html",
        "t": 78,
        "d": 263
      },
      {
        "page": "eval-reliability-lab.html",
        "t": 84,
        "d": 315
      },
      {
        "page": "eval-reproduction-guide.html",
        "t": 85,
        "d": 240
      },
      {
        "page": "eval-tier-cards.html",
        "t": 62,
        "d": 241
      },
      {
        "page": "golden-set-construction.html",
        "t": 103,
        "d": 237
      },
      {
        "page": "grounding-overlay-lab.html",
        "t": 90,
        "d": 418
      },
      {
        "page": "grounding-pareto-frontier.html",
        "t": 68,
        "d": 147
      },
      {
        "page": "h3-clip-showcase.html",
        "t": 56,
        "d": 180
      },
      {
        "page": "h3-seam-lipsync-explorer.html",
        "t": 52,
        "d": 178
      },
      {
        "page": "h3-social-gallery.html",
        "t": 47,
        "d": 204
      },
      {
        "page": "h3-video-eval-walkthrough.html",
        "t": 94,
        "d": 409
      },
      {
        "page": "hallucination-frontier-lab.html",
        "t": 94,
        "d": 371
      },
      {
        "page": "index.html",
        "t": 69,
        "d": 245
      },
      {
        "page": "inference-economics-lab.html",
        "t": 83,
        "d": 264
      },
      {
        "page": "interview-mode.html",
        "t": 40,
        "d": 185
      },
      {
        "page": "jepa-collapse-curve-demo.html",
        "t": 49,
        "d": 169
      },
      {
        "page": "jepa-occlusion-probe-walkthrough.html",
        "t": 41,
        "d": 290
      },
      {
        "page": "jepa-vs-llm-eval-translation-matrix.html",
        "t": 74,
        "d": 241
      },
      {
        "page": "jepa-world-model-latent-prediction-eval.html",
        "t": 77,
        "d": 259
      },
      {
        "page": "jsonld-social-schema-lab.html",
        "t": 74,
        "d": 345
      },
      {
        "page": "judge-drift-check-walkthrough.html",
        "t": 38,
        "d": 358
      },
      {
        "page": "judge-drift-kappa-demo.html",
        "t": 58,
        "d": 152
      },
      {
        "page": "judge-drift-lab.html",
        "t": 83,
        "d": 289
      },
      {
        "page": "judge-drift-rubric-tiebreak-explorer.html",
        "t": 50,
        "d": 242
      },
      {
        "page": "judge-inter-run-consistency.html",
        "t": 105,
        "d": 203
      },
      {
        "page": "judge-prompt-variant-comparison.html",
        "t": 98,
        "d": 290
      },
      {
        "page": "judge-prompt-variant-matrix.html",
        "t": 89,
        "d": 343
      },
      {
        "page": "kappa-calculator.html",
        "t": 72,
        "d": 5
      },
      {
        "page": "kv-slo-cliff-explorer.html",
        "t": 35,
        "d": 224
      },
      {
        "page": "kv-slo-envelope-demo.html",
        "t": 41,
        "d": 176
      },
      {
        "page": "kv-slo-simulator.html",
        "t": 62,
        "d": 207
      },
      {
        "page": "live-3toad-moe-kv-slo.html",
        "t": 168,
        "d": 661
      },
      {
        "page": "lora-eval-on-domain-corpus.html",
        "t": 86,
        "d": 176
      },
      {
        "page": "mcp-firewall-scan-walkthrough.html",
        "t": 115,
        "d": 295
      },
      {
        "page": "media-font-budget-lab.html",
        "t": 80,
        "d": 346
      },
      {
        "page": "media-video-qa-lab.html",
        "t": 86,
        "d": 232
      },
      {
        "page": "memory-split-brain-and-fact-drift-gate.html",
        "t": 88,
        "d": 261
      },
      {
        "page": "meta-mcp-tool-discovery-firewall.html",
        "t": 92,
        "d": 267
      },
      {
        "page": "mobile-cls-weight-a11y-lab.html",
        "t": 50,
        "d": 276
      },
      {
        "page": "multi-agent-falsification-gates.html",
        "t": 109,
        "d": 282
      },
      {
        "page": "multi-provider-quota-routing.html",
        "t": 95,
        "d": 252
      },
      {
        "page": "multimodal-judge-comparison.html",
        "t": 56,
        "d": 203
      },
      {
        "page": "multimodal-reference-purity-and-node-parity-gate.html",
        "t": 93,
        "d": 281
      },
      {
        "page": "multimodal-temporal-qa-calibration.html",
        "t": 108,
        "d": 289
      },
      {
        "page": "og-cue-sheet-js-budget-lab.html",
        "t": 68,
        "d": 324
      },
      {
        "page": "oss-tools/rag-injection-fuzz/rag-attack-matrix.html",
        "t": 27,
        "d": 223
      },
      {
        "page": "oss-tools/status.html",
        "t": 35,
        "d": 196
      },
      {
        "page": "oss-tools-hub.html",
        "t": 107,
        "d": 319
      },
      {
        "page": "otel-genai-trace-silent-zombie.html",
        "t": 212,
        "d": 587
      },
      {
        "page": "page.html",
        "t": 0,
        "d": 0
      },
      {
        "page": "pass-at-k-confidence-bands.html",
        "t": 121,
        "d": 294
      },
      {
        "page": "phd-grant-eval-crosswalk.html",
        "t": 60,
        "d": 299
      },
      {
        "page": "playground.html",
        "t": 92,
        "d": 319
      },
      {
        "page": "print-checklist.html",
        "t": 47,
        "d": 195
      },
      {
        "page": "proof-matrix.html",
        "t": 58,
        "d": 208
      },
      {
        "page": "publication-impact-timeline.html",
        "t": 70,
        "d": 305
      },
      {
        "page": "rag-attack-matrix.html",
        "t": 108,
        "d": 219
      },
      {
        "page": "rag-fuzz-multiturn-demo.html",
        "t": 101,
        "d": 274
      },
      {
        "page": "rag-fuzz-payload-matrix-explorer.html",
        "t": 42,
        "d": 225
      },
      {
        "page": "rag-fuzz-playground.html",
        "t": 96,
        "d": 246
      },
      {
        "page": "rag-grounding-lab.html",
        "t": 79,
        "d": 289
      },
      {
        "page": "rag-injection-fuzz-walkthrough.html",
        "t": 113,
        "d": 378
      },
      {
        "page": "recruiter-pack.html",
        "t": 91,
        "d": 346
      },
      {
        "page": "release-gate-sim.html",
        "t": 79,
        "d": 309
      },
      {
        "page": "responsive-srcset-fieldset-lab.html",
        "t": 78,
        "d": 392
      },
      {
        "page": "safety-eval-pipeline.html",
        "t": 76,
        "d": 166
      },
      {
        "page": "security-redaction-lab.html",
        "t": 73,
        "d": 316
      },
      {
        "page": "semantic-html-csp-lab.html",
        "t": 80,
        "d": 308
      },
      {
        "page": "seo-route-budget-observatory.html",
        "t": 83,
        "d": 305
      },
      {
        "page": "silent-gateway-quota-rot-and-canary-failover.html",
        "t": 100,
        "d": 300
      },
      {
        "page": "static-site-observatory.html",
        "t": 85,
        "d": 184
      },
      {
        "page": "svg-css-print-a11y-lab.html",
        "t": 74,
        "d": 312
      },
      {
        "page": "test-suite-production-ledger-pollution-gate.html",
        "t": 92,
        "d": 287
      },
      {
        "page": "test-time-compute-memory-eval.html",
        "t": 117,
        "d": 261
      },
      {
        "page": "test-time-compute-verifier-eval.html",
        "t": 86,
        "d": 259
      },
      {
        "page": "tradeoff-calculator.html",
        "t": 97,
        "d": 187
      },
      {
        "page": "video-og-link-aspect-lab.html",
        "t": 59,
        "d": 213
      },
      {
        "page": "videos.html",
        "t": 88,
        "d": 230
      },
      {
        "page": "viewport-hitbox-margin-card.html",
        "t": 39,
        "d": 221
      },
      {
        "page": "visual-qa-viewport-lab.html",
        "t": 94,
        "d": 363
      },
      {
        "page": "vlm-computer-use-grounding.html",
        "t": 96,
        "d": 248
      },
      {
        "page": "web-governance-eval-lab.html",
        "t": 80,
        "d": 158
      },
      {
        "page": "ztb-flame.html",
        "t": 67,
        "d": 126
      }
    ],
    "rows": [
      {
        "category": "orphan",
        "code": "U5 / orphan_page",
        "page": "judge-drift-rubric-tiebreak-explorer.html",
        "metric": "Not in sitemap.xml",
        "severity": "warn",
        "detail": "HTML file present under site/ without a corresponding <loc> in site/sitemap.xml"
      },
      {
        "category": "orphan",
        "code": "U5 / orphan_page",
        "page": "kv-slo-cliff-explorer.html",
        "metric": "Not in sitemap.xml",
        "severity": "warn",
        "detail": "HTML file present under site/ without a corresponding <loc> in site/sitemap.xml"
      },
      {
        "category": "orphan",
        "code": "U5 / orphan_page",
        "page": "oss-tools/rag-injection-fuzz/rag-attack-matrix.html",
        "metric": "Not in sitemap.xml",
        "severity": "warn",
        "detail": "HTML file present under site/ without a corresponding <loc> in site/sitemap.xml"
      },
      {
        "category": "orphan",
        "code": "U5 / orphan_page",
        "page": "oss-tools/status.html",
        "metric": "Not in sitemap.xml",
        "severity": "warn",
        "detail": "HTML file present under site/ without a corresponding <loc> in site/sitemap.xml"
      },
      {
        "category": "orphan",
        "code": "U5 / orphan_page",
        "page": "page.html",
        "metric": "Not in sitemap.xml",
        "severity": "warn",
        "detail": "HTML file present under site/ without a corresponding <loc> in site/sitemap.xml"
      },
      {
        "category": "orphan",
        "code": "U5 / orphan_page",
        "page": "print-checklist.html",
        "metric": "Not in sitemap.xml",
        "severity": "warn",
        "detail": "HTML file present under site/ without a corresponding <loc> in site/sitemap.xml"
      },
      {
        "category": "orphan",
        "code": "U5 / orphan_page",
        "page": "rag-fuzz-multiturn-demo.html",
        "metric": "Not in sitemap.xml",
        "severity": "warn",
        "detail": "HTML file present under site/ without a corresponding <loc> in site/sitemap.xml"
      },
      {
        "category": "orphan",
        "code": "U5 / orphan_page",
        "page": "ztb-flame.html",
        "metric": "Not in sitemap.xml",
        "severity": "warn",
        "detail": "HTML file present under site/ without a corresponding <loc> in site/sitemap.xml"
      },
      {
        "category": "lastmod",
        "code": "L4",
        "page": "index.html",
        "metric": "lastmod < mtime",
        "severity": "warn",
        "detail": "<lastmod> 2026-12-24 is older than the page file mtime 2026-12-25"
      },
      {
        "category": "lastmod",
        "code": "L4",
        "page": "adversarial-guardrail-rag-eval.html",
        "metric": "lastmod < mtime",
        "severity": "warn",
        "detail": "<lastmod> 2026-12-20 is older than the page file mtime 2026-12-24"
      },
      {
        "category": "lastmod",
        "code": "L4",
        "page": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
        "metric": "lastmod < mtime",
        "severity": "warn",
        "detail": "<lastmod> 2026-12-20 is older than the page file mtime 2026-12-22"
      },
      {
        "category": "lastmod",
        "code": "L4",
        "page": "agent-index.html",
        "metric": "lastmod < mtime",
        "severity": "warn",
        "detail": "<lastmod> 2026-12-20 is older than the page file mtime 2026-12-22"
      },
      {
        "category": "lastmod",
        "code": "L4",
        "page": "agent-zombie-trace-walkthrough.html",
        "metric": "lastmod < mtime",
        "severity": "warn",
        "detail": "<lastmod> 2026-12-23 is older than the page file mtime 2026-12-24"
      },
      {
        "category": "lastmod",
        "code": "L4",
        "page": "agent-zombie-trace-waterfall-demo.html",
        "metric": "lastmod < mtime",
        "severity": "warn",
        "detail": "<lastmod> 2026-12-23 is older than the page file mtime 2026-12-24"
      },
      {
        "category": "lastmod",
        "code": "L4",
        "page": "architecture.html",
        "metric": "lastmod < mtime",
        "severity": "warn",
        "detail": "<lastmod> 2026-12-20 is older than the page file mtime 2026-12-22"
      },
      {
        "category": "lastmod",
        "code": "L4",
        "page": "audit-sample-deliverable.html",
        "metric": "lastmod < mtime",
        "severity": "warn",
        "detail": "<lastmod> 2026-12-20 is older than the page file mtime 2026-12-24"
      },
      {
        "category": "meta",
        "code": "description_too_long",
        "page": "live-3toad-moe-kv-slo.html",
        "metric": "title 168c / desc 661c",
        "severity": "advisory",
        "detail": "Description 661 chars (>160 SERP cap); title 168 chars"
      },
      {
        "category": "meta",
        "code": "description_too_long",
        "page": "otel-genai-trace-silent-zombie.html",
        "metric": "title 212c / desc 587c",
        "severity": "advisory",
        "detail": "Description 587 chars (>160 SERP cap); title 212 chars"
      },
      {
        "category": "meta",
        "code": "description_too_long",
        "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "metric": "title 205c / desc 527c",
        "severity": "advisory",
        "detail": "Description 527 chars (>160 SERP cap); title 205 chars"
      },
      {
        "category": "meta",
        "code": "description_too_long",
        "page": "case-studies/rdna4-moe-speculative-inference-failover.html",
        "metric": "title 173c / desc 504c",
        "severity": "advisory",
        "detail": "Description 504 chars (>160 SERP cap); title 173 chars"
      },
      {
        "category": "meta",
        "code": "description_too_long",
        "page": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "metric": "title 152c / desc 440c",
        "severity": "advisory",
        "detail": "Description 440 chars (>160 SERP cap); title 152 chars"
      },
      {
        "category": "meta",
        "code": "description_too_long",
        "page": "architecture-map.html",
        "metric": "title 95c / desc 434c",
        "severity": "advisory",
        "detail": "Description 434 chars (>160 SERP cap); title 95 chars"
      },
      {
        "category": "seo_error",
        "code": "canonical_missing",
        "page": "page.html",
        "metric": "pre-existing fragment",
        "severity": "error",
        "detail": "no <link rel=canonical> (pre-existing untracked 2-line fragment site/page.html)"
      },
      {
        "category": "seo_error",
        "code": "description_missing",
        "page": "page.html",
        "metric": "pre-existing fragment",
        "severity": "error",
        "detail": "no <meta name=description> (pre-existing untracked 2-line fragment site/page.html)"
      },
      {
        "category": "seo_error",
        "code": "title_missing",
        "page": "page.html",
        "metric": "pre-existing fragment",
        "severity": "error",
        "detail": "no <title> (pre-existing untracked 2-line fragment site/page.html)"
      }
    ]
  },
  "readability_kicker": {
    "case_studies_scanned": 6,
    "r1_long_sentences_total": 91,
    "a1_over_cap_total": 1,
    "r4_missing_exec_summary": 2,
    "index_blocks_total": 37,
    "index_grade_mean": 20.49,
    "index_grade_min": 10.55,
    "index_grade_max": 29.29,
    "index_jargon_mean_pct": 7.9,
    "index_jargon_max_pct": 22.58,
    "index_jargon_cap_pct": 20.0,
    "kicker_expected_pages": 12,
    "kicker_found_pages": 21,
    "kicker_drift_count": 11,
    "case_studies": [
      {
        "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "slug": "qwen4-3toad-mtp-cache-agent914",
        "words_200": 3938,
        "min_200": 20,
        "sentences": 81,
        "r1_long_sents": 24,
        "longest_sent_words": 511,
        "over_cap_15m": true,
        "words_230": 4228,
        "min_230": 19,
        "h2_count": 11,
        "words_per_h2": 384.4,
        "exec_summary": false,
        "fk_grade": 22.1,
        "card_findings": [
          "R4 exec_summary_missing"
        ]
      },
      {
        "page": "case-studies/rdna4-moe-speculative-inference-failover.html",
        "slug": "rdna4-moe-speculative-inference-failover",
        "words_200": 2407,
        "min_200": 13,
        "sentences": 32,
        "r1_long_sents": 15,
        "longest_sent_words": 753,
        "over_cap_15m": false,
        "words_230": 2709,
        "min_230": 12,
        "h2_count": 11,
        "words_per_h2": 246.3,
        "exec_summary": true,
        "fk_grade": 30.1,
        "card_findings": []
      },
      {
        "page": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "slug": "realtime-multimodal-agent-chat-and-fleet-orchestration",
        "words_200": 1269,
        "min_200": 7,
        "sentences": 27,
        "r1_long_sents": 9,
        "longest_sent_words": 158,
        "over_cap_15m": false,
        "words_230": 1427,
        "min_230": 7,
        "h2_count": 9,
        "words_per_h2": 158.6,
        "exec_summary": false,
        "fk_grade": 23.5,
        "card_findings": [
          "R4 exec_summary_missing"
        ]
      },
      {
        "page": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "slug": "streaming-voice-vision-taint-a11y-verification",
        "words_200": 2594,
        "min_200": 13,
        "sentences": 37,
        "r1_long_sents": 13,
        "longest_sent_words": 380,
        "over_cap_15m": false,
        "words_230": 2844,
        "min_230": 13,
        "h2_count": 12,
        "words_per_h2": 237.0,
        "exec_summary": true,
        "fk_grade": 28.1,
        "card_findings": []
      },
      {
        "page": "case-studies/unified-kv-vulkan-inference-recovery.html",
        "slug": "unified-kv-vulkan-inference-recovery",
        "words_200": 1778,
        "min_200": 9,
        "sentences": 33,
        "r1_long_sents": 11,
        "longest_sent_words": 340,
        "over_cap_15m": false,
        "words_230": 1985,
        "min_230": 9,
        "h2_count": 10,
        "words_per_h2": 198.5,
        "exec_summary": true,
        "fk_grade": 24.7,
        "card_findings": []
      },
      {
        "page": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "slug": "zero-flicker-viseme-motion-graph-avatar",
        "words_200": 2833,
        "min_200": 15,
        "sentences": 48,
        "r1_long_sents": 19,
        "longest_sent_words": 401,
        "over_cap_15m": false,
        "words_230": 3054,
        "min_230": 14,
        "h2_count": 12,
        "words_per_h2": 254.5,
        "exec_summary": true,
        "fk_grade": 26.4,
        "card_findings": []
      }
    ],
    "index_blocks": [
      {
        "label": "hero",
        "words": 138,
        "grade": 13.99,
        "ease": 35.75,
        "jargon_pct": 9.42,
        "hits": [
          "Eval",
          "Judge",
          "quota",
          "routing",
          "grounding",
          "artifact"
        ]
      },
      {
        "label": "CS 01",
        "words": 37,
        "grade": 16.7,
        "ease": 41.24,
        "jargon_pct": 5.41,
        "hits": [
          "Eval",
          "harness"
        ]
      },
      {
        "label": "CS 02",
        "words": 31,
        "grade": 21.62,
        "ease": -4.75,
        "jargon_pct": 22.58,
        "hits": [
          "LoRA",
          "Fine-Tune",
          "Eval",
          "Base-vs-adapter",
          "transfer",
          "adapter"
        ]
      },
      {
        "label": "CS 03",
        "words": 34,
        "grade": 18.84,
        "ease": 20.54,
        "jargon_pct": 17.65,
        "hits": [
          "Multimodal",
          "Judge",
          "judge",
          "qwen-vl",
          "Pearson",
          "MAE"
        ]
      },
      {
        "label": "CS 04",
        "words": 30,
        "grade": 21.68,
        "ease": -6.91,
        "jargon_pct": 6.67,
        "hits": [
          "Eval",
          "Pipeline"
        ]
      },
      {
        "label": "CS 05",
        "words": 52,
        "grade": 14.07,
        "ease": 40.53,
        "jargon_pct": 3.85,
        "hits": [
          "Eval",
          "JSON"
        ]
      },
      {
        "label": "CS 06",
        "words": 51,
        "grade": 25.59,
        "ease": 2.46,
        "jargon_pct": 7.84,
        "hits": [
          "judge",
          "ArcFace",
          "cosine",
          "DeepEval"
        ]
      },
      {
        "label": "CS 07",
        "words": 51,
        "grade": 10.55,
        "ease": 64.83,
        "jargon_pct": 5.88,
        "hits": [
          "Judge",
          "multimodal",
          "judge"
        ]
      },
      {
        "label": "CS 08",
        "words": 60,
        "grade": 12.43,
        "ease": 59.36,
        "jargon_pct": 8.33,
        "hits": [
          "Judge",
          "judge",
          "JSON",
          "rubric",
          "kappa"
        ]
      },
      {
        "label": "CS 09",
        "words": 76,
        "grade": 16.0,
        "ease": 48.04,
        "jargon_pct": 6.58,
        "hits": [
          "Generalize",
          "judge",
          "judge",
          "CLUSTER",
          "bootstrap"
        ]
      },
      {
        "label": "CS 10",
        "words": 48,
        "grade": 26.73,
        "ease": -11.08,
        "jargon_pct": 12.5,
        "hits": [
          "Meta-MCP",
          "Meta-MCP",
          "latency",
          "schema",
          "token",
          "tokens"
        ]
      },
      {
        "label": "CS 11",
        "words": 52,
        "grade": 28.74,
        "ease": -18.4,
        "jargon_pct": 5.77,
        "hits": [
          "Falsification",
          "LLM",
          "hallucination"
        ]
      },
      {
        "label": "CS 12",
        "words": 54,
        "grade": 29.29,
        "ease": -18.74,
        "jargon_pct": 11.11,
        "hits": [
          "decoy",
          "embedding",
          "roster",
          "VLM",
          "parallax",
          "aliasing"
        ]
      },
      {
        "label": "CS 13",
        "words": 46,
        "grade": 23.13,
        "ease": 11.18,
        "jargon_pct": 10.87,
        "hits": [
          "VLM",
          "Grounding",
          "grounding",
          "grounding",
          "grounding"
        ]
      },
      {
        "label": "CS 14",
        "words": 47,
        "grade": 11.11,
        "ease": 43.33,
        "jargon_pct": 4.26,
        "hits": [
          "Routing",
          "Quota"
        ]
      },
      {
        "label": "CS 15",
        "words": 66,
        "grade": 19.27,
        "ease": 15.68,
        "jargon_pct": 13.64,
        "hits": [
          "Embedding",
          "Decoy",
          "VLM",
          "cosine",
          "decoy",
          "roster"
        ]
      },
      {
        "label": "CS 16",
        "words": 48,
        "grade": 23.53,
        "ease": 11.83,
        "jargon_pct": 2.08,
        "hits": [
          "Grounding"
        ]
      },
      {
        "label": "CS 17",
        "words": 42,
        "grade": 22.14,
        "ease": 11.12,
        "jargon_pct": 4.76,
        "hits": [
          "routing",
          "schema"
        ]
      },
      {
        "label": "CS 18",
        "words": 45,
        "grade": 27.13,
        "ease": -19.32,
        "jargon_pct": 6.67,
        "hits": [
          "Multimodal",
          "pipeline",
          "GPU"
        ]
      },
      {
        "label": "CS 19",
        "words": 60,
        "grade": 26.89,
        "ease": 9.17,
        "jargon_pct": 3.33,
        "hits": [
          "Quota-Rot",
          "quota"
        ]
      },
      {
        "label": "CS 20",
        "words": 43,
        "grade": 25.33,
        "ease": -9.94,
        "jargon_pct": 0.0,
        "hits": []
      },
      {
        "label": "CS 21",
        "words": 33,
        "grade": 15.52,
        "ease": 42.59,
        "jargon_pct": 18.18,
        "hits": [
          "Unified-KV",
          "Vulkan",
          "Inference",
          "kv-unified",
          "Vulkan",
          "MoE"
        ]
      },
      {
        "label": "CS 22",
        "words": 49,
        "grade": 18.93,
        "ease": 46.6,
        "jargon_pct": 6.12,
        "hits": [
          "MoE",
          "Speculative",
          "Inference"
        ]
      },
      {
        "label": "CS 23",
        "words": 27,
        "grade": 17.23,
        "ease": 19.63,
        "jargon_pct": 3.7,
        "hits": [
          "Viseme"
        ]
      },
      {
        "label": "CS 24",
        "words": 47,
        "grade": 18.31,
        "ease": 47.53,
        "jargon_pct": 0.0,
        "hits": []
      },
      {
        "label": "CS 25",
        "words": 64,
        "grade": 26.33,
        "ease": 20.26,
        "jargon_pct": 6.25,
        "hits": [
          "Qwen",
          "Inference",
          "Speculative",
          "prefill"
        ]
      },
      {
        "label": "CS 26",
        "words": 59,
        "grade": 24.82,
        "ease": 22.2,
        "jargon_pct": 13.56,
        "hits": [
          "Multimodal",
          "GPU",
          "CUDA",
          "Quota-Isolated",
          "GPU",
          "GPU"
        ]
      },
      {
        "label": "CS 27",
        "words": 24,
        "grade": 20.32,
        "ease": -7.87,
        "jargon_pct": 4.17,
        "hits": [
          "Eval"
        ]
      },
      {
        "label": "CS 28",
        "words": 22,
        "grade": 21.42,
        "ease": -19.3,
        "jargon_pct": 0.0,
        "hits": []
      },
      {
        "label": "CS 29",
        "words": 28,
        "grade": 16.4,
        "ease": 27.34,
        "jargon_pct": 17.86,
        "hits": [
          "LLM",
          "Eval",
          "token-level",
          "LLM",
          "eval"
        ]
      },
      {
        "label": "CS 30",
        "words": 33,
        "grade": 19.45,
        "ease": 14.39,
        "jargon_pct": 0.0,
        "hits": []
      },
      {
        "label": "CS 31",
        "words": 38,
        "grade": 16.31,
        "ease": 45.82,
        "jargon_pct": 7.89,
        "hits": [
          "Sparse-MoE",
          "KV-Cache",
          "Qwen"
        ]
      },
      {
        "label": "CS 32",
        "words": 34,
        "grade": 20.23,
        "ease": 10.59,
        "jargon_pct": 8.82,
        "hits": [
          "GenAI",
          "OTel-shaped",
          "telemetry"
        ]
      },
      {
        "label": "CS 33",
        "words": 32,
        "grade": 23.07,
        "ease": -13.35,
        "jargon_pct": 6.25,
        "hits": [
          "Multimodal",
          "tool-schema"
        ]
      },
      {
        "label": "CS 34",
        "words": 29,
        "grade": 23.39,
        "ease": -20.97,
        "jargon_pct": 13.79,
        "hits": [
          "RAG",
          "Latency",
          "Token",
          "hallucination"
        ]
      },
      {
        "label": "CS 35",
        "words": 37,
        "grade": 20.21,
        "ease": 16.09,
        "jargon_pct": 10.81,
        "hits": [
          "Guardrail",
          "RAG",
          "RAG",
          "Qwen"
        ]
      },
      {
        "label": "CS 36",
        "words": 35,
        "grade": 21.32,
        "ease": 4.53,
        "jargon_pct": 5.71,
        "hits": [
          "Qwen",
          "token"
        ]
      }
    ],
    "kicker_drifts": [
      {
        "kind": "count_mismatch",
        "page": "index.html",
        "detail": "ve-kicker pages 21 != 12"
      },
      {
        "kind": "unlinked_kicker",
        "page": "adversarial-guardrail-rag-eval.html",
        "detail": "page adversarial-guardrail-rag-eval.html: ve-kicker but no index card links it"
      },
      {
        "kind": "unlinked_kicker",
        "page": "coding-rl-verifiable-rewards-eval.html",
        "detail": "page coding-rl-verifiable-rewards-eval.html: ve-kicker but no index card links it"
      },
      {
        "kind": "unlinked_kicker",
        "page": "eval-monitor-studio.html",
        "detail": "page eval-monitor-studio.html: ve-kicker but no index card links it"
      },
      {
        "kind": "vocab_drift",
        "page": "eval-monitor-studio.html",
        "detail": "page eval-monitor-studio.html: kicker 'Eval Monitor Studio &middot; 30s explainer' outside the unified vocabulary"
      },
      {
        "kind": "unlinked_kicker",
        "page": "jepa-vs-llm-eval-translation-matrix.html",
        "detail": "page jepa-vs-llm-eval-translation-matrix.html: ve-kicker but no index card links it"
      },
      {
        "kind": "unlinked_kicker",
        "page": "jepa-world-model-latent-prediction-eval.html",
        "detail": "page jepa-world-model-latent-prediction-eval.html: ve-kicker but no index card links it"
      },
      {
        "kind": "unlinked_kicker",
        "page": "meta-mcp-tool-discovery-firewall.html",
        "detail": "page meta-mcp-tool-discovery-firewall.html: ve-kicker but no index card links it"
      },
      {
        "kind": "unlinked_kicker",
        "page": "multi-agent-falsification-gates.html",
        "detail": "page multi-agent-falsification-gates.html: ve-kicker but no index card links it"
      },
      {
        "kind": "unlinked_kicker",
        "page": "otel-genai-trace-silent-zombie.html",
        "detail": "page otel-genai-trace-silent-zombie.html: ve-kicker but no index card links it"
      },
      {
        "kind": "unlinked_kicker",
        "page": "safety-eval-pipeline.html",
        "detail": "page safety-eval-pipeline.html: ve-kicker but no index card links it"
      }
    ]
  },
  "bundle_feed_deck": {
    "pages_scanned": 126,
    "bundles_on_disk": 176,
    "referenced_bundles": 174,
    "bundles_total_bytes": 6958364,
    "bundles_total_kb": 6795.3,
    "external_cdn_hits": 0,
    "allowed_hosts": [
      "jonathonhendersonphd.com"
    ],
    "budgets": {
      "max_asset_kb": 320,
      "max_page_kb": 640,
      "max_total_kb": 1792
    },
    "violations": [
      {
        "rule": "bundle_over_budget",
        "file": "seo-route-budget-observatory-data.js",
        "detail": "348889 bytes > 320 KB"
      },
      {
        "rule": "duplicate_bundle_bytes",
        "file": "site/",
        "detail": "site css+js total 6958364 bytes > 1792 KB"
      }
    ],
    "top_bundles": [
      {
        "file": "seo-route-budget-observatory-data.js",
        "ext": "js",
        "bytes": 348889,
        "kb": 340.7
      },
      {
        "file": "ot-span-sim-data.js",
        "ext": "js",
        "bytes": 303564,
        "kb": 296.4
      },
      {
        "file": "jsonld-social-schema-lab-data.js",
        "ext": "js",
        "bytes": 280036,
        "kb": 273.5
      },
      {
        "file": "a11y-landmark-motion-lab-data.js",
        "ext": "js",
        "bytes": 217026,
        "kb": 211.9
      },
      {
        "file": "cli-mobile-telemetry-lab-data.js",
        "ext": "js",
        "bytes": 164480,
        "kb": 160.6
      },
      {
        "file": "semantic-html-csp-lab-data.js",
        "ext": "js",
        "bytes": 153445,
        "kb": 149.8
      },
      {
        "file": "web-governance-eval-lab-data.js",
        "ext": "js",
        "bytes": 139701,
        "kb": 136.4
      },
      {
        "file": "playground.js",
        "ext": "js",
        "bytes": 136516,
        "kb": 133.3
      },
      {
        "file": "asset-budget-citation-lab-data.js",
        "ext": "js",
        "bytes": 107679,
        "kb": 105.2
      },
      {
        "file": "visual-qa-viewport-lab-data.js",
        "ext": "js",
        "bytes": 107367,
        "kb": 104.9
      },
      {
        "file": "media-font-budget-lab-data.js",
        "ext": "js",
        "bytes": 104115,
        "kb": 101.7
      },
      {
        "file": "style.css",
        "ext": "css",
        "bytes": 103244,
        "kb": 100.8
      }
    ],
    "fragment_targets": {
      "pages_scanned": 118,
      "findings": 0,
      "advisories": 0,
      "counts": {
        "fragment_target_missing": 0,
        "duplicate_id": 0,
        "cross_page_fragment_unresolved": 0,
        "cross_page_target_missing": 0,
        "legacy_name_anchor": 0
      },
      "top_id_pages": [
        {
          "page": "index.html",
          "ids": 121
        },
        {
          "page": "playground.html",
          "ids": 119
        },
        {
          "page": "interview-mode.html",
          "ids": 80
        },
        {
          "page": "calibration-pareto-lab.html",
          "ids": 77
        },
        {
          "page": "videos.html",
          "ids": 74
        },
        {
          "page": "web-governance-eval-lab.html",
          "ids": 74
        },
        {
          "page": "proof-matrix.html",
          "ids": 71
        },
        {
          "page": "hallucination-frontier-lab.html",
          "ids": 70
        },
        {
          "page": "release-gate-sim.html",
          "ids": 69
        },
        {
          "page": "case-study-taxonomy-lab.html",
          "ids": 67
        }
      ]
    },
    "feed_parity": {
      "feed_entries": 45,
      "feed_bytes": 34771,
      "build_feed_check_rc": 1,
      "build_feed_in_sync": false,
      "llms_lines": 129,
      "llms_bytes": 49467,
      "refresh_llms_check_rc": 1,
      "refresh_note": "Committed site/feed.xml (45 entries) and site/llms.txt (129 lines) reflect additive post-W254/W408 lab registrations; both checkers exit rc=1 honestly to flag regeneration delta."
    }
  },
  "scripts": [
    {
      "name": "check_breadcrumb_jsonld.py",
      "group": "jsonld",
      "wave": "W174",
      "lines": 702,
      "bytes": 29832,
      "rc": 2,
      "desc": "BreadcrumbList JSON-LD & visible nav hierarchy validator",
      "cmd": "python3 scripts/check_breadcrumb_jsonld.py --quiet",
      "summary": "126 pages (6 nav, 2 JSON-LD): 10 findings (6 B1, 4 B6), 118 A3 adv"
    },
    {
      "name": "check_person_jsonld.py",
      "group": "jsonld",
      "wave": "W264",
      "lines": 284,
      "bytes": 10785,
      "rc": 2,
      "desc": "Person/Organization JSON-LD identity & name/URL parity checker",
      "cmd": "python3 scripts/check_person_jsonld.py --md /tmp/person.md --json /tmp/person.json --quiet",
      "summary": "116 Person nodes (3 name variants): 58 findings (45 S3 name drift, 13 S1 URL drift)"
    },
    {
      "name": "check_videoobject_jsonld.py",
      "group": "jsonld",
      "wave": "W343",
      "lines": 599,
      "bytes": 24177,
      "rc": 1,
      "desc": "VideoObject JSON-LD required-field, duplicate & timezone validator",
      "cmd": "python3 scripts/check_videoobject_jsonld.py --json",
      "summary": "126 pages, 99 VideoObjects, 0 unparsable: 52 V12 dup findings, 71 A2 tz adv"
    },
    {
      "name": "check_anchor_jsonld.py",
      "group": "jsonld",
      "wave": "W75",
      "lines": 368,
      "bytes": 14211,
      "rc": 0,
      "desc": "Same/cross-page anchor fragment & JSON-LD @graph/@type smoke gate",
      "cmd": "python3 scripts/check_anchor_jsonld.py --json",
      "summary": "126 pages, 300 fragments (0 broken), 3491 IDs (0 dup), 128 JSON-LD / 169 typed"
    },
    {
      "name": "check_sitemap_lastmod_parity.py",
      "group": "sitemap",
      "wave": "W297",
      "lines": 373,
      "bytes": 16027,
      "rc": 1,
      "desc": "sitemap.xml <lastmod> date-validity & file-mtime parity verifier",
      "cmd": "python3 scripts/check_sitemap_lastmod_parity.py --json",
      "summary": "118 locs vs 126 pages: 72 findings (64 L4 stale lastmod, 8 U5 uncovered)"
    },
    {
      "name": "check_sitemap_sync.py",
      "group": "sitemap",
      "wave": "W175",
      "lines": 231,
      "bytes": 8734,
      "rc": 2,
      "desc": "Two-way sitemap.xml vs site HTML stale/orphan coverage diff",
      "cmd": "python3 scripts/check_sitemap_sync.py --json",
      "summary": "118 locs vs 126 files: 0 stale URLs, 8 orphan pages"
    },
    {
      "name": "check_meta_description_bounds.py",
      "group": "sitemap",
      "wave": "W298",
      "lines": 373,
      "bytes": 16787,
      "rc": 1,
      "desc": "Title & meta-description SERP char-bounds & OG parity auditor",
      "cmd": "python3 scripts/check_meta_description_bounds.py --json",
      "summary": "126 pages: 276 findings (2 errors on page.html, 117 desc>160, 103 title>60, 52 OG mismatch)"
    },
    {
      "name": "check_seo_meta.py",
      "group": "sitemap",
      "wave": "W253",
      "lines": 215,
      "bytes": 9284,
      "rc": 2,
      "desc": "Site-wide canonical, unique title, description & JSON-LD smoke check",
      "cmd": "python3 scripts/check_seo_meta.py --json",
      "summary": "125/126 canonical/desc/unique-title OK (0 title dups); 3 violations all on untracked page.html"
    },
    {
      "name": "check_case_study_readability.py",
      "group": "readability",
      "wave": "W177",
      "lines": 329,
      "bytes": 13042,
      "rc": 2,
      "desc": "Case-study word count, 200 wpm read-time & >40w sentence auditor",
      "cmd": "python3 scripts/check_case_study_readability.py --quiet",
      "summary": "6 case-studies pages: 98 R1 (>40w) findings, 3 A1 (>15m) advisories; E1 exec-summary FK-grade ceiling 9.0 -> 0 (W416: EXEC_RE now matches the aria-labelledby form every real page uses, so the law actually measures — blocks score 5.32-8.16)"
    },
    {
      "name": "check_case_study_reading_cards.py",
      "group": "readability",
      "wave": "W336",
      "lines": 201,
      "bytes": 7101,
      "rc": 2,
      "desc": "Case-study 230 wpm reading-card, H2 density, FK grade & exec-summary gate",
      "cmd": "python3 scripts/check_case_study_reading_cards.py --quiet",
      "summary": "6 reading cards (230 wpm, FK 22.1-30.1): 2 R4 exec_summary_missing (CS 25, CS 26)"
    },
    {
      "name": "check_readability.py",
      "group": "readability",
      "wave": "W76",
      "lines": 320,
      "bytes": 12363,
      "rc": 2,
      "desc": "Index hero & 36 CS card Flesch-Kincaid grade & jargon-density grader",
      "cmd": "python3 scripts/check_readability.py --json",
      "summary": "index.html hero + 36 CS cards (FK mean 20.49, jargon 7.9%): 1 finding (CS 02 jargon 22.6%)"
    },
    {
      "name": "check_kicker_parity.py",
      "group": "readability",
      "wave": "W339",
      "lines": 145,
      "bytes": 5736,
      "rc": 1,
      "desc": "Standalone ve-kicker vocabulary & index explainer-card parity check",
      "cmd": "python3 scripts/check_kicker_parity.py",
      "summary": "21 ve-kicker pages vs 12 expected: 11 DRIFT lines (9 unlinked pages + 1 non-unified eval-monitor-studio kicker)"
    },
    {
      "name": "check_bundle_and_cdn.py",
      "group": "bundle",
      "wave": "W234",
      "lines": 326,
      "bytes": 14849,
      "rc": 1,
      "desc": "Zero-CDN self-hosted origin & CSS/JS per-asset/total byte-budget gate",
      "cmd": "python3 scripts/check_bundle_and_cdn.py --json",
      "summary": "126 pages, 176 CSS/JS bundles (6795.3 KB), 0 external CDNs, 2 budget alerts"
    },
    {
      "name": "check_fragment_targets.py",
      "group": "bundle",
      "wave": "W295",
      "lines": 291,
      "bytes": 12153,
      "rc": 0,
      "desc": "Internal fragment-target, duplicate-ID & cross-page anchor audit",
      "cmd": "python3 scripts/check_fragment_targets.py --json",
      "summary": "118 root pages scanned: 0 missing fragments, 0 dup IDs, 0 unresolved cross-page refs (clean rc=0)"
    },
    {
      "name": "build_feed.py",
      "group": "bundle",
      "wave": "W408",
      "lines": 128,
      "bytes": 4974,
      "rc": 1,
      "desc": "Standalone stdlib RFC 4287 Atom feed builder & --check parity verifier",
      "cmd": "python3 scripts/build_feed.py --check",
      "summary": "site/feed.xml: 45 Atom entries (34771 B); --check reports in_sync=false (post-W408 commit timestamp delta)"
    },
    {
      "name": "refresh_feeds_and_llms.py",
      "group": "bundle",
      "wave": "W254",
      "lines": 501,
      "bytes": 24446,
      "rc": 1,
      "desc": "Single-source-of-truth Atom feed.xml & llms.txt drift detector",
      "cmd": "python3 scripts/refresh_feeds_and_llms.py --check --llms-only",
      "summary": "site/llms.txt: 129 lines (49467 B); --check --llms-only reports additive lab-catalog drift vs W254 generator"
    }
  ]
};
