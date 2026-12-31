# Template 01 — Day-1 Zero-Egress VPC Intake, DLP Sanitization & OTel Schema

> **Parent Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 1](../onsite-enterprise-ai-eval-practice.md#part-1-intake)  
> **Linked Index:** [Published Portfolio & Playbook Linked Index (CS 01–CS 36)](../INDEX.md)  
> **Engagement Templates:** [MIT OSS Tools Hub](../../site/oss-tools-hub.html) · [Offline Reproduction Guide](../../site/eval-reproduction-guide.html) · [60-Second Proof Matrix](../../site/proof-matrix.html) · [60-Second Proof Matrix](../../site/proof-matrix.html) · [2-Week On-Site SOW Template](06-onsite-2week-sow-and-day10-handover.md)

---

<a id="enclave-metadata"></a>
## 1. Engagement & Enclave Intake Header

| Field | Value (Complete on Day-1 Kickoff) |
|---|---|
| **Client Legal Entity** | `[Client Legal Entity Name]` |
| **Engagement ID / Window** | `[ENG-YYYY-MM-DD]` · `[YYYY-MM-DD]` to `[YYYY-MM-DD]` |
| **Client SecOps / Technical POC** | `[Name, Title, Email / Slack Handle]` |
| **Consultant Lead** | `Jonathon Henderson, PhD (jhendersonphd@gmail.com)` |
| **Enclave Type** | `[Air-Gapped GPU Enclave | Private VPC Bastion | On-Prem K8s Namespace]` |
| **Scoped Inference Base URL** | `[Internal OpenAI-Compatible Endpoint URL]` |
| **EU AI Act / Compliance Tier** | `[Minimal | Limited | High-Risk Annex III | GPAI] · [SOC2/HIPAA/FINRA/PCI]` |
| **Named HITL Risk Owner** | `[Name, Role]` |

<a id="zero-egress-controls"></a>
## 2. Air-Gapped / Zero-Egress Security & Isolation Checklist

Verify every row with client SecOps **before** staging traces or executing any harness (`<= 90 minutes` target):

| Check ID | Mandatory Day-1 Control | Verification Command / Artifact | Supporting Portfolio Proof | Status |
|---|---|---|---|---|
| **Z01** | **Default-deny outbound network egress** (`iptables` / SG drop; `HTTP_PROXY` / `HTTPS_PROXY` unset; DNS restricted to enclave service discovery) | Socket/AST egress pre-check + blocked outbound probe log | [`run_all_benchmarks.py`](../../run_all_benchmarks.py) | `[ ]` |
| **Z02** | **Pre-staged SHA-256 wheelhouse & model digest manifest** (`pytest`, `deepeval`, `numpy`, `pillow`, `pyyaml`, local vLLM/SGLang/llama.cpp weights) | `sha256sum -c wheelhouse.sha256` | [`eval-regression-ci.yml`](../../.github/workflows/eval-regression-ci.yml) | `[ ]` |
| **Z03** | **Strict scratch isolation (`autouse` `mkdtemp`)** and read-only mounts on all production configs, queues, and ledgers | Cold-subprocess byte-delta assertion (`0` bytes modified) | [`CS 20`](../../case-studies/test-suite-production-ledger-pollution-gate.md) (`36 -> 0` queue leaks) · [`CS 12`](../../case-studies/multimodal-temporal-qa-calibration.md) (`+50 pt -> 0.0` TMP variance) | `[ ]` |
| **Z04** | **Dedicated eval inference quota / token** separated from production traffic rate-limit buckets (`concurrency <= 4` validated baseline) | Synthetic 1-tool canary returning valid structured payload | [`CS 09`](../../case-studies/judge-prompt-variant-matrix.md) · [`CS 19`](../../case-studies/silent-gateway-quota-rot-and-canary-failover.md) (`80/80` fault recall) | `[ ]` |
| **Z05** | **Read-only code snapshot + commit SHAs** captured for gateway, orchestrator, MCP catalog, judge prompts, and CI YAML | `git rev-parse HEAD` manifest recorded | [`CS 14`](../../case-studies/multi-provider-quota-routing.md) (SHA-256 ladder pin) | `[ ]` |
| **Z06** | **Complete MCP / function-calling inventory** (`read` vs `write` scopes, auth boundaries, namespace ownership) | Schema JSON dump audited for collisions & bloat | [`CS 10`](../../case-studies/meta-mcp-tool-discovery-firewall.md) (`23` servers / `292` tools) | `[ ]` |
| **Z07** | **Domain SME commitment & 7-day wipe SLA confirmation** (`2` raters × `2–4 h` across Days 2–4; zero live customer write keys) | Signed Day-1 read-only confirmation | [Offline Reproduction Guide](../../site/eval-reproduction-guide.html) · [Template 06](06-onsite-2week-sow-and-day10-handover.md) | `[ ]` |

<a id="injective-dlp"></a>
## 3. Two-Layer PII/Secret DLP & Injective Redaction Specification

1. **Structural & Pattern Scrubber ([`CS 10`](../../case-studies/meta-mcp-tool-discovery-firewall.md) `context_integrity.v1` pattern):** Strip API tokens, PEM keys, internal RFC 1918 / Tailscale IPs, SSNs, phone numbers, internal hostnames, and personal paths (`0/15` benign false positives at `2.65–3.76 ms` p95).
2. **Injective Token Mapping ([`CS 07`](../../case-studies/judge-inter-run-consistency.md) invariant):** Replace sensitive string `s` with `[TOKEN_<sha256_prefix(s)>]` — **never** collapse distinct strings into a single `[REDACTED]` constant, which artificially inflates exact-match and Cohen's $\kappa$ agreement (`0.000` drift verified across `43` sensitive strings in [`runs/judge-consistency/metrics.py`](../../runs/judge-consistency/metrics.py)).

<a id="otel-trace-schema"></a>
## 4. OpenTelemetry `gen_ai.*` Trace Intake Schema & HTTP-200 Guard

Normalize `200–1,000` anonymized traces into append-only JSONL matching **OTel GenAI Semantic Conventions (`gen_ai.*` v1.29+)** (see live inspector in [`playground.html#otel-genai-sandbox`](../../site/playground.html#otel-genai-sandbox)):

```json
{
  "schema_version": "onsite.eval.trace.v1",
  "traceparent": "00-0893faa486ad9c41b72e1109f4c82d1a-359e2ac175b40e12-01",
  "run_id": "2026-12-07T14:22:01Z#0042",
  "cluster_id": "session_or_entity_key_0042",
  "gen_ai.operation.name": "chat",
  "gen_ai.provider.name": "internal-vllm-enclave",
  "gen_ai.request.model": "qwen-72b-instruct",
  "gen_ai.request.temperature": 0.0,
  "gen_ai.usage.input_tokens": 6192,
  "gen_ai.usage.output_tokens": 412,
  "gen_ai.cache.read_input_tokens": 6080,
  "gen_ai.latency.ttft_ms": 116.1,
  "http_status": 200,
  "silent_fault_flags": [],
  "tool_calls": [{"name": "search_policy", "args_sha256": "...", "status": "ok"}],
  "input_ref": "traces/raw/0042_in.json",
  "output_ref": "traces/raw/0042_out.json",
  "intake_sha256": "<sha256_of_canonical_payload>"
}
```

**Mandatory HTTP-200 Silent-Fault Tagger ([`CS 19`](../../case-studies/silent-gateway-quota-rot-and-canary-failover.md)):** Tag `silent_fault_flags` on any `http_status == 200` response exhibiting:
- `HTTP200_UPSTREAM_429`: JSON body carries rate-limit or quota-rot error despite HTTP 200 wrapper.
- `HTTP200_ALIAS_400`: Deprecated model alias error inside HTTP 200 payload.
- `EMPTY_TOOL_PAYLOAD` / `MALFORMED_TOOL_XML`: Zero-finding tool output or broken tool XML (`CS 19`: `/health` missed `60/80` faults until replaced by 1-tool synthetic canary).

<a id="threat-surface-matrix"></a>
## 5. Day-1 Five-Surface Baseline Probe Matrix

| Surface | First-Day Probe | Supporting Case Studies & Reproducers |
|---|---|---|
| **Model Gateway / Router** | Second-opinion busy-vs-dead probe + 1-tool synthetic canary + prefix-hash sticky affinity check | [`CS 14`](../../case-studies/multi-provider-quota-routing.md) (`runs/provider-routing-eval/eval_routing.py`) · [`CS 19`](../../case-studies/silent-gateway-quota-rot-and-canary-failover.md) (`runs/silent-gateway-quota-rot/eval_gateway_canary.py`) · [`CS 21`](../../site/case-studies/unified-kv-vulkan-inference-recovery.html) · [`CS 22`](../../site/case-studies/rdna4-moe-speculative-inference-failover.html) |
| **RAG & Memory Store** | Dual-recall query replay + deterministic cross-lane fact-drift invariance check | [`CS 17`](../../case-studies/memory-split-brain-and-fact-drift-gate.md) (`runs/memory-split-brain-fact-drift/eval_memory_drift.py`) |
| **MCP / Tool-Use Layer** | Search-first tool catalog audit + 60-case adversarial & negative-control DLP replay | [`CS 10`](../../case-studies/meta-mcp-tool-discovery-firewall.md) (`runs/meta-mcp-firewall/eval_gateway.py`) |
| **Computer-Use / VLM Agent** | `0..1000` coordinate ruler + SoM audit + ROI perceptual diff + truncated-JSON check | [`CS 13`](../../case-studies/vlm-computer-use-grounding.md) (`runs/vlm-grounding-eval/eval_grounding.py`) · [`CS 16`](../../case-studies/coordinate-ruler-perceptual-gate.md) (`runs/coordinate-ruler-perceptual-gate/eval_ruler_perceptual.py`) · [`CS 24`](../../case-studies/case-study-24-fishstream-ttfa-wcag.md) |
| **Judge & Guardrail Layer** | Paired negative-control discrimination check + per-sample residual & per-axis safety audit | [`CS 03`](../../case-studies/multimodal-judge-comparison.md) · [`CS 04`](../../case-studies/safety-eval-pipeline.md) · [`CS 05`](../../case-studies/eval-pipeline-production.md) · [`CS 07`](../../case-studies/judge-inter-run-consistency.md) |

---

## Next Template & Cross-Links
- **Next Operational Step:** [Template 02 — Four-Bucket Golden-Set Curation & Wilson CI Threshold Sheet](02-golden-set-curation-and-wilson-gate.md)
- **Playbook Part 1 Reference:** [`docs/onsite-enterprise-ai-eval-practice.md#part-1-intake`](../onsite-enterprise-ai-eval-practice.md#part-1-intake)
- **Full Traceability Index:** [`docs/INDEX.md`](../INDEX.md)
