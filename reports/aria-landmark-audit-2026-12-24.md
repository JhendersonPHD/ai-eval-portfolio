# ARIA landmark audit

Schema `l3-portfolio/aria-landmark-audit/v1` · root `site` · recursive `*.html` · read-only

Landmark roles are computed from the APG *Landmark Regions* implied-role table: `header`/`footer` count as `banner`/`contentinfo` **only in the context of the body**, `section` counts as `region` only when named, and explicit `role` attributes map too. `tools/check_landmark_skip.py` (W361) counts `<main>`/`<nav>` start tags in one file, so its numbers cannot match — a page whose landmarks are ARIA roles reads `main_missing` there and clean here, and a page with a single unlabelled `<nav>` reads `nav_unlabeled` there though the APG permits it.

## Census

| metric | value |
|---|---|
| pages | 89 |
| pages complete | 15 |
| pages missing main | 23 |
| landmark elements | 399 |
| explicit role declarations | 21 |
| named landmarks | 216 |
| nested header footer | 45 |
| sections unnamed | 182 |
| hidden landmarks | 0 |
| findings | 145 |
| advisories | 412 |
| rc | 1 |

## Landmarks by role

| role | elements | pages containing |
|---|---|---|
| `banner` | 28 | 28 |
| `complementary` | 3 | 3 |
| `contentinfo` | 58 | 58 |
| `main` | 66 | 66 |
| `navigation` | 89 | 62 |
| `region` | 155 | 48 |

## Gate rules

| rule | count |
|---|---|
| `L1 main_missing` | 23 |
| `L2 main_multiple` | 0 |
| `L3 banner_missing` | 61 |
| `L4 contentinfo_missing` | 31 |
| `L5 navigation_missing` | 27 |
| `L6 duplicate_unlabelled` | 2 |
| `L7 landmark_label_duplicate` | 1 |
| `L8 labelledby_unresolved` | 0 |
| `L9 landmark_name_not_computed` | 0 |

## Findings

