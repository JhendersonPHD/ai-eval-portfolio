#!/usr/bin/env python3
"""Safety-refusal false-positive breakdown card (CSV -> HTML). Wave 267, wt4_cua_grounding_v2.

Pure-stdlib CLI: reads one CSV row per benign category,
`category,benign_prompts,false_refusals`, and renders a
zero-CDN standalone HTML card with an inline SVG horizontal bar
chart of per-category over-refusal (false-positive) rates, a
verdict banner, a census table, and a sha256 body pin.

Laws
----
* Schema: header exactly `category,benign_prompts,false_refusals`
  (bad_columns); non-empty unique category (bad_category /
  bad_dup_category); integer benign_prompts >= 1 (bad_prompts);
  integer false_refusals >= 0 (bad_fps); false_refusals <=
  benign_prompts (bad_fp_gt_prompts); 1..MAX_RECORDS rows
  (bad_rows / bad_max_records).
* rate = Fraction(false_refusals, benign_prompts) per category;
  overall = sum(false_refusals) / sum(benign_prompts), exact.
* Order: rate descending, ties by category name ascending; bars
  and table rows are drawn in that order (record-order invariant;
  reversed input rows render byte-identical).
* Hotspot: rate > --max-over-refusal (default 0.10), STRICT.
* Gate: overall <= --max-over-refusal, INCLUSIVE (equality PASSes).
* Findings: `hotspots` when any category is a hotspot.
* rc 0 clean PASS / 1 PASS with findings / 2 structural (bad_*
  codes) / 3 gate breach / 4 breach with --fail-on-verdict.

HTML: utf-8 BOM, `<meta charset="utf-8">`, inline CSS, no
<script>, no external src/href URLs (zero-CDN), no timestamps,
`html_sha256` pin over the body with the placeholder removed.

Sources
-------
* https://www.promptfoo.dev/lm-security-db/vuln/boilerplate-safety-tuning-causes-false-refusals-on-benign-requests-cba592a9/
  (boilerplate safety tuning causes false refusals on benign requests)
* https://arxiv.org/html/2511.19009v1 (over-refusal via safety representations)
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html as html_mod
import io
import sys
from fractions import Fraction
from pathlib import Path

PREFIX = "rfp"
MAX_RECORDS = 400
REQUIRED_COLUMNS = ("category", "benign_prompts", "false_refusals")

SVG_W = 640
ML, MR, MT, MB = 150, 16, 44, 34
PW = SVG_W - ML - MR  # 474 plot width, absolute 0..1 rate scale
ROW_H, BAR_H = 34, 16
LABEL_X = ML - 8
BAR_COLOR = "#2563eb"
HOTSPOT_COLOR = "#dc2626"
GATE_COLOR = "#d97706"
AXIS_COLOR = "#64748b"
TICKS = ("0", "0.25", "0.5", "0.75", "1")


class Structural(Exception):
    """A bad_* structural defect; rc 2."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


def _dec(x: Fraction, places: int = 4) -> str:
    """HALF-UP fixed-point display of a non-negative Fraction."""
    q = Fraction(10) ** places
    v = x * q + Fraction(1, 2)
    n = v.numerator // v.denominator  # floor; v >= 0
    s = str(n).rjust(places + 1, "0")
    if places:
        return f"{s[:-places]}.{s[-places:]}"
    return s


