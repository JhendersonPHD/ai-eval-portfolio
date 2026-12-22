#!/usr/bin/env python3
"""grounding_iou_calibration_curve_html — JSON->HTML grounding IoU calibration curve card.

Reads a single JSON object {"records": [{"id", "confidence", "iou"}, ...]} of synthetic
UI grounding predictions. A click is CORRECT when iou >= --iou-threshold (inclusive,
default 0.50). Predictions are bucketed into equal-width confidence bins
(--bin-width, default 0.10 -> 10 bins; last bin clamped so confidence 1.0 lands in it;
n_bins = ceil(1/bin_width) per Guo et al. 2017 "interval bins of size 1/M").

Per bin: n, correct, mean confidence, empirical click accuracy, weight n/N and
gap = |accuracy - mean confidence| — all exact Fractions, displayed HALF-UP 4-decimal.

ECE  = sum_b (n_b / N) * |acc_b - conf_b|          (Guo et al. 2017, PMLR v70 guo17a)
MCE  = max over non-empty bins of |acc_b - conf_b|
Gate: ECE <= --max-ece (default 0.05, INCLUSIVE pass; strict breach fails).

Emits a zero-CDN inline-SVG reliability-diagram card (role=img + title/desc +
aria-labelledby; diagonal = perfect calibration; one point per non-empty bin) plus a
table twin (caption, scope=col headers, scope=row bin labels, TOTAL row). Deterministic:
no timestamps, record-order invariant, utf-8-sig tolerant, html_sha256 in the envelope.

Exit codes: 0 pass | 1 pass-with-findings | 2 structural (bad_* code) |
3 gate fail | 4 --fail-on-verdict on a failing gate.
Findings: boundary_iou (records with iou exactly == threshold) | single_bin
(only one non-empty bin; ECE then degenerate).

STDERR report line (all non-structural runs):
  gbc: rc=<n> verdict=CALIBRATION (PASS|FAIL) records=<n> bins=<n> ece=<0.xxxx>
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
from fractions import Fraction

SCHEMA = "l3-portfolio/grounding-iou-calibration/v1"
GENERATOR = "grounding_iou_calibration_curve_html"
PREFIX = "gbc"
MAX_RECORDS = 400
DEFAULT_BIN_WIDTH = Fraction(10, 100)  # 0.10 -> 10 bins (Guo-style equal-width)
DEFAULT_IOU_THRESHOLD = Fraction(50, 100)  # 0.50, inclusive
DEFAULT_MAX_ECE = Fraction(5, 100)  # 0.05, inclusive pass
DEFAULT_TITLE = "Grounding IoU calibration curve"

_DEC_RE = re.compile(r"^-?\d+(?:\.\d+)?$")

# SVG geometry (data units 0..1 mapped into the plot box).
SVG_W, SVG_H = 640, 420
ML, MR, MT, MB = 64, 16, 24, 48
PW = SVG_W - ML - MR  # 560
PH = SVG_H - MT - MB  # 348
BOTTOM = SVG_H - MB  # 372
RIGHT = ML + PW  # 624


class Structural(Exception):
    """rc-2 failure with a bad_* code."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


def _frac(text: str, code: str) -> Fraction:
    s = text.strip()
    if not _DEC_RE.match(s):
        raise Structural(code, text)
    return Fraction(s)


def _dec(value: object, code: str) -> Fraction:
    """Accept JSON numbers or numeric strings; reject bools/exponents/NaN-ish."""
    if isinstance(value, bool) or value is None:
        raise Structural(code, repr(value))
    if isinstance(value, (int, float)):
        value = str(value)
    if not isinstance(value, str):
        raise Structural(code, repr(value))
    return _frac(value, code)


def _fixed4(fr: Fraction) -> str:
    """HALF-UP 4-decimal display of an exact Fraction; '-' prefix for negatives."""
    neg = fr < 0
    scaled = abs(fr) * 10000
    whole, rem = divmod(scaled.numerator, scaled.denominator)
    if rem * 2 >= scaled.denominator:
        whole += 1
    digits = str(whole).rjust(5, "0")
    out = f"{digits[:-4]}.{digits[-4:]}"
    return ("-" + out) if neg else out


