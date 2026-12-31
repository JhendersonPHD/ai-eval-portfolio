# Architecture — CLI Gates → JSON → Interactive Labs

**Author:** Jonathon Henderson, PhD — AI Evaluation & Agentic Reliability Engineering
**Status:** Static, offline, stdlib-only. No server, no build step, no network
at runtime. This page describes the dataflow as it exists in the repo today.

## Dataflow

```mermaid
flowchart LR
    subgraph CLI["Tier-1 / Tier-2 gate CLIs — site/oss-tools/"]
        G1["wilson_ci_gate.py"]
        G2["mcnemar_gate.py / fisher_exact_gate.py"]
        G3["ece_gate.py / brier_gate.py / kappa_gate.py"]
        G4["benchmark_card_gate.py"]
        G5["18 *_gate.py total"]
    end
    subgraph OUT["Machine-readable outputs"]
        J1["--json: strict JSON<br/>allow_nan=False, exit 0/1/2"]
        J2["--demo: pinned example output"]
        J3["text summary: counts + numbers only<br/>(zero-leak, no raw samples)"]
    end
    subgraph TEST["pytest pins — tests/"]
        T1["test_benchmark_card_lab.py<br/>498 passed / 14/14 harnesses"]
        T2["test_agent_eval_forensics.py<br/>8/8 cases, naive 0/8"]
        T3["test_lab_contrast_w443.py<br/>WCAG ratios from real CSS"]
        T4["test_zero_external_cdn_w444.py<br/>zero remote resources"]
    end
    subgraph LAB["Interactive labs — site/ (static HTML + JS)"]
        L1["agent-eval-forensics-lab.html<br/>CASES embedded inline in JS"]
        L2["llm-serving-roofline-lab.html<br/>fixtures embedded inline in JS"]
        L3["eval-tier-cards.html<br/>static tier comparison"]
        L4["benchmark-card lab<br/>renders pinned gate output"]
    end
    subgraph STAGE["Upstream staging"]
        S1["oss-contrib-staging/mlflow-20827/<br/>8 deterministic Tier-1 scorers, 22 tests"]
    end

    G1 --> J1
    G2 --> J1
    G3 --> J1
    G4 --> J1
    G5 --> J1
    G1 --> J2
    G4 --> J2
    G1 --> J3
    J1 --> T1
    J1 --> T4
    J2 --> T1
    J1 --> L4
    T1 --> L4
    T2 --> L1
    T3 --> L1
    T3 --> L2
    T4 --> L1
    T4 --> L2
    T4 --> L3
    S1 --> G5
```

## How the pieces fit

- **Gate CLIs are the source of truth.** Each `site/oss-tools/*_gate.py` is a
  stdlib-only Python program: `--demo` prints a pinned example, `--json`
  emits strict JSON (`allow_nan=False`, never `NaN`/`Infinity`), and the exit
  code is `0` pass, `1` fail, `2` usage error. Output is zero-leak by design:
  counts and numbers only, never raw samples.
- **JSON is the contract.** Labs and tests consume gate output as JSON or as
  pinned demo text. Nothing in the site fetches anything at runtime — the
  zero-external-CDN policy (`tests/test_zero_external_cdn_w444.py`) enforces
  that no `script`/`link`/`img`/`iframe` loads a remote URL.
- **Labs embed curated fixtures inline.** The forensics lab's `CASES` array
  and the roofline lab's fixtures live directly in their JS files, so the
  pages work from `file://` with no server. Pytest pins the embedded data
  against the gate outputs (forensics: 8/8 caught, naive 0/8, 1.4–4.2 ms).
- **Tests are the glue.** Every lab claim has a pin: benchmark card
  (498 passed, 14/14 harnesses), contrast (WCAG ratios computed from the
  real CSS custom properties), CDN policy, and URL-state roundtrips.
- **Upstream staging is separate.** `oss-contrib-staging/mlflow-20827/`
  holds 8 deterministic Tier-1 scorers (22 tests) staged for mlflow/mlflow
  #20827; it is not yet a filed PR.

## Invariants

1. No runtime network: zero remote resources, zero `fetch`, zero `import()`.
2. No build step: static HTML + JS + CSS only; `file://` works.
3. Deterministic: same input → same JSON, same exit code, every run.
4. Zero-leak: gate output contains counts and numbers only.
5. Tests pin every public claim; a claim without a test is not published.

## Verify

```bash
python3 -m pytest tests/test_benchmark_card_lab.py tests/test_agent_eval_forensics.py \
  tests/test_lab_contrast_w443.py tests/test_zero_external_cdn_w444.py -q
python3 site/oss-tools/wilson_ci_gate.py --demo --json
```

Both run offline, deterministically, with no API keys.
