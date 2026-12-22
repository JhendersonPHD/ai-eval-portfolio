#!/usr/bin/env python3
"""cwv_budget_scorecard_html.py — Core Web Vitals budget scorecard (JSON -> HTML).

Schema: l3-portfolio/cwv-budget-scorecard/v1

    {
      "schema": "l3-portfolio/cwv-budget-scorecard/v1",
      "title": "Site title",
      "origin": "optional",                       # optional string
      "budgets": {                                 # ALL FOUR required, >= 0
        "lcp_ms": 2500, "cls": 0.1, "inp_ms": 200, "bytes": 500000
      },
      "snapshots": [                               # 1..12, input order
        {"label": "2026-12-21 desktop", "lcp_ms": 1800, "cls": 0.04,
         "inp_ms": 120, "bytes": 412000}
      ]
    }

Complements tools/core_web_vitals_budget_md.py (single-snapshot JSON->MD
audit, schema cwv-budget-audit/v1): THIS tool scores MULTIPLE snapshots
(per-device / per-date) against ONE budget set, adds the byte-weight
budget, and emits a single-file accessible dark-theme HTML scorecard
(house palette, inline <style>, zero external CDN, zero JavaScript).

Laws (all fail-closed with rc 2 and a pinned kind on stderr):

  SCHEMA     spec must be a dict with schema == l3-portfolio/cwv-budget-scorecard/v1.
  TITLE      non-empty string (or --title override). ORIGIN optional string.
  BUDGETS    dict with all four keys lcp_ms/cls/inp_ms/bytes; each a finite
             number >= 0 (bools rejected). missing-budget / bad-budget kinds.
  SNAP-COUNT 1..12 snapshots inclusive (boundary-exact: 0 and 13 fail).
  SNAP-ORDER snapshots render in INPUT order, never sorted.
  SNAP-ROW   label required non-empty; all four metric keys required,
             finite numbers >= 0 (bools rejected).
  STATUS     PASS iff value <= budget (boundary-INCLUSIVE), else FAIL.
             Verdict per snapshot: ON-BUDGET iff all four PASS else OVER.
  TABLE      one <table> row per snapshot: label cell is <th scope="row">;
             each metric cell shows value + text badge PASS/FAIL (never
             color-alone, WCAG); budgets live in the <caption>.
  FORMAT     lcp_ms/inp_ms integers + " ms"; cls %g-trimmed; bytes with
             thousands separators ("412,000 B").
  ESCAPE     &, <, > (and " in attributes) escaped in every text node.
  ACCESSIBILITY  doctype + lang="en" + charset + <main> + <h1>.
  DARK-PALETTE  pinned house hexes (#070b13 bg, #101828 card, #e6edf7 text,
             #a882ff obsidian, #38bdf8 pass, #fb7185 fail).
  NO-JS      output contains zero "<script".
  DETERMINISM same input -> byte-identical output (no clock/randomness).
  rc         0 success; 2 usage / bad-spec-json / first fail-closed violation.

Threshold sources: web.dev Core Web Vitals (LCP good <= 2500 ms, CLS good
<= 0.1, INP good <= 200 ms) mirrored by the sibling MD auditor and
measureboard.com Core Web Vitals 2026 guide; the byte budget is a portfolio
house rule (total transferred weight per page).
"""

from __future__ import annotations

import json
import math
import sys

SCHEMA = "l3-portfolio/cwv-budget-scorecard/v1"

METRIC_KEYS = ("lcp_ms", "cls", "inp_ms", "bytes")

MIN_SNAPSHOTS = 1
MAX_SNAPSHOTS = 12

# --- house palette (pinned, obsidian-editorial family) -----------------------
C_BG = "#070b13"
C_CARD = "#101828"
C_LINE = "rgba(148, 163, 184, 0.16)"
C_TEXT = "#e6edf7"
C_MUTED = "#93a4bc"
C_DIM = "#64748b"
C_OBSIDIAN = "#a882ff"
C_PASS = "#38bdf8"
C_FAIL = "#fb7185"

