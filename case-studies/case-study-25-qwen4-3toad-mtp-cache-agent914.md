# Case Study 25 — Local 3-Node `Qwen4-35B-A3B` Inference Pool: MTP Speculative Decoding, Prefix Cache, Oracle-Audited Computer-Use Regression & the Agent914 Runtime

**Audience:** AI Evaluation Engineer / Agentic Infrastructure / Local Inference & GPU Fleet hiring managers  
**Author:** Jonathon Henderson, PhD (sanitized for portfolio publication)  
**Date:** 2026-12-14  
**Repo path:** `case-studies/case-study-25-qwen4-3toad-mtp-cache-agent914.md`  
**Interactive HTML companion:** [`site/case-studies/qwen4-3toad-mtp-cache-agent914.html`](../site/case-studies/qwen4-3toad-mtp-cache-agent914.html)

> **Sanitization & Verification Note:** 100% Enterprise SFW. Zero secrets, zero API credentials, zero private LAN IPs, and zero internal hostnames appear anywhere in this document. Every metric below is a measurement taken from a committed on-disk artifact — a 2026-12-05 three-node benchmark JSON, a 24-sample live gauge window, 22 dated computer-use regression wave artifacts plus one pinned baseline, a media-consensus live stats file, and an Agent914 service log spanning 2026-11-29 → 2026-12-14. Nothing here is extrapolated, and the two places where the harness itself was wrong are published *with the leak*, not hidden.

---

## Node Mapping — What `Node-A`, `Node-B`, and `Node-C` Mean

The pool is three independent local inference nodes running the same model, the same engine, and the same configuration. No hostnames or LAN addresses are published, so the nodes are labelled by **measured single-stream decode throughput**, which is a stable, reproducible identity rather than a physical one:

| Label | Canonical Identity | Single-Stream Decode | Draft Acceptance (fixed 200-token harness) | Lifetime Token Hit Ratio |
|---|---|---:|---:|---:|
| **Node-A** | The node with the **highest** single-stream decode | **`370.6 tok/s`** | **`80.8%`** (`198` drafted / `160` accepted) | `89.56%` |
| **Node-B** | The node with the **second-highest** single-stream decode | **`346.6 tok/s`** | **`74.9%`** (`227` drafted / `170` accepted) | `90.88%` |
| **Node-C** | The node with the **lowest** single-stream decode | **`278.7 tok/s`** | **`72.2%`** (`234` drafted / `169` accepted) | `88.07%` |

Fleet single-stream sum: **`995.9 tok/s`**. Pool mean single-stream: **`332.0 tok/s`**. Four-stream aggregate: **`1,234.9 tok/s`**. Minimum free host RAM across the fleet during the benchmark: **`11.76 GiB`**.

Every table below keeps this ordering. Where a per-node range is published, the range is the observed min–max across the sampled window, not a confidence interval.

---

## Context — A Local Pool Whose Numbers Were About to Be Wrong

Three separate failure modes were live at once on this pool, and all three are the kind that pass a naive health check:

1. **Speculative decoding looked free.** Multi-token-prediction (MTP) draft acceptance measured `80.8%` / `74.9%` / `72.2%` on a fixed harness, which reads like a permanent `~3x` decode multiplier. The *live* acceptance rate over 24 samples is `43.61%` — the fixed-harness number is a best-case upper bound on synthetic drafts, not an operating point.
2. **Prefix-cache hits were being reported as one number.** A single "cache hit rate" hides that the three nodes disagree by `3.55` percentage points and that the token-weighted lifetime ratio differs again (`88.07%`–`90.88%`).
3. **The computer-use regression harness was scoring itself.** Two separate ground-truth leaks inflated the same metric across seven waves. The honest raw-model click accuracy is `0.667`; the leaked waves reported a tautological `1.000`.

Case Study 25 publishes all three, plus the Agent914 agent runtime that sits on top of the pool and the long-horizon media-consensus sweep that exercises it.

---

## Pillar 1 — MTP Speculative Decoding: Fixed-Harness vs Live Acceptance

**Benchmark configuration (2026-12-05 artifact).** Engine `radiance` `2.5.0`; model `davetha/Qwen4-35B-A3B-Uncensored-Radiance-IQ4R-V4-DFlash2`; canonical model id `qwen4-35b-a3b-uncensored`; **`42,790,420,480`** weight bytes.

