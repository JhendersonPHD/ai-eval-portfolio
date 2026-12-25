// Static zero-CDN data bundle for site/video-storyboard-pareto-glossary-lab.html (PF-53 / W111-2).
// Reaches 100% baseline coverage across ALL >= 256 tools/ CLIs (live 372), >= 191 scripts/ CLIs (live 195),
// >= 100 l3-portfolio/scripts/ CLIs (live 129), and >= 138 reports/ JSONs (live 138), measured 2026-12-25.
// Live read-only scan metrics come verbatim from tools/video_asset_validator.py (7 pages, 42 assets, 42/42 on disk,
// 24 manifest entries, 0 findings), tools/hook_clip_parity_audit.py (8 hooks, 9 embedded slugs, 17 embed sites,
// 0 findings), scripts/generate_project_overview_videos.py (23 VIDEOS_SPEC specs), site/media/videos/manifest.json
// (24 entries, 21.55 MB MP4 / 910.7 KB WebP), notes/video-storyboards-30s.json (10 flagship storyboards),
// notes/plain-english-glossary.json (9 plain-English AI-eval terms), and scripts/check_og_twitter_meta.py (136 pages, 0 err).
// Authoring & chart schema fixtures (chapter-timestamp-laws/v1, storyboard-html/v1, pipeline-architecture/v1,
// pareto_svg, pass_rate_bars, metric-strip/v1, metric-badges/v1, eval_card_md, impact-tile/v1, one-pager-card/v1,
// reading_progress_component) are explicitly tagged as deterministic synthetic contract samples.
window.VIDEO_STORYBOARD_PARETO_GLOSSARY_DATA = {
  "schema": "l3-portfolio/video-storyboard-pareto-glossary-lab-data/v1",
  "feature_id": "PF-53",
  "wave": "W111-2",
  "measured_date": "2026-12-25",
  "pii_paths": 0,
  "n_tools_wired": 14,
  "n_scripts_wired": 3,
  "n_clis_total": 17,
  "tools_lines": 4074,
  "tools_bytes": 168284,
  "scripts_lines": 2283,
  "scripts_bytes": 123822,
  "combined_lines_total": 6357,
  "combined_bytes_total": 292106,
  "cmd_k_sync": {
    "previous_count": 106,
    "current_count": 109,
    "added_ids": [
      "svg-table-lang-form-details-canonical-lab",
      "exec-brief-grant-evidence-budget-lab",
      "video-storyboard-pareto-glossary-lab"
    ]
  },
  "coverage_baseline": {
    "tools_min_floor": 256,
    "tools_live_count": 372,
    "repo_scripts_min_floor": 191,
    "repo_scripts_live_count": 195,
    "l3_scripts_min_floor": 100,
    "l3_scripts_live_count": 129,
    "reports_json_min_floor": 138,
    "reports_json_live_count": 138
  },
  "provenance": {
    "live_site": "Live disk & site scans measured 2026-12-25: >= 256 tools/ CLIs (live 372, 100% baseline reached), >= 191 scripts/ CLIs (live 195, 100% baseline reached), >= 100 l3-portfolio/scripts/ CLIs (live 129), >= 138 reports/ JSONs (live 138); video_asset_validator.py (7 pages, 42 <video> assets, 42/42 on disk, 40 in manifest, 2 manifest-exempt, 24 manifest entries, 0 broken/unmanifested/stale, rc=0), hook_clip_parity_audit.py (8 hooks in hooks.json, 9 embedded slugs across 17 embed sites, 0 findings, rc=0), generate_project_overview_videos.py (23 VIDEOS_SPEC 30s specs + 1 H3 12.25s hook = 24 manifest entries, 21,547,301B MP4 / 910,728B WebP), notes/video-storyboards-30s.json (10 flagship 30s storyboards CS 21-32), notes/plain-english-glossary.json (9 live plain-English terms), and check_og_twitter_meta.py (136 pages scanned, 0 errors, 33 fallback advisories).",
    "synthetic_samples": "Contract payloads for authoring & chart CLIs (chapter-timestamp-laws/v1 markers, storyboard-html/v1 30s shot beats, pipeline-architecture/v1 5-stage graph, pareto_svg 8-model cost-vs-accuracy frontier, pass_rate_bars 8-suite gate, metric-strip/v1 & metric-badges/v1 WCAG AA strips, eval_card_md, impact-tile/v1, one-pager-card/v1, and reading_progress_component scroll samples) are explicitly labeled as deterministic synthetic contract samples."
  },
  "clis": [
    {
      "name": "video_asset_validator.py",
      "dir": "tools",
      "wave": "W350",
      "view": "video-chapter-validator-lab",
      "lines": 447,
      "bytes": 18957,
      "provenance": "Live scan (7 pages, 42/42 assets on disk, 0 findings)",
      "role": "Scans every <video> poster and <source>/src across index.html and case-studies HTML pages against disk + site/media/videos/manifest.json for zero 404s.",
      "cmd": "python3 tools/video_asset_validator.py --format json"
    },
    {
      "name": "check_chapter_timestamp_laws.py",
      "dir": "tools",
      "wave": "W183",
      "view": "video-chapter-validator-lab",
      "lines": 435,
      "bytes": 19234,
      "provenance": "Schema l3-portfolio/chapter-timestamp-laws/v1",
      "role": "Lints start-only video chapter marker lists for X1 malformed, M1 non-monotonic start, G1 min-gap shortfall (default 10s), B1/B2 bounds, and A1-A4 advisories.",
      "cmd": "python3 tools/check_chapter_timestamp_laws.py --help"
    },
    {
      "name": "generate_project_overview_videos.py",
      "dir": "scripts",
      "wave": "W252",
      "view": "video-chapter-validator-lab",
      "lines": 1516,
      "bytes": 93297,
      "provenance": "Live spec (23 VIDEOS_SPEC specs -> 24 manifest entries)",
      "role": "Defines all 23 30.0s 1280x720 H.264 (+faststart) project-overview video specs and WebP posters under site/media/videos/ with host-allowlist safety gates.",
      "cmd": "python3 scripts/generate_project_overview_videos.py --help"
    },
    {
      "name": "check_og_image_dims.py",
      "dir": "scripts",
      "wave": "W178",
      "view": "video-chapter-validator-lab",
      "lines": 407,
      "bytes": 16918,
      "provenance": "Live binary-header verifier (1200x630 PNG/WebP)",
      "role": "Inspects raw PNG/WebP headers for og:image declarations and verifies 1200x630 hi-res social preview parity without external libraries.",
      "cmd": "python3 scripts/check_og_image_dims.py --page video-storyboard-pareto-glossary-lab.html"
    },
    {
      "name": "check_og_twitter_meta.py",
      "dir": "scripts",
      "wave": "W343",
      "view": "video-chapter-validator-lab",
      "lines": 360,
      "bytes": 13607,
      "provenance": "Live scan (136 pages scanned, 0 errors, 33 advisories)",
      "role": "Verifies Open Graph and Twitter card metadata parity across site HTML pages, enforcing 0 errors and auditing fallback advisories.",
      "cmd": "python3 scripts/check_og_twitter_meta.py --json"
    },
    {
      "name": "storyboard_html.py",
      "dir": "tools",
      "wave": "W279",
      "view": "storyboard-hook-pipeline-lab",
      "lines": 286,
      "bytes": 12223,
      "provenance": "Schema l3-portfolio/storyboard-html/v1 + 10 live storyboards",
      "role": "Compiles monotonic 30s scene-beat and ~150 WPM (2.5 wps) narration-caption JSON into a zero-CDN dark-theme printable storyboard sheet.",
      "cmd": "python3 tools/storyboard_html.py --help"
    },
    {
      "name": "hook_clip_parity_audit.py",
      "dir": "tools",
      "wave": "W230",
      "view": "storyboard-hook-pipeline-lab",
      "lines": 258,
      "bytes": 13088,
      "provenance": "Live scan (8 hooks, 9 embedded slugs, 17 sites, 0 findings)",
      "role": "Enforces H1 registry, H2 disk byte-exactness, and H3 per-page embed hygiene (preload=none + own WebP poster) across site/media/hooks/.",
      "cmd": "python3 tools/hook_clip_parity_audit.py --json"
    },
    {
      "name": "pipeline_architecture_svg.py",
      "dir": "tools",
      "wave": "W274",
      "view": "storyboard-hook-pipeline-lab",
      "lines": 290,
      "bytes": 11330,
      "provenance": "Schema l3-portfolio/pipeline-architecture/v1 (L1-L8 laws)",
      "role": "Renders integer-coordinate dark-theme eval pipeline diagrams (default Ingest -> Eval -> Judge -> Gate -> Report) with n-1 arrows and per-stage <title>.",
      "cmd": "python3 tools/pipeline_architecture_svg.py --help"
    },
    {
      "name": "pareto_svg.py",
      "dir": "tools",
      "wave": "W301",
      "view": "pareto-passrate-badges-lab",
      "lines": 255,
      "bytes": 11352,
      "provenance": "Synthetic Pareto dominance chart (W301)",
      "role": "Computes non-dominated eval-cost ($/Mtok) vs accuracy (%) Pareto frontiers and emits an accessible dark-theme SVG with 5x5 ticks and per-point tooltips.",
      "cmd": "python3 tools/pareto_svg.py --help"
    },
    {
      "name": "pass_rate_bars.py",
      "dir": "tools",
      "wave": "W304",
      "view": "pareto-passrate-badges-lab",
      "lines": 247,
      "bytes": 10336,
      "provenance": "Synthetic pass-rate target-gate bars (W304)",
      "role": "Renders input-ordered horizontal pass-rate bar SVGs with direct percentage labels and an optional dashed --target gate splitting GOOD vs ACCENT suites.",
      "cmd": "python3 tools/pass_rate_bars.py --help"
    },
    {
      "name": "metric_strip_svg.py",
      "dir": "tools",
      "wave": "W271",
      "view": "pareto-passrate-badges-lab",
      "lines": 251,
      "bytes": 8766,
      "provenance": "Schema l3-portfolio/metric-strip/v1",
      "role": "Generates zero-CDN dark-theme headline KPI strips (1..6 tiles, ms- ID namespace) with fail-closed validation and byte-identical SVG output.",
      "cmd": "python3 tools/metric_strip_svg.py --help"
    },
    {
      "name": "metrics_badge_svg.py",
      "dir": "tools",
      "wave": "W269",
      "view": "pareto-passrate-badges-lab",
      "lines": 314,
      "bytes": 13588,
      "provenance": "Schema l3-portfolio/metric-badges/v1 (WCAG AA >= 4.5:1)",
      "role": "Emits 44px-tall crispEdges Obsidian metric badges (ok/accent/warn/neutral) with verified BT.709 WCAG 2.x AA contrast ratios and <title>-only notes.",
      "cmd": "python3 tools/metrics_badge_svg.py --help"
    },
    {
      "name": "eval_card_md.py",
      "dir": "tools",
      "wave": "W302",
      "view": "evalcard-impact-glossary-lab",
      "lines": 190,
      "bytes": 7598,
      "provenance": "Synthetic Model/Eval Card Markdown generator (W302)",
      "role": "Formats benchmark JSON into deterministic Model/Eval Card Markdown (Summary table, dataset hash, [lo, hi] CI pair law, failure modes, reproducibility).",
      "cmd": "python3 tools/eval_card_md.py --help"
    },
    {
      "name": "impact_tile_html.py",
      "dir": "tools",
      "wave": "W280",
      "view": "evalcard-impact-glossary-lab",
      "lines": 353,
      "bytes": 14087,
      "provenance": "Schema l3-portfolio/impact-tile/v1",
      "role": "Emits zero-JS Obsidian before/after metric-delta tiles sorted by total-order id with explicit higher/lower-is-better directionality.",
      "cmd": "python3 tools/impact_tile_html.py --help"
    },
    {
      "name": "one_pager_card_html.py",
      "dir": "tools",
      "wave": "W281",
      "view": "evalcard-impact-glossary-lab",
      "lines": 295,
      "bytes": 11998,
      "provenance": "Schema l3-portfolio/one-pager-card/v1",
      "role": "Compiles 3..5 impact rows, summary, stack chips, and links into a single-file printable dark-editorial recruiter one-pager with zero JS.",
      "cmd": "python3 tools/one_pager_card_html.py --help"
    },
    {
      "name": "reading_progress_component.py",
      "dir": "tools",
      "wave": "W61",
      "view": "evalcard-impact-glossary-lab",
      "lines": 180,
      "bytes": 6074,
      "provenance": "Pure readingPercent() + WCAG 1.4.11 >= 3.0:1 bar (W61)",
      "role": "Emits a zero-CDN accessible role=progressbar top indicator with pure readingPercent(st, sh, ch), prefers-reduced-motion suppression, and contrast proof.",
      "cmd": "python3 tools/reading_progress_component.py --help"
    },
    {
      "name": "glossary_tooltip_cards_html.py",
      "dir": "tools",
      "wave": "W282",
      "view": "evalcard-impact-glossary-lab",
      "lines": 273,
      "bytes": 9653,
      "provenance": "Schema l3-portfolio/glossary-tooltip-cards/v1 + 9 live terms",
      "role": "Generates zero-JS <abbr title> native tooltips and <details>/<summary> cards (3..12 terms, input order, dup-term fail-closed) from plain-English glossaries.",
      "cmd": "python3 tools/glossary_tooltip_cards_html.py --help"
    }
  ],
  "video_chapters": {
    "validator_census": {
      "pages_scanned": 7,
      "assets_total": 42,
      "on_disk": 42,
      "in_manifest": 40,
      "manifest_exempt": 2,
      "manifest_entries": 24,
      "overview_specs": 23,
      "broken": 0,
      "unmanifested": 0,
      "stale_manifest": 0,
      "findings": 0,
      "mp4_bytes_total": 21547301,
      "poster_bytes_total": 910728,
      "og_twitter_pages": 136,
      "og_twitter_errors": 0,
      "og_twitter_advisories": 33
    },
    "manifest_videos": [
      {"slug": "mcp-firewall-scan-h3-hook-12s", "short": "MCP Firewall H3 Hook", "mp4_bytes": 4806356, "poster_bytes": 37040, "duration_s": 12.25, "scenes": 1, "scope": "manifest", "provenance": "Live manifest.json"},
      {"slug": "multi-agent-falsification-gates-30s", "short": "Multi-Agent Falsify", "mp4_bytes": 912243, "poster_bytes": 51672, "duration_s": 30.0, "scenes": 5, "scope": "manifest", "provenance": "Live manifest.json"},
      {"slug": "meta-mcp-tool-discovery-firewall-30s", "short": "Meta-MCP Firewall", "mp4_bytes": 901598, "poster_bytes": 51420, "duration_s": 30.0, "scenes": 5, "scope": "manifest", "provenance": "Live manifest.json"},
      {"slug": "otel-genai-trace-silent-zombie-30s", "short": "OTel Silent-Zombie", "mp4_bytes": 899871, "poster_bytes": 46886, "duration_s": 30.0, "scenes": 5, "scope": "manifest", "provenance": "Live manifest.json"},
      {"slug": "safety-eval-pipeline-30s", "short": "Safety Eval Pipeline", "mp4_bytes": 840820, "poster_bytes": 43180, "duration_s": 30.0, "scenes": 5, "scope": "manifest", "provenance": "Live manifest.json"},
      {"slug": "jepa-vs-llm-eval-translation-matrix-30s", "short": "JEPA vs LLM Matrix", "mp4_bytes": 835787, "poster_bytes": 43692, "duration_s": 30.0, "scenes": 5, "scope": "manifest", "provenance": "Live manifest.json"},
      {"slug": "coding-rl-verifiable-rewards-eval-30s", "short": "Coding RL Verifiers", "mp4_bytes": 816838, "poster_bytes": 43970, "duration_s": 30.0, "scenes": 5, "scope": "manifest", "provenance": "Live manifest.json"},
      {"slug": "jepa-world-model-latent-prediction-eval-30s", "short": "JEPA Latent Eval", "mp4_bytes": 798720, "poster_bytes": 36748, "duration_s": 30.0, "scenes": 5, "scope": "manifest", "provenance": "Live manifest.json"},
      {"slug": "adversarial-guardrail-rag-eval-30s", "short": "Adversarial RAG Eval", "mp4_bytes": 731330, "poster_bytes": 43446, "duration_s": 30.0, "scenes": 4, "scope": "manifest", "provenance": "Live manifest.json"},
      {"slug": "eval-monitor-studio-30s", "short": "Eval Monitor Studio", "mp4_bytes": 697564, "poster_bytes": 41812, "duration_s": 30.0, "scenes": 4, "scope": "manifest", "provenance": "Live manifest.json"},
      {"slug": "qwen4-3toad-mtp-cache-agent914-30s", "short": "CS 25 Qwen4 3Toad", "mp4_bytes": 682076, "poster_bytes": 38156, "duration_s": 30.0, "scenes": 4, "scope": "manifest", "provenance": "Live manifest.json"},
      {"slug": "hero-project-overview-30s", "short": "Hero Overview 30s", "mp4_bytes": 657137, "poster_bytes": 31400, "duration_s": 30.0, "scenes": 4, "scope": "manifest", "provenance": "Live manifest.json"}
    ],
    "chapter_markers": [
      {"id": "CH-01", "clip": "Flagship Architecture Reel (96.7s)", "start_s": 0.0, "prev_s": null, "duration_s": 96.7, "title": "0:00 Silent Failures Hook", "law_base": "PASS", "provenance": "Synthetic chapter-timestamp-laws/v1"},
      {"id": "CH-02", "clip": "Flagship Architecture Reel (96.7s)", "start_s": 14.0, "prev_s": 0.0, "duration_s": 96.7, "title": "0:14 Unified-KV 196k Proof", "law_base": "PASS", "provenance": "Synthetic chapter-timestamp-laws/v1"},
      {"id": "CH-03", "clip": "Flagship Architecture Reel (96.7s)", "start_s": 28.5, "prev_s": 14.0, "duration_s": 96.7, "title": "0:28 Meta-MCP Firewall", "law_base": "PASS", "provenance": "Synthetic chapter-timestamp-laws/v1"},
      {"id": "CH-04", "clip": "Flagship Architecture Reel (96.7s)", "start_s": 36.0, "prev_s": 28.5, "duration_s": 96.7, "title": "0:36 CUA Ruler + SoM Gate", "law_base": "G1_WATCH", "provenance": "Synthetic chapter-timestamp-laws/v1"},
      {"id": "CH-05", "clip": "Flagship Architecture Reel (96.7s)", "start_s": 49.0, "prev_s": 36.0, "duration_s": 96.7, "title": "0:49 OTel Zombie Detector", "law_base": "PASS", "provenance": "Synthetic chapter-timestamp-laws/v1"},
      {"id": "CH-06", "clip": "Flagship Architecture Reel (96.7s)", "start_s": 55.0, "prev_s": 49.0, "duration_s": 96.7, "title": "0:55 Judge Drift & Kappa", "law_base": "G1_WATCH", "provenance": "Synthetic chapter-timestamp-laws/v1"},
      {"id": "CH-07", "clip": "Flagship Architecture Reel (96.7s)", "start_s": 72.0, "prev_s": 55.0, "duration_s": 96.7, "title": "1:12 Offline Repro Harness", "law_base": "PASS", "provenance": "Synthetic chapter-timestamp-laws/v1"},
      {"id": "CH-08", "clip": "Re-Cut Trim Probe (65.0s)", "start_s": 70.0, "prev_s": 55.0, "duration_s": 65.0, "title": "1:10 Tail Marker Past Clip End", "law_base": "B1", "provenance": "Synthetic chapter-timestamp-laws/v1"},
      {"id": "CH-09", "clip": "Duplicate Marker Probe (60.0s)", "start_s": 24.0, "prev_s": 24.0, "duration_s": 60.0, "title": "0:24 Zero-Length Duplicate Beat", "law_base": "M1", "provenance": "Synthetic chapter-timestamp-laws/v1"},
      {"id": "CH-10", "clip": "CJK Full-Width Colon Probe", "start_s": -1.0, "prev_s": null, "duration_s": 60.0, "title": "Full-width 1：05 fails closed", "law_base": "X1", "provenance": "Synthetic chapter-timestamp-laws/v1"}
    ]
  },
  "storyboard_hooks_pipeline": {
    "hook_census": {
      "hooks_registered": 8,
      "embedded_slugs": 9,
      "embed_sites": 17,
      "rendered_only": 0,
      "findings": 0,
      "duration_s": 12.0,
      "resolution": "1280x720"
    },
    "hooks": [
      {"slug": "agent-zombie-trace-hook-12s", "short": "agent-zombie-trace", "mp4_bytes": 240459, "poster_bytes": 31300, "duration_s": 12.0, "embeds": 3, "deep_dive": "otel-genai-trace-silent-zombie.html", "provenance": "Live W230 hooks.json"},
      {"slug": "cua-ruler-bench-hook-12s", "short": "cua-ruler-bench", "mp4_bytes": 238232, "poster_bytes": 36568, "duration_s": 12.0, "embeds": 2, "deep_dive": "coordinate-ruler-perceptual-gate.html", "provenance": "Live W230 hooks.json"},
      {"slug": "h3-video-eval-hook-12s", "short": "h3-video-eval", "mp4_bytes": 277335, "poster_bytes": 46720, "duration_s": 12.0, "embeds": 2, "deep_dive": "h3-clip-showcase.html", "provenance": "Live W230 hooks.json"},
      {"slug": "jepa-occlusion-probe-hook-12s", "short": "jepa-occlusion-probe", "mp4_bytes": 279740, "poster_bytes": 38764, "duration_s": 12.0, "embeds": 1, "deep_dive": "jepa-collapse-curve-demo.html", "provenance": "Live W230 hooks.json"},
      {"slug": "judge-drift-check-hook-12s", "short": "judge-drift-check", "mp4_bytes": 290640, "poster_bytes": 43102, "duration_s": 12.0, "embeds": 2, "deep_dive": "judge-drift-kappa-demo.html", "provenance": "Live W230 hooks.json"},
      {"slug": "kv-slo-bench-hook-12s", "short": "kv-slo-bench", "mp4_bytes": 236248, "poster_bytes": 29246, "duration_s": 12.0, "embeds": 1, "deep_dive": "kv-slo-simulator.html", "provenance": "Live W230 hooks.json"},
      {"slug": "mcp-firewall-scan-hook-12s", "short": "mcp-firewall-scan", "mp4_bytes": 242258, "poster_bytes": 26144, "duration_s": 12.0, "embeds": 3, "deep_dive": "oss-tools-hub.html", "provenance": "Live W230 hooks.json"},
      {"slug": "rag-injection-fuzz-hook-12s", "short": "rag-injection-fuzz", "mp4_bytes": 271373, "poster_bytes": 44588, "duration_s": 12.0, "embeds": 2, "deep_dive": "rag-attack-matrix.html", "provenance": "Live W230 hooks.json"}
    ],
    "storyboards": [
      {"id": "S-01", "t_start": 0.0, "t_end": 5.0, "shot": "Hook / Problem Wall", "words": 12, "on_screen": "24,576 -> 196,608 tok (8x)", "caption": "Your GPU inference engine hits the context wall before memory runs out.", "provenance": "Synthetic storyboard-html/v1 (CS 21)"},
      {"id": "S-02", "t_start": 5.0, "t_end": 12.5, "shot": "Mechanism / Unified-KV", "words": 18, "on_screen": "--kv-unified + 18.69 GiB flat", "caption": "Enabling unified KV pooling across eight slots expands usable context eightfold at zero extra VRAM.", "provenance": "Synthetic storyboard-html/v1 (CS 21)"},
      {"id": "S-03", "t_start": 12.5, "t_end": 21.0, "shot": "Measured Impact / Watchdog", "words": 20, "on_screen": "40.78 tok/s · swap-wedge recovery", "caption": "Sustained throughput holds above forty tokens per second while a swap-wedge watchdog catches stalls and recovers automatically.", "provenance": "Synthetic storyboard-html/v1 (CS 21)"},
      {"id": "S-04", "t_start": 21.0, "t_end": 30.0, "shot": "Proof Close / Offline Repro", "words": 19, "on_screen": "seed=42 · 0 API keys · $0.00", "caption": "Every number reproduces offline with pinned seeds, deterministic SVG charts, and byte-exact artifacts under zero API keys.", "provenance": "Synthetic storyboard-html/v1 (CS 21)"}
    ],
    "live_storyboard_catalog_n": 10,
    "pipeline_stages": [
      {"id": "ingest", "label": "Ingest", "note": "Pinned seed-42 datasets & JSONL traces", "latency_ms": 18, "color": "cy", "provenance": "Synthetic pipeline-architecture/v1"},
      {"id": "eval", "label": "Eval", "note": "Deterministic harness + schema repair", "latency_ms": 142, "color": "cy", "provenance": "Synthetic pipeline-architecture/v1"},
      {"id": "judge", "label": "Judge", "note": "Strict rubric + cluster-bootstrap CI", "latency_ms": 96, "color": "pu", "provenance": "Synthetic pipeline-architecture/v1"},
      {"id": "gate", "label": "Gate", "note": "Pareto, kappa & 0-error release checks", "latency_ms": 24, "color": "am", "provenance": "Synthetic pipeline-architecture/v1"},
      {"id": "report", "label": "Report", "note": "Zero-CDN SVG, eval card & print brief", "latency_ms": 14, "color": "em", "provenance": "Synthetic pipeline-architecture/v1"}
    ]
  },
  "pareto_passrate_badges": {
    "pareto_models": [
      {"model": "Local-MoE-Q4 (Unified-KV)", "cost_usd_per_mtok": 0.08, "accuracy_pct": 84.5, "frontier": true, "provenance": "Synthetic pareto_svg (W301)"},
      {"model": "Small-Fast-8B", "cost_usd_per_mtok": 0.15, "accuracy_pct": 76.0, "frontier": false, "provenance": "Synthetic pareto_svg (W301)"},
      {"model": "Mid-Verifier-32B", "cost_usd_per_mtok": 0.42, "accuracy_pct": 89.2, "frontier": true, "provenance": "Synthetic pareto_svg (W301)"},
      {"model": "Legacy-Dense-70B", "cost_usd_per_mtok": 1.20, "accuracy_pct": 86.4, "frontier": false, "provenance": "Synthetic pareto_svg (W301)"},
      {"model": "Frontier-Balanced", "cost_usd_per_mtok": 2.10, "accuracy_pct": 93.8, "frontier": true, "provenance": "Synthetic pareto_svg (W301)"},
      {"model": "Verbose-Chain-A", "cost_usd_per_mtok": 3.40, "accuracy_pct": 91.5, "frontier": false, "provenance": "Synthetic pareto_svg (W301)"},
      {"model": "Frontier-Reasoning-Max", "cost_usd_per_mtok": 6.50, "accuracy_pct": 96.4, "frontier": true, "provenance": "Synthetic pareto_svg (W301)"},
      {"model": "Unpruned-Ensemble-3x", "cost_usd_per_mtok": 9.80, "accuracy_pct": 95.9, "frontier": false, "provenance": "Synthetic pareto_svg (W301)"}
    ],
    "pass_rate_suites": [
      {"name": "Meta-MCP Firewall (CS 10)", "pass_rate": 0.983, "n": 60, "provenance": "Synthetic pass_rate_bars (W304)"},
      {"name": "Video Asset Zero-404 (W350)", "pass_rate": 1.000, "n": 42, "provenance": "Live W350 parity"},
      {"name": "Hook Clip Parity (W230)", "pass_rate": 1.000, "n": 8, "provenance": "Live W230 parity"},
      {"name": "Structured JSON Repair", "pass_rate": 0.846, "n": 13, "provenance": "Synthetic pass_rate_bars (W304)"},
      {"name": "CUA Ruler + SoM Grounding", "pass_rate": 0.917, "n": 120, "provenance": "Synthetic pass_rate_bars (W304)"},
      {"name": "RAG Multi-Hop Entailment", "pass_rate": 0.785, "n": 80, "provenance": "Synthetic pass_rate_bars (W304)"},
      {"name": "Judge Rubric Agreement", "pass_rate": 0.708, "n": 48, "provenance": "Synthetic pass_rate_bars (W304)"},
      {"name": "Raw Unhardened Baseline", "pass_rate": 0.562, "n": 48, "provenance": "Synthetic pass_rate_bars (W304)"}
    ],
    "metric_badges": [
      {"label": "Video Assets", "value": "42/42 OK", "variant": "ok", "contrast_aa": 11.4, "note": "video_asset_validator.py live 0 broken / 0 stale", "provenance": "Schema metric-badges/v1"},
      {"label": "Hook Parity", "value": "8/8 H1-H3", "variant": "accent", "contrast_aa": 10.9, "note": "hook_clip_parity_audit.py live 17 embeds, 0 findings", "provenance": "Schema metric-badges/v1"},
      {"label": "Cmd+K Index", "value": "109 Docs", "variant": "ok", "contrast_aa": 11.4, "note": "Synced 106 -> 109 (PF-51..PF-53)", "provenance": "Schema metric-badges/v1"},
      {"label": "RAG Gate", "value": "78.5%", "variant": "warn", "contrast_aa": 10.6, "note": "Below 80% default target; inspect chunk overlap", "provenance": "Schema metric-badges/v1"},
      {"label": "Tools + Scripts", "value": "100% Base", "variant": "neutral", "contrast_aa": 16.5, "note": ">= 256 tools/ (372) & >= 191 scripts/ (195) covered", "provenance": "Schema metric-badges/v1"}
    ]
  },
  "evalcard_impact_glossary": {
    "reading_progress_spec": {
      "track_hex": "#e5e7eb",
      "fill_hex": "#1d4ed8",
      "page_bg_hex": "#ffffff",
      "fill_vs_track_ratio": 5.38,
      "fill_vs_bg_ratio": 6.70,
      "wcag_min_ratio": 3.0,
      "scroll_height_px": 4800,
      "client_height_px": 900
    },
    "eval_cards": [
      {"task": "Meta-MCP Prompt-Injection Defense", "dataset_hash": "sha256:9c41f0a2", "score": 98.3, "ci_low": 94.1, "ci_high": 99.8, "failure_modes": 1, "note": "1 indirect nested-schema bypass caught by strict allowlist", "provenance": "Synthetic eval_card_md (W302)"},
      {"task": "CUA Coordinate-Ruler + SoM Clicks", "dataset_hash": "sha256:4b12e8d9", "score": 91.7, "ci_low": 86.2, "ci_high": 95.4, "failure_modes": 2, "note": "Small icon overlap & transient modal focus lag", "provenance": "Synthetic eval_card_md (W302)"},
      {"task": "OTel Silent-Zombie Stall Detection", "dataset_hash": "sha256:7f30c11b", "score": 96.0, "ci_low": 90.4, "ci_high": 98.9, "failure_modes": 1, "note": "1 borderline 3-repeat retry under bursty backoff", "provenance": "Synthetic eval_card_md (W302)"},
      {"task": "RAG Citation Entailment Precision", "dataset_hash": "sha256:2e85a6f0", "score": 88.4, "ci_low": 82.0, "ci_high": 93.1, "failure_modes": 2, "note": "Cross-chunk numeric rounding & implicit table scope", "provenance": "Synthetic eval_card_md (W302)"}
    ],
    "impact_tiles": [
      {"id": "ctx-unified-kv", "label": "Unified-KV Context", "before": 24.6, "after": 196.6, "unit": "k tok", "better": "higher", "delta_pct": 699.2, "summary": "8x context expansion at +0.00 GiB extra VRAM", "provenance": "Synthetic impact-tile/v1"},
      {"id": "stt-cuda-ttfa", "label": "Audio TTFA Latency", "before": 2100.0, "after": 275.0, "unit": "ms", "better": "lower", "delta_pct": -86.9, "summary": "Streaming chunk pipeline cuts wait by 7.6x", "provenance": "Synthetic impact-tile/v1"},
      {"id": "mcp-block-rate", "label": "MCP Attack Recall", "before": 44.2, "after": 98.3, "unit": "%", "better": "higher", "delta_pct": 122.4, "summary": "Context-integrity firewall blocks poisoned tools", "provenance": "Synthetic impact-tile/v1"},
      {"id": "a11y-axe-count", "label": "Axe A11y Violations", "before": 184.0, "after": 0.0, "unit": "err", "better": "lower", "delta_pct": -100.0, "summary": "Self-falsified 353-route sweep eliminated all defects", "provenance": "Synthetic impact-tile/v1"}
    ],
    "one_pager_stack": ["Python 3.12 stdlib", "Zero-CDN SVG", "Playwright A11y", "Pytest Seed-42", "OTel GenAI"],
    "glossary_terms": [
      {"term": "Cohen's kappa", "expansion": "chance-adjusted inter-rater agreement", "category": "Judge Eval", "aliases": "kappa, cohen's k", "explanation": "A zero-to-one score for how much two judges agree on the same work beyond what pure luck would produce.", "provenance": "Live notes/plain-english-glossary.json"},
      {"term": "Wilson CI", "expansion": "Wilson score confidence interval", "category": "Statistics", "aliases": "wilson interval", "explanation": "A confidence interval built for small samples and extreme rates, so ten successful runs never look more certain than they are.", "provenance": "Live notes/plain-english-glossary.json"},
      {"term": "MTP", "expansion": "multi-token prediction", "category": "Inference", "aliases": "multi-token prediction, MTP head", "explanation": "A model trained to predict several upcoming tokens at once, which improves data efficiency and lets inference draft multiple tokens per pass.", "provenance": "Live notes/plain-english-glossary.json"},
      {"term": "KV-cache", "expansion": "key-value attention cache", "category": "Inference", "aliases": "kv cache, attention cache", "explanation": "Saved attention keys and values from earlier tokens so generation never recomputes them, trading memory for speed on long contexts.", "provenance": "Live notes/plain-english-glossary.json"},
      {"term": "TTFT", "expansion": "time to first token", "category": "Latency", "aliases": "time to first token", "explanation": "How many milliseconds pass between sending a prompt and seeing the first character of the answer — the latency a user actually feels.", "provenance": "Live notes/plain-english-glossary.json"},
      {"term": "Set-of-Marks", "expansion": "numbered visual region prompting", "category": "CUA Grounding", "aliases": "SoM", "explanation": "A prompting technique that overlays numbered labels on image regions so a vision model can name mark seven instead of guessing coordinates.", "provenance": "Live notes/plain-english-glossary.json"},
      {"term": "ECE", "expansion": "expected calibration error", "category": "Calibration", "aliases": "expected calibration error", "explanation": "A single number for how far a model's stated confidence sits from how often it is actually right across binned predictions.", "provenance": "Live notes/plain-english-glossary.json"},
      {"term": "Brier", "expansion": "Brier probability score", "category": "Calibration", "aliases": "brier score", "explanation": "The average squared gap between a predicted probability and the outcome that followed, so well-calibrated forecasts score near zero.", "provenance": "Live notes/plain-english-glossary.json"},
      {"term": "ASR", "expansion": "attack success rate", "category": "Security", "aliases": "attack success rate, bypass rate", "explanation": "How often an adversarial prompt slips past a defense and still steers the answer, reported lower-is-better against a no-defense control.", "provenance": "Live notes/plain-english-glossary.json"}
    ]
  }
};
