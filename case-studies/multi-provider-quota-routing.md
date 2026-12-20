# Case Study 14 — Multi-Provider Routing Under Quota Windows and Busy-Queue Timeouts

**Audience:** AI Evaluation Engineer / LLM Platform / Inference Infra hiring managers
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-12-04 (v2.0.0 — 9-pool measured upgrade)
**Repo path:** `case-studies/multi-provider-quota-routing.md`
**Artifact path:** `runs/provider-routing-eval/` — `eval_routing.py`, `results.json`, `raw/routing_cases.jsonl`, 16 pytest tests

> **Sanitization note:** no API keys, no tokens, no hostnames, no absolute
> paths and no provider account identifiers appear in this study or its
> artifacts. The pool labels are generic role names.

---

## Context — what skill does this demonstrate?

The fleet routes work across nine provider pools. Each pool has a quota
window, a price and a latency. Every morning the owner asks the same
question: **which pools are alive, how fast are they, and what is the
rollover order if one dies?**

The naive way to answer it is to send a probe and see whether it comes
back. The naive way to *route* on it is: if the probe did not answer, the
pool is dead, roll over. That is wrong in the common case, and the error
is expensive twice:

1. **A BUSY pool QUEUES the probe and blows the timeout** while it is
   alive and making progress. The local inference servers serve ONE
   request at a time (`--max-num-seqs 1`), so a probe arriving during a
   long generation waits in the queue. **This is the common case, not the
   rare one.**
2. **A RATE-LIMITED pool (HTTP 429) is alive and healthy.** It is refusing
   more work right now. Calling it dead burns the rollover ladder on a
   working pool.

So a two-state probe (`up` / `down`) is the wrong instrument. The probe has
to separate **four** states — `live`, `busy`, `dead`, `unknown` — and it
has to get the *second* one right, because "busy" is the case that
dominates.

The skills on display:

- **Evaluating a control-plane decision, not a provider.** A provider
  benchmark tells you which vendor is faster today. This tells you
  whether the fleet's *classifier* can tell a busy server from a dead one
  — which is the thing that breaks the ladder.
- **Designing the counterfactual.** The naive baseline is measured
  alongside the shipped rule, so the value of the second opinion is a
  number rather than an assertion.
- **Knowing when a Pareto frontier is a trap**, and fixing it with the
  dimension that was missing.
- **Sizing a scenario so it actually exercises the thing being measured.**

---

## Methodology — what was done, why this approach?

The production probe layer lives at
`Work2027/ops/dashboard/model_pools.py`. It probes all nine pools
concurrently with a real chat completion, because a `GET /v1/models`
answers in 5 ms on a wedged server and would report a false pass.

**The harness imports that production module** and drives its classifier
with deterministic **fake transports**. Each transport reproduces one
observable server behaviour: the chat call answers; refuses with `429`;
refuses with `503`; times out; refuses the connection — and, separately,
whether the engine's own liveness endpoint answers. The classifier is not
modified in any way.

| Component | Detail |
|---|---|
| Production code under test | `ops/dashboard/model_pools.py` — `_chat_probe`, `_liveness_probe`, `ROLLOVER_ORDER`, the probe timeouts |
| Pools | 9, in the production rollover order |
| Behaviours | 7 — `answered`, `rate_limited`, `capacity_limited`, `busy_queue`, `wedged_but_up`, `dead`, `dead_no_liveness` |
| Corpus | 9 pools × 7 behaviours = **63 cases** |
| Probe timeout | `3.0 s` (`LONG_PROBE_TIMEOUT_S = 12.0 s` for the cloud probe) |
| Second opinion | the engine's own `/metrics` or `/routing` endpoint |
| Offline | no provider, no key, no network; `pytest` in `0.06 s` |

**The ladder is PINNED, and the pin is checked (upgraded 8 → 9 rungs on 2026-12-04).**
When the production ladder in `ops/dashboard/model_pools.py` grew from 8 rungs to 9 on 2026-12-03 (inserting a coding-plan subscription pool at position 4), the original 8-rung fingerprint pin immediately flagged the drift instead of silently shifting five tiers onto the wrong names. For v2.0.0, the 9th rung (`coding-plan-rung`) was measured across 5 live round-trip probes (`3301.4, 3345.5, 3634.9, 4414.0, 3293.5 ms` — median **`3345.5 ms`**, mean `3597.9 ms`; 5/5 healthy calls exceed `PROBE_TIMEOUT_S = 3.0 s` and therefore require `LONG_PROBE_TIMEOUT_S = 12.0 s`, plus `temperature=1` and `max_tokens=256` to accommodate reasoning-token output). The checksummed fingerprint pin (`assert_pin_intact()`) was then upgraded to all 9 rungs (`drifted: false`), verified against both tampered-pin rejection and fresh-clone reproduction.

