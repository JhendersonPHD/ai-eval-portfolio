# Palette contrast pair matrix & remediation safety report

`l3-portfolio/palette-pair-matrix-remediation/v1` · `palette_pair_matrix_remediation_cli.py` v1.0.0 · offline · read-only · deterministic

## Verdict

- **BLOCK** — exit 1 · 122 palette file(s)
- pairs graded **40** (pass 30 / fail 9, pass rate 0.75); worst painted ratio **1.105:1**
- 122 theme block(s), 46 token(s), 331 ungradeable, 948 triple(s) checked for transitivity, 5 band group(s) / 5 clique(s)
- declared-vs-painted drift flags: **3**
- repair plan: 8 fix(es) emitted, 1 unreachable, **4 currently passing pair(s) would be broken** by the naive per-pair fixes
- findings shown 359 of 359 (`--top 0`)

## Laws

|law|code|severity|count|
|---|---|---|---|
|P1|`chain_composited_below_declared`|error|2|
|P2|`non_transitive_band`|error|13|
|P3|`no_common_band`|error|3|
|P4|`band_clique_smaller_than_group`|advisory|3|
|P5|`fix_collision_whipsaw`|error|3|
|P6|`repair_unreachable`|error|1|
|P7|`hub_single_edit`|advisory|2|
|P8|`unresolved_token`|error|332|

## Scan notes

- `input` — tools/.ctod_tmp_bad.json: not valid JSON: .ctod_tmp_bad.json (JSONDecodeError)
- `no_colors` — tools/check_h3_archetype_diversity_example.json: JSON holds no colour token this schema recognises; skipped, not graded
- `no_colors` — tools/ci_duration_budget_example.json: JSON holds no colour token this schema recognises; skipped, not graded
- `no_colors` — tools/grounding_filter_table_example.json: JSON holds no colour token this schema recognises; skipped, not graded
- `no_colors` — tools/iou_error_histogram_example.json: JSON holds no colour token this schema recognises; skipped, not graded
- `no_colors` — tools/prompt_complexity_buckets_example.json: JSON holds no colour token this schema recognises; skipped, not graded
- `no_colors` — tools/tool_call_funnel_svg_example.json: JSON holds no colour token this schema recognises; skipped, not graded

## Findings

### P1 · `chain_composited_below_declared` — error (2 shown of 2)

- **tools/palette_pair_matrix_example.json** · `_default` · L6 — ghost on surface: declared 19.028:1 clears the 4.5:1 target, but composited through 'ghost > surface' it paints 1.241:1 (log gap 1.186, alpha 0.102). Grading the literal certifies a colour no eye ever sees
- **tools/palette_pair_matrix_example.json** · `_default` · L7 — scrim on surface: declared 19.028:1 clears the 4.5:1 target, but composited through 'scrim > surface' it paints 3.591:1 (log gap 0.724, alpha 0.502). Grading the literal certifies a colour no eye ever sees

### P2 · `non_transitive_band` — error (13 shown of 13)

- **tools/chart_palette_examples/defective.json** · `_default` · L8 — baseline vs overlay = 11.81:1 PASS and overlay vs ours = 11.81:1 PASS, yet baseline vs ours = 1.0:1 — contrast is not transitive. Two compliant adjacencies hide a 10.81-point cliff
- **tools/palette_pair_matrix_example.json** · `_default` · L3 — ink vs surface = 19.03:1 PASS and surface vs slate = 19.03:1 PASS, yet ink vs slate = 1.0:1 — contrast is not transitive. Two compliant adjacencies hide a 18.03-point cliff
- **tools/palette_pair_matrix_example.json** · `_default` · L4 — brand vs panel = 15.11:1 PASS and panel vs brand2 = 15.11:1 PASS, yet brand vs brand2 = 1.0:1 — contrast is not transitive. Two compliant adjacencies hide a 14.11-point cliff
- **tools/palette_pair_matrix_example.json** · `_default` · L5 — brand vs ink = 16.7:1 PASS and ink vs brand2 = 16.7:1 PASS, yet brand vs brand2 = 1.0:1 — contrast is not transitive. Two compliant adjacencies hide a 15.7-point cliff
- **tools/palette_pair_matrix_example.json** · `_default` · L5 — brand vs slate = 16.7:1 PASS and slate vs brand2 = 16.7:1 PASS, yet brand vs brand2 = 1.0:1 — contrast is not transitive. Two compliant adjacencies hide a 15.7-point cliff
- **tools/palette_pair_matrix_example.json** · `_default` · L5 — brand vs slate2 = 16.7:1 PASS and slate2 vs brand2 = 16.7:1 PASS, yet brand vs brand2 = 1.0:1 — contrast is not transitive. Two compliant adjacencies hide a 15.7-point cliff
- **tools/palette_pair_matrix_example.json** · `_default` · L6 — ink vs ghost = 15.34:1 PASS and ghost vs slate = 15.34:1 PASS, yet ink vs slate = 1.0:1 — contrast is not transitive. Two compliant adjacencies hide a 14.34-point cliff
- **tools/palette_pair_matrix_example.json** · `_default` · L7 — ink vs scrim = 5.3:1 PASS and scrim vs slate = 5.3:1 PASS, yet ink vs slate = 1.0:1 — contrast is not transitive. Two compliant adjacencies hide a 4.3-point cliff
- **tools/palette_pair_matrix_example.json** · `_default` · L8 — brand vs muted = 4.68:1 PASS and muted vs brand2 = 4.68:1 PASS, yet brand vs brand2 = 1.0:1 — contrast is not transitive. Two compliant adjacencies hide a 3.68-point cliff
- **tools/palette_pair_matrix_example.json** · `_default` · L9 — ink vs plaster = 4.82:1 PASS and plaster vs slate = 4.82:1 PASS, yet ink vs slate = 1.0:1 — contrast is not transitive. Two compliant adjacencies hide a 3.82-point cliff
- **tools/palette_pair_matrix_example.json** · `_default` · L10 — ink vs dust = 5.51:1 PASS and dust vs slate = 5.51:1 PASS, yet ink vs slate = 1.0:1 — contrast is not transitive. Two compliant adjacencies hide a 4.51-point cliff
- **tools/palette_pair_matrix_example.json** · `_default` · L11 — ink vs brand = 16.7:1 PASS and brand vs slate = 16.7:1 PASS, yet ink vs slate = 1.0:1 — contrast is not transitive. Two compliant adjacencies hide a 15.7-point cliff
- **tools/palette_pair_matrix_example.json** · `_default` · L11 — ink vs brand2 = 16.7:1 PASS and brand2 vs slate = 16.7:1 PASS, yet ink vs slate = 1.0:1 — contrast is not transitive. Two compliant adjacencies hide a 15.7-point cliff

