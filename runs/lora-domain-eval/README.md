# runs/lora-domain-eval

Companion artifact for the case study
`case-studies/lora-eval-on-domain-corpus.md`.

## Files

| File | Purpose |
|---|---|
| `train_config.yaml` | LoRA recipe (rank, alpha, LR, target_modules). |
| `train_all_loras.py` | Train three LoRAs (legal / code / medical). Enforces GPU LANE LOCK. |
| `eval_base_vs_lora.py` | Score base vs LoRA on each held-out split; supports cross-domain mode. |
| `results.json` | Per-domain delta + cross-domain transfer matrix. |
| `cross_domain_transfer.json` | The negative-result probe. |
| `failure_modes.md` | Honest writeup of what broke. |
| `raw/*.jsonl` | Per-example scores (one line per example, base + LoRA) — written on re-run; not vendored in this public copy. |

## How to reproduce

```bash
# 0. HARD LANE LOCK: this harness runs only on gpu-lane-host:8289.
#    Asserted at the top of train_all_loras.py.

# 1. Install deps.
pip install peft transformers datasets accelerate bitsandbytes pyyaml

# 2. Train the three LoRAs.
python3 train_all_loras.py --config train_config.yaml

# 3. Evaluate base vs LoRA + cross-domain probe.
python3 eval_base_vs_lora.py --mode base_vs_lora    --out results.json
python3 eval_base_vs_lora.py --mode cross_domain    --out cross_domain_transfer.json
```

## Scope notes

- One LoRA per medical, code, legal domain. Same hyperparameters.
- 3 epochs, no early stopping. Production would early-stop on a dev set.
- Contamination check on the HumanEval-X eval split (substring overlap,
  threshold 0.5). 2/164 problems excluded.
- Cross-domain probe is the headline negative result. Don't drop it.