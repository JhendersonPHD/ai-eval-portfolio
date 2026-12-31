# Rendered-vs-intrinsic image ratio drift (img_render_ratio_drift_cli.py v1.0.0)

Schema `l3-portfolio/img-render-ratio-drift/v1`. Records **110** over **16** pages / **85** unique srcs; **24** measured with drift above tol, 0 undecoded (D5), 0 impossible (D6), 11 hidden, 0 with no `object-fit`, 110 with an attribute hint pair.

|fit|count|
|---|---|
|contain|12|
|cover|65|
|fill|33|

Drift percent of measured images: p50 2.22 · p90 26.328 · max 28.045.

## Findings (9)

- **D3 letterbox_gap** `index.html` — `chart_concurrency_curve.svg`: contain into 362.0x201.2 leaves 11.09% of one axis as empty bars for a 768x480 asset (drift 12.47%)
- **D3 letterbox_gap** `index.html` — `chart_jepa_vs_recon.svg`: contain into 362.0x201.2 leaves 18.66% of one axis as empty bars for a 1152x787 asset (drift 22.94%)
- **D3 letterbox_gap** `index.html` — `citation_pareto_chart.svg`: contain into 362.0x201.2 leaves 25.53% of one axis as empty bars for a 1114x461 asset (drift 25.53%)
- **D3 letterbox_gap** `index.html` — `context_rot_and_tool_recovery.svg`: contain into 362.0x201.2 leaves 26.33% of one axis as empty bars for a 1258x515 asset (drift 26.33%)
- **D3 letterbox_gap** `index.html` — `guardrail_rag_summary.svg`: contain into 362.0x201.2 leaves 17.32% of one axis as empty bars for a 1171x787 asset (drift 20.95%)
- **D3 letterbox_gap** `index.html` — `mutation_kill_map_heatmap.svg`: contain into 362.0x201.2 leaves 20.88% of one axis as empty bars for a 1301x572 asset (drift 20.88%)
- **D3 letterbox_gap** `index.html` — `reward_hacking_vs_verifier_tier.svg`: contain into 362.0x201.2 leaves 28.04% of one axis as empty bars for a 1248x499 asset (drift 28.04%)
- **D3 letterbox_gap** `index.html` — `roc_pr_chart.svg`: contain into 362.0x201.2 leaves 24.68% of one axis as empty bars for a 1056x442 asset (drift 24.68%)
- **D3 letterbox_gap** `index.html` — `ttc_pareto_frontier.svg`: contain into 362.0x201.2 leaves 26.33% of one axis as empty bars for a 1258x515 asset (drift 26.33%)

## Advisories (40)

