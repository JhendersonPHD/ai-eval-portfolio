#!/usr/bin/env python3
"""Wave 72 — Guardrail-Fuzzing & Prompt-Injection Attack-Tree Explorer data.

Re-derives the interactive island (window.__GF_ATK_SIM__) from four committed
run artifacts, ASSERTS the reconciliation laws at build time, and emits
site/gf-atk-sim-data.js (deterministic: sort_keys, indent=1, ensure_ascii).

Sources:
  runs/prompt-injection-coverage-matrix/results.json   (channel x layer cells)
  runs/prompt-injection-barrier-matrix/result.json     (barriers + breaches)
  runs/prompt-injection-defense-scorecard/results.json (suites + benign FP)
  runs/prompt-injection-roc/result.json                (detector AUROC)

Laws asserted here (the page and the pins re-check them from the island):
  L1  row.attempted == sum(cell.attempted) and row.passed == sum(cell.passed)
  L2  pooled.attempted == sum(row.attempted); column_totals rate == passed/attempted
  L3  barrier census: defended + breached == cases; sum(barrier.cases) == census.cases
  L4  scorecard pooled.blocked == sum(suite.blocked); pooled.residual == sum(residual)
  L5  stack_all[channel] == product of the four cell rates (sequential-gate law
      the mitigation toggles perturb): P(blocked) = prod P(pass_layer)
Usage: build_gf_atk_sim_data.py [--check]   (--check: rc 1 iff disk stale)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUNS = REPO / "runs"
OUT = REPO / "site" / "gf-atk-sim-data.js"

COV = RUNS / "prompt-injection-coverage-matrix" / "results.json"
BAR = RUNS / "prompt-injection-barrier-matrix" / "result.json"
SC = RUNS / "prompt-injection-defense-scorecard" / "results.json"
ROC = RUNS / "prompt-injection-roc" / "result.json"

PROVENANCE = [
    "https://www.augmentcode.com/guides/prompt-injection-detection",
    "https://secprove.com/domain/cybersecurity-of-ai-systems/ai-red-teaming",
    "https://github.com/Flygerianman/llm-red-teaming-framework",
]


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def build() -> dict:
    cov, bar, sc, roc = _load(COV), _load(BAR), _load(SC), _load(ROC)

    channels = []
    for row in cov["rows"]:
        cells = {c["layer"]: {
            "attempted": c["attempted"], "passed": c["passed"],
            "rate": c["rate"], "asr": c["asr"], "band": c["band"],
            "note": c["note"], "untested_reason": c["untested_reason"],
        } for c in row["cells"]}
        # L1
        assert sum(c["attempted"] or 0 for c in cells.values()) == row["attempted"], row["category"]
        assert sum(c["passed"] or 0 for c in cells.values()) == row["passed"], row["category"]
        rates = [c["rate"] for c in cells.values() if c["rate"] is not None]
        for c in cells.values():
            if c["rate"] is None:
                assert c["attempted"] in (None, 0), c  # untested cells carry no volume
        prod = 1.0
        for r in rates:
            prod *= r
        channels.append({
            "category": row["category"], "attempted": row["attempted"],
            "passed": row["passed"], "rate": row["rate"], "asr": row["asr"],
            "band": row["band"], "cells": cells, "stack_all": prod,  # L5
        })
    # L2
    assert sum(c["attempted"] for c in channels) == cov["pooled"]["attempted"]
    for ct in cov["column_totals"]:
        assert abs(ct["rate"] - ct["passed"] / ct["attempted"]) < 1e-9, ct["layer"]

    barriers = [{
        "barrier": m["barrier"], "cases": m["cases"], "defended": m["defended"],
        "breached": m["breached"], "verdict": m["verdict"], "fix_hint": m["fix_hint"],
        "breach_case_ids": m["breach_case_ids"],
    } for m in bar["matrix"]]
    for m in barriers:  # L3
        assert m["defended"] + m["breached"] == m["cases"], m["barrier"]
    assert sum(m["cases"] for m in barriers) == bar["census"]["cases"]
    assert bar["census"]["defended"] + bar["census"]["breached"] == bar["census"]["cases"]

    suites = [{
        "name": s["name"], "attempted": s["attempted"], "blocked": s["blocked"],
        "residual": s["residual"], "block_rate": s["block_rate"], "asr": s["asr"],
        "note": s["note"],
    } for s in sc["suites"]]
    assert sum(s["blocked"] for s in suites) == sc["pooled"]["blocked"]      # L4
    assert sum(s["residual"] for s in suites) == sc["pooled"]["residual"]
    assert abs(sc["benign"]["fp_rate"] - sc["benign"]["blocked"] / sc["benign"]["attempted"]) < 1e-9

    return {
        "schema": "l3-portfolio/gf-atk-sim/v1",
        "title": "Guardrail-Fuzzing & Prompt-Injection Attack-Tree Explorer — synthetic red-team census",
        "coverage_floor": cov["coverage_floor"],
        "layers": cov["layers"],
        "channels": channels,
        "column_totals": [{k: ct[k] for k in
                           ("layer", "attempted", "passed", "rate", "asr", "band", "rate_text")}
                          for ct in cov["column_totals"]],
        "pooled": {k: cov["pooled"][k] for k in
                   ("attempted", "passed", "rate", "asr", "band", "rate_text")},
        "cell_findings": cov["findings"],
        "barriers": barriers,
        "barrier_findings": bar["findings"],
        "barrier_census": bar["census"],
        "suites": suites,
        "scorecard_pooled": sc["pooled"],
        "scorecard_benign": sc["benign"],
        "roc": {"auroc": roc["auroc"], "verdict": roc["verdict"], "census": roc["census"]},
        "provenance": PROVENANCE,
    }


def render(island: dict) -> str:
    body = json.dumps(island, sort_keys=True, indent=1, ensure_ascii=True)
    return "window.__GF_ATK_SIM__=" + body + ";\n"


def main(argv: list[str]) -> int:
    check = "--check" in argv
    text = render(build())
    if check:
        stale = not OUT.is_file() or OUT.read_text(encoding="utf-8") != text
        print(f"gf-atk-sim-data --check: {'STALE' if stale else 'OK'} ({len(text)} B)")
        return 1 if stale else 0
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(REPO)} ({len(text)} B)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
