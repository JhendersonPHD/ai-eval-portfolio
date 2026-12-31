# Portfolio asset budget & manifest-alt linter (W253)

```
assets=85 bytes=3904391 budget=150 KiB | manifests=2 | findings=33 advisories=55
```

## Findings (rc 2)
- **D1_oversized_asset** `site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.jpg` — 203831 bytes > budget 150 KiB
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'hero-project-overview-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'cs16-cua-grounding-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'eval-benchmark-reproducibility-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'eval-pipeline-production-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'lora-eval-on-domain-corpus-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'test-time-compute-memory-eval-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'test-time-compute-verifier-eval-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'unified-kv-vulkan-inference-recovery-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'rdna4-moe-speculative-inference-failover-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'zero-flicker-viseme-motion-graph-avatar-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'streaming-voice-vision-taint-a11y-verification-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'qwen4-3toad-mtp-cache-agent914-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'realtime-multimodal-agent-chat-and-fleet-orchestration-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'jepa-world-model-latent-prediction-eval-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'adversarial-guardrail-rag-eval-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'coding-rl-verifiable-rewards-eval-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'eval-monitor-studio-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'safety-eval-pipeline-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'meta-mcp-tool-discovery-firewall-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'multi-agent-falsification-gates-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'otel-genai-trace-silent-zombie-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'mcp-firewall-scan-h3-hook-12s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/videos/manifest.json` — entry 'jepa-vs-llm-eval-translation-matrix-30s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/hooks/hooks.json` — entry 'agent-zombie-trace-hook-12s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/hooks/hooks.json` — entry 'cua-ruler-bench-hook-12s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/hooks/hooks.json` — entry 'h3-video-eval-hook-12s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/hooks/hooks.json` — entry 'jepa-occlusion-probe-hook-12s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/hooks/hooks.json` — entry 'judge-drift-check-hook-12s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/hooks/hooks.json` — entry 'kv-slo-bench-hook-12s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/hooks/hooks.json` — entry 'mcp-firewall-scan-hook-12s' ships poster/image asset with no non-empty alt/alt_text
- **D4_alt_missing** `site/media/hooks/hooks.json` — entry 'rag-injection-fuzz-hook-12s' ships poster/image asset with no non-empty alt/alt_text

