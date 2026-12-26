# W202 — ARIA landmark label uniqueness audit

Schema `l3-portfolio/landmark-roles-unique/v1` · root `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site` · rc **0**

**141** HTML files · **873** landmarks · **678** judged (0 template/noscript exempt, 195 generic unnamed section/form) · **134** pages with landmarks · **40** pages with a repeated role · **213** named regions · **0** search landmarks · **1** exact-byte pairs (W268 L7 shadow) · **0** nav spoken pairs (W145 U1 shadow) · **0** SFW-refused pages

## Laws

|law|class|meaning|count|
|---|---|---|---|
|E1|error|same-role labels differ in bytes but speak identically (non-nav; nav -> W145 U1, exact -> W268 L7)|0|
|A1|advisory|label only restates the role (AT announces the role anyway)|0|
|A2|advisory|aria-labelledby references a missing id (computed name degrades)|0|

## Top 25 pages by findings or repeated roles

|page|E1|A1|A2|landmarks|repeated roles|
|---|---|---|---|---|---|
|adversarial-guardrail-rag-eval.html|0|0|0|9|navigationx2, regionx4|
|adversarial-prompt-multimodal-injection-guardrail-precision-recall.html|0|0|0|8|navigationx2, regionx3|
|agent-zombie-trace-waterfall-demo.html|0|0|0|7|navigationx3|
|architecture-map.html|0|0|0|4|regionx3|
|architecture.html|0|0|0|7|regionx4|
|audit-scope-estimator.html|0|0|0|7|regionx3|
|audit-sow.html|0|0|0|5|regionx2|
|audit-sprint.html|0|0|0|12|navigationx2, regionx8|
|audit.html|0|0|0|4|navigationx2|
|case-studies/qwen4-3toad-mtp-cache-agent914.html|0|0|0|10|navigationx3, regionx4|
|case-studies/rdna4-moe-speculative-inference-failover.html|0|0|0|11|navigationx3, regionx6|
|case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html|0|0|0|10|navigationx3, regionx4|
|case-studies/streaming-voice-vision-taint-a11y-verification.html|0|0|0|11|navigationx3, regionx6|
|case-studies/unified-kv-vulkan-inference-recovery.html|0|0|0|10|navigationx3, regionx5|
|case-studies/zero-flicker-viseme-motion-graph-avatar.html|0|0|0|11|navigationx3, regionx6|
|citation-entailment-pareto.html|0|0|0|8|navigationx2, regionx3|
|client-kit.html|0|0|0|8|navigationx2, regionx3|
|coding-rl-verifiable-rewards-eval.html|0|0|0|9|navigationx2, regionx4|
|cua-dpr-sticky-explorer.html|0|0|0|5|regionx3|
|eval-cost-estimator.html|0|0|0|5|regionx3|
|eval-monitor-studio.html|0|0|0|11|navigationx3, regionx5|
|eval-tier-cards.html|0|0|0|5|regionx3|
|h3-clip-showcase.html|0|0|0|4|regionx3|
|index.html|0|0|0|15|navigationx4, regionx8|
|jepa-world-model-latent-prediction-eval.html|0|0|0|8|navigationx2, regionx3|

## Findings

None under the current scope rules.

Sources: WAI-ARIA APG landmark-regions (unique label per repeated role instance), axe-core landmark-unique (uniqueness is per role+name pair), MDN <search> and role=region, IBM equal-access aria_search_label_unique, HTML-AAM naming/scoping (all live-checked 2026-12-26). Ownership: exact-byte dupes = W268 L7, nav spoken = W145 U1 — both censused here, never re-judged.
