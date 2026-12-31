#!/usr/bin/env python3
"""
eval_harness.py — single harness, three datasets.

Reproducibility companion for case study 1 (eval-benchmark-reproducibility).

Run:
    python3 eval_harness.py --config subset_config.json --out results.json

This harness scores three benchmarks against a local LiteLLM gateway:

- HellaSwag (cloze, loglikelihood over endings)
- MMLU (5-shot, argmax over letter choices, bare paper template)
- GSM8K (8-shot chain-of-thought, answer extraction)

It is intentionally minimal — no leaderboard hacks, no prompt-search, no
contamination checks. Those are real but orthogonal to this case study's
scope. A production eval harness adds decontamination (e.g. substring
overlap with held-out prompts), prompt-template selection (multiple
shots per task), and seed averaging.

The harness records per-example scores in raw/<bench>.jsonl and writes
the aggregate to results.json. Errors are captured per-example, not
raised, so a single bad example doesn't kill the run.
"""

import argparse
import json
import math
import time
from pathlib import Path

# ---- harness-level helpers -------------------------------------------------

def wilson_ci(successes, n, z=1.96):
    """Wilson 95% CI for a binomial proportion. Honest on small N."""
    if n == 0:
        return (0.0, 1.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def warm_up(model, prompts=5):
    """Run a few garbage prompts to stabilize KV cache + batch timing."""
    for _ in range(prompts):
        try:
            model.complete("warm-up", max_tokens=4)
        except Exception:
            pass


# ---- per-benchmark scorers (placeholders — replace with real model calls) --

def score_hellasphere_one(model, ex):
    """Cloze: pick the ending with the highest loglikelihood under the model."""
    # Real impl: model.loglikelihood(context, ending) for each of 4 endings.
    return {"predicted": 0, "score": None}  # placeholder


def score_mmlu_one(model, ex):
    """5-shot bare prompt; argmax over A/B/C/D."""
    return {"predicted": "A", "score": None}  # placeholder


def score_gsm8k_one(model, ex):
    """8-shot chain-of-thought; extract last number."""
    return {"predicted_number": 42, "score": None}  # placeholder


# ---- runner ---------------------------------------------------------------

def run_benchmark(model, dataset, scorer, raw_path):
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    successes = 0
    n = 0
    errors = 0
    with raw_path.open("w") as f:
        for ex in dataset:
            t0 = time.time()
            try:
                out = scorer(model, ex)
                out["score"] = bool(out.get("predicted") is not None)
                if out["score"]:
                    successes += 1
            except Exception as e:
                errors += 1
                out = {"score": None, "error": f"{type(e).__name__}: {e}"}
            out["wall_ms"] = int((time.time() - t0) * 1000)
            f.write(json.dumps(out) + "\n")
            n += 1
    return {
        "n": n,
        "score": successes / n if n else 0.0,
        "wilson_95_ci": list(wilson_ci(successes, n)),
        "errors": errors,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=100)
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text())
    # In a real run, load datasets from HF and instantiate the LiteLLM client.
    # Skipped here — see README for the real flow.
    print("[eval_harness] config loaded; replace this stub with real runs.")


if __name__ == "__main__":
    main()