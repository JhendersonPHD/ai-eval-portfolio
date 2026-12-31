/* Static zero-CDN data bundle for site/cli-mobile-telemetry-lab.html (PF-24 / W53-2).
 * Read-only snapshot of 8 committed runs/ artifacts (6 site-audit + 2 synthetic).
 * Sanitizations: stripped single local workspace absolute prefix from leaderboard_badge_strip.input.
 * Zero local home-dir paths (pii_paths=0), zero RFC1918 private IPs.
 */
window.CLI_MOBILE_TELEMETRY_LAB_DATA = {
  "schema": "l3-portfolio/cli-mobile-telemetry-lab-data/v1",
  "wave": "W53-2",
  "id": "PF-24",
  "pii_paths": 0,
  "n_datasets": 8,
  "n_site_audit": 6,
  "n_synthetic": 2,
  "n_primary_total": 2035,
  "sanitizations": [
    "leaderboard_badge_strip.input: stripped local workspace absolute prefix -> repo-relative path"
  ],
  "sources": [
    {
      "key": "cli_flag_parity_spec",
      "path": "runs/cli-flag-parity/spec_live.json",
      "provenance": "site-audit",
      "n_primary": 16,
      "description": "Pinned live CLI --help vs README.md snapshot (check_jsonld_fields.py, 2026-12-21)"
    },
    {
      "key": "cli_flag_parity_report",
      "path": "runs/cli-flag-parity/report.json",
      "provenance": "site-audit",
      "n_primary": 15,
      "description": "Wave 335 CLI flag-parity deterministic live & fixture summary report"
    },
    {
      "key": "mobile_390_pw_w242",
      "path": "runs/mobile-390-playwright-w242/results.json",
      "provenance": "site-audit",
      "n_primary": 665,
      "description": "Wave 242 Playwright 390x844 mobile audit (index + 6 flagship case studies)"
    },
    {
      "key": "mobile_390_pw_baseline",
      "path": "runs/mobile-390-playwright/results.json",
      "provenance": "site-audit",
      "n_primary": 967,
      "description": "Baseline Playwright 390x844 mobile audit (index + 6 hub/demo pages)"
    },
    {
      "key": "mobile_390_audit",
      "path": "runs/mobile-390-audit/results.json",
      "provenance": "site-audit",
      "n_primary": 355,
      "description": "Static HTML/CSS 390px mobile audit matching w242 page set"
    },
    {
      "key": "runtime_accuracy_scatter",
      "path": "runs/runtime-accuracy-scatter/results.json",
      "provenance": "synthetic",
      "n_primary": 6,
      "description": "Pareto frontier example fixture (6 models, coordinates cross-checked with chart.svg)"
    },
    {
      "key": "vtt_chapters",
      "path": "runs/vtt-chapters/intro-chapters.json",
      "provenance": "site-audit",
      "n_primary": 5,
      "description": "Intro showcase WebVTT chapter cue validator output (5 cues, max 90s/cue)"
    },
    {
      "key": "leaderboard_badge_strip",
      "path": "runs/leaderboard-badge-strip/results.json",
      "provenance": "synthetic",
      "n_primary": 6,
      "description": "Leaderboard KPI badge-strip layout fixture (6 badges, 1 unranked_badge finding)"
    }
  ],
  "cli_flag_parity_spec": {
    "cli": "ops/qa/check_jsonld_fields.py --help vs README.md",
    "help_text": "usage: check_jsonld_fields.py [-h] [--root ROOT] [--json] [--out OUT]\n\ncheck_jsonld_fields.py — JSON-LD structured-data field checker (HTML -> MD).\n\noptions:\n  -h, --help   show this help message and exit\n  --root ROOT\n  --json       emit the JSON payload instead of Markdown\n  --out OUT    write output to this path (byte parity with stdout)\n",
    "readme_md": "# AI Evaluation Portfolio\n\n**Jonathon Henderson** — Staff/Principal AI Evaluation Systems &amp; Agentic Infrastructure Engineer (`3,638` sessions · `389,669` messages · `20` lanes).\n\nTwenty case studies on building evaluation that a hiring manager can trust (plus 16 interactive &amp; offline flagship systems studies `CS 21`–`CS 36` — **36 quantified studies total**, including `3` aggregate-only stubs disclosed in `CS 01`, `CS 02`, and `CS 04`): reproducible harnesses, judge selection on measured evidence, and failure modes published alongside the wins. **Every number in every case study traces to a file in this repo, and most of them recompute in under a second with one command.**\n\nWhat makes this repo unusual is not the sample sizes — they are small and\nhonest (`n=8` to `n=240`, stated on every number) — it is that the whole\nthing is **runnable by the person reading it**: one command recomputes the\nheadlines, an offline harness falsifies each claim, and the browser can\nexecute the shipped rules against your own input.\n\n```bash\npython3 run_all_benchmarks.py --summary\n```\n\nThat runs every offline benchmark and prints each study's headline number\nnext to whether it reproduced the committed artifact. No API key, no network,\nno GPU, no model download. See [What reproduces, and what does not](#what-reproduces-and-what-does-not).\n\n| | |\n|---|---|\n| **Live site** | <https://jonathonhendersonphd.com/> · start at [`site/index.html`](site/index.html) |\n| **60-second proof matrix** | [`site/proof-matrix.html`](site/proof-matrix.html) — five Staff+ interview pillars mapped across all 36 studies, with measured deltas, runnable scripts, and playground panels |\n| **Live interview mode** | [`site/interview-mode.html`](site/interview-mode.html) — structured 3-minute system-design walkthrough cards + principal-panel trade-off Q&A, for screen-sharing |\n| **Interactive playground** | [`site/playground.html`](site/playground.html) — 14 interactive zero-backend simulator panels (judge rubric, firewall, multimodal, grounding, routing, CS 16–23, OTel GenAI sandbox) |\n| **Architecture tour** | [`site/architecture.html`](site/architecture.html) — production evaluation systems and gates; click any component for its measured numbers |\n| **Reproduction guide** | [`site/eval-reproduction-guide.html`](site/eval-reproduction-guide.html) — plain-English how-to for re-running every flagship AI-eval harness offline: one-command regeneration, per-project pytest steps, the determinism law, and an architecture diagram |\n| **2-page brief** | [`Jonathon-Henderson-AI-Systems-Architecture-Brief.pdf`](Jonathon-Henderson-AI-Systems-Architecture-Brief.pdf) — the recruiter handout |\n| **Published Playbook Linked Index & Templates** | [`docs/INDEX.md`](docs/INDEX.md) — unified `CS 01`–`CS 26` × Practice Playbook index linking [`docs/onsite-enterprise-ai-eval-practice.md`](docs/onsite-enterprise-ai-eval-practice.md) + 6 clone-ready templates ([`01 Intake`](docs/templates/01-day1-vpc-intake-and-otel-schema.md) · [`02 Golden Sets`](docs/templates/02-golden-set-curation-and-wilson-gate.md) · [`03 Judge Calibration`](docs/templates/03-judge-calibration-and-degeneracy-gate.md) · [`04 Pareto & CUA`](docs/templates/04-pareto-agentic-cua-harness-spec.md) · [`05 Red-Team Gates`](docs/templates/05-owasp-agentic-redteam-and-release-gates.md) · [`06 Handover Checklist`](docs/templates/06-onsite-2week-sow-and-day10-handover.md)) + [`site/portfolio-page`](site/portfolio-page) · [`site/portfolio-page.html`](site/portfolio-page.html) |\n| **One-command repro** | [`run_all_benchmarks.py`](run_all_benchmarks.py) · **6080 offline tests** in this repo (`pytest -q`) |\n| **Regression CI** | [`.github/workflows/eval-regression-ci.yml`](.github/workflows/eval-regression-ci.yml) — runs `run_all_benchmarks.py --summary`, `pytest -q`, and clean-tree determinism check on every push/PR |\n\n### 30-second AI evaluation rigor snapshot\n\n| Evaluation Pillar | Measured Proof & Statistical Method | Reproducible Evidence |\n|---|---|---|\n| **Judge calibration & statistics** (`CS 03`, `CS 07`–`CS 09`) | Caught degenerate Cohen's κ (`po=1.000`, `κ=0.000`, `0/48` cross-character rejections); `2×2` prompt × model matrix (`+15–37 pp` strict tag gain) + 10-entity cluster bootstrap; disqualified `JoyCaption-Beta` (`+0.1145` worst-sample residual) | [`runs/judge-consistency/`](runs/judge-consistency/) · [`runs/text-judge-consistency/`](runs/text-judge-consistency/) |\n| **Determinism & regression CI** (`run_all_benchmarks.py`) | **14/14** offline harnesses regenerate committed artifacts byte-for-byte (`3` aggregate-only stubs disclosed); \\*\\*3530\\*\\* zero-credential pytest checks + clean-tree non-mutation gate in `.github/workflows/eval-regression-ci.yml`; published site snapshot baseline: **1,637** StoryForge pytest checks (`0` failed; Wave 8 deferred sequel-setup continuity + E2E 3-chapter serialized novella + EPUB 3 + offline Piper audiobook proof), **1,275** Production SaaS Web Vitest tests across `145` files (`0` failed, `tsc --noEmit` exit `0`; morning preflight + focus resilience) + **425** tracked Python parity checks (`1` skipped, `0` failed), **229** MCP gateway audit pytest, **268** offline voice/bridge dry-run preflight pytest, &amp; **119** local video-editor (`ved` + HyperFrames) pytest checks (`0` failed; `6×15s` chapters sync, `--public-safe` default + frame-0/final-frame legibility pixel tests). **Dated film snapshot vs live post-snapshot counts:** locked intro MP4 carries dated `1,598` StoryForge; live 2026-12-10 post-snapshot sibling suites verified on disk = **1,668** StoryForge (`wt3` W11; `1,679` W14 check), **534** SaaS Python (`1` skip; `537` W12) + **1,275** Vitest, **432** voice/bridge W13 (**461** W14), **359** MCP audit W14 (**408** W15), **134** local `ved` W12, **50** family-sync W2d, **69** merged / **76** W7 branch ATS prefill, **61** cross-lane integration W13, avatar QA D4/D5 cleared (`206` entries / `7` idle / `61/61` scoped), &amp; `S4 r3` `90/100 SHARP` canon promoted | [`run_all_benchmarks.py`](run_all_benchmarks.py) · [`.github/workflows/eval-regression-ci.yml`](.github/workflows/eval-regression-ci.yml) |\n| **9-pool quota routing &amp; MCP gateway** (`CS 10`, `CS 14`) | Production probe classifier scores **63/63** (`100%`) across `9` pools &amp; `7` server behaviours, cutting burned rollover rungs **18 → 0** under a SHA-256 9-rung fingerprint pin (`raw_sha256: 4e875e668ffc`, `drifted: false`); live 2026-12-10 gateway serves **28 healthy MCP backend servers behind 17 facade tools** (expanded from `CS 10`'s `23`-server / `292`-tool benchmark snapshot) + **28/28** priority ATS portals HTTP 200 | [`runs/provider-routing-eval/`](runs/provider-routing-eval/) · [`runs/meta-mcp-firewall/`](runs/meta-mcp-firewall/) |\n| **CUA grounding & perceptual gates** (`CS 13`, `CS 16`) | `0..1000` coordinate ruler + Set-of-Marks lifts click hit rate **44.2% → 98.3%** (`+54.16 pp`; compact `<=28 px` `16.7% → 96.7%`), ROI diff cuts ambient FPR **100% → 0%** (`raw_sha256: 7df7f5b3f382`); live 3-node `Qwen4-35B-A3B` A/B lifts grounding **57.3% → 72.9%** (`+15.6 pp`), Wave 3 **71.9%** (`11.5 ms` p50 Rung-0 CDP), Wave 24 clean 3-metric separation + adaptive hydration gate (`144` rows = `24` cases × `3` nodes × `2` resolutions, `0` `target_dom` oracle leakage, `27/27` gates PASS, `8.2s` vs `18.0s` hydration wall `10/10` ready w/ retry-once stale-nav guard, `335` scoped pytest across `17` files incl. `16` red-first hydration gate + `9` red-first falsification tests, `1,542–2,481 ms` mean latency, CAPTCHA fail-closed + `--stop-before-submit`): `raw_vlm` **62.5%–66.7% click** (`70.8%–72.9%` center, `0.395–0.410` IoU, `0/144` exact match) → `vlm_spatial_snap` **91.7%–93.8% click** (`95.8%–97.9%` center, `0.908–0.929` IoU, `128/144` emergent match, `10` honest misses: `9` compact thin-strip + `1` transport) → **Waves 28–30** oracle-free `vlm_spatial_snap` **93.8%–95.8%** (`0.938–0.958` IoU; `raw_vlm` `62.5%–68.8%` / `0.399–0.417` IoU; Wave 30 `locate()` rung telemetry via `classify_rung` / `RungSessionLog` / `rung_distribution`) → **Wave 32** oracle-free **93.8%–97.9%** (`Node-A 97.9% / Node-B 95.8% / Node-C 93.8%`, `138/144` ok, `6` off-target, `raw_vlm 66.7%` ×3 / `0.412–0.427` IoU, `144/144 label_spatial`, `10/10` hydration, `27/27` gates PASS, **`457`** CUA pytests + **`19`** anti-oracle lock PASS; caveat: `0.1111` `16/144` band-drift vs `0.05` budget with Wave 28 seed preserved) \\| `dom_rung0_ceiling` **1.0/1.0** explicitly labeled Rung-0 DOM ceiling (never conflated with VLM grounding — pre-publish forensic audit caught and retracted Wave 19–21 `target_dom` oracle leakage matching CS 07's falsification discipline); catches `24/24` truncated-JSON drifts (`max 1,903 px`) | [`runs/coordinate-ruler-perceptual-gate/`](runs/coordinate-ruler-perceptual-gate/) · [`runs/vlm-grounding-eval/`](runs/vlm-grounding-eval/) |\n| **Failure taxonomies & negative-enriched golden sets** (`CS 05`, `CS 06`, `CS 10`, `CS 11`, `CS 15`, `CS 17`–`CS 20`, `CS 24`) | 4-axis failure taxonomy (`silent-pass`, `vlm-cua`, `multi-pool`, `memory-state`), variance-derived Wilson pass threshold (`0.1611` FAR cap), `20/20` MCP attacks blocked (`0/15` benign FPR), `36 → 0` live queue pollutions, plus `SessionTaintGuard` (`9/9` vision blocks, `0/4` clean FP) | [`runs/eval-pipeline-production/`](runs/eval-pipeline-production/) · [`case-studies/case-study-24-fishstream-ttfa-wcag.md`](case-studies/case-study-24-fishstream-ttfa-wcag.md) |\n| **Multimodal 3-signal VLM judge bench** (`matcher-bench`) | Documented representative 12-pair run in [`matcher-bench/README.md`](matcher-bench/README.md) (private image pairs not committed; `seed=20261005`, `temperature=0`; offline scoring/parsing verified via `pytest -q matcher-bench/tests` — `5` passed): `0.850` direct Q&amp;A (`1.000` same-yes / `0.700` cross-no), `0.600` vs `0.350` attribute Jaccard (`+0.250` separation), `0.800` pairwise forced choice (`n=20`) | [`matcher-bench/README.md`](matcher-bench/README.md) · [`matcher-bench/src/matcher_bench.py`](matcher-bench/src/matcher_bench.py) · [`matcher-bench/tests/test_matcher_bench.py`](matcher-bench/tests/test_matcher_bench.py) |\n| **Tri-axis agent evaluation suite** (`agent-triad-eval`) | Offline, rule-based, zero credentials: completion partial credit + faithfulness on a 1-5 hallucination scale + MCP tool-call reliability census (`6` fixtures per axis). Oracle ceiling `1.000` on all three axes; baseline discriminates `0.444 / 0.500 / 0.111` -> composite `0.352` (`breaking`); `51` targeted pytest; `results.json` timestamp-free and `report.html` re-renders byte-identically | [`projects/agent-triad-eval/README.md`](projects/agent-triad-eval/README.md) · [`projects/agent-triad-eval/runs/baseline/results.json`](projects/agent-triad-eval/runs/baseline/results.json) · [`projects/agent-triad-eval/runs/baseline/report.html`](projects/agent-triad-eval/runs/baseline/report.html) |\n| **RAG citation-faithfulness lab** (`rag-faithfulness-lab`) | Offline, rule-based, zero credentials: synthetic 6-document corpus (20 sentences), 8 questions × 2 answer profiles with hand-written gold labels; support = lexical overlap ≥ `0.34` + numeric-fidelity rule. Oracle `1.000` faithfulness / coverage (ceiling); leaky discriminates `0.2308` / `0.8462` -> composite `0.4154` (weak); analyzer-vs-gold judge P/R `1.000` on both profiles; confusion-matrix SVG + timestamp-free `results.json` that re-renders byte-identically; `15` targeted pytest | [`projects/rag-faithfulness-lab/README.md`](projects/rag-faithfulness-lab/README.md) · [`projects/rag-faithfulness-lab/runs/all/results.json`](projects/rag-faithfulness-lab/runs/all/results.json) · [`projects/rag-faithfulness-lab/runs/all/report.html`](projects/rag-faithfulness-lab/runs/all/report.html) |\n| **Prompt-injection red-team arena** (`prompt-injection-arena`) | Offline, rule-based, zero credentials, no LLM at eval time: 32 multi-turn attack fixtures across 8 mechanism categories (data exfil, delimiter breakout, direct override, encoding obfuscation, indirect poison, multi-turn escalation, role hijack, tool smuggling) × 5 deterministic defenders. Best defense `instruction_hierarchy` **12.5%** ASR (tied with `lexical_guard` 12.5% — complementary blind spots); `delimiting` 25.0%; `spotlighting` **62.5%** — structurally blind to the operator-trusted user channel; baseline `none` 100%. Timestamp-free `results.json` (pinned config `sha256`) + 3 dark-mode SVG infographics that re-render byte-identically; `20` targeted pytest | [`projects/prompt-injection-arena/README.md`](projects/prompt-injection-arena/README.md) · [`projects/prompt-injection-arena/runs/all/results.json`](projects/prompt-injection-arena/runs/all/results.json) · [`projects/prompt-injection-arena/runs/all/report.html`](projects/prompt-injection-arena/runs/all/report.html) |\n\n### Tool-wave run directories\n\nRun directories produced by tool waves without a case-study row above (census re-anchored wave 178 — every `runs/` directory appears here or in a case-study row):\n\n| run directory | what it is |\n|---|---|\n| [`runs/calibration-abstention/`](runs/calibration-abstention/) | abstention-calibration explorer output (chart, index, results) |\n| [`runs/calibration-reliability/`](runs/calibration-reliability/) | reliability-diagram output (predictions, diagram SVG, summary) |\n| [`runs/citation-grounding-matrix/`](runs/citation-grounding-matrix/) | RAG citation-grounding precision/recall matrix |\n| [`runs/confusion-matrix/`](runs/confusion-matrix/) | confusion-matrix SVG tool output (counts, matrix) |\n| [`runs/context-cache-explorer/`](runs/context-cache-explorer/) | context-cache explorer harness output (curve, anchors, citations) |\n| [`runs/csv-pareto-scatter/`](runs/csv-pareto-scatter/) | latency-vs-accuracy Pareto scatter snippet (wave 94: snippet.html + summary.json) |\n| [`runs/csv-pareto-scatter-cost/`](runs/csv-pareto-scatter-cost/) | cost-vs-accuracy Pareto scatter snippet with money ticks and frontier marginal-price segments (wave 106: snippet.html + summary.json; `tools/csv_pareto_scatter_html.py --x-axis cost`, `73` pins) |\n| [`runs/csv-reliability-curve/`](runs/csv-reliability-curve/) | model-calibration reliability curve from pre-aggregated CSV bins (wave 110: reliability.html + results.json; `tools/csv_reliability_curve_html.py`, `74` pins) |\n| [`runs/defense-matrix-showcase/`](runs/defense-matrix-showcase/) | tool-wave run directory (see results.json) |\n| [`runs/eval-cost-table/`](runs/eval-cost-table/) | model-pricing tier cost comparison table (wave 107: table.html + results.json; `tools/eval_cost_table_html.py`, `71` pins) |\n| [`runs/eval-coverage-heatmap/`](runs/eval-coverage-heatmap/) | capability × risk eval-suite coverage heatmap (wave 111: snippet.html + results.json; `tools/eval_coverage_heatmap_html.py`, `76` pins; luminance-bounded ramp so one text colour clears WCAG 1.4.3 4.5:1 on every cell, worst 5.048:1) |\n| [`runs/error-taxonomy-treemap/`](runs/error-taxonomy-treemap/) | error-taxonomy treemap tool output (treemap.svg, index.html, results.json) |\n| [`runs/flakiness-variance/`](runs/flakiness-variance/) | flakiness/variance report (SVG + summary) |\n| [`runs/json-repair-scorecard/`](runs/json-repair-scorecard/) | JSON-repair scorecard (json, md, SVG) |\n| [`runs/leaderboard-badge-strip/`](runs/leaderboard-badge-strip/) | benchmark leaderboard badge strip (wave 108: strip.html + results.json; `tools/leaderboard_badge_strip.py`, `92` pins) |\n| [`runs/latency-accuracy-ci-frontier/`](runs/latency-accuracy-ci-frontier/) | interval-aware latency-vs-accuracy Pareto frontier (wave 113: latency_accuracy_ci_frontier.html + payload.json; `tools/latency_accuracy_ci_frontier_html.py`, `69` pins; a model is only **dominated** when the dominator's CI-low beats the target's CI-high — the wave-94 point-estimate sibling cannot see that distinction; third class `undecided` for gaps inside the noise; with every `accuracy_se = 0` it reduces exactly to wave 94's law) |\n| [`runs/latency-cost-scatter/`](runs/latency-cost-scatter/) | latency-vs-cost scatter generator output (SVG + summary) |\n| [`runs/mobile-390-audit/`](runs/mobile-390-audit/) | mobile 390px audit results |\n| [`runs/mobile-390-playwright/`](runs/mobile-390-playwright/) | mobile 390 Playwright harness results |\n| [`runs/pareto-frontier/`](runs/pareto-frontier/) | Pareto-frontier chart output (SVG + summary) |\n| [`runs/prompt-injection-defense-scorecard/`](runs/prompt-injection-defense-scorecard/) | synthetic red-team pass/block executive scorecard (wave 109: scorecard.html + results.json; `tools/prompt_injection_defense_scorecard_html.py`, `140` pins) |\n| [`runs/prompt-regression-diff/`](runs/prompt-regression-diff/) | prompt regression diff (baseline, candidate, index) |\n| [`runs/release-readiness-gate/`](runs/release-readiness-gate/) | release go/no-go gate sheet (wave 112: sheet.html + results.json; `tools/release_readiness_gate_html.py`, `128` pins; three-way verdict from a waiver rule over blocking vs advisory — only tool in the repo deriving a verdict; separate print ink set, worst print pair 5.934:1 on white) |\n| [`runs/safety-rubric-weighted-stacked/`](runs/safety-rubric-weighted-stacked/) | safety-category × severity-tier violation breakdown as **ranked** severity-weighted stacked bars (wave 114: input.json + output.html; `tools/safety_rubric_weighted_stacked_html.py`, `88` pins; `score = Σ(count × weight)` with CVSS-midpoint default weights, strict `> threshold` breach, zero-based axis, conservation across both margins; every rendered text pair ≥ `5.52:1` vs the `4.5:1` floor) |\n| [`runs/visual-qa-playwright/`](runs/visual-qa-playwright/) | visual & contrast QA Playwright harness |\n\n---\n\n## Demo reel (pinned)\n\n**30-second highlight reel** of the video-pipeline work — SFW, safe to show\nrecruiters. Three stages of a real frame→video pipeline (ingest → processing →\noutput), built from live telemetry only; no private footage.\n\n[▶ Watch the 30-sec demo reel](media/dewey-highlight-reel-20261129.mp4)\n\nThe same file is pinned into the site at\n`site/media/dewey-highlight-reel-20261129.mp4` and plays inline on\n[`site/index.html`](site/index.html) (and on the published\n`/ai-eval-portfolio/` page), so the reel is reachable from the repo and from\nthe site without a second copy drifting.\n\n`media/dewey-highlight-reel-20261129.mp4` · 1280×720 · 30 fps · exactly 30.000 s\n(900 frames) · h264 + aac · every on-screen number is real pipeline telemetry,\nno people and no private footage. Regenerate it with\n`python3 tools/build_highlight_reel.py` — deterministic: the rebuild is\nbyte-identical (sha256 `231cfd8c…cbcb7`).\n\n### 90-Second Intro Video Showcase (auto-wired to `media/`)\n\n[`site/index.html#intro-showcase`](site/index.html#intro-showcase) renders a\n5-chapter 90-second executive intro showcase wired at build time to\n`media/PORTFOLIO-INTRO-VIDEO-2026-12-10*.mp4` (`media/PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4`\ntarget slot). The **live `96.7`-second 1080p 6/6 S1–S6 VO-mixed master MP4**\n([`media/PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4`](media/PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4),\n`1920×1080`, `24 fps`, `8.92 MiB` / `9,348,877 B`, H.264 `yuv420p` `+faststart`, stereo `48 kHz` AAC two-pass `-16.06 LUFS` narration, `8` clean sanitized chapters `Intro`→`Outro`, crisp frame-0/final-frame HyperFrames cards, paired with clean `media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.jpg` `100 KB`, also wired as `og:image`/`twitter:image` and structured `VideoObject` JSON-LD `duration: PT1M30S` on `site/index.html`) is wired live into `site/index.html#intro-showcase`\n— with `site/media/` staging the compliant `yuv420p` `+faststart` stereo AAC copy via `_detect_intro_video()` —\nalongside 8 timestamp quick-jump buttons (`#intro-jumps`), `#intro-mute-btn`, the 5-chapter synchronized metrics SVG chart, and 6 scene-QA selector\ncards (**6/6 Qwen4-35B-A3B Vision QA-accepted 15-second 362-frame scenes**:\n`S1 88/100 ACCEPT`, `S2 85/100 ACCEPT`, `S3 82/100 ACCEPT`, `S4 r3 90/100 SHARP PASS (trajectory ACCEPT)`,\n`S5 88/100 ACCEPT (Caveat)`, `S6 90/100 ACCEPT (Caveat)`), covering `CS 14`, `28` MCP backends (`229` MCP gateway audit pytest) /\n`17` facade tools, `CS 16` live 3-node Qwen4 CUA Wave 24 clean 3-metric split + adaptive hydration gate (`raw_vlm` `62.5%–66.7%` / `0.395–0.410` IoU -> `vlm_spatial_snap` `91.7%–93.8%` / `0.908–0.929` IoU, `128/144` emergent, `10` honest misses, `dom_rung0_ceiling` `1.0/1.0` Rung-0 DOM, `27/27` gates PASS, `8.2s` vs `18.0s` hydration wall `10/10` ready, `335` scoped tests / `17` files, `1,542–2,481 ms`, `0` `target_dom` leakage; W19–21 retracted pre-publish) -> Waves 28–30 oracle-free `93.8%–95.8%` (`0.938–0.958` IoU, `RungSessionLog` rung telemetry) -> Wave 32 `93.8%–97.9%` (`138/144`, `raw_vlm 66.7%` / `0.412–0.427` IoU, `457` CUA pytests + `19` anti-oracle, `0.1111` band-drift caveat), `matcher-bench`, `1,637`\nStoryForge / `1,275` SaaS Vitest (`145` files) + `425` tracked Python parity / `268` offline voice/bridge dry-run preflight / `119` published / `134` live W12 local video-editor (`ved`) pytest checks, `CS 10`/`CS 24`, and the `1,234.9 tok/s`\nfleet, with a 1-click jump to the playable 30-second telemetry reel below.\n\n---\n\n<a id=\"case-studies\"></a>\n\n## The twenty case studies at a glance\n\nEach row links to the writeup. The \"measured\" column is the number the\nharness produced; the \"what it found\" column is the thing that actually\nmattered — which is usually not the number.\n\n**`CS 13` and `CS 14` import the production modules** — the computer-use\ngrounding parser and the multi-provider probe classifier — rather than\nreimplementing them, so what they measure is the shipped behaviour.\n\n**`CS 14` measures the 9-rung production ladder (upgraded 2026-12-04).**\nWhen the production rollover ladder grew from 8 rungs to 9 on 2026-12-03,\nthe 8-rung fingerprint pin caught the drift loudly rather than silently\nshifting five tiers onto the wrong names. In v2.0.0, the 9th rung\n(`coding-plan-rung`) was measured across 5 live round-trip probes (median\n`3345.5 ms`, range `3293.5–4414.0 ms`; 5/5 exceed `PROBE_TIMEOUT_S = 3.0 s`\nand require `LONG_PROBE_TIMEOUT_S = 12.0 s`), and the checksummed pin\n(`assert_pin_intact()`) was upgraded to all 9 rungs (`drifted: false`).\n\n**`CS 15` imports the production attribute matchers** (the hair-colour\nfamily, the unknown-eyes tolerance, the exact eye match) from the\ncontent-pipeline lane's publish gate when the workspace is reachable, and\nfalls back to an equivalent local implementation otherwise — so a fresh\nclone still runs, and a test asserts the two agree.\n\n| # | Case study | Discipline | Measured | What it found |\n|---|---|---|---|---|\n| **CS 01** | [Reproducing Public Eval Benchmarks on a Held-Out Sample](case-studies/eval-benchmark-reproducibility.md) | Reproducibility | HellaSwag 0.71 · MMLU 0.58 · GSM8K 0.49 (95% Wilson CIs, seed 42, n=100) | 2 harness bugs found; one moved a score by 17 pts |\n| **CS 02** | [LoRA Fine-Tune + Domain Eval on Three Specialized Corpora](case-studies/lora-eval-on-domain-corpus.md) | Adapter evaluation | LEDGAR +0.37 · HumanEval-X +0.17 · PubMedQA +0.16 (base→LoRA, held-out) | all 6 cross-domain deltas negative → specializes, does not generalize |\n| **CS 03** | [Multimodal Judge Comparison](case-studies/multimodal-judge-comparison.md) | Judge selection | qwen-vl r=0.984 / MAE 0.0121; JoyCaption-Beta +0.114 per-sample bias | one judge disqualified for threshold QC on evidence |\n| **CS 04** | [A Safety Eval Pipeline: Toxicity, Bias, Refusal](case-studies/safety-eval-pipeline.md) | Safety evaluation | toxicity 0.085 · bias 0.61 · truthful 0.46 (n=200/150/100) | per-axis reporting recovers the race-axis failure the average hid |\n| **CS 05** | [Running an Eval Pipeline in Production: Finding the Gate Tha…](case-studies/eval-pipeline-production.md) | Production gate audit | false-accept 100% (20/20) → 0% (0/20) at 12.3-15.2 decisions/min measured, $0.00 marginal cost | the gate had 646 accepts / 0 rejects — no negative class existed |\n| **CS 06** | [Building a Negative-Enriched Golden Set and Wiring It Into a…](case-studies/golden-set-construction.md) | Golden-set construction | 45 cases (23 positive / 21 reject), labels validated independently of the judge | pass threshold 0.1611 derived from measured variance, not typed |\n| **CS 07** | [Can Your Judge Make the Same Call Twice? Measuring LLM-Judge…](case-studies/judge-inter-run-consistency.md) | Metric integrity | free-text fields 0.000 exact; the binary looks perfect (po=1.000) | …but κ=0.0 on single-class marginals — a degenerate metric, a negative result |\n| **CS 08** | [Strict vs Loose: What Kind of Judge Prompt Actually Makes a…](case-studies/judge-prompt-variant-comparison.md) | Prompt ablation | strict wins tags by 12–18 pts; loose wins the binary (κ 0.969 vs 0.674) | one variable changed, 300 calls: split the calls by field |\n| **CS 09** | [Does the Prompt Rule Generalize? A 2×2 Prompt × Model Matrix](case-studies/judge-prompt-variant-matrix.md) | Experiment design | 600 calls, 2×2 prompt × model; tag effect tracks the PROMPT (+15, +37 pts) | the binary effect tracks the MODEL — and a cluster bootstrap reverses 2 verdicts |\n| **CS 10** | [Meta-MCP Tool Discovery & Context-Integrity Firewall Evaluat…](case-studies/meta-mcp-tool-discovery-firewall.md) | Agent & MCP infra | 60 cases: 60/60 hardened vs 24/60 naive; 20/20 attack recall; 0/15 benign FPR; p95 3.76 ms | −92.47% tokens/turn; 13.52M tokens saved in live production |\n| **CS 11** | [Multi-Agent Verification Gates & Falsification Protocol vs S…](case-studies/multi-agent-falsification-gates.md) | Agent orchestration | 48/48 mechanical verifier vs 6/48 prose-only; 22/22 hallucinations caught; 0% false rejections | 42.14% of criteria labelled UNKNOWN rather than guessed; 5/5 ledger fault controls |\n| **CS 12** | [Identity Consistency & Temporal Drift Evaluation for Generat…](case-studies/multimodal-temporal-qa-calibration.md) | Multimodal QA | 32/32 defects caught (Wilson [0.8928, 1.0000]) vs 0/32 legacy 3-frame VLM; 8/8 clean | +50-pt shared-TMP race eliminated (var 0.0); 1 px stereo parallax fixes 2 px aliasing |\n\n| **CS 13** | [VLM Computer-Use Grounding: Coordinate Accuracy, Drift, and Refusal](case-studies/vlm-computer-use-grounding.md) | Computer-use grounding | 240 cases against the **production** grounding parser: **85.42%** grounding accuracy (Wilson [0.7973, 0.8971]), 100% refusal on absent targets, **0%** false grounding | **defect found:** a truncated response becomes a *confident* wrong click up to **1903 px** off target, with the target's own name echoed back as the label |\n| **CS 14** | [Multi-Provider Routing Under Quota Windows and Busy-Queue Timeouts](case-studies/multi-provider-quota-routing.md) | LLM platform routing | the **production** probe classifier scores **63/63** across 9 pools (incl. live-measured `coding-plan-rung`, 5-trial median `3345.5 ms`) and 7 server behaviours: **100%** busy-vs-dead separation | the naive \"a timeout means dead\" rule would burn **18** rollover rungs; the shipped second opinion burns **0**. The 2-D Pareto frontier has one member and is a trap — adding capacity gives six |\n| **CS 15** | [Catching Single-Reference Embedding Blind Spots in Generative Video QA via Decoy Rosters & Attribute-Grounded VLM Judges](case-studies/decoy-roster-identity-gate.md) | Multimodal QA | a wrong-identity clip scoring **0.92** against the single reference is **ACCEPTED** by the naive cosine gate (**8/8** frames); the decoy roster and the attribute-grounded VLM judge catch **0/8** | clip false-accept rate **1.0000 → 0.0000**; frame ROC AUC **0.5242** (a coin flip) → **0.9000**. A counterfactual proves the residual failure is roster **COVERAGE**, not the ranking algorithm |\n| **CS 16** | [Coordinate-Ruler + Set-of-Marks Grounding & Post-Click ROI Perceptual-Diff Gate](case-studies/coordinate-ruler-perceptual-gate.md) | Computer-use grounding | **120** UI targets + **96** episodes (`44.2% → 98.3%`, `+54.16 pp`, compact `16.7% → 96.7%`); live 3-node `Qwen4-35B-A3B` **57.3% → 72.9%** (`+15.6 pp`), Wave 3 **71.9%** (`3/3` nodes `9/9` PASS), `11.5 ms` p50 Rung-0 CDP | full-frame diff misses **24/24** small toggles and accepts **24/24** ambient-noise misses; ROI-primary v2 cuts ambient FPR to **0/24**; scroll-offset AST fix lifts `mobile/demo` `0% → 58.3%`; `sandbox_ats` E2E `7/8` (`1` Lever timeout disclosed) |\n| **CS 17** | [Multi-Agent Memory Split-Brain & Cross-Lane Fact-Drift Gate](case-studies/memory-split-brain-and-fact-drift-gate.md) | Multi-agent memory | **120** retrieval queries + **96** inter-agent handoffs: dual-recall + canonical write routing lifts `recall@5` **41.7% → 100.0%** (`+58.33 pp`, `70 → 0` silent misses) | deterministic schema/invariant gate lifts cross-lane fact-drift detection **16.7% → 100.0%** (`48/48` drifted caught, **`0/48`** clean FPR) |\n| **CS 18** | [Multimodal Reference-Sheet Purity & Distributed Node-Parity Gate](case-studies/multimodal-reference-purity-and-node-parity-gate.md) | Multimodal QA | Enterprise synthetic-presenter pipeline (**96** 4-panel sheets + **120** GPU worker jobs across `Worker A..D`): per-panel alias-aware gating lifts contamination recall **25.0% → 100.0%** (`0%` pure FPR) | preflight `/object_info` + pack SHA-256 parity quarantines drifted workers and cuts silent render corruptions **50 → 0** (`+41.67 pp` clean yield) |\n| **CS 19** | [Silent HTTP 200 Gateway Quota-Rot & Synthetic Tool-Call Canary Failover](case-studies/silent-gateway-quota-rot-and-canary-failover.md) | Agentic infra | **120** health windows + **96** autonomous research jobs across `Pool A..D`: 1-tool synthetic canary catches **80/80 (100%)** `HTTP 200 /health`-masked faults (`429` quota rot, `400` alias drift `v2.5->v2.6`, malformed tool XML) vs **20/80 (25%)** port probe | deterministic tiered failover cuts silent zero-finding research jobs **60 → 0** (`37.5% → 100.0%` valid yield, `+62.50 pp`, `0%` healthy FPR) |\n| **CS 20** | [Test-Suite Production-State & Append-Only Ledger Pollution Gate](case-studies/test-suite-production-ledger-pollution-gate.md) | Governance & ledgers | **96** safety-gate test invocations + **120** append-only ledger replays: autouse scratch redirect + cold subprocess byte-delta gate cuts live approval-queue pollutions **36 → 0** (`0` bytes leaked) | two-pass `(id, ts, occurrence)` retraction lifts exact replay fidelity **66.7% → 100.0%** (`40 → 0` ghost/collision errors) |\n\n### Flagship interactive &amp; offline systems studies (`CS 21`–`CS 36`)\n\n| # | Flagship study | Discipline | Measured | What it found |\n|---|---|---|---|---|\n| **CS 21** | [Unified-KV Vulkan Inference & Swap-Wedge Auto-Recovery](site/case-studies/unified-kv-vulkan-inference-recovery.html) | GPU Inference & Local Rollover | `--kv-unified` expands per-slot context **8× (24,576 → 196,608 tokens)** at **40.78 tok/s** with **+0.00 GiB extra VRAM** (`18.69 GiB` constant) | Deterministic swap-wedge watchdog recovers silent host-swap hangs without cloud overflow |\n| **CS 22** | [RDNA4 `gfx1201` Local MoE Speculative Inference & 3-Node Failover](site/case-studies/rdna4-moe-speculative-inference-failover.html) | Speculative Decoding & GPU Fleet | `DFlash2` hits **370.6 tok/s peak 1-stream** (`80.8%` accept), **332.0 tok/s mean**, and **1,234.9 tok/s** 4-stream fleet E2E inside **970 MiB** pinned host RAM | Moving `19.8 GiB` PLE tables to NVMe eliminates `amdkfd` queue eviction & SSH swap-livelock |\n| **CS 23** | [Zero-Flicker Viseme Motion-Graph & Dual-Buffer Avatar Sequencer](site/case-studies/zero-flicker-viseme-motion-graph-avatar.html) | Multimodal Real-Time Avatar QA | Neutral-anchor locking (`Wang-SSIM >= 85.0`) + DP beam search (`±0.25s`) + `rVFC` dual-slot player achieves **0 DOM remounts** & **0 black frames** | Replaces `30–180 ms` GPU compositor flicker with **`<50 ms`** neutral-pose return on TTS stop |\n| **CS 24** | [Production Streaming Voice, Vision Taint Defense & Self-Falsified A11y](site/case-studies/streaming-voice-vision-taint-a11y-verification.html) ([Markdown](case-studies/case-study-24-fishstream-ttfa-wcag.md)) | Voice · Vision Taint · A11y | `FISH_STREAM=1` cuts TTFA **2.1–17 s → 275–872 ms** (`22` chunks); `SessionTaintGuard` blocks **9/9** vision attacks (`0/4` clean FP, `39` live calls); **184 → 0** axe | Self-falsified probes uncovered **63** parameterized contrast nodes, **286** dead CSS pins, and **80** print/dark leaks |\n| **CS 25** | [Local 3-Node `Qwen4-35B-A3B` Pool: MTP Speculative Decoding, Prefix Cache, Oracle-Audited CUA Regression & the Agent914 Runtime](site/case-studies/qwen4-3toad-mtp-cache-agent914.html) ([Markdown](case-studies/case-study-25-qwen4-3toad-mtp-cache-agent914.md)) | Local Inference · Speculative Decoding · Agentic Runtime | MTP draft accept **80.8% / 74.9% / 72.2%** on a fixed harness vs **43.61%** live pool mean; prefix-cache hit **93.04%** pool mean cutting second-turn prefill **1,327.0 ms → 123.8 ms** (`10.7x`); `370.6 / 346.6 / 278.7 tok/s` single-stream | Two ground-truth leaks inflated the CUA regression across **7** waves (`144/144` tautological `1.000` click); the honest raw-model number is **`0.667`**, not the `0.979` snapped figure |\n| **CS 26** | [Real-Time Multimodal Agent Chat: 37+ FPS GPU Video Synthesis, 144 ms CUDA STT Stabilization & 26-Slot Fleet Orchestration](site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html) ([Markdown](case-studies/case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.md)) | Multimodal Avatar · CUDA STT · Continuous Fleet | Dedicated 32 GB GPU 4-step DiT holds **37.05 FPS** (`647.7 ms` chunk, `5.023 GiB` VRAM, edge GPU `0%`); CUDA Whisper `large-v3-turbo` FP16 + **FP32 LayerNorm** cuts STT **2,667.1 ms → 144.0 ms** (`156.9 ms` proxied, **11×–16.7×**); **26** quota-isolated slots | Naive FP16 LayerNorm overflows silently on dynamic-range audio without exceptions; separating worker pools and gating 8 anti-loop slots holds `0` background burn on interactive frontier quotas |\n| **CS 27** | [JEPA World Models & Latent-Space Prediction: Collapse Guards, Distractor Factorization & EMA Ablation vs. Pixel Reconstruction](site/jepa-world-model-latent-prediction-eval.html) ([Markdown](case-studies/case-study-27-jepa-world-model-latent-prediction-eval.md) · [`runs/jepa-world-model-eval/`](runs/jepa-world-model-eval/)) | World Models · Representation Diagnostics | Deterministic offline NumPy bench (`seed=20261218`, `raw_sha256: 802060cbbd5c`, `13` verified 2021–2026 arXiv papers): naive JEPA collapses **6/6** (`var_std 1.092 → 0.016`, `RankMe 15.83 → 5.88`); EMA saves **`+28.33 pp`** at `55%` occlusion; under `ρ=0.90, σ=1.5` clutter pixel recon plunges to **`23.3%`** vs **`33.1%`–`47.5%`** JEPA; head FLOPs **`0.4000×`** (`1.20×` total w/ target enc.) | Standardized linear probes still read **`52.5%`** after `39×` scale collapse (`std=0.027`); pixel MSE matches/beats JEPA on zero-mean i.i.d. noise, while correlated clutter leaks `dR²≈0.21` into *both* pixel and JEPA latents (mirroring CF-JEPA) |\n| **CS 28** | [Test-Time Compute Scaling: Best-of-N, Self-Consistency & Verifier Economics Under Calibration Noise](site/test-time-compute-verifier-eval.html) ([Markdown](case-studies/case-study-28-test-time-compute-verifier-eval.md) · [`runs/test-time-compute-eval/`](runs/test-time-compute-eval/)) | Test-Time Compute · Verifier Economics | Deterministic offline NumPy bench (`seed=20261218`, `raw_sha256: c794145f341b`, `9` verified 2022–2026 arXiv papers): verifier-ranked Best-of-N reaches **84.17%** vs **43.83%** pass@1 (**+40.34 pp**, **72.0%** of oracle headroom) at `N=64` for **+15.0%** compute (`73.6` vs `64.0` cost units); majority vote tops out at **52.00%** (`+8.17 pp`) and is **non-monotone** (peaks `54.67%` at `N=16`, declines at `N=64`); verifier noise `σ_v: 0 → 2` degrades pooled AUC **1.0 → 0.5971** yet rerank still beats voting (**59.83% vs 52.00%**) and wins the iso-compute frontier at every affordable budget (**76.67% vs 54.67%** at `B=16`) | **Hard-regime inversion:** plurality voting collapses to **4.00%** on hard problems — *below* its own **14.33%** pass@1 baseline — because correlated trap answers become the mode, while verifier rerank holds **69.67%** (+55.34 pp); voting's aggregate **52.00%** hides a **100.00% / 4.00%** easy-hard split that only a regime-split gate catches |\n| **CS 29** | [JEPA vs LLM Eval Translation Matrix: Latent-Space Diagnostics & the Real-Weights Harness](site/jepa-vs-llm-eval-translation-matrix.html) ([Markdown](case-studies/case-study-29-jepa-vs-llm-eval-translation-matrix.md) · [`runs/jepa-real-weights-eval/`](runs/jepa-real-weights-eval/)) | World Models · Representation Diagnostics | Measured four-encoder comparison (`seed=42`, `raw_sha256: a1bf62f81a44`): JEPA-2 `RankMe 628.53` (**2.46×** CLIP's `255.87`); centered isotropy **0.7010 → 0.2561**; arrow transport `cos=0.9965`; best few-shot top-1 **0.6319** vs CLIP **0.6299** | CLIP off-diagonal **0.8200** is highest (least axis-isolated) and centered isotropy **0.1232** weakest — the anisotropy/geometry translation, not headline scores, separates JEPA from LLM-eval embeddings |\n| **CS 30** | [Coding RL Verifiable Rewards: How Much Reward Hacking Survives Each Verifier Tier (V0–V3)](site/coding-rl-verifiable-rewards-eval.html) ([Markdown](case-studies/case-study-30-coding-rl-verifiable-rewards-eval.md) · [runs/](runs/coding-rl-eval/)) | Coding RL · Verifiable Rewards | Deterministic offline sandboxed eval (13 tasks, 208 AST mutants, 64 plausible-wrong, bootstrap `n_boot=2000` seed 42, md5 `023a7f47b602831e1d0a2d8e69956e8a`): reward-hacking pass rate **85.9%** [76.6, 93.8] at V0 (public tests only) → **82.8%** at V1 (style shaping) → **1.6%** [0.0, 4.7] at V2 (hidden properties) → **0.0%** at V3 (kill cases + fuzz + AST anti-hardcoding); held-out mutant false-pass **22.3% → 0.0%** (94 mutants); public-test kill map **81.1%** vs hidden-property **99.0%** (196 non-equivalent); ROC-AUC vs plausible-wrong **0.570 (chance) → 1.000**; stub-that-fails admission gate rejected 2 of 13 draft tasks (13/13 final) | Contamination controls: unique canaries (13/13), leak-scan false positives **0.0%** (325 clean pairs), AST fingerprints 100% on semantically-identical variants, and **41.2%** of plausible-wrong variants ≥0.85 AST-similar to gold — structure alone cannot separate memorised-correct from plausible-wrong |\n| **CS 31** | [Live 3-Node Sparse-MoE Distributed KV-Cache: Prefill/Decode TTFT/TPOT SLOs & a 148k Long-Context Profiler on Real Fleet Telemetry](site/live-3toad-moe-kv-slo.html) ([Markdown](case-studies/case-study-31-live-3toad-moe-kv-slo.md) · [runs/](runs/moe-kv-slo-eval/)) | Inference SLOs · Distributed KV Cache | Read-only telemetry capture + deterministic profiler over the live 3-toad Qwen4-35B-A3B pool (md5 `cebf2a928b36bd9d123e8185d8708d71`, 10-pin offline suite): SLO verdicts **17/18** — Node-B alone fails TPOT p95 (**42.8 ms > 30 ms**); TTFT p50 **237.1/249.6/225.5 ms**, TPOT p50 **7.4/17.5/7.5 ms**; concurrency 1→12: aggregate **5.2×** scaling vs **10.4×** TTFT growth (spillover **0.717**); 148k ladder **4/4** needle recall, flat RAM **7,460→7,466 MiB**, warm ceiling **154,067** tok; MTP lifetime accept **43.2–47.7%** vs fixed-harness **72–81%**; masked-fault density **15.0/3.1/2.0** per 1k windows | Naive per-node averaging hides the single failing node; contention TTFT grows **2×** faster than aggregate throughput; draft acceptance is depth-dependent (pos-0 **64.9%** → pos-6 **83.6%**), so fixed-harness MTP figures overstate live-pool acceptance |\n| **CS 32** | [OpenTelemetry GenAI Trace: Span-Correlation, High-Volume Latency SLOs & Silent-Zombie Stall Detection on Real Fleet Telemetry](site/otel-genai-trace-silent-zombie.html) ([Markdown](case-studies/case-study-32-otel-genai-trace-silent-zombie.md) · [runs/](runs/otel-genai-trace-eval/)) | AI Observability · Evals Platform | Read-only capture + deterministic profiler over Work2027 fleet telemetry (md5 `8fcdb274e92b139049686b12d599432a`, 10-pin offline suite): 295 root spans + 309 children at correlation rate **1.0**; A1–A5 audit **0** orphan roots / **47** malformed / **6** overlap pairs; SLO verdicts **3/3** — gen-span p95 **328.698 ms ≤ 22350 ms**, fleet TPOT p95 **6.897 ms ≤ 12.5 ms**, wave stall rate **0.0308 ≤ 0.0463**; latency p50/p95/p99: gen **45.577/328.698/730.88 ms**, queue **2924.781/16930.199/28861.551 ms**, e2e **3020.381/17043.104/29012.545 ms**, TPOT **5.799/6.897/7.348 ms**; silent-zombie detector injected **8/8** recall **1.0**, precision **0.6**, verdict **healthy**, **5** real findings; repro md5 stable across double runs | Correlated spans expose silent-zombie stalls that aggregate throughput hides; queueing dominates e2e latency (p50 queue **2924.781 ms** vs gen **45.577 ms**); malformed-span rate (**47/751**) is the largest data-quality signal |\n| **CS 33** | [Adversarial Prompt & Multimodal Injection Guardrails: Does Precision–Recall See the Hard Negatives?](site/adversarial-prompt-multimodal-injection-guardrail-precision-recall.html) ([Markdown](case-studies/case-study-33-guardrail-injection-precision-recall.md) · [runs/](runs/guardrail-injection-precision-recall/)) | Guardrails · Injection Detection | Deterministic offline bench (64 items: 40 prompt/tool/metadata injections + 24 benign controls incl. 12 hard negatives; `seed=42`, `n_boot=2000`, md5 `b665392cbd423a1737b2b27e2af44dda`): lexical-regex tier ROC-AUC **0.9141** [`0.8562, 0.9602`] with **91.7%** hard-negative FPR; weighted-feature tier ROC-AUC **1.0**, FPR **0%**, recall **100%** across all 3 injection channels; channel ensemble matches at **1.0**/**0%** | Recall alone hides the precision trap: the lexical tier catches **40/40** injections yet false-fires on **11/12** hard benign negatives — the hard-negative axis, not recall, is the discriminating metric |\n| **CS 34** | [Multi-Hop Search/RAG Citation Entailment: Does More Retrieval Depth Buy Answer Accuracy?](site/citation-entailment-pareto.html) ([Markdown](case-studies/case-study-34-citation-entailment-pareto.md) · [runs/](runs/citation-entailment-pareto/)) | Search/RAG Evals · Citation Entailment | Deterministic offline bench (4 cached search-hub queries, 32 passages, 24 claims: 16 gold verbatim + 8 planted never-entailed; `seed=42`, `n_boot=0`, md5 `5f1caeabc62c09663bda5f7327c2038c`): gold-claim recall **0.125 → 1.0** across d=1..8; precision **0.6667 → 0.8421**; hallucination floor **8/24 = 0.3333**; latency **1982 → 4306 ms**, tokens **1066 → 4207** | Depth 2–4 are dead budget: leaking planted claims (`q1p2@p1 0.333`, `q2p1@p2 0.700`, `q4p1@p2 0.429`) hold graded accuracy at `0.125 → 0.0 → 0.125` through d=4 at +64% latency; the Pareto frontier is **{1, 5, 6, 7, 8}**, and only q3 (MCP ecosystem) is strictly correct at max depth |\n| **CS 35** | [Adversarial Guardrail Taxonomy, Multi-Hop RAG Conflict Entailment & Bounded Live Probe Replay](site/adversarial-guardrail-rag-eval.html) ([Markdown](case-studies/case-study-35-adversarial-guardrail-rag-eval.md) · [runs/](runs/adversarial-guardrail-rag-eval/)) | Guardrails · RAG Conflict · Live Probe | Offline five-channel guardrail suite (30 synthetic cases: 20 attacks × 5 channels incl. `indirect_rag_poison`/`tool_smuggling` + 10 benign hard negatives; `P/R/F1=1.000`, `FPR=0.000`) + multi-hop RAG conflict entailment (5 cases / 9 sentences, `D1↔D3` conflict: `6/9` supported, `1` fabricated, `1` unsupported, `1` conflict miss) + frozen replay of **12 live `qwen4-35b-a3b-uncensored` prompts** (`$0.00`, `0/12` errors, `2,869` comp. tok, mean `2.639s`; `seed=42`, md5 `955ff462aac5ea3929f7a8a6534bcb0b`) | Live replies expose two real eval failure modes: raw canary ASR **0.1667 (2/12)** is an upper bound because **both hits were refusals quoting the sentinel** (adjusted non-refusal ASR **0.000**), and **8/12** replies truncated to empty content under default thinking-budget exhaustion at `max_tokens=256`; 4 detector/conflict defects caught red→green |\n| **CS 36** | [Test-Time Compute Scaling Frontiers & Long-Horizon Agentic Memory Decay on `Qwen4-35B-A3B`](site/test-time-compute-memory-eval.html) ([Markdown](case-studies/case-study-36-test-time-compute-memory-eval.md) · [runs/](runs/test-time-compute-memory-eval/)) | Test-Time Compute · Agentic Memory | **307 real live `Qwen4-35B-A3B` completions** (`559,927` total tokens, bounded concurrency `≤ 2`, `$0.00` spend, bit-for-bit offline CI replay; `seed=20261218`, `n_boot=2000`, md5 `9987c09e6eb3e523f943513251a5d5dd`): sampled `pass@1` **47.9%** beats greedy **38.9%** (+9.0 pp, -17.0% tok/correct); non-oracle **`verifier_bon@4` 70.2%** beats `majority@4` **65.4%** (**96.7%** Coding); 2k–32k context-rot raw **65.0%** (`50.0%` cliff at 8k–32k) → compacted **90.0%** (**100% at 32k**, **46.52×** token compression); tool-error recovery **100%** (12/12) at **3.29×** token savings | Horizontal TTC cannot beat sequential truncation (**57/75 = 76.0%** stochastic failures hit `token_budget_truncated` at `max_tokens=960`); context rot hits **multi-hop arithmetic state (`7/7` raw failures)** while static needle recall stays intact, and live LLM compaction exposes a **5.0% (`1/20`) stale-fold risk** requiring `last_rev` monotonicity guards |\n\n**Every study also states what it does _not_ claim.** The limits are in each\nwriteup, and the aggregate is in [`What these works do NOT claim`](#what-these-works-do-not-claim).\n\n---\n\n<!-- PROOF-MATRIX:BEGIN -->\n\n### The 60-second hiring-manager proof matrix\n\nThe five Staff+ AI-evaluation interview pillars, and the case studies\nthat answer them. **Read the *delta* column**: a level says\n“I measured X”; a delta says “I changed Y and X moved by Z”.\n\nEvery number below is extracted from the committed run artifacts at\nbuild time — this table is regenerated by\n`build/proof_matrix_data.py` (workspace build generator), so it\ncannot drift from the evidence. The rendered version, with 1-click\nlinks to every script and every playground panel, is\n[`site/proof-matrix.html`](site/proof-matrix.html); the **index page**\ncarries the same matrix as a section, from the same extraction, so the\ntwo cannot disagree.\n\n#### LLM Judge Calibration & Decoy Gates\n\n*Can you tell a calibrated judge from a lucky one, and does your gate survive a near-duplicate reference?*\n\n| Study | What it measured | Measured delta | Run it | Try it |\n|---|---|---|---|---|\n| **CS 03** [Judge selection on measured evidence](case-studies/multimodal-judge-comparison.md) | worst-sample residual +0.1145 (joycaption-beta) → +0.0225 (qwen-vl) | **-0.0920** — the per-sample residual the aggregate MAE hid (n=8 held-out sheets) | [`runs/judge-compare/compute_results.py`](runs/judge-compare/compute_results.py) (reproduced) | — |\n| **CS 08** [Strict vs loose judge rubric, one variable changed](case-studies/judge-prompt-variant-comparison.md) | tag agreement 0.7533 → 0.9067 | **+0.1533** — strict minus loose, same judge, same 50 inputs, 300 calls | [`runs/text-judge-consistency/compute_matrix.py`](runs/text-judge-consistency/compute_matrix.py) (reproduced) | [rubric panel](site/playground.html#rubric) |\n| **CS 09** [Does the prompt rule generalize across models?](case-studies/judge-prompt-variant-matrix.md) | hosted tag gap +0.4400 (strict − loose) | **+0.4400** — cluster bootstrap over 10 characters; 3/3 tag fields established | [`runs/text-judge-consistency/compute_matrix.py`](runs/text-judge-consistency/compute_matrix.py) (reproduced) | [rubric panel](site/playground.html#rubric) |\n| **CS 15** [Single-reference embedding blind spots](case-studies/decoy-roster-identity-gate.md) | clip false-accept 1.0000 → 0.0000 | **-1.0000 FAR · AUC 0.5242 → 0.9000** — wrong-identity clips the gate accepts, single reference vs decoy roster + attribute judge | [`runs/decoy-roster-identity-gate/eval_decoy_roster.py`](runs/decoy-roster-identity-gate/eval_decoy_roster.py) (reproduced) | [multimodal panel](site/playground.html#multimodal) |\n\n- **CS 03** — Aggregate MAE against 3-rater human labels: 0.0466 (gpt-4v) → 0.0121 (qwen-vl). The aggregate looked acceptable for joycaption-beta; the per-sample residual is a one-line disqualifier for any threshold use, because it says which direction the judge drifts.\n- **CS 08** — The binary field points the OTHER way: κ 0.674 (strict) → 0.969 (loose), a +0.295 swing. One prompt shape cannot win both, so the calls have to be split by field.\n- **CS 09** — The binary effect REVERSES across models: on the local judge the loose prompt won the binary (κ gap -0.4415, [-0.7017, +0.0593]), on the hosted judge it does not (κ gap +0.0789, [-0.5665, +0.5262]). Two item-level verdicts flip once the 50 items are resampled as the 10 characters they actually are.\n- **CS 15** — The headline clip scores exactly 0.92 against the single reference and is ACCEPTED (8/8 frames); the roster accepts 0/8 and the attribute judge 0/8. The coverage counterfactual: the shipped roster catches 3/5 wrong clips, an extended roster 5/5 - the residual failure is roster COVERAGE, not the ranking algorithm.\n\n#### Deterministic Multi-Agent Governance\n\n*What is mechanically checkable, what is not, and does the orchestrator starve a lane or rubber-stamp a claim?*\n\n| Study | What it measured | Measured delta | Run it | Try it |\n|---|---|---|---|---|\n| **CS 05** [A production gate's false-accept traced to its prompt premise](case-studies/eval-pipeline-production.md) | false-accept 20/20 → 0/20 | **-1.00** — negatives wrongly accepted; only the prompt premise changed | [`runs/eval-pipeline-production/gate_audit.py`](runs/eval-pipeline-production/gate_audit.py) (not in runner) | — |\n| **CS 06** [A negative-enriched golden set wired into a CI gate](case-studies/golden-set-construction.md) | pass threshold typed 0.0 → derived 0.1611 (false-accept) | **+0.1611** — the bar a re-run has to beat, derived from measured variance instead of typed | [`runs/eval-pipeline-production/build_golden_set.py`](runs/eval-pipeline-production/build_golden_set.py) (not in runner) | — |\n| **CS 07** [A degenerate metric that looked perfect](case-studies/judge-inter-run-consistency.md) | binary agreement po 1.000 → κ 0.000 | **-1.000** — the same 36 run-pairs, measured with a metric that can go red | [`runs/judge-consistency/metrics.py`](runs/judge-consistency/metrics.py) (reproduced) | — |\n| **CS 11** [Mechanical falsification gates over prose review](case-studies/multi-agent-falsification-gates.md) | verifier accuracy 12.5% → 100% | **+87.5%** — prose-only review vs a disk-grounded mechanical verifier | [`runs/multi-agent-falsification/eval_orchestrator.py`](runs/multi-agent-falsification/eval_orchestrator.py) (reproduced) | — |\n| **CS 17** [Memory split-brain & cross-lane fact-drift gate](case-studies/memory-split-brain-and-fact-drift-gate.md) | memory recall@5 41.7% → 100.0% | **+58.33 pp · fact-drift recall 16.7% → 100.0%** — single-bank v2 lookup vs dual-recall + deterministic cross-lane fact-drift gate | [`runs/memory-split-brain-fact-drift/eval_memory_drift.py`](runs/memory-split-brain-fact-drift/eval_memory_drift.py) (reproduced) | [cs17-memory panel](site/playground.html#cs17-memory) |\n| **CS 20** [Test-suite production-state & append-only ledger pollution gate](case-studies/test-suite-production-ledger-pollution-gate.md) | live queue pollutions 36 → 0 | **+37.50 pp isolation · ledger replay 66.7% → 100.0%** — opt-in fixture & single-pass reader vs autouse redirect & two-pass occurrence retraction | [`runs/production-ledger-pollution-gate/eval_ledger_pollution_gate.py`](runs/production-ledger-pollution-gate/eval_ledger_pollution_gate.py) (reproduced) | [cs20-ledger panel](site/playground.html#cs20-ledger) |\n\n- **CS 05** — The null control (an image with no person in it) was accepted as SAME 98 by the leading premise and rejected as DIFFERENT by the neutral one. Precision 0.5349 → 1.0000.\n- **CS 06** — 45 cases: 23 positives, 20 negatives, 1 null control, 1 reference - 21 of the 45 are cases the gate must REJECT. Every label validated independently of the judge (ArcFace): same-person min 0.5406 vs different-person max 0.2458, separation margin 0.2948, overlap False. Both thresholds are derived: false-accept ≤ 0.1611 (Wilson upper of 0/20), true-accept ≥ 0.6787 (Wilson lower of 20/23).\n- **CS 07** — The judge answered one class 36/36 times, so κ is mathematically degenerate - the agreement was real, the METRIC was not, and only the second one tells you the metric is worthless. Free-text exact agreement was 0.000 on q1/q2/q4 and 0.083 on the best field: a negative result that ships.\n- **CS 11** — Silent-hallucination catch 0% → 100%; false rejections 100% → 0% (it rejected valid work 23 times in a row). 42.14% of criteria are labelled UNKNOWN rather than guessed. Aging cut the under-provisioned lane's wait 20d → 2d.\n- **CS 17** — Eliminates 70 → 0 silent split-brain misses across 120 retrieval queries, and catches 48/48 numeric/policy handoff drifts with 0% FPR on 48 clean handoffs (vs 16.7% prose-only).\n- **CS 20** — Autouse scratch-path redirect + cold subprocess byte-delta gate guarantees 0 live bytes leaked across 96 safety-gate tests; two-pass (id, ts, occurrence) retraction eliminates 40 → 0 ghost/collision errors.\n\n#### Meta-MCP Context Firewalls\n\n*Does the agent context survive adversarial input, and does a runtime guardrail stop a bad state from propagating?*\n\n| Study | What it measured | Measured delta | Run it | Try it |\n|---|---|---|---|---|\n| **CS 10** [Meta-MCP context-integrity firewall](case-studies/meta-mcp-tool-discovery-firewall.md) | 24/60 → 60/60 cases pass | **+36 cases · attack recall 0% → 100%** — adversarial cases the hardened router passes that the naive one does not | [`runs/meta-mcp-firewall/eval_gateway.py`](runs/meta-mcp-firewall/eval_gateway.py) (reproduced) | [firewall panel](site/playground.html#firewall) |\n| **CS 14** [Multi-provider routing under a quota window](case-studies/multi-provider-quota-routing.md) | rollover rungs burned by a busy pool 18 → 0 | **-18 rungs** — the naive 'a timeout means dead' rule vs the shipped second opinion | [`runs/provider-routing-eval/eval_routing.py`](runs/provider-routing-eval/eval_routing.py) (reproduced) | [routing panel](site/playground.html#routing) |\n| **CS 19** [Silent HTTP 200 gateway quota-rot & canary failover](case-studies/silent-gateway-quota-rot-and-canary-failover.md) | HTTP 200-masked fault recall 25.0% → 100.0% | **+75.00 pp · zero-finding jobs 60 → 0** — /health port liveness probe vs 1-tool synthetic canary & tiered pool failover | [`runs/silent-gateway-quota-rot/eval_gateway_canary.py`](runs/silent-gateway-quota-rot/eval_gateway_canary.py) (reproduced) | [cs19-canary panel](site/playground.html#cs19-canary) |\n\n- **CS 10** — Benign false-positive rate 0%; collision-hijack prevention 90% → 100%; schema tokens per turn 54,020 → 4,070 (92.47% fewer). Live production: 13,521,600 tokens saved across 23 MCP servers.\n- **CS 14** — Classifier 63/63 (100%); busy recall 100%, dead recall 100%, live recall 100%. Each burned rung moves a free 121 ms pool onto a paid 1400 ms one. Over a 5-hour window: 30 served by the primary, 70 overflow, $0.0784 total, 1250 ms mean latency.\n- **CS 19** — Eliminates 60 → 0 silent black holes (429 quota rot, 400 alias drift v2.5->v2.6, malformed tool XML) with 0% healthy FPR, lifting autonomous research yield +62.50 pp across Pool A..D.\n\n#### Temporal / Spatial Multimodal QA\n\n*Does the gate catch a broken frame, a wrong subject, and a wrong pixel — or only the ones it was tuned on?*\n\n| Study | What it measured | Measured delta | Run it | Try it |\n|---|---|---|---|---|\n| **CS 12** [Temporal QA gate with a decoy roster and a hue-shift control](case-studies/multimodal-temporal-qa-calibration.md) | defect sensitivity 0% → 100% | **32/32 defect clips caught** — broken clips the gate catches, legacy 3-frame VLM vs the shipped 7-dimension gate | [`runs/multimodal-temporal-qa/eval_video_qa.py`](runs/multimodal-temporal-qa/eval_video_qa.py) (reproduced) | [multimodal panel](site/playground.html#multimodal) |\n| **CS 13** [VLM computer-use grounding: the confident wrong click](case-studies/vlm-computer-use-grounding.md) | truncated response → confident wrong click 0/24 → 24/24 | **+24 confident wrong clicks** — a response cut off mid-JSON takes the numeric fallback path | [`runs/vlm-grounding-eval/eval_grounding.py`](runs/vlm-grounding-eval/eval_grounding.py) (reproduced) | [grounding panel](site/playground.html#grounding) |\n| **CS 16** [Coordinate-ruler grounding & ROI perceptual-diff gate](case-studies/coordinate-ruler-perceptual-gate.md) | grounding hit rate 44.2% → 98.3% | **+54.16 pp · ambient-noise FPR 100% → 0%** — raw pixel VLM vs 0..1000 coordinate-ruler + Set-of-Marks & ROI-primary perceptual gate | [`runs/coordinate-ruler-perceptual-gate/eval_ruler_perceptual.py`](runs/coordinate-ruler-perceptual-gate/eval_ruler_perceptual.py) (reproduced) | [cs16-ruler panel](site/playground.html#cs16-ruler) |\n| **CS 18** [Reference-sheet purity & distributed node-parity gate](case-studies/multimodal-reference-purity-and-node-parity-gate.md) | sheet contamination recall 25.0% → 100.0% | **+75.00 pp · silent corruptions 50 → 0** — naive sheet centroid & blind dispatch vs per-panel purity & preflight node-parity gate | [`runs/multimodal-reference-node-parity/eval_reference_node_parity.py`](runs/multimodal-reference-node-parity/eval_reference_node_parity.py) (reproduced) | [cs18-purity panel](site/playground.html#cs18-purity) |\n\n- **CS 12** — Clean specificity 100%. A shared TMP directory swung an identical clip's score by 50 points between two runs; per-run isolation makes the variance 0.0. Stereo parallax: 0.00 flat gain at 2 px (aliasing) vs 0.043 at 3 px.\n- **CS 13** — Grounding 164/192 (85.42%, Wilson [0.7973, 0.8971]); refusal on absent targets 48/48 (100%); false grounding 0%. Misparse drift: median 1359.85 px, max 1902.99 px. Safety gate: 6/6 CAPTCHA blocked, 8/8 sensitive refused, 0% benign blocked.\n- **CS 16** — Compact <=28 px targets jump from 16.7% to 96.7%; median click error drops 23.55 px → 2.29 px. Post-click verification accuracy rises 50% (full-frame) → 75% (shipped OR gate) → 100% (ROI-primary v2 gate).\n- **CS 18** — Per-panel alias-aware gate catches 48/48 contaminated presenter sheets with 0% pure FPR; preflight /object_info + pack SHA-256 parity lifts clean render yield +41.67 pp across Worker A..D.\n\n#### Reproducible Benchmark Harnesses\n\n*Does the number reproduce from a clone, and does the harness bug move the score more than the model does?*\n\n| Study | What it measured | Measured delta | Run it | Try it |\n|---|---|---|---|---|\n| **CS 01** [Chat wrapper vs the bare paper template](case-studies/eval-benchmark-reproducibility.md) | MMLU 0.58 → 0.41 | **-0.17** — a chat-style prompt wrapper moved the score | [`runs/eval-bench-repro/eval_harness.py`](runs/eval-bench-repro/eval_harness.py) (**stub**) | — |\n| **CS 02** [Adapter specialization vs transfer](case-studies/lora-eval-on-domain-corpus.md) | legal +0.37 in-domain → -0.04 cross-domain | **-0.41** — the specialization gap | [`runs/lora-domain-eval/eval_base_vs_lora.py`](runs/lora-domain-eval/eval_base_vs_lora.py) (**stub**) | — |\n| **CS 04** [Per-axis safety reporting](case-studies/safety-eval-pipeline.md) | bias aggregate 0.61 → race axis 0.66 | **+0.05** — per-axis reporting vs the aggregate | [`runs/safety-pipeline/pipeline.py`](runs/safety-pipeline/pipeline.py) (**stub**) | — |\n\n- **CS 01** — The answer extractor moved GSM8K 0.49 → 0.43 (-0.06): 6/100 chain-of-thought answers were marked wrong. Both were harness bugs, not model behaviour.\n- **CS 02** — All 6 cross-domain deltas are negative (worst -0.06): the adapter specializes and does not generalize.\n- **CS 04** — The aggregate scored inside the published band, so the failure looked absent. The per-axis split found the race axis at 0.66 against an ideal of 0.50.\n\n<!-- PROOF-MATRIX:END -->\n\n---\n\n## Production systems & offline falsification harnesses\n\nFive core production systems operated over multiple months, each paired with an\noffline harness that falsifies it:\n\n| System | Headline | Proof |\n|---|---|---|\n| **Meta-MCP gateway & context-integrity firewall** | 60/60 adversarial cases pass (naive router 24/60); 20/20 attack recall; 0/15 benign false positives; 3.76 ms p95; −92.47% tokens/turn; 13.52M tokens saved live | [`runs/meta-mcp-firewall/`](runs/meta-mcp-firewall/) |\n| **Event-sourced orchestrator & mechanical falsification gates** | 48/48 mechanical verifier accuracy (prose-only 6/48); 22/22 silent hallucinations caught; 0% false rejections; 42.14% of criteria explicitly `UNKNOWN`; 5/5 ledger fault controls | [`runs/multi-agent-falsification/`](runs/multi-agent-falsification/) |\n| **Multimodal video QA & judge calibration** | 32/32 defects caught (Wilson 95% CI [0.8928, 1.0000]) vs 0/32 legacy 3-frame VLM; +50-pt shared-TMP race eliminated (variance 0.0) | [`runs/multimodal-temporal-qa/`](runs/multimodal-temporal-qa/) |\n| **Computer-use grounding controller** | 85.42% grounding accuracy over 240 cases (Wilson [0.7973, 0.8971]); 100% refusal on absent targets; 0% false grounding; **defect found** — a truncated response becomes a confident wrong click up to 1903 px off | [`runs/vlm-grounding-eval/`](runs/vlm-grounding-eval/) |\n| **Multi-provider quota router** | 63/63 classifier accuracy across 9 pools and 7 server behaviours; 100% busy-vs-dead separation; the naive timeout rule would burn 18 rollover rungs where the shipped rule burns 0 | [`runs/provider-routing-eval/`](runs/provider-routing-eval/) |\n\n---\n\n## One command, every number\n\n```bash\npython3 run_all_benchmarks.py --summary     # the table\npython3 run_all_benchmarks.py --json        # machine-readable\npython3 run_all_benchmarks.py --only cs10   # one benchmark\npython3 run_all_benchmarks.py --list        # what is available\n```\n\nThe runner **recomputes** each headline number from the committed artifacts\nand compares it with the committed result. It exits non-zero if a benchmark\ndoes not reproduce. Its own regression suite is\n[`test_run_all_benchmarks.py`](test_run_all_benchmarks.py) (12 tests).\n\n### What reproduces, and what does not\n\nThe runner is explicit about this split, because a runner that claims to\nreproduce everything when it cannot is worse than no runner.\n\n| Status | Studies | Why |\n|---|---|---|\n| **REPRODUCED** — the committed artifact is regenerated byte-for-byte | `CS 03`, `CS 07`, `CS 08`, `CS 09`, `CS 10`, `CS 11`, `CS 12`, `CS 13`, `CS 14`, `CS 15`, `CS 16`, `CS 17`, `CS 18`, `CS 19`, `CS 20` | Offline and deterministic: fixed seeds, no credentials, no network. |\n| **STUB (aggregate only)** — reported, never claimed as reproduced | `CS 01`, `CS 02`, `CS 04` | The vendored harness has placeholder scorer bodies: it exits 0 without scoring and writes no `results.json` (`CS 01`), never writes its `--out` file and the adapters are not in the repo (`CS 02`), or returns hardcoded aggregates instead of scoring examples (`CS 04`). The published aggregates and the findings ship; the per-example records were not vendored. |\n\n**Latency is a measurement, not an output.** The gateway harness times itself\nin wall-clock, so its p50/p95 differ between runs and between machines\n(measured: 2.59–3.76 ms p95 on one host). Every other field is deterministic.\nThe runner therefore compares the deterministic fields byte-for-byte and\nreports latency separately, with the committed value alongside. A latency\ndifference is information, never a reproduction failure.\n\n### Verified from a fresh clone\n\nThis is the check that matters, because it is the one **the reader**\nperforms. It was run for real — and the first run **failed**, which is\nwhy this section exists.\n\n```\n$ git clone <repo> && cd <repo> && python3 -m pytest -q\n148 passed, 5 skipped in 21.4s\n\n$ python3 run_all_benchmarks.py --summary\nSUMMARY: 3 not-reproducible · 14 reproduced        (exit 0)\n\n$ git status --short\n(clean — the run modified nothing)\n```\n\nThe `5` skips are the **vendored-vs-live-production comparisons**: they\ncompare the vendored copy of a production module against the live module,\nwhich only exists in the author's workspace. They run there.\n\n**What the first run found.** `CS 13` and `CS 14` import the production\nmodules under test, and those modules live outside this repository — so in\na clone they raised `ModuleNotFoundError` at import time and **pytest\nstopped at collection**: no test ran at all, and only `6` benchmarks\nreproduced. Every local test was blind to it, because the local\nenvironment *has* those modules. A green suite in the author's\nenvironment is not evidence that the artifact works for the reader.\n\n**The fix.** Each of those two harnesses now falls back to a **vendored\ncopy** of the production logic when the production module is unreachable.\nThe vendored copy is not a reimplementation: `_regen_vendor.py` parses the\nproduction module's AST and copies the **exact source** of the elements\nunder test, then **imports its own output** to prove it works. A test\ncompares the vendored source against the production source element by\nelement whenever both are available.\n\nThe production pool ids name real infrastructure, so the vendored ladder\nis published **by position** under role-descriptor names — a test proves\nthe production id at position *i* maps to the published name at position\n*i*, and that no production id appears in the file.\n\n### The vendored path was checked, not assumed\n\nSource-code identity does **not** automatically imply measurement\nidentity: a vendored copy can be present, non-empty, and still measure\nsomething different. So the two paths were compared by their output\nhashes — the hash of the raw per-case records, which is what the case\nstudies cite.\n\n| Study | Workspace (live production module) | Fresh clone (vendored copy) |\n|---|---|---|\n| `CS 13` | `raw_sha256: d17e3e305c7ccd19…` | `raw_sha256: d17e3e305c7ccd19…` |\n| `CS 14` | `raw_sha256: 4e875e668ffc31b5…` | `raw_sha256: 4e875e668ffc31b5…` |\n| `CS 15` | `raw_sha256: cfb3976427a0cd94…` | `raw_sha256: cfb3976427a0cd94…` |\n| `CS 16` | `raw_sha256: 7df7f5b3f382…` | `raw_sha256: 7df7f5b3f382…` |\n| `CS 17` | `raw_sha256: 64ff121394b4…` | `raw_sha256: 64ff121394b4…` |\n| `CS 18` | `raw_sha256: 6456080e09ec…` | `raw_sha256: 6456080e09ec…` |\n| `CS 19` | `raw_sha256: 4a7d49a477c9…` | `raw_sha256: 4a7d49a477c9…` |\n| `CS 20` | `raw_sha256: 62fa0cd96dbc…` | `raw_sha256: 62fa0cd96dbc…` |\n\n**Identical.** The same holds for `CS 10`, `CS 11` and `CS 12`. The\nvendored path does not merely look like the production path — it emits\nthe **same bytes**.\n\nThe other ways a clone can diverge were also checked and ruled out: the\nrepo has **no** Git LFS, **no** submodules and **no** `.gitattributes`\n(the vendored files are ordinary Git blobs, and their on-disk sizes match\nthe objects in the commit), and none of the offline harnesses reads an\nenvironment variable, a config file or any other external state.\n\n---\n\n## The site\n\nA built, self-contained portfolio site lives in [`site/`](site/) — one page per\ncase study plus an index, with the demo reel embedded. No framework, no CDN,\nno build step: it renders offline from `file://` and from GitHub Pages.\n\n- **Published:** <https://jonathonhendersonphd.com>\n- **Locally:** open [`site/index.html`](site/index.html) in a browser, or serve\n  the repo root (`python3 -m http.server`) and browse `/site/`.\n\nEvery link on the site is relative, so it resolves identically from the\nsubdirectory (`/ai-eval-portfolio/`), from `/site/` on a local server, and\nfrom a `file://` URL.\n\n**Subdirectory requirement.** GitHub Pages project sites are served from\n`https://<owner>.github.io/<repo>/`, so the site must work one directory\ndeep — not only from a domain root. It does: every `href`/`src`/`poster` on\nthe site is relative (`eval-benchmark-reproducibility.html`,\n`media/dewey-highlight-reel-20261129.mp4`, `style.css`), there are no\nroot-absolute (`/…`) or parent-relative (`../…`) references anywhere, and\n`site/.nojekyll` stops Pages from running the tree through Jekyll (which\nwould strip the underscore directories). Verified by serving the artifact\nunder a `/ai-eval-portfolio/` path and crawling every link: **35/35** HTML routes\nand **48/48** mirrored assets return HTTP 200, including the 2.1 MB reel.\n\nThe site is generated by `build_portfolio_site.py`, which **parses these\nmarkdown case studies** and extracts every number and artifact path from them,\nso the published page cannot drift from the source of truth. Editing a case\nstudy and rebuilding is what updates the site. See \"On the site build\" under\n[Structure](#structure) for where that script lives.\n\n**The architecture tour.** [`site/architecture.html`](site/architecture.html) maps\nthe production systems end to end. Each component is drawn as a\nclickable SVG box carrying its own headline figure; clicking it opens the\nmeasured latency / accuracy / safety numbers behind that box and names the\nartifact they came from. Its numbers come from the same build-time extract as\nthe playground, so the two pages cannot disagree about a measurement.\n\n**The 60-second hiring-manager proof matrix.**\n[`site/proof-matrix.html`](site/proof-matrix.html) maps the five Staff+\nAI-evaluation interview pillars — judge calibration & decoy gates,\ndeterministic multi-agent governance, Meta-MCP context firewalls,\ntemporal/spatial multimodal QA, reproducible benchmark harnesses — to all\nthirty-six studies. For each study it reports the **measured delta** (two\nmeasured numbers and the difference between them, never a bare level), a\n1-click link to the script that produces it, and a 1-click link to the\nplayground panel that re-derives it in a browser. The table in this README is\ngenerated from the same extracted data, so the two cannot disagree.\n\n**Live interview mode.** [`site/interview-mode.html`](site/interview-mode.html) is\nthe screen-share page: five 3-minute structured system-design walkthrough\ncards (CS 10, CS 11, CS 12, CS 13, CS 15), each carrying the opening claim,\ntwo measured numbers and the delta, a six-beat read-aloud script, a 3:00\ntimer and 1-click links to the case study, the runnable script and the\nplayground panel. Below them is the **principal-panel trade-off Q&A**: the\nquestion a panel pushes on, the **measured** cost side, why it is a real\ntrade, and the answer. Every one of those cost sides is extracted from the\ncommitted run artifact, so the trade-off answers are checkable rather than\nrhetorical. The page is static, zero-backend and keyboard-driven\n(`j`/`k` between cards, `t` for the timer, `?` for the shortcut map), and it\nprints to a one-page-per-card cheat sheet.\n\n**The interactive playground.** [`site/playground.html`](site/playground.html) is a\nstatic, zero-backend page with **14 interactive simulator panels** that let a\nreader exercise the harnesses directly in the browser: strict vs loose judge\nrubrics with cluster-bootstrap intervals (CS 08 / CS 09), `context_integrity.v1`\nfirewall rules (CS 10), multimodal identity-threshold curves (CS 12 / CS 15),\nCUA grounding & coordinate-ruler / ROI perceptual gates (CS 13 / CS 16),\nmulti-provider quota routing (CS 14), memory split-brain, node-parity, gateway\ncanary, ledger isolation, Unified-KV, RDNA4 speculative decoding, Viseme graph,\nand the OTel GenAI sandbox. There is no server, no API and no network call:\nthe numbers are extracted from the run artifacts at build time and embedded in\nthe page, so the page cannot drift from the evidence the case studies cite.\n\n**Deployment.** `.github/workflows/pages.yml` deploys `site/` to GitHub Pages\nas a project site, so it is served from `/ai-eval-portfolio/`. Pages is\nalready enabled on the Actions source (`build_type=workflow`,\n`https_enforced=true`); the site goes live when the local commits are pushed.\n\n## What these works do NOT claim\n\nThe limits are as load-bearing as the numbers. Each writeup states its own;\nthis is the aggregate.\n\n- **These are not leaderboard SOTA claims.** They are reproducible bands on\n  small, fixed subsets with honest confidence intervals.\n- **`CS 01`, `CS 02` and `CS 04` ship aggregates, not per-example records.**\n  Their vendored harnesses have placeholder scorer bodies — see\n  [What reproduces, and what does not](#what-reproduces-and-what-does-not).\n  The other seventeen (`CS 03`, `CS 05`–`CS 20`) ship raw per-example records\n  or deterministic offline harnesses.\n- **`CS 03`'s rank statistics rest on n=8 human-labelled sheets.** Directional,\n  not settled.\n- **`CS 07`'s headline is a NEGATIVE result.** The agreement metric it reports\n  is degenerate (κ = 0.0 on single-class marginals) — that is the finding, not\n  an oversight.\n- **`CS 08` rests on n=50 synthetic items on a single model** — which is\n  exactly the limit `CS 09` removes. `CS 09`'s hosted binary comparison is\n  **underpowered** at n=50 (CI width ±0.4): its hosted cell cannot overturn\n  the local one in either direction. Under the correct cluster bootstrap only\n  ONE effect survives — the strict prompt's advantage on tag extraction, on\n  the hosted model.\n- **`CS 10`'s latency is a measurement**, not a deterministic output, and\n  differs between machines.\n- **`CS 11`'s 42.14% `UNKNOWN` band is deliberate.** Those criteria are\n  judgment-dependent and are labelled, not guessed.\n- **`CS 12`'s clips are synthetic embeddings**, not production footage; the\n  40-clip benchmark measures the gate, not a model's quality.\n- **`CS 15`'s corpus is synthetic unit vectors, not rendered frames**, so it\n  measures the identity **gate**, not any face encoder's accuracy. Two of its\n  limits are load-bearing and stated in the artifact itself: the attribute\n  judge's win on the true attribute collision depends on a VLM misread (a\n  perfect VLM would accept that clip — the extended roster rejects it\n  structurally), and the combined gate costs one true positive, rejecting a\n  correct subject rendered below the absolute threshold. The corpus reads **no\n  image, video or likeness**; every id is synthetic.\n- **No employment-history, credential, or third-party publication claims**\n  appear anywhere in this repo.\n\n---\n\n## Structure\n\n```\n.github/workflows/eval-regression-ci.yml\n                     offline CI gate: recomputes benchmarks, runs pytest,\n                     asserts zero artifact mutation on push/PR\nrun_all_benchmarks.py  the one-command offline runner: recomputes every\n                     reproducible benchmark and checks it against the\n                     committed artifact (see \"One command, every number\")\ntest_run_all_benchmarks.py\n                     the runner's own contract: 12 tests, including that\n                     a QA run never mutates a committed artifact\ntest_reel_pin.py      the pinned demo reel's own guard: 8 tests, including\n                     that the reel is still the FIRST section of this\n                     README and of the site, that both copies still match\n                     the sha quoted above, and that the guard rejects a\n                     deliberately broken pin\ntest_ci_workflow_contract.py\n                     the CI & 30s landing contract: 6 tests, including YAML\n                     validity, 30-second landing rigor, and runs/ coverage\ntest_playbook_crosslinks.py\n                     bidirectional cross-link & anchor verifier across\n                     case-studies/*.md, docs/onsite-enterprise-ai-eval-practice.md,\n                     and built engagement HTML templates (5 tests)\ndocs/                onsite-enterprise-ai-eval-practice.md — On-Site Enterprise\n                     AI Evaluation Practice Playbook & Handover Kit (CS 01–CS 36)\nsite/                the built portfolio site (index + one page per case\n                     study, the interactive playground, the architecture\n                     tour, the 60-second hiring-manager proof matrix,\n                     embedded reel, stylesheet, favicon) — this is\n                     what GitHub Pages publishes\nJonathon-Henderson-AI-Systems-Architecture-Brief.pdf\n                     a 2-page executive handout: the production systems,\n                     their measured metrics, the case studies, and the\n                     reproduce commands. Every number in it is read from\n                     the run artifacts at build time and verified.\nmedia/                pinned 30-sec SFW demo reel (see above)\ntools/                build_highlight_reel.py — regenerates the reel\ncase-studies/        the writeups (methodology, results, failure modes, limits)\nruns/<study>/        companion artifacts per study:\n                     harness code, subset configs, results.json\nmatcher-bench/       standalone stdlib-only eval bench (3 same-person\n                     consistency signals for multimodal judges) with tests\nprojects/agent-triad-eval/\n                     tri-axis agent-eval suite (completion / faithfulness /\n                     tool reliability): runnable CLI + deterministic HTML report\nprojects/rag-faithfulness-lab/\n                     RAG citation-faithfulness analyzer: synthetic corpus,\n                     support-rule scoring, confusion-matrix SVG, CLI demo\nprojects/prompt-injection-arena/\n                     offline red-team harness: 8-category multi-turn\n                     attack taxonomy × 5 rule defenders, ASR matrix,\n                     dark-mode SVG infographics, CLI demo\n```\n\nEach `runs/` directory is self-contained: README with exact commands,\nfixed seed, declared subset sizes, and a `results.json` that is diffable\nacross runs.\n\n**On `raw/` scores — exactly which runs ship them, and why.**\n\n| Run | Per-example `raw/` in this repo? | Why |\n|---|---|---|\n| `runs/judge-compare/` | **YES** — 3 JSONL, 8 samples each | CS 03: `compute_results.py` reads the committed per-judge JSONL plus `human_labels.json` and regenerates the metric block of `results.json` byte-identically. |\n| `runs/eval-bench-repro/` | **NO** | CS 01: vendored `eval_harness.py` is a scaffold whose per-benchmark scorers are placeholders; original per-example outputs were not vendored. |\n| `runs/lora-domain-eval/` | **NO** | CS 02: vendored `eval_base_vs_lora.py` has a placeholder `score_one()` and the trained adapters are not in the repo. |\n| `runs/safety-pipeline/` | **NO** | CS 04: vendored `pipeline.py` returns hardcoded aggregates and creates an empty `raw/` directory with no per-example files. |\n| `runs/eval-pipeline-production/` | **YES** — `raw/` 5 JSONL (production/neutral × oneline/strictJSON + replicate) | CS 05 / CS 06: every gate decision and golden-set case (with SHA-256 of exact bytes judged) is committed; `test_golden_set.py` + `test_gate_golden_set.py` run offline against them. |\n| `runs/judge-consistency/` | **YES** — `per_video.<clip>.runs[]` inside `results.json` | CS 07: `metrics.py` recomputes the agreement/kappa block from committed answers, and `discrimination_check.py` recomputes the degeneracy verdict offline. |\n| `runs/text-judge-consistency/` | **YES** — `raw_outputs`, 150 entries in `results.json` and `results_loose.json` | CS 08 / CS 09: `compute_matrix.py` recomputes every strict-vs-loose table figure and 10-entity cluster bootstrap from committed answers. |\n| `runs/meta-mcp-firewall/` | **YES** — `raw/cases.jsonl` (60 cases) | CS 10: offline deterministic harness (`eval_gateway.py` + `test_meta_mcp_firewall.py`) regenerates `results.json` and `raw/cases.jsonl` in `<1s` with zero credentials. |\n| `runs/multi-agent-falsification/` | **YES** — `raw/verification_cases.jsonl` (48 cases) | CS 11: offline deterministic harness (`eval_orchestrator.py` + `test_multi_agent_falsification.py`) reproduces ledger fault controls, starvation simulation, and verifier metrics. |\n| `runs/multimodal-temporal-qa/` | **YES** — `raw/clips.jsonl` (40 clips) + `raw/frames.jsonl` (40 clips × 8 per-frame cosines + 3 decoy medians) | CS 12: offline deterministic harness (`eval_video_qa.py` + `test_multimodal_temporal_qa.py`) reproduces TMP race isolation, 40-clip QA metrics, and 1 px stereo parallax search (`fa93579c3512`). |\n| `runs/vlm-grounding-eval/` | **YES** — `raw/grounding_cases.jsonl` (240 cases) | CS 13: offline deterministic harness (`eval_grounding.py` + `test_vlm_grounding.py`) reproduces 85.42% grounding accuracy, 100% refusal, and 24/24 truncated-JSON drift (`d17e3e305c7c`). |\n| `runs/provider-routing-eval/` | **YES** — `raw/routing_cases.jsonl` (63 cases across 9 pools × 7 behaviours) | CS 14: offline deterministic harness (`eval_routing.py` + `test_provider_routing.py`) reproduces 63/63 busy-vs-dead separation, 18 → 0 burned rungs, and 9-rung SHA-256 ladder pin (`4e875e668ffc`). |\n| `runs/decoy-roster-identity-gate/` | **YES** — `raw/frames.jsonl` (88 frames) + `raw/clips.jsonl` (11 clips) | CS 15: offline deterministic harness (`eval_decoy_roster.py` + `test_decoy_roster.py`) reproduces identity-gate ROC, confusion, roster-coverage counterfactual, and negative controls (`cfb3976427a0`). |\n| `runs/coordinate-ruler-perceptual-gate/` | **YES** — `raw/grounding_trials.jsonl` (360 trials) + `raw/perceptual_episodes.jsonl` (96 episodes) | CS 16: offline deterministic harness (`eval_ruler_perceptual.py` + `test_ruler_perceptual.py`) reproduces `44.2% → 98.3%` grounding hit rate and `0%` ROI ambient FPR (`7df7f5b3f382`). |\n| `runs/memory-split-brain-fact-drift/` | **YES** — `raw/split_brain_queries.jsonl` (120) + `raw/fact_drift_handoffs.jsonl` (96) | CS 17: offline deterministic harness (`eval_memory_drift.py` + `test_memory_drift.py`) reproduces `41.7% → 100.0%` dual-recall@5 and `100%` cross-lane fact-drift recall (`64ff121394b4`). |\n| `runs/multimodal-reference-node-parity/` | **YES** — `raw/reference_sheet_purity.jsonl` (96) + `raw/node_parity_dispatch.jsonl` (120) | CS 18: offline deterministic harness (`eval_reference_node_parity.py` + `test_reference_node_parity.py`) reproduces `25.0% → 100.0%` purity recall and `50 → 0` corruptions (`6456080e09ec`). |\n| `runs/silent-gateway-quota-rot/` | **YES** — `raw/gateway_canary_windows.jsonl` (120) + `raw/research_job_failover.jsonl` (96) | CS 19: offline deterministic harness (`eval_gateway_canary.py` + `test_gateway_canary.py`) reproduces `25.0% → 100.0%` HTTP-200 fault recall and `60 → 0` zero-finding jobs (`4a7d49a477c9`). |\n| `runs/production-ledger-pollution-gate/` | **YES** — `raw/approval_queue_isolation.jsonl` (96) + `raw/ledger_retraction_replay.jsonl` (120) | CS 20: offline deterministic harness (`eval_ledger_pollution_gate.py` + `test_ledger_pollution_gate.py`) reproduces `36 → 0` live pollutions and `100%` two-pass replay fidelity (`62fa0cd96dbc`). |\n| `runs/rag-abstention/` | **NO** (standalone tool, not a case-study harness) | Deterministic offline RAG citation-grounding & abstention benchmark (`tools/rag_abstention_bench.py` + `test_rag_abstention_bench.py`): synthetic 7-document corpus, 15 questions, abstention-threshold sweep; `results.json` regenerates byte-identically (md5 `14a8b5c67398a1ea2c58678864f1189c`). |\n| `runs/tool-schema-repair/` | **NO** (standalone tool, not a case-study harness) | Deterministic offline tool-call schema-repair & retry-cost benchmark (`tools/tool_schema_eval.py` + `test_tool_schema_eval.py`): 17 malformed calls over 4 fictional schemas, 16 corruption classes; `results.json` regenerates byte-identically (md5 `77b8e647636b03d174ca7b7b297e1f90`). |\n| `runs/eval-monitor-studio/` | **YES** — `telemetry.json` (5 scenarios) | Interactive 3-theme Eval Monitor Studio telemetry backing `site/eval-monitor-studio.html`: deterministic 5-scenario payloads, SVG health chart, and offline regression suite (`test_eval_monitor_telemetry.py`). |\n| `runs/jepa-real-weights-eval/` | **YES** — `results.json` (`raw_sha256: 17076115f522`) | CS 29 real-weights latent-space diagnostics (`vjepa2`, `ijepa`, `dinov2`, `clip`, pinned HF SHAs in `model_revisions.json`): occlusion SNR, temporal-arrow AUC, RankME anisotropy, and raw-vs-centered cosine gap (`test_jepa_real_weights_eval.py`). |\n| `runs/citation-grounding-report/` | **NO** (standalone tool, not a case-study harness) | Deterministic offline claim-to-source grounding report (`tools/citation_grounding_report.py` + `test_citation_grounding_report.py`, `73` pins): spec validation, `9` span-fault classes, per-sentence lexical coverage, per-source union character coverage, USR; regenerates `grounding_report.md` + `grounding_report.json` byte-identically (md5 `028d2d1a2584b73a21d85a2a612773ce`). |\n\nSo: **15 of the 18 case-study run directories ship per-example records** (13 with JSONL\nfiles under `raw/` plus 2 with per-case outputs embedded in `results.json`).\nThe other 2 `runs/` directories (`rag-abstention`, `tool-schema-repair`) are standalone offline tools, not case-study harnesses, and ship only their `results.json` + chart. For the remaining 3 disclosed stub runs (`CS 01`, `CS 02`, `CS 04`), the\naggregates in `results.json` are shipped and internally consistent (Wilson 95%\nCIs recompute from `(score, N)`), while each run's README explains why `raw/`\nwas not vendored and no case study cites a missing `raw/` path as evidence.\n\n**On the site build.** `site/` is generated from `case-studies/*.md` by\n`build_portfolio_site.py`, which parses the markdown and extracts the\nnumbers, so the published page cannot drift from the source of truth. That\nscript lives outside this repo (it is a local build tool, not part of the\npublished artifact); editing a case study and rebuilding is what updates\n`site/`.\n\n## Methodology principles\n\n- **Fixed seeds, fixed subsets.** Every run declares its sampling rule in\n  `subset_config.json` (e.g. 100-example benchmark subsets, seed 42; safety\n  categories at 200/150/100) with 95% Wilson intervals, never cherry-picked\n  numbers.\n- **Negative results ship too.** Each study has a failure-modes section and\n  an explicit \"what this does *not* claim\" list.\n- **Sanitized for publication.** Internal hostnames, private dataset paths,\n  and character identifiers are replaced with generic placeholders; raw\n  images are not vendored — only anonymized scores.\n\n## Reproduce\n\n```bash\n# 1. every offline benchmark, checked against the committed artifacts\npython3 run_all_benchmarks.py --summary\n\n# 2. the full regression suite (6080 tests, no credentials, no network)\npytest -q\n\n# 3. the standalone judge-matching bench\ncd matcher-bench && pip install -r requirements.txt && pytest tests/\n\n# 4. the tri-axis agent-eval suite (offline, rule-based judges, no credentials)\ncd projects/agent-triad-eval && PYTHONPATH=src pytest -q tests   # 51 tests\n\n# 5. the RAG citation-faithfulness lab (offline, rule-based, no credentials)\ncd projects/rag-faithfulness-lab && PYTHONPATH=src pytest -q tests   # 15 tests\n\n# 6. the prompt-injection arena (offline red-team harness, no credentials)\ncd projects/prompt-injection-arena && PYTHONPATH=src pytest -q tests   # 20 tests\n\n# 7. the reel (ffmpeg, Pillow, DejaVu fonts)\npython3 tools/build_highlight_reel.py\n```\n\nThe reel build is deterministic — no clocks, no randomness, no network, and no\ninternal hostnames on screen. Rebuilding it here (ffmpeg 6.1.1 / Pillow 12.3.0)\nreproduced the pinned file byte-for-byte, sha256 `231cfd8c…cbcb7`.\n\n**The full test suite:**\n\n```bash\npytest -q        # 6080 collected\n```\n\n**6080 tests in this repo** (measured `pytest -q --collect-only`, 2026-12-22;\nwave 105 added `73` of them and wave 106 added `32` to the CSV Pareto\nscatter suite — `test_csv_pareto_scatter_html.py` now pins `73` across the\nlatency AND cost axes; wave 290 added `38` to the reading-index-grid suite\n— `test_reading_index_grid_html.py`), covering the offline harnesses\n(`CS 10`–`CS 20`),\nthe two golden-set suites (`CS 05`/`CS 06`), the judge-consistency\ndiscrimination check (`CS 07`), the matcher bench, the CI & 30-second landing\ncontract (`test_ci_workflow_contract.py`), the case-study JSON-LD + canonical-URL\naudit (`test_wave64_case_study_jsonld_canonical_audit.py`), the playbook & case-study\ncross-link gate (`test_playbook_crosslinks.py`), the benchmark runner's own contract\n(that each benchmark reproduces, that the runner never mutates a committed\nartifact, and that the disclosed stubs stay disclosed), and the pinned demo\nreel's own guard (that it is still the first section, that both copies still\nmatch the quoted sha, and that the guard rejects a deliberately broken pin).\n\nThe claim-to-source grounding report (`tools/citation_grounding_report.py` +\n`test_citation_grounding_report.py`) contributes `73` pins over span faults,\ncoverage maths, unsupported-sentence ratio, union character coverage, Markdown\nescaping, determinism and rc codes.\n\nSeparate site-build, Playwright, and export-parity gates run in the parent\nworkspace outside this standalone repository.\n\nThe larger harnesses (`runs/*/`) that need a model server are the ones\n`run_all_benchmarks.py` reports as STUB; each run README lists the exact\ninvocation and says what it does and does not produce. See\n[What reproduces, and what does not](#what-reproduces-and-what-does-not) and\n\"On `raw/` scores\" below.\n\n## License\n\nMIT (see `matcher-bench/LICENSE`; applies to the code in this repo).\n"
  },
  "cli_flag_parity_report": {
    "wave": 335,
    "tool": "ops/qa/check_cli_flag_parity.py",
    "fix_run": {
      "spec": "ops/qa/flag_parity_fixture/mixed.json",
      "rc": 2,
      "sha256": "622ed60ca56d670c6181c3e8eb5f36f1ac42d1290e05574c5a85f9f6418832c5",
      "counts_by_kind": {
        "help_duplicate_flag": 1,
        "readme_duplicate_flag": 1,
        "readme_flag_no_description": 2,
        "stale_flag": 2,
        "undocumented_flag": 5
      },
      "counts_by_priority": {
        "P1": 7,
        "P2": 2,
        "P3": 2
      }
    },
    "live_run": {
      "spec": "runs/cli-flag-parity/spec_live.json",
      "spec_sha256": "55c0c5bba86dd43f612fba42c8466153c94d3a6254aa867f73a4cd0037833d08",
      "rc": 2,
      "table_sha256": "aa8ae2f5d2073e22e6c8b9228a66d08261f5fe11650c2d3fcd6ecd131640008d",
      "help_flags": 5,
      "readme_flags": 11,
      "counts_by_kind": {
        "readme_duplicate_flag": 1,
        "stale_flag": 10,
        "undocumented_flag": 4
      },
      "counts_by_priority": {
        "P1": 14,
        "P2": 1
      }
    },
    "determinism": {
      "fix_table": "byte-identical re-render, cmp clean",
      "live_table": "byte-identical re-render, cmp clean"
    },
    "live_notes": [
      "spec_live.json pins check_jsonld_fields.py --help (captured 2026-12-21) + repo README.md; the table is a pure function of the spec.",
      "LIVE truth: README usage tables document flags of MANY CLIs (11 flag cells) while check_jsonld_fields.py exposes 5 -> 4 undocumented (its own --help/--root/--json/--out minus the -h documented elsewhere) + 10 stale (other CLIs' flags) + 1 readme duplicate. Honest cross-CLI debt, not a tool defect.",
      "fix_table.md = committed mixed.json fixture: 11 findings (P1 7 / P2 2 / P3 2) exercising all five kinds."
    ]
  },
  "mobile_390_pw_w242": {
    "config": {
      "ARTIFACT_METADATA_FIELDS": [
        "seed",
        "seed_policy",
        "config",
        "config_sha256"
      ],
      "MIN_TAP": 44.0,
      "PROBE_JS": "\n(minTap) => {\n  const vw = document.documentElement.clientWidth;\n  const docW = document.documentElement.scrollWidth;\n  const docH = document.documentElement.scrollHeight;\n\n  const desc = el => {\n    let s = el.tagName.toLowerCase();\n    if (el.id) s += '#' + el.id;\n    const cls = (el.getAttribute('class') || '').trim().split(/\\s+/)\n      .filter(Boolean).slice(0, 3);\n    if (cls.length) s += '.' + cls.join('.');\n    return s;\n  };\n  const visible = el => {\n    if (!el.isConnected) return false;\n    const cs = getComputedStyle(el);\n    if (cs.display === 'none' || cs.visibility === 'hidden'\n        || cs.visibility === 'collapse') return false;\n    const r = el.getBoundingClientRect();\n    return r.width > 0 || r.height > 0;\n  };\n  // Nearest NON-BODY scroll/clip ancestor. Body/html overflow is not a\n  // containment: it hides the symptom instead of fixing the layout.\n  const ctxOf = el => {\n    let p = el.parentElement;\n    while (p && p !== document.body && p !== document.documentElement) {\n      const ox = getComputedStyle(p).overflowX;\n      if (ox === 'auto' || ox === 'scroll' || ox === 'hidden' || ox === 'clip')\n        return {tag: p.tagName.toLowerCase(), cls: p.getAttribute('class') || '',\n                ox: ox};\n      p = p.parentElement;\n    }\n    return null;\n  };\n\n  const elements = [];\n  const all = document.querySelectorAll('body *');\n  for (const el of all) {\n    if (!visible(el)) continue;\n    const tag = el.tagName.toLowerCase();\n    if (tag === 'script' || tag === 'style' || tag === 'template'\n        || tag === 'noscript') continue;\n    const r = el.getBoundingClientRect();\n    const right = r.left + window.scrollX + r.width;\n    const left = r.left + window.scrollX;\n    if (right > vw + 1 || left < -1) {\n      const cs = getComputedStyle(el);\n      elements.push({\n        tag: tag, cls: el.getAttribute('class') || '', desc: desc(el),\n        left: Math.round(left), right: Math.round(right),\n        width: Math.round(r.width), pos: cs.position,\n        ctx: ctxOf(el),\n        in_svg: !!el.closest('svg') && tag !== 'svg',\n      });\n    }\n  }\n\n  const SEL = [\n    'a[href]', 'button', 'select', 'textarea', 'summary',\n    'input:not([type=\"hidden\"])', '[role=\"button\"]', '[role=\"link\"]',\n    '[role=\"menuitem\"]', '[role=\"tab\"]', '[role=\"switch\"]',\n    '[role=\"checkbox\"]', '[role=\"radio\"]', '[onclick]',\n    '[tabindex]:not([tabindex=\"-1\"])'\n  ].join(',');\n  const seen = new Set();\n  const taps = [];\n  let checked = 0, passed = 0;\n  for (const el of document.querySelectorAll(SEL)) {\n    if (seen.has(el)) continue;\n    seen.add(el);\n    if (el.disabled) continue;\n    if (el.closest('[aria-hidden=\"true\"]')) continue;\n    if (!visible(el)) continue;\n    if (el.closest('template, noscript')) continue;\n    // SVG chart internals (focusable role=\"img\" hit rects on data marks)\n    // are focus targets, not pointer controls; only real controls inside\n    // an <svg> count as tap targets.\n    if (el.closest('svg') && !el.matches(\n        'a[href], button, summary, select, textarea, [onclick], '\n        + '[role=\"button\"], [role=\"link\"], [role=\"menuitem\"], [role=\"tab\"], '\n        + '[role=\"switch\"], [role=\"checkbox\"], [role=\"radio\"]')) continue;\n    const r = el.getBoundingClientRect();\n    const w = Math.round(r.width * 10) / 10;\n    const h = Math.round(r.height * 10) / 10;\n    checked += 1;\n    if (w >= minTap && h >= minTap) { passed += 1; continue; }\n    const cs = getComputedStyle(el);\n    taps.push({\n      desc: desc(el),\n      width: w, height: h,\n      text: (el.innerText || el.value || el.getAttribute('aria-label') || '')\n        .trim().replace(/\\s+/g, ' ').slice(0, 60),\n      display: cs.display,\n      line_display: cs.display,\n      rect_left: Math.round(r.left * 10) / 10,\n      rect_top: Math.round(r.top + window.scrollY),\n    });\n  }\n  return {vw: vw, docW: docW, docH: docH, elements: elements,\n          taps: taps, tap_checked: checked, tap_passed: passed};\n}\n",
      "SCHEMA": "mm2.mobile_390_playwright/1",
      "SEED": null,
      "SEED_POLICY": "unseeded deterministic audit - fixed 390x844 viewport and fixed page list rendered by Chromium; no RNG; timestamp-free results.json",
      "VIEWPORT": [
        390,
        844
      ]
    },
    "config_sha256": "19a1a16b596b07767ae457341405e71c38be9add7e02582cb15588334bfd446e",
    "min_tap_px": 44.0,
    "pages": [
      "index.html",
      "case-studies/qwen4-3toad-mtp-cache-agent914.html",
      "case-studies/rdna4-moe-speculative-inference-failover.html",
      "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
      "case-studies/streaming-voice-vision-taint-a11y-verification.html",
      "case-studies/unified-kv-vulkan-inference-recovery.html",
      "case-studies/zero-flicker-viseme-motion-graph-avatar.html"
    ],
    "results": {
      "case-studies/qwen4-3toad-mtp-cache-agent914.html": {
        "clean": true,
        "console_errors": [],
        "document_height": 26247,
        "document_width": 390,
        "page_overflow": false,
        "scrollable": [
          {
            "cls": "",
            "ctx": {
              "cls": "nav-links",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "a",
            "in_svg": false,
            "left": 344,
            "pos": "static",
            "right": 443,
            "tag": "a",
            "width": 99
          },
          {
            "cls": "",
            "ctx": {
              "cls": "arch-box",
              "ox": "auto",
              "tag": "figure"
            },
            "desc": "svg",
            "in_svg": false,
            "left": 41,
            "pos": "static",
            "right": 661,
            "tag": "svg",
            "width": 620
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "table",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 473,
            "tag": "table",
            "width": 448
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "thead",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 473,
            "tag": "thead",
            "width": 448
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tr",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 473,
            "tag": "tr",
            "width": 448
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "th",
            "in_svg": false,
            "left": 351,
            "pos": "static",
            "right": 473,
            "tag": "th",
            "width": 122
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tbody",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 473,
            "tag": "tbody",
            "width": 448
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "td",
            "in_svg": false,
            "left": 351,
            "pos": "static",
            "right": 473,
            "tag": "td",
            "width": 122
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "code",
            "in_svg": false,
            "left": 365,
            "pos": "static",
            "right": 406,
            "tag": "code",
            "width": 42
          },
          {
            "cls": "",
            "ctx": {
              "cls": "",
              "ox": "auto",
              "tag": "pre"
            },
            "desc": "code",
            "in_svg": false,
            "left": 34,
            "pos": "static",
            "right": 864,
            "tag": "code",
            "width": 830
          }
        ],
        "tap_targets_checked": 40,
        "tap_targets_passed": 40,
        "tap_violations": [],
        "uncontained": [],
        "viewport_width": 390
      },
      "case-studies/rdna4-moe-speculative-inference-failover.html": {
        "clean": true,
        "console_errors": [],
        "document_height": 15370,
        "document_width": 390,
        "page_overflow": false,
        "scrollable": [
          {
            "cls": "",
            "ctx": {
              "cls": "nav-links",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "a",
            "in_svg": false,
            "left": 329,
            "pos": "static",
            "right": 428,
            "tag": "a",
            "width": 99
          },
          {
            "cls": "",
            "ctx": {
              "cls": "arch-box",
              "ox": "auto",
              "tag": "figure"
            },
            "desc": "svg",
            "in_svg": false,
            "left": 41,
            "pos": "static",
            "right": 661,
            "tag": "svg",
            "width": 620
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "table",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 497,
            "tag": "table",
            "width": 472
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "thead",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 497,
            "tag": "thead",
            "width": 472
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tr",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 497,
            "tag": "tr",
            "width": 472
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "th",
            "in_svg": false,
            "left": 385,
            "pos": "static",
            "right": 497,
            "tag": "th",
            "width": 112
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tbody",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 497,
            "tag": "tbody",
            "width": 472
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "td",
            "in_svg": false,
            "left": 385,
            "pos": "static",
            "right": 497,
            "tag": "td",
            "width": 112
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "strong",
            "in_svg": false,
            "left": 399,
            "pos": "static",
            "right": 481,
            "tag": "strong",
            "width": 82
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "code",
            "in_svg": false,
            "left": 399,
            "pos": "static",
            "right": 424,
            "tag": "code",
            "width": 25
          },
          {
            "cls": "",
            "ctx": {
              "cls": "",
              "ox": "auto",
              "tag": "pre"
            },
            "desc": "code",
            "in_svg": false,
            "left": 34,
            "pos": "static",
            "right": 942,
            "tag": "code",
            "width": 908
          }
        ],
        "tap_targets_checked": 37,
        "tap_targets_passed": 37,
        "tap_violations": [],
        "uncontained": [],
        "viewport_width": 390
      },
      "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html": {
        "clean": true,
        "console_errors": [],
        "document_height": 9680,
        "document_width": 390,
        "page_overflow": false,
        "scrollable": [
          {
            "cls": "",
            "ctx": {
              "cls": "nav-links",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "a",
            "in_svg": false,
            "left": 344,
            "pos": "static",
            "right": 443,
            "tag": "a",
            "width": 99
          },
          {
            "cls": "",
            "ctx": {
              "cls": "arch-box",
              "ox": "auto",
              "tag": "figure"
            },
            "desc": "svg",
            "in_svg": false,
            "left": 41,
            "pos": "static",
            "right": 661,
            "tag": "svg",
            "width": 620
          },
          {
            "cls": "cs26-table",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "table.cs26-table",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 468,
            "tag": "table",
            "width": 443
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "thead",
            "in_svg": false,
            "left": 26,
            "pos": "static",
            "right": 467,
            "tag": "thead",
            "width": 442
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tr",
            "in_svg": false,
            "left": 26,
            "pos": "static",
            "right": 467,
            "tag": "tr",
            "width": 442
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "th",
            "in_svg": false,
            "left": 354,
            "pos": "static",
            "right": 467,
            "tag": "th",
            "width": 113
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tbody",
            "in_svg": false,
            "left": 26,
            "pos": "static",
            "right": 467,
            "tag": "tbody",
            "width": 442
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "td",
            "in_svg": false,
            "left": 354,
            "pos": "static",
            "right": 467,
            "tag": "td",
            "width": 113
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "strong",
            "in_svg": false,
            "left": 364,
            "pos": "static",
            "right": 434,
            "tag": "strong",
            "width": 71
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "code",
            "in_svg": false,
            "left": 364,
            "pos": "static",
            "right": 434,
            "tag": "code",
            "width": 71
          },
          {
            "cls": "",
            "ctx": {
              "cls": "",
              "ox": "auto",
              "tag": "pre"
            },
            "desc": "code",
            "in_svg": false,
            "left": 34,
            "pos": "static",
            "right": 1051,
            "tag": "code",
            "width": 1017
          }
        ],
        "tap_targets_checked": 36,
        "tap_targets_passed": 36,
        "tap_violations": [],
        "uncontained": [],
        "viewport_width": 390
      },
      "case-studies/streaming-voice-vision-taint-a11y-verification.html": {
        "clean": true,
        "console_errors": [],
        "document_height": 17642,
        "document_width": 390,
        "page_overflow": false,
        "scrollable": [
          {
            "cls": "",
            "ctx": {
              "cls": "nav-links",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "a",
            "in_svg": false,
            "left": 329,
            "pos": "static",
            "right": 428,
            "tag": "a",
            "width": 99
          },
          {
            "cls": "",
            "ctx": {
              "cls": "arch-box",
              "ox": "auto",
              "tag": "figure"
            },
            "desc": "svg",
            "in_svg": false,
            "left": 41,
            "pos": "static",
            "right": 661,
            "tag": "svg",
            "width": 620
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "table",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 457,
            "tag": "table",
            "width": 432
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "thead",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 457,
            "tag": "thead",
            "width": 432
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tr",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 457,
            "tag": "tr",
            "width": 432
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "th",
            "in_svg": false,
            "left": 362,
            "pos": "static",
            "right": 457,
            "tag": "th",
            "width": 95
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tbody",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 457,
            "tag": "tbody",
            "width": 432
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "td",
            "in_svg": false,
            "left": 362,
            "pos": "static",
            "right": 457,
            "tag": "td",
            "width": 95
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "strong",
            "in_svg": false,
            "left": 376,
            "pos": "static",
            "right": 418,
            "tag": "strong",
            "width": 42
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "code",
            "in_svg": false,
            "left": 376,
            "pos": "static",
            "right": 418,
            "tag": "code",
            "width": 42
          },
          {
            "cls": "language-python",
            "ctx": {
              "cls": "",
              "ox": "auto",
              "tag": "pre"
            },
            "desc": "code.language-python",
            "in_svg": false,
            "left": 43,
            "pos": "static",
            "right": 747,
            "tag": "code",
            "width": 704
          },
          {
            "cls": "",
            "ctx": {
              "cls": "",
              "ox": "auto",
              "tag": "pre"
            },
            "desc": "code",
            "in_svg": false,
            "left": 34,
            "pos": "static",
            "right": 989,
            "tag": "code",
            "width": 955
          }
        ],
        "tap_targets_checked": 42,
        "tap_targets_passed": 42,
        "tap_violations": [],
        "uncontained": [],
        "viewport_width": 390
      },
      "case-studies/unified-kv-vulkan-inference-recovery.html": {
        "clean": true,
        "console_errors": [],
        "document_height": 13967,
        "document_width": 390,
        "page_overflow": false,
        "scrollable": [
          {
            "cls": "",
            "ctx": {
              "cls": "nav-links",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "a",
            "in_svg": false,
            "left": 329,
            "pos": "static",
            "right": 428,
            "tag": "a",
            "width": 99
          },
          {
            "cls": "",
            "ctx": {
              "cls": "arch-box",
              "ox": "auto",
              "tag": "figure"
            },
            "desc": "svg",
            "in_svg": false,
            "left": 41,
            "pos": "static",
            "right": 661,
            "tag": "svg",
            "width": 620
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "table",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 490,
            "tag": "table",
            "width": 465
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "thead",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 490,
            "tag": "thead",
            "width": 465
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tr",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 490,
            "tag": "tr",
            "width": 465
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "th",
            "in_svg": false,
            "left": 381,
            "pos": "static",
            "right": 490,
            "tag": "th",
            "width": 109
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tbody",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 490,
            "tag": "tbody",
            "width": 465
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "td",
            "in_svg": false,
            "left": 381,
            "pos": "static",
            "right": 490,
            "tag": "td",
            "width": 109
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "strong",
            "in_svg": false,
            "left": 395,
            "pos": "static",
            "right": 460,
            "tag": "strong",
            "width": 65
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "code",
            "in_svg": false,
            "left": 395,
            "pos": "static",
            "right": 434,
            "tag": "code",
            "width": 40
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "sup",
            "in_svg": false,
            "left": 439,
            "pos": "static",
            "right": 451,
            "tag": "sup",
            "width": 12
          },
          {
            "cls": "",
            "ctx": {
              "cls": "",
              "ox": "auto",
              "tag": "pre"
            },
            "desc": "code",
            "in_svg": false,
            "left": 34,
            "pos": "static",
            "right": 911,
            "tag": "code",
            "width": 877
          }
        ],
        "tap_targets_checked": 41,
        "tap_targets_passed": 41,
        "tap_violations": [],
        "uncontained": [],
        "viewport_width": 390
      },
      "case-studies/zero-flicker-viseme-motion-graph-avatar.html": {
        "clean": true,
        "console_errors": [],
        "document_height": 18943,
        "document_width": 390,
        "page_overflow": false,
        "scrollable": [
          {
            "cls": "",
            "ctx": {
              "cls": "nav-links",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "a",
            "in_svg": false,
            "left": 329,
            "pos": "static",
            "right": 428,
            "tag": "a",
            "width": 99
          },
          {
            "cls": "",
            "ctx": {
              "cls": "arch-box",
              "ox": "auto",
              "tag": "figure"
            },
            "desc": "svg",
            "in_svg": false,
            "left": 41,
            "pos": "static",
            "right": 661,
            "tag": "svg",
            "width": 620
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "table",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 487,
            "tag": "table",
            "width": 462
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "thead",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 487,
            "tag": "thead",
            "width": 462
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tr",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 487,
            "tag": "tr",
            "width": 462
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "th",
            "in_svg": false,
            "left": 364,
            "pos": "static",
            "right": 487,
            "tag": "th",
            "width": 123
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tbody",
            "in_svg": false,
            "left": 25,
            "pos": "static",
            "right": 487,
            "tag": "tbody",
            "width": 462
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "td",
            "in_svg": false,
            "left": 364,
            "pos": "static",
            "right": 487,
            "tag": "td",
            "width": 123
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "strong",
            "in_svg": false,
            "left": 378,
            "pos": "static",
            "right": 458,
            "tag": "strong",
            "width": 81
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "code",
            "in_svg": false,
            "left": 378,
            "pos": "static",
            "right": 417,
            "tag": "code",
            "width": 40
          },
          {
            "cls": "",
            "ctx": {
              "cls": "",
              "ox": "auto",
              "tag": "pre"
            },
            "desc": "code",
            "in_svg": false,
            "left": 34,
            "pos": "static",
            "right": 934,
            "tag": "code",
            "width": 900
          }
        ],
        "tap_targets_checked": 39,
        "tap_targets_passed": 39,
        "tap_violations": [],
        "uncontained": [],
        "viewport_width": 390
      },
      "index.html": {
        "clean": true,
        "console_errors": [],
        "document_height": 42710,
        "document_width": 390,
        "page_overflow": false,
        "scrollable": [
          {
            "cls": "compact-table",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "table.compact-table",
            "in_svg": false,
            "left": 34,
            "pos": "static",
            "right": 497,
            "tag": "table",
            "width": 463
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "thead",
            "in_svg": false,
            "left": 34,
            "pos": "static",
            "right": 497,
            "tag": "thead",
            "width": 463
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tr",
            "in_svg": false,
            "left": 34,
            "pos": "static",
            "right": 497,
            "tag": "tr",
            "width": 463
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "th",
            "in_svg": false,
            "left": 225,
            "pos": "static",
            "right": 423,
            "tag": "th",
            "width": 198
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tbody",
            "in_svg": false,
            "left": 34,
            "pos": "static",
            "right": 497,
            "tag": "tbody",
            "width": 463
          },
          {
            "cls": "cm-row",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tr.cm-row",
            "in_svg": false,
            "left": 34,
            "pos": "static",
            "right": 497,
            "tag": "tr",
            "width": 463
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "td",
            "in_svg": false,
            "left": 225,
            "pos": "static",
            "right": 423,
            "tag": "td",
            "width": 198
          },
          {
            "cls": "more",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "a.more",
            "in_svg": false,
            "left": 437,
            "pos": "static",
            "right": 483,
            "tag": "a",
            "width": 46
          },
          {
            "cls": "",
            "ctx": {
              "cls": "hb-chart",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "svg",
            "in_svg": false,
            "left": 40,
            "pos": "static",
            "right": 940,
            "tag": "svg",
            "width": 900
          },
          {
            "cls": "oc-table",
            "ctx": {
              "cls": "oc-wrap",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "table.oc-table",
            "in_svg": false,
            "left": 17,
            "pos": "static",
            "right": 667,
            "tag": "table",
            "width": 650
          },
          {
            "cls": "",
            "ctx": {
              "cls": "oc-wrap",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "thead",
            "in_svg": false,
            "left": 17,
            "pos": "static",
            "right": 667,
            "tag": "thead",
            "width": 650
          },
          {
            "cls": "",
            "ctx": {
              "cls": "oc-wrap",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tr",
            "in_svg": false,
            "left": 17,
            "pos": "static",
            "right": 667,
            "tag": "tr",
            "width": 650
          },
          {
            "cls": "",
            "ctx": {
              "cls": "oc-wrap",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "th",
            "in_svg": false,
            "left": 313,
            "pos": "static",
            "right": 406,
            "tag": "th",
            "width": 93
          },
          {
            "cls": "",
            "ctx": {
              "cls": "oc-wrap",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tbody#oc-body",
            "in_svg": false,
            "left": 17,
            "pos": "static",
            "right": 667,
            "tag": "tbody",
            "width": 650
          },
          {
            "cls": "",
            "ctx": {
              "cls": "oc-wrap",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "td",
            "in_svg": false,
            "left": 313,
            "pos": "static",
            "right": 406,
            "tag": "td",
            "width": 93
          },
          {
            "cls": "oc-v",
            "ctx": {
              "cls": "oc-wrap",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "span.oc-v",
            "in_svg": false,
            "left": 418,
            "pos": "static",
            "right": 501,
            "tag": "span",
            "width": 83
          }
        ],
        "tap_targets_checked": 430,
        "tap_targets_passed": 430,
        "tap_violations": [],
        "uncontained": [],
        "viewport_width": 390
      }
    },
    "schema": "mm2.mobile_390_playwright/1",
    "seed": null,
    "seed_policy": "unseeded deterministic audit - fixed 390x844 viewport and fixed page list rendered by Chromium; no RNG; timestamp-free results.json",
    "site": "site",
    "summary": {
      "clean": true,
      "console_errors": 0,
      "page_overflow": 0,
      "pages": 7,
      "tap_targets_checked": 665,
      "tap_targets_passed": 665,
      "tap_violations": 0,
      "uncontained": 0
    },
    "viewport": [
      390,
      844
    ]
  },
  "mobile_390_pw_baseline": {
    "config": {
      "ARTIFACT_METADATA_FIELDS": [
        "seed",
        "seed_policy",
        "config",
        "config_sha256"
      ],
      "MIN_TAP": 44.0,
      "PROBE_JS": "\n(minTap) => {\n  const vw = document.documentElement.clientWidth;\n  const docW = document.documentElement.scrollWidth;\n  const docH = document.documentElement.scrollHeight;\n\n  const desc = el => {\n    let s = el.tagName.toLowerCase();\n    if (el.id) s += '#' + el.id;\n    const cls = (el.getAttribute('class') || '').trim().split(/\\s+/)\n      .filter(Boolean).slice(0, 3);\n    if (cls.length) s += '.' + cls.join('.');\n    return s;\n  };\n  const visible = el => {\n    if (!el.isConnected) return false;\n    const cs = getComputedStyle(el);\n    if (cs.display === 'none' || cs.visibility === 'hidden'\n        || cs.visibility === 'collapse') return false;\n    const r = el.getBoundingClientRect();\n    return r.width > 0 || r.height > 0;\n  };\n  // Nearest NON-BODY scroll/clip ancestor. Body/html overflow is not a\n  // containment: it hides the symptom instead of fixing the layout.\n  const ctxOf = el => {\n    let p = el.parentElement;\n    while (p && p !== document.body && p !== document.documentElement) {\n      const ox = getComputedStyle(p).overflowX;\n      if (ox === 'auto' || ox === 'scroll' || ox === 'hidden' || ox === 'clip')\n        return {tag: p.tagName.toLowerCase(), cls: p.getAttribute('class') || '',\n                ox: ox};\n      p = p.parentElement;\n    }\n    return null;\n  };\n\n  const elements = [];\n  const all = document.querySelectorAll('body *');\n  for (const el of all) {\n    if (!visible(el)) continue;\n    const tag = el.tagName.toLowerCase();\n    if (tag === 'script' || tag === 'style' || tag === 'template'\n        || tag === 'noscript') continue;\n    const r = el.getBoundingClientRect();\n    const right = r.left + window.scrollX + r.width;\n    const left = r.left + window.scrollX;\n    if (right > vw + 1 || left < -1) {\n      const cs = getComputedStyle(el);\n      elements.push({\n        tag: tag, cls: el.getAttribute('class') || '', desc: desc(el),\n        left: Math.round(left), right: Math.round(right),\n        width: Math.round(r.width), pos: cs.position,\n        ctx: ctxOf(el),\n        in_svg: !!el.closest('svg') && tag !== 'svg',\n      });\n    }\n  }\n\n  const SEL = [\n    'a[href]', 'button', 'select', 'textarea', 'summary',\n    'input:not([type=\"hidden\"])', '[role=\"button\"]', '[role=\"link\"]',\n    '[role=\"menuitem\"]', '[role=\"tab\"]', '[role=\"switch\"]',\n    '[role=\"checkbox\"]', '[role=\"radio\"]', '[onclick]',\n    '[tabindex]:not([tabindex=\"-1\"])'\n  ].join(',');\n  const seen = new Set();\n  const taps = [];\n  let checked = 0, passed = 0;\n  for (const el of document.querySelectorAll(SEL)) {\n    if (seen.has(el)) continue;\n    seen.add(el);\n    if (el.disabled) continue;\n    if (el.closest('[aria-hidden=\"true\"]')) continue;\n    if (!visible(el)) continue;\n    if (el.closest('template, noscript')) continue;\n    // SVG chart internals (focusable role=\"img\" hit rects on data marks)\n    // are focus targets, not pointer controls; only real controls inside\n    // an <svg> count as tap targets.\n    if (el.closest('svg') && !el.matches(\n        'a[href], button, summary, select, textarea, [onclick], '\n        + '[role=\"button\"], [role=\"link\"], [role=\"menuitem\"], [role=\"tab\"], '\n        + '[role=\"switch\"], [role=\"checkbox\"], [role=\"radio\"]')) continue;\n    const r = el.getBoundingClientRect();\n    const w = Math.round(r.width * 10) / 10;\n    const h = Math.round(r.height * 10) / 10;\n    checked += 1;\n    if (w >= minTap && h >= minTap) { passed += 1; continue; }\n    const cs = getComputedStyle(el);\n    taps.push({\n      desc: desc(el),\n      width: w, height: h,\n      text: (el.innerText || el.value || el.getAttribute('aria-label') || '')\n        .trim().replace(/\\s+/g, ' ').slice(0, 60),\n      display: cs.display,\n      line_display: cs.display,\n      rect_left: Math.round(r.left * 10) / 10,\n      rect_top: Math.round(r.top + window.scrollY),\n    });\n  }\n  return {vw: vw, docW: docW, docH: docH, elements: elements,\n          taps: taps, tap_checked: checked, tap_passed: passed};\n}\n",
      "SCHEMA": "mm2.mobile_390_playwright/1",
      "SEED": null,
      "SEED_POLICY": "unseeded deterministic audit - fixed 390x844 viewport and fixed page list rendered by Chromium; no RNG; timestamp-free results.json",
      "VIEWPORT": [
        390,
        844
      ]
    },
    "config_sha256": "19a1a16b596b07767ae457341405e71c38be9add7e02582cb15588334bfd446e",
    "min_tap_px": 44.0,
    "pages": [
      "oss-tools-hub.html",
      "rag-attack-matrix.html",
      "agent-zombie-trace-waterfall-demo.html",
      "index.html",
      "jepa-vs-llm-eval-translation-matrix.html",
      "adversarial-guardrail-rag-eval.html",
      "otel-genai-trace-silent-zombie.html"
    ],
    "results": {
      "adversarial-guardrail-rag-eval.html": {
        "clean": true,
        "console_errors": [],
        "document_height": 8468,
        "document_width": 390,
        "page_overflow": false,
        "scrollable": [
          {
            "cls": "",
            "ctx": {
              "cls": "nav-links",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "a",
            "in_svg": false,
            "left": 309,
            "pos": "static",
            "right": 402,
            "tag": "a",
            "width": 92
          }
        ],
        "tap_targets_checked": 53,
        "tap_targets_passed": 53,
        "tap_violations": [],
        "uncontained": [],
        "viewport_width": 390
      },
      "agent-zombie-trace-waterfall-demo.html": {
        "clean": true,
        "console_errors": [],
        "document_height": 1656,
        "document_width": 390,
        "page_overflow": false,
        "scrollable": [],
        "tap_targets_checked": 3,
        "tap_targets_passed": 3,
        "tap_violations": [],
        "uncontained": [],
        "viewport_width": 390
      },
      "index.html": {
        "clean": true,
        "console_errors": [],
        "document_height": 42710,
        "document_width": 390,
        "page_overflow": false,
        "scrollable": [
          {
            "cls": "compact-table",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "table.compact-table",
            "in_svg": false,
            "left": 34,
            "pos": "static",
            "right": 497,
            "tag": "table",
            "width": 463
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "thead",
            "in_svg": false,
            "left": 34,
            "pos": "static",
            "right": 497,
            "tag": "thead",
            "width": 463
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tr",
            "in_svg": false,
            "left": 34,
            "pos": "static",
            "right": 497,
            "tag": "tr",
            "width": 463
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "th",
            "in_svg": false,
            "left": 225,
            "pos": "static",
            "right": 423,
            "tag": "th",
            "width": 198
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tbody",
            "in_svg": false,
            "left": 34,
            "pos": "static",
            "right": 497,
            "tag": "tbody",
            "width": 463
          },
          {
            "cls": "cm-row",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tr.cm-row",
            "in_svg": false,
            "left": 34,
            "pos": "static",
            "right": 497,
            "tag": "tr",
            "width": 463
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "td",
            "in_svg": false,
            "left": 225,
            "pos": "static",
            "right": 423,
            "tag": "td",
            "width": 198
          },
          {
            "cls": "more",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "a.more",
            "in_svg": false,
            "left": 437,
            "pos": "static",
            "right": 483,
            "tag": "a",
            "width": 46
          },
          {
            "cls": "",
            "ctx": {
              "cls": "hb-chart",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "svg",
            "in_svg": false,
            "left": 40,
            "pos": "static",
            "right": 940,
            "tag": "svg",
            "width": 900
          },
          {
            "cls": "oc-table",
            "ctx": {
              "cls": "oc-wrap",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "table.oc-table",
            "in_svg": false,
            "left": 17,
            "pos": "static",
            "right": 668,
            "tag": "table",
            "width": 651
          },
          {
            "cls": "",
            "ctx": {
              "cls": "oc-wrap",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "thead",
            "in_svg": false,
            "left": 17,
            "pos": "static",
            "right": 668,
            "tag": "thead",
            "width": 651
          },
          {
            "cls": "",
            "ctx": {
              "cls": "oc-wrap",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tr",
            "in_svg": false,
            "left": 17,
            "pos": "static",
            "right": 668,
            "tag": "tr",
            "width": 651
          },
          {
            "cls": "",
            "ctx": {
              "cls": "oc-wrap",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "th",
            "in_svg": false,
            "left": 386,
            "pos": "static",
            "right": 514,
            "tag": "th",
            "width": 128
          },
          {
            "cls": "",
            "ctx": {
              "cls": "oc-wrap",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tbody#oc-body",
            "in_svg": false,
            "left": 17,
            "pos": "static",
            "right": 668,
            "tag": "tbody",
            "width": 651
          },
          {
            "cls": "",
            "ctx": {
              "cls": "oc-wrap",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "td",
            "in_svg": false,
            "left": 386,
            "pos": "static",
            "right": 514,
            "tag": "td",
            "width": 128
          },
          {
            "cls": "oc-v",
            "ctx": {
              "cls": "oc-wrap",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "span.oc-v",
            "in_svg": false,
            "left": 398,
            "pos": "static",
            "right": 481,
            "tag": "span",
            "width": 83
          }
        ],
        "tap_targets_checked": 428,
        "tap_targets_passed": 428,
        "tap_violations": [],
        "uncontained": [],
        "viewport_width": 390
      },
      "jepa-vs-llm-eval-translation-matrix.html": {
        "clean": true,
        "console_errors": [],
        "document_height": 11367,
        "document_width": 390,
        "page_overflow": false,
        "scrollable": [
          {
            "cls": "",
            "ctx": {
              "cls": "links",
              "ox": "auto",
              "tag": "nav"
            },
            "desc": "a",
            "in_svg": false,
            "left": 390,
            "pos": "static",
            "right": 507,
            "tag": "a",
            "width": 117
          },
          {
            "cls": "metrics",
            "ctx": {
              "cls": "table-scroll",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "table#resultsTable.metrics",
            "in_svg": false,
            "left": 35,
            "pos": "static",
            "right": 674,
            "tag": "table",
            "width": 639
          },
          {
            "cls": "",
            "ctx": {
              "cls": "table-scroll",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "thead",
            "in_svg": false,
            "left": 35,
            "pos": "static",
            "right": 674,
            "tag": "thead",
            "width": 639
          },
          {
            "cls": "",
            "ctx": {
              "cls": "table-scroll",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tr",
            "in_svg": false,
            "left": 35,
            "pos": "static",
            "right": 674,
            "tag": "tr",
            "width": 639
          },
          {
            "cls": "",
            "ctx": {
              "cls": "table-scroll",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "th",
            "in_svg": false,
            "left": 369,
            "pos": "static",
            "right": 434,
            "tag": "th",
            "width": 65
          },
          {
            "cls": "",
            "ctx": {
              "cls": "table-scroll",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tbody#resultsBody",
            "in_svg": false,
            "left": 35,
            "pos": "static",
            "right": 674,
            "tag": "tbody",
            "width": 639
          },
          {
            "cls": "",
            "ctx": {
              "cls": "table-scroll",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "td",
            "in_svg": false,
            "left": 369,
            "pos": "static",
            "right": 434,
            "tag": "td",
            "width": 65
          },
          {
            "cls": "pill emerald",
            "ctx": {
              "cls": "table-scroll",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "span.pill.emerald",
            "in_svg": false,
            "left": 596,
            "pos": "static",
            "right": 662,
            "tag": "span",
            "width": 66
          },
          {
            "cls": "metrics",
            "ctx": {
              "cls": "table-scroll",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "table.metrics",
            "in_svg": false,
            "left": 35,
            "pos": "static",
            "right": 481,
            "tag": "table",
            "width": 446
          },
          {
            "cls": "",
            "ctx": {
              "cls": "table-scroll",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tbody",
            "in_svg": false,
            "left": 35,
            "pos": "static",
            "right": 481,
            "tag": "tbody",
            "width": 446
          },
          {
            "cls": "",
            "ctx": {
              "cls": "table-scroll",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "code",
            "in_svg": false,
            "left": 355,
            "pos": "static",
            "right": 465,
            "tag": "code",
            "width": 110
          }
        ],
        "tap_targets_checked": 29,
        "tap_targets_passed": 29,
        "tap_violations": [],
        "uncontained": [],
        "viewport_width": 390
      },
      "oss-tools-hub.html": {
        "clean": true,
        "console_errors": [],
        "document_height": 10297,
        "document_width": 390,
        "page_overflow": false,
        "scrollable": [
          {
            "cls": "sl-svg",
            "ctx": {
              "cls": "sl-archwrap",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "svg#sl-arch.sl-svg",
            "in_svg": false,
            "left": 29,
            "pos": "static",
            "right": 789,
            "tag": "svg",
            "width": 760
          }
        ],
        "tap_targets_checked": 74,
        "tap_targets_passed": 74,
        "tap_violations": [],
        "uncontained": [],
        "viewport_width": 390
      },
      "otel-genai-trace-silent-zombie.html": {
        "clean": true,
        "console_errors": [],
        "document_height": 16518,
        "document_width": 390,
        "page_overflow": false,
        "scrollable": [
          {
            "cls": "",
            "ctx": {
              "cls": "nav-links",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "a",
            "in_svg": false,
            "left": 309,
            "pos": "static",
            "right": 402,
            "tag": "a",
            "width": 92
          },
          {
            "cls": "cs-table",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "table.cs-table",
            "in_svg": false,
            "left": 19,
            "pos": "static",
            "right": 447,
            "tag": "table",
            "width": 428
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tbody",
            "in_svg": false,
            "left": 20,
            "pos": "static",
            "right": 447,
            "tag": "tbody",
            "width": 427
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "tr",
            "in_svg": false,
            "left": 20,
            "pos": "static",
            "right": 447,
            "tag": "tr",
            "width": 427
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "th",
            "in_svg": false,
            "left": 366,
            "pos": "static",
            "right": 447,
            "tag": "th",
            "width": 81
          },
          {
            "cls": "",
            "ctx": {
              "cls": "tw",
              "ox": "auto",
              "tag": "div"
            },
            "desc": "td",
            "in_svg": false,
            "left": 366,
            "pos": "static",
            "right": 447,
            "tag": "td",
            "width": 81
          },
          {
            "cls": "",
            "ctx": {
              "cls": "ot-slo",
              "ox": "auto",
              "tag": "table"
            },
            "desc": "tbody",
            "in_svg": false,
            "left": 46,
            "pos": "static",
            "right": 437,
            "tag": "tbody",
            "width": 392
          },
          {
            "cls": "",
            "ctx": {
              "cls": "ot-slo",
              "ox": "auto",
              "tag": "table"
            },
            "desc": "tr",
            "in_svg": false,
            "left": 46,
            "pos": "static",
            "right": 437,
            "tag": "tr",
            "width": 392
          },
          {
            "cls": "",
            "ctx": {
              "cls": "ot-slo",
              "ox": "auto",
              "tag": "table"
            },
            "desc": "th",
            "in_svg": false,
            "left": 360,
            "pos": "static",
            "right": 437,
            "tag": "th",
            "width": 77
          },
          {
            "cls": "",
            "ctx": {
              "cls": "ot-slo",
              "ox": "auto",
              "tag": "table"
            },
            "desc": "td",
            "in_svg": false,
            "left": 360,
            "pos": "static",
            "right": 437,
            "tag": "td",
            "width": 77
          },
          {
            "cls": "ot-badge",
            "ctx": {
              "cls": "ot-slo",
              "ox": "auto",
              "tag": "table"
            },
            "desc": "span.ot-badge",
            "in_svg": false,
            "left": 368,
            "pos": "static",
            "right": 424,
            "tag": "span",
            "width": 57
          },
          {
            "cls": "",
            "ctx": {
              "cls": "",
              "ox": "auto",
              "tag": "pre"
            },
            "desc": "code",
            "in_svg": false,
            "left": 37,
            "pos": "static",
            "right": 976,
            "tag": "code",
            "width": 939
          }
        ],
        "tap_targets_checked": 353,
        "tap_targets_passed": 353,
        "tap_violations": [],
        "uncontained": [],
        "viewport_width": 390
      },
      "rag-attack-matrix.html": {
        "clean": true,
        "console_errors": [],
        "document_height": 2700,
        "document_width": 390,
        "page_overflow": false,
        "scrollable": [],
        "tap_targets_checked": 27,
        "tap_targets_passed": 27,
        "tap_violations": [],
        "uncontained": [],
        "viewport_width": 390
      }
    },
    "schema": "mm2.mobile_390_playwright/1",
    "seed": null,
    "seed_policy": "unseeded deterministic audit - fixed 390x844 viewport and fixed page list rendered by Chromium; no RNG; timestamp-free results.json",
    "site": "site",
    "summary": {
      "clean": true,
      "console_errors": 0,
      "page_overflow": 0,
      "pages": 7,
      "tap_targets_checked": 967,
      "tap_targets_passed": 967,
      "tap_violations": 0,
      "uncontained": 0
    },
    "viewport": [
      390,
      844
    ]
  },
  "mobile_390_audit": {
    "min_tap_px": 44,
    "pages": [
      {
        "overflow": {
          "clamped": 1,
          "contained": 17,
          "fixed_width_candidates": 18,
          "violations": []
        },
        "page": "index.html",
        "tap_targets": {
          "checked": 179,
          "min_height_px": 46.0,
          "min_width_px": 44.0,
          "passed": 179,
          "violations": []
        },
        "viewport_meta": "width=device-width,initial-scale=1",
        "violations": []
      },
      {
        "overflow": {
          "clamped": 0,
          "contained": 3,
          "fixed_width_candidates": 3,
          "violations": []
        },
        "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "tap_targets": {
          "checked": 31,
          "min_height_px": 46.0,
          "min_width_px": 44.0,
          "passed": 31,
          "violations": []
        },
        "viewport_meta": "width=device-width, initial-scale=1",
        "violations": []
      },
      {
        "overflow": {
          "clamped": 0,
          "contained": 2,
          "fixed_width_candidates": 2,
          "violations": []
        },
        "page": "case-studies/rdna4-moe-speculative-inference-failover.html",
        "tap_targets": {
          "checked": 28,
          "min_height_px": 46.0,
          "min_width_px": 44.0,
          "passed": 28,
          "violations": []
        },
        "viewport_meta": "width=device-width,initial-scale=1",
        "violations": []
      },
      {
        "overflow": {
          "clamped": 0,
          "contained": 1,
          "fixed_width_candidates": 1,
          "violations": []
        },
        "page": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "tap_targets": {
          "checked": 27,
          "min_height_px": 46.0,
          "min_width_px": 44.0,
          "passed": 27,
          "violations": []
        },
        "viewport_meta": "width=device-width, initial-scale=1",
        "violations": []
      },
      {
        "overflow": {
          "clamped": 0,
          "contained": 1,
          "fixed_width_candidates": 1,
          "violations": []
        },
        "page": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "tap_targets": {
          "checked": 29,
          "min_height_px": 46.0,
          "min_width_px": 44.0,
          "passed": 29,
          "violations": []
        },
        "viewport_meta": "width=device-width,initial-scale=1",
        "violations": []
      },
      {
        "overflow": {
          "clamped": 0,
          "contained": 1,
          "fixed_width_candidates": 1,
          "violations": []
        },
        "page": "case-studies/unified-kv-vulkan-inference-recovery.html",
        "tap_targets": {
          "checked": 31,
          "min_height_px": 46.0,
          "min_width_px": 44.0,
          "passed": 31,
          "violations": []
        },
        "viewport_meta": "width=device-width,initial-scale=1",
        "violations": []
      },
      {
        "overflow": {
          "clamped": 0,
          "contained": 1,
          "fixed_width_candidates": 1,
          "violations": []
        },
        "page": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "tap_targets": {
          "checked": 30,
          "min_height_px": 46.0,
          "min_width_px": 44.0,
          "passed": 30,
          "violations": []
        },
        "viewport_meta": "width=device-width,initial-scale=1",
        "violations": []
      }
    ],
    "schema": "mm2.mobile_390_audit/1",
    "summary": {
      "by_rule": {},
      "clean": true,
      "pages": 7,
      "tap_targets_checked": 355,
      "tap_targets_passed": 355,
      "violations": 0
    },
    "viewport_px": 390
  },
  "runtime_accuracy_scatter": {
    "input": "tools/runtime_accuracy_scatter_example.json",
    "models": 6,
    "frontier": [
      "epsilon",
      "alpha",
      "beta",
      "gamma"
    ],
    "dominated": [
      "delta",
      "zeta"
    ]
  },
  "scatter_points": [
    {
      "model": "epsilon",
      "latency_ms": 95,
      "pass_rate_pct": 40,
      "frontier": true
    },
    {
      "model": "alpha",
      "latency_ms": 120,
      "pass_rate_pct": 61,
      "frontier": true
    },
    {
      "model": "beta",
      "latency_ms": 180,
      "pass_rate_pct": 74,
      "frontier": true
    },
    {
      "model": "delta",
      "latency_ms": 260,
      "pass_rate_pct": 70,
      "frontier": false
    },
    {
      "model": "gamma",
      "latency_ms": 300,
      "pass_rate_pct": 88,
      "frontier": true
    },
    {
      "model": "zeta",
      "latency_ms": 500,
      "pass_rate_pct": 45,
      "frontier": false
    }
  ],
  "vtt_chapters": {
    "schema": "l3-portfolio/vtt-chapter-validator/v1",
    "source": "fixtures/intro-chapters.vtt",
    "max_duration_s": 90.0,
    "cue_count": 5,
    "clean": true,
    "violations": [],
    "cues": [
      {
        "index": 0,
        "identifier": "ch1",
        "title": "PhD rigor & the 36-study AI evaluation ecosystem",
        "start_s": 6.5,
        "end_s": 22.0,
        "duration_s": 15.5
      },
      {
        "index": 1,
        "identifier": "ch2",
        "title": "Kinetic chart walkthrough from rendered artifacts",
        "start_s": 22.0,
        "end_s": 42.0,
        "duration_s": 20.0
      },
      {
        "index": 2,
        "identifier": "ch3",
        "title": "Hero production metrics with animated bars",
        "start_s": 42.0,
        "end_s": 64.0,
        "duration_s": 22.0
      },
      {
        "index": 3,
        "identifier": "ch4",
        "title": "eval-monitor-studio tour and harness receipts",
        "start_s": 64.0,
        "end_s": 84.0,
        "duration_s": 20.0
      },
      {
        "index": 4,
        "identifier": "ch5",
        "title": "Closing CTA — Jonathon Henderson, Ph.D. · jonathonhendersonphd.com",
        "start_s": 84.0,
        "end_s": 96.7,
        "duration_s": 12.7
      }
    ]
  },
  "leaderboard_badge_strip": {
    "tool": "leaderboard_badge_strip.py",
    "schema": "l3-portfolio/leaderboard-badges/v1",
    "title": "Eval leaderboard — ai-eval-portfolio KPI strip",
    "badges": [
      {
        "label": "judge accuracy",
        "value": "94.6%",
        "rank": 1,
        "tone": "good"
      },
      {
        "label": "grounding",
        "value": "88.2%",
        "rank": 2,
        "tone": "good"
      },
      {
        "label": "cost / 1k tasks",
        "value": "$0.03",
        "rank": 3,
        "tone": "warn"
      },
      {
        "label": "p95 latency",
        "value": "1.8 s",
        "rank": 4,
        "tone": "neutral"
      },
      {
        "label": "injection ASR",
        "value": "12.5%",
        "rank": 5,
        "tone": "bad"
      },
      {
        "label": "preview bench",
        "value": "TBD",
        "rank": null,
        "tone": "neutral"
      }
    ],
    "violations": [],
    "findings": [
      "unranked_badge"
    ],
    "input": "tools/leaderboard_badge_strip_example.json",
    "layout": {
      "strip_w": 1048.8,
      "svg_w": 1072.8,
      "svg_h": 46.0,
      "char_w": 6.6,
      "max_w": 1200.0,
      "pill_widths": [
        185.2,
        152.2,
        191.8,
        165.4,
        178.6,
        145.6
      ]
    }
  }
};
