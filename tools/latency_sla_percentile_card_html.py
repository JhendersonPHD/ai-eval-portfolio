#!/usr/bin/env python3
"""latency_sla_percentile_card_html.py — eval latency percentile SLA card (CSV -> HTML).

Wave 133. Pure stdlib (``argparse``, ``csv``, ``html``, ``io``, ``json``,
``re``, ``sys``, ``fractions.Fraction``): a synthetic per-endpoint latency-
percentile CSV -> ONE **accessible inline-SVG** single-file HTML card that
plots every supplied p50/p95/p99-style percentile against its SLA ceiling,
with a text table fallback and a text verdict badge. Zero CDN, zero
JavaScript, zero clock.

This is the lane's *threshold-headroom* card: the question it answers is
"how much room is left under each ceiling, and which ceilings are already
breached", not "what does the latency distribution look like".

Input CSV (UTF-8, ``utf-8-sig``; BOM tolerated; first row = header)::

    endpoint,percentile,measured_ms,sla_ms[,samples,concurrency,region,model,run_id]
    chat-completions,p50,412,600,1200,8,us-east,qwen4-35b,w133
    chat-completions,p95,1180,1200,1200,8,us-east,qwen4-35b,w133
    chat-completions,p99,1910,1800,1200,8,us-east,qwen4-35b,w133

REQUIRED columns: ``endpoint``, ``percentile``, ``measured_ms``, ``sla_ms``.
OPTIONAL context columns: ``samples``, ``concurrency``, ``region``, ``model``,
``run_id``. Any other column is ignored and disclosed.

SEVENTEEN laws
--------------
1.  CSV_HEADER — the header must contain every required column (order-
    insensitive, case-insensitive, whitespace-stripped); a missing required
    column, an empty header cell or a duplicate header cell -> rc 2
    (``bad_header``/``empty_header_cell``/``duplicate_column:x``). Unknown
    extra columns are IGNORED and listed in the provenance line, never
    silently dropped.
2.  ROW_COUNT — 1..80 data rows; more -> rc 2 (``row_count``). A
    header-only CSV is VALID: an empty card, rc 0.
3.  ENDPOINT — non-empty after strip and ``^[a-z0-9._+-]{1,32}$`` after
    strip+lower; else the finding ``row[N].bad_endpoint`` (the row still
    renders with the raw lowercased label).
4.  PERCENTILE — ``^p(\\d{1,3}(\\.\\d)?)$`` after strip+lower with
    ``0 < value <= 100``; else ``row[N].bad_percentile`` and the row is NOT
    rendered: an unplaceable percentile has no bar and no table row.
5.  MEASURED_MS — plain finite decimal >= 0 (``inf``/``nan`` rejected);
    else ``row[N].bad_measured``; the row renders at width 0 with an em
    dash in the number columns.
6.  SLA_MS — plain finite decimal > 0; a zero or negative ceiling makes
    every measurement a breach by definition, so it is the finding
    ``row[N].bad_sla`` and the row renders WITHOUT a tick, excluded from
    breach counting and disclosed.
7.  VERDICT — ``measured > sla`` -> BREACH; ``measured == sla`` -> PASS
    (boundary law: strict ``>``, never ``>=``). The badge is TEXT, never
    colour-alone.
8.  HEADROOM — ``sla - measured`` in ms and as a percentage of the SLA,
    both in exact ``Fraction`` arithmetic with HALF-UP 1-place display; a
    breach carries a negative headroom. Never float-rounded.
9.  NO-AVERAGING — percentiles are rendered **as supplied**, never averaged
    or re-derived across rows: the percentile-of-percentile fallacy. Two
    rows for the same ``(endpoint, percentile)`` are a ``duplicate_row``
    finding; the FIRST occurrence wins and later ones are not rendered.
10. ORDER — endpoints in first-appearance order; inside an endpoint, rows
    by percentile VALUE ascending, then by document order. Never sorted
    lexicographically (``p99`` would otherwise sort before ``p95``).
11. THIN_TAIL — advisory only: when a ``samples`` column is present and a
    rendered row has ``samples < --thin-tail`` (default 100) at
    ``percentile >= 99``, the row is flagged ``thin_tail`` — a p99 over a
    small sample interpolates between the max and the second max. Never a
    breach, never changes the verdict.
12. A11Y — the svg carries ``role="img"`` + ``aria-labelledby`` pointing at
    its ``<title>``/``<desc>`` ids; every bar is a ``<g>`` with a per-row
    ``<title>`` carrying the numbers and the verdict; the table is a real
    ``<table>`` with ``<th scope="col">``.
13. ESCAPE — ``html.escape(quote=True)`` on every text node and attribute
    value (HTML and SVG alike).
14. NO-CDN / NO-JS — no ``<script`` / ``<link`` / ``@import`` /
    ``url(http`` / ``src=`` / ``href=`` (internal anchors aside) anywhere
    on the page; the chart is one inline ``<svg>``.
15. PROVENANCE — the card names which optional context columns were present
    and which were absent, because a p99 without a stated concurrency is
    not comparable to a p99 at another concurrency.
16. RC — 0 clean (or valid-empty) / 1 findings (a breach and/or a row-level
    violation) / 2 structural (``file_unreadable``, ``bad_header``,
    ``row_count``, ``bad_title``, ``bad_thin_tail``, ``empty_file``).
17. DETERMINISM — no clock, no randomness, no locale: two renders of the
    same input are byte-identical.
"""

