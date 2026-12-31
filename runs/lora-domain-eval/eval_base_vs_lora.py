#!/usr/bin/env python3
"""
eval_base_vs_lora.py — scaffold for case study 2.

Scores base vs LoRA on each domain's held-out split. Writes per-example
scores and a per-domain aggregate to results.json.

The cross-domain probe (each LoRA on the other two evals) is also
handled here.
"""

import argparse
import json
from pathlib import Path


def score_one(domain, model_kind):
    """Placeholder per-example scoring; real impl wraps a HF pipeline."""
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="train_config.yaml")
    ap.add_argument("--mode", choices=["base_vs_lora", "cross_domain"], default="base_vs_lora")
    ap.add_argument("--out", default="results.json")
    args = ap.parse_args()

    # Real run: load the three LoRA adapters, score each domain's eval split,
    # then run the cross-domain probe. The scaffold prints the plan and
    # bails out so a real run can be substituted without surprise.
    print(
        "[eval_base_vs_lora] mode =", args.mode,
        "; config =", args.config,
        "; out =", args.out
    )
    print("[eval_base_vs_lora] replace this stub with real scoring; see README.")


if __name__ == "__main__":
    main()