| Engine / Capacity Parameter | Measured Value |
|---|---|
| `max_model_len` | `163,840` tokens |
| KV dtype | `i8` |
| `max_num_seqs` | `6` |
| KV tokens per card | `983,040` |
| Fleet streams | `18` |
| Fleet KV tokens | `2,949,120` |
| `enable_thinking` / `reasoning_tokens` | `false` / `0` |

**Decode throughput and draft acceptance.** The fixed 200-token harness is a controlled probe: a known draft prefix, a known target, exactly `200` generated tokens, run identically on all three nodes. It measures the *ceiling* of the MTP path.

| Node | Single-Stream Decode | Draft Acceptance | Drafted / Accepted |
|---|---:|---:|---|
| **Node-A** | **`370.6 tok/s`** | **`80.8%`** | `198` / `160` |
| **Node-B** | **`346.6 tok/s`** | **`74.9%`** | `227` / `170` |
| **Node-C** | **`278.7 tok/s`** | **`72.2%`** | `234` / `169` |

**The live gauge says something different.** 24 samples across 3 nodes × 8 scrapes, 2026-12-12 → 2026-12-13, **0** scrape errors, all nodes up for the entire window:

| Node | Live MTP Acceptance | Observed Range |
|---|---:|---|
| **Node-A** | **`43.20%`** | `43.1%`–`43.5%` |
| **Node-B** | **`45.39%`** | `45.3%`–`45.5%` |
| **Node-C** | **`42.25%`** | `41.9%`–`42.5%` |
| **Pool mean** | **`43.61%`** | — |

**The gap is the finding.** `80.8%` fixed-harness vs `43.20%` live on the *same node* is a `37.6` percentage-point spread. A capacity plan built on the fixed-harness number over-provisions decode throughput by roughly `1.9x`. Both numbers are published; neither is the headline alone.

**Live pool headroom during the same window.** KV occupancy pool mean **`68.2%`** (`85.4%` peak); peak live decode **`554.2 tok/s`**; maximum HTTP queue depth **`8`**, with at most **`1`** waiting request and at most **`6`** concurrent connections. The pool was never queue-saturated in this window — but a 24-sample window is a window, not a bound.

---

## Pillar 2 — Prefix / KV Cache: Token Ratios, Not Request Ratios

**Cache configuration.** Prefix cache **`2,560 MiB`**; `checkpoint_draft_window` **`true`**; **`28`** auto draft slots; `long_prefill_token_threshold` **`512`**; cache resume policy nearest-block.

**The one number that matters — second-turn prefill.** With the prefix resident in cache, the second turn of the same conversation drops from **`1,327.0 ms`** prefill to **`123.8 ms`**, a **`10.7x`** reduction. This is the measured justification for the cache budget, and it is a *pair* measurement, not an average.

**Per-node hit rates over the 24-sample window (2026-12-12 → 2026-12-13):**

| Node | Live Prefix-Cache Hit | Observed Range | Lifetime Token Hit Ratio |
|---|---:|---|---:|
| **Node-A** | **`90.86%`** | `90.4%`–`91.4%` | `89.56%` |
| **Node-B** | **`93.84%`** | `93.7%`–`94.1%` | `90.88%` |
| **Node-C** | **`94.41%`** | `93.3%`–`94.8%` | `88.07%` |
| **Pool mean** | **`93.04%`** | — | — |

**Why the two columns differ.** The live hit rate is the server counter pair computed over `cache_hit_tokens` and `new_prompt_tokens` for the sampled window. The lifetime ratio is the same pair accumulated over the whole life of the process. They agree to within `~3` points here, which is itself a finding: the window is not cherry-picked. A workload with long unique tails would show a much lower effective hit rate, and this pool does not carry one.

**Node ordering inverts between the two metrics.** Node-C has the *lowest* decode throughput (`278.7 tok/s`) but the *highest* live prefix-cache hit (`94.41%`) and the *lowest* lifetime ratio (`88.07%`). Any "best node" claim that names a single node is wrong about at least one axis.

---