STYLE = (
    ":root{--bg:%(bg)s;--card:%(card)s;--line:%(line)s;--text:%(text)s;"
    "--muted:%(muted)s;--dim:%(dim)s;--obsidian:%(obsidian)s;--pass:%(pass)s;"
    "--fail:%(fail)s}"
    "*{box-sizing:border-box}"
    "body{margin:0;background:var(--bg);color:var(--text);"
    "font-family:Georgia,'Times New Roman',serif;line-height:1.5}"
    ".cs{max-width:52rem;margin:2rem auto;background:var(--card);"
    "border:1px solid var(--line);border-radius:12px;padding:2rem 1.5rem;"
    "font-family:ui-monospace,SFMono-Regular,Menlo,monospace}"
    ".cs h1{font-size:1.3rem;letter-spacing:0.02em;color:var(--obsidian);margin:0 0 0.3rem}"
    ".cs-origin{color:var(--muted);font-size:0.85rem;margin:0 0 1.2rem}"
    ".cs table{width:100%%;border-collapse:collapse;font-size:0.88rem}"
    ".cs caption{text-align:left;color:var(--dim);font-size:0.72rem;"
    "text-transform:uppercase;letter-spacing:0.08em;padding-bottom:0.5rem}"
    ".cs th{text-align:left;color:var(--obsidian);padding:0.5rem 0.6rem;"
    "border-bottom:1px solid var(--line);font-weight:600}"
    ".cs td{padding:0.5rem 0.6rem;border-bottom:1px solid var(--line);color:var(--text)}"
    ".cs td.cs-verdict{font-weight:800}"
    ".cs .b{display:inline-block;border-radius:999px;padding:0.05rem 0.55rem;"
    "font-size:0.72rem;font-weight:800;margin-left:0.4rem}"
    ".cs .b-pass{background:rgba(56,189,248,0.14);color:var(--pass);"
    "border:1px solid rgba(56,189,248,0.4)}"
    ".cs .b-fail{background:rgba(251,113,133,0.12);color:var(--fail);"
    "border:1px solid rgba(251,113,133,0.4)}"
    "@media print{body{background:#fff;color:#111}.cs{max-width:100%%;margin:0;"
    "border:none;background:#fff;-webkit-print-color-adjust:exact;print-color-adjust:exact}"
    ".cs h1,.cs th{color:#4c1d95}.cs td{color:#111}.cs th,.cs td{border-color:#ccc}}"
) % {
    "bg": C_BG, "card": C_CARD, "line": C_LINE, "text": C_TEXT,
    "muted": C_MUTED, "dim": C_DIM, "obsidian": C_OBSIDIAN,
    "pass": C_PASS, "fail": C_FAIL,
}


