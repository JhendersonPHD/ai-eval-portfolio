#!/usr/bin/env python3
"""Wave 81 — RAG citation-grounding precision/recall matrix widget.

Offline, stdlib-only, deterministic. A fixed synthetic RAG corpus (4 answers,
16 claims, a shared 6-passage pool — no RNG, no clock) is scored per claim
against its gold supporting passages and the citations the answer actually
emitted, then rendered into

  1. ``citation_grounding_matrix.svg`` — dark-mode accessible claim x passage
     matrix (role=img + aria-labelledby + <title>/<desc>; cells encoded by
     SHAPE + PATTERN, never colour alone; per-row status word),
  2. ``index.html`` — standalone offline page: inline CSS, inline SVG, the
     per-claim and per-answer data tables (the real text alternative), the
     disclosed laws. ZERO external resources, zero <script>, zero CDN,
  3. ``citation_grounding_summary.json`` — envelope
     ``l3-portfolio/citation-grounding-matrix/v1``.

Cell taxonomy (per claim x passage):
  supported    passage is gold AND cited
  unsupported  passage is cited but NOT gold (spurious citation)
  missing      passage is gold but NOT cited (recall gap)

Laws pinned by test_wave81_citation_grounding_matrix_pins.py:
  - emitted citations are de-duplicated per claim (order-preserving), so a
    passage cited twice counts ONCE in the precision denominator;
  - citation precision = supported / (supported + unsupported);
    citation recall = supported / (supported + missing);
  - a claim with NO gold passage can never be supported — every citation on
    it is unsupported (the fabricated-claim case);
  - a claim with NO emitted citation has undefined precision (None) and a
    recall of 0 when it has gold (the uncited-claim case);
  - F1 = 2PR/(P+R), None when either term is None or P + R == 0;
  - claim status: mixed (both gaps) > unsupported > missing > supported;
  - pooled (sum/sum over the corpus) and macro (mean of per-answer rates)
    are reported separately and are NOT equal on this census.
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUN_DIR = REPO / "runs" / "citation-grounding-matrix"
SCHEMA = "l3-portfolio/citation-grounding-matrix/v1"

# House dark-mode palette (tool_schema_eval / pareto / flakiness precedent).
BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
GOOD = "#34d399"

PASSAGES = ["P1", "P2", "P3", "P4", "P5", "P6"]

# Fixed synthetic corpus. `gold` = passages that actually support the claim;
# `cited` = citations the answer emitted for that claim (may repeat, may be
# spurious, may be empty).
SYNTHETIC_ANSWERS = [
    {
        "id": "A1",
        "title": "Retrieval depth",
        "claims": [
            {"id": "c1", "text": "Depth 4 maximised recall on the dev set.",
             "gold": ["P1"], "cited": ["P1"]},
            {"id": "c2", "text": "Depth 4 also cut p95 latency by 18%.",
             "gold": ["P1", "P2"], "cited": ["P1"]},
            {"id": "c3", "text": "The reranker was trained on MS MARCO.",
             "gold": ["P2"], "cited": ["P2", "P3"]},
            {"id": "c4", "text": "Chunk size was fixed at 512 tokens.",
             "gold": ["P3"], "cited": ["P3"]},
        ],
    },
    {
        "id": "A2",
        "title": "Rate limits & retries",
        "claims": [
            {"id": "c5", "text": "The gateway caps bursts at 60 requests.",
             "gold": ["P4"], "cited": ["P4"]},
            {"id": "c6", "text": "Retries use exponential backoff with jitter.",
             "gold": ["P4", "P5"], "cited": ["P4", "P5"]},
            {"id": "c7", "text": "Backoff starts at 250 ms.",
             "gold": ["P5"], "cited": ["P6"]},
            {"id": "c8", "text": "The vendor guarantees 99.99% availability.",
             "gold": [], "cited": ["P6"]},
        ],
    },
    {
        "id": "A3",
        "title": "Prompt cache",
        "claims": [
            {"id": "c9", "text": "Cache reads are billed at a discount.",
             "gold": ["P6"], "cited": []},
            {"id": "c10", "text": "The cache key covers the system prefix.",
             "gold": ["P1", "P6"], "cited": ["P1", "P6"]},
            {"id": "c11", "text": "Cache entries expire after five minutes.",
             "gold": ["P2"], "cited": ["P2", "P2"]},
            {"id": "c12", "text": "Cold prompts pay the full prefill cost.",
             "gold": ["P3"], "cited": ["P3"]},
        ],
    },
    {
        "id": "A4",
        "title": "Judge calibration",
        "claims": [
            {"id": "c13", "text": "The judge was temperature-scaled on held-out data.",
             "gold": ["P4"], "cited": ["P4"]},
            {"id": "c14", "text": "Calibration cut ECE from 0.21 to 0.06.",
             "gold": ["P5"], "cited": ["P5", "P6"]},
            {"id": "c15", "text": "The rubric scores faithfulness separately.",
             "gold": ["P6"], "cited": []},
            {"id": "c16", "text": "Judges were swapped across three model families.",
             "gold": ["P1", "P2", "P3"], "cited": ["P1", "P2", "P3"]},
        ],
    },
]

DEFAULT_MIN_F1 = 0.85

LAWS = [
    "emitted citations are de-duplicated per claim (order-preserving): a passage cited twice counts ONCE in the precision denominator",
    "supported = passage is gold AND cited; unsupported = cited but not gold; missing = gold but not cited",
    "citation precision = supported / (supported + unsupported); citation recall = supported / (supported + missing)",
    "a claim with NO gold passage can never be supported: every citation on it is unsupported",
    "a claim with NO emitted citation has precision None (undefined) and recall 0 when it has gold",
    "F1 = 2*P*R/(P+R); None when either term is None or P + R == 0",
    "claim status precedence: mixed (both gaps) > unsupported > missing > supported; a claim with NO gold passage AND NO citation has zero cells and is 'ungrounded', never 'supported' (it would inflate fully_supported_rate)",
    "pooled rate = sum(supported)/sum(denominator) over the corpus; macro rate = mean of per-answer rates; reported separately, NOT equal on this census",
]

# The precision denominator here is ARITHMETIC (emitted citations). The ALCE
# benchmark (Gao et al., arXiv:2305.14627, Findings of EMNLP 2023) defines
# citation precision as NECESSITY: a citation counts only when removing it
# leaves the claim unsupported. Different quantities; never compare the two.
PRECISION_DEFINITION = "arithmetic-supported-over-emitted"
ALCE_PRECISION_DEFINITION = "necessity-leave-one-citation-out"
NLI_JUDGE_NOTE = (
    "Gold labels here are asserted by construction. ALCE replaces that "
    "literal gold set with a TRUE NLI entailment model (premise = cited "
    "passage(s), hypothesis = statement), reported with human-agreement "
    "Cohen's kappa 0.698 (citation recall) and 0.525 (citation precision).")

CELL_KINDS = ("supported", "unsupported", "missing")


# ------------------------------------------------------------------ corpus


def validate_corpus(corpus: object) -> list[dict]:
    """Return the corpus or raise ValueError naming the first defect."""
    if not isinstance(corpus, list) or not corpus:
        raise ValueError("corpus must be a non-empty list of answers")
    seen_answers: set[str] = set()
    seen_claims: set[str] = set()
    for ai, answer in enumerate(corpus):
        if not isinstance(answer, dict):
            raise ValueError(f"answers[{ai}] must be an object")
        for key in ("id", "title", "claims"):
            if key not in answer:
                raise ValueError(f"answers[{ai}] missing required key '{key}'")
        aid = answer["id"]
        if not isinstance(aid, str) or not aid:
            raise ValueError(f"answers[{ai}].id must be a non-empty string")
        if aid in seen_answers:
            raise ValueError(f"duplicate answer id {aid!r}")
        seen_answers.add(aid)
        claims = answer["claims"]
        if not isinstance(claims, list) or not claims:
            raise ValueError(f"answer {aid}: claims must be a non-empty list")
        for ci, claim in enumerate(claims):
            if not isinstance(claim, dict):
                raise ValueError(f"answer {aid} claims[{ci}] must be an object")
            for key in ("id", "text", "gold", "cited"):
                if key not in claim:
                    raise ValueError(
                        f"answer {aid} claims[{ci}] missing required key '{key}'")
            cid = claim["id"]
            if not isinstance(cid, str) or not cid:
                raise ValueError(
                    f"answer {aid} claims[{ci}].id must be a non-empty string")
            if cid in seen_claims:
                raise ValueError(f"duplicate claim id {cid!r}")
            seen_claims.add(cid)
            if not isinstance(claim["text"], str) or not claim["text"]:
                raise ValueError(f"claim {cid}: text must be a non-empty string")
            for key in ("gold", "cited"):
                seq = claim[key]
                if not isinstance(seq, list):
                    raise ValueError(f"claim {cid}: '{key}' must be a list")
                for p in seq:
                    if not isinstance(p, str):
                        raise ValueError(
                            f"claim {cid}: '{key}' entries must be strings")
                    if p not in PASSAGES:
                        raise ValueError(
                            f"claim {cid}: unknown passage {p!r} in '{key}'")
    return corpus


def dedupe(seq: list[str]) -> list[str]:
    """Order-preserving de-duplication."""
    out: list[str] = []
    for item in seq:
        if item not in out:
            out.append(item)
    return out


# ------------------------------------------------------------------- maths


def f1(precision: float | None, recall: float | None) -> float | None:
    if precision is None or recall is None:
        return None
    if precision + recall == 0:
        return None
    return 2 * precision * recall / (precision + recall)


def claim_cells(gold: list[str], cited: list[str]) -> list[dict]:
    """Cell records for one claim, ordered by the global passage order."""
    gold_u = dedupe(gold)
    cited_u = dedupe(cited)
    cells = []
    for p in PASSAGES:
        in_gold = p in gold_u
        in_cited = p in cited_u
        if in_gold and in_cited:
            kind = "supported"
        elif in_cited:
            kind = "unsupported"
        elif in_gold:
            kind = "missing"
        else:
            continue
        cells.append({"passage": p, "kind": kind})
    return cells


def claim_status(cells: list[dict]) -> str:
    if not cells:
        # No gold passage AND no citation: nothing to check. Counting this
        # as "supported" would inflate fully_supported_rate, so it gets its
        # own bucket.
        return "ungrounded"
    kinds = {c["kind"] for c in cells}
    has_unsupported = "unsupported" in kinds
    has_missing = "missing" in kinds
    if has_unsupported and has_missing:
        return "mixed"
    if has_unsupported:
        return "unsupported"
    if has_missing:
        return "missing"
    return "supported"


def claim_record(claim: dict, answer_id: str) -> dict:
    gold_u = dedupe(claim["gold"])
    cited_u = dedupe(claim["cited"])
    cells = claim_cells(claim["gold"], claim["cited"])
    counts = {k: sum(1 for c in cells if c["kind"] == k) for k in CELL_KINDS}
    emitted = counts["supported"] + counts["unsupported"]
    gold_n = counts["supported"] + counts["missing"]
    precision = counts["supported"] / emitted if emitted else None
    recall = counts["supported"] / gold_n if gold_n else None
    return {
        "id": claim["id"],
        "answer": answer_id,
        "text": claim["text"],
        "gold": gold_u,
        "cited": cited_u,
        "emitted_citations": emitted,
        "gold_passages": gold_n,
        "cells": cells,
        "counts": counts,
        "status": claim_status(cells),
        "precision": precision,
        "recall": recall,
        "f1": f1(precision, recall),
        "fabricated": gold_n == 0,
        "uncited": emitted == 0,
    }


def _rates(supported: int, unsupported: int, missing: int) -> dict:
    emitted = supported + unsupported
    gold_n = supported + missing
    precision = supported / emitted if emitted else None
    recall = supported / gold_n if gold_n else None
    return {"supported": supported, "unsupported": unsupported,
            "missing": missing, "emitted": emitted, "gold": gold_n,
            "precision": precision, "recall": recall,
            "f1": f1(precision, recall)}


def build_summary(corpus: list[dict] | None = None) -> dict:
    corpus = validate_corpus(
        SYNTHETIC_ANSWERS if corpus is None else corpus)
    claims: list[dict] = []
    answers: list[dict] = []
    for answer in corpus:
        recs = [claim_record(c, answer["id"]) for c in answer["claims"]]
        claims += recs
        tot = {"supported": 0, "unsupported": 0, "missing": 0}
        for r in recs:
            for k in CELL_KINDS:
                tot[k] += r["counts"][k]
        rates = _rates(tot["supported"], tot["unsupported"], tot["missing"])
        answers.append({"id": answer["id"], "title": answer["title"],
                        "claims": len(recs), **rates})
    tot = {"supported": 0, "unsupported": 0, "missing": 0}
    for r in claims:
        for k in CELL_KINDS:
            tot[k] += r["counts"][k]
    pooled = _rates(tot["supported"], tot["unsupported"], tot["missing"])
    macro_p = [a["precision"] for a in answers if a["precision"] is not None]
    macro_r = [a["recall"] for a in answers if a["recall"] is not None]
    macro = {
        "precision": sum(macro_p) / len(macro_p) if macro_p else None,
        "recall": sum(macro_r) / len(macro_r) if macro_r else None,
    }
    macro["f1"] = f1(macro["precision"], macro["recall"])
    status_counts = {s: sum(1 for r in claims if r["status"] == s)
                     for s in ("supported", "mixed", "unsupported",
                               "missing", "ungrounded")}
    n = len(claims)
    return {
        "schema": SCHEMA,
        "source": "synthetic",
        "passages": list(PASSAGES),
        "census": {
            "answers": len(answers),
            "claims": n,
            "passages": len(PASSAGES),
            "cells": tot["supported"] + tot["unsupported"] + tot["missing"],
            **tot,
        },
        "pooled": pooled,
        "macro": macro,
        "status_counts": status_counts,
        "unsupported_claim_rate": sum(
            1 for r in claims if r["counts"]["unsupported"]) / n,
        "uncited_claim_rate": sum(1 for r in claims if r["uncited"]) / n,
        "fully_supported_rate": status_counts["supported"] / n,
        "fabricated_claims": sum(1 for r in claims if r["fabricated"]),
        "answers": answers,
        "claims": claims,
        "laws": LAWS,
        "precision_definition": PRECISION_DEFINITION,
        "alce_precision_definition": ALCE_PRECISION_DEFINITION,
        "nli_judge_note": NLI_JUDGE_NOTE,
    }


# ---------------------------------------------------------------------- SVG

W = 900
X0 = 250                      # grid left
COL_W = 58
Y0 = 104                      # first row centre
ROW_H = 26
LEGEND_X = 660


def _f(v: float) -> str:
    s = f"{round(v, 1):.1f}"
    return "0.0" if s == "-0.0" else s


def _pct(x: float | None, nd: int = 1) -> str:
    return "n/a" if x is None else f"{100.0 * x:.{nd}f}%"


def render_svg(summary: dict) -> str:
    claims = summary["claims"]
    passages = summary["passages"]
    x1 = X0 + COL_W * len(passages)
    y1 = Y0 + ROW_H * (len(claims) - 1) + ROW_H / 2
    pooled, macro = summary["pooled"], summary["macro"]
    title = "RAG citation grounding: supported, unsupported and missing citations per claim"
    desc = (
        f"Claim by passage matrix over {summary['census']['claims']} claims in "
        f"{summary['census']['answers']} answers and "
        f"{summary['census']['passages']} passages. "
        f"{summary['census']['supported']} supported cells, "
        f"{summary['census']['unsupported']} unsupported cells, "
        f"{summary['census']['missing']} missing cells. "
        f"Pooled citation precision {_pct(pooled['precision'])}, recall "
        f"{_pct(pooled['recall'])}. Claim status counts: "
        + ", ".join(f"{k} {v}" for k, v in summary["status_counts"].items())
        + ". The full per-claim table follows in the page.")
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" '
        f'height="{int(y1 + 70)}" viewBox="0 0 {W} {int(y1 + 70)}" '
        f'role="img" aria-labelledby="cgm-title cgm-desc">',
        f'<title id="cgm-title">{title}</title>',
        f'<desc id="cgm-desc">{html.escape(desc)}</desc>',
        f'<rect width="{W}" height="{int(y1 + 70)}" fill="{BG}"/>',
        f'<rect x="12" y="{Y0 - 58}" width="{W - 24}" '
        f'height="{int(y1 - Y0 + 96)}" rx="10" fill="{PANEL}" '
        f'stroke="{GRID}"/>',
    ]
    # column headers (passage ids) + vertical grid
    for ci, p in enumerate(passages):
        cx = X0 + COL_W * ci + COL_W / 2
        out.append(
            f'<line x1="{_f(cx)}" y1="{Y0 - 22}" x2="{_f(cx)}" y2="{_f(y1)}" '
            f'stroke="{GRID}" stroke-width="1"/>')
        out.append(
            f'<text x="{_f(cx)}" y="{Y0 - 30}" fill="{TEXT}" font-size="12" '
            f'font-family="monospace" text-anchor="middle">{p}</text>')
    out.append(
        f'<text x="24" y="{Y0 - 30}" fill="{MUTED}" font-size="11" '
        f'font-family="monospace">claim</text>')
    out.append(
        f'<text x="150" y="{Y0 - 30}" fill="{MUTED}" font-size="11" '
        f'font-family="monospace">status</text>')
    for ri, rec in enumerate(claims):
        cy = Y0 + ROW_H * ri
        out.append(
            f'<line x1="24" y1="{_f(cy)}" x2="{_f(x1)}" y2="{_f(cy)}" '
            f'stroke="{GRID}" stroke-width="1"/>')
        out.append(
            f'<text x="24" y="{_f(cy + 4)}" fill="{TEXT}" font-size="11" '
            f'font-family="monospace">{rec["answer"]}·{rec["id"]}</text>')
        out.append(
            f'<text x="150" y="{_f(cy + 4)}" fill="{MUTED}" font-size="11" '
            f'font-family="monospace">{rec["status"]}</text>')
        for cell in rec["cells"]:
            cx = X0 + COL_W * passages.index(cell["passage"]) + COL_W / 2
            tip = (f'{rec["answer"]}·{rec["id"]} x {cell["passage"]}: '
                   f'{cell["kind"]}')
            if cell["kind"] == "supported":
                out.append(
                    f'<circle cx="{_f(cx)}" cy="{_f(cy)}" r="8" '
                    f'fill="{GOOD}"><title>{tip}</title></circle>')
            elif cell["kind"] == "unsupported":
                out.append(
                    f'<rect x="{_f(cx - 8)}" y="{_f(cy - 8)}" width="16" '
                    f'height="16" fill="{ACCENT}"><title>{tip}</title>'
                    f'</rect>')
            else:  # missing: hollow dashed circle
                out.append(
                    f'<circle cx="{_f(cx)}" cy="{_f(cy)}" r="8" fill="none" '
                    f'stroke="{TEXT}" stroke-width="2" '
                    f'stroke-dasharray="3 2"><title>{tip}</title></circle>')
    # legend: shape + pattern + words (never colour alone)
    out.append(
        f'<circle cx="{LEGEND_X + 10}" cy="{Y0 - 8}" r="8" fill="{GOOD}"/>')
    out.append(
        f'<text x="{LEGEND_X + 28}" y="{Y0 - 4}" fill="{TEXT}" '
        f'font-size="12" font-family="monospace">supported</text>')
    out.append(
        f'<rect x="{LEGEND_X + 2}" y="{Y0 + 8}" width="16" height="16" '
        f'fill="{ACCENT}"/>')
    out.append(
        f'<text x="{LEGEND_X + 28}" y="{Y0 + 20}" fill="{TEXT}" '
        f'font-size="12" font-family="monospace">unsupported</text>')
    out.append(
        f'<circle cx="{LEGEND_X + 10}" cy="{Y0 + 38}" r="8" fill="none" '
        f'stroke="{TEXT}" stroke-width="2" stroke-dasharray="3 2"/>')
    out.append(
        f'<text x="{LEGEND_X + 28}" y="{Y0 + 42}" fill="{TEXT}" '
        f'font-size="12" font-family="monospace">missing</text>')
    metrics = [
        f"claims = {summary['census']['claims']}",
        f"answers = {summary['census']['answers']}",
        f"supported = {summary['census']['supported']}",
        f"unsupported = {summary['census']['unsupported']}",
        f"missing = {summary['census']['missing']}",
        f"precision = {_pct(pooled['precision'])}",
        f"recall = {_pct(pooled['recall'])}",
        f"macro P = {_pct(macro['precision'])}",
        f"macro R = {_pct(macro['recall'])}",
    ]
    for i, line in enumerate(metrics):
        out.append(
            f'<text x="{LEGEND_X}" y="{Y0 + 84 + i * 20}" fill="{TEXT}" '
            f'font-size="12" font-family="monospace">{line}</text>')
    out.append(
        f'<text x="24" y="{int(y1 + 48)}" fill="{MUTED}" font-size="10.5" '
        f'font-family="monospace">source: {summary["source"]} - '
        f'synthetic RAG corpus, fixed - schema {SCHEMA}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------- HTML

HTML_CSS = """
:root{color-scheme:dark}
body{margin:0;background:#0f1319;color:#e9edf4;
 font:15px/1.55 ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:960px;margin:0 auto;padding:28px 20px 60px}
