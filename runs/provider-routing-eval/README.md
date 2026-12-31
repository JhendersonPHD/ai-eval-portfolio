# provider-routing-eval — CS 14

Offline evaluation of the **production** multi-provider probe classifier in
`Work2027/ops/dashboard/model_pools.py`.

## What this measures

The shipped classifier and the rollover policy: whether a **busy** pool is
distinguished from a **dead** endpoint, and what each misclassification
costs the ladder.

It does **not** measure provider availability, price or latency. The
transports are a deterministic model of the observable server behaviours.
The pool profile is the fleet's recorded configuration, labelled as such.

**On the pool names.** The production pools are named after real
infrastructure, so every id that reaches an artifact is published under a
role-descriptive name (`local-queueing`, `council-chair`,
`primary-subscription`, ...) mapped **by position** in the production
rollover ladder — so the real ids are never written into this repository.
The evaluation still runs against the production ladder, pool set and
probe. `test_no_internal_pool_name_reaches_an_artifact` locks the
property.

**The ladder is PINNED, and the pin is checked (9-rung measured upgrade, 2026-12-04).**
When the production ladder in `ops/dashboard/model_pools.py` grew from 8 to 9 rungs (inserting a coding-plan subscription pool at position 4), the 8-rung fingerprint pin immediately caught the drift instead of silently shifting five tiers onto the wrong names. The 9th rung (`coding-plan-rung`) was then measured across 5 live round-trip probes (`3301.4, 3345.5, 3634.9, 4414.0, 3293.5 ms`; median **`3345.5 ms`**, mean `3597.9 ms`; 5/5 trials exceed `PROBE_TIMEOUT_S = 3.0 s` and therefore require `LONG_PROBE_TIMEOUT_S = 12.0 s`), and the checksummed fingerprint pin (`assert_pin_intact()`) was upgraded to all 9 rungs (`drifted: false`).

## Reproduce

```bash
python3 eval_routing.py                        # writes results.json + raw/
pytest test_provider_routing.py -v              # 16 tests, offline
```

No provider, no key, no network. Runs in under a second.

## The two findings

1. **The counterfactual.** The naive "a timeout means dead" rule would
   misread **18** of the busy-queue timeouts across the 9-pool ladder as
   dead and burn **18** rungs — rolling a free 121 ms pool onto a paid
   1400 ms one for nothing. The shipped rule burns **0**.
2. **The 2-D Pareto frontier is a trap.** On cost and latency alone the
   frontier has one member — the local pool, free and fastest — but it
   serves ONE request at a time, so under load it queues. Adding
   capacity to the dominance test gives the honest 6-pool frontier.

## Files

| File | What |
|---|---|
| `eval_routing.py` | the harness — imports the production probe module |
| `results.json` | accuracy, burn analysis, the quota-window simulation, both frontiers |
| `raw/routing_cases.jsonl` | all 63 per-case observations and labels |
| `test_provider_routing.py` | 16 regression tests |

`raw_sha256: 4e875e668ffc`
