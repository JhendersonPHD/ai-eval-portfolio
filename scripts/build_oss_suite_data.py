#!/usr/bin/env python3
"""Wave 76 (mm2, 2026-12-23) — build the 8-Tool OSS Evaluation Suite launcher island.

Data source (truth, never hand-typed):
``l3-portfolio/oss-tools/SUITE-VERIFICATION-MATRIX.md`` (wave 582, measured
2026-12-23). Parses the per-package verification table (version, verdict,
pytest passed / failed) and merges the navigational metadata (category,
one-line description, interactive explorer island links) that lives in
``TOOL_META`` below.

Emits ``site/oss-suite-data.js`` (``window.__OSS_SUITE__``, sort_keys,
indent=1, ensure_ascii). ``--check`` re-emits and compares bytes.

Laws asserted in ``build()``:
  L1  every package in the matrix table is present, 8 total.
  L2  totals: passed == 520, failed == 0, 8/8 rc 0 (judge-drift-check 63->91 rebase, W383).
  L3  all 8 packages launch_ready, blocked_hygiene == 0 (et6-r1319z
      promoted h3-video-eval; matrix audit verdicts are the truth).
  L4  every tool has metadata: category, desc, >=1 explorer href.
  L5  explorer hrefs that carry ``#fragment`` point at ids that exist on
      the target page (verified in the pin test, not here).
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MATRIX = REPO.parent / "oss-tools" / "SUITE-VERIFICATION-MATRIX.md"
OUT = REPO / "site" / "oss-suite-data.js"

SCHEMA = "mm2.oss_suite_launcher/1"

# Dispatch order (the grid renders in this order).
ORDER = [
    "mcp-firewall-scan",
    "agent-zombie-trace",
    "cua-ruler-bench",
    "h3-video-eval",
    "judge-drift-check",
    "kv-slo-bench",
    "jepa-occlusion-probe",
    "rag-injection-fuzz",
]

# Navigational metadata per package. Category labels match the #oss-compare
# vocabulary on index.html where the two overlap.
TOOL_META = {
    "mcp-firewall-scan": {
        "cat": "security",
        "cat_label": "Security",
        "desc": "Scans an MCP server's tools/list schemas for hidden prompt injection, tool shadowing and rug-pull drift.",
        "explorers": [
            {"label": "Firewall simulator", "href": "meta-mcp-tool-discovery-firewall.html#gw-sim"},
            {"label": "Interactive rule-family walkthrough", "href": "mcp-firewall-scan-walkthrough.html"},
        ],
    },
    "agent-zombie-trace": {
        "cat": "tracing",
        "cat_label": "Tracing",
        "desc": "Reads OTel GenAI spans and flags silent-zombie loops that burn tokens without producing output.",
        "explorers": [
            {"label": "Span-waterfall demo", "href": "agent-zombie-trace-waterfall-demo.html"},
            {"label": "Stall-detector explorer", "href": "otel-genai-trace-silent-zombie.html#ot-sim"},
        ],
    },
    "cua-ruler-bench": {
        "cat": "grounding",
        "cat_label": "Grounding",
        "desc": "Scores computer-use grounding: coordinate-ruler + Set-of-Marks pixel clicks, hit-margin statistics and a post-click ROI gate.",
        "explorers": [
            {"label": "Grounding gate study", "href": "coordinate-ruler-perceptual-gate.html"},
        ],
    },
    "h3-video-eval": {
        "cat": "video",
        "cat_label": "Video",
        "desc": "WAV energy-envelope vs mouth-region motion-lag detector for avatar speech clips with an annotated filmstrip.",
        "explorers": [
            {"label": "Frame-glitch & lip-sync explorer", "href": "#g-hglt"},
            {"label": "H3 clip showcase + 12s hook player", "href": "h3-clip-showcase.html"},
        ],
    },
    "judge-drift-check": {
        "cat": "judge",
        "cat_label": "Judge",
        "desc": "Swaps judge prompt variants and measures decision flips plus verbosity drift on a fixed pair corpus.",
        "explorers": [
            {"label": "Judge-bias explorer", "href": "eval-drift-judge-bias-explorer.html"},
            {"label": "Interactive drift walkthrough", "href": "judge-drift-check-walkthrough.html"},
        ],
    },
    "kv-slo-bench": {
        "cat": "performance",
        "cat_label": "Performance",
        "desc": "Benchmarks TTFT, TPOT, KV-cache pressure, prefix-hit degradation and SLO violations on any OpenAI-shaped endpoint.",
        "explorers": [
            {"label": "KV-SLO cliff explorer", "href": "live-3toad-moe-kv-slo.html#ksl-root"},
        ],
    },
    "jepa-occlusion-probe": {
        "cat": "world-model",
        "cat_label": "World model",
        "desc": "Occlusion-cosine drift plus RankMe effective-rank collapse probe for JEPA-style representation encoders.",
        "explorers": [
            {"label": "Occlusion & latent-collapse explorer", "href": "#g-joc"},
            {"label": "Interactive occlusion walkthrough", "href": "jepa-occlusion-probe-walkthrough.html"},
        ],
    },
    "rag-injection-fuzz": {
        "cat": "security",
        "cat_label": "Security",
        "desc": "Fuzzes benign vs poisoned RAG chunks across four detector-sensitivity stages; recall vs benign-FPR Pareto.",
        "explorers": [
            {"label": "RAG attack matrix", "href": "rag-attack-matrix.html#mx-grid"},
            {"label": "Attack-tree explorer", "href": "adversarial-guardrail-rag-eval.html#gfa-explorer"},
        ],
    },
}


def parse_matrix(text: str) -> dict:
    """Extract the per-package verification table from the matrix markdown."""
    wave = None
    measured = None
    m = re.search(r"Wave\s+(\d+)", text)
    if m:
        wave = int(m.group(1))
    m = re.search(r"(\d{4}-\d{2}-\d{2})", text)
    if m:
        measured = m.group(1)

    rows: dict = {}
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 6:
            continue
        name = cells[0]
        if name not in TOOL_META:
            continue
        version = cells[1]
        verdict = cells[2].lstrip("✓ ").strip().lower().replace(" ", "_")
        m_pass = re.search(r"\d+", cells[3])
        m_fail = re.search(r"\d+", cells[4])
        rc_digits = re.search(r"-?\d+", cells[5] or "0")
        rows[name] = {
            "version": version,
            "verdict": verdict,
            "passed": int(m_pass.group()) if m_pass else None,
            "failed": int(m_fail.group()) if m_fail else None,
            "rc": int(rc_digits.group()) if rc_digits else None,
        }
    return {"wave": wave, "measured": measured, "rows": rows}


def build() -> dict:
    parsed = parse_matrix(MATRIX.read_text(encoding="utf-8"))
    rows = parsed["rows"]
    assert set(rows) == set(ORDER), (sorted(rows), sorted(ORDER))

    tools = []
    for name in ORDER:
        r = rows[name]
        meta = TOOL_META[name]
        assert meta["explorers"], name
        tools.append({
            "id": name,
            "version": r["version"],
            "verdict": r["verdict"],
            "passed": r["passed"],
            "failed": r["failed"],
            "cat": meta["cat"],
            "cat_label": meta["cat_label"],
            "desc": meta["desc"],
            "explorers": meta["explorers"],
        })

    total_passed = sum(t["passed"] for t in tools)
    total_failed = sum(t["failed"] for t in tools)
    launch_ready = sum(1 for t in tools if t["verdict"] == "launch_ready")
    blocked = sum(1 for t in tools if t["verdict"] == "blocked_hygiene")

    # L1–L4 matrix laws
    assert len(tools) == 8, len(tools)
    assert total_passed == 520, total_passed
    assert total_failed == 0, total_failed
    assert all(r["rc"] == 0 for r in rows.values())
    assert launch_ready == 8 and blocked == 0, (launch_ready, blocked)
    assert launch_ready + blocked == 8

    island = {
        "schema": SCHEMA,
        "measured": parsed["measured"],
        "wave": parsed["wave"],
        "source": "oss-tools/SUITE-VERIFICATION-MATRIX.md",
        "totals": {
            "packages": 8,
            "passed": total_passed,
            "failed": total_failed,
            "launch_ready": launch_ready,
            "blocked_hygiene": blocked,
        },
        "tools": tools,
    }
    return island


def emit(island: dict) -> str:
    body = json.dumps(island, sort_keys=True, indent=1, ensure_ascii=True)
    return "window.__OSS_SUITE__=" + body + ";\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text = emit(build())
    if a.check:
        ok = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("oss-suite-data --check: %s (%d B)" % ("OK" if ok else "DRIFT", len(text)))
        return 0 if ok else 1
    OUT.write_text(text, encoding="utf-8")
    print("wrote %s (%d B, %d tools)" % (OUT.name, len(text), len(build()["tools"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
