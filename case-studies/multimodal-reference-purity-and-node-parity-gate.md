# Case Study 18 — Multimodal Reference-Sheet Purity & Distributed Node-Parity Gate

**Audience:** AI Evaluation Engineer / Multimodal Systems / Distributed Inference Infrastructure hiring managers
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-12-04
**Repo path:** `case-studies/multimodal-reference-purity-and-node-parity-gate.md`
**Artifact path:** `runs/multimodal-reference-node-parity/` — `eval_reference_node_parity.py`, `results.json`, `raw/reference_sheet_purity.jsonl`, `raw/node_parity_dispatch.jsonl`, 5 pytest tests

> **Sanitization note:** 100% Enterprise SFW, stdlib-only, deterministic (`seed=42`). Modeled strictly as an Enterprise Synthetic Presenter & Localization Video Pipeline (`Worker A..D`, `Presenter Pack P1..P3`); zero private IPs, hostnames, personal names, or credentials appear anywhere in the repository.

---

## Context — two silent corruption modes in distributed multimodal video pipelines

In an enterprise synthetic-presenter and localization video pipeline, two silent failure modes degrade rendered outputs without raising HTTP or worker exceptions:

1. **Reference conditioning-sheet cross-identity & alias contamination:** Multi-panel presenter conditioning sheets (4 reference angles per presenter pack) can accidentally mix a secondary presenter panel, a split gallery alias, or a low-resolution composite bleed. A naive sheet-level gate (`naive_single_centroid`) averages the 4 panel embeddings into a single centroid before thresholding — so 3 clean panels (`~0.91`) mathematically mask 1 intruder panel (`~0.56`) and push the sheet average above `0.78`.
2. **Distributed GPU worker custom-operator & pack-registry drift:** Across a heterogeneous render cluster (`Worker A..D`), a worker missing a required custom graph operator (`lip_sync_refiner_v2` on `Worker C`) or holding a stale/missing presenter pack (`P2` hash mismatch / missing `P3` on `Worker D`) can silently fall back to unmodified pass-through frames instead of failing fast. Blind round-robin dispatch routes `41.7%` of jobs into silent corruption.

---

## Methodology — two controlled offline experiments

`eval_reference_node_parity.py` executes both experiments deterministically (`seed=42`, stdlib only, `<0.5 s` on any fresh `git clone`):

| Experiment | Corpus | Baselines vs Shipped Gates |
|---|---|---|
| **A. Reference-Sheet Purity** | `96` 4-panel presenter conditioning sheets (`48` pure + `48` contaminated: `single_panel_intruder`, `split_gallery_alias`, `low_res_composite_bleed`, `mirror_occluded_swap`) | `naive_single_centroid` (`mean_cos >= 0.78`) vs `per_panel_alias_aware_embedding_gate` (`min_panel_cos >= 0.78`, single canonical alias group, `min_sharpness >= 0.60`) |
| **B. Distributed Node-Parity Dispatch** | `120` localization render jobs across `Worker A..D` for `Presenter Pack P1..P3` | `blind_round_robin_dispatch` vs `preflight_object_info_and_hash_parity_gate` (`/object_info` operator manifest + canonical pack SHA-256 parity check before dispatch) |

---

## Results — measured numbers from committed artifacts

### 1. Reference Conditioning-Sheet Purity (`96` multi-panel sheets)

| Purity Gate | Contamination Recall (`48`) | Pure FPR (`48`) | Overall Accuracy (`96`) | 95% Wilson CI |
|---|---:|---:|---:|---|
| **`naive_single_centroid`** | **25.00%** (`12/48`) | `0.00%` (`0/48`) | **62.50%** (`60/96`) | `[0.5251, 0.7153]` |
| **`per_panel_alias_aware_embedding_gate`** | **100.00%** (`48/48`) | **`0.00%`** (`0/48`) | **100.00%** (`96/96`) | `[0.9615, 1.0000]` |

- **Measured delta:** **`25.00% → 100.00%`** contamination recall (**`+75.00 pp`**) with **`0/48`** false rejections on pure presenter sheets.

### 2. Distributed Worker Node-Parity Dispatch (`120` render jobs)

| Dispatch Policy | Clean Render Yield | 95% Wilson CI | Silent Corrupted Renders | Silent Corruption Rate |
|---|---:|---|---:|---:|
| **`blind_round_robin_dispatch`** | **58.33%** (`70/120`) | `[0.4939, 0.6676]` | **50** | `41.67%` |
| **`preflight_object_info_and_hash_parity_gate`** | **100.00%** (`120/120`) | `[0.9690, 1.0000]` | **0** | **`0.00%`** |

- **Measured delta:** **`50 → 0`** silent corrupted renders (`41.67% → 0.00%`, **`+41.67 pp`** clean-render yield) by quarantining drifted `Worker C` (missing custom operator) and `Worker D` (stale `P2` hash / missing `P3` asset) prior to dispatch.

---

## Artifact — paths and reproduction

```
runs/multimodal-reference-node-parity/
├── README.md
├── eval_reference_node_parity.py     # stdlib-only deterministic harness (<0.5s)
├── results.json                      # purity + node-parity tables & CIs
├── test_reference_node_parity.py     # 5 offline pytest tests
└── raw/
    ├── reference_sheet_purity.jsonl  # 96 multi-panel presenter sheets
    └── node_parity_dispatch.jsonl    # 120 distributed worker dispatch records
```

Reproduce offline (no key, no network, no GPU, `< 0.5 s`):

```bash
python3 runs/multimodal-reference-node-parity/eval_reference_node_parity.py
pytest runs/multimodal-reference-node-parity/test_reference_node_parity.py -v
```

`raw_sha256: 6456080e09ec`

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 05 — OWASP Agentic Red-Team & Release Exit Gates](../docs/templates/05-owasp-agentic-redteam-and-release-gates.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 5 — Safety, Adversarial Red-Teaming & Release Exit Criteria](../docs/onsite-enterprise-ai-eval-practice.md#part-5-safety-release-gates)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
