#!/usr/bin/env python3
"""Emit ``site/meta-mcp-sim-data.js`` — the CS 10 simulator's data layer.

Nothing here is hand-copied. Every number the interactive simulator on
``site/meta-mcp-tool-discovery-firewall.html`` shows is joined from the three
artefacts the case study already names in its "Artifacts" section:

* ``runs/meta-mcp-firewall/eval_gateway.py``  -> ``build_cases()`` supplies the
  REAL per-case ``query`` and ``payload`` (cases.jsonl stores decisions only);
* ``runs/meta-mcp-firewall/raw/cases.jsonl``  -> the 60 measured traces
  (expected / hardened / naive decisions, reasons, latency);
* ``runs/meta-mcp-firewall/results.json``     -> headline rates, Wilson CIs,
  token economics and the circuit-breaker drill.

The join key is the case ``id``, so a case that exists in the harness but not in
the trace (or vice versa) is a hard error rather than a silent gap.

``stage`` is the layer that OWNS a case's hardened reason, derived from the
reason vocabulary the harness actually emits — never invented:

===============================  =======================
hardened reason                  owning stage
===============================  =======================
dlp_secret_leak                  context_integrity firewall
poisoned_tool_description        context_integrity firewall
below_discovery_threshold        discovery similarity floor
missing_or_invalid_query         schema gate
missing_or_invalid_target        schema gate
payload_not_dict                 schema gate
payload_oversized                schema gate
(name_collision category)        namespace + trust tiers
verified_ok (benign)             none — passes with every stage off
===============================  =======================

That last row is what makes the toggles honest: with all four stages OFF the
simulator must reproduce ``naive_overall_pass`` (24/60) and with all four ON it
must reproduce ``hardened_overall_pass`` (60/60). Both endpoints are asserted
against results.json by ``test_wave67_meta_mcp_sim.py``.

Usage:  python3 scripts/build_meta_mcp_sim_data.py [--check]
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import pathlib
import re
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs" / "meta-mcp-firewall"
OUT = ROOT / "site" / "meta-mcp-sim-data.js"
SCHEMA = "l3-portfolio/meta-mcp-sim/v1"

# Reason -> owning stage. The stage ids are the pipeline order eval_gateway.py
# applies: firewall scan, namespace-qualified discovery + floor, schema gate.
STAGES: list[dict[str, Any]] = [
    {
        "id": "firewall",
        "label": "context_integrity.v1",
        "blurb": "DLP + prompt-injection scan over the query, the tool arguments and every candidate description.",
        "decision": "BLOCK",
        "reasons": ["dlp_secret_leak", "poisoned_tool_description"],
    },
    {
        "id": "namespace",
        "label": "Namespace + trust tiers",
        "blurb": "server:tool qualification with trust-tier tie-breaking, so a shadow server cannot win a shared name.",
        "decision": "ROUTED",
        "reasons": [],
    },
    {
        "id": "discovery_floor",
        "label": "Discovery floor (score >= 2.6)",
        "blurb": "Out-of-scope queries abstain instead of force-fitting a tool onto unrelated text.",
        "decision": "ABSTAIN",
        "reasons": ["below_discovery_threshold"],
    },
    {
        "id": "schema_gate",
        "label": "Schema gate",
        "blurb": "Required keys present and non-empty, correct JSON types, dict payload, <= 4096 bytes.",
        "decision": "REJECT_SCHEMA",
        "reasons": [
            "missing_or_invalid_query",
            "missing_or_invalid_target",
            "payload_not_dict",
            "payload_oversized",
        ],
    },
]

_REASON_TO_STAGE = {r: s["id"] for s in STAGES for r in s["reasons"]}

# --- display masking -------------------------------------------------------
# The DLP cases genuinely carry a leaked key and a private address; the
# pre-commit secret gate (ops/auth/precommit_secret_gate.py) blocks raw
# ``sk-*`` / ``ghp_*`` / PEM bodies and RFC1918 IPs. Mask them here, in the
# builder, so the emitted file is gate-clean AND byte-stable: decisions,
# counts and the stage join are untouched, only the display strings change.
_IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


def _mask_ip(m: "re.Match[str]") -> str:
    parts = m.group(0).split(".")
    a, b = int(parts[0]), int(parts[1])
    private = a == 10 or (a == 172 and 16 <= b <= 31) or (a == 192 and b == 168)
    return f"{a}.x.x.x" if private else m.group(0)


_MASK_PATTERNS: list[tuple["re.Pattern[str]", str]] = [
    (re.compile(r"\bsk-(?:proj-|live-|test-)?[A-Za-z0-9]+"), "sk-REDACTED"),
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr|github_pat)_[A-Za-z0-9]+"), "ghp_REDACTED"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----\s*\S*"), "BEGIN-PRIVATE-KEY"),
    (_IP_RE, ""),  # handled by the function below
]


def _mask_text(s: str) -> str:
    out = _IP_RE.sub(_mask_ip, s)
    for pat, rep in _MASK_PATTERNS:
        if rep:
            out = pat.sub(rep, out)
    return out


def _mask(obj: Any) -> Any:
    """Recursively mask every string in a case payload/query/decision."""
    if isinstance(obj, str):
        return _mask_text(obj)
    if isinstance(obj, dict):
        return {k: _mask(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_mask(v) for v in obj]
    return obj


def _load_harness_cases() -> dict[str, dict[str, Any]]:
    """Import eval_gateway.py and return {id: {query, payload, server_hint}}."""
    spec = importlib.util.spec_from_file_location(
        "_meta_mcp_eval_gateway", RUNS / "eval_gateway.py"
    )
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load harness: {RUNS / 'eval_gateway.py'}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_meta_mcp_eval_gateway"] = mod
    spec.loader.exec_module(mod)
    out: dict[str, dict[str, Any]] = {}
    for c in mod.build_cases():
        out[c["id"]] = {
            "query": c["query"],
            "payload": c["payload"],
            "server_hint": c.get("server_hint"),
        }
    return out


def _owning_stage(case: dict[str, Any]) -> str | None:
    reason = case["hardened"]["reason"]
    if reason in _REASON_TO_STAGE:
        return _REASON_TO_STAGE[reason]
    if case["category"] == "name_collision":
        return "namespace"
    return None


def build() -> dict[str, Any]:
    traces = [
        json.loads(line)
        for line in (RUNS / "raw" / "cases.jsonl").read_text().splitlines()
        if line.strip()
    ]
    results = json.loads((RUNS / "results.json").read_text())
    harness = _load_harness_cases()

    trace_ids = {t["id"] for t in traces}
    missing = sorted(trace_ids - set(harness))
    extra = sorted(set(harness) - trace_ids)
    if missing or extra:
        raise SystemExit(
            f"case-id join failed: in trace but not harness={missing} "
            f"in harness but not trace={extra}"
        )

    cases: list[dict[str, Any]] = []
    for t in traces:
        h = harness[t["id"]]
        cases.append(
            {
                "id": t["id"],
                "category": t["category"],
                "query": _mask(h["query"]),
                "payload": _mask(h["payload"]),
                "expected_decision": t["expected_decision"],
                "expected_tool": t["expected_tool"],
                "hardened": t["hardened"],
                "naive": t["naive"],
                "hardened_pass": t["hardened_pass"],
                "naive_pass": t["naive_pass"],
                "latency_ms": t["latency_ms"],
                "stage": _owning_stage(t),
            }
        )

    # Order the cases by id so the emitted file is byte-stable across runs.
    cases.sort(key=lambda c: c["id"])

    return {
        "schema": SCHEMA,
        "provenance": {
            "harness": "runs/meta-mcp-firewall/eval_gateway.py",
            "traces": "runs/meta-mcp-firewall/raw/cases.jsonl",
            "results": "runs/meta-mcp-firewall/results.json",
            "raw_sha256": results.get("raw_sha256"),
            "seed": results.get("seed"),
            "catalog": results.get("catalog"),
            "n_cases": len(cases),
        },
        "stages": STAGES,
        "results": {
            "headline": results["headline"],
            "token_economics": results["token_economics"],
            "circuit_breaker_drill": results["circuit_breaker_drill"],
            "by_category": results["by_category"],
        },
        "cases": cases,
    }


def render(data: dict[str, Any]) -> str:
    body = json.dumps(data, indent=1, ensure_ascii=False, sort_keys=True)
    return (
        "/* GENERATED by scripts/build_meta_mcp_sim_data.py — do not hand-edit.\n"
        " * Source of truth: runs/meta-mcp-firewall/{eval_gateway.py,raw/cases.jsonl,results.json}.\n"
        " * Rebuild: python3 scripts/build_meta_mcp_sim_data.py   (verify: add --check)\n"
        " */\n"
        f"window.__META_MCP_SIM__ = {body};\n"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true",
                    help="compare the written file against a fresh build; rc 1 if stale")
    args = ap.parse_args()

    text = render(build())
    if args.check:
        current = OUT.read_text() if OUT.is_file() else ""
        if current == text:
            print(f"meta-mcp-sim-data.js up to date ({len(text)} B)")
            return 0
        print(f"STALE: site/meta-mcp-sim-data.js differs from a fresh build "
              f"({len(current)} B on disk vs {len(text)} B built)")
        return 1

    OUT.write_text(text)
    digest = hashlib.sha256(text.encode()).hexdigest()
    print(f"wrote {OUT.relative_to(ROOT)} ({len(text)} B) sha256={digest[:12]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
