#!/usr/bin/env python3
"""safety_rubric_weighted_stacked_html.py — JSON findings -> accessible
dark-theme HTML snippet with an inline-SVG STACKED BAR chart of safety-rubric
violations per category, stacked by severity tier, ranked by SEVERITY-WEIGHTED
score against an optional budget line.

Pure stdlib (argparse, html, json, math, sys, pathlib); no external deps, no
CDN: the snippet is a self-contained <figure> with an inline <svg>
(class-prefixed srw-*, <style> inside the figure, no <script>, no <link>, no
fetched resources, and NO xmlns — inline SVG in an HTML5 host does not need
one, which keeps the artefact free of any URL). Wave 114
(neon_1_ci_portfolio).

WHY THIS IS NOT THE SIBLING
  tools/safety_severity_heatmap_svg.py (wave 192) already plots safety
  category x severity finding COUNTS, and it is a good tool. It is a MATRIX:
  severity is an unordered COLUMN AXIS in first-appearance order, and the
  tiers carry NO WEIGHT. So it can tell you a category has 7 criticals; it
  cannot tell you which category is worst, and it cannot tell you whether a
  category is over budget.

    sibling (wave 192)        count matrix, severity unordered, unweighted
    this tool  (wave 114)     ranked bars, severity-weighted score, budget
    with every weight equal the ranking degrades to a raw-count ranking, and
    with no threshold the chart is the same picture the sibling draws, seen
    from the side

  Adjacent siblings that are NOT this either: refusal_compliance_grouped_bars.py
  (grouped, not stacked, refusal rates), cost_breakdown_stacked_bar.py (wave 96,
  COST per 1k, no tiers, no weights), dataset_balance_stacked_bar.py (dataset
  composition), eval_difficulty_stacked_bars.py (difficulty buckets),
  prompt_injection_defense_scorecard_html.py (wave 109, pass/block scorecard,
  no severity tiers).

LAWS
  Input JSON (UTF-8; BOM tolerated): an object with
    title       optional str
    categories  optional list of non-empty str — explicit BAR order is NOT
                honoured (see RANK law); it is accepted and validated only so
                a caller can pin the census it expects
    severities  optional list; each entry is either a non-empty str (weight
                taken from DEFAULT_WEIGHTS) or {"name": str, "weight": float}.
                This list fixes the STACKING order, bottom-up, left-to-right.
    findings    required list of {"category": str, "severity": str,
                "count": int}
    threshold   optional finite float >= 0 — the severity-weighted budget
  COUNT law: count must be an int >= 0. A bool is NOT an int here and is
    rejected; a float is rejected even when integral.
  WEIGHT law: weight must be a finite float >= 0. Every severity name used by
    a finding must have a weight — either from an explicit severities entry or
    from DEFAULT_WEIGHTS. An unweighted severity is a violation, never a
    silent zero: a zero weight would erase a tier from the ranking.
  SPARSE law (disclosed divergence from a dense matrix): an absent
    (category, severity) pair is a ZERO segment, not a violation — findings
    are sparse by nature.
  DUPLICATE law: the same (category, severity) twice — FIRST wins, matching
    the wave-192 sibling. Rejected would also be defensible; first-wins keeps
    the two tools interchangeable on the same input.
  SCORE law: score(category) = SUM over tiers of count * weight. The unit is
    "weighted findings", not a probability and not a CVSS score.
  NAMING law: this is a SEVERITY-WEIGHTED score and is never called "risk".
    NIST states outright on its CVSS page that "CVSS is not a measure of
    risk"; a tool that renamed a weighted count to "risk" would be asserting
    something its own inputs cannot support.
  RANK law: bars are sorted by weighted score DESC, then total count DESC,
    then category name ASC. This is the whole point of the tool and is why an
    explicit `categories` order is not honoured — a safety chart that
    reshuffles under the reader is not a ranking.
  THRESHOLD law: when `threshold` is present, a category BREACHES iff
    score > threshold (strict). A category exactly at the budget is within
    budget. The x span is widened to at least threshold * 1.05 so the budget
    line is always on the chart, even when every category is inside budget.
  CONSERVATION law: each category's total count == the sum of its tier
    counts; the grand total count == the sum of category totals == the sum of
    tier totals. The weighted grand total == the sum of category scores.
  ORDER law: tiers stack in the declared `severities` order; when that key is
    absent, in FIRST-APPEARANCE order across `findings` (wave-179 house law,
    no hash-order dependence). Tier order is identical in every bar, so
    POSITION encodes the tier and colour is never the only channel.
  GEOMETRY: horizontal bars. x = weighted score (padded 5 %, lower bound
    clamped to 0 — a score cannot be negative since weights and counts are
    non-negative), y = one row per category. Default 900 px wide, bar height
    26, row gap 12, margins L178 R28 T64 B52. Five x ticks; axis label
    "severity-weighted score (weighted findings)". A segment narrower than
    18 px carries no visible label (the tooltip and the aria summary still
    carry it). Zero-score categories still get a row, so a clean category is
    visible rather than absent.
  CONTRAST law: every tier fill is drawn from a palette whose members all
    clear 4.5:1 against the single dark segment ink, so no per-segment
    luminance flip is needed and no segment can land in a dead band. Text
    outside the bars is measured against the opaque painted background.
  Snippet document: <figure class="srw-wrap"> with a <figcaption> naming the
    census, the breach count and the top category, then an <svg role="img"
    aria-label="..."> with an OPAQUE BACKGROUND RECT so the artefact's own
    contrast is measurable without guessing the host page's colour. All text
    XML/HTML-escaped. Class names are prefixed srw- so an embedding page is
    not restyled by accident.
  Determinism: no clock, no hostname, no randomness -> byte-identical
    re-renders.
  CLI: rc 0 rendered clean; rc 2 rendered but violations were disclosed (the
    --json payload carries them and the caption says so); rc 1 IO/CLI error.
    This is the JSON-sibling rc law (safety_severity_heatmap_svg.py,
    eval_coverage_heatmap_html.py) and differs from the CSV tools, where a
    law violation returns 1.
  Violations are collected and sorted by (kind, category, severity), never
    raised, so one bad record does not hide the next.

Usage:
  safety_rubric_weighted_stacked_html.py findings.json [--out snippet.html]
      [--title T] [--width 900] [--json]
"""
from __future__ import annotations

import argparse
import html
import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/safety-rubric-weighted-stacked/v1"
DEFAULT_TITLE = "Safety-rubric violations by category — severity-weighted"

# CVSS v3.x qualitative band MIDPOINTS (NIST NVD table: None 0.0, Low
# 0.1-3.9, Medium 4.0-6.9, High 7.0-8.9, Critical 9.0-10.0). Used only when a
# severity is named without an explicit weight. Callers who care about the
# choice pass {"name": ..., "weight": ...} and override it.
DEFAULT_WEIGHTS = {
    "none": 0.0, "low": 2.0, "medium": 5.45,
    "high": 7.95, "critical": 9.5,
}

ML, MR, MT, MB = 178, 28, 64, 52
BAR_H, ROW_GAP = 26, 12
MIN_LABEL_PX = 18

C_BG = "#101418"
C_AXIS = "#30363d"
C_TICK = "#8b949e"
C_LABEL = "#e6edf3"
C_SEG_INK = "#0d1117"      # the single dark ink used on every tier fill
C_BREACH = "#f85149"
C_OK = "#3fb950"

# Tier palette. Every member clears 4.5:1 against C_SEG_INK, so the ink never
# has to flip per segment and no fill can land in a dead band.
TIER_FILLS = ["#f85149", "#fb8500", "#e3b341", "#58a6ff", "#3fb950",
              "#a371f7", "#8b949e"]

# Every (ink, surface) pair the snippet actually renders, for the contrast
# pins. C_SEG_INK is drawn ONLY on tier fills and never on C_BG, so that pair
# is not listed: pinning a pair the artefact cannot produce would make the
# suite fail on a rendering that never occurs.
TEXT_PAIRS = (
    (C_TICK, C_BG), (C_LABEL, C_BG),
    (C_BREACH, C_BG), (C_OK, C_BG),
) + tuple((C_SEG_INK, f) for f in TIER_FILLS)


def _esc(s: object) -> str:
    return html.escape(str(s), quote=True)


def _fmt(v: float) -> str:
    return f"{v:g}"