### P3 · `no_common_band` — error (3 shown of 3)

- **tools/chart_palette_examples/defective.json** · `_default` · L7 — accent group of 4 has NO single surface in theme '_default' clearing 4.5:1 for all of them. Best band is 'background' (worst member 1.24:1). Unhostable there: ablation, baseline, ours — the group cannot be flipped wholesale; needs per-pair overrides
- **tools/palette_contrast_repair_example.json** · `_default` · L10 — text group of 7 has NO single surface in theme '_default' clearing 4.5:1 for all of them. Best band is 'bg' (worst member 3.19:1). Unhostable there: warn — the group cannot be flipped wholesale; needs per-pair overrides
- **tools/palette_pair_matrix_example.json** · `_default` · L11 — accent group of 7 has NO single surface in theme '_default' clearing 4.5:1 for all of them. Best band is 'surface' (worst member 1.14:1). Unhostable there: brand, brand2, dust, ghost, plaster — the group cannot be flipped wholesale; needs per-pair overrides

### P4 · `band_clique_smaller_than_group` — advisory (3 shown of 3)

- **tools/chart_palette_examples/defective.json** · `_default` · L7 — accent group: only 1 of 4 tokens can share one AA surface. Largest mutual set: ablation. Move or drop: baseline, ours, overlay
- **tools/palette_contrast_repair_example.json** · `_default` · L10 — text group: only 6 of 7 tokens can share one AA surface. Largest mutual set: accent, danger, fg, link, muted, success. Move or drop: warn
- **tools/palette_pair_matrix_example.json** · `_default` · L11 — accent group: only 3 of 7 tokens can share one AA surface. Largest mutual set: brand, brand2, dust. Move or drop: ghost, plaster, slate, slate2

### P5 · `fix_collision_whipsaw` — error (3 shown of 3)

- **tools/palette_pair_matrix_example.json** · `_default` · L5 — the nearest compliant ink for _default:ink/panel is #838383; SIMULATED across every pair that token serves, the edit breaks 2 passing pair(s) — worst _default:ink/scrim 5.299:1 -> 1.056:1 (target 4.5:1). Land it as a theme/component override, not a token rewrite
- **tools/palette_pair_matrix_example.json** · `_default` · L7 — the nearest compliant scrim for _default:scrim/surface is #101010; SIMULATED across every pair that token serves, the edit breaks 1 passing pair(s) — worst _default:ink/scrim 5.299:1 -> 1.0:1 (target 4.5:1). Land it as a theme/component override, not a token rewrite
- **tools/palette_pair_matrix_example.json** · `_default` · L8 — the nearest compliant muted for _default:muted/panel is #838383; SIMULATED across every pair that token serves, the edit breaks 1 passing pair(s) — worst _default:muted/surface 5.329:1 -> 3.791:1 (target 4.5:1). Land it as a theme/component override, not a token rewrite

### P6 · `repair_unreachable` — error (1 shown of 1)

- **tools/palette_pair_matrix_example.json** · `_default` · L10 — dust on plaster: NO opaque foreground at any lightness reaches 7.0:1 against the composited backdrop #808080 — the ceiling is 5.32:1, which is pure black or pure white. Emitting a foreground fix would be a lie; the BACKDROP has to move

### P7 · `hub_single_edit` — advisory (2 shown of 2)

- **tools/palette_contrast_repair_example.json** · `_default` · L14 — one edit to warn clears 2 failing pair(s) in '_default' — the highest-yield single change available. Blast radius: it serves 2 pair(s), 0 of which currently pass, so that one write carries 0 pair(s) of regression risk
- **tools/palette_pair_matrix_example.json** · `_default` · L8 — one edit to muted clears 2 failing pair(s) in '_default' — the highest-yield single change available. Blast radius: it serves 3 pair(s), 1 of which currently pass, so that one write carries 1 pair(s) of regression risk

### P8 · `unresolved_token` — error (332 shown of 332)

