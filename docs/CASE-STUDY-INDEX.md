# AI-Eval Portfolio — Case-Study Index

Scannable map: study → headline metric → interactive tool → verify.
Metrics are only stated where a receipt exists in this repo; other rows
name the metric type and point at the artifact. Full detail lives in
the linked case-study file, not here.

Receipts and tier definitions: `docs/EVAL-SYSTEMS-OVERVIEW.md`.

| Study | Headline metric | Interactive tool | Verify |
|---|---|---|---|
| Multi-agent failure forensics | 8/8 cases caught in 1.4–4.2 ms; naive monitors 0/8 | `site/agent-eval-forensics-lab.html` | `python3 -m pytest tests/test_agent_eval_forensics.py -q` |
| Benchmark card lab | 498 pinned tests across 14/14 harnesses; Wilson 95% CI, pass@k | `site/benchmark-card-lab.html` | `python3 -m pytest tests/test_benchmark_card_lab.py -q` |
| Statistical gate CLIs | 18 MIT-licensed `*_gate.py` tools (Wilson, McNemar, Fisher, ECE, Brier, kappa, MCC, F1, AUROC, pass@k) | `site/oss-tools/` (run any `--demo`) | `ls site/oss-tools/*_gate.py \| wc -l` |
| LLM serving roofline & KV cache | Model-based roofline knee, KV footprint, TTFT curves (estimates, not live measurements) | `site/llm-serving-roofline-lab.html` | Open the lab; presets: NVFP4, DFlash-2, R9700-class, DGX-class |
| CUA grounding (CS 13) | Click hit rate 44.2% → 98.3% (+54.16 pp) with coordinate ruler + Set-of-Marks | `site/cua-grounding-lab.html` | `case-studies/vlm-computer-use-grounding.md` |
| Citation entailment Pareto (CS 34) | Retrieval depth vs answer accuracy; entailment Pareto frontier | `site/citation-entailment-pareto.html` | `case-studies/case-study-34-citation-entailment-pareto.md` |
| Guardrail injection precision–recall (CS 33) | Precision–recall on hard negatives (adversarial prompt + multimodal injection) | `site/adversarial-prompt-multimodal-injection-guardrail-precision-recall.html` | `case-studies/case-study-33-guardrail-injection-precision-recall.md` |
| Reproducing public eval benchmarks (CS 1) | Accuracy with 95% Wilson CI on held-out samples | `site/eval-benchmark-reproducibility.html` | `case-studies/eval-benchmark-reproducibility.md` |
| Multi-agent falsification gates (CS 11) | Deterministic state/disk-grounded gates vs silent hallucinations | `site/multi-agent-falsification-gates.html` | `case-studies/multi-agent-falsification-gates.md` |
| mlflow Tier-1 scorers (staged) | 8 deterministic scorers; 22 tests; gate mode skips LLM judges on structural failure | `../l3-portfolio/oss-contrib-staging/mlflow-20827/` | `python3 -m pytest ../l3-portfolio/oss-contrib-staging/mlflow-20827/tests/ -q` |

## Rules

- A metric without a receipt is a gap, not a claim — add the check
  before adding the number.
- Roofline outputs are estimates from stated hardware ceilings.
- Forensics traces are anonymized, synthetic engineering artifacts.
- Video explainers, VideoObject JSON-LD parity, and Core Web Vitals
  QA for remaining projects are tracked under
  `PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md`.
