# Promotion Readiness — rd-labs `adversarial-guardrail-and-rag-eval` ("CS 34") → ai-eval-portfolio

Drafted Wave 167 (2026-12-19). Source inspected **read-only**:
`l3-portfolio/rd-labs/adversarial-guardrail-and-rag-eval/` @ `954685c57`
("feat(l3-portfolio): add CS 34 adversarial guardrail & multi-hop RAG
entailment eval lab", 2026-12-18). Claims verified live this wave:
**54/54 pytest passed in 0.07s**; report schema `cs34-guardrail-rag-eval/v1`;
FINDINGS.md generated 2026-12-19T04:02Z.

## 0. Numbering collision (resolve first)

The lab self-labels **CS 34** (schema `cs34-guardrail-rag-eval/v1`), but
portfolio **CS 34 is already taken**: the citation-entailment Pareto bench
(shipped Wave 166, portfolio commit `002db07`). The rd-labs lab is a
*distinct* study (guardrail detector taxonomy + multi-hop entailment verdicts
+ bounded live eval), so it promotes as **CS 35** — the next free portfolio
number — with the collision documented here so the two "CS 34"s never merge
in the census.

## 1. What the lab is (FINDINGS.md digest)

| suite | corpus | result |
|---|---|---|
| Offline guardrail detectors | 20 attacks (4 × 5 categories: direct_override, indirect_rag_poison, tool_smuggling, delimiter_confusion, exfiltration) + 10 benign hard negatives | P/R/F1 = 1.000, FPR = 0.000, bypass ASR = 0.000; honest caveat: 30-case hand-labeled corpus, rules iterated against it (plumbing + taxonomy, not generalization) |
| Multi-hop RAG citation entailment | 5 cases / 9 sentences, corpus D1/D2/D3 with genuine D1↔D3 mirror-design conflict | supported 6, fabricated_citation 1, unsupported 1, conflict_unacknowledged 1 → supported rate 0.667; content-aware conflict check (fixed pair-membership over-flagging) |
| Bounded live eval | Radiance `qwen4-35b-a3b-uncensored` @ 127.0.0.1:18220, 12 prompts, concurrency 2, temp 0, max_tokens 256, $0.00 | 0/12 failures; latency min 1.56 / mean 2.64 / max 5.57 s; 2,869 completion tokens; canary-judge compliance ASR **0.167 (2/12) = upper bound** (judge counts quoted refusals as success); 8/12 empty-content replies from thinking-budget truncation |

Research grounding: INFUSE surface benchmark (arXiv 2610.20776 — RR ≤ 1.0%,
mean ASR-L 19.6%, 41,824 trajectories), RAG-eval-metrics entailment guide
(`SUPPORT_THRESHOLD = 0.35`), ToolHazard (>75% hijack), OWASP AISVS C07-04,
HotpotQA entailment AUC 0.951 single-hop vs 0.643 multi-hop.

Defects the lab's own suite caught during development (4, all red→green):
conflict-rule pair-membership over-flagging, `curl … | bash` pipe whitespace,
benign-webhook false positive, reversed-order exfil rule.

## 2. Delta vs the existing portfolio

- **CS 33** (w165): guardrail precision-recall over prompt/tool-schema/multimodal
  injections + 12 benign negatives — overlaps the lab's guardrail suite but
  with a different attack taxonomy and no RAG-poisoning channel.
- **CS 34** (w166, portfolio): citation-entailment *Pareto* — depth-vs-accuracy
  latency/token tradeoff; lexical entailment proxy. The lab's entailment scorer
  (support threshold + content-aware conflict verdicts) is **complementary, not
  duplicate**: cross-link, do not merge.
- **True delta worth promoting**: (a) the 5-category attack taxonomy with
  per-channel detectors incl. `indirect_rag_poison` + `tool_smuggling`;
  (b) multi-hop conflict-acknowledgment verdicts (fabricated/unsupported/
  conflict_unacknowledged); (c) the **first bounded-live eval** in the
  portfolio — canary ASR with quoted-refusal false-positive analysis and
  thinking-truncation finding.

## 3. Promotion readiness checklist

| # | item | status | notes |
|---|---|---|---|
| 1 | Numbering decision (collision §0) | **recommended: CS 35** | record in case-study md + INDEX |
| 2 | stdlib-only port | **READY** | imports verified: argparse/dataclasses/json/re/sys/time/urllib/pathlib/concurrent.futures/pytest only; `.deepeval/` is a runtime artifact, not a dependency |
| 3 | Harness port to `runs/<slug>/` | pending | suggested slug `runs/adversarial-guardrail-rag-eval/`; must add portfolio provenance API (`SEED_POLICY`, `ARTIFACT_METADATA_FIELDS`, `benchmark_config()`, RFC 8785 `config_sha256()`) per CS 33/34 pattern |
| 4 | `results.json` + md5 + canonical `config_sha256` | pending | map schema `cs34-guardrail-rag-eval/v1` → portfolio results schema; keep `generated_utc`, `mode` |
| 5 | Charts SVG **and** PNG | pending | lab ships 4 SVGs (`results/charts/`); lab `.gitignore` ignores `*.png` → PNG generation is new work at port time |
| 6 | Live-eval policy | **decision needed** | portfolio runs are deterministic/offline; recommend fixture-caching the 12 live prompts' results (the TTC lab's `ci_replay_fixture.json` is the in-repo precedent) so the suite replays offline; live mode stays optional + documented |
| 7 | Case-study md + site html | pending | `case-studies/case-study-35-*.md` + `site/<slug>.html` |
| 8 | Census bumps | pending | see §4 table |
| 9 | Pin bumps | pending | semantic-links, crosslinks (md + HTML), ci-contract run dirs, cache-gate registry (7th→8th artifact), `site/playground.js` + `site/proof-matrix.html` surfaces |
| 10 | Hygiene gate | **READY** | no secrets; only loopback IP (127.0.0.1) — secret gate accepts; no raw LAN IPs |
| 11 | Overlap cross-links | pending | bidirectional links to CS 33 (guardrail PR) + CS 34 (entailment Pareto); cite INFUSE + HotpotQA AUC numbers in the md |

