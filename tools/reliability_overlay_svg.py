#!/usr/bin/env python3
"""Wave 442 (mm2) — multi-model reliability-diagram OVERLAY from offline JSON snapshots.

The incumbents all start from RAW per-item data:
  tools/reliability_diagram_svg.py (W80)  confidences/labels JSON -> ONE diagram,
  tools/judge_calibration_svg.py (W184)   JSONL judge roster -> one curve,
  tools/ece_calibration_curve_html.py     CSV rows -> HTML page.
None of them can look at an already-aggregated ``l3-portfolio/reliability-diagram/v1``
snapshot (the envelopes W80 writes to runs/**/reliability_summary.json, which
ship inside the site lab data too) and (a) AUDIT it — every headline number
must be re-derivable from bin_records alone, or the published card is prose —
or (b) OVERLAY several models on one calibration square the way PyCalib /
scikit-learn do (classifier-calibration.github.io/PyCalib; scikit-learn
plot_calibration_curve), with shape+colour redundancy so the chart survives
colour-blindness, not colour alone.

This tool does exactly those two things, offline, stdlib-only, deterministic:

  audit(envelope)       laws L1-L9, findings list, float tol 1e-9
  render_svg(series)    dark-theme overlay SVG (role=img + <title>/<desc>
                        text alternative; 45-degree dashed perfect-calibration
                        diagonal; per-series polyline + distinct marker shape;
                        legend names + ECE/MCE/Brier)

Input forms:
  * one or more v1 envelope JSON files, and/or
  * one bundle: {"schema": "l3-portfolio/reliability-overlay-bundle/v1",
                 "models": {"<name>": <v1 envelope>, ...}}
Series label: bundle key, else --label (repeated, positional), else envelope
`source` field, else the file stem.

CLI:  reliability_overlay_svg.py FILES... --out OUT.svg [--report audit.json]
rc 0 = clean, 1 = SNAPSHOT_DRIFT findings (SVG still written for triage),
2 = input law (no files, missing/unparseable file, unknown schema,
empty bundle, out path unwritable dir).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

V1 = "l3-portfolio/reliability-diagram/v1"
BUNDLE = "l3-portfolio/reliability-overlay-bundle/v1"
TOL = 1e-9

# House dark-mode palette (reliability_diagram_svg / failure_taxonomy precedent).
BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
DIAG = "#98a6bc"
SERIES_COLORS = ("#5b9dff", "#34d399", "#f0a35c", "#c084fc", "#f472b6",
                 "#79c0ff")
SHAPES = ("circle", "square", "triangle", "diamond", "cross")

W, H = 880, 620
X0, X1 = 96, 536          # square plot area (440 px)
Y0, Y1 = 96, 536
LEGEND_X = 574

AUDIT_LAWS = [
    "L1 schema must be " + V1,
    "L2 bins positive int == len(bin_records); indices 0..M-1 in order; "
    "lower/upper == i/M,(i+1)/M",
    "L3 sum(bin n) == n; sum(positives)/n == accuracy",
    "L4 non-empty bins: accuracy == positives/n, gap == accuracy - "
    "mean_confidence, abs_gap == |gap|, direction == sign word (calibrated at 0)",
    "L5 empty bins: n == 0 and all of mean_confidence/accuracy/gap/abs_gap None",
    "L6 ECE == sum(n_b/N * abs_gap_b) over non-empty bins",
    "L7 MCE == max abs_gap over non-empty bins",
    "L8 worst_bin == argmax abs_gap (lowest index on ties), matching "
    "index/abs_gap/direction",
    "L9 nonempty_bins == count(n>0); brier/mean_confidence in [0,1]; "
    "signed_overconfidence == mean_confidence - accuracy",
]


def eq(a: float, b: float) -> bool:
    return abs(a - b) <= TOL


def audit_model(name: str, env: object) -> list[str]:
    """Re-derive every headline number from bin_records; findings are prefixed
    with the series name so a bundle of six models reads as one report."""
    out: list[str] = []
    p = lambda m: out.append(f"{name}: {m}")  # noqa: E731
    if not isinstance(env, dict):
        p("envelope is not an object")
        return out
    if env.get("schema") != V1:
        p(f"L1 schema {env.get('schema')!r} != {V1!r}")
        return out
    bins, recs = env.get("bins"), env.get("bin_records")
    if not isinstance(bins, int) or isinstance(bins, bool) or bins < 1:
        p(f"L2 bins not a positive int: {bins!r}")
        return out
    if not isinstance(recs, list) or len(recs) != bins:
        p(f"L2 bin_records length {len(recs) if isinstance(recs, list) else recs!r} != bins {bins}")
        return out
    for i, r in enumerate(recs):
        if not isinstance(r, dict) or r.get("index") != i:
            p(f"L2 bin_records[{i}] index out of sequence: "
              f"{r.get('index') if isinstance(r, dict) else r!r}")
            return out
        if not (eq(r.get("lower", -1), i / bins) and eq(r.get("upper", -1), (i + 1) / bins)):
            p(f"L2 bin {i} bounds {r['lower']}/{r['upper']} != {i / bins}/{(i + 1) / bins}")
    n = env.get("n")
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        p(f"L3 n not a positive int: {n!r}")
        return out
    tot = sum(r["n"] for r in recs)
    pos = sum(r["positives"] for r in recs)
    if tot != n:
        p(f"L3 sum(bin n) {tot} != n {n}")
    if not eq(pos / n, env.get("accuracy", -9)):
        p(f"L3 accuracy {env.get('accuracy')} != positives/n {pos / n}")
    nonempty = [r for r in recs if r["n"]]
    for r in nonempty:
        b, mc, ac = r["index"], r["mean_confidence"], r["accuracy"]
        if not eq(ac, r["positives"] / r["n"]):
            p(f"L4 bin {b} accuracy {ac} != positives/n {r['positives'] / r['n']}")
        if not (isinstance(mc, (int, float)) and 0.0 <= mc <= 1.0):
            p(f"L4 bin {b} mean_confidence out of [0,1]: {mc!r}")
            continue
        if not eq(r["gap"], ac - mc):
            p(f"L4 bin {b} gap {r['gap']} != accuracy - mean_confidence {ac - mc}")
        if not eq(r["abs_gap"], abs(r["gap"])):
            p(f"L4 bin {b} abs_gap {r['abs_gap']} != |gap|")
        want = "underconfident" if r["gap"] > 0 else "overconfident" if r["gap"] < 0 else "calibrated"
        if r["direction"] != want:
            p(f"L4 bin {b} direction {r['direction']!r} != {want!r}")
    for r in recs:
        if not r["n"] and any(r[k] is not None for k in
                              ("mean_confidence", "accuracy", "gap", "abs_gap")):
            p(f"L5 empty bin {r['index']} carries non-None stats")
        if not r["n"] and r["direction"] != "empty":
            p(f"L5 empty bin {r['index']} direction {r['direction']!r} != 'empty'")
    if not nonempty:
        p("no non-empty bins (nothing to plot)")
        return out
    ece = sum(r["n"] / n * r["abs_gap"] for r in nonempty)
    if not eq(ece, env.get("ece", -9)):
        p(f"L6 ece {env.get('ece')} != re-derived {ece}")
    mce = max(r["abs_gap"] for r in nonempty)
    if not eq(mce, env.get("mce", -9)):
        p(f"L7 mce {env.get('mce')} != re-derived {mce}")
    worst = max(nonempty, key=lambda r: (r["abs_gap"], -r["index"]))
    wb = env.get("worst_bin") or {}
    if not (wb.get("index") == worst["index"] and eq(wb.get("abs_gap", -9), worst["abs_gap"])
            and wb.get("direction") == worst["direction"]):
        p(f"L8 worst_bin {wb!r} != re-derived {{index {worst['index']}, "
          f"abs_gap {worst['abs_gap']}, direction {worst['direction']}}}")
    if env.get("nonempty_bins") != len(nonempty):
        p(f"L9 nonempty_bins {env.get('nonempty_bins')} != {len(nonempty)}")
    for key in ("brier", "mean_confidence"):
        v = env.get(key)
        if not (isinstance(v, (int, float)) and 0.0 <= v <= 1.0):
            p(f"L9 {key} out of [0,1]: {v!r}")
    if not eq(env.get("signed_overconfidence", -9),
              env.get("mean_confidence", 0) - env.get("accuracy", 0)):
        p("L9 signed_overconfidence != mean_confidence - accuracy")
    return out


def load_series(paths: list[Path], labels: list[str]) -> tuple[list, list[str]]:
    """(series list of (name, envelope), input-law failures). Failures mean rc 2."""
    series, errs = [], []
    for i, path in enumerate(paths):
        try:
            obj = json.loads(path.read_text(encoding="utf-8"))
        except OSError as exc:
            errs.append(f"unreadable: {path} ({exc.strerror})")
            continue
        except json.JSONDecodeError as exc:
            errs.append(f"invalid JSON: {path} ({exc})")
            continue
        if isinstance(obj, dict) and obj.get("schema") == BUNDLE:
            models = obj.get("models")
            if not isinstance(models, dict) or not models:
                errs.append(f"empty/invalid models map: {path}")
                continue
            for name, env in sorted(models.items()):
                series.append((name, env))
        elif isinstance(obj, dict) and obj.get("schema") == V1:
            lab = labels[i] if i < len(labels) else str(obj.get("source") or path.stem)
            series.append((lab, obj))
        else:
            schema = obj.get("schema") if isinstance(obj, dict) else type(obj).__name__
            errs.append(f"unknown schema {schema!r}: {path}")
    return series, errs


# --------------------------------------------------------------------- svg


def _f(v: float) -> str:
    """1-decimal coordinate, never '-0.0' (W80 convention)."""
    s = f"{round(v, 1):.1f}"
    return "0.0" if s == "-0.0" else s


def _x(c: float) -> float:
    return X0 + c * (X1 - X0)


def _y(a: float) -> float:
    return Y1 - a * (Y1 - Y0)


def _marker(shape: str, cx: float, cy: float, color: str) -> str:
    s, g = _f(cx), _f(cy)
    if shape == "circle":
        return f'<circle cx="{s}" cy="{g}" r="4.5" fill="{color}" stroke="{BG}" stroke-width="1.5"/>'
    if shape == "square":
        return f'<rect x="{_f(cx - 4)}" y="{_f(cy - 4)}" width="8" height="8" fill="{color}" stroke="{BG}" stroke-width="1.5"/>'
    if shape == "triangle":
        return (f'<path d="M {s} {_f(cy - 5.2)} L {_f(cx + 4.8)} {_f(cy + 4)} '
                f'L {_f(cx - 4.8)} {_f(cy + 4)} Z" fill="{color}" stroke="{BG}" stroke-width="1.5"/>')
    if shape == "diamond":
        return (f'<path d="M {s} {_f(cy - 5.4)} L {_f(cx + 5.4)} {g} L {s} {_f(cy + 5.4)} '
                f'L {_f(cx - 5.4)} {g} Z" fill="{color}" stroke="{BG}" stroke-width="1.5"/>')
    return (f'<path d="M {_f(cx - 4.4)} {_f(cy - 4.4)} L {_f(cx + 4.4)} {_f(cy + 4.4)} '
            f'M {_f(cx + 4.4)} {_f(cy - 4.4)} L {_f(cx - 4.4)} {_f(cy + 4.4)}" '
            f'stroke="{color}" stroke-width="2.4" fill="none"/>')


def _esc(t: str) -> str:
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render_svg(series: list) -> str:
    """series: list of (name, audited envelope). One colour+shape cycle."""
    plotted = []  # (name, color, shape, records)
    for i, (name, env) in enumerate(series):
        recs = [r for r in env["bin_records"] if r["n"]]
        plotted.append((name, SERIES_COLORS[i % len(SERIES_COLORS)],
                        SHAPES[i % len(SHAPES)], recs, env))
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" aria-labelledby="ro-title ro-desc">',
        '<title id="ro-title">Reliability diagram overlay: empirical accuracy '
        'vs stated confidence, per model</title>',
        f'<desc id="ro-desc">{_esc(desc_text(series))}</desc>',
        f'<rect width="{W}" height="{H}" fill="{BG}"/>',
        f'<text x="{X0 - 48}" y="58" fill="{TEXT}" font-family="ui-sans-serif,system-ui" '
        f'font-size="21" font-weight="700">Calibration overlay — {len(series)} model'
        f'{"s" if len(series) != 1 else ""}</text>',
        f'<text x="{X0 - 48}" y="80" fill="{MUTED}" font-family="ui-sans-serif,system-ui" '
        f'font-size="12.5">offline reliability-diagram/v1 snapshots · equal-width bins · '
        f'dashed diagonal = perfect calibration</text>',
        f'<rect x="{X0 - 48}" y="{Y0 - 26}" width="{X1 - X0 + 96}" height="{Y1 - Y0 + 74}" '
        f'rx="10" fill="{PANEL}" stroke="{GRID}"/>',
    ]
    for k in (0, 25, 50, 75, 100):
        v = k / 100.0
        gx, gy = _x(v), _y(v)
        out.append(f'<line x1="{_f(gx)}" y1="{_f(Y0)}" x2="{_f(gx)}" y2="{_f(Y1)}" '
                   f'stroke="{GRID}" stroke-width="1"/>')
        out.append(f'<line x1="{_f(X0)}" y1="{_f(gy)}" x2="{_f(X1)}" y2="{_f(gy)}" '
                   f'stroke="{GRID}" stroke-width="1"/>')
        out.append(f'<text x="{_f(gx)}" y="{_f(Y1 + 18)}" fill="{MUTED}" font-size="11.5" '
                   f'font-family="ui-sans-serif,system-ui" text-anchor="middle">{k}%</text>')
        out.append(f'<text x="{_f(X0 - 10)}" y="{_f(gy + 4)}" fill="{MUTED}" font-size="11.5" '
                   f'font-family="ui-sans-serif,system-ui" text-anchor="end">{k}%</text>')
    out.append(f'<line x1="{_f(X0)}" y1="{_f(Y1)}" x2="{_f(X1)}" y2="{_f(Y0)}" '
               f'stroke="{DIAG}" stroke-width="1.6" stroke-dasharray="6 4"/>')
    out.append(f'<text x="{_f(X1 + 10)}" y="{_f(Y0 + 6)}" fill="{MUTED}" font-size="11" '
               f'font-family="ui-sans-serif,system-ui" text-anchor="start" transform="rotate(-45 {_f(X1 + 10)} {_f(Y0 + 6)})">perfect calibration</text>')
    out.append(f'<text x="{_f((X0 + X1) / 2)}" y="{_f(Y1 + 42)}" fill="{TEXT}" font-size="13" '
               f'font-family="ui-sans-serif,system-ui" text-anchor="middle">mean predicted confidence (per bin)</text>')
    out.append(f'<text x="{X0 - 66}" y="{_f((Y0 + Y1) / 2)}" fill="{TEXT}" font-size="13" '
               f'font-family="ui-sans-serif,system-ui" text-anchor="middle" transform="rotate(-90 {X0 - 66} {_f((Y0 + Y1) / 2)})">empirical accuracy</text>')
    for name, color, shape, recs, env in plotted:
        pts = " ".join(f"{_f(_x(r['mean_confidence']))},{_f(_y(r['accuracy']))}" for r in recs)
        out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" '
                   f'stroke-width="2.2" stroke-linejoin="round"/>')
        for r in recs:
            cx, cy = _x(r["mean_confidence"]), _y(r["accuracy"])
            out.append(_marker(shape, cx, cy, color))
            out.append(f'<title>bin {r["index"]} {name}: conf {100 * r["mean_confidence"]:.1f}% '
                       f'acc {100 * r["accuracy"]:.1f}% n={r["n"]} {r["direction"]}</title>')
    ly = Y0 + 6
    out.append(f'<text x="{LEGEND_X}" y="{_f(ly)}" fill="{TEXT}" font-size="14" '
               f'font-family="ui-sans-serif,system-ui" font-weight="700">Models</text>')
    for name, color, shape, recs, env in plotted:
        ly += 26
        out.append(_marker(shape, LEGEND_X + 8, ly - 4, color))
        out.append(f'<text x="{LEGEND_X + 24}" y="{_f(ly)}" fill="{TEXT}" font-size="13" '
                   f'font-family="ui-sans-serif,system-ui">{_esc(name)}</text>')
        ly += 18
        out.append(f'<text x="{LEGEND_X + 24}" y="{_f(ly)}" fill="{MUTED}" font-size="11.5" '
                   f'font-family="ui-sans-serif,system-ui">ECE {env["ece"]:.3f} · MCE {env["mce"]:.3f} '
                   f'· Brier {env["brier"]:.3f} · n={env["n"]}</text>')
        ly += 14
    out.append(f'<text x="{LEGEND_X}" y="{_f(Y1 + 40)}" fill="{MUTED}" font-size="10.5" '
               f'font-family="ui-sans-serif,system-ui">shape + colour per series (never colour alone)</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def desc_text(series: list) -> str:
    parts = []
    for name, env in series:
        recs = [r for r in env["bin_records"] if r["n"]]
        parts.append(
            f"{name}: {env['n']} predictions, {env['bins']} bins, ECE {env['ece']:.4f}, "
            f"MCE {env['mce']:.4f}, Brier {env['brier']:.4f}; "
            + "; ".join(f"bin {r['index']} conf {100 * r['mean_confidence']:.1f}% "
                        f"acc {100 * r['accuracy']:.1f}% n={r['n']} {r['direction']}"
                        for r in recs))
    return ("Reliability-diagram overlay of " + " | ".join(parts)
            + ". The dashed 45-degree line is perfect calibration; points below it "
              "are overconfident, above underconfident.")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="reliability_overlay_svg",
                                 description=(__doc__ or "").splitlines()[0])
    ap.add_argument("files", nargs="+", type=Path, help="v1 envelope or bundle JSON files")
    ap.add_argument("--label", action="append", default=[], help="label for positional file i (repeatable)")
    ap.add_argument("--out", type=Path, required=True, help="overlay SVG output path")
    ap.add_argument("--report", type=Path, help="optional audit findings JSON")
    args = ap.parse_args(argv)
    series, errs = load_series(args.files, args.label)
    if errs or not series:
        for e in errs or ["no series loaded"]:
            print(f"INPUT LAW: {e}")
        return 2
    audits = [(name, env, audit_model(name, env)) for name, env in series]
    findings = [f for _, _, fs in audits for f in fs]
    renderable = [(n, e) for (n, e, fs) in audits if not fs]
    if args.report is not None:
        args.report.write_text(json.dumps(
            {"schema": "l3-portfolio/reliability-overlay-audit/v1",
             "series": [n for n, _ in series],
             "findings": findings,
             "rendered_series": [n for n, _ in renderable],
             "laws": AUDIT_LAWS}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if findings:
        for f in findings:
            print(f"SNAPSHOT_DRIFT {f}")
    if not renderable:
        print(f"OVERLAY_DRIFT no audited-clean series to render ({len(findings)} findings)")
        return 1
    try:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(render_svg(renderable), encoding="utf-8")
    except OSError as exc:
        print(f"INPUT LAW: cannot write {args.out} ({exc.strerror})")
        return 2
    print(f"OVERLAY_OK {args.out} ({len(renderable)} series"
          + (f", {len(findings)} findings on others)" if findings else ")"))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