from __future__ import annotations

import argparse
import csv
import html as html_mod
import io
import json
import re
import sys
from fractions import Fraction

GENERATOR = "latency_sla_percentile_card_html"
SCHEMA = "l3-portfolio/latency-sla-percentile-card/v1"

REQUIRED_COLS = ("endpoint", "percentile", "measured_ms", "sla_ms")
OPTIONAL_COLS = ("samples", "concurrency", "region", "model", "run_id")
NUM_COLS = ("samples", "concurrency")

ENDPOINT_RE = re.compile(r"^[a-z0-9._+-]{1,32}$")
PERCENTILE_RE = re.compile(r"^p(\d{1,3}(?:\.\d)?)$")
DECIMAL_RE = re.compile(r"^\d+(?:\.\d+)?$")

MAX_ROWS = 80
DEFAULT_THIN_TAIL = 100
THIN_TAIL_ABOVE = 99

EM_DASH = "—"

# House palette — identical constants to build_asset_budget_bars_svg.py (w331)
# and the other lane cards.
C_BG = "#070b13"
C_CARD = "#101828"
C_LINE = "rgba(148, 163, 184, 0.16)"
C_TEXT = "#e6edf7"
C_MUTED = "#93a4bc"
C_DIM = "#64748b"
C_OBSIDIAN = "#a882ff"
C_PASS = "#38bdf8"
C_WARN = "#fb7185"

# Geometry (pinned): one bar per rendered record, grouped by endpoint.
SVG_W = 860
LABEL_W = 250
RIGHT_W = 190
BAR_W = SVG_W - LABEL_W - RIGHT_W  # 420
ROW_H = 30
ROW_GAP = 5
GROUP_GAP = 14
TOP = 14

_STYLE_VARS = {"bg": C_BG, "card": C_CARD, "line": C_LINE, "text": C_TEXT,
               "muted": C_MUTED, "dim": C_DIM, "obsidian": C_OBSIDIAN,
               "pass": C_PASS, "warn": C_WARN}

