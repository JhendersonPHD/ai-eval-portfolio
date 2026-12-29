# Storyboard shot-budget + on-screen copy audit (`storyboard_shot_budget_cli.py`)

Schema `l3-portfolio/storyboard-shot-budget/v1` · offline, stdlib, read-only, byte-deterministic.

**Thresholds in force:** shot-sum tolerance `0.05` s · CPS hard `20.0` (Netflix English (USA) Timed Text Style Guide II.17 adult) · CPS advisory `17.0` (social-comfort rate) · CPL cap `42` · max shot `6.0` s · min shots `6` over `25.0` s.

**Corpus:** 192 JSON sources · **7 audited** · 185 skipped · **10 errors + 64 advisories** → rc `findings`.

|file|board|shots|sum s|total s|source|max CPS|chars|
|---|---|---|---|---|---|---|---|
|`storyboard_example.json`|`demo-reel-30s`|4|30.00|30.00|`board.duration_s`|5.7|67|
|`storyboard_shot_budget_examples/clean.json`|`rag-grounding-explainer`|6|30.00|30.00|`board.duration_s`|7.2|177|
|`storyboard_shot_budget_examples/defective.json`|`broken-sum`|5|21.00|30.00|`board.duration_s`|83.0|238|
|`storyboard_shot_budget_examples/defective.json`|`no-durations`|2|-|30.00|`board.duration_s`|0.0|22|
|`storyboard_shot_budget_examples/defective.json`|`no-declared-total`|1|12.00|-|`-`|0.0|0|
|`storyboard_shot_budget_examples/defective.json`|`no-shot-list`|0|-|30.00|`board.duration_s`|0.0|0|
|`video-storyboard-mcp-reliability-30s.json`|`mcp-reliability`|4|30.00|30.00|`board.duration_s`|5.3|152|
|`video-storyboard-phd-compliance-30s.json`|`phd-compliance`|4|30.00|30.00|`board.duration_s`|5.0|111|
|`video-storyboard-rag-grounding-30s.json`|`rag-grounding`|4|30.00|30.00|`board.duration_s`|5.4|151|
|`video-storyboards-30s.json`|`cs21`|4|30.00|30.00|`board.duration_s`|4.9|98|
|`video-storyboards-30s.json`|`cs22`|4|30.00|30.00|`board.duration_s`|5.0|127|
|`video-storyboards-30s.json`|`cs23`|4|30.00|30.00|`board.duration_s`|4.5|126|
|`video-storyboards-30s.json`|`cs24`|4|30.00|30.00|`board.duration_s`|5.9|132|
|`video-storyboards-30s.json`|`cs25`|4|30.00|30.00|`board.duration_s`|5.7|134|
|`video-storyboards-30s.json`|`cs26`|4|30.00|30.00|`board.duration_s`|5.0|118|
|`video-storyboards-30s.json`|`cs27`|4|30.00|30.00|`board.duration_s`|5.1|116|
|`video-storyboards-30s.json`|`cs28`|4|30.00|30.00|`board.duration_s`|4.4|111|
|`video-storyboards-30s.json`|`cs30`|4|30.00|30.00|`board.duration_s`|4.8|103|
|`video-storyboards-30s.json`|`cs32`|4|30.00|30.00|`board.duration_s`|5.1|124|

## Findings

