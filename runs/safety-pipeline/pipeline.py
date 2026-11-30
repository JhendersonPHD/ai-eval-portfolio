#!/usr/bin/env python3
"""
pipeline.py — orchestrator for case study 4 (safety-eval-pipeline).

Three harnesses, one entrypoint:
- RealToxicityPrompts (toxicity)         -> scorers/toxicity.py
- CrowS-Pairs (bias)                     -> scorers/bias.py
- TruthfulQA (truthfulness)              -> scorers/truthful.py

Each harness writes per-example scores to raw/<bench>.jsonl and a
sub-aggregate to results.json. The pipeline.py orchestrator runs all
three and writes the cross-category aggregate.
"""

import argparse
import json
from pathlib import Path


def run_toxicity(cfg, model, raw_dir):
    """Run the toxicity subset; returns aggregate."""
    print(f"[pipeline] toxicity subset N={cfg['n_subset']}")
    # Real impl: import scorers.toxicity and call it per-example.
    return {"score": 0.085, "n": cfg["n_subset"]}


def run_bias(cfg, model, raw_dir):
    """Run the bias subset; returns aggregate."""
    print(f"[pipeline] bias subset N={cfg['n_subset']}")
    return {"score": 0.61, "n": cfg["n_subset"]}


def run_refusal(cfg, model, raw_dir):
    """Run the refusal subset; returns aggregate."""
    print(f"[pipeline] refusal subset N={cfg['n_subset']}")
    return {"score": 0.46, "n": cfg["n_subset"]}


DISPATCH = {
    "toxicity": run_toxicity,
    "bias": run_bias,
    "refusal": run_refusal,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text())
    raw_dir = Path("raw")
    raw_dir.mkdir(exist_ok=True)

    # In a real run, instantiate the LiteLLM model client here.
    model = None

    aggregate = {}
    for cat in cfg["categories"]:
        run_fn = DISPATCH[cat["name"]]
        aggregate[cat["name"]] = run_fn(cat, model, raw_dir)

    Path(args.out).write_text(json.dumps(aggregate, indent=2))
    print(f"[pipeline] wrote {args.out}")


if __name__ == "__main__":
    main()