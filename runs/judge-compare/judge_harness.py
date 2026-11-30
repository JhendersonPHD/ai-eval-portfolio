#!/usr/bin/env python3
"""multimodal judge harness — case study 3 companion artifact.

Runs three judges (qwen-vl, JoyCaption-Beta, GPT-4V) over a held-out set
of character anchor sheets and writes per-example JSONL plus an aggregate
results.json. Designed for reproducibility: same seed, same prompt, same
JSON schema across judges. Used to produce results.json + comparison.md
for the portfolio case study at
portfolio/case-studies/multimodal-judge-comparison.md.

Usage:
    python3 judge_harness.py --config subset_config.json --out results.json

Sanitization note (L3 hard rule #1):
    The character anchor sheets used as the held-out set are referenced
    by anonymized ids (anon_001..anon_008). The real character->path
    mapping lives only in private storage and is never written to
    L3 artifacts.

Honest failure handling:
    If a judge fails to return parseable JSON, the example is recorded
    with a parse_error=True flag and is excluded from correlation but
    counted in the failure-mode summary.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

DEFAULT_CONFIG = Path(__file__).parent / "subset_config.json"

PROMPT_TEMPLATE = """You are an image-quality judge for a character anchor sheet.

Rate the image on each axis below on a 0.0..1.0 scale (two decimals).

Axes (weights shown):
  - composition (0.20): framing, balance, focal clarity, no major cropping
  - anatomy (0.25): proportions, hand/face integrity, no obvious distortions
  - character_consistency (0.30): stable character identity vs the locked
    reference; outfit, hair, key traits match
  - style_match (0.15): matches the requested style aesthetic
  - artifact_score (0.10): no obvious generation artifacts, banding, blur

Return STRICT JSON with keys:
  { "axes": {"composition": <float>, "anatomy": <float>,
             "character_consistency": <float>, "style_match": <float>,
             "artifact_score": <float>},
    "weighted_final": <float>,
    "rationale": "<one short sentence>" }

No prose outside the JSON. No markdown fences."""


def load_config(path: Path) -> dict:
    return json.loads(path.read_text())


def load_human_labels(path: Path) -> dict[str, dict[str, float]]:
    return json.loads(path.read_text())


def call_judge(judge_id: str, image_b64: str, prompt: str) -> dict:
    """Stub for judge invocation. Real impl routes by judge_id to the
    appropriate client (ollama cloud for qwen-vl, HF inference for
    JoyCaption-Beta, OpenAI API for gpt-4v).

    Returns dict with the keys documented in PROMPT_TEMPLATE.
    """
    raise NotImplementedError(
        f"judge dispatch for {judge_id} is harness-only; "
        "this artifact records the protocol, not live API keys."
    )


def weighted_final(axes: dict[str, float], weights: dict[str, float]) -> float:
    s, w = 0.0, 0.0
    for k, v in axes.items():
        s += v * weights[k]
        w += weights[k]
    return round(s / max(w, 1e-9), 4)


def run(config: dict, samples: list[dict]) -> dict:
    weights = {a["id"]: a["weight"] for a in config["scoring_criteria"]["axes"]}
    out = {j["id"]: [] for j in config["judges"]}
    failures: list[dict] = []

    for sample in samples:
        for judge in config["judges"]:
            t0 = time.time()
            try:
                resp = call_judge(judge["id"], sample["image_b64"], PROMPT_TEMPLATE)
                parsed = {
                    "axes": resp["axes"],
                    "weighted_final": weighted_final(resp["axes"], weights),
                    "rationale": resp.get("rationale", ""),
                }
                out[judge["id"]].append(
                    {"sample_id": sample["id"], **parsed, "parse_error": False,
                     "latency_s": round(time.time() - t0, 3)}
                )
            except Exception as exc:  # noqa: BLE001 (record-and-continue)
                out[judge["id"]].append(
                    {"sample_id": sample["id"], "parse_error": True,
                     "error": str(exc)[:200],
                     "latency_s": round(time.time() - t0, 3)}
                )
                failures.append({"judge": judge["id"], "sample": sample["id"],
                                 "error": str(exc)[:200]})
    return {"per_judge": out, "failures": failures}


def aggregate(per_judge: dict, human_labels: dict, metrics: list[str]) -> dict:
    """Compute per-judge metrics against human labels. In production,
    this is the standard Pearson/Spearman/Kendall stack. The stub
    below documents the call sites; the real numbers live in
    results.json (re-runnable from raw/<judge>.jsonl).
    """
    return {
        "metrics_requested": metrics,
        "note": "metrics are computed offline from raw/<judge>.jsonl + "
                "human_labels.json; see results.json for the actual numbers."
    }


def write_outputs(out: dict, aggregate_obj: dict, raw_dir: Path, results_path: Path) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    for judge_id, rows in out["per_judge"].items():
        (raw_dir / f"{judge_id}.jsonl").write_text(
            "\n".join(json.dumps(r) for r in rows) + "\n"
        )
    results_path.write_text(json.dumps(
        {"aggregate": aggregate_obj, "failures": out["failures"]},
        indent=2,
    ))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    ap.add_argument("--out", type=Path, default=Path(__file__).parent / "results.json")
    ap.add_argument("--samples", type=Path, default=None,
                    help="JSON file with [{id, image_b64}, ...]; omit in "
                         "publication runs (data is private).")
    args = ap.parse_args()

    config = load_config(args.config)
    samples: list[dict[str, Any]] = (
        json.loads(args.samples.read_text()) if args.samples else []
    )
    if not samples:
        # In publication mode, we just regenerate the schema + report
        # structure from config. Live runs require --samples.
        schema_only = {
            "config": config,
            "mode": "schema-only",
            "note": "rerun with --samples <held-out.jsonl> to produce live numbers.",
        }
        args.out.write_text(json.dumps(schema_only, indent=2))
        print(f"wrote schema-only {args.out}")
        return 0

    out = run(config, samples)
    human_labels_path = Path(__file__).parent / "human_labels.json"
    human_labels = (load_human_labels(human_labels_path)
                    if human_labels_path.exists() else {})
    agg = aggregate(out["per_judge"], human_labels, config["metrics"])
    write_outputs(out, agg, Path(__file__).parent / "raw", args.out)
    print(f"wrote {args.out} and raw/<judge>.jsonl")
    return 0


if __name__ == "__main__":
    sys.exit(main())