## Advisories
- A3_alt_census `site/media/videos/manifest.json` — 0/24 entries carry alt text
- A3_alt_census `site/media/hooks/hooks.json` — 0/8 entries carry alt text
- A2_orphan_asset `site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.jpg` — no manifest entry references this file
- A2_orphan_asset `site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.webp` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/adversarial-guardrail-rag-eval/guardrail_rag_summary.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/citation-entailment-pareto/citation_pareto_chart.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/citation-entailment-pareto/citation_pareto_chart.svg` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.svg` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.svg` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/guardrail-injection-precision-recall/roc_pr_chart.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/guardrail-injection-precision-recall/roc_pr_chart.svg` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.svg` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/jepa-real-weights-eval/jepa_occlusion_rankme_anisotropy.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/jepa-real-weights-eval/jepa_occlusion_rankme_anisotropy.svg` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/jepa-world-model-eval/chart_jepa_vs_recon.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/jepa-world-model-eval/chart_jepa_vs_recon.svg` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/jepa-world-model-eval/chart_occlusion_and_flops.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/moe-kv-slo-eval/charts/chart_concurrency_curve.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/moe-kv-slo-eval/charts/chart_concurrency_curve.svg` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/moe-kv-slo-eval/charts/chart_latency_percentiles.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/moe-kv-slo-eval/charts/chart_long_context_scaling.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/moe-kv-slo-eval/charts/chart_mtp_acceptance.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/moe-kv-slo-eval/charts/chart_mtp_acceptance.svg` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/otel-genai-trace-eval/charts/chart_query_latency.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/otel-genai-trace-eval/charts/chart_span_correlation.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/otel-genai-trace-eval/charts/chart_stall_detector.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/otel-genai-trace-eval/charts/chart_stall_detector.svg` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/pass-at-k-confidence/pass_at_k_confidence.svg` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/test-time-compute-eval/chart_ttc_scaling.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/test-time-compute-eval/chart_verifier_economics.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool_recovery.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool_recovery.svg` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/test-time-compute-memory-eval/charts/ttc_domain_breakdown.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.png` — no manifest entry references this file
- A2_orphan_asset `site/media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.svg` — no manifest entry references this file
- A2_orphan_asset `site/media/cs14-latency.svg` — no manifest entry references this file
- A2_orphan_asset `site/media/hooks/h3-promo-w351-preview-12s.webp` — no manifest entry references this file
- A2_orphan_asset `site/media/reel-poster.webp` — no manifest entry references this file
- A2_orphan_asset `site/media/social/agent_zombie_trace_looping_corridor_hook.webp` — no manifest entry references this file
- A2_orphan_asset `site/media/social/cua_ruler_coord_grounding_hook.webp` — no manifest entry references this file
- A2_orphan_asset `site/media/social/h3_promo_w351.webp` — no manifest entry references this file
- A2_orphan_asset `site/media/social/h3ve_lipsync_seam_flicker_hud.webp` — no manifest entry references this file
- A2_orphan_asset `site/media/social/hallucination_claim_red_highlight_hook.webp` — no manifest entry references this file
- A2_orphan_asset `site/media/social/jepa_occlusion_probe_fog_curtain_trajectory_hook.webp` — no manifest entry references this file
- A2_orphan_asset `site/media/social/jepa_occlusion_probe_fog_curtain_trajectory_hook_captions.webp` — no manifest entry references this file
- A2_orphan_asset `site/media/social/judge_drift_scale_swap_hook.webp` — no manifest entry references this file
- A2_orphan_asset `site/media/social/judge_drift_scale_swap_hook_captions.webp` — no manifest entry references this file
- A2_orphan_asset `site/media/social/kv_slo_latency_cliff_hook.webp` — no manifest entry references this file
- A2_orphan_asset `site/media/social/mcp_firewall_scan_hook.webp` — no manifest entry references this file
- A2_orphan_asset `site/media/social/rag_injection_fuzz_amber_chunk_hook.webp` — no manifest entry references this file
- A2_orphan_asset `site/media/social/rag_injection_fuzz_amber_chunk_hook_captions.webp` — no manifest entry references this file

## Header inventory

|asset|fmt|bytes|dims|viewBox|
|---|---|---|---|---|
|site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.jpg|jpeg|203831|1920x1080|—|
|site/media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.webp|webp|72326|1920x1080|—|
|site/media/charts/adversarial-guardrail-rag-eval/guardrail_rag_summary.png|png|67404|1952x1312|—|
|site/media/charts/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg|svg|59409|878x590|y|
|site/media/charts/citation-entailment-pareto/citation_pareto_chart.png|png|44242|1856x768|—|
|site/media/charts/citation-entailment-pareto/citation_pareto_chart.svg|svg|44366|835x345|y|
|site/media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.png|png|68479|1899x834|—|
|site/media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.svg|svg|151920|975x428|y|
|site/media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.png|png|32443|1820x728|—|
|site/media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.svg|svg|51893|936x374|y|
|site/media/charts/guardrail-injection-precision-recall/roc_pr_chart.png|png|40727|1760x736|—|
|site/media/charts/guardrail-injection-precision-recall/roc_pr_chart.svg|svg|39768|792x331|y|
|site/media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.png|png|67411|2239x1233|—|
|site/media/charts/jepa-real-weights-eval/jepa_clutter_temporal_comparison.svg|svg|120375|1074x591|y|
|site/media/charts/jepa-real-weights-eval/jepa_occlusion_rankme_anisotropy.png|png|94242|2239x1233|—|
|site/media/charts/jepa-real-weights-eval/jepa_occlusion_rankme_anisotropy.svg|svg|105626|1074x592|y|
|site/media/charts/jepa-world-model-eval/chart_jepa_vs_recon.png|png|130663|2160x1476|—|
|site/media/charts/jepa-world-model-eval/chart_jepa_vs_recon.svg|svg|85024|864x590|y|
|site/media/charts/jepa-world-model-eval/chart_occlusion_and_flops.png|png|61305|2016x756|—|
|site/media/charts/moe-kv-slo-eval/charts/chart_concurrency_curve.png|png|38497|1440x900|—|
|site/media/charts/moe-kv-slo-eval/charts/chart_concurrency_curve.svg|svg|23983|576x360|y|
|site/media/charts/moe-kv-slo-eval/charts/chart_latency_percentiles.png|png|36916|2700x828|—|
|site/media/charts/moe-kv-slo-eval/charts/chart_long_context_scaling.png|png|36195|1440x900|—|
|site/media/charts/moe-kv-slo-eval/charts/chart_mtp_acceptance.png|png|23834|1620x900|—|
|site/media/charts/moe-kv-slo-eval/charts/chart_mtp_acceptance.svg|svg|17063|648x360|y|
|site/media/charts/otel-genai-trace-eval/charts/chart_query_latency.png|png|20485|1296x756|—|
|site/media/charts/otel-genai-trace-eval/charts/chart_span_correlation.png|png|20467|1296x756|—|
|site/media/charts/otel-genai-trace-eval/charts/chart_stall_detector.png|png|18824|1296x756|—|
|site/media/charts/otel-genai-trace-eval/charts/chart_stall_detector.svg|svg|19888|518x302|y|
|site/media/charts/pass-at-k-confidence/pass_at_k_confidence.svg|svg|19086|900x560|y|
|site/media/charts/test-time-compute-eval/chart_ttc_scaling.png|png|106953|2232x1512|—|
|site/media/charts/test-time-compute-eval/chart_verifier_economics.png|png|48350|2088x828|—|
|site/media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool_recovery.png|png|69703|2095x857|—|
|site/media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool_recovery.svg|svg|37725|943x386|y|
|site/media/charts/test-time-compute-memory-eval/charts/ttc_domain_breakdown.png|png|46489|2147x808|—|
|site/media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.png|png|69604|2095x857|—|
|site/media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.svg|svg|36216|943x386|y|
|site/media/cs14-latency.svg|svg|965|640x320|y|
|site/media/hooks/agent-zombie-trace-hook-12s.webp|webp|31300|1280x720|—|
|site/media/hooks/cua-ruler-bench-hook-12s.webp|webp|36568|1280x720|—|
|site/media/hooks/h3-promo-w351-preview-12s.webp|webp|28962|1280x720|—|
|site/media/hooks/h3-video-eval-hook-12s.webp|webp|46720|1280x720|—|
|site/media/hooks/jepa-occlusion-probe-hook-12s.webp|webp|38764|1280x720|—|
|site/media/hooks/judge-drift-check-hook-12s.webp|webp|43102|1280x720|—|
|site/media/hooks/kv-slo-bench-hook-12s.webp|webp|29246|1280x720|—|
|site/media/hooks/mcp-firewall-scan-hook-12s.webp|webp|26144|1280x720|—|
|site/media/hooks/rag-injection-fuzz-hook-12s.webp|webp|44588|1280x720|—|
|site/media/reel-poster.webp|webp|32734|1280x720|—|
|site/media/social/agent_zombie_trace_looping_corridor_hook.webp|webp|10624|1280x704|—|
|site/media/social/cua_ruler_coord_grounding_hook.webp|webp|26954|1280x704|—|
|site/media/social/h3_promo_w351.webp|webp|24488|1280x704|—|
|site/media/social/h3ve_lipsync_seam_flicker_hud.webp|webp|46196|1280x704|—|
|site/media/social/hallucination_claim_red_highlight_hook.webp|webp|32524|1280x704|—|
|site/media/social/jepa_occlusion_probe_fog_curtain_trajectory_hook.webp|webp|28582|1280x704|—|
|site/media/social/jepa_occlusion_probe_fog_curtain_trajectory_hook_captions.webp|webp|33790|1280x704|—|
|site/media/social/judge_drift_scale_swap_hook.webp|webp|40830|1280x704|—|
|site/media/social/judge_drift_scale_swap_hook_captions.webp|webp|45868|1280x704|—|
|site/media/social/kv_slo_latency_cliff_hook.webp|webp|6810|1280x704|—|
|site/media/social/mcp_firewall_scan_hook.webp|webp|59000|1280x704|—|
|site/media/social/rag_injection_fuzz_amber_chunk_hook.webp|webp|20936|1280x704|—|
|site/media/social/rag_injection_fuzz_amber_chunk_hook_captions.webp|webp|26236|1280x704|—|
|site/media/videos/adversarial-guardrail-rag-eval-30s.webp|webp|43446|1280x720|—|
|site/media/videos/adversarial-prompt-multimodal-injection-guardrail-precision-recall-30s.webp|webp|37066|1280x720|—|
|site/media/videos/coding-rl-verifiable-rewards-eval-30s.webp|webp|43970|1280x720|—|
|site/media/videos/cs16-cua-grounding-30s.webp|webp|35202|1280x720|—|
|site/media/videos/eval-benchmark-reproducibility-30s.webp|webp|33570|1280x720|—|
|site/media/videos/eval-monitor-studio-30s.webp|webp|41812|1280x720|—|
|site/media/videos/eval-pipeline-production-30s.webp|webp|34954|1280x720|—|
|site/media/videos/hero-project-overview-30s.webp|webp|31400|1280x720|—|
|site/media/videos/jepa-vs-llm-eval-translation-matrix-30s.webp|webp|43692|1280x720|—|
|site/media/videos/jepa-world-model-latent-prediction-eval-30s.webp|webp|36748|1280x720|—|
|site/media/videos/lora-eval-on-domain-corpus-30s.webp|webp|33306|1280x720|—|
|site/media/videos/mcp-firewall-scan-h3-hook-12s.webp|webp|37040|832x480|—|
|site/media/videos/meta-mcp-tool-discovery-firewall-30s.webp|webp|51420|1280x720|—|
|site/media/videos/multi-agent-falsification-gates-30s.webp|webp|51672|1280x720|—|
|site/media/videos/otel-genai-trace-silent-zombie-30s.webp|webp|46886|1280x720|—|
|site/media/videos/qwen4-3toad-mtp-cache-agent914-30s.webp|webp|38156|1280x720|—|
|site/media/videos/rdna4-moe-speculative-inference-failover-30s.webp|webp|35140|1280x720|—|
|site/media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.webp|webp|37298|1280x720|—|
|site/media/videos/safety-eval-pipeline-30s.webp|webp|43180|1280x720|—|
|site/media/videos/streaming-voice-vision-taint-a11y-verification-30s.webp|webp|31226|1280x720|—|
|site/media/videos/test-time-compute-memory-eval-30s.webp|webp|32592|1280x720|—|
|site/media/videos/test-time-compute-verifier-eval-30s.webp|webp|32902|1280x720|—|
|site/media/videos/unified-kv-vulkan-inference-recovery-30s.webp|webp|32920|1280x720|—|
|site/media/videos/zero-flicker-viseme-motion-graph-avatar-30s.webp|webp|25130|1280x720|—|

Read-only stdlib header probes (PNG IHDR / GIF LSD / JPEG SOF marker walk / WebP VP8|VP8L|VP8X / SVG viewBox) cross-checked against declared poster_bytes and alt fields in the video + hooks manifests.