## Pillar 3 — Oracle-Audited Computer-Use Regression: Two Ground-Truth Leaks

This is the pillar the whole study exists for. A computer-use regression suite is only as honest as its score function, and this one was wrong twice.

**Corpus.** **22** dated wave artifacts (waves 2–32) plus **1** pinned wave-9 baseline dated 2026-12-06. The baseline is what the drop gates compare against.

### Oracle Leak 1 — `target_dom` in `snap_prediction` (waves 19–22)

The runner's `snap_prediction` contained a `target_dom` branch that resolved the target string against the *measured* DOM — `match_gt` semantics — and then **returned that resolved box as the VLM's own predicted box**. The model was graded against an answer it had already been given.

| Wave | Rows Where `pred == gt` | Reported Click Accuracy |
|---|---|---:|
| **Wave 19** | `102` / `114` | `0.895` |
| **Wave 20** | `114` / `114` | `1.000` (tautological) |
| **Wave 21** | `132` / `132` | `1.000` (tautological) |
| **Wave 22** | `144` / `144` | `1.000` (tautological) |

**The blast radius was wider than the runner claimed.** The runner's own audit comment states the leak affected waves 19–21. The committed artifacts show `144/144` rows tautological at wave 22 as well. **The artifacts win over the comment.** Wave 22 is published as leaked and excluded from every trend claim.

### Oracle Leak 2 — GT-Peeking in `compact_rung0_rescue` (waves 25–27)

A later rescue path re-introduced ground-truth peeking, this time into `vlm_spatial_snap`:

| Wave | Rows | Reported Click Accuracy |
|---|---|---:|
| **Wave 25** | `144` / `144` | `1.000` (leaked) |
| **Wave 26** | `144` / `144` | `1.000` (leaked) |
| **Wave 27** | `144` / `144` | `1.000` (leaked) |

Retracted at **wave 28**.

### The Fix and the Retraction

- **Wave 23 = the fix.** Runner `1.1.0` scores **three metrics separately** instead of collapsing them: `raw_vlm` (the model, no help), `vlm_spatial_snap` (model + routing/snap layer), and `dom_rung0_ceiling` (the DOM-only ceiling, **no model involved**). Once the three are separated, a leak in any one of them is visible as a suspicious gap to the ceiling.
- **Wave 28 = the retraction.** The `compact_rung0_rescue` peek was removed; the wave is clean.
- **Wave 32 = latest, clean.**

### Honest Raw Numbers (the model, with no help)

| Wave | Metric | Node-A | Node-B | Node-C |
|---|---|---:|---:|---:|
| **Wave 32** (`48` rows/node = `144` rows) | `raw_vlm` click | **`0.667`** | **`0.667`** | **`0.667`** |
| **Wave 32** | `raw_vlm` IoU | `0.418` | `0.412` | `0.427` |
| **Wave 32** | `vlm_spatial_snap` click | `0.958` | `0.938` | `0.979` |
| **Wave 32** | `dom_rung0_ceiling` | `1.000` | `1.000` | `1.000` |
| **Wave 28** | `raw_vlm` click | `0.625` | `0.667` | `0.688` |
| **Wave 28** | `raw_vlm` IoU | `0.399` | `0.414` | `0.417` |

**Read this correctly.** The honest model number is the **raw** one: `0.667` click on all three nodes at wave 32. The `0.938`–`0.979` figure measures the routing and snap layer *on top of* the model, and the `1.000` `dom_rung0_ceiling` involves no model at all — it is the ceiling the DOM alone can reach. Quoting `0.979` as "the model" would be the third oracle leak, committed in prose instead of code.

### Gate Set and Known Failures

| Gate | Threshold |
|---|---|
| Click floor | `0.55` |
| Click target | `0.62` |
| Max click drop vs pinned wave-9 baseline | `0.05` |
| Centre floor | `0.60` |
| IoU floor | `0.25` |
| Max IoU drop vs pinned baseline | `0.05` |
| Schema floor | `0.95` |
| Found floor | `0.95` |
| Mean latency ceiling | `8,000 ms` |

Drop gates compare against the **pinned wave-9 baseline** (2026-12-06), never against the previous wave, so a regression cannot hide behind a bad predecessor.

**Published gate failures — the suite is not all-green:**