h1{font-size:26px;margin:0 0 8px}
h2{font-size:18px;margin:32px 0 10px}
.lede{color:#98a6bc;margin:0 0 20px}
.panel{background:#141922;border:1px solid #242c38;border-radius:10px;
 padding:16px 18px;margin:16px 0}
table{border-collapse:collapse;width:100%;font-size:13.5px}
th,td{border-bottom:1px solid #242c38;padding:7px 8px;text-align:left;
 vertical-align:top}
th{color:#98a6bc;font-weight:600;white-space:nowrap}
td.num,th.num{text-align:right;font-family:ui-monospace,monospace}
code{font-family:ui-monospace,monospace;font-size:13px}
.k{color:#98a6bc}
.v{font-family:ui-monospace,monospace;font-size:18px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
 gap:12px}
.tag{font-family:ui-monospace,monospace;font-size:12px;color:#98a6bc}
footer{color:#98a6bc;font-size:13px;margin-top:28px}
"""


def _cell_list(cells: list[dict]) -> str:
    if not cells:
        return "—"
    return ", ".join(f"{c['passage']}:{c['kind']}" for c in cells)


def render_html(summary: dict, svg: str) -> str:
    esc = html.escape
    pooled, macro = summary["pooled"], summary["macro"]
    claim_rows = "\n".join(
        f"<tr><td><code>{esc(r['answer'])}·{esc(r['id'])}</code></td>"
        f"<td>{esc(r['text'])}</td>"
        f"<td>{esc(', '.join(r['gold']) or '—')}</td>"
        f"<td>{esc(', '.join(r['cited']) or '—')}</td>"
        f"<td>{esc(_cell_list(r['cells']))}</td>"
        f"<td>{esc(r['status'])}</td>"
        f"<td class=\"num\">{_pct(r['precision'])}</td>"
        f"<td class=\"num\">{_pct(r['recall'])}</td></tr>"
        for r in summary["claims"])
    answer_rows = "\n".join(
        f"<tr><td><code>{esc(a['id'])}</code></td>"
        f"<td>{esc(a['title'])}</td>"
        f"<td class=\"num\">{a['claims']}</td>"
        f"<td class=\"num\">{a['supported']}</td>"
        f"<td class=\"num\">{a['unsupported']}</td>"
        f"<td class=\"num\">{a['missing']}</td>"
        f"<td class=\"num\">{_pct(a['precision'])}</td>"
        f"<td class=\"num\">{_pct(a['recall'])}</td>"
        f"<td class=\"num\">{_pct(a['f1'])}</td></tr>"
        for a in summary["answers"])
    law_items = "\n".join(f"<li>{esc(law)}</li>" for law in summary["laws"])
    status_items = ", ".join(
        f"{esc(k)} {v}" for k, v in summary["status_counts"].items())
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RAG citation-grounding matrix - AI-eval portfolio</title>
<meta name="description" content="Offline matrix of supported, unsupported and missing citations across a synthetic RAG corpus, with pooled and macro citation precision and recall.">
<style>{HTML_CSS}</style>
</head>
<body>
<main>
<h1>RAG citation-grounding matrix</h1>
<p class="lede">Every claim in a synthetic RAG corpus, crossed against the
passages it cites. A <strong>synthetic, reproducible corpus</strong> - not a
measurement - built so the SHAPE of citation failure is visible before reading
a real run. Schema <code>{esc(SCHEMA)}</code>. Zero external resources: inline
CSS, inline SVG, no script, no CDN.</p>

<div class="panel">
<div class="grid">
<div><span class="k">Pooled precision</span><br><span class="v">{_pct(pooled['precision'])}</span></div>
<div><span class="k">Pooled recall</span><br><span class="v">{_pct(pooled['recall'])}</span></div>
<div><span class="k">Pooled F1</span><br><span class="v">{_pct(pooled['f1'])}</span></div>
<div><span class="k">Macro precision</span><br><span class="v">{_pct(macro['precision'])}</span></div>
<div><span class="k">Macro recall</span><br><span class="v">{_pct(macro['recall'])}</span></div>
<div><span class="k">Unsupported-claim rate</span><br><span class="v">{_pct(summary['unsupported_claim_rate'])}</span></div>
<div><span class="k">Uncited-claim rate</span><br><span class="v">{_pct(summary['uncited_claim_rate'])}</span></div>
<div><span class="k">Fully supported</span><br><span class="v">{_pct(summary['fully_supported_rate'])}</span></div>
</div>
<p class="tag">claims {summary['census']['claims']} · answers
{summary['census']['answers']} · passages {summary['census']['passages']} ·
cells {summary['census']['cells']} · status: {status_items} ·
fabricated claims {summary['fabricated_claims']}</p>
</div>

<h2 id="cgm-matrix">The matrix</h2>
<div class="panel">
{svg}
</div>
<p class="tag">Reading it: a filled circle is a passage that both supports
the claim and was cited (supported); a filled square is a citation to a
passage that does not support the claim (unsupported); a hollow dashed circle
is a supporting passage the answer never cited (missing). Shape and pattern
carry the meaning; colour only reinforces it. The tables below are the
complete text alternative.</p>

<h2 id="cgm-claims">Per-claim table ({summary['census']['claims']} rows)</h2>
<div class="panel">
<table>
<thead><tr><th>Claim</th><th>Text</th><th>Gold</th><th>Cited</th>
<th>Cells</th><th>Status</th><th class="num">P</th><th class="num">R</th>
</tr></thead>
<tbody>
{claim_rows}
</tbody>
</table>
</div>

<h2 id="cgm-answers">Per-answer table ({summary['census']['answers']} rows)</h2>
<div class="panel">
<table>
<thead><tr><th>Answer</th><th>Topic</th><th class="num">Claims</th>
<th class="num">Sup.</th><th class="num">Unsup.</th><th class="num">Miss.</th>
<th class="num">P</th><th class="num">R</th><th class="num">F1</th>
</tr></thead>
<tbody>
{answer_rows}
</tbody>
</table>
</div>

<h2 id="cgm-laws">The laws (disclosed, no hidden constants)</h2>
<div class="panel">
<ol>
{law_items}
</ol>
</div>

<h2>What this does NOT claim</h2>
<div class="panel">
<ul>
<li>No retrieval or generation was run: the corpus is a fixed literal table,
byte-reproducible (two generations are identical).</li>
<li>Gold labels are asserted by construction, not by a human annotator, so
these rates measure the ARITHMETIC of grounding metrics, not a model's
grounding quality. The ALCE benchmark (Gao et al., arXiv:2305.14627, Findings
of EMNLP 2023) replaces that literal gold set with a TRUE NLI entailment
model and reports human-agreement Cohen's kappa 0.698 (citation recall) and
0.525 (citation precision).</li>
<li>Precision here is <code>arithmetic-supported-over-emitted</code>
(<code>{esc(summary['precision_definition'])}</code>). ALCE's citation
precision is <code>{esc(summary['alce_precision_definition'])}</code> - a
citation counts only when REMOVING it leaves the claim unsupported. Different
quantities; never compare a rate from one against the other.</li>
<li>Passage relevance is binary here; graded relevance and partial support
are out of scope.</li>
</ul>
</div>

<footer>Generated by <code>tools/citation_grounding_matrix.py</code> -
deterministic, offline, zero dependencies, zero external resources. Schema
<code>{esc(SCHEMA)}</code>. The matrix is dark-mode by design; cell kinds are
coded by shape and pattern, never by colour alone.</footer>
</main>
</body>
</html>
"""


# ---------------------------------------------------------------- artifacts


def write_artifacts(out_dir: Path, summary: dict, svg: str,
                    page: str) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "json": out_dir / "citation_grounding_summary.json",
        "svg": out_dir / "citation_grounding_matrix.svg",
        "html": out_dir / "index.html",
    }
    paths["json"].write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    paths["svg"].write_text(svg, encoding="utf-8")
    paths["html"].write_text(page, encoding="utf-8")
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", default=str(RUN_DIR))
    ap.add_argument("--min-f1", type=float, default=DEFAULT_MIN_F1,
                    help="pooled F1 floor; below it the run exits 2")
    ap.add_argument("--json", action="store_true",
                    help="print the summary envelope instead of the census line")
    args = ap.parse_args(argv)
    try:
        summary = build_summary()
    except ValueError as exc:
        print(f"citation_grounding_matrix: {exc}", file=sys.stderr)
        return 1
    svg = render_svg(summary)
    page = render_html(summary, svg)
    write_artifacts(Path(args.out_dir), summary, svg, page)
    pooled = summary["pooled"]
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(f"CITATION-GROUNDING: claims={summary['census']['claims']} "
              f"answers={summary['census']['answers']} "
              f"passages={summary['census']['passages']} | "
              f"supported={summary['census']['supported']} "
              f"unsupported={summary['census']['unsupported']} "
              f"missing={summary['census']['missing']} | "
              f"pooled P {_pct(pooled['precision'])} "
              f"R {_pct(pooled['recall'])} F1 {_pct(pooled['f1'])} | "
              f"wrote citation_grounding_matrix.svg, index.html, "
              f"citation_grounding_summary.json to {args.out_dir}")
    if pooled["f1"] is None or pooled["f1"] < args.min_f1:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
