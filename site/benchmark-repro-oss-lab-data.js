// benchmark-repro-oss-lab-data.js — PF-41 / W87-2 read-only data snapshot.
// Generated offline from 14 stdlib CLI auditors in scripts/ (5,315 lines, 212,641 bytes).
// Line comments only throughout this file — never block comments.
// Zero external URLs, zero local home paths, zero RFC1918/CGNAT IPs, zero raw mailto.
window.BENCHMARK_REPRO_OSS_DATA = {
  "schema": "l3-portfolio/benchmark-repro-oss-lab-data/v1",
  "feature_id": "PF-41",
  "wave": "W87-2",
  "pii_paths": 0,
  "n_scripts": 14,
  "scripts_lines_total": 5315,
  "scripts_bytes_total": 212641,
  "census_note": {
    "snapshot_date": "2026-12-25",
    "includes_untracked_fragment": "site/page.html",
    "anchor_graph_pages": 124,
    "chart_coverage_pages": 124,
    "markdown_case_studies": 33,
    "html_case_studies": 6,
    "feed_sync_note": "build_walkthrough_release_feed.py --check reports in_sync=false because working-tree git timestamps/entries differ from committed site/feed.xml; --check-sitemap resolves 47/47 URLs with 0 missing.",
    "notebook_note": "check_notebook_repro.py runs in synthetic fixture mode (--synth clean and --synth violations) with 0 findings on clean and 3 on violations."
  },
  "scripts": [
    {
      "name": "check_benchmark_seed_repro.py",
      "lab": "repro-verifier",
      "lines": 431,
      "bytes": 18321,
      "status": "clean",
      "rc": 0,
      "summary": "16/16 reproduced",
      "description": "Re-runs 16 seeded benchmarks offline at AST-verified recorded seeds",
      "command": "python3 scripts/check_benchmark_seed_repro.py --json"
    },
    {
      "name": "check_chart_seed_repro.py",
      "lab": "repro-verifier",
      "lines": 527,
      "bytes": 22070,
      "status": "clean",
      "rc": 0,
      "summary": "2/2 charts reproduced, 5 advisories",
      "description": "Verifies backed data-cs-chart SVGs reproduce from seed/fixture inputs",
      "command": "python3 scripts/check_chart_seed_repro.py --json"
    },
    {
      "name": "check_chart_data_consistency.py",
      "lab": "repro-verifier",
      "lines": 507,
      "bytes": 19021,
      "status": "clean",
      "rc": 0,
      "summary": "0 violations, 7/212 declared",
      "description": "Audits inline SVG chart coverage and declared-unverified advisories",
      "command": "python3 scripts/check_chart_data_consistency.py --json"
    },
    {
      "name": "check_notebook_repro.py",
      "lab": "repro-verifier",
      "lines": 354,
      "bytes": 12365,
      "status": "clean",
      "rc": 0,
      "summary": "clean=0, viol=3 (synth)",
      "description": "Checks notebook cell order, markdown headers, and RNG seeding",
      "command": "python3 scripts/check_notebook_repro.py --synth --synth-mode clean --json"
    },
    {
      "name": "check_benchmark_citation_coverage.py",
      "lab": "metric-citations",
      "lines": 297,
      "bytes": 12781,
      "status": "clean",
      "rc": 0,
      "summary": "2,851 claims, 0 broken",
      "description": "Measures numeric claim citation coverage across 33 Markdown studies",
      "command": "python3 scripts/check_benchmark_citation_coverage.py"
    },
    {
      "name": "check_case_study_metric_claims.py",
      "lab": "metric-citations",
      "lines": 383,
      "bytes": 14903,
      "status": "clean",
      "rc": 0,
      "summary": "6 pages, 0 findings",
      "description": "Checks HTML chart values, units, JSON pointers, and aria-labels",
      "command": "python3 scripts/check_case_study_metric_claims.py --quiet"
    },
    {
      "name": "check_case_study_skimmability.py",
      "lab": "metric-citations",
      "lines": 448,
      "bytes": 15760,
      "status": "findings",
      "rc": 2,
      "summary": "47 findings (3 P1, 44 V1)",
      "description": "Audits paragraph word budgets, heading density, and visual cadence",
      "command": "python3 scripts/check_case_study_skimmability.py"
    },
    {
      "name": "check_walkthrough_hook_parity.py",
      "lab": "walkthrough-feed",
      "lines": 349,
      "bytes": 14295,
      "status": "clean",
      "rc": 0,
      "summary": "8/8 hooks, 0 violations",
      "description": "Enforces VideoObject, preload=none, poster, and hook12.css parity",
      "command": "python3 scripts/check_walkthrough_hook_parity.py --json"
    },
    {
      "name": "build_walkthrough_release_feed.py",
      "lab": "walkthrough-feed",
      "lines": 298,
      "bytes": 11730,
      "status": "drift",
      "rc": 1,
      "summary": "check in_sync=false; sitemap 47/47",
      "description": "Checks site/feed.xml Atom freshness and sitemap/GitHub URL resolution",
      "command": "python3 scripts/build_walkthrough_release_feed.py --check-sitemap"
    },
    {
      "name": "check_oss_hub_validation.py",
      "lab": "oss-anchor-deck",
      "lines": 414,
      "bytes": 15447,
      "status": "findings",
      "rc": 2,
      "summary": "6 og_title_mismatch (O2)",
      "description": "Validates 13 OSS-hub pages for sitemap, og:title, and JSON-LD parity",
      "command": "python3 scripts/check_oss_hub_validation.py --json"
    },
    {
      "name": "check_oss_readiness_parity.py",
      "lab": "oss-anchor-deck",
      "lines": 161,
      "bytes": 6668,
      "status": "clean",
      "rc": 0,
      "summary": "clean, 0 findings",
      "description": "Cross-checks #oss-compare-matrix against LAUNCH-READINESS.md",
      "command": "python3 scripts/check_oss_readiness_parity.py --json"
    },
    {
      "name": "check_index_roster_parity.py",
      "lab": "oss-anchor-deck",
      "lines": 416,
      "bytes": 17375,
      "status": "clean",
      "rc": 0,
      "summary": "8 hooks, 8 tools, 96 llms, 116 locs",
      "description": "Confirms 8 tools & 8 hooks stay aligned across sitemap, llms & hooks",
      "command": "python3 scripts/check_index_roster_parity.py --json"
    },
    {
      "name": "check_demo_links_summary.py",
      "lab": "oss-anchor-deck",
      "lines": 377,
      "bytes": 16413,
      "status": "clean",
      "rc": 0,
      "summary": "39 pages, 510 anchors, 0 findings",
      "description": "Verifies repo/demo anchor formats across 39 HTML+Markdown case studies",
      "command": "python3 scripts/check_demo_links_summary.py --json"
    },
    {
      "name": "check_link_anchor_graph.py",
      "lab": "oss-anchor-deck",
      "lines": 353,
      "bytes": 15492,
      "status": "clean",
      "rc": 0,
      "summary": "124 pages, 3,430 refs, 0 L1-L3",
      "description": "Single-pass L1-L3 link/escape/fragment graph & orphan census",
      "command": "python3 scripts/check_link_anchor_graph.py --json"
    }
  ],
  "repro": {
    "summary": {
      "benchmarks_total": 16,
      "benchmarks_reproduced": 16,
      "seed_42_count": 14,
      "alt_seed_count": 2,
      "exempt_benchmarks": 3,
      "exempt_fields_total": 4,
      "diffs_total": 0
    },
    "benchmarks": [
      {
        "id": "coordinate-ruler",
        "run": "coordinate-ruler-perceptual-gate",
        "script": "eval_ruler_perceptual.py",
        "recorded_seed": 42,
        "harness_seed": 42,
        "fresh_seed": 42,
        "status": "reproduced",
        "exempt_count": 0,
        "exempt": [],
        "diffs_count": 0
      },
      {
        "id": "decoy-roster",
        "run": "decoy-roster-identity-gate",
        "script": "eval_decoy_roster.py",
        "recorded_seed": 42,
        "harness_seed": 42,
        "fresh_seed": 42,
        "status": "reproduced",
        "exempt_count": 1,
        "exempt": [
          "scope.production_matchers_available: True -> False"
        ],
        "diffs_count": 0
      },
      {
        "id": "memory-drift",
        "run": "memory-split-brain-fact-drift",
        "script": "eval_memory_drift.py",
        "recorded_seed": 42,
        "harness_seed": 42,
        "fresh_seed": 42,
        "status": "reproduced",
        "exempt_count": 0,
        "exempt": [],
        "diffs_count": 0
      },
      {
        "id": "meta-mcp-firewall",
        "run": "meta-mcp-firewall",
        "script": "eval_gateway.py",
        "recorded_seed": 42,
        "harness_seed": 42,
        "fresh_seed": 42,
        "status": "reproduced",
        "exempt_count": 2,
        "exempt": [
          "headline.latency_p50_ms: 2.3439 -> 2.3703",
          "headline.latency_p95_ms: 3.7634 -> 26.4425"
        ],
        "diffs_count": 0
      },
      {
        "id": "multi-agent-falsification",
        "run": "multi-agent-falsification",
        "script": "eval_orchestrator.py",
        "recorded_seed": 42,
        "harness_seed": 42,
        "fresh_seed": 42,
        "status": "reproduced",
        "exempt_count": 0,
        "exempt": [],
        "diffs_count": 0
      },
      {
        "id": "reference-node-parity",
        "run": "multimodal-reference-node-parity",
        "script": "eval_reference_node_parity.py",
        "recorded_seed": 42,
        "harness_seed": 42,
        "fresh_seed": 42,
        "status": "reproduced",
        "exempt_count": 0,
        "exempt": [],
        "diffs_count": 0
      },
      {
        "id": "temporal-qa",
        "run": "multimodal-temporal-qa",
        "script": "eval_video_qa.py",
        "recorded_seed": 42,
        "harness_seed": 42,
        "fresh_seed": 42,
        "status": "reproduced",
        "exempt_count": 0,
        "exempt": [],
        "diffs_count": 0
      },
      {
        "id": "ledger-pollution",
        "run": "production-ledger-pollution-gate",
        "script": "eval_ledger_pollution_gate.py",
        "recorded_seed": 42,
        "harness_seed": 42,
        "fresh_seed": 42,
        "status": "reproduced",
        "exempt_count": 0,
        "exempt": [],
        "diffs_count": 0
      },
      {
        "id": "provider-routing",
        "run": "provider-routing-eval",
        "script": "eval_routing.py",
        "recorded_seed": 42,
        "harness_seed": 42,
        "fresh_seed": 42,
        "status": "reproduced",
        "exempt_count": 1,
        "exempt": [
          "scope.ladder_drift: {'pinned_fingerprint': 'b5c83e63c44fc0f2e2a30abcca019b85d0e7b4ee7caa63b4eb779b1b9d6dc709', 'pinned_rungs': 9, 'live_rung"
        ],
        "diffs_count": 0
      },
      {
        "id": "gateway-canary",
        "run": "silent-gateway-quota-rot",
        "script": "eval_gateway_canary.py",
        "recorded_seed": 42,
        "harness_seed": 42,
        "fresh_seed": 42,
        "status": "reproduced",
        "exempt_count": 0,
        "exempt": [],
        "diffs_count": 0
      },
      {
        "id": "vlm-grounding",
        "run": "vlm-grounding-eval",
        "script": "eval_grounding.py",
        "recorded_seed": 42,
        "harness_seed": 42,
        "fresh_seed": 42,
        "status": "reproduced",
        "exempt_count": 0,
        "exempt": [],
        "diffs_count": 0
      },
      {
        "id": "otel-spans",
        "run": "otel-genai-trace-eval",
        "script": "otel_span_profiler.py",
        "recorded_seed": 20261219,
        "harness_seed": 20261219,
        "fresh_seed": 20261219,
        "status": "reproduced",
        "exempt_count": 0,
        "exempt": [],
        "diffs_count": 0
      },
      {
        "id": "citation-entailment",
        "run": "citation-entailment-pareto",
        "script": "citation_entailment_bench.py",
        "recorded_seed": 42,
        "harness_seed": 42,
        "fresh_seed": 42,
        "status": "reproduced",
        "exempt_count": 0,
        "exempt": [],
        "diffs_count": 0
      },
      {
        "id": "guardrail-precision-recall",
        "run": "guardrail-injection-precision-recall",
        "script": "guardrail_bench.py",
        "recorded_seed": 42,
        "harness_seed": 42,
        "fresh_seed": 42,
        "status": "reproduced",
        "exempt_count": 0,
        "exempt": [],
        "diffs_count": 0
      },
      {
        "id": "guardrail-rag",
        "run": "adversarial-guardrail-rag-eval",
        "script": "guardrail_rag_bench.py",
        "recorded_seed": 42,
        "harness_seed": 42,
        "fresh_seed": 42,
        "status": "reproduced",
        "exempt_count": 0,
        "exempt": [],
        "diffs_count": 0
      },
      {
        "id": "ttc-memory",
        "run": "test-time-compute-memory-eval",
        "script": "ttc_memory_bench.py",
        "recorded_seed": 20261218,
        "harness_seed": 20261218,
        "fresh_seed": 20261218,
        "status": "reproduced",
        "exempt_count": 0,
        "exempt": [],
        "diffs_count": 0
      }
    ],
    "chart_seed_repro": {
      "counts": {
        "charts": 2,
        "reproduced": 2,
        "drifted": 0,
        "advisories": 5,
        "violations": 0
      },
      "charts": [
        {
          "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
          "source": "runs/moe-kv-slo-eval/results.json",
          "run": "moe-kv-slo-eval",
          "status": "CHART_NUMERALS_REPRODUCED",
          "seed": "unseeded-deterministic",
          "seed_disclosure": "seed_policy=deterministic-input-replay",
          "pointers": 2,
          "pointers_ok": true,
          "deltas": [
            "max|delta|=0.0"
          ],
          "findings": [],
          "codes": []
        },
        {
          "page": "pass-at-k-confidence-bands.html",
          "source": "runs/pass-at-k-confidence/results.json",
          "run": "pass-at-k-confidence",
          "status": "CHART_NUMERALS_REPRODUCED",
          "seed": "data-seeded",
          "seed_disclosure": "input=tools/pass_at_k_confidence_example.json",
          "pointers": 2,
          "pointers_ok": true,
          "deltas": [
            "sha-exact (checker-compared)"
          ],
          "findings": [],
          "codes": []
        }
      ]
    },
    "chart_data_consistency": {
      "pages": 124,
      "coverage": {
        "declared_charts": 7,
        "inline_svgs": 212,
        "undeclared_svgs": 205
      },
      "violations": 0,
      "advisories_count": 5,
      "advisories": [
        {
          "page": "rdna4-moe-speculative-inference-failover.html",
          "rule": "chart_source_unverified",
          "detail": "declared unverified: Measured on the RDNA4 nodes; the PLE disk-tier container that produced 19.8 GiB and 970 MiB is not "
        },
        {
          "page": "realtime-multimodal-agent-chat-and-fleet-orchestration.html",
          "rule": "chart_source_unverified",
          "detail": "declared unverified: Measured on the live STT node; the Whisper FP32-LayerNorm harness that produced 2,667 ms and 144 ms"
        },
        {
          "page": "streaming-voice-vision-taint-a11y-verification.html",
          "rule": "chart_source_unverified",
          "detail": "declared unverified: Measured against the production voice endpoint; the streaming harness that produced the 16.4 s and "
        },
        {
          "page": "unified-kv-vulkan-inference-recovery.html",
          "rule": "chart_source_unverified",
          "detail": "declared unverified: Measured on the 32 GiB Vulkan host; the --kv-unified server build that produced 3,072 tok and 196,6"
        },
        {
          "page": "zero-flicker-viseme-motion-graph-avatar.html",
          "rule": "chart_source_unverified",
          "detail": "declared unverified: Measured in the avatar browser harness; the motion-graph sequencer and TTS clock that produced 2,44"
        }
      ]
    },
    "notebook_repro": {
      "clean": {
        "stats": {
          "total": 4,
          "code": 3,
          "markdown": 1,
          "skipped": 0
        },
        "nbformat": 4,
        "nbformat_minor": 5,
        "findings": []
      },
      "violations": {
        "stats": {
          "total": 4,
          "code": 4,
          "markdown": 0,
          "skipped": 0
        },
        "nbformat": 4,
        "nbformat_minor": 5,
        "findings": [
          {
            "kind": "missing_header",
            "cell": 0,
            "detail": "no markdown header before first code cell",
            "rank": 1
          },
          {
            "kind": "nonmonotonic",
            "cell": 3,
            "detail": "prev=3 cur=2",
            "rank": 2
          },
          {
            "kind": "unseeded_rng",
            "cell": 3,
            "detail": "rng_cells=1 no_seed",
            "rank": 3
          }
        ]
      }
    }
  },
  "citations_skimmability": {
    "citation_summary": {
      "file_count": 33,
      "claim_count": 2851,
      "citation_count": 362,
      "covered_claims": 78,
      "coverage_pct": 2.735882,
      "internal_links": 346,
      "external_links": 16,
      "broken_internal": 0,
      "files_zero_claims": 0,
      "files_zero_citations": 0
    },
    "metric_claims": {
      "schema": "l3-portfolio/case-study-metric-claims/v1",
      "pages": 6,
      "figures": 6,
      "verified_figures": 1,
      "unverified_figures": 5,
      "bars_checked": 2,
      "findings_total": 0,
      "findings_by_law": {
        "page_without_chart": 0,
        "figure_source_missing": 0,
        "results_unparseable": 0,
        "pointer_missing": 0,
        "unit_mismatch": 0,
        "value_mismatch": 0,
        "aria_value_mismatch": 0
      },
      "findings": []
    },
    "skimmability_summary": {
      "files": 33,
      "findings_total": 47,
      "advisories_total": 0,
      "by_law": {
        "P1": 3,
        "V1": 44
      },
      "thresholds": {
        "max_gap_words": 300,
        "max_paragraph_words": 120,
        "words_per_heading": 250
      }
    },
    "studies": [
      {
        "file": "case-study-24-fishstream-ttfa-wcag.md",
        "claims": 49,
        "citations": 14,
        "covered": 1,
        "coverage_pct": 2.04,
        "internal_links": 14,
        "external_links": 0,
        "words": 609,
        "prose_words": 548,
        "paragraphs": 7,
        "longest_paragraph": 61,
        "headings": 9,
        "words_per_heading": 60.9,
        "visuals": 4,
        "worst_gap": 268,
        "gaps": [
          268,
          85,
          15,
          180
        ],
        "p1_count": 0,
        "v1_count": 0,
        "findings_count": 0
      },
      {
        "file": "case-study-25-qwen4-3toad-mtp-cache-agent914.md",
        "claims": 114,
        "citations": 16,
        "covered": 1,
        "coverage_pct": 0.88,
        "internal_links": 16,
        "external_links": 0,
        "words": 1868,
        "prose_words": 1735,
        "paragraphs": 36,
        "longest_paragraph": 73,
        "headings": 21,
        "words_per_heading": 82.6,
        "visuals": 14,
        "worst_gap": 476,
        "gaps": [
          164,
          207,
          37,
          25,
          149,
          202,
          59,
          68,
          64,
          31,
          20,
          85,
          102,
          46,
          476
        ],
        "p1_count": 0,
        "v1_count": 1,
        "findings_count": 1
      },
      {
        "file": "case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.md",
        "claims": 24,
        "citations": 13,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 13,
        "external_links": 0,
        "words": 938,
        "prose_words": 874,
        "paragraphs": 6,
        "longest_paragraph": 73,
        "headings": 8,
        "words_per_heading": 109.2,
        "visuals": 1,
        "worst_gap": 563,
        "gaps": [
          311,
          563
        ],
        "p1_count": 0,
        "v1_count": 2,
        "findings_count": 2
      },
      {
        "file": "case-study-27-jepa-world-model-latent-prediction-eval.md",
        "claims": 331,
        "citations": 18,
        "covered": 1,
        "coverage_pct": 0.3,
        "internal_links": 18,
        "external_links": 0,
        "words": 1049,
        "prose_words": 972,
        "paragraphs": 11,
        "longest_paragraph": 60,
        "headings": 13,
        "words_per_heading": 74.8,
        "visuals": 8,
        "worst_gap": 384,
        "gaps": [
          384,
          165,
          35,
          52,
          27,
          247,
          62
        ],
        "p1_count": 0,
        "v1_count": 1,
        "findings_count": 1
      },
      {
        "file": "case-study-28-test-time-compute-verifier-eval.md",
        "claims": 234,
        "citations": 18,
        "covered": 17,
        "coverage_pct": 7.26,
        "internal_links": 18,
        "external_links": 0,
        "words": 1234,
        "prose_words": 1155,
        "paragraphs": 11,
        "longest_paragraph": 59,
        "headings": 13,
        "words_per_heading": 88.8,
        "visuals": 8,
        "worst_gap": 418,
        "gaps": [
          418,
          213,
          13,
          45,
          59,
          345,
          62
        ],
        "p1_count": 0,
        "v1_count": 2,
        "findings_count": 2
      },
      {
        "file": "case-study-29-jepa-vs-llm-eval-translation-matrix.md",
        "claims": 54,
        "citations": 18,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 18,
        "external_links": 0,
        "words": 911,
        "prose_words": 860,
        "paragraphs": 10,
        "longest_paragraph": 82,
        "headings": 9,
        "words_per_heading": 95.6,
        "visuals": 3,
        "worst_gap": 324,
        "gaps": [
          255,
          324,
          121,
          160
        ],
        "p1_count": 0,
        "v1_count": 1,
        "findings_count": 1
      },
      {
        "file": "case-study-30-coding-rl-verifiable-rewards-eval.md",
        "claims": 215,
        "citations": 10,
        "covered": 1,
        "coverage_pct": 0.47,
        "internal_links": 10,
        "external_links": 0,
        "words": 1901,
        "prose_words": 1824,
        "paragraphs": 38,
        "longest_paragraph": 107,
        "headings": 13,
        "words_per_heading": 140.3,
        "visuals": 12,
        "worst_gap": 485,
        "gaps": [
          425,
          365,
          29,
          12,
          201,
          20,
          7,
          106,
          52,
          59,
          485,
          63
        ],
        "p1_count": 0,
        "v1_count": 3,
        "findings_count": 3
      },
      {
        "file": "case-study-31-live-3toad-moe-kv-slo.md",
        "claims": 64,
        "citations": 12,
        "covered": 23,
        "coverage_pct": 35.94,
        "internal_links": 12,
        "external_links": 0,
        "words": 1424,
        "prose_words": 1327,
        "paragraphs": 17,
        "longest_paragraph": 96,
        "headings": 13,
        "words_per_heading": 102.1,
        "visuals": 12,
        "worst_gap": 327,
        "gaps": [
          165,
          119,
          206,
          97,
          87,
          109,
          46,
          88,
          327,
          83
        ],
        "p1_count": 0,
        "v1_count": 1,
        "findings_count": 1
      },
      {
        "file": "case-study-32-otel-genai-trace-silent-zombie.md",
        "claims": 59,
        "citations": 13,
        "covered": 6,
        "coverage_pct": 10.17,
        "internal_links": 13,
        "external_links": 0,
        "words": 1290,
        "prose_words": 1204,
        "paragraphs": 18,
        "longest_paragraph": 121,
        "headings": 12,
        "words_per_heading": 100.3,
        "visuals": 12,
        "worst_gap": 268,
        "gaps": [
          268,
          48,
          128,
          197,
          82,
          11,
          80,
          117,
          169,
          104
        ],
        "p1_count": 1,
        "v1_count": 0,
        "findings_count": 1
      },
      {
        "file": "case-study-33-guardrail-injection-precision-recall.md",
        "claims": 27,
        "citations": 9,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 9,
        "external_links": 0,
        "words": 974,
        "prose_words": 923,
        "paragraphs": 18,
        "longest_paragraph": 78,
        "headings": 12,
        "words_per_heading": 76.9,
        "visuals": 6,
        "worst_gap": 421,
        "gaps": [
          421,
          59,
          32,
          11,
          338,
          62
        ],
        "p1_count": 0,
        "v1_count": 2,
        "findings_count": 2
      },
      {
        "file": "case-study-34-citation-entailment-pareto.md",
        "claims": 65,
        "citations": 9,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 9,
        "external_links": 0,
        "words": 1114,
        "prose_words": 1058,
        "paragraphs": 19,
        "longest_paragraph": 131,
        "headings": 12,
        "words_per_heading": 88.2,
        "visuals": 6,
        "worst_gap": 402,
        "gaps": [
          402,
          92,
          24,
          154,
          316,
          70
        ],
        "p1_count": 1,
        "v1_count": 2,
        "findings_count": 3
      },
      {
        "file": "case-study-35-adversarial-guardrail-rag-eval.md",
        "claims": 53,
        "citations": 25,
        "covered": 21,
        "coverage_pct": 39.62,
        "internal_links": 18,
        "external_links": 7,
        "words": 839,
        "prose_words": 762,
        "paragraphs": 4,
        "longest_paragraph": 56,
        "headings": 12,
        "words_per_heading": 63.5,
        "visuals": 5,
        "worst_gap": 304,
        "gaps": [
          304,
          219,
          22,
          155,
          62
        ],
        "p1_count": 0,
        "v1_count": 1,
        "findings_count": 1
      },
      {
        "file": "case-study-36-test-time-compute-memory-eval.md",
        "claims": 133,
        "citations": 23,
        "covered": 7,
        "coverage_pct": 5.26,
        "internal_links": 18,
        "external_links": 5,
        "words": 962,
        "prose_words": 876,
        "paragraphs": 5,
        "longest_paragraph": 58,
        "headings": 13,
        "words_per_heading": 67.4,
        "visuals": 8,
        "worst_gap": 611,
        "gaps": [
          611,
          19,
          44,
          43,
          93,
          66
        ],
        "p1_count": 0,
        "v1_count": 1,
        "findings_count": 1
      },
      {
        "file": "coordinate-ruler-perceptual-gate.md",
        "claims": 179,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 988,
        "prose_words": 902,
        "paragraphs": 6,
        "longest_paragraph": 61,
        "headings": 11,
        "words_per_heading": 82.0,
        "visuals": 5,
        "worst_gap": 593,
        "gaps": [
          216,
          28,
          593,
          8,
          57
        ],
        "p1_count": 0,
        "v1_count": 1,
        "findings_count": 1
      },
      {
        "file": "decoy-roster-identity-gate.md",
        "claims": 96,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 1430,
        "prose_words": 1280,
        "paragraphs": 20,
        "longest_paragraph": 62,
        "headings": 20,
        "words_per_heading": 64.0,
        "visuals": 12,
        "worst_gap": 405,
        "gaps": [
          405,
          107,
          17,
          126,
          24,
          33,
          43,
          49,
          35,
          375,
          9,
          57
        ],
        "p1_count": 0,
        "v1_count": 2,
        "findings_count": 2
      },
      {
        "file": "eval-benchmark-reproducibility.md",
        "claims": 32,
        "citations": 11,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 3,
        "words": 1659,
        "prose_words": 1588,
        "paragraphs": 40,
        "longest_paragraph": 97,
        "headings": 19,
        "words_per_heading": 83.6,
        "visuals": 2,
        "worst_gap": 747,
        "gaps": [
          747,
          123,
          718
        ],
        "p1_count": 0,
        "v1_count": 2,
        "findings_count": 2
      },
      {
        "file": "eval-pipeline-production.md",
        "claims": 204,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 4677,
        "prose_words": 4547,
        "paragraphs": 94,
        "longest_paragraph": 122,
        "headings": 25,
        "words_per_heading": 181.9,
        "visuals": 11,
        "worst_gap": 2198,
        "gaps": [
          709,
          347,
          295,
          297,
          40,
          78,
          149,
          377,
          2198,
          57
        ],
        "p1_count": 1,
        "v1_count": 4,
        "findings_count": 5
      },
      {
        "file": "golden-set-construction.md",
        "claims": 51,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 1671,
        "prose_words": 1548,
        "paragraphs": 42,
        "longest_paragraph": 98,
        "headings": 20,
        "words_per_heading": 77.4,
        "visuals": 8,
        "worst_gap": 590,
        "gaps": [
          322,
          33,
          115,
          283,
          55,
          8,
          590,
          85,
          57
        ],
        "p1_count": 0,
        "v1_count": 2,
        "findings_count": 2
      },
      {
        "file": "judge-inter-run-consistency.md",
        "claims": 43,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 1354,
        "prose_words": 1281,
        "paragraphs": 26,
        "longest_paragraph": 101,
        "headings": 11,
        "words_per_heading": 116.5,
        "visuals": 6,
        "worst_gap": 543,
        "gaps": [
          329,
          125,
          28,
          140,
          28,
          543,
          88
        ],
        "p1_count": 0,
        "v1_count": 2,
        "findings_count": 2
      },
      {
        "file": "judge-prompt-variant-comparison.md",
        "claims": 43,
        "citations": 9,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 1,
        "words": 853,
        "prose_words": 777,
        "paragraphs": 16,
        "longest_paragraph": 99,
        "headings": 11,
        "words_per_heading": 70.6,
        "visuals": 6,
        "worst_gap": 329,
        "gaps": [
          240,
          88,
          45,
          329,
          75
        ],
        "p1_count": 0,
        "v1_count": 1,
        "findings_count": 1
      },
      {
        "file": "judge-prompt-variant-matrix.md",
        "claims": 147,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 2596,
        "prose_words": 2446,
        "paragraphs": 49,
        "longest_paragraph": 80,
        "headings": 20,
        "words_per_heading": 122.3,
        "visuals": 13,
        "worst_gap": 776,
        "gaps": [
          386,
          139,
          129,
          44,
          245,
          60,
          99,
          205,
          129,
          68,
          776,
          166
        ],
        "p1_count": 0,
        "v1_count": 2,
        "findings_count": 2
      },
      {
        "file": "lora-eval-on-domain-corpus.md",
        "claims": 38,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 1403,
        "prose_words": 1327,
        "paragraphs": 42,
        "longest_paragraph": 82,
        "headings": 19,
        "words_per_heading": 69.8,
        "visuals": 4,
        "worst_gap": 665,
        "gaps": [
          284,
          269,
          109,
          665
        ],
        "p1_count": 0,
        "v1_count": 1,
        "findings_count": 1
      },
      {
        "file": "memory-split-brain-and-fact-drift-gate.md",
        "claims": 47,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 318,
        "prose_words": 268,
        "paragraphs": 4,
        "longest_paragraph": 25,
        "headings": 8,
        "words_per_heading": 33.5,
        "visuals": 5,
        "worst_gap": 169,
        "gaps": [
          169,
          11,
          23,
          8,
          57
        ],
        "p1_count": 0,
        "v1_count": 0,
        "findings_count": 0
      },
      {
        "file": "meta-mcp-tool-discovery-firewall.md",
        "claims": 85,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 807,
        "prose_words": 726,
        "paragraphs": 7,
        "longest_paragraph": 56,
        "headings": 14,
        "words_per_heading": 51.9,
        "visuals": 5,
        "worst_gap": 435,
        "gaps": [
          435,
          225,
          7,
          59
        ],
        "p1_count": 0,
        "v1_count": 1,
        "findings_count": 1
      },
      {
        "file": "multi-agent-falsification-gates.md",
        "claims": 83,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 719,
        "prose_words": 635,
        "paragraphs": 8,
        "longest_paragraph": 42,
        "headings": 13,
        "words_per_heading": 48.8,
        "visuals": 5,
        "worst_gap": 392,
        "gaps": [
          392,
          179,
          7,
          57
        ],
        "p1_count": 0,
        "v1_count": 1,
        "findings_count": 1
      },
      {
        "file": "multi-provider-quota-routing.md",
        "claims": 43,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 1512,
        "prose_words": 1427,
        "paragraphs": 34,
        "longest_paragraph": 101,
        "headings": 12,
        "words_per_heading": 118.9,
        "visuals": 10,
        "worst_gap": 451,
        "gaps": [
          443,
          207,
          12,
          124,
          58,
          67,
          451,
          8,
          57
        ],
        "p1_count": 0,
        "v1_count": 2,
        "findings_count": 2
      },
      {
        "file": "multimodal-judge-comparison.md",
        "claims": 114,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 1258,
        "prose_words": 1185,
        "paragraphs": 17,
        "longest_paragraph": 58,
        "headings": 20,
        "words_per_heading": 59.2,
        "visuals": 9,
        "worst_gap": 434,
        "gaps": [
          248,
          31,
          120,
          253,
          1,
          1,
          19,
          23,
          434,
          55
        ],
        "p1_count": 0,
        "v1_count": 1,
        "findings_count": 1
      },
      {
        "file": "multimodal-reference-purity-and-node-parity-gate.md",
        "claims": 43,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 349,
        "prose_words": 297,
        "paragraphs": 4,
        "longest_paragraph": 26,
        "headings": 8,
        "words_per_heading": 37.1,
        "visuals": 5,
        "worst_gap": 198,
        "gaps": [
          198,
          11,
          21,
          8,
          59
        ],
        "p1_count": 0,
        "v1_count": 0,
        "findings_count": 0
      },
      {
        "file": "multimodal-temporal-qa-calibration.md",
        "claims": 66,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 795,
        "prose_words": 697,
        "paragraphs": 6,
        "longest_paragraph": 25,
        "headings": 14,
        "words_per_heading": 49.8,
        "visuals": 5,
        "worst_gap": 418,
        "gaps": [
          418,
          215,
          7,
          57
        ],
        "p1_count": 0,
        "v1_count": 1,
        "findings_count": 1
      },
      {
        "file": "safety-eval-pipeline.md",
        "claims": 26,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 1664,
        "prose_words": 1595,
        "paragraphs": 53,
        "longest_paragraph": 67,
        "headings": 18,
        "words_per_heading": 88.6,
        "visuals": 3,
        "worst_gap": 780,
        "gaps": [
          780,
          92,
          79,
          644
        ],
        "p1_count": 0,
        "v1_count": 2,
        "findings_count": 2
      },
      {
        "file": "silent-gateway-quota-rot-and-canary-failover.md",
        "claims": 37,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 318,
        "prose_words": 266,
        "paragraphs": 4,
        "longest_paragraph": 26,
        "headings": 8,
        "words_per_heading": 33.2,
        "visuals": 5,
        "worst_gap": 166,
        "gaps": [
          166,
          16,
          19,
          8,
          57
        ],
        "p1_count": 0,
        "v1_count": 0,
        "findings_count": 0
      },
      {
        "file": "test-suite-production-ledger-pollution-gate.md",
        "claims": 24,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 326,
        "prose_words": 275,
        "paragraphs": 4,
        "longest_paragraph": 27,
        "headings": 8,
        "words_per_heading": 34.4,
        "visuals": 5,
        "worst_gap": 187,
        "gaps": [
          187,
          12,
          11,
          8,
          57
        ],
        "p1_count": 0,
        "v1_count": 0,
        "findings_count": 0
      },
      {
        "file": "vlm-computer-use-grounding.md",
        "claims": 28,
        "citations": 8,
        "covered": 0,
        "coverage_pct": 0.0,
        "internal_links": 8,
        "external_links": 0,
        "words": 1251,
        "prose_words": 1176,
        "paragraphs": 32,
        "longest_paragraph": 74,
        "headings": 10,
        "words_per_heading": 117.6,
        "visuals": 8,
        "worst_gap": 374,
        "gaps": [
          374,
          111,
          154,
          11,
          145,
          315,
          9,
          57
        ],
        "p1_count": 0,
        "v1_count": 2,
        "findings_count": 2
      }
    ]
  },
  "walkthrough_feed": {
    "hook_parity": {
      "violations": [],
      "count": 0
    },
    "hooks": [
      {
        "slug": "agent-zombie-trace-hook-12s",
        "title": "agent-zombie-trace",
        "eyebrow": "Case study 32 \u00b7 OpenTelemetry GenAI traces",
        "group": "Infra/Trace",
        "mp4_bytes": 240459,
        "poster_bytes": 31300,
        "duration_s": 12.0,
        "width": 1280,
        "height": 720,
        "deep_dive": "otel-genai-trace-silent-zombie.html",
        "gates_passed": 6,
        "gates_total": 6
      },
      {
        "slug": "cua-ruler-bench-hook-12s",
        "title": "cua-ruler-bench",
        "eyebrow": "Open-source CUA grounding bench",
        "group": "H3/Video",
        "mp4_bytes": 238232,
        "poster_bytes": 36568,
        "duration_s": 12.0,
        "width": 1280,
        "height": 720,
        "deep_dive": "coordinate-ruler-perceptual-gate.html",
        "gates_passed": 6,
        "gates_total": 6
      },
      {
        "slug": "h3-video-eval-hook-12s",
        "title": "h3-video-eval",
        "eyebrow": "Open-source H3 lip-sync + artifact detector",
        "group": "H3/Video",
        "mp4_bytes": 277335,
        "poster_bytes": 46720,
        "duration_s": 12.0,
        "width": 1280,
        "height": 720,
        "deep_dive": "h3-clip-showcase.html",
        "gates_passed": 6,
        "gates_total": 6
      },
      {
        "slug": "jepa-occlusion-probe-hook-12s",
        "title": "jepa-occlusion-probe",
        "eyebrow": "Open-source JEPA collapse probe",
        "group": "H3/Video",
        "mp4_bytes": 279740,
        "poster_bytes": 38764,
        "duration_s": 12.0,
        "width": 1280,
        "height": 720,
        "deep_dive": "jepa-collapse-curve-demo.html",
        "gates_passed": 6,
        "gates_total": 6
      },
      {
        "slug": "judge-drift-check-hook-12s",
        "title": "judge-drift-check",
        "eyebrow": "Open-source judge agreement bench",
        "group": "Security/RAG",
        "mp4_bytes": 290640,
        "poster_bytes": 43102,
        "duration_s": 12.0,
        "width": 1280,
        "height": 720,
        "deep_dive": "judge-drift-kappa-demo.html",
        "gates_passed": 6,
        "gates_total": 6
      },
      {
        "slug": "kv-slo-bench-hook-12s",
        "title": "kv-slo-bench",
        "eyebrow": "Open-source KV-cache SLO bench",
        "group": "Infra/Trace",
        "mp4_bytes": 236248,
        "poster_bytes": 29246,
        "duration_s": 12.0,
        "width": 1280,
        "height": 720,
        "deep_dive": "kv-slo-simulator.html",
        "gates_passed": 6,
        "gates_total": 6
      },
      {
        "slug": "mcp-firewall-scan-hook-12s",
        "title": "mcp-firewall-scan",
        "eyebrow": "Open-source MCP security scanner",
        "group": "Security/RAG",
        "mp4_bytes": 242258,
        "poster_bytes": 26144,
        "duration_s": 12.0,
        "width": 1280,
        "height": 720,
        "deep_dive": "oss-tools-hub.html",
        "gates_passed": 6,
        "gates_total": 6
      },
      {
        "slug": "rag-injection-fuzz-hook-12s",
        "title": "rag-injection-fuzz",
        "eyebrow": "Open-source RAG poisoning fuzzer",
        "group": "Security/RAG",
        "mp4_bytes": 271373,
        "poster_bytes": 44588,
        "duration_s": 12.0,
        "width": 1280,
        "height": 720,
        "deep_dive": "rag-attack-matrix.html",
        "gates_passed": 6,
        "gates_total": 6
      }
    ],
    "feed": {
      "check_in_sync": false,
      "sitemap_urls": 47,
      "sitemap_missing": 0,
      "entries_total": 45,
      "updated": "2026-12-24T02:46:18Z",
      "counts_by_category": {
        "case_study": 35,
        "walkthrough": 8,
        "release_note": 2
      },
      "sample_entries": [
        {
          "title": "H3 Social Hook Clip Gallery \u2014 AI Eval Portfolio",
          "updated": "2026-12-24T02:46:18Z",
          "category": "case_study",
          "id": "h3-social-gallery.html"
        },
        {
          "title": "OSS Tools Hub \u2014 Eight Zero-Dependency Evaluation Tools With Interactive Metric Previews: J",
          "updated": "2026-12-24T02:34:26Z",
          "category": "walkthrough",
          "id": "oss-tools-hub.html"
        },
        {
          "title": "H3 Clip Showcase & Storyboard Player \u2014 AI Eval Portfolio",
          "updated": "2026-12-24T02:08:21Z",
          "category": "walkthrough",
          "id": "h3-clip-showcase.html"
        },
        {
          "title": "kv-slo-bench \u2014 Live KV-Cache Pressure & Tail-Latency Simulator",
          "updated": "2026-12-24T01:32:11Z",
          "category": "walkthrough",
          "id": "kv-slo-simulator.html"
        },
        {
          "title": "jepa-occlusion-probe \u2014 latent-collapse curve demo",
          "updated": "2026-12-24T00:59:02Z",
          "category": "walkthrough",
          "id": "jepa-collapse-curve-demo.html"
        },
        {
          "title": "RAG Injection Attack Matrix \u2014 chunker \u00d7 retriever \u00d7 family, Interactive Zero-CDN Preview: ",
          "updated": "2026-12-23T19:29:13Z",
          "category": "walkthrough",
          "id": "rag-attack-matrix.html"
        },
        {
          "title": "judge-drift-check \u2014 Cohen's kappa & calibration drift demo",
          "updated": "2026-12-23T18:08:57Z",
          "category": "walkthrough",
          "id": "judge-drift-kappa-demo.html"
        },
        {
          "title": "CS 29: 5 Ways JEPA World Models Break LLM Eval Playbooks \u2014 Interactive Diagnostic",
          "updated": "2026-12-20T00:00:00Z",
          "category": "case_study",
          "id": "jepa-vs-llm-eval-translation-matrix.html"
        },
        {
          "title": "CS 36: Test-Time Compute Scaling Frontiers & Long-Horizon Agentic Memory Decay on Qwen4-35",
          "updated": "2026-12-19T00:00:00Z",
          "category": "case_study",
          "id": "test-time-compute-memory-eval.html"
        },
        {
          "title": "CS 35: Adversarial Guardrail Taxonomy, Multi-Hop RAG Conflict Entailment & Bounded Live Pr",
          "updated": "2026-12-19T00:00:00Z",
          "category": "case_study",
          "id": "adversarial-guardrail-rag-eval.html"
        },
        {
          "title": "CS 34: Multi-Hop Search/RAG Citation Entailment: Accuracy\u2013Latency\u2013Token Pareto",
          "updated": "2026-12-19T00:00:00Z",
          "category": "case_study",
          "id": "citation-entailment-pareto.html"
        },
        {
          "title": "CS 33: Adversarial Prompt & Multimodal Injection Guardrails: Precision\u2013Recall vs Hard Nega",
          "updated": "2026-12-19T00:00:00Z",
          "category": "case_study",
          "id": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html"
        },
        {
          "title": "Release notes \u2014 December 2026 (1 record)",
          "updated": "2026-12-01T00:00:00Z",
          "category": "release_note",
          "id": "JhendersonPHD/ai-eval-portfolio/blob/main/reports/release-notes.md#december-2026"
        },
        {
          "title": "Release notes \u2014 November 2026 (2 records)",
          "updated": "2026-11-01T00:00:00Z",
          "category": "release_note",
          "id": "JhendersonPHD/ai-eval-portfolio/blob/main/reports/release-notes.md#november-2026"
        }
      ]
    }
  },
  "oss_anchor": {
    "oss_hub_validation": {
      "anchors_checked": 7,
      "clean": false,
      "counts_by_kind": {
        "og_title_mismatch": 6
      },
      "pages_audited": 13,
      "sitemap_locs": 116,
      "tools": 8,
      "total_findings": 6,
      "surface": [
        "adversarial-guardrail-rag-eval.html",
        "agent-zombie-trace-waterfall-demo.html",
        "coordinate-ruler-perceptual-gate.html",
        "eval-drift-judge-bias-explorer.html",
        "h3-clip-showcase.html",
        "jepa-occlusion-probe-walkthrough.html",
        "judge-drift-check-walkthrough.html",
        "live-3toad-moe-kv-slo.html",
        "mcp-firewall-scan-walkthrough.html",
        "meta-mcp-tool-discovery-firewall.html",
        "oss-tools-hub.html",
        "otel-genai-trace-silent-zombie.html",
        "rag-attack-matrix.html"
      ],
      "findings": [
        {
          "file": "adversarial-guardrail-rag-eval.html",
          "kind": "og_title_mismatch",
          "law": "O2",
          "line": 9,
          "detail": "og:title 'CS 35 \u2014 Adversarial Guardrail Taxonomy, Multi-Hop RAG Conflict Entailment &amp; Bounded Live Probe' != <title> 'CS 35 \u2014 Adversarial Guardrail Taxonomy"
        },
        {
          "file": "agent-zombie-trace-waterfall-demo.html",
          "kind": "og_title_mismatch",
          "law": "O2",
          "line": 9,
          "detail": "og:title 'agent-zombie-trace' != <title> 'agent-zombie-trace \u2014 OTel GenAI Waterfall Demo | Jonathon Henderson, PhD'"
        },
        {
          "file": "coordinate-ruler-perceptual-gate.html",
          "kind": "og_title_mismatch",
          "law": "O2",
          "line": 9,
          "detail": "og:title 'CS 16 \u2014 Coordinate-Ruler + Set-of-Marks Grounding &amp; Post-Click ROI Perceptual-Diff Gate' != <title> 'CS 16 \u2014 Coordinate-Ruler + Set-of-Marks Groun"
        },
        {
          "file": "live-3toad-moe-kv-slo.html",
          "kind": "og_title_mismatch",
          "law": "O2",
          "line": 9,
          "detail": "og:title 'CS 31 \u2014 Live 3-Node Sparse-MoE Distributed KV-Cache: Prefill/Decode TTFT &amp; TPOT SLOs (17/18), 5.2x Concurrency Scaling &amp; a 154k-Token Ceiling "
        },
        {
          "file": "meta-mcp-tool-discovery-firewall.html",
          "kind": "og_title_mismatch",
          "law": "O2",
          "line": 9,
          "detail": "og:title 'CS 10 \u2014 Meta-MCP Tool Discovery &amp; Context-Integrity Firewall Evaluation' != <title> 'CS 10 \u2014 Meta-MCP Tool Discovery &amp; Context-Integrity Firew"
        },
        {
          "file": "otel-genai-trace-silent-zombie.html",
          "kind": "og_title_mismatch",
          "law": "O2",
          "line": 9,
          "detail": "og:title 'CS 32 \u2014 OpenTelemetry GenAI Trace, Span-Correlation &amp; Silent-Zombie Stall Detection: 296 Wave Spans Across 563 Fleet Commits, Component-Split SLOs"
        }
      ]
    },
    "oss_readiness_parity": {
      "clean": true,
      "findings": []
    },
    "index_roster_parity": {
      "advisories": [],
      "by_law": {},
      "counts": {
        "advisories": 0,
        "findings": 0,
        "hooks": 8,
        "llms_links": 96,
        "locs": 116,
        "tools": 8
      },
      "findings": [],
      "ok": true,
      "roster": {
        "hook_slugs": [
          "agent-zombie-trace-hook-12s",
          "cua-ruler-bench-hook-12s",
          "h3-video-eval-hook-12s",
          "jepa-occlusion-probe-hook-12s",
          "judge-drift-check-hook-12s",
          "kv-slo-bench-hook-12s",
          "mcp-firewall-scan-hook-12s",
          "rag-injection-fuzz-hook-12s"
        ],
        "tool_ids": [
          "agent-zombie-trace",
          "cua-ruler-bench",
          "h3-video-eval",
          "jepa-occlusion-probe",
          "judge-drift-check",
          "kv-slo-bench",
          "mcp-firewall-scan",
          "rag-injection-fuzz"
        ]
      },
      "schema": "l3-portfolio/index-roster-parity/v1"
    },
    "demo_links_summary": {
      "counts": {
        "pages": 39,
        "html_pages": 6,
        "md_pages": 33,
        "anchors_total": 510,
        "anchors_repo": 25,
        "anchors_demo": 485,
        "findings": 0,
        "by_kind": {
          "repo_scheme": 0,
          "repo_host": 0,
          "repo_owner": 0,
          "repo_branch": 0,
          "repo_shape": 0,
          "repo_asset_missing": 0,
          "demo_absolute": 0,
          "demo_dot_slash": 0,
          "demo_scheme": 0,
          "demo_empty": 0,
          "demo_asset_missing": 0
        }
      },
      "violations": 0
    },
    "link_anchor_graph": {
      "entry": "index.html",
      "pages": 124,
      "refs_total": 3430,
      "skips": {
        "fragment": 168,
        "ok-fragment": 298,
        "skip:data": 5,
        "skip:https": 418,
        "skip:js-expression": 15,
        "skip:mailto": 16
      },
      "law_counts": {
        "L1": 0,
        "L2": 0,
        "L3": 0
      },
      "findings": 0,
      "orphan_pages": [
        "cua-dpr-sticky-explorer.html",
        "dom-action-replay-validator.html",
        "eval-tier-cards.html",
        "grounding-pareto-frontier.html",
        "oss-tools/rag-injection-fuzz/rag-attack-matrix.html",
        "oss-tools/status.html",
        "page.html",
        "pass-at-k-confidence-bands.html",
        "phd-grant-eval-crosswalk.html",
        "publication-impact-timeline.html",
        "viewport-hitbox-margin-card.html",
        "ztb-flame.html"
      ],
      "clean": true
    }
  }
};
