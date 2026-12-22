# CUA multi-tab context-switch confusion report — Wave 286

_Generated 2026-12-22T21:37:35+00:00 from `cua_multi_tab_context_switch_example.jsonl` — schema `l3-portfolio/cua-multi-tab-context-switch/v1`._

## Summary

3 sessions (6 actions, 2 wrong-tab attempts); overall wrong rate 33.3%, mean recovery latency 0.500s over 1 recovered (1 unrecovered); budget wrong rate <= 25.0% and unrecovered == 0; session success rate 66.7%.

## Session census

| session | task | tabs | actions | wrong | wrong rate | recovered | unrecovered | mean latency s | outcome |
|---|---|---|---|---|---|---|---|---|---|
| s1 | checkout-form | t0,t1 | 2 | 0 | 0.0% | 0 | 0 | 0.000 | yes |
| s2 | research-compare | t0,t1,t2 | 2 | 1 | 50.0% | 1 | 0 | 0.500 | NO |
| s3 | support-ticket | t0,t1 | 2 | 1 | 50.0% | 0 | 1 | 0.000 | NO |

## Confusion pairs (intent -> actual)

| intent -> actual | attempts |
|---|---|
| t0 -> t1 | 2 |

**VERDICT: FAIL** — s2 wrong rate 0.5 > 0.25; s3 wrong rate 0.5 > 0.25; s3 unrecovered 1 > 0.

## Over-budget sessions

- **s2** (research-compare): wrong rate 50.0% vs max 25.0%.
- **s3** (support-ticket): wrong rate 50.0% vs max 25.0%; 1 unrecovered wrong-tab attempt(s).

## Laws

- ORDER: sessions by session_id; events keep file order within a session; input line order irrelevant.
- WRONG-TAB: an action with tab != intent_tab is a wrong-tab attempt; per-session wrong_rate = wrong / actions (3dp; zero action sessions rate 0.0).
- CONFUSION: off-diagonal (intent -> actual) pair counts across all sessions, pairs sorted alphabetically.
- RECOVERY: first LATER activate-on-intent_tab event after the attempt; latency = ts(recovery) - ts(attempt), 3dp; no such event -> unrecovered; mean_recovery_latency = latency-sum / recovered (3dp; 0.0 when nothing recovered).
- BUDGET: per session: within iff wrong_rate <= 0.25 AND unrecovered == 0 (boundaries PASS).
- VERDICT: PASS iff EVERY session within budget; one reason per failed session-law, sessions alphabetical.
- VALIDATION: rc 3 on bad JSON, missing/blank/duplicate session_id, missing/blank/non-str task_id, empty tabs/events, undeclared tabs, non-bool success, step non-int (bools fail) or not strictly increasing, ts non-number or negative, bad kind, action missing intent_tab or non-bool ok.
- GATE: --fail-on-mean-latency N -> rc 4 when overall mean_recovery_latency > N; N < 0 -> rc 3; rc 4 precedes the verdict rc.
- DETERMINISM: two runs are byte-identical; the --json envelope carries md_sha256 bound to the MD bytes.
- ZERO-HTTP: no URL scheme anywhere in this report.

## Citations (verified live via search_hub; scheme-less by law)

- github.com/microsoft/vscode/issues/351667 (background-agent tabs landing in the wrong window)
- surfs.dev speculative execution for browser agents (tab-level isolation vs context-switch latency)
- perplexityaimagazine.com Comet browser features (multi-tab AI browser context)
- lifetips.alibaba.com Firefox tab management (context-switching latency evidence)