- **tools/.ctod_tmp_clean.json** · `_default` · L1 — token 'nodes' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/.ctod_tmp_ex.json** · `_default` · L3 — token 'nodes' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/agent_eval_pareto_frontier_example.json** · `_default` · L2 — token 'configs' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/agent_trajectory_timeline_example.json** · `_default` · L3 — token 'steps' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/atom_example.json** · `_default` · L2 — token 'entries' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/attack_surface_heatmap_example.json** · `_default` · L3 — token 'categories' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/attack_surface_heatmap_example.json** · `_default` · L18 — token 'tests' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/audit_summary_sheet_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/audit_summary_sheet_example.json** · `_default` · L4 — token 'client' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/audit_summary_sheet_example.json** · `_default` · L5 — token 'audit_date' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/audit_summary_sheet_example.json** · `_default` · L7 — token 'grade' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/audit_summary_sheet_example.json** · `_default` · L8 — token 'headline' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/audit_summary_sheet_example.json** · `_default` · L10 — token 'findings' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/bbox_overlay_compare_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/bbox_overlay_compare_example.json** · `_default` · L4 — token 'version' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/bbox_overlay_compare_example.json** · `_default` · L5 — token 'a' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/bbox_overlay_compare_example.json** · `_default` · L5 — token 'b' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/bbox_overlay_compare_example.json** · `_default` · L6 — token 'frames' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/bbox_overlay_preview_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/bbox_overlay_preview_example.json** · `_default` · L4 — token 'version' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/bbox_overlay_preview_example.json** · `_default` · L5 — token 'frames' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/bench_changelog_diff_card_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/bench_changelog_diff_card_example.json** · `_default` · L4 — token 'tasks' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/bench_changelog_diff_card_example.json** · `_default` · L5 — token 'versions' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/benchmark-bars-example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/benchmark-bars-example.json** · `_default` · L4 — token 'benchmarks' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/benchmark-matrix-example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/benchmark-matrix-example.json** · `_default` · L3 — token 'runs' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/benchmark_delta_badge_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/benchmark_delta_badge_example.json** · `_default` · L4 — token 'metrics' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/benchmark_regression_example.json** · `_default` · L4 — token 'latency_ms' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/benchmark_regression_example.json** · `_default` · L4 — token 'refusal_rate' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/benchmark_regression_example.json** · `_default` · L4 — token 'tokens_out' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/benchmark_regression_example.json** · `_default` · L9 — token 'run_name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/benchmark_regression_example.json** · `_default` · L23 — token 'run_name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/breadcrumb_nav_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/breadcrumb_nav_example.json** · `_default` · L2 — token 'url' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/breadcrumb_nav_example.json** · `_default` · L4 — token 'name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/breadcrumb_nav_example.json** · `_default` · L5 — token 'routes' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/callout_cards_example.json** · `_default` · L2 — token 'cards' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/case_study_filter_index_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/case_study_filter_index_example.json** · `_default` · L4 — token 'studies' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/case_study_jsonld_example.json** · `_default` · L2 — token 'site_name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/case_study_jsonld_example.json** · `_default` · L3 — token 'case_studies' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/case_study_metric_bars_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/case_study_metric_bars_example.json** · `_default` · L4 — token 'subtitle' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/case_study_metric_bars_example.json** · `_default` · L5 — token 'metrics' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/case_study_og_card_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/case_study_og_card_example.json** · `_default` · L3 — token 'site_name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/case_study_og_card_example.json** · `_default` · L5 — token 'slug' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/case_study_og_card_example.json** · `_default` · L7 — token 'summary' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/case_study_og_card_example.json** · `_default` · L8 — token 'url' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/case_study_og_card_example.json** · `_default` · L9 — token 'image' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/case_study_og_card_example.json** · `_default` · L10 — token 'image_alt' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/case_study_og_card_example.json** · `_default` · L13 — token 'metrics' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/case_study_og_card_example.json** · `_default` · L18 — token 'tags' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/case_study_og_card_example.json** · `_default` · L19 — token 'published' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/chapter_timestamp_examples/clean.json** · `_default` · L3 — token 'chapters' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/chapter_timestamp_examples/defective.json** · `_default` · L3 — token 'chapters' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/chart_palette_examples/defective.json** · `_default` · L2 — token 'ghost' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/chart_palette_examples/defective.json** · `_default` · L9 — token 'legend' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/check_breadcrumb_list_example.json** · `_default` · L2 — token '@context' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/check_breadcrumb_list_example.json** · `_default` · L3 — token '@graph' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/check_videoobject_iso_duration_example.json** · `_default` · L2 — token '@context' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/check_videoobject_iso_duration_example.json** · `_default` · L3 — token '@graph' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/citation_grounding_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/citation_grounding_example.json** · `_default` · L4 — token 'sources' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/citation_grounding_example.json** · `_default` · L19 — token 'claims' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/confusion_drilldown_card_example.json** · `_default` · L3 — token 'row_label' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/confusion_drilldown_card_example.json** · `_default` · L4 — token 'col_label' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/confusion_drilldown_card_example.json** · `_default` · L5 — token 'labels' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/confusion_drilldown_card_example.json** · `_default` · L6 — token 'counts' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/confusion_drilldown_card_zero_class_example.json** · `_default` · L2 — token 'col_label' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/confusion_drilldown_card_zero_class_example.json** · `_default` · L3 — token 'row_label' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/confusion_drilldown_card_zero_class_example.json** · `_default` · L5 — token 'labels' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/confusion_drilldown_card_zero_class_example.json** · `_default` · L6 — token 'counts' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/control_evidence_matrix_example.json** · `_default` · L3 — token 'controls' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/control_evidence_matrix_example.json** · `_default` · L4 — token 'artifacts' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/control_evidence_matrix_example.json** · `_default` · L5 — token 'evidence' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/core_web_vitals_budget_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/core_web_vitals_budget_example.json** · `_default` · L3 — token 'origin' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/csp_policy_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/csp_policy_example.json** · `_default` · L3 — token 'site' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/csp_policy_example.json** · `_default` · L6 — token 'directives' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/cua_click_target_overlap_detector_example.json** · `_default` · L3 — token 'nodes' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/cua_focus_order_verifier_example.json** · `_default` · L3 — token 'nodes' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/cua_focus_order_verifier_example.json** · `_default` · L15 — token 'tab_order' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/cua_trajectory_failure_taxonomy_example.json** · `_default` · L3 — token 'name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/cua_trajectory_failure_taxonomy_example.json** · `_default` · L5 — token 'trajectories' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/cwv_budget_scorecard_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/cwv_budget_scorecard_example.json** · `_default` · L3 — token 'origin' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/cwv_budget_scorecard_example.json** · `_default` · L6 — token 'snapshots' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/dataset_balance_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/dataset_balance_example.json** · `_default` · L4 — token 'categories' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/dom_action_diff_viewer_example.json** · `_default` · L4 — token 'trace_id' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/dom_action_diff_viewer_example.json** · `_default` · L5 — token 'actions' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/dom_action_diff_viewer_example.json** · `_default` · L5 — token 'actions' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/dom_action_diff_viewer_example.json** · `_default` · L84 — token 'trace_id' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/dom_bbox_iou_calibration_example.json** · `_default` · L3 — token 'name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/dom_bbox_iou_calibration_example.json** · `_default` · L4 — token 'notes' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/dom_bbox_iou_calibration_example.json** · `_default` · L7 — token 'predictions' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/error_taxonomy_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/error_taxonomy_example.json** · `_default` · L4 — token 'subtitle' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/error_taxonomy_example.json** · `_default` · L5 — token 'unit_label' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/error_taxonomy_example.json** · `_default` · L7 — token 'categories' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/eval_cost_savings_card_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/eval_cost_savings_card_example.json** · `_default` · L13 — token 'strategies' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/eval_cost_table_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/eval_cost_table_example.json** · `_default` · L9 — token 'tiers' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/eval_coverage_heatmap_example.json** · `_default` · L3 — token 'capabilities' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/eval_coverage_heatmap_example.json** · `_default` · L9 — token 'risks' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/eval_coverage_heatmap_example.json** · `_default` · L15 — token 'tests' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/eval_difficulty_stacked_bars_example.json** · `_default` · L3 — token 'tiers' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/eval_difficulty_stacked_bars_example.json** · `_default` · L8 — token 'suites' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/eval_failure_cluster_browser_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/eval_failure_cluster_browser_example.json** · `_default` · L4 — token 'version' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/eval_failure_cluster_browser_example.json** · `_default` · L5 — token 'records' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/eval_failure_trend_explorer_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/eval_failure_trend_explorer_example.json** · `_default` · L4 — token 'records' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/exec-abstract-example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/exec-abstract-example.json** · `_default` · L4 — token 'projects' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/explainer_sheet_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/explainer_sheet_example.json** · `_default` · L4 — token 'product' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/explainer_sheet_example.json** · `_default` · L6 — token 'beats' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/failure_taxonomy_example.json** · `_default` · L2 — token 'categories' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/faq_example.json** · `_default` · L2 — token 'faqs' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/firewall-coverage-heatmap-example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/firewall-coverage-heatmap-example.json** · `_default` · L4 — token 'source' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/firewall-coverage-heatmap-example.json** · `_default` · L5 — token 'classes' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/firewall-coverage-heatmap-example.json** · `_default` · L6 — token 'severities' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/firewall-coverage-heatmap-example.json** · `_default` · L7 — token 'findings' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/glossary_tooltip_cards_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/glossary_tooltip_cards_example.json** · `_default` · L4 — token 'terms' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/grant_evidence_table_example.json** · `_default` · L3 — token 'items' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/grant_timeline_example.json** · `_default` · L2 — token 'as_of' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/grant_timeline_example.json** · `_default` · L4 — token 'id' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/grant_timeline_example.json** · `_default` · L6 — token 'agency' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/grant_timeline_example.json** · `_default` · L7 — token 'role' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/grant_timeline_example.json** · `_default` · L8 — token 'period_start' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/grant_timeline_example.json** · `_default` · L9 — token 'period_end' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/grant_timeline_example.json** · `_default` · L11 — token 'final_financial_report_submitted' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/grant_timeline_example.json** · `_default` · L13 — token 'declared_until' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/grant_timeline_example.json** · `_default` · L15 — token 'events' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/grounding_confusion_gallery_example.json** · `_default` · L4 — token 'cards' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/grounding_iou_calibration_curve_example.json** · `_default` · L2 — token 'records' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/hallucination_matrix_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/hallucination_matrix_example.json** · `_default` · L4 — token 'tasks' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/hallucination_matrix_example.json** · `_default` · L11 — token 'models' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/hallucination_matrix_example.json** · `_default` · L12 — token 'cells' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/image_srcset_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/image_srcset_example.json** · `_default` · L4 — token 'note' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/image_srcset_example.json** · `_default` · L5 — token 'assets' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/impact-tile-example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/impact-tile-example.json** · `_default` · L4 — token 'tiles' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/jailbreak_decay_curves_html_example.json** · `_default` · L2 — token 'name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/jailbreak_decay_curves_html_example.json** · `_default` · L4 — token 'attacks' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/judge_agreement_matrix_example.json** · `_default` · L3 — token 'labels' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/judge_agreement_matrix_example.json** · `_default` · L4 — token 'matrix' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/keyframe_bitrate_budget_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/keyframe_bitrate_budget_example.json** · `_default` · L3 — token '_comment' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/keyframe_bitrate_budget_example.json** · `_default` · L9 — token 'band_s' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/keyframe_bitrate_budget_example.json** · `_default` · L13 — token 'band_s' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/keyframe_bitrate_budget_example.json** · `_default` · L17 — token 'videos' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/kv-pressure-latency-example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/kv-pressure-latency-example.json** · `_default` · L4 — token 'source' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/kv-pressure-latency-example.json** · `_default` · L6 — token 'points' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/latency_boxplot_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/latency_percentile_boxplot_example.json** · `_default` · L2 — token 'name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/latency_percentile_boxplot_example.json** · `_default` · L3 — token 'unit' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/latency_percentile_boxplot_example.json** · `_default` · L4 — token 'runs' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/latency_percentile_distribution_example.json** · `_default` · L2 — token 'name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/latency_percentile_distribution_example.json** · `_default` · L3 — token 'unit' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/latency_percentile_distribution_example.json** · `_default` · L4 — token 'runs' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/leaderboard_badge_strip_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/leaderboard_badge_strip_example.json** · `_default` · L4 — token 'badges' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/mcp_exfil_boundary_bench_example.json** · `_default` · L3 — token 'name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/mcp_exfil_boundary_bench_example.json** · `_default` · L4 — token 'calls' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/metric_strip_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/metric_strip_example.json** · `_default` · L4 — token 'subtitle' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/metric_strip_example.json** · `_default` · L5 — token 'metrics' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/metrics-badge-example.json** · `_default` · L3 — token 'badges' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/og_image_budget_example.json** · `_default` · L3 — token 'images' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/og_preview_card_example.json** · `_default` · L3 — token 'description' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/og_preview_card_example.json** · `_default` · L4 — token 'url' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/og_preview_card_example.json** · `_default` · L5 — token 'image' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/og_preview_card_example.json** · `_default` · L8 — token 'site_name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/og_preview_card_example.json** · `_default` · L9 — token 'type' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/one_pager_card_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/one_pager_card_example.json** · `_default` · L4 — token 'subtitle' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/one_pager_card_example.json** · `_default` · L5 — token 'impact' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/one_pager_card_example.json** · `_default` · L10 — token 'summary' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/one_pager_card_example.json** · `_default` · L11 — token 'stack' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/one_pager_card_example.json** · `_default` · L12 — token 'links' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/oss-benchmark-compare-example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/oss-benchmark-compare-example.json** · `_default` · L4 — token 'source' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/oss-benchmark-compare-example.json** · `_default` · L5 — token 'tools' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/oss-benchmark-diff-example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/oss-benchmark-diff-example.json** · `_default` · L4 — token 'source' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/oss-benchmark-diff-example.json** · `_default` · L6 — token 'label' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/oss-benchmark-diff-example.json** · `_default` · L7 — token 'tools' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/oss-benchmark-diff-example.json** · `_default` · L7 — token 'tools' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/oss-benchmark-diff-example.json** · `_default` · L43 — token 'label' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/palette_pair_matrix_example.json** · `_default` · L15 — pair hover on surface names token 'hover', which no block in theme '_default' declares — the pair cannot be graded (fail closed)
- **tools/palette_pair_matrix_example.json** · `_default` · L15 — token 'hover' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/pass_at_k_confidence_example.json** · `_default` · L2 — token 'problems' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/pass_at_k_example.json** · `_default` · L2 — token 'problems' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/pipeline_architecture_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/pipeline_architecture_example.json** · `_default` · L4 — token 'subtitle' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/pipeline_architecture_example.json** · `_default` · L5 — token 'stages' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/portfolio_sitemap_fresh_examples/clean.manifest.json** · `_default` · L2 — token 'base_url' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/portfolio_sitemap_fresh_examples/clean.manifest.json** · `_default` · L3 — token 'routes' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/portfolio_sitemap_fresh_examples/dirty.manifest.json** · `_default` · L2 — token 'base_url' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/portfolio_sitemap_fresh_examples/dirty.manifest.json** · `_default` · L3 — token 'routes' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/poster_text_safe_examples/clean.json** · `_default` · L2 — token 'slug' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/poster_text_safe_examples/clean.json** · `_default` · L4 — token 'text_blocks' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/poster_text_safe_examples/defective.json** · `_default` · L2 — token 'slug' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/poster_text_safe_examples/defective.json** · `_default` · L5 — token 'text_blocks' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_ablation_matrix_example.json** · `_default` · L2 — token 'name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_ablation_matrix_example.json** · `_default` · L3 — token 'variants' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_ablation_matrix_example.json** · `_default` · L4 — token 'categories' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_ablation_matrix_example.json** · `_default` · L5 — token 'cells' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_ablation_matrix_interactive_example.json** · `_default` · L2 — token 'name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_ablation_matrix_interactive_example.json** · `_default` · L3 — token 'variants' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_ablation_matrix_interactive_example.json** · `_default` · L4 — token 'categories' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_ablation_matrix_interactive_example.json** · `_default` · L5 — token 'cells' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_injection_coverage_matrix_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_injection_coverage_matrix_example.json** · `_default` · L5 — token 'categories' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_injection_coverage_matrix_example.json** · `_default` · L18 — token 'cells' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_injection_defense_scorecard_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_injection_defense_scorecard_example.json** · `_default` · L4 — token 'suites' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_injection_defense_scorecard_example.json** · `_default` · L14 — token 'links' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_leakage_report_example.json** · `_default` · L4 — token 'rows' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_pack_exporter_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_pack_exporter_example.json** · `_default` · L4 — token 'version' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_pack_exporter_example.json** · `_default` · L5 — token 'model_targets' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/prompt_pack_exporter_example.json** · `_default` · L6 — token 'cards' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/reading_index_grid_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/reading_index_grid_example.json** · `_default` · L4 — token 'subtitle' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/reading_index_grid_example.json** · `_default` · L5 — token 'items' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/refusal_composition_stacked_bars_example.json** · `_default` · L2 — token 'name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/refusal_composition_stacked_bars_example.json** · `_default` · L3 — token 'models' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/refusal_overrefusal_grouped_bars_example.json** · `_default` · L2 — token 'name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/refusal_overrefusal_grouped_bars_example.json** · `_default` · L3 — token 'models' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/refusal_rate_chart_example.json** · `_default` · L3 — token 'models' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/regression_diff_matrix_example.json** · `_default` · L2 — token 'run_name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/regression_diff_matrix_example.json** · `_default` · L2 — token 'run_name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/regression_diff_matrix_example.json** · `_default` · L5 — token 'results' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/regression_diff_matrix_example.json** · `_default` · L5 — token 'results' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/release_changelog_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/release_changelog_example.json** · `_default` · L4 — token 'releases' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/release_readiness_gate_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/release_readiness_gate_example.json** · `_default` · L4 — token 'release' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/release_readiness_gate_example.json** · `_default` · L5 — token 'as_of' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/release_readiness_gate_example.json** · `_default` · L6 — token 'gates' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/resume_print_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/resume_print_example.json** · `_default` · L3 — token 'name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/resume_print_example.json** · `_default` · L4 — token 'headline' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/resume_print_example.json** · `_default` · L6 — token 'email' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/resume_print_example.json** · `_default` · L7 — token 'phone' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/resume_print_example.json** · `_default` · L8 — token 'location' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/resume_print_example.json** · `_default` · L9 — token 'url' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/resume_print_example.json** · `_default` · L11 — token 'summary' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/resume_print_example.json** · `_default` · L12 — token 'experience' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/resume_print_example.json** · `_default` · L41 — token 'education' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/resume_print_example.json** · `_default` · L55 — token 'skills' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/route_weight_budget_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/route_weight_budget_example.json** · `_default` · L13 — token 'routes' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/rubric_diff_example_v1.json** · `_default` · L2 — token 'rubric_name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/rubric_diff_example_v1.json** · `_default` · L3 — token 'version' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/rubric_diff_example_v1.json** · `_default` · L4 — token 'criteria' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/rubric_diff_example_v2.json** · `_default` · L2 — token 'rubric_name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/rubric_diff_example_v2.json** · `_default` · L3 — token 'version' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/rubric_diff_example_v2.json** · `_default` · L4 — token 'criteria' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/rubric_scorecard_example.json** · `_default` · L5 — token 'rows' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/rubric_sheet_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/rubric_sheet_example.json** · `_default` · L5 — token 'criteria' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/runtime_accuracy_scatter_example.json** · `_default` · L2 — token 'models' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/safety_severity_heatmap_example.json** · `_default` · L3 — token 'categories' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/safety_severity_heatmap_example.json** · `_default` · L4 — token 'severities' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/safety_severity_heatmap_example.json** · `_default` · L5 — token 'findings' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/screenshot_crop_coverage_example.json** · `_default` · L3 — token 'viewports' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/screenshot_crop_coverage_example.json** · `_default` · L8 — token 'elements' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/screenshot_diff_region_card_example.json** · `_default` · L3 — token 'reference' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/screenshot_diff_region_card_example.json** · `_default` · L4 — token 'candidate' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/screenshot_diff_region_card_example.json** · `_default` · L8 — token 'regions' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/shortcut_cheat_sheet_example.json** · `_default` · L2 — token 'app' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/shortcut_cheat_sheet_example.json** · `_default` · L4 — token 'groups' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/shortcut_cheat_sheet_example.json** · `_default` · L5 — token 'shortcuts' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/sitemap_robots_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/sitemap_robots_example.json** · `_default` · L3 — token 'site_base_url' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/sitemap_robots_example.json** · `_default` · L4 — token 'routes' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/sitemap_robots_example.json** · `_default` · L17 — token 'user_agent' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/sitemap_robots_example.json** · `_default` · L18 — token 'allow' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/sitemap_robots_example.json** · `_default` · L19 — token 'disallow' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/sitemap_routes_example.json** · `_default` · L2 — token 'base_url' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/sitemap_routes_example.json** · `_default` · L3 — token 'routes' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/state_token_contrast_landing_dark.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/state_token_contrast_landing_dark.json** · `_default` · L4 — token 'tokens' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/state_token_contrast_landing_dark.json** · `_default` · L98 — token 'notes' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/state_token_contrast_landing_dark.json** · `_default` · L106 — token 'components' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/state_token_contrast_landing_light.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/state_token_contrast_landing_light.json** · `_default` · L4 — token 'tokens' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/state_token_contrast_landing_light.json** · `_default` · L106 — token 'notes' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/state_token_contrast_landing_light.json** · `_default` · L115 — token 'components' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/storyboard_example.json** · `_default` · L3 — token 'slug' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/storyboard_example.json** · `_default` · L5 — token 'scenes' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/token-burn-sparkline-example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/token-burn-sparkline-example.json** · `_default` · L4 — token 'source' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_call_schema_violations_heatmap_example.json** · `_default` · L2 — token 'name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_call_schema_violations_heatmap_example.json** · `_default` · L3 — token 'models' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_call_schema_violations_heatmap_example.json** · `_default` · L8 — token 'violation_types' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_call_schema_violations_heatmap_example.json** · `_default` · L9 — token 'cells' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_error_recovery_flowchart_example.json** · `_default` · L2 — token 'schema' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_error_recovery_flowchart_example.json** · `_default` · L4 — token 'version' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_error_recovery_flowchart_example.json** · `_default` · L5 — token 'nodes' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_error_recovery_flowchart_example.json** · `_default` · L15 — token 'edges' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_schema_drift_example.json** · `_default` · L4 — token 'name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_schema_drift_example.json** · `_default` · L4 — token 'name' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_schema_drift_example.json** · `_default` · L6 — token 'description' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_schema_drift_example.json** · `_default` · L6 — token 'type' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_schema_drift_example.json** · `_default` · L6 — token 'type' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_schema_drift_example.json** · `_default` · L6 — token 'type' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_schema_drift_example.json** · `_default` · L6 — token 'type' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_schema_drift_example.json** · `_default` · L7 — token 'description' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_schema_drift_example.json** · `_default` · L8 — token 'type' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_schema_drift_example.json** · `_default` · L10 — token 'required' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_schema_drift_example.json** · `_default` · L10 — token 'required' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_schema_drift_example.json** · `_default` · L16 — token 'type' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/tool_schema_drift_example.json** · `_default` · L17 — token 'type' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/touch_target_sizes_example.json** · `_default` · L2 — token 'elements' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/video_poster_budget_example.json** · `_default` · L2 — token 'videos' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing
- **tools/viewport_contact_sheet_example.json** · `_default` · L3 — token 'entries' carries a value this tool cannot judge (unparseable_color: var()/color-mix()/named colour/malformed hex) — every pair using it stays UNGRADED, never counted as passing

