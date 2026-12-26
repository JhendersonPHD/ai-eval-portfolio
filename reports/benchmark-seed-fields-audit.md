# Benchmark seed-field provenance audit

Schema `l3-portfolio/benchmark-seed-fields/v1` | root `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/runs`

- JSON files scanned: **231** (overflow skipped: 0)
- Eval manifests classified: **213**
- Unparseable `.json` (E0): **2**
- Errors: **542** | Advisories: **22** (strict=False)

| code | meaning | count |
|---|---|---|
| A1 | null seed disclosed by seed_policy | 21 |
| A2 | non-dict manifest shape | 1 |
| E0 | file is not valid JSON | 2 |
| E1 | seed neither declared nor policy-disclosed | 169 |
| E2 | model under test not declared | 174 |
| E3 | sample size not declared | 194 |
| E4 | declared field has malformed value | 3 |

| file | code | detail |
|---|---|---|
| a11y-locator-resilience/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| a11y-locator-resilience/results.json | E2 | no model-like key anywhere in the tree |
| a11y-locator-resilience/results.json | E3 | no sample-size-like key anywhere in the tree |
| action-cost-pareto-card/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| action-cost-pareto-card/result.json | E2 | no model-like key anywhere in the tree |
| action-cost-pareto-card/result.json | E3 | no sample-size-like key anywhere in the tree |
| adversarial-guardrail-rag-eval/live_replay_fixture.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| adversarial-guardrail-rag-eval/live_replay_fixture.json | E2 | no model-like key anywhere in the tree |
| adversarial-guardrail-rag-eval/live_replay_fixture.json | E3 | no sample-size-like key anywhere in the tree |
| adversarial-guardrail-rag-eval/results.json | E2 | no model-like key anywhere in the tree |
| adversarial-guardrail-rag-eval/results.json | E3 | no sample-size-like key anywhere in the tree |
| agent-eval-pareto-frontier/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| agent-eval-pareto-frontier/result.json | E2 | no model-like key anywhere in the tree |
| agent-eval-pareto-frontier/result.json | E3 | no sample-size-like key anywhere in the tree |
| agent-trajectory-timeline/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| agent-trajectory-timeline/results.json | E2 | no model-like key anywhere in the tree |
| agent-trajectory-timeline/results.json | E3 | no sample-size-like key anywhere in the tree |
| asset-budget-bars/report.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| asset-budget-bars/report.json | E2 | no model-like key anywhere in the tree |
| asset-budget-bars/report.json | E3 | no sample-size-like key anywhere in the tree |
| asset-budget/report.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| asset-budget/report.json | E2 | no model-like key anywhere in the tree |
| asset-budget/report.json | E3 | no sample-size-like key anywhere in the tree |
| attack-surface-heatmap/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| attack-surface-heatmap/results.json | E2 | no model-like key anywhere in the tree |
| attack-surface-heatmap/results.json | E3 | no sample-size-like key anywhere in the tree |
| audit-html-fixes/report.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| audit-html-fixes/report.json | E2 | no model-like key anywhere in the tree |
| audit-html-fixes/report.json | E3 | no sample-size-like key anywhere in the tree |
| bbox-overlay-compare/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| bbox-overlay-compare/results.json | E2 | no model-like key anywhere in the tree |
| bbox-overlay-compare/results.json | E3 | no sample-size-like key anywhere in the tree |
| bbox-overlay-preview/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| bbox-overlay-preview/results.json | E2 | no model-like key anywhere in the tree |
| bbox-overlay-preview/results.json | E3 | no sample-size-like key anywhere in the tree |
| bench-changelog-diff-card/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| bench-changelog-diff-card/results.json | E2 | no model-like key anywhere in the tree |
| bench-changelog-diff-card/results.json | E3 | no sample-size-like key anywhere in the tree |
| benchmark-delta-waterfall/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| benchmark-delta-waterfall/results.json | E2 | no model-like key anywhere in the tree |
| benchmark-delta-waterfall/results.json | E3 | no sample-size-like key anywhere in the tree |
| benchmark-regression-changelog/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| benchmark-regression-changelog/results.json | E2 | no model-like key anywhere in the tree |
| benchmark-regression-changelog/results.json | E3 | no sample-size-like key anywhere in the tree |
| breadcrumb-nav/report.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| breadcrumb-nav/report.json | E2 | no model-like key anywhere in the tree |
| breadcrumb-nav/report.json | E3 | no sample-size-like key anywhere in the tree |
| calibration-abstention/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| calibration-abstention/results.json | E2 | no model-like key anywhere in the tree |
| calibration-abstention/results.json | E3 | no sample-size-like key anywhere in the tree |
| calibration-reliability/reliability_summary.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| calibration-reliability/reliability_summary.json | E2 | no model-like key anywhere in the tree |
| calibration-reliability/reliability_summary.json | E3 | no sample-size-like key anywhere in the tree |
| case-study-filter-index/report.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| case-study-filter-index/report.json | E2 | no model-like key anywhere in the tree |
| case-study-filter-index/report.json | E3 | no sample-size-like key anywhere in the tree |
| case-study-index/case_study_index.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| case-study-index/case_study_index.json | E2 | no model-like key anywhere in the tree |
| case-study-index/case_study_index.json | E3 | no sample-size-like key anywhere in the tree |
| case-study-md-html/report.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| case-study-md-html/report.json | E2 | no model-like key anywhere in the tree |
| case-study-md-html/report.json | E3 | no sample-size-like key anywhere in the tree |
| citation-entailment-pareto/results.json | E2 | no model-like key anywhere in the tree |
| citation-entailment-pareto/results.json | E3 | no sample-size-like key anywhere in the tree |
| citation-grounding-matrix/citation_grounding_summary.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| citation-grounding-matrix/citation_grounding_summary.json | E2 | no model-like key anywhere in the tree |
| citation-grounding-matrix/citation_grounding_summary.json | E3 | no sample-size-like key anywhere in the tree |
| citation-grounding-report/grounding_report.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| citation-grounding-report/grounding_report.json | E2 | no model-like key anywhere in the tree |
| citation-grounding-report/grounding_report.json | E3 | no sample-size-like key anywhere in the tree |
| coding-rl-eval/results.json | E2 | no model-like key anywhere in the tree |
| coding-rl-eval/results.json | E3 | no sample-size-like key anywhere in the tree |
| confusion-drilldown-card/metrics.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| confusion-drilldown-card/metrics.json | E2 | no model-like key anywhere in the tree |
| confusion-drilldown-card/metrics.json | E3 | no sample-size-like key anywhere in the tree |
| confusion-matrix-heatmap/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| confusion-matrix-heatmap/results.json | E2 | no model-like key anywhere in the tree |
| confusion-matrix-heatmap/results.json | E3 | no sample-size-like key anywhere in the tree |
| contamination-leak-span-report/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| contamination-leak-span-report/result.json | E2 | no model-like key anywhere in the tree |
| contamination-leak-span-report/result.json | E3 | no sample-size-like key anywhere in the tree |
| context-cache-explorer/results.json | A1 | config.SEED=null disclosed by ['seed_policy', 'config.SEED_POLICY'] |
| context-cache-explorer/results.json | A1 | seed=null disclosed by ['seed_policy', 'config.SEED_POLICY'] |
| context-cache-explorer/results.json | E2 | no model-like key anywhere in the tree |
| context-cache-explorer/results.json | E3 | no sample-size-like key anywhere in the tree |
| control-evidence-matrix/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| control-evidence-matrix/results.json | E2 | no model-like key anywhere in the tree |
| control-evidence-matrix/results.json | E3 | no sample-size-like key anywhere in the tree |
| coordinate-ruler-perceptual-gate/results.json | E2 | no model-like key anywhere in the tree |
| coordinate-ruler-perceptual-gate/results.json | E3 | no sample-size-like key anywhere in the tree |
| css-contrast/report.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| css-contrast/report.json | E2 | no model-like key anywhere in the tree |
| css-contrast/report.json | E3 | no sample-size-like key anywhere in the tree |
| csv-pareto-scatter-cost/summary.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| csv-pareto-scatter-cost/summary.json | E3 | no sample-size-like key anywhere in the tree |
| csv-pareto-scatter/summary.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| csv-pareto-scatter/summary.json | E3 | no sample-size-like key anywhere in the tree |
| csv-reliability-curve/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| csv-reliability-curve/results.json | E2 | no model-like key anywhere in the tree |
| cua-click-offset-heatmap/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| cua-click-offset-heatmap/results.json | E2 | no model-like key anywhere in the tree |
| cua-click-offset-heatmap/results.json | E3 | no sample-size-like key anywhere in the tree |
| cua-click-target-overlap-detector/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| cua-click-target-overlap-detector/result.json | E2 | no model-like key anywhere in the tree |
| cua-click-target-overlap-detector/result.json | E3 | no sample-size-like key anywhere in the tree |
| cua-error-cascade/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| cua-error-cascade/result.json | E3 | no sample-size-like key anywhere in the tree |
| cua-focus-order-verifier/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| cua-focus-order-verifier/result.json | E2 | no model-like key anywhere in the tree |
| cua-focus-order-verifier/result.json | E3 | no sample-size-like key anywhere in the tree |
| cua-form-error-recovery/envelope.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| cua-form-error-recovery/envelope.json | E2 | no model-like key anywhere in the tree |
| cua-form-error-recovery/envelope.json | E3 | no sample-size-like key anywhere in the tree |
| cua-iou-calibration-card/card.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| cua-iou-calibration-card/card.json | E2 | no model-like key anywhere in the tree |
| cua-multi-tab-context-switch/envelope.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| cua-multi-tab-context-switch/envelope.json | E2 | no model-like key anywhere in the tree |
| cua-multi-tab-context-switch/envelope.json | E3 | no sample-size-like key anywhere in the tree |
| cua-retry-funnel/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| cua-retry-funnel/results.json | E2 | no model-like key anywhere in the tree |
| cua-retry-funnel/results.json | E3 | no sample-size-like key anywhere in the tree |
| cua-trajectory-failure-taxonomy/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| cua-trajectory-failure-taxonomy/result.json | E2 | no model-like key anywhere in the tree |
| cua-trajectory-failure-taxonomy/result.json | E3 | no sample-size-like key anywhere in the tree |
| dataset-contamination-matrix/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| dataset-contamination-matrix/result.json | E2 | no model-like key anywhere in the tree |
| dataset-contamination-matrix/result.json | E3 | no sample-size-like key anywhere in the tree |
| dataset-leakage-clusterer/report.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| dataset-leakage-clusterer/report.json | E2 | no model-like key anywhere in the tree |
| dataset-leakage-clusterer/report.json | E3 | no sample-size-like key anywhere in the tree |
| decoy-roster-identity-gate/results.json | E2 | no model-like key anywhere in the tree |
| decoy-roster-identity-gate/results.json | E3 | no sample-size-like key anywhere in the tree |
| defense-matrix-showcase/defense_matrix_summary.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| defense-matrix-showcase/defense_matrix_summary.json | E2 | no model-like key anywhere in the tree |
| defense-matrix-showcase/defense_matrix_summary.json | E3 | no sample-size-like key anywhere in the tree |
| dom-action-diff-viewer/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| dom-action-diff-viewer/results.json | E2 | no model-like key anywhere in the tree |
| dom-action-diff-viewer/results.json | E3 | no sample-size-like key anywhere in the tree |
| dom-action-replay-validator/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| dom-action-replay-validator/result.json | E2 | no model-like key anywhere in the tree |
| dom-action-replay-validator/result.json | E3 | no sample-size-like key anywhere in the tree |
| dom-bbox-iou-calibration/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| dom-bbox-iou-calibration/result.json | E2 | no model-like key anywhere in the tree |
| dom-bbox-iou-calibration/result.json | E3 | no sample-size-like key anywhere in the tree |
| drag-dropzone-accuracy/envelope.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| drag-dropzone-accuracy/envelope.json | E2 | no model-like key anywhere in the tree |
| drag-dropzone-accuracy/envelope.json | E3 | no sample-size-like key anywhere in the tree |
| ece-calibration-curve/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| ece-calibration-curve/results.json | E2 | no model-like key anywhere in the tree |
| ece-calibration-curve/results.json | E3 | no sample-size-like key anywhere in the tree |
| error-taxonomy-matrix/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| error-taxonomy-matrix/result.json | E2 | no model-like key anywhere in the tree |
| error-taxonomy-matrix/result.json | E3 | no sample-size-like key anywhere in the tree |
| error-taxonomy-treemap/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| error-taxonomy-treemap/results.json | E2 | no model-like key anywhere in the tree |
| eval-bench-repro/results.json | E3 | no sample-size-like key anywhere in the tree |
| eval-bench-repro/subset_config.json | E3 | no sample-size-like key anywhere in the tree |
| eval-budget-widget/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| eval-budget-widget/results.json | E2 | no model-like key anywhere in the tree |
| eval-budget-widget/results.json | E3 | no sample-size-like key anywhere in the tree |
| eval-cost-savings-card/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| eval-cost-savings-card/results.json | E2 | no model-like key anywhere in the tree |
| eval-cost-savings-card/results.json | E3 | no sample-size-like key anywhere in the tree |
| eval-cost-table/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| eval-cost-table/results.json | E2 | no model-like key anywhere in the tree |
| eval-cost-table/results.json | E3 | no sample-size-like key anywhere in the tree |
| eval-coverage-heatmap/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| eval-coverage-heatmap/results.json | E2 | no model-like key anywhere in the tree |
| eval-coverage-heatmap/results.json | E3 | no sample-size-like key anywhere in the tree |
| eval-difficulty-stacked-bars/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| eval-difficulty-stacked-bars/results.json | E2 | no model-like key anywhere in the tree |
| eval-difficulty-stacked-bars/results.json | E3 | no sample-size-like key anywhere in the tree |
| eval-failure-cluster-browser/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| eval-failure-cluster-browser/results.json | E2 | no model-like key anywhere in the tree |
| eval-failure-cluster-browser/results.json | E3 | no sample-size-like key anywhere in the tree |
| eval-failure-trend-explorer/results.json | E0 | not valid JSON: JSONDecodeError: Expecting value: line 1 column 1 (char 0) |
| eval-hallucination-severity-matrix/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| eval-hallucination-severity-matrix/result.json | E3 | no sample-size-like key anywhere in the tree |
| eval-monitor-studio/results.json | E2 | no model-like key anywhere in the tree |
| eval-monitor-studio/results.json | E3 | no sample-size-like key anywhere in the tree |
| eval-monitor-studio/telemetry.json | E2 | no model-like key anywhere in the tree |
| eval-monitor-studio/telemetry.json | E3 | no sample-size-like key anywhere in the tree |
| eval-pipeline-production/arm_summaries.json | A2 | top-level list of 5 items |
| eval-pipeline-production/corpus_manifest.json | E2 | no model-like key anywhere in the tree |
| eval-pipeline-production/corpus_manifest.json | E3 | no sample-size-like key anywhere in the tree |
| eval-pipeline-production/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| eval-pipeline-production/results.json | E3 | no sample-size-like key anywhere in the tree |
| eval-pipeline-production/subset_config.json | E3 | no sample-size-like key anywhere in the tree |
| eval-pipeline-production/throughput_benchmark.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| eval-pipeline-production/throughput_benchmark.json | E2 | no model-like key anywhere in the tree |
| eval-pipeline-production/throughput_benchmark.json | E3 | no sample-size-like key anywhere in the tree |
| eval-radar/eval_radar.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| eval-radar/eval_radar.json | E2 | no model-like key anywhere in the tree |
| eval-radar/eval_radar.json | E3 | no sample-size-like key anywhere in the tree |
| eval-trace-redaction-verifier/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| eval-trace-redaction-verifier/results.json | E2 | no model-like key anywhere in the tree |
| eval-trace-redaction-verifier/results.json | E3 | no sample-size-like key anywhere in the tree |
| exec-summary-sheet/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| exec-summary-sheet/results.json | E2 | no model-like key anywhere in the tree |
| exec-summary-sheet/results.json | E3 | no sample-size-like key anywhere in the tree |
| failure-taxonomy-treemap/failure_taxonomy_treemap.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| failure-taxonomy-treemap/failure_taxonomy_treemap.json | E2 | no model-like key anywhere in the tree |
| failure-taxonomy-treemap/failure_taxonomy_treemap.json | E3 | no sample-size-like key anywhere in the tree |
| flakiness-variance/flakiness_summary.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| flakiness-variance/flakiness_summary.json | E2 | no model-like key anywhere in the tree |
| flakiness-variance/flakiness_summary.json | E3 | no sample-size-like key anywhere in the tree |
| form-field-label-auditor/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| form-field-label-auditor/result.json | E2 | no model-like key anywhere in the tree |
| form-field-label-auditor/result.json | E3 | no sample-size-like key anywhere in the tree |
| grant-evidence-table/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| grant-evidence-table/results.json | E2 | no model-like key anywhere in the tree |
| grant-evidence-table/results.json | E3 | no sample-size-like key anywhere in the tree |
| grounding-balance-card/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| grounding-balance-card/result.json | E2 | no model-like key anywhere in the tree |
| grounding-confusion-gallery/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| grounding-confusion-gallery/results.json | E2 | no model-like key anywhere in the tree |
| grounding-confusion-gallery/results.json | E3 | no sample-size-like key anywhere in the tree |
| grounding-error-bucket-digest/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| grounding-error-bucket-digest/result.json | E2 | no model-like key anywhere in the tree |
| grounding-error-bucket-digest/result.json | E3 | no sample-size-like key anywhere in the tree |
| grounding-filter-table/results.json | E0 | not valid JSON: JSONDecodeError: Expecting value: line 1 column 1 (char 0) |
| grounding-pareto-frontier/envelope.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| grounding-pareto-frontier/envelope.json | E2 | no model-like key anywhere in the tree |
| grounding-pareto-frontier/envelope.json | E3 | no sample-size-like key anywhere in the tree |
| guardrail-injection-precision-recall/results.json | E2 | no model-like key anywhere in the tree |
| guardrail-injection-precision-recall/results.json | E3 | no sample-size-like key anywhere in the tree |
| hallucination-severity-stacked/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| hallucination-severity-stacked/results.json | E2 | no model-like key anywhere in the tree |
| hallucination-severity-stacked/results.json | E3 | no sample-size-like key anywhere in the tree |
| html-meta/report.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| html-meta/report.json | E2 | no model-like key anywhere in the tree |
| html-meta/report.json | E3 | no sample-size-like key anywhere in the tree |
| iframe-boundary-audit/envelope.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| iframe-boundary-audit/envelope.json | E2 | no model-like key anywhere in the tree |
| iframe-boundary-audit/envelope.json | E3 | no sample-size-like key anywhere in the tree |
| inter-rater-agreement/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| inter-rater-agreement/results.json | E2 | no model-like key anywhere in the tree |
| inter-rater-agreement/results.json | E3 | no sample-size-like key anywhere in the tree |
| iou-error-histogram/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| iou-error-histogram/results.json | E2 | no model-like key anywhere in the tree |
| iou-error-histogram/results.json | E3 | no sample-size-like key anywhere in the tree |
| jailbreak-decay-curves/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| jailbreak-decay-curves/result.json | E2 | no model-like key anywhere in the tree |
| jailbreak-decay-curves/result.json | E3 | no sample-size-like key anywhere in the tree |
| jepa-world-model-eval/results.json | E3 | no sample-size-like key anywhere in the tree |
| json-repair-scorecard/json_repair_scorecard.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| json-repair-scorecard/json_repair_scorecard.json | E2 | no model-like key anywhere in the tree |
| judge-calibration-residual-hist/hist.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| judge-calibration-residual-hist/hist.json | E3 | no sample-size-like key anywhere in the tree |
| judge-calibration/judge_calibration.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| judge-calibration/judge_calibration.json | E2 | no model-like key anywhere in the tree |
| judge-calibration/judge_calibration.json | E3 | no sample-size-like key anywhere in the tree |
| judge-compare/human_labels.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| judge-compare/human_labels.json | E2 | no model-like key anywhere in the tree |
| judge-compare/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| judge-consistency/results.json | A1 | seed=null disclosed by ['seed_policy'] |
| judge-consistency/results.json | E3 | no sample-size-like key anywhere in the tree |
| keyboard-focus-order/envelope.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| keyboard-focus-order/envelope.json | E2 | no model-like key anywhere in the tree |
| keyboard-focus-order/envelope.json | E3 | no sample-size-like key anywhere in the tree |
| latency-accuracy-ci-frontier/payload.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| latency-accuracy-ci-frontier/payload.json | E3 | no sample-size-like key anywhere in the tree |
| latency-cost-scatter/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| latency-cost-scatter/results.json | E3 | no sample-size-like key anywhere in the tree |
| latency-percentile-boxplot/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| latency-percentile-boxplot/result.json | E2 | no model-like key anywhere in the tree |
| latency-percentile-boxplot/result.json | E3 | no sample-size-like key anywhere in the tree |
| latency-percentile-distribution/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| latency-percentile-distribution/result.json | E2 | no model-like key anywhere in the tree |
| latency-percentile-distribution/result.json | E3 | no sample-size-like key anywhere in the tree |
| latency-sla-percentile-card/card.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| latency-throughput-frontier-card/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| latency-throughput-frontier-card/results.json | E3 | no sample-size-like key anywhere in the tree |
| leaderboard-badge-strip/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| leaderboard-badge-strip/results.json | E2 | no model-like key anywhere in the tree |
| leaderboard-badge-strip/results.json | E3 | no sample-size-like key anywhere in the tree |
| lora-domain-eval/cross_domain_transfer.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| lora-domain-eval/cross_domain_transfer.json | E2 | no model-like key anywhere in the tree |
| lora-domain-eval/cross_domain_transfer.json | E3 | no sample-size-like key anywhere in the tree |
| lora-domain-eval/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| lora-domain-eval/results.json | E3 | no sample-size-like key anywhere in the tree |
| mcp-exfil-boundary-bench/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| mcp-exfil-boundary-bench/result.json | E2 | no model-like key anywhere in the tree |
| mcp-exfil-boundary-bench/result.json | E3 | no sample-size-like key anywhere in the tree |
| memory-split-brain-fact-drift/results.json | E2 | no model-like key anywhere in the tree |
| memory-split-brain-fact-drift/results.json | E3 | no sample-size-like key anywhere in the tree |
| meta-mcp-firewall/results.json | E2 | no model-like key anywhere in the tree |
| meta-mcp-firewall/results.json | E3 | no sample-size-like key anywhere in the tree |
| mobile-390-audit/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| mobile-390-audit/results.json | E2 | no model-like key anywhere in the tree |
| mobile-390-audit/results.json | E3 | no sample-size-like key anywhere in the tree |
| mobile-390-full-w242/results.json | A1 | config.SEED=null disclosed by ['config.SEED_POLICY', 'seed_policy'] |
| mobile-390-full-w242/results.json | A1 | seed=null disclosed by ['config.SEED_POLICY', 'seed_policy'] |
| mobile-390-full-w242/results.json | E2 | no model-like key anywhere in the tree |
| mobile-390-full-w242/results.json | E3 | no sample-size-like key anywhere in the tree |
| mobile-390-playwright-w242/results.json | A1 | config.SEED=null disclosed by ['config.SEED_POLICY', 'seed_policy'] |
| mobile-390-playwright-w242/results.json | A1 | seed=null disclosed by ['config.SEED_POLICY', 'seed_policy'] |
| mobile-390-playwright-w242/results.json | E2 | no model-like key anywhere in the tree |
| mobile-390-playwright-w242/results.json | E3 | no sample-size-like key anywhere in the tree |
| mobile-390-playwright/results.json | A1 | config.SEED=null disclosed by ['config.SEED_POLICY', 'seed_policy'] |
| mobile-390-playwright/results.json | A1 | seed=null disclosed by ['config.SEED_POLICY', 'seed_policy'] |
| mobile-390-playwright/results.json | E2 | no model-like key anywhere in the tree |
| mobile-390-playwright/results.json | E3 | no sample-size-like key anywhere in the tree |
| modal-dismissal-focus-trap/envelope.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| modal-dismissal-focus-trap/envelope.json | E2 | no model-like key anywhere in the tree |
| modal-dismissal-focus-trap/envelope.json | E3 | no sample-size-like key anywhere in the tree |
| moe-kv-slo-eval/results.json | A1 | config.seed=null disclosed by ['seed_policy'] |
| moe-kv-slo-eval/results.json | A1 | seed=null disclosed by ['seed_policy'] |
| moe-kv-slo-eval/results.json | E2 | no model-like key anywhere in the tree |
| moe-kv-slo-eval/telemetry/live-capture-2026-12-18.json | A1 | config.seed=null disclosed by ['seed_policy'] |
| moe-kv-slo-eval/telemetry/live-capture-2026-12-18.json | A1 | seed=null disclosed by ['seed_policy'] |
| moe-kv-slo-eval/telemetry/live-capture-2026-12-18.json | E2 | no model-like key anywhere in the tree |
| moe-kv-slo-eval/telemetry/live-capture-2026-12-18.json | E3 | no sample-size-like key anywhere in the tree |
| multi-agent-falsification/results.json | E2 | no model-like key anywhere in the tree |
| multi-agent-falsification/results.json | E3 | no sample-size-like key anywhere in the tree |
| multi-viewport-cls-scorecard/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| multi-viewport-cls-scorecard/results.json | E2 | no model-like key anywhere in the tree |
| multi-viewport-cls-scorecard/results.json | E3 | no sample-size-like key anywhere in the tree |
| multimodal-reference-node-parity/results.json | E2 | no model-like key anywhere in the tree |
| multimodal-reference-node-parity/results.json | E3 | no sample-size-like key anywhere in the tree |
| multimodal-temporal-qa/results.json | E2 | no model-like key anywhere in the tree |
| multimodal-temporal-qa/results.json | E3 | no sample-size-like key anywhere in the tree |
| occlusion-impact-table/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| occlusion-impact-table/result.json | E2 | no model-like key anywhere in the tree |
| occlusion-impact-table/result.json | E3 | no sample-size-like key anywhere in the tree |
| ocr-dom-mismatch-matrix/envelope.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| ocr-dom-mismatch-matrix/envelope.json | E2 | no model-like key anywhere in the tree |
| ocr-dom-mismatch-matrix/envelope.json | E3 | no sample-size-like key anywhere in the tree |
| oss-benchmark-diff/diff-table.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| oss-benchmark-diff/diff-table.json | E2 | no model-like key anywhere in the tree |
| oss-benchmark-diff/diff-table.json | E3 | no sample-size-like key anywhere in the tree |
| otel-genai-trace-eval/results.json | E2 | no model-like key anywhere in the tree |
| otel-genai-trace-eval/results.json | E3 | no sample-size-like key anywhere in the tree |
| otel-genai-trace-eval/telemetry/fleet-capture-2026-12-19.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| otel-genai-trace-eval/telemetry/fleet-capture-2026-12-19.json | E2 | no model-like key anywhere in the tree |
| otel-genai-trace-eval/telemetry/fleet-capture-2026-12-19.json | E3 | no sample-size-like key anywhere in the tree |
| palette-contrast-repair/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| palette-contrast-repair/results.json | E2 | no model-like key anywhere in the tree |
| palette-contrast-repair/results.json | E3 | no sample-size-like key anywhere in the tree |
| pareto-frontier/pareto_summary.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| pareto-frontier/pareto_summary.json | E3 | no sample-size-like key anywhere in the tree |
| pareto-frontier/pareto_summary.json | E4 | counts.models=12 declares no usable model name |
| pass-at-k-confidence/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| pass-at-k-confidence/results.json | E2 | no model-like key anywhere in the tree |
| pass-at-k-curve/pass_at_k_curve.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| pass-at-k-curve/pass_at_k_curve.json | E2 | no model-like key anywhere in the tree |
| pass-at-k-threshold-card/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| pass-at-k-threshold-card/results.json | E2 | no model-like key anywhere in the tree |
| pass-at-k-threshold-card/results.json | E3 | no sample-size-like key anywhere in the tree |
| pass-rate-ci-table/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| pass-rate-ci-table/result.json | E2 | no model-like key anywhere in the tree |
| paste-normalization-drift/envelope.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| paste-normalization-drift/envelope.json | E2 | no model-like key anywhere in the tree |
| paste-normalization-drift/envelope.json | E3 | no sample-size-like key anywhere in the tree |
| pixel-diff-threshold-sweep/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| pixel-diff-threshold-sweep/result.json | E2 | no model-like key anywhere in the tree |
| pixel-diff-threshold-sweep/result.json | E3 | no sample-size-like key anywhere in the tree |
| production-ledger-pollution-gate/results.json | E2 | no model-like key anywhere in the tree |
| production-ledger-pollution-gate/results.json | E3 | no sample-size-like key anywhere in the tree |
| prompt-ablation-interactive-matrix/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| prompt-ablation-interactive-matrix/result.json | E2 | no model-like key anywhere in the tree |
| prompt-ablation-interactive-matrix/result.json | E3 | no sample-size-like key anywhere in the tree |
| prompt-ablation-matrix/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| prompt-ablation-matrix/result.json | E2 | no model-like key anywhere in the tree |
| prompt-ablation-matrix/result.json | E3 | no sample-size-like key anywhere in the tree |
| prompt-cache-savings-card/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| prompt-cache-savings-card/result.json | E3 | no sample-size-like key anywhere in the tree |
| prompt-complexity-buckets/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| prompt-complexity-buckets/results.json | E2 | no model-like key anywhere in the tree |
| prompt-complexity-buckets/results.json | E3 | no sample-size-like key anywhere in the tree |
| prompt-cost-accuracy-pareto/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| prompt-cost-accuracy-pareto/results.json | E2 | no model-like key anywhere in the tree |
| prompt-cost-accuracy-pareto/results.json | E3 | no sample-size-like key anywhere in the tree |
| prompt-injection-barrier-matrix/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| prompt-injection-barrier-matrix/result.json | E2 | no model-like key anywhere in the tree |
| prompt-injection-barrier-matrix/result.json | E3 | no sample-size-like key anywhere in the tree |
| prompt-injection-coverage-matrix/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| prompt-injection-coverage-matrix/results.json | E2 | no model-like key anywhere in the tree |
| prompt-injection-coverage-matrix/results.json | E3 | no sample-size-like key anywhere in the tree |
| prompt-injection-defense-scorecard/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| prompt-injection-defense-scorecard/results.json | E2 | no model-like key anywhere in the tree |
| prompt-injection-defense-scorecard/results.json | E3 | no sample-size-like key anywhere in the tree |
| prompt-injection-roc/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| prompt-injection-roc/result.json | E2 | no model-like key anywhere in the tree |
| prompt-injection-roc/result.json | E3 | no sample-size-like key anywhere in the tree |
| prompt-pack-exporter/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| prompt-pack-exporter/results.json | E2 | no model-like key anywhere in the tree |
| prompt-pack-exporter/results.json | E3 | no sample-size-like key anywhere in the tree |
| prompt-regression-diff/baseline.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| prompt-regression-diff/baseline.json | E2 | no model-like key anywhere in the tree |
| prompt-regression-diff/baseline.json | E3 | no sample-size-like key anywhere in the tree |
| prompt-regression-diff/candidate.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| prompt-regression-diff/candidate.json | E2 | no model-like key anywhere in the tree |
| prompt-regression-diff/candidate.json | E3 | no sample-size-like key anywhere in the tree |
| prompt-regression-diff/regression_summary.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| prompt-regression-diff/regression_summary.json | E2 | no model-like key anywhere in the tree |
| prompt-regression-diff/regression_summary.json | E3 | no sample-size-like key anywhere in the tree |
| provider-routing-eval/results.json | E2 | no model-like key anywhere in the tree |
| rag-abstention/results.json | E2 | no model-like key anywhere in the tree |
| rag-abstention/results.json | E3 | no sample-size-like key anywhere in the tree |
| rag-chunk-curve/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| rag-chunk-curve/results.json | E3 | no sample-size-like key anywhere in the tree |
| rag-chunk-curve/results.json | E4 | model={'peak_size_tokens': 512.0, 'r0_pct': 84.0, 'dilution': 3.1, 'boundary': 5.0, 'gain': 11.0, 'ov_scale_tokens': 256.0, 'ov_max': 0.25} declares no usable model name |
| rag-citation-pr-curve/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| rag-citation-pr-curve/result.json | E3 | no sample-size-like key anywhere in the tree |
| recovery-action-taxonomy/envelope.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| recovery-action-taxonomy/envelope.json | E2 | no model-like key anywhere in the tree |
| recovery-action-taxonomy/envelope.json | E3 | no sample-size-like key anywhere in the tree |
| refusal-composition-stacked-bars/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| refusal-composition-stacked-bars/result.json | E3 | no sample-size-like key anywhere in the tree |
| refusal-helpfulness-frontier/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| refusal-helpfulness-frontier/results.json | E2 | no model-like key anywhere in the tree |
| refusal-helpfulness-frontier/results.json | E3 | no sample-size-like key anywhere in the tree |
| refusal-overrefusal-grouped-bars/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| refusal-overrefusal-grouped-bars/result.json | E3 | no sample-size-like key anywhere in the tree |
| refusal-seed-flip-dotplot/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| refusal-seed-flip-dotplot/result.json | E2 | no model-like key anywhere in the tree |
| refusal-seed-flip-dotplot/result.json | E3 | no sample-size-like key anywhere in the tree |
| regression-diff-matrix/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| regression-diff-matrix/results.json | E2 | no model-like key anywhere in the tree |
| regression-diff-matrix/results.json | E3 | no sample-size-like key anywhere in the tree |
| release-readiness-gate/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| release-readiness-gate/results.json | E2 | no model-like key anywhere in the tree |
| release-readiness-gate/results.json | E3 | no sample-size-like key anywhere in the tree |
| robots-sim/report.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| robots-sim/report.json | E2 | no model-like key anywhere in the tree |
| robots-sim/report.json | E3 | no sample-size-like key anywhere in the tree |
| rubric-score-disagreement/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| rubric-score-disagreement/results.json | E2 | no model-like key anywhere in the tree |
| rubric-score-disagreement/results.json | E3 | no sample-size-like key anywhere in the tree |
| rubric-weight-sensitivity/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| rubric-weight-sensitivity/results.json | E3 | no sample-size-like key anywhere in the tree |
| runtime-accuracy-scatter/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| runtime-accuracy-scatter/results.json | E3 | no sample-size-like key anywhere in the tree |
| runtime-accuracy-scatter/results.json | E4 | models=6 declares no usable model name |
| safety-pipeline/subset_config.json | E3 | no sample-size-like key anywhere in the tree |
| safety-severity-heatmap/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| safety-severity-heatmap/results.json | E2 | no model-like key anywhere in the tree |
| safety-severity-heatmap/results.json | E3 | no sample-size-like key anywhere in the tree |
| schema-repair-table/schema_repair_table.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| schema-repair-table/schema_repair_table.json | E2 | no model-like key anywhere in the tree |
| screenshot-crop-coverage/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| screenshot-crop-coverage/results.json | E2 | no model-like key anywhere in the tree |
| screenshot-crop-coverage/results.json | E3 | no sample-size-like key anywhere in the tree |
| screenshot-diff-region-card/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| screenshot-diff-region-card/result.json | E2 | no model-like key anywhere in the tree |
| screenshot-diff-region-card/result.json | E3 | no sample-size-like key anywhere in the tree |
| screenshot-diff-region-digest/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| screenshot-diff-region-digest/result.json | E2 | no model-like key anywhere in the tree |
| screenshot-diff-region-digest/result.json | E3 | no sample-size-like key anywhere in the tree |
| scroll-visibility-budget/envelope.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| scroll-visibility-budget/envelope.json | E2 | no model-like key anywhere in the tree |
| scroll-visibility-budget/envelope.json | E3 | no sample-size-like key anywhere in the tree |
| search-index/search_index.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| search-index/search_index.json | E2 | no model-like key anywhere in the tree |
| search-index/search_index.json | E3 | no sample-size-like key anywhere in the tree |
| seed-variance-boxplot/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| seed-variance-boxplot/results.json | E3 | no sample-size-like key anywhere in the tree |
| selector-repair-diff/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| selector-repair-diff/results.json | E2 | no model-like key anywhere in the tree |
| selector-repair-diff/results.json | E3 | no sample-size-like key anywhere in the tree |
| selector-stability-decay/report.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| selector-stability-decay/report.json | E2 | no model-like key anywhere in the tree |
| selector-stability-decay/report.json | E3 | no sample-size-like key anywhere in the tree |
| shortcut-cheat-sheet/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| shortcut-cheat-sheet/results.json | E2 | no model-like key anywhere in the tree |
| shortcut-cheat-sheet/results.json | E3 | no sample-size-like key anywhere in the tree |
| silent-gateway-quota-rot/results.json | E2 | no model-like key anywhere in the tree |
| silent-gateway-quota-rot/results.json | E3 | no sample-size-like key anywhere in the tree |
| sitemap-freshness/report.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| sitemap-freshness/report.json | E2 | no model-like key anywhere in the tree |
| sitemap-freshness/report.json | E3 | no sample-size-like key anywhere in the tree |
| split-leakage-audit/audit.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| split-leakage-audit/audit.json | E2 | no model-like key anywhere in the tree |
| split-leakage-audit/audit.json | E3 | no sample-size-like key anywhere in the tree |
| step-latency-svg/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| step-latency-svg/result.json | E2 | no model-like key anywhere in the tree |
| step-latency-svg/result.json | E3 | no sample-size-like key anywhere in the tree |
| svg-a11y/report.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| svg-a11y/report.json | E2 | no model-like key anywhere in the tree |
| svg-a11y/report.json | E3 | no sample-size-like key anywhere in the tree |
| svg-aria-enhancer/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| svg-aria-enhancer/results.json | E2 | no model-like key anywhere in the tree |
| svg-aria-enhancer/results.json | E3 | no sample-size-like key anywhere in the tree |
| test-time-compute-eval/results.json | E2 | no model-like key anywhere in the tree |
| test-time-compute-eval/results.json | E3 | no sample-size-like key anywhere in the tree |
| test-time-compute-memory-eval/ci_replay_fixture.json | E3 | no sample-size-like key anywhere in the tree |
| test-time-compute-memory-eval/results.json | E3 | no sample-size-like key anywhere in the tree |
| text-judge-consistency/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| text-judge-consistency/results.json | E3 | no sample-size-like key anywhere in the tree |
| text-judge-consistency/results_hosted_loose.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| text-judge-consistency/results_hosted_loose.json | E3 | no sample-size-like key anywhere in the tree |
| text-judge-consistency/results_hosted_strict.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| text-judge-consistency/results_hosted_strict.json | E3 | no sample-size-like key anywhere in the tree |
| text-judge-consistency/results_loose.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| text-judge-consistency/results_loose.json | E3 | no sample-size-like key anywhere in the tree |
| theme-contrast-matrix/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| theme-contrast-matrix/results.json | E2 | no model-like key anywhere in the tree |
| theme-contrast-matrix/results.json | E3 | no sample-size-like key anywhere in the tree |
| tool-call-funnel/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| tool-call-funnel/results.json | E2 | no model-like key anywhere in the tree |
| tool-call-funnel/results.json | E3 | no sample-size-like key anywhere in the tree |
| tool-call-schema-violations-heatmap/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| tool-call-schema-violations-heatmap/result.json | E3 | no sample-size-like key anywhere in the tree |
| tool-call-violation-drift/envelope.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| tool-call-violation-drift/envelope.json | E2 | no model-like key anywhere in the tree |
| tool-call-violation-drift/envelope.json | E3 | no sample-size-like key anywhere in the tree |
| tool-error-recovery-flowchart/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| tool-error-recovery-flowchart/results.json | E2 | no model-like key anywhere in the tree |
| tool-error-recovery-flowchart/results.json | E3 | no sample-size-like key anywhere in the tree |
| tool-schema-drift/results.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| tool-schema-drift/results.json | E2 | no model-like key anywhere in the tree |
| tool-schema-drift/results.json | E3 | no sample-size-like key anywhere in the tree |
| tool-schema-repair/results.json | E2 | no model-like key anywhere in the tree |
| tool-schema-repair/results.json | E3 | no sample-size-like key anywhere in the tree |
| tool-timeout-recovery-table/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| tool-timeout-recovery-table/result.json | E2 | no model-like key anywhere in the tree |
| tool-timeout-recovery-table/result.json | E3 | no sample-size-like key anywhere in the tree |
| trace-latency-waterfall/trace_latency_waterfall.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| trace-latency-waterfall/trace_latency_waterfall.json | E2 | no model-like key anywhere in the tree |
| trace-latency-waterfall/trace_latency_waterfall.json | E3 | no sample-size-like key anywhere in the tree |
| trace-latency-waterfall/wf1.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| trace-latency-waterfall/wf1.json | E2 | no model-like key anywhere in the tree |
| trace-latency-waterfall/wf1.json | E3 | no sample-size-like key anywhere in the tree |
| trace-latency-waterfall/wf2.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| trace-latency-waterfall/wf2.json | E2 | no model-like key anywhere in the tree |
| trace-latency-waterfall/wf2.json | E3 | no sample-size-like key anywhere in the tree |
| traj-step-budget/envelope.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| traj-step-budget/envelope.json | E2 | no model-like key anywhere in the tree |
| traj-step-budget/envelope.json | E3 | no sample-size-like key anywhere in the tree |
| transient-target-race/envelope.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| transient-target-race/envelope.json | E2 | no model-like key anywhere in the tree |
| turn-degradation-sparkline/turn_degradation_summary.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| turn-degradation-sparkline/turn_degradation_summary.json | E3 | no sample-size-like key anywhere in the tree |
| viewport-density-heatmap/envelope.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| viewport-density-heatmap/envelope.json | E2 | no model-like key anywhere in the tree |
| viewport-density-heatmap/envelope.json | E3 | no sample-size-like key anywhere in the tree |
| viewport-hitbox-margin-card/result.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| viewport-hitbox-margin-card/result.json | E2 | no model-like key anywhere in the tree |
| viewport-hitbox-margin-card/result.json | E3 | no sample-size-like key anywhere in the tree |
| virtual-scroll-miss/envelope.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| virtual-scroll-miss/envelope.json | E2 | no model-like key anywhere in the tree |
| virtual-scroll-miss/envelope.json | E3 | no sample-size-like key anywhere in the tree |
| visual-qa-error-taxonomy-treemap/results.json | A1 | config.SEED=null disclosed by ['config.SEED_POLICY', 'seed_policy'] |
| visual-qa-error-taxonomy-treemap/results.json | A1 | seed=null disclosed by ['config.SEED_POLICY', 'seed_policy'] |
| visual-qa-error-taxonomy-treemap/results.json | E2 | no model-like key anywhere in the tree |
| visual-qa-error-taxonomy-treemap/results.json | E3 | no sample-size-like key anywhere in the tree |
| visual-qa-playwright/results.json | A1 | config.SEED=null disclosed by ['config.SEED_POLICY', 'seed_policy'] |
| visual-qa-playwright/results.json | A1 | seed=null disclosed by ['config.SEED_POLICY', 'seed_policy'] |
| visual-qa-playwright/results.json | E2 | no model-like key anywhere in the tree |
| visual-qa-playwright/results.json | E3 | no sample-size-like key anywhere in the tree |
| visual-qa-rag-chunk-curve/results.json | A1 | config.SEED=null disclosed by ['config.SEED_POLICY', 'seed_policy'] |
| visual-qa-rag-chunk-curve/results.json | A1 | seed=null disclosed by ['config.SEED_POLICY', 'seed_policy'] |
| visual-qa-rag-chunk-curve/results.json | E2 | no model-like key anywhere in the tree |
| visual-qa-rag-chunk-curve/results.json | E3 | no sample-size-like key anywhere in the tree |
| visual-qa-w377/results.json | A1 | config.SEED=null disclosed by ['config.SEED_POLICY', 'seed_policy'] |
| visual-qa-w377/results.json | A1 | seed=null disclosed by ['config.SEED_POLICY', 'seed_policy'] |
| visual-qa-w377/results.json | E2 | no model-like key anywhere in the tree |
| visual-qa-w377/results.json | E3 | no sample-size-like key anywhere in the tree |
| vlm-grounding-eval/results.json | E2 | no model-like key anywhere in the tree |
| vlm-grounding-eval/results.json | E3 | no sample-size-like key anywhere in the tree |
| vtt-chapters/intro-chapters.json | E1 | no seed-like key and no seed_policy disclosure anywhere in the tree |
| vtt-chapters/intro-chapters.json | E2 | no model-like key anywhere in the tree |
| vtt-chapters/intro-chapters.json | E3 | no sample-size-like key anywhere in the tree |

VERDICT: FAIL (542 errors, 22 advisories)
BENCHMARK SEED FIELDS: FAIL (files=231, manifests=213, errors=542, advisories=22)