def _n_bins(width: Fraction) -> int:
    """ceil(1/width) — number of equal-width bins covering [0, 1]."""
    return -(Fraction(-1) // width)


def _bin_of(conf: Fraction, width: Fraction, nb: int) -> int:
    """floor(conf/width), clamped into [0, nb-1] so conf==1.0 lands in the last bin."""
    idx = conf // width
    return max(0, min(int(idx), nb - 1))


def load_records(path: str) -> list[dict]:
    if not path.lower().endswith(".json"):
        raise Structural("bad_name", path)
    try:
        with open(path, encoding="utf-8-sig") as fh:
            raw = fh.read()
    except OSError:
        raise Structural("bad_name", path)
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        raise Structural("bad_json", path)
    if not isinstance(obj, dict) or not isinstance(obj.get("records"), list):
        raise Structural("bad_records", path)
    records: list[dict] = []
    seen: set[str] = set()
    for lineno, rec in enumerate(obj["records"], 1):
        if not isinstance(rec, dict):
            raise Structural("bad_record", f"line {lineno}")
        item_id = rec.get("id")
        if not isinstance(item_id, str) or not item_id.strip():
            raise Structural("bad_id", f"line {lineno}")
        if item_id in seen:
            raise Structural("bad_id", f"duplicate {item_id!r}")
        seen.add(item_id)
        try:
            conf = _dec(rec.get("confidence"), "bad_confidence")
        except Structural as exc:
            raise Structural("bad_confidence", f"line {lineno} {exc.detail}") from exc
        try:
            iou = _dec(rec.get("iou"), "bad_iou")
        except Structural as exc:
            raise Structural("bad_iou", f"line {lineno} {exc.detail}") from exc
        if conf < 0 or conf > 1:
            raise Structural("bad_confidence", f"line {lineno} {rec.get('confidence')!r}")
        if iou < 0 or iou > 1:
            raise Structural("bad_iou", f"line {lineno} {rec.get('iou')!r}")
        records.append({"id": item_id, "confidence": conf, "iou": iou})
    if not records:
        raise Structural("empty", path)
    if len(records) > MAX_RECORDS:
        raise Structural("bad_max_records", f"{len(records)} > {MAX_RECORDS}")
    return records


def compute(records: list[dict], width: Fraction, threshold: Fraction) -> dict:
    nb = _n_bins(width)
    n = len(records)
    bins = [
        {"bin_index": i, "n": 0, "correct": 0, "conf_sum": Fraction(0)}
        for i in range(nb)
    ]
    boundary = 0
    for rec in records:
        b = bins[_bin_of(rec["confidence"], width, nb)]
        b["n"] += 1
        b["conf_sum"] += rec["confidence"]
        if rec["iou"] >= threshold:
            b["correct"] += 1
        if rec["iou"] == threshold:
            boundary += 1
    total_correct = sum(b["correct"] for b in bins)
    out_bins = []
    ece = Fraction(0)
    mce = Fraction(0)
    non_empty = 0
    for b in bins:
        i = b["bin_index"]
        lo = Fraction(i) * width
        hi = min(Fraction(i + 1) * width, Fraction(1))
        if b["n"]:
            non_empty += 1
            mean_conf = b["conf_sum"] / b["n"]
            acc = Fraction(b["correct"], b["n"])
            weight = Fraction(b["n"], n)
            gap = abs(acc - mean_conf)
            ece += weight * gap
            mce = max(mce, gap)
        else:
            mean_conf = Fraction(0)
            acc = Fraction(0)
            weight = Fraction(0)
            gap = Fraction(0)
        out_bins.append(
            {
                "bin_index": i,
                "lo": _fixed4(lo),
                "hi": _fixed4(hi),
                "n": b["n"],
                "correct": b["correct"],
                "mean_confidence": _fixed4(mean_conf),
                "accuracy": _fixed4(acc),
                "weight": _fixed4(weight),
                "gap": _fixed4(gap),
            }
        )
    findings = []
    if non_empty == 1:
        findings.append("single_bin")
    if boundary:
        findings.append("boundary_iou")
    return {
        "nb": nb,
        "n": n,
        "bins": out_bins,
        "non_empty": non_empty,
        "boundary_iou": boundary,
        "ece": ece,
        "mce": mce,
        "total_correct": total_correct,
        "findings": findings,
    }


def _x(conf: Fraction) -> str:
    return f"{float(ML + conf * PW):.1f}"


def _y(acc: Fraction) -> str:
    return f"{float(BOTTOM - acc * PH):.1f}"


def render_svg(title: str, res: dict, threshold: Fraction, passed: bool) -> str:
    e = html.escape
    e4 = _fixed4(res["ece"])
    m4 = _fixed4(res["mce"])
    t4 = _fixed4(threshold)
    verdict = "CALIBRATION PASS" if passed else "CALIBRATION FAIL"
    desc = (
        f"Reliability diagram of {res['non_empty']} non-empty confidence bins: "
        f"ECE {e4}, MCE {m4}, click rule IoU >= {t4}. {verdict}."
    )
    parts: list[str] = []
    parts.append(
        f'<svg viewBox="0 0 {SVG_W} {SVG_H}" width="{SVG_W}" height="{SVG_H}" '
        f'role="img" aria-labelledby="gbc-title gbc-desc" '
        f'xmlns="http://www.w3.org/2000/svg">'
    )
    parts.append(f'<title id="gbc-title">{e(title)}</title>')
    parts.append(f'<desc id="gbc-desc">{e(desc)}</desc>')
    # frame + gridlines + ticks
    parts.append(f'<rect x="{ML}" y="{MT}" width="{PW}" height="{PH}" fill="none" stroke="#2c3138"/>')
    for t in (Fraction(25, 100), Fraction(50, 100), Fraction(75, 100)):
        parts.append(
            f'<line x1="{_x(t)}" y1="{MT}" x2="{_x(t)}" y2="{BOTTOM}" stroke="#22262c"/>'
            f'<line x1="{ML}" y1="{_y(t)}" x2="{RIGHT}" y2="{_y(t)}" stroke="#22262c"/>'
        )
    for t in (0, Fraction(25, 100), Fraction(50, 100), Fraction(75, 100), Fraction(1)):
        parts.append(f'<text x="{_x(Fraction(t))}" y="{BOTTOM + 16}" fill="#9aa0a6" font-size="11" text-anchor="middle">{_fixed4(Fraction(t))}</text>')
        parts.append(f'<text x="{ML - 8}" y="{_y(Fraction(t))}" fill="#9aa0a6" font-size="11" text-anchor="end">{_fixed4(Fraction(t))}</text>')
    parts.append(f'<text x="{ML + PW // 2}" y="{SVG_H - 8}" fill="#9aa0a6" font-size="12" text-anchor="middle">mean confidence (per bin)</text>')
    parts.append(f'<text x="14" y="{MT + PH // 2}" fill="#9aa0a6" font-size="12" text-anchor="middle" transform="rotate(-90 14 {MT + PH // 2})">click accuracy (IoU >= {e(t4)})</text>')
    # perfect-calibration diagonal
    parts.append(f'<line x1="{_x(Fraction(0))}" y1="{_y(Fraction(0))}" x2="{_x(Fraction(1))}" y2="{_y(Fraction(1))}" stroke="#6b7280" stroke-dasharray="6 4"/>')
    parts.append(f'<text x="{RIGHT - 4}" y="{MT + 14}" fill="#6b7280" font-size="11" text-anchor="end">perfect calibration</text>')
    # empirical curve: one point per non-empty bin, ordered by bin index
    pts = []
    for b in res["bins"]:
        if b["n"]:
            pts.append(f'{_x(Fraction(b["mean_confidence"]))},{_y(Fraction(b["accuracy"]))}')
    if pts:
        parts.append(f'<polyline fill="none" stroke="#7ee2a0" stroke-width="2" points="{" ".join(pts)}"/>')
        for p in pts:
            cx, cy = p.split(",")
            parts.append(f'<circle cx="{cx}" cy="{cy}" r="4" fill="#7ee2a0"/>')
    parts.append("</svg>")
    return "".join(parts)


def render_card(title: str, res: dict, threshold: Fraction, max_ece: Fraction, passed: bool) -> str:
    e = html.escape
    verdict = "CALIBRATION PASS" if passed else "CALIBRATION FAIL"
    vclass = "pass" if passed else "fail"
    e4 = _fixed4(res["ece"])
    m4 = _fixed4(res["mce"])
    t4 = _fixed4(threshold)
    parts: list[str] = []
    parts.append("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">")
    parts.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    parts.append(f"<title>{e(title)}</title>")
    parts.append(
        "<style>"
        "body{font-family:system-ui,sans-serif;background:#111418;color:#e8eaed;margin:0;padding:1.5rem;}"
        ".card{max-width:64rem;margin:0 auto;background:#1b1f24;border:1px solid #2c3138;border-radius:12px;padding:1.5rem;}"
        "h1{font-size:1.3rem;margin:0 0 .75rem;}"
        ".banner{display:inline-block;padding:.35rem .8rem;border-radius:999px;font-weight:700;}"
        ".pass{background:#1d3a24;color:#7ee2a0;}.fail{background:#3a1d22;color:#f2a0a8;}"
        ".stats{display:flex;flex-wrap:wrap;gap:1rem;margin:1rem 0;}"
        ".stat{background:#22262c;border:1px solid #2c3138;border-radius:8px;padding:.6rem .9rem;min-width:9rem;}"
        ".stat b{display:block;font-size:1.15rem;}.stat span{font-size:.75rem;color:#9aa0a6;}"
        "table{border-collapse:collapse;width:100%;margin:.75rem 0;font-size:.9rem;}"
        "caption{text-align:left;color:#9aa0a6;padding:.25rem 0;}"
        "th,td{border:1px solid #2c3138;padding:.35rem .55rem;text-align:center;}"
        "th{background:#22262c;}"
        "td.zero{color:#6b7280;}"
        ".findings{color:#e6c07b;}"
        "footer{color:#6b7280;font-size:.75rem;margin-top:1rem;}"
        "</style>\n</head>\n<body>\n<main class=\"card\">\n"
    )
    parts.append(f"<h1>{e(title)}</h1>")
    parts.append(f'<p><span class="banner {vclass}">{e(verdict)}</span></p>')
    parts.append('<div class="stats">')
    for val, name in (
        (str(res["n"]), "grounding records"),
        (str(res["nb"]), "confidence bins"),
        (f">= {t4}", "click rule (IoU)"),
        (e4, "expected calibration error"),
        (m4, "max calibration error"),
        (f"<= {_fixed4(max_ece)}", "max-ECE gate"),
    ):
        parts.append(f'<div class="stat"><b>{e(val)}</b><span>{e(name)}</span></div>')
    parts.append("</div>")
    parts.append(f"<h2>Reliability diagram</h2>")
    parts.append(res["_svg"])
    if res["findings"]:
        parts.append('<p class="findings">Findings: ' + ", ".join(e(f) for f in res["findings"]) + "</p>")
    # bin table twin
    parts.append("<table>")
    parts.append(
        "<caption>Confidence bins vs empirical click accuracy; gap = |accuracy - mean confidence|; "
        "ECE is the bin-weight-summed gap (Guo et al. 2017).</caption>"
    )
    parts.append(
        '<thead><tr><th scope="col">Bin</th><th scope="col">Range</th>'
        '<th scope="col">n</th><th scope="col">Correct</th>'
        '<th scope="col">Mean confidence</th><th scope="col">Accuracy</th>'
        '<th scope="col">Weight</th><th scope="col">Gap</th></tr></thead>\n<tbody>'
    )
    for b in res["bins"]:
        rng = f"{b['lo']}&ndash;{b['hi']}"
        zero = ' class="zero"' if b["n"] == 0 else ""
        parts.append(
            f'<tr><th scope="row">{b["bin_index"]}</th><td{zero}>{rng}</td>'
            f'<td{zero}>{b["n"]}</td><td{zero}>{b["correct"]}</td>'
            f'<td{zero}>{b["mean_confidence"]}</td><td{zero}>{b["accuracy"]}</td>'
            f'<td{zero}>{b["weight"]}</td><td{zero}>{b["gap"]}</td></tr>'
        )
    parts.append(
        f'<tr><th scope="row">TOTAL</th><td>&mdash;</td><td>{res["n"]}</td>'
        f'<td>{res["total_correct"]}</td><td>&mdash;</td>'
        f'<td>{_fixed4(Fraction(res["total_correct"], res["n"]))}</td>'
        f'<td>1.0000</td><td>{e4}</td></tr>'
    )
    parts.append("</tbody>\n</table>")
    parts.append(
        f"<footer>generator {GENERATOR}; schema {SCHEMA}; no timestamps; zero external assets.</footer>"
    )
    parts.append("</main>\n</body>\n</html>\n")
    return "".join(parts)


def build_envelope(title: str, res: dict, threshold: Fraction, width: Fraction,
                   max_ece: Fraction, page: str, rc: int, verdict: str) -> dict:
    return {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "title": title,
        "rc": rc,
        "verdict": verdict,
        "n_records": res["n"],
        "bin_width": _fixed4(width),
        "n_bins": res["nb"],
        "iou_threshold": _fixed4(threshold),
        "correct_rule": f"iou >= {_fixed4(threshold)}",
        "bins": res["bins"],
        "ece": _fixed4(res["ece"]),
        "mce": _fixed4(res["mce"]),
        "gate": {"max_ece": _fixed4(max_ece), "passed": verdict == "CALIBRATION PASS"},
        "findings": res["findings"],
        "html_sha256": hashlib.sha256(page.encode("utf-8")).hexdigest(),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("json_file")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--out", default=os.path.join("runs", "grounding-iou-calibration", "curve.html"))
    ap.add_argument("--format", choices=("html", "json", "both"), default="html")
    ap.add_argument("--bin-width", default="0.10")
    ap.add_argument("--iou-threshold", default="0.50")
    ap.add_argument("--max-ece", default="0.05")
    ap.add_argument("--fail-on-verdict", action="store_true")
    args = ap.parse_args(argv)

    title = args.title.strip()
    if not title:
        sys.stderr.write(f"{PREFIX}: rc=2 verdict=STRUCTURAL code=bad_title detail={args.title!r}\n")
        return 2
    try:
        width = _frac(args.bin_width, "bad_bin_width")
    except Structural as exc:
        sys.stderr.write(f"{PREFIX}: rc=2 verdict=STRUCTURAL code={exc.code} detail={exc.detail}\n")
        return 2
    if width <= 0 or width > 1:
        sys.stderr.write(f"{PREFIX}: rc=2 verdict=STRUCTURAL code=bad_bin_width detail={args.bin_width!r}\n")
        return 2
    try:
        threshold = _frac(args.iou_threshold, "bad_iou_threshold")
        max_ece = _frac(args.max_ece, "bad_max_ece")
    except Structural as exc:
        sys.stderr.write(f"{PREFIX}: rc=2 verdict=STRUCTURAL code={exc.code} detail={exc.detail}\n")
        return 2
    if threshold < 0 or threshold > 1 or max_ece < 0 or max_ece > 1:
        sys.stderr.write(f"{PREFIX}: rc=2 verdict=STRUCTURAL code=bad_range detail={args.iou_threshold!r}/{args.max_ece!r}\n")
        return 2
    try:
        records = load_records(args.json_file)
    except Structural as exc:
        sys.stderr.write(f"{PREFIX}: rc=2 verdict=STRUCTURAL code={exc.code} detail={exc.detail}\n")
        return 2

    res = compute(records, width, threshold)
    passed = res["ece"] <= max_ece
    verdict = "CALIBRATION PASS" if passed else "CALIBRATION FAIL"
    if not passed:
        rc = 4 if args.fail_on_verdict else 3
    elif res["findings"]:
        rc = 1
    else:
        rc = 0

    res["_svg"] = render_svg(title, res, threshold, passed)
    page = render_card(title, res, threshold, max_ece, passed)
    try:
        out_dir = os.path.dirname(args.out)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(page)
    except OSError as exc:
        sys.stderr.write(f"{PREFIX}: rc=2 verdict=STRUCTURAL code=bad_out detail={exc}\n")
        return 2

    env = build_envelope(title, res, threshold, width, max_ece, page, rc, verdict)
    if args.format in ("json", "both"):
        print(json.dumps(env, indent=2))
    sys.stderr.write(
        f"{PREFIX}: rc={rc} verdict={verdict} records={res['n']} bins={res['nb']} ece={_fixed4(res['ece'])}\n"
    )
    return rc


if __name__ == "__main__":
    sys.exit(main())
