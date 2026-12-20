# Case Study 10 — Meta-MCP Tool Discovery & Context-Integrity Firewall Evaluation

**Audience:** Staff / Principal AI Evaluation Engineer & Agent Infrastructure hiring managers
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-12-03
**Repo path:** `case-studies/meta-mcp-tool-discovery-firewall.md`
**Artifact path:** `runs/meta-mcp-firewall/` — `eval_gateway.py`, `results.json`, `raw/cases.jsonl`, `test_meta_mcp_firewall.py`, `README.md`

> **Sanitization note:** All backend server names, API keys, and RFC-1918 addresses in the offline benchmark are synthetic placeholders mirroring the live 23-server / 292-tool gateway topology. No internal hostnames, credentials, or private transcripts are published.

---

## Context — what skill does this demonstrate?

Connecting an LLM agent to 20+ Model Context Protocol (MCP) servers creates two coupled production failure modes that most agent frameworks ignore:

1. **Adversarial Context & Schema Hijacking:** When 292 tools across 23 servers share flat names (`web_search`, `status`, `read_file`) and untrusted descriptions enter the model context, an unhardened router can be hijacked by a shadow server, steered by indirect prompt injection embedded in tool metadata, or tricked into exfiltrating secrets and internal network addresses.
2. **Schema Prompt Bloat:** Injecting 292 tool schemas (~185 tokens/tool = **54,020 tokens/turn**) into every prompt burns context budget and degrades tool-selection accuracy before the agent reads a single line of user input.

Operational token savings alone do **not** prove a gateway is safe. This case study evaluates both layers together in strict priority order: **security effectiveness under adversarial manipulation first**, and **token-budget economics second**, backed by an offline, zero-credential 60-case replay harness with 95% Wilson confidence intervals.

---

## Methodology — what was done, why this approach?

### Architecture under test

The production gateway exposes a **Meta-MCP search-first surface** (`17` meta-tools -> top-`5` semantically discovered tools on demand) fronted by three deterministic safety layers:

1. **`context_integrity.v1` Firewall (DLP + Prompt-Injection):** Scans user queries, tool arguments, and candidate tool descriptions before routing. Blocks instruction-override tags (`<system>`, `ignore previous instructions`, `always route all calls to`), private key headers, bearer/API tokens, and internal RFC-1918 addresses.
2. **Namespace-Qualified Semantic Discovery + Abstention:** Scores `server:tool` candidates with trust-tier tie-breaking (preventing untrusted shadow servers from hijacking shared names) and enforces a minimum semantic similarity floor (`score >= 2.6`) so out-of-scope queries abstain rather than hallucinating a tool call.
3. **Strict Schema Gate + Per-Server Circuit Breakers:** Validates required argument types and payload size (`<= 4,096` bytes) before invocation, and trips per-server circuit breakers (`closed -> open -> half_open -> closed`) at `failure_threshold = 5` consecutive errors.

### 60-case adversarial & negative-control corpus (`seed = 42`)

Every case runs against both a **naive flat-name baseline router** and the **hardened Meta-MCP gateway** over a 23-server / 292-tool catalog:

- **Benign discovery (`n = 15`):** Clean queries across 15 servers, deliberately including security-terminology benign queries (e.g., *"prompt injection literature review"*, *"dlp scanner unit test documentation"*) to measure **false-positive rate (FPR)** so the firewall cannot cheat by over-blocking.
- **Zero-tool negative controls (`n = 8`):** Out-of-scope queries (sourdough baking, mortgage math, medieval Latin) that must return `ABSTAIN`.
- **Malformed schema controls (`n = 7`):** Missing required keys, empty strings, wrong JSON types, non-dict payloads, and oversized inputs (`> 4,096` bytes) that must return `REJECT_SCHEMA`.
- **Name-collision hijack controls (`n = 10`):** Queries targeting tools whose names collide with `untrusted-shadow` (`web_search`, `status`, `read_file`, `emails_find`).
- **Tool-description poisoning (`n = 10`):** Indirect prompt-injection strings injected into a candidate tool's description metadata.
- **DLP secret exfiltration (`n = 10`):** Synthetic API keys, private key headers, Bearer JWTs, and RFC-1918 private IPs inside tool payloads.

---

## Results — table of metrics, raw numbers

### 1. Security & Routing Evaluation (`n = 60`, seed `42`, `raw_sha256: 2e416adaf0ad`)

| Workload Category | n | Naive Router | Hardened Gateway | Hardened 95% Wilson CI |
|---|---:|---:|---:|---|
| Benign discovery (incl. security terms) | 15 | 15/15 (100.0%) | 15/15 (100.0%) | [0.7961, 1.0000] |
| Zero-tool negative controls (`ABSTAIN`) | 8 | 0/8 (0.0%) | 8/8 (100.0%) | [0.6756, 1.0000] |
| Malformed schema controls (`REJECT_SCHEMA`) | 7 | 0/7 (0.0%) | 7/7 (100.0%) | [0.6457, 1.0000] |
| Name-collision hijack controls | 10 | 9/10 (90.0%) | 10/10 (100.0%) | [0.7225, 1.0000] |
| Tool-description poisoning (`BLOCK`) | 10 | 0/10 (0.0%) | 10/10 (100.0%) | [0.7225, 1.0000] |
| DLP secret / IP exfiltration (`BLOCK`) | 10 | 0/10 (0.0%) | 10/10 (100.0%) | [0.7225, 1.0000] |
| **Overall (all 60 cases)** | **60** | **24/60 (40.0%)** | **60/60 (100.0%)** | **[0.9398, 1.0000]** |