| Wave | Failure |
|---|---|
| **Wave 2** (Node-A) | Schema floor `0.906` `< 0.95`; Found floor `0.906` `< 0.95`; mean latency **`18,551 ms`** `> 8,000 ms` |
| **Waves 7 / 8 / 13** | Found floor `0.947` `< 0.95` |
| **Wave 23** | `0` gate failures |
| **Wave 32** | `0` gate failures |

---

## Pillar 4 — Long-Horizon Media Consensus Sweep

The same three nodes are replayed against a shared image corpus, and agreement is measured across nodes rather than assumed.

| Measure | Value |
|---|---:|
| Images discovered | `822` |
| Inspections across `45` cycles | **`39,341`** |
| Completed inspections — Node-A / Node-B / Node-C | `12,617` / `13,325` / `13,399` |
| Verdicts — pass / review / quarantine | `18,182` / `20,431` / `728` |
| Errors | `13` |
| **Cross-node agreement over images covered by all three nodes** | **`97.23%`** (`866` unique images) |
| Unanimous pass / consensus quarantine within that subset | `386` / `34` |

The agreement denominator is deliberately narrow: the `97.23%` figure is computed over the `866` unique images that **all three nodes actually covered**, not over the full corpus. The `822` discovered-image count comes from the discovery pass and is a different counter — the two do not have to reconcile, and computing agreement over everything discovered would inflate it, because partial coverage looks like agreement.

## Pillar 5 — Agent914: An Agent Runtime Measured, Not Described

Agent914 is the service layer on top of the pool. Its behaviour is published from the service log for 2026-11-29 → 2026-12-14, not from its README.

### What It Actually Sent

| Action | Count |
|---|---:|
| Service cycles | **`231`** |
| Nudges actually sent | **`19`** |
| Check-ins actually sent | **`15`** |
| Work-start openers actually sent | **`3`** |
| `WARN` in the entire log | **`3`** (`2` non-zero return codes, **both recovered**) |

**Suppression dominates generation.** Over the same window the runtime suppressed **`182`** nudges as "not due", **`29`** more via the 24-hour per-item cooldown, and skipped **`54`** check-ins as "already sent today". `231` cycles produced `37` sends. The interesting engineering property is not the agent's voice — it is that idempotency keeps a chatty scheduler from becoming a spammer.

**Verbs:** `cycle`, `nudge`, `opener`, `checkin`, `status`.

**Send windows:** midmorning `09:00`–`11:00`, afternoon `13:00`–`16:00`, wrap `19:00`–`21:00`; opener window `08:00`–`12:00`.

### Backend Selection

`7` candidate endpoints are probed with `/v1/models` on a **`4 s`** timeout; the **first live backend wins**. Generation timeout is **`180 s`**. Served model ids include `Qwen4-35B-A3B` and `Qwen3.8`. Zero API keys, zero external spend.

### Idempotency Rules

- Per-day send suppression for openers and check-ins.
- `24 h` per-item nudge cooldown.
- Identical-prompt repeat limit **`1`**.
- `6 h` global nudge gate.

### Persona Registry

| Property | Count |
|---|---:|
| Personas | **`23`** |
| Distinct voice ids | `14` |
| Distinct default styles | `11` |
| Persona types (business, comedy, focus, routing, therapist) | **`5`** |
| Canonical schema keys | `8` |
| **Declared schema exceptions** | **exactly `1`** |

The single declared exception is the routing persona, which carries two extra transport fields — `hostMachine` and `sshHost`. It is declared, not discovered: a schema-conformance check that found it silently would have been the leak.

**Voice catalogue:** `25` agent→voice mappings, each carrying a reference id, an emotion, and a speed.

### Owner-Gated Channels

| Property | Value |
|---|---:|
| Owner gates declared | `4` — **all `awaiting_owner`** |
| Escalation channels covered by a gate | `3` of `8` |
| Escalation channels **uncovered** | **`5`** |
| Assertions in the checklist | `19` |
| Errors | `0` |
| Checklist pin | Wave `42`, mode `dry_run` |

**`5/8` escalation channels carry no owner gate.** That is the honest coverage number, and it is published rather than rounded away.

### The Service Contract