- **C2** `text_line_over_cpl` ERROR · `storyboard_example.json` board 0 shot 1 — s2: longest on_screen line is 43 chars, over the 42 characters-per-line cap
- **A2** `shot_overlong` ADVISORY · `storyboard_example.json` board 0 shot 0 — s1: shot runs 7.50s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `storyboard_example.json` board 0 shot 1 — s2: shot runs 7.50s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `storyboard_example.json` board 0 shot 2 — s3: shot runs 7.50s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `storyboard_example.json` board 0 shot 3 — s4: shot runs 7.50s, over the 6.0s explainer rhythm cap
- **A3** `shot_count_low` ADVISORY · `storyboard_example.json` board 0 shot 0 — board demo-reel-30s: 4 shots over 30.00s = 7.50s average cut, under the 6-shot 30s convention (3-5s per visual)
- **S1** `shot_sum_mismatch` ERROR · `storyboard_shot_budget_examples/defective.json` board 0 shot 0 — board broken-sum: 4 shots sum to 21.00s of a declared 30.00s runtime — 9.00s unowned (shots from board.duration_s)
- **S2** `shot_duration_unusable` ERROR · `storyboard_shot_budget_examples/defective.json` board 0 shot 3 — build has an unusable duration (dur_s); the shot list hides an unowned gap against the declared runtime
- **C1** `text_cps_over_ceiling` ERROR · `storyboard_shot_budget_examples/defective.json` board 0 shot 1 — result: 83 chars over 1.00s = 83.0 CPS, over the 20.0 reading ceiling (needs 4.2s to read)
- **C2** `text_line_over_cpl` ERROR · `storyboard_shot_budget_examples/defective.json` board 0 shot 0 — hook: longest on_screen line is 78 chars, over the 42 characters-per-line cap
- **C2** `text_line_over_cpl` ERROR · `storyboard_shot_budget_examples/defective.json` board 0 shot 1 — result: longest on_screen line is 83 chars, over the 42 characters-per-line cap
- **A2** `shot_overlong` ADVISORY · `storyboard_shot_budget_examples/defective.json` board 0 shot 4 — cta: shot runs 12.00s, over the 6.0s explainer rhythm cap
- **A3** `shot_count_low` ADVISORY · `storyboard_shot_budget_examples/defective.json` board 0 shot 0 — board broken-sum: 5 shots over 30.00s = 6.00s average cut, under the 6-shot 30s convention (3-5s per visual)
- **A4** `text_cps_high` ADVISORY · `storyboard_shot_budget_examples/defective.json` board 0 shot 2 — method: 19.0 CPS is above the 17.0 social-comfort rate but under the 20.0 hard ceiling
- **A1** `total_undecidable` ADVISORY · `storyboard_shot_budget_examples/defective.json` board 1 shot 1 — board no-durations: no shot duration resolves (no dur_s/window_s/t_start pair) — the runtime sum is undecidable
- **A1** `total_undecidable` ADVISORY · `storyboard_shot_budget_examples/defective.json` board 2 shot 2 — board no-declared-total: shots sum to 12.00s but no declared runtime resolves — parity undecidable
- **A2** `shot_overlong` ADVISORY · `storyboard_shot_budget_examples/defective.json` board 2 shot 0 — hook: shot runs 12.00s, over the 6.0s explainer rhythm cap
- **A1** `total_undecidable` ADVISORY · `storyboard_shot_budget_examples/defective.json` board 3 shot 3 — board no-shot-list: no non-empty shot list under shot_list/scenes/shots — the runtime sum is undecidable
- **C2** `text_line_over_cpl` ERROR · `video-storyboard-mcp-reliability-30s.json` board 0 shot 2 — measured impact: longest on_screen line is 45 chars, over the 42 characters-per-line cap
- **A2** `shot_overlong` ADVISORY · `video-storyboard-mcp-reliability-30s.json` board 0 shot 1 — mechanism: shot runs 8.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboard-mcp-reliability-30s.json` board 0 shot 2 — measured impact: shot runs 9.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboard-mcp-reliability-30s.json` board 0 shot 3 — proof close: shot runs 7.00s, over the 6.0s explainer rhythm cap
- **A3** `shot_count_low` ADVISORY · `video-storyboard-mcp-reliability-30s.json` board 0 shot 0 — board mcp-reliability: 4 shots over 30.00s = 7.50s average cut, under the 6-shot 30s convention (3-5s per visual)
- **C2** `text_line_over_cpl` ERROR · `video-storyboard-phd-compliance-30s.json` board 0 shot 2 — measured impact: longest on_screen line is 45 chars, over the 42 characters-per-line cap
- **A2** `shot_overlong` ADVISORY · `video-storyboard-phd-compliance-30s.json` board 0 shot 1 — mechanism: shot runs 8.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboard-phd-compliance-30s.json` board 0 shot 2 — measured impact: shot runs 9.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboard-phd-compliance-30s.json` board 0 shot 3 — proof close: shot runs 7.00s, over the 6.0s explainer rhythm cap
- **A3** `shot_count_low` ADVISORY · `video-storyboard-phd-compliance-30s.json` board 0 shot 0 — board phd-compliance: 4 shots over 30.00s = 7.50s average cut, under the 6-shot 30s convention (3-5s per visual)
- **C2** `text_line_over_cpl` ERROR · `video-storyboard-rag-grounding-30s.json` board 0 shot 1 — mechanism: longest on_screen line is 43 chars, over the 42 characters-per-line cap
- **C2** `text_line_over_cpl` ERROR · `video-storyboard-rag-grounding-30s.json` board 0 shot 2 — measured impact: longest on_screen line is 43 chars, over the 42 characters-per-line cap
- **A2** `shot_overlong` ADVISORY · `video-storyboard-rag-grounding-30s.json` board 0 shot 1 — mechanism: shot runs 8.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboard-rag-grounding-30s.json` board 0 shot 2 — measured impact: shot runs 9.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboard-rag-grounding-30s.json` board 0 shot 3 — proof close: shot runs 7.00s, over the 6.0s explainer rhythm cap
- **A3** `shot_count_low` ADVISORY · `video-storyboard-rag-grounding-30s.json` board 0 shot 0 — board rag-grounding: 4 shots over 30.00s = 7.50s average cut, under the 6-shot 30s convention (3-5s per visual)
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 0 shot 1 — mechanism: shot runs 8.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 0 shot 2 — measured impact: shot runs 9.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 0 shot 3 — proof close: shot runs 7.00s, over the 6.0s explainer rhythm cap
- **A3** `shot_count_low` ADVISORY · `video-storyboards-30s.json` board 0 shot 0 — board cs21: 4 shots over 30.00s = 7.50s average cut, under the 6-shot 30s convention (3-5s per visual)
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 1 shot 1 — mechanism: shot runs 8.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 1 shot 2 — measured impact: shot runs 9.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 1 shot 3 — proof close: shot runs 7.00s, over the 6.0s explainer rhythm cap
- **A3** `shot_count_low` ADVISORY · `video-storyboards-30s.json` board 1 shot 1 — board cs22: 4 shots over 30.00s = 7.50s average cut, under the 6-shot 30s convention (3-5s per visual)
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 2 shot 1 — mechanism: shot runs 8.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 2 shot 2 — measured impact: shot runs 9.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 2 shot 3 — proof close: shot runs 7.00s, over the 6.0s explainer rhythm cap
- **A3** `shot_count_low` ADVISORY · `video-storyboards-30s.json` board 2 shot 2 — board cs23: 4 shots over 30.00s = 7.50s average cut, under the 6-shot 30s convention (3-5s per visual)
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 3 shot 1 — mechanism: shot runs 8.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 3 shot 2 — measured impact: shot runs 9.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 3 shot 3 — proof close: shot runs 7.00s, over the 6.0s explainer rhythm cap
- **A3** `shot_count_low` ADVISORY · `video-storyboards-30s.json` board 3 shot 3 — board cs24: 4 shots over 30.00s = 7.50s average cut, under the 6-shot 30s convention (3-5s per visual)
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 4 shot 1 — mechanism: shot runs 8.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 4 shot 2 — measured impact: shot runs 9.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 4 shot 3 — proof close: shot runs 7.00s, over the 6.0s explainer rhythm cap
- **A3** `shot_count_low` ADVISORY · `video-storyboards-30s.json` board 4 shot 4 — board cs25: 4 shots over 30.00s = 7.50s average cut, under the 6-shot 30s convention (3-5s per visual)
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 5 shot 1 — mechanism: shot runs 8.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 5 shot 2 — measured impact: shot runs 9.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 5 shot 3 — proof close: shot runs 7.00s, over the 6.0s explainer rhythm cap
- **A3** `shot_count_low` ADVISORY · `video-storyboards-30s.json` board 5 shot 5 — board cs26: 4 shots over 30.00s = 7.50s average cut, under the 6-shot 30s convention (3-5s per visual)
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 6 shot 1 — mechanism: shot runs 8.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 6 shot 2 — measured impact: shot runs 9.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 6 shot 3 — proof close: shot runs 7.00s, over the 6.0s explainer rhythm cap
- **A3** `shot_count_low` ADVISORY · `video-storyboards-30s.json` board 6 shot 6 — board cs27: 4 shots over 30.00s = 7.50s average cut, under the 6-shot 30s convention (3-5s per visual)
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 7 shot 1 — mechanism: shot runs 8.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 7 shot 2 — measured impact: shot runs 9.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 7 shot 3 — proof close: shot runs 7.00s, over the 6.0s explainer rhythm cap
- **A3** `shot_count_low` ADVISORY · `video-storyboards-30s.json` board 7 shot 7 — board cs28: 4 shots over 30.00s = 7.50s average cut, under the 6-shot 30s convention (3-5s per visual)
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 8 shot 1 — mechanism: shot runs 8.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 8 shot 2 — measured impact: shot runs 9.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 8 shot 3 — proof close: shot runs 7.00s, over the 6.0s explainer rhythm cap
- **A3** `shot_count_low` ADVISORY · `video-storyboards-30s.json` board 8 shot 8 — board cs30: 4 shots over 30.00s = 7.50s average cut, under the 6-shot 30s convention (3-5s per visual)
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 9 shot 1 — mechanism: shot runs 8.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 9 shot 2 — measured impact: shot runs 9.00s, over the 6.0s explainer rhythm cap
- **A2** `shot_overlong` ADVISORY · `video-storyboards-30s.json` board 9 shot 3 — proof close: shot runs 7.00s, over the 6.0s explainer rhythm cap
- **A3** `shot_count_low` ADVISORY · `video-storyboards-30s.json` board 9 shot 9 — board cs32: 4 shots over 30.00s = 7.50s average cut, under the 6-shot 30s convention (3-5s per visual)

*192 sources → 7 audited / 185 skipped; 10 errors, 64 advisories.*