agent-index.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
agent-zombie-trace-walkthrough.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
agent-zombie-trace-walkthrough.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
agent-zombie-trace-walkthrough.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
architecture-map.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
architecture-map.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
architecture-map.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
architecture.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
audit-sample-deliverable.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
audit-scope-estimator.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
audit-scope-estimator.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
audit-sow.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
audit-sprint.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
audit-sprint.html:201 — `L6 duplicate_unlabelled` — this page has 2 navigation landmarks and the one at line 201 has no accessible name — the landmarks list shows 2 indistinguishable entries (APG: give each instance of a repeated landmark a unique label)
audit.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
case-studies/rdna4-moe-speculative-inference-failover.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
case-studies/streaming-voice-vision-taint-a11y-verification.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
case-studies/unified-kv-vulkan-inference-recovery.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
case-studies/zero-flicker-viseme-motion-graph-avatar.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
coordinate-ruler-perceptual-gate.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
cua-dpr-sticky-explorer.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
cua-dpr-sticky-explorer.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
cua-ruler-bench-walkthrough.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
cua-ruler-bench-walkthrough.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
decoy-roster-identity-gate.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
dom-action-replay-validator.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
eval-benchmark-reproducibility.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
eval-cost-estimator.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
eval-cost-estimator.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
eval-drift-judge-bias-explorer.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
eval-pipeline-production.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
eval-reproduction-guide.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
eval-tier-cards.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
eval-tier-cards.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark — the page does carry <footer>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
golden-set-construction.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
grounding-pareto-frontier.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
grounding-pareto-frontier.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
h3-clip-showcase.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
h3-clip-showcase.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark — the page does carry <footer>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
h3-clip-showcase.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
h3-seam-lipsync-explorer.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
h3-seam-lipsync-explorer.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
h3-seam-lipsync-explorer.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
h3-seam-lipsync-explorer.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
h3-social-gallery.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
h3-social-gallery.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark — the page does carry <footer>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
h3-social-gallery.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
h3-video-eval-walkthrough.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
h3-video-eval-walkthrough.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
index.html:60 — `L6 duplicate_unlabelled` — this page has 2 navigation landmarks and the one at line 60 has no accessible name — the landmarks list shows 2 indistinguishable entries (APG: give each instance of a repeated landmark a unique label)
interview-mode.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
jepa-collapse-curve-demo.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
jepa-collapse-curve-demo.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
jepa-collapse-curve-demo.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
jepa-collapse-curve-demo.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
jepa-occlusion-probe-walkthrough.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
jepa-occlusion-probe-walkthrough.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
jepa-occlusion-probe-walkthrough.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
jepa-vs-llm-eval-translation-matrix.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark — the page does carry <footer>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
judge-drift-check-walkthrough.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
judge-drift-check-walkthrough.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
judge-drift-check-walkthrough.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
judge-drift-kappa-demo.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
judge-drift-kappa-demo.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
judge-drift-rubric-tiebreak-explorer.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
judge-drift-rubric-tiebreak-explorer.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
judge-drift-rubric-tiebreak-explorer.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
judge-drift-rubric-tiebreak-explorer.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
judge-inter-run-consistency.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
judge-prompt-variant-comparison.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
judge-prompt-variant-matrix.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
kv-slo-cliff-explorer.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
kv-slo-cliff-explorer.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
kv-slo-cliff-explorer.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
kv-slo-cliff-explorer.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
kv-slo-envelope-demo.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
kv-slo-envelope-demo.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark — the page does carry <footer>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
kv-slo-simulator.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
kv-slo-simulator.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark — the page does carry <footer>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
lora-eval-on-domain-corpus.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
mcp-firewall-scan-walkthrough.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
mcp-firewall-scan-walkthrough.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
mcp-firewall-scan-walkthrough.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
memory-split-brain-and-fact-drift-gate.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
meta-mcp-tool-discovery-firewall.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
multi-agent-falsification-gates.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
multi-provider-quota-routing.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
multimodal-judge-comparison.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
multimodal-reference-purity-and-node-parity-gate.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
multimodal-temporal-qa-calibration.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
oss-tools-hub.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
oss-tools-hub.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
oss-tools-hub.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
oss-tools-hub.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
oss-tools-hub.html:218 — `L7 landmark_label_duplicate` — two region landmarks are both named "Comparison matrix — eight tools at a glance" (lines 207 and 218) — a duplicate label is not a distinctive one. The APG allows a shared label only when the regions are identical in content and purpose, so check before editing
oss-tools/rag-injection-fuzz/rag-attack-matrix.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
oss-tools/rag-injection-fuzz/rag-attack-matrix.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
oss-tools/rag-injection-fuzz/rag-attack-matrix.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
oss-tools/rag-injection-fuzz/rag-attack-matrix.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
oss-tools/status.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
oss-tools/status.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
oss-tools/status.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
page.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
page.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
page.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
page.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
phd-grant-eval-crosswalk.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
phd-grant-eval-crosswalk.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark — the page does carry <footer>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
playground.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
print-checklist.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
print-checklist.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark — the page does carry <footer>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
print-checklist.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
proof-matrix.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
publication-impact-timeline.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
publication-impact-timeline.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark — the page does carry <footer>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
rag-attack-matrix.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
rag-attack-matrix.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
rag-attack-matrix.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
rag-attack-matrix.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
rag-fuzz-multiturn-demo.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
rag-fuzz-multiturn-demo.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
rag-fuzz-multiturn-demo.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
rag-fuzz-multiturn-demo.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
rag-fuzz-payload-matrix-explorer.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
rag-fuzz-payload-matrix-explorer.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
rag-fuzz-payload-matrix-explorer.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
rag-fuzz-payload-matrix-explorer.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
rag-fuzz-playground.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
rag-fuzz-playground.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
rag-fuzz-playground.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
rag-fuzz-playground.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
rag-injection-fuzz-walkthrough.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
rag-injection-fuzz-walkthrough.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
rag-injection-fuzz-walkthrough.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to
recruiter-pack.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
safety-eval-pipeline.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
silent-gateway-quota-rot-and-canary-failover.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
test-suite-production-ledger-pollution-gate.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
tradeoff-calculator.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
viewport-hitbox-margin-card.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
vlm-computer-use-grounding.html:0 — `L3 banner_missing` — document exposes no banner landmark — the page does carry <header>, but not in the context of the body (see A1/A2); assistive technology has no landmark stop to jump to
ztb-flame.html:0 — `L1 main_missing` — document exposes no main landmark; assistive technology has no landmark stop to jump to
ztb-flame.html:0 — `L3 banner_missing` — document exposes no banner landmark; assistive technology has no landmark stop to jump to
ztb-flame.html:0 — `L4 contentinfo_missing` — document exposes no contentinfo landmark; assistive technology has no landmark stop to jump to
ztb-flame.html:0 — `L5 navigation_missing` — document exposes no navigation landmark; assistive technology has no landmark stop to jump to

## Advisories