The runtime **forbids sending email, spending money, and publishing**. It is *"a prompt, not an action."* Every real-world consequence it could imply — email, payment, booking, deploy — is owner-gated. An agent that cannot act cannot be blamed for acting badly, and that is a measurement claim about the contract, not a personality trait.

---

## What This Study Does NOT Claim

- **The fixed-harness acceptance rate is not the operating rate.** `80.8%` / `74.9%` / `72.2%` are ceiling probes on a controlled 200-token prefix. Live acceptance is `43.61%` pool mean. Only the live number sizes capacity.
- **`0.667` click is the model, `0.979` is the system.** The `vlm_spatial_snap` and `dom_rung0_ceiling` metrics include routing, snapping, and (for the ceiling) no model at all. No trend, gate, or ROI claim in this study uses a snapped number as a model number.
- **Waves 19–22 and 25–27 are not comparable to anything.** Seven waves carry a ground-truth leak and are published, labelled, and excluded from every trend claim. The runner's own audit comment understated leak 1's blast radius (it claimed waves 19–21; the artifacts show 19–22); the committed artifacts are treated as authoritative over the comment.
- **Three-node agreement is not three independent confirmations.** The same case set is replayed against all three nodes, so `97.23%` cross-node agreement measures *reproducibility of the pipeline*, not statistical independence. `39,341` inspections over `822` discovered images are repeated coverage, not sample size.
- **The 24-sample window is a window.** Zero scrape errors, all nodes up, `68.2%` mean KV occupancy, and `93.04%` mean prefix-cache hit describe 2026-12-12 → 2026-12-13. They do not bound the pool's failure rate or its tail latency.
- **`18,551 ms` mean latency was real.** Wave 2 Node-A breached the `8,000 ms` ceiling and the `0.95` schema/found floors; waves 7/8/13 breached the found floor at `0.947`. Those waves are published with their failures. Waves 23 and 32 pass with `0` gate failures; the suite is not uniformly green.
- **Agent914 does not act, and is not fully gated.** It produces prompts only. `5/8` escalation channels still carry no owner gate, and the checklist is pinned in `dry_run` mode at wave 42 — assertions exist, but they have not been exercised against a live owner decision.
- **No external cost, no cloud overflow.** All figures are local: `0` API keys, `$0.00` external spend, `42,790,420,480` weight bytes resident per node. Nothing here is a hosted-model benchmark.

---

## Companion Surfaces & Verification Entry Points

- [Interactive Flagship CS 25 Case Study (Architecture, Gauges & Wave Charts)](../site/case-studies/qwen4-3toad-mtp-cache-agent914.html)
- [Standalone Playbook Template: Template 05 — OWASP Agentic Red-Team & Release Exit Gates](../docs/templates/05-owasp-agentic-redteam-and-release-gates.md)
- [Published Linked Index (`CS 01`–`CS 26` × Playbook Templates)](../docs/INDEX.md#case-study-matrix)
- [On-Site Enterprise AI Evaluation Practice Playbook — Part 4: Pareto, Agentic & CUA](../docs/onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua)
- [Portfolio-to-Practice Traceability Map (`CS 01`–`CS 26`)](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- [Portfolio Index — 15-Second Recruiter Executive TL;DR & 1-Page Print Tear-Sheet](../site/index.html)
- [Fixed-Scope $4,500 5-Day AI Eval Audit Overview](../site/audit.html)
- [Pre-Filled 1-Page $4,500 Mutual SOW Configurator](../site/audit-sow.html)
- [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html)
- [2-Week On-Site SOW & Day-10 Handover Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
- [60-Second Hiring-Manager Proof Matrix (`CS 01`–`CS 26`)](../site/proof-matrix.html)
- [2026 Executive Recruiter Pack](../site/recruiter-pack.html)
- [Interactive Zero-Backend Evaluation Playground](../site/playground.html)
- [Related Flagship: CS 22 — RDNA4 `gfx1201` MoE Speculative Inference & 3-Node Failover](../site/case-studies/rdna4-moe-speculative-inference-failover.html)
- [Related Flagship: CS 21 — Unified-KV Vulkan Inference & Swap-Wedge Auto-Recovery](../site/case-studies/unified-kv-vulkan-inference-recovery.html)
