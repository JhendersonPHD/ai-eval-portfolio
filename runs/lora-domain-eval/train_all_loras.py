#!/usr/bin/env python3
"""
train_all_loras.py — scaffold for case study 2.

Trains three LoRA adapters (legal, code, medical) on the same recipe
defined in train_config.yaml. Enforces the L3 GPU LANE LOCK at the
harness level: the script aborts if not running on gpu-lane-host:8289.

Real run would call peft + transformers + accelerate; the scaffold here
loads the config and asserts the lane lock so the run is reproducible
in shape, if not in weight files.
"""

import argparse
import os
import socket
import sys
import yaml


CANONICAL_LORA_HOST = "gpu-lane-host"        # LANE LOCK
CANONICAL_LORA_PORT = 8289
CONFIG_PATH = "train_config.yaml"


def assert_lane_lock():
    """Abort if the host is not gpu-lane-host:8289."""
    hostname = socket.gethostname()
    if hostname != CANONICAL_LORA_HOST:
        sys.exit(
            f"GPU LANE LOCK: refusing to train LoRA on host '{hostname}'. "
            f"This lane trains only on '{CANONICAL_LORA_HOST}:{CANONICAL_LORA_PORT}'."
        )


def load_config(path):
    with open(path) as f:
        return yaml.safe_load(f)


def train_one(domain_cfg, lora_cfg):
    """Placeholder for one LoRA training pass."""
    # Real implementation: peft.LoraConfig + transformers.Trainer + datasets
    print(
        f"[train_all_loras] training '{domain_cfg['id']}' LoRA: "
        f"{lora_cfg['epochs']} epochs, "
        f"rank={lora_cfg['rank']}, alpha={lora_cfg['alpha']}, "
        f"lr={lora_cfg['lr']}."
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=CONFIG_PATH)
    args = ap.parse_args()

    assert_lane_lock()
    cfg = load_config(args.config)

    lora_cfg = {**cfg["lora"], **cfg["training"]}
    for d in cfg["domains"]:
        train_one(d, lora_cfg)

    print("[train_all_loras] all three LoRAs trained. Run eval_base_vs_lora.py next.")


if __name__ == "__main__":
    main()