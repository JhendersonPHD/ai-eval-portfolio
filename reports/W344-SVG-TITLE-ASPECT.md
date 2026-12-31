# W344 SVG chart title/desc + aspect lint

- schema: `l3-portfolio/svg-chart-title-aspect-lint/v1` · generated `2026-12-29T02:46:01Z`
- roots scanned: **216** (files 16, inline 200) across 163 documents
- errors **56** · advisories 5 · compound roots (label defect AND geometry defect) **0**
- exit code contract: 0 clean · 1 findings · 2 input law · 3 guarded boundary

## Findings by law

| law | meaning | count |
|---|---|---|
| S1 | explicit img role with no accessible name | 0 |
| S2 | <title> is not the first element child of the root | 1 |
| S3 | aria-labelledby dangles or targets a non-title/non-desc element | 0 |
| S4 | root <title> text is a generic non-name | 0 |
| S5 | data-bearing root has a name but no non-empty <desc> | 55 |
| S6 | declared box ratio disagrees with the viewBox ratio | 0 |
| S7 | ratio agrees as declared but drifts once rounded to device px | 0 |
| S8 | preserveAspectRatio=none on a data-bearing root stretches the data | 0 |
| A1 | root is neither named nor suppressed (decorative_undeclared) | 1 |
| A2 | no parseable viewBox (no intrinsic ratio to lint) | 4 |
| A3 | box width/height are relative, ratio is not intrinsic | 0 |

## Examples

- **S2** `grounding-pareto-frontier.html`:83 (inline, 11 primitives) — <title> follows first element child <line>
- **S5** `agent-zombie-trace-walkthrough.html`:183 (inline, 9 primitives) — named by aria-label, 9 primitives + 16 labels, no <desc>
- **S5** `architecture-map.html`:255 (inline, 52 primitives) — named by aria-label, 52 primitives + 81 labels, no <desc>
- **S5** `architecture.html`:10 (inline, 8 primitives) — named by aria-label, 8 primitives + 40 labels, no <desc>
- **S5** `architecture.html`:10 (inline, 8 primitives) — named by aria-label, 8 primitives + 24 labels, no <desc>
- **S5** `case-studies/qwen4-3toad-mtp-cache-agent914.html`:100 (inline, 8 primitives) — named by aria-label, 8 primitives + 29 labels, no <desc>
- **S5** `case-studies/qwen4-3toad-mtp-cache-agent914.html`:169 (inline, 4 primitives) — named by aria-label, 4 primitives + 4 labels, no <desc>
- **S5** `case-studies/qwen4-3toad-mtp-cache-agent914.html`:234 (inline, 12 primitives) — named by aria-label, 12 primitives + 13 labels, no <desc>
- **S5** `case-studies/qwen4-3toad-mtp-cache-agent914.html`:309 (inline, 12 primitives) — named by aria-label, 12 primitives + 13 labels, no <desc>
- **S5** `case-studies/qwen4-3toad-mtp-cache-agent914.html`:624 (inline, 4 primitives) — named by aria-label, 4 primitives + 6 labels, no <desc>
- **S5** `case-studies/rdna4-moe-speculative-inference-failover.html`:137 (inline, 4 primitives) — named by aria-label, 4 primitives + 4 labels, no <desc>
- **S5** `case-studies/rdna4-moe-speculative-inference-failover.html`:155 (inline, 8 primitives) — named by aria-label, 8 primitives + 28 labels, no <desc>
- **S5** `case-studies/rdna4-moe-speculative-inference-failover.html`:196 (inline, 12 primitives) — named by aria-label, 12 primitives + 13 labels, no <desc>
- **S5** `case-studies/rdna4-moe-speculative-inference-failover.html`:440 (inline, 4 primitives) — named by aria-label, 4 primitives + 6 labels, no <desc>
- **S5** `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html`:86 (inline, 8 primitives) — named by aria-label, 8 primitives + 28 labels, no <desc>
- **S5** `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html`:154 (inline, 4 primitives) — named by aria-label, 4 primitives + 4 labels, no <desc>
- **S5** `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html`:224 (inline, 4 primitives) — named by aria-label, 4 primitives + 6 labels, no <desc>
- **S5** `case-studies/streaming-voice-vision-taint-a11y-verification.html`:158 (inline, 4 primitives) — named by aria-label, 4 primitives + 4 labels, no <desc>
- **S5** `case-studies/streaming-voice-vision-taint-a11y-verification.html`:176 (inline, 6 primitives) — named by aria-label, 6 primitives + 21 labels, no <desc>
- **S5** `case-studies/streaming-voice-vision-taint-a11y-verification.html`:441 (inline, 4 primitives) — named by aria-label, 4 primitives + 6 labels, no <desc>
- **S5** `case-studies/unified-kv-vulkan-inference-recovery.html`:152 (inline, 4 primitives) — named by aria-label, 4 primitives + 4 labels, no <desc>
- **S5** `case-studies/unified-kv-vulkan-inference-recovery.html`:170 (inline, 8 primitives) — named by aria-label, 8 primitives + 28 labels, no <desc>
- **S5** `case-studies/unified-kv-vulkan-inference-recovery.html`:394 (inline, 4 primitives) — named by aria-label, 4 primitives + 6 labels, no <desc>
- **S5** `case-studies/zero-flicker-viseme-motion-graph-avatar.html`:154 (inline, 4 primitives) — named by aria-label, 4 primitives + 4 labels, no <desc>
- **S5** `case-studies/zero-flicker-viseme-motion-graph-avatar.html`:172 (inline, 8 primitives) — named by aria-label, 8 primitives + 28 labels, no <desc>

_read the JSON sidecar for the full list (61 findings)._
