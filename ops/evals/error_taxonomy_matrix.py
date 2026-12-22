#!/usr/bin/env python3
"""error_taxonomy_matrix.py — agent tool-call error taxonomy matrix (JSON -> HTML).

Pure stdlib. Reads a synthetic tool-error log

    {"schema": "...", "errors": [
       {"tool": "browser_click", "category": "stale_selector",
        "outcome": "recovered"}, ...]}

and renders a dark-theme PRINTABLE HTML matrix: rows = error categories
(first-appearance order), columns = the canonical outcome set
``recovered | escalated | failed`` (always all three, even when zero),
cells = counts with row shares, plus a bold TOTAL row and a per-category
recovery-rate column. The worst category (lowest recovery rate, ties ->
first appearance) is flagged.

Sibling: ops/evals/grounding_balance_card.py + pixel_diff_threshold_sweep.py
(same zero-external-CDN + dark-theme laws); this tool adds the JSON log
envelope and the matrix/recovery-rate laws.

LAWS:
- CANON-OUTCOME LAW: columns are exactly recovered, escalated, failed,
  in that order, always rendered.
- ORDER LAW: category rows in first-appearance order in the log.
- CELL LAW: cell = raw count; share = count / row_total x 100 rounded to
  1 decimal; row_total disclosed per row.
- RECOVERY LAW: recovery_rate_pct = recovered / row_total x 100 rounded to
  1 decimal; overall_recovery_pct = total recovered / total records;
  worst_category = lowest recovery_rate, ties -> first appearance.
- TOTAL ROW LAW: bold, last; per-column sums + overall recovery rate.
- JSON LAW: envelope dict with an ``errors`` list; every record a dict
  with string ``tool``/``category``/``outcome``; outcome in the canonical
  set (codes ``bad_json`` / ``bad_envelope`` / ``bad_record_N`` /
  ``bad_outcome_rec_N`` / ``empty``, N = 1-based record index -> rc 3,
  ``etm:`` prefix).
- PRINTABLE LAW: @media print rules + bordered table survive print.
- ZERO-CDN LAW: no ``http`` substring anywhere in the HTML.
- DARK-THEME LAW: bg #0d1117, panel #161b22, text #e6edf3, accent #58a6ff,
  worst #f85149, ok #3fb950.
- DETERMINISM LAW: byte-identical HTML; ``html_sha256`` in envelope.

CLI:

    python3 error_taxonomy_matrix.py errors.json \
        [--title TITLE] [--out FILE] [--json] [--quiet]

Exit codes: 0 success, 3 validation failure (messages prefixed ``etm:``).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys

SCHEMA = "l3-portfolio/error-taxonomy-matrix/v1"
DEFAULT_TITLE = "Synthetic tool-call error taxonomy"
OUTCOMES = ("recovered", "escalated", "failed")
BG = "#0d1117"
PANEL = "#161b22"
TEXT = "#e6edf3"
ACCENT = "#58a6ff"
WORST = "#f85149"
OK = "#3fb950"


def _fail(code: str) -> None:
    print(f"etm: {code}", file=sys.stderr)
    raise SystemExit(3)


def parse(text: str) -> list[dict]:
    try:
        doc = json.loads(text)
    except json.JSONDecodeError:
        _fail("bad_json")
    if not isinstance(doc, dict) or not isinstance(doc.get("errors"), list):
        _fail("bad_envelope")
    records = doc["errors"]
    out = []
    for i, rec in enumerate(records, start=1):
        if not isinstance(rec, dict) or not all(
            isinstance(rec.get(k), str) for k in ("tool", "category", "outcome")
        ):
            _fail(f"bad_record_{i}")
        if rec["outcome"] not in OUTCOMES:
            _fail(f"bad_outcome_rec_{i}")
        out.append(rec)
    if not out:
        _fail("empty")
    return out


def build_matrix(records: list[dict]) -> dict:
    order: list[str] = []
    counts: dict[str, dict[str, int]] = {}
    for rec in records:
        cat = rec["category"]
        if cat not in counts:
            counts[cat] = {o: 0 for o in OUTCOMES}
            order.append(cat)
        counts[cat][rec["outcome"]] += 1
    categories = []
    for cat in order:
        row = counts[cat]
        total = sum(row.values())
        categories.append({
            "category": cat,
            "counts": dict(row),
            "total": total,
            "recovery_rate_pct": round(row["recovered"] / total * 100, 1),
        })
    n = len(records)
    tot_rec = sum(c["counts"]["recovered"] for c in categories)
    worst = min(categories, key=lambda c: (c["recovery_rate_pct"],
                                           order.index(c["category"])))
    env = {
        "schema": SCHEMA,
        "census": {
            "records": n,
            "categories": len(categories),
            "tools": len({r["tool"] for r in records}),
        },
        "matrix": categories,
        "summary": {
            "total_records": n,
            "overall_recovery_pct": round(tot_rec / n * 100, 1),
            "worst_category": worst["category"],
            "worst_recovery_pct": worst["recovery_rate_pct"],
        },
    }
    return env


def _render(title: str, env: dict) -> str:
    s = env["summary"]
    head = (
        "<!doctype html>\n<html><head><meta charset=\"utf-8\">\n"
        f"<title>{title}</title>\n"
        f"<style>body{{background:{BG};color:{TEXT};font-family:monospace;"
        f"margin:16px}}h1{{font-size:16px}}p{{font-size:12px}}"
        "table{border-collapse:collapse;width:100%}"
        f"th,td{{border:1px solid {PANEL};padding:4px 8px;font-size:12px;"
        f"text-align:left}}th{{color:{ACCENT}}}"
        "td.num{text-align:right}"
        f"tr.total td{{font-weight:bold;border-top:2px solid {ACCENT}}}"
        f".worst{{color:{WORST};font-weight:bold}}"
        f".ok{{color:{OK}}}"
        "@media print{body{background:#fff;color:#000}"
        "th,td{border:1px solid #999}}"
        "</style>\n</head><body>\n"
    )
    lines = [
        head,
        f"<h1>{title}</h1>\n",
        f"<p>records: {s['total_records']} · categories: "
        f"{env['census']['categories']} · tools: {env['census']['tools']} · "
        f"overall recovery: <span class=\"ok\">"
        f"{s['overall_recovery_pct']}%</span> · worst category: "
        f"<span class=\"worst\">{s['worst_category']}</span> "
        f"({s['worst_recovery_pct']}%)</p>\n",
        "<table>\n<thead><tr><th>category</th>",
    ]
    for o in OUTCOMES:
        lines.append(f"<th>{o}</th>")
    lines.append("<th>total</th><th>recovery %</th></tr></thead>\n<tbody>\n")
    for cat in env["matrix"]:
        worst_cls = ' class="worst"' if cat["category"] == \
            s["worst_category"] else ""
        cells = f"<td{worst_cls}>{cat['category']}</td>"
        for o in OUTCOMES:
            c = cat["counts"][o]
            share = round(c / cat["total"] * 100, 1) if cat["total"] else 0.0
            cells += f'<td class="num">{c} ({share}%)</td>'
        cells += f'<td class="num">{cat["total"]}</td>'
        rate_cls = "num ok" if cat["recovery_rate_pct"] == 100.0 else "num"
        cells += f'<td class="{rate_cls}">{cat["recovery_rate_pct"]}%</td>'
        lines.append(f"<tr>{cells}</tr>\n")
    sums = {o: sum(c["counts"][o] for c in env["matrix"]) for o in OUTCOMES}
    total_cells = '<td class="num">TOTAL</td>'
    for o in OUTCOMES:
        total_cells += f'<td class="num">{sums[o]}</td>'
    total_cells += f'<td class="num">{s["total_records"]}</td>'
    total_cells += (f'<td class="num">{s["overall_recovery_pct"]}%</td>')
    lines.append(f'<tr class="total">{total_cells}</tr>\n')
    lines.append("</tbody>\n</table>\n</body></html>\n")
    return "".join(lines)


def run(text: str, title: str = DEFAULT_TITLE):
    records = parse(text)
    env = build_matrix(records)
    env["title"] = title
    html = _render(title, env)
    env["html_sha256"] = hashlib.sha256(html.encode("utf-8")).hexdigest()
    return env, html


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON error-log input")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--out", help="write the HTML matrix to this path")
    ap.add_argument("--json", action="store_true",
                    help="print JSON envelope to stdout")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress stdout report")
    args = ap.parse_args(argv)
    try:
        with open(args.input, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"etm: bad_input ({exc})", file=sys.stderr)
        return 3
    try:
        env, html = run(text, args.title)
    except SystemExit as exc:
        return int(exc.code)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(html)
    if args.json:
        print(json.dumps(env, indent=1, sort_keys=True))
    elif not args.quiet:
        print(html, end="")
    if args.out and not args.quiet:
        print(
            f"etm: wrote {args.out} (sha256 {env['html_sha256'][:12]})",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
