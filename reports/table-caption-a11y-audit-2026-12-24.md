# Table caption / scope accessibility audit

Schema `l3-portfolio/table-caption-a11y/v1` · root `site` · recursive `*.html`

This gate judges label *computability* and `scope` legality. `check_table_a11y.py` (schema `l3-portfolio/table-a11y/v1`) remains the presence gate over `site/*.html`; this one reaches sub-directories and reads parsed attributes, so its counts are deliberately different.

## Census

| metric | value |
|---|---|
| pages | 89 |
| pages with tables | 56 |
| tables | 187 |
| tables with a computed label | 11 |
| decorative tables (role=presentation/none) | 0 |
| `<th>` elements | 845 |
| `<th>` with a legal `scope` | 229 |
| `<table>`/`<th>` text inside `<script>` (not elements; A3) | 36 |
| findings | 794 |
| advisories | 0 |

## Rule counts

| rule | count |
|---|---|
| `T1 table_unlabelled` | 176 |
| `T2 caption_empty` | 0 |
| `T3 aria_value_empty` | 0 |
| `T4 scope_value_invalid` | 0 |
| `T5 th_empty_header` | 2 |
| `T6 th_missing_scope` | 616 |
| `T7 caption_detached` | 0 |
| `T9 labelledby_unresolved` | 0 |
| `T8 caption_and_aria` | 0 |
| `T10 caption_not_first` | 0 |
| `A2 obsolete_summary` | 0 |

## Tables

| page | line | tables | labelled | th | th scoped | decorative |
|---|---|---|---|---|---|---|
| `agent-index.html` | 287 | 2 | 0 | 8 | 0 | 0 |
| `agent-zombie-trace-walkthrough.html` | 149 | 1 | 0 | 3 | 0 | 0 |
| `architecture.html` | 10 | 3 | 0 | 11 | 11 | 0 |
| `audit-sow.html` | 350 | 1 | 0 | 4 | 4 | 0 |
| `audit.html` | 286 | 2 | 0 | 11 | 11 | 0 |
| `case-studies/qwen4-3toad-mtp-cache-agent914.html` | 184 | 5 | 0 | 19 | 19 | 0 |
| `case-studies/rdna4-moe-speculative-inference-failover.html` | 232 | 2 | 0 | 9 | 9 | 0 |
| `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html` | 171 | 1 | 0 | 4 | 4 | 0 |
| `case-studies/streaming-voice-vision-taint-a11y-verification.html` | 215 | 3 | 0 | 12 | 12 | 0 |
| `case-studies/unified-kv-vulkan-inference-recovery.html` | 213 | 1 | 0 | 4 | 4 | 0 |
| `case-studies/zero-flicker-viseme-motion-graph-avatar.html` | 219 | 2 | 0 | 8 | 8 | 0 |
| `coordinate-ruler-perceptual-gate.html` | 161 | 3 | 0 | 14 | 0 | 0 |
| `cua-dpr-sticky-explorer.html` | 85 | 3 | 3 | 0 | 0 | 0 |
| `cua-ruler-bench-walkthrough.html` | 142 | 1 | 1 | 3 | 0 | 0 |
| `decoy-roster-identity-gate.html` | 148 | 9 | 0 | 41 | 0 | 0 |
| `dom-action-replay-validator.html` | 67 | 3 | 3 | 13 | 5 | 0 |
| `eval-benchmark-reproducibility.html` | 186 | 1 | 0 | 5 | 0 | 0 |
| `eval-monitor-studio.html` | 162 | 1 | 0 | 4 | 0 | 0 |
| `eval-pipeline-production.html` | 115 | 9 | 0 | 43 | 0 | 0 |
| `golden-set-construction.html` | 100 | 5 | 0 | 18 | 0 | 0 |
| `grounding-pareto-frontier.html` | 105 | 1 | 0 | 5 | 5 | 0 |
| `h3-seam-lipsync-explorer.html` | 72 | 1 | 1 | 3 | 0 | 0 |
| `index.html` | 1007 | 8 | 0 | 44 | 44 | 0 |
| `jepa-collapse-curve-demo.html` | 75 | 2 | 0 | 4 | 4 | 0 |
| `jepa-occlusion-probe-walkthrough.html` | 147 | 2 | 0 | 6 | 0 | 0 |
| `jepa-vs-llm-eval-translation-matrix.html` | 1112 | 2 | 0 | 11 | 0 | 0 |
| `judge-drift-check-walkthrough.html` | 155 | 6 | 0 | 19 | 0 | 0 |
| `judge-drift-rubric-tiebreak-explorer.html` | 76 | 3 | 0 | 0 | 0 | 0 |
| `judge-inter-run-consistency.html` | 95 | 2 | 0 | 10 | 0 | 0 |
| `judge-prompt-variant-comparison.html` | 92 | 4 | 0 | 14 | 0 | 0 |
| `judge-prompt-variant-matrix.html` | 99 | 9 | 0 | 43 | 0 | 0 |
| `live-3toad-moe-kv-slo.html` | 86 | 7 | 0 | 39 | 0 | 0 |
| `lora-eval-on-domain-corpus.html` | 108 | 3 | 0 | 15 | 0 | 0 |
| `mcp-firewall-scan-walkthrough.html` | 137 | 4 | 0 | 16 | 0 | 0 |
| `memory-split-brain-and-fact-drift-gate.html` | 122 | 3 | 0 | 13 | 0 | 0 |
| `meta-mcp-tool-discovery-firewall.html` | 203 | 3 | 0 | 13 | 0 | 0 |
| `multi-agent-falsification-gates.html` | 204 | 3 | 0 | 13 | 0 | 0 |
| `multi-provider-quota-routing.html` | 156 | 8 | 0 | 26 | 0 | 0 |
| `multimodal-judge-comparison.html` | 91 | 7 | 0 | 26 | 0 | 0 |
| `multimodal-reference-purity-and-node-parity-gate.html` | 122 | 3 | 0 | 13 | 0 | 0 |
| `multimodal-temporal-qa-calibration.html` | 130 | 3 | 0 | 14 | 0 | 0 |
| `oss-tools/rag-injection-fuzz/rag-attack-matrix.html` | 22 | 1 | 0 | 21 | 0 | 0 |
| `oss-tools/status.html` | 31 | 1 | 0 | 16 | 0 | 0 |
| `oss-tools-hub.html` | 219 | 9 | 2 | 42 | 17 | 0 |
| `otel-genai-trace-silent-zombie.html` | 123 | 6 | 0 | 22 | 0 | 0 |
| `phd-grant-eval-crosswalk.html` | 195 | 1 | 0 | 4 | 0 | 0 |
| `proof-matrix.html` | 15 | 6 | 0 | 30 | 30 | 0 |
| `rag-fuzz-multiturn-demo.html` | 110 | 1 | 0 | 5 | 0 | 0 |
| `rag-fuzz-payload-matrix-explorer.html` | 62 | 1 | 0 | 17 | 0 | 0 |
| `recruiter-pack.html` | 47 | 2 | 0 | 10 | 10 | 0 |
| `safety-eval-pipeline.html` | 178 | 1 | 0 | 5 | 0 | 0 |
| `silent-gateway-quota-rot-and-canary-failover.html` | 122 | 3 | 0 | 14 | 0 | 0 |
| `test-suite-production-ledger-pollution-gate.html` | 122 | 3 | 0 | 12 | 0 | 0 |
| `tradeoff-calculator.html` | 146 | 3 | 0 | 19 | 0 | 0 |
| `viewport-hitbox-margin-card.html` | 115 | 2 | 1 | 32 | 32 | 0 |
| `vlm-computer-use-grounding.html` | 135 | 5 | 0 | 15 | 0 | 0 |

## Findings

