#!/usr/bin/env python3
"""check_asset_budget.py - wave-341 et6 lane tool.

Inline-asset byte-budget audit card: reads a CSV of page asset sizes vs
performance budgets and renders a dark-theme printable HTML scorecard with
ZERO external CDN references (all CSS inline), plus an optional --json
payload. Pure stdlib; NO CLOCK -> byte-deterministic renders.

CSV contract (header row required, column names case-insensitive, BOM ok):
    asset,kind,bytes,budget_bytes
  - asset:        free text (escaped in HTML). Duplicate names -> P2.
  - kind:         html|css|js|svg|img|font|json|other (case-insensitive);
                  unknown -> P2 unknown_kind (row still counted under it).
  - bytes:        non-negative int; bad -> P1 malformed_row.
  - budget_bytes: positive int; missing/0/negative/blank -> P2 no_budget
                  (verdict "unbudgeted", excluded from totals.budget).
Extra columns are ignored (not findings).

Verdict law: bytes <= budget -> "within"; bytes > budget -> "over" with
over_by = bytes - budget and ratio = round(bytes / budget * 100, 1).
bytes == budget is WITHIN (boundary law).

Findings: P1 malformed_row (short row / bad int / negative bytes),
P2 no_budget, P2 unknown_kind, P2 duplicate_asset. Sorted by
(priority, kind, asset, detail).

Exit codes: 0 clean; 2 over-budget rows or any finding; 1 CLI misuse / IO.
JSON schema: l3-portfolio/check-asset-budget/v1.

Laws grounded (2026-12-22 search, cited in the wave report):
  - webperf-snippets.nucliweb.net/.../Critical-CSS-Detection: "The 14 KB
    rule and TCP slow start - the 14 KB budget is not arbitrary, it comes
    from how TCP connections work" (critical-CSS budget law).
  - thatdevpro.com/insights/framework-mobileseo: 2026 mobile above-the-fold
    budget - HTML document under 30 KB compressed, critical CSS inlined
    under 14 KB.
  - skillselion.com web-performance: bundle-size budget pattern - main
    bundle < 200 KB gzipped for fast downloads on 3G.
  - mightybytes.com/insights/performance-budget: a performance budget (a
    page weight budget) ensures pages load quickly across devices.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import sys
from collections import Counter
from pathlib import Path

SCHEMA = "l3-portfolio/check-asset-budget/v1"
REQUIRED_COLUMNS = ("asset", "kind", "bytes", "budget_bytes")
KNOWN_KINDS = ("html", "css", "js", "svg", "img", "font", "json", "other")
P1, P2 = 1, 2


def _parse_int(text: str) -> int | None:
    try:
        return int(str(text).strip())
    except (TypeError, ValueError):
        return None


def load_rows(csv_path: Path) -> tuple[list[dict], list[dict]]:
    """Return (rows, findings). rows keep CSV order; each row is a dict with
    asset/kind/bytes/budget/verdict/over_by/ratio plus parse metadata."""
    rows: list[dict] = []
    findings: list[dict] = []
    with csv_path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.reader(fh)
        try:
            header = next(reader)
        except StopIteration:
            return rows, [
                {"priority": P1, "kind": "malformed_row", "asset": "",
                 "detail": "csv is empty (no header row)"}
            ]
        norm = [h.strip().lower() for h in header]
        index = {}
        for col in REQUIRED_COLUMNS:
            if col in norm:
                index[col] = norm.index(col)
        missing = [c for c in REQUIRED_COLUMNS if c not in index]
        if missing:
            findings.append(
                {"priority": P1, "kind": "malformed_row", "asset": "",
                 "detail": "missing column(s): " + ", ".join(missing)})
            return rows, findings
        for lineno, rec in enumerate(reader, start=2):
            if not rec or all(not cell.strip() for cell in rec):
                continue  # blank line
            if len(rec) < len(header):
                findings.append(
                    {"priority": P1, "kind": "malformed_row",
                     "asset": rec[0] if rec else "",
                     "detail": f"line {lineno}: short row "
                               f"({len(rec)} cells < {len(header)} columns)"})
                continue
            asset = rec[index["asset"]].strip()
            kind_raw = rec[index["kind"]].strip()
            kind = kind_raw.lower()
            if kind not in KNOWN_KINDS:
                findings.append(
                    {"priority": P2, "kind": "unknown_kind", "asset": asset,
                     "detail": f"line {lineno}: kind {kind_raw!r} not in "
                               + "|".join(KNOWN_KINDS)})
            bytes_v = _parse_int(rec[index["bytes"]])
            if bytes_v is None or bytes_v < 0:
                findings.append(
                    {"priority": P1, "kind": "malformed_row", "asset": asset,
                     "detail": f"line {lineno}: bad bytes "
                               f"{rec[index['bytes']]!r} (need int >= 0)"})
                continue
            budget_raw = rec[index["budget_bytes"]].strip()
            budget_v = _parse_int(budget_raw)
            if budget_v is None or budget_v <= 0:
                findings.append(
                    {"priority": P2, "kind": "no_budget", "asset": asset,
                     "detail": f"line {lineno}: budget {budget_raw!r} "
                               "(need int > 0)"})
                budget_used = None
            else:
                budget_used = budget_v
            if budget_used is not None:
                ratio = round(bytes_v / budget_used * 100, 1)
                if bytes_v <= budget_used:
                    verdict, over_by = "within", 0
                else:
                    verdict, over_by = "over", bytes_v - budget_used
            else:
                ratio, verdict, over_by = None, "unbudgeted", None
            rows.append(
                {"asset": asset or f"<line {lineno}>", "kind": kind,
                 "bytes": bytes_v, "budget": budget_used, "verdict": verdict,
                 "over_by": over_by, "ratio": ratio})
    seen: Counter = Counter(r["asset"] for r in rows)
    for name, count in seen.items():
        if count > 1:
            findings.append(
                {"priority": P2, "kind": "duplicate_asset", "asset": name,
                 "detail": f"asset {name!r} appears {count}x"})
    return rows, findings


def totals(rows: list[dict]) -> dict:
    within = sum(1 for r in rows if r["verdict"] == "within")
    over = sum(1 for r in rows if r["verdict"] == "over")
    unbudgeted = sum(1 for r in rows if r["verdict"] == "unbudgeted")
    budgeted = [r for r in rows if r["budget"] is not None]
    budget_sum = sum(r["budget"] for r in budgeted)
    bytes_sum = sum(r["bytes"] for r in budgeted)
    return {
        "rows": len(rows),
        "within": within,
        "over": over,
        "unbudgeted": unbudgeted,
        "budgeted_rows": len(budgeted),
        "bytes": bytes_sum,
        "budget": budget_sum,
        "pass_pct": (round(within / len(budgeted) * 100, 1)
                     if budgeted else None),
    }


def kind_totals(rows: list[dict]) -> list[dict]:
    out = []
    kinds = sorted({r["kind"] for r in rows})
    for kind in kinds:
        sub = [r for r in rows if r["kind"] == kind]
        out.append({
            "kind": kind,
            "rows": len(sub),
            "bytes": sum(r["bytes"] for r in sub),
            "over": sum(1 for r in sub if r["verdict"] == "over"),
        })
    return out


def _bar(ratio: float | None) -> str:
    if ratio is None:
        return ('<span class="bar"><span class="fill na" style="width:0%">'
                '</span></span>')
    width = min(round(ratio) // 2, 100)
    cls = "fill over" if ratio > 100 else "fill"
    return (f'<span class="bar"><span class="{cls}" '
            f'style="width:{width}%"></span></span>')


CSS = """
:root{color-scheme:dark}
body{background:#11141c;color:#e6e9f0;font:14px/1.5 system-ui,sans-serif;
margin:2rem auto;max-width:60rem;padding:0 1rem}
h1{font-size:1.4rem}h2{font-size:1.05rem;margin-top:1.6rem}
.cards{display:flex;gap:.8rem;flex-wrap:wrap}
.card{background:#1b2130;border:1px solid #2c3550;border-radius:.5rem;
padding:.7rem 1rem;min-width:9rem}
.card b{display:block;font-size:1.3rem}
.over-n b{color:#ff7a7a}.within-n b{color:#7ade9a}.unb-n b{color:#9aa3b8}
table{border-collapse:collapse;width:100%;margin-top:.5rem}
th,td{border-bottom:1px solid #2c3550;padding:.35rem .5rem;text-align:left}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
tr.over td{background:#2a1620}
.bar{display:inline-block;width:8rem;height:.55rem;background:#2c3550;
border-radius:.3rem;vertical-align:middle}
.fill{display:block;height:100%;background:#7ade9a;border-radius:.3rem}
.fill.over{background:#ff7a7a}.fill.na{background:#3a4258}
.v-over{color:#ff7a7a;font-weight:600}.v-within{color:#7ade9a}
.v-unbudgeted{color:#9aa3b8}
.find-P1{color:#ffb454}.find-P2{color:#8ab4ff}
footer{margin-top:2rem;color:#9aa3b8;font-size:.8rem}
@media print{body{background:#fff;color:#111;max-width:100%}
.card{border-color:#bbb}th,td{border-color:#ccc}}
"""


def render_html(report: dict) -> str:
    t = report["totals"]
    esc = html.escape
    parts = [
        "<!doctype html>",
        '<html lang="en"><head><meta charset="utf-8">',
        "<title>Asset byte-budget scorecard</title>",
        f"<style>{CSS}</style></head><body>",
        "<h1>Asset byte-budget scorecard</h1>",
        '<section class="cards">',
        f'<div class="card"><b>{t["rows"]}</b>asset rows</div>',
        f'<div class="card within-n"><b>{t["within"]}</b>within budget</div>',
        f'<div class="card over-n"><b>{t["over"]}</b>over budget</div>',
        f'<div class="card unb-n"><b>{t["unbudgeted"]}</b>unbudgeted</div>',
        (f'<div class="card"><b>{t["bytes"]:,} / {t["budget"]:,} B</b>'
         "bytes / budget (budgeted rows)</div>"
         if t["budgeted_rows"] else
         '<div class="card"><b>-</b>no budgeted rows</div>'),
        (f'<div class="card"><b>{t["pass_pct"]}%</b>pass rate</div>'
         if t["pass_pct"] is not None else
         '<div class="card"><b>-</b>pass rate</div>'),
        "</section>",
        "<h2>Per-asset budget</h2><table><thead><tr><th>Asset</th>"
        "<th>Kind</th><th class='num'>Bytes</th><th class='num'>Budget</th>"
        "<th class='num'>Ratio</th><th>Fill</th><th>Verdict</th>"
        "</tr></thead><tbody>",
    ]
    for r in report["rows"]:
        cls = f" class='{r['verdict']}'" if r["verdict"] != "within" else ""
        budget = f"{r['budget']:,}" if r["budget"] is not None else "-"
        ratio = f"{r['ratio']}%" if r["ratio"] is not None else "-"
        over = f" (+{r['over_by']:,})" if r["over_by"] else ""
        parts.append(
            f"<tr{cls}><td>{esc(r['asset'])}</td><td>{esc(r['kind'])}</td>"
            f"<td class='num'>{r['bytes']:,}</td><td class='num'>{budget}</td>"
            f"<td class='num'>{ratio}{over}</td><td>{_bar(r['ratio'])}</td>"
            f"<td class='v-{r['verdict']}'>{r['verdict']}</td></tr>")
    parts.append("</tbody></table>")
    parts.append("<h2>By kind</h2><table><thead><tr><th>Kind</th>"
                 "<th class='num'>Rows</th><th class='num'>Bytes</th>"
                 "<th class='num'>Over</th></tr></thead><tbody>")
    for k in report["kinds"]:
        parts.append(
            f"<tr><td>{esc(k['kind'])}</td><td class='num'>{k['rows']}</td>"
            f"<td class='num'>{k['bytes']:,}</td>"
            f"<td class='num'>{k['over']}</td></tr>")
    parts.append("</tbody></table>")
    if report["findings"]:
        parts.append("<h2>Findings</h2><table><thead><tr>"
                     "<th>Priority</th><th>Kind</th><th>Asset</th>"
                     "<th>Detail</th></tr></thead><tbody>")
        for f in report["findings"]:
            parts.append(
                f"<tr><td class='find-P{f['priority']}'>P{f['priority']}</td>"
                f"<td>{esc(f['kind'])}</td><td>{esc(f['asset'])}</td>"
                f"<td>{esc(f['detail'])}</td></tr>")
        parts.append("</tbody></table>")
    parts.append(f"<footer>schema {SCHEMA} - zero external assets, "
                 "printable dark theme</footer></body></html>")
    return "\n".join(parts) + "\n"


def build_report(rows: list[dict], findings: list[dict]) -> dict:
    findings = sorted(findings, key=lambda f: (f["priority"], f["kind"],
                                               f["asset"], f["detail"]))
    return {
        "schema": SCHEMA,
        "totals": totals(rows),
        "kinds": kind_totals(rows),
        "rows": rows,
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Render a CSV of asset sizes vs performance budgets "
                    "into a dark-theme printable HTML scorecard (no CDN).")
    ap.add_argument("csv_path", help="CSV: asset,kind,bytes,budget_bytes")
    ap.add_argument("--out", help="write the scorecard to this file "
                                  "(byte-identical to stdout render)")
    ap.add_argument("--json", action="store_true",
                    help="append the JSON payload (schema %s)" % SCHEMA)
    args = ap.parse_args(argv)
    path = Path(args.csv_path)
    if not path.is_file():
        print(f"error: not a file: {path}", file=sys.stderr)
        return 1
    try:
        rows, findings = load_rows(path)
    except (OSError, csv.Error) as exc:
        print(f"error: unreadable csv: {exc}", file=sys.stderr)
        return 1
    report = build_report(rows, findings)
    text = render_html(report)
    payload = (json.dumps(report, indent=2, sort_keys=False) + "\n"
               if args.json else "")
    out = text + payload
    if args.out:
        Path(args.out).write_text(out, encoding="utf-8")
    sys.stdout.write(out)
    t = report["totals"]
    if t["over"] or report["findings"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
