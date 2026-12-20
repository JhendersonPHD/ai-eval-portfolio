# CS 30 — Coding RL Verifiable Rewards: Reward Hacking vs Verifier Tiers V0–V3

Offline, CPU-only, deterministic sandboxed eval promoted from
`rd-labs/coding-rl-verifiable-rewards-eval/` (13 tasks × 4 verifier tiers, 208 AST
mutants, 64 plausible-wrong distractors, bootstrap 95% CIs `n_boot=2000` `seed=42`).
Lab harness output md5 `023a7f47b602831e1d0a2d8e69956e8a`; the promoted
`results.json` adds the portfolio `study` slug key on top of the byte-identical
lab output (promoted-file md5 `57ecb0d7d11f8c91cf35097bbf73cad7`).

- `rl_env_harness.py` — sandboxed executor (`python -I -S -B`, RLIMITs, 1.5 s SIGALRM
  budget, 20 s hard kill, network/spawn surfaces disabled), stub-that-fails admission
  gate, V0–V3 tiers, mutation-kill map, contamination audit, charts.
- `tasks_catalog.py` — the 13 tasks (stub / gold / public / hidden / plausible-wrong / canary).
- `mutation_map.py` — AST mutation engine (5 operator classes, 208 mutants).
- `tests/test_rl_env_harness.py` — 39 offline tests.

## Reproduce

```bash
python3 rl_env_harness.py    # ~20-30 s; writes results.json and charts/
pytest -q tests/test_rl_env_harness.py
```

## Artifacts

- `results.json` — deterministic measurements (lab md5 `023a7f47b602831e1d0a2d8e69956e8a` = pre-promotion file without the `study` key).
- `charts/reward_hacking_vs_verifier_tier.svg` / `.png` — reward-hacking pass rate + discrimination by tier.
- `charts/mutation_kill_map_heatmap.svg` / `.png` — kill rates by task × operator class.

Case study: [`case-studies/case-study-30-coding-rl-verifiable-rewards-eval.md`](../../case-studies/case-study-30-coding-rl-verifiable-rewards-eval.md) ·
HTML companion: [`site/coding-rl-verifiable-rewards-eval.html`](../../site/coding-rl-verifiable-rewards-eval.html)
