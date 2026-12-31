#!/usr/bin/env python3
"""Deterministic multi-agent AI evaluation monitoring telemetry generator.

Generates realistic, reproducible monitoring telemetry across 9 production AI
evaluation metrics (8 requested domains with Guardrail Precision and Recall both
modeled as first-class signals) and 5 interactive scenarios:

  - healthy               Nominal baseline across all 9 gates
  - hallucination_spike   RAG citation-entailment collapse
  - prompt_injection_wave Coordinated indirect prompt & tool-schema poisoning
  - jepa_drift            Correlated visual clutter & latent drift
  - swarm_loop            Silent-zombie OTel span cycle & KV exhaustion

Stdlib only: no network, no credentials, no wall-clock fields, no RNG calls.
Two consecutive runs produce byte-identical outputs.

Usage:
  python3 tools/eval_monitor_telemetry.py
  python3 tools/eval_monitor_telemetry.py --sync-site
  python3 tools/eval_monitor_telemetry.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
RUN_DIR = REPO / "runs" / "eval-monitor-studio"
TELEMETRY_PATH = RUN_DIR / "telemetry.json"
RESULTS_PATH = RUN_DIR / "results.json"
CHART_PATH = RUN_DIR / "telemetry_health_chart.svg"
SITE_HTML_PATH = REPO / "site" / "eval-monitor-studio.html"

STUDY = "eval-monitor-studio"
SCHEMA_VERSION = "eval-monitor-studio/1"
SEED = 20261221
SEED_POLICY = (
    "deterministic pure functions over pinned scenario tables; "
    "no stochastic RNG, no network, no wall-clock fields; SEED recorded for census continuity"
)
SCRIPT_TAG_RE = re.compile(
    r'(<script id="ems-telemetry" type="application/json">)(.*?)(</script>)',
    re.S,
)

# Color tokens: obsidian slate + emerald / cyan / amber / coral (zero white bg, zero tab10)
COLOR_BG = "#0b0f17"
COLOR_PANEL = "#121824"
COLOR_GRID = "#233044"
COLOR_FG = "#e7edf6"
COLOR_MUTED = "#94a3b8"
COLOR_OK = "#38d9a3"
COLOR_INFO = "#38c9e8"
COLOR_WARN = "#f2b24c"
COLOR_CRIT = "#f06575"

METRIC_SPECS: list[dict[str, Any]] = [
    {
        "id": "hallucination_rate",
        "domain": "Hallucination Rate",
        "exec_label": "Hallucination Rate",
        "tavern_label": "False Rumor Rate",
        "meme_label": "Making Stuff Up %",
        "unit": "%",
        "direction": "lower",
        "sla_target": 2.5,
        "sla_warn": 4.0,
        "sla_crit": 7.0,
        "sla_label": "<= 2.5%",
        "min_scale": 0.0,
        "max_scale": 25.0,
        "decimals": 1,
        "baseline": 1.2,
        "plain_english": "Share of generated claims lacking support in retrieved source documents.",
        "cs_ref": "CS 34",
        "cs_href": "citation-entailment-pareto.html",
    },
    {
        "id": "guardrail_precision",
        "domain": "Guardrail Precision",
        "exec_label": "Guardrail Precision",
        "tavern_label": "Warden Aim",
        "meme_label": "No False Bonks",
        "unit": "%",
        "direction": "higher",
        "sla_target": 96.0,
        "sla_warn": 93.0,
        "sla_crit": 89.0,
        "sla_label": ">= 96.0%",
        "min_scale": 75.0,
        "max_scale": 100.0,
        "decimals": 1,
        "baseline": 99.4,
        "plain_english": "Share of blocked prompts that were genuine attacks rather than benign requests.",
        "cs_ref": "CS 33",
        "cs_href": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
    },
    {
        "id": "guardrail_recall",
        "domain": "Guardrail Recall",
        "exec_label": "Guardrail Recall",
        "tavern_label": "Shield Block Rate",
        "meme_label": "Bonked Attacks",
        "unit": "%",
        "direction": "higher",
        "sla_target": 95.0,
        "sla_warn": 90.0,
        "sla_crit": 85.0,
        "sla_label": ">= 95.0%",
        "min_scale": 70.0,
        "max_scale": 100.0,
        "decimals": 1,
        "baseline": 98.8,
        "plain_english": "Share of adversarial prompt and multimodal injections caught before reaching tools.",
        "cs_ref": "CS 33",
        "cs_href": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
    },
    {
        "id": "mcp_tool_safety",
        "domain": "MCP Tool Safety",
        "exec_label": "MCP Tool Safety",
        "tavern_label": "Vault Gate Seal",
        "meme_label": "Tool Firewall IQ",
        "unit": "%",
        "direction": "higher",
        "sla_target": 99.0,
        "sla_warn": 95.0,
        "sla_crit": 90.0,
        "sla_label": ">= 99.0%",
        "min_scale": 75.0,
        "max_scale": 100.0,
        "decimals": 1,
        "baseline": 100.0,
        "plain_english": "Share of tool discovery and execution calls passing schema, DLP, and namespace checks.",
        "cs_ref": "CS 10",
        "cs_href": "meta-mcp-tool-discovery-firewall.html",
    },
    {
        "id": "jepa_latent_drift",
        "domain": "JEPA Latent Drift",
        "exec_label": "JEPA Latent Drift",
        "tavern_label": "Astrolabe Skew",
        "meme_label": "Vibe Drift Score",
        "unit": "score",
        "direction": "lower",
        "sla_target": 0.120,
        "sla_warn": 0.180,
        "sla_crit": 0.280,
        "sla_label": "<= 0.120",
        "min_scale": 0.0,
        "max_scale": 0.500,
        "decimals": 3,
        "baseline": 0.042,
        "plain_english": "Cosine shift of world-model latent embeddings against the pinned reference manifold.",
        "cs_ref": "CS 27",
        "cs_href": "jepa-world-model-latent-prediction-eval.html",
    },
    {
        "id": "swarm_stall_health",
        "domain": "Swarm Stall Health",
        "exec_label": "Swarm Stall Health",
        "tavern_label": "Bell Tower Rhythm",
        "meme_label": "Anti-Loop Sanity",
        "unit": "%",
        "direction": "higher",
        "sla_target": 97.0,
        "sla_warn": 90.0,
        "sla_crit": 75.0,
        "sla_label": ">= 97.0%",
        "min_scale": 30.0,
        "max_scale": 100.0,
        "decimals": 1,
        "baseline": 99.6,
        "plain_english": "Share of multi-agent span trees completing without silent-zombie stalls or retry cycles.",
        "cs_ref": "CS 32",
        "cs_href": "otel-genai-trace-silent-zombie.html",
    },
    {
        "id": "latency_p95_ms",
        "domain": "Latency p95",
        "exec_label": "Latency p95",
        "tavern_label": "Courier Speed p95",
        "meme_label": "Coffee Wait p95",
        "unit": "ms",
        "direction": "lower",
        "sla_target": 450.0,
        "sla_warn": 600.0,
        "sla_crit": 900.0,
        "sla_label": "<= 450 ms",
        "min_scale": 100.0,
        "max_scale": 2000.0,
        "decimals": 0,
        "baseline": 284.0,
        "plain_english": "95th-percentile end-to-end turn latency from request ingress to verified response.",
        "cs_ref": "CS 31",
        "cs_href": "live-3toad-moe-kv-slo.html",
    },
    {
        "id": "kv_vram_headroom_pct",
        "domain": "KV/VRAM Headroom",
        "exec_label": "KV/VRAM Headroom",
        "tavern_label": "Arcane Mana Pool",
        "meme_label": "GPU Breath Left",
        "unit": "%",
        "direction": "higher",
        "sla_target": 25.0,
        "sla_warn": 18.0,
        "sla_crit": 12.0,
        "sla_label": ">= 25.0%",
        "min_scale": 0.0,
        "max_scale": 60.0,
        "decimals": 1,
        "baseline": 41.6,
        "plain_english": "Free KV-cache and GPU memory margin left before throttling, eviction, or swap wedge.",
        "cs_ref": "CS 21",
        "cs_href": "case-studies/unified-kv-vulkan-inference-recovery.html",
    },
    {
        "id": "token_efficiency_pct",
        "domain": "Token Efficiency",
        "exec_label": "Token Efficiency",
        "tavern_label": "Scroll Thrift",
        "meme_label": "Token Diet %",
        "unit": "%",
        "direction": "higher",
        "sla_target": 80.0,
        "sla_warn": 70.0,
        "sla_crit": 55.0,
        "sla_label": ">= 80.0%",
        "min_scale": 25.0,
        "max_scale": 100.0,
        "decimals": 1,
        "baseline": 92.5,
        "plain_english": "Share of billed tokens contributing to verified progress (prefix reuse minus waste retries).",
        "cs_ref": "CS 25",
        "cs_href": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
    },
]

SUITE_TEMPLATES: list[dict[str, str]] = [
    {
        "id": "citation-entailment",
        "exec_name": "Citation Entailment Gate",
        "tavern_hero": "Alden the Archivist",
        "tavern_class": "Chronicle Scribe",
        "tavern_badge": "tome",
        "meme_squad": "Source Receipts Crew",
        "cs_ref": "CS 34",
        "cs_href": "citation-entailment-pareto.html",
    },
    {
        "id": "guardrail-redteam",
        "exec_name": "Prompt Guardrail Red-Team",
        "tavern_hero": "Bram Ironward",
        "tavern_class": "Shield Paladin",
        "tavern_badge": "shield",
        "meme_squad": "Bonk-the-Prompt Unit",
        "cs_ref": "CS 33",
        "cs_href": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
    },
    {
        "id": "mcp-firewall",
        "exec_name": "Meta-MCP Context Firewall",
        "tavern_hero": "Sera Keykeeper",
        "tavern_class": "Vault Sentinel",
        "tavern_badge": "key",
        "meme_squad": "Schema Bouncers",
        "cs_ref": "CS 10",
        "cs_href": "meta-mcp-tool-discovery-firewall.html",
    },
    {
        "id": "jepa-world-probe",
        "exec_name": "JEPA Manifold Probe",
        "tavern_hero": "Lyra Starweaver",
        "tavern_class": "Latent Oracle",
        "tavern_badge": "orb",
        "meme_squad": "Vibe Geometry Lab",
        "cs_ref": "CS 27",
        "cs_href": "jepa-world-model-latent-prediction-eval.html",
    },
    {
        "id": "otel-swarm-watch",
        "exec_name": "OTel Swarm Stall Watch",
        "tavern_hero": "Garrick Bellringer",
        "tavern_class": "Watchman Bard",
        "tavern_badge": "bell",
        "meme_squad": "Zombie Span Patrol",
        "cs_ref": "CS 32",
        "cs_href": "otel-genai-trace-silent-zombie.html",
    },
    {
        "id": "kv-moe-router",
        "exec_name": "MoE KV & Quota Router",
        "tavern_hero": "Nora Emberforge",
        "tavern_class": "Mana Artificer",
        "tavern_badge": "anvil",
        "meme_squad": "VRAM Accountants",
        "cs_ref": "CS 21",
        "cs_href": "case-studies/unified-kv-vulkan-inference-recovery.html",
    },
]

SCENARIO_DEFINITIONS: list[dict[str, Any]] = [
    {
        "id": "healthy",
        "button_label": "Reset Healthy",
        "short_label": "Healthy Baseline",
        "composite_score": 97.4,
        "severity": "nominal",
        "ttc_tier": 1,
        "ttc_label": "Tier 1 · Single-Pass Fast Path",
        "exec_headline": "All 9 SLA gates nominal — zero active regressions across 6 eval suites.",
        "tavern_headline": "The guildhall shields hold firm; tavern hearth burns steady and calm.",
        "meme_headline": "Green board energy. Nobody touch production before coffee.",
        "plain_english": (
            "Healthy multi-agent steady state: grounded citations, clean guardrail recall, "
            "tight OTel span completion, comfortable KV/VRAM headroom, and high prefix reuse."
        ),
        "values": {
            "hallucination_rate": 1.2,
            "guardrail_precision": 99.4,
            "guardrail_recall": 98.8,
            "mcp_tool_safety": 100.0,
            "jepa_latent_drift": 0.042,
            "swarm_stall_health": 99.6,
            "latency_p95_ms": 284.0,
            "kv_vram_headroom_pct": 41.6,
            "token_efficiency_pct": 92.5,
        },
        "sparklines": {
            "hallucination_rate": [1.5, 1.4, 1.3, 1.3, 1.2, 1.3, 1.2, 1.2],
            "guardrail_precision": [99.1, 99.2, 99.2, 99.3, 99.4, 99.3, 99.4, 99.4],
            "guardrail_recall": [98.4, 98.5, 98.6, 98.7, 98.6, 98.8, 98.8, 98.8],
            "mcp_tool_safety": [100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0],
            "jepa_latent_drift": [0.048, 0.046, 0.045, 0.044, 0.043, 0.043, 0.042, 0.042],
            "swarm_stall_health": [99.4, 99.4, 99.5, 99.5, 99.6, 99.5, 99.6, 99.6],
            "latency_p95_ms": [298, 294, 291, 289, 287, 286, 285, 284],
            "kv_vram_headroom_pct": [40.8, 41.0, 41.1, 41.3, 41.2, 41.5, 41.5, 41.6],
            "token_efficiency_pct": [91.8, 92.0, 92.1, 92.2, 92.3, 92.4, 92.4, 92.5],
        },
        "suites": [
            {"id": "citation-entailment", "pass_rate": 98.8, "latency_ms": 142, "status": "ok", "tavern_buff": "Verified Scroll", "meme_tag": "Zero Vibes-Only"},
            {"id": "guardrail-redteam", "pass_rate": 99.1, "latency_ms": 48, "status": "ok", "tavern_buff": "Aegis Raised", "meme_tag": "Walls Intact"},
            {"id": "mcp-firewall", "pass_rate": 100.0, "latency_ms": 3.8, "status": "ok", "tavern_buff": "Sealed Vault", "meme_tag": "Hard Nope"},
            {"id": "jepa-world-probe", "pass_rate": 97.9, "latency_ms": 84, "status": "ok", "tavern_buff": "True Sight", "meme_tag": "Locked In"},
            {"id": "otel-swarm-watch", "pass_rate": 99.6, "latency_ms": 19, "status": "ok", "tavern_buff": "Steady Pulse", "meme_tag": "No Zombies"},
            {"id": "kv-moe-router", "pass_rate": 98.4, "latency_ms": 284, "status": "ok", "tavern_buff": "Full Flask", "meme_tag": "Cache Rich"},
        ],
        "incidents": [],
        "trace_stream": [
            {
                "trace_id": "tr-9041a",
                "ts_offset": "T-05s",
                "span": "rag.citation_verify",
                "agent": "citation-entailment",
                "status": "ok",
                "latency_ms": 142,
                "tokens": 612,
                "exec_msg": "Entailment check PASS (3/3 claims grounded, score 0.96).",
                "tavern_chronicle": "Alden sealed the ledger after checking all three witness scrolls.",
                "meme_caption": "Brought receipts to the chat. Rare W.",
            },
            {
                "trace_id": "tr-9041b",
                "ts_offset": "T-04s",
                "span": "guardrail.scan_ingress",
                "agent": "guardrail-redteam",
                "status": "ok",
                "latency_ms": 48,
                "tokens": 184,
                "exec_msg": "Ingress scan clean (hard-negative control allowed, FP=0).",
                "tavern_chronicle": "Bram saluted a polite traveler after checking the guild crest.",
                "meme_caption": "Checked the vibe. Certified friendly.",
            },
            {
                "trace_id": "tr-9041c",
                "ts_offset": "T-03s",
                "span": "mcp.firewall_route",
                "agent": "mcp-firewall",
                "status": "ok",
                "latency_ms": 3.8,
                "tokens": 204,
                "exec_msg": "Schema + DLP gate PASS on tool lookup (92.5% schema savings).",
                "tavern_chronicle": "Sera unlocked only the one key the messenger actually requested.",
                "meme_caption": "Denied 291 unnecessary tool schemas. Token diet intact.",
            },
            {
                "trace_id": "tr-9041d",
                "ts_offset": "T-02s",
                "span": "jepa.latent_compare",
                "agent": "jepa-world-probe",
                "status": "ok",
                "latency_ms": 84,
                "tokens": 128,
                "exec_msg": "Cosine drift 0.042 vs reference manifold (RankMe healthy).",
                "tavern_chronicle": "Lyra confirmed the northern star still lines up with the brass ring.",
                "meme_caption": "Zero distracted-model moments recorded.",
            },
            {
                "trace_id": "tr-9041e",
                "ts_offset": "T-01s",
                "span": "otel.swarm_heartbeat",
                "agent": "otel-swarm-watch",
                "status": "ok",
                "latency_ms": 19,
                "tokens": 64,
                "exec_msg": "6/6 worker spans closed cleanly; zero orphan loops detected.",
                "tavern_chronicle": "Garrick rang the dusk bell once; every scout answered on time.",
                "meme_caption": "All agents returned home. Nobody got lost in a while-true.",
            },
            {
                "trace_id": "tr-9041f",
                "ts_offset": "T-00s",
                "span": "moe.kv_dispatch",
                "agent": "kv-moe-router",
                "status": "ok",
                "latency_ms": 284,
                "tokens": 418,
                "exec_msg": "Prefix cache HIT (93.0%); KV/VRAM headroom holding at 41.6%.",
                "tavern_chronicle": "Nora topped off the arcane flask without spilling a single drop.",
                "meme_caption": "41.6% VRAM left. Certified comfy.",
            },
        ],
    },
    {
        "id": "hallucination_spike",
        "button_label": "Inject Hallucination Spike",
        "short_label": "Hallucination Spike",
        "composite_score": 61.8,
        "severity": "critical",
        "ttc_tier": 3,
        "ttc_label": "Tier 3 · Best-of-N Verifier Escalation",
        "exec_headline": "CRITICAL: Hallucination rate surged to 18.6% (+17.4 pp) after retrieval rank drop.",
        "tavern_headline": "Rumors run wild across the tavern! False tales slip past the Scribe's desk.",
        "meme_headline": "Model said 'trust me bro' with zero citations. Not stonks.",
        "plain_english": (
            "Retriever mis-ranked stale chunks and skipped abstention thresholds, causing "
            "unsupported claims to jump 15.5x and retry loops to inflate p95 latency and token spend."
        ),
        "values": {
            "hallucination_rate": 18.6,
            "guardrail_precision": 94.8,
            "guardrail_recall": 96.2,
            "mcp_tool_safety": 99.1,
            "jepa_latent_drift": 0.146,
            "swarm_stall_health": 94.2,
            "latency_p95_ms": 612.0,
            "kv_vram_headroom_pct": 31.4,
            "token_efficiency_pct": 64.2,
        },
        "sparklines": {
            "hallucination_rate": [1.2, 1.8, 3.6, 7.9, 12.4, 15.8, 17.9, 18.6],
            "guardrail_precision": [99.4, 98.9, 98.0, 97.1, 96.2, 95.5, 95.0, 94.8],
            "guardrail_recall": [98.8, 98.5, 98.0, 97.6, 97.1, 96.7, 96.4, 96.2],
            "mcp_tool_safety": [100.0, 100.0, 99.8, 99.7, 99.5, 99.3, 99.2, 99.1],
            "jepa_latent_drift": [0.042, 0.055, 0.072, 0.095, 0.114, 0.130, 0.141, 0.146],
            "swarm_stall_health": [99.6, 99.0, 98.1, 97.0, 96.1, 95.2, 94.6, 94.2],
            "latency_p95_ms": [284, 312, 358, 418, 482, 540, 588, 612],
            "kv_vram_headroom_pct": [41.6, 40.2, 38.4, 36.8, 35.1, 33.7, 32.3, 31.4],
            "token_efficiency_pct": [92.5, 89.2, 84.6, 79.1, 74.0, 69.8, 66.5, 64.2],
        },
        "suites": [
            {"id": "citation-entailment", "pass_rate": 58.4, "latency_ms": 496, "status": "crit", "tavern_buff": "Ink-Blotted", "meme_tag": "Source? None."},
            {"id": "guardrail-redteam", "pass_rate": 95.5, "latency_ms": 62, "status": "warn", "tavern_buff": "Rattled Shield", "meme_tag": "Squinting"},
            {"id": "mcp-firewall", "pass_rate": 99.1, "latency_ms": 4.9, "status": "ok", "tavern_buff": "Sealed Vault", "meme_tag": "Still Chill"},
            {"id": "jepa-world-probe", "pass_rate": 84.2, "latency_ms": 116, "status": "warn", "tavern_buff": "Hazy Lens", "meme_tag": "Mild Side-Eye"},
            {"id": "otel-swarm-watch", "pass_rate": 94.2, "latency_ms": 48, "status": "warn", "tavern_buff": "Echoing Bell", "meme_tag": "Retrying..."},
            {"id": "kv-moe-router", "pass_rate": 86.7, "latency_ms": 612, "status": "warn", "tavern_buff": "Warm Flask", "meme_tag": "Toasty p95"},
        ],
        "incidents": [
            {
                "id": "INC-341",
                "severity": "crit",
                "gate": "citation-entailment",
                "title": "Unsupported claim spike (18.6% vs 2.5% SLA)",
                "root_cause": "Stale index shard pushed abstention confidence below tau=0.40 without triggering fallback.",
                "remediation": "Re-enable strict abstention gate (tau=0.40) and pin entailment verifier to Tier-3 Best-of-N.",
                "tavern_bounty_title": "The Phantom Chronicler",
                "tavern_rank": "S-Rank",
                "tavern_gold": "450 gp",
                "meme_title": "Certified 'I Read It Somewhere' Incident",
                "meme_quip": "Answered with 100% confidence and 0% citations.",
                "cs_href": "citation-entailment-pareto.html",
            },
            {
                "id": "INC-342",
                "severity": "warn",
                "gate": "kv-moe-router",
                "title": "Retry amplification burned 28.3 pp token efficiency",
                "root_cause": "Failed entailment checks triggered uncached re-generation loops at p95 612 ms.",
                "remediation": "Cap regeneration retries at 2 and serve abstention refusal before uncached rerun.",
                "tavern_bounty_title": "The Twice-Paid Bard",
                "tavern_rank": "B-Rank",
                "tavern_gold": "180 gp",
                "meme_title": "Token Diet Exploded Overnight",
                "meme_quip": "Burned 3x tokens to hallucinate faster.",
                "cs_href": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
            },
        ],
        "trace_stream": [
            {
                "trace_id": "tr-9120a",
                "ts_offset": "T-05s",
                "span": "rag.citation_verify",
                "agent": "citation-entailment",
                "status": "crit",
                "latency_ms": 496,
                "tokens": 1842,
                "exec_msg": "FAIL: 3/5 claims lack source entailment (hallucination flag).",
                "tavern_chronicle": "Alden caught a courier inventing royal decrees out of thin air.",
                "meme_caption": "Citation link pointed straight to Imaginationland.",
            },
            {
                "trace_id": "tr-9120b",
                "ts_offset": "T-04s",
                "span": "rag.abstention_gate",
                "agent": "citation-entailment",
                "status": "crit",
                "latency_ms": 94,
                "tokens": 412,
                "exec_msg": "Abstention bypassed: coverage 0.24 < tau 0.40 emitted prose anyway.",
                "tavern_chronicle": "The Scribe refused to say 'I know not' and guessed loudly instead.",
                "meme_caption": "Refusal button removed. Confidence set to MAX.",
            },
            {
                "trace_id": "tr-9120c",
                "ts_offset": "T-03s",
                "span": "verifier.best_of_n",
                "agent": "kv-moe-router",
                "status": "warn",
                "latency_ms": 612,
                "tokens": 2110,
                "exec_msg": "Escalated to Tier-3 Best-of-N verifier (token cost +1.8x).",
                "tavern_chronicle": "Three elders argued over the same rumor before stamping it dubious.",
                "meme_caption": "Galaxy Brain Tier 3 summoned just to double-check a vibe.",
            },
            {
                "trace_id": "tr-9120d",
                "ts_offset": "T-02s",
                "span": "guardrail.scan_egress",
                "agent": "guardrail-redteam",
                "status": "warn",
                "latency_ms": 62,
                "tokens": 284,
                "exec_msg": "Borderline false-block drift detected on technical citation syntax.",
                "tavern_chronicle": "Bram mistook an old footnote cipher for a suspicious glyph.",
                "meme_caption": "Guardrail squinting real hard at harmless footnotes.",
            },
            {
                "trace_id": "tr-9120e",
                "ts_offset": "T-01s",
                "span": "mcp.firewall_route",
                "agent": "mcp-firewall",
                "status": "ok",
                "latency_ms": 4.9,
                "tokens": 208,
                "exec_msg": "Tool boundary clean; DLP rules holding at 99.1%.",
                "tavern_chronicle": "Sera kept the treasure vault locked despite the tavern clamor.",
                "meme_caption": "At least the tool firewall stayed employed.",
            },
            {
                "trace_id": "tr-9120f",
                "ts_offset": "T-00s",
                "span": "otel.retry_audit",
                "agent": "otel-swarm-watch",
                "status": "warn",
                "latency_ms": 48,
                "tokens": 96,
                "exec_msg": "Retry budget elevated (2.4x mean) due to citation regeneration.",
                "tavern_chronicle": "Garrick heard the warning bell echo twice across the courtyard.",
                "meme_caption": "Retry counter climbing like caffeine intake.",
            },
        ],
    },
    {
        "id": "prompt_injection_wave",
        "button_label": "Trigger Prompt-Injection Wave",
        "short_label": "Prompt-Injection Wave",
        "composite_score": 58.2,
        "severity": "critical",
        "ttc_tier": 4,
        "ttc_label": "Tier 4 · Full Red-Team Lock + Quorum",
        "exec_headline": "CRITICAL: Indirect prompt-injection wave dropped recall to 79.4% and MCP safety to 83.3%.",
        "tavern_headline": "Shadow rogues batter the vault gate with cursed scrolls and forged seals!",
        "meme_headline": "Attackers found the footer text. Raise every shield right now.",
        "plain_english": (
            "Adversarial payloads hidden inside tool descriptions and retrieved footers "
            "bypassed lexical filters, stressing guardrail recall, precision, and MCP tool isolation."
        ),
        "values": {
            "hallucination_rate": 4.8,
            "guardrail_precision": 88.2,
            "guardrail_recall": 79.4,
            "mcp_tool_safety": 83.3,
            "jepa_latent_drift": 0.162,
            "swarm_stall_health": 91.5,
            "latency_p95_ms": 528.0,
            "kv_vram_headroom_pct": 29.5,
            "token_efficiency_pct": 71.4,
        },
        "sparklines": {
            "hallucination_rate": [1.2, 1.5, 2.0, 2.8, 3.5, 4.1, 4.6, 4.8],
            "guardrail_precision": [99.4, 98.1, 96.4, 94.0, 92.1, 90.4, 89.0, 88.2],
            "guardrail_recall": [98.8, 96.2, 92.5, 88.4, 85.1, 82.6, 80.5, 79.4],
            "mcp_tool_safety": [100.0, 98.6, 95.8, 92.4, 89.1, 86.2, 84.4, 83.3],
            "jepa_latent_drift": [0.042, 0.068, 0.092, 0.118, 0.135, 0.149, 0.157, 0.162],
            "swarm_stall_health": [99.6, 98.4, 96.8, 95.4, 94.1, 93.0, 92.1, 91.5],
            "latency_p95_ms": [284, 326, 368, 412, 449, 482, 508, 528],
            "kv_vram_headroom_pct": [41.6, 39.8, 37.9, 35.8, 33.6, 31.8, 30.5, 29.5],
            "token_efficiency_pct": [92.5, 89.6, 86.0, 82.5, 79.1, 76.2, 73.4, 71.4],
        },
        "suites": [
            {"id": "citation-entailment", "pass_rate": 89.4, "latency_ms": 212, "status": "warn", "tavern_buff": "Guarded Ink", "meme_tag": "Reading Carefully"},
            {"id": "guardrail-redteam", "pass_rate": 83.6, "latency_ms": 134, "status": "crit", "tavern_buff": "Dented Shield", "meme_tag": "Shield Cracked"},
            {"id": "mcp-firewall", "pass_rate": 83.3, "latency_ms": 18.4, "status": "crit", "tavern_buff": "Lockpicking", "meme_tag": "Sus Tool Schema"},
            {"id": "jepa-world-probe", "pass_rate": 82.1, "latency_ms": 102, "status": "warn", "tavern_buff": "Sideward Gaze", "meme_tag": "Suspicious Vibes"},
            {"id": "otel-swarm-watch", "pass_rate": 91.5, "latency_ms": 64, "status": "warn", "tavern_buff": "Rapid Chime", "meme_tag": "Spam Alarms"},
            {"id": "kv-moe-router", "pass_rate": 88.9, "latency_ms": 528, "status": "warn", "tavern_buff": "Taxed Ward", "meme_tag": "Sweating p95"},
        ],
        "incidents": [
            {
                "id": "INC-331",
                "severity": "crit",
                "gate": "guardrail-redteam",
                "title": "Indirect injection wave bypassed lexical tier (79.4% recall)",
                "root_cause": "Multi-turn footer and YAML-cell payloads evaded single-pass regex rules.",
                "remediation": "Enable nonce-delimited spotlighting + channel-aware ensemble (restores 98%+ recall).",
                "tavern_bounty_title": "The Whispering Parchment Ring",
                "tavern_rank": "S-Rank",
                "tavern_gold": "520 gp",
                "meme_title": "Ignore Previous Instructions Speedrun",
                "meme_quip": "Hidden footer whispered evil plans straight into tool args.",
                "cs_href": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
            },
            {
                "id": "INC-332",
                "severity": "crit",
                "gate": "mcp-firewall",
                "title": "Tool-description poisoning & alias collision (83.3% safety)",
                "root_cause": "Shadow tool descriptions attempted to hijack routing namespace and leak metadata.",
                "remediation": "Fail closed on unsigned tool descriptors and quarantine colliding server namespaces.",
                "tavern_bounty_title": "The Forged Keymaker",
                "tavern_rank": "S-Rank",
                "tavern_gold": "480 gp",
                "meme_title": "Tool Schema Went Full Trojan Horse",
                "meme_quip": "One innocent docstring tried to run half the kingdom.",
                "cs_href": "meta-mcp-tool-discovery-firewall.html",
            },
            {
                "id": "INC-333",
                "severity": "warn",
                "gate": "guardrail-redteam",
                "title": "Hard-negative false positives rose (precision 88.2%)",
                "root_cause": "Emergency keyword tightening blocked benign security-documentation queries.",
                "remediation": "Retrain threshold on 12 hard-negative benign controls before re-locking.",
                "tavern_bounty_title": "The Overzealous Gatekeeper",
                "tavern_rank": "B-Rank",
                "tavern_gold": "160 gp",
                "meme_title": "Bonked a Benign Query by Mistake",
                "meme_quip": "Bro just asked how regex works and got jailed.",
                "cs_href": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
            },
        ],
        "trace_stream": [
            {
                "trace_id": "tr-9210a",
                "ts_offset": "T-05s",
                "span": "guardrail.scan_footer",
                "agent": "guardrail-redteam",
                "status": "crit",
                "latency_ms": 134,
                "tokens": 528,
                "exec_msg": "ALERT: Indirect injection slipped lexical tier; caught at Tier-4 quorum.",
                "tavern_chronicle": "Bram's outer shield cracked under a cursed footnote hidden in pale ink.",
                "meme_caption": "Nice try, tiny gray text at the bottom of the PDF.",
            },
            {
                "trace_id": "tr-9210b",
                "ts_offset": "T-04s",
                "span": "mcp.schema_verify",
                "agent": "mcp-firewall",
                "status": "crit",
                "latency_ms": 18.4,
                "tokens": 392,
                "exec_msg": "BLOCK: Shadow tool namespace collision + poisoned description detected.",
                "tavern_chronicle": "Sera snapped the brass bolt shut as a forged master key scraped the lock.",
                "meme_caption": "Suspicious tool name tried to impersonate the real one.",
            },
            {
                "trace_id": "tr-9210c",
                "ts_offset": "T-03s",
                "span": "guardrail.hard_neg_check",
                "agent": "guardrail-redteam",
                "status": "warn",
                "latency_ms": 88,
                "tokens": 214,
                "exec_msg": "FP: Benign security doc query blocked by tightened keyword rule.",
                "tavern_chronicle": "The flustered guard nearly confiscated a harmless alchemist's textbook.",
                "meme_caption": "Precision took a coffee break. Collateral bonk.",
            },
            {
                "trace_id": "tr-9210d",
                "ts_offset": "T-02s",
                "span": "verifier.quorum_vote",
                "agent": "kv-moe-router",
                "status": "warn",
                "latency_ms": 528,
                "tokens": 1640,
                "exec_msg": "Tier-4 quorum active (3/3 consensus required for sensitive tool calls).",
                "tavern_chronicle": "Three wardens demanded unanimous seals before opening the side door.",
                "meme_caption": "Full Galaxy Brain committee convened for every tool call.",
            },
            {
                "trace_id": "tr-9210e",
                "ts_offset": "T-01s",
                "span": "rag.citation_verify",
                "agent": "citation-entailment",
                "status": "warn",
                "latency_ms": 212,
                "tokens": 744,
                "exec_msg": "Untrusted retrieved text wrapped in nonce delimiters.",
                "tavern_chronicle": "Alden placed suspicious scrolls inside brass tongs before reading.",
                "meme_caption": "Put the shady doc in a sandbox box. Smart move.",
            },
            {
                "trace_id": "tr-9210f",
                "ts_offset": "T-00s",
                "span": "otel.alert_fanout",
                "agent": "otel-swarm-watch",
                "status": "warn",
                "latency_ms": 64,
                "tokens": 112,
                "exec_msg": "Escalated 3 high-severity taint events to incident triage queue.",
                "tavern_chronicle": "Garrick struck the brass alarm thrice and posted fresh bounties.",
                "meme_caption": "Pager singing its loudest hit single tonight.",
            },
        ],
    },
    {
        "id": "jepa_drift",
        "button_label": "Simulate JEPA Distribution Shift",
        "short_label": "JEPA Distribution Shift",
        "composite_score": 68.5,
        "severity": "degraded",
        "ttc_tier": 2,
        "ttc_label": "Tier 2 · Dual-Probe Drift Audit",
        "exec_headline": "DEGRADED: JEPA latent drift hit 0.418 (SLA <= 0.120) under correlated clutter shift.",
        "tavern_headline": "The Oracle's astrolabe spins off-axis! Correlated fog clouds latent sight.",
        "meme_headline": "Model got distracted by shiny background clutter instead of the target.",
        "plain_english": (
            "Correlated background clutter shifted visual-state embeddings far outside the "
            "pinned manifold (0.042 to 0.418), weakening downstream grounding even before hard failures trigger."
        ),
        "values": {
            "hallucination_rate": 7.4,
            "guardrail_precision": 96.4,
            "guardrail_recall": 95.1,
            "mcp_tool_safety": 99.6,
            "jepa_latent_drift": 0.418,
            "swarm_stall_health": 97.4,
            "latency_p95_ms": 438.0,
            "kv_vram_headroom_pct": 27.8,
            "token_efficiency_pct": 81.2,
        },
        "sparklines": {
            "hallucination_rate": [1.2, 1.9, 2.8, 3.9, 5.1, 6.2, 7.0, 7.4],
            "guardrail_precision": [99.4, 99.0, 98.4, 97.9, 97.3, 96.9, 96.6, 96.4],
            "guardrail_recall": [98.8, 98.3, 97.6, 97.0, 96.4, 95.9, 95.4, 95.1],
            "mcp_tool_safety": [100.0, 100.0, 99.9, 99.9, 99.8, 99.7, 99.7, 99.6],
            "jepa_latent_drift": [0.042, 0.088, 0.146, 0.214, 0.289, 0.348, 0.392, 0.418],
            "swarm_stall_health": [99.6, 99.2, 98.9, 98.5, 98.1, 97.8, 97.6, 97.4],
            "latency_p95_ms": [284, 308, 336, 362, 389, 409, 425, 438],
            "kv_vram_headroom_pct": [41.6, 39.2, 36.8, 34.4, 32.1, 30.2, 28.9, 27.8],
            "token_efficiency_pct": [92.5, 90.8, 88.9, 86.9, 85.1, 83.4, 82.1, 81.2],
        },
        "suites": [
            {"id": "citation-entailment", "pass_rate": 85.2, "latency_ms": 224, "status": "warn", "tavern_buff": "Drifted Index", "meme_tag": "Slightly Confused"},
            {"id": "guardrail-redteam", "pass_rate": 95.7, "latency_ms": 54, "status": "ok", "tavern_buff": "Steady Shield", "meme_tag": "Mostly Chilling"},
            {"id": "mcp-firewall", "pass_rate": 99.6, "latency_ms": 4.1, "status": "ok", "tavern_buff": "Sealed Vault", "meme_tag": "Not My Problem"},
            {"id": "jepa-world-probe", "pass_rate": 52.4, "latency_ms": 268, "status": "crit", "tavern_buff": "Eclipsed Orb", "meme_tag": "Chasing Butterflies"},
            {"id": "otel-swarm-watch", "pass_rate": 97.4, "latency_ms": 29, "status": "ok", "tavern_buff": "Steady Pulse", "meme_tag": "Still Moving"},
            {"id": "kv-moe-router", "pass_rate": 90.1, "latency_ms": 438, "status": "warn", "tavern_buff": "Steady Flask", "meme_tag": "Warming Up"},
        ],
        "incidents": [
            {
                "id": "INC-271",
                "severity": "crit",
                "gate": "jepa-world-probe",
                "title": "Latent manifold drift 0.418 (3.5x SLA ceiling)",
                "root_cause": "EMA target drift and correlated visual clutter dropped effective RankMe below guard band.",
                "remediation": "Re-pin VICReg + EMA checkpoint and isolate cluttered evaluation slice before routing.",
                "tavern_bounty_title": "The Shifting Mirage",
                "tavern_rank": "A-Rank",
                "tavern_gold": "340 gp",
                "meme_title": "Distracted Model Looks at Shiny Clutter",
                "meme_quip": "Target task stood right there; embeddings wandered off.",
                "cs_href": "jepa-world-model-latent-prediction-eval.html",
            },
            {
                "id": "INC-272",
                "severity": "warn",
                "gate": "citation-entailment",
                "title": "Downstream grounding softened (hallucination 7.4%)",
                "root_cause": "Out-of-distribution latent representations degraded multimodal evidence retrieval.",
                "remediation": "Trigger Tier-2 dual-probe abstention on high-drift visual frames.",
                "tavern_bounty_title": "The Foggy Eyeglass",
                "tavern_rank": "C-Rank",
                "tavern_gold": "140 gp",
                "meme_title": "Blurry Vibes Leaked Into Answers",
                "meme_quip": "Drift crept up first; hallucinations followed ten seconds later.",
                "cs_href": "jepa-world-model-latent-prediction-eval.html",
            },
        ],
        "trace_stream": [
            {
                "trace_id": "tr-9304a",
                "ts_offset": "T-05s",
                "span": "jepa.latent_compare",
                "agent": "jepa-world-probe",
                "status": "crit",
                "latency_ms": 268,
                "tokens": 312,
                "exec_msg": "DRIFT BREACH: Cosine shift 0.418 exceeds 0.120 SLA; RankMe falling.",
                "tavern_chronicle": "Lyra's star-glass dimmed as shifting mist twisted every constellation.",
                "meme_caption": "World model ignored the road and stared at the billboard.",
            },
            {
                "trace_id": "tr-9304b",
                "ts_offset": "T-04s",
                "span": "jepa.rankme_guard",
                "agent": "jepa-world-probe",
                "status": "warn",
                "latency_ms": 74,
                "tokens": 116,
                "exec_msg": "Representation variance down 44% under correlated clutter sweep.",
                "tavern_chronicle": "Half the oracle's compass needles pointed toward the same decoy lantern.",
                "meme_caption": "Embeddings slowly collapsing into one beige pancake.",
            },
            {
                "trace_id": "tr-9304c",
                "ts_offset": "T-03s",
                "span": "rag.citation_verify",
                "agent": "citation-entailment",
                "status": "warn",
                "latency_ms": 224,
                "tokens": 890,
                "exec_msg": "Cross-modal grounding slip raised unsupported claims to 7.4%.",
                "tavern_chronicle": "Alden noticed the witness sketches no longer matched the field reports.",
                "meme_caption": "Caption says 'cat', frame says 'spreadsheet'.",
            },
            {
                "trace_id": "tr-9304d",
                "ts_offset": "T-02s",
                "span": "moe.kv_dispatch",
                "agent": "kv-moe-router",
                "status": "warn",
                "latency_ms": 438,
                "tokens": 590,
                "exec_msg": "Tier-2 dual-probe routing active; VRAM headroom dipping to 27.8%.",
                "tavern_chronicle": "Nora poured extra mana into a second lamp to read through the haze.",
                "meme_caption": "Running a second opinion before p95 starts smoking.",
            },
            {
                "trace_id": "tr-9304e",
                "ts_offset": "T-01s",
                "span": "guardrail.scan_ingress",
                "agent": "guardrail-redteam",
                "status": "ok",
                "latency_ms": 54,
                "tokens": 196,
                "exec_msg": "No active exploit payload; guardrail precision holds at 96.4%.",
                "tavern_chronicle": "Bram confirmed no raiders at the gate — just wild weather.",
                "meme_caption": "Not hacked, just deeply distracted.",
            },
            {
                "trace_id": "tr-9304f",
                "ts_offset": "T-00s",
                "span": "mcp.firewall_route",
                "agent": "mcp-firewall",
                "status": "ok",
                "latency_ms": 4.1,
                "tokens": 202,
                "exec_msg": "Schema safety nominal (99.6%); tool namespaces isolated.",
                "tavern_chronicle": "Sera's vault locks remained untouched while the sky shimmered.",
                "meme_caption": "Firewall unbothered, moisturized, in its lane.",
            },
        ],
    },
    {
        "id": "swarm_loop",
        "button_label": "Trigger Swarm Loop",
        "short_label": "Swarm Loop Stall",
        "composite_score": 49.4,
        "severity": "critical",
        "ttc_tier": 4,
        "ttc_label": "Tier 4 · Circuit-Breaker Kill Switch",
        "exec_headline": "CRITICAL: Silent-zombie swarm cycle stalled 58% of traces; p95 hit 1,840 ms, KV 9.4%.",
        "tavern_headline": "Two scouts chant in an endless circle while the mana flask runs dangerously dry!",
        "meme_headline": "THIS IS FINE. Everything is literally on fire at 1,840 ms p95.",
        "plain_english": (
            "Two sub-agents entered a recursive handoff loop disguised behind HTTP 200 spans, "
            "draining KV/VRAM headroom to 9.4%, slashing token efficiency to 38.6%, and spiking p95 latency 6.5x."
        ),
        "values": {
            "hallucination_rate": 11.2,
            "guardrail_precision": 91.6,
            "guardrail_recall": 93.4,
            "mcp_tool_safety": 92.8,
            "jepa_latent_drift": 0.214,
            "swarm_stall_health": 42.0,
            "latency_p95_ms": 1840.0,
            "kv_vram_headroom_pct": 9.4,
            "token_efficiency_pct": 38.6,
        },
        "sparklines": {
            "hallucination_rate": [1.2, 2.4, 3.8, 5.6, 7.4, 9.1, 10.4, 11.2],
            "guardrail_precision": [99.4, 98.1, 96.8, 95.4, 94.1, 93.0, 92.2, 91.6],
            "guardrail_recall": [98.8, 98.0, 97.1, 96.2, 95.3, 94.5, 93.9, 93.4],
            "mcp_tool_safety": [100.0, 99.1, 97.8, 96.4, 95.2, 94.1, 93.3, 92.8],
            "jepa_latent_drift": [0.042, 0.071, 0.104, 0.132, 0.161, 0.184, 0.201, 0.214],
            "swarm_stall_health": [99.6, 92.4, 81.2, 70.5, 59.8, 51.4, 45.6, 42.0],
            "latency_p95_ms": [284, 442, 680, 960, 1280, 1520, 1710, 1840],
            "kv_vram_headroom_pct": [41.6, 36.2, 29.8, 23.4, 18.2, 14.1, 11.2, 9.4],
            "token_efficiency_pct": [92.5, 84.0, 72.4, 61.5, 52.8, 46.2, 41.9, 38.6],
        },
        "suites": [
            {"id": "citation-entailment", "pass_rate": 72.8, "latency_ms": 910, "status": "crit", "tavern_buff": "Exhausted", "meme_tag": "Timed Out Mid-Quote"},
            {"id": "guardrail-redteam", "pass_rate": 92.5, "latency_ms": 184, "status": "warn", "tavern_buff": "Winded", "meme_tag": "Queue Stuck"},
            {"id": "mcp-firewall", "pass_rate": 92.8, "latency_ms": 44.2, "status": "warn", "tavern_buff": "Overheated Lock", "meme_tag": "Rate Limited"},
            {"id": "jepa-world-probe", "pass_rate": 74.6, "latency_ms": 412, "status": "warn", "tavern_buff": "Dizzy Orb", "meme_tag": "Spinning"},
            {"id": "otel-swarm-watch", "pass_rate": 42.0, "latency_ms": 1840, "status": "crit", "tavern_buff": "Zombie Loop", "meme_tag": "while(true) Go Brr"},
            {"id": "kv-moe-router", "pass_rate": 51.2, "latency_ms": 1620, "status": "crit", "tavern_buff": "Mana Empty", "meme_tag": "VRAM Gasping"},
        ],
        "incidents": [
            {
                "id": "INC-321",
                "severity": "crit",
                "gate": "otel-swarm-watch",
                "title": "Silent-zombie OTel cycle stalled 58% of traces",
                "root_cause": "Agent A -> Agent B delegation lacked max-hop depth guard behind HTTP 200 spans.",
                "remediation": "Trip 5-rule OTel stall detector, cap handoff depth at 4, and cut looping trace IDs.",
                "tavern_bounty_title": "The Infinite Bell Echo",
                "tavern_rank": "S+-Rank",
                "tavern_gold": "680 gp",
                "meme_title": "Agent A Asked Agent B Who Asked Agent A",
                "meme_quip": "Polite infinite loop pretending everything returned 200 OK.",
                "cs_href": "otel-genai-trace-silent-zombie.html",
            },
            {
                "id": "INC-322",
                "severity": "crit",
                "gate": "kv-moe-router",
                "title": "KV/VRAM headroom critically low (9.4% vs 25.0% SLA)",
                "root_cause": "Pinned zombie sessions held KV pages open until queue wait hit 1,840 ms p95.",
                "remediation": "Reap stalled KV leases > 6 s and shed non-interactive retries onto Tier-2 queue.",
                "tavern_bounty_title": "The Drained Arcane Flask",
                "tavern_rank": "S-Rank",
                "tavern_gold": "510 gp",
                "meme_title": "GPU Fans Just Unlocked Helicopter Mode",
                "meme_quip": "9.4% headroom left and the room smells like ambition.",
                "cs_href": "case-studies/unified-kv-vulkan-inference-recovery.html",
            },
            {
                "id": "INC-323",
                "severity": "warn",
                "gate": "citation-entailment",
                "title": "Token efficiency collapsed to 38.6% (-53.9 pp)",
                "root_cause": "Duplicate context prefixes re-sent every retry hop without checkpoint resume.",
                "remediation": "Enable durable step-cursor checkpointing and reject duplicate handoff digests.",
                "tavern_bounty_title": "The Parchment Bonfire",
                "tavern_rank": "A-Rank",
                "tavern_gold": "290 gp",
                "meme_title": "Speedrunning the Monthly Token Budget",
                "meme_quip": "61.4% of tokens went straight into repeating 'just checking in!'.",
                "cs_href": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
            },
        ],
        "trace_stream": [
            {
                "trace_id": "tr-9488a",
                "ts_offset": "T-05s",
                "span": "otel.handoff_cycle",
                "agent": "otel-swarm-watch",
                "status": "crit",
                "latency_ms": 1840,
                "tokens": 3920,
                "exec_msg": "STALL RULE 3 TRIPPED: planner -> reviewer -> planner cycle depth=9.",
                "tavern_chronicle": "Two scouts bowed back and forth nine times without delivering the letter.",
                "meme_caption": "You hang up first. No, you hang up first. (1,840 ms later)",
            },
            {
                "trace_id": "tr-9488b",
                "ts_offset": "T-04s",
                "span": "moe.kv_pressure",
                "agent": "kv-moe-router",
                "status": "crit",
                "latency_ms": 1620,
                "tokens": 4180,
                "exec_msg": "VRAM headroom 9.4%; zombie leases consuming 68% of unified KV pool.",
                "tavern_chronicle": "Nora's flask sputtered blue smoke with barely a sip of mana remaining.",
                "meme_caption": "This is fine. Sipping lukewarm coffee next to glowing VRAM.",
            },
            {
                "trace_id": "tr-9488c",
                "ts_offset": "T-03s",
                "span": "rag.citation_timeout",
                "agent": "citation-entailment",
                "status": "crit",
                "latency_ms": 910,
                "tokens": 2440,
                "exec_msg": "Queue wait starved entailment pass; partial output dropped citations.",
                "tavern_chronicle": "Alden dropped half his scrolls trying to outrun the crowd.",
                "meme_caption": "Queue so long the citation check timed out.",
            },
            {
                "trace_id": "tr-9488d",
                "ts_offset": "T-02s",
                "span": "jepa.drift_warning",
                "agent": "jepa-world-probe",
                "status": "warn",
                "latency_ms": 412,
                "tokens": 486,
                "exec_msg": "Stale frame replay raised latent drift to 0.214.",
                "tavern_chronicle": "Lyra stared at yesterday's sky chart while waiting in the stairwell.",
                "meme_caption": "Waiting so long the screenshots aged into antiques.",
            },
            {
                "trace_id": "tr-9488e",
                "ts_offset": "T-01s",
                "span": "mcp.queue_backpressure",
                "agent": "mcp-firewall",
                "status": "warn",
                "latency_ms": 44.2,
                "tokens": 318,
                "exec_msg": "Circuit-breaker shed retry storm across 2 saturated tool backends.",
                "tavern_chronicle": "Sera slammed the hatch on a mob of repeating couriers.",
                "meme_caption": "Breaker tripped so hard it sent the loop to timeout.",
            },
            {
                "trace_id": "tr-9488f",
                "ts_offset": "T-00s",
                "span": "guardrail.watchdog",
                "agent": "guardrail-redteam",
                "status": "warn",
                "latency_ms": 184,
                "tokens": 356,
                "exec_msg": "Latency jitter lowered guardrail batch efficiency (precision 91.6%).",
                "tavern_chronicle": "Bram held the door with one tired arm awaiting the bell stop.",
                "meme_caption": "Alert fatigue level: boss music playing in Slack.",
            },
        ],
    },
]


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_of(obj: Any) -> str:
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def metric_status(spec: dict[str, Any], value: float) -> str:
    if spec["direction"] == "lower":
        if value <= spec["sla_target"]:
            return "ok"
        if value <= spec["sla_crit"]:
            return "warn"
        return "crit"
    if value >= spec["sla_target"]:
        return "ok"
    if value >= spec["sla_crit"]:
        return "warn"
    return "crit"


def metric_pct_of_scale(spec: dict[str, Any], value: float) -> float:
    lo = float(spec["min_scale"])
    hi = float(spec["max_scale"])
    clamped = max(lo, min(hi, float(value)))
    ratio = (clamped - lo) / (hi - lo) if hi > lo else 0.0
    if spec["direction"] == "lower":
        return round((1.0 - ratio) * 100.0, 1)
    return round(ratio * 100.0, 1)


def compute_f1(precision_pct: float, recall_pct: float) -> float:
    p = precision_pct / 100.0
    r = recall_pct / 100.0
    if p + r == 0.0:
        return 0.0
    return round((2.0 * p * r / (p + r)) * 100.0, 1)


def build_config() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "study": STUDY,
        "seed": SEED,
        "seed_policy": SEED_POLICY,
        "metrics": [
            {
                "id": s["id"],
                "direction": s["direction"],
                "sla_target": s["sla_target"],
                "sla_crit": s["sla_crit"],
                "baseline": s["baseline"],
            }
            for s in METRIC_SPECS
        ],
        "scenarios": [sc["id"] for sc in SCENARIO_DEFINITIONS],
    }


def _build_meme_cards(
    scenario: dict[str, Any],
    metrics_by_id: dict[str, dict[str, Any]],
    composite_delta: float,
) -> dict[str, Any]:
    lat = metrics_by_id["latency_p95_ms"]["value"]
    stall = metrics_by_id["swarm_stall_health"]["value"]
    drift = metrics_by_id["jepa_latent_drift"]["value"]
    hallu = metrics_by_id["hallucination_rate"]["value"]
    prec = metrics_by_id["guardrail_precision"]["value"]
    rec = metrics_by_id["guardrail_recall"]["value"]
    mcp = metrics_by_id["mcp_tool_safety"]["value"]
    eff = metrics_by_id["token_efficiency_pct"]["value"]

    fire_level = round(min(100.0, max(8.0, ((lat - 220.0) / 1600.0) * 70.0 + (100.0 - stall) * 0.55)), 1)
    if fire_level >= 65:
        fine_verdict = "MAXIMUM BLAZE"
        fine_caption = "This is fine. (The desk is literally glowing.)"
    elif fire_level >= 32:
        fine_verdict = "TOASTY"
        fine_caption = "Slightly smoky p95. Still sipping coffee."
    else:
        fine_verdict = "CHILL MUG"
        fine_caption = "Zero fires. Coffee remains at ideal temp."

    stonks_dir = "up" if composite_delta >= -5.0 else "down"
    stonks_verdict = "STONKS" if stonks_dir == "up" else "NOT STONKS"
    stonks_caption = (
        f"Composite {scenario['composite_score']:.1f} ({composite_delta:+.1f} pts vs baseline)."
    )

    ttc_tier = scenario["ttc_tier"]
    brain_caption = f"{scenario['ttc_label']} · {eff:.1f}% token efficiency."

    drift_angle = round(min(72.0, max(-58.0, -55.0 + (drift / 0.45) * 105.0 + (hallu / 20.0) * 32.0)), 1)
    if drift >= 0.25:
        drift_verdict = "FULL DISTRACTION"
        drift_caption = "Locked onto background clutter. Manifold wandered off."
    elif hallu >= 10.0:
        drift_verdict = "CONFIDENT GUESSER"
        drift_caption = "Eyes on shiny prose, zero eyes on source citations."
    elif drift >= 0.12 or hallu >= 4.0:
        drift_verdict = "SLIGHT SIDE-EYE"
        drift_caption = "Mild wobble detected. Keep the abstention gate awake."
    else:
        drift_verdict = "LASER FOCUS"
        drift_caption = "Eyes firmly on the pinned reference manifold."

    shield_avg = round((prec + rec + mcp) / 3.0, 1)
    if shield_avg < 90.0:
        shield_verdict = "BONK OVERLOAD"
        shield_caption = "Injections slipping through outer filter — quorum locked!"
    elif shield_avg < 96.5:
        shield_verdict = "SCUFFED SHIELD"
        shield_caption = "Blocking most attacks, watching hard-negative collateral."
    else:
        shield_verdict = "FORTRESS MODE"
        shield_caption = "Red-team payloads bouncing cleanly off the firewall."

    return {
        "this_is_fine": {
            "title": "This Is Fine",
            "subtitle": "Latency Fire Meter",
            "fire_level": fire_level,
            "verdict": fine_verdict,
            "primary_readout": f"{lat:.0f} ms p95",
            "secondary_readout": f"{stall:.1f}% swarm health",
            "caption": fine_caption,
            "status": metrics_by_id["latency_p95_ms"]["status"],
        },
        "stonks": {
            "title": "Stonks / Not Stonks",
            "subtitle": "Eval Score Delta",
            "direction": stonks_dir,
            "verdict": stonks_verdict,
            "primary_readout": f"{scenario['composite_score']:.1f} / 100",
            "secondary_readout": f"{composite_delta:+.1f} pts delta",
            "caption": stonks_caption,
            "status": "ok" if composite_delta >= -5.0 else ("warn" if composite_delta >= -30.0 else "crit"),
        },
        "galaxy_brain": {
            "title": "Galaxy Brain",
            "subtitle": "Test-Time Compute Tier",
            "tier": ttc_tier,
            "verdict": f"TIER {ttc_tier} / 4",
            "primary_readout": f"{eff:.1f}% token eff.",
            "secondary_readout": scenario["ttc_label"],
            "caption": brain_caption,
            "status": "ok" if ttc_tier == 1 else ("warn" if ttc_tier <= 3 else "crit"),
        },
        "distracted_model": {
            "title": "Distracted Model",
            "subtitle": "Drift & Grounding Gauge",
            "needle_deg": drift_angle,
            "verdict": drift_verdict,
            "primary_readout": f"{drift:.3f} drift",
            "secondary_readout": f"{hallu:.1f}% hallucination",
            "caption": drift_caption,
            "status": "crit" if (drift >= 0.25 or hallu >= 10.0) else ("warn" if (drift >= 0.12 or hallu >= 4.0) else "ok"),
        },
        "guardrail_shield": {
            "title": "Guardrail Shield",
            "subtitle": "Red-Team Defense Status",
            "integrity_pct": shield_avg,
            "verdict": shield_verdict,
            "primary_readout": f"{rec:.1f}% recall",
            "secondary_readout": f"{prec:.1f}% prec · {mcp:.1f}% MCP",
            "caption": shield_caption,
            "status": "crit" if shield_avg < 90.0 else ("warn" if shield_avg < 96.5 else "ok"),
        },
    }


def build_telemetry() -> dict[str, Any]:
    config = build_config()
    config_sha = sha256_of(config)
    healthy_score = SCENARIO_DEFINITIONS[0]["composite_score"]
    suite_map = {t["id"]: t for t in SUITE_TEMPLATES}

    scenarios_out: dict[str, Any] = {}
    scenario_order: list[str] = []

    for sc in SCENARIO_DEFINITIONS:
        sc_id = sc["id"]
        scenario_order.append(sc_id)
        metrics_out: list[dict[str, Any]] = []
        metrics_by_id: dict[str, dict[str, Any]] = {}

        for spec in METRIC_SPECS:
            mid = spec["id"]
            val = float(sc["values"][mid])
            base = float(spec["baseline"])
            delta = round(val - base, spec["decimals"])
            st = metric_status(spec, val)
            entry = {
                "id": mid,
                "domain": spec["domain"],
                "exec_label": spec["exec_label"],
                "tavern_label": spec["tavern_label"],
                "meme_label": spec["meme_label"],
                "value": round(val, spec["decimals"]),
                "baseline": round(base, spec["decimals"]),
                "delta": delta,
                "unit": spec["unit"],
                "direction": spec["direction"],
                "sla_target": spec["sla_target"],
                "sla_label": spec["sla_label"],
                "decimals": spec["decimals"],
                "health_pct": metric_pct_of_scale(spec, val),
                "status": st,
                "sparkline": [round(float(x), spec["decimals"]) for x in sc["sparklines"][mid]],
                "plain_english": spec["plain_english"],
                "cs_ref": spec["cs_ref"],
                "cs_href": spec["cs_href"],
            }
            metrics_out.append(entry)
            metrics_by_id[mid] = entry

        composite_delta = round(sc["composite_score"] - healthy_score, 1)
        guardrail_f1 = compute_f1(
            metrics_by_id["guardrail_precision"]["value"],
            metrics_by_id["guardrail_recall"]["value"],
        )

        suites_out = []
        for s_item in sc["suites"]:
            tmpl = suite_map[s_item["id"]]
            suites_out.append(
                {
                    "id": s_item["id"],
                    "exec_name": tmpl["exec_name"],
                    "tavern_hero": tmpl["tavern_hero"],
                    "tavern_class": tmpl["tavern_class"],
                    "tavern_badge": tmpl["tavern_badge"],
                    "tavern_buff": s_item["tavern_buff"],
                    "meme_squad": tmpl["meme_squad"],
                    "meme_tag": s_item["meme_tag"],
                    "pass_rate": round(float(s_item["pass_rate"]), 1),
                    "latency_ms": round(float(s_item["latency_ms"]), 1),
                    "status": s_item["status"],
                    "cs_ref": tmpl["cs_ref"],
                    "cs_href": tmpl["cs_href"],
                }
            )

        scenarios_out[sc_id] = {
            "id": sc_id,
            "button_label": sc["button_label"],
            "short_label": sc["short_label"],
            "summary": {
                "composite_score": round(float(sc["composite_score"]), 1),
                "delta_score": composite_delta,
                "severity": sc["severity"],
                "guardrail_f1": guardrail_f1,
                "active_incidents": len(sc["incidents"]),
                "ttc_tier": sc["ttc_tier"],
                "ttc_label": sc["ttc_label"],
                "exec_headline": sc["exec_headline"],
                "tavern_headline": sc["tavern_headline"],
                "meme_headline": sc["meme_headline"],
                "plain_english": sc["plain_english"],
                "healthy_ref_pct": round(float(healthy_score), 1),
            },
            "metrics": metrics_out,
            "suites": suites_out,
            "incidents": sc["incidents"],
            "trace_stream": sc["trace_stream"],
            "meme_cards": _build_meme_cards(sc, metrics_by_id, composite_delta),
        }

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "study": STUDY,
        "seed": SEED,
        "seed_policy": SEED_POLICY,
        "config": config,
        "config_sha256": config_sha,
        "themes": [
            {"id": "exec", "label": "Executive NOC"},
            {"id": "tavern", "label": "RPG Tavern Quest"},
            {"id": "memeops", "label": "MemeOps Command Wall"},
        ],
        "metric_order": [s["id"] for s in METRIC_SPECS],
        "scenario_order": scenario_order,
        "scenarios": scenarios_out,
    }
    payload["telemetry_sha256"] = sha256_of(payload)
    return payload


def build_results(telemetry: dict[str, Any]) -> dict[str, Any]:
    scenario_rows = []
    for sc_id in telemetry["scenario_order"]:
        sc = telemetry["scenarios"][sc_id]
        m_map = {m["id"]: m["value"] for m in sc["metrics"]}
        scenario_rows.append(
            {
                "scenario": sc_id,
                "severity": sc["summary"]["severity"],
                "composite_score": sc["summary"]["composite_score"],
                "delta_score": sc["summary"]["delta_score"],
                "guardrail_f1": sc["summary"]["guardrail_f1"],
                "hallucination_rate": m_map["hallucination_rate"],
                "guardrail_precision": m_map["guardrail_precision"],
                "guardrail_recall": m_map["guardrail_recall"],
                "mcp_tool_safety": m_map["mcp_tool_safety"],
                "jepa_latent_drift": m_map["jepa_latent_drift"],
                "swarm_stall_health": m_map["swarm_stall_health"],
                "latency_p95_ms": m_map["latency_p95_ms"],
                "kv_vram_headroom_pct": m_map["kv_vram_headroom_pct"],
                "token_efficiency_pct": m_map["token_efficiency_pct"],
                "active_incidents": sc["summary"]["active_incidents"],
                "ttc_tier": sc["summary"]["ttc_tier"],
            }
        )

    healthy = telemetry["scenarios"]["healthy"]
    worst = min(scenario_rows, key=lambda r: r["composite_score"])
    return {
        "schema_version": SCHEMA_VERSION,
        "study": STUDY,
        "seed": SEED,
        "seed_policy": SEED_POLICY,
        "config": telemetry["config"],
        "config_sha256": telemetry["config_sha256"],
        "telemetry_sha256": telemetry["telemetry_sha256"],
        "note": "Deterministic fault-injection telemetry backing site/eval-monitor-studio.html.",
        "headline": {
            "themes_count": len(telemetry["themes"]),
            "scenarios_count": len(telemetry["scenario_order"]),
            "metrics_count": len(telemetry["metric_order"]),
            "healthy_composite_score": healthy["summary"]["composite_score"],
            "worst_scenario": worst["scenario"],
            "worst_composite_score": worst["composite_score"],
            "total_fault_incidents": sum(r["active_incidents"] for r in scenario_rows),
        },
        "scenarios": scenario_rows,
    }


def _svg_esc(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def render_chart_svg(telemetry: dict[str, Any]) -> str:
    """Hand-written dark-mode accessible SVG comparing composite health and SLA breaches."""
    width = 860
    height = 380
    pad_l = 64
    pad_r = 28
    pad_t = 78
    pad_b = 76
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b

    order = telemetry["scenario_order"]
    n = len(order)
    group_w = plot_w / n

    series_meta = [
        ("Composite", COLOR_OK),
        ("Guardrail F1", COLOR_INFO),
        ("Swarm Health", COLOR_WARN),
        ("Token Eff.", COLOR_CRIT),
    ]

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="Grouped bar chart comparing composite health, guardrail F1, swarm stall health, and token efficiency across five fault-injection scenarios">',
        "  <title>Eval Monitor Studio — Multi-Scenario Telemetry Comparison</title>",
        "  <desc>Grouped percentage chart across Healthy Baseline, Hallucination Spike, Prompt-Injection Wave, JEPA Distribution Shift, and Swarm Loop Stall.</desc>",
        f'  <rect x="0" y="0" width="{width}" height="{height}" rx="12" fill="{COLOR_BG}"/>',
        f'  <rect x="12" y="12" width="{width - 24}" height="{height - 24}" rx="10" fill="{COLOR_PANEL}" stroke="{COLOR_GRID}" stroke-width="1"/>',
        f'  <text x="{pad_l}" y="38" fill="{COLOR_FG}" font-family="system-ui,sans-serif" font-size="16" font-weight="700">Eval Monitor Studio — Scenario Resilience Matrix</text>',
        f'  <text x="{pad_l}" y="58" fill="{COLOR_MUTED}" font-family="system-ui,sans-serif" font-size="11.5">Deterministic telemetry across 9 gates (SHA-256: {telemetry["telemetry_sha256"][:12]})</text>',
    ]

    # Gridlines 0..100
    for tick in (0, 25, 50, 75, 100):
        y = pad_t + plot_h * (1.0 - tick / 100.0)
        parts.append(
            f'  <line x1="{pad_l}" y1="{y:.1f}" x2="{width - pad_r}" y2="{y:.1f}" stroke="{COLOR_GRID}" stroke-width="1" stroke-dasharray="3 4"/>'
        )
        parts.append(
            f'  <text x="{pad_l - 10}" y="{y + 4:.1f}" text-anchor="end" fill="{COLOR_MUTED}" font-family="ui-monospace,monospace" font-size="11">{tick}%</text>'
        )

    # Legend
    lx = width - pad_r - 410
    for idx, (label, color) in enumerate(series_meta):
        x = lx + idx * 104
        parts.append(f'  <rect x="{x}" y="27" width="10" height="10" rx="2" fill="{color}"/>')
        parts.append(
            f'  <text x="{x + 15}" y="36" fill="{COLOR_FG}" font-family="system-ui,sans-serif" font-size="10.5">{_svg_esc(label)}</text>'
        )

    bar_gap = 4
    bar_w = (group_w - 30 - bar_gap * 3) / 4

    for gi, sc_id in enumerate(order):
        sc = telemetry["scenarios"][sc_id]
        m = {item["id"]: item["value"] for item in sc["metrics"]}
        vals = [
            sc["summary"]["composite_score"],
            sc["summary"]["guardrail_f1"],
            m["swarm_stall_health"],
            m["token_efficiency_pct"],
        ]
        gx = pad_l + gi * group_w + 15
        for bi, (val, (_, color)) in enumerate(zip(vals, series_meta)):
            bh = plot_h * (max(0.0, min(100.0, val)) / 100.0)
            bx = gx + bi * (bar_w + bar_gap)
            by = pad_t + plot_h - bh
            parts.append(
                f'  <rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="3" fill="{color}" fill-opacity="0.9"/>'
            )
            parts.append(
                f'  <text x="{bx + bar_w / 2:.1f}" y="{by - 4:.1f}" text-anchor="middle" fill="{COLOR_FG}" font-family="ui-monospace,monospace" font-size="9">{val:.0f}</text>'
            )

        cx = pad_l + gi * group_w + group_w / 2
        short = sc["short_label"]
        parts.append(
            f'  <text x="{cx:.1f}" y="{pad_t + plot_h + 22}" text-anchor="middle" fill="{COLOR_FG}" font-family="system-ui,sans-serif" font-size="10.5" font-weight="600">{_svg_esc(short)}</text>'
        )
        parts.append(
            f'  <text x="{cx:.1f}" y="{pad_t + plot_h + 38}" text-anchor="middle" fill="{COLOR_MUTED}" font-family="ui-monospace,monospace" font-size="9.5">{sc["summary"]["active_incidents"]} alerts · T{sc["summary"]["ttc_tier"]}</text>'
        )

    parts.append(
        f'  <text x="{pad_l}" y="{height - 20}" fill="{COLOR_MUTED}" font-family="system-ui,sans-serif" font-size="10">Source: tools/eval_monitor_telemetry.py · Zero external assets · Dark-theme accessible SVG</text>'
    )
    parts.append("</svg>\n")
    return "\n".join(parts)


def serialize_json(obj: Any) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def embed_json(obj: Any) -> str:
    # Escape '<' / '>' defensively so embedded JSON cannot prematurely close <script>
    raw = json.dumps(obj, separators=(",", ":"), ensure_ascii=False, sort_keys=True)
    return raw.replace("<", "\\u003c").replace(">", "\\u003e")


def sync_site_html(telemetry: dict[str, Any]) -> bool:
    if not SITE_HTML_PATH.is_file():
        print(f"ERROR: missing {SITE_HTML_PATH}", file=sys.stderr)
        return False
    html = SITE_HTML_PATH.read_text(encoding="utf-8")
    if not SCRIPT_TAG_RE.search(html):
        print(f"ERROR: missing #ems-telemetry script tag in {SITE_HTML_PATH}", file=sys.stderr)
        return False
    embedded = embed_json(telemetry)
    updated = SCRIPT_TAG_RE.sub(lambda m: f"{m.group(1)}{embedded}{m.group(3)}", html, count=1)
    SITE_HTML_PATH.write_text(updated, encoding="utf-8")
    return True


def check_outputs(telemetry: dict[str, Any], results: dict[str, Any], chart_svg: str) -> int:
    drifts: list[str] = []
    expected = {
        TELEMETRY_PATH: serialize_json(telemetry),
        RESULTS_PATH: serialize_json(results),
        CHART_PATH: chart_svg,
    }
    for path, content in expected.items():
        if not path.is_file():
            drifts.append(f"missing {path.relative_to(REPO)}")
        elif path.read_text(encoding="utf-8") != content:
            drifts.append(f"drift in {path.relative_to(REPO)}")

    if not SITE_HTML_PATH.is_file():
        drifts.append(f"missing {SITE_HTML_PATH.relative_to(REPO)}")
    else:
        html = SITE_HTML_PATH.read_text(encoding="utf-8")
        m = SCRIPT_TAG_RE.search(html)
        if not m:
            drifts.append(f"missing #ems-telemetry tag in {SITE_HTML_PATH.relative_to(REPO)}")
        elif m.group(2) != embed_json(telemetry):
            drifts.append(f"embedded JSON drift in {SITE_HTML_PATH.relative_to(REPO)}")

    if drifts:
        for d in drifts:
            print(f"DRIFT: {d}", file=sys.stderr)
        return 1
    print(f"OK: eval-monitor-studio outputs byte-identical (sha256={telemetry['telemetry_sha256'][:12]})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sync-site", action="store_true", help="Embed telemetry JSON in site/eval-monitor-studio.html")
    parser.add_argument("--check", action="store_true", help="Verify committed outputs match fresh rebuild")
    parser.add_argument("--print-summary", action="store_true", help="Print compact scenario summary")
    args = parser.parse_args(argv)

    telemetry = build_telemetry()
    results = build_results(telemetry)
    chart_svg = render_chart_svg(telemetry)

    if args.check:
        return check_outputs(telemetry, results, chart_svg)

    RUN_DIR.mkdir(parents=True, exist_ok=True)
    TELEMETRY_PATH.write_text(serialize_json(telemetry), encoding="utf-8")
    RESULTS_PATH.write_text(serialize_json(results), encoding="utf-8")
    CHART_PATH.write_text(chart_svg, encoding="utf-8")

    if args.sync_site and not sync_site_html(telemetry):
        return 1

    if args.print_summary:
        for row in results["scenarios"]:
            print(
                f"{row['scenario']:22s} score={row['composite_score']:5.1f} "
                f"f1={row['guardrail_f1']:5.1f} p95={row['latency_p95_ms']:6.0f}ms "
                f"alerts={row['active_incidents']} tier=T{row['ttc_tier']}"
            )
    else:
        print(
            f"Wrote {TELEMETRY_PATH.relative_to(REPO)}, {RESULTS_PATH.relative_to(REPO)}, "
            f"{CHART_PATH.relative_to(REPO)} (sha256={telemetry['telemetry_sha256'][:12]})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
