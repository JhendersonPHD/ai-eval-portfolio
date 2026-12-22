# VexPivot Eval Portfolio — Case-Study Digest

*3 studies — generated offline by tools/case_study_digest.py*

## Adversarial Guardrail Taxonomy, Multi-Hop RAG Conflict Entailment & Bounded Live Probe Replay

*Source: adversarial-guardrail-rag-eval.html*

Deterministic offline five-channel injection guardrail suite (30 cases), content-aware multi-hop RAG conflict entailment scorer (5 cases, 9 sentences), and frozen replay of a 12-prompt live Qwen4-35B-A3B behavioral probe exposing quoted-refusal canary false positives and thinking-budget truncation.

**Links**

- [JHAI Evaluation](index.html)
- [Home](index.html)
- [Proof Matrix](proof-matrix.html)
- [Playground](playground.html?case=cs35)
- [Architecture](architecture.html)
- [5-Day Audit](audit.html)
- [case-study-35-adversarial-guardrail-rag-eval.md](https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/case-studies/case-study-35-adversarial-guardrail-rag-eval.md)
- [runs/adversarial-guardrail-rag-eval/](https://github.com/JhendersonPHD/ai-eval-portfolio/tree/main/runs/adversarial-guardrail-rag-eval)
- [CS 33 — Guardrail Injection Precision-Recall](adversarial-prompt-multimodal-injection-guardrail-precision-recall.html)
- [CS 34 — Citation-Entailment Pareto](citation-entailment-pareto.html)
- [Template 05 — OWASP Agentic Red-Team & Release Gates](https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/05-owasp-agentic-redteam-and-release-gates.md)
- [On-Site Enterprise Playbook — Part 5](https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/onsite-enterprise-ai-eval-practice.md#part-5-safety-release-gates)
- [Published Linked Index](https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/INDEX.md#case-study-matrix)
- [Template 06 — 2-Week SOW](https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/06-onsite-2week-sow-and-day10-handover.md)
- [5-Day Remote Audit](audit.html)
- [1-Page Mutual SOW](audit-sow.html)
- [Sample Day-5 Readout](audit-sample-deliverable.html)
- [Proof Matrix (CS 35)](proof-matrix.html?study=cs-35)
- [Playground](playground.html)

---

## Multi-Hop Search/RAG Citation Entailment: Does More Retrieval Depth Buy Answer Accuracy?

*Source: citation-entailment-pareto.html*

Deterministic offline benchmark scoring citation entailment — precision, recall, unsupported-claim hallucination rate and graded accuracy — over 4 cached search/RAG queries (32 passages, 24 claims) at every retrieval depth d=1..8, with the accuracy-latency-token Pareto frontier under an assumed cost model.

**Links**

- [JHAI Evaluation](index.html)
- [Home](index.html)
- [Proof Matrix](proof-matrix.html)
- [Playground](playground.html?case=cs34)
- [Architecture](architecture.html)
- [5-Day Audit](audit.html)
- [case-study-34-citation-entailment-pareto.md](https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/case-studies/case-study-34-citation-entailment-pareto.md)
- [runs/citation-entailment-pareto/](https://github.com/JhendersonPHD/ai-eval-portfolio/tree/main/runs/citation-entailment-pareto)
- [Template 04 — Pareto & Agentic CUA Harness Spec](https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/04-pareto-agentic-cua-harness-spec.md)
- [On-Site Enterprise Playbook — Part 4](https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua)
- [Published Linked Index](https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/INDEX.md#case-study-matrix)
- [Template 06 — 2-Week SOW](https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/06-onsite-2week-sow-and-day10-handover.md)
- [5-Day Remote Audit](audit.html)
- [1-Page Mutual SOW](audit-sow.html)
- [Sample Day-5 Readout](audit-sample-deliverable.html)
- [Proof Matrix (CS 34)](proof-matrix.html?study=cs-34)
- [Playground](playground.html)

---

## Building a Negative-Enriched Golden Set and Wiring It Into a Runnable Gate

*Source: golden-set-construction.html*

A 45-case golden set (23 positive / 21 reject, every label validated independently of the judge by ArcFace cosine, zero overlap) wired into a DeepEval gate whose pass threshold is derived from measured variance — 0.1611, not a typed 0.0.

**Links**

- [← All case studies](index.html)
- [Proof matrix](proof-matrix.html)
- [Playground](playground.html)
- [Interview mode](interview-mode.html)
- [5-Day Audit](audit.html)
- [Template 02 — Golden-Set Curation & Wilson CI Gate](https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/02-golden-set-curation-and-wilson-gate.md)
- [On-Site Enterprise AI Evaluation Practice Playbook (Part 2 — Proprietary Data Golden-Set Curation)](https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/onsite-enterprise-ai-eval-practice.md#part-2-golden-sets)
- [Published Linked Index (CS 01–CS 26)](https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/INDEX.md#case-study-matrix)
- [5-Day Remote AI Eval Audit](audit.html)
- [1-Page Mutual SOW](audit-sow.html)
- [Sample Day-5 Readout](audit-sample-deliverable.html)
- [2-Week On-Site SOW Template](https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main/docs/templates/06-onsite-2week-sow-and-day10-handover.md)
- [← back](index.html)