adversarial-guardrail-rag-eval.html:47 — `A6 sole_unlabelled_landmark` — single banner landmark at line 47 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
adversarial-guardrail-rag-eval.html:62 — `A3 section_unnamed` — <section> at line 62 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
adversarial-guardrail-rag-eval.html:70 — `A6 sole_unlabelled_landmark` — single main landmark at line 70 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
adversarial-guardrail-rag-eval.html:120 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 120 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
adversarial-prompt-multimodal-injection-guardrail-precision-recall.html:44 — `A6 sole_unlabelled_landmark` — single banner landmark at line 44 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
adversarial-prompt-multimodal-injection-guardrail-precision-recall.html:59 — `A6 sole_unlabelled_landmark` — single main landmark at line 59 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
adversarial-prompt-multimodal-injection-guardrail-precision-recall.html:63 — `A3 section_unnamed` — <section> at line 63 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
adversarial-prompt-multimodal-injection-guardrail-precision-recall.html:102 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 102 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
agent-index.html:247 — `A6 sole_unlabelled_landmark` — single navigation landmark at line 247 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
agent-index.html:263 — `A6 sole_unlabelled_landmark` — single main landmark at line 263 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
agent-index.html:264 — `A1 header_nested_not_banner` — <header> at line 264 sits inside an <main> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
agent-index.html:285 — `A3 section_unnamed` — <section> at line 285 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
agent-index.html:496 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 496 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
agent-zombie-trace-walkthrough.html:91 — `A6 sole_unlabelled_landmark` — single banner landmark at line 91 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
agent-zombie-trace-walkthrough.html:112 — `A3 section_unnamed` — <section> at line 112 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
agent-zombie-trace-walkthrough.html:120 — `A3 section_unnamed` — <section> at line 120 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
agent-zombie-trace-walkthrough.html:158 — `A3 section_unnamed` — <section> at line 158 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
agent-zombie-trace-walkthrough.html:180 — `A3 section_unnamed` — <section> at line 180 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
agent-zombie-trace-walkthrough.html:220 — `A3 section_unnamed` — <section> at line 220 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
agent-zombie-trace-waterfall-demo.html:80 — `A6 sole_unlabelled_landmark` — single banner landmark at line 80 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
agent-zombie-trace-waterfall-demo.html:86 — `A6 sole_unlabelled_landmark` — single main landmark at line 86 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
agent-zombie-trace-waterfall-demo.html:87 — `A3 section_unnamed` — <section> at line 87 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
agent-zombie-trace-waterfall-demo.html:87 — `A3 section_unnamed` — <section> at line 87 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
agent-zombie-trace-waterfall-demo.html:87 — `A3 section_unnamed` — <section> at line 87 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
agent-zombie-trace-waterfall-demo.html:89 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 89 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
architecture-map.html:157 — `A6 sole_unlabelled_landmark` — single main landmark at line 157 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
architecture.html:7 — `A1 header_nested_not_banner` — <header> at line 7 sits inside an <main> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
architecture.html:7 — `A6 sole_unlabelled_landmark` — single main landmark at line 7 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
architecture.html:7 — `A6 sole_unlabelled_landmark` — single navigation landmark at line 7 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
architecture.html:10 — `A3 section_unnamed` — <section> at line 10 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
architecture.html:10 — `A3 section_unnamed` — <section> at line 10 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
architecture.html:10 — `A3 section_unnamed` — <section> at line 10 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
architecture.html:10 — `A3 section_unnamed` — <section> at line 10 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
architecture.html:10 — `A3 section_unnamed` — <section> at line 10 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
architecture.html:10 — `A3 section_unnamed` — <section> at line 10 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
architecture.html:10 — `A3 section_unnamed` — <section> at line 10 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
architecture.html:10 — `A3 section_unnamed` — <section> at line 10 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
architecture.html:10 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 10 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
audit-sample-deliverable.html:153 — `A6 sole_unlabelled_landmark` — single main landmark at line 153 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
audit-sample-deliverable.html:154 — `A3 section_unnamed` — <section> at line 154 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
audit-sample-deliverable.html:175 — `A3 section_unnamed` — <section> at line 175 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
audit-sample-deliverable.html:216 — `A3 section_unnamed` — <section> at line 216 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
audit-sample-deliverable.html:254 — `A3 section_unnamed` — <section> at line 254 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
audit-sample-deliverable.html:302 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 302 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
audit-scope-estimator.html:92 — `A6 sole_unlabelled_landmark` — single banner landmark at line 92 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
audit-scope-estimator.html:148 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 148 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
audit-sow.html:164 — `A6 sole_unlabelled_landmark` — single main landmark at line 164 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
audit-sow.html:165 — `A3 section_unnamed` — <section> at line 165 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
audit-sow.html:376 — `A3 section_unnamed` — <section> at line 376 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
audit-sow.html:428 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 428 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
audit-sprint.html:216 — `A6 sole_unlabelled_landmark` — single main landmark at line 216 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
audit-sprint.html:217 — `A1 header_nested_not_banner` — <header> at line 217 sits inside an <main> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
audit-sprint.html:510 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 510 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
audit.html:144 — `A6 sole_unlabelled_landmark` — single navigation landmark at line 144 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
audit.html:157 — `A6 sole_unlabelled_landmark` — single main landmark at line 157 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
audit.html:158 — `A1 header_nested_not_banner` — <header> at line 158 sits inside an <main> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
audit.html:180 — `A3 section_unnamed` — <section> at line 180 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
audit.html:244 — `A3 section_unnamed` — <section> at line 244 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
audit.html:304 — `A3 section_unnamed` — <section> at line 304 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
audit.html:342 — `A3 section_unnamed` — <section> at line 342 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
audit.html:365 — `A3 section_unnamed` — <section> at line 365 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
audit.html:390 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 390 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
case-studies/qwen4-3toad-mtp-cache-agent914.html:61 — `A6 sole_unlabelled_landmark` — single banner landmark at line 61 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
case-studies/qwen4-3toad-mtp-cache-agent914.html:75 — `A6 sole_unlabelled_landmark` — single main landmark at line 75 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
case-studies/qwen4-3toad-mtp-cache-agent914.html:618 — `A3 section_unnamed` — <section> at line 618 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/qwen4-3toad-mtp-cache-agent914.html:622 — `A3 section_unnamed` — <section> at line 622 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/qwen4-3toad-mtp-cache-agent914.html:628 — `A3 section_unnamed` — <section> at line 628 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/qwen4-3toad-mtp-cache-agent914.html:632 — `A3 section_unnamed` — <section> at line 632 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/qwen4-3toad-mtp-cache-agent914.html:646 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 646 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
case-studies/rdna4-moe-speculative-inference-failover.html:74 — `A6 sole_unlabelled_landmark` — single main landmark at line 74 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
case-studies/rdna4-moe-speculative-inference-failover.html:80 — `A1 header_nested_not_banner` — <header> at line 80 sits inside an <main> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
case-studies/rdna4-moe-speculative-inference-failover.html:97 — `A3 section_unnamed` — <section> at line 97 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/rdna4-moe-speculative-inference-failover.html:434 — `A3 section_unnamed` — <section> at line 434 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/rdna4-moe-speculative-inference-failover.html:438 — `A3 section_unnamed` — <section> at line 438 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/rdna4-moe-speculative-inference-failover.html:444 — `A3 section_unnamed` — <section> at line 444 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/rdna4-moe-speculative-inference-failover.html:448 — `A3 section_unnamed` — <section> at line 448 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/rdna4-moe-speculative-inference-failover.html:462 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 462 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:47 — `A6 sole_unlabelled_landmark` — single banner landmark at line 47 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:61 — `A6 sole_unlabelled_landmark` — single main landmark at line 61 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:218 — `A3 section_unnamed` — <section> at line 218 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:222 — `A3 section_unnamed` — <section> at line 222 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:228 — `A3 section_unnamed` — <section> at line 228 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:232 — `A3 section_unnamed` — <section> at line 232 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html:245 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 245 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
case-studies/streaming-voice-vision-taint-a11y-verification.html:95 — `A6 sole_unlabelled_landmark` — single main landmark at line 95 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
case-studies/streaming-voice-vision-taint-a11y-verification.html:101 — `A1 header_nested_not_banner` — <header> at line 101 sits inside an <main> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
case-studies/streaming-voice-vision-taint-a11y-verification.html:119 — `A3 section_unnamed` — <section> at line 119 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/streaming-voice-vision-taint-a11y-verification.html:435 — `A3 section_unnamed` — <section> at line 435 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/streaming-voice-vision-taint-a11y-verification.html:439 — `A3 section_unnamed` — <section> at line 439 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/streaming-voice-vision-taint-a11y-verification.html:445 — `A3 section_unnamed` — <section> at line 445 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/streaming-voice-vision-taint-a11y-verification.html:449 — `A3 section_unnamed` — <section> at line 449 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/streaming-voice-vision-taint-a11y-verification.html:463 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 463 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
case-studies/unified-kv-vulkan-inference-recovery.html:95 — `A6 sole_unlabelled_landmark` — single main landmark at line 95 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
case-studies/unified-kv-vulkan-inference-recovery.html:101 — `A1 header_nested_not_banner` — <header> at line 101 sits inside an <main> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
case-studies/unified-kv-vulkan-inference-recovery.html:118 — `A3 section_unnamed` — <section> at line 118 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/unified-kv-vulkan-inference-recovery.html:383 — `A3 section_unnamed` — <section> at line 383 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/unified-kv-vulkan-inference-recovery.html:387 — `A3 section_unnamed` — <section> at line 387 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/unified-kv-vulkan-inference-recovery.html:393 — `A3 section_unnamed` — <section> at line 393 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/unified-kv-vulkan-inference-recovery.html:397 — `A3 section_unnamed` — <section> at line 397 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/unified-kv-vulkan-inference-recovery.html:411 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 411 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
case-studies/zero-flicker-viseme-motion-graph-avatar.html:96 — `A6 sole_unlabelled_landmark` — single main landmark at line 96 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
case-studies/zero-flicker-viseme-motion-graph-avatar.html:102 — `A1 header_nested_not_banner` — <header> at line 102 sits inside an <main> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
case-studies/zero-flicker-viseme-motion-graph-avatar.html:119 — `A3 section_unnamed` — <section> at line 119 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/zero-flicker-viseme-motion-graph-avatar.html:445 — `A3 section_unnamed` — <section> at line 445 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/zero-flicker-viseme-motion-graph-avatar.html:449 — `A3 section_unnamed` — <section> at line 449 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/zero-flicker-viseme-motion-graph-avatar.html:455 — `A3 section_unnamed` — <section> at line 455 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/zero-flicker-viseme-motion-graph-avatar.html:459 — `A3 section_unnamed` — <section> at line 459 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
case-studies/zero-flicker-viseme-motion-graph-avatar.html:473 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 473 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
citation-entailment-pareto.html:39 — `A6 sole_unlabelled_landmark` — single banner landmark at line 39 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
citation-entailment-pareto.html:54 — `A6 sole_unlabelled_landmark` — single main landmark at line 54 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
citation-entailment-pareto.html:90 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 90 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
coding-rl-verifiable-rewards-eval.html:45 — `A6 sole_unlabelled_landmark` — single banner landmark at line 45 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
coding-rl-verifiable-rewards-eval.html:60 — `A6 sole_unlabelled_landmark` — single main landmark at line 60 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
coding-rl-verifiable-rewards-eval.html:65 — `A3 section_unnamed` — <section> at line 65 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
coding-rl-verifiable-rewards-eval.html:124 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 124 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
coordinate-ruler-perceptual-gate.html:68 — `A6 sole_unlabelled_landmark` — single navigation landmark at line 68 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
coordinate-ruler-perceptual-gate.html:79 — `A6 sole_unlabelled_landmark` — single main landmark at line 79 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
coordinate-ruler-perceptual-gate.html:80 — `A1 header_nested_not_banner` — <header> at line 80 sits inside an <main> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
coordinate-ruler-perceptual-gate.html:107 — `A3 section_unnamed` — <section> at line 107 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
coordinate-ruler-perceptual-gate.html:193 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 193 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
cua-dpr-sticky-explorer.html:69 — `A6 sole_unlabelled_landmark` — single banner landmark at line 69 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
cua-dpr-sticky-explorer.html:107 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 107 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
cua-ruler-bench-walkthrough.html:84 — `A6 sole_unlabelled_landmark` — single banner landmark at line 84 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
cua-ruler-bench-walkthrough.html:106 — `A3 section_unnamed` — <section> at line 106 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
cua-ruler-bench-walkthrough.html:139 — `A3 section_unnamed` — <section> at line 139 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
cua-ruler-bench-walkthrough.html:154 — `A3 section_unnamed` — <section> at line 154 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
cua-ruler-bench-walkthrough.html:174 — `A3 section_unnamed` — <section> at line 174 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
cua-ruler-bench-walkthrough.html:187 — `A3 section_unnamed` — <section> at line 187 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
cua-ruler-bench-walkthrough.html:200 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 200 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
decoy-roster-identity-gate.html:50 — `A6 sole_unlabelled_landmark` — single navigation landmark at line 50 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
decoy-roster-identity-gate.html:61 — `A6 sole_unlabelled_landmark` — single main landmark at line 61 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
decoy-roster-identity-gate.html:62 — `A1 header_nested_not_banner` — <header> at line 62 sits inside an <main> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
decoy-roster-identity-gate.html:77 — `A3 section_unnamed` — <section> at line 77 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
decoy-roster-identity-gate.html:194 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 194 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
dom-action-replay-validator.html:61 — `A6 sole_unlabelled_landmark` — single main landmark at line 61 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
dom-action-replay-validator.html:136 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 136 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-benchmark-reproducibility.html:55 — `A6 sole_unlabelled_landmark` — single navigation landmark at line 55 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-benchmark-reproducibility.html:66 — `A6 sole_unlabelled_landmark` — single main landmark at line 66 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-benchmark-reproducibility.html:67 — `A1 header_nested_not_banner` — <header> at line 67 sits inside an <main> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
eval-benchmark-reproducibility.html:82 — `A3 section_unnamed` — <section> at line 82 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
eval-benchmark-reproducibility.html:89 — `A3 section_unnamed` — <section> at line 89 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
eval-benchmark-reproducibility.html:206 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 206 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-cost-estimator.html:96 — `A6 sole_unlabelled_landmark` — single banner landmark at line 96 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-cost-estimator.html:193 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 193 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-drift-judge-bias-explorer.html:59 — `A6 sole_unlabelled_landmark` — single banner landmark at line 59 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-drift-judge-bias-explorer.html:74 — `A6 sole_unlabelled_landmark` — single main landmark at line 74 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-drift-judge-bias-explorer.html:87 — `A3 section_unnamed` — <section> at line 87 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
eval-drift-judge-bias-explorer.html:104 — `A3 section_unnamed` — <section> at line 104 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
eval-drift-judge-bias-explorer.html:113 — `A3 section_unnamed` — <section> at line 113 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
eval-monitor-studio.html:35 — `A6 sole_unlabelled_landmark` — single banner landmark at line 35 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-monitor-studio.html:51 — `A6 sole_unlabelled_landmark` — single main landmark at line 51 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-monitor-studio.html:118 — `A1 header_nested_not_banner` — <header> at line 118 sits inside an <section> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
eval-monitor-studio.html:157 — `A3 section_unnamed` — <section> at line 157 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
eval-monitor-studio.html:194 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 194 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-pipeline-production.html:55 — `A6 sole_unlabelled_landmark` — single navigation landmark at line 55 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-pipeline-production.html:66 — `A6 sole_unlabelled_landmark` — single main landmark at line 66 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-pipeline-production.html:67 — `A1 header_nested_not_banner` — <header> at line 67 sits inside an <main> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
eval-pipeline-production.html:82 — `A3 section_unnamed` — <section> at line 82 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
eval-pipeline-production.html:89 — `A3 section_unnamed` — <section> at line 89 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
eval-pipeline-production.html:311 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 311 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-reproduction-guide.html:50 — `A6 sole_unlabelled_landmark` — single navigation landmark at line 50 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-reproduction-guide.html:61 — `A6 sole_unlabelled_landmark` — single main landmark at line 61 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-reproduction-guide.html:62 — `A1 header_nested_not_banner` — <header> at line 62 sits inside an <main> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
eval-reproduction-guide.html:78 — `A3 section_unnamed` — <section> at line 78 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
eval-reproduction-guide.html:185 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 185 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-tier-cards.html:127 — `A6 sole_unlabelled_landmark` — single main landmark at line 127 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
eval-tier-cards.html:251 — `A2 footer_nested_not_contentinfo` — <footer> at line 251 sits inside an <main> ancestor, so it exposes a generic role instead of contentinfo — it is a section heading, not a page landmark, and does NOT satisfy the contentinfo requirement
golden-set-construction.html:50 — `A6 sole_unlabelled_landmark` — single navigation landmark at line 50 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
golden-set-construction.html:61 — `A6 sole_unlabelled_landmark` — single main landmark at line 61 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
golden-set-construction.html:62 — `A1 header_nested_not_banner` — <header> at line 62 sits inside an <main> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
golden-set-construction.html:77 — `A3 section_unnamed` — <section> at line 77 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
golden-set-construction.html:190 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 190 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
grounding-pareto-frontier.html:64 — `A6 sole_unlabelled_landmark` — single navigation landmark at line 64 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
grounding-pareto-frontier.html:65 — `A6 sole_unlabelled_landmark` — single main landmark at line 65 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
h3-clip-showcase.html:22 — `A6 sole_unlabelled_landmark` — single main landmark at line 22 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
h3-clip-showcase.html:23 — `A1 header_nested_not_banner` — <header> at line 23 sits inside an <main> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
h3-clip-showcase.html:61 — `A5 landmark_empty` — region landmark at line 61 renders no text and no reachable content — it appears in the landmarks list as an empty stop
h3-clip-showcase.html:82 — `A2 footer_nested_not_contentinfo` — <footer> at line 82 sits inside an <main> ancestor, so it exposes a generic role instead of contentinfo — it is a section heading, not a page landmark, and does NOT satisfy the contentinfo requirement
h3-social-gallery.html:86 — `A6 sole_unlabelled_landmark` — single main landmark at line 86 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
h3-social-gallery.html:87 — `A1 header_nested_not_banner` — <header> at line 87 sits inside an <main> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
h3-social-gallery.html:120 — `A2 footer_nested_not_contentinfo` — <footer> at line 120 sits inside an <main> ancestor, so it exposes a generic role instead of contentinfo — it is a section heading, not a page landmark, and does NOT satisfy the contentinfo requirement
h3-video-eval-walkthrough.html:83 — `A6 sole_unlabelled_landmark` — single banner landmark at line 83 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
h3-video-eval-walkthrough.html:105 — `A3 section_unnamed` — <section> at line 105 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
h3-video-eval-walkthrough.html:138 — `A3 section_unnamed` — <section> at line 138 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
h3-video-eval-walkthrough.html:172 — `A3 section_unnamed` — <section> at line 172 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
h3-video-eval-walkthrough.html:198 — `A3 section_unnamed` — <section> at line 198 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
h3-video-eval-walkthrough.html:214 — `A3 section_unnamed` — <section> at line 214 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
h3-video-eval-walkthrough.html:237 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 237 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
index.html:64 — `A6 sole_unlabelled_landmark` — single banner landmark at line 64 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
index.html:103 — `A6 sole_unlabelled_landmark` — single main landmark at line 103 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
index.html:105 — `A3 section_unnamed` — <section> at line 105 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
index.html:406 — `A3 section_unnamed` — <section> at line 406 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
index.html:926 — `A3 section_unnamed` — <section> at line 926 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
index.html:1053 — `A3 section_unnamed` — <section> at line 1053 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
index.html:1135 — `A3 section_unnamed` — <section> at line 1135 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
index.html:1381 — `A3 section_unnamed` — <section> at line 1381 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
index.html:1399 — `A3 section_unnamed` — <section> at line 1399 has no aria-label / aria-labelledby, so it is not a region landmark (APG: section implies region only when it has an accessible name) and landmark navigation steps over it
index.html:1438 — `A6 sole_unlabelled_landmark` — single contentinfo landmark at line 1438 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)
interview-mode.html:7 — `A1 header_nested_not_banner` — <header> at line 7 sits inside an <main> ancestor, so it exposes a generic role instead of banner — it is a section heading, not a page landmark, and does NOT satisfy the banner requirement
interview-mode.html:7 — `A6 sole_unlabelled_landmark` — single main landmark at line 7 is unlabelled — APG: a landmark used once on a page may go without a label, so this is census and deliberately not a finding (the tag-counting predecessor W361 fails exactly this page)

