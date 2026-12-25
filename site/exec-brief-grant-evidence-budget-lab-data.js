// Static zero-CDN data bundle for site/exec-brief-grant-evidence-budget-lab.html (PF-52 / W109-2).
// Live disk counts, 18 wired CLI line/byte totals (15 tools/ CLIs + 3 scripts/ CLIs), live citation
// extraction (127 pages / 20 domains / 96 URLs), live case-study metric consistency (13 docs),
// live static asset byte census, live meta completeness (135 HTML), live 6/6 case-study section parity,
// live reading-time estimates (13 docs), and live reading-order outlines (8 pages) measured 2026-12-25.
// Synthetic client deliverable manifests (audit-summary-sheet/v1, exec-abstract/v1, explainer-sheet/v1,
// grant-evidence-table/v1, faq-blocks-html/v1, callout-cards-html/v1, changelog/v1, release-changelog/v1)
// are explicitly tagged as deterministic synthetic schema samples distinct from live site scans.
window.EXEC_BRIEF_GRANT_EVIDENCE_BUDGET_DATA = {
  "schema": "l3-portfolio/exec-brief-grant-evidence-budget-lab-data/v1",
  "feature_id": "PF-52",
  "wave": "W109-2",
  "measured_date": "2026-12-25",
  "pii_paths": 0,
  "n_tools_wired": 15,
  "n_scripts_wired": 3,
  "n_clis_total": 18,
  "tools_lines": 4642,
  "tools_bytes": 184604,
  "scripts_lines": 1031,
  "scripts_bytes": 40975,
  "combined_lines_total": 5673,
  "combined_bytes_total": 225579,
  "coverage_baseline": {
    "tools_min_floor": 370,
    "tools_live_count": 372,
    "repo_scripts_min_floor": 191,
    "repo_scripts_live_count": 194,
    "l3_scripts_min_floor": 100,
    "l3_scripts_live_count": 129,
    "reports_json_min_floor": 138,
    "reports_json_live_count": 138
  },
  "provenance": {
    "live_site": "Live disk & site scans measured 2026-12-25: >= 370 tools/ CLIs (live 372), >= 191 scripts/ CLIs (live 194), >= 100 l3-portfolio/scripts/ CLIs (live 129), >= 138 reports/ JSONs (live 138); extract_citations.py (127 top-level pages, 20 domains, 96 unique HTTPS URLs, 0 violations), check_metric_consistency.py (13 case-studies Markdown docs: 4 clean rc=0, 4 summary_section_missing, 5 with stat_not_in_body/unit_mismatch; 294/330 summary stats matched), check_meta_completeness.py (135 HTML files: 19 clean, 114 description_too_long, 1 description_too_short, 5 missing-tag findings on scratch page.html), check_case_study_sections.py (6/6 case-studies HTML PASS, 0 violations across 18 rules), check_og_twitter_meta.py (135 pages, 1 skipped, 0 findings, 33 fallback advisories), estimate_reading_time.py (13 case-studies Markdown docs: 5-14 min read at 230 WPM, 0 findings), and build_reading_order_outline.py (8 scanned site pages, 0 findings).",
    "synthetic_samples": "Deliverable templates illustrating JSON/JSONL-to-HTML/MD authoring tools (audit-summary-sheet/v1 findings, exec-abstract/v1 project cards, explainer-sheet/v1 30s beat sheet, grant-evidence-table/v1 compliance checklist, faq-blocks-html/v1 accordions, callout-cards-html/v1 metric strips, and changelog/v1 + release-changelog/v1 entries) are explicitly labeled as deterministic synthetic contract samples."
  },
  "clis": [
    {
      "name": "exec_summary_sheet_html.py",
      "dir": "tools",
      "wave": "W147",
      "view": "exec-brief-audit-lab",
      "lines": 279,
      "bytes": 11798,
      "provenance": "Schema l3-portfolio/exec-summary-sheet/v1",
      "role": "Compiles case-study digests and sitemap video links into a single-file printable HTML executive brief with bare-text URLs and zero CDN.",
      "cmd": "python3 tools/exec_summary_sheet_html.py site/case-studies/unified-kv-vulkan-inference-recovery.html --sitemap site/sitemap.xml --json"
    },
    {
      "name": "exec_abstract_md.py",
      "dir": "tools",
      "wave": "W318",
      "view": "exec-brief-audit-lab",
      "lines": 254,
      "bytes": 10167,
      "provenance": "Schema l3-portfolio/exec-abstract/v1",
      "role": "Formats Problem / Approach / Measured delta / Risk mitigated cards in input order with directional improvement verdicts and lead-word skimming.",
      "cmd": "python3 tools/exec_abstract_md.py --help"
    },
    {
      "name": "audit_summary_sheet_html.py",
      "dir": "tools",
      "wave": "W329",
      "view": "exec-brief-audit-lab",
      "lines": 393,
      "bytes": 16013,
      "provenance": "Schema l3-portfolio/audit-summary-sheet/v1",
      "role": "Renders a one-page printable obsidian-editorial client audit deliverable with Grade A-D verdict banner and fixed critical-to-low severity bands.",
      "cmd": "python3 tools/audit_summary_sheet_html.py --help"
    },
    {
      "name": "explainer_sheet_html.py",
      "dir": "tools",
      "wave": "W330",
      "view": "exec-brief-audit-lab",
      "lines": 329,
      "bytes": 13172,
      "provenance": "Schema l3-portfolio/explainer-sheet/v1",
      "role": "Builds printable 30s explainer video shot-lists and voiceover/caption beat sheets (1..12 beats) with deterministic timing reconciliation.",
      "cmd": "python3 tools/explainer_sheet_html.py --help"
    },
    {
      "name": "build_grant_evidence_table.py",
      "dir": "tools",
      "wave": "W310",
      "view": "grant-citation-consistency-lab",
      "lines": 284,
      "bytes": 12390,
      "provenance": "Schema l3-portfolio/grant-evidence-table/v1",
      "role": "Generates an accessible federal/state grant compliance checklist table with scoped headers, status badges (satisfied / at_risk / not_started), and zero CDN.",
      "cmd": "python3 tools/build_grant_evidence_table.py --help"
    },
    {
      "name": "extract_citations.py",
      "dir": "tools",
      "wave": "W311",
      "view": "grant-citation-consistency-lab",
      "lines": 181,
      "bytes": 6647,
      "provenance": "Live scan (127 pages, 20 domains, 96 URLs)",
      "role": "Extracts external HTTPS citations from HTML <a href> attributes, deduplicates per domain, and emits deterministic domain-grouped Markdown.",
      "cmd": "python3 tools/extract_citations.py --root site --report"
    },
    {
      "name": "check_metric_consistency.py",
      "dir": "tools",
      "wave": "W363",
      "view": "grant-citation-consistency-lab",
      "lines": 341,
      "bytes": 12311,
      "provenance": "Live scan (13 case-studies Markdown audited)",
      "role": "Cross-checks summary section numbers against body prose outside fenced code blocks, catching stat_not_in_body, unit_mismatch, and missing summaries.",
      "cmd": "python3 tools/check_metric_consistency.py --json case-studies/case-study-30-coding-rl-verifiable-rewards-eval.md"
    },
    {
      "name": "build_asset_budget_bars_svg.py",
      "dir": "tools",
      "wave": "W331",
      "view": "asset-budget-meta-sections-lab",
      "lines": 450,
      "bytes": 17318,
      "provenance": "Schema l3-portfolio/asset-budget-bars/v1",
      "role": "Turns static asset byte-budget CSV manifests into accessible inline-SVG horizontal bars with a dashed 200 KiB budget tick and non-color-alone badges.",
      "cmd": "python3 tools/build_asset_budget_bars_svg.py --help"
    },
    {
      "name": "check_meta_completeness.py",
      "dir": "tools",
      "wave": "W303",
      "view": "asset-budget-meta-sections-lab",
      "lines": 335,
      "bytes": 13124,
      "provenance": "Live scan (135 HTML files, M1-M4 laws)",
      "role": "Audits HTML canonical host parity (M1), description length 50..165c (M2), og:title (M3), and twitter:card (M4) across site pages.",
      "cmd": "python3 tools/check_meta_completeness.py --root site --json"
    },
    {
      "name": "check_case_study_sections.py",
      "dir": "scripts",
      "wave": "W184",
      "view": "asset-budget-meta-sections-lab",
      "lines": 264,
      "bytes": 10450,
      "provenance": "Live scan (6/6 case-studies HTML PASS)",
      "role": "Enforces 18 structural evidence laws on site/case-studies HTML pages (Method, Results chart, Limitations, Reproduce command & scope) with 0 violations.",
      "cmd": "python3 scripts/check_case_study_sections.py --json"
    },
    {
      "name": "check_og_image_dims.py",
      "dir": "scripts",
      "wave": "W178",
      "view": "asset-budget-meta-sections-lab",
      "lines": 407,
      "bytes": 16918,
      "provenance": "Live site binary-header verifier (1200x630)",
      "role": "Inspects binary PNG/WEBP headers for og:image declarations and enforces 1200x630 hi-res social card parity without external dependencies.",
      "cmd": "python3 scripts/check_og_image_dims.py --page exec-brief-grant-evidence-budget-lab.html"
    },
    {
      "name": "check_og_twitter_meta.py",
      "dir": "scripts",
      "wave": "W343",
      "view": "asset-budget-meta-sections-lab",
      "lines": 360,
      "bytes": 13607,
      "provenance": "Live scan (135 pages, 0 findings)",
      "role": "Audits Open Graph and Twitter card metadata completeness across site pages, verifying 0 errors and tracking OG fallback advisories.",
      "cmd": "python3 scripts/check_og_twitter_meta.py --json"
    },
    {
      "name": "build_reading_order_outline.py",
      "dir": "tools",
      "wave": "W335",
      "view": "reading-outline-faq-changelog-lab",
      "lines": 351,
      "bytes": 12721,
      "provenance": "Live scan (8 site pages, 0 findings)",
      "role": "Walks static HTML in document order to emit a Markdown/JSON heading + ARIA landmark reading-order outline and enforces 14 structure laws.",
      "cmd": "python3 tools/build_reading_order_outline.py site/exec-brief-grant-evidence-budget-lab.html --format json --report"
    },
    {
      "name": "estimate_reading_time.py",
      "dir": "tools",
      "wave": "W336",
      "view": "reading-outline-faq-changelog-lab",
      "lines": 401,
      "bytes": 16097,
      "provenance": "Live scan (13 case-studies Markdown, 230 WPM)",
      "role": "Computes source-Markdown reading-time badges separating prose words, code words, and Medium's 12s..3s image curve with floor rounding (W1-W3).",
      "cmd": "python3 tools/estimate_reading_time.py --json case-studies/case-study-30-coding-rl-verifiable-rewards-eval.md"
    },
    {
      "name": "build_faq_blocks.py",
      "dir": "tools",
      "wave": "W315",
      "view": "reading-outline-faq-changelog-lab",
      "lines": 169,
      "bytes": 6777,
      "provenance": "Schema l3-portfolio/faq-blocks-html/v1",
      "role": "Compiles JSON Q&A manifests into zero-JS accessible native <details>/<summary> FAQ accordion snippets with strict structural-vs-empty exit codes.",
      "cmd": "python3 tools/build_faq_blocks.py --help"
    },
    {
      "name": "build_callout_cards.py",
      "dir": "tools",
      "wave": "W310",
      "view": "reading-outline-faq-changelog-lab",
      "lines": 184,
      "bytes": 7837,
      "provenance": "Schema l3-portfolio/callout-cards-html/v1",
      "role": "Generates responsive dark-theme before/after outcome metric callout card strips with directional badges (up/down/flat) and zero CDN.",
      "cmd": "python3 tools/build_callout_cards.py --help"
    },
    {
      "name": "format_changelog.py",
      "dir": "tools",
      "wave": "W366",
      "view": "reading-outline-faq-changelog-lab",
      "lines": 377,
      "bytes": 13670,
      "provenance": "Schema l3-portfolio/changelog/v1",
      "role": "Groups JSONL milestone records into newest-first YYYY-MM Markdown sections ordered by kind (feature/video/study/fix/infra) under R1-R10 laws.",
      "cmd": "python3 tools/format_changelog.py --help"
    },
    {
      "name": "release_changelog_html.py",
      "dir": "tools",
      "wave": "W102",
      "view": "reading-outline-faq-changelog-lab",
      "lines": 314,
      "bytes": 14562,
      "provenance": "Schema l3-portfolio/release-changelog/v1",
      "role": "Renders Keep-a-Changelog + SemVer JSON into an accessible dark-theme semantic HTML <section> with WCAG 2.5.3 <time> hygiene and zero CDN.",
      "cmd": "python3 tools/release_changelog_html.py --help"
    }
  ],
  "exec_brief_audit": {
    "summary_census": {
      "findings_sample_n": 12,
      "abstracts_sample_n": 4,
      "explainer_beats_n": 6,
      "explainer_target_sec": 30,
      "severity_bands": ["critical", "high", "medium", "low"]
    },
    "audit_findings": [
      {"id": "AF-01", "area": "RAG Grounding", "severity": "critical", "effort": "m", "provenance": "Synthetic audit-summary-sheet/v1", "finding": "Unverified citation span passes entailment gate when chunk window truncates", "recommendation": "Pin strict span-level NLI verification before emitting citation badges."},
      {"id": "AF-02", "area": "MCP Tool Boundary", "severity": "critical", "effort": "s", "provenance": "Synthetic audit-summary-sheet/v1", "finding": "Indirect prompt payload inside tool description overrides default parameter schema", "recommendation": "Enforce strict JSON Schema allowlist and strip control directives pre-dispatch."},
      {"id": "AF-03", "area": "Judge Calibration", "severity": "high", "effort": "m", "provenance": "Synthetic audit-summary-sheet/v1", "finding": "Inter-rater Cohen kappa drops to 0.504 on edge-case refusal rubric items", "recommendation": "Add 12 anchored golden exemplars and require kappa >= 0.70 pre-ship."},
      {"id": "AF-04", "area": "KV-Cache Tail SLO", "severity": "high", "effort": "m", "provenance": "Synthetic audit-summary-sheet/v1", "finding": "Concurrent agent bursts above 85% KV pressure push p99 latency past 7.5s", "recommendation": "Enable --kv-unified pool admission guard with 80% preemption watermark."},
      {"id": "AF-05", "area": "Trace Telemetry", "severity": "high", "effort": "s", "provenance": "Synthetic audit-summary-sheet/v1", "finding": "Silent-zombie tool loop consumes 3,200 tokens with zero final output span", "recommendation": "Attach OTel loop-stall detector with max-repeat=3 circuit breaker."},
      {"id": "AF-06", "area": "Structured Output", "severity": "high", "effort": "s", "provenance": "Synthetic audit-summary-sheet/v1", "finding": "Unquoted trailing commas break downstream JSON parser on 38.5% of raw runs", "recommendation": "Run deterministic JSON-repair verifier and log rescue vs break delta."},
      {"id": "AF-07", "area": "Meta SERP Length", "severity": "medium", "effort": "s", "provenance": "Synthetic audit-summary-sheet/v1", "finding": "Legacy page descriptions exceed 165-char M2 SERP completeness envelope", "recommendation": "Trim new lab descriptions to 130-155 chars and gate with check_meta_completeness."},
      {"id": "AF-08", "area": "Summary Parity", "severity": "medium", "effort": "s", "provenance": "Synthetic audit-summary-sheet/v1", "finding": "Rounded headline delta in Executive Summary omits unit match in body table", "recommendation": "Run check_metric_consistency.py in CI on every case-study Markdown edit."},
      {"id": "AF-09", "area": "Asset Weight", "severity": "medium", "effort": "m", "provenance": "Synthetic audit-summary-sheet/v1", "finding": "Static data bundles above 200 KiB inflate first-load payload on mobile", "recommendation": "Monitor top assets with build_asset_budget_bars_svg.py against 200 KiB tick."},
      {"id": "AF-10", "area": "Reading Time", "severity": "low", "effort": "s", "provenance": "Synthetic audit-summary-sheet/v1", "finding": "HTML word counter ignores Medium 12s..3s image time on chart-heavy studies", "recommendation": "Compute draft badges from source Markdown via estimate_reading_time.py."},
      {"id": "AF-11", "area": "FAQ Accordions", "severity": "low", "effort": "s", "provenance": "Synthetic audit-summary-sheet/v1", "finding": "Custom div toggle fails keyboard Space/Enter parity when JS is deferred", "recommendation": "Generate native <details>/<summary> blocks using build_faq_blocks.py."},
      {"id": "AF-12", "area": "Release Notes", "severity": "low", "effort": "s", "provenance": "Synthetic audit-summary-sheet/v1", "finding": "Ad-hoc commit dumps lack Keep-a-Changelog sections and SemVer dates", "recommendation": "Publish monthly Markdown & semantic HTML changelogs via W366 + W102."}
    ],
    "exec_abstracts": [
      {"id": "unified-kv-slo", "title": "Unified-KV 196k Context Expansion", "metric": "Usable Context", "baseline": 24.6, "value": 196.6, "unit": "k tok", "direction": "higher", "delta_pct": 699.2, "provenance": "Synthetic exec-abstract/v1", "risk_mitigated": "Eliminated 24k split-slot truncation across 8 concurrent slots at +0.00 GiB VRAM."},
      {"id": "mcp-tool-firewall", "title": "MCP Description-Poisoning Firewall", "metric": "Attack Block Rate", "baseline": 44.2, "value": 98.3, "unit": "%", "direction": "higher", "delta_pct": 122.4, "provenance": "Synthetic exec-abstract/v1", "risk_mitigated": "Blocked cross-tool exfiltration and parameter-hijack payloads before execution."},
      {"id": "json-repair-lift", "title": "Deterministic JSON-Repair Gate", "metric": "Valid Parse Rate", "baseline": 61.5, "value": 84.6, "unit": "%", "direction": "higher", "delta_pct": 37.6, "provenance": "Synthetic exec-abstract/v1", "risk_mitigated": "Recovered 4 malformed structured outputs while auditing exact break rate."},
      {"id": "rdna4-ple-nvme", "title": "RDNA4 NVMe PLE Placement Tier", "metric": "Pinned Host RAM", "baseline": 19.8, "value": 0.97, "unit": "GiB", "direction": "lower", "delta_pct": -95.1, "provenance": "Synthetic exec-abstract/v1", "risk_mitigated": "Prevented OOM eviction under 15.49 GiB host ceiling while hitting 370.6 tok/s peak."}
    ],
    "explainer_beats": [
      {"beat": "01 Hook", "seconds": 4, "visual": "Obsidian KPI banner + failure trace flash", "caption": "85% KV pressure stalls silent agent loops.", "provenance": "Synthetic explainer-sheet/v1"},
      {"beat": "02 Problem", "seconds": 5, "visual": "Split-screen naive vs hardened firewall", "caption": "Unchecked tool descriptions hijack parameters.", "provenance": "Synthetic explainer-sheet/v1"},
      {"beat": "03 Method", "seconds": 6, "visual": "4-stage deterministic harness diagram", "caption": "Offline seed-42 replay across 18 stdlib CLIs.", "provenance": "Synthetic explainer-sheet/v1"},
      {"beat": "04 Result", "seconds": 6, "visual": "Before/after callout cards + Pareto frontier", "caption": "98.3% block rate and 8x unified KV context.", "provenance": "Synthetic explainer-sheet/v1"},
      {"beat": "05 Evidence", "seconds": 5, "visual": "Grant checklist + citation domain ledger", "caption": "96 verified HTTPS citations across 20 domains.", "provenance": "Synthetic explainer-sheet/v1"},
      {"beat": "06 CTA", "seconds": 4, "visual": "Canonical URL + printable 2-page dossier", "caption": "Reproduce locally at $0.00 offline cost.", "provenance": "Synthetic explainer-sheet/v1"}
    ]
  },
  "grant_citation_consistency": {
    "citation_census": {
      "pages_scanned": 127,
      "domains_total": 20,
      "urls_total": 96,
      "violations": 0,
      "top_domain": "github.com",
      "top_domain_urls": 70
    },
    "metric_census": {
      "docs_scanned": 13,
      "clean_rc0": 4,
      "missing_summary_docs": 4,
      "mismatch_docs": 5,
      "summary_stats_total": 330,
      "stats_matched_total": 294,
      "stats_missing_total": 32,
      "unit_mismatches_total": 4
    },
    "grant_items": [
      {"id": "GR-01", "level": "federal", "agency": "NIST AI RMF 1.0", "requirement": "MEASURE 2.6: Reproducible offline evaluation harness with pinned seed", "evidence": "Deterministic seed-42 pytest suites & byte-identical artifact checks", "status": "satisfied", "due": "2026-12-31", "provenance": "Synthetic grant-evidence-table/v1"},
      {"id": "GR-02", "level": "federal", "agency": "OMB M-24-10", "requirement": "Pre-deployment red-team & prompt-injection precision/recall report", "evidence": "CS 33/35 adversarial guardrail ROC/PR + RAG fuzzing matrix", "status": "satisfied", "due": "2026-12-31", "provenance": "Synthetic grant-evidence-table/v1"},
      {"id": "GR-03", "level": "federal", "agency": "Section 508 / WCAG 2.2", "requirement": "Zero-CDN accessible tables, 44px touch targets & keyboard ARIA tabs", "evidence": "Playwright 1440x900 + 390x844 gates & W173-W177 static HTML audits", "status": "satisfied", "due": "2026-12-31", "provenance": "Synthetic grant-evidence-table/v1"},
      {"id": "GR-04", "level": "state", "agency": "CA SB-1047 / Trail", "requirement": "Tamper-evident provenance & append-only run telemetry lineage", "evidence": "SHA-256 manifest hashes + OTel GenAI trace stall detector (CS 32)", "status": "satisfied", "due": "2027-01-15", "provenance": "Synthetic grant-evidence-table/v1"},
      {"id": "GR-05", "level": "state", "agency": "CO AI Act SB24-205", "requirement": "Summary-to-body metric consistency across all 13 draft case studies", "evidence": "W363 check_metric_consistency: 4/13 clean, 4 missing summary, 5 drift", "status": "at_risk", "due": "2027-02-01", "provenance": "Synthetic grant-evidence-table/v1"},
      {"id": "GR-06", "level": "federal", "agency": "FedRAMP Low", "requirement": "Third-party external dependency SBOM & signed release changelog", "evidence": "Zero-CDN static site + W102/W366 changelog pipeline (awaiting 3PAO)", "status": "not_started", "due": "2027-03-15", "provenance": "Synthetic grant-evidence-table/v1"}
    ],
    "citation_domains": [
      {"domain": "github.com", "urls": 70, "share_pct": 72.9, "category": "Code & Case Studies", "provenance": "Live W311 scan"},
      {"domain": "arxiv.org", "urls": 5, "share_pct": 5.2, "category": "Peer-Reviewed Preprints", "provenance": "Live W311 scan"},
      {"domain": "jonathonhendersonphd.com", "urls": 4, "share_pct": 4.2, "category": "Canonical Self-References", "provenance": "Live W311 scan"},
      {"domain": "www.linkedin.com", "urls": 1, "share_pct": 1.0, "category": "Author Profile", "provenance": "Live W311 scan"},
      {"domain": "www.mathworks.com", "urls": 1, "share_pct": 1.0, "category": "Numerical Reference", "provenance": "Live W311 scan"},
      {"domain": "futureagi.com", "urls": 1, "share_pct": 1.0, "category": "Eval Benchmark Ref", "provenance": "Live W311 scan"},
      {"domain": "deepsmith.ai", "urls": 1, "share_pct": 1.0, "category": "Eval Tooling Ref", "provenance": "Live W311 scan"},
      {"domain": "secprove.com", "urls": 1, "share_pct": 1.0, "category": "Security Eval Ref", "provenance": "Live W311 scan"},
      {"domain": "12 other single-URL domains", "urls": 12, "share_pct": 12.5, "category": "Industry & Research Refs (1 URL each)", "provenance": "Live W311 scan"}
    ],
    "metric_consistency_docs": [
      {"doc": "case-study-24-fishstream-ttfa-wcag.md", "short": "CS 24 FishStream TTFA", "rc": 1, "summary_sections": 0, "summary_stats": 0, "matched": 0, "missing": 0, "unit_mismatches": 0, "body_numbers": 147, "law": "summary_section_missing"},
      {"doc": "case-study-25-qwen4-3toad-mtp-cache-agent914.md", "short": "CS 25 Qwen4 3Toad MTP", "rc": 1, "summary_sections": 0, "summary_stats": 0, "matched": 0, "missing": 0, "unit_mismatches": 0, "body_numbers": 139, "law": "summary_section_missing"},
      {"doc": "case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.md", "short": "CS 26 Multimodal Fleet", "rc": 0, "summary_sections": 1, "summary_stats": 25, "matched": 25, "missing": 0, "unit_mismatches": 0, "body_numbers": 36, "law": "PASS"},
      {"doc": "case-study-27-jepa-world-model-latent-prediction-eval.md", "short": "CS 27 JEPA Latent Eval", "rc": 1, "summary_sections": 1, "summary_stats": 60, "matched": 48, "missing": 12, "unit_mismatches": 0, "body_numbers": 280, "law": "stat_not_in_body"},
      {"doc": "case-study-28-test-time-compute-verifier-eval.md", "short": "CS 28 TTC Verifier", "rc": 1, "summary_sections": 1, "summary_stats": 51, "matched": 47, "missing": 4, "unit_mismatches": 0, "body_numbers": 148, "law": "stat_not_in_body"},
      {"doc": "case-study-29-jepa-vs-llm-eval-translation-matrix.md", "short": "CS 29 JEPA vs LLM", "rc": 0, "summary_sections": 2, "summary_stats": 18, "matched": 18, "missing": 0, "unit_mismatches": 0, "body_numbers": 56, "law": "PASS"},
      {"doc": "case-study-30-coding-rl-verifiable-rewards-eval.md", "short": "CS 30 Coding RL", "rc": 0, "summary_sections": 1, "summary_stats": 35, "matched": 35, "missing": 0, "unit_mismatches": 0, "body_numbers": 167, "law": "PASS"},
      {"doc": "case-study-31-live-3toad-moe-kv-slo.md", "short": "CS 31 3Toad MoE SLO", "rc": 1, "summary_sections": 0, "summary_stats": 0, "matched": 0, "missing": 0, "unit_mismatches": 0, "body_numbers": 199, "law": "summary_section_missing"},
      {"doc": "case-study-32-otel-genai-trace-silent-zombie.md", "short": "CS 32 OTel Zombie", "rc": 1, "summary_sections": 0, "summary_stats": 0, "matched": 0, "missing": 0, "unit_mismatches": 0, "body_numbers": 83, "law": "summary_section_missing"},
      {"doc": "case-study-33-guardrail-injection-precision-recall.md", "short": "CS 33 Injection ROC/PR", "rc": 1, "summary_sections": 1, "summary_stats": 25, "matched": 22, "missing": 2, "unit_mismatches": 1, "body_numbers": 42, "law": "stat_not_in_body+unit"},
      {"doc": "case-study-34-citation-entailment-pareto.md", "short": "CS 34 Citation Pareto", "rc": 1, "summary_sections": 1, "summary_stats": 26, "matched": 24, "missing": 1, "unit_mismatches": 1, "body_numbers": 84, "law": "stat_not_in_body+unit"},
      {"doc": "case-study-35-adversarial-guardrail-rag-eval.md", "short": "CS 35 Guardrail RAG", "rc": 0, "summary_sections": 1, "summary_stats": 22, "matched": 22, "missing": 0, "unit_mismatches": 0, "body_numbers": 55, "law": "PASS"},
      {"doc": "case-study-36-test-time-compute-memory-eval.md", "short": "CS 36 TTC Memory", "rc": 1, "summary_sections": 1, "summary_stats": 68, "matched": 53, "missing": 13, "unit_mismatches": 2, "body_numbers": 165, "law": "stat_not_in_body+unit"}
    ]
  },
  "asset_budget_meta": {
    "site_asset_totals": {
      "html_count": 135,
      "html_bytes": 5052995,
      "css_count": 71,
      "css_bytes": 1218519,
      "js_count": 132,
      "js_bytes": 6753077,
      "svg_count": 16,
      "svg_bytes": 813626,
      "og_png_count": 62,
      "og_png_bytes": 5987118
    },
    "top_assets": [
      {"asset": "seo-route-budget-observatory-data.js", "kind": "js", "bytes": 348889, "provenance": "Live site/ stat"},
      {"asset": "media/social/og/oss-tools-status.png", "kind": "png", "bytes": 334951, "provenance": "Live site/ stat"},
      {"asset": "media/social/og/oss-tools-hub.png", "kind": "png", "bytes": 332455, "provenance": "Live site/ stat"},
      {"asset": "media/social/og/mcp-firewall-scan-walkthrough.png", "kind": "png", "bytes": 330266, "provenance": "Live site/ stat"},
      {"asset": "media/social/og/oss-tools-rag-attack-matrix.png", "kind": "png", "bytes": 323630, "provenance": "Live site/ stat"},
      {"asset": "ot-span-sim-data.js", "kind": "js", "bytes": 303564, "provenance": "Live site/ stat"},
      {"asset": "jsonld-social-schema-lab-data.js", "kind": "js", "bytes": 280036, "provenance": "Live site/ stat"},
      {"asset": "index.html", "kind": "html", "bytes": 267631, "provenance": "Live site/ stat"},
      {"asset": "a11y-landmark-motion-lab-data.js", "kind": "js", "bytes": 217026, "provenance": "Live site/ stat"},
      {"asset": "videos.html", "kind": "html", "bytes": 198371, "provenance": "Live site/ stat"},
      {"asset": "oss-tools-hub.html", "kind": "html", "bytes": 187110, "provenance": "Live site/ stat"},
      {"asset": "media/social/og/rag-grounding-lab.png", "kind": "png", "bytes": 176231, "provenance": "Live site/ stat"}
    ],
    "meta_census": {
      "files_scanned": 135,
      "clean_pages": 19,
      "pages_with_violations": 116,
      "total_violations": 120,
      "twitter_pages_scanned": 135,
      "twitter_errors": 0,
      "twitter_fallback_advisories": 33,
      "buckets": [
        {"kind": "Clean M1-M4 pages (50..165c desc)", "count": 19, "tone": "ok", "note": "Pass canonical host, description 50..165c, og:title & twitter:card"},
        {"kind": "description_too_long (> 165c)", "count": 114, "tone": "am", "note": "Legacy pages with verbose meta descriptions > --max-desc 165"},
        {"kind": "description_too_short (< 50c)", "count": 1, "tone": "pu", "note": "kappa-calculator.html (22 chars < 50-char M2 floor)"},
        {"kind": "Missing tags on scratch page.html", "count": 5, "tone": "rd", "note": "canonical, description, og:title, og:description, twitter:card (unmodified scratch file)"}
      ]
    },
    "case_study_sections": {
      "pages_checked": 6,
      "rules_enforced": 18,
      "violations": 0,
      "pages": [
        {"page": "qwen4-3toad-mtp-cache-agent914.html", "bytes": 93110, "headings": 13, "landmarks": 11, "violations": 0, "status": "PASS"},
        {"page": "rdna4-moe-speculative-inference-failover.html", "bytes": 81199, "headings": 14, "landmarks": 13, "violations": 0, "status": "PASS"},
        {"page": "realtime-multimodal-agent-chat-and-fleet-orchestration.html", "bytes": 57185, "headings": 11, "landmarks": 11, "violations": 0, "status": "PASS"},
        {"page": "streaming-voice-vision-taint-a11y-verification.html", "bytes": 98146, "headings": 14, "landmarks": 13, "violations": 0, "status": "PASS"},
        {"page": "unified-kv-vulkan-inference-recovery.html", "bytes": 78532, "headings": 13, "landmarks": 12, "violations": 0, "status": "PASS"},
        {"page": "zero-flicker-viseme-motion-graph-avatar.html", "bytes": 93084, "headings": 15, "landmarks": 13, "violations": 0, "status": "PASS"}
      ]
    }
  },
  "reading_faq_changelog": {
    "reading_time_census": {
      "docs_scanned": 13,
      "default_wpm": 230,
      "findings": 0,
      "advisories": 0,
      "min_minutes": 5,
      "max_minutes": 14
    },
    "reading_docs": [
      {"doc": "case-study-24-fishstream-ttfa-wcag.md", "short": "CS 24 FishStream TTFA", "prose_words": 1618, "code_words": 98, "code_blocks": 1, "images": 0, "image_seconds": 0, "headings": 9, "minutes_230": 7},
      {"doc": "case-study-25-qwen4-3toad-mtp-cache-agent914.md", "short": "CS 25 Qwen4 3Toad MTP", "prose_words": 2758, "code_words": 0, "code_blocks": 0, "images": 0, "image_seconds": 0, "headings": 21, "minutes_230": 11},
      {"doc": "case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.md", "short": "CS 26 Multimodal Fleet", "prose_words": 1270, "code_words": 0, "code_blocks": 0, "images": 0, "image_seconds": 0, "headings": 8, "minutes_230": 5},
      {"doc": "case-study-27-jepa-world-model-latent-prediction-eval.md", "short": "CS 27 JEPA Latent Eval", "prose_words": 2813, "code_words": 16, "code_blocks": 1, "images": 2, "image_seconds": 23, "headings": 13, "minutes_230": 12},
      {"doc": "case-study-28-test-time-compute-verifier-eval.md", "short": "CS 28 TTC Verifier", "prose_words": 2613, "code_words": 17, "code_blocks": 1, "images": 2, "image_seconds": 23, "headings": 13, "minutes_230": 11},
      {"doc": "case-study-29-jepa-vs-llm-eval-translation-matrix.md", "short": "CS 29 JEPA vs LLM", "prose_words": 1546, "code_words": 32, "code_blocks": 1, "images": 0, "image_seconds": 0, "headings": 9, "minutes_230": 6},
      {"doc": "case-study-30-coding-rl-verifiable-rewards-eval.md", "short": "CS 30 Coding RL", "prose_words": 3319, "code_words": 20, "code_blocks": 1, "images": 2, "image_seconds": 23, "headings": 13, "minutes_230": 14},
      {"doc": "case-study-31-live-3toad-moe-kv-slo.md", "short": "CS 31 3Toad MoE SLO", "prose_words": 2101, "code_words": 47, "code_blocks": 1, "images": 4, "image_seconds": 42, "headings": 13, "minutes_230": 10},
      {"doc": "case-study-32-otel-genai-trace-silent-zombie.md", "short": "CS 32 OTel Zombie", "prose_words": 1838, "code_words": 48, "code_blocks": 1, "images": 4, "image_seconds": 42, "headings": 12, "minutes_230": 8},
      {"doc": "case-study-33-guardrail-injection-precision-recall.md", "short": "CS 33 Injection ROC/PR", "prose_words": 1418, "code_words": 25, "code_blocks": 1, "images": 1, "image_seconds": 12, "headings": 12, "minutes_230": 6},
      {"doc": "case-study-34-citation-entailment-pareto.md", "short": "CS 34 Citation Pareto", "prose_words": 1782, "code_words": 38, "code_blocks": 1, "images": 1, "image_seconds": 12, "headings": 12, "minutes_230": 8},
      {"doc": "case-study-35-adversarial-guardrail-rag-eval.md", "short": "CS 35 Guardrail RAG", "prose_words": 1468, "code_words": 14, "code_blocks": 1, "images": 1, "image_seconds": 12, "headings": 12, "minutes_230": 6},
      {"doc": "case-study-36-test-time-compute-memory-eval.md", "short": "CS 36 TTC Memory", "prose_words": 1879, "code_words": 14, "code_blocks": 1, "images": 3, "image_seconds": 33, "headings": 13, "minutes_230": 8}
    ],
    "outline_pages": [
      {"page": "index.html", "headings": 125, "landmarks": 109, "findings": 0, "provenance": "Live W335 outline"},
      {"page": "playground.html", "headings": 79, "landmarks": 45, "findings": 0, "provenance": "Live W335 outline"},
      {"page": "videos.html", "headings": 52, "landmarks": 55, "findings": 0, "provenance": "Live W335 outline"},
      {"page": "svg-table-lang-form-details-canonical-lab.html", "headings": 18, "landmarks": 5, "findings": 0, "provenance": "Live W335 outline"},
      {"page": "benchmark-promptdiff-telemetry-lab.html", "headings": 18, "landmarks": 5, "findings": 0, "provenance": "Live W335 outline"},
      {"page": "case-studies/rdna4-moe-speculative-inference-failover.html", "headings": 14, "landmarks": 13, "findings": 0, "provenance": "Live W335 outline"},
      {"page": "case-studies/unified-kv-vulkan-inference-recovery.html", "headings": 13, "landmarks": 12, "findings": 0, "provenance": "Live W335 outline"},
      {"page": "architecture.html", "headings": 13, "landmarks": 4, "findings": 0, "provenance": "Live W335 outline"}
    ],
    "faq_callout_samples": [
      {"kind": "FAQ Block", "schema": "faq-blocks-html/v1", "title": "Why native <details>/<summary> for FAQs?", "metric": "0 JS / 0 CDN", "detail": "Native disclosure gives keyboard Enter/Space toggle and screen-reader state without runtime scripts; empty lists exit rc=2 (W315).", "provenance": "Synthetic faq-blocks-html/v1"},
      {"kind": "FAQ Block", "schema": "faq-blocks-html/v1", "title": "Why floor rounding in estimate_reading_time.py?", "metric": "W2 Law (floor)", "detail": "Ceiling makes 0-min badges unreachable; floor exposes sub-minute stubs via W2 and adds Medium's 12s..3s image curve.", "provenance": "Synthetic faq-blocks-html/v1"},
      {"kind": "Callout Card", "schema": "callout-cards-html/v1", "title": "Unified-KV Slot Expansion", "metric": "196k tok (+700% up)", "detail": "Responsive auto-fit dark-theme metric strip (#101418 / #161b22) with explicit directional arrow text.", "provenance": "Synthetic callout-cards-html/v1"},
      {"kind": "Callout Card", "schema": "callout-cards-html/v1", "title": "Case-Study Mandatory Sections", "metric": "6/6 PASS (0 flat)", "detail": "All 6 committed site/case-studies HTML pages pass all 18 evidence-section laws in check_case_study_sections.py.", "provenance": "Synthetic callout-cards-html/v1"}
    ],
    "changelog_releases": [
      {"version": "1.109.0", "date": "2026-12-25", "month": "2026-12", "kind": "feature", "section": "Added", "changes": 18, "title": "PF-52 Exec Brief, Grant-Evidence & Asset-Budget Studio (W109-2)", "provenance": "Synthetic release-changelog/v1"},
      {"version": "1.107.0", "date": "2026-12-25", "month": "2026-12", "kind": "feature", "section": "Added", "changes": 10, "title": "PF-51 Semantic HTML, Form Autocomplete & JSON-LD A11y Lab", "provenance": "Synthetic release-changelog/v1"},
      {"version": "1.105.0", "date": "2026-12-25", "month": "2026-12", "kind": "study", "section": "Changed", "changes": 14, "title": "PF-50 Benchmark, Prompt-Diff & Telemetry Lab with 14-law print CV", "provenance": "Synthetic release-changelog/v1"},
      {"version": "1.102.0", "date": "2026-12-22", "month": "2026-12", "kind": "infra", "section": "Fixed", "changes": 6, "title": "W102 Keep-a-Changelog semantic HTML renderer & WCAG 2.5.3 <time> hygiene", "provenance": "Synthetic release-changelog/v1"}
    ]
  }
};
