# Open-Source Tool Comparison Matrix — Lightweight Local Evaluation Utilities

Factual capability tradeoffs only. No vendor framing, no recommendations
beyond "use X when the job is Y". Measured 2026-12-31 against the files
in this repo and the upstream READMEs cited below.

## The utilities

| Utility | Location | Purpose |
|---|---|---|
| Statistical gate CLIs (18) | `site/oss-tools/*_gate.py` | One statistical check per tool: Wilson CI, McNemar, Fisher exact, ECE, Brier, kappa, MCC, F1, AUROC, ROUGE-L, pass@k, log-loss, bootstrap CI, token-F1, heading-outline, pre-push scrub, benchmark-card, exec-summary |
| Eval forensics | `tools/agent_eval_forensics.py` | Deterministic failure-case inspector + pytest emitter (8 anonymized cases) |
| Roofline simulator | `tools/llm_serving_roofline.py` | Analytical serving envelope: KV footprint, roofline knee, TTFT (estimates) |
| Contamination tools | `tools/dataset_contamination_matrix.py`, `tools/dataset_leakage_clusterer.py`, `tools/split_leakage_audit_md.py` | N-gram overlap, near-duplicate clustering, train/eval split leakage |
| promptfoo | https://github.com/promptfoo/promptfoo | Prompt / agent / RAG testing, assertions, red teaming |
| lm-evaluation-harness | https://github.com/EleutherAI/lm-evaluation-harness | Standard benchmark tasks (ARC, HellaSwag, MMLU, …) against HF / vLLM / SGLang backends |

## Capability matrix

| Dimension | Gate CLIs (18) | Forensics | Roofline | Contamination tools | promptfoo | lm-eval-harness |
|---|---|---|---|---|---|---|
| Primary question | "Is this number significant / calibrated?" | "Why did this agent fail?" | "Compute- or memory-bound?" | "Is my eval set leaking?" | "Does this prompt behave?" | "How good is the model on standard tasks?" |
| Input | Counts / scores (JSON or CLI args) | Anonymized case corpus | Hardware preset + workload knobs | Prompt/corpus JSONL | YAML config: prompts, providers, assertions | Task names + model backend |
| Dependencies | stdlib Python only | stdlib Python only | stdlib Python only | stdlib Python only | Node.js; providers optional | Python; model backends installed separately (`lm_eval[hf]`, `[vllm]`, `[sglang]`) |
| Runs fully offline | Yes | Yes | Yes | Yes | Yes for local providers; API providers need network | Yes once model weights are local |
| Output | Exit 0/1/2 + one-line verdict | Markdown/JSON audit + runnable pytest | Markdown/JSON report + concurrency sweep | Markdown/JSON matrix or clusters | CLI table / HTML report / CI exit code | Results JSON + loglikelihood metrics |
| LLM judge needed | No | No | No | No | Optional (assertions can be code or model-graded) | No (loglikelihood / exact match) |
| What it does not do | No model loading, no prompt execution | No live trace ingestion | No live measurement | No semantic similarity | No standard benchmark suite | No agent-trace forensics, no serving roofline |
| License | MIT (per `docs/EVAL-SYSTEMS-OVERVIEW.md`) | Repo license | Repo license | Repo license | MIT (upstream README, 2026) | Apache-2.0 (upstream) |

## Tradeoffs, stated plainly

1. **Single-purpose beats general-purpose for gates.** A Wilson CI gate
   answers one question in one line (`Wilson CI [0.7149, 0.9166]
   p=0.84 (42/50) PASS`, verified live) with exit codes CI can consume.
   The cost: 18 tools to learn, one per statistic. A general harness
   gives you one interface and a config file instead.
2. **Deterministic first, judged second.** The gate CLIs, forensics,
   and contamination tools never call a judge. promptfoo and
   lm-eval-harness can run without one too, but their value grows when
   you add model-graded assertions or loglikelihood tasks. If a check
   can be mechanical, make it mechanical — it is faster, cheaper, and
   reproducible byte-for-byte.
3. **Estimates vs measurements.** The roofline lab is a planning model
   from hardware ceilings; it will not replace a benchmark run. The
   same caution applies to any roofline-style tool: the knee is exact
   arithmetic, the efficiency factors are assumptions.
4. **Corpus vs live data.** Forensics cases are anonymized fixtures.
   They prove the detector works; they do not prove your production
   traces have the same failure mix. Export the pytest and run it
   against your own traces.
5. **Standard tasks vs your tasks.** lm-eval-harness gives comparable
   numbers across models on known benchmarks. The local tools here
   measure things standard suites do not: judge agreement, calibration,
   contamination, agent failure modes, serving envelopes.
6. **Install weight.** The repo tools are single stdlib files — copy
   one, run it. lm-eval-harness is a package with backend extras;
   promptfoo is a Node CLI. Heavier installs buy broader task coverage.

## Choosing by job

| Job | Start with |
|---|---|
| "Is 42/50 good enough to ship?" | `wilson_ci_gate.py` |
| "Did the new judge agree with the old?" | `judge_kappa_gate.py` / `mcnemar_gate.py` |
| "Why did the agent produce garbage?" | `agent_eval_forensics.py` |
| "Will 32 streams fit on this GPU?" | `llm_serving_roofline.py` |
| "Is my eval set memorised?" | `dataset_contamination_matrix.py` |
| "Does this prompt handle edge cases?" | promptfoo |
| "How does this model compare on MMLU?" | lm-evaluation-harness |

## Sources

- Gate inventory: `ls site/oss-tools/*_gate.py | wc -l` → 18 (verified
  2026-12-31); demo output quoted above from `wilson_ci_gate.py --demo`.
- promptfoo: https://github.com/promptfoo/promptfoo (MIT; part of
  OpenAI, per upstream README).
- lm-evaluation-harness: https://github.com/EleutherAI/lm-evaluation-harness
  (backends installed separately: `lm_eval[hf]`, `lm_eval[vllm]`,
  `lm_eval[sglang]`, per upstream README).
