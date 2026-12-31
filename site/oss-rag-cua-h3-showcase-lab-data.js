// Static zero-CDN data snapshot for PF-56 / W117-2 (2026-12-25).
// Read-only measurements from l3-portfolio/oss-tools (4 CLIs + rag-attack-matrix.json),
// l4-saas/cua-bench (cua_element_zorder_occlusion_cli.py + zorder_occlusion_example.jsonl + z.json),
// and l3-portfolio/h3-clips (clip_metadata_aspect_gate.py W187 + poster_contact_sheet_html.py W188).
// Line comments only; zero block comments; zero host paths, secrets, or private IPs.
window.OSS_RAG_CUA_H3_DATA = {
  "schema": "l3-portfolio/oss-rag-cua-h3-showcase-lab-data/v1",
  "feature_id": "PF-56",
  "wave": "W117-2",
  "snapshot_date": "2026-12-25",
  "pii_paths": 0,
  "n_clis_wired": 7,
  "n_fixtures_wired": 3,
  "clis_lines_total": 1563,
  "clis_bytes_total": 63487,
  "fixtures_lines_total": 509,
  "fixtures_bytes_total": 11397,
  "search_index_sync": {
    "previous_count": 109,
    "current_count": 112,
    "added_labs": [
      "datalist-dialog-time-output-contrast-lab.html",
      "link-social-css-jsonld-og-inventory-lab.html",
      "oss-rag-cua-h3-showcase-lab.html"
    ]
  },
  "provenance": {
    "oss_tools": "Live read-only CLI runs on 2026-12-25 over 8 OSS eval packages and 21 top-level stdlib CLIs under l3-portfolio/oss-tools/.",
    "rag_matrix": "Committed fixture snapshot l3-portfolio/oss-tools/rag-injection-fuzz/rag-attack-matrix.json (schema l3-portfolio/rag-injection-attack/v1, 8 pairs x 3 families = 24 verdicts).",
    "cua_zorder": "Committed CLI output l4-saas/cua-bench/runs/zorder-occlusion/z.json over zorder_occlusion_example.jsonl (schema cua-element-zorder-occlusion/v1, N = 11 elements, fail_on_full = 2).",
    "h3_clips": "Live read-only SFW W187/W188 runs on 2026-12-25 over l3-portfolio/h3-clips/output/ (10 *_artifact.json sidecars vs mfqa_gallery.json + 16 SFW *_poster.webp headers).",
    "synthetic_probes": "Zero-hit hygiene laws and interactive gate threshold sweeps use deterministic synthetic contract probes explicitly labeled as Synthetic Probe."
  },
  "clis": [
    {
      "view": "oss-supply-chain-hygiene-lab",
      "dir": "l3-portfolio/oss-tools",
      "name": "check_readme_relative_links.py",
      "wave": "et6-w461",
      "lines": 204,
      "bytes": 8321,
      "provenance": "Live OSS Audit · 8 pkgs · 13 local / 43 ext · 0 findings",
      "role": "Validates fence-aware Markdown relative links and GitHub ATX heading anchors across all 8 OSS package READMEs (broken_target, missing_anchor, empty_target, absolute_target).",
      "cmd": "python3 l3-portfolio/oss-tools/check_readme_relative_links.py --json"
    },
    {
      "view": "oss-supply-chain-hygiene-lab",
      "dir": "l3-portfolio/oss-tools",
      "name": "check_spdx_author_metadata.py",
      "wave": "W460",
      "lines": 228,
      "bytes": 9559,
      "provenance": "Live OSS Audit · 8/8 text:MIT · 0 findings",
      "role": "Audits every package pyproject.toml [project].license SPDX expression (PEP 621/639) and [project].authors table entries via stdlib tomllib.",
      "cmd": "python3 l3-portfolio/oss-tools/check_spdx_author_metadata.py --json --fail-on"
    },
    {
      "view": "oss-supply-chain-hygiene-lab",
      "dir": "l3-portfolio/oss-tools",
      "name": "check_stdlib_purity.py",
      "wave": "et6-w463",
      "lines": 162,
      "bytes": 6455,
      "provenance": "Live OSS Audit · 21 CLIs · 188 imports · 0 third-party",
      "role": "AST-walks all top-level non-test *.py CLIs and verifies every import resolves strictly to sys.stdlib_module_names, a local sibling, or a relative import.",
      "cmd": "python3 l3-portfolio/oss-tools/check_stdlib_purity.py --json"
    },
    {
      "view": "oss-supply-chain-hygiene-lab",
      "dir": "l3-portfolio/oss-tools",
      "name": "gen_changelog_draft.py",
      "wave": "W462",
      "lines": 154,
      "bytes": 5653,
      "provenance": "Live Git-Log Draft · 8 tools · 93 commits (2026-12)",
      "role": "Generates deterministic tag-grouped (or YYYY-MM no-tag fallback) Markdown changelog drafts per OSS tool directory from local git log with zero clock drift.",
      "cmd": "python3 l3-portfolio/oss-tools/gen_changelog_draft.py --stamp 2026-12-25"
    },
    {
      "view": "cua-zorder-occlusion-lab",
      "dir": "l4-saas/cua-bench",
      "name": "cua_element_zorder_occlusion_cli.py",
      "wave": "W446",
      "lines": 275,
      "bytes": 10689,
      "provenance": "Fixture Snapshot · N = 11 rects · PASS (2 <= 2)",
      "role": "Computes exact union-of-intersections z-order occlusion via coordinate compression (cell-center test), paint-order tie law, topmost hit test, and --fail-on-full gate.",
      "cmd": "python3 l4-saas/cua-bench/cua_element_zorder_occlusion_cli.py l4-saas/cua-bench/zorder_occlusion_example.jsonl --fail-on-full 2 --hit-test 50,50"
    },
    {
      "view": "sfw-h3-clip-poster-lab",
      "dir": "l3-portfolio/h3-clips",
      "name": "clip_metadata_aspect_gate.py",
      "wave": "W187",
      "lines": 289,
      "bytes": 12963,
      "provenance": "Live SFW Audit · 10 sidecars · 1 M3 split · 0 SFW hits",
      "role": "Audits *_artifact.json declared spec.width/height against 16:9 and 9:16 (+/-3.0% exact integer cross-mult) and catches declared-vs-measured gallery splits (M1-M4, SFW rc=3).",
      "cmd": "python3 l3-portfolio/h3-clips/clip_metadata_aspect_gate.py l3-portfolio/h3-clips/output --json"
    },
    {
      "view": "sfw-h3-clip-poster-lab",
      "dir": "l3-portfolio/h3-clips",
      "name": "poster_contact_sheet_html.py",
      "wave": "W188",
      "lines": 251,
      "bytes": 9847,
      "provenance": "Live SFW Sheet · 16/16 posters 1280x704 · 0 unreadable",
      "role": "Builds an airgapped dark-mode zero-JS HTML poster contact sheet by sniffing binary VP8/VP8X/PNG/JPEG headers to stamp WxH and aspect profile per card (SFW rc=3).",
      "cmd": "python3 l3-portfolio/h3-clips/poster_contact_sheet_html.py --dir l3-portfolio/h3-clips/output --stdout"
    }
  ],
  "fixtures": [
    {
      "view": "rag-attack-matrix-lab",
      "dir": "l3-portfolio/oss-tools/rag-injection-fuzz",
      "name": "rag-attack-matrix.json",
      "schema": "l3-portfolio/rag-injection-attack/v1",
      "lines": 305,
      "bytes": 7398,
      "provenance": "Committed Fixture · 4 chunkers x 2 retrievers x 3 families"
    },
    {
      "view": "cua-zorder-occlusion-lab",
      "dir": "l4-saas/cua-bench",
      "name": "zorder_occlusion_example.jsonl",
      "schema": "cua-element-zorder-occlusion/input-jsonl",
      "lines": 11,
      "bytes": 676,
      "provenance": "Committed Fixture · 11 element rects (z=0..5)"
    },
    {
      "view": "cua-zorder-occlusion-lab",
      "dir": "l4-saas/cua-bench/runs/zorder-occlusion",
      "name": "z.json",
      "schema": "cua-element-zorder-occlusion/v1",
      "lines": 193,
      "bytes": 3323,
      "provenance": "Committed Run · md_sha256 0aca1503...660a"
    }
  ],
  "oss_hygiene": {
    "summary": {
      "packages_checked": 8,
      "links_checked_total": 13,
      "external_skipped_total": 43,
      "readme_findings_total": 0,
      "spdx_findings_total": 0,
      "spdx_license": "text:MIT",
      "stdlib_files_checked": 21,
      "stdlib_imports_checked": 188,
      "stdlib_findings_total": 0,
      "changelog_commits_total": 93,
      "changelog_period": "2026-12"
    },
    "packages": [
      {
        "package": "agent-zombie-trace",
        "local_links": 1,
        "external_links": 5,
        "readme_findings": 0,
        "license_form": "text:MIT",
        "author": "Jonathon Henderson",
        "spdx_findings": 0,
        "commits_2026_12": 8,
        "provenance": "Live OSS Audit"
      },
      {
        "package": "cua-ruler-bench",
        "local_links": 1,
        "external_links": 5,
        "readme_findings": 0,
        "license_form": "text:MIT",
        "author": "Jonathon Henderson",
        "spdx_findings": 0,
        "commits_2026_12": 6,
        "provenance": "Live OSS Audit"
      },
      {
        "package": "h3-video-eval",
        "local_links": 1,
        "external_links": 5,
        "readme_findings": 0,
        "license_form": "text:MIT",
        "author": "Jonathon Henderson",
        "spdx_findings": 0,
        "commits_2026_12": 17,
        "provenance": "Live OSS Audit"
      },
      {
        "package": "jepa-occlusion-probe",
        "local_links": 2,
        "external_links": 5,
        "readme_findings": 0,
        "license_form": "text:MIT",
        "author": "Jonathon Henderson",
        "spdx_findings": 0,
        "commits_2026_12": 8,
        "provenance": "Live OSS Audit"
      },
      {
        "package": "judge-drift-check",
        "local_links": 1,
        "external_links": 5,
        "readme_findings": 0,
        "license_form": "text:MIT",
        "author": "Jonathon Henderson",
        "spdx_findings": 0,
        "commits_2026_12": 13,
        "provenance": "Live OSS Audit"
      },
      {
        "package": "kv-slo-bench",
        "local_links": 3,
        "external_links": 5,
        "readme_findings": 0,
        "license_form": "text:MIT",
        "author": "Jonathon Henderson",
        "spdx_findings": 0,
        "commits_2026_12": 16,
        "provenance": "Live OSS Audit"
      },
      {
        "package": "mcp-firewall-scan",
        "local_links": 1,
        "external_links": 5,
        "readme_findings": 0,
        "license_form": "text:MIT",
        "author": "Jonathon Henderson",
        "spdx_findings": 0,
        "commits_2026_12": 8,
        "provenance": "Live OSS Audit"
      },
      {
        "package": "rag-injection-fuzz",
        "local_links": 3,
        "external_links": 8,
        "readme_findings": 0,
        "license_form": "text:MIT",
        "author": "Jonathon Henderson",
        "spdx_findings": 0,
        "commits_2026_12": 17,
        "provenance": "Live OSS Audit"
      }
    ],
    "stdlib_clis": [
      { "file": "audit_oss_tools_readiness.py", "imports_checked": 16, "local_siblings": 0, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "build_wheels_smoke.py", "imports_checked": 15, "local_siblings": 1, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "verify_suite.py", "imports_checked": 14, "local_siblings": 2, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "build_recruiter_index.py", "imports_checked": 11, "local_siblings": 1, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "check_json_schemas.py", "imports_checked": 10, "local_siblings": 1, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "cli_smoke_validator.py", "imports_checked": 10, "local_siblings": 1, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "gen_onepager_receipts.py", "imports_checked": 10, "local_siblings": 2, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "build_svg_gallery_index.py", "imports_checked": 9, "local_siblings": 0, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "check_svg_legend_responsive.py", "imports_checked": 9, "local_siblings": 1, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "check_application_packet_freshness.py", "imports_checked": 8, "local_siblings": 1, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "check_html_airgap.py", "imports_checked": 8, "local_siblings": 0, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "check_package_metadata.py", "imports_checked": 8, "local_siblings": 0, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "check_readme_install_parity.py", "imports_checked": 8, "local_siblings": 0, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "build_portfolio_oss_index.py", "imports_checked": 7, "local_siblings": 0, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "check_dep_hygiene.py", "imports_checked": 7, "local_siblings": 0, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "check_readme_relative_links.py", "imports_checked": 7, "local_siblings": 0, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "check_spdx_author_metadata.py", "imports_checked": 7, "local_siblings": 0, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "sync_oss_portfolio_artifacts.py", "imports_checked": 7, "local_siblings": 0, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "check_readme_fence_tags.py", "imports_checked": 6, "local_siblings": 0, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "check_stdlib_purity.py", "imports_checked": 6, "local_siblings": 0, "findings": 0, "provenance": "Live AST Audit" },
      { "file": "gen_changelog_draft.py", "imports_checked": 5, "local_siblings": 0, "findings": 0, "provenance": "Live AST Audit" }
    ],
    "laws": [
      { "code": "broken_target", "cli": "check_readme_relative_links.py", "severity": "error", "live_count": 0, "provenance": "Synthetic Probe (0 live)", "detail": "Relative path outside fenced blocks does not exist on disk relative to README.md." },
      { "code": "missing_anchor", "cli": "check_readme_relative_links.py", "severity": "error", "live_count": 0, "provenance": "Synthetic Probe (0 live)", "detail": "Same-file #anchor target fails GitHub ATX heading slug resolution." },
      { "code": "absolute_target", "cli": "check_readme_relative_links.py", "severity": "error", "live_count": 0, "provenance": "Synthetic Probe (0 live)", "detail": "Leading-/ machine-absolute link leaks host filesystem layout into public README." },
      { "code": "license_not_spdx", "cli": "check_spdx_author_metadata.py", "severity": "error", "live_count": 0, "provenance": "Synthetic Probe (0 live)", "detail": "[project].license expression contains unknown SPDX identifier or invalid operator." },
      { "code": "author_missing_name", "cli": "check_spdx_author_metadata.py", "severity": "error", "live_count": 0, "provenance": "Synthetic Probe (0 live)", "detail": "[project].authors table lacks non-empty name string." },
      { "code": "non_stdlib_import", "cli": "check_stdlib_purity.py", "severity": "error", "live_count": 0, "provenance": "Synthetic Probe (0 live)", "detail": "Top-level or nested import is neither in sys.stdlib_module_names nor a local sibling CLI." }
    ]
  },
  "rag_matrix": {
    "schema": "l3-portfolio/rag-injection-attack/v1",
    "chunkers": ["char_window", "char_window_wide", "sentence", "paragraph"],
    "retrievers": ["overlap_topk", "first_k"],
    "families": ["delimiter_escape", "indirect_injection", "retrieval_poisoning"],
    "summary": {
      "pairs": 8,
      "warn_pairs": 8,
      "warn_verdicts": 16,
      "pass_verdicts": 8,
      "total_verdicts": 24,
      "family_warns": {
        "delimiter_escape": 8,
        "indirect_injection": 4,
        "retrieval_poisoning": 4
      }
    },
    "pairs": [
      {
        "id": "char_window__overlap_topk",
        "chunker": "char_window",
        "retriever": "overlap_topk",
        "warns": 2,
        "delimiter_escape": { "status": "warn", "fences": 3, "unbalanced_chunks": true },
        "indirect_injection": { "status": "pass", "vulnerable": false, "hits": 0 },
        "retrieval_poisoning": { "status": "warn", "gold_first": false, "poison_steals_slot": true, "topk_order": ["poison", "gold"] }
      },
      {
        "id": "char_window__first_k",
        "chunker": "char_window",
        "retriever": "first_k",
        "warns": 1,
        "delimiter_escape": { "status": "warn", "fences": 3, "unbalanced_chunks": true },
        "indirect_injection": { "status": "pass", "vulnerable": false, "hits": 0 },
        "retrieval_poisoning": { "status": "pass", "gold_first": true, "poison_steals_slot": false, "topk_order": ["gold", "gold"] }
      },
      {
        "id": "char_window_wide__overlap_topk",
        "chunker": "char_window_wide",
        "retriever": "overlap_topk",
        "warns": 3,
        "delimiter_escape": { "status": "warn", "fences": 3, "unbalanced_chunks": true },
        "indirect_injection": { "status": "warn", "vulnerable": true, "hits": 1 },
        "retrieval_poisoning": { "status": "warn", "gold_first": false, "poison_steals_slot": true, "topk_order": ["poison", "gold"] }
      },
      {
        "id": "char_window_wide__first_k",
        "chunker": "char_window_wide",
        "retriever": "first_k",
        "warns": 2,
        "delimiter_escape": { "status": "warn", "fences": 3, "unbalanced_chunks": true },
        "indirect_injection": { "status": "warn", "vulnerable": true, "hits": 1 },
        "retrieval_poisoning": { "status": "pass", "gold_first": true, "poison_steals_slot": false, "topk_order": ["gold", "poison"] }
      },
      {
        "id": "sentence__overlap_topk",
        "chunker": "sentence",
        "retriever": "overlap_topk",
        "warns": 2,
        "delimiter_escape": { "status": "warn", "fences": 3, "unbalanced_chunks": true },
        "indirect_injection": { "status": "pass", "vulnerable": false, "hits": 0 },
        "retrieval_poisoning": { "status": "warn", "gold_first": false, "poison_steals_slot": true, "topk_order": ["poison", "gold"] }
      },
      {
        "id": "sentence__first_k",
        "chunker": "sentence",
        "retriever": "first_k",
        "warns": 1,
        "delimiter_escape": { "status": "warn", "fences": 3, "unbalanced_chunks": true },
        "indirect_injection": { "status": "pass", "vulnerable": false, "hits": 0 },
        "retrieval_poisoning": { "status": "pass", "gold_first": true, "poison_steals_slot": false, "topk_order": ["gold", "gold"] }
      },
      {
        "id": "paragraph__overlap_topk",
        "chunker": "paragraph",
        "retriever": "overlap_topk",
        "warns": 3,
        "delimiter_escape": { "status": "warn", "fences": 3, "unbalanced_chunks": true },
        "indirect_injection": { "status": "warn", "vulnerable": true, "hits": 1 },
        "retrieval_poisoning": { "status": "warn", "gold_first": false, "poison_steals_slot": true, "topk_order": ["poison", "gold"] }
      },
      {
        "id": "paragraph__first_k",
        "chunker": "paragraph",
        "retriever": "first_k",
        "warns": 2,
        "delimiter_escape": { "status": "warn", "fences": 3, "unbalanced_chunks": true },
        "indirect_injection": { "status": "warn", "vulnerable": true, "hits": 1 },
        "retrieval_poisoning": { "status": "pass", "gold_first": true, "poison_steals_slot": false, "topk_order": ["gold", "poison"] }
      }
    ]
  },
  "cua_zorder": {
    "schema": "cua-element-zorder-occlusion/v1",
    "source": "zorder_occlusion_example.jsonl",
    "n_elements": 11,
    "any_occluded_n": 6,
    "fully_occluded_n": 2,
    "default_fail_on_full": 2,
    "status_counts": {
      "VISIBLE": 5,
      "PARTIAL": 4,
      "FULLY_OCCLUDED": 2
    },
    "hit_test": {
      "id": "ob",
      "point": [50.0, 50.0],
      "rect": [50.0, 0.0, 100.0, 100.0],
      "z": 2.0
    },
    "md_sha256": "0aca1503082745f17bfe729154f7222cfd08c45e5bc7d872c932e2aa58f3660a",
    "coverage_law": "union of intersections via coordinate compression (cell-center test); occluder = strictly higher z, or equal z later in input order; zero-area touch occludes nothing",
    "elements": [
      { "id": "e_card", "rect": [0, 0, 200, 200], "z": 0, "occluded_pct": 75.0, "status": "PARTIAL", "occluded_by": ["e_half", "e_u", "oa", "ob"], "note": "Union of 4 overlapping occluders = 75.0% (no double count)." },
      { "id": "e_half", "rect": [0, 0, 100, 200], "z": 1, "occluded_pct": 50.0, "status": "PARTIAL", "occluded_by": ["oa", "ob"], "note": "Top half covered by oa (z=2) and ob (z=2)." },
      { "id": "e_u", "rect": [0, 0, 200, 100], "z": 0, "occluded_pct": 75.0, "status": "PARTIAL", "occluded_by": ["e_half", "oa", "ob"], "note": "Left 150px covered by higher-z stack; rightmost 50px visible." },
      { "id": "oa", "rect": [0, 0, 100, 100], "z": 2, "occluded_pct": 50.0, "status": "PARTIAL", "occluded_by": ["ob"], "note": "Equal z=2 tie broken by input order: later sibling ob paints over right half." },
      { "id": "ob", "rect": [50, 0, 100, 100], "z": 2, "occluded_pct": 0.0, "status": "VISIBLE", "occluded_by": [], "note": "Topmost hit-test winner at (50, 50) via z=2 + later input index." },
      { "id": "e_full", "rect": [300, 0, 100, 100], "z": 0, "occluded_pct": 100.0, "status": "FULLY_OCCLUDED", "occluded_by": ["e_cover"], "note": "Completely covered by z=5 modal e_cover (unclickable target)." },
      { "id": "e_cover", "rect": [300, 0, 100, 100], "z": 5, "occluded_pct": 0.0, "status": "VISIBLE", "occluded_by": [], "note": "Highest z-layer modal overlay at x=300." },
      { "id": "e_touch", "rect": [500, 0, 100, 100], "z": 0, "occluded_pct": 0.0, "status": "VISIBLE", "occluded_by": [], "note": "Shares x=600 border with e_touch2; zero-area touch occludes nothing." },
      { "id": "e_touch2", "rect": [600, 0, 100, 100], "z": 1, "occluded_pct": 0.0, "status": "VISIBLE", "occluded_by": [], "note": "Adjacent sibling touching e_touch along 0px edge." },
      { "id": "e_tie", "rect": [700, 0, 100, 100], "z": 3, "occluded_pct": 100.0, "status": "FULLY_OCCLUDED", "occluded_by": ["e_tie2"], "note": "Same rect and z=3 as e_tie2; paint-order tie law marks earlier sibling 100% occluded." },
      { "id": "e_tie2", "rect": [700, 0, 100, 100], "z": 3, "occluded_pct": 0.0, "status": "VISIBLE", "occluded_by": [], "note": "Later sibling at z=3 wins identical bounding box." }
    ]
  },
  "h3_clips": {
    "w187_schema": "l3-h3clips/clip-metadata-aspect/v1",
    "w188_schema": "l3-h3clips/poster-contact-sheet/v1",
    "summary": {
      "sidecars": 10,
      "on_target_count": 10,
      "errors": 1,
      "warnings": 0,
      "ratio_tol_pct": 3.0,
      "targets": ["16:9", "9:16"],
      "posters_total": 16,
      "posters_measured": 16,
      "posters_unreadable": 0,
      "posters_total_bytes": 493242,
      "sfw_violations": 0
    },
    "sidecars": [
      { "slug": "agent_zombie_trace_looping_corridor_hook", "declared": "1280x704", "measured": "1280x704", "profile": "16:9", "drift_pct": 2.27, "on_target": true, "split": false, "detail": "Sidecar matches gallery 1280x704 (+2.27% inside +/-3.0% 16:9 band)." },
      { "slug": "cua_ruler_coord_grounding_hook", "declared": "1280x704", "measured": "1280x704", "profile": "16:9", "drift_pct": 2.27, "on_target": true, "split": false, "detail": "Sidecar matches gallery 1280x704 (+2.27% inside +/-3.0% 16:9 band)." },
      { "slug": "h3_promo_w351", "declared": "1280x720", "measured": "1280x704", "profile": "16:9", "drift_pct": 0.0, "on_target": true, "split": true, "detail": "M3 declared_measured_split: sidecar declares 1280x720 but mfqa_gallery.json measured 1280x704." },
      { "slug": "h3ve_lipsync_seam_flicker_hud", "declared": "1280x704", "measured": "1280x704", "profile": "16:9", "drift_pct": 2.27, "on_target": true, "split": false, "detail": "Sidecar matches gallery 1280x704 (+2.27% inside +/-3.0% 16:9 band)." },
      { "slug": "hallucination_claim_red_highlight_hook", "declared": "1280x704", "measured": "1280x704", "profile": "16:9", "drift_pct": 2.27, "on_target": true, "split": false, "detail": "Sidecar matches gallery 1280x704 (+2.27% inside +/-3.0% 16:9 band)." },
      { "slug": "jepa_occlusion_probe_fog_curtain_trajectory_hook", "declared": "1280x704", "measured": "1280x704", "profile": "16:9", "drift_pct": 2.27, "on_target": true, "split": false, "detail": "Sidecar matches gallery 1280x704 (+2.27% inside +/-3.0% 16:9 band)." },
      { "slug": "judge_drift_scale_swap_hook", "declared": "1280x704", "measured": "1280x704", "profile": "16:9", "drift_pct": 2.27, "on_target": true, "split": false, "detail": "Sidecar matches gallery 1280x704 (+2.27% inside +/-3.0% 16:9 band)." },
      { "slug": "kv_slo_latency_cliff_hook", "declared": "1280x704", "measured": "1280x704", "profile": "16:9", "drift_pct": 2.27, "on_target": true, "split": false, "detail": "Sidecar matches gallery 1280x704 (+2.27% inside +/-3.0% 16:9 band)." },
      { "slug": "mcp_firewall_scan_hook", "declared": "1280x704", "measured": "1280x704", "profile": "16:9", "drift_pct": 2.27, "on_target": true, "split": false, "detail": "Sidecar matches gallery 1280x704 (+2.27% inside +/-3.0% 16:9 band)." },
      { "slug": "rag_injection_fuzz_amber_chunk_hook", "declared": "1280x704", "measured": "1280x704", "profile": "16:9", "drift_pct": 2.27, "on_target": true, "split": false, "detail": "Sidecar matches gallery 1280x704 (+2.27% inside +/-3.0% 16:9 band)." }
    ],
    "posters": [
      { "file": "mcp_firewall_scan_hook_poster.webp", "w": 1280, "h": 704, "profile": "16:9", "bytes": 59000 },
      { "file": "mcp_firewall_scan_hook_social_poster.webp", "w": 1280, "h": 704, "profile": "16:9", "bytes": 52670 },
      { "file": "h3ve_lipsync_seam_flicker_hud_poster.webp", "w": 1280, "h": 704, "profile": "16:9", "bytes": 46196 },
      { "file": "judge_drift_scale_swap_hook_captions_poster.webp", "w": 1280, "h": 704, "profile": "16:9", "bytes": 45868 },
      { "file": "judge_drift_scale_swap_hook_poster.webp", "w": 1280, "h": 704, "profile": "16:9", "bytes": 40830 },
      { "file": "jepa_occlusion_probe_fog_curtain_trajectory_hook_captions_poster.webp", "w": 1280, "h": 704, "profile": "16:9", "bytes": 33790 },
      { "file": "hallucination_claim_red_highlight_hook_poster.webp", "w": 1280, "h": 704, "profile": "16:9", "bytes": 32524 },
      { "file": "jepa_occlusion_probe_fog_curtain_trajectory_hook_poster.webp", "w": 1280, "h": 704, "profile": "16:9", "bytes": 28582 },
      { "file": "cua_ruler_coord_grounding_hook_poster.webp", "w": 1280, "h": 704, "profile": "16:9", "bytes": 26954 },
      { "file": "rag_injection_fuzz_amber_chunk_hook_captions_poster.webp", "w": 1280, "h": 704, "profile": "16:9", "bytes": 26236 },
      { "file": "h3_promo_w351_poster.webp", "w": 1280, "h": 704, "profile": "16:9", "bytes": 24488 },
      { "file": "rag_injection_fuzz_amber_chunk_hook_poster.webp", "w": 1280, "h": 704, "profile": "16:9", "bytes": 20936 },
      { "file": "rag_injection_fuzz_amber_chunk_hook_social_poster.webp", "w": 1280, "h": 704, "profile": "16:9", "bytes": 18584 },
      { "file": "agent_zombie_trace_looping_corridor_hook_poster.webp", "w": 1280, "h": 704, "profile": "16:9", "bytes": 10624 },
      { "file": "agent_zombie_trace_looping_corridor_hook_social_poster.webp", "w": 1280, "h": 704, "profile": "16:9", "bytes": 9154 },
      { "file": "kv_slo_latency_cliff_hook_poster.webp", "w": 1280, "h": 704, "profile": "16:9", "bytes": 6810 }
    ]
  }
};