class Fail(Exception):
    """Fail-closed validation error carrying a pinned kind name."""

    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _num(v: object, kind: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise Fail(kind)
    f = float(v)
    if not math.isfinite(f) or f < 0:
        raise Fail(kind)
    return f


def validate(spec: object, title_override: str | None) -> dict:
    """Return the validated document dict."""
    if not isinstance(spec, dict):
        raise Fail("bad-schema")
    if spec.get("schema") != SCHEMA:
        raise Fail("bad-schema")
    title = title_override if title_override is not None else spec.get("title")
    if not isinstance(title, str) or not title.strip():
        raise Fail("bad-title")
    doc_title = title.strip()
    origin = spec.get("origin")
    if origin is not None:
        if not isinstance(origin, str):
            raise Fail("bad-origin")
        origin = origin.strip()
    else:
        origin = ""
    budgets_raw = spec.get("budgets")
    if not isinstance(budgets_raw, dict):
        raise Fail("bad-budgets")
    budgets: dict[str, float] = {}
    for k in METRIC_KEYS:
        if k not in budgets_raw:
            raise Fail("missing-budget")
        budgets[k] = _num(budgets_raw[k], "bad-budget")
    snaps_raw = spec.get("snapshots")
    if not isinstance(snaps_raw, list):
        raise Fail("bad-snapshots")
    if not (MIN_SNAPSHOTS <= len(snaps_raw) <= MAX_SNAPSHOTS):
        raise Fail("snapshot-count")
    snaps: list[dict] = []
    for s in snaps_raw:
        if not isinstance(s, dict):
            raise Fail("bad-snapshot-entry")
        label = s.get("label")
        if not isinstance(label, str) or not label.strip():
            raise Fail("bad-snap-label")
        row: dict = {"label": label.strip()}
        for k in METRIC_KEYS:
            row[k] = _num(s.get(k), "bad-metric")
        snaps.append(row)
    return {
        "title": doc_title,
        "origin": origin,
        "budgets": budgets,
        "snapshots": snaps,
    }


def fmt_ms(v: float) -> str:
    return "%d ms" % round(v)


def fmt_cls(v: float) -> str:
    return "%g" % v


def fmt_bytes(v: float) -> str:
    return "{:,} B".format(int(round(v)))


def metric_cell(key: str, v: float, budget: float) -> str:
    text = {"lcp_ms": fmt_ms, "cls": fmt_cls, "inp_ms": fmt_ms, "bytes": fmt_bytes}[key](v)
    ok = v <= budget
    badge = '<span class="b b-pass">PASS</span>' if ok else '<span class="b b-fail">FAIL</span>'
    return "%s%s" % (text, badge)


def render(spec: object, title_override: str | None = None) -> tuple[str, dict]:
    """Return (html_text, payload). Raises Fail(kind) on the first violation."""
    doc = validate(spec, title_override)
    budgets = doc["budgets"]
    budget_caption = "Budgets: LCP <= %s - CLS <= %s - INP <= %s - Bytes <= %s" % (
        fmt_ms(budgets["lcp_ms"]), fmt_cls(budgets["cls"]),
        fmt_ms(budgets["inp_ms"]), fmt_bytes(budgets["bytes"]),
    )
    lines: list[str] = []
    lines.append("<!doctype html>")
    lines.append('<html lang="en">')
    lines.append("<head>")
    lines.append('<meta charset="utf-8">')
    lines.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    lines.append("<title>%s</title>" % esc(doc["title"]))
    lines.append("<style>%s</style>" % STYLE)
    lines.append("</head>")
    lines.append("<body>")
    lines.append('<main class="cs">')
    lines.append("<h1>%s</h1>" % esc(doc["title"]))
    if doc["origin"]:
        lines.append('<p class="cs-origin">%s</p>' % esc(doc["origin"]))
    lines.append("<table>")
    lines.append("<caption>%s</caption>" % esc(budget_caption))
    lines.append("<thead><tr><th scope=\"col\">Snapshot</th>"
                 "<th scope=\"col\">LCP</th><th scope=\"col\">CLS</th>"
                 "<th scope=\"col\">INP</th><th scope=\"col\">Bytes</th>"
                 "<th scope=\"col\">Verdict</th></tr></thead>")
    lines.append("<tbody>")
    verdicts: list[str] = []
    for s in doc["snapshots"]:
        cells = []
        all_pass = True
        for k in METRIC_KEYS:
            ok = s[k] <= budgets[k]
            all_pass = all_pass and ok
            cells.append("<td>%s</td>" % metric_cell(k, s[k], budgets[k]))
        verdict = "ON-BUDGET" if all_pass else "OVER"
        verdicts.append(verdict)
        vcls = "b-pass" if all_pass else "b-fail"
        lines.append("<tr><th scope=\"row\">%s</th>%s"
                     "<td class=\"cs-verdict\"><span class=\"b %s\">%s</span></td></tr>"
                     % (esc(s["label"]), "".join(cells), vcls, verdict))
    lines.append("</tbody>")
    lines.append("</table>")
    lines.append("</main>")
    lines.append("</body>")
    lines.append("</html>")
    out = "\n".join(lines) + "\n"

    payload = {
        "schema": SCHEMA,
        "title": doc["title"],
        "snapshots": len(doc["snapshots"]),
        "on_budget": verdicts.count("ON-BUDGET"),
        "over": verdicts.count("OVER"),
        "pass_cells": sum(
            1 for s in doc["snapshots"] for k in METRIC_KEYS if s[k] <= budgets[k]
        ),
        "total_cells": len(doc["snapshots"]) * len(METRIC_KEYS),
        "bytes": len(out.encode("utf-8")),
    }
    return out, payload


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    title_override: str | None = None
    as_json = False
    pos: list[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--json":
            as_json = True
            i += 1
        elif a == "--title" and i + 1 < len(argv):
            title_override = argv[i + 1]
            i += 2
        else:
            pos.append(a)
            i += 1
    if len(pos) != 1:
        print("usage: cwv_budget_scorecard_html.py <spec.json> [--json] [--title T]", file=sys.stderr)
        return 2
    try:
        with open(pos[0], encoding="utf-8") as fh:
            spec = json.load(fh)
    except (OSError, json.JSONDecodeError):
        print("cwv_budget_scorecard_html: bad-spec-json", file=sys.stderr)
        return 2
    try:
        out, payload = render(spec, title_override)
    except Fail as f:
        print("cwv_budget_scorecard_html: %s" % f.kind, file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())