#!/usr/bin/env python3
"""ocr_dom_mismatch_matrix.py — synthetic OCR-box vs DOM-selector grounding mismatch matrix CLI (CSV -> MD).

Compares synthetic screenshot-OCR box candidates against DOM-selector
element candidates for the same target element, bucketed by grounding
mismatch kind, and renders a Markdown mismatch matrix + remediation bands.

Grounding mismatch taxonomy (closed vocabulary; canonical declaration order
is the MATRIX ORDER LAW), grounded in the production GUI-agent literature on
visual grounding and DOM-vs-pixel parsing (llms.blog "GUI Agent Architectures
in Production: Visual Grounding, DOM vs. Pixel Parsing, and Action Spaces")
and visual test-time scaling for GUI agent grounding (arXiv 2505.00684):

- text_match        OCR box text equals DOM accessible text
- ocr_truncation    OCR box cuts the DOM text short (prefix loss)
- ocr_garbled       OCR misreads characters of the DOM text
- dom_hidden        DOM text is hidden/CSS-generated; OCR sees nothing
- duplicate_text    several DOM elements share the text; the box is ambiguous
- icon_only         no text at all; DOM falls back to icon/aria-name
- stale_selector    DOM selector resolved to a stale/moved element

CSV input law (header exact):

    pair_id,element_id,ocr_text,dom_text,bucket,clicked_via,outcome

  * pair_id     unique per pair (duplicates -> dup_pair_line_N)
  * element_id  the intended target element (free-form token)
  * ocr_text    text the OCR box produced (may be empty; csv-quoted with commas)
  * dom_text    DOM accessible text (may be empty)
  * bucket      closed BUCKETS vocabulary
  * clicked_via ocr_box | dom_selector   (how the click was performed)
  * outcome     hit | miss               (did the click land on the target)

Laws:

- CONSISTENCY LAW: bucket == text_match requires whitespace-normalized
  ocr_text == dom_text (bad_match_line_N otherwise); other buckets may carry
  equal texts (duplicate_text).
- MATRIX ORDER LAW: matrix rows render in canonical BUCKETS declaration
  order; buckets absent from the CSV are omitted; CSV row order is
  irrelevant. Every present bucket renders cells for BOTH sources; a
  zero-pair cell is n/a, never dropped.
- BAND LAW (remediation bands): per cell, pairs == 0 -> n/a; hit rate
  < 0.50 -> band_a (fix now); < 0.80 -> band_b (watch); else band_c
  (healthy). Hit rate = round(hits / pairs, 3).
- SOURCE LAW: a per-source totals table (pairs/hits/misses/hit rate)
  compares ocr_box vs dom_selector clicks; rates round to 3 decimals.
- VERDICT LAW: overall verdict PASS iff misses == 0.
- GATE LAW: ``--fail-on-worst-rate N`` (0.0 <= N <= 1.0; else rc 3
  bad_fail_on_worst_rate) exits 4 when the worst non-empty cell hit rate
  < N; rc 3 precedes rc 4; default exit 3 on FAIL / 0 on PASS; validation
  errors exit 3 (messages prefixed ``odm:``).
- FINDINGS LAW: mismatch rows (bucket != text_match) sorted by pair_id,
  each carrying its bucket's remediation hint.
- MIRROR LAW: source/matrix/finding rows render verbatim from envelope records.
- DETERMINISM: no clock, no randomness; markdown_sha256 pins the render;
  the provenance CSV path is cwd-normalized so invocation style cannot
  change output bytes.

Usage:

    ocr_dom_mismatch_matrix.py INPUT.csv [--title T] [--out MD]
                               [--json] [--quiet] [--fail-on-worst-rate N]

Exit codes: 0 PASS, 3 FAIL verdict (default) or validation failure,
4 gate fired with --fail-on-worst-rate.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import sys

SCHEMA = "l3-portfolio/ocr-dom-mismatch-matrix/v1"
HEADER = "pair_id,element_id,ocr_text,dom_text,bucket,clicked_via,outcome"
DEFAULT_TITLE = "Synthetic OCR-box vs DOM-selector grounding pairs"
GENERATOR = "ocr_dom_mismatch_matrix.py (wave 276, wt4_cua_grounding_v2)"

# MATRIX ORDER LAW: canonical declaration order; closed vocabulary.
BUCKETS = (
    "text_match",
    "ocr_truncation",
    "ocr_garbled",
    "dom_hidden",
    "duplicate_text",
    "icon_only",
    "stale_selector",
)
SOURCES = ("ocr_box", "dom_selector")
OUTCOMES = ("hit", "miss")

BUCKET_HINTS = {
    "text_match": "text grounded; audit click targeting when the outcome is miss",
    "ocr_truncation": "widen OCR boxes / raise the OCR confidence floor before clicking",
    "ocr_garbled": "re-run OCR at higher DPI or swap the OCR engine for the region",
    "dom_hidden": "prefer DOM accessible text over OCR when CSS hides generated content",
    "duplicate_text": "disambiguate with a second anchor (position or aria role) before clicking",
    "icon_only": "fall back to aria-label/icon-name grounding when OCR yields no text",
    "stale_selector": "re-resolve selectors after layout shifts; refresh the DOM snapshot",
}

# BAND LAW thresholds: band_a below 0.50; band_b below 0.80; else band_c.
BAND_A_BELOW = 0.5
BAND_B_BELOW = 0.8

CITED_DOCS = (
    "https://www.llms.blog/posts/gui-agent-architectures-in-production-"
    "visual-grounding-dom-vs-pixel-parsing-and-action-spaces"
    " — DOM vs pixel grounding architectures in production GUI agents",
    "https://arxiv.org/abs/2505.00684"
    " — Visual Test-time Scaling for GUI Agent Grounding",
)

LAWS = (
    "CONSISTENCY LAW: bucket text_match requires whitespace-normalized "
    "ocr_text == dom_text; other buckets may carry equal texts.",
    "MATRIX ORDER LAW: bucket rows render in canonical BUCKETS order; absent "
    "buckets omitted; every present bucket renders BOTH source cells "
    "(zero-pair cells n/a, never dropped).",
    "BAND LAW: pairs == 0 -> n/a; hit rate < 0.5 -> band_a (fix now); "
    "< 0.8 -> band_b (watch); else band_c (healthy); rate = "
    "round(hits/pairs, 3).",
    "SOURCE LAW: per-source totals table compares ocr_box vs dom_selector "
    "clicks (rate rounded to 3 decimals).",
    "VERDICT LAW: PASS iff misses == 0.",
    "GATE LAW: --fail-on-worst-rate N (0.0 <= N <= 1.0) exits 4 when the "
    "worst non-empty cell hit rate < N; rc 3 precedes rc 4.",
    "FINDINGS LAW: mismatch rows (bucket != text_match) sorted by pair_id "
    "with bucket fix hints.",
    "MIRROR LAW: source/matrix/finding rows render verbatim from envelope "
    "records.",
    "DETERMINISM: no clock, no randomness; markdown_sha256 pins the render.",
)


def _norm(text: str) -> str:
    return " ".join(text.split())


def _fail(code: str) -> None:
    print(f"odm: {code}", file=sys.stderr)
    raise SystemExit(3)


def band_of(pairs: int, rate) -> str:
    """BAND LAW: zero pairs -> n/a; else threshold bands on the rate."""
    if pairs == 0 or rate is None:
        return "na"
    if rate < BAND_A_BELOW:
        return "band_a"
    if rate < BAND_B_BELOW:
        return "band_b"
    return "band_c"


def parse(text: str) -> list[dict]:
    reader = csv.reader(io.StringIO(text))
    try:
        header = next(reader)
    except StopIteration:
        _fail("bad_header")
    if header != HEADER.split(","):
        _fail("bad_header")
    rows: list[dict] = []
    seen: set[str] = set()
    for i, raw in enumerate(reader, start=2):
        if not any(f.strip() for f in raw):
            _fail("empty")
        fields = [f.strip() for f in raw]
        if len(fields) != 7:
            _fail(f"bad_field_count_line_{i}")
        pair_id, element_id, ocr_text, dom_text, bucket, via, outcome = fields
        if not pair_id or not element_id or not bucket or not via or not outcome:
            _fail(f"bad_row_line_{i}")
        if pair_id in seen:
            _fail(f"dup_pair_line_{i}")
        seen.add(pair_id)
        if bucket not in BUCKETS:
            _fail(f"bad_bucket_line_{i}")
        if via not in SOURCES:
            _fail(f"bad_source_line_{i}")
        if outcome not in OUTCOMES:
            _fail(f"bad_outcome_line_{i}")
        # CONSISTENCY LAW
        if bucket == "text_match" and _norm(ocr_text) != _norm(dom_text):
            _fail(f"bad_match_line_{i}")
        rows.append({
            "pair_id": pair_id,
            "element_id": element_id,
            "ocr_text": ocr_text,
            "dom_text": dom_text,
            "bucket": bucket,
            "clicked_via": via,
            "outcome": outcome,
        })
    if not rows:
        _fail("empty")
    return rows


def _rate(hits: int, pairs: int):
    return round(hits / pairs, 3) if pairs else None


def build(rows: list[dict], title: str, source_csv=None) -> tuple[dict, str]:
    agg = {b: {s: {"pairs": 0, "hits": 0, "misses": 0} for s in SOURCES}
           for b in BUCKETS}
    src_tot = {s: {"pairs": 0, "hits": 0, "misses": 0} for s in SOURCES}
    findings: list[dict] = []
    matched = hits = misses = 0
    for row in rows:
        b, s = row["bucket"], row["clicked_via"]
        cell = agg[b][s]
        cell["pairs"] += 1
        src_tot[s]["pairs"] += 1
        if row["outcome"] == "hit":
            hits += 1
            cell["hits"] += 1
            src_tot[s]["hits"] += 1
        else:
            misses += 1
            cell["misses"] += 1
            src_tot[s]["misses"] += 1
        if b == "text_match":
            matched += 1
        else:
            findings.append({
                "pair_id": row["pair_id"],
                "element_id": row["element_id"],
                "bucket": b,
                "ocr_text": row["ocr_text"],
                "dom_text": row["dom_text"],
                "clicked_via": s,
                "outcome": row["outcome"],
                "fix_hint": BUCKET_HINTS[b],
            })
    # FINDINGS LAW: mismatch rows sorted by pair_id.
    findings.sort(key=lambda f: f["pair_id"])

    band_counts = {"band_a": 0, "band_b": 0, "band_c": 0, "na": 0}
    worst = None
    matrix = []
    for b in BUCKETS:  # MATRIX ORDER LAW
        cells = []
        for s in SOURCES:
            c = agg[b][s]
            rate = _rate(c["hits"], c["pairs"])
            band = band_of(c["pairs"], rate)
            band_counts[band] += 1
            if c["pairs"] and (worst is None or rate < worst):
                worst = rate
            cells.append({
                "source": s,
                "pairs": c["pairs"],
                "hits": c["hits"],
                "misses": c["misses"],
                "hit_rate": rate,
                "band": band,
                "fix_hint": BUCKET_HINTS[b],
            })
        if any(c["pairs"] for c in cells):
            matrix.append({"bucket": b, "cells": cells})

    sources_tbl = []
    for s in SOURCES:
        t = src_tot[s]
        sources_tbl.append({
            "source": s,
            "pairs": t["pairs"],
            "hits": t["hits"],
            "misses": t["misses"],
            "hit_rate": _rate(t["hits"], t["pairs"]),
        })

    env = {
        "schema": SCHEMA,
        "title": title,
        "source_csv": source_csv,
        "census": {
            "pairs": len(rows),
            "matched": matched,
            "mismatched": len(rows) - matched,
            "hits": hits,
            "misses": misses,
            "buckets": len(matrix),
            "band_a": band_counts["band_a"],
            "band_b": band_counts["band_b"],
            "band_c": band_counts["band_c"],
            "band_na": band_counts["na"],
            "worst_cell_rate": worst,
        },
        "verdict": "PASS" if misses == 0 else "FAIL",
        "band_thresholds": {"band_a_below": BAND_A_BELOW,
                            "band_b_below": BAND_B_BELOW},
        "sources": sources_tbl,
        "matrix": matrix,
        "findings": findings,
    }
    md = _render(title, env)
    env["markdown_sha256"] = hashlib.sha256(md.encode("utf-8")).hexdigest()
    return env, md


def _fmt_rate(rate) -> str:
    return "n/a" if rate is None else str(rate)


def _render(title: str, env: dict) -> str:
    c = env["census"]
    lines = [
        f"# OCR-vs-DOM grounding mismatch matrix — {title}",
        "",
        f"- pairs: {c['pairs']} · matched: {c['matched']} · "
        f"mismatched: {c['mismatched']} · hits: {c['hits']} · "
        f"misses: {c['misses']} · buckets: {c['buckets']} · "
        f"band A: {c['band_a']} · band B: {c['band_b']} · "
        f"band C: {c['band_c']} · n/a: {c['band_na']} · "
        f"verdict: {env['verdict']}",
        "",
        "## Source comparison",
        "",
        "| source | pairs | hits | misses | hit rate |",
        "|---|---|---|---|---|",
    ]
    # MIRROR LAW: rows render verbatim from the envelope records.
    for s in env["sources"]:
        lines.append(
            f"| {s['source']} | {s['pairs']} | {s['hits']} | {s['misses']} | "
            f"{_fmt_rate(s['hit_rate'])} |"
        )
    lines += [
        "",
        "## Mismatch matrix (bucket × source)",
        "",
        "| bucket | source | pairs | hits | misses | hit rate | band | fix hint |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for m in env["matrix"]:
        for cell in m["cells"]:
            lines.append(
                f"| {m['bucket']} | {cell['source']} | {cell['pairs']} | "
                f"{cell['hits']} | {cell['misses']} | "
                f"{_fmt_rate(cell['hit_rate'])} | {cell['band']} | "
                f"{cell['fix_hint']} |"
            )
    lines += ["", "## Remediation bands", ""]
    bands = {"band_a": [], "band_b": [], "band_c": [], "na": []}
    for m in env["matrix"]:
        for cell in m["cells"]:
            bands[cell["band"]].append(f"{m['bucket']} × {cell['source']}")
    band_labels = (
        ("band_a", f"band A (fix now): hit rate < {BAND_A_BELOW}"),
        ("band_b", f"band B (watch): {BAND_A_BELOW} <= hit rate < {BAND_B_BELOW}"),
        ("band_c", f"band C (healthy): hit rate >= {BAND_B_BELOW}"),
        ("na", "n/a: zero pairs"),
    )
    for key, label in band_labels:
        suffix = f": {', '.join(bands[key])}" if bands[key] else ""
        lines.append(f"- {label} — {len(bands[key])} cells{suffix}")
    lines += ["", "## Mismatch findings", ""]
    if not env["findings"]:
        lines.append(
            "_No mismatched pairs — every OCR box grounded to its DOM "
            "element._")
    else:
        lines += [
            "| pair_id | element_id | bucket | ocr_text | dom_text | "
            "clicked_via | outcome | fix hint |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for f in env["findings"]:
            lines.append(
                f"| {f['pair_id']} | {f['element_id']} | {f['bucket']} | "
                f"{f['ocr_text']} | {f['dom_text']} | {f['clicked_via']} | "
                f"{f['outcome']} | {f['fix_hint']} |"
            )
    lines.append("")
    lines += ["## Laws", ""]
    for law in LAWS:
        lines.append(f"- {law}")
    lines += ["", "## Provenance", "",
              f"- source CSV: {env['source_csv'] or '(in-memory)'}",
              f"- generator: {GENERATOR}"]
    for doc in CITED_DOCS:
        lines.append(f"- cited: {doc}")
    return "\n".join(lines) + "\n"


def run(text: str, title: str = DEFAULT_TITLE, source_csv=None):
    rows = parse(text)
    return build(rows, title, source_csv)


def _source_label(path: str) -> str:
    """cwd-normalize so absolute-vs-relative invocation cannot change bytes."""
    p = os.path.realpath(path)
    try:
        return os.path.relpath(p, os.path.realpath(os.getcwd()))
    except ValueError:
        return p


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input",
                    help="CSV input (pair_id,element_id,ocr_text,dom_text,"
                         "bucket,clicked_via,outcome)")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--out", help="write the Markdown matrix to this path")
    ap.add_argument("--json", action="store_true",
                    help="print JSON envelope to stdout")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress stdout report")
    ap.add_argument("--fail-on-worst-rate", type=float, default=None,
                    metavar="N",
                    help="exit 4 when the worst non-empty cell hit rate < N "
                         "(0.0 <= N <= 1.0)")
    args = ap.parse_args(argv)
    # GATE LAW: validation (rc 3) precedes the rc 4 gate.
    if args.fail_on_worst_rate is not None and not (
            0.0 <= args.fail_on_worst_rate <= 1.0):
        print("odm: bad_fail_on_worst_rate", file=sys.stderr)
        return 3
    try:
        with open(args.input, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"odm: bad_input ({exc})", file=sys.stderr)
        return 3
    try:
        env, md = run(text, args.title, _source_label(args.input))
    except SystemExit as exc:  # _fail already printed the code
        return int(exc.code)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
    if args.json:
        print(json.dumps(env, indent=1, sort_keys=True))
    elif not args.quiet:
        print(md, end="")
    if args.out and not args.quiet:
        print(
            f"odm: wrote {args.out} "
            f"(sha256 {env['markdown_sha256'][:12]}) verdict {env['verdict']}",
            file=sys.stderr,
        )
    rc = 0 if env["verdict"] == "PASS" else 3
    if (args.fail_on_worst_rate is not None
            and env["census"]["worst_cell_rate"] < args.fail_on_worst_rate):
        rc = 4
    return rc


if __name__ == "__main__":
    sys.exit(main())