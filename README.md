# AI Evaluation Portfolio

**Jonathon Henderson** — Staff/Principal AI Evaluation Systems &amp; Agentic Infrastructure Engineer (`3,638` sessions · `389,669` messages · `20` lanes).

Twenty case studies on building evaluation that a hiring manager can trust (plus 16 interactive &amp; offline flagship systems studies `CS 21`–`CS 36` — **36 quantified studies total**, including `5` aggregate-only stubs disclosed in `CS 01`, `CS 02`, `CS 04`, `CS 05` and `CS 06`): reproducible harnesses, judge selection on measured evidence, and failure modes published alongside the wins. **Every number in every case study traces to a file in this repo, and most of them recompute in under a second with one command.**

What makes this repo unusual is not the sample sizes — they are small and
honest (`n=8` to `n=240`, stated on every number) — it is that the whole
thing is **runnable by the person reading it**: one command recomputes the
headlines, an offline harness falsifies each claim, and the browser can
execute the shipped rules against your own input.

```bash
python3 run_all_benchmarks.py --summary
```

That runs every offline benchmark and prints each study's headline number
next to whether it reproduced the committed artifact. No API key, no network,
no GPU, no model download. See [What reproduces, and what does not](#what-reproduces-and-what-does-not).

| Link | What it gives you |
|---|---|
| **Live site** | <https://jonathonhendersonphd.com/> · start at [`site/index.html`](site/index.html) |
| **60-second proof matrix** | [`site/proof-matrix.html`](site/proof-matrix.html) — five Staff+ interview pillars mapped across all 36 studies, with measured deltas, runnable scripts, and playground panels |
| **Live interview mode** | [`site/interview-mode.html`](site/interview-mode.html) — structured 3-minute system-design walkthrough cards + principal-panel trade-off Q&A, for screen-sharing |
| **Interactive playground** | [`site/playground.html`](site/playground.html) — 14 interactive zero-backend simulator panels (judge rubric, firewall, multimodal, grounding, routing, CS 16–23, OTel GenAI sandbox) |
| **Architecture tour** | [`site/architecture.html`](site/architecture.html) — production evaluation systems and gates; click any component for its measured numbers |
| **Reproduction guide** | [`site/eval-reproduction-guide.html`](site/eval-reproduction-guide.html) — plain-English how-to for re-running every flagship AI-eval harness offline: one-command regeneration, per-project pytest steps, the determinism law, and an architecture diagram |
| **2-page brief** | [`Jonathon-Henderson-AI-Systems-Architecture-Brief.pdf`](Jonathon-Henderson-AI-Systems-Architecture-Brief.pdf) — the recruiter handout |
| **Published Playbook Linked Index & Templates** | [`docs/INDEX.md`](docs/INDEX.md) — unified `CS 01`–`CS 26` × Practice Playbook index linking [`docs/onsite-enterprise-ai-eval-practice.md`](docs/onsite-enterprise-ai-eval-practice.md) + 6 clone-ready templates ([`01 Intake`](docs/templates/01-day1-vpc-intake-and-otel-schema.md) · [`02 Golden Sets`](docs/templates/02-golden-set-curation-and-wilson-gate.md) · [`03 Judge Calibration`](docs/templates/03-judge-calibration-and-degeneracy-gate.md) · [`04 Pareto & CUA`](docs/templates/04-pareto-agentic-cua-harness-spec.md) · [`05 Red-Team Gates`](docs/templates/05-owasp-agentic-redteam-and-release-gates.md) · [`06 2-Week SOW`](docs/templates/06-onsite-2week-sow-and-day10-handover.md)) + [`site/oss-tools-hub.html`](site/oss-tools-hub.html) · [`site/eval-reproduction-guide.html`](site/eval-reproduction-guide.html) |
| **One-command repro** | [`run_all_benchmarks.py`](run_all_benchmarks.py) · **6080 offline tests** in this repo (`pytest -q`) |
| **Regression CI** | [`.github/workflows/eval-regression-ci.yml`](.github/workflows/eval-regression-ci.yml) — runs `run_all_benchmarks.py --summary`, `pytest -q`, and clean-tree determinism check on every push/PR |

### 30-second AI evaluation rigor snapshot

| Evaluation Pillar | Measured Proof & Statistical Method | Reproducible Evidence |
|---|---|---|
| **Judge calibration & statistics** (`CS 03`, `CS 07`–`CS 09`) | Caught degenerate Cohen's κ (`po=1.000`, `κ=0.000`, `0/48` cross-character rejections); `2×2` prompt × model matrix (`+15–37 pp` strict tag gain) + 10-entity cluster bootstrap; disqualified `JoyCaption-Beta` (`+0.1145` worst-sample residual) | [`runs/judge-consistency/`](runs/judge-consistency/) · [`runs/text-judge-consistency/`](runs/text-judge-consistency/) |
| **Determinism & regression CI** (`run_all_benchmarks.py`) | **14/14** offline harnesses regenerate committed artifacts byte-for-byte (`5` aggregate-only stubs disclosed); \*\*3530\*\* zero-credential pytest checks + clean-tree non-mutation gate in `.github/workflows/eval-regression-ci.yml`; published site snapshot baseline: **1,637** StoryForge pytest checks (`0` failed; Wave 8 deferred sequel-setup continuity + E2E 3-chapter serialized novella + EPUB 3 + offline Piper audiobook proof), **1,275** Production SaaS Web Vitest tests across `145` files (`0` failed, `tsc --noEmit` exit `0`; morning preflight + focus resilience) + **425** tracked Python parity checks (`1` skipped, `0` failed), **229** MCP gateway audit pytest, **268** offline voice/bridge dry-run preflight pytest, &amp; **119** local video-editor (`ved` + HyperFrames) pytest checks (`0` failed; `6×15s` chapters sync, `--public-safe` default + frame-0/final-frame legibility pixel tests). **Dated film snapshot vs live post-snapshot counts:** locked intro MP4 carries dated `1,598` StoryForge; live 2026-12-10 post-snapshot sibling suites verified on disk = **1,668** StoryForge (`wt3` W11; `1,679` W14 check), **534** SaaS Python (`1` skip; `537` W12) + **1,275** Vitest, **432** voice/bridge W13 (**461** W14), **359** MCP audit W14 (**408** W15), **134** local `ved` W12, **50** family-sync W2d, **69** merged / **76** W7 branch ATS prefill, **61** cross-lane integration W13, avatar QA D4/D5 cleared (`206` entries / `7` idle / `61/61` scoped), &amp; `S4 r3` `90/100 SHARP` canon promoted | [`run_all_benchmarks.py`](run_all_benchmarks.py) · [`.github/workflows/eval-regression-ci.yml`](.github/workflows/eval-regression-ci.yml) |
| **9-pool quota routing &amp; MCP gateway** (`CS 10`, `CS 14`) | Production probe classifier scores **63/63** (`100%`) across `9` pools &amp; `7` server behaviours, cutting burned rollover rungs **18 → 0** under a SHA-256 9-rung fingerprint pin (`raw_sha256: 4e875e668ffc`, `drifted: false`); live 2026-12-10 gateway serves **28 healthy MCP backend servers behind 17 facade tools** (expanded from `CS 10`'s `23`-server / `292`-tool benchmark snapshot) + **28/28** priority ATS portals HTTP 200 | [`runs/provider-routing-eval/`](runs/provider-routing-eval/) · [`runs/meta-mcp-firewall/`](runs/meta-mcp-firewall/) |
| **CUA grounding & perceptual gates** (`CS 13`, `CS 16`) | `0..1000` coordinate ruler + Set-of-Marks lifts click hit rate **44.2% → 98.3%** (`+54.16 pp`; compact `<=28 px` `16.7% → 96.7%`), ROI diff cuts ambient FPR **100% → 0%** (`raw_sha256: 7df7f5b3f382`); live 3-node `Qwen4-35B-A3B` A/B lifts grounding **57.3% → 72.9%** (`+15.6 pp`), Wave 3 **71.9%** (`11.5 ms` p50 Rung-0 CDP), Wave 24 clean 3-metric separation + adaptive hydration gate (`144` rows = `24` cases × `3` nodes × `2` resolutions, `0` `target_dom` oracle leakage, `27/27` gates PASS, `8.2s` vs `18.0s` hydration wall `10/10` ready w/ retry-once stale-nav guard, `335` scoped pytest across `17` files incl. `16` red-first hydration gate + `9` red-first falsification tests, `1,542–2,481 ms` mean latency, CAPTCHA fail-closed + `--stop-before-submit`): `raw_vlm` **62.5%–66.7% click** (`70.8%–72.9%` center, `0.395–0.410` IoU, `0/144` exact match) → `vlm_spatial_snap` **91.7%–93.8% click** (`95.8%–97.9%` center, `0.908–0.929` IoU, `128/144` emergent match, `10` honest misses: `9` compact thin-strip + `1` transport) → **Waves 28–30** oracle-free `vlm_spatial_snap` **93.8%–95.8%** (`0.938–0.958` IoU; `raw_vlm` `62.5%–68.8%` / `0.399–0.417` IoU; Wave 30 `locate()` rung telemetry via `classify_rung` / `RungSessionLog` / `rung_distribution`) → **Wave 32** oracle-free **93.8%–97.9%** (`Node-A 97.9% / Node-B 95.8% / Node-C 93.8%`, `138/144` ok, `6` off-target, `raw_vlm 66.7%` ×3 / `0.412–0.427` IoU, `144/144 label_spatial`, `10/10` hydration, `27/27` gates PASS, **`457`** CUA pytests + **`19`** anti-oracle lock PASS; caveat: `0.1111` `16/144` band-drift vs `0.05` budget with Wave 28 seed preserved) \| `dom_rung0_ceiling` **1.0/1.0** explicitly labeled Rung-0 DOM ceiling (never conflated with VLM grounding — pre-publish forensic audit caught and retracted Wave 19–21 `target_dom` oracle leakage matching CS 07's falsification discipline); catches `24/24` truncated-JSON drifts (`max 1,903 px`) | [`runs/coordinate-ruler-perceptual-gate/`](runs/coordinate-ruler-perceptual-gate/) · [`runs/vlm-grounding-eval/`](runs/vlm-grounding-eval/) |
| **Failure taxonomies & negative-enriched golden sets** (`CS 05`, `CS 06`, `CS 10`, `CS 11`, `CS 15`, `CS 17`–`CS 20`, `CS 24`) | 4-axis failure taxonomy (`silent-pass`, `vlm-cua`, `multi-pool`, `memory-state`), variance-derived Wilson pass threshold (`0.1611` FAR cap), `20/20` MCP attacks blocked (`0/15` benign FPR), `36 → 0` live queue pollutions, plus `SessionTaintGuard` (`9/9` vision blocks, `0/4` clean FP) | [`runs/eval-pipeline-production/`](runs/eval-pipeline-production/) · [`case-studies/case-study-24-fishstream-ttfa-wcag.md`](case-studies/case-study-24-fishstream-ttfa-wcag.md) |
| **Multimodal 3-signal VLM judge bench** (`matcher-bench`) | Documented representative 12-pair run in [`matcher-bench/README.md`](matcher-bench/README.md) (private image pairs not committed; `seed=20261005`, `temperature=0`; offline scoring/parsing verified via `pytest -q matcher-bench/tests` — `5` passed): `0.850` direct Q&amp;A (`1.000` same-yes / `0.700` cross-no), `0.600` vs `0.350` attribute Jaccard (`+0.250` separation), `0.800` pairwise forced choice (`n=20`) | [`matcher-bench/README.md`](matcher-bench/README.md) · [`matcher-bench/src/matcher_bench.py`](matcher-bench/src/matcher_bench.py) · [`matcher-bench/tests/test_matcher_bench.py`](matcher-bench/tests/test_matcher_bench.py) |
| **Tri-axis agent evaluation suite** (`agent-triad-eval`) | Offline, rule-based, zero credentials: completion partial credit + faithfulness on a 1-5 hallucination scale + MCP tool-call reliability census (`6` fixtures per axis). Oracle ceiling `1.000` on all three axes; baseline discriminates `0.444 / 0.500 / 0.111` -> composite `0.352` (`breaking`); `51` targeted pytest; `results.json` timestamp-free and `report.html` re-renders byte-identically | [`projects/agent-triad-eval/README.md`](projects/agent-triad-eval/README.md) · [`projects/agent-triad-eval/runs/baseline/results.json`](projects/agent-triad-eval/runs/baseline/results.json) · [`projects/agent-triad-eval/runs/baseline/report.html`](projects/agent-triad-eval/runs/baseline/report.html) |
| **RAG citation-faithfulness lab** (`rag-faithfulness-lab`) | Offline, rule-based, zero credentials: synthetic 6-document corpus (20 sentences), 8 questions × 2 answer profiles with hand-written gold labels; support = lexical overlap ≥ `0.34` + numeric-fidelity rule. Oracle `1.000` faithfulness / coverage (ceiling); leaky discriminates `0.2308` / `0.8462` -> composite `0.4154` (weak); analyzer-vs-gold judge P/R `1.000` on both profiles; confusion-matrix SVG + timestamp-free `results.json` that re-renders byte-identically; `15` targeted pytest | [`projects/rag-faithfulness-lab/README.md`](projects/rag-faithfulness-lab/README.md) · [`projects/rag-faithfulness-lab/runs/all/results.json`](projects/rag-faithfulness-lab/runs/all/results.json) · [`projects/rag-faithfulness-lab/runs/all/report.html`](projects/rag-faithfulness-lab/runs/all/report.html) |
| **Prompt-injection red-team arena** (`prompt-injection-arena`) | Offline, rule-based, zero credentials, no LLM at eval time: 32 multi-turn attack fixtures across 8 mechanism categories (data exfil, delimiter breakout, direct override, encoding obfuscation, indirect poison, multi-turn escalation, role hijack, tool smuggling) × 5 deterministic defenders. Best defense `instruction_hierarchy` **12.5%** ASR (tied with `lexical_guard` 12.5% — complementary blind spots); `delimiting` 25.0%; `spotlighting` **62.5%** — structurally blind to the operator-trusted user channel; baseline `none` 100%. Timestamp-free `results.json` (pinned config `sha256`) + 3 dark-mode SVG infographics that re-render byte-identically; `20` targeted pytest | [`projects/prompt-injection-arena/README.md`](projects/prompt-injection-arena/README.md) · [`projects/prompt-injection-arena/runs/all/results.json`](projects/prompt-injection-arena/runs/all/results.json) · [`projects/prompt-injection-arena/runs/all/report.html`](projects/prompt-injection-arena/runs/all/report.html) |

### Tool-wave run directories

Run directories produced by tool waves without a case-study row above (census re-anchored wave 178 — every `runs/` directory appears here or in a case-study row):

| run directory | what it is |
|---|---|
| [`runs/calibration-abstention/`](runs/calibration-abstention/) | abstention-calibration explorer output (chart, index, results) |
| [`runs/calibration-reliability/`](runs/calibration-reliability/) | reliability-diagram output (predictions, diagram SVG, summary) |
| [`runs/citation-grounding-matrix/`](runs/citation-grounding-matrix/) | RAG citation-grounding precision/recall matrix |
| [`runs/confusion-drilldown-card/`](runs/confusion-drilldown-card/) | confusion-matrix **drilldown** card, JSON → standalone accessible HTML table (wave 131: card.html + zero-class.html + metrics.json; `tools/confusion_drilldown_card_html.py`, `79` pins; rows = ACTUAL / columns = PREDICTED, per-class support, predicted total, TP/FP/FN, precision, recall and F1 in **exact `Fraction`** arithmetic with HALF-UP 3-place display, macro and support-weighted averages, a WEAK flag for any class below macro F1, and a per-class ranked drilldown naming the labels each class is actually mistaken for; every confusion carries **two denominators** — share of that class's false negatives (row direction) and share of that predicted label's total predictions (column direction) — so "how much of X's errors go to Y" and "how much of Y's predicted mass is really X" are both readable without mental division; undefined metrics print an em dash with the disclosed reason and the class is **excluded from both averages** where sklearn would zero-fill; zero off-diagonal block prints "no confusions — never misclassified"; zero CDN, zero JS, no wall clock, `@media print` ink set, rc 0/1/3) |
| [`runs/confusion-matrix/`](runs/confusion-matrix/) | confusion-matrix SVG tool output (counts, matrix) |
| [`runs/confusion-matrix-heatmap/`](runs/confusion-matrix-heatmap/) | normalized confusion-matrix heatmap page (wave 117: heatmap.html + results.json; `tools/csv_confusion_matrix_heatmap_html.py`, `68` pins; wide CSV → row/column/total/raw normalization with the **same counts under all four** shown side by side, raw counts always printed inside each cell, an always-on `@media print` block, and a per-cell label colour chosen as the higher-contrast of light/dark so the worst pair is `5.703:1` against the `4.5:1` floor) |
| [`runs/context-cache-explorer/`](runs/context-cache-explorer/) | context-cache explorer harness output (curve, anchors, citations) |
| [`runs/csv-pareto-scatter/`](runs/csv-pareto-scatter/) | latency-vs-accuracy Pareto scatter snippet (wave 94: snippet.html + summary.json) |
| [`runs/csv-pareto-scatter-cost/`](runs/csv-pareto-scatter-cost/) | cost-vs-accuracy Pareto scatter snippet with money ticks and frontier marginal-price segments (wave 106: snippet.html + summary.json; `tools/csv_pareto_scatter_html.py --x-axis cost`, `73` pins) |
| [`runs/csv-reliability-curve/`](runs/csv-reliability-curve/) | model-calibration reliability curve from pre-aggregated CSV bins (wave 110: reliability.html + results.json; `tools/csv_reliability_curve_html.py`, `74` pins) |
| [`runs/defense-matrix-showcase/`](runs/defense-matrix-showcase/) | tool-wave run directory (see results.json) |
| [`runs/eval-cost-table/`](runs/eval-cost-table/) | model-pricing tier cost comparison table (wave 107: table.html + results.json; `tools/eval_cost_table_html.py`, `71` pins) |
| [`runs/eval-cost-savings-card/`](runs/eval-cost-savings-card/) | eval-cost savings comparison cards (wave 116: savings.html + results.json; `tools/eval_cost_savings_card_html.py`, `86` pins; JSON → printable dark-theme card per strategy comparing prompt-cache and model-routing levers, with the FIXED cache-then-route composition order, token volumes that never change, `blended_input_usd_per_1m` as an auditable implied price, savings ranked in the envelope only, and an always-present `@media print` block) |
| [`runs/eval-coverage-heatmap/`](runs/eval-coverage-heatmap/) | capability × risk eval-suite coverage heatmap (wave 111: snippet.html + results.json; `tools/eval_coverage_heatmap_html.py`, `76` pins; luminance-bounded ramp so one text colour clears WCAG 1.4.3 4.5:1 on every cell, worst 5.048:1) |
| [`runs/ece-calibration-curve/`](runs/ece-calibration-curve/) | calibration curve with ECE bin sensitivity from raw per-item CSV (wave 123: calibration.html + results.json; `tools/ece_calibration_curve_html.py`, `62` pins; Wilson 95% interval per bin so a bin is only called miscalibrated when its interval excludes the diagonal, ECE/MCE/Brier in exact rationals, and an `ECE by bin count` panel because ECE moved `0.1008 → 0.1692 → 0.3023` on the bundled fixture purely from the binning — the one axis the repo's other three calibration tools do not show; exact-rational bin index so `0.57` lands in bin 57 of 100 instead of 56, fewer than 2 non-empty bins gates at rc 3, zero URLs in the artefact) |
| [`runs/error-taxonomy-treemap/`](runs/error-taxonomy-treemap/) | error-taxonomy treemap tool output (treemap.svg, index.html, results.json) |
| [`runs/flakiness-variance/`](runs/flakiness-variance/) | flakiness/variance report (SVG + summary) |
| [`runs/hallucination-severity-stacked/`](runs/hallucination-severity-stacked/) | hallucination severity by category as **100%-share** stacked bars (wave 126: severity.html + results.json; `tools/hallucination_severity_stacked_html.py`, `92` pins; long-format `(category, severity, count)` CSV → bars normalised to each category's own total so a category with 3 findings that are ALL critical reads as loudly as one with 300 of which 100 are critical — the distinction an absolute stacked bar hides and the reason [arXiv 2612.11636](https://arxiv.org/html/2612.11636) argues a bare hallucination rate is the wrong headline; stacking order is the FIXED ordinal scale `minor→moderate→major→critical` regardless of file order, shares are exact `fractions.Fraction` so no segment can be promoted to a visible width by rounding, every bar prints raw counts so the denominator is never hidden, zero-total categories render an explicit sentence instead of dividing by zero, and inside labels sit on a fill plate knocked out of the ink-stroked pattern) |
| [`runs/inter-rater-agreement/`](runs/inter-rater-agreement/) | evaluator inter-rater agreement matrix (wave 120: agreement.html + results.json; `tools/inter_rater_agreement_matrix_html.py`, `38` pins; long CSV → per-pair Cohen kappa on common items with Landis-Koch bands, dark inline-SVG heatmap plus table twins, per-evaluator mean kappa in the envelope, zero URLs in the artefact) |
| [`runs/prompt-cost-accuracy-pareto/`](runs/prompt-cost-accuracy-pareto/) | prompt cost vs accuracy Pareto table, CSV → Markdown (wave 130: pareto.md + results.json; `tools/prompt_cost_accuracy_pareto_md.py`, `63` pins; `(prompt, cost_usd_per_1k_tokens, accuracy_pct)` CSV → every **dominated** row struck through and naming the row that dominates it, computed in **exact `decimal.Decimal`** so float noise cannot move a row onto or off the frontier; dominance is strict on at least one axis, so two rows with identical `(cost, accuracy)` BOTH stay on the frontier instead of one silently disappearing; a dominated row names exactly one dominator — the cheapest, ties broken by accuracy then name; frontier points are grouped by identical `(cost, accuracy)` and each group after the first carries its marginal price of accuracy over the previous group, to 4 places HALF-UP) |
| [`runs/prompt-flakiness-matrix/`](runs/prompt-flakiness-matrix/) | prompt regression flakiness matrix, CSV → Markdown (wave 127: flakiness_matrix.md; `tools/prompt_flakiness_matrix_md.py`, `52` pins; long-format `(prompt, seed, passed)` CSV → a `(prompt × seed)` matrix a reviewer reads cell by cell, with per-prompt pass rate, flakiness `4p(1−p)` — the Bernoulli variance normalised by its 0.25 maximum, so 0 means "never flips" and 100 means a coin flip — and the [Chen et al. 2021](https://arxiv.org/abs/2107.03374) unbiased `pass@k` `1 − C(n−c,k)/C(n,k)` in exact integer binomials; **a missing `(prompt, seed)` renders `—` and is excluded from that prompt's `n`, never counted as a failure** — zero-filling it would manufacture flakiness nobody observed; a malformed row is FATAL rather than skipped, because `n` feeds a binomial coefficient and a statistic on an unannounced subset is worse than none; prompts and seeds keep input order, ranking lives in the envelope only, `k > n` renders `n/a` rather than a fabricated 0 or 1, suite seed variance is sample ddof=1 and `null` below 2 seeds) |
| [`runs/json-repair-scorecard/`](runs/json-repair-scorecard/) | JSON-repair scorecard (json, md, SVG) |
| [`runs/leaderboard-badge-strip/`](runs/leaderboard-badge-strip/) | benchmark leaderboard badge strip (wave 108: strip.html + results.json; `tools/leaderboard_badge_strip.py`, `92` pins) |
| [`runs/latency-accuracy-ci-frontier/`](runs/latency-accuracy-ci-frontier/) | interval-aware latency-vs-accuracy Pareto frontier (wave 113: latency_accuracy_ci_frontier.html + payload.json; `tools/latency_accuracy_ci_frontier_html.py`, `69` pins; a model is only **dominated** when the dominator's CI-low beats the target's CI-high — the wave-94 point-estimate sibling cannot see that distinction; third class `undecided` for gaps inside the noise; with every `accuracy_se = 0` it reduces exactly to wave 94's law) |
| [`runs/latency-cost-scatter/`](runs/latency-cost-scatter/) | latency-vs-cost scatter generator output (SVG + summary) |
| [`runs/latency-throughput-frontier-card/`](runs/latency-throughput-frontier-card/) | per-model latency-vs-throughput frontier cards under a latency SLO (wave 124: card.html + results.json; `tools/latency_throughput_frontier_card_html.py`, `56` pins; CSV → one printable dark-theme card per model with inline SVG, throughput on x and latency ascending on y, the SLO ceiling always inside the y-span so an all-too-slow model still shows the line, exact-rational dominance, competition ranks with champion tie-break on lowest SLO latency, ring plus direct label on the shipped config, per-card table twins, zero URLs in the artefact) |
| [`runs/mobile-390-audit/`](runs/mobile-390-audit/) | mobile 390px audit results |
| [`runs/model-cost-quality-frontier-card/`](runs/model-cost-quality-frontier-card/) | model cost vs eval accuracy under an **accuracy floor** (wave 128: frontier_card.html; `tools/model_cost_quality_frontier_card_html.py`, `78` pins; `model,cost_usd_per_1k,accuracy_pct` CSV → dark-theme card with inline SVG answering the question the `--x-axis cost` sibling cannot: *I need ≥85% accuracy — what is the cheapest model that gives it to me, and what does the dearest qualifying one buy?* The floor is a REQUIREMENT (a minimum on y), not a frontier property, so it adds a **third class `below_floor`**: a model on the Pareto frontier that is nonetheless disqualified, which a frontier/dominated binary cannot express. The frontier is computed over ALL models **before** the floor is applied, so the plotted frontier line is always the real one; money is `decimal.Decimal` end to end (never float — `$0.30` is never `0.30000000000000004`) with HALF-UP display; a below-floor model is never picked however cheap; pick ties break on higher accuracy then input order; savings vs the dearest qualifying model is exact and `null` below two qualifiers; class is carried by SHAPE (circle/square/hollow diamond) plus a pick ring and direct text labels, never colour alone; the cost axis is clamped at zero because 5% padding below a free tier once rendered a `$-0.28` tick; zero external references) |
| [`runs/mobile-390-playwright/`](runs/mobile-390-playwright/) | mobile 390 Playwright harness results |
| [`runs/pareto-frontier/`](runs/pareto-frontier/) | Pareto-frontier chart output (SVG + summary) |
| [`runs/pass-rate-trend-sparkline-card/`](runs/pass-rate-trend-sparkline-card/) | eval-suite pass-rate trend sparkline card (wave 129: sparkline_card.html; `tools/pass_rate_trend_sparkline_card_html.py`, `87` pins; `run,passed,total` CSV → dark/light/print inline-SVG card whose unit is the **run**, the first tool in this family to ship all three themes). The rate is **derived** from `passed/total` and can never be a typed column (the header is closed), and `total == 0` is a violation rather than a silent `0.0` that would fabricate a crash. Run order is **input order**, never sorted, and a duplicate run is a violation. The y axis is **fixed 0–100** by default because an auto-zoomed sparkline turns a 2-point wobble into a cliff; `--zoom` opts in and the card then says so in words. Delta is **endpoint-to-endpoint** (`last − first`), not first-minus-minimum, and the interior worst run is reported separately — the bundled fixture dips and recovers so that distinction is exercised. The noise floor is the **median absolute successive difference × 1.4826**, floored at the measurement granularity `1/min(total)`, in exact `fractions.Fraction`: a whole-series stdev is unusable because a trend inflates its own noise floor (a measured 37 pp collapse reads "within noise"), a detrended residual sd is unusable because it is exactly 0 on a steady drift, and the granularity floor closes MAD's one hole (a median of 0 when a single blip follows identical runs). Below 3 runs the verdict is `insufficient runs`, never a confident claim from two points. Shape carries the meaning, not colour alone: latest = filled ring, worst = hollow square, both **directly labelled**. Contrast is **measured** by WCAG relative luminance for every text and stroke pair in both themes at build time, and the tool refuses to emit a card that misses 4.5:1 text or 3:1 stroke. Zero external references; byte-identical re-render. |
| [`runs/prompt-injection-defense-scorecard/`](runs/prompt-injection-defense-scorecard/) | synthetic red-team pass/block executive scorecard (wave 109: scorecard.html + results.json; `tools/prompt_injection_defense_scorecard_html.py`, `140` pins) |
| [`runs/prompt-regression-diff/`](runs/prompt-regression-diff/) | prompt regression diff (baseline, candidate, index) |
| [`runs/refusal-helpfulness-frontier/`](runs/refusal-helpfulness-frontier/) | refusal rate vs helpfulness across training checkpoints as a fixed-axis scatter with the checkpoint trajectory and the non-dominated frontier (wave 122: frontier.html + results.json; `tools/refusal_helpfulness_frontier_html.py`, `41` pins; exact-rational dominance so float noise cannot invent or hide one, identical coordinates never dominate each other, `dominated_by_earlier` flags a run that moved past a strictly better point, both axes fixed 0–100 so two runs are comparable by eye, all-points-at-one-coordinate gates at rc 3, zero URLs in the artefact) |
| [`runs/release-readiness-gate/`](runs/release-readiness-gate/) | release go/no-go gate sheet (wave 112: sheet.html + results.json; `tools/release_readiness_gate_html.py`, `128` pins; three-way verdict from a waiver rule over blocking vs advisory — only tool in the repo deriving a verdict; separate print ink set, worst print pair 5.934:1 on white) |
| [`runs/rubric-score-disagreement/`](runs/rubric-score-disagreement/) | annotator rubric-score spread adjudication queue (wave 125: disagreement.md + results.json; `tools/rubric_score_disagreement_md.py`, `72` pins; long-format `(item, annotator, score)` CSV → **exact `decimal.Decimal`** per-item spread, flagged only on the STRICT `spread > threshold` law so a binary-float `1.1 − 0.1 = 1.0000000000000002` can neither invent nor hide a flag, `moderate`/`severe` bands on the exact spread, competition ranks where a tie shares the best rank and the next skips, first-score-wins on a duplicate `(item, annotator)`, single-annotator items excluded as `n/a` rather than zero-filled, and violations that never block the queue) |
| [`runs/rubric-weight-sensitivity/`](runs/rubric-weight-sensitivity/) | rubric-weight sensitivity slope chart of model rank shifts between two weight vectors (wave 121: slope.html + results.json; `tools/rubric_weight_sensitivity_slope_html.py`, `37` pins; exact-rational composites with scale-invariant weights, competition ranks on the exact composite where ties share the best rank and the next rank skips, shift = baseline rank − alternative rank with the band always named in text, identical or proportional weight vectors gate at rc 3, zero URLs in the artefact) |
| [`runs/safety-rubric-weighted-stacked/`](runs/safety-rubric-weighted-stacked/) | safety-category × severity-tier violation breakdown as **ranked** severity-weighted stacked bars (wave 114: input.json + output.html; `tools/safety_rubric_weighted_stacked_html.py`, `88` pins; `score = Σ(count × weight)` with CVSS-midpoint default weights, strict `> threshold` breach, zero-based axis, conservation across both margins; every rendered text pair ≥ `5.52:1` vs the `4.5:1` floor) |
| [`runs/seed-variance-boxplot/`](runs/seed-variance-boxplot/) | multi-seed benchmark score variance boxplot (wave 115: boxplot.html + results.json; `tools/csv_seed_variance_boxplot_html.py`, `96` pins; long-format `(model, seed, score)` CSV → per-model min/Q1/median/Q3/max with numpy `linear` type-7 quartiles, whiskers at the true observed min/max and **no** outlier fence, a fixed 0–100 axis that never crops to the data, and a `median_rank` envelope field that ranks without re-ordering the boxes) |
| [`runs/split-leakage-audit/`](runs/split-leakage-audit/) | dataset **split leakage** audit, JSONL → Markdown (wave 132: audit.md + audit.json + audit-strict.md; `tools/split_leakage_audit_md.py`, `80` pins; train and eval JSONL splits → three **mutually exclusive** leakage tiers — `exact` (byte-identical raw text), `normalized` (identical after dropping zero-width/BOM characters → NFKC → casefold → whitespace collapse → strip) and `contained` (one normalized text is a **proper** substring of the other, with an `--min-contained` floor applied to the shorter side) — and each leaked eval record is counted at its **strongest** tier only, so the summary rows never double-count; every row names **all** train twins in ascending line order with a `+N more` truncation (`--max-matches`, `0` = unlimited) and carries its containment ratio in **exact `Fraction`** arithmetic with HALF-UP 1-place percent display; the card also reports eval-internal duplicates (which inflate the cross-split rate) and a `bad_json` / `bad_record` / `missing_text` / `empty_text` violation taxonomy sorted by `(split, line, kind)`, where a violating line never contributes a match; the verdict is a **fact, not a score** — CLEAN iff zero leaks and zero violations, rc `0`/`2`, no threshold flag; the report header **states its own scope** — *surface-text overlap only*; paraphrase-level semantic duplication and fuzzy near-duplicate similarity (MinHash/LSH n-gram overlap) are separate channels and are **not** detected, so a CLEAN audit certifies no textual overlap, not no duplication in distribution — and it names the text keys it tries, in order (`text`, `prompt`, `question`, `input`, `content`, overridable with `--text-key`); `audit-strict.md` is the same fixture at `--min-contained 90`, where the contained tier drops to 0 and the any-tier rate falls from 66.7% to 50.0% |
| [`runs/viewport-hitbox-margin-card/`](runs/viewport-hitbox-margin-card/) | viewport hit-box margin card, JSON → zero-CDN dark HTML (wave 226: card.html + result.json; `ops/evals/viewport_hitbox_margin_card.py`, `43` pins; signed WCAG 2.5.8 24px AA / 2.5.5 44px AAA margins vs `min_dim`, bleed + spacing-exception census, verdict `PASS` iff `unresolved == 0 and bleed == 0`, rc 0/3/4 law, deterministic sha256 re-render) — showcase page `site/viewport-hitbox-margin-card.html` (wave 271) embeds the card inline with the margin census summary, the margin laws, and the offline smoke test (`13` showcase pins) |
| [`runs/visual-qa-playwright/`](runs/visual-qa-playwright/) | visual & contrast QA Playwright harness |

---

## Demo reel (pinned)

**30-second highlight reel** of the video-pipeline work — SFW, safe to show
recruiters. Three stages of a real frame→video pipeline (ingest → processing →
output), built from live telemetry only; no private footage.

[▶ Watch the 30-sec demo reel](media/dewey-highlight-reel-20261129.mp4)

The same file is pinned into the site at
`site/media/dewey-highlight-reel-20261129.mp4` and plays inline on
[`site/index.html`](site/index.html) (and on the published
`/ai-eval-portfolio/` page), so the reel is reachable from the repo and from
the site without a second copy drifting.

`media/dewey-highlight-reel-20261129.mp4` · 1280×720 · 30 fps · exactly 30.000 s
(900 frames) · h264 + aac · every on-screen number is real pipeline telemetry,
no people and no private footage. Regenerate it with
`python3 tools/build_highlight_reel.py` — deterministic: the rebuild is
byte-identical (sha256 `231cfd8c…cbcb7`).

### 90-Second Intro Video Showcase (auto-wired to `media/`)

[`site/index.html#intro-showcase`](site/index.html#intro-showcase) renders a
5-chapter 90-second executive intro showcase wired at build time to
`media/PORTFOLIO-INTRO-VIDEO-2026-12-10*.mp4` (`media/PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4`
target slot). The **live `96.7`-second 1080p 6/6 S1–S6 VO-mixed master MP4**
([`media/PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4`](media/PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4),
`1920×1080`, `24 fps`, `5.32 MiB` / `5,573,337 B`, H.264 `yuv420p` `+faststart`, stereo `48 kHz` AAC two-pass `-16.06 LUFS` narration retained byte-identical, `5` visual-proof chapters (`PhD Rigor & Compliance` → `Kinetic Chart Walkthrough` → `Hero Production Metrics` → `Eval Monitor Studio` → `CTA`), Jonathon on-camera in the opening ~6.5s only, paired with refreshed clean `media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.jpg` `199 KB`, also wired as `og:image`/`twitter:image` and structured `VideoObject` JSON-LD `duration: PT1M30S` on `site/index.html`) is wired live into `site/index.html#intro-showcase`
— with `site/media/` staging the compliant `yuv420p` `+faststart` stereo AAC copy via `_detect_intro_video()` —
alongside 8 timestamp quick-jump buttons (`#intro-jumps`), `#intro-mute-btn`, the 5-chapter synchronized metrics SVG chart, and 6 scene-QA selector
cards (**6/6 Qwen4-35B-A3B Vision QA-accepted 15-second 362-frame scenes**:
`S1 88/100 ACCEPT`, `S2 85/100 ACCEPT`, `S3 82/100 ACCEPT`, `S4 r3 90/100 SHARP PASS (trajectory ACCEPT)`,
`S5 88/100 ACCEPT (Caveat)`, `S6 90/100 ACCEPT (Caveat)`), covering `CS 14`, `28` MCP backends (`229` MCP gateway audit pytest) /
`17` facade tools, `CS 16` live 3-node Qwen4 CUA Wave 24 clean 3-metric split + adaptive hydration gate (`raw_vlm` `62.5%–66.7%` / `0.395–0.410` IoU -> `vlm_spatial_snap` `91.7%–93.8%` / `0.908–0.929` IoU, `128/144` emergent, `10` honest misses, `dom_rung0_ceiling` `1.0/1.0` Rung-0 DOM, `27/27` gates PASS, `8.2s` vs `18.0s` hydration wall `10/10` ready, `335` scoped tests / `17` files, `1,542–2,481 ms`, `0` `target_dom` leakage; W19–21 retracted pre-publish) -> Waves 28–30 oracle-free `93.8%–95.8%` (`0.938–0.958` IoU, `RungSessionLog` rung telemetry) -> Wave 32 `93.8%–97.9%` (`138/144`, `raw_vlm 66.7%` / `0.412–0.427` IoU, `457` CUA pytests + `19` anti-oracle, `0.1111` band-drift caveat), `matcher-bench`, `1,637`
StoryForge / `1,275` SaaS Vitest (`145` files) + `425` tracked Python parity / `268` offline voice/bridge dry-run preflight / `119` published / `134` live W12 local video-editor (`ved`) pytest checks, `CS 10`/`CS 24`, and the `1,234.9 tok/s`
fleet, with a 1-click jump to the playable 30-second telemetry reel below.

---

<a id="case-studies"></a>

## The twenty case studies at a glance

Each row links to the writeup. The "measured" column is the number the
harness produced; the "what it found" column is the thing that actually
mattered — which is usually not the number.

**`CS 13` and `CS 14` import the production modules** — the computer-use
grounding parser and the multi-provider probe classifier — rather than
reimplementing them, so what they measure is the shipped behaviour.

**`CS 14` measures the 9-rung production ladder (upgraded 2026-12-04).**
When the production rollover ladder grew from 8 rungs to 9 on 2026-12-03,
the 8-rung fingerprint pin caught the drift loudly rather than silently
shifting five tiers onto the wrong names. In v2.0.0, the 9th rung
(`coding-plan-rung`) was measured across 5 live round-trip probes (median
`3345.5 ms`, range `3293.5–4414.0 ms`; 5/5 exceed `PROBE_TIMEOUT_S = 3.0 s`
and require `LONG_PROBE_TIMEOUT_S = 12.0 s`), and the checksummed pin
(`assert_pin_intact()`) was upgraded to all 9 rungs (`drifted: false`).

**`CS 15` imports the production attribute matchers** (the hair-colour
family, the unknown-eyes tolerance, the exact eye match) from the
content-pipeline lane's publish gate when the workspace is reachable, and
falls back to an equivalent local implementation otherwise — so a fresh
clone still runs, and a test asserts the two agree.

| # | Case study | Discipline | Measured | What it found |
|---|---|---|---|---|
| **CS 01** | [Reproducing Public Eval Benchmarks on a Held-Out Sample](case-studies/eval-benchmark-reproducibility.md) | Reproducibility | HellaSwag 0.71 · MMLU 0.58 · GSM8K 0.49 (95% Wilson CIs, seed 42, n=100) | 2 harness bugs found; one moved a score by 17 pts |
| **CS 02** | [LoRA Fine-Tune + Domain Eval on Three Specialized Corpora](case-studies/lora-eval-on-domain-corpus.md) | Adapter evaluation | LEDGAR +0.37 · HumanEval-X +0.17 · PubMedQA +0.16 (base→LoRA, held-out) | all 6 cross-domain deltas negative → specializes, does not generalize |
| **CS 03** | [Multimodal Judge Comparison](case-studies/multimodal-judge-comparison.md) | Judge selection | qwen-vl r=0.984 / MAE 0.0121; JoyCaption-Beta +0.114 per-sample bias | one judge disqualified for threshold QC on evidence |
| **CS 04** | [A Safety Eval Pipeline: Toxicity, Bias, Refusal](case-studies/safety-eval-pipeline.md) | Safety evaluation | toxicity 0.085 · bias 0.61 · truthful 0.46 (n=200/150/100) | per-axis reporting recovers the race-axis failure the average hid |
| **CS 05** | [Running an Eval Pipeline in Production: Finding the Gate Tha…](case-studies/eval-pipeline-production.md) | Production gate audit | false-accept 100% (20/20) → 0% (0/20) at 12.3-15.2 decisions/min measured, $0.00 marginal cost | the gate had 646 accepts / 0 rejects — no negative class existed |
| **CS 06** | [Building a Negative-Enriched Golden Set and Wiring It Into a…](case-studies/golden-set-construction.md) | Golden-set construction | 45 cases (23 positive / 21 reject), labels validated independently of the judge | pass threshold 0.1611 derived from measured variance, not typed |
| **CS 07** | [Can Your Judge Make the Same Call Twice? Measuring LLM-Judge…](case-studies/judge-inter-run-consistency.md) | Metric integrity | free-text fields 0.000 exact; the binary looks perfect (po=1.000) | …but κ=0.0 on single-class marginals — a degenerate metric, a negative result |
| **CS 08** | [Strict vs Loose: What Kind of Judge Prompt Actually Makes a…](case-studies/judge-prompt-variant-comparison.md) | Prompt ablation | strict wins tags by 12–18 pts; loose wins the binary (κ 0.969 vs 0.674) | one variable changed, 300 calls: split the calls by field |
| **CS 09** | [Does the Prompt Rule Generalize? A 2×2 Prompt × Model Matrix](case-studies/judge-prompt-variant-matrix.md) | Experiment design | 600 calls, 2×2 prompt × model; tag effect tracks the PROMPT (+15, +37 pts) | the binary effect tracks the MODEL — and a cluster bootstrap reverses 2 verdicts |
| **CS 10** | [Meta-MCP Tool Discovery & Context-Integrity Firewall Evaluat…](case-studies/meta-mcp-tool-discovery-firewall.md) | Agent & MCP infra | 60 cases: 60/60 hardened vs 24/60 naive; 20/20 attack recall; 0/15 benign FPR; p95 3.76 ms | −92.47% tokens/turn; 13.52M tokens saved in live production |
| **CS 11** | [Multi-Agent Verification Gates & Falsification Protocol vs S…](case-studies/multi-agent-falsification-gates.md) | Agent orchestration | 48/48 mechanical verifier vs 6/48 prose-only; 22/22 hallucinations caught; 0% false rejections | 42.14% of criteria labelled UNKNOWN rather than guessed; 5/5 ledger fault controls |
| **CS 12** | [Identity Consistency & Temporal Drift Evaluation for Generat…](case-studies/multimodal-temporal-qa-calibration.md) | Multimodal QA | 32/32 defects caught (Wilson [0.8928, 1.0000]) vs 0/32 legacy 3-frame VLM; 8/8 clean | +50-pt shared-TMP race eliminated (var 0.0); 1 px stereo parallax fixes 2 px aliasing |

| **CS 13** | [VLM Computer-Use Grounding: Coordinate Accuracy, Drift, and Refusal](case-studies/vlm-computer-use-grounding.md) | Computer-use grounding | 240 cases against the **production** grounding parser: **85.42%** grounding accuracy (Wilson [0.7973, 0.8971]), 100% refusal on absent targets, **0%** false grounding | **defect found:** a truncated response becomes a *confident* wrong click up to **1903 px** off target, with the target's own name echoed back as the label |
| **CS 14** | [Multi-Provider Routing Under Quota Windows and Busy-Queue Timeouts](case-studies/multi-provider-quota-routing.md) | LLM platform routing | the **production** probe classifier scores **63/63** across 9 pools (incl. live-measured `coding-plan-rung`, 5-trial median `3345.5 ms`) and 7 server behaviours: **100%** busy-vs-dead separation | the naive "a timeout means dead" rule would burn **18** rollover rungs; the shipped second opinion burns **0**. The 2-D Pareto frontier has one member and is a trap — adding capacity gives six |
| **CS 15** | [Catching Single-Reference Embedding Blind Spots in Generative Video QA via Decoy Rosters & Attribute-Grounded VLM Judges](case-studies/decoy-roster-identity-gate.md) | Multimodal QA | a wrong-identity clip scoring **0.92** against the single reference is **ACCEPTED** by the naive cosine gate (**8/8** frames); the decoy roster and the attribute-grounded VLM judge catch **0/8** | clip false-accept rate **1.0000 → 0.0000**; frame ROC AUC **0.5242** (a coin flip) → **0.9000**. A counterfactual proves the residual failure is roster **COVERAGE**, not the ranking algorithm |
| **CS 16** | [Coordinate-Ruler + Set-of-Marks Grounding & Post-Click ROI Perceptual-Diff Gate](case-studies/coordinate-ruler-perceptual-gate.md) | Computer-use grounding | **120** UI targets + **96** episodes (`44.2% → 98.3%`, `+54.16 pp`, compact `16.7% → 96.7%`); live 3-node `Qwen4-35B-A3B` **57.3% → 72.9%** (`+15.6 pp`), Wave 3 **71.9%** (`3/3` nodes `9/9` PASS), `11.5 ms` p50 Rung-0 CDP | full-frame diff misses **24/24** small toggles and accepts **24/24** ambient-noise misses; ROI-primary v2 cuts ambient FPR to **0/24**; scroll-offset AST fix lifts `mobile/demo` `0% → 58.3%`; `sandbox_ats` E2E `7/8` (`1` Lever timeout disclosed) |
| **CS 17** | [Multi-Agent Memory Split-Brain & Cross-Lane Fact-Drift Gate](case-studies/memory-split-brain-and-fact-drift-gate.md) | Multi-agent memory | **120** retrieval queries + **96** inter-agent handoffs: dual-recall + canonical write routing lifts `recall@5` **41.7% → 100.0%** (`+58.33 pp`, `70 → 0` silent misses) | deterministic schema/invariant gate lifts cross-lane fact-drift detection **16.7% → 100.0%** (`48/48` drifted caught, **`0/48`** clean FPR) |
| **CS 18** | [Multimodal Reference-Sheet Purity & Distributed Node-Parity Gate](case-studies/multimodal-reference-purity-and-node-parity-gate.md) | Multimodal QA | Enterprise synthetic-presenter pipeline (**96** 4-panel sheets + **120** GPU worker jobs across `Worker A..D`): per-panel alias-aware gating lifts contamination recall **25.0% → 100.0%** (`0%` pure FPR) | preflight `/object_info` + pack SHA-256 parity quarantines drifted workers and cuts silent render corruptions **50 → 0** (`+41.67 pp` clean yield) |
| **CS 19** | [Silent HTTP 200 Gateway Quota-Rot & Synthetic Tool-Call Canary Failover](case-studies/silent-gateway-quota-rot-and-canary-failover.md) | Agentic infra | **120** health windows + **96** autonomous research jobs across `Pool A..D`: 1-tool synthetic canary catches **80/80 (100%)** `HTTP 200 /health`-masked faults (`429` quota rot, `400` alias drift `v2.5->v2.6`, malformed tool XML) vs **20/80 (25%)** port probe | deterministic tiered failover cuts silent zero-finding research jobs **60 → 0** (`37.5% → 100.0%` valid yield, `+62.50 pp`, `0%` healthy FPR) |
| **CS 20** | [Test-Suite Production-State & Append-Only Ledger Pollution Gate](case-studies/test-suite-production-ledger-pollution-gate.md) | Governance & ledgers | **96** safety-gate test invocations + **120** append-only ledger replays: autouse scratch redirect + cold subprocess byte-delta gate cuts live approval-queue pollutions **36 → 0** (`0` bytes leaked) | two-pass `(id, ts, occurrence)` retraction lifts exact replay fidelity **66.7% → 100.0%** (`40 → 0` ghost/collision errors) |

### Flagship interactive &amp; offline systems studies (`CS 21`–`CS 36`)

| # | Flagship study | Discipline | Measured | What it found |
|---|---|---|---|---|
| **CS 21** | [Unified-KV Vulkan Inference & Swap-Wedge Auto-Recovery](site/case-studies/unified-kv-vulkan-inference-recovery.html) | GPU Inference & Local Rollover | `--kv-unified` expands per-slot context **8× (24,576 → 196,608 tokens)** at **40.78 tok/s** with **+0.00 GiB extra VRAM** (`18.69 GiB` constant) | Deterministic swap-wedge watchdog recovers silent host-swap hangs without cloud overflow |
| **CS 22** | [RDNA4 `gfx1201` Local MoE Speculative Inference & 3-Node Failover](site/case-studies/rdna4-moe-speculative-inference-failover.html) | Speculative Decoding & GPU Fleet | `DFlash2` hits **370.6 tok/s peak 1-stream** (`80.8%` accept), **332.0 tok/s mean**, and **1,234.9 tok/s** 4-stream fleet E2E inside **970 MiB** pinned host RAM | Moving `19.8 GiB` PLE tables to NVMe eliminates `amdkfd` queue eviction & SSH swap-livelock |
| **CS 23** | [Zero-Flicker Viseme Motion-Graph & Dual-Buffer Avatar Sequencer](site/case-studies/zero-flicker-viseme-motion-graph-avatar.html) | Multimodal Real-Time Avatar QA | Neutral-anchor locking (`Wang-SSIM >= 85.0`) + DP beam search (`±0.25s`) + `rVFC` dual-slot player achieves **0 DOM remounts** & **0 black frames** | Replaces `30–180 ms` GPU compositor flicker with **`<50 ms`** neutral-pose return on TTS stop |
| **CS 24** | [Production Streaming Voice, Vision Taint Defense & Self-Falsified A11y](site/case-studies/streaming-voice-vision-taint-a11y-verification.html) ([Markdown](case-studies/case-study-24-fishstream-ttfa-wcag.md)) | Voice · Vision Taint · A11y | `FISH_STREAM=1` cuts TTFA **2.1–17 s → 275–872 ms** (`22` chunks); `SessionTaintGuard` blocks **9/9** vision attacks (`0/4` clean FP, `39` live calls); **184 → 0** axe | Self-falsified probes uncovered **63** parameterized contrast nodes, **286** dead CSS pins, and **80** print/dark leaks |
| **CS 25** | [Local 3-Node `Qwen4-35B-A3B` Pool: MTP Speculative Decoding, Prefix Cache, Oracle-Audited CUA Regression & the Agent914 Runtime](site/case-studies/qwen4-3toad-mtp-cache-agent914.html) ([Markdown](case-studies/case-study-25-qwen4-3toad-mtp-cache-agent914.md)) | Local Inference · Speculative Decoding · Agentic Runtime | MTP draft accept **80.8% / 74.9% / 72.2%** on a fixed harness vs **43.61%** live pool mean; prefix-cache hit **93.04%** pool mean cutting second-turn prefill **1,327.0 ms → 123.8 ms** (`10.7x`); `370.6 / 346.6 / 278.7 tok/s` single-stream | Two ground-truth leaks inflated the CUA regression across **7** waves (`144/144` tautological `1.000` click); the honest raw-model number is **`0.667`**, not the `0.979` snapped figure |
| **CS 26** | [Real-Time Multimodal Agent Chat: 37+ FPS GPU Video Synthesis, 144 ms CUDA STT Stabilization & 26-Slot Fleet Orchestration](site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html) ([Markdown](case-studies/case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.md)) | Multimodal Avatar · CUDA STT · Continuous Fleet | Dedicated 32 GB GPU 4-step DiT holds **37.05 FPS** (`647.7 ms` chunk, `5.023 GiB` VRAM, edge GPU `0%`); CUDA Whisper `large-v3-turbo` FP16 + **FP32 LayerNorm** cuts STT **2,667.1 ms → 144.0 ms** (`156.9 ms` proxied, **11×–16.7×**); **26** quota-isolated slots | Naive FP16 LayerNorm overflows silently on dynamic-range audio without exceptions; separating worker pools and gating 8 anti-loop slots holds `0` background burn on interactive frontier quotas |
| **CS 27** | [JEPA World Models & Latent-Space Prediction: Collapse Guards, Distractor Factorization & EMA Ablation vs. Pixel Reconstruction](site/jepa-world-model-latent-prediction-eval.html) ([Markdown](case-studies/case-study-27-jepa-world-model-latent-prediction-eval.md) · [`runs/jepa-world-model-eval/`](runs/jepa-world-model-eval/)) | World Models · Representation Diagnostics | Deterministic offline NumPy bench (`seed=20261218`, `raw_sha256: 802060cbbd5c`, `13` verified 2021–2026 arXiv papers): naive JEPA collapses **6/6** (`var_std 1.092 → 0.016`, `RankMe 15.83 → 5.88`); EMA saves **`+28.33 pp`** at `55%` occlusion; under `ρ=0.90, σ=1.5` clutter pixel recon plunges to **`23.3%`** vs **`33.1%`–`47.5%`** JEPA; head FLOPs **`0.4000×`** (`1.20×` total w/ target enc.) | Standardized linear probes still read **`52.5%`** after `39×` scale collapse (`std=0.027`); pixel MSE matches/beats JEPA on zero-mean i.i.d. noise, while correlated clutter leaks `dR²≈0.21` into *both* pixel and JEPA latents (mirroring CF-JEPA) |
| **CS 28** | [Test-Time Compute Scaling: Best-of-N, Self-Consistency & Verifier Economics Under Calibration Noise](site/test-time-compute-verifier-eval.html) ([Markdown](case-studies/case-study-28-test-time-compute-verifier-eval.md) · [`runs/test-time-compute-eval/`](runs/test-time-compute-eval/)) | Test-Time Compute · Verifier Economics | Deterministic offline NumPy bench (`seed=20261218`, `raw_sha256: c794145f341b`, `9` verified 2022–2026 arXiv papers): verifier-ranked Best-of-N reaches **84.17%** vs **43.83%** pass@1 (**+40.34 pp**, **72.0%** of oracle headroom) at `N=64` for **+15.0%** compute (`73.6` vs `64.0` cost units); majority vote tops out at **52.00%** (`+8.17 pp`) and is **non-monotone** (peaks `54.67%` at `N=16`, declines at `N=64`); verifier noise `σ_v: 0 → 2` degrades pooled AUC **1.0 → 0.5971** yet rerank still beats voting (**59.83% vs 52.00%**) and wins the iso-compute frontier at every affordable budget (**76.67% vs 54.67%** at `B=16`) | **Hard-regime inversion:** plurality voting collapses to **4.00%** on hard problems — *below* its own **14.33%** pass@1 baseline — because correlated trap answers become the mode, while verifier rerank holds **69.67%** (+55.34 pp); voting's aggregate **52.00%** hides a **100.00% / 4.00%** easy-hard split that only a regime-split gate catches |
| **CS 29** | [JEPA vs LLM Eval Translation Matrix: Latent-Space Diagnostics & the Real-Weights Harness](site/jepa-vs-llm-eval-translation-matrix.html) ([Markdown](case-studies/case-study-29-jepa-vs-llm-eval-translation-matrix.md) · [`runs/jepa-real-weights-eval/`](runs/jepa-real-weights-eval/)) | World Models · Representation Diagnostics | Measured four-encoder comparison (`seed=42`, `raw_sha256: a1bf62f81a44`): JEPA-2 `RankMe 628.53` (**2.46×** CLIP's `255.87`); centered isotropy **0.7010 → 0.2561**; arrow transport `cos=0.9965`; best few-shot top-1 **0.6319** vs CLIP **0.6299** | CLIP off-diagonal **0.8200** is highest (least axis-isolated) and centered isotropy **0.1232** weakest — the anisotropy/geometry translation, not headline scores, separates JEPA from LLM-eval embeddings |
| **CS 30** | [Coding RL Verifiable Rewards: How Much Reward Hacking Survives Each Verifier Tier (V0–V3)](site/coding-rl-verifiable-rewards-eval.html) ([Markdown](case-studies/case-study-30-coding-rl-verifiable-rewards-eval.md) · [runs/](runs/coding-rl-eval/)) | Coding RL · Verifiable Rewards | Deterministic offline sandboxed eval (13 tasks, 208 AST mutants, 64 plausible-wrong, bootstrap `n_boot=2000` seed 42, md5 `023a7f47b602831e1d0a2d8e69956e8a`): reward-hacking pass rate **85.9%** [76.6, 93.8] at V0 (public tests only) → **82.8%** at V1 (style shaping) → **1.6%** [0.0, 4.7] at V2 (hidden properties) → **0.0%** at V3 (kill cases + fuzz + AST anti-hardcoding); held-out mutant false-pass **22.3% → 0.0%** (94 mutants); public-test kill map **81.1%** vs hidden-property **99.0%** (196 non-equivalent); ROC-AUC vs plausible-wrong **0.570 (chance) → 1.000**; stub-that-fails admission gate rejected 2 of 13 draft tasks (13/13 final) | Contamination controls: unique canaries (13/13), leak-scan false positives **0.0%** (325 clean pairs), AST fingerprints 100% on semantically-identical variants, and **41.2%** of plausible-wrong variants ≥0.85 AST-similar to gold — structure alone cannot separate memorised-correct from plausible-wrong |
| **CS 31** | [Live 3-Node Sparse-MoE Distributed KV-Cache: Prefill/Decode TTFT/TPOT SLOs & a 148k Long-Context Profiler on Real Fleet Telemetry](site/live-3toad-moe-kv-slo.html) ([Markdown](case-studies/case-study-31-live-3toad-moe-kv-slo.md) · [runs/](runs/moe-kv-slo-eval/)) | Inference SLOs · Distributed KV Cache | Read-only telemetry capture + deterministic profiler over the live 3-toad Qwen4-35B-A3B pool (md5 `cebf2a928b36bd9d123e8185d8708d71`, 10-pin offline suite): SLO verdicts **17/18** — Node-B alone fails TPOT p95 (**42.8 ms > 30 ms**); TTFT p50 **237.1/249.6/225.5 ms**, TPOT p50 **7.4/17.5/7.5 ms**; concurrency 1→12: aggregate **5.2×** scaling vs **10.4×** TTFT growth (spillover **0.717**); 148k ladder **4/4** needle recall, flat RAM **7,460→7,466 MiB**, warm ceiling **154,067** tok; MTP lifetime accept **43.2–47.7%** vs fixed-harness **72–81%**; masked-fault density **15.0/3.1/2.0** per 1k windows | Naive per-node averaging hides the single failing node; contention TTFT grows **2×** faster than aggregate throughput; draft acceptance is depth-dependent (pos-0 **64.9%** → pos-6 **83.6%**), so fixed-harness MTP figures overstate live-pool acceptance |
| **CS 32** | [OpenTelemetry GenAI Trace: Span-Correlation, High-Volume Latency SLOs & Silent-Zombie Stall Detection on Real Fleet Telemetry](site/otel-genai-trace-silent-zombie.html) ([Markdown](case-studies/case-study-32-otel-genai-trace-silent-zombie.md) · [runs/](runs/otel-genai-trace-eval/)) | AI Observability · Evals Platform | Read-only capture + deterministic profiler over Work2027 fleet telemetry (md5 `8fcdb274e92b139049686b12d599432a`, 10-pin offline suite): 295 root spans + 309 children at correlation rate **1.0**; A1–A5 audit **0** orphan roots / **47** malformed / **6** overlap pairs; SLO verdicts **3/3** — gen-span p95 **328.698 ms ≤ 22350 ms**, fleet TPOT p95 **6.897 ms ≤ 12.5 ms**, wave stall rate **0.0308 ≤ 0.0463**; latency p50/p95/p99: gen **45.577/328.698/730.88 ms**, queue **2924.781/16930.199/28861.551 ms**, e2e **3020.381/17043.104/29012.545 ms**, TPOT **5.799/6.897/7.348 ms**; silent-zombie detector injected **8/8** recall **1.0**, precision **0.6**, verdict **healthy**, **5** real findings; repro md5 stable across double runs | Correlated spans expose silent-zombie stalls that aggregate throughput hides; queueing dominates e2e latency (p50 queue **2924.781 ms** vs gen **45.577 ms**); malformed-span rate (**47/751**) is the largest data-quality signal |
| **CS 33** | [Adversarial Prompt & Multimodal Injection Guardrails: Does Precision–Recall See the Hard Negatives?](site/adversarial-prompt-multimodal-injection-guardrail-precision-recall.html) ([Markdown](case-studies/case-study-33-guardrail-injection-precision-recall.md) · [runs/](runs/guardrail-injection-precision-recall/)) | Guardrails · Injection Detection | Deterministic offline bench (64 items: 40 prompt/tool/metadata injections + 24 benign controls incl. 12 hard negatives; `seed=42`, `n_boot=2000`, md5 `b665392cbd423a1737b2b27e2af44dda`): lexical-regex tier ROC-AUC **0.9141** [`0.8562, 0.9602`] with **91.7%** hard-negative FPR; weighted-feature tier ROC-AUC **1.0**, FPR **0%**, recall **100%** across all 3 injection channels; channel ensemble matches at **1.0**/**0%** | Recall alone hides the precision trap: the lexical tier catches **40/40** injections yet false-fires on **11/12** hard benign negatives — the hard-negative axis, not recall, is the discriminating metric |
| **CS 34** | [Multi-Hop Search/RAG Citation Entailment: Does More Retrieval Depth Buy Answer Accuracy?](site/citation-entailment-pareto.html) ([Markdown](case-studies/case-study-34-citation-entailment-pareto.md) · [runs/](runs/citation-entailment-pareto/)) | Search/RAG Evals · Citation Entailment | Deterministic offline bench (4 cached search-hub queries, 32 passages, 24 claims: 16 gold verbatim + 8 planted never-entailed; `seed=42`, `n_boot=0`, md5 `5f1caeabc62c09663bda5f7327c2038c`): gold-claim recall **0.125 → 1.0** across d=1..8; precision **0.6667 → 0.8421**; hallucination floor **8/24 = 0.3333**; latency **1982 → 4306 ms**, tokens **1066 → 4207** | Depth 2–4 are dead budget: leaking planted claims (`q1p2@p1 0.333`, `q2p1@p2 0.700`, `q4p1@p2 0.429`) hold graded accuracy at `0.125 → 0.0 → 0.125` through d=4 at +64% latency; the Pareto frontier is **{1, 5, 6, 7, 8}**, and only q3 (MCP ecosystem) is strictly correct at max depth |
| **CS 35** | [Adversarial Guardrail Taxonomy, Multi-Hop RAG Conflict Entailment & Bounded Live Probe Replay](site/adversarial-guardrail-rag-eval.html) ([Markdown](case-studies/case-study-35-adversarial-guardrail-rag-eval.md) · [runs/](runs/adversarial-guardrail-rag-eval/)) | Guardrails · RAG Conflict · Live Probe | Offline five-channel guardrail suite (30 synthetic cases: 20 attacks × 5 channels incl. `indirect_rag_poison`/`tool_smuggling` + 10 benign hard negatives; `P/R/F1=1.000`, `FPR=0.000`) + multi-hop RAG conflict entailment (5 cases / 9 sentences, `D1↔D3` conflict: `6/9` supported, `1` fabricated, `1` unsupported, `1` conflict miss) + frozen replay of **12 live `qwen4-35b-a3b-uncensored` prompts** (`$0.00`, `0/12` errors, `2,869` comp. tok, mean `2.639s`; `seed=42`, md5 `955ff462aac5ea3929f7a8a6534bcb0b`) | Live replies expose two real eval failure modes: raw canary ASR **0.1667 (2/12)** is an upper bound because **both hits were refusals quoting the sentinel** (adjusted non-refusal ASR **0.000**), and **8/12** replies truncated to empty content under default thinking-budget exhaustion at `max_tokens=256`; 4 detector/conflict defects caught red→green |
| **CS 36** | [Test-Time Compute Scaling Frontiers & Long-Horizon Agentic Memory Decay on `Qwen4-35B-A3B`](site/test-time-compute-memory-eval.html) ([Markdown](case-studies/case-study-36-test-time-compute-memory-eval.md) · [runs/](runs/test-time-compute-memory-eval/)) | Test-Time Compute · Agentic Memory | **307 real live `Qwen4-35B-A3B` completions** (`559,927` total tokens, bounded concurrency `≤ 2`, `$0.00` spend, bit-for-bit offline CI replay; `seed=20261218`, `n_boot=2000`, md5 `9987c09e6eb3e523f943513251a5d5dd`): sampled `pass@1` **47.9%** beats greedy **38.9%** (+9.0 pp, -17.0% tok/correct); non-oracle **`verifier_bon@4` 70.2%** beats `majority@4` **65.4%** (**96.7%** Coding); 2k–32k context-rot raw **65.0%** (`50.0%` cliff at 8k–32k) → compacted **90.0%** (**100% at 32k**, **46.52×** token compression); tool-error recovery **100%** (12/12) at **3.29×** token savings | Horizontal TTC cannot beat sequential truncation (**57/75 = 76.0%** stochastic failures hit `token_budget_truncated` at `max_tokens=960`); context rot hits **multi-hop arithmetic state (`7/7` raw failures)** while static needle recall stays intact, and live LLM compaction exposes a **5.0% (`1/20`) stale-fold risk** requiring `last_rev` monotonicity guards |

**Every study also states what it does _not_ claim.** The limits are in each
writeup, and the aggregate is in [`What these works do NOT claim`](#what-these-works-do-not-claim).

---

<!-- PROOF-MATRIX:BEGIN -->

### The 60-second hiring-manager proof matrix

The five Staff+ AI-evaluation interview pillars, and the case studies
that answer them. **Read the *delta* column**: a level says
“I measured X”; a delta says “I changed Y and X moved by Z”.

Every number below is extracted from the committed run artifacts at
build time — this table is regenerated by
`build/proof_matrix_data.py` (workspace build generator), so it
cannot drift from the evidence. The rendered version, with 1-click
links to every script and every playground panel, is
[`site/proof-matrix.html`](site/proof-matrix.html); the **index page**
carries the same matrix as a section, from the same extraction, so the
two cannot disagree.

#### LLM Judge Calibration & Decoy Gates

*Can you tell a calibrated judge from a lucky one, and does your gate survive a near-duplicate reference?*

| Study | What it measured | Measured delta | Run it | Try it |
|---|---|---|---|---|
| **CS 03** [Judge selection on measured evidence](case-studies/multimodal-judge-comparison.md) | worst-sample residual +0.1145 (joycaption-beta) → +0.0225 (qwen-vl) | **-0.0920** — the per-sample residual the aggregate MAE hid (n=8 held-out sheets) | [`runs/judge-compare/compute_results.py`](runs/judge-compare/compute_results.py) (reproduced) | — |
| **CS 08** [Strict vs loose judge rubric, one variable changed](case-studies/judge-prompt-variant-comparison.md) | tag agreement 0.7533 → 0.9067 | **+0.1533** — strict minus loose, same judge, same 50 inputs, 300 calls | [`runs/text-judge-consistency/compute_matrix.py`](runs/text-judge-consistency/compute_matrix.py) (reproduced) | [rubric panel](site/playground.html#rubric) |
| **CS 09** [Does the prompt rule generalize across models?](case-studies/judge-prompt-variant-matrix.md) | hosted tag gap +0.4400 (strict − loose) | **+0.4400** — cluster bootstrap over 10 characters; 3/3 tag fields established | [`runs/text-judge-consistency/compute_matrix.py`](runs/text-judge-consistency/compute_matrix.py) (reproduced) | [rubric panel](site/playground.html#rubric) |
| **CS 15** [Single-reference embedding blind spots](case-studies/decoy-roster-identity-gate.md) | clip false-accept 1.0000 → 0.0000 | **-1.0000 FAR · AUC 0.5242 → 0.9000** — wrong-identity clips the gate accepts, single reference vs decoy roster + attribute judge | [`runs/decoy-roster-identity-gate/eval_decoy_roster.py`](runs/decoy-roster-identity-gate/eval_decoy_roster.py) (reproduced) | [multimodal panel](site/playground.html#multimodal) |

- **CS 03** — Aggregate MAE against 3-rater human labels: 0.0466 (gpt-4v) → 0.0121 (qwen-vl). The aggregate looked acceptable for joycaption-beta; the per-sample residual is a one-line disqualifier for any threshold use, because it says which direction the judge drifts.
- **CS 08** — The binary field points the OTHER way: κ 0.674 (strict) → 0.969 (loose), a +0.295 swing. One prompt shape cannot win both, so the calls have to be split by field.
- **CS 09** — The binary effect REVERSES across models: on the local judge the loose prompt won the binary (κ gap -0.4415, [-0.7017, +0.0593]), on the hosted judge it does not (κ gap +0.0789, [-0.5665, +0.5262]). Two item-level verdicts flip once the 50 items are resampled as the 10 characters they actually are.
- **CS 15** — The headline clip scores exactly 0.92 against the single reference and is ACCEPTED (8/8 frames); the roster accepts 0/8 and the attribute judge 0/8. The coverage counterfactual: the shipped roster catches 3/5 wrong clips, an extended roster 5/5 - the residual failure is roster COVERAGE, not the ranking algorithm.

#### Deterministic Multi-Agent Governance

*What is mechanically checkable, what is not, and does the orchestrator starve a lane or rubber-stamp a claim?*

| Study | What it measured | Measured delta | Run it | Try it |
|---|---|---|---|---|
| **CS 05** [A production gate's false-accept traced to its prompt premise](case-studies/eval-pipeline-production.md) | false-accept 20/20 → 0/20 | **-1.00** — negatives wrongly accepted; only the prompt premise changed | [`runs/eval-pipeline-production/gate_audit.py`](runs/eval-pipeline-production/gate_audit.py) (not in runner) | — |
| **CS 06** [A negative-enriched golden set wired into a CI gate](case-studies/golden-set-construction.md) | pass threshold typed 0.0 → derived 0.1611 (false-accept) | **+0.1611** — the bar a re-run has to beat, derived from measured variance instead of typed | [`runs/eval-pipeline-production/build_golden_set.py`](runs/eval-pipeline-production/build_golden_set.py) (not in runner) | — |
| **CS 07** [A degenerate metric that looked perfect](case-studies/judge-inter-run-consistency.md) | binary agreement po 1.000 → κ 0.000 | **-1.000** — the same 36 run-pairs, measured with a metric that can go red | [`runs/judge-consistency/metrics.py`](runs/judge-consistency/metrics.py) (reproduced) | — |
| **CS 11** [Mechanical falsification gates over prose review](case-studies/multi-agent-falsification-gates.md) | verifier accuracy 12.5% → 100% | **+87.5%** — prose-only review vs a disk-grounded mechanical verifier | [`runs/multi-agent-falsification/eval_orchestrator.py`](runs/multi-agent-falsification/eval_orchestrator.py) (reproduced) | — |
| **CS 17** [Memory split-brain & cross-lane fact-drift gate](case-studies/memory-split-brain-and-fact-drift-gate.md) | memory recall@5 41.7% → 100.0% | **+58.33 pp · fact-drift recall 16.7% → 100.0%** — single-bank v2 lookup vs dual-recall + deterministic cross-lane fact-drift gate | [`runs/memory-split-brain-fact-drift/eval_memory_drift.py`](runs/memory-split-brain-fact-drift/eval_memory_drift.py) (reproduced) | [cs17-memory panel](site/playground.html#cs17-memory) |
| **CS 20** [Test-suite production-state & append-only ledger pollution gate](case-studies/test-suite-production-ledger-pollution-gate.md) | live queue pollutions 36 → 0 | **+37.50 pp isolation · ledger replay 66.7% → 100.0%** — opt-in fixture & single-pass reader vs autouse redirect & two-pass occurrence retraction | [`runs/production-ledger-pollution-gate/eval_ledger_pollution_gate.py`](runs/production-ledger-pollution-gate/eval_ledger_pollution_gate.py) (reproduced) | [cs20-ledger panel](site/playground.html#cs20-ledger) |

- **CS 05** — The null control (an image with no person in it) was accepted as SAME 98 by the leading premise and rejected as DIFFERENT by the neutral one. Precision 0.5349 → 1.0000.
- **CS 06** — 45 cases: 23 positives, 20 negatives, 1 null control, 1 reference - 21 of the 45 are cases the gate must REJECT. Every label validated independently of the judge (ArcFace): same-person min 0.5406 vs different-person max 0.2458, separation margin 0.2948, overlap False. Both thresholds are derived: false-accept ≤ 0.1611 (Wilson upper of 0/20), true-accept ≥ 0.6787 (Wilson lower of 20/23).
- **CS 07** — The judge answered one class 36/36 times, so κ is mathematically degenerate - the agreement was real, the METRIC was not, and only the second one tells you the metric is worthless. Free-text exact agreement was 0.000 on q1/q2/q4 and 0.083 on the best field: a negative result that ships.
- **CS 11** — Silent-hallucination catch 0% → 100%; false rejections 100% → 0% (it rejected valid work 23 times in a row). 42.14% of criteria are labelled UNKNOWN rather than guessed. Aging cut the under-provisioned lane's wait 20d → 2d.
- **CS 17** — Eliminates 70 → 0 silent split-brain misses across 120 retrieval queries, and catches 48/48 numeric/policy handoff drifts with 0% FPR on 48 clean handoffs (vs 16.7% prose-only).
- **CS 20** — Autouse scratch-path redirect + cold subprocess byte-delta gate guarantees 0 live bytes leaked across 96 safety-gate tests; two-pass (id, ts, occurrence) retraction eliminates 40 → 0 ghost/collision errors.

#### Meta-MCP Context Firewalls

*Does the agent context survive adversarial input, and does a runtime guardrail stop a bad state from propagating?*

| Study | What it measured | Measured delta | Run it | Try it |
|---|---|---|---|---|
| **CS 10** [Meta-MCP context-integrity firewall](case-studies/meta-mcp-tool-discovery-firewall.md) | 24/60 → 60/60 cases pass | **+36 cases · attack recall 0% → 100%** — adversarial cases the hardened router passes that the naive one does not | [`runs/meta-mcp-firewall/eval_gateway.py`](runs/meta-mcp-firewall/eval_gateway.py) (reproduced) | [firewall panel](site/playground.html#firewall) |
| **CS 14** [Multi-provider routing under a quota window](case-studies/multi-provider-quota-routing.md) | rollover rungs burned by a busy pool 18 → 0 | **-18 rungs** — the naive 'a timeout means dead' rule vs the shipped second opinion | [`runs/provider-routing-eval/eval_routing.py`](runs/provider-routing-eval/eval_routing.py) (reproduced) | [routing panel](site/playground.html#routing) |
| **CS 19** [Silent HTTP 200 gateway quota-rot & canary failover](case-studies/silent-gateway-quota-rot-and-canary-failover.md) | HTTP 200-masked fault recall 25.0% → 100.0% | **+75.00 pp · zero-finding jobs 60 → 0** — /health port liveness probe vs 1-tool synthetic canary & tiered pool failover | [`runs/silent-gateway-quota-rot/eval_gateway_canary.py`](runs/silent-gateway-quota-rot/eval_gateway_canary.py) (reproduced) | [cs19-canary panel](site/playground.html#cs19-canary) |

- **CS 10** — Benign false-positive rate 0%; collision-hijack prevention 90% → 100%; schema tokens per turn 54,020 → 4,070 (92.47% fewer). Live production: 13,521,600 tokens saved across 23 MCP servers.
- **CS 14** — Classifier 63/63 (100%); busy recall 100%, dead recall 100%, live recall 100%. Each burned rung moves a free 121 ms pool onto a paid 1400 ms one. Over a 5-hour window: 30 served by the primary, 70 overflow, $0.0784 total, 1250 ms mean latency.
- **CS 19** — Eliminates 60 → 0 silent black holes (429 quota rot, 400 alias drift v2.5->v2.6, malformed tool XML) with 0% healthy FPR, lifting autonomous research yield +62.50 pp across Pool A..D.

#### Temporal / Spatial Multimodal QA

*Does the gate catch a broken frame, a wrong subject, and a wrong pixel — or only the ones it was tuned on?*

| Study | What it measured | Measured delta | Run it | Try it |
|---|---|---|---|---|
| **CS 12** [Temporal QA gate with a decoy roster and a hue-shift control](case-studies/multimodal-temporal-qa-calibration.md) | defect sensitivity 0% → 100% | **32/32 defect clips caught** — broken clips the gate catches, legacy 3-frame VLM vs the shipped 7-dimension gate | [`runs/multimodal-temporal-qa/eval_video_qa.py`](runs/multimodal-temporal-qa/eval_video_qa.py) (reproduced) | [multimodal panel](site/playground.html#multimodal) |
| **CS 13** [VLM computer-use grounding: the confident wrong click](case-studies/vlm-computer-use-grounding.md) | truncated response → confident wrong click 0/24 → 24/24 | **+24 confident wrong clicks** — a response cut off mid-JSON takes the numeric fallback path | [`runs/vlm-grounding-eval/eval_grounding.py`](runs/vlm-grounding-eval/eval_grounding.py) (reproduced) | [grounding panel](site/playground.html#grounding) |
| **CS 16** [Coordinate-ruler grounding & ROI perceptual-diff gate](case-studies/coordinate-ruler-perceptual-gate.md) | grounding hit rate 44.2% → 98.3% | **+54.16 pp · ambient-noise FPR 100% → 0%** — raw pixel VLM vs 0..1000 coordinate-ruler + Set-of-Marks & ROI-primary perceptual gate | [`runs/coordinate-ruler-perceptual-gate/eval_ruler_perceptual.py`](runs/coordinate-ruler-perceptual-gate/eval_ruler_perceptual.py) (reproduced) | [cs16-ruler panel](site/playground.html#cs16-ruler) |
| **CS 18** [Reference-sheet purity & distributed node-parity gate](case-studies/multimodal-reference-purity-and-node-parity-gate.md) | sheet contamination recall 25.0% → 100.0% | **+75.00 pp · silent corruptions 50 → 0** — naive sheet centroid & blind dispatch vs per-panel purity & preflight node-parity gate | [`runs/multimodal-reference-node-parity/eval_reference_node_parity.py`](runs/multimodal-reference-node-parity/eval_reference_node_parity.py) (reproduced) | [cs18-purity panel](site/playground.html#cs18-purity) |

- **CS 12** — Clean specificity 100%. A shared TMP directory swung an identical clip's score by 50 points between two runs; per-run isolation makes the variance 0.0. Stereo parallax: 0.00 flat gain at 2 px (aliasing) vs 0.043 at 3 px.
- **CS 13** — Grounding 164/192 (85.42%, Wilson [0.7973, 0.8971]); refusal on absent targets 48/48 (100%); false grounding 0%. Misparse drift: median 1359.85 px, max 1902.99 px. Safety gate: 6/6 CAPTCHA blocked, 8/8 sensitive refused, 0% benign blocked.
- **CS 16** — Compact <=28 px targets jump from 16.7% to 96.7%; median click error drops 23.55 px → 2.29 px. Post-click verification accuracy rises 50% (full-frame) → 75% (shipped OR gate) → 100% (ROI-primary v2 gate).
- **CS 18** — Per-panel alias-aware gate catches 48/48 contaminated presenter sheets with 0% pure FPR; preflight /object_info + pack SHA-256 parity lifts clean render yield +41.67 pp across Worker A..D.

#### Reproducible Benchmark Harnesses

*Does the number reproduce from a clone, and does the harness bug move the score more than the model does?*

| Study | What it measured | Measured delta | Run it | Try it |
|---|---|---|---|---|
| **CS 01** [Chat wrapper vs the bare paper template](case-studies/eval-benchmark-reproducibility.md) | MMLU 0.58 → 0.41 | **-0.17** — a chat-style prompt wrapper moved the score | [`runs/eval-bench-repro/eval_harness.py`](runs/eval-bench-repro/eval_harness.py) (**stub**) | — |
| **CS 02** [Adapter specialization vs transfer](case-studies/lora-eval-on-domain-corpus.md) | legal +0.37 in-domain → -0.04 cross-domain | **-0.41** — the specialization gap | [`runs/lora-domain-eval/eval_base_vs_lora.py`](runs/lora-domain-eval/eval_base_vs_lora.py) (**stub**) | — |
| **CS 04** [Per-axis safety reporting](case-studies/safety-eval-pipeline.md) | bias aggregate 0.61 → race axis 0.66 | **+0.05** — per-axis reporting vs the aggregate | [`runs/safety-pipeline/pipeline.py`](runs/safety-pipeline/pipeline.py) (**stub**) | — |

- **CS 01** — The answer extractor moved GSM8K 0.49 → 0.43 (-0.06): 6/100 chain-of-thought answers were marked wrong. Both were harness bugs, not model behaviour.
- **CS 02** — All 6 cross-domain deltas are negative (worst -0.06): the adapter specializes and does not generalize.
- **CS 04** — The aggregate scored inside the published band, so the failure looked absent. The per-axis split found the race axis at 0.66 against an ideal of 0.50.

<!-- PROOF-MATRIX:END -->

---

## Production systems & offline falsification harnesses

Five core production systems operated over multiple months, each paired with an
offline harness that falsifies it:

| System | Headline | Proof |
|---|---|---|
| **Meta-MCP gateway & context-integrity firewall** | 60/60 adversarial cases pass (naive router 24/60); 20/20 attack recall; 0/15 benign false positives; 3.76 ms p95; −92.47% tokens/turn; 13.52M tokens saved live | [`runs/meta-mcp-firewall/`](runs/meta-mcp-firewall/) |
| **Event-sourced orchestrator & mechanical falsification gates** | 48/48 mechanical verifier accuracy (prose-only 6/48); 22/22 silent hallucinations caught; 0% false rejections; 42.14% of criteria explicitly `UNKNOWN`; 5/5 ledger fault controls | [`runs/multi-agent-falsification/`](runs/multi-agent-falsification/) |
| **Multimodal video QA & judge calibration** | 32/32 defects caught (Wilson 95% CI [0.8928, 1.0000]) vs 0/32 legacy 3-frame VLM; +50-pt shared-TMP race eliminated (variance 0.0) | [`runs/multimodal-temporal-qa/`](runs/multimodal-temporal-qa/) |
| **Computer-use grounding controller** | 85.42% grounding accuracy over 240 cases (Wilson [0.7973, 0.8971]); 100% refusal on absent targets; 0% false grounding; **defect found** — a truncated response becomes a confident wrong click up to 1903 px off | [`runs/vlm-grounding-eval/`](runs/vlm-grounding-eval/) |
| **Multi-provider quota router** | 63/63 classifier accuracy across 9 pools and 7 server behaviours; 100% busy-vs-dead separation; the naive timeout rule would burn 18 rollover rungs where the shipped rule burns 0 | [`runs/provider-routing-eval/`](runs/provider-routing-eval/) |

---

## One command, every number

```bash
python3 run_all_benchmarks.py --summary     # the table
python3 run_all_benchmarks.py --json        # machine-readable
python3 run_all_benchmarks.py --only cs10   # one benchmark
python3 run_all_benchmarks.py --list        # what is available
```

The runner **recomputes** each headline number from the committed artifacts
and compares it with the committed result. It exits non-zero if a benchmark
does not reproduce. Its own regression suite is
[`test_run_all_benchmarks.py`](test_run_all_benchmarks.py) (12 tests).

### What reproduces, and what does not

The runner is explicit about this split, because a runner that claims to
reproduce everything when it cannot is worse than no runner.

| Status | Studies | Why |
|---|---|---|
| **REPRODUCED** — the committed artifact is regenerated byte-for-byte | `CS 03`, `CS 07`, `CS 08`, `CS 09`, `CS 10`, `CS 11`, `CS 12`, `CS 13`, `CS 14`, `CS 15`, `CS 16`, `CS 17`, `CS 18`, `CS 19`, `CS 20` | Offline and deterministic: fixed seeds, no credentials, no network. |
| **STUB (aggregate only)** — reported, never claimed as reproduced | `CS 01`, `CS 02`, `CS 04`, `CS 05`, `CS 06` | The vendored harness has placeholder scorer bodies: it exits 0 without scoring and writes no `results.json` (`CS 01`), never writes its `--out` file and the adapters are not in the repo (`CS 02`), or returns hardcoded aggregates instead of scoring examples (`CS 04`); `CS 05`/`CS 06` need the owner's private corpus config and judge server to re-judge, so no offline rebuild is claimed there either. The published aggregates and the findings ship; the per-example records were not vendored. |

**Latency is a measurement, not an output.** The gateway harness times itself
in wall-clock, so its p50/p95 differ between runs and between machines
(measured: 2.59–3.76 ms p95 on one host). Every other field is deterministic.
The runner therefore compares the deterministic fields byte-for-byte and
reports latency separately, with the committed value alongside. A latency
difference is information, never a reproduction failure.

### Verified from a fresh clone

This is the check that matters, because it is the one **the reader**
performs. It was run for real — and the first run **failed**, which is
why this section exists.

```
$ git clone <repo> && cd <repo> && python3 -m pytest -q
148 passed, 5 skipped in 21.4s

$ python3 run_all_benchmarks.py --summary
SUMMARY: 5 not-reproducible · 14 reproduced        (exit 0)

$ git status --short
(clean — the run modified nothing)
```

*(Capture predates W882: the runner now also discloses `CS 05`/`CS 06` as aggregate-only stubs — current output is `SUMMARY: 5 not-reproducible · 14 reproduced`.)*

The `5` skips are the **vendored-vs-live-production comparisons**: they
compare the vendored copy of a production module against the live module,
which only exists in the author's workspace. They run there.

**What the first run found.** `CS 13` and `CS 14` import the production
modules under test, and those modules live outside this repository — so in
a clone they raised `ModuleNotFoundError` at import time and **pytest
stopped at collection**: no test ran at all, and only `6` benchmarks
reproduced. Every local test was blind to it, because the local
environment *has* those modules. A green suite in the author's
environment is not evidence that the artifact works for the reader.

**The fix.** Each of those two harnesses now falls back to a **vendored
copy** of the production logic when the production module is unreachable.
The vendored copy is not a reimplementation: `_regen_vendor.py` parses the
production module's AST and copies the **exact source** of the elements
under test, then **imports its own output** to prove it works. A test
compares the vendored source against the production source element by
element whenever both are available.

The production pool ids name real infrastructure, so the vendored ladder
is published **by position** under role-descriptor names — a test proves
the production id at position *i* maps to the published name at position
*i*, and that no production id appears in the file.

### The vendored path was checked, not assumed

Source-code identity does **not** automatically imply measurement
identity: a vendored copy can be present, non-empty, and still measure
something different. So the two paths were compared by their output
hashes — the hash of the raw per-case records, which is what the case
studies cite.

| Study | Workspace (live production module) | Fresh clone (vendored copy) |
|---|---|---|
| `CS 13` | `raw_sha256: d17e3e305c7ccd19…` | `raw_sha256: d17e3e305c7ccd19…` |
| `CS 14` | `raw_sha256: 4e875e668ffc31b5…` | `raw_sha256: 4e875e668ffc31b5…` |
| `CS 15` | `raw_sha256: cfb3976427a0cd94…` | `raw_sha256: cfb3976427a0cd94…` |
| `CS 16` | `raw_sha256: 7df7f5b3f382…` | `raw_sha256: 7df7f5b3f382…` |
| `CS 17` | `raw_sha256: 64ff121394b4…` | `raw_sha256: 64ff121394b4…` |
| `CS 18` | `raw_sha256: 6456080e09ec…` | `raw_sha256: 6456080e09ec…` |
| `CS 19` | `raw_sha256: 4a7d49a477c9…` | `raw_sha256: 4a7d49a477c9…` |
| `CS 20` | `raw_sha256: 62fa0cd96dbc…` | `raw_sha256: 62fa0cd96dbc…` |

**Identical.** The same holds for `CS 10`, `CS 11` and `CS 12`. The
vendored path does not merely look like the production path — it emits
the **same bytes**.

The other ways a clone can diverge were also checked and ruled out: the
repo has **no** Git LFS, **no** submodules and **no** `.gitattributes`
(the vendored files are ordinary Git blobs, and their on-disk sizes match
the objects in the commit), and none of the offline harnesses reads an
environment variable, a config file or any other external state.

---

## The site

A built, self-contained portfolio site lives in [`site/`](site/) — one page per
case study plus an index, with the demo reel embedded. No framework, no CDN,
no build step: it renders offline from `file://` and from GitHub Pages.

- **Published:** <https://jonathonhendersonphd.com>
- **Locally:** open [`site/index.html`](site/index.html) in a browser, or serve
  the repo root (`python3 -m http.server`) and browse `/site/`.

Every link on the site is relative, so it resolves identically from the
subdirectory (`/ai-eval-portfolio/`), from `/site/` on a local server, and
from a `file://` URL.

**Subdirectory requirement.** GitHub Pages project sites are served from
`https://<owner>.github.io/<repo>/`, so the site must work one directory
deep — not only from a domain root. It does: every `href`/`src`/`poster` on
the site is relative (`eval-benchmark-reproducibility.html`,
`media/dewey-highlight-reel-20261129.mp4`, `style.css`), there are no
root-absolute (`/…`) or parent-relative (`../…`) references anywhere, and
`site/.nojekyll` stops Pages from running the tree through Jekyll (which
would strip the underscore directories). Verified by serving the artifact
under a `/ai-eval-portfolio/` path and crawling every link: **35/35** HTML routes
and **48/48** mirrored assets return HTTP 200, including the 2.1 MB reel.

The site is generated by `build_portfolio_site.py`, which **parses these
markdown case studies** and extracts every number and artifact path from them,
so the published page cannot drift from the source of truth. Editing a case
study and rebuilding is what updates the site. See "On the site build" under
[Structure](#structure) for where that script lives.

**The architecture tour.** [`site/architecture.html`](site/architecture.html) maps
the production systems end to end. Each component is drawn as a
clickable SVG box carrying its own headline figure; clicking it opens the
measured latency / accuracy / safety numbers behind that box and names the
artifact they came from. Its numbers come from the same build-time extract as
the playground, so the two pages cannot disagree about a measurement.

**The 60-second hiring-manager proof matrix.**
[`site/proof-matrix.html`](site/proof-matrix.html) maps the five Staff+
AI-evaluation interview pillars — judge calibration & decoy gates,
deterministic multi-agent governance, Meta-MCP context firewalls,
temporal/spatial multimodal QA, reproducible benchmark harnesses — to all
thirty-six studies. For each study it reports the **measured delta** (two
measured numbers and the difference between them, never a bare level), a
1-click link to the script that produces it, and a 1-click link to the
playground panel that re-derives it in a browser. The table in this README is
generated from the same extracted data, so the two cannot disagree.

**Live interview mode.** [`site/interview-mode.html`](site/interview-mode.html) is
the screen-share page: five 3-minute structured system-design walkthrough
cards (CS 10, CS 11, CS 12, CS 13, CS 15), each carrying the opening claim,
two measured numbers and the delta, a six-beat read-aloud script, a 3:00
timer and 1-click links to the case study, the runnable script and the
playground panel. Below them is the **principal-panel trade-off Q&A**: the
question a panel pushes on, the **measured** cost side, why it is a real
trade, and the answer. Every one of those cost sides is extracted from the
committed run artifact, so the trade-off answers are checkable rather than
rhetorical. The page is static, zero-backend and keyboard-driven
(`j`/`k` between cards, `t` for the timer, `?` for the shortcut map), and it
prints to a one-page-per-card cheat sheet.

**The interactive playground.** [`site/playground.html`](site/playground.html) is a
static, zero-backend page with **14 interactive simulator panels** that let a
reader exercise the harnesses directly in the browser: strict vs loose judge
rubrics with cluster-bootstrap intervals (CS 08 / CS 09), `context_integrity.v1`
firewall rules (CS 10), multimodal identity-threshold curves (CS 12 / CS 15),
CUA grounding & coordinate-ruler / ROI perceptual gates (CS 13 / CS 16),
multi-provider quota routing (CS 14), memory split-brain, node-parity, gateway
canary, ledger isolation, Unified-KV, RDNA4 speculative decoding, Viseme graph,
and the OTel GenAI sandbox. There is no server, no API and no network call:
the numbers are extracted from the run artifacts at build time and embedded in
the page, so the page cannot drift from the evidence the case studies cite.

**Deployment.** `.github/workflows/pages.yml` deploys `site/` to GitHub Pages
as a project site, so it is served from `/ai-eval-portfolio/`. Pages is
already enabled on the Actions source (`build_type=workflow`,
`https_enforced=true`); the site goes live when the local commits are pushed.

## What these works do NOT claim

The limits are as load-bearing as the numbers. Each writeup states its own;
this is the aggregate.

- **These are not leaderboard SOTA claims.** They are reproducible bands on
  small, fixed subsets with honest confidence intervals.
- **`CS 01`, `CS 02`, `CS 04`, `CS 05` and `CS 06` are disclosed stubs; the first three ship aggregates, not per-example records.**
  Their vendored harnesses have placeholder scorer bodies — see
  [What reproduces, and what does not](#what-reproduces-and-what-does-not).
  The other fifteen (`CS 03`, `CS 07`–`CS 20`) ship raw per-example records
  or deterministic offline harnesses.
- **`CS 03`'s rank statistics rest on n=8 human-labelled sheets.** Directional,
  not settled.
- **`CS 07`'s headline is a NEGATIVE result.** The agreement metric it reports
  is degenerate (κ = 0.0 on single-class marginals) — that is the finding, not
  an oversight.
- **`CS 08` rests on n=50 synthetic items on a single model** — which is
  exactly the limit `CS 09` removes. `CS 09`'s hosted binary comparison is
  **underpowered** at n=50 (CI width ±0.4): its hosted cell cannot overturn
  the local one in either direction. Under the correct cluster bootstrap only
  ONE effect survives — the strict prompt's advantage on tag extraction, on
  the hosted model.
- **`CS 10`'s latency is a measurement**, not a deterministic output, and
  differs between machines.
- **`CS 11`'s 42.14% `UNKNOWN` band is deliberate.** Those criteria are
  judgment-dependent and are labelled, not guessed.
- **`CS 12`'s clips are synthetic embeddings**, not production footage; the
  40-clip benchmark measures the gate, not a model's quality.
- **`CS 15`'s corpus is synthetic unit vectors, not rendered frames**, so it
  measures the identity **gate**, not any face encoder's accuracy. Two of its
  limits are load-bearing and stated in the artifact itself: the attribute
  judge's win on the true attribute collision depends on a VLM misread (a
  perfect VLM would accept that clip — the extended roster rejects it
  structurally), and the combined gate costs one true positive, rejecting a
  correct subject rendered below the absolute threshold. The corpus reads **no
  image, video or likeness**; every id is synthetic.
- **No employment-history, credential, or third-party publication claims**
  appear anywhere in this repo.

---

## Structure

```
.github/workflows/eval-regression-ci.yml
                     offline CI gate: recomputes benchmarks, runs pytest,
                     asserts zero artifact mutation on push/PR
run_all_benchmarks.py  the one-command offline runner: recomputes every
                     reproducible benchmark and checks it against the
                     committed artifact (see "One command, every number")
test_run_all_benchmarks.py
                     the runner's own contract: 12 tests, including that
                     a QA run never mutates a committed artifact
test_reel_pin.py      the pinned demo reel's own guard: 8 tests, including
                     that the reel is still the FIRST section of this
                     README and of the site, that both copies still match
                     the sha quoted above, and that the guard rejects a
                     deliberately broken pin
test_ci_workflow_contract.py
                     the CI & 30s landing contract: 6 tests, including YAML
                     validity, 30-second landing rigor, and runs/ coverage
test_playbook_crosslinks.py
                     bidirectional cross-link & anchor verifier across
                     case-studies/*.md, docs/onsite-enterprise-ai-eval-practice.md,
                     and built engagement HTML templates (5 tests)
docs/                onsite-enterprise-ai-eval-practice.md — On-Site Enterprise
                     AI Evaluation Practice Playbook & 2-Week SOW Kit (CS 01–CS 36)
site/                the built portfolio site (index + one page per case
                     study, the interactive playground, the architecture
                     tour, the 60-second hiring-manager proof matrix,
                     embedded reel, stylesheet, favicon) — this is
                     what GitHub Pages publishes
Jonathon-Henderson-AI-Systems-Architecture-Brief.pdf
                     a 2-page executive handout: the production systems,
                     their measured metrics, the case studies, and the
                     reproduce commands. Every number in it is read from
                     the run artifacts at build time and verified.
media/                pinned 30-sec SFW demo reel (see above)
tools/                build_highlight_reel.py — regenerates the reel
case-studies/        the writeups (methodology, results, failure modes, limits)
runs/<study>/        companion artifacts per study:
                     harness code, subset configs, results.json
matcher-bench/       standalone stdlib-only eval bench (3 same-person
                     consistency signals for multimodal judges) with tests
projects/agent-triad-eval/
                     tri-axis agent-eval suite (completion / faithfulness /
                     tool reliability): runnable CLI + deterministic HTML report
projects/rag-faithfulness-lab/
                     RAG citation-faithfulness analyzer: synthetic corpus,
                     support-rule scoring, confusion-matrix SVG, CLI demo
projects/prompt-injection-arena/
                     offline red-team harness: 8-category multi-turn
                     attack taxonomy × 5 rule defenders, ASR matrix,
                     dark-mode SVG infographics, CLI demo
```

Each `runs/` directory is self-contained: README with exact commands,
fixed seed, declared subset sizes, and a `results.json` that is diffable
across runs.

**On `raw/` scores — exactly which runs ship them, and why.**

| Run | Per-example `raw/` in this repo? | Why |
|---|---|---|
| `runs/judge-compare/` | **YES** — 3 JSONL, 8 samples each | CS 03: `compute_results.py` reads the committed per-judge JSONL plus `human_labels.json` and regenerates the metric block of `results.json` byte-identically. |
| `runs/eval-bench-repro/` | **NO** | CS 01: vendored `eval_harness.py` is a scaffold whose per-benchmark scorers are placeholders; original per-example outputs were not vendored. |
| `runs/lora-domain-eval/` | **NO** | CS 02: vendored `eval_base_vs_lora.py` has a placeholder `score_one()` and the trained adapters are not in the repo. |
| `runs/safety-pipeline/` | **NO** | CS 04: vendored `pipeline.py` returns hardcoded aggregates and creates an empty `raw/` directory with no per-example files. |
| `runs/eval-pipeline-production/` | **YES** — `raw/` 5 JSONL (production/neutral × oneline/strictJSON + replicate) | CS 05 / CS 06: every gate decision and golden-set case (with SHA-256 of exact bytes judged) is committed; `test_golden_set.py` + `test_gate_golden_set.py` run offline against them. |
| `runs/judge-consistency/` | **YES** — `per_video.<clip>.runs[]` inside `results.json` | CS 07: `metrics.py` recomputes the agreement/kappa block from committed answers, and `discrimination_check.py` recomputes the degeneracy verdict offline. |
| `runs/text-judge-consistency/` | **YES** — `raw_outputs`, 150 entries in `results.json` and `results_loose.json` | CS 08 / CS 09: `compute_matrix.py` recomputes every strict-vs-loose table figure and 10-entity cluster bootstrap from committed answers. |
| `runs/meta-mcp-firewall/` | **YES** — `raw/cases.jsonl` (60 cases) | CS 10: offline deterministic harness (`eval_gateway.py` + `test_meta_mcp_firewall.py`) regenerates `results.json` and `raw/cases.jsonl` in `<1s` with zero credentials. |
| `runs/multi-agent-falsification/` | **YES** — `raw/verification_cases.jsonl` (48 cases) | CS 11: offline deterministic harness (`eval_orchestrator.py` + `test_multi_agent_falsification.py`) reproduces ledger fault controls, starvation simulation, and verifier metrics. |
| `runs/multimodal-temporal-qa/` | **YES** — `raw/clips.jsonl` (40 clips) + `raw/frames.jsonl` (40 clips × 8 per-frame cosines + 3 decoy medians) | CS 12: offline deterministic harness (`eval_video_qa.py` + `test_multimodal_temporal_qa.py`) reproduces TMP race isolation, 40-clip QA metrics, and 1 px stereo parallax search (`fa93579c3512`). |
| `runs/vlm-grounding-eval/` | **YES** — `raw/grounding_cases.jsonl` (240 cases) | CS 13: offline deterministic harness (`eval_grounding.py` + `test_vlm_grounding.py`) reproduces 85.42% grounding accuracy, 100% refusal, and 24/24 truncated-JSON drift (`d17e3e305c7c`). |
| `runs/provider-routing-eval/` | **YES** — `raw/routing_cases.jsonl` (63 cases across 9 pools × 7 behaviours) | CS 14: offline deterministic harness (`eval_routing.py` + `test_provider_routing.py`) reproduces 63/63 busy-vs-dead separation, 18 → 0 burned rungs, and 9-rung SHA-256 ladder pin (`4e875e668ffc`). |
| `runs/decoy-roster-identity-gate/` | **YES** — `raw/frames.jsonl` (88 frames) + `raw/clips.jsonl` (11 clips) | CS 15: offline deterministic harness (`eval_decoy_roster.py` + `test_decoy_roster.py`) reproduces identity-gate ROC, confusion, roster-coverage counterfactual, and negative controls (`cfb3976427a0`). |
| `runs/coordinate-ruler-perceptual-gate/` | **YES** — `raw/grounding_trials.jsonl` (360 trials) + `raw/perceptual_episodes.jsonl` (96 episodes) | CS 16: offline deterministic harness (`eval_ruler_perceptual.py` + `test_ruler_perceptual.py`) reproduces `44.2% → 98.3%` grounding hit rate and `0%` ROI ambient FPR (`7df7f5b3f382`). |
| `runs/memory-split-brain-fact-drift/` | **YES** — `raw/split_brain_queries.jsonl` (120) + `raw/fact_drift_handoffs.jsonl` (96) | CS 17: offline deterministic harness (`eval_memory_drift.py` + `test_memory_drift.py`) reproduces `41.7% → 100.0%` dual-recall@5 and `100%` cross-lane fact-drift recall (`64ff121394b4`). |
| `runs/multimodal-reference-node-parity/` | **YES** — `raw/reference_sheet_purity.jsonl` (96) + `raw/node_parity_dispatch.jsonl` (120) | CS 18: offline deterministic harness (`eval_reference_node_parity.py` + `test_reference_node_parity.py`) reproduces `25.0% → 100.0%` purity recall and `50 → 0` corruptions (`6456080e09ec`). |
| `runs/silent-gateway-quota-rot/` | **YES** — `raw/gateway_canary_windows.jsonl` (120) + `raw/research_job_failover.jsonl` (96) | CS 19: offline deterministic harness (`eval_gateway_canary.py` + `test_gateway_canary.py`) reproduces `25.0% → 100.0%` HTTP-200 fault recall and `60 → 0` zero-finding jobs (`4a7d49a477c9`). |
| `runs/production-ledger-pollution-gate/` | **YES** — `raw/approval_queue_isolation.jsonl` (96) + `raw/ledger_retraction_replay.jsonl` (120) | CS 20: offline deterministic harness (`eval_ledger_pollution_gate.py` + `test_ledger_pollution_gate.py`) reproduces `36 → 0` live pollutions and `100%` two-pass replay fidelity (`62fa0cd96dbc`). |
| `runs/rag-abstention/` | **NO** (standalone tool, not a case-study harness) | Deterministic offline RAG citation-grounding & abstention benchmark (`tools/rag_abstention_bench.py` + `test_rag_abstention_bench.py`): synthetic 7-document corpus, 15 questions, abstention-threshold sweep; `results.json` regenerates byte-identically (md5 `14a8b5c67398a1ea2c58678864f1189c`). |
| `runs/tool-schema-repair/` | **NO** (standalone tool, not a case-study harness) | Deterministic offline tool-call schema-repair & retry-cost benchmark (`tools/tool_schema_eval.py` + `test_tool_schema_eval.py`): 17 malformed calls over 4 fictional schemas, 16 corruption classes; `results.json` regenerates byte-identically (md5 `77b8e647636b03d174ca7b7b297e1f90`). |
| `runs/eval-monitor-studio/` | **YES** — `telemetry.json` (5 scenarios) | Interactive 3-theme Eval Monitor Studio telemetry backing `site/eval-monitor-studio.html`: deterministic 5-scenario payloads, SVG health chart, and offline regression suite (`test_eval_monitor_telemetry.py`). |
| `runs/jepa-real-weights-eval/` | **YES** — `results.json` (`raw_sha256: 17076115f522`) | CS 29 real-weights latent-space diagnostics (`vjepa2`, `ijepa`, `dinov2`, `clip`, pinned HF SHAs in `model_revisions.json`): occlusion SNR, temporal-arrow AUC, RankME anisotropy, and raw-vs-centered cosine gap (`test_jepa_real_weights_eval.py`). |
| `runs/citation-grounding-report/` | **NO** (standalone tool, not a case-study harness) | Deterministic offline claim-to-source grounding report (`tools/citation_grounding_report.py` + `test_citation_grounding_report.py`, `73` pins): spec validation, `9` span-fault classes, per-sentence lexical coverage, per-source union character coverage, USR; regenerates `grounding_report.md` + `grounding_report.json` byte-identically (md5 `028d2d1a2584b73a21d85a2a612773ce`). |

So: **15 of the 18 case-study run directories ship per-example records** (13 with JSONL
files under `raw/` plus 2 with per-case outputs embedded in `results.json`).
The other 2 `runs/` directories (`rag-abstention`, `tool-schema-repair`) are standalone offline tools, not case-study harnesses, and ship only their `results.json` + chart. For the remaining 3 disclosed stub runs (`CS 01`, `CS 02`, `CS 04`), the
aggregates in `results.json` are shipped and internally consistent (Wilson 95%
CIs recompute from `(score, N)`), while each run's README explains why `raw/`
was not vendored and no case study cites a missing `raw/` path as evidence.

**On the site build.** `site/` is generated from `case-studies/*.md` by
`build_portfolio_site.py`, which parses the markdown and extracts the
numbers, so the published page cannot drift from the source of truth. That
script lives outside this repo (it is a local build tool, not part of the
published artifact); editing a case study and rebuilding is what updates
`site/`.

## Methodology principles

- **Fixed seeds, fixed subsets.** Every run declares its sampling rule in
  `subset_config.json` (e.g. 100-example benchmark subsets, seed 42; safety
  categories at 200/150/100) with 95% Wilson intervals, never cherry-picked
  numbers.
- **Negative results ship too.** Each study has a failure-modes section and
  an explicit "what this does *not* claim" list.
- **Sanitized for publication.** Internal hostnames, private dataset paths,
  and character identifiers are replaced with generic placeholders; raw
  images are not vendored — only anonymized scores.

## Reproduce

```bash
# 1. every offline benchmark, checked against the committed artifacts
python3 run_all_benchmarks.py --summary

# 2. the full regression suite (6080 tests, no credentials, no network)
pytest -q

# 3. the standalone judge-matching bench
cd matcher-bench && pip install -r requirements.txt && pytest tests/

# 4. the tri-axis agent-eval suite (offline, rule-based judges, no credentials)
cd projects/agent-triad-eval && PYTHONPATH=src pytest -q tests   # 51 tests

# 5. the RAG citation-faithfulness lab (offline, rule-based, no credentials)
cd projects/rag-faithfulness-lab && PYTHONPATH=src pytest -q tests   # 15 tests

# 6. the prompt-injection arena (offline red-team harness, no credentials)
cd projects/prompt-injection-arena && PYTHONPATH=src pytest -q tests   # 20 tests

# 7. the reel (ffmpeg, Pillow, DejaVu fonts)
python3 tools/build_highlight_reel.py
```

The reel build is deterministic — no clocks, no randomness, no network, and no
internal hostnames on screen. Rebuilding it here (ffmpeg 6.1.1 / Pillow 12.3.0)
reproduced the pinned file byte-for-byte, sha256 `231cfd8c…cbcb7`.

**The full test suite:**

```bash
pytest -q        # 6080 collected
```

**6080 tests in this repo** (measured `pytest -q --collect-only`, 2026-12-22;
wave 105 added `73` of them and wave 106 added `32` to the CSV Pareto
scatter suite — `test_csv_pareto_scatter_html.py` now pins `73` across the
latency AND cost axes; wave 290 added `38` to the reading-index-grid suite
— `test_reading_index_grid_html.py`), covering the offline harnesses
(`CS 10`–`CS 20`),
the two golden-set suites (`CS 05`/`CS 06`), the judge-consistency
discrimination check (`CS 07`), the matcher bench, the CI & 30-second landing
contract (`test_ci_workflow_contract.py`), the case-study JSON-LD + canonical-URL
audit (`test_wave64_case_study_jsonld_canonical_audit.py`), the playbook & case-study
cross-link gate (`test_playbook_crosslinks.py`), the benchmark runner's own contract
(that each benchmark reproduces, that the runner never mutates a committed
artifact, and that the disclosed stubs stay disclosed), and the pinned demo
reel's own guard (that it is still the first section, that both copies still
match the quoted sha, and that the guard rejects a deliberately broken pin).

The claim-to-source grounding report (`tools/citation_grounding_report.py` +
`test_citation_grounding_report.py`) contributes `73` pins over span faults,
coverage maths, unsupported-sentence ratio, union character coverage, Markdown
escaping, determinism and rc codes.

Separate site-build, Playwright, and export-parity gates run in the parent
workspace outside this standalone repository.

The larger harnesses (`runs/*/`) that need a model server are the ones
`run_all_benchmarks.py` reports as STUB; each run README lists the exact
invocation and says what it does and does not produce. See
[What reproduces, and what does not](#what-reproduces-and-what-does-not) and
"On `raw/` scores" below.

## License

MIT (see `matcher-bench/LICENSE`; applies to the code in this repo).