## Remediation plan (nearest compliant foreground, simulated)

|pair|theme|token|from|to|target|painted|method|whipsaw|
|---|---|---|---|---|---|---|---|---|
|`_default:text/background`|_default|`text`|`#b9c2cc`|`#6f7781`|4.5|1.802|lightness|0|
|`_default:warn/bg`|_default|`warn`|`#5b6b7f`|`#738398`|4.5|3.193|lightness|0|
|`_default:warn/panel`|_default|`warn`|`#5b6b7f`|`#7e8fa4`|4.5|2.747|lightness|0|
|`_default:ghost/surface`|_default|`ghost`|`#1010101a`|`#101010`|4.5|1.241|lightness|0|
|`_default:scrim/surface`|_default|`scrim`|`#10101080`|`#101010`|4.5|3.591|lightness|1|
|`_default:muted/panel`|_default|`muted`|`#6b6b6b`|`#838383`|4.5|3.232|lightness|1|
|`_default:dust/plaster`|_default|`dust`|`#8a8a8a`|BLOCKED|7.0|1.144|backdrop_ceiling|0|
|`_default:ink/panel`|_default|`ink`|`#101010`|`#838383`|4.5|1.105|lightness|2|
|`_default:muted/scrim`|_default|`muted`|`#6b6b6b`|`#202020`|4.5|1.484|lightness|0|