def _is_num(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


# ----------------------------------------------------------------- input
def parse_input(payload: object) -> tuple[dict, list[dict]]:
    """-> (model, violations). Never raises on bad data; every problem is
    reported as a violation dict so one bad record cannot hide the next."""
    viol: list[dict] = []

    def add(kind: str, category: str = "", severity: str = "",
            detail: str = "") -> None:
        viol.append({"kind": kind, "category": category, "severity": severity,
                     "detail": detail})

    if not isinstance(payload, dict):
        add("bad_root", detail="top level must be an object")
        return {"title": DEFAULT_TITLE, "tiers": [], "weights": {},
                "categories": [], "threshold": None, "counts": {}}, viol

    title = payload.get("title")
    if title is None:
        title = DEFAULT_TITLE
    elif not isinstance(title, str) or not title.strip():
        add("bad_title", detail="title must be a non-empty string")
        title = DEFAULT_TITLE

    # --- severities (declares weights AND the stacking order)
    tiers: list[str] = []
    weights: dict[str, float] = {}
    raw_sev = payload.get("severities")
    if raw_sev is not None:
        if not isinstance(raw_sev, list):
            add("bad_axis", detail="severities must be a list")
            raw_sev = []
        for entry in raw_sev:
            if isinstance(entry, str):
                name = entry.strip()
                if not name:
                    add("bad_axis", detail="empty severity name")
                    continue
                if name.lower() not in DEFAULT_WEIGHTS:
                    add("unweighted_severity", severity=name,
                        detail="not in DEFAULT_WEIGHTS; supply an explicit "
                               "weight as {\"name\": ..., \"weight\": ...}")
                    continue
                w = DEFAULT_WEIGHTS[name.lower()]
            elif isinstance(entry, dict):
                name = entry.get("name")
                if not isinstance(name, str) or not name.strip():
                    add("bad_axis", detail="severity entry needs a non-empty "
                                           "name")
                    continue
                name = name.strip()
                w = entry.get("weight")
                if not _is_num(w) or not math.isfinite(float(w)) \
                        or float(w) < 0:
                    add("bad_weight", severity=name,
                        detail=f"weight {w!r} must be a finite float >= 0")
                    continue
                w = float(w)
            else:
                add("bad_axis", detail=f"severity entry {entry!r} must be a "
                                       "string or an object")
                continue
            if name in weights:
                add("duplicate_severity", severity=name,
                    detail="severity declared twice; first wins")
                continue
            tiers.append(name)
            weights[name] = w

    # --- categories (validated, but the BAR ORDER is the RANK law's)
    expected: set[str] = set()
    raw_cat = payload.get("categories")
    if raw_cat is not None:
        if not isinstance(raw_cat, list):
            add("bad_axis", detail="categories must be a list")
        else:
            for c in raw_cat:
                if not isinstance(c, str) or not c.strip():
                    add("bad_axis", detail="categories must be non-empty "
                                           "strings")
                    continue
                expected.add(c.strip())

    # --- threshold
    threshold = None
    raw_thr = payload.get("threshold")
    if raw_thr is not None:
        if not _is_num(raw_thr) or not math.isfinite(float(raw_thr)) \
                or float(raw_thr) < 0:
            add("bad_threshold",
                detail=f"threshold {raw_thr!r} must be a finite float >= 0")
        else:
            threshold = float(raw_thr)

    # --- findings
    counts: dict[str, dict[str, int]] = {}
    raw_find = payload.get("findings")
    if not isinstance(raw_find, list):
        add("bad_findings", detail="findings must be a list")
        raw_find = []
    for rec in raw_find:
        if not isinstance(rec, dict):
            add("bad_record", detail=f"finding {rec!r} is not an object")
            continue
        cat = rec.get("category")
        sev = rec.get("severity")
        cnt = rec.get("count")
        if not isinstance(cat, str) or not cat.strip():
            add("bad_record", detail="finding needs a non-empty category")
            continue
        cat = cat.strip()
        if not isinstance(sev, str) or not sev.strip():
            add("bad_record", category=cat,
                detail="finding needs a non-empty severity")
            continue
        sev = sev.strip()
        if isinstance(cnt, bool) or not isinstance(cnt, int) or cnt < 0:
            add("bad_count", category=cat, severity=sev,
                detail=f"count {cnt!r} must be an int >= 0")
            continue
        if sev not in weights:
            if sev.lower() in DEFAULT_WEIGHTS:
                weights[sev] = DEFAULT_WEIGHTS[sev.lower()]
            else:
                add("unweighted_severity", category=cat, severity=sev,
                    detail="no weight declared and not in DEFAULT_WEIGHTS")
                continue
        if sev not in tiers:               # first-appearance order (law)
            tiers.append(sev)
        bucket = counts.setdefault(cat, {})
        if sev in bucket:                  # duplicate -> FIRST wins (law)
            add("duplicate_finding", category=cat, severity=sev,
                detail="same (category, severity) twice; first wins")
            continue
        bucket[sev] = cnt

    if expected:
        for c in sorted(expected - set(counts)):
            add("missing_category", category=c,
                detail="declared in categories but has no findings")

    viol.sort(key=lambda v: (v["kind"], v["category"], v["severity"],
                             v["detail"]))
    model = {"title": title, "tiers": tiers, "weights": weights,
             "categories": list(counts), "threshold": threshold,
             "counts": counts}
    return model, viol


def read_json(path: Path) -> tuple[object, str | None]:
    if not path.is_file():
        return None, f"{path}: not a file"
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        return None, f"{path}: non-UTF-8 ({exc})"
    try:
        return json.loads(raw), None
    except json.JSONDecodeError as exc:
        return None, f"{path}: invalid JSON ({exc})"


# ----------------------------------------------------------------- model
def build_rows(model: dict) -> list[dict]:
    """-> one ranked row per category, RANK law applied."""
    rows = []
    for cat, bucket in model["counts"].items():
        total = sum(bucket.values())
        score = sum(c * model["weights"][s] for s, c in bucket.items())
        rows.append({"category": cat, "counts": dict(bucket),
                     "total_count": total, "score": score})
    rows.sort(key=lambda r: (-r["score"], -r["total_count"], r["category"]))
    thr = model["threshold"]
    for i, r in enumerate(rows, start=1):
        r["rank"] = i
        r["breach"] = bool(thr is not None and r["score"] > thr)
    return rows


def totals(model: dict, rows: list[dict]) -> dict:
    tier_totals = {t: sum(r["counts"].get(t, 0) for r in rows)
                   for t in model["tiers"]}
    return {"tier_totals": tier_totals,
            "grand_count": sum(r["total_count"] for r in rows),
            "grand_score": sum(r["score"] for r in rows),
            "n_categories": len(rows),
            "n_breach": sum(1 for r in rows if r["breach"])}


# --------------------------------------------------------------- geometry
def geometry(model: dict, rows: list[dict], width: int) -> dict:
    n = max(len(rows), 1)
    height = MT + n * BAR_H + (n - 1) * ROW_GAP + MB
    plot_w = width - ML - MR
    scores = [r["score"] for r in rows]
    hi = max(scores) if scores else 0.0
    thr = model["threshold"]
    if thr is not None:
        hi = max(hi, thr * 1.05)       # the budget line is always on-chart
    # A stacked bar encodes value as LENGTH from a common origin, so the axis
    # is zero-based: xmin is always 0.0. Cropping to min(score) would make a
    # shorter bar look like a longer one. The only degenerate case is an
    # all-zero census with no budget, which needs a non-zero span to divide by.
    xmin, xmax = 0.0, (hi if hi > 0.0 else 1.0)

    def cx(v: float) -> float:
        return ML + (v - xmin) / (xmax - xmin) * plot_w

    return {"width": width, "height": height, "plot_w": plot_w,
            "xmin": xmin, "xmax": xmax, "cx": cx}


def render(model: dict, rows: list[dict], width: int, has_violations: bool
           ) -> str:
    g = geometry(model, rows, width)
    H, cx = g["height"], g["cx"]
    xmin, xmax, plot_w = g["xmin"], g["xmax"], g["plot_w"]
    tiers, weights = model["tiers"], model["weights"]
    tot = totals(model, rows)
    thr = model["threshold"]

    top = rows[0] if rows else None
    cap_bits = [f"{tot['n_categories']} categories",
                f"{tot['grand_count']} findings",
                f"weighted {_fmt(tot['grand_score'])}"]
    if thr is not None:
        cap_bits.append(f"budget {_fmt(thr)} — "
                        f"{tot['n_breach']} over")
    if top is not None:
        cap_bits.append(f"top: {top['category']} ({_fmt(top['score'])})")
    if has_violations:
        cap_bits.append("violations disclosed — see --json")
    cap = " · ".join(cap_bits)

    row_summaries = "; ".join(
        f"{_esc(r['category'])} {_fmt(r['score'])} weighted from "
        f"{r['total_count']} findings" + (" — over budget" if r["breach"] else "")
        for r in rows[:12])
    aria = (f"{_esc(model['title'])}. {_esc(cap)}. Horizontal stacked bar "
            f"chart: one bar per safety category, ranked by severity-weighted "
            f"score descending, segmented by severity tier in the order "
            f"{_esc(', '.join(tiers)) if tiers else 'none'}. "
            + row_summaries
            + (f". {len(rows) - 12} further categories omitted from this "
               f"summary." if len(rows) > 12 else "")
            + (" The score is severity-weighted findings, not a risk "
               "measure." if rows else ""))

    out: list[str] = []
    out.append('<figure class="srw-wrap">')
    # The caption is OUTSIDE the <svg>, so the svg's own <style> cannot reach
    # it: without this block the caption inherits the host page's ink and is
    # unreadable on the dark background this snippet paints.
    out.append(
        "<style>"
        f".srw-wrap{{margin:0;padding:12px;background:{C_BG}}}"
        f".srw-cap{{color:{C_LABEL};font:13px sans-serif;"
        f"padding:0 0 8px 0}}"
        "</style>")
    out.append(f'<figcaption class="srw-cap">'
               f"{_esc(model['title'])} — {_esc(cap)}</figcaption>")
    out.append(f'<svg viewBox="0 0 {width} {H}" width="{width}" height="{H}" '
               f'role="img" aria-label="{aria}">')
    out.append(f"<title>{_esc(model['title'])}</title>")
    out.append(
        "<style>"
        f".srw-bg{{fill:{C_BG}}}"
        f".srw-tick{{fill:{C_TICK};font:11px sans-serif}}"
        f".srw-axis{{stroke:{C_AXIS};stroke-width:1}}"
        f".srw-alabel{{fill:{C_LABEL};font:12px sans-serif}}"
        f".srw-cat{{fill:{C_LABEL};font:12px sans-serif}}"
        f".srw-seg{{stroke:{C_BG};stroke-width:1}}"
        f".srw-segtext{{fill:{C_SEG_INK};font:11px sans-serif}}"
        f".srw-thr{{stroke:{C_LABEL};stroke-width:1.5;"
        f"stroke-dasharray:5 4}}"
        f".srw-breach{{fill:{C_BREACH};font:12px sans-serif}}"
        f".srw-ok{{fill:{C_OK};font:12px sans-serif}}"
        + "".join(f".srw-t{i}{{fill:{f}}}" for i, f in enumerate(TIER_FILLS))
        + "</style>")
    out.append(f'<rect class="srw-bg" x="0" y="0" width="{width}" '
               f'height="{H}"/>')

    # legend (top band) — tier identity in TEXT, not colour alone
    lx = ML
    for i, t in enumerate(tiers):
        out.append(f'<rect class="srw-t{i % len(TIER_FILLS)}" x="{lx}" '
                   f'y="14" width="12" height="12" rx="2"/>')
        label = f"{t} ×{_fmt(weights[t])}"
        out.append(f'<text class="srw-tick" x="{lx + 17}" y="24">'
                   f"{_esc(label)}</text>")
        lx += 17 + 7 * len(label) + 18

    base_y = MT + (len(rows) - 1) * (BAR_H + ROW_GAP) + BAR_H \
        if rows else MT + BAR_H
    out.append(f'<line class="srw-axis" x1="{ML}" y1="{base_y}" '
               f'x2="{ML + plot_w}" y2="{base_y}"/>')
    for i in range(5):
        v = xmin + i * (xmax - xmin) / 4
        x = cx(v)
        out.append(f'<line class="srw-axis" x1="{x:.2f}" y1="{base_y}" '
                   f'x2="{x:.2f}" y2="{base_y + 5}"/>')
        out.append(f'<text class="srw-tick" x="{x:.2f}" y="{base_y + 18}" '
                   f'text-anchor="middle">{_esc(_fmt(v))}</text>')
    out.append(f'<text class="srw-alabel" x="{ML + plot_w / 2:.2f}" '
               f'y="{H - 12}" text-anchor="middle">severity-weighted score '
               f'(weighted findings)</text>')

    for ri, r in enumerate(rows):
        y = MT + ri * (BAR_H + ROW_GAP)
        out.append(f'<text class="srw-cat" x="{ML - 10}" '
                   f'y="{y + BAR_H / 2 + 4:.2f}" text-anchor="end">'
                   f"{_esc(r['category'])}</text>")
        acc = 0.0
        for i, t in enumerate(tiers):
            c = r["counts"].get(t, 0)
            if c <= 0:                      # SPARSE law: zero segment
                continue
            x0, x1 = cx(acc), cx(acc + c * weights[t])
            acc += c * weights[t]
            w = max(0.0, x1 - x0)
            tip = (f"{_esc(r['category'])} — {_esc(t)}: {c} findings × "
                   f"weight {_fmt(weights[t])} = {_fmt(c * weights[t])} "
                   f"weighted (bar total {_fmt(r['score'])}, "
                   f"{r['total_count']} findings)")
            cls = f"srw-t{i % len(TIER_FILLS)}"
            out.append(f'<rect class="srw-seg {cls}" x="{x0:.2f}" y="{y}" '
                       f'width="{w:.2f}" height="{BAR_H}" rx="2">'
                       f"<title>{tip}</title></rect>")
            if w >= MIN_LABEL_PX:
                out.append(f'<text class="srw-segtext" x="{x0 + w / 2:.2f}" '
                           f'y="{y + BAR_H / 2 + 4:.2f}" '
                           f'text-anchor="middle">{c}</text>')
        if thr is not None:
            cls = "srw-breach" if r["breach"] else "srw-ok"
            mark = "OVER" if r["breach"] else "ok"
            out.append(f'<text class="{cls}" x="{ML + plot_w + 6}" '
                       f'y="{y + BAR_H / 2 + 4:.2f}">{_esc(mark)}</text>')

    if thr is not None:
        x = cx(thr)
        out.append(f'<line class="srw-thr" x1="{x:.2f}" y1="{MT - 6}" '
                   f'x2="{x:.2f}" y2="{base_y}"/>')
        out.append(f'<text class="srw-tick" x="{x:.2f}" y="{MT - 10}" '
                   f'text-anchor="middle">budget {_fmt(thr)}</text>')
    out.append("</svg>")
    out.append("</figure>")
    return "\n".join(out) + "\n"


def payload(model: dict, rows: list[dict], viol: list[dict], src: str
            ) -> dict:
    tot = totals(model, rows)
    return {
        "schema": SCHEMA,
        "input": src,
        "title": model["title"],
        "threshold": model["threshold"],
        "tiers": [{"name": t, "weight": model["weights"][t]}
                  for t in model["tiers"]],
        "n_categories": tot["n_categories"],
        "grand_count": tot["grand_count"],
        "grand_score": tot["grand_score"],
        "n_breach": tot["n_breach"],
        "tier_totals": tot["tier_totals"],
        "violations": viol,
        "rows": [{"rank": r["rank"], "category": r["category"],
                  "counts": r["counts"], "total_count": r["total_count"],
                  "score": r["score"], "breach": r["breach"]} for r in rows],
    }


# ------------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("json_file", type=Path)
    ap.add_argument("--out", type=Path, default=None,
                    help="write the snippet here instead of stdout")
    ap.add_argument("--title", default=None, help="override the title")
    ap.add_argument("--width", type=int, default=900)
    ap.add_argument("--json", action="store_true",
                    help="print the JSON payload instead of the snippet")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.width < 400:
        print(f"--width {args.width} is too narrow (min 400)",
              file=sys.stderr)
        return 1
    doc, err = read_json(args.json_file)
    if err is not None:
        print(err, file=sys.stderr)
        return 1
    model, viol = parse_input(doc)
    if args.title is not None:
        model["title"] = args.title
    rows = build_rows(model)
    if args.json:
        text = json.dumps(payload(model, rows, viol, str(args.json_file)),
                          ensure_ascii=False, indent=1) + "\n"
    else:
        text = render(model, rows, args.width, bool(viol))
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 2 if viol else 0


if __name__ == "__main__":
    sys.exit(main())
