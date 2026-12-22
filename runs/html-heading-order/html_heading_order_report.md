# check-html-heading-order.md

schema: l3-portfolio/check-html-heading-order/v1

files_scanned: 217
headings_total: 1624
skipped_levels: 7
duplicate_h1s: 3
headings_in_comments: 3

## Findings

- `ops/qa/heading_order_fixture/bad.html:9` **skipped-level**: h5 follows h3 (skip); demote to h4
- `ops/qa/heading_order_fixture/bad.html:11` **duplicate-h1**: duplicate <h1> (#2 in document); the first H1 is the page title; demote to <h2>
- `ops/qa/heading_order_fixture/bad.html:16` **skipped-level**: h4 follows h2 (skip); demote to h3
- `ops/qa/html_heading_fixture/bad.html:6` **skipped-level**: h3 follows h1 (skip); demote to h2
- `ops/qa/html_heading_fixture/bad.html:7` **duplicate-h1**: duplicate <h1> (#2 in document); the first H1 is the page title; demote to <h2>
- `ops/qa/html_heading_fixture/bad.html:8` **skipped-level**: h4 follows h2 (skip); demote to h3
- `runs/calibration-abstention/index.html:53` **skipped-level**: h3 follows h1 (skip); demote to h2
- `tools/reading_order_example.html:14` **duplicate-h1**: duplicate <h1> (#2 in document); the first H1 is the page title; demote to <h2>
- `tools/reading_order_example.html:17` **skipped-level**: h4 follows h2 (skip); demote to h3
- `tools/reading_order_example.html:29` **skipped-level**: h6 follows h2 (skip); demote to h3

## Remediation (dry-run diff)

`ops/qa/heading_order_fixture/bad.html`:

```diff
--- ops/qa/heading_order_fixture/bad.html (original)
+++ ops/qa/heading_order_fixture/bad.html (patched)
@@ -6,12 +6,12 @@
 <h1>Real Title</h1>
 <h2>Section A</h2>
 <h3>Sub A</h3>
-<h5>Skips to five</h5>
+<h4>Skips to five</h4>
 <h4>Descent is fine</h4>
-<h1>Duplicate H1</h1>
+<h2>Duplicate H1</h2>
 <h3>Jump after h1</h3>
-<H2 CASE> and <h6>UP</h6>
+<h2 CASE> and <h6>UP</h6>
 <header>not a heading</header>
 <h1 id="third">Third H1</h1>
-<h2>a</h2><h4>b</h4>
+<h2>a</h2><h3>b</h3>
 </body></html>
```

`ops/qa/html_heading_fixture/bad.html`:

```diff
--- ops/qa/html_heading_fixture/bad.html (original)
+++ ops/qa/html_heading_fixture/bad.html (patched)
@@ -3,9 +3,9 @@
 <head><title>Heading Order Bad Fixture</title></head>
 <body>
 <h1>Page Title</h1>
-<h3>Skips H2</h3>
-<h1>Duplicate H1</h1>
-<h4>Deep Skip</h4>
+<h2>Skips H2</h2>
+<h2>Duplicate H1</h2>
+<h3>Deep Skip</h3>
 <h2>Back To H2</h2>
 </body>
 </html>
```

`runs/calibration-abstention/index.html`:

```diff
--- runs/calibration-abstention/index.html (original)
+++ runs/calibration-abstention/index.html (patched)
@@ -50,7 +50,7 @@
 risk-coverage curve (does abstaining on low confidence cut hallucination?).</p>
 </header>
 
-<div class="cards"><div class="card"><h3>Calibrated (confidence = true probability)</h3><div class="num">ECE 0.0100</div><dl><dt>formula</dt><dd><code>conf = p</code></dd><dt>Brier</dt><dd>0.167500</dd><dt>MCE</dt><dd>0.0167</dd><dt>AURC</dt><dd>0.2305</dd></dl></div><div class="card"><h3>Overconfident (0.5 + 0.5 x true probability)</h3><div class="num">ECE 0.2500</div><dl><dt>formula</dt><dd><code>conf = 0.5 + 0.5 * p</code></dd><dt>Brier</dt><dd>0.250625</dd><dt>MCE</dt><dd>0.4458</dd><dt>AURC</dt><dd>0.2305</dd></dl></div><div class="card"><h3>Confidence-blind (constant 0.90)</h3><div class="num">ECE 0.4000</div><dl><dt>formula</dt><dd><code>conf = 0.90 (constant)</code></dd><dt>Brier</dt><dd>0.410000</dd><dt>MCE</dt><dd>0.4000</dd><dt>AURC</dt><dd>-</dd></dl></div></div>
+<div class="cards"><div class="card"><h2>Calibrated (confidence = true probability)</h2><div class="num">ECE 0.0100</div><dl><dt>formula</dt><dd><code>conf = p</code></dd><dt>Brier</dt><dd>0.167500</dd><dt>MCE</dt><dd>0.0167</dd><dt>AURC</dt><dd>0.2305</dd></dl></div><div class="card"><h3>Overconfident (0.5 + 0.5 x true probability)</h3><div class="num">ECE 0.2500</div><dl><dt>formula</dt><dd><code>conf = 0.5 + 0.5 * p</code></dd><dt>Brier</dt><dd>0.250625</dd><dt>MCE</dt><dd>0.4458</dd><dt>AURC</dt><dd>0.2305</dd></dl></div><div class="card"><h3>Confidence-blind (constant 0.90)</h3><div class="num">ECE 0.4000</div><dl><dt>formula</dt><dd><code>conf = 0.90 (constant)</code></dd><dt>Brier</dt><dd>0.410000</dd><dt>MCE</dt><dd>0.4000</dd><dt>AURC</dt><dd>-</dd></dl></div></div>
 
 <h2>The chart</h2>
 <figure><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 840" width="880" height="840" role="img" aria-labelledby="cae-title cae-desc">
```

`tools/reading_order_example.html`:

```diff
--- tools/reading_order_example.html (original)
+++ tools/reading_order_example.html (patched)
@@ -11,10 +11,10 @@
     <nav aria-label="Main navigation"><a href="/">Home</a></nav>
   </header>
   <main>
-    <h1>Fixture page</h1>
+    <h2>Fixture page</h2>
     <section aria-label="Intro">
       <h2>Introduction</h2>
-      <h4>Skipped subsection</h4>
+      <h3>Skipped subsection</h3>
       <h3>   </h3>
     </section>
     <article>
@@ -26,6 +26,6 @@
   <footer>
     <h2>Footer note</h2>
   </footer>
-  <aside><h6>Deep skip</h6></aside>
+  <aside><h3>Deep skip</h3></aside>
 </body>
 </html>
```

## Per-file totals

- `ops/qa/anchor_fixture/broken.html`: headings=1 skipped=0 dup_h1=0
- `ops/qa/anchor_fixture/good.html`: headings=2 skipped=0 dup_h1=0
- `ops/qa/example_site/about.html`: headings=1 skipped=0 dup_h1=0
- `ops/qa/example_site/index.html`: headings=1 skipped=0 dup_h1=0
- `ops/qa/heading_order_fixture/bad.html`: headings=9 skipped=2 dup_h1=1
- `ops/qa/heading_order_fixture/good.html`: headings=6 skipped=0 dup_h1=0
- `ops/qa/html_heading_fixture/bad.html`: headings=5 skipped=2 dup_h1=1
- `ops/qa/html_heading_fixture/good.html`: headings=4 skipped=0 dup_h1=0
- `ops/qa/jsonld_fixture/bad.html`: headings=1 skipped=0 dup_h1=0
- `ops/qa/jsonld_fixture/good.html`: headings=1 skipped=0 dup_h1=0
- `ops/qa/meta_og_fixture/bad.html`: headings=1 skipped=0 dup_h1=0
- `ops/qa/meta_og_fixture/dup.html`: headings=1 skipped=0 dup_h1=0
- `ops/qa/meta_og_fixture/good.html`: headings=1 skipped=0 dup_h1=0
- `ops/qa/meta_og_fixture/long.html`: headings=1 skipped=0 dup_h1=0
- `projects/agent-triad-eval/runs/baseline/report.html`: headings=9 skipped=0 dup_h1=0
- `projects/agent-triad-eval/runs/oracle/report.html`: headings=9 skipped=0 dup_h1=0
- `projects/inference-roi-lab/out/inference_roi.html`: headings=4 skipped=0 dup_h1=0
- `projects/mcp-reliability-bench/out/mcp_reliability_chart.html`: headings=4 skipped=0 dup_h1=0
- `projects/prompt-injection-arena/runs/all/report.html`: headings=6 skipped=0 dup_h1=0
- `projects/prompt-injection-arena/runs/all/rerendered/report.html`: headings=6 skipped=0 dup_h1=0
- `projects/rag-faithfulness-lab/runs/all/report.html`: headings=5 skipped=0 dup_h1=0
- `projects/rag-faithfulness-lab/runs/all/rerendered/report.html`: headings=5 skipped=0 dup_h1=0
- `runs/action-cost-pareto-card/card.html`: headings=3 skipped=0 dup_h1=0
- `runs/agent-trajectory-timeline/preview.html`: headings=1 skipped=0 dup_h1=0
- `runs/asset-budget-bars/budget_bars.html`: headings=1 skipped=0 dup_h1=0
- `runs/asset-budget/scorecard.html`: headings=3 skipped=0 dup_h1=0
- `runs/atom-reader-html/atom_reader.html`: headings=5 skipped=0 dup_h1=0
- `runs/attack-surface-heatmap/heatmap.html`: headings=1 skipped=0 dup_h1=0
- `runs/audit-summary-sheet/sheet.html`: headings=5 skipped=0 dup_h1=0
- `runs/bbox-overlay-compare/preview.html`: headings=4 skipped=0 dup_h1=0
- `runs/bbox-overlay-preview/preview.html`: headings=4 skipped=0 dup_h1=0
- `runs/bench-changelog-diff-card/card.html`: headings=3 skipped=0 dup_h1=0
- `runs/benchmark-delta-waterfall/benchmark_delta_waterfall.html`: headings=5 skipped=0 dup_h1=0
- `runs/breadcrumb-nav/breadcrumb_nav.html`: headings=4 skipped=0 dup_h1=0
- `runs/calibration-abstention/index.html`: headings=11 skipped=1 dup_h1=0
- `runs/case-study-filter-index/filter_index.html`: headings=5 skipped=0 dup_h1=0
- `runs/case-study-filter-index/live_filter_index.html`: headings=8 skipped=0 dup_h1=0
- `runs/case-study-jsonld/case_study_jsonld.html`: headings=4 skipped=0 dup_h1=0
- `runs/case-study-md-html/case-study-24-fishstream-ttfa-wcag.html`: headings=9 skipped=0 dup_h1=0
- `runs/case-study-md-html/case-study-25-qwen4-3toad-mtp-cache-agent914.html`: headings=21 skipped=0 dup_h1=0
- `runs/case-study-md-html/case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.html`: headings=8 skipped=0 dup_h1=0
- `runs/case-study-md-html/case-study-27-jepa-world-model-latent-prediction-eval.html`: headings=13 skipped=0 dup_h1=0
- `runs/case-study-md-html/case-study-28-test-time-compute-verifier-eval.html`: headings=13 skipped=0 dup_h1=0
- `runs/case-study-md-html/case-study-29-jepa-vs-llm-eval-translation-matrix.html`: headings=9 skipped=0 dup_h1=0
- `runs/case-study-md-html/case-study-30-coding-rl-verifiable-rewards-eval.html`: headings=13 skipped=0 dup_h1=0
- `runs/case-study-md-html/case-study-31-live-3toad-moe-kv-slo.html`: headings=13 skipped=0 dup_h1=0
- `runs/case-study-md-html/case-study-32-otel-genai-trace-silent-zombie.html`: headings=12 skipped=0 dup_h1=0
- `runs/case-study-md-html/case-study-33-guardrail-injection-precision-recall.html`: headings=12 skipped=0 dup_h1=0
- `runs/case-study-md-html/case-study-34-citation-entailment-pareto.html`: headings=13 skipped=0 dup_h1=0
- `runs/case-study-md-html/case-study-35-adversarial-guardrail-rag-eval.html`: headings=12 skipped=0 dup_h1=0
- `runs/case-study-md-html/case-study-36-test-time-compute-memory-eval.html`: headings=13 skipped=0 dup_h1=0
- `runs/case-study-md-html/case_study_md_example.html`: headings=4 skipped=0 dup_h1=0
- `runs/case-study-md-html/coordinate-ruler-perceptual-gate.html`: headings=11 skipped=0 dup_h1=0
- `runs/case-study-md-html/decoy-roster-identity-gate.html`: headings=20 skipped=0 dup_h1=0
- `runs/case-study-md-html/eval-benchmark-reproducibility.html`: headings=19 skipped=0 dup_h1=0
- `runs/case-study-md-html/eval-pipeline-production.html`: headings=25 skipped=0 dup_h1=0
- `runs/case-study-md-html/golden-set-construction.html`: headings=20 skipped=0 dup_h1=0
- `runs/case-study-md-html/judge-inter-run-consistency.html`: headings=11 skipped=0 dup_h1=0
- `runs/case-study-md-html/judge-prompt-variant-comparison.html`: headings=11 skipped=0 dup_h1=0
- `runs/case-study-md-html/judge-prompt-variant-matrix.html`: headings=20 skipped=0 dup_h1=0
- `runs/case-study-md-html/lora-eval-on-domain-corpus.html`: headings=19 skipped=0 dup_h1=0
- `runs/case-study-md-html/memory-split-brain-and-fact-drift-gate.html`: headings=8 skipped=0 dup_h1=0
- `runs/case-study-md-html/meta-mcp-tool-discovery-firewall.html`: headings=14 skipped=0 dup_h1=0
- `runs/case-study-md-html/multi-agent-falsification-gates.html`: headings=13 skipped=0 dup_h1=0
- `runs/case-study-md-html/multimodal-judge-comparison.html`: headings=20 skipped=0 dup_h1=0
- `runs/case-study-md-html/multimodal-reference-purity-and-node-parity-gate.html`: headings=8 skipped=0 dup_h1=0
- `runs/case-study-md-html/multimodal-temporal-qa-calibration.html`: headings=14 skipped=0 dup_h1=0
- `runs/case-study-md-html/multi-provider-quota-routing.html`: headings=12 skipped=0 dup_h1=0
- `runs/case-study-md-html/safety-eval-pipeline.html`: headings=18 skipped=0 dup_h1=0
- `runs/case-study-md-html/silent-gateway-quota-rot-and-canary-failover.html`: headings=8 skipped=0 dup_h1=0
- `runs/case-study-md-html/test-suite-production-ledger-pollution-gate.html`: headings=8 skipped=0 dup_h1=0
- `runs/case-study-md-html/vlm-computer-use-grounding.html`: headings=10 skipped=0 dup_h1=0
- `runs/case-study-metric-bars/bars.html`: headings=1 skipped=0 dup_h1=0
- `runs/case-study-og-card-html/og_card.html`: headings=2 skipped=0 dup_h1=0
- `runs/citation-grounding-matrix/index.html`: headings=6 skipped=0 dup_h1=0
- `runs/confusion-drilldown-card/card.html`: headings=3 skipped=0 dup_h1=0
- `runs/confusion-drilldown-card/zero-class.html`: headings=3 skipped=0 dup_h1=0
- `runs/confusion-matrix-heatmap/heatmap.html`: headings=6 skipped=0 dup_h1=0
- `runs/context-cache-explorer/index.html`: headings=4 skipped=0 dup_h1=0
- `runs/control-evidence-matrix/matrix.html`: headings=1 skipped=0 dup_h1=0
- `runs/csv-reliability-curve/reliability.html`: headings=1 skipped=0 dup_h1=0
- `runs/cua-click-offset-heatmap/preview.html`: headings=1 skipped=0 dup_h1=0
- `runs/cua-iou-calibration-card/card.html`: headings=5 skipped=0 dup_h1=0
- `runs/cua-retry-funnel/funnel.html`: headings=1 skipped=0 dup_h1=0
- `runs/cwv-budget-scorecard/scorecard.html`: headings=1 skipped=0 dup_h1=0
- `runs/defense-matrix-showcase/index.html`: headings=5 skipped=0 dup_h1=0
- `runs/dom-action-diff-viewer/preview.html`: headings=2 skipped=0 dup_h1=0
- `runs/ece-calibration-curve/calibration.html`: headings=1 skipped=0 dup_h1=0
- `runs/error-taxonomy-matrix/matrix.html`: headings=1 skipped=0 dup_h1=0
- `runs/error-taxonomy-treemap/index.html`: headings=4 skipped=0 dup_h1=0
- `runs/eval-budget-widget/eval_budget_widget.html`: headings=1 skipped=0 dup_h1=0
- `runs/eval-cost-savings-card/savings.html`: headings=7 skipped=0 dup_h1=0
- `runs/eval-cost-table/table.html`: headings=1 skipped=0 dup_h1=0
- `runs/eval-failure-cluster-browser/explorer.html`: headings=3 skipped=0 dup_h1=0
- `runs/eval-failure-trend-explorer/explorer.html`: headings=4 skipped=0 dup_h1=0
- `runs/explainer-sheet/sheet.html`: headings=1 skipped=0 dup_h1=0
- `runs/glossary-tooltip-cards/cards.html`: headings=1 skipped=0 dup_h1=0
- `runs/grant-evidence-table/grant_evidence_table.html`: headings=1 skipped=0 dup_h1=0
- `runs/grant-timeline/timeline.html`: headings=18 skipped=0 dup_h1=0
- `runs/grounding-balance-card/balance.html`: headings=6 skipped=0 dup_h1=0
- `runs/grounding-confusion-gallery/preview.html`: headings=1 skipped=0 dup_h1=0
- `runs/grounding-filter-table/gft_page.html`: headings=1 skipped=0 dup_h1=0
- `runs/image-srcset-aspect/image_srcset_aspect.html`: headings=15 skipped=0 dup_h1=0
- `runs/impact-tiles/impact_tiles.html`: headings=1 skipped=0 dup_h1=0
- `runs/inter-rater-agreement/agreement.html`: headings=5 skipped=0 dup_h1=0
- `runs/latency-cost-scatter/index.html`: headings=5 skipped=0 dup_h1=0
- `runs/latency-throughput-frontier-card/card.html`: headings=5 skipped=0 dup_h1=0
- `runs/model-cost-quality-frontier-card/frontier_card.html`: headings=1 skipped=0 dup_h1=0
- `runs/multi-viewport-cls-scorecard/scorecard.html`: headings=2 skipped=0 dup_h1=0
- `runs/og-preview-card-html/og_preview_card.html`: headings=6 skipped=0 dup_h1=0
- `runs/one-pager-card/card.html`: headings=1 skipped=0 dup_h1=0
- `runs/pass-rate-trend-sparkline-card/sparkline_card.html`: headings=1 skipped=0 dup_h1=0
- `runs/pixel-diff-threshold-sweep/sweep.html`: headings=1 skipped=0 dup_h1=0
- `runs/prompt-injection-coverage-matrix/prompt_injection_coverage_matrix.html`: headings=1 skipped=0 dup_h1=0
- `runs/prompt-injection-defense-scorecard/scorecard.html`: headings=1 skipped=0 dup_h1=0
- `runs/prompt-leakage-report/report.html`: headings=1 skipped=0 dup_h1=0
- `runs/prompt-pack-exporter/workbook.html`: headings=18 skipped=0 dup_h1=0
- `runs/prompt-regression-diff/index.html`: headings=6 skipped=0 dup_h1=0
- `runs/rag-chunk-curve/index.html`: headings=7 skipped=0 dup_h1=0
- `runs/reading-index-grid/index.html`: headings=13 skipped=0 dup_h1=0
- `runs/refusal-helpfulness-frontier/frontier.html`: headings=1 skipped=0 dup_h1=0
- `runs/regression-diff-matrix/regression_diff_matrix.html`: headings=1 skipped=0 dup_h1=0
- `runs/release-readiness-gate/sheet.html`: headings=1 skipped=0 dup_h1=0
- `runs/resume-print/cv.html`: headings=14 skipped=0 dup_h1=0
- `runs/rubric-diff-html/diff.html`: headings=1 skipped=0 dup_h1=0
- `runs/rubric-weight-sensitivity/slope.html`: headings=1 skipped=0 dup_h1=0
- `runs/schema-repair-table/schema_repair_table.html`: headings=1 skipped=0 dup_h1=0
- `runs/seed-variance-boxplot/boxplot.html`: headings=1 skipped=0 dup_h1=0
- `runs/shortcut-cheat-sheet/cheat-sheet.html`: headings=5 skipped=0 dup_h1=0
- `runs/step-latency-svg/latency.html`: headings=1 skipped=0 dup_h1=0
- `runs/storyboard-html/storyboard.html`: headings=1 skipped=0 dup_h1=0
- `runs/svg-aria-enhancer/patched.html`: headings=1 skipped=0 dup_h1=0
- `runs/tool-error-recovery-flowchart/preview.html`: headings=1 skipped=0 dup_h1=0
- `runs/turn-degradation-sparkline/index.html`: headings=4 skipped=0 dup_h1=0
- `runs/viewport-hitbox-margin-card/card.html`: headings=3 skipped=0 dup_h1=0
- `site/adversarial-guardrail-rag-eval.html`: headings=4 skipped=0 dup_h1=0
- `site/adversarial-prompt-multimodal-injection-guardrail-precision-recall.html`: headings=4 skipped=0 dup_h1=0
- `site/agent-index.html`: headings=6 skipped=0 dup_h1=0
- `site/architecture.html`: headings=13 skipped=0 dup_h1=0
- `site/audit.html`: headings=12 skipped=0 dup_h1=0
- `site/audit-sample-deliverable.html`: headings=38 skipped=0 dup_h1=0
- `site/audit-scope-estimator.html`: headings=4 skipped=0 dup_h1=0
- `site/audit-sow.html`: headings=13 skipped=0 dup_h1=0
- `site/audit-sprint.html`: headings=20 skipped=0 dup_h1=0
- `site/case-studies/qwen4-3toad-mtp-cache-agent914.html`: headings=8 skipped=0 dup_h1=0
- `site/case-studies/rdna4-moe-speculative-inference-failover.html`: headings=9 skipped=0 dup_h1=0
- `site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html`: headings=6 skipped=0 dup_h1=0
- `site/case-studies/streaming-voice-vision-taint-a11y-verification.html`: headings=9 skipped=0 dup_h1=0
- `site/case-studies/unified-kv-vulkan-inference-recovery.html`: headings=8 skipped=0 dup_h1=0
- `site/case-studies/zero-flicker-viseme-motion-graph-avatar.html`: headings=10 skipped=0 dup_h1=0
- `site/citation-entailment-pareto.html`: headings=4 skipped=0 dup_h1=0
- `site/coding-rl-verifiable-rewards-eval.html`: headings=4 skipped=0 dup_h1=0
- `site/coordinate-ruler-perceptual-gate.html`: headings=12 skipped=0 dup_h1=0
- `site/decoy-roster-identity-gate.html`: headings=21 skipped=0 dup_h1=0
- `site/eval-benchmark-reproducibility.html`: headings=16 skipped=0 dup_h1=0
- `site/eval-cost-estimator.html`: headings=4 skipped=0 dup_h1=0
- `site/eval-monitor-studio.html`: headings=4 skipped=0 dup_h1=0
- `site/eval-pipeline-production.html`: headings=22 skipped=0 dup_h1=0
- `site/eval-reproduction-guide.html`: headings=11 skipped=0 dup_h1=0
- `site/eval-tier-cards.html`: headings=7 skipped=0 dup_h1=0
- `site/golden-set-construction.html`: headings=17 skipped=0 dup_h1=0
- `site/index.html`: headings=107 skipped=0 dup_h1=0
- `site/interview-mode.html`: headings=42 skipped=0 dup_h1=0
- `site/jepa-vs-llm-eval-translation-matrix.html`: headings=10 skipped=0 dup_h1=0
- `site/jepa-world-model-latent-prediction-eval.html`: headings=4 skipped=0 dup_h1=0
- `site/judge-inter-run-consistency.html`: headings=10 skipped=0 dup_h1=0
- `site/judge-prompt-variant-comparison.html`: headings=11 skipped=0 dup_h1=0
- `site/judge-prompt-variant-matrix.html`: headings=19 skipped=0 dup_h1=0
- `site/live-3toad-moe-kv-slo.html`: headings=9 skipped=0 dup_h1=0
- `site/lora-eval-on-domain-corpus.html`: headings=16 skipped=0 dup_h1=0
- `site/memory-split-brain-and-fact-drift-gate.html`: headings=10 skipped=0 dup_h1=0
- `site/meta-mcp-tool-discovery-firewall.html`: headings=15 skipped=0 dup_h1=0
- `site/multi-agent-falsification-gates.html`: headings=13 skipped=0 dup_h1=0
- `site/multimodal-judge-comparison.html`: headings=17 skipped=0 dup_h1=0
- `site/multimodal-reference-purity-and-node-parity-gate.html`: headings=10 skipped=0 dup_h1=0
- `site/multimodal-temporal-qa-calibration.html`: headings=15 skipped=0 dup_h1=0
- `site/multi-provider-quota-routing.html`: headings=13 skipped=0 dup_h1=0
- `site/otel-genai-trace-silent-zombie.html`: headings=8 skipped=0 dup_h1=0
- `site/phd-grant-eval-crosswalk.html`: headings=3 skipped=0 dup_h1=0
- `site/playground.html`: headings=38 skipped=0 dup_h1=0
- `site/proof-matrix.html`: headings=30 skipped=0 dup_h1=0
- `site/publication-impact-timeline.html`: headings=7 skipped=0 dup_h1=0
- `site/recruiter-pack.html`: headings=10 skipped=0 dup_h1=0
- `site/safety-eval-pipeline.html`: headings=15 skipped=0 dup_h1=0
- `site/silent-gateway-quota-rot-and-canary-failover.html`: headings=10 skipped=0 dup_h1=0
- `site/test-suite-production-ledger-pollution-gate.html`: headings=10 skipped=0 dup_h1=0
- `site/test-time-compute-memory-eval.html`: headings=4 skipped=0 dup_h1=0
- `site/test-time-compute-verifier-eval.html`: headings=4 skipped=0 dup_h1=0
- `site/tradeoff-calculator.html`: headings=7 skipped=0 dup_h1=0
- `site/vlm-computer-use-grounding.html`: headings=10 skipped=0 dup_h1=0
- `tools/case_study_example.html`: headings=1 skipped=0 dup_h1=0
- `tools/link_anchor_site/guide.html`: headings=4 skipped=0 dup_h1=0
- `tools/link_anchor_site/index.html`: headings=3 skipped=0 dup_h1=0
- `tools/link_anchor_site/sub/deep.html`: headings=3 skipped=0 dup_h1=0
- `tools/reading_order_example.html`: headings=10 skipped=2 dup_h1=1
- `tools/roi_calculator.html`: headings=6 skipped=0 dup_h1=0
- `tools/svg_aria_enhancer_example.html`: headings=1 skipped=0 dup_h1=0
- `tools/toc_article_example.html`: headings=9 skipped=0 dup_h1=0

## Verdict

BROKEN — 10 finding(s): 7 skipped level(s), 3 duplicate H1(s).
