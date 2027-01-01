#!/usr/bin/env python3
"""Multi-model ROC curve comparison SVG from score CSV fixtures.

Input CSV: ``model,label,score`` (aliases auto-detected). ``label`` is 0/1
(true/false/yes/no accepted); ``score`` is numeric, higher = more positive.
Per model: exact Mann-Whitney AUC (ties = 0.5) and the threshold ROC curve.
Renders an accessible SVG (role=img, <title>/<desc> with per-model AUCs,
axis labels, diagonal reference, legend with AUC labels) or --json curve
data. Exit 0 ok, 2 bad input / single-class model. Stdlib only.
"""
import argparse, csv, io, json, sys
from collections import defaultdict
from pathlib import Path
from xml.sax.saxutils import escape

SCHEMA = "l3-portfolio/roc-cmp/v1"
MODEL_ALIASES = ("model", "name", "system")
LABEL_ALIASES = ("label", "y_true", "gold", "truth", "outcome")
SCORE_ALIASES = ("score", "pred_score", "probability", "prob", "logit")
COLORS = ("#4cc9f0", "#ff6b6b", "#ffd166", "#95d5b2", "#c77dff", "#f4a261", "#90e0ef", "#ff8fab")


class InputError(ValueError):
    pass


def _pick(fieldnames, aliases, flag):
    for a in aliases:
        if a in fieldnames:
            return a
    raise InputError(f"no column for {flag} (looked for {'/'.join(aliases)})")


def _label(v, where):
    if isinstance(v, str) and v.strip().lower() in ("1", "true", "yes", "positive"):
        return 1
    if isinstance(v, str) and v.strip().lower() in ("0", "false", "no", "negative"):
        return 0
    raise InputError(f"{where}: label must be 0/1, got {v!r}")


def ingest(text):
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise InputError("empty CSV")
    mc = _pick(reader.fieldnames, MODEL_ALIASES, "model")
    lc = _pick(reader.fieldnames, LABEL_ALIASES, "label")
    sc = _pick(reader.fieldnames, SCORE_ALIASES, "score")
    models = defaultdict(list)
    for n, r in enumerate(reader, 2):
        if not any((v or "").strip() for v in r.values()):
            continue
        if not (r.get(mc) or "").strip():
            raise InputError(f"line {n}: non-empty model required")
        try:
            score = float(r.get(sc))
        except (TypeError, ValueError):
            raise InputError(f"line {n}: score must be numeric, got {r.get(sc)!r}") from None
        models[r[mc].strip()].append((score, _label(r.get(lc), f"line {n}")))
    if not models:
        raise InputError("no data rows")
    return dict(models)


def auc(records):
    pos = [s for s, y in records if y == 1]
    neg = [s for s, y in records if y == 0]
    if not pos or not neg:
        return None
    return sum(1.0 if p > n else 0.5 if p == n else 0.0 for p in pos for n in neg) / (len(pos) * len(neg))


def roc_points(records):
    n_pos = sum(1 for _, y in records if y == 1)
    n_neg = sum(1 for _, y in records if y == 0)
    if not n_pos or not n_neg:
        return []
    points, tp, fp = [(0.0, 0.0)], 0, 0
    for score in sorted({s for s, _ in records}, reverse=True):
        for s, y in records:
            if s == score:
                tp += y == 1
                fp += y == 0
        points.append((fp / n_neg, tp / n_pos))
    return points


def compute(models):
    curves = []
    for name in sorted(models):
        records = models[name]
        value = auc(records)
        if value is None:
            raise InputError(f"{name}: both classes required")
        curves.append({"model": name, "n": len(records),
                       "n_positive": sum(1 for _, y in records if y == 1),
                       "n_negative": sum(1 for _, y in records if y == 0),
                       "auc": value, "points": roc_points(records)})
    return {"schema": SCHEMA, "curves": curves}


def render_svg(result, title="ROC curve comparison"):
    width, height, margin = 800, 560, 70
    plot_w, plot_h = width - 2 * margin, height - 2 * margin - 40
    def xy(fpr, tpr):
        return margin + fpr * plot_w, margin + plot_h - tpr * plot_h
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
             f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="roc-title roc-desc">',
             f'<title id="roc-title">{escape(title)}</title>',
             f'<desc id="roc-desc">ROC curves: ' + "; ".join(
                 f"{c['model']} AUC {c['auc']:.3f} (n={c['n']})" for c in result["curves"]) + '.</desc>',
             '<rect width="100%" height="100%" fill="#0d1117"/>']
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        x, y = xy(t, 0.0)
        parts.append(f'<line x1="{x:.1f}" y1="{margin}" x2="{x:.1f}" y2="{margin + plot_h}" stroke="#30363d"/>')
        parts.append(f'<line x1="{margin}" y1="{y:.1f}" x2="{margin + plot_w}" y2="{y:.1f}" stroke="#30363d"/>')
        parts.append(f'<text x="{x:.1f}" y="{margin + plot_h + 20}" fill="#c9d1d9" font-size="12" text-anchor="middle">{t:g}</text>')
        parts.append(f'<text x="{margin - 8}" y="{y + 4:.1f}" fill="#c9d1d9" font-size="12" text-anchor="end">{t:g}</text>')
    x0, y0, x1, y1 = xy(0, 0), xy(0, 1), xy(1, 0), xy(1, 1)
    parts.append(f'<line x1="{x0[0]:.1f}" y1="{x0[1]:.1f}" x2="{x1[0]:.1f}" y2="{x1[1]:.1f}" stroke="#8b949e" stroke-dasharray="6 4"/>')
    for i, curve in enumerate(result["curves"]):
        color = COLORS[i % len(COLORS)]
        pts = " ".join(f"{xy(f, t)[0]:.1f},{xy(f, t)[1]:.1f}" for f, t in curve["points"])
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.5">'
                     f'<title>{escape(curve["model"])} AUC {curve["auc"]:.3f}</title></polyline>')
    ly = margin + 10
    for i, curve in enumerate(result["curves"]):
        color = COLORS[i % len(COLORS)]
        parts.append(f'<line x1="{margin + 10}" y1="{ly}" x2="{margin + 34}" y2="{ly}" stroke="{color}" stroke-width="3"/>')
        parts.append(f'<text x="{margin + 40}" y="{ly + 4}" fill="#c9d1d9" font-size="13">'
                     f'{escape(curve["model"])} (AUC {curve["auc"]:.3f})</text>')
        ly += 20
    parts.append(f'<text x="{margin + plot_w / 2}" y="{height - 12}" fill="#c9d1d9" font-size="14" text-anchor="middle">False positive rate</text>')
    parts.append(f'<text x="18" y="{margin + plot_h / 2}" fill="#c9d1d9" font-size="14" text-anchor="middle" transform="rotate(-90 18 {margin + plot_h / 2})">True positive rate</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="CSV file, or - for stdin")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write SVG to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text()
        result = compute(ingest(text))
    except (InputError, OSError) as e:
        print(f"roc_cmp: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        svg = render_svg(result)
        if args.out:
            Path(args.out).write_text(svg)
        else:
            print(svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
