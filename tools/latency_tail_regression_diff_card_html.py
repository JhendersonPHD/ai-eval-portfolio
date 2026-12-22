#!/usr/bin/env python3
"""latency_tail_regression_diff_card_html.py — tool latency tail-regression diff card (CSV -> HTML).

Pure-stdlib, zero-CDN, accessible inline-SVG diff card comparing a synthetic
BASELINE arm vs a CANDIDATE arm of agent-tool call latencies.

Input CSV header (exactly these three names, any column order):
    tool,arm,latency_ms
      tool        ^[a-z0-9._+-]{1,32}$
      arm         baseline | candidate
      latency_ms  non-negative decimal (parsed as an exact Fraction)
Each row is ONE latency sample. Repeated values are legal samples.

Laws
----
* Percentiles: nearest-rank over sorted samples — rank = ceil(q*n) clamped
  to [1, n] — with q(p50)=1/2, q(p95)=19/20, q(p99)=99/100. Exact Fractions,
  no float rounding anywhere in the math.
* Delta: delta = candidate - baseline; delta_pct = delta / baseline (exact).
  baseline == 0 and candidate > 0 -> delta_pct null (em-dash) and counts as
  a regression; baseline == 0 and candidate == 0 -> delta_pct 0.
* Display: HALF-UP fixed 1dp; ms values integral when integral.
* Tail regression (per tool): delta_pct >= --tolerance (default 0.10,
  INCLUSIVE) at p95 OR p99. p50 is shown but NEVER triggers the verdict
  (tail-only law).
* Unpaired tool (missing one arm): excluded from comparison, reported as a
  finding; findings alone give rc 1 (advisory).
* Gate: regressions > --max-tail-regressions (default 0) -> rc 3.
* rc law: 0 PASS / 1 advisory (regressions within budget, or findings) /
  2 structural / 3 gate breach / 4 regressions present with
  --fail-on-verdict (within budget).
* 11 rc-2 codes: bad_name, bad_title, bad_tolerance, bad_max_regressions,
  bad_header, bad_row, bad_tool, bad_arm, bad_latency, bad_max_rows, empty.
* Envelope: schema l3-portfolio/latency-tail-regression-diff-card/v1;
  --format json adds html_sha256 of the rendered page. NO timestamps:
  two runs are byte-identical; record-order invariant (tools sorted by
  name, samples order-free via sorting).
* Accessibility: svg role="img" + aria-labelledby title/desc triad,
  per-bar <title> tooltips, real <caption>/<scope> table twin of the
  figure, house dark palette, zero script/link/@import/url(.

Run:
    python3 tools/latency_tail_regression_diff_card_html.py \\
        tools/latency_tail_regression_diff_card_example.csv --report
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html as html_mod
import io
import json
import math
import re
import sys
from fractions import Fraction

GENERATOR = "latency_tail_regression_diff_card_html"
SCHEMA = "l3-portfolio/latency-tail-regression-diff-card/v1"
PREFIX = "tl"

REQUIRED_COLS = ("tool", "arm", "latency_ms")
ARMS = ("baseline", "candidate")
PERCENTILES = (("p50", Fraction(1, 2)),
               ("p95", Fraction(19, 20)),
               ("p99", Fraction(99, 100)))
TAIL_PCTS = ("p95", "p99")

TOOL_RE = re.compile(r"^[a-z0-9._+-]{1,32}$")
DECIMAL_RE = re.compile(r"^\d+(?:\.\d+)?$")

MAX_ROWS = 400
DEFAULT_TOLERANCE = Fraction(1, 10)
DEFAULT_MAX_REGRESSIONS = 0
DEFAULT_TITLE = "Agent tool latency tail-regression diff card"

EM_DASH = "—"
MAX_MESSAGES = 12

# House palette — identical constants to latency_sla_percentile_card_html.py
# (w331 lineage) and the other lane cards.
C_BG = "#070b13"
C_CARD = "#101828"
C_LINE = "rgba(148, 163, 184, 0.16)"
C_TEXT = "#e6edf7"
C_MUTED = "#93a4bc"
C_DIM = "#64748b"
C_OBSIDIAN = "#a882ff"
C_PASS = "#38bdf8"
C_WARN = "#fb7185"

# Geometry (pinned): one grouped bar chart; per tool = header row + 3
# percentile rows, each with a baseline bar over a candidate bar.
SVG_W = 860
LABEL_W = 210
RIGHT_W = 170
BAR_W = SVG_W - LABEL_W - RIGHT_W  # 480
BAR_H = 9
BAR_INNER_GAP = 3
PCT_ROW_H = BAR_H * 2 + BAR_INNER_GAP  # 21
PCT_ROW_GAP = 4
PCT_ROW_PITCH = PCT_ROW_H + PCT_ROW_GAP  # 25
GROUP_HEAD_H = 20
GROUP_H = GROUP_HEAD_H + len(PERCENTILES) * PCT_ROW_PITCH  # 95
GROUP_GAP = 14
TOP = 12
BOTTOM = 8
LEGEND_H = 24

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
    ".tl-sub{color:var(--muted);margin:0 0 1.1em;}"
    ".tl-badge{display:inline-block;border-radius:6px;padding:2px 10px;"
    "font:bold 13px ui-monospace,monospace;border:1px solid var(--line);}"
    ".tl-badge-pass{color:var(--pass);border-color:var(--pass);}"
    ".tl-badge-reg{color:var(--warn);border-color:var(--warn);}"
    ".tl-badge-warn{color:var(--warn);border-color:var(--warn);}"
    ".tl-badge-err{color:var(--dim);border-color:var(--dim);}"
    ".tl-fig{background:var(--card);border:1px solid var(--line);"
    "border-radius:10px;padding:14px;margin:0 0 1.5em;}"
    ".tl-fig svg{width:100%%;height:auto;display:block;}"
    ".tl-lbl{fill:var(--text);font:12px system-ui,sans-serif;}"
    ".tl-plbl{fill:var(--muted);font:11px ui-monospace,monospace;}"
    ".tl-val{fill:var(--muted);font:10px ui-monospace,monospace;}"
    ".tl-delta{font:bold 11px ui-monospace,monospace;}"
    ".tl-delta-reg{fill:var(--warn);}.tl-delta-better{fill:var(--pass);}"
    ".tl-delta-flat{fill:var(--muted);}"
    ".tl-group{fill:var(--text);font:bold 13px system-ui,sans-serif;}"
    ".tl-group-reg{fill:var(--warn);}.tl-group-ok{fill:var(--pass);}"
    ".tl-legend{fill:var(--dim);font:11px system-ui,sans-serif;}"
    "table{border-collapse:collapse;width:100%%;font:13px ui-monospace,"
    "monospace;margin:0 0 1.4em;}"
    "caption{text-align:left;color:var(--muted);font:13px system-ui,"
    "sans-serif;padding-bottom:6px;}"
    "th,td{border:1px solid var(--line);padding:5px 8px;text-align:right;}"
    "th{color:var(--muted);font-weight:600;}"
    "td:first-child,th:first-child,td:nth-child(2),th:nth-child(2),"
    "td:nth-child(9),th:nth-child(9){text-align:left;}"
    "tr.tl-row-reg td{color:var(--warn);}"
    ".tl-findings{background:var(--card);border:1px solid var(--warn);"
    "border-radius:8px;padding:12px 16px;margin-top:1.5em;}"
    ".tl-findings h2{color:var(--warn);font-size:1rem;margin:0 0 0.5em;}"
    ".tl-notes{color:var(--dim);font-size:12px;border-top:1px solid "
    "var(--line);margin-top:1.6em;padding-top:0.9em;}"
    ".tl-notes code{color:var(--muted);}"
) % _STYLE_VARS


# ----------------------------------------------------------------- numbers


def _frac(text: str) -> Fraction | None:
    """Exact non-negative decimal -> Fraction, else None (no float math)."""
    if not DECIMAL_RE.match((text or "").strip()):
        return None
    return Fraction((text or "").strip())


def _round_half_up(value: Fraction, places: int) -> Fraction:
    """HALF-UP rounding of an exact Fraction to `places` decimals."""
    factor = 10 ** places
    scaled = value * factor
    floor = scaled.numerator // scaled.denominator
    if scaled - floor >= Fraction(1, 2):
        floor += 1
    return Fraction(floor, factor)


def _fixed(value: Fraction, places: int) -> str:
    """Fixed-point display of a Fraction already rounded to `places`
    decimals; "-" prefix for negatives (integer part may be multi-digit)."""
    factor = 10 ** places
    neg = value < 0
    scaled = abs(value) * factor
    whole = scaled.numerator // scaled.denominator
    if places == 0:
        body = str(whole)
    else:
        body = (f"{whole // factor}."
                f"{str(whole % factor).rjust(places, '0')}")
    return ("-" + body) if neg and whole else body


def _ms_display(value: Fraction) -> str:
    """Render an exact ms value: integer when integral, else 1dp HALF-UP."""
    if value.denominator == 1:
        return str(value.numerator)
    return _fixed(_round_half_up(value, 1), 1)


def _delta_display(value: Fraction | None) -> str:
    """Signed 1dp HALF-UP percent display; None -> em-dash; zero unsigned."""
    if value is None:
        return EM_DASH
    pct = value * 100
    if pct == 0:
        return _fixed(_round_half_up(pct, 1), 1) + "%"
    sign = "-" if pct < 0 else "+"
    return sign + _fixed(_round_half_up(abs(pct), 1), 1) + "%"


def esc(text: str) -> str:
    return html_mod.escape(text, quote=True)


# ------------------------------------------------------------------ parsing


def parse_header(header: list) -> dict | None:
    """Map canonical column name -> index; None when the header is not the
    exact canonical set (order-free)."""
    cells = [(c or "").strip() for c in header]
    if len(cells) != len(REQUIRED_COLS) or set(cells) != set(REQUIRED_COLS):
        return None
    return {name: cells.index(name) for name in REQUIRED_COLS}


def validate(text: str, source: str, max_rows: int = MAX_ROWS) -> dict:
    """Parse + validate the sample CSV. Never raises for a row-level defect.

    Returns state {source, structural, code, messages, tools} where tools is
    {tool: {arm: [Fraction, ...]}}; `structural` is the FIRST defect code or
    None when the CSV is structurally sound.
    """
    state: dict = {"source": source, "structural": None, "messages": [],
                   "tools": {}}

    def defect(code: str, message: str) -> None:
        if state["structural"] is None:
            state["structural"] = code
        if len(state["messages"]) < MAX_MESSAGES:
            state["messages"].append(message)

    rows = list(csv.reader(io.StringIO(text)))
    if not rows or all(not r for r in rows):
        defect("empty", "empty: no rows in CSV")
        return state

    cols = parse_header(rows[0])
    if cols is None:
        defect("bad_header",
               "bad_header: expected exactly " + ",".join(REQUIRED_COLS)
               + f" (got {','.join(rows[0])})")
        return state

    data = rows[1:]
    if not data:
        defect("empty", "empty: header only, no sample rows")
        return state
    if len(data) > max_rows:
        defect("bad_max_rows",
               f"bad_max_rows: {len(data)} rows exceed the {max_rows}-row cap")
        return state

    for line_no, row in enumerate(data, start=2):
        if len(row) != len(REQUIRED_COLS):
            defect("bad_row",
                   f"bad_row: line {line_no} has {len(row)} fields, "
                   f"expected {len(REQUIRED_COLS)}")
            continue
        tool = (row[cols["tool"]] or "").strip()
        if not TOOL_RE.match(tool):
            defect("bad_tool",
                   f"bad_tool: line {line_no} tool {tool!r} not "
                   f"^[a-z0-9._+-]{{1,32}}$")
            continue
        arm = (row[cols["arm"]] or "").strip()
        if arm not in ARMS:
            defect("bad_arm",
                   f"bad_arm: line {line_no} arm {arm!r} not in "
                   f"{{baseline, candidate}}")
            continue
        latency = _frac(row[cols["latency_ms"]])
        if latency is None:
            defect("bad_latency",
                   f"bad_latency: line {line_no} latency_ms "
                   f"{(row[cols['latency_ms']] or '').strip()!r} is not a "
                   f"non-negative decimal")
            continue
        state["tools"].setdefault(tool, {}).setdefault(arm, []).append(latency)

    return state


# ------------------------------------------------------------------- build


def nearest_rank(values: list, q: Fraction) -> Fraction:
    """Nearest-rank percentile: sorted[ceil(q*n) - 1], clamped to [1, n]."""
    ordered = sorted(values)
    n = len(ordered)
    rank = math.ceil(q * n)
    rank = max(1, min(n, rank))
    return ordered[rank - 1]


def _delta_pct(base: Fraction, cand: Fraction) -> tuple:
    """(delta, delta_pct, regressed_vs_zero_law) for one percentile."""
    delta = cand - base
    if base == 0:
        if cand > 0:
            return delta, None, True
        return delta, Fraction(0), False
    dpct = delta / base
    return delta, dpct, dpct >= _TOLERANCE[0]


_TOLERANCE: list = [DEFAULT_TOLERANCE]


def build(state: dict, tolerance: Fraction) -> dict:
    """Compare paired tools; resolve order + tail regressions + findings."""
    _TOLERANCE[0] = tolerance
    findings = []
    tools = []
    for tool in sorted(state["tools"]):
        arms = state["tools"][tool]
        if set(arms) != set(ARMS):
            findings.append({
                "tool": tool,
                "kind": "unpaired",
                "detail": ("arm(s) present: " + ",".join(sorted(arms))
                           if arms else "no rows"),
            })
            continue
        base = sorted(arms["baseline"])
        cand = sorted(arms["candidate"])
        pcts = []
        for label, q in PERCENTILES:
            b = nearest_rank(base, q)
            c = nearest_rank(cand, q)
            delta, dpct, reg = _delta_pct(b, c)
            pcts.append({"pct": label, "q": q, "base": b, "cand": c,
                         "delta": delta, "delta_pct": dpct,
                         "regressed": reg, "tail": label in TAIL_PCTS})
        tools.append({"tool": tool,
                      "n_baseline": len(base), "n_candidate": len(cand),
                      "percentiles": pcts,
                      "regression": any(p["regressed"] for p in pcts
                                        if p["tail"])})
    regressions = [t["tool"] for t in tools if t["regression"]]
    return {"tools": tools, "regressions": regressions,
            "findings": findings, "tolerance": tolerance,
            "source": state["source"],
            "total_rows": sum(len(v) for arms in state["tools"].values()
                              for v in arms.values()),
            "messages": list(state["messages"]),
            "structural": state["structural"]}


def verdict_of(env: dict, max_regressions: int, fail_on_verdict: bool
               ) -> tuple:
    n = len(env["regressions"])
    names = ", ".join(env["regressions"]) if env["regressions"] else "none"
    if env["structural"]:
        return "INPUT ERROR", f"structural defect: {env['structural']}"
    if n > max_regressions:
        return "TAIL REGRESSIONS", (
            f"{n} tool(s) exceed the tail-regression tolerance "
            f"(budget {max_regressions}): {names}")
    if n > 0 and fail_on_verdict:
        return "TAIL REGRESSIONS", (
            f"--fail-on-verdict: {n} tool(s) regressed the tail: {names}")
    if env["findings"]:
        unpaired = ", ".join(f["tool"] for f in env["findings"])
        return "NO TAIL REGRESSIONS", (
            f"no tail regressions; unpaired tool(s) excluded: {unpaired}")
    return "NO TAIL REGRESSIONS", (
        f"all {len(env['tools'])} paired tool(s) within the "
        f"tail-regression tolerance")


def rc_of(env: dict, max_regressions: int, fail_on_verdict: bool) -> int:
    if env["structural"]:
        return 2
    n = len(env["regressions"])
    if n > max_regressions:
        return 3
    if n > 0:
        return 4 if fail_on_verdict else 1
    if env["findings"]:
        return 1
    return 0


def _tol_display(tol: Fraction) -> str:
    """HALF-UP 4dp display of an exact tolerance Fraction, trailing zeros
    stripped after the decimal point (0.15 stays "0.15", 10 stays "10")."""
    body = _fixed(_round_half_up(tol, 4), 4)
    if "." in body:
        body = body.rstrip("0").rstrip(".")
    return body or "0"


# ------------------------------------------------------------------ render


def _svg_height(n_groups: int) -> int:
    if n_groups <= 0:
        return TOP + LEGEND_H + 24
    return (TOP + LEGEND_H + n_groups * GROUP_H
            + (n_groups - 1) * GROUP_GAP + BOTTOM)


def _bar_width(value: Fraction, scale: Fraction) -> int:
    """Exact HALF-UP integer pixel width; >=1px whenever value > 0."""
    if scale <= 0 or value <= 0:
        return 0 if value <= 0 else 1
    num = BAR_W * value
    return max(1, int((num * 2 + scale) // (2 * scale)))


def _svg(env: dict) -> str:
    tools = env["tools"]
    height = _svg_height(len(tools))
    max_val = Fraction(0)
    for t in tools:
        for p in t["percentiles"]:
            max_val = max(max_val, p["base"], p["cand"])
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SVG_W} '
        f'{height}" role="img" aria-labelledby="tl-svg-title tl-svg-desc">',
        '<title id="tl-svg-title">Baseline vs candidate agent tool latency '
        'percentiles</title>',
        '<desc id="tl-svg-desc">Grouped horizontal bar chart. For each tool '
        f'({len(tools)} compared) the p50, p95 and p99 latency in '
        f'milliseconds of the baseline arm (blue) and the candidate arm '
        f'(purple; red when that percentile regressed the tail) are drawn '
        f'to a shared scale, with the signed delta percentage on the right. '
        f'{len(env["regressions"])} tool(s) regressed the tail '
        f'(p95 or p99).</desc>',
    ]
    # Legend (pinned law: baseline blue, candidate obsidian, regression warn)
    ly = TOP + 8
    parts.append(
        f'<rect x="{LABEL_W}" y="{ly - 8}" width="12" height="8" '
        f'fill="{C_PASS}"/>'
        f'<text class="tl-legend" x="{LABEL_W + 16}" y="{ly}">baseline</text>'
        f'<rect x="{LABEL_W + 110}" y="{ly - 8}" width="12" height="8" '
        f'fill="{C_OBSIDIAN}"/>'
        f'<text class="tl-legend" x="{LABEL_W + 126}" y="{ly}">candidate'
        f'</text>'
        f'<rect x="{LABEL_W + 230}" y="{ly - 8}" width="12" height="8" '
        f'fill="{C_WARN}"/>'
        f'<text class="tl-legend" x="{LABEL_W + 246}" y="{ly}">tail '
        f'regression</text>')
    y = TOP + LEGEND_H
    for t in tools:
        flag = "REGRESSION" if t["regression"] else "ok"
        cls = "tl-group-reg" if t["regression"] else "tl-group-ok"
        parts.append(
            f'<text class="tl-group {cls}" x="8" y="{y + 13}">'
            f'{esc(t["tool"])}'
            f'<tspan class="tl-legend"> · n={t["n_baseline"]}/'
            f'{t["n_candidate"]} · {flag}</tspan></text>')
        ry = y + GROUP_HEAD_H
        for p in t["percentiles"]:
            parts.append(
                f'<text class="tl-plbl" x="8" y="{ry + PCT_ROW_H // 2 + 4}">'
                f'{p["pct"]}</text>')
            for arm, value, color in (
                    ("baseline", p["base"], C_PASS),
                    ("candidate", p["cand"],
                     C_WARN if p["regressed"] else C_OBSIDIAN)):
                w = _bar_width(value, max_val)
                by = ry if arm == "baseline" else ry + BAR_H + BAR_INNER_GAP
                parts.append(
                    f'<rect x="{LABEL_W}" y="{by}" width="{max(w, 1)}" '
                    f'height="{BAR_H}" fill="{color}" rx="1">'
                    f'<title>{esc(t["tool"])} {p["pct"]} {arm}: '
                    f'{_ms_display(value)} ms</title></rect>')
                parts.append(
                    f'<text class="tl-val" x="{LABEL_W + max(w, 1) + 6}" '
                    f'y="{by + BAR_H - 1}">{_ms_display(value)}</text>')
            dcls = ("tl-delta-reg" if p["regressed"] else
                    "tl-delta-better" if (p["delta_pct"] is not None
                                          and p["delta_pct"] < 0) else
                    "tl-delta-flat")
            parts.append(
                f'<text class="tl-delta {dcls}" x="{LABEL_W + BAR_W + 14}" '
                f'y="{ry + PCT_ROW_H // 2 + 4}">'
                f'{esc(_delta_display(p["delta_pct"]))}</text>')
            ry += PCT_ROW_PITCH
        y += GROUP_H + GROUP_GAP
    parts.append("</svg>")
    return "\n".join(parts)


def _table(env: dict) -> str:
    out = ["<table>",
           "<caption>Per-tool percentile diff, baseline vs candidate "
           "(ms; delta_pct HALF-UP 1dp; tail = p95/p99 regression law)"
           "</caption>",
           "<thead><tr>"
           "<th scope=\"col\">tool</th>"
           "<th scope=\"col\">pct</th>"
           "<th scope=\"col\">n_base</th>"
           "<th scope=\"col\">n_cand</th>"
           "<th scope=\"col\">baseline_ms</th>"
           "<th scope=\"col\">candidate_ms</th>"
           "<th scope=\"col\">delta_ms</th>"
           "<th scope=\"col\">delta_pct</th>"
           "<th scope=\"col\">regressed</th>"
           "</tr></thead>", "<tbody>"]
    for t in env["tools"]:
        for p in t["percentiles"]:
            row_cls = ' class="tl-row-reg"' if (
                p["regressed"] and p["tail"]) else ""
            out.append(
                f"<tr{row_cls}>"
                f"<th scope=\"row\">{esc(t['tool'])}</th>"
                f"<td>{p['pct']}</td>"
                f"<td>{t['n_baseline']}</td>"
                f"<td>{t['n_candidate']}</td>"
                f"<td>{_ms_display(p['base'])}</td>"
                f"<td>{_ms_display(p['cand'])}</td>"
                f"<td>{_ms_display(p['delta'])}</td>"
                f"<td>{esc(_delta_display(p['delta_pct']))}</td>"
                f"<td>{'yes' if p['regressed'] else 'no'}</td>"
                f"</tr>")
    out.append("</tbody></table>")
    return "\n".join(out)


def _findings_box(env: dict) -> str:
    if not env["findings"]:
        return ""
    items = "\n".join(
        f"<li><code>{esc(f['tool'])}</code> — {esc(f['detail'])}</li>"
        for f in env["findings"])
    return (f'<div class="tl-findings"><h2>Findings</h2>'
            f"<ul>{items}</ul></div>")


def render(env: dict, title: str, max_regressions: int,
           fail_on_verdict: bool) -> str:
    verdict, detail = verdict_of(env, max_regressions, fail_on_verdict)
    badge = ("tl-badge-err" if env["structural"] else
             "tl-badge-reg" if verdict == "TAIL REGRESSIONS" else
             "tl-badge-warn" if verdict == "REGRESSIONS WITHIN BUDGET" else
             "tl-badge-pass")
    tol_text = _tol_display(env["tolerance"])
    parts = [
        "<!doctype html>\n",
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n',
        '<meta name="viewport" content="width=device-width, '
        'initial-scale=1">\n',
        f"<title>{esc(title)}</title>\n",
        f"<style>{STYLE}</style>\n</head>\n<body>\n<main>\n",
        f"<h1>{esc(title)}</h1>\n",
        f'<p class="tl-sub">baseline vs candidate agent-tool call latency · '
        f"tail-regression diff card · tolerance {tol_text} (inclusive, "
        f"p95/p99 only) · schema <code>{SCHEMA}</code></p>\n",
        f'<p><span class="tl-badge {badge}">{esc(verdict)}</span> '
        f"{esc(detail)}</p>\n",
    ]
    if env["structural"]:
        msgs = "\n".join(f"<li><code>{esc(m)}</code></li>"
                         for m in env["messages"])
        parts.append(f'<div class="tl-findings"><h2>Input defects</h2>'
                     f"<ul>{msgs}</ul></div>\n")
    if env["tools"]:
        parts.append(f'<figure class="tl-fig">\n{_svg(env)}\n</figure>\n')
        parts.append(_table(env) + "\n")
    parts.append(_findings_box(env) + "\n")
    parts.append(
        f'<p class="tl-notes">generator <code>{GENERATOR}</code> · source '
        f"<code>{esc(env['source'])}</code> · rows {env['total_rows']} · "
        f"tools compared {len(env['tools'])} · unpaired "
        f"{len(env['findings'])} · regressions {len(env['regressions'])} · "
        f"budget {max_regressions}"
        f"{' · --fail-on-verdict' if fail_on_verdict else ''} · nearest-rank "
        f"percentiles (ceil(q·n), clamped) · exact Fraction math, HALF-UP "
        f"1dp display · no timestamps, record-order invariant</p>\n")
    parts.append("</main>\n</body>\n</html>\n")
    return "".join(parts)


# ------------------------------------------------------------------ output


def json_payload(env: dict, title: str, max_regressions: int,
                 fail_on_verdict: bool, html_sha256: str) -> dict:
    verdict, detail = verdict_of(env, max_regressions, fail_on_verdict)

    def num(value):
        return float(value) if value is not None else None

    return {
        "schema": SCHEMA, "generator": GENERATOR, "title": title,
        "source": env["source"], "verdict": verdict, "detail": detail,
        "structural": env["structural"], "messages": env["messages"],
        "tolerance": num(env["tolerance"]),
        "max_tail_regressions": max_regressions,
        "fail_on_verdict": fail_on_verdict,
        "total_rows": env["total_rows"],
        "tools_compared": len(env["tools"]),
        "tools_unpaired": len(env["findings"]),
        "regression_count": len(env["regressions"]),
        "regressions": list(env["regressions"]),
        "findings": env["findings"],
        "html_sha256": html_sha256,
        "rows": [{
            "tool": t["tool"], "n_baseline": t["n_baseline"],
            "n_candidate": t["n_candidate"], "regression": t["regression"],
            "percentiles": [{
                "pct": p["pct"], "tail": p["tail"],
                "baseline_ms": num(p["base"]), "candidate_ms": num(p["cand"]),
                "delta_ms": num(p["delta"]),
                "delta_pct": num(p["delta_pct"]),
                "regressed": p["regressed"],
            } for p in t["percentiles"]],
        } for t in env["tools"]],
    }


def compute(text: str, source: str, tolerance: Fraction) -> dict:
    state = validate(text, source)
    if state["structural"]:
        env = {"tools": [], "regressions": [], "findings": [],
               "tolerance": tolerance, "total_rows": 0,
               "source": source,
               "messages": state["messages"],
               "structural": state["structural"]}
        return {"state": state, "env": env}
    env = build(state, tolerance)
    return {"state": state, "env": env}


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv_file", help="the latency sample CSV "
                                     "(tool,arm,latency_ms)")
    ap.add_argument("--title", default=None, help="card heading")
    ap.add_argument("--out", help="write the page here (byte parity)")
    ap.add_argument("--format", choices=("html", "json", "both"),
                    default="html")
    ap.add_argument("--tolerance", default=None,
                    help="inclusive tail-regression tolerance as a decimal "
                         "(default 0.10 = +10%% at p95 or p99)")
    ap.add_argument("--max-tail-regressions", type=int,
                    default=DEFAULT_MAX_REGRESSIONS, dest="max_regressions",
                    help="gate budget: rc 3 when regressions exceed it "
                         "(default 0)")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 when any tail regression exists, even within "
                         "budget")
    ap.add_argument("--report", action="store_true",
                    help="print the rc line and the verdict counts")
    args = ap.parse_args(argv)

    title = (args.title if args.title is not None else DEFAULT_TITLE).strip()
    if not title:
        print(f"{PREFIX}: bad title", file=sys.stderr)
        return 2
    tolerance = (_frac(args.tolerance) if args.tolerance is not None
                 else DEFAULT_TOLERANCE)
    if tolerance is None or tolerance < 0:
        print(f"{PREFIX}: bad tolerance {(args.tolerance or '')!r}",
              file=sys.stderr)
        return 2
    if args.max_regressions < 0:
        print(f"{PREFIX}: bad max-tail-regressions "
              f"{args.max_regressions}", file=sys.stderr)
        return 2
    try:
        with open(args.csv_file, encoding="utf-8-sig", newline="") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"{PREFIX}: {exc}", file=sys.stderr)
        return 2

    bundle = compute(text, args.csv_file, tolerance)
    env = bundle["env"]
    page = render(env, title, args.max_regressions, args.fail_on_verdict)
    rc = rc_of(env, args.max_regressions, args.fail_on_verdict)
    html_sha256 = hashlib.sha256(page.encode("utf-8")).hexdigest()
    payload = json.dumps(
        json_payload(env, title, args.max_regressions,
                     args.fail_on_verdict, html_sha256),
        indent=2, ensure_ascii=False, sort_keys=True)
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
            print(f"{PREFIX}: cannot write {args.out}: {exc}",
                  file=sys.stderr)
            return 2
    sys.stdout.write(out if out.endswith("\n") else out + "\n")
    if args.report:
        verdict, _ = verdict_of(env, args.max_regressions,
                                args.fail_on_verdict)
        print(f"{PREFIX}: rc={rc} verdict={verdict} "
              f"rows={env['total_rows']} tools={len(env['tools'])} "
              f"regressions={len(env['regressions'])} "
              f"unpaired={len(env['findings'])}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
