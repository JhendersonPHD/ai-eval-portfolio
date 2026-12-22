#!/usr/bin/env python3
"""RAG chunk-overlap recall curve card (CSV -> HTML). Wave 264, wt4_cua_grounding_v2.

Pure-stdlib CLI. Reads a CSV of synthetic chunking configs —
columns ``chunk_size,overlap,recall_at_k,token_cost`` — and renders a
zero-CDN HTML card: verdict banner, inline-SVG recall-vs-overlap
diagram (one polyline + circles per chunk_size group, perfect-diagonal
axes, accessible ``role=img`` + title/desc + aria-labelledby), and a
table twin (caption, scope=col headers, scope=row config cells, BEST
summary row). Exact-Fraction recall-per-1k-tokens efficiency metric.
Best-config law: max recall, tie-break min token_cost then
(chunk_size, overlap). Gate: ``--min-recall`` (default 0.80) — best
recall below it is a strict breach.

Findings (advisory): ``zero_overlap`` (any overlap == 0),
``flat_recall`` (all recalls equal), ``duplicate_config`` (same
(chunk_size, overlap) twice).

rc: 0 PASS / 1 advisory (findings only) / 2 structural (bad_* codes) /
3 gate breach / 4 breach + ``--fail-on-verdict``.

Report line:
``rcc: rc=N verdict=PASS|FAIL configs=N best=CS/OV recall=X cost=Y [findings=...]``

Determinism: utf-8-sig BOM, no timestamps, record-order invariant
(rows are sorted by (chunk_size, overlap) before rendering); the
``html_sha256`` stat pins the card body with the placeholder
blanked, so two runs are byte-identical.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import sys
from fractions import Fraction
from pathlib import Path

PREFIX = "rcc"
MAX_ROWS = 400
REQUIRED_COLUMNS = ("chunk_size", "overlap", "recall_at_k", "token_cost")

SVG_W, SVG_H = 640, 420
ML, MR, MT, MB = 64, 16, 24, 48
PW = SVG_W - ML - MR   # 560 plot width
PH = SVG_H - MT - MB   # 348 plot height
BOTTOM = MT + PH       # 372
RIGHT = ML + PW        # 624
PALETTE = ("#2563eb", "#d97706", "#059669", "#dc2626", "#7c3aed", "#0891b2")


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


def _cost_disp(x: Fraction) -> str:
    return str(x.numerator) if x.denominator == 1 else _dec(x)


def _frac(text: str) -> Fraction:
    return Fraction(text.strip())


def load_rows(path: Path) -> list[dict]:
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except OSError:
        raise Structural("bad_name", str(path))
    reader = csv.DictReader(raw.splitlines())
    if reader.fieldnames is None:
        raise Structural("bad_header", "empty file")
    missing = [c for c in REQUIRED_COLUMNS if c not in reader.fieldnames]
    if missing:
        raise Structural("bad_header", ",".join(missing))
    rows: list[dict] = []
    for lineno, rec in enumerate(reader, start=2):
        def _int(col: str) -> int:
            try:
                return int((rec[col] or "").strip())
            except ValueError:
                raise Structural(f"bad_{col}", f"line {lineno}")

        def _frac_col(col: str) -> Fraction:
            try:
                return _frac(rec[col] or "")
            except (ValueError, ZeroDivisionError):
                raise Structural(f"bad_{col}", f"line {lineno}")

        chunk_size = _int("chunk_size")
        if chunk_size < 1:
            raise Structural("bad_chunk_size", f"line {lineno}")
        overlap = _int("overlap")
        if overlap < 0:
            raise Structural("bad_overlap", f"line {lineno}")
        if overlap >= chunk_size:
            raise Structural("bad_overlap_range", f"line {lineno}")
        recall = _frac_col("recall_at_k")
        if not (Fraction(0) <= recall <= Fraction(1)):
            raise Structural("bad_recall", f"line {lineno}")
        cost = _frac_col("token_cost")
        if cost < 0:
            raise Structural("bad_cost", f"line {lineno}")
        rows.append(
            {
                "chunk_size": chunk_size,
                "overlap": overlap,
                "recall_at_k": recall,
                "token_cost": cost,
            }
        )
    if not rows:
        raise Structural("bad_rows")
    if len(rows) > MAX_ROWS:
        raise Structural("bad_max_rows", str(len(rows)))
    return rows


def eff_of(c: dict) -> Fraction | None:
    """Recall per 1k tokens; None when token_cost is 0."""
    if c["token_cost"] > 0:
        return c["recall_at_k"] * 1000 / c["token_cost"]
    return None


def analyze(rows: list[dict]) -> tuple[list[dict], list[str], dict]:
    configs = sorted(rows, key=lambda r: (r["chunk_size"], r["overlap"]))
    findings: list[str] = []
    if any(c["overlap"] == 0 for c in configs):
        findings.append("zero_overlap")
    if len({c["recall_at_k"] for c in configs}) == 1:
        findings.append("flat_recall")
    seen: set[tuple[int, int]] = set()
    for c in configs:
        key = (c["chunk_size"], c["overlap"])
        if key in seen:
            findings.append("duplicate_config")
            break
        seen.add(key)
    best = min(
        configs,
        key=lambda c: (-c["recall_at_k"], c["token_cost"], c["chunk_size"], c["overlap"]),
    )
    return configs, sorted(findings), dict(best)


def render_svg(configs: list[dict], top_k: int) -> str:
    overlaps = sorted({c["overlap"] for c in configs})
    max_ov = max(overlaps)

    def px(ov: int) -> float:
        return ML + (PW * ov / max_ov) if max_ov > 0 else ML + PW / 2.0

    def py(r: Fraction) -> float:
        return BOTTOM - PH * r

    groups = sorted({c["chunk_size"] for c in configs})
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_W}" height="{SVG_H}" '
        f'viewBox="0 0 {SVG_W} {SVG_H}" role="img" aria-labelledby="rcc-t rcc-d">',
        '<title id="rcc-t">Recall versus chunk overlap by chunk size</title>',
        '<desc id="rcc-d">Zero-CDN diagram: one polyline per chunk size plotting '
        f"recall@{top_k} (vertical, 0 to 1) against chunk overlap in tokens "
        "(horizontal).</desc>",
        f'<line x1="{ML}" y1="{BOTTOM}" x2="{RIGHT}" y2="{BOTTOM}" '
        'stroke="#334155" stroke-width="1"/>',
        f'<line x1="{ML}" y1="{MT}" x2="{ML}" y2="{BOTTOM}" '
        'stroke="#334155" stroke-width="1"/>',
    ]
    for frac, lab in (
        (Fraction(0), "0"),
        (Fraction(1, 4), ".25"),
        (Fraction(1, 2), ".50"),
        (Fraction(3, 4), ".75"),
        (Fraction(1), "1"),
    ):
        y = py(frac)
        parts.append(
            f'<line x1="{ML - 4}" y1="{y:.1f}" x2="{ML}" y2="{y:.1f}" stroke="#334155"/>'
        )
        parts.append(
            f'<text x="{ML - 8}" y="{y + 3:.1f}" text-anchor="end" font-size="9" '
            f'fill="#334155">{lab}</text>'
        )
    for ov in overlaps:
        x = px(ov)
        parts.append(
            f'<line x1="{x:.1f}" y1="{BOTTOM}" x2="{x:.1f}" y2="{BOTTOM + 4}" '
            'stroke="#334155"/>'
        )
        parts.append(
            f'<text x="{x:.1f}" y="{BOTTOM + 16}" text-anchor="middle" '
            f'font-size="9" fill="#334155">{ov}</text>'
        )
    mid_x = (ML + RIGHT) / 2.0
    mid_y = (MT + BOTTOM) / 2.0
    parts.append(
        f'<text x="{mid_x:.1f}" y="{SVG_H - 8}" text-anchor="middle" font-size="10" '
        'fill="#0f172a">overlap (tokens)</text>'
    )
    parts.append(
        f'<text x="12" y="{mid_y:.1f}" text-anchor="middle" font-size="10" '
        'fill="#0f172a" transform="rotate(-90 12 '
        f'{mid_y:.1f})">recall@{top_k}</text>'
    )
    for gi, cs in enumerate(groups):
        color = PALETTE[gi % len(PALETTE)]
        pts = sorted(
            ((px(c["overlap"]), py(c["recall_at_k"])) for c in configs if c["chunk_size"] == cs),
            key=lambda p: p[0],
        )
        poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        parts.append(
            f'<polyline points="{poly}" fill="none" stroke="{color}" stroke-width="2"/>'
        )
        for x, y in pts:
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{color}"/>')
        ly = MT + 12 + gi * 14
        parts.append(f'<rect x="{RIGHT - 84}" y="{ly - 8}" width="10" height="10" fill="{color}"/>')
        parts.append(
            f'<text x="{RIGHT - 70}" y="{ly}" font-size="10" fill="#0f172a">chunk={cs}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def render_table(configs: list[dict], best: dict, top_k: int) -> str:
    parts = [
        "<table><caption>Recall@k and token cost per chunking config</caption>",
        "<thead><tr>",
        '<th scope="col">Chunk size</th>',
        '<th scope="col">Overlap</th>',
        f'<th scope="col">Recall@{top_k}</th>',
        '<th scope="col">Token cost</th>',
        '<th scope="col">Recall per 1k tokens</th>',
        "</tr></thead><tbody>",
    ]
    for c in configs:
        eff = eff_of(c)
        parts.append(
            f'<tr><th scope="row">{c["chunk_size"]} / {c["overlap"]}</th>'
            f"<td>{_dec(c['recall_at_k'])}</td>"
            f"<td>{_cost_disp(c['token_cost'])}</td>"
            f"<td>{_dec(eff) if eff is not None else 'n/a'}</td></tr>"
        )
    best_eff = eff_of(best)
    parts.append(
        f'<tr class="best"><td><strong>BEST</strong></td>'
        f'<td>{best["chunk_size"]} / {best["overlap"]}</td>'
        f"<td>{_dec(best['recall_at_k'])}</td>"
        f"<td>{_cost_disp(best['token_cost'])}</td>"
        f"<td>{_dec(best_eff) if best_eff is not None else 'n/a'}</td></tr>"
    )
    parts.append("</tbody></table>")
    return "".join(parts)


def render_html(
    configs: list[dict],
    best: dict,
    findings: list[str],
    gate_passed: bool,
    min_recall: Fraction,
    top_k: int,
    title: str,
) -> str:
    verdict = "PASS" if gate_passed else "FAIL"
    vclass = "pass" if gate_passed else "fail"
    parts = [
        '<!doctype html><html lang="en"><head><meta charset="utf-8">',
        f"<title>{title}</title>",
        "<style>body{font-family:system-ui,sans-serif;margin:24px;color:#0f172a;background:#fff}"
        ".banner{padding:10px 14px;border-radius:8px;font-weight:600}"
        ".pass{background:#dcfce7;color:#166534}.fail{background:#fee2e2;color:#991b1b}"
        "table{border-collapse:collapse;margin-top:16px}"
        "th,td{border:1px solid #cbd5e1;padding:4px 8px;font-size:12px}"
        "td{text-align:right}th{text-align:left}"
        'tr.best td{background:#fef9c3}'
        "caption{caption-side:top;text-align:left;font-weight:600;padding:4px}"
        ".stats{font-size:12px;color:#334155;margin-top:12px}"
        "ul{font-size:12px;color:#334155}</style>",
        "</head><body>",
        f"<h1>{title}</h1>",
        f'<div class="banner {vclass}">{verdict} &mdash; best config chunk '
        f'{best["chunk_size"]} / overlap {best["overlap"]} at recall '
        f"{_dec(best['recall_at_k'])} (gate --min-recall {_dec(min_recall)}, top-k {top_k})</div>",
        render_svg(configs, top_k),
        render_table(configs, best, top_k),
    ]
    if findings:
        parts.append("<ul>" + "".join(f"<li>{f}</li>" for f in findings) + "</ul>")
    parts.append(
        f'<p class="stats">n_configs: {len(configs)} | top_k: {top_k} | '
        f"min_recall: {_dec(min_recall)} | "
        f'gate: {"PASS" if gate_passed else "FAIL"} | '
        f"findings: {','.join(findings) or 'none'} | html_sha256: {{SHA}}</p>"
    )
    parts.append("</body></html>")
    text = "\ufeff" + "".join(parts)
    sha = hashlib.sha256(text.replace("{SHA}", "").encode("utf-8")).hexdigest()
    return text.replace("{SHA}", sha)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="RAG chunk-overlap recall curve card (CSV -> HTML)."
    )
    ap.add_argument("--csv", required=True, help="input CSV of chunking configs")
    ap.add_argument("--out", help="write the HTML card here (default: stdout)")
    ap.add_argument("--top-k", default="5", help="k for the recall@k label (default 5)")
    ap.add_argument("--min-recall", default="0.80", help="gate: best recall below fails (default 0.80)")
    ap.add_argument("--title", default="RAG chunk-overlap recall curve")
    ap.add_argument("--fail-on-verdict", action="store_true", help="rc 4 on gate breach")
    args = ap.parse_args(argv)

    try:
        if not args.title.strip():
            raise Structural("bad_title")
        try:
            top_k = int(args.top_k.strip())
        except ValueError:
            raise Structural("bad_top_k", args.top_k)
        if top_k < 1:
            raise Structural("bad_top_k", args.top_k)
        try:
            min_recall = _frac(args.min_recall)
        except (ValueError, ZeroDivisionError):
            raise Structural("bad_min_recall", args.min_recall)
        if min_recall < 0:
            raise Structural("bad_min_recall", args.min_recall)
        rows = load_rows(Path(args.csv))
        configs, findings, best = analyze(rows)
        gate_passed = best["recall_at_k"] >= min_recall
        html = render_html(configs, best, findings, gate_passed, min_recall, top_k, args.title.strip())
    except Structural as exc:
        detail = f" {exc.detail}" if exc.detail else ""
        print(f"{PREFIX}: rc=2 {exc.code}{detail}")
        return 2

    if args.out:
        Path(args.out).write_text(html, encoding="utf-8")
    else:
        sys.stdout.write(html)

    if not gate_passed:
        rc = 4 if args.fail_on_verdict else 3
    elif findings:
        rc = 1
    else:
        rc = 0
    line = (
        f"{PREFIX}: rc={rc} verdict={'PASS' if gate_passed else 'FAIL'} "
        f"configs={len(configs)} best={best['chunk_size']}/{best['overlap']} "
        f"recall={_dec(best['recall_at_k'])} cost={_cost_disp(best['token_cost'])}"
    )
    if findings:
        line += f" findings={','.join(findings)}"
    print(line)
    return rc


if __name__ == "__main__":
    sys.exit(main())