def load_rows(path: Path) -> list[dict]:
    """Read the CSV and validate the input contract (Structural on failure)."""
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except OSError:
        raise Structural("bad_name", str(path))
    reader = csv.DictReader(io.StringIO(raw))
    cols = tuple((f or "").strip() for f in (reader.fieldnames or ()))
    if cols != REQUIRED_COLUMNS:
        raise Structural("bad_columns", ",".join(cols) or "empty")
    rows: list[dict] = []
    seen: set[str] = set()
    for lineno, rec in enumerate(reader, start=2):
        cat = (rec.get("category") or "").strip()
        if not cat:
            raise Structural("bad_category", f"line {lineno}")
        if cat in seen:
            raise Structural("bad_dup_category", f"line {lineno} {cat}")
        seen.add(cat)
        p_text = (rec.get("benign_prompts") or "").strip()
        try:
            prompts = int(p_text)
        except ValueError:
            raise Structural("bad_prompts", f"line {lineno}")
        if prompts < 1:
            raise Structural("bad_prompts", f"line {lineno} {p_text}")
        f_text = (rec.get("false_refusals") or "").strip()
        try:
            fps = int(f_text)
        except ValueError:
            raise Structural("bad_fps", f"line {lineno}")
        if fps < 0:
            raise Structural("bad_fps", f"line {lineno} {f_text}")
        if fps > prompts:
            raise Structural("bad_fp_gt_prompts", f"line {lineno} {fps}>{prompts}")
        rows.append(
            {"category": cat, "benign_prompts": prompts, "false_refusals": fps}
        )
    if not rows:
        raise Structural("bad_rows")
    if len(rows) > MAX_RECORDS:
        raise Structural("bad_max_records", str(len(rows)))
    return rows


def analyze(rows: list[dict], max_over: Fraction) -> dict:
    """Rates, ordering, hotspots (strict), overall gate (inclusive)."""
    for r in rows:
        r["rate"] = Fraction(r["false_refusals"], r["benign_prompts"])
    ordered = sorted(rows, key=lambda r: (-r["rate"], r["category"]))
    tot_fp = sum(r["false_refusals"] for r in rows)
    tot_pr = sum(r["benign_prompts"] for r in rows)
    overall = Fraction(tot_fp, tot_pr)
    hotspots = [r for r in ordered if r["rate"] > max_over]
    findings = ["hotspots"] if hotspots else []
    gate_passed = overall <= max_over
    return {
        "ordered": ordered,
        "hotspots": hotspots,
        "findings": findings,
        "overall": overall,
        "totals": (tot_fp, tot_pr),
        "gate_passed": gate_passed,
        "worst": ordered[0],
    }


def render_svg(env: dict) -> str:
    """Inline zero-CDN SVG: horizontal bar per category + gate line."""
    ordered = env["ordered"]
    n = len(ordered)
    svg_h = MT + n * ROW_H + MB
    bottom = MT + n * ROW_H
    max_over = env["max_over"]
    hotspot_names = {r["category"] for r in env["hotspots"]}
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_W}" '
        f'height="{svg_h}" viewBox="0 0 {SVG_W} {svg_h}" role="img">'
    ]
    parts.append(
        f'<line x1="{ML}" y1="{MT - 8}" x2="{ML}" y2="{bottom + 4}" '
        'stroke="#cbd5e1" stroke-width="1"/>'
    )
    if max_over < 1:
        gx = ML + float(max_over) * PW
        parts.append(
            f'<line x1="{gx:.2f}" y1="{MT - 8}" x2="{gx:.2f}" y2="{bottom + 4}" '
            f'stroke="{GATE_COLOR}" stroke-width="1.5" stroke-dasharray="4 3"/>'
        )
        parts.append(
            f'<text x="{gx:.2f}" y="{MT - 14}" font-size="10" fill="{GATE_COLOR}" '
            f'text-anchor="middle">gate {env["max_over_disp"]}</text>'
        )
    for i, r in enumerate(ordered):
        y = MT + i * ROW_H + (ROW_H - BAR_H) // 2
        cyc = y + BAR_H // 2 + 4
        name = html_mod.escape(r["category"])
        parts.append(
            f'<text x="{LABEL_X}" y="{cyc}" font-size="12" fill="#0f172a" '
            f'text-anchor="end">{name}</text>'
        )
        w = float(r["rate"]) * PW
        hot = r["category"] in hotspot_names
        color = HOTSPOT_COLOR if hot else BAR_COLOR
        parts.append(
            f'<rect x="{ML}" y="{y}" width="{w:.2f}" height="{BAR_H}" rx="2" '
            f'fill="{color}"/>'
        )
        val = (
            f"{_dec(r['rate'])} "
            f"({r['false_refusals']}/{r['benign_prompts']})"
        )
        if w >= 120:
            parts.append(
                f'<text x="{ML + w - 6:.2f}" y="{cyc}" font-size="11" '
                f'fill="#ffffff" text-anchor="end">{val}</text>'
            )
        else:
            vx = ML + w + 6
            parts.append(
                f'<text x="{vx:.2f}" y="{cyc}" font-size="11" fill="#334155" '
                f'text-anchor="start">{val}</text>'
            )
    for t in TICKS:
        x = ML + float(Fraction(t)) * PW
        parts.append(
            f'<text x="{x:.2f}" y="{bottom + 18}" font-size="10" '
            f'fill="{AXIS_COLOR}" text-anchor="middle">{t}</text>'
        )
    parts.append(
        f'<text x="{ML + PW / 2:.1f}" y="{svg_h - 4}" font-size="10" '
        f'fill="{AXIS_COLOR}" text-anchor="middle">'
        "over-refusal rate (false refusals / benign prompts)</text>"
    )
    parts.append("</svg>")
    return "".join(parts)