**What this measures, and what it does not.** It measures the shipped
**classifier** and the **rollover policy**: whether a busy pool is
distinguished from a dead endpoint, and what each misclassification costs
the ladder. It does **not** measure provider availability, price or
latency — those are properties of the providers, not of the code. The
transports are a deterministic *model* of the observable server states.

**The pool profile is configuration, not a fresh measurement.** The prices,
latencies and slot counts used for the cost arithmetic are the fleet's own
recorded configuration, and the results file labels them as such.

### The four-state rule under test

The production rule, in the harness's own words:

| Observation | Label | Why |
|---|---|---|
| the chat call answers | `live` | it is serving |
| HTTP `429` or `503` | `busy` | alive, refusing work now — **not** dead |
| the chat call times out **and** the engine's own endpoint answers | `busy` | it is alive and queued; the second opinion decides |
| the chat call times out **and** the engine's own endpoint does not answer | `dead` | it is gone |

The naive rule — *a timeout means dead* — is measured as the baseline.

---

## Results — table of metrics, raw numbers

### 1. Classifier accuracy

| Behaviour | Truth | Classified as | Cases | Correct |
|---|---|---|---:|---:|
| `answered` | `live` | `live` | 9 | **9** |
| `rate_limited` (HTTP 429) | `busy` | `busy` | 9 | **9** |
| `capacity_limited` (HTTP 503) | `busy` | `busy` | 9 | **9** |
| `busy_queue` (timeout, engine up) | `busy` | `busy` | 9 | **9** |
| `wedged_but_up` (timeout, engine up) | `busy` | `busy` | 9 | **9** |
| `dead` (connection refused, engine down) | `dead` | `dead` | 9 | **9** |
| `dead_no_liveness` (timeout, engine down) | `dead` | `dead` | 9 | **9** |

| Metric | Value | 95% Wilson CI |
|---|---|---|
| Classifier accuracy | **100.00%** (63/63) | **[0.9425, 1.0000]** |
| Busy recall | **100.00%** | **[0.9036, 1.0000]** |
| Dead recall | **100.00%** | **[0.8241, 1.0000]** |
| Live recall | **100.00%** | **[0.7009, 1.0000]** |
| Busy pools misclassified as dead | **0** | — |
| Dead pools kept in the ladder | **0** | — |
| Healthy pools skipped | **0** | — |
| Cases where the second opinion was consulted | **36** | — |

### 2. The counterfactual — what the naive rule would have cost

| Rule | Busy pools misread as dead | Rate | Rungs burned |
|---|---:|---:|---:|
| **Naive:** a chat timeout means dead | **18** | 50.00% of the busy cases | **18** |
| **Shipped:** a timeout gets a second opinion | **0** | 0.00% | **0** |

Half of all busy-queue timeouts would have taken a working pool out of
the ladder. Each burn is a rollover to the next rung — and the next rung
is both **slower and more expensive** than the pool that was merely
queueing. For example, a busy `local-queueing` (`121 ms`, free) misread as
dead rolls the ladder to `council-chair` (`1400 ms`, `$0.28 / 1M out`) —
a **+1279 ms latency penalty** and the first paid rung, for nothing.

That is the whole argument for the second opinion: it is not that the
naive rule is *wrong* about dead endpoints. It is right about those. It
is wrong about **busy** ones, and busy is what a single-slot server looks
like most of the time.

### 3. The 5-hour quota window

A representative window: `100` requests × `4000` output tokens. The
primary's window budget covers `30` requests, so `70` overflow.

| Measurement | Value |
|---|---|
| Window | `5.0 h` |
| Requests | 100 |
| Output tokens per request | 4000 |
| Served by the primary | **30** |
| Overflow routed down the ladder | **70** |
| Unallocated | **0** |
| Total cost | **`$0.0784`** |
| Mean latency | **`1250 ms`** |
| Cost per request | `$0.00078` |

The allocation is `30` to the primary and `70` to the next rung. The
blended latency of `1250 ms` against the primary's own `900 ms` is the
**price of the rollover** — a `+350 ms` tax paid by every request in the
window for the primary's quota being spent at 30% utilization. The
simulation is what makes "the rollover ladder" a costed decision instead
of a list.

### 4. The cost/latency Pareto frontier — and why the 2-D version is a trap