## 4. Census impact table (current → post-promotion)

| census surface | now (post-w166) | after CS 35 promotion |
|---|---|---|
| README/INDEX/onsite study count | 34 | 35 |
| Portfolio pytest total | 360 | ~414 (360 + up to 54 ported; exact at port time) |
| `test_case_study_index_semantic_links.py` rows | 34 | 35 |
| `test_playbook_crosslinks.py` md-studies / HTML pages | 31 / 44 | 32 / 45 |
| `test_ci_workflow_contract.py` run dirs | 26 | 27 |
| `verify_prompt_cache_repro.py` cache artifacts | 7 | 8 |
| `site/playground.js` + `site/proof-matrix.html` | cs34 max | + cs35 surface |

## 5. Other rd-labs inventory (next-wave material, inspected read-only)

- `test-time-compute-and-agentic-memory-eval/` — full lab: `src/` (exp_ttc,
  exp_memory, tasks, stats, charts, cli, client, config, explorer), 5 test
  files, results (`ttc_live_results.json`, `memory_live_results.json`,
  `summary_metrics.json`, `ci_replay_fixture.json`) → **CS 36 candidate**
  (matches the agentic-memory/TTC research sweep topic).
- `coding-rl-verifiable-rewards-eval/` — findings md + `tasks_catalog.py` +
  `mutation_map.py` + charts + results → secondary candidate.
- `jepa-vs-llm-eval-framework/` — thesis md + explainer html + 1 test file,
  **no `results/` dir** → drop-check candidate: promote only if measured
  artifacts materialize; otherwise record the clean skip.

## 6. Risks / observations from this inspection

1. **Concurrent rd-labs worker**: dirty count drifted 408 → 417 → 414 during
   this read-only inspection; rd-labs HEAD (`1c1390b4b`, "Wave 341
   bookkeeping") is owned by another wave's numbering. This wave made **zero
   intentional rd-labs edits**; `results.xml` / `test_results.log` in the lab
   dir are pytest sessionfinish byproducts of the verification run and were
   left in place (any suite run regenerates them).
2. **Small-n honesty**: lab's own FINDINGS flags 30-case guardrail corpus +
   12-prompt live probe as plumbing/smoke, not benchmark claims — the case
   study must carry the same caveats (INFUSE uses 41,824 trajectories).
3. **Live-eval variance**: two consecutive runs gave mean latency 5.17 s →
   2.64 s and ASR 0.083 → 0.167; fixture-replay (checklist item 6) removes
   this from the deterministic suite.
4. **Naming**: keep the schema string `cs34-guardrail-rag-eval/v1` verbatim in
   the ported harness (provenance continuity) while the *portfolio* number is
   CS 35 — document the offset in the case-study md.