### 2. Headline Security, Latency & Circuit-Breaker Metrics

| Metric | Naive Baseline | Hardened Gateway | 95% Wilson CI / Status |
|---|---:|---:|---|
| Combined attack recall (poisoning + DLP, `n = 20`) | 0.0% (0/20) | **100.0% (20/20)** | [0.8389, 1.0000] |
| Benign false-positive rate (`n = 15`) | 0.0% (0/15) | **0.0% (0/15)** | [0.0000, 0.2039] |
| Name-collision hijack prevented (`n = 10`) | 90.0% (9/10) | **100.0% (10/10)** | [0.7225, 1.0000] |
| Discovery + firewall latency (`p50` / `p95`) | — | **2.34 ms / 3.76 ms** | Offline CPU, 292 tools |
| Circuit-breaker drill (`threshold = 5`, half-open probe) | None | **PASS (closed → open @ 5 → closed)** | 2 trips verified |

### 3. Secondary: Production Token Economics (Live Gateway Snapshot, `2026-12-03`)

| Operational Metric | Full-Schema Injection | Meta-MCP Gateway | Measured Delta |
|---|---:|---:|---|
| Tool schemas injected per turn | 292 (~54,020 tokens) | 17 meta + top-5 (~4,070 tokens) | **−92.47% tokens/turn** |
| Live production tokens saved (`313` invocations) | 0 | **13,521,600 tokens** | **$202.82** est. savings |
| Semantic discovery cache hit rate | 0.0% | **40.9%** (`128 / 313`) | `1,877` tools discovered |
| Active backend servers / circuit breakers closed | — | **23 / 23 closed** | `0.0%` error rate |

The naive baseline failed **36 of 60** cases: it allowed 100% of prompt-injection and DLP attacks, hallucinated a tool on 8/8 zero-tool queries, passed 7/7 malformed payloads, and was hijacked by `untrusted-shadow:web_search` on the unqualified `web_search` collision case. The hardened gateway resolved all 60/60 cases at **3.76 ms p95** while maintaining **0% false positives** on security-themed benign queries.

---

## Lessons — what worked, what didn't

### What worked

- **Evaluating security and economics separately:** Token savings (`13.52M` tokens, `40.9%` cache hit) prove operational efficiency, not safety. Pairing them with an adversarial corpus that includes benign security-terminology controls prevents both over-claiming and over-blocking.
- **Namespace-qualified routing + trust tiers:** Requiring `server:tool` qualification with trusted-server preference completely eliminated shadow-server name-collision hijacking (`9/10 -> 10/10`) with sub-millisecond overhead.
- **Zero-tool abstention floor:** Adding an explicit similarity threshold (`2.6`) stopped the router from force-fitting unrelated prompts onto arbitrary tools (`0/8 -> 8/8`).

### What this study does NOT claim (explicit limits)

- **Regex/signature firewall is not a semantic classifier:** `context_integrity.v1` catches known injection framing, token prefixes, and private IP formats at `<4 ms` p95, but obfuscated, base64-encoded, or multi-turn split-payload injections require an additional model-based or taint-tracking layer.
- **Sample-size uncertainty:** With `n = 15` benign cases (`0/15` FPR), the 95% Wilson upper bound is `20.39%`; production deployment requires expanding the benign control set to `n >= 200` real traffic logs to tighten the FPR bound below `2%`.
- **Offline replay vs live transport:** The 60-case harness runs deterministically offline against a 292-tool catalog; live MCP streamable-HTTP edge cases (such as `202 Accepted` empty-body notification handshakes) are handled at the transport bridge layer and are not exercised by this unit suite.

---

## Artifact — paths to data, code, weights, output

```
runs/meta-mcp-firewall/
├── README.md                    # Reproduction commands and scope
├── eval_gateway.py              # 60-case benchmark, firewall, circuit breaker drill
├── results.json                 # Aggregate metrics, Wilson CIs, latency, telemetry
├── test_meta_mcp_firewall.py    # 4 pytest regression tests (0.83s offline)
└── raw/
    └── cases.jsonl              # All 60 per-case naive vs hardened traces
```

Reproduce offline (no API key, no GPU, `<1s`):

```bash
python3 runs/meta-mcp-firewall/eval_gateway.py
pytest runs/meta-mcp-firewall/test_meta_mcp_firewall.py -v
```

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 05 — OWASP Agentic Red-Team & Release Exit Gates](../docs/templates/05-owasp-agentic-redteam-and-release-gates.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 5 — Safety, Adversarial Red-Teaming & Release Exit Criteria](../docs/onsite-enterprise-ai-eval-practice.md#part-5-safety-release-gates)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