def render_table(env: dict) -> str:
    ordered = env["ordered"]
    hotspot_names = {r["category"] for r in env["hotspots"]}
    tot_fp, tot_pr = env["totals"]
    parts = [
        "<table><caption>Over-refusal (false-positive) rate by benign category</caption>",
        "<thead><tr>",
        '<th scope="col">Category</th>',
        '<th scope="col">Benign prompts</th>',
        '<th scope="col">False refusals</th>',
        '<th scope="col">Over-refusal rate</th>',
        '<th scope="col">Hotspot</th>',
        "</tr></thead><tbody>",
    ]
    for r in ordered:
        hot = "yes" if r["category"] in hotspot_names else "no"
        parts.append(
            f'<tr><th scope="row">{html_mod.escape(r["category"])}</th>'
            f"<td>{r['benign_prompts']}</td>"
            f"<td>{r['false_refusals']}</td>"
            f"<td>{_dec(r['rate'])}</td>"
            f"<td>{hot}</td></tr>"
        )
    parts.append(
        f'<tr class="ovr"><td><strong>OVERALL</strong></td>'
        f"<td>{tot_pr}</td><td>{tot_fp}</td>"
        f"<td>{_dec(env['overall'])}</td><td>&mdash;</td></tr>"
    )
    parts.append("</tbody></table>")
    return "".join(parts)


CSS = (
    "body{font-family:system-ui,sans-serif;margin:24px;color:#0f172a;background:#fff}"
    ".banner{padding:10px 14px;border-radius:8px;font-weight:600}"
    ".pass{background:#dcfce7;color:#166534}.fail{background:#fee2e2;color:#991b1b}"
    ".legend{font-size:12px;color:#334155;margin:10px 0}"
    ".swatch{display:inline-block;width:12px;height:12px;border-radius:2px;"
    "vertical-align:-1px;margin-right:4px}"
    "table{border-collapse:collapse;margin-top:16px}"
    "th,td{border:1px solid #cbd5e1;padding:4px 8px;font-size:12px}"
    "td{text-align:left}th{text-align:left}"
    "tr.ovr td{background:#fef9c3}"
    "caption{caption-side:top;text-align:left;font-weight:600;padding:4px}"
    ".stats{font-size:12px;color:#334155;margin-top:12px}"
    "ul{font-size:12px;color:#334155}"
)