STYLE = (
    ":root{--bg:%(bg)s;--card:%(card)s;--line:%(line)s;--text:%(text)s;"
    "--muted:%(muted)s;--dim:%(dim)s;--obsidian:%(obsidian)s;"
    "--pass:%(pass)s;--warn:%(warn)s;}"
    "*{box-sizing:border-box}"
    "body{margin:0;background:var(--bg);color:var(--text);"
    "font:16px/1.6 system-ui,-apple-system,'Segoe UI',sans-serif;}"
    "main{max-width:940px;margin:0 auto;padding:32px 24px 64px;}"
    "h1{color:var(--obsidian);font-size:1.7rem;border-bottom:2px solid "
    "var(--line);padding-bottom:0.3em;}"
    ".ls-sub{color:var(--muted);margin:0 0 1.1em;}"
    ".ls-badge{display:inline-block;border-radius:6px;padding:2px 10px;"
    "font:bold 13px ui-monospace,monospace;border:1px solid var(--line);}"
    ".ls-badge-pass{color:var(--pass);border-color:var(--pass);}"
    ".ls-badge-breach{color:var(--warn);border-color:var(--warn);}"
    ".ls-fig{background:var(--card);border:1px solid var(--line);"
    "border-radius:10px;padding:14px;margin:0 0 1.5em;}"
    ".ls-fig svg{width:100%%;height:auto;display:block;}"
    ".ls-lbl{fill:var(--text);font:12px system-ui,sans-serif;}"
    ".ls-breach{fill:var(--warn);font:bold 11px ui-monospace,monospace;}"
    ".ls-ok{fill:var(--pass);font:bold 11px ui-monospace,monospace;}"
    ".ls-tick{stroke:var(--obsidian);stroke-width:1.5;stroke-dasharray:4 3;}"
    ".ls-axis{stroke:var(--line);stroke-width:1;}"
    ".ls-pass{fill:var(--pass);}.ls-warn{fill:var(--warn);}"
    ".ls-group{fill:var(--dim);font:bold 11px system-ui,sans-serif;"
    "letter-spacing:0.06em;}"
    "table{border-collapse:collapse;width:100%%;font:13px ui-monospace,"
    "monospace;margin:0 0 1.4em;}"
    "caption{text-align:left;color:var(--muted);font:13px system-ui,"
    "sans-serif;padding-bottom:6px;}"
    "th,td{border:1px solid var(--line);padding:5px 8px;text-align:right;}"
    "th{color:var(--muted);font-weight:600;}"
    "td:first-child,th:first-child,td:nth-child(2),th:nth-child(2),"
    "td:nth-child(8),th:nth-child(8){text-align:left;}"
    "tr.ls-row-breach td{color:var(--warn);}"
    ".ls-findings{background:var(--card);border:1px solid var(--warn);"
    "border-radius:8px;padding:12px 16px;margin-top:1.5em;}"
    ".ls-findings h2{color:var(--warn);font-size:1rem;margin:0 0 0.5em;}"
    ".ls-notes{color:var(--dim);font-size:12px;border-top:1px solid "
    "var(--line);margin-top:1.6em;padding-top:0.9em;}"
    ".ls-notes code{color:var(--muted);}"
) % _STYLE_VARS


# ----------------------------------------------------------------- numbers


def _frac(text: str) -> Fraction | None:
    """Exact non-negative decimal -> Fraction, else None (no float rounding)."""
    cell = (text or "").strip()
    if not DECIMAL_RE.match(cell):
        return None
    return Fraction(cell)