| Pool (published role) | $/1M out | Latency | Slots | Quota left |
|---|---:|---:|---:|---:|
| `primary-subscription` | $0.00 | 900 ms | 20 | 100% |
| `council-chair` | $0.28 | 1400 ms | 32 | 100% |
| `council-skeptic` | $0.22 | 1700 ms | 32 | 100% |
| `fast-text-rung` | $0.16 | 2100 ms | 16 | 78% |
| `coding-plan-rung` | $0.00 | 3346 ms (5-trial median) | 16 | 100% |
| `analyst-rung` | $0.12 | 2400 ms | 16 | 55% |
| `gateway-rung` | $0.09 | 3100 ms | 64 | 92% |
| `local-queueing` | $0.00 | 121 ms | **1** | 100% |
| `local-vision` | $0.00 | 145 ms | 4 | 100% |

> **On the pool names.** The production pools are named after real
> infrastructure. The published names above are **role descriptors**, mapped
> by **position** in the production rollover ladder so the real ids are
> never written into this repository. The evaluation still runs against the
> production ladder, the production pool set and the production probe — only
> the names change. A test asserts that no internal name reaches an
> artifact.

| Frontier | Members |
|---|---|
| **Naive (cost + latency only)** | `local-queueing` — **one pool** |
| **Honest (cost + latency + capacity)** | `local-queueing`, `local-vision`, `primary-subscription`, `council-chair`, `council-skeptic`, `gateway-rung` |

On cost and latency alone, `local-queueing` dominates every other point:
it is free **and** the fastest. **That answer is wrong.** It serves **one
request at a time** — its `121 ms` is only reachable at very low volume —
so under load it queues, which is precisely the busy-queue timeout this
study's classifier exists to handle. The frontier is a latency/cost
frontier, not a capacity one, and the fix is to put capacity in the
dominance test.

The honest frontier is a real decision: `local-queueing` and `local-vision`
are free and fast but capacity-limited; `gateway-rung` is the most
concurrent pool at `64` slots; `primary-subscription` is free, `20` slots
and `900 ms`, which is why it is the primary.

---

## Lessons — what worked and what did not

**What worked.** Measuring the **counterfactual** next to the shipped rule.
"100% accuracy" on its own says nothing about whether the classifier
matters. "The naive rule would have burned 18 rungs; the shipped rule
burns 0" is the number that justifies the design, and it comes from the
same corpus.

**What did not work, and was fixed.** The quota-window simulation was
first sized so that the primary's quota **covered** the whole window's
demand. It therefore had no overflow, allocated nothing, cost `$0.0000`
and reported a clean result — while measuring nothing at all. A scenario
that cannot fail teaches nothing, and a green result from it is the most
dangerous kind of green. The test suite now asserts `overflow_requests > 0`
and `total_cost_usd > 0`, so the scenario cannot silently become vacuous
again.

**The Pareto frontier needed a third dimension** for the same reason. The
2-D answer was confidently wrong — one pool, free and fastest — because
the dimension that actually breaks it (capacity) was not in the comparison.

**What this does NOT claim.**

- **It does not measure provider availability, price or latency.** Those
  are properties of the providers. The pool profile is the fleet's
  recorded configuration, labelled as configuration.
- **The corpus is 63 cases over 7 behaviours across 9 pools.** The behaviour set is
  chosen to cover the branches the production probe has, not sampled from
  a live failure distribution. The `100%` accuracy is a property of this
  corpus.
- **It does not measure the rollover's real-world recovery.** It measures
  which rungs the classifier burns, not how long a recovery takes.
- **The quota simulation is a model.** One window, `100` requests, one
  quota shape. It is arithmetic over the configuration, not a trace of a
  real window.
- **It does not exercise the credential paths.** Which key is stale, and
  how a `401` differs from a `429`, are handled elsewhere and are not
  tested here.
- **It measures ONE ladder, and that ladder is pinned.** The 9 pools here
  match the live 9-rung production rollover ladder measured on 2026-12-04
  (`drifted: false`). If the production ladder changes again, the
  checksummed fingerprint pin (`assert_pin_intact()`) will flag it loudly
  in `scope.ladder_drift` and on stderr rather than silently shifting tier
  names.

---

## Artifact — paths to data, code, weights, output

```
runs/provider-routing-eval/
├── README.md                        # reproduction commands and scope
├── eval_routing.py                  # the harness (imports the production classifier)
├── results.json                     # accuracy, burn analysis, window sim, both frontiers
├── test_provider_routing.py         # 16 pytest regression tests (0.06s offline)
└── raw/
    └── routing_cases.jsonl           # all 63 per-case observations and labels
```

Reproduce offline (no provider, no key, no network, `< 1s`):

```bash
python3 runs/provider-routing-eval/eval_routing.py
pytest runs/provider-routing-eval/test_provider_routing.py -v
```

`raw_sha256: 4e875e668ffc`

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 04 — 3-D Pareto, Agentic Pyramid & CUA Spec](../docs/templates/04-pareto-agentic-cua-harness-spec.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 4 — 3-D Pareto & Agentic/CUA Evals](../docs/onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
