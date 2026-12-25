/* Generated read-only from 7 committed runs/ JSONs + 4 reports/ JSONs
 * plus sibling artifact extracts (site-search-index.js, live_fix_table.md,
 * fix_table.md, grant_evidence_table.html) for PF-25 / W55-2.
 * All local absolute path prefixes sanitized (pii_paths = 0).
 */
window.CASE_STUDY_TAXONOMY_LAB_DATA = {
  "schema": "l3-portfolio/case-study-taxonomy-lab-data/v1",
  "wave": "W55-2",
  "id": "PF-25",
  "pii_paths": 0,
  "n_datasets": 11,
  "n_runs_datasets": 7,
  "n_report_audits": 4,
  "n_site_audit": 5,
  "n_synthetic": 6,
  "n_primary_total": 95,
  "runs_json_corpus_total": 231,
  "md_html_outputs_count": 34,
  "sources": [
    {
      "key": "case_study_index",
      "path": "runs/case-study-index/case_study_index.json",
      "group": "runs",
      "provenance": "site-audit",
      "n_primary": 6,
      "label": "Case-Study Word & Section Index (6 long-form HTML pages)"
    },
    {
      "key": "case_study_digest",
      "path": "runs/case-study-digest/results.json",
      "group": "runs",
      "provenance": "site-audit",
      "n_primary": 3,
      "label": "Case-Study Digest Cards (3 root HTML studies)"
    },
    {
      "key": "case_study_filter_index",
      "path": "runs/case-study-filter-index/report.json",
      "group": "runs",
      "provenance": "synthetic",
      "n_primary": 4,
      "label": "Case-Study Filter Index (example fixture: 4 studies, 9 tags)"
    },
    {
      "key": "case_study_md_html",
      "path": "runs/case-study-md-html/report.json",
      "group": "runs",
      "provenance": "synthetic",
      "n_primary": 1,
      "label": "Markdown-to-HTML Element Telemetry (example fixture)"
    },
    {
      "key": "breadcrumb_nav",
      "path": "runs/breadcrumb-nav/report.json",
      "group": "runs",
      "provenance": "synthetic",
      "n_primary": 3,
      "label": "Breadcrumb Navigation Hierarchy (example fixture: 3 routes, 9 crumbs)"
    },
    {
      "key": "audit_html_fixes",
      "path": "runs/audit-html-fixes/report.json",
      "group": "runs",
      "provenance": "site-audit",
      "n_primary": 56,
      "label": "HTML Fix Audit (56 live pages + 2-page example fixture)"
    },
    {
      "key": "grant_evidence_table",
      "path": "runs/grant-evidence-table/results.json",
      "group": "runs",
      "provenance": "synthetic",
      "n_primary": 6,
      "label": "Grant Compliance Evidence Summary (6 sample requirements)"
    },
    {
      "key": "site_audit_rollup",
      "path": "reports/site-audit-rollup-2026-12-24.json",
      "group": "reports",
      "provenance": "site-audit",
      "n_primary": 6,
      "label": "Site-Audit Rollup Scorecard (6 scripts, 2026-12-24)"
    },
    {
      "key": "word_budget_reading_time",
      "path": "reports/word-budget-reading-time-2026-12-24.json",
      "group": "reports",
      "provenance": "site-audit",
      "n_primary": 6,
      "label": "Case-Study Word-Budget & Reading Time (6 pages, 2026-12-24)"
    },
    {
      "key": "resume_print_budget",
      "path": "reports/resume-print-budget-audit.json",
      "group": "reports",
      "provenance": "synthetic",
      "n_primary": 1,
      "label": "Resume Print-Budget Audit (1-page cv.html fixture)"
    },
    {
      "key": "reading_level_score",
      "path": "reports/reading-level-score.json",
      "group": "reports",
      "provenance": "synthetic",
      "n_primary": 3,
      "label": "Reading-Level & Jargon/Passive Score (3 fixture docs)"
    }
  ],
  "case_study_index": {
    "schema": "l3-portfolio/case-study-index/v1",
    "wpm": 200,
    "entries": [
      {
        "id": "qwen4-3toad-mtp-cache-agent914",
        "path": "site/case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "title": "Local 3-Node Qwen4-35B-A3B Inference Pool: MTP Speculative Decoding at 43.6% Live Acceptance, 93.0% Prefix-Cache Hits, and an Oracle-Audited 3-Node Computer-Use Regression Gate",
        "word_count": 3371,
        "reading_time_minutes": 17,
        "section_count": 8,
        "sections": [
          {
            "level": 1,
            "text": "Local 3-Node Qwen4-35B-A3B Inference Pool: MTP Speculative Decoding at 43.6% Live Acceptance, 93.0% Prefix-Cache Hits, and an Oracle-Audited 3-Node Computer-Use Regression Gate",
            "id": null
          },
          {
            "level": 2,
            "text": "Pillar 1 — MTP Speculative Decoding on a Local 3-Node Pool",
            "id": null
          },
          {
            "level": 2,
            "text": "Pillar 2 — Prefix / Prompt Caching and KV Accounting",
            "id": null
          },
          {
            "level": 2,
            "text": "Pillar 3 — Evaluation Methodology: Three Scored Metrics, Never Conflated",
            "id": null
          },
          {
            "level": 2,
            "text": "Pillar 4 — Agent914: The Agent Runtime That Consumes the Pool",
            "id": null
          },
          {
            "level": 3,
            "text": "Pool Budget Calculator — 3-Node Qwen4-35B-A3B Capacity Model",
            "id": null
          },
          {
            "level": 2,
            "text": "What This Study Does NOT Claim",
            "id": null
          },
          {
            "level": 2,
            "text": "Artifacts & Traceability",
            "id": null
          }
        ]
      },
      {
        "id": "rdna4-moe-speculative-inference-failover",
        "path": "site/case-studies/rdna4-moe-speculative-inference-failover.html",
        "title": "RDNA4 gfx1201 Local MoE Speculative Inference & 3-Node Failover: 370.6 tok/s Peak / 1,234.9 tok/s Fleet Aggregate Inside 970 MiB Pinned Host RAM",
        "word_count": 1943,
        "reading_time_minutes": 10,
        "section_count": 9,
        "sections": [
          {
            "level": 1,
            "text": "RDNA4 gfx1201 Local MoE Speculative Inference & 3-Node Failover: 370.6 tok/s Peak / 1,234.9 tok/s Fleet Aggregate Inside 970 MiB Pinned Host RAM",
            "id": null
          },
          {
            "level": 2,
            "text": "Context — Why Naive ROCm MoE Serving Livelocks 15 GiB Host Nodes",
            "id": null
          },
          {
            "level": 2,
            "text": "Methodology — NVMe PLE Disk-Tier + 160K×6 KV Geometry + 28-Slot Linear-State Prefix Cache",
            "id": null
          },
          {
            "level": 2,
            "text": "Measured Results — KV Geometry, Prefix-Cache & In-VRAM Vision Breakthroughs",
            "id": null
          },
          {
            "level": 2,
            "text": "Measured Results — Live 2026-12-05 3-Node Fleet Telemetry (Node-A / Node-B / Node-C)",
            "id": null
          },
          {
            "level": 3,
            "text": "Interactive RDNA4 gfx1201 VRAM & Host-RAM Placement Calculator",
            "id": null
          },
          {
            "level": 3,
            "text": "Try the Live CS 22 VRAM & Host-RAM Placement Calculator",
            "id": null
          },
          {
            "level": 2,
            "text": "What This Study Does NOT Claim",
            "id": null
          },
          {
            "level": 2,
            "text": "Artifacts & Traceability",
            "id": null
          }
        ]
      },
      {
        "id": "realtime-multimodal-agent-chat-and-fleet-orchestration",
        "path": "site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "title": "Real-Time Multimodal Agent Chat: 37+ FPS GPU Video Synthesis, 144 ms FP32-Normalized CUDA STT & 26-Slot Quota-Isolated Fleet Orchestration",
        "word_count": 883,
        "reading_time_minutes": 5,
        "section_count": 6,
        "sections": [
          {
            "level": 1,
            "text": "Real-Time Multimodal Agent Chat: 37+ FPS GPU Video Synthesis, 144 ms FP32-Normalized CUDA STT & 26-Slot Quota-Isolated Fleet Orchestration",
            "id": null
          },
          {
            "level": 2,
            "text": "Pillar 1 — Mixed-Precision Whisper Stabilization (FP16 + FP32 LayerNorm)",
            "id": null
          },
          {
            "level": 2,
            "text": "Pillar 2 — Dedicated 32 GB GPU 4-Step DiT Video Pipeline",
            "id": null
          },
          {
            "level": 3,
            "text": "Turn-Latency Budget Simulator — STT + TTS + 4-Step DiT Avatar",
            "id": null
          },
          {
            "level": 2,
            "text": "What This Study Does NOT Claim",
            "id": null
          },
          {
            "level": 2,
            "text": "Artifacts & Cross-Links",
            "id": null
          }
        ]
      },
      {
        "id": "streaming-voice-vision-taint-a11y-verification",
        "path": "site/case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "title": "Production Streaming Voice, Multimodal Vision Taint Defense & Self-Falsified A11y Verification",
        "word_count": 2028,
        "reading_time_minutes": 11,
        "section_count": 9,
        "sections": [
          {
            "level": 1,
            "text": "Production Streaming Voice, Multimodal Vision Taint Defense & Self-Falsified A11y Verification",
            "id": null
          },
          {
            "level": 2,
            "text": "Context — Three Silent Production Bottlenecks Across Voice, Vision & UI Gates",
            "id": null
          },
          {
            "level": 2,
            "text": "Methodology — Chunked Streaming, Provenance Taint Tracking & Adversarial A11y Probes",
            "id": null
          },
          {
            "level": 2,
            "text": "Pillar 1 — Audio Streaming Optimization (FISH_STREAM=1)",
            "id": null
          },
          {
            "level": 2,
            "text": "Pillar 2 — Multimodal Vision Prompt-Injection Defense (SessionTaintGuard)",
            "id": null
          },
          {
            "level": 2,
            "text": "Pillar 3 — Self-Falsified Design-System & Accessibility Verification (184 → 0 Axe)",
            "id": null
          },
          {
            "level": 3,
            "text": "Interactive CS 24 Production Verification Explorer",
            "id": null
          },
          {
            "level": 2,
            "text": "What This Study Does NOT Claim",
            "id": null
          },
          {
            "level": 2,
            "text": "Artifacts & Traceability",
            "id": null
          }
        ]
      },
      {
        "id": "unified-kv-vulkan-inference-recovery",
        "path": "site/case-studies/unified-kv-vulkan-inference-recovery.html",
        "title": "Unified-KV Vulkan Inference & Swap-Wedge Auto-Recovery: 8x Per-Slot Context (24k -> 196k) at 40.78 tok/s with +0.00 GiB Extra VRAM",
        "word_count": 1326,
        "reading_time_minutes": 7,
        "section_count": 8,
        "sections": [
          {
            "level": 1,
            "text": "Unified-KV Vulkan Inference & Swap-Wedge Auto-Recovery: 8x Per-Slot Context (24k -> 196k) at 40.78 tok/s with +0.00 GiB Extra VRAM",
            "id": null
          },
          {
            "level": 2,
            "text": "Context — Why Local Multi-Slot Routers Silently Spill to Cloud APIs",
            "id": null
          },
          {
            "level": 2,
            "text": "Methodology — Unified-KV Pooling + Swap-Wedge Auto-Recovery",
            "id": null
          },
          {
            "level": 2,
            "text": "Measured Results — Before vs After (2026-12-04 Live Telemetry)",
            "id": null
          },
          {
            "level": 3,
            "text": "Interactive 8-Slot KV Partition vs --kv-unified + MemoryMax=13G Simulator",
            "id": null
          },
          {
            "level": 3,
            "text": "Try the Live CS 21 Interactive Router Simulator",
            "id": null
          },
          {
            "level": 2,
            "text": "Failure Modes Caught & Operational Lessons",
            "id": null
          },
          {
            "level": 2,
            "text": "Artifacts & Traceability",
            "id": null
          }
        ]
      },
      {
        "id": "zero-flicker-viseme-motion-graph-avatar",
        "path": "site/case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "title": "Zero-Flicker Viseme Motion-Graph & Dual-Buffer Avatar Sequencer: 0 DOM Remounts, 0 Black Frames & <50ms Neutral-Pose Return",
        "word_count": 2241,
        "reading_time_minutes": 12,
        "section_count": 10,
        "sections": [
          {
            "level": 1,
            "text": "Zero-Flicker Viseme Motion-Graph & Dual-Buffer Avatar Sequencer: 0 DOM Remounts, 0 Black Frames & <50ms Neutral-Pose Return",
            "id": null
          },
          {
            "level": 2,
            "text": "Context — Why Naive Browser Avatar Players Flash Black & Drift Past TTS Audio",
            "id": null
          },
          {
            "level": 2,
            "text": "Methodology — Neutral-Anchor Motion Graph + DP Beam Search + Dual-Buffer rVFC",
            "id": null
          },
          {
            "level": 2,
            "text": "Measured Results — Naive React Remount vs Dual-Buffer Motion-Graph Sequencer",
            "id": null
          },
          {
            "level": 2,
            "text": "Act 6 — Multimodal Visual/OCR Taint Defense & Fused Prosody-Seam Continuity (8-Card Vision Sweep)",
            "id": null
          },
          {
            "level": 2,
            "text": "2026-12-09 Production Sync-Clock & Text-Affinity Beam-Search Audit",
            "id": null
          },
          {
            "level": 3,
            "text": "Interactive Viseme Motion-Graph & Wave 7 Verification Explorer",
            "id": null
          },
          {
            "level": 3,
            "text": "Try the Live CS 23 Viseme Motion-Graph & Beam-Search Sandbox",
            "id": null
          },
          {
            "level": 2,
            "text": "What This Study Does NOT Claim",
            "id": null
          },
          {
            "level": 2,
            "text": "Artifacts & Traceability",
            "id": null
          }
        ]
      }
    ],
    "census": {
      "files": 6,
      "total_words": 11792,
      "median_reading_time_minutes": 10.5,
      "total_sections": 50
    },
    "laws": [
      "word count = whitespace-split tokens of visible BODY text (heading text INCLUDED) containing >=1 alphanumeric char; script/style/noscript/nav/footer/aside excluded; entities decoded (convert_charrefs)",
      "reading time = max(1, ceil(words / wpm)); wpm default 200, --wpm override; never 0, never <1 (ceil over round: round(7/200)=0 would need the clamp anyway; ceil is monotone and deterministic)",
      "outline = every h1/h2/h3 in document order as {level, text, id}; first heading MUST be h1 (fail-closed); duplicates preserved",
      "determinism: entries ordered by path; no clock, no RNG; main --json stdout byte-equals the written .json envelope",
      "fail-closed: non-positive/non-numeric wpm, missing h1, empty heading set -> ValueError naming the file; main maps to rc 2 on stderr"
    ],
    "provenance": [
      "tools/build_search_index.py (wave precedent) — html.parser page extraction, repo-relative path law, (url,id)-style total order, rc 2 usage errors.",
      "https://www.spainexchange.com/faq/what-is-the-ideal-speaking-speed and https://www.automateed.com/how-many-words-are-in-a-100-page-book — the 200-250 wpm silent-reading band behind the default (search results, cited 2026-12-21).",
      "adversary.py review 2026-12-21 — counter-hypotheses: (1) round-vs-ceil (ceil chosen, see law 2), (2) code blocks/tables count as words (they are visible text; a study's tables ARE its claims), (3) hidden accordions/tabs would need DOM-visibility filtering — none exist in the six case studies, so the simple visible-body law holds."
    ]
  },
  "case_study_digest": {
    "inputs": [
      "site/adversarial-guardrail-rag-eval.html",
      "site/citation-entailment-pareto.html",
      "site/golden-set-construction.html"
    ],
    "n_cards": 3,
    "cards": [
      {
        "source": "adversarial-guardrail-rag-eval.html",
        "title": "Adversarial Guardrail Taxonomy, Multi-Hop RAG Conflict Entailment & Bounded Live Probe Replay",
        "abstract": "Deterministic offline five-channel injection guardrail suite (30 cases), content-aware multi-hop RAG conflict entailment scorer (5 cases, 9 sentences), and frozen replay of a 12-prompt live Qwen4-35B-A3B behavioral probe exposing quoted-refusal canary false positives and thinking-budget truncation.",
        "metrics": [],
        "links": [
          [
            "JHAI Evaluation",
            "index.html"
          ],
          [
            "Home",
            "index.html"
          ],
          [
            "Proof Matrix",
            "proof-matrix.html"
          ],
          [
            "Playground",
            "playground.html?case=cs35"
          ],
          [
            "Architecture",
            "architecture.html"
          ],
          [
            "5-Day Audit",
            "audit.html"
          ],
          [
            "case-study-35-adversarial-guardrail-rag-eval.md",
            "https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/case-studies/case-study-35-adversarial-guardrail-rag-eval.md"
          ],
          [
            "runs/adversarial-guardrail-rag-eval/",
            "https://github.com/JhendersonPHD/ai-eval-portfolio/tree/main/runs/adversarial-guardrail-rag-eval"
          ],
          [
            "CS 33 — Guardrail Injection Precision-Recall",
            "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html"
          ],
          [
            "CS 34 — Citation-Entailment Pareto",
            "citation-entailment-pareto.html"
          ],
          [
            "Template 05 — OWASP Agentic Red-Team & Release Gates",
            "https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/05-owasp-agentic-redteam-and-release-gates.md"
          ],
          [
            "On-Site Enterprise Playbook — Part 5",
            "https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/onsite-enterprise-ai-eval-practice.md#part-5-safety-release-gates"
          ],
          [
            "Published Linked Index",
            "https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/INDEX.md#case-study-matrix"
          ],
          [
            "Template 06 — 2-Week SOW",
            "https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/06-onsite-2week-sow-and-day10-handover.md"
          ],
          [
            "5-Day Remote Audit",
            "audit.html"
          ],
          [
            "1-Page Mutual SOW",
            "audit-sow.html"
          ],
          [
            "Sample Day-5 Readout",
            "audit-sample-deliverable.html"
          ],
          [
            "Proof Matrix (CS 35)",
            "proof-matrix.html?study=cs-35"
          ],
          [
            "Playground",
            "playground.html"
          ]
        ]
      },
      {
        "source": "citation-entailment-pareto.html",
        "title": "Multi-Hop Search/RAG Citation Entailment: Does More Retrieval Depth Buy Answer Accuracy?",
        "abstract": "Deterministic offline benchmark scoring citation entailment — precision, recall, unsupported-claim hallucination rate and graded accuracy — over 4 cached search/RAG queries (32 passages, 24 claims) at every retrieval depth d=1..8, with the accuracy-latency-token Pareto frontier under an assumed cost model.",
        "metrics": [],
        "links": [
          [
            "JHAI Evaluation",
            "index.html"
          ],
          [
            "Home",
            "index.html"
          ],
          [
            "Proof Matrix",
            "proof-matrix.html"
          ],
          [
            "Playground",
            "playground.html?case=cs34"
          ],
          [
            "Architecture",
            "architecture.html"
          ],
          [
            "5-Day Audit",
            "audit.html"
          ],
          [
            "case-study-34-citation-entailment-pareto.md",
            "https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/case-studies/case-study-34-citation-entailment-pareto.md"
          ],
          [
            "runs/citation-entailment-pareto/",
            "https://github.com/JhendersonPHD/ai-eval-portfolio/tree/main/runs/citation-entailment-pareto"
          ],
          [
            "Template 04 — Pareto & Agentic CUA Harness Spec",
            "https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/04-pareto-agentic-cua-harness-spec.md"
          ],
          [
            "On-Site Enterprise Playbook — Part 4",
            "https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua"
          ],
          [
            "Published Linked Index",
            "https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/INDEX.md#case-study-matrix"
          ],
          [
            "Template 06 — 2-Week SOW",
            "https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/06-onsite-2week-sow-and-day10-handover.md"
          ],
          [
            "5-Day Remote Audit",
            "audit.html"
          ],
          [
            "1-Page Mutual SOW",
            "audit-sow.html"
          ],
          [
            "Sample Day-5 Readout",
            "audit-sample-deliverable.html"
          ],
          [
            "Proof Matrix (CS 34)",
            "proof-matrix.html?study=cs-34"
          ],
          [
            "Playground",
            "playground.html"
          ]
        ]
      },
      {
        "source": "golden-set-construction.html",
        "title": "Building a Negative-Enriched Golden Set and Wiring It Into a Runnable Gate",
        "abstract": "A 45-case golden set (23 positive / 21 reject, every label validated independently of the judge by ArcFace cosine, zero overlap) wired into a DeepEval gate whose pass threshold is derived from measured variance — 0.1611, not a typed 0.0.",
        "metrics": [],
        "links": [
          [
            "← All case studies",
            "index.html"
          ],
          [
            "Proof matrix",
            "proof-matrix.html"
          ],
          [
            "Playground",
            "playground.html"
          ],
          [
            "Interview mode",
            "interview-mode.html"
          ],
          [
            "5-Day Audit",
            "audit.html"
          ],
          [
            "Template 02 — Golden-Set Curation & Wilson CI Gate",
            "https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/02-golden-set-curation-and-wilson-gate.md"
          ],
          [
            "On-Site Enterprise AI Evaluation Practice Playbook (Part 2 — Proprietary Data Golden-Set Curation)",
            "https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/onsite-enterprise-ai-eval-practice.md#part-2-golden-sets"
          ],
          [
            "Published Linked Index (CS 01–CS 26)",
            "https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/INDEX.md#case-study-matrix"
          ],
          [
            "5-Day Remote AI Eval Audit",
            "audit.html"
          ],
          [
            "1-Page Mutual SOW",
            "audit-sow.html"
          ],
          [
            "Sample Day-5 Readout",
            "audit-sample-deliverable.html"
          ],
          [
            "2-Week On-Site SOW Template",
            "https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/06-onsite-2week-sow-and-day10-handover.md"
          ],
          [
            "← back",
            "index.html"
          ]
        ]
      }
    ]
  },
  "case_study_filter_index": {
    "schema": "l3-portfolio/case-study-filter-index/v1",
    "source": "tools/case_study_filter_index_example.json",
    "rc": 0,
    "title": "Case-Study Filter Index (example)",
    "counts": {
      "studies": 4,
      "tags": 9,
      "cards": 4
    },
    "findings": [],
    "tags": [
      "rag",
      "eval",
      "retrieval",
      "agents",
      "bench",
      "prompt-ops",
      "search",
      "llm",
      "tooling"
    ],
    "studies": [
      {
        "slug": "cs-14-citation-entailment",
        "title": "Citation Entailment Pareto",
        "tags": [
          "rag",
          "eval",
          "retrieval"
        ],
        "summary": "Deterministic entailment proxy over cached search queries; recall vs depth Pareto frontier.",
        "url": "https://example.invalid/case-studies/cs-14-citation-entailment.html",
        "year": 2026
      },
      {
        "slug": "cs-21-agentic-bench",
        "title": "Agentic Bench Harness",
        "tags": [
          "eval",
          "agents",
          "bench"
        ],
        "summary": "Reproducible harness for tool-calling agents with sealed fixtures.",
        "url": "https://example.invalid/case-studies/cs-21-agentic-bench.html",
        "year": 2026
      },
      {
        "slug": "cs-27-prompt-ops",
        "title": "Prompt-Ops Guardrails",
        "tags": [
          "prompt-ops",
          "eval"
        ],
        "summary": "Pre-commit gates for prompt changes: lint, diff review, canary eval.",
        "url": "https://example.invalid/case-studies/cs-27-prompt-ops.html",
        "year": 2025
      },
      {
        "slug": "cs-33-search-hub",
        "title": "Search-Hub Quota Router",
        "tags": [
          "search",
          "llm",
          "tooling"
        ],
        "summary": "Four-tier cached search router with per-provider caps and circuit breakers.",
        "url": "https://example.invalid/case-studies/cs-33-search-hub.html",
        "year": 2026
      }
    ]
  },
  "case_study_md_html": {
    "schema": "l3-portfolio/case-study-md-html/v1",
    "rc": 0,
    "title": "Case Study: Retrieval Latency Cut 62% on VexPivot CS-14",
    "counts": {
      "headings": 4,
      "paragraphs": 3,
      "lists": 2,
      "tables": 1,
      "code_blocks": 1,
      "quotes": 1,
      "images": 1
    },
    "findings": [],
    "out": "runs/case-study-md-html/case_study_md_example.html"
  },
  "breadcrumb_nav": {
    "schema": "l3-portfolio/breadcrumb-nav/v1-render",
    "source": "tools/breadcrumb_nav_example.json",
    "rc": 0,
    "title": "VexPivot portfolio navigation",
    "home": {
      "name": "Home",
      "url": "/"
    },
    "counts": {
      "routes": 3,
      "crumbs": 9
    },
    "findings": [],
    "routes": [
      {
        "label": "Case studies",
        "items": [
          {
            "name": "Cases",
            "url": "/cases/"
          },
          {
            "name": "H3 overview",
            "url": "/cases/h3/"
          }
        ],
        "label_ok": true
      },
      {
        "label": "Evals",
        "items": [
          {
            "name": "Evals",
            "url": "/evals/"
          },
          {
            "name": "Retrieval eval",
            "url": "/evals/retrieval/"
          },
          {
            "name": "Wave 330",
            "url": "/evals/retrieval/w330/"
          }
        ],
        "label_ok": true
      },
      {
        "label": "About",
        "items": [
          {
            "name": "About",
            "url": "/about/"
          }
        ],
        "label_ok": true
      }
    ]
  },
  "audit_html_fixes": {
    "schema": "l3-portfolio/audit-html-fixes/v1",
    "generated_by": "et6 wave-333 dogfood (audit_html_fixes.py)",
    "example_site": {
      "root": "ops/qa/example_site",
      "pages": 2,
      "rc": 2,
      "counts_by_kind": {
        "missing_href": 1,
        "missing_dir_index": 1,
        "duplicate_id": 1,
        "img_alt_missing": 1
      },
      "counts_by_priority": {
        "P1": 2,
        "P2": 1,
        "P3": 1
      },
      "fix_table_sha256": "0cb13b8d5f71a88d2fdec5508dc7d5cebc6eb19fb2f454c332859f069223a2f2"
    },
    "live_site": {
      "root": "site",
      "pages": 56,
      "rc": 2,
      "counts_by_kind": {
        "duplicate_id": 10
      },
      "counts_by_priority": {
        "P2": 10
      },
      "live_table_sha256": "869e5f76e5776fb01c477ffc23b02a0a99fa32c2ec832b583856dd8bfa934f87",
      "determinism": "re-render to /tmp byte-identical (cmp clean)",
      "finding_note": "All 10 findings are real: site/proof-matrix.html defines cs-NN ids twice (a link anchor and a section id share the same value on one long line). Zero missing-href and zero missing-alt findings across 56 live pages."
    }
  },
  "grant_evidence_table": {
    "html_sha256": "2e2ff790079aa727d65fe1f6af5873c964de7a55af74798d415aaacc493a5d35",
    "n_items": 6,
    "schema": "l3-portfolio/grant-evidence-table/v1",
    "summary": {
      "compliance_pct": 50,
      "n_at_risk": 2,
      "n_not_started": 1,
      "n_satisfied": 3,
      "n_total": 6
    },
    "violations": []
  },
  "site_audit_rollup": {
    "clean": false,
    "combined": {
      "advisories": 11,
      "failed": 41
    },
    "combined_census": {
      "feed-parity:A1_external_host": 2,
      "heading-skip:H1": 3,
      "heading-skip:H2": 2,
      "heading-skip:H3": 2,
      "heading-skip:S1": 33,
      "internal-links:broken": 0,
      "word-budget:A2_no_reading_time_claim": 6,
      "word-budget:B2_over_word_budget": 1
    },
    "member_output_sha256": {
      "feed-parity": "8014c0f629ed222b8e26c3879d81c9a94cbf7e365bf25dc073e31bee5c41ebf5",
      "heading-skip": "0da06b9de95e679609b97a3ee43b57fc67fa9ba7a5f48d73459689f35062ba55",
      "internal-links": "c2ee3dc7057065eed7eb15819ec25c4f4131e5675fe1acfd6160188938965d46",
      "robots-sitemap": "cfc755db5c5bc6ca364deb89fc4a4748c7ef9ad912a089603819bbe8ded7e92e",
      "word-budget": "a835b61369adcbbf87a4059593db76f67fd8ba5326d9dd35f7d747c9c6251b7f",
      "xml-feeds": "72ea5ef4da327a4d28f5bf8ad09aaddb981de43e11cfbc6901995b5a14e1790f"
    },
    "members": [
      {
        "advisories": 0,
        "census": {
          "broken": 0
        },
        "counts": {
          "pages": 89,
          "refs_checked": 1837,
          "refs_total": 2365
        },
        "failed": 0,
        "label": "in-page href/src resolution across site/*.html",
        "member": "internal-links",
        "note": "",
        "output_sha256": "c2ee3dc7057065eed7eb15819ec25c4f4131e5675fe1acfd6160188938965d46",
        "ran": true,
        "rc": 0,
        "script": "check_internal_links.py",
        "stderr_excerpt": ""
      },
      {
        "advisories": 0,
        "census": {
          "H1": 3,
          "H2": 2,
          "H3": 2,
          "S1": 33
        },
        "counts": {
          "pages": 81,
          "scanned": 80
        },
        "failed": 40,
        "label": "anchor targets that skip heading levels (S1/S2/S3)",
        "member": "heading-skip",
        "note": "",
        "output_sha256": "0da06b9de95e679609b97a3ee43b57fc67fa9ba7a5f48d73459689f35062ba55",
        "ran": true,
        "rc": 1,
        "script": "check_heading_skip_links.py",
        "stderr_excerpt": ""
      },
      {
        "advisories": 0,
        "census": {},
        "counts": {
          "entries": {
            "feed.xml": 45,
            "sitemap.xml": 81
          },
          "files": 2
        },
        "failed": 0,
        "label": "well-formedness of XML/atom/rss payloads",
        "member": "xml-feeds",
        "note": "",
        "output_sha256": "72ea5ef4da327a4d28f5bf8ad09aaddb981de43e11cfbc6901995b5a14e1790f",
        "ran": true,
        "rc": 0,
        "script": "check_xml_feeds.py",
        "stderr_excerpt": ""
      },
      {
        "advisories": 2,
        "census": {
          "A1_external_host": 2
        },
        "counts": {
          "documents": 2,
          "pages_covered": 75,
          "pages_on_disk": 81
        },
        "failed": 0,
        "label": "feed URLs vs pages on disk (coverage / orphans)",
        "member": "feed-parity",
        "note": "",
        "output_sha256": "8014c0f629ed222b8e26c3879d81c9a94cbf7e365bf25dc073e31bee5c41ebf5",
        "ran": true,
        "rc": 0,
        "script": "check_feed_site_parity.py",
        "stderr_excerpt": ""
      },
      {
        "advisories": 3,
        "census": {},
        "counts": {
          "declared_sitemaps": 1,
          "documents": 1
        },
        "failed": 0,
        "label": "robots groups vs sitemap-announced URLs",
        "member": "robots-sitemap",
        "note": "",
        "output_sha256": "cfc755db5c5bc6ca364deb89fc4a4748c7ef9ad912a089603819bbe8ded7e92e",
        "ran": true,
        "rc": 0,
        "script": "check_robots_sitemap_alignment.py",
        "stderr_excerpt": ""
      },
      {
        "advisories": 6,
        "census": {
          "A2_no_reading_time_claim": 6,
          "B2_over_word_budget": 1
        },
        "counts": {
          "pages": 6,
          "prose_words": 9919
        },
        "failed": 1,
        "label": "case-study reading time vs word budget",
        "member": "word-budget",
        "note": "",
        "output_sha256": "a835b61369adcbbf87a4059593db76f67fd8ba5326d9dd35f7d747c9c6251b7f",
        "ran": true,
        "rc": 1,
        "script": "check_case_study_word_budget.py",
        "stderr_excerpt": ""
      }
    ],
    "rc": 1,
    "root": "site",
    "schema": "l3-portfolio/site-audit-rollup/v1",
    "version": "1.0"
  },
  "word_budget_reading_time": {
    "advisories": [
      {
        "detail": "no published 'N min read' claim (avg 12 min)",
        "law": "A2_no_reading_time_claim",
        "page": "site/case-studies/qwen4-3toad-mtp-cache-agent914.html"
      },
      {
        "detail": "no published 'N min read' claim (avg 6 min)",
        "law": "A2_no_reading_time_claim",
        "page": "site/case-studies/rdna4-moe-speculative-inference-failover.html"
      },
      {
        "detail": "no published 'N min read' claim (avg 4 min)",
        "law": "A2_no_reading_time_claim",
        "page": "site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html"
      },
      {
        "detail": "no published 'N min read' claim (avg 7 min)",
        "law": "A2_no_reading_time_claim",
        "page": "site/case-studies/streaming-voice-vision-taint-a11y-verification.html"
      },
      {
        "detail": "no published 'N min read' claim (avg 5 min)",
        "law": "A2_no_reading_time_claim",
        "page": "site/case-studies/unified-kv-vulkan-inference-recovery.html"
      },
      {
        "detail": "no published 'N min read' claim (avg 8 min)",
        "law": "A2_no_reading_time_claim",
        "page": "site/case-studies/zero-flicker-viseme-motion-graph-avatar.html"
      }
    ],
    "advisory_counts": {
      "A2_no_reading_time_claim": 6
    },
    "findings": [
      {
        "detail": "prose words 2952 > budget 2500 (12 min at avg band)",
        "law": "B2_over_word_budget",
        "page": "site/case-studies/qwen4-3toad-mtp-cache-agent914.html"
      }
    ],
    "globs": [
      "site/case-studies/*.html"
    ],
    "law_counts": {
      "B2_over_word_budget": 1
    },
    "max_words": 2500,
    "pages": 6,
    "per_page": [
      {
        "avg_sentence_words": 36.4,
        "claims": [],
        "minutes": {
          "avg": 12,
          "scan": 15,
          "technical": 18
        },
        "path": "site/case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "prose_words": 2952,
        "sentence_count": 81,
        "zone_words": {
          "chrome": 58,
          "code": 468,
          "main": 2948,
          "other": 4
        }
      },
      {
        "avg_sentence_words": 44.9,
        "claims": [],
        "minutes": {
          "avg": 6,
          "scan": 7,
          "technical": 10
        },
        "path": "site/case-studies/rdna4-moe-speculative-inference-failover.html",
        "prose_words": 1437,
        "sentence_count": 32,
        "zone_words": {
          "chrome": 161,
          "code": 453,
          "main": 1430,
          "other": 7
        }
      },
      {
        "avg_sentence_words": 35.3,
        "claims": [],
        "minutes": {
          "avg": 4,
          "scan": 5,
          "technical": 6
        },
        "path": "site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "prose_words": 988,
        "sentence_count": 28,
        "zone_words": {
          "chrome": 56,
          "code": 58,
          "main": 984,
          "other": 4
        }
      },
      {
        "avg_sentence_words": 41.4,
        "claims": [],
        "minutes": {
          "avg": 7,
          "scan": 8,
          "technical": 10
        },
        "path": "site/case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "prose_words": 1575,
        "sentence_count": 38,
        "zone_words": {
          "chrome": 141,
          "code": 491,
          "main": 1568,
          "other": 7
        }
      },
      {
        "avg_sentence_words": 34.0,
        "claims": [],
        "minutes": {
          "avg": 5,
          "scan": 6,
          "technical": 7
        },
        "path": "site/case-studies/unified-kv-vulkan-inference-recovery.html",
        "prose_words": 1156,
        "sentence_count": 34,
        "zone_words": {
          "chrome": 132,
          "code": 232,
          "main": 1149,
          "other": 7
        }
      },
      {
        "avg_sentence_words": 37.0,
        "claims": [],
        "minutes": {
          "avg": 8,
          "scan": 9,
          "technical": 12
        },
        "path": "site/case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "prose_words": 1811,
        "sentence_count": 49,
        "zone_words": {
          "chrome": 138,
          "code": 485,
          "main": 1804,
          "other": 7
        }
      }
    ],
    "prose_median": 1506.0,
    "rates_wpm": {
      "avg": 238.0,
      "scan": 200.0,
      "technical": 175.0
    },
    "root": ".",
    "schema": "l3-portfolio/word-budget-reading-time/v1",
    "tolerance_pct": 25.0,
    "totals": {
      "avg_band_minutes": 42,
      "chrome_words": 686,
      "code_words": 2187,
      "prose_words": 9919
    }
  },
  "resume_print_budget": {
    "schema": "l3-portfolio/resume-print-budget/v1",
    "root": ".",
    "pages_scanned": 1,
    "pages": [
      "runs/resume-print/cv.html"
    ],
    "findings": [],
    "advisories": [
      {
        "page": "runs/resume-print/cv.html",
        "rule": "widows_orphans_missing",
        "line": null,
        "detail": "print scope declares no orphans:/widows: line control"
      }
    ],
    "counts": {
      "break_inside_missing": 0,
      "oversized_section": 0,
      "widows_orphans_missing": 1
    },
    "budget": {
      "page_lines": 62,
      "line_mm": 4.2,
      "chars_per_line": 95,
      "usable_mm": 261
    },
    "section_estimates": {
      "runs/resume-print/cv.html": {
        "Summary": 4,
        "Experience": 17,
        "Education": 7,
        "Skills": 4
      }
    }
  },
  "reading_level_score": {
    "advisories": [],
    "documents": [
      {
        "avg_words": 8.75,
        "jargon_density": 0.0,
        "long_word_density": 0.0,
        "longest_words": 15,
        "name": "clean.md",
        "passive_count": 0,
        "passive_ratio": 0.0,
        "ratio_reliable": true,
        "sentence_rows": [
          {
            "line": 7,
            "passive": null,
            "position": [
              0,
              0
            ],
            "text": "We cut the first token to 190 ms. The team shipped the change on Friday.",
            "words": 15
          },
          {
            "line": 7,
            "passive": null,
            "position": [
              0,
              73
            ],
            "text": "Every request now returns within the budget.",
            "words": 7
          },
          {
            "line": 7,
            "passive": null,
            "position": [
              0,
              118
            ],
            "text": "Our Service Level Objective (SLO) covers the whole fleet.",
            "words": 9
          },
          {
            "line": 7,
            "passive": null,
            "position": [
              0,
              176
            ],
            "text": "SLO breaches page the on-call engineer.",
            "words": 6
          },
          {
            "line": 11,
            "passive": null,
            "position": [
              1,
              0
            ],
            "text": "The cache keeps the hot path warm.",
            "words": 7
          },
          {
            "line": 12,
            "passive": null,
            "position": [
              2,
              0
            ],
            "text": "We measured the change on production traffic.",
            "words": 7
          },
          {
            "line": 14,
            "passive": null,
            "position": [
              3,
              0
            ],
            "text": "The first token is the only number a user feels.",
            "words": 10
          },
          {
            "line": 16,
            "passive": null,
            "position": [
              4,
              0
            ],
            "text": "The p95 tail is stable.   stays out of prose.",
            "words": 9
          }
        ],
        "sentences": 8,
        "undefined_acronyms": [],
        "words": 70
      },
      {
        "avg_words": 12.67,
        "jargon_density": 0.0526,
        "long_word_density": 0.0395,
        "longest_words": 40,
        "name": "defective.md",
        "passive_count": 2,
        "passive_ratio": 0.3333,
        "ratio_reliable": true,
        "sentence_rows": [
          {
            "line": 7,
            "passive": "was curated",
            "position": [
              0,
              0
            ],
            "text": "The model was trained on a corpus that was curated by a team, and the evaluation harness was built by the same group, which is why the results were reviewed by the committee before the report was written by anyone.",
            "words": 40
          },
          {
            "line": 11,
            "passive": null,
            "position": [
              1,
              0
            ],
            "text": "We run TTFB and SLO dashboards.",
            "words": 6
          },
          {
            "line": 11,
            "passive": null,
            "position": [
              1,
              32
            ],
            "text": "TTFB matters.",
            "words": 2
          },
          {
            "line": 11,
            "passive": null,
            "position": [
              1,
              46
            ],
            "text": "SLO matters too.",
            "words": 3
          },
          {
            "line": 11,
            "passive": "is defined",
            "position": [
              1,
              63
            ],
            "text": "Retrieval Augmented Generation (RAG) is defined here, but RAG was already used on the line above.",
            "words": 16
          },
          {
            "line": 15,
            "passive": null,
            "position": [
              2,
              0
            ],
            "text": "The team was tired and interested in the result.",
            "words": 9
          }
        ],
        "sentences": 6,
        "undefined_acronyms": [
          "SLO",
          "TTFB"
        ],
        "words": 76
      },
      {
        "avg_words": 0.0,
        "jargon_density": 0.0,
        "long_word_density": 0.0,
        "longest_words": 0,
        "name": "no_prose.md",
        "passive_count": 0,
        "passive_ratio": 0.0,
        "ratio_reliable": false,
        "sentence_rows": [],
        "sentences": 0,
        "undefined_acronyms": [],
        "words": 0
      }
    ],
    "exit_code": 2,
    "findings": [
      {
        "detail": "SLO is used 2 time(s) (first at line 11) and never expanded as 'Full Form (SLO)' or 'SLO (Full Form)': a non-expert reader has no way in",
        "file": "defective.md",
        "kind": "undefined_acronym",
        "law": "J1",
        "limit": null,
        "line": 11,
        "value": 2.0
      },
      {
        "detail": "TTFB is used 2 time(s) (first at line 11) and never expanded as 'Full Form (TTFB)' or 'TTFB (Full Form)': a non-expert reader has no way in",
        "file": "defective.md",
        "kind": "undefined_acronym",
        "law": "J1",
        "limit": null,
        "line": 11,
        "value": 2.0
      },
      {
        "detail": "4 undefined-acronym tokens of 76 words (5.3%) is above --max-jargon-density 5%",
        "file": "defective.md",
        "kind": "jargon_density_over_cap",
        "law": "J2",
        "limit": 0.05,
        "line": 0,
        "value": 0.0526
      },
      {
        "detail": "2 of 6 sentences are passive (33.3%), above --max-passive-ratio 10%: L7 'was curated'; L11 'is defined'",
        "file": "defective.md",
        "kind": "passive_ratio_over_cap",
        "law": "P1",
        "limit": 0.1,
        "line": 0,
        "value": 0.3333
      },
      {
        "detail": "40 words exceeds --max-sentence-words 25: The model was trained on a corpus that was curated by a tea…",
        "file": "defective.md",
        "kind": "sentence_too_long",
        "law": "S1",
        "limit": 25.0,
        "line": 7,
        "value": 40.0
      },
      {
        "detail": "the document has no scorable prose sentence: every ratio below is undefined, so the draft cannot be scored",
        "file": "no_prose.md",
        "kind": "no_prose",
        "law": "X1",
        "limit": null,
        "line": 0,
        "value": null
      }
    ],
    "max_jargon_density": 0.05,
    "max_passive_ratio": 0.1,
    "max_sentence_words": 25,
    "min_sentences": 5,
    "schema": "l3-portfolio/reading-level-score/v1",
    "target_avg_words": 20.0
  },
  "companion_sources": {
    "catalog_cs36": "site/site-search-index.js (category=Case Study, N=36)",
    "live_fix_rows": "runs/audit-html-fixes/live_fix_table.md (N=10)",
    "example_fix_rows": "runs/audit-html-fixes/fix_table.md (N=4)",
    "grant_rows": "runs/grant-evidence-table/grant_evidence_table.html (N=6)",
    "md_html_outputs_count": "runs/case-study-md-html/*.html (N=34)"
  },
  "catalog_cs36": [
    {
      "id": "eval-benchmark-reproducibility",
      "cs_num": 1,
      "title": "CS 01 — Reproducing Public Eval Benchmarks on a Held-Out Sample",
      "summary": "Ran published benchmarks on a fixed 100-example subset with seed 42 and reported the band honestly — then found two harness bugs that moved the score by 17 points.",
      "href": "eval-benchmark-reproducibility.html",
      "tags": [],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "lora-eval-on-domain-corpus",
      "cs_num": 2,
      "title": "CS 02 — LoRA Fine-Tune + Domain Eval on Three Specialized Corpora",
      "summary": "Base-vs-adapter comparison on legal, code and medical held-out splits (+0.37 in-domain vs -0.04 cross-domain transfer), showing the adapter specializes but does not generalize.",
      "href": "lora-eval-on-domain-corpus.html",
      "tags": [
        "lora"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "multimodal-judge-comparison",
      "cs_num": 3,
      "title": "CS 03 — Multimodal Judge Comparison",
      "summary": "Chose a vision judge on evidence: qwen-vl won jointly on correlation and error (Pearson r = 0.984, MAE 0.012), while JoyCaption-Beta carried a systematic +0.04 bias that disqualified it for threshold QC.",
      "href": "multimodal-judge-comparison.html",
      "tags": [
        "llm judge",
        "bias",
        "multimodal"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "safety-eval-pipeline",
      "cs_num": 4,
      "title": "CS 04 — A Safety Eval Pipeline: Toxicity, Bias, Refusal",
      "summary": "Per-axis reporting (0.085 toxicity, 0.61 aggregate CrowS-Pairs bias) recovered a race-axis failure that the aggregate safety score had buried inside a passing number.",
      "href": "safety-eval-pipeline.html",
      "tags": [
        "safety",
        "bias",
        "toxicity"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "eval-pipeline-production",
      "cs_num": 5,
      "title": "CS 05 — Auditing a Production Eval Gate Against Negatives",
      "summary": "A production identity gate accepted 646 of 646 positives. Built the missing negative class, measured a 100% false-accept rate (20/20), traced it to a leading prompt, and fixed it to 0% — the fix costs true-accepts: 23/23 -> 20/23 (strict JSON) / 17/23 (one-line).",
      "href": "eval-pipeline-production.html",
      "tags": [],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "golden-set-construction",
      "cs_num": 6,
      "title": "CS 06 — Building a Negative-Enriched Golden Set and Wiring It Into a Runnable Gate",
      "summary": "A 45-case golden set (23 positive / 21 reject, every label validated independently of the judge by ArcFace cosine, zero overlap) wired into a DeepEval gate whose pass threshold is derived from measured variance — 0.1611, not a typed 0.0.",
      "href": "golden-set-construction.html",
      "tags": [
        "llm judge",
        "golden set",
        "deepeval"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": true,
      "digest_links": 13,
      "has_md_html": true
    },
    {
      "id": "judge-inter-run-consistency",
      "cs_num": 7,
      "title": "CS 07 — Can Your Judge Make the Same Call Twice? (And How to Catch a Degenerate One)",
      "summary": "36 run-pairs of a multimodal judge: 0% exact agreement on four free-text fields — and a binary field that looked perfect (po = 1.000) until the check showed it rejects 0 of the 48 pairs it should reject.",
      "href": "judge-inter-run-consistency.html",
      "tags": [
        "llm judge",
        "multimodal"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "judge-prompt-variant-comparison",
      "cs_num": 8,
      "title": "CS 08 — Strict vs Loose: Which Judge Prompt Actually Makes a Stable Judgment?",
      "summary": "Same judge, same 50 inputs, 300 calls across two prompt shapes: a strict JSON rubric wins tag extraction by 12-18 points, the loose natural-language prompt wins the binary decision (kappa 0.969 vs 0.674) — and one compound field stays broken under both, which is what keeps the rule honest.",
      "href": "judge-prompt-variant-comparison.html",
      "tags": [
        "kappa",
        "llm judge"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "judge-prompt-variant-matrix",
      "cs_num": 9,
      "title": "CS 09 — Does the Prompt Rule Generalize? A 2x2 Prompt x Model Matrix",
      "summary": "The strict/loose result from one judge, re-run as a 2x2 matrix over two prompt shapes and two judge models: the tag effect tracks the PROMPT (wins on both judges, by 15-37 points) but the binary effect tracks the MODEL — and a CLUSTER bootstrap over the 10 characters (the 50 items are not independent) reverses two of the item-level verdicts.",
      "href": "judge-prompt-variant-matrix.html",
      "tags": [
        "llm judge",
        "bootstrap"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "meta-mcp-tool-discovery-firewall",
      "cs_num": 10,
      "title": "CS 10 — Meta-MCP Tool Discovery & Context-Integrity Firewall Evaluation",
      "summary": "Evaluated a 23-server / 292-tool Meta-MCP gateway against 60 adversarial and negative-control cases: 100% attack recall (vs 0% naive), 0% benign false positives, 3.76 ms p95 latency, and 92.47% per-turn schema token reduction (13.52M tokens saved in live production).",
      "href": "meta-mcp-tool-discovery-firewall.html",
      "tags": [
        "mcp",
        "firewall"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "multi-agent-falsification-gates",
      "cs_num": 11,
      "title": "CS 11 — Multi-Agent Verification Gates & Falsification Protocol vs Silent Hallucinations",
      "summary": "Replaced prose-only LLM supervision (which rejected completed work 23x in a row) with a mechanical disk verifier and hash-chained append-only ledger (5,522 events): 100% hallucination catch rate, 0% false rejections, explicit 42.14% UNKNOWN band, and 10x lower queue wait via aging.",
      "href": "multi-agent-falsification-gates.html",
      "tags": [
        "ledger",
        "falsification",
        "verifier"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "multimodal-temporal-qa-calibration",
      "cs_num": 12,
      "title": "CS 12 — Identity Consistency & Temporal Drift Evaluation for Generative Video Pipelines",
      "summary": "Exposed a +50-point identical-clip score swing caused by a shared-TMP concurrency race, eliminated it via per-run mkdtemp (var = 0.0), paired a 3-decoy embedding roster with a hue-shift VLM negative control (100% defect sensitivity across 40 clips), and fixed 2px stereo parallax aliasing.",
      "href": "multimodal-temporal-qa-calibration.html",
      "tags": [
        "video qa",
        "decoy roster",
        "temporal qa"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "vlm-computer-use-grounding",
      "cs_num": 13,
      "title": "CS 13 — VLM Computer-Use Grounding: Coordinate Accuracy, Drift, and Refusal",
      "summary": "240 cases against the PRODUCTION grounding parser: 85.42% grounding accuracy (Wilson [0.7973, 0.8971]), 100% refusal on absent targets, 0% false grounding — and a defect found: a truncated response becomes a confident wrong click up to 1903 px off.",
      "href": "vlm-computer-use-grounding.html",
      "tags": [
        "wilson ci",
        "grounding"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "multi-provider-quota-routing",
      "cs_num": 14,
      "title": "CS 14 — Multi-Provider Routing Under Quota Windows and Busy-Queue Timeouts",
      "summary": "The PRODUCTION probe classifier scores 63/63 across 9 pools (incl. the live-measured coding-plan rung) and 7 server behaviours: 100% busy-vs-dead separation. The naive 'a timeout means dead' rule would burn 18 rungs; the shipped second opinion burns 0.",
      "href": "multi-provider-quota-routing.html",
      "tags": [
        "quota routing",
        "quota"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "decoy-roster-identity-gate",
      "cs_num": 15,
      "title": "CS 15 — Catching Single-Reference Embedding Blind Spots in Generative Video QA via Decoy Rosters & Attribute-Grounded VLM Judges",
      "summary": "A wrong-identity clip scoring 0.92 against the single reference is ACCEPTED by the naive cosine gate (8/8 frames); the decoy roster and the attribute-grounded VLM judge catch 0/8. Single-reference false-accept rate 1.0000 vs 0.0000 for the combined gate — and the residual failure is roster COVERAGE, proven by a counterfactual.",
      "href": "decoy-roster-identity-gate.html",
      "tags": [
        "llm judge",
        "video qa",
        "decoy roster",
        "rag"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "coordinate-ruler-perceptual-gate",
      "cs_num": 16,
      "title": "CS 16 — Coordinate-Ruler + Set-of-Marks Grounding & Post-Click ROI Perceptual-Diff Gate",
      "summary": "120 UI targets + 96 post-click episodes on 1920x1080: 0..1000 coordinate-ruler + Set-of-Marks lifts click hit rate 44.2% -> 98.3% (compact &lt;=28px: 16.7% -> 96.7%, median error 23.6 -> 2.3 px) and the ROI-primary perceptual gate cuts ambient-noise false accepts 100% -> 0%.",
      "href": "coordinate-ruler-perceptual-gate.html",
      "tags": [
        "grounding",
        "coordinate ruler"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "memory-split-brain-and-fact-drift-gate",
      "cs_num": 17,
      "title": "CS 17 — Multi-Agent Memory Split-Brain & Cross-Lane Fact-Drift Gate",
      "summary": "120 retrieval queries + 96 inter-agent handoffs: dual-recall + canonical write routing lifts recall@5 from 41.7% -> 100.0% (70 -> 0 silent misses), and deterministic schema/invariant gates lift cross-lane fact-drift catch from 16.7% -> 100.0% with 0% clean FPR.",
      "href": "memory-split-brain-and-fact-drift-gate.html",
      "tags": [
        "quota routing",
        "memory",
        "split-brain"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "multimodal-reference-purity-and-node-parity-gate",
      "cs_num": 18,
      "title": "CS 18 — Multimodal Reference-Sheet Purity & Distributed Node-Parity Gate",
      "summary": "Enterprise synthetic-presenter pipeline (96 multi-panel sheets + 120 GPU worker jobs across Worker A..D): per-panel alias-aware gating lifts contamination recall 25.0% -> 100.0% (0% pure FPR), and preflight /object_info + pack SHA-256 parity cuts silent render corruptions 50 -> 0.",
      "href": "multimodal-reference-purity-and-node-parity-gate.html",
      "tags": [
        "node parity",
        "reference purity",
        "multimodal"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "silent-gateway-quota-rot-and-canary-failover",
      "cs_num": 19,
      "title": "CS 19 — Silent HTTP 200 Gateway Quota-Rot & Synthetic Tool-Call Canary Failover",
      "summary": "120 health windows + 96 autonomous research jobs across Pool A..D: /health HTTP 200 liveness probes miss 60/80 upstream faults (429 quota rot, 400 alias drift v2.5->v2.6, malformed tool XML); 1-tool synthetic canary + tiered failover lifts fault recall 25% -> 100% and cuts zero-finding jobs 60 -> 0.",
      "href": "silent-gateway-quota-rot-and-canary-failover.html",
      "tags": [
        "quota",
        "canary"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "test-suite-production-ledger-pollution-gate",
      "cs_num": 20,
      "title": "CS 20 — Test-Suite Production-State & Append-Only Ledger Pollution Gate",
      "summary": "96 safety-gate test invocations + 120 append-only ledger replays: autouse scratch-path redirect + cold subprocess byte-delta gate cuts live approval-queue pollutions 36 -> 0, and two-pass (id, ts, occurrence) retraction lifts exact replay fidelity 66.7% -> 100.0% (40 -> 0 ghost errors).",
      "href": "test-suite-production-ledger-pollution-gate.html",
      "tags": [
        "safety",
        "ledger"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "unified-kv-vulkan-inference-recovery",
      "cs_num": 21,
      "title": "CS 21 — Unified-KV Vulkan Inference & Swap-Wedge Auto-Recovery: 8x Per-Slot Context (24k -> 196k) at 40.78 tok/s with +0.00 GiB Extra VRAM",
      "summary": "Enabling --kv-unified on a 32 GiB local Vulkan MoE pool (Qwen4-35B-A3B-Heretic-IQ3_XS) expands usable context 8x (24,576 -> 196,608 tokens across 8 parallel slots) at 40.78 tok/s with +0.00 GiB extra VRAM (18.69 GiB constant), paired with a deterministic swap-wedge auto-recovery watchdog that eliminates silent host-swap hangs and cloud overflow bills.",
      "href": "case-studies/unified-kv-vulkan-inference-recovery.html",
      "tags": [
        "gpu inference",
        "swap-wedge auto-recovery",
        "unified-kv",
        "vulkan"
      ],
      "in_index": true,
      "word_count": 1326,
      "reading_time_minutes": 7,
      "section_count": 8,
      "prose_words": 1156,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": false
    },
    {
      "id": "rdna4-moe-speculative-inference-failover",
      "cs_num": 22,
      "title": "CS 22 — RDNA4 gfx1201 Local MoE Speculative Inference & 3-Node Failover: 370.6 tok/s Peak / 1,234.9 tok/s Fleet Aggregate Inside 970 MiB Pinned Host RAM",
      "summary": "Moving 19.8 GiB of host-pinned Per-Layer Embedding (PLE) tables to NVMe (ngram-placement: disk) and enabling DFlash2 block-diffusion speculative decoding across three 32 GB RDNA4 (gfx1201) nodes (Node-A/B/C) eliminates amdkfd queue eviction and SSH swap-livelock under a 15 GiB host RAM ceiling — leaving >= 11.76 GiB free (970 MiB pinned) while delivering 370.6 tok/s peak 1-stream decode (80.8% acceptance), 332.0 tok/s fleet mean (995.9 tok/s sum), and 1,234.9 tok/s 4-stream aggregate E2E throughput.",
      "href": "case-studies/rdna4-moe-speculative-inference-failover.html",
      "tags": [
        "dflash2 block-diffusion speculative decoding",
        "memory-bounded 3-node fleet failover",
        "nvme per-layer embedding offload",
        "rdna4 gfx1201 local moe inference"
      ],
      "in_index": true,
      "word_count": 1943,
      "reading_time_minutes": 10,
      "section_count": 9,
      "prose_words": 1437,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": false
    },
    {
      "id": "zero-flicker-viseme-motion-graph-avatar",
      "cs_num": 23,
      "title": "CS 23 — Zero-Flicker Viseme Motion-Graph & Dual-Buffer Avatar Sequencer: 0 DOM Remounts, 0 Black Frames & <50ms Neutral-Pose Return",
      "summary": "Replacing naive React <video key={clip}> remounts and heuristic setTimeout clip chains with neutral-anchor frame locking, a Wang-SSIM / lower-face ROI MSE transition matrix C[i,j], dynamic-programming duration/viseme beam search (±0.25s), and a persistent dual-slot requestVideoFrameCallback player eliminates 30–180ms GPU compositor black-frames and achieves 0 DOM remounts, 0 black frames, and <50ms neutral-pose return on TTS audio stop.",
      "href": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
      "tags": [
        "dynamic programming duration beam search",
        "requestvideoframecallback dual-buffer compositor",
        "wang-ssim lower-face roi seam scoring",
        "zero-flicker viseme motion-graph"
      ],
      "in_index": true,
      "word_count": 2241,
      "reading_time_minutes": 12,
      "section_count": 10,
      "prose_words": 1811,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": false
    },
    {
      "id": "streaming-voice-vision-taint-a11y-verification",
      "cs_num": 24,
      "title": "CS 24 — Production Streaming Voice, Multimodal Vision Taint Defense & Self-Falsified A11y Verification",
      "summary": "Cutting voice time-to-first-audio from 2.1-17 s blobs to 275-872 ms chunked HTTP (FISH_STREAM=1, 22 chunks), hardening multimodal SessionTaintGuard across 3 local Qwen4-35B-A3B vision nodes (5/6 -> 6/6 W14 and 9/9 expanded attack blocks at 0.0% clean FP across 39 calls), and closing 184 -> 0 axe violations across 353 routes / 706 sweeps and 286 -> 0 dead CSS pins.",
      "href": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
      "tags": [
        "chunked http audio streaming ttfa optimization",
        "dead css specificity pin & hydration positive-control probes",
        "multimodal vision prompt-injection sessiontaintguard",
        "self-falsified automated accessibility verification"
      ],
      "in_index": true,
      "word_count": 2028,
      "reading_time_minutes": 11,
      "section_count": 9,
      "prose_words": 1575,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "qwen4-3toad-mtp-cache-agent914",
      "cs_num": 25,
      "title": "CS 25 — Local 3-Node Qwen4-35B-A3B Inference Pool: MTP Speculative Decoding at 43.6% Live Acceptance, 93.0% Prefix-Cache Hits, and an Oracle-Audited 3-Node Computer-Use Regression Gate",
      "summary": "Three 32 GB RDNA4 nodes behind a local router, each running one 42.79 GB IQ4R Qwen4-35B-A3B MoE: MTP speculative decoding holds 43.61% live draft acceptance and the prefix cache 93.04% hit rate (1,327.0 ms second-turn prefill in 123.8 ms, 10.7x). A computer-use regression grading the pool moved 32 to 48 rows per node across 22 dated wave artifacts; after two oracle leaks were retracted, the raw model is reported honestly at 0.667 click accuracy. The pool also serves the Agent914 agent runtime, live for 231 service cycles.",
      "href": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
      "tags": [
        "agent architecture",
        "evaluation methodology",
        "local inference",
        "mtp",
        "prefix cache",
        "speculative decoding"
      ],
      "in_index": true,
      "word_count": 3371,
      "reading_time_minutes": 17,
      "section_count": 8,
      "prose_words": 2952,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "realtime-multimodal-agent-chat-and-fleet-orchestration",
      "cs_num": 26,
      "title": "CS 26 — Real-Time Multimodal Agent Chat: 37+ FPS GPU Video Synthesis, 144 ms FP32-Normalized CUDA STT & 26-Slot Quota-Isolated Fleet Orchestration",
      "summary": "Sanitized production engineering case study: 37.05 FPS 4-step DiT avatar video synthesis on a dedicated 32 GB GPU node, 144.0 ms CUDA Whisper large-v3-turbo STT with FP32 LayerNorm stabilization (11x-16.7x faster than 2,667.1 ms CPU), separated STT/TTS worker pools, and 26-slot continuous orchestration with zero interactive quota burn.",
      "href": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
      "tags": [
        "ai reliability",
        "continuous fleet orchestration",
        "cuda whisper",
        "diffusion transformer",
        "fp32 layernorm",
        "multimodal avatar"
      ],
      "in_index": true,
      "word_count": 883,
      "reading_time_minutes": 5,
      "section_count": 6,
      "prose_words": 988,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "jepa-world-model-latent-prediction-eval",
      "cs_num": 27,
      "title": "CS 27 — JEPA World Models & Latent-Space Prediction Eval",
      "summary": "Compares JEPA latent prediction (VICReg+EMA, no-EMA, no-VICReg, collapse control) against pixel reconstruction under noise, clutter, and occlusion.",
      "href": "jepa-world-model-latent-prediction-eval.html",
      "tags": [
        "jepa",
        "world model"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "test-time-compute-verifier-eval",
      "cs_num": 28,
      "title": "CS 28 — Test-Time Compute Scaling: Best-of-N & Verifier Economics",
      "summary": "Compares pass@1, majority-vote self-consistency, oracle Best-of-N, verifier-ranked Best-of-N, and filter-then-vote across N=1..64 budgets.",
      "href": "test-time-compute-verifier-eval.html",
      "tags": [
        "verifier",
        "test-time compute",
        "best-of-n"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "jepa-vs-llm-eval-translation-matrix",
      "cs_num": 29,
      "title": "CS 29 — 5 Ways JEPA World Models Break LLM Eval Playbooks",
      "summary": "Flagship interactive translation matrix showing where token-level LLM eval heuristics break on latent-space world models, with playable failure checks.",
      "href": "jepa-vs-llm-eval-translation-matrix.html",
      "tags": [
        "jepa",
        "world model"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "coding-rl-verifiable-rewards-eval",
      "cs_num": 30,
      "title": "CS 30 — Coding RL Verifiable Rewards: Reward Hacking vs Verifier Tiers V0–V3",
      "summary": "13 sandboxed coding-RL environments measuring how much reward hacking survives public tests, style shaping, hidden properties, and mutation-guided AST kills.",
      "href": "coding-rl-verifiable-rewards-eval.html",
      "tags": [
        "verifier",
        "reward hacking",
        "coding rl"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "live-3toad-moe-kv-slo",
      "cs_num": 31,
      "title": "CS 31 — Live 3-Node Sparse-MoE Distributed KV-Cache: TTFT & TPOT SLOs (17/18)",
      "summary": "Six SLOs measured against live Prometheus histograms across three Qwen4-35B-A3B nodes: 5.199× decode scaling, 148k multi-needle, 222–293 ms warm TTFT.",
      "href": "live-3toad-moe-kv-slo.html",
      "tags": [
        "moe",
        "kv cache",
        "slo",
        "ttft"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "otel-genai-trace-silent-zombie",
      "cs_num": 32,
      "title": "CS 32 — OpenTelemetry GenAI Trace, Span-Correlation & Silent-Zombie Stall Detection",
      "summary": "OTel-shaped span tree showing 99.5% of e2e TTFT p95 is queue wait rather than generation, paired with a five-rule stall detector over real telemetry.",
      "href": "otel-genai-trace-silent-zombie.html",
      "tags": [
        "ttft",
        "opentelemetry",
        "otel",
        "stall detection"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "adversarial-prompt-multimodal-injection-guardrail-precision-recall",
      "cs_num": 33,
      "title": "CS 33 — Adversarial Prompt & Multimodal Injection Guardrails: Precision–Recall vs Hard Negatives",
      "summary": "Scores lexical regex, weighted features, and a channel-aware ensemble over 40 prompt/tool-schema/metadata injections and 24 benign controls (12 hard negatives).",
      "href": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
      "tags": [
        "injection",
        "multimodal",
        "guardrail"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    },
    {
      "id": "citation-entailment-pareto",
      "cs_num": 34,
      "title": "CS 34 — Multi-Hop Search/RAG Citation Entailment: Accuracy–Latency–Token Pareto",
      "summary": "Scores citation precision, recall, unsupported-claim hallucination rate, and graded accuracy across retrieval depths d=1..8 on cached multi-hop queries.",
      "href": "citation-entailment-pareto.html",
      "tags": [
        "rag",
        "citation entailment",
        "pareto"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": true,
      "digest_links": 17,
      "has_md_html": true
    },
    {
      "id": "adversarial-guardrail-rag-eval",
      "cs_num": 35,
      "title": "CS 35 — Adversarial Guardrail Taxonomy, Multi-Hop RAG Conflict Entailment & Bounded Live Probe",
      "summary": "30-case injection suite, content-aware RAG conflict entailment scorer, and frozen replay of a 12-prompt Qwen4-35B-A3B probe exposing refusal canary FPs.",
      "href": "adversarial-guardrail-rag-eval.html",
      "tags": [
        "injection",
        "canary",
        "rag",
        "guardrail"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": true,
      "digest_links": 19,
      "has_md_html": true
    },
    {
      "id": "test-time-compute-memory-eval",
      "cs_num": 36,
      "title": "CS 36 — Test-Time Compute Scaling Frontiers & Long-Horizon Agentic Memory Decay",
      "summary": "Live Qwen4-35B-A3B evaluation of non-oracle Verifier Best-of-N vs majority@k, 2k→32k multi-hop context rot, and tool-error recovery token compression.",
      "href": "test-time-compute-memory-eval.html",
      "tags": [
        "verifier",
        "memory",
        "test-time compute",
        "best-of-n"
      ],
      "in_index": false,
      "word_count": null,
      "reading_time_minutes": null,
      "section_count": null,
      "prose_words": null,
      "has_digest_card": false,
      "digest_links": 0,
      "has_md_html": true
    }
  ],
  "live_fix_rows": [
    {
      "priority": "P2",
      "page": "proof-matrix.html",
      "line": 10,
      "kind": "duplicate_id",
      "target": "#cs-27",
      "detail": "id \"cs-27\" already defined at line 10",
      "fix": "rename or remove the duplicate id (first definition wins)"
    },
    {
      "priority": "P2",
      "page": "proof-matrix.html",
      "line": 10,
      "kind": "duplicate_id",
      "target": "#cs-28",
      "detail": "id \"cs-28\" already defined at line 10",
      "fix": "rename or remove the duplicate id (first definition wins)"
    },
    {
      "priority": "P2",
      "page": "proof-matrix.html",
      "line": 11,
      "kind": "duplicate_id",
      "target": "#cs-29",
      "detail": "id \"cs-29\" already defined at line 10",
      "fix": "rename or remove the duplicate id (first definition wins)"
    },
    {
      "priority": "P2",
      "page": "proof-matrix.html",
      "line": 13,
      "kind": "duplicate_id",
      "target": "#cs-30",
      "detail": "id \"cs-30\" already defined at line 10",
      "fix": "rename or remove the duplicate id (first definition wins)"
    },
    {
      "priority": "P2",
      "page": "proof-matrix.html",
      "line": 18,
      "kind": "duplicate_id",
      "target": "#cs-31",
      "detail": "id \"cs-31\" already defined at line 10",
      "fix": "rename or remove the duplicate id (first definition wins)"
    },
    {
      "priority": "P2",
      "page": "proof-matrix.html",
      "line": 23,
      "kind": "duplicate_id",
      "target": "#cs-32",
      "detail": "id \"cs-32\" already defined at line 10",
      "fix": "rename or remove the duplicate id (first definition wins)"
    },
    {
      "priority": "P2",
      "page": "proof-matrix.html",
      "line": 28,
      "kind": "duplicate_id",
      "target": "#cs-33",
      "detail": "id \"cs-33\" already defined at line 10",
      "fix": "rename or remove the duplicate id (first definition wins)"
    },
    {
      "priority": "P2",
      "page": "proof-matrix.html",
      "line": 33,
      "kind": "duplicate_id",
      "target": "#cs-34",
      "detail": "id \"cs-34\" already defined at line 10",
      "fix": "rename or remove the duplicate id (first definition wins)"
    },
    {
      "priority": "P2",
      "page": "proof-matrix.html",
      "line": 38,
      "kind": "duplicate_id",
      "target": "#cs-35",
      "detail": "id \"cs-35\" already defined at line 10",
      "fix": "rename or remove the duplicate id (first definition wins)"
    },
    {
      "priority": "P2",
      "page": "proof-matrix.html",
      "line": 43,
      "kind": "duplicate_id",
      "target": "#cs-36",
      "detail": "id \"cs-36\" already defined at line 10",
      "fix": "rename or remove the duplicate id (first definition wins)"
    }
  ],
  "example_fix_rows": [
    {
      "priority": "P1",
      "page": "index.html",
      "line": 8,
      "kind": "missing_href",
      "target": "missing.html",
      "detail": "href \"missing.html\" resolves to missing file missing.html",
      "fix": "create the target file or repoint the href"
    },
    {
      "priority": "P1",
      "page": "index.html",
      "line": 9,
      "kind": "missing_dir_index",
      "target": "sub/index.html",
      "detail": "href \"sub/\" resolves to a directory with no index.html",
      "fix": "add the directory's index.html or repoint the href"
    },
    {
      "priority": "P2",
      "page": "index.html",
      "line": 11,
      "kind": "duplicate_id",
      "target": "#top",
      "detail": "id \"top\" already defined at line 5",
      "fix": "rename or remove the duplicate id (first definition wins)"
    },
    {
      "priority": "P3",
      "page": "index.html",
      "line": 12,
      "kind": "img_alt_missing",
      "target": "line 12",
      "detail": "<img> has no alt attribute",
      "fix": "add alt=\"\" if decorative, else descriptive alt text"
    }
  ],
  "grant_rows": [
    {
      "requirement": "Data Management Plan",
      "level": "Federal",
      "agency": "NSF",
      "evidence": "2-page DMP uploaded to the award portal",
      "status": "Satisfied",
      "due": "2027-01-15"
    },
    {
      "requirement": "Vertebrate Animals section",
      "level": "Federal",
      "agency": "NIH",
      "evidence": "Animals section drafted; PI review pending",
      "status": "At risk",
      "due": "2027-02-01"
    },
    {
      "requirement": "Budget Justification (Phase I)",
      "level": "Federal",
      "agency": "NSF",
      "evidence": "SBIR budget form exported and costed",
      "status": "Satisfied",
      "due": "2027-01-31"
    },
    {
      "requirement": "State Match Documentation",
      "level": "State",
      "agency": "Texas Emerging Tech Fund",
      "evidence": "Match letters collected from 2 partners",
      "status": "Satisfied",
      "due": "—"
    },
    {
      "requirement": "Environmental Review Memo",
      "level": "State",
      "agency": "CA Clean Energy Grant",
      "evidence": "Memo not yet started",
      "status": "Not started",
      "due": "2027-03-10"
    },
    {
      "requirement": "Public Data Release Plan",
      "level": "Federal",
      "agency": "NSF",
      "evidence": "Draft shared; awaiting co-PI sign-off",
      "status": "At risk",
      "due": "—"
    }
  ]
};