def _pct(value: Fraction, places: int = 1) -> str:
    """HALF-UP fixed-point display of an exact Fraction percentage."""
    if places == 0:
        return str(value.numerator // value.denominator)
    scale = 10 ** places
    scaled = value * scale
    floor = scaled.numerator // scaled.denominator
    rem = scaled - floor
    if rem >= Fraction(1, 2):
        floor += 1
    sign = "-" if floor < 0 else ""
    body = str(abs(floor)).rjust(places + 1, "0")
    return f"{sign}{body[:-places]}.{body[-places:]}"


def _num_display(value: Fraction | None) -> str:
    """Render an exact ms value: integer when integral, else 1dp HALF-UP."""
    if value is None:
        return EM_DASH
    if value.denominator == 1:
        return str(value.numerator)
    return _pct(value, 1)


def md_cell(text: str, width: int) -> str:
    """Truncate + escape for a fixed-width label column (house helper)."""
    cell = (text or "").strip()
    if width > 0 and len(cell) > width:
        cell = cell[: max(width - 1, 1)] + "…"
    return html_mod.escape(cell, quote=True)


# ------------------------------------------------------------------ parsing


def parse_header(header: list) -> dict:
    """Map canonical column name -> index. Raises KeyError on a bad header."""
    seen: dict[str, int] = {}
    for idx, raw in enumerate(header):
        name = (raw or "").strip().lower()
        if not name:
            raise KeyError("empty_header_cell")
        if name in seen:
            raise KeyError(f"duplicate_column:{name}")
        seen[name] = idx
    missing = [c for c in REQUIRED_COLS if c not in seen]
    if missing:
        raise KeyError("missing:" + ",".join(missing))
    return seen


def _percentile_value(label: str) -> Fraction | None:
    m = PERCENTILE_RE.match((label or "").strip().lower())
    if not m:
        return None
    value = Fraction(m.group(1))
    if value <= 0 or value > 100:
        return None
    return value


def _cell(row: list, cols: dict, name: str) -> str:
    idx = cols.get(name)
    if idx is None or idx >= len(row):
        return ""
    return (row[idx] or "").strip()


def validate(text: str, source: str, thin_tail: int) -> dict:
    """Parse + validate the CSV. Never raises for a row-level defect."""
    state: dict = {
        "source": source, "schema": SCHEMA, "generator": GENERATOR,
        "structural": None, "rows": [], "cols": {},
        "ignored_columns": [], "present_optional": [], "absent_optional": [],
        "total_rows": 0, "thin_tail": thin_tail,
    }
    if thin_tail < 0:
        state["structural"] = "bad_thin_tail"
        return state
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or not rows[0]:
        state["structural"] = "empty_file"
        return state
    header = rows[0]
    try:
        cols = parse_header(header)
    except KeyError as exc:
        state["structural"] = str(exc.args[0])
        return state
    state["cols"] = cols
    data = rows[1:]
    state["total_rows"] = len(data)
    known = set(REQUIRED_COLS) | set(OPTIONAL_COLS)
    state["ignored_columns"] = sorted(
        n for n in ((c or "").strip().lower() for c in header)
        if n and n not in known)
    state["present_optional"] = [c for c in OPTIONAL_COLS if c in cols]
    state["absent_optional"] = [c for c in OPTIONAL_COLS if c not in cols]
    if len(data) > MAX_ROWS:
        state["structural"] = "row_count"
        return state

    for n, row in enumerate(data):
        rec = {"row": n + 1, "kinds": [], "skip": False, "endpoint": "",
               "percentile": "", "pct_value": None, "measured": None,
               "sla": None, "headroom": None, "headroom_pct": None,
               "breach": None, "context": {}, "thin_tail": False}
        for col in OPTIONAL_COLS:
            if col not in cols:
                continue
            cell = _cell(row, cols, col)
            if not cell:
                continue
            if col in NUM_COLS:
                val = _frac(cell)
                if val is None:
                    rec["kinds"].append(f"bad_{col}")
                else:
                    rec["context"][col] = val
            else:
                rec["context"][col] = cell

        endpoint = _cell(row, cols, "endpoint").lower()
        rec["endpoint"] = endpoint
        if not endpoint or not ENDPOINT_RE.match(endpoint):
            rec["kinds"].append("bad_endpoint")

        pct_label = _cell(row, cols, "percentile").lower()
        rec["percentile"] = pct_label
        pct_value = _percentile_value(pct_label)
        rec["pct_value"] = pct_value
        if pct_value is None:
            rec["kinds"].append("bad_percentile")
            rec["skip"] = True

        measured = _frac(_cell(row, cols, "measured_ms"))
        rec["measured"] = measured
        if measured is None:
            rec["kinds"].append("bad_measured")

        sla = _frac(_cell(row, cols, "sla_ms"))
        rec["sla"] = sla
        if sla is None or sla <= 0:
            rec["kinds"].append("bad_sla")
        elif measured is not None:
            rec["headroom"] = sla - measured
            rec["headroom_pct"] = rec["headroom"] / sla * 100
            rec["breach"] = measured > sla
        state["rows"].append(rec)
    return state


# ------------------------------------------------------------------- build


def build(state: dict) -> tuple[list, dict]:
    """Resolve duplicates + order + thin-tail flags. Returns (rendered, env)."""
    findings: list[dict] = []
    rendered: list[dict] = []
    seen: dict[tuple[str, str], int] = {}
    for rec in state["rows"]:
        for kind in rec["kinds"]:
            findings.append({"row": rec["row"], "kind": kind})
        if rec["skip"]:
            continue
        key = (rec["endpoint"], rec["percentile"])
        if key in seen:
            findings.append({"row": rec["row"], "kind": "duplicate_row"})
            continue
        seen[key] = rec["row"]
        rendered.append(rec)

    # Law 10: endpoints in first-appearance order, percentiles numeric asc.
    order: dict[str, int] = {}
    for rec in state["rows"]:
        if rec["endpoint"] and rec["endpoint"] not in order:
            order[rec["endpoint"]] = len(order)
    rendered.sort(key=lambda r: (order.get(r["endpoint"], 0),
                                 r["pct_value"], r["row"]))
    findings.sort(key=lambda f: (f["row"], f["kind"]))

    breaches = [r for r in rendered if r["breach"]]
    for rec in rendered:
        samples = rec["context"].get("samples")
        if (samples is not None and samples < state["thin_tail"]
                and rec["pct_value"] is not None
                and rec["pct_value"] >= THIN_TAIL_ABOVE):
            rec["thin_tail"] = True

    worst = min(breaches, key=lambda r: r["headroom"]) if breaches else None
    env = {
        "schema": SCHEMA, "source": state["source"],
        "total_rows": state["total_rows"], "rendered_count": len(rendered),
        "structural": state["structural"], "findings": findings,
        "breaches": breaches,
        "thin_tail_rows": [r for r in rendered if r["thin_tail"]],
        "worst": worst, "endpoints": sorted(order, key=order.get),
        "ignored_columns": state["ignored_columns"],
        "present_optional": state["present_optional"],
        "absent_optional": state["absent_optional"],
        "rows": rendered, "thin_tail": state["thin_tail"],
        "scale": _scale(rendered),
    }
    return rendered, env


def _scale(rendered: list) -> Fraction:
    """Global normalisation so every SLA tick stays inside the plot."""
    denom = Fraction(1)
    for rec in rendered:
        for value in (rec["measured"], rec["sla"]):
            if value is not None and value > denom:
                denom = value
    return denom


def _empty_env(state: dict) -> dict:
    return {
        "schema": SCHEMA, "source": state["source"], "total_rows": 0,
        "rendered_count": 0, "structural": state["structural"],
        "findings": [], "breaches": [], "thin_tail_rows": [], "worst": None,
        "endpoints": [], "ignored_columns": state["ignored_columns"],
        "present_optional": state["present_optional"],
        "absent_optional": state["absent_optional"], "rows": [],
        "thin_tail": state["thin_tail"], "scale": Fraction(1),
    }


# ------------------------------------------------------------------ render


def _verdict(env: dict) -> tuple[str, str]:
    if env["structural"]:
        return "STRUCTURAL", f"structural finding: {env['structural']}"
    if env["breaches"]:
        worst = env["worst"]
        return ("BREACH",
                f"{len(env['breaches'])} of {env['rendered_count']} measured "
                f"rows exceed their SLA ceiling; worst is "
                f"{md_cell(worst['endpoint'], 40)}·{worst['percentile']} "
                f"{_num_display(abs(worst['headroom']))} ms over")
    if env["findings"]:
        return "BREACH", f"{len(env['findings'])} finding(s), no breach"
    return ("PASS", f"all {env['rendered_count']} measured row(s) are within "
            f"their SLA ceiling")


def _svg(env: dict) -> str:
    rendered = env["rows"]
    height = TOP + TOP + GROUP_GAP * max(len(env["endpoints"]) - 1, 0)
    for _ in rendered:
        height += ROW_H + ROW_GAP
    parts: list[str] = []
    parts.append(
        f'<svg role="img" aria-labelledby="ls-t ls-d" viewBox="0 0 {SVG_W} '
        f'{height}" width="{SVG_W}" height="{height}" '
        f'xmlns="http://www.w3.org/2000/svg">')
    parts.append('<title id="ls-t">Measured latency percentiles against SLA '
                 'ceilings</title>')
    parts.append('<desc id="ls-d">One horizontal bar per measured percentile '
                 'row. Bar length is the measured milliseconds; the dashed '
                 'vertical tick is that row&#39;s SLA ceiling in milliseconds. '
                 'A bar reaching past its tick is a breach. Every bar is also '
                 'labelled with its numbers in text.</desc>')
    denom = env["scale"]
    y = TOP
    last_endpoint = object()
    for rec in rendered:
        if rec["endpoint"] != last_endpoint:
            if last_endpoint is not object():
                y += GROUP_GAP
            parts.append('<text class="ls-group" x="2" y="'
                         f'{y}">{md_cell(rec["endpoint"], 48)}</text>')
            last_endpoint = rec["endpoint"]
        y += ROW_H
        label = f"{rec['endpoint']}·{rec['percentile']}"
        measured = rec["measured"] if rec["measured"] is not None else Fraction(0)
        bar_w = round(float(measured / denom) * BAR_W, 1)
        colour = "ls-warn" if rec["breach"] else "ls-pass"
        verdict = "BREACH" if rec["breach"] else "within SLA"
        sla_txt = _num_display(rec["sla"])
        head_txt = _num_display(rec["headroom"])
        parts.append(
            f"<g><title>{md_cell(label, 60)}: measured {_num_display(measured)}"
            f" ms, SLA {sla_txt} ms, headroom {head_txt} ms — {verdict}"
            f"</title>")
        parts.append(f'<text class="ls-lbl" x="2" y="{y + ROW_H - 9}">'
                     f'{md_cell(label, 46)}</text>')
        parts.append(f'<rect class="{colour}" x="{LABEL_W}" y="{y + 4}" '
                     f'width="{bar_w}" height="{ROW_H - 10}" rx="2"/>')
        if rec["sla"] is not None:
            tick_x = round(float(rec["sla"] / denom) * BAR_W, 1)
            parts.append(f'<line class="ls-tick" x1="{LABEL_W + tick_x}" '
                         f'y1="{y + 1}" x2="{LABEL_W + tick_x}" '
                         f'y2="{y + ROW_H - 3}"/>')
        right = (f"{_num_display(measured)} / {sla_txt} ms "
                 f"{'BREACH' if rec['breach'] else 'ok'}")
        cls = "ls-breach" if rec["breach"] else "ls-ok"
        parts.append(f'<text class="{cls}" x="{LABEL_W + BAR_W + 8}" '
                     f'y="{y + ROW_H - 9}">{md_cell(right, 34)}</text>')
        parts.append("</g>")
        y += ROW_GAP
    parts.append(f'<line class="ls-axis" x1="{LABEL_W}" y1="{TOP}" '
                 f'x2="{LABEL_W}" y2="{max(height - TOP, TOP + 1)}"/>')
    parts.append("</svg>")
    return "\n".join(parts)


def _ctx(value) -> str:
    if isinstance(value, Fraction):
        return _num_display(value)
    return str(value)


def _table(env: dict) -> str:
    out = ["<table>",
           "<caption>Measured latency percentiles against SLA ceilings — "
           "headroom is exact, HALF-UP 1 decimal place.</caption>",
           "<thead><tr>",
           '<th scope="col">endpoint</th>',
           '<th scope="col">percentile</th>',
           '<th scope="col">measured ms</th>',
           '<th scope="col">SLA ms</th>',
           '<th scope="col">headroom ms</th>',
           '<th scope="col">headroom %</th>',
           '<th scope="col">status</th>',
           '<th scope="col">context</th>',
           "</tr></thead><tbody>"]
    if not env["rows"]:
        out.append('<tr><td colspan="8">no measured rows</td></tr>')
    for rec in env["rows"]:
        status = "BREACH" if rec["breach"] else "PASS"
        if rec["thin_tail"]:
            status += " (thin tail)"
        headroom = _num_display(rec["headroom"])
        headroom_pct = (_pct(rec["headroom_pct"])
                        if rec["headroom_pct"] is not None else EM_DASH)
        ctx = ", ".join(f"{k}={_ctx(v)}"
                        for k, v in sorted(rec["context"].items()))
        cls = ' class="ls-row-breach"' if rec["breach"] else ""
        out.append(
            f"<tr{cls}><td>{md_cell(rec['endpoint'], 32)}</td>"
            f"<td>{md_cell(rec['percentile'], 8)}</td>"
            f"<td>{_num_display(rec['measured'])}</td>"
            f"<td>{_num_display(rec['sla'])}</td>"
            f"<td>{headroom}</td><td>{headroom_pct}</td>"
            f"<td>{status}</td><td>{md_cell(ctx, 60)}</td></tr>")
    out.append("</tbody></table>")
    return "\n".join(out)


def render(state: dict, env: dict, title: str) -> str:
    verdict, detail = _verdict(env)
    badge = "ls-badge-pass" if verdict == "PASS" else "ls-badge-breach"
    parts: list[str] = []
    parts.append('<!DOCTYPE html>\n<html lang="en">\n<head>\n')
    parts.append('<meta charset="utf-8">')
    parts.append('<meta name="viewport" content="width=device-width, '
                 'initial-scale=1">')
    parts.append(f"<title>{md_cell(title, 90)}</title>\n")
    parts.append(f"<style>\n{STYLE}\n</style>\n</head>\n<body>\n<main>\n")
    parts.append(f"<h1>{md_cell(title, 90)}</h1>\n")
    parts.append(
        f'<p class="ls-sub">Source: <code>{md_cell(env["source"], 70)}</code>'
        f" — {env['total_rows']} data row(s), {env['rendered_count']} "
        f"rendered. Schema <code>{SCHEMA}</code>.</p>\n")
    parts.append(f'<p><span class="ls-badge {badge}">{verdict}</span> '
                 f"{md_cell(detail, 150)}</p>\n")

    present = ", ".join(f"<code>{c}</code>" for c in env["present_optional"])
    absent = ", ".join(f"<code>{c}</code>" for c in env["absent_optional"])
    ignored = ", ".join(f"<code>{c}</code>" for c in env["ignored_columns"])
    parts.append("<p class=\"ls-sub\">Provenance columns present: "
                 f"{present or '<em>none</em>'}. Absent: "
                 f"{absent or '<em>none</em>'}. Ignored columns: "
                 f"{ignored or '<em>none</em>'}. A percentile with no stated "
                 "concurrency is not comparable to a percentile at another "
                 "concurrency.</p>\n")

    parts.append('<figure class="ls-fig">\n')
    parts.append(_svg(env))
    parts.append("\n<figcaption>Bar length = measured ms on a global scale "
                 "that contains every measured value and every SLA ceiling; "
                 "the dashed tick is the SLA ceiling. Blue = within SLA, "
                 "red = breach. The table below carries the same numbers as "
                 "text.</figcaption>\n</figure>\n")
    parts.append(_table(env))
    parts.append("\n")

    if env["thin_tail_rows"]:
        n = len(env["thin_tail_rows"])
        parts.append(
            f'<p class="ls-sub">Thin-tail advisory: {n} row(s) sit at p99 or '
            f"above with fewer than {env['thin_tail']} samples — a tail "
            f"percentile over a small sample interpolates between the maximum "
            f"and the second maximum. Advisory only; it never changes the "
            f"verdict.</p>\n")

    if env["findings"]:
        parts.append('<section class="ls-findings">\n<h2>Findings</h2>\n<ul>\n')
        for f in env["findings"]:
            parts.append(f'<li>row {f["row"]}: '
                         f'<code>{md_cell(f["kind"], 24)}</code></li>\n')
        parts.append("</ul>\n</section>\n")

    parts.append("<p class=\"ls-notes\">\n")
    parts.append("Laws: percentiles are rendered <strong>as supplied</strong> "
                 "and are never averaged across rows (the percentile-of-"
                 "percentile fallacy); an SLA is a <strong>ceiling</strong>, "
                 "lower is better, and <code>measured == sla</code> is PASS "
                 "(strict <code>&gt;</code>); headroom is exact "
                 "<code>Fraction</code> arithmetic with HALF-UP 1-decimal "
                 "display; endpoints keep first-appearance order and rows "
                 "inside an endpoint sort by percentile <em>value</em>, never "
                 "lexicographically; duplicates keep the first occurrence; "
                 f"generator <code>{GENERATOR}</code>; no clock, no "
                 "randomness, no JavaScript, no CDN.\n</p>\n")
    parts.append("</main>\n</body>\n</html>\n")
    return "".join(parts)


def json_payload(env: dict, title: str) -> dict:
    verdict, detail = _verdict(env)
    return {
        "schema": SCHEMA, "generator": GENERATOR, "title": title,
        "source": env["source"], "verdict": verdict, "detail": detail,
        "structural": env["structural"], "total_rows": env["total_rows"],
        "rendered_count": env["rendered_count"],
        "breach_count": len(env["breaches"]),
        "findings": env["findings"], "endpoints": env["endpoints"],
        "ignored_columns": env["ignored_columns"],
        "present_optional": env["present_optional"],
        "absent_optional": env["absent_optional"],
        "thin_tail": env["thin_tail"],
        "thin_tail_rows": [[r["row"], r["endpoint"], r["percentile"]]
                           for r in env["thin_tail_rows"]],
        "worst": ({"row": env["worst"]["row"],
                   "endpoint": env["worst"]["endpoint"],
                   "percentile": env["worst"]["percentile"],
                   "headroom_ms": float(env["worst"]["headroom"])}
                  if env["worst"] else None),
        "rows": [_json_row(r) for r in env["rows"]],
    }


def _json_row(rec: dict) -> dict:
    def num(value):
        return float(value) if value is not None else None
    return {
        "row": rec["row"], "endpoint": rec["endpoint"],
        "percentile": rec["percentile"],
        "percentile_value": num(rec["pct_value"]),
        "measured_ms": num(rec["measured"]), "sla_ms": num(rec["sla"]),
        "headroom_ms": num(rec["headroom"]),
        "headroom_pct": num(rec["headroom_pct"]),
        "breach": rec["breach"], "thin_tail": rec["thin_tail"],
        "context": {k: (float(v) if isinstance(v, Fraction) else v)
                    for k, v in sorted(rec["context"].items())},
    }


def compute(text: str, source: str, title: str, thin_tail: int) -> dict:
    state = validate(text, source, thin_tail)
    if state["structural"]:
        return {"state": state, "env": _empty_env(state), "title": title}
    rendered, env = build(state)
    return {"state": state, "env": env, "title": title}


def rc_of(env: dict) -> int:
    if env["structural"]:
        return 2
    if env["breaches"] or env["findings"]:
        return 1
    return 0


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv_file", help="the latency percentile SLA CSV")
    ap.add_argument("--title", default=None, help="card heading")
    ap.add_argument("--out", help="write the page here (byte parity)")
    ap.add_argument("--format", choices=("html", "json", "both"),
                    default="html")
    ap.add_argument("--thin-tail", type=int, default=DEFAULT_THIN_TAIL,
                    help="samples below which a p99+ row is a thin-tail "
                         "advisory (default 100; 0 disables)")
    ap.add_argument("--report", action="store_true",
                    help="print the rc line and the finding counts")
    args = ap.parse_args(argv)

    title = (args.title or "Eval latency percentile SLA card").strip()
    if not title:
        print("ls: bad title", file=sys.stderr)
        return 2
    try:
        with open(args.csv_file, encoding="utf-8-sig", newline="") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"ls: {exc}", file=sys.stderr)
        return 2
    bundle = compute(text, args.csv_file, title, args.thin_tail)
    env = bundle["env"]
    page = render(bundle["state"], env, title)
    rc = rc_of(env)
    payload = json.dumps(json_payload(env, title), indent=2,
                         ensure_ascii=False, sort_keys=True)
    if args.format == "json":
        out = payload
    elif args.format == "both":
        out = page + "\n" + payload
    else:
        out = page
    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8", newline="") as fh:
                fh.write(out)
        except OSError as exc:
            print(f"ls: cannot write {args.out}: {exc}", file=sys.stderr)
            return 2
    sys.stdout.write(out if out.endswith("\n") else out + "\n")
    if args.report:
        verdict, _ = _verdict(env)
        print(f"ls: rc={rc} verdict={verdict} "
              f"rows={env['rendered_count']} "
              f"breaches={len(env['breaches'])} "
              f"findings={len(env['findings'])} "
              f"thin_tail={len(env['thin_tail_rows'])}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