A `whipsaw` value above 0 means the edit is safe for its own pair and unsafe for the palette: land it as a theme- or component-scoped override. `BLOCKED` rows have no foreground answer at all (P6).

## Pair matrix

|pair|role|target|declared|painted|log gap|verdict|stack|
|---|---|---|---|---|---|---|---|
|`_default:text/background`|normal|4.5|1.802|1.802|0.0|fail|`text > background`|
|`_default:text/background`|normal|4.5|16.265|16.265|0.0|pass|`text > background`|
|`_default:background/only`|normal|4.5|5.806|5.806|0.0|pass|`background > only`|
|`_default:only/background`|normal|4.5|5.806|5.806|0.0|pass|`only > background`|
|`_default:accent/bg`|normal|4.5|8.401|8.401|0.0|pass|`accent > bg`|
|`_default:accent/panel`|normal|4.5|7.23|7.23|0.0|pass|`accent > panel`|
|`_default:danger/bg`|normal|4.5|6.078|6.078|0.0|pass|`danger > bg`|
|`_default:danger/panel`|normal|4.5|5.231|5.231|0.0|pass|`danger > panel`|
|`_default:fg/bg`|normal|4.5|14.721|14.721|0.0|pass|`fg > bg`|
|`_default:fg/panel`|normal|4.5|12.669|12.669|0.0|pass|`fg > panel`|
|`_default:link/bg`|normal|4.5|8.095|8.095|0.0|pass|`link > bg`|
|`_default:link/panel`|normal|4.5|6.966|6.966|0.0|pass|`link > panel`|
|`_default:muted/bg`|normal|4.5|6.708|6.708|0.0|pass|`muted > bg`|
|`_default:muted/panel`|normal|4.5|5.773|5.773|0.0|pass|`muted > panel`|
|`_default:success/bg`|normal|4.5|11.32|11.32|0.0|pass|`success > bg`|
|`_default:success/panel`|normal|4.5|9.742|9.742|0.0|pass|`success > panel`|
|`_default:warn/bg`|normal|4.5|3.193|3.193|0.0|fail|`warn > bg`|
|`_default:warn/panel`|normal|4.5|2.747|2.747|0.0|fail|`warn > panel`|
|`_default:ghost/surface`|normal|4.5|19.028|1.241|1.186|fail|`ghost > surface`|
|`_default:scrim/surface`|normal|4.5|19.028|3.591|0.724|fail|`scrim > surface`|
|`_default:muted/panel`|normal|4.5|3.232|3.232|0.0|fail|`muted > panel`|
|`_default:muted/surface`|normal|4.5|5.329|5.329|0.0|pass|`muted > surface`|
|`_default:ink/surface`|normal|4.5|19.028|19.028|0.0|pass|`ink > surface`|
|`_default:dust/plaster`|aaa|7.0|1.144|1.144|0.0|fail|`dust > plaster`|
|`_default:ink/panel`|normal|4.5|1.105|1.105|0.0|fail|`ink > panel`|
|`_default:ink/scrim`|normal|4.5|1.0|5.299|0.724|pass|`ink > scrim > surface`|
|`_default:muted/scrim`|normal|4.5|3.571|1.484|0.381|fail|`muted > scrim > surface`|
|`_default:accent/bg`|normal|4.5|8.401|8.401|0.0|pass|`accent > bg`|
|`_default:accent/panel`|normal|4.5|7.23|7.23|0.0|pass|`accent > panel`|
|`_default:danger/bg`|normal|4.5|6.078|6.078|0.0|pass|`danger > bg`|
|`_default:danger/panel`|normal|4.5|5.231|5.231|0.0|pass|`danger > panel`|
|`_default:fg/bg`|normal|4.5|14.721|14.721|0.0|pass|`fg > bg`|
|`_default:fg/panel`|normal|4.5|12.669|12.669|0.0|pass|`fg > panel`|
|`_default:link/bg`|normal|4.5|8.095|8.095|0.0|pass|`link > bg`|
|`_default:link/panel`|normal|4.5|6.966|6.966|0.0|pass|`link > panel`|
|`_default:muted/bg`|normal|4.5|6.708|6.708|0.0|pass|`muted > bg`|
|`_default:muted/panel`|normal|4.5|5.773|5.773|0.0|pass|`muted > panel`|
|`_default:success/bg`|normal|4.5|11.32|11.32|0.0|pass|`success > bg`|
|`_default:success/panel`|normal|4.5|9.742|9.742|0.0|pass|`success > panel`|