* **T1 table_unlabelled** `agent-index.html:287` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `agent-index.html:289` (table 1) — table #1 <th> at line 289 has no scope attribute
* **T6 th_missing_scope** `agent-index.html:290` (table 1) — table #1 <th> at line 290 has no scope attribute
* **T6 th_missing_scope** `agent-index.html:291` (table 1) — table #1 <th> at line 291 has no scope attribute
* **T6 th_missing_scope** `agent-index.html:292` (table 1) — table #1 <th> at line 292 has no scope attribute
* **T1 table_unlabelled** `agent-index.html:297` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `agent-index.html:298` (table 2) — table #2 <th> at line 298 has no scope attribute
* **T6 th_missing_scope** `agent-index.html:298` (table 2) — table #2 <th> at line 298 has no scope attribute
* **T6 th_missing_scope** `agent-index.html:298` (table 2) — table #2 <th> at line 298 has no scope attribute
* **T6 th_missing_scope** `agent-index.html:298` (table 2) — table #2 <th> at line 298 has no scope attribute
* **T1 table_unlabelled** `agent-zombie-trace-walkthrough.html:149` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="wt-tbl")
* **T6 th_missing_scope** `agent-zombie-trace-walkthrough.html:149` (table 1) — table #1 <th> at line 149 has no scope attribute
* **T6 th_missing_scope** `agent-zombie-trace-walkthrough.html:149` (table 1) — table #1 <th> at line 149 has no scope attribute
* **T6 th_missing_scope** `agent-zombie-trace-walkthrough.html:149` (table 1) — table #1 <th> at line 149 has no scope attribute
* **T1 table_unlabelled** `architecture.html:10` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="compact-table")
* **T1 table_unlabelled** `architecture.html:10` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="compact-table ar-trace-table" id="ar-trace-table")
* **T1 table_unlabelled** `architecture.html:10` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="compact-table")
* **T1 table_unlabelled** `audit-sow.html:350` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="sow-sig-table")
* **T1 table_unlabelled** `audit.html:286` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T1 table_unlabelled** `audit.html:307` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T1 table_unlabelled** `case-studies/qwen4-3toad-mtp-cache-agent914.html:184` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T1 table_unlabelled** `case-studies/qwen4-3toad-mtp-cache-agent914.html:260` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T1 table_unlabelled** `case-studies/qwen4-3toad-mtp-cache-agent914.html:336` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T1 table_unlabelled** `case-studies/qwen4-3toad-mtp-cache-agent914.html:483` (table 4) — table #4 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T1 table_unlabelled** `case-studies/qwen4-3toad-mtp-cache-agent914.html:565` (table 5) — table #5 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="cs25-table")
* **T1 table_unlabelled** `case-studies/rdna4-moe-speculative-inference-failover.html:232` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T1 table_unlabelled** `case-studies/rdna4-moe-speculative-inference-failover.html:330` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T1 table_unlabelled** `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:171` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="cs26-table")
* **T1 table_unlabelled** `case-studies/streaming-voice-vision-taint-a11y-verification.html:215` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T1 table_unlabelled** `case-studies/streaming-voice-vision-taint-a11y-verification.html:266` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T1 table_unlabelled** `case-studies/streaming-voice-vision-taint-a11y-verification.html:320` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T1 table_unlabelled** `case-studies/unified-kv-vulkan-inference-recovery.html:213` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T1 table_unlabelled** `case-studies/zero-flicker-viseme-motion-graph-avatar.html:219` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T1 table_unlabelled** `case-studies/zero-flicker-viseme-motion-graph-avatar.html:300` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T1 table_unlabelled** `coordinate-ruler-perceptual-gate.html:161` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `coordinate-ruler-perceptual-gate.html:161` (table 1) — table #1 <th> at line 161 has no scope attribute
* **T6 th_missing_scope** `coordinate-ruler-perceptual-gate.html:161` (table 1) — table #1 <th> at line 161 has no scope attribute
* **T6 th_missing_scope** `coordinate-ruler-perceptual-gate.html:161` (table 1) — table #1 <th> at line 161 has no scope attribute
* **T1 table_unlabelled** `coordinate-ruler-perceptual-gate.html:172` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `coordinate-ruler-perceptual-gate.html:172` (table 2) — table #2 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `coordinate-ruler-perceptual-gate.html:172` (table 2) — table #2 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `coordinate-ruler-perceptual-gate.html:172` (table 2) — table #2 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `coordinate-ruler-perceptual-gate.html:172` (table 2) — table #2 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `coordinate-ruler-perceptual-gate.html:172` (table 2) — table #2 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `coordinate-ruler-perceptual-gate.html:172` (table 2) — table #2 <th> at line 172 has no scope attribute
* **T1 table_unlabelled** `coordinate-ruler-perceptual-gate.html:172` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `coordinate-ruler-perceptual-gate.html:172` (table 3) — table #3 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `coordinate-ruler-perceptual-gate.html:172` (table 3) — table #3 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `coordinate-ruler-perceptual-gate.html:172` (table 3) — table #3 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `coordinate-ruler-perceptual-gate.html:172` (table 3) — table #3 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `coordinate-ruler-perceptual-gate.html:172` (table 3) — table #3 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `cua-ruler-bench-walkthrough.html:143` (table 1) — table #1 <th> at line 143 has no scope attribute
* **T6 th_missing_scope** `cua-ruler-bench-walkthrough.html:143` (table 1) — table #1 <th> at line 143 has no scope attribute
* **T6 th_missing_scope** `cua-ruler-bench-walkthrough.html:143` (table 1) — table #1 <th> at line 143 has no scope attribute
* **T1 table_unlabelled** `decoy-roster-identity-gate.html:148` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:148` (table 1) — table #1 <th> at line 148 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:148` (table 1) — table #1 <th> at line 148 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:148` (table 1) — table #1 <th> at line 148 has no scope attribute
* **T1 table_unlabelled** `decoy-roster-identity-gate.html:151` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:151` (table 2) — table #2 <th> at line 151 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:151` (table 2) — table #2 <th> at line 151 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:151` (table 2) — table #2 <th> at line 151 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:151` (table 2) — table #2 <th> at line 151 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:151` (table 2) — table #2 <th> at line 151 has no scope attribute
* **T1 table_unlabelled** `decoy-roster-identity-gate.html:172` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 3) — table #3 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 3) — table #3 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 3) — table #3 <th> at line 172 has no scope attribute
* **T1 table_unlabelled** `decoy-roster-identity-gate.html:172` (table 4) — table #4 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 4) — table #4 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 4) — table #4 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 4) — table #4 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 4) — table #4 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 4) — table #4 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 4) — table #4 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 4) — table #4 <th> at line 172 has no scope attribute
* **T1 table_unlabelled** `decoy-roster-identity-gate.html:172` (table 5) — table #5 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 5) — table #5 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 5) — table #5 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 5) — table #5 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 5) — table #5 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 5) — table #5 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 5) — table #5 <th> at line 172 has no scope attribute
* **T1 table_unlabelled** `decoy-roster-identity-gate.html:172` (table 6) — table #6 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 6) — table #6 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 6) — table #6 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 6) — table #6 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 6) — table #6 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 6) — table #6 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 6) — table #6 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 6) — table #6 <th> at line 172 has no scope attribute
* **T1 table_unlabelled** `decoy-roster-identity-gate.html:172` (table 7) — table #7 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 7) — table #7 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 7) — table #7 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 7) — table #7 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 7) — table #7 <th> at line 172 has no scope attribute
* **T1 table_unlabelled** `decoy-roster-identity-gate.html:172` (table 8) — table #8 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 8) — table #8 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 8) — table #8 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 8) — table #8 <th> at line 172 has no scope attribute
* **T1 table_unlabelled** `decoy-roster-identity-gate.html:172` (table 9) — table #9 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 9) — table #9 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 9) — table #9 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `decoy-roster-identity-gate.html:172` (table 9) — table #9 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `dom-action-replay-validator.html:92` (table 2) — table #2 <th> at line 92 has no scope attribute
* **T6 th_missing_scope** `dom-action-replay-validator.html:92` (table 2) — table #2 <th> at line 92 has no scope attribute
* **T6 th_missing_scope** `dom-action-replay-validator.html:92` (table 2) — table #2 <th> at line 92 has no scope attribute
* **T6 th_missing_scope** `dom-action-replay-validator.html:92` (table 2) — table #2 <th> at line 92 has no scope attribute
* **T6 th_missing_scope** `dom-action-replay-validator.html:92` (table 2) — table #2 <th> at line 92 has no scope attribute
* **T6 th_missing_scope** `dom-action-replay-validator.html:112` (table 3) — table #3 <th> at line 112 has no scope attribute
* **T6 th_missing_scope** `dom-action-replay-validator.html:112` (table 3) — table #3 <th> at line 112 has no scope attribute
* **T6 th_missing_scope** `dom-action-replay-validator.html:112` (table 3) — table #3 <th> at line 112 has no scope attribute
* **T1 table_unlabelled** `eval-benchmark-reproducibility.html:186` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `eval-benchmark-reproducibility.html:186` (table 1) — table #1 <th> at line 186 has no scope attribute
* **T6 th_missing_scope** `eval-benchmark-reproducibility.html:186` (table 1) — table #1 <th> at line 186 has no scope attribute
* **T6 th_missing_scope** `eval-benchmark-reproducibility.html:186` (table 1) — table #1 <th> at line 186 has no scope attribute
* **T6 th_missing_scope** `eval-benchmark-reproducibility.html:186` (table 1) — table #1 <th> at line 186 has no scope attribute
* **T6 th_missing_scope** `eval-benchmark-reproducibility.html:186` (table 1) — table #1 <th> at line 186 has no scope attribute
* **T1 table_unlabelled** `eval-monitor-studio.html:162` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="ems-table")
* **T6 th_missing_scope** `eval-monitor-studio.html:163` (table 1) — table #1 <th> at line 163 has no scope attribute
* **T6 th_missing_scope** `eval-monitor-studio.html:163` (table 1) — table #1 <th> at line 163 has no scope attribute
* **T6 th_missing_scope** `eval-monitor-studio.html:163` (table 1) — table #1 <th> at line 163 has no scope attribute
* **T6 th_missing_scope** `eval-monitor-studio.html:163` (table 1) — table #1 <th> at line 163 has no scope attribute
* **T1 table_unlabelled** `eval-pipeline-production.html:115` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `eval-pipeline-production.html:115` (table 1) — table #1 <th> at line 115 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:115` (table 1) — table #1 <th> at line 115 has no scope attribute
* **T1 table_unlabelled** `eval-pipeline-production.html:133` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `eval-pipeline-production.html:133` (table 2) — table #2 <th> at line 133 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:133` (table 2) — table #2 <th> at line 133 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:133` (table 2) — table #2 <th> at line 133 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:133` (table 2) — table #2 <th> at line 133 has no scope attribute
* **T1 table_unlabelled** `eval-pipeline-production.html:165` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `eval-pipeline-production.html:165` (table 3) — table #3 <th> at line 165 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:165` (table 3) — table #3 <th> at line 165 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:165` (table 3) — table #3 <th> at line 165 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:165` (table 3) — table #3 <th> at line 165 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:165` (table 3) — table #3 <th> at line 165 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:165` (table 3) — table #3 <th> at line 165 has no scope attribute
* **T1 table_unlabelled** `eval-pipeline-production.html:292` (table 4) — table #4 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 4) — table #4 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 4) — table #4 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 4) — table #4 <th> at line 292 has no scope attribute
* **T1 table_unlabelled** `eval-pipeline-production.html:292` (table 5) — table #5 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 5) — table #5 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 5) — table #5 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 5) — table #5 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 5) — table #5 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 5) — table #5 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 5) — table #5 <th> at line 292 has no scope attribute
* **T1 table_unlabelled** `eval-pipeline-production.html:292` (table 6) — table #6 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 6) — table #6 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 6) — table #6 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 6) — table #6 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 6) — table #6 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 6) — table #6 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 6) — table #6 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 6) — table #6 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 6) — table #6 <th> at line 292 has no scope attribute
* **T1 table_unlabelled** `eval-pipeline-production.html:292` (table 7) — table #7 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 7) — table #7 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 7) — table #7 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 7) — table #7 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 7) — table #7 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 7) — table #7 <th> at line 292 has no scope attribute
* **T1 table_unlabelled** `eval-pipeline-production.html:292` (table 8) — table #8 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 8) — table #8 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 8) — table #8 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 8) — table #8 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 8) — table #8 <th> at line 292 has no scope attribute
* **T1 table_unlabelled** `eval-pipeline-production.html:292` (table 9) — table #9 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 9) — table #9 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 9) — table #9 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 9) — table #9 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 9) — table #9 <th> at line 292 has no scope attribute
* **T6 th_missing_scope** `eval-pipeline-production.html:292` (table 9) — table #9 <th> at line 292 has no scope attribute
* **T1 table_unlabelled** `golden-set-construction.html:100` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `golden-set-construction.html:100` (table 1) — table #1 <th> at line 100 has no scope attribute
* **T6 th_missing_scope** `golden-set-construction.html:100` (table 1) — table #1 <th> at line 100 has no scope attribute
* **T1 table_unlabelled** `golden-set-construction.html:105` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `golden-set-construction.html:105` (table 2) — table #2 <th> at line 105 has no scope attribute
* **T6 th_missing_scope** `golden-set-construction.html:105` (table 2) — table #2 <th> at line 105 has no scope attribute
* **T6 th_missing_scope** `golden-set-construction.html:105` (table 2) — table #2 <th> at line 105 has no scope attribute
* **T6 th_missing_scope** `golden-set-construction.html:105` (table 2) — table #2 <th> at line 105 has no scope attribute
* **T1 table_unlabelled** `golden-set-construction.html:117` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `golden-set-construction.html:117` (table 3) — table #3 <th> at line 117 has no scope attribute
* **T6 th_missing_scope** `golden-set-construction.html:117` (table 3) — table #3 <th> at line 117 has no scope attribute
* **T6 th_missing_scope** `golden-set-construction.html:117` (table 3) — table #3 <th> at line 117 has no scope attribute
* **T6 th_missing_scope** `golden-set-construction.html:117` (table 3) — table #3 <th> at line 117 has no scope attribute
* **T6 th_missing_scope** `golden-set-construction.html:117` (table 3) — table #3 <th> at line 117 has no scope attribute
* **T1 table_unlabelled** `golden-set-construction.html:165` (table 4) — table #4 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `golden-set-construction.html:165` (table 4) — table #4 <th> at line 165 has no scope attribute
* **T6 th_missing_scope** `golden-set-construction.html:165` (table 4) — table #4 <th> at line 165 has no scope attribute
* **T1 table_unlabelled** `golden-set-construction.html:165` (table 5) — table #5 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `golden-set-construction.html:165` (table 5) — table #5 <th> at line 165 has no scope attribute
* **T6 th_missing_scope** `golden-set-construction.html:165` (table 5) — table #5 <th> at line 165 has no scope attribute
* **T6 th_missing_scope** `golden-set-construction.html:165` (table 5) — table #5 <th> at line 165 has no scope attribute
* **T6 th_missing_scope** `golden-set-construction.html:165` (table 5) — table #5 <th> at line 165 has no scope attribute
* **T6 th_missing_scope** `golden-set-construction.html:165` (table 5) — table #5 <th> at line 165 has no scope attribute
* **T1 table_unlabelled** `grounding-pareto-frontier.html:105` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `h3-seam-lipsync-explorer.html:73` (table 1) — table #1 <th> at line 73 has no scope attribute
* **T6 th_missing_scope** `h3-seam-lipsync-explorer.html:73` (table 1) — table #1 <th> at line 73 has no scope attribute
* **T6 th_missing_scope** `h3-seam-lipsync-explorer.html:73` (table 1) — table #1 <th> at line 73 has no scope attribute
* **T1 table_unlabelled** `index.html:1007` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="compact-table")
* **T1 table_unlabelled** `index.html:1200` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="pm-table pm-compact")
* **T1 table_unlabelled** `index.html:1200` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="pm-table pm-compact")
* **T1 table_unlabelled** `index.html:1200` (table 4) — table #4 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="pm-table pm-compact")
* **T1 table_unlabelled** `index.html:1200` (table 5) — table #5 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="pm-table pm-compact")
* **T1 table_unlabelled** `index.html:1200` (table 6) — table #6 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="pm-table pm-compact")
* **T1 table_unlabelled** `index.html:1243` (table 7) — table #7 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="oc-table")
* **T1 table_unlabelled** `index.html:1345` (table 8) — table #8 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="compact-table")
* **T1 table_unlabelled** `jepa-collapse-curve-demo.html:75` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="jcc-table")
* **T1 table_unlabelled** `jepa-collapse-curve-demo.html:81` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="jcc-table")
* **T1 table_unlabelled** `jepa-occlusion-probe-walkthrough.html:147` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="wt-tbl")
* **T6 th_missing_scope** `jepa-occlusion-probe-walkthrough.html:147` (table 1) — table #1 <th> at line 147 has no scope attribute
* **T6 th_missing_scope** `jepa-occlusion-probe-walkthrough.html:147` (table 1) — table #1 <th> at line 147 has no scope attribute
* **T6 th_missing_scope** `jepa-occlusion-probe-walkthrough.html:147` (table 1) — table #1 <th> at line 147 has no scope attribute
* **T1 table_unlabelled** `jepa-occlusion-probe-walkthrough.html:156` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="wt-tbl")
* **T6 th_missing_scope** `jepa-occlusion-probe-walkthrough.html:156` (table 2) — table #2 <th> at line 156 has no scope attribute
* **T6 th_missing_scope** `jepa-occlusion-probe-walkthrough.html:156` (table 2) — table #2 <th> at line 156 has no scope attribute
* **T6 th_missing_scope** `jepa-occlusion-probe-walkthrough.html:156` (table 2) — table #2 <th> at line 156 has no scope attribute
* **T1 table_unlabelled** `jepa-vs-llm-eval-translation-matrix.html:1112` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="metrics" id="resultsTable")
* **T6 th_missing_scope** `jepa-vs-llm-eval-translation-matrix.html:1115` (table 1) — table #1 <th> at line 1115 has no scope attribute
* **T6 th_missing_scope** `jepa-vs-llm-eval-translation-matrix.html:1116` (table 1) — table #1 <th> at line 1116 has no scope attribute
* **T6 th_missing_scope** `jepa-vs-llm-eval-translation-matrix.html:1117` (table 1) — table #1 <th> at line 1117 has no scope attribute
* **T6 th_missing_scope** `jepa-vs-llm-eval-translation-matrix.html:1118` (table 1) — table #1 <th> at line 1118 has no scope attribute
* **T6 th_missing_scope** `jepa-vs-llm-eval-translation-matrix.html:1119` (table 1) — table #1 <th> at line 1119 has no scope attribute
* **T6 th_missing_scope** `jepa-vs-llm-eval-translation-matrix.html:1120` (table 1) — table #1 <th> at line 1120 has no scope attribute
* **T6 th_missing_scope** `jepa-vs-llm-eval-translation-matrix.html:1121` (table 1) — table #1 <th> at line 1121 has no scope attribute
* **T1 table_unlabelled** `jepa-vs-llm-eval-translation-matrix.html:1180` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="metrics")
* **T6 th_missing_scope** `jepa-vs-llm-eval-translation-matrix.html:1183` (table 2) — table #2 <th> at line 1183 has no scope attribute
* **T6 th_missing_scope** `jepa-vs-llm-eval-translation-matrix.html:1184` (table 2) — table #2 <th> at line 1184 has no scope attribute
* **T6 th_missing_scope** `jepa-vs-llm-eval-translation-matrix.html:1185` (table 2) — table #2 <th> at line 1185 has no scope attribute
* **T6 th_missing_scope** `jepa-vs-llm-eval-translation-matrix.html:1186` (table 2) — table #2 <th> at line 1186 has no scope attribute
* **T1 table_unlabelled** `judge-drift-check-walkthrough.html:155` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="wt-tbl")
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:155` (table 1) — table #1 <th> at line 155 has no scope attribute
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:155` (table 1) — table #1 <th> at line 155 has no scope attribute
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:155` (table 1) — table #1 <th> at line 155 has no scope attribute
* **T1 table_unlabelled** `judge-drift-check-walkthrough.html:164` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="wt-tbl")
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:164` (table 2) — table #2 <th> at line 164 has no scope attribute
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:164` (table 2) — table #2 <th> at line 164 has no scope attribute
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:164` (table 2) — table #2 <th> at line 164 has no scope attribute
* **T1 table_unlabelled** `judge-drift-check-walkthrough.html:172` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="wt-tbl")
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:172` (table 3) — table #3 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:172` (table 3) — table #3 <th> at line 172 has no scope attribute
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:172` (table 3) — table #3 <th> at line 172 has no scope attribute
* **T1 table_unlabelled** `judge-drift-check-walkthrough.html:181` (table 4) — table #4 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="wt-tbl")
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:181` (table 4) — table #4 <th> at line 181 has no scope attribute
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:181` (table 4) — table #4 <th> at line 181 has no scope attribute
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:181` (table 4) — table #4 <th> at line 181 has no scope attribute
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:181` (table 4) — table #4 <th> at line 181 has no scope attribute
* **T1 table_unlabelled** `judge-drift-check-walkthrough.html:190` (table 5) — table #5 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="wt-tbl")
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:190` (table 5) — table #5 <th> at line 190 has no scope attribute
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:190` (table 5) — table #5 <th> at line 190 has no scope attribute
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:190` (table 5) — table #5 <th> at line 190 has no scope attribute
* **T1 table_unlabelled** `judge-drift-check-walkthrough.html:198` (table 6) — table #6 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="wt-tbl")
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:198` (table 6) — table #6 <th> at line 198 has no scope attribute
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:198` (table 6) — table #6 <th> at line 198 has no scope attribute
* **T6 th_missing_scope** `judge-drift-check-walkthrough.html:198` (table 6) — table #6 <th> at line 198 has no scope attribute
* **T1 table_unlabelled** `judge-drift-rubric-tiebreak-explorer.html:76` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="jdt-heat")
* **T1 table_unlabelled** `judge-drift-rubric-tiebreak-explorer.html:80` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="jdt-table")
* **T1 table_unlabelled** `judge-drift-rubric-tiebreak-explorer.html:82` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="jdt-table")
* **T1 table_unlabelled** `judge-inter-run-consistency.html:95` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `judge-inter-run-consistency.html:95` (table 1) — table #1 <th> at line 95 has no scope attribute
* **T6 th_missing_scope** `judge-inter-run-consistency.html:95` (table 1) — table #1 <th> at line 95 has no scope attribute
* **T1 table_unlabelled** `judge-inter-run-consistency.html:143` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `judge-inter-run-consistency.html:143` (table 2) — table #2 <th> at line 143 has no scope attribute
* **T6 th_missing_scope** `judge-inter-run-consistency.html:143` (table 2) — table #2 <th> at line 143 has no scope attribute
* **T6 th_missing_scope** `judge-inter-run-consistency.html:143` (table 2) — table #2 <th> at line 143 has no scope attribute
* **T6 th_missing_scope** `judge-inter-run-consistency.html:143` (table 2) — table #2 <th> at line 143 has no scope attribute
* **T6 th_missing_scope** `judge-inter-run-consistency.html:143` (table 2) — table #2 <th> at line 143 has no scope attribute
* **T6 th_missing_scope** `judge-inter-run-consistency.html:143` (table 2) — table #2 <th> at line 143 has no scope attribute
* **T6 th_missing_scope** `judge-inter-run-consistency.html:143` (table 2) — table #2 <th> at line 143 has no scope attribute
* **T6 th_missing_scope** `judge-inter-run-consistency.html:143` (table 2) — table #2 <th> at line 143 has no scope attribute
* **T1 table_unlabelled** `judge-prompt-variant-comparison.html:92` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `judge-prompt-variant-comparison.html:92` (table 1) — table #1 <th> at line 92 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-comparison.html:92` (table 1) — table #1 <th> at line 92 has no scope attribute
* **T1 table_unlabelled** `judge-prompt-variant-comparison.html:107` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `judge-prompt-variant-comparison.html:107` (table 2) — table #2 <th> at line 107 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-comparison.html:107` (table 2) — table #2 <th> at line 107 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-comparison.html:107` (table 2) — table #2 <th> at line 107 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-comparison.html:107` (table 2) — table #2 <th> at line 107 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-comparison.html:107` (table 2) — table #2 <th> at line 107 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-comparison.html:107` (table 2) — table #2 <th> at line 107 has no scope attribute
* **T1 table_unlabelled** `judge-prompt-variant-comparison.html:107` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T5 th_empty_header** `judge-prompt-variant-comparison.html:107` (table 3) — table #3 <th> at line 107 has no header content — every cell on that axis is announced against a blank header
* **T6 th_missing_scope** `judge-prompt-variant-comparison.html:107` (table 3) — table #3 <th> at line 107 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-comparison.html:107` (table 3) — table #3 <th> at line 107 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-comparison.html:107` (table 3) — table #3 <th> at line 107 has no scope attribute
* **T1 table_unlabelled** `judge-prompt-variant-comparison.html:107` (table 4) — table #4 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `judge-prompt-variant-comparison.html:107` (table 4) — table #4 <th> at line 107 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-comparison.html:107` (table 4) — table #4 <th> at line 107 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-comparison.html:107` (table 4) — table #4 <th> at line 107 has no scope attribute
* **T1 table_unlabelled** `judge-prompt-variant-matrix.html:99` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:99` (table 1) — table #1 <th> at line 99 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:99` (table 1) — table #1 <th> at line 99 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:99` (table 1) — table #1 <th> at line 99 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:99` (table 1) — table #1 <th> at line 99 has no scope attribute
* **T1 table_unlabelled** `judge-prompt-variant-matrix.html:171` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T5 th_empty_header** `judge-prompt-variant-matrix.html:171` (table 2) — table #2 <th> at line 171 has no header content — every cell on that axis is announced against a blank header
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 2) — table #2 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 2) — table #2 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 2) — table #2 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 2) — table #2 <th> at line 171 has no scope attribute
* **T1 table_unlabelled** `judge-prompt-variant-matrix.html:171` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 3) — table #3 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 3) — table #3 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 3) — table #3 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 3) — table #3 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 3) — table #3 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 3) — table #3 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 3) — table #3 <th> at line 171 has no scope attribute
* **T1 table_unlabelled** `judge-prompt-variant-matrix.html:171` (table 4) — table #4 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 4) — table #4 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 4) — table #4 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 4) — table #4 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 4) — table #4 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 4) — table #4 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 4) — table #4 <th> at line 171 has no scope attribute
* **T1 table_unlabelled** `judge-prompt-variant-matrix.html:171` (table 5) — table #5 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 5) — table #5 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 5) — table #5 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 5) — table #5 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 5) — table #5 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 5) — table #5 <th> at line 171 has no scope attribute
* **T1 table_unlabelled** `judge-prompt-variant-matrix.html:171` (table 6) — table #6 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 6) — table #6 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 6) — table #6 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 6) — table #6 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 6) — table #6 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 6) — table #6 <th> at line 171 has no scope attribute
* **T1 table_unlabelled** `judge-prompt-variant-matrix.html:171` (table 7) — table #7 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 7) — table #7 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 7) — table #7 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 7) — table #7 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 7) — table #7 <th> at line 171 has no scope attribute
* **T1 table_unlabelled** `judge-prompt-variant-matrix.html:171` (table 8) — table #8 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 8) — table #8 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 8) — table #8 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 8) — table #8 <th> at line 171 has no scope attribute
* **T1 table_unlabelled** `judge-prompt-variant-matrix.html:171` (table 9) — table #9 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 9) — table #9 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 9) — table #9 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 9) — table #9 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 9) — table #9 <th> at line 171 has no scope attribute
* **T6 th_missing_scope** `judge-prompt-variant-matrix.html:171` (table 9) — table #9 <th> at line 171 has no scope attribute
* **T1 table_unlabelled** `live-3toad-moe-kv-slo.html:86` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="cs-table")
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:87` (table 1) — table #1 <th> at line 87 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:87` (table 1) — table #1 <th> at line 87 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:87` (table 1) — table #1 <th> at line 87 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:87` (table 1) — table #1 <th> at line 87 has no scope attribute
* **T1 table_unlabelled** `live-3toad-moe-kv-slo.html:95` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="cs-table")
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:96` (table 2) — table #2 <th> at line 96 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:96` (table 2) — table #2 <th> at line 96 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:96` (table 2) — table #2 <th> at line 96 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:96` (table 2) — table #2 <th> at line 96 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:96` (table 2) — table #2 <th> at line 96 has no scope attribute
* **T1 table_unlabelled** `live-3toad-moe-kv-slo.html:107` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="cs-table")
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:108` (table 3) — table #3 <th> at line 108 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:108` (table 3) — table #3 <th> at line 108 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:108` (table 3) — table #3 <th> at line 108 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:108` (table 3) — table #3 <th> at line 108 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:108` (table 3) — table #3 <th> at line 108 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:108` (table 3) — table #3 <th> at line 108 has no scope attribute
* **T1 table_unlabelled** `live-3toad-moe-kv-slo.html:123` (table 4) — table #4 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="cs-table")
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:124` (table 4) — table #4 <th> at line 124 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:124` (table 4) — table #4 <th> at line 124 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:124` (table 4) — table #4 <th> at line 124 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:124` (table 4) — table #4 <th> at line 124 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:124` (table 4) — table #4 <th> at line 124 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:124` (table 4) — table #4 <th> at line 124 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:124` (table 4) — table #4 <th> at line 124 has no scope attribute
* **T1 table_unlabelled** `live-3toad-moe-kv-slo.html:133` (table 5) — table #5 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="cs-table")
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:134` (table 5) — table #5 <th> at line 134 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:134` (table 5) — table #5 <th> at line 134 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:134` (table 5) — table #5 <th> at line 134 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:134` (table 5) — table #5 <th> at line 134 has no scope attribute
* **T1 table_unlabelled** `live-3toad-moe-kv-slo.html:144` (table 6) — table #6 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="cs-table")
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:145` (table 6) — table #6 <th> at line 145 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:145` (table 6) — table #6 <th> at line 145 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:145` (table 6) — table #6 <th> at line 145 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:145` (table 6) — table #6 <th> at line 145 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:145` (table 6) — table #6 <th> at line 145 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:145` (table 6) — table #6 <th> at line 145 has no scope attribute
* **T1 table_unlabelled** `live-3toad-moe-kv-slo.html:154` (table 7) — table #7 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="cs-table")
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:155` (table 7) — table #7 <th> at line 155 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:155` (table 7) — table #7 <th> at line 155 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:155` (table 7) — table #7 <th> at line 155 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:155` (table 7) — table #7 <th> at line 155 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:155` (table 7) — table #7 <th> at line 155 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:155` (table 7) — table #7 <th> at line 155 has no scope attribute
* **T6 th_missing_scope** `live-3toad-moe-kv-slo.html:155` (table 7) — table #7 <th> at line 155 has no scope attribute
* **T1 table_unlabelled** `lora-eval-on-domain-corpus.html:108` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `lora-eval-on-domain-corpus.html:108` (table 1) — table #1 <th> at line 108 has no scope attribute
* **T6 th_missing_scope** `lora-eval-on-domain-corpus.html:108` (table 1) — table #1 <th> at line 108 has no scope attribute
* **T6 th_missing_scope** `lora-eval-on-domain-corpus.html:108` (table 1) — table #1 <th> at line 108 has no scope attribute
* **T6 th_missing_scope** `lora-eval-on-domain-corpus.html:108` (table 1) — table #1 <th> at line 108 has no scope attribute
* **T6 th_missing_scope** `lora-eval-on-domain-corpus.html:108` (table 1) — table #1 <th> at line 108 has no scope attribute
* **T1 table_unlabelled** `lora-eval-on-domain-corpus.html:150` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `lora-eval-on-domain-corpus.html:150` (table 2) — table #2 <th> at line 150 has no scope attribute
* **T6 th_missing_scope** `lora-eval-on-domain-corpus.html:150` (table 2) — table #2 <th> at line 150 has no scope attribute
* **T6 th_missing_scope** `lora-eval-on-domain-corpus.html:150` (table 2) — table #2 <th> at line 150 has no scope attribute
* **T6 th_missing_scope** `lora-eval-on-domain-corpus.html:150` (table 2) — table #2 <th> at line 150 has no scope attribute
* **T6 th_missing_scope** `lora-eval-on-domain-corpus.html:150` (table 2) — table #2 <th> at line 150 has no scope attribute
* **T6 th_missing_scope** `lora-eval-on-domain-corpus.html:150` (table 2) — table #2 <th> at line 150 has no scope attribute
* **T1 table_unlabelled** `lora-eval-on-domain-corpus.html:150` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `lora-eval-on-domain-corpus.html:150` (table 3) — table #3 <th> at line 150 has no scope attribute
* **T6 th_missing_scope** `lora-eval-on-domain-corpus.html:150` (table 3) — table #3 <th> at line 150 has no scope attribute
* **T6 th_missing_scope** `lora-eval-on-domain-corpus.html:150` (table 3) — table #3 <th> at line 150 has no scope attribute
* **T6 th_missing_scope** `lora-eval-on-domain-corpus.html:150` (table 3) — table #3 <th> at line 150 has no scope attribute
* **T1 table_unlabelled** `mcp-firewall-scan-walkthrough.html:137` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="wt-tbl")
* **T6 th_missing_scope** `mcp-firewall-scan-walkthrough.html:137` (table 1) — table #1 <th> at line 137 has no scope attribute
* **T6 th_missing_scope** `mcp-firewall-scan-walkthrough.html:137` (table 1) — table #1 <th> at line 137 has no scope attribute
* **T6 th_missing_scope** `mcp-firewall-scan-walkthrough.html:137` (table 1) — table #1 <th> at line 137 has no scope attribute
* **T6 th_missing_scope** `mcp-firewall-scan-walkthrough.html:137` (table 1) — table #1 <th> at line 137 has no scope attribute
* **T1 table_unlabelled** `mcp-firewall-scan-walkthrough.html:144` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="wt-tbl")
* **T6 th_missing_scope** `mcp-firewall-scan-walkthrough.html:144` (table 2) — table #2 <th> at line 144 has no scope attribute
* **T6 th_missing_scope** `mcp-firewall-scan-walkthrough.html:144` (table 2) — table #2 <th> at line 144 has no scope attribute
* **T6 th_missing_scope** `mcp-firewall-scan-walkthrough.html:144` (table 2) — table #2 <th> at line 144 has no scope attribute
* **T6 th_missing_scope** `mcp-firewall-scan-walkthrough.html:144` (table 2) — table #2 <th> at line 144 has no scope attribute
* **T1 table_unlabelled** `mcp-firewall-scan-walkthrough.html:152` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="wt-tbl")
* **T6 th_missing_scope** `mcp-firewall-scan-walkthrough.html:152` (table 3) — table #3 <th> at line 152 has no scope attribute
* **T6 th_missing_scope** `mcp-firewall-scan-walkthrough.html:152` (table 3) — table #3 <th> at line 152 has no scope attribute
* **T6 th_missing_scope** `mcp-firewall-scan-walkthrough.html:152` (table 3) — table #3 <th> at line 152 has no scope attribute
* **T6 th_missing_scope** `mcp-firewall-scan-walkthrough.html:152` (table 3) — table #3 <th> at line 152 has no scope attribute
* **T1 table_unlabelled** `mcp-firewall-scan-walkthrough.html:159` (table 4) — table #4 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="wt-tbl")
* **T6 th_missing_scope** `mcp-firewall-scan-walkthrough.html:159` (table 4) — table #4 <th> at line 159 has no scope attribute
* **T6 th_missing_scope** `mcp-firewall-scan-walkthrough.html:159` (table 4) — table #4 <th> at line 159 has no scope attribute
* **T6 th_missing_scope** `mcp-firewall-scan-walkthrough.html:159` (table 4) — table #4 <th> at line 159 has no scope attribute
* **T6 th_missing_scope** `mcp-firewall-scan-walkthrough.html:159` (table 4) — table #4 <th> at line 159 has no scope attribute
* **T1 table_unlabelled** `memory-split-brain-and-fact-drift-gate.html:122` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `memory-split-brain-and-fact-drift-gate.html:122` (table 1) — table #1 <th> at line 122 has no scope attribute
* **T6 th_missing_scope** `memory-split-brain-and-fact-drift-gate.html:122` (table 1) — table #1 <th> at line 122 has no scope attribute
* **T6 th_missing_scope** `memory-split-brain-and-fact-drift-gate.html:122` (table 1) — table #1 <th> at line 122 has no scope attribute
* **T1 table_unlabelled** `memory-split-brain-and-fact-drift-gate.html:130` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `memory-split-brain-and-fact-drift-gate.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `memory-split-brain-and-fact-drift-gate.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `memory-split-brain-and-fact-drift-gate.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `memory-split-brain-and-fact-drift-gate.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `memory-split-brain-and-fact-drift-gate.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T1 table_unlabelled** `memory-split-brain-and-fact-drift-gate.html:130` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `memory-split-brain-and-fact-drift-gate.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `memory-split-brain-and-fact-drift-gate.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `memory-split-brain-and-fact-drift-gate.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `memory-split-brain-and-fact-drift-gate.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `memory-split-brain-and-fact-drift-gate.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T1 table_unlabelled** `meta-mcp-tool-discovery-firewall.html:203` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `meta-mcp-tool-discovery-firewall.html:203` (table 1) — table #1 <th> at line 203 has no scope attribute
* **T6 th_missing_scope** `meta-mcp-tool-discovery-firewall.html:203` (table 1) — table #1 <th> at line 203 has no scope attribute
* **T6 th_missing_scope** `meta-mcp-tool-discovery-firewall.html:203` (table 1) — table #1 <th> at line 203 has no scope attribute
* **T6 th_missing_scope** `meta-mcp-tool-discovery-firewall.html:203` (table 1) — table #1 <th> at line 203 has no scope attribute
* **T6 th_missing_scope** `meta-mcp-tool-discovery-firewall.html:203` (table 1) — table #1 <th> at line 203 has no scope attribute
* **T1 table_unlabelled** `meta-mcp-tool-discovery-firewall.html:203` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `meta-mcp-tool-discovery-firewall.html:203` (table 2) — table #2 <th> at line 203 has no scope attribute
* **T6 th_missing_scope** `meta-mcp-tool-discovery-firewall.html:203` (table 2) — table #2 <th> at line 203 has no scope attribute
* **T6 th_missing_scope** `meta-mcp-tool-discovery-firewall.html:203` (table 2) — table #2 <th> at line 203 has no scope attribute
* **T6 th_missing_scope** `meta-mcp-tool-discovery-firewall.html:203` (table 2) — table #2 <th> at line 203 has no scope attribute
* **T1 table_unlabelled** `meta-mcp-tool-discovery-firewall.html:203` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `meta-mcp-tool-discovery-firewall.html:203` (table 3) — table #3 <th> at line 203 has no scope attribute
* **T6 th_missing_scope** `meta-mcp-tool-discovery-firewall.html:203` (table 3) — table #3 <th> at line 203 has no scope attribute
* **T6 th_missing_scope** `meta-mcp-tool-discovery-firewall.html:203` (table 3) — table #3 <th> at line 203 has no scope attribute
* **T6 th_missing_scope** `meta-mcp-tool-discovery-firewall.html:203` (table 3) — table #3 <th> at line 203 has no scope attribute
* **T1 table_unlabelled** `multi-agent-falsification-gates.html:204` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multi-agent-falsification-gates.html:204` (table 1) — table #1 <th> at line 204 has no scope attribute
* **T6 th_missing_scope** `multi-agent-falsification-gates.html:204` (table 1) — table #1 <th> at line 204 has no scope attribute
* **T6 th_missing_scope** `multi-agent-falsification-gates.html:204` (table 1) — table #1 <th> at line 204 has no scope attribute
* **T6 th_missing_scope** `multi-agent-falsification-gates.html:204` (table 1) — table #1 <th> at line 204 has no scope attribute
* **T6 th_missing_scope** `multi-agent-falsification-gates.html:204` (table 1) — table #1 <th> at line 204 has no scope attribute
* **T1 table_unlabelled** `multi-agent-falsification-gates.html:204` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multi-agent-falsification-gates.html:204` (table 2) — table #2 <th> at line 204 has no scope attribute
* **T6 th_missing_scope** `multi-agent-falsification-gates.html:204` (table 2) — table #2 <th> at line 204 has no scope attribute
* **T6 th_missing_scope** `multi-agent-falsification-gates.html:204` (table 2) — table #2 <th> at line 204 has no scope attribute
* **T6 th_missing_scope** `multi-agent-falsification-gates.html:204` (table 2) — table #2 <th> at line 204 has no scope attribute
* **T1 table_unlabelled** `multi-agent-falsification-gates.html:204` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multi-agent-falsification-gates.html:204` (table 3) — table #3 <th> at line 204 has no scope attribute
* **T6 th_missing_scope** `multi-agent-falsification-gates.html:204` (table 3) — table #3 <th> at line 204 has no scope attribute
* **T6 th_missing_scope** `multi-agent-falsification-gates.html:204` (table 3) — table #3 <th> at line 204 has no scope attribute
* **T6 th_missing_scope** `multi-agent-falsification-gates.html:204` (table 3) — table #3 <th> at line 204 has no scope attribute
* **T1 table_unlabelled** `multi-provider-quota-routing.html:156` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multi-provider-quota-routing.html:156` (table 1) — table #1 <th> at line 156 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:156` (table 1) — table #1 <th> at line 156 has no scope attribute
* **T1 table_unlabelled** `multi-provider-quota-routing.html:170` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multi-provider-quota-routing.html:170` (table 2) — table #2 <th> at line 170 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:170` (table 2) — table #2 <th> at line 170 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:170` (table 2) — table #2 <th> at line 170 has no scope attribute
* **T1 table_unlabelled** `multi-provider-quota-routing.html:215` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 3) — table #3 <th> at line 215 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 3) — table #3 <th> at line 215 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 3) — table #3 <th> at line 215 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 3) — table #3 <th> at line 215 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 3) — table #3 <th> at line 215 has no scope attribute
* **T1 table_unlabelled** `multi-provider-quota-routing.html:215` (table 4) — table #4 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 4) — table #4 <th> at line 215 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 4) — table #4 <th> at line 215 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 4) — table #4 <th> at line 215 has no scope attribute
* **T1 table_unlabelled** `multi-provider-quota-routing.html:215` (table 5) — table #5 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 5) — table #5 <th> at line 215 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 5) — table #5 <th> at line 215 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 5) — table #5 <th> at line 215 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 5) — table #5 <th> at line 215 has no scope attribute
* **T1 table_unlabelled** `multi-provider-quota-routing.html:215` (table 6) — table #6 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 6) — table #6 <th> at line 215 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 6) — table #6 <th> at line 215 has no scope attribute
* **T1 table_unlabelled** `multi-provider-quota-routing.html:215` (table 7) — table #7 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 7) — table #7 <th> at line 215 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 7) — table #7 <th> at line 215 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 7) — table #7 <th> at line 215 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 7) — table #7 <th> at line 215 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 7) — table #7 <th> at line 215 has no scope attribute
* **T1 table_unlabelled** `multi-provider-quota-routing.html:215` (table 8) — table #8 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 8) — table #8 <th> at line 215 has no scope attribute
* **T6 th_missing_scope** `multi-provider-quota-routing.html:215` (table 8) — table #8 <th> at line 215 has no scope attribute
* **T1 table_unlabelled** `multimodal-judge-comparison.html:91` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multimodal-judge-comparison.html:91` (table 1) — table #1 <th> at line 91 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:91` (table 1) — table #1 <th> at line 91 has no scope attribute
* **T1 table_unlabelled** `multimodal-judge-comparison.html:95` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multimodal-judge-comparison.html:95` (table 2) — table #2 <th> at line 95 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:95` (table 2) — table #2 <th> at line 95 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:95` (table 2) — table #2 <th> at line 95 has no scope attribute
* **T1 table_unlabelled** `multimodal-judge-comparison.html:118` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 3) — table #3 <th> at line 118 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 3) — table #3 <th> at line 118 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 3) — table #3 <th> at line 118 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 3) — table #3 <th> at line 118 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 3) — table #3 <th> at line 118 has no scope attribute
* **T1 table_unlabelled** `multimodal-judge-comparison.html:118` (table 4) — table #4 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 4) — table #4 <th> at line 118 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 4) — table #4 <th> at line 118 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 4) — table #4 <th> at line 118 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 4) — table #4 <th> at line 118 has no scope attribute
* **T1 table_unlabelled** `multimodal-judge-comparison.html:118` (table 5) — table #5 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 5) — table #5 <th> at line 118 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 5) — table #5 <th> at line 118 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 5) — table #5 <th> at line 118 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 5) — table #5 <th> at line 118 has no scope attribute
* **T1 table_unlabelled** `multimodal-judge-comparison.html:118` (table 6) — table #6 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 6) — table #6 <th> at line 118 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 6) — table #6 <th> at line 118 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 6) — table #6 <th> at line 118 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 6) — table #6 <th> at line 118 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 6) — table #6 <th> at line 118 has no scope attribute
* **T1 table_unlabelled** `multimodal-judge-comparison.html:118` (table 7) — table #7 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 7) — table #7 <th> at line 118 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 7) — table #7 <th> at line 118 has no scope attribute
* **T6 th_missing_scope** `multimodal-judge-comparison.html:118` (table 7) — table #7 <th> at line 118 has no scope attribute
* **T1 table_unlabelled** `multimodal-reference-purity-and-node-parity-gate.html:122` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multimodal-reference-purity-and-node-parity-gate.html:122` (table 1) — table #1 <th> at line 122 has no scope attribute
* **T6 th_missing_scope** `multimodal-reference-purity-and-node-parity-gate.html:122` (table 1) — table #1 <th> at line 122 has no scope attribute
* **T6 th_missing_scope** `multimodal-reference-purity-and-node-parity-gate.html:122` (table 1) — table #1 <th> at line 122 has no scope attribute
* **T1 table_unlabelled** `multimodal-reference-purity-and-node-parity-gate.html:130` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multimodal-reference-purity-and-node-parity-gate.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-reference-purity-and-node-parity-gate.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-reference-purity-and-node-parity-gate.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-reference-purity-and-node-parity-gate.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-reference-purity-and-node-parity-gate.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T1 table_unlabelled** `multimodal-reference-purity-and-node-parity-gate.html:130` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multimodal-reference-purity-and-node-parity-gate.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-reference-purity-and-node-parity-gate.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-reference-purity-and-node-parity-gate.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-reference-purity-and-node-parity-gate.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-reference-purity-and-node-parity-gate.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T1 table_unlabelled** `multimodal-temporal-qa-calibration.html:130` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multimodal-temporal-qa-calibration.html:130` (table 1) — table #1 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-temporal-qa-calibration.html:130` (table 1) — table #1 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-temporal-qa-calibration.html:130` (table 1) — table #1 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-temporal-qa-calibration.html:130` (table 1) — table #1 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-temporal-qa-calibration.html:130` (table 1) — table #1 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-temporal-qa-calibration.html:130` (table 1) — table #1 <th> at line 130 has no scope attribute
* **T1 table_unlabelled** `multimodal-temporal-qa-calibration.html:130` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multimodal-temporal-qa-calibration.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-temporal-qa-calibration.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-temporal-qa-calibration.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-temporal-qa-calibration.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T1 table_unlabelled** `multimodal-temporal-qa-calibration.html:130` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `multimodal-temporal-qa-calibration.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-temporal-qa-calibration.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-temporal-qa-calibration.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `multimodal-temporal-qa-calibration.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T1 table_unlabelled** `oss-tools-hub.html:405` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="rif-ladder")
* **T6 th_missing_scope** `oss-tools-hub.html:405` (table 2) — table #2 <th> at line 405 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:405` (table 2) — table #2 <th> at line 405 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:405` (table 2) — table #2 <th> at line 405 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:405` (table 2) — table #2 <th> at line 405 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:405` (table 2) — table #2 <th> at line 405 has no scope attribute
* **T1 table_unlabelled** `oss-tools-hub.html:593` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="jcc-table")
* **T1 table_unlabelled** `oss-tools-hub.html:599` (table 4) — table #4 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="jcc-table")
* **T1 table_unlabelled** `oss-tools-hub.html:876` (table 5) — table #5 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="jdt-heat")
* **T1 table_unlabelled** `oss-tools-hub.html:880` (table 6) — table #6 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="jdt-table")
* **T1 table_unlabelled** `oss-tools-hub.html:882` (table 7) — table #7 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="jdt-table")
* **T6 th_missing_scope** `oss-tools-hub.html:1211` (table 8) — table #8 <th> at line 1211 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1211` (table 8) — table #8 <th> at line 1211 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1211` (table 8) — table #8 <th> at line 1211 has no scope attribute
* **T1 table_unlabelled** `oss-tools-hub.html:1653` (table 9) — table #9 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="rifpm-grid")
* **T6 th_missing_scope** `oss-tools-hub.html:1653` (table 9) — table #9 <th> at line 1653 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1653` (table 9) — table #9 <th> at line 1653 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1653` (table 9) — table #9 <th> at line 1653 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1653` (table 9) — table #9 <th> at line 1653 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1653` (table 9) — table #9 <th> at line 1653 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1653` (table 9) — table #9 <th> at line 1653 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1653` (table 9) — table #9 <th> at line 1653 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1653` (table 9) — table #9 <th> at line 1653 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1653` (table 9) — table #9 <th> at line 1653 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1653` (table 9) — table #9 <th> at line 1653 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1654` (table 9) — table #9 <th> at line 1654 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1654` (table 9) — table #9 <th> at line 1654 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1654` (table 9) — table #9 <th> at line 1654 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1654` (table 9) — table #9 <th> at line 1654 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1654` (table 9) — table #9 <th> at line 1654 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1654` (table 9) — table #9 <th> at line 1654 has no scope attribute
* **T6 th_missing_scope** `oss-tools-hub.html:1654` (table 9) — table #9 <th> at line 1654 has no scope attribute
* **T1 table_unlabelled** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:22` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:23` (table 1) — table #1 <th> at line 23 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:23` (table 1) — table #1 <th> at line 23 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:23` (table 1) — table #1 <th> at line 23 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:23` (table 1) — table #1 <th> at line 23 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:23` (table 1) — table #1 <th> at line 23 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:25` (table 1) — table #1 <th> at line 25 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:25` (table 1) — table #1 <th> at line 25 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:26` (table 1) — table #1 <th> at line 26 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:26` (table 1) — table #1 <th> at line 26 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:27` (table 1) — table #1 <th> at line 27 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:27` (table 1) — table #1 <th> at line 27 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:28` (table 1) — table #1 <th> at line 28 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:28` (table 1) — table #1 <th> at line 28 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:29` (table 1) — table #1 <th> at line 29 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:29` (table 1) — table #1 <th> at line 29 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:30` (table 1) — table #1 <th> at line 30 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:30` (table 1) — table #1 <th> at line 30 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:31` (table 1) — table #1 <th> at line 31 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:31` (table 1) — table #1 <th> at line 31 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T6 th_missing_scope** `oss-tools/rag-injection-fuzz/rag-attack-matrix.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T1 table_unlabelled** `oss-tools/status.html:31` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `oss-tools/status.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T6 th_missing_scope** `oss-tools/status.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T6 th_missing_scope** `oss-tools/status.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T6 th_missing_scope** `oss-tools/status.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T6 th_missing_scope** `oss-tools/status.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T6 th_missing_scope** `oss-tools/status.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T6 th_missing_scope** `oss-tools/status.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T6 th_missing_scope** `oss-tools/status.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T6 th_missing_scope** `oss-tools/status.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T6 th_missing_scope** `oss-tools/status.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T6 th_missing_scope** `oss-tools/status.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T6 th_missing_scope** `oss-tools/status.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T6 th_missing_scope** `oss-tools/status.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T6 th_missing_scope** `oss-tools/status.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T6 th_missing_scope** `oss-tools/status.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T6 th_missing_scope** `oss-tools/status.html:32` (table 1) — table #1 <th> at line 32 has no scope attribute
* **T1 table_unlabelled** `otel-genai-trace-silent-zombie.html:123` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="cs-table")
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:124` (table 1) — table #1 <th> at line 124 has no scope attribute
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:124` (table 1) — table #1 <th> at line 124 has no scope attribute
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:124` (table 1) — table #1 <th> at line 124 has no scope attribute
* **T1 table_unlabelled** `otel-genai-trace-silent-zombie.html:134` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="cs-table")
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:135` (table 2) — table #2 <th> at line 135 has no scope attribute
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:135` (table 2) — table #2 <th> at line 135 has no scope attribute
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:135` (table 2) — table #2 <th> at line 135 has no scope attribute
* **T1 table_unlabelled** `otel-genai-trace-silent-zombie.html:147` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="cs-table")
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:148` (table 3) — table #3 <th> at line 148 has no scope attribute
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:148` (table 3) — table #3 <th> at line 148 has no scope attribute
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:148` (table 3) — table #3 <th> at line 148 has no scope attribute
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:148` (table 3) — table #3 <th> at line 148 has no scope attribute
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:148` (table 3) — table #3 <th> at line 148 has no scope attribute
* **T1 table_unlabelled** `otel-genai-trace-silent-zombie.html:156` (table 4) — table #4 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="cs-table")
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:157` (table 4) — table #4 <th> at line 157 has no scope attribute
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:157` (table 4) — table #4 <th> at line 157 has no scope attribute
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:157` (table 4) — table #4 <th> at line 157 has no scope attribute
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:157` (table 4) — table #4 <th> at line 157 has no scope attribute
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:157` (table 4) — table #4 <th> at line 157 has no scope attribute
* **T1 table_unlabelled** `otel-genai-trace-silent-zombie.html:167` (table 5) — table #5 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="cs-table")
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:168` (table 5) — table #5 <th> at line 168 has no scope attribute
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:168` (table 5) — table #5 <th> at line 168 has no scope attribute
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:168` (table 5) — table #5 <th> at line 168 has no scope attribute
* **T1 table_unlabelled** `otel-genai-trace-silent-zombie.html:180` (table 6) — table #6 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="cs-table")
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:181` (table 6) — table #6 <th> at line 181 has no scope attribute
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:181` (table 6) — table #6 <th> at line 181 has no scope attribute
* **T6 th_missing_scope** `otel-genai-trace-silent-zombie.html:181` (table 6) — table #6 <th> at line 181 has no scope attribute
* **T1 table_unlabelled** `phd-grant-eval-crosswalk.html:195` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="cw" id="cw-table")
* **T6 th_missing_scope** `phd-grant-eval-crosswalk.html:197` (table 1) — table #1 <th> at line 197 has no scope attribute
* **T6 th_missing_scope** `phd-grant-eval-crosswalk.html:197` (table 1) — table #1 <th> at line 197 has no scope attribute
* **T6 th_missing_scope** `phd-grant-eval-crosswalk.html:197` (table 1) — table #1 <th> at line 197 has no scope attribute
* **T6 th_missing_scope** `phd-grant-eval-crosswalk.html:197` (table 1) — table #1 <th> at line 197 has no scope attribute
* **T1 table_unlabelled** `proof-matrix.html:15` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="pm-table")
* **T1 table_unlabelled** `proof-matrix.html:15` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="pm-table")
* **T1 table_unlabelled** `proof-matrix.html:15` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="pm-table")
* **T1 table_unlabelled** `proof-matrix.html:15` (table 4) — table #4 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="pm-table")
* **T1 table_unlabelled** `proof-matrix.html:15` (table 5) — table #5 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="pm-table")
* **T1 table_unlabelled** `proof-matrix.html:15` (table 6) — table #6 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="pm-table")
* **T1 table_unlabelled** `rag-fuzz-multiturn-demo.html:110` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="rif-ladder")
* **T6 th_missing_scope** `rag-fuzz-multiturn-demo.html:110` (table 1) — table #1 <th> at line 110 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-multiturn-demo.html:110` (table 1) — table #1 <th> at line 110 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-multiturn-demo.html:110` (table 1) — table #1 <th> at line 110 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-multiturn-demo.html:110` (table 1) — table #1 <th> at line 110 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-multiturn-demo.html:110` (table 1) — table #1 <th> at line 110 has no scope attribute
* **T1 table_unlabelled** `rag-fuzz-payload-matrix-explorer.html:62` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="rifpm-grid")
* **T6 th_missing_scope** `rag-fuzz-payload-matrix-explorer.html:62` (table 1) — table #1 <th> at line 62 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-payload-matrix-explorer.html:62` (table 1) — table #1 <th> at line 62 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-payload-matrix-explorer.html:62` (table 1) — table #1 <th> at line 62 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-payload-matrix-explorer.html:62` (table 1) — table #1 <th> at line 62 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-payload-matrix-explorer.html:62` (table 1) — table #1 <th> at line 62 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-payload-matrix-explorer.html:62` (table 1) — table #1 <th> at line 62 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-payload-matrix-explorer.html:62` (table 1) — table #1 <th> at line 62 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-payload-matrix-explorer.html:62` (table 1) — table #1 <th> at line 62 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-payload-matrix-explorer.html:62` (table 1) — table #1 <th> at line 62 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-payload-matrix-explorer.html:62` (table 1) — table #1 <th> at line 62 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-payload-matrix-explorer.html:63` (table 1) — table #1 <th> at line 63 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-payload-matrix-explorer.html:63` (table 1) — table #1 <th> at line 63 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-payload-matrix-explorer.html:63` (table 1) — table #1 <th> at line 63 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-payload-matrix-explorer.html:63` (table 1) — table #1 <th> at line 63 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-payload-matrix-explorer.html:63` (table 1) — table #1 <th> at line 63 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-payload-matrix-explorer.html:63` (table 1) — table #1 <th> at line 63 has no scope attribute
* **T6 th_missing_scope** `rag-fuzz-payload-matrix-explorer.html:63` (table 1) — table #1 <th> at line 63 has no scope attribute
* **T1 table_unlabelled** `recruiter-pack.html:47` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="pm-table" id="recruiter-rubric-table")
* **T1 table_unlabelled** `recruiter-pack.html:47` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="pm-table" id="rp-ledger-table")
* **T1 table_unlabelled** `safety-eval-pipeline.html:178` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `safety-eval-pipeline.html:178` (table 1) — table #1 <th> at line 178 has no scope attribute
* **T6 th_missing_scope** `safety-eval-pipeline.html:178` (table 1) — table #1 <th> at line 178 has no scope attribute
* **T6 th_missing_scope** `safety-eval-pipeline.html:178` (table 1) — table #1 <th> at line 178 has no scope attribute
* **T6 th_missing_scope** `safety-eval-pipeline.html:178` (table 1) — table #1 <th> at line 178 has no scope attribute
* **T6 th_missing_scope** `safety-eval-pipeline.html:178` (table 1) — table #1 <th> at line 178 has no scope attribute
* **T1 table_unlabelled** `silent-gateway-quota-rot-and-canary-failover.html:122` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `silent-gateway-quota-rot-and-canary-failover.html:122` (table 1) — table #1 <th> at line 122 has no scope attribute
* **T6 th_missing_scope** `silent-gateway-quota-rot-and-canary-failover.html:122` (table 1) — table #1 <th> at line 122 has no scope attribute
* **T6 th_missing_scope** `silent-gateway-quota-rot-and-canary-failover.html:122` (table 1) — table #1 <th> at line 122 has no scope attribute
* **T1 table_unlabelled** `silent-gateway-quota-rot-and-canary-failover.html:130` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `silent-gateway-quota-rot-and-canary-failover.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `silent-gateway-quota-rot-and-canary-failover.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `silent-gateway-quota-rot-and-canary-failover.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `silent-gateway-quota-rot-and-canary-failover.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `silent-gateway-quota-rot-and-canary-failover.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `silent-gateway-quota-rot-and-canary-failover.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T1 table_unlabelled** `silent-gateway-quota-rot-and-canary-failover.html:130` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `silent-gateway-quota-rot-and-canary-failover.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `silent-gateway-quota-rot-and-canary-failover.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `silent-gateway-quota-rot-and-canary-failover.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `silent-gateway-quota-rot-and-canary-failover.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `silent-gateway-quota-rot-and-canary-failover.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T1 table_unlabelled** `test-suite-production-ledger-pollution-gate.html:122` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `test-suite-production-ledger-pollution-gate.html:122` (table 1) — table #1 <th> at line 122 has no scope attribute
* **T6 th_missing_scope** `test-suite-production-ledger-pollution-gate.html:122` (table 1) — table #1 <th> at line 122 has no scope attribute
* **T6 th_missing_scope** `test-suite-production-ledger-pollution-gate.html:122` (table 1) — table #1 <th> at line 122 has no scope attribute
* **T1 table_unlabelled** `test-suite-production-ledger-pollution-gate.html:130` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `test-suite-production-ledger-pollution-gate.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `test-suite-production-ledger-pollution-gate.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `test-suite-production-ledger-pollution-gate.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `test-suite-production-ledger-pollution-gate.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `test-suite-production-ledger-pollution-gate.html:130` (table 2) — table #2 <th> at line 130 has no scope attribute
* **T1 table_unlabelled** `test-suite-production-ledger-pollution-gate.html:130` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `test-suite-production-ledger-pollution-gate.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `test-suite-production-ledger-pollution-gate.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `test-suite-production-ledger-pollution-gate.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T6 th_missing_scope** `test-suite-production-ledger-pollution-gate.html:130` (table 3) — table #3 <th> at line 130 has no scope attribute
* **T1 table_unlabelled** `tradeoff-calculator.html:146` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="tc-table" id="curve-table")
* **T6 th_missing_scope** `tradeoff-calculator.html:147` (table 1) — table #1 <th> at line 147 has no scope attribute
* **T6 th_missing_scope** `tradeoff-calculator.html:147` (table 1) — table #1 <th> at line 147 has no scope attribute
* **T6 th_missing_scope** `tradeoff-calculator.html:147` (table 1) — table #1 <th> at line 147 has no scope attribute
* **T6 th_missing_scope** `tradeoff-calculator.html:147` (table 1) — table #1 <th> at line 147 has no scope attribute
* **T6 th_missing_scope** `tradeoff-calculator.html:147` (table 1) — table #1 <th> at line 147 has no scope attribute
* **T6 th_missing_scope** `tradeoff-calculator.html:147` (table 1) — table #1 <th> at line 147 has no scope attribute
* **T6 th_missing_scope** `tradeoff-calculator.html:147` (table 1) — table #1 <th> at line 147 has no scope attribute
* **T1 table_unlabelled** `tradeoff-calculator.html:153` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="tc-table" id="slo-table")
* **T6 th_missing_scope** `tradeoff-calculator.html:154` (table 2) — table #2 <th> at line 154 has no scope attribute
* **T6 th_missing_scope** `tradeoff-calculator.html:154` (table 2) — table #2 <th> at line 154 has no scope attribute
* **T6 th_missing_scope** `tradeoff-calculator.html:154` (table 2) — table #2 <th> at line 154 has no scope attribute
* **T6 th_missing_scope** `tradeoff-calculator.html:154` (table 2) — table #2 <th> at line 154 has no scope attribute
* **T1 table_unlabelled** `tradeoff-calculator.html:186` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text (attrs: class="tc-table" id="tier-table")
* **T6 th_missing_scope** `tradeoff-calculator.html:187` (table 3) — table #3 <th> at line 187 has no scope attribute
* **T6 th_missing_scope** `tradeoff-calculator.html:187` (table 3) — table #3 <th> at line 187 has no scope attribute
* **T6 th_missing_scope** `tradeoff-calculator.html:187` (table 3) — table #3 <th> at line 187 has no scope attribute
* **T6 th_missing_scope** `tradeoff-calculator.html:187` (table 3) — table #3 <th> at line 187 has no scope attribute
* **T6 th_missing_scope** `tradeoff-calculator.html:187` (table 3) — table #3 <th> at line 187 has no scope attribute
* **T6 th_missing_scope** `tradeoff-calculator.html:187` (table 3) — table #3 <th> at line 187 has no scope attribute
* **T6 th_missing_scope** `tradeoff-calculator.html:187` (table 3) — table #3 <th> at line 187 has no scope attribute
* **T6 th_missing_scope** `tradeoff-calculator.html:187` (table 3) — table #3 <th> at line 187 has no scope attribute
* **T1 table_unlabelled** `viewport-hitbox-margin-card.html:115` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T1 table_unlabelled** `vlm-computer-use-grounding.html:135` (table 1) — table #1 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `vlm-computer-use-grounding.html:135` (table 1) — table #1 <th> at line 135 has no scope attribute
* **T6 th_missing_scope** `vlm-computer-use-grounding.html:135` (table 1) — table #1 <th> at line 135 has no scope attribute
* **T1 table_unlabelled** `vlm-computer-use-grounding.html:190` (table 2) — table #2 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `vlm-computer-use-grounding.html:190` (table 2) — table #2 <th> at line 190 has no scope attribute
* **T6 th_missing_scope** `vlm-computer-use-grounding.html:190` (table 2) — table #2 <th> at line 190 has no scope attribute
* **T6 th_missing_scope** `vlm-computer-use-grounding.html:190` (table 2) — table #2 <th> at line 190 has no scope attribute
* **T1 table_unlabelled** `vlm-computer-use-grounding.html:190` (table 3) — table #3 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `vlm-computer-use-grounding.html:190` (table 3) — table #3 <th> at line 190 has no scope attribute
* **T6 th_missing_scope** `vlm-computer-use-grounding.html:190` (table 3) — table #3 <th> at line 190 has no scope attribute
* **T6 th_missing_scope** `vlm-computer-use-grounding.html:190` (table 3) — table #3 <th> at line 190 has no scope attribute
* **T1 table_unlabelled** `vlm-computer-use-grounding.html:190` (table 4) — table #4 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `vlm-computer-use-grounding.html:190` (table 4) — table #4 <th> at line 190 has no scope attribute
* **T6 th_missing_scope** `vlm-computer-use-grounding.html:190` (table 4) — table #4 <th> at line 190 has no scope attribute
* **T6 th_missing_scope** `vlm-computer-use-grounding.html:190` (table 4) — table #4 <th> at line 190 has no scope attribute
* **T1 table_unlabelled** `vlm-computer-use-grounding.html:190` (table 5) — table #5 has no <caption> and no aria-label/aria-labelledby that computes to text
* **T6 th_missing_scope** `vlm-computer-use-grounding.html:190` (table 5) — table #5 <th> at line 190 has no scope attribute
* **T6 th_missing_scope** `vlm-computer-use-grounding.html:190` (table 5) — table #5 <th> at line 190 has no scope attribute
* **T6 th_missing_scope** `vlm-computer-use-grounding.html:190` (table 5) — table #5 <th> at line 190 has no scope attribute
* **T6 th_missing_scope** `vlm-computer-use-grounding.html:190` (table 5) — table #5 <th> at line 190 has no scope attribute

## Advisories

None.
