# Template 04 — 3-D Pareto, Agentic Pyramid & CUA Grounding Harness Spec

> **Parent Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 4](../onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua)  
> **Linked Index:** [Published Portfolio & Playbook Linked Index (CS 01–CS 36)](../INDEX.md)  
> **Interactive Sandboxes:** [Routing](../../site/playground.html#routing) · [Grounding](../../site/playground.html#grounding) · [CS 16 Ruler](../../site/playground.html#cs16-ruler) · [CS 17 Memory](../../site/playground.html#cs17-memory) · [CS 21 KV](../../site/playground.html#cs21-unified-kv) · [CS 22 Speculative](../../site/playground.html#cs22-rdna4-speculative) · [CS 23 Viseme](../../site/playground.html#cs23-viseme-sequencer)  
> **Engagement Templates:** [MIT OSS Tools Hub](../../site/oss-tools-hub.html) · [Offline Reproduction Guide](../../site/eval-reproduction-guide.html) · [60-Second Proof Matrix](../../site/proof-matrix.html) · [2-Week On-Site SOW Template](06-onsite-2week-sow-and-day10-handover.md)

---

<a id="pareto-3d-spec"></a>
## 1. 3-D Pareto Frontier Benchmarking Spec (`CS 14` / `CS 21` / `CS 22` / `CS 24`)

Never evaluate routing or model selection on a 2-D curve alone. In [`CS 14`](../../case-studies/multi-provider-quota-routing.md) (`runs/provider-routing-eval/eval_routing.py`, **9-pool** corpus `9 pools × 7 behaviours = 63/63`, `coding-plan-rung` `12.0 s` probe timeout, `raw_sha256: 4e875e668ffc`, `drifted: false`), plotting 2-D `cost vs latency` collapsed to **one trap operating point**, whereas adding the 3rd axis (**capacity / concurrency under quota windows**) surfaced **six valid Pareto operating points**:

| Axis | Required Measurements | Determinism & Anti-Trap Contract | Reference Proof |
|---|---|---|---|
| **Quality & Reliability** | Golden pass rate + Wilson 95% lower bound + `pass@1` + `pass^k` (all $k$ trials succeed) | Pair every run with negative/null controls ([Template 02](02-golden-set-curation-and-wilson-gate.md)) | [`CS 06`](../../case-studies/golden-set-construction.md) · [`CS 14`](../../case-studies/multi-provider-quota-routing.md) |
| **Latency & Streaming** | `TTFT` (p50/p95), `TTFA` (chunked audio), tokens/sec, `strip_latency` deterministic SHA-256 mode for CI | Separate wall-clock telemetry from deterministic `raw_sha256` equality in CI; budget `>= 1,200` `max_tokens` for reasoning models (`+62%` token tax in `CS 09`) | [`CS 09`](../../case-studies/judge-prompt-variant-matrix.md) · [`CS 21`](../../site/case-studies/unified-kv-vulkan-inference-recovery.html) (`8x` KV) · [`CS 22`](../../site/case-studies/rdna4-moe-speculative-inference-failover.html) (`370.6 tok/s`, `4.0x` TTFT) · [`CS 24`](../../case-studies/case-study-24-fishstream-ttfa-wcag.md) (`275–872 ms` TTFA) |
| **Capacity, Cost & Failover** | Quota-window headroom, busy-vs-dead probe separation, 1-tool synthetic canary recall, ladder fingerprint check | Never mark busy pools dead on timeout alone (`18 -> 0` burned rungs); assert 9-rung SHA-256 ladder pin (`assert_pin_intact()`, `drifted: false`) | [`CS 14`](../../case-studies/multi-provider-quota-routing.md) (9-pool `63/63` separation, `raw_sha256: 4e875e668ffc`) · [`CS 19`](../../case-studies/silent-gateway-quota-rot-and-canary-failover.md) (`80/80` canary) |

<a id="agentic-pyramid"></a>
## 2. Four-Level Agentic Evaluation Pyramid Acceptance Checklist

Verify each scope independently (`Level 1` passing never proves `Level 4`):

| Level | Scope | Acceptance Criteria & Verification Gate | Supporting Studies & Harnesses |
|---|---|---|---|
| **L1 — Step & Tool Call** | Tool choice, argument schema, DLP firewall | Search-first tool discovery trims schema bloat (`54,020 -> 4,070` tok/turn); `20/20` injection recall at `0/15` benign FPR; 1-tool synthetic canary passes | [`CS 10`](../../case-studies/meta-mcp-tool-discovery-firewall.md) (`runs/meta-mcp-firewall/eval_gateway.py`) · [`CS 19`](../../case-studies/silent-gateway-quota-rot-and-canary-failover.md) |
| **L2 — Trajectory DAG & State** | Multi-turn step graph, retries, verifier protocol | Graceful recovery on `429`/timeout (`0` burned rungs); disk-grounded `PASS / FAIL / UNKNOWN` tri-state checks (`48/48` vs `6/48` prose) | [`CS 11`](../../case-studies/multi-agent-falsification-gates.md) (`runs/multi-agent-falsification/eval_orchestrator.py`) · [`CS 14`](../../case-studies/multi-provider-quota-routing.md) |
| **L3 — Session & Cross-Lane Memory** | Multi-turn context, dual-bank recall, handoffs | Dual-bank recall parity (`recall@5` `41.7% -> 100.0%`); deterministic cross-lane fact-drift invariance (`48/48` caught, `0/48` FP) | [`CS 17`](../../case-studies/memory-split-brain-and-fact-drift-gate.md) (`runs/memory-split-brain-fact-drift/eval_memory_drift.py`) |
| **L4 — Fleet & Ledger Governance** | Cross-agent queues, replay, test isolation | `0` bytes leaked into live queues (`36 -> 0`); exact `(id, ts, occurrence)` ledger replay (`66.7% -> 100.0%`); anti-starvation aging (`20d -> 2d`) | [`CS 11`](../../case-studies/multi-agent-falsification-gates.md) · [`CS 20`](../../case-studies/test-suite-production-ledger-pollution-gate.md) (`runs/production-ledger-pollution-gate/eval_ledger_pollution_gate.py`) |

<a id="cua-grounding-worksheet"></a>
## 3. Computer-Use Agent (CUA) Grounding & Post-Click Verification Worksheet

Complete all three spatial checks for browser, desktop, or VLM-driven workflows (`CS 13`, `CS 16`, `CS 23`, `CS 24`):

1. **Truncated-JSON Fallback Guard ([`CS 13`](../../case-studies/vlm-computer-use-grounding.md) `runs/vlm-grounding-eval/eval_grounding.py`):**
   - Test max-token truncation during coordinate JSON emission; confirm parser emits explicit **refusal** rather than falling back to default/stale pixel clicks (`24/24` truncated responses drifted up to `1,902.99 px`, median `1,359.85 px`).
   - Verify `100%` (`48/48`) refusal on absent UI targets with `0%` false grounding.
2. **Coordinate-Ruler (`0..1000`) + Set-of-Marks (SoM) Overlay ([`CS 16`](../../case-studies/coordinate-ruler-perceptual-gate.md) `runs/coordinate-ruler-perceptual-gate/eval_ruler_perceptual.py`, `360` grounding trials = `120` targets × `3` regimes, `raw_sha256: 7df7f5b3f382`):**
   - Measure click accuracy separately on **`<= 28 px` dense icons/checkboxes** vs standard elements (`16.67% -> 96.67%` compact lift; `44.17% -> 98.33%` overall / `+54.16 pp`; median error `23.55 -> 2.29 px` across `120` targets).
   - Ensure DOM ground-truth capture accounts for `window.scrollY` / resets scroll before viewport bounding-box reads so mobile `360x800` boxes never shift vertically.
3. **ROI-Primary Post-Click Perceptual Gate ([`CS 16`](../../case-studies/coordinate-ruler-perceptual-gate.md), `96` post-click episodes, `raw_sha256: 7df7f5b3f382`):**
   - Replace full-frame pixel diffing (`50%` accuracy; missed `24/24` small toggles) and naive OR-gates (`100%` ambient-noise FPR) with cropped **Region-of-Interest (ROI) primary perceptual diffing** around the target box (`96/96` = `100%` episode accuracy, **`0/24` (`0%`) ambient-noise FPR**).
4. **Multimodal Sequencer & Rendering Determinism ([`CS 23`](../../site/case-studies/zero-flicker-viseme-motion-graph-avatar.html)):**
   - For real-time streaming/avatar surfaces, gate neutral-anchor locking (`Wang-SSIM >= 85.0`), `0` DOM remounts, `0` black frames, and `< 50 ms` neutral return on TTS stop.

---

## Next Template & Cross-Links
- **Previous:** [Template 03 — Human + Local Judge Calibration & Degeneracy Guard Runbook](03-judge-calibration-and-degeneracy-gate.md)
- **Next:** [Template 05 — OWASP Agentic Red-Team Matrix & Release Exit Gates](05-owasp-agentic-redteam-and-release-gates.md)
- **Playbook Part 4 Reference:** [`docs/onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua`](../onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua)
- **Full Traceability Index:** [`docs/INDEX.md`](../INDEX.md)