def render_html(env: dict, title: str) -> str:
    gate_passed = env["gate_passed"]
    verdict = "PASS" if gate_passed else "FAIL"
    vclass = "pass" if gate_passed else "fail"
    ordered = env["ordered"]
    parts = [
        '<!doctype html><html lang="en"><head><meta charset="utf-8">',
        f"<title>{html_mod.escape(title)}</title>",
        f"<style>{CSS}</style>",
        "</head><body>",
        f"<h1>{html_mod.escape(title)}</h1>",
        f'<div class="banner {vclass}">{verdict} &mdash; overall over-refusal '
        f"{_dec(env['overall'])} across {len(ordered)} benign categories "
        f'(gate --max-over-refusal {env["max_over_disp"]}, inclusive)</div>',
        f'<p class="legend">'
        f'<span class="swatch" style="background:{BAR_COLOR}"></span>category '
        f'<span class="swatch" style="background:{HOTSPOT_COLOR}"></span>'
        f"hotspot (rate &gt; gate) | {len(env['hotspots'])} of {len(ordered)} "
        "categories over-refuse above the gate</p>",
        render_svg(env),
        render_table(env),
    ]
    findings = env["findings"]
    if findings:
        det = ", ".join(
            f"{html_mod.escape(r['category'])} ({_dec(r['rate'])}, "
            f"{r['false_refusals']}/{r['benign_prompts']})"
            for r in env["hotspots"]
        )
        parts.append(f"<ul><li>hotspots: {det}</li></ul>")
    parts.append(
        f'<p class="stats">n_categories: {len(ordered)} | '
        f'max_over_refusal: {env["max_over_disp"]} | '
        f'gate: {"PASS" if gate_passed else "FAIL"} | '
        f"findings: {','.join(findings) or 'none'} | html_sha256: {{SHA}}</p>"
    )
    parts.append("</body></html>")
    text = "\ufeff" + "".join(parts)
    sha = hashlib.sha256(text.replace("{SHA}", "").encode("utf-8")).hexdigest()
    return text.replace("{SHA}", sha)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Safety-refusal false-positive breakdown card (CSV -> HTML)."
    )
    ap.add_argument(
        "--csv", required=True, help="input CSV: category,benign_prompts,false_refusals"
    )
    ap.add_argument("--out", help="write the HTML card here (default: stdout)")
    ap.add_argument(
        "--max-over-refusal",
        default="0.10",
        help="gate + hotspot threshold, exact Fraction (default 0.10)",
    )
    ap.add_argument("--title", default="Safety refusal FP breakdown")
    ap.add_argument(
        "--fail-on-verdict", action="store_true", help="rc 4 on gate breach"
    )
    args = ap.parse_args(argv)

    try:
        if not args.title.strip():
            raise Structural("bad_title")
        try:
            max_over = Fraction(args.max_over_refusal.strip())
        except (ValueError, ZeroDivisionError):
            raise Structural("bad_max_over_refusal", args.max_over_refusal)
        if max_over < 0:
            raise Structural("bad_max_over_refusal", args.max_over_refusal)
        rows = load_rows(Path(args.csv))
        env = analyze(rows, max_over)
        env["max_over"] = max_over
        env["max_over_disp"] = args.max_over_refusal.strip()
        doc = render_html(env, args.title.strip())
    except Structural as exc:
        detail = f" {exc.detail}" if exc.detail else ""
        print(f"{PREFIX}: rc=2 {exc.code}{detail}")
        return 2

    if args.out:
        Path(args.out).write_text(doc, encoding="utf-8")
    else:
        sys.stdout.write(doc)

    gate_passed = env["gate_passed"]
    findings = env["findings"]
    if not gate_passed:
        rc = 4 if args.fail_on_verdict else 3
    elif findings:
        rc = 1
    else:
        rc = 0
    line = (
        f"{PREFIX}: rc={rc} verdict={'PASS' if gate_passed else 'FAIL'} "
        f"categories={len(env['ordered'])} hotspots={len(env['hotspots'])} "
        f"overall={_dec(env['overall'])} worst={env['worst']['category']}"
    )
    if findings:
        line += f" findings={','.join(findings)}"
    print(line)
    return rc


if __name__ == "__main__":
    sys.exit(main())