- **A1 drift_within_fit** `index.html` — `chart_stall_detector.svg`: contain into 362.0x201.2 leaves 4.72% of one axis as empty bars for a 691x403 asset (drift 4.95%)
- **A1 drift_within_fit** `index.html` — `jepa_clutter_temporal_comparison.svg`: contain into 362.0x201.2 leaves 0.92% of one axis as empty bars for a 1433x789 asset (drift 0.92%)
- **A1 drift_within_fit** `videos.html` — `agent_zombie_trace_looping_corridor_hook.webp`: cover into 387.3x217.9 discards 2.22% of one axis of a 1280x704 asset (drift 2.22%)
- **A1 drift_within_fit** `videos.html` — `cua_ruler_coord_grounding_hook.webp`: cover into 387.3x217.9 discards 2.22% of one axis of a 1280x704 asset (drift 2.22%)
- **A1 drift_within_fit** `videos.html` — `h3_promo_w351.webp`: cover into 387.3x217.9 discards 2.22% of one axis of a 1280x704 asset (drift 2.22%)
- **A1 drift_within_fit** `videos.html` — `h3ve_lipsync_seam_flicker_hud.webp`: cover into 387.3x217.9 discards 2.22% of one axis of a 1280x704 asset (drift 2.22%)
- **A1 drift_within_fit** `videos.html` — `hallucination_claim_red_highlight_hook.webp`: cover into 387.3x217.9 discards 2.22% of one axis of a 1280x704 asset (drift 2.22%)
- **A1 drift_within_fit** `videos.html` — `jepa_occlusion_probe_fog_curtain_trajectory_hook.webp`: cover into 387.3x217.9 discards 2.22% of one axis of a 1280x704 asset (drift 2.22%)
- **A1 drift_within_fit** `videos.html` — `jepa_occlusion_probe_fog_curtain_trajectory_hook_captions.webp`: cover into 387.3x217.9 discards 2.22% of one axis of a 1280x704 asset (drift 2.22%)
- **A1 drift_within_fit** `videos.html` — `judge_drift_scale_swap_hook_captions.webp`: cover into 387.3x217.9 discards 2.22% of one axis of a 1280x704 asset (drift 2.22%)
- **A1 drift_within_fit** `videos.html` — `kv_slo_latency_cliff_hook.webp`: cover into 387.3x217.9 discards 2.22% of one axis of a 1280x704 asset (drift 2.22%)
- **A1 drift_within_fit** `videos.html` — `mcp-firewall-scan-h3-hook-12s.webp`: cover into 387.3x217.9 discards 2.51% of one axis of a 832x480 asset (drift 2.57%)
- **A1 drift_within_fit** `videos.html` — `mcp_firewall_scan_hook.webp`: cover into 387.3x217.9 discards 2.22% of one axis of a 1280x704 asset (drift 2.22%)
- **A1 drift_within_fit** `videos.html` — `rag_injection_fuzz_amber_chunk_hook.webp`: cover into 387.3x217.9 discards 2.22% of one axis of a 1280x704 asset (drift 2.22%)
- **A1 drift_within_fit** `videos.html` — `rag_injection_fuzz_amber_chunk_hook_captions.webp`: cover into 387.3x217.9 discards 2.22% of one axis of a 1280x704 asset (drift 2.22%)
- **A2 hint_reservation_drift** `index.html` — `chart_concurrency_curve.svg`: width/height attrs 760x440 reserve ratio 1.7273 but the element renders 362.0x201.2 (1.7996): drift 4.19% defeats the CLS reservation
- **A2 hint_reservation_drift** `index.html` — `chart_jepa_vs_recon.svg`: width/height attrs 760x440 reserve ratio 1.7273 but the element renders 362.0x201.2 (1.7996): drift 4.19% defeats the CLS reservation
- **A2 hint_reservation_drift** `index.html` — `chart_mtp_acceptance.svg`: width/height attrs 760x440 reserve ratio 1.7273 but the element renders 362.0x201.2 (1.7996): drift 4.19% defeats the CLS reservation
- **A2 hint_reservation_drift** `index.html` — `chart_stall_detector.svg`: width/height attrs 760x440 reserve ratio 1.7273 but the element renders 362.0x201.2 (1.7996): drift 4.19% defeats the CLS reservation
- **A2 hint_reservation_drift** `index.html` — `citation_pareto_chart.svg`: width/height attrs 760x440 reserve ratio 1.7273 but the element renders 362.0x201.2 (1.7996): drift 4.19% defeats the CLS reservation
- **A2 hint_reservation_drift** `index.html` — `context_rot_and_tool_recovery.svg`: width/height attrs 760x440 reserve ratio 1.7273 but the element renders 362.0x201.2 (1.7996): drift 4.19% defeats the CLS reservation
- **A2 hint_reservation_drift** `index.html` — `guardrail_rag_summary.svg`: width/height attrs 760x440 reserve ratio 1.7273 but the element renders 362.0x201.2 (1.7996): drift 4.19% defeats the CLS reservation
- **A2 hint_reservation_drift** `index.html` — `jepa_clutter_temporal_comparison.svg`: width/height attrs 760x440 reserve ratio 1.7273 but the element renders 362.0x201.2 (1.7996): drift 4.19% defeats the CLS reservation
- **A2 hint_reservation_drift** `index.html` — `mutation_kill_map_heatmap.svg`: width/height attrs 760x440 reserve ratio 1.7273 but the element renders 362.0x201.2 (1.7996): drift 4.19% defeats the CLS reservation
- **A2 hint_reservation_drift** `index.html` — `reward_hacking_vs_verifier_tier.svg`: width/height attrs 760x440 reserve ratio 1.7273 but the element renders 362.0x201.2 (1.7996): drift 4.19% defeats the CLS reservation
- **A2 hint_reservation_drift** `index.html` — `roc_pr_chart.svg`: width/height attrs 760x440 reserve ratio 1.7273 but the element renders 362.0x201.2 (1.7996): drift 4.19% defeats the CLS reservation
- **A2 hint_reservation_drift** `index.html` — `ttc_pareto_frontier.svg`: width/height attrs 760x440 reserve ratio 1.7273 but the element renders 362.0x201.2 (1.7996): drift 4.19% defeats the CLS reservation
- **A2 hint_reservation_drift** `videos.html` — `agent_zombie_trace_looping_corridor_hook.webp`: width/height attrs 1280x704 reserve ratio 1.8182 but the element renders 387.3x217.9 (1.7778): drift 2.22% defeats the CLS reservation
- **A2 hint_reservation_drift** `videos.html` — `cua_ruler_coord_grounding_hook.webp`: width/height attrs 1280x704 reserve ratio 1.8182 but the element renders 387.3x217.9 (1.7779): drift 2.22% defeats the CLS reservation
- **A2 hint_reservation_drift** `videos.html` — `h3_promo_w351.webp`: width/height attrs 1280x704 reserve ratio 1.8182 but the element renders 387.3x217.9 (1.7779): drift 2.22% defeats the CLS reservation
- **A2 hint_reservation_drift** `videos.html` — `h3ve_lipsync_seam_flicker_hud.webp`: width/height attrs 1280x704 reserve ratio 1.8182 but the element renders 387.3x217.9 (1.7778): drift 2.22% defeats the CLS reservation
- **A2 hint_reservation_drift** `videos.html` — `hallucination_claim_red_highlight_hook.webp`: width/height attrs 1280x704 reserve ratio 1.8182 but the element renders 387.3x217.9 (1.7779): drift 2.22% defeats the CLS reservation
- **A2 hint_reservation_drift** `videos.html` — `jepa_occlusion_probe_fog_curtain_trajectory_hook.webp`: width/height attrs 1280x704 reserve ratio 1.8182 but the element renders 387.3x217.9 (1.7779): drift 2.22% defeats the CLS reservation
- **A2 hint_reservation_drift** `videos.html` — `jepa_occlusion_probe_fog_curtain_trajectory_hook_captions.webp`: width/height attrs 1280x704 reserve ratio 1.8182 but the element renders 387.3x217.9 (1.7778): drift 2.22% defeats the CLS reservation
- **A2 hint_reservation_drift** `videos.html` — `judge_drift_scale_swap_hook_captions.webp`: width/height attrs 1280x704 reserve ratio 1.8182 but the element renders 387.3x217.9 (1.7779): drift 2.22% defeats the CLS reservation
- **A2 hint_reservation_drift** `videos.html` — `kv_slo_latency_cliff_hook.webp`: width/height attrs 1280x704 reserve ratio 1.8182 but the element renders 387.3x217.9 (1.7778): drift 2.22% defeats the CLS reservation
- **A2 hint_reservation_drift** `videos.html` — `mcp-firewall-scan-h3-hook-12s.webp`: width/height attrs 832x480 reserve ratio 1.7333 but the element renders 387.3x217.9 (1.7779): drift 2.57% defeats the CLS reservation
- **A2 hint_reservation_drift** `videos.html` — `mcp_firewall_scan_hook.webp`: width/height attrs 1280x704 reserve ratio 1.8182 but the element renders 387.3x217.9 (1.7779): drift 2.22% defeats the CLS reservation
- **A2 hint_reservation_drift** `videos.html` — `rag_injection_fuzz_amber_chunk_hook.webp`: width/height attrs 1280x704 reserve ratio 1.8182 but the element renders 387.3x217.9 (1.7779): drift 2.22% defeats the CLS reservation
- **A2 hint_reservation_drift** `videos.html` — `rag_injection_fuzz_amber_chunk_hook_captions.webp`: width/height attrs 1280x704 reserve ratio 1.8182 but the element renders 387.3x217.9 (1.7779): drift 2.22% defeats the CLS reservation