## Method

- Ratios come from the imported WCAG 2.2 oracle (`dark_contrast_remediation_cli.contrast_ratio`); thresholds stay as declared numbers and are never redefined here. Alpha handling is source-over compositing, also imported.
- **P1** paints each pair's declared stack before grading; it fires only when the declared ratio clears the target and the composited ratio does not, with log distance ≥ `--drift`.
- **P2** enumerates distinct token triples and fires when `a~b` and `b~c` both clear AA while `a~c` sits below `--aa-large` — proof that pairwise auditing cannot certify a palette.
- **P3** searches every background for one hosting the whole text group at AA; **P4** computes the largest mutually-hostable subset as an exact maximum clique (greedy above 24 members, disclosed in census).
- **P5** re-runs every pair a token serves with the proposed value in place, in every theme, and reports the regressions the fix would cause. **P6** checks the backdrop's black/white ceiling before promising a fix. **P7** ranks hub tokens by failing pairs cleared per single edit.
- **P8** fails closed: unparseable colours, `var()`/`color-mix()`/named colours, and pairs naming an undeclared token are findings, never passes.

## Next actions

- resolve 332 ungradeable token/pair reference(s) first — the matrix is incomplete, so no 'pass' here is final
- re-grade the 2 drifting pair(s) against their COMPOSITED colour, then raise the token alpha or fix the text colour to the painted value
- add an explicit adjacency rule for the 13 non-transitive trio(s): tokens that are each compliant against a neighbour are NOT guaranteed compliant with each other
- pick a per-component surface for the 3 group(s) with no common AA band instead of trying to flip one token
- land the 3 whipsaw fix(es) as scoped overrides — a global token rewrite would regress passing pairs
- move the BACKDROP for the 1 unreachable pair(s); no foreground value can reach the target
- work the 2 hub token(s) first (highest pairs cleared per edit), then re-run with --top 0 to re-derive the 3 band cliques

## Not this tool

- Not a browser audit: `color-mix()`, filters, `backdrop-filter`, gradients, images and blend modes stay unmodelled — P8 names them, the paint stays unknown.
- Not a colour-vision test: `chart_palette_cvd_cli.py` owns CVD separation. This tool owns ratio band structure and fix safety.
- Not a per-pair compliance grader: `theme_token_contrast_matrix_cli.py` (W323) and `design_token_contrast_pairs_cli.py` (W471) already own that. A failing pair is input here, not a finding.

_generated 2026-12-29T18:16:11Z · 0.081s · AA 4.5 / large 3.0 / AAA 7.0 / drift 0.5_