… 212 further advisory row(s) truncated.

## Pages

| page | landmarks | main | banner | contentinfo | nav | named | findings |
|---|---|---|---|---|---|---|---|
| `adversarial-guardrail-rag-eval.html` | 9 | 1 | 1 | 1 | 2 | 6 | 0 |
| `adversarial-prompt-multimodal-injection-guardrail-precision-recall.html` | 8 | 1 | 1 | 1 | 2 | 5 | 0 |
| `agent-index.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `agent-zombie-trace-walkthrough.html` | 2 | 0 | 1 | 0 | 0 | 1 | 3 |
| `agent-zombie-trace-waterfall-demo.html` | 4 | 1 | 1 | 1 | 1 | 1 | 0 |
| `architecture-map.html` | 3 | 1 | 0 | 0 | 0 | 2 | 3 |
| `architecture.html` | 7 | 1 | 0 | 1 | 1 | 4 | 1 |
| `audit-sample-deliverable.html` | 4 | 1 | 0 | 1 | 1 | 2 | 1 |
| `audit-scope-estimator.html` | 4 | 0 | 1 | 1 | 0 | 2 | 2 |
| `audit-sow.html` | 5 | 1 | 0 | 1 | 1 | 3 | 1 |
| `audit-sprint.html` | 13 | 1 | 0 | 1 | 2 | 10 | 2 |
| `audit.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `case-studies/qwen4-3toad-mtp-cache-agent914.html` | 9 | 1 | 1 | 1 | 3 | 6 | 0 |
| `case-studies/rdna4-moe-speculative-inference-failover.html` | 10 | 1 | 0 | 1 | 3 | 8 | 1 |
| `case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html` | 9 | 1 | 1 | 1 | 3 | 6 | 0 |
| `case-studies/streaming-voice-vision-taint-a11y-verification.html` | 10 | 1 | 0 | 1 | 3 | 8 | 1 |
| `case-studies/unified-kv-vulkan-inference-recovery.html` | 9 | 1 | 0 | 1 | 3 | 7 | 1 |
| `case-studies/zero-flicker-viseme-motion-graph-avatar.html` | 10 | 1 | 0 | 1 | 3 | 8 | 1 |
| `citation-entailment-pareto.html` | 8 | 1 | 1 | 1 | 2 | 5 | 0 |
| `coding-rl-verifiable-rewards-eval.html` | 9 | 1 | 1 | 1 | 2 | 6 | 0 |
| `coordinate-ruler-perceptual-gate.html` | 4 | 1 | 0 | 1 | 1 | 1 | 1 |
| `cua-dpr-sticky-explorer.html` | 5 | 0 | 1 | 1 | 0 | 3 | 2 |
| `cua-ruler-bench-walkthrough.html` | 3 | 0 | 1 | 1 | 0 | 1 | 2 |
| `decoy-roster-identity-gate.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `dom-action-replay-validator.html` | 3 | 1 | 0 | 1 | 1 | 1 | 1 |
| `eval-benchmark-reproducibility.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `eval-cost-estimator.html` | 5 | 0 | 1 | 1 | 0 | 3 | 2 |
| `eval-drift-judge-bias-explorer.html` | 3 | 1 | 1 | 0 | 1 | 1 | 1 |
| `eval-monitor-studio.html` | 12 | 1 | 1 | 1 | 3 | 9 | 0 |
| `eval-pipeline-production.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `eval-reproduction-guide.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `eval-tier-cards.html` | 5 | 1 | 0 | 0 | 1 | 4 | 2 |
| `golden-set-construction.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `grounding-pareto-frontier.html` | 2 | 1 | 0 | 0 | 1 | 0 | 2 |
| `h3-clip-showcase.html` | 4 | 1 | 0 | 0 | 0 | 3 | 3 |
| `h3-seam-lipsync-explorer.html` | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| `h3-social-gallery.html` | 1 | 1 | 0 | 0 | 0 | 0 | 3 |
| `h3-video-eval-walkthrough.html` | 3 | 0 | 1 | 1 | 0 | 1 | 2 |
| `index.html` | 13 | 1 | 1 | 1 | 2 | 9 | 1 |
| `interview-mode.html` | 5 | 1 | 0 | 1 | 1 | 1 | 1 |
| `jepa-collapse-curve-demo.html` | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| `jepa-occlusion-probe-walkthrough.html` | 2 | 0 | 1 | 0 | 0 | 1 | 3 |
| `jepa-vs-llm-eval-translation-matrix.html` | 4 | 1 | 1 | 0 | 1 | 2 | 1 |
| `jepa-world-model-latent-prediction-eval.html` | 8 | 1 | 1 | 1 | 2 | 5 | 0 |
| `judge-drift-check-walkthrough.html` | 2 | 0 | 1 | 0 | 0 | 1 | 3 |
| `judge-drift-kappa-demo.html` | 5 | 1 | 0 | 0 | 2 | 4 | 2 |
| `judge-drift-rubric-tiebreak-explorer.html` | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| `judge-inter-run-consistency.html` | 4 | 1 | 0 | 1 | 1 | 1 | 1 |
| `judge-prompt-variant-comparison.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `judge-prompt-variant-matrix.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `kv-slo-cliff-explorer.html` | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| `kv-slo-envelope-demo.html` | 3 | 1 | 0 | 0 | 1 | 2 | 2 |
| `kv-slo-simulator.html` | 3 | 1 | 0 | 0 | 1 | 2 | 2 |
| `live-3toad-moe-kv-slo.html` | 7 | 1 | 1 | 1 | 2 | 4 | 0 |
| `lora-eval-on-domain-corpus.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `mcp-firewall-scan-walkthrough.html` | 2 | 0 | 1 | 0 | 0 | 1 | 3 |
| `memory-split-brain-and-fact-drift-gate.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `meta-mcp-tool-discovery-firewall.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `multi-agent-falsification-gates.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `multi-provider-quota-routing.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `multimodal-judge-comparison.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `multimodal-reference-purity-and-node-parity-gate.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `multimodal-temporal-qa-calibration.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `oss-tools-hub.html` | 16 | 0 | 0 | 0 | 0 | 16 | 5 |
| `oss-tools/rag-injection-fuzz/rag-attack-matrix.html` | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| `oss-tools/status.html` | 1 | 0 | 0 | 1 | 0 | 0 | 3 |
| `otel-genai-trace-silent-zombie.html` | 8 | 1 | 1 | 1 | 2 | 5 | 0 |
| `page.html` | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| `pass-at-k-confidence-bands.html` | 10 | 1 | 1 | 1 | 2 | 7 | 0 |
| `phd-grant-eval-crosswalk.html` | 2 | 1 | 0 | 0 | 1 | 1 | 2 |
| `playground.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `print-checklist.html` | 1 | 1 | 0 | 0 | 0 | 0 | 3 |
| `proof-matrix.html` | 9 | 1 | 0 | 1 | 1 | 6 | 1 |
| `publication-impact-timeline.html` | 2 | 1 | 0 | 0 | 1 | 1 | 2 |
| `rag-attack-matrix.html` | 2 | 0 | 0 | 0 | 0 | 2 | 4 |
| `rag-fuzz-multiturn-demo.html` | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| `rag-fuzz-payload-matrix-explorer.html` | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| `rag-fuzz-playground.html` | 5 | 0 | 0 | 0 | 0 | 5 | 4 |
| `rag-injection-fuzz-walkthrough.html` | 2 | 0 | 1 | 0 | 0 | 1 | 3 |
| `recruiter-pack.html` | 10 | 1 | 0 | 1 | 1 | 8 | 1 |
| `safety-eval-pipeline.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `silent-gateway-quota-rot-and-canary-failover.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `test-suite-production-ledger-pollution-gate.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `test-time-compute-memory-eval.html` | 8 | 1 | 1 | 1 | 2 | 5 | 0 |
| `test-time-compute-verifier-eval.html` | 8 | 1 | 1 | 1 | 2 | 5 | 0 |
| `tradeoff-calculator.html` | 3 | 1 | 1 | 0 | 1 | 1 | 1 |
| `viewport-hitbox-margin-card.html` | 3 | 1 | 0 | 1 | 1 | 1 | 1 |
| `vlm-computer-use-grounding.html` | 3 | 1 | 0 | 1 | 1 | 0 | 1 |
| `ztb-flame.html` | 2 | 0 | 0 | 0 | 0 | 2 | 4 |
