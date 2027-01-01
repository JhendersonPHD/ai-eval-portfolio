"""Accessible SVG ROC / precision-recall curve module (pure Python, stdlib only).

Renders classifier ROC curves (FPR vs TPR) and PR curves (recall vs
precision) for L3 Portfolio benchmarks as one SVG per figure. Curve
math is scikit-learn-compatible: thresholds descending with ties
aggregated, ROC endpoints (0,0)/(1,1), trapezoidal AUROC equal to the
Mann-Whitney U probability, average precision as a recall-step sum
WITHOUT the (0,1) extrapolation. Every curve colour must clear WCAG
SC 1.4.11 (>= 3:1 against the background) and all text clears SC 1.4.3
(>= 4.5:1); the AUC callout shows the area computed from the FULL
curve even when plotted points are thinned. ``role="img"`` with
``aria-labelledby`` to a ``<title>``/``<desc>`` pair, per-curve
``<title>`` tooltips. Strict L3 air-gap: titles and labels must not
mention L2 / GlassThorn.
"""
import html
import math
import re

SCHEMA = "l3-portfolio/svg-roc-curve/v1"
DEFAULT_PALETTE = ("#1d4ed8", "#047857", "#b45309",
                   "#be185d", "#6d28d9", "#0f766e")
MIN_CURVE_CONTRAST = 3.0   # SC 1.4.11 graphical objects
MIN_TEXT_CONTRAST = 4.5    # SC 1.4.3 text
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn", re.I)
_LEFT, _TOP, _SIZE = 64, 52, 380
_XGAP, _LEGEND_ROW, _BOTTOM = 36, 20, 14
_TICKS = (0.0, 0.25, 0.5, 0.75, 1.0)


class ChartError(ValueError):
    pass


def _parse_hex(color):
    if not isinstance(color, str) or not _HEX_RE.match(color.strip()):
        raise ChartError(f"colour {color!r} must be a #rrggbb hex string")
    return tuple(int(color.strip()[i:i + 2], 16) for i in (1, 3, 5))


def _luminance(color):
    channels = []
    for value in _parse_hex(color):
        channel = value / 255.0
        channels.append(channel / 12.92 if channel <= 0.03928
                        else ((channel + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(foreground, background):
    """WCAG contrast ratio between two #rrggbb colours (1.0 to 21.0)."""
    light, dark = sorted((_luminance(foreground), _luminance(background)),
                         reverse=True)
    return (light + 0.05) / (dark + 0.05)


def _mix(a, b, weight=0.55):
    """Blend two #rrggbb colours; weight >= 0.5 keeps `a` dominant."""
    ca, cb = _parse_hex(a), _parse_hex(b)
    return "#%06x" % sum(
        int(weight * x + (1 - weight) * y) << shift
        for x, y, shift in zip(ca, cb, (16, 8, 0)))


def _ink_for(background):
    """Near-black or near-white text colour, whichever reads better."""
    return "#111111" if _luminance(background) > 0.179 else "#f5f6f8"


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "chart"


def _validate_points(labels, scores, name):
    if not isinstance(labels, list) or not isinstance(scores, list):
        raise ChartError(f"{name}: labels and scores must be lists")
    if not labels:
        raise ChartError(f"{name}: labels must be non-empty")
    if len(labels) != len(scores):
        raise ChartError(
            f"{name}: {len(labels)} labels vs {len(scores)} scores")
    y, s = [], []
    for label, score in zip(labels, scores):
        if isinstance(label, bool):
            label = int(label)
        if isinstance(label, int) and label in (0, 1):
            y.append(label)
        else:
            raise ChartError(f"{name}: labels must be 0/1, got {label!r}")
        if isinstance(score, bool) or not isinstance(score, (int, float)) \
                or not math.isfinite(score):
            raise ChartError(f"{name}: score must be finite, got {score!r}")
        s.append(float(score))
    if 0 < sum(y) < len(y):
        return y, s
    raise ChartError(
        f"{name}: need >= 1 positive and >= 1 negative, got {sum(y)}/"
        f"{len(y)} positive")


def roc_curve(labels, scores):
    """(fpr, tpr, thresholds) with sklearn tie semantics.

    One (FPR, TPR) point per unique threshold (predict positive when
    score >= t), thresholds descending, (0,0) prepended and (1,1)
    reached at the lowest threshold.
    """
    y, s = _validate_points(labels, scores, "roc_curve")
    total_pos, total_neg = sum(y), len(y) - sum(y)
    order = sorted(range(len(s)), key=lambda i: -s[i])
    fpr, tpr, thresholds = [0.0], [0.0], []
    tp = fp = 0
    for rank, idx in enumerate(order):
        if y[idx]:
            tp += 1
        else:
            fp += 1
        if rank == len(order) - 1 or s[order[rank + 1]] != s[idx]:
            thresholds.append(s[idx])
            fpr.append(fp / total_neg)
            tpr.append(tp / total_pos)
    return fpr, tpr, thresholds


def pr_curve(labels, scores):
    """(precision, recall, thresholds); display endpoint (1, 0) appended.

    Same descending-threshold walk as ``roc_curve``; precision at zero
    predictions is defined as 1.0 (sklearn convention). The final
    (recall=0, precision=1) point is for plot shape only and never
    enters ``average_precision``.
    """
    y, s = _validate_points(labels, scores, "pr_curve")
    total_pos = sum(y)
    order = sorted(range(len(s)), key=lambda i: -s[i])
    precision, recall, thresholds = [], [], []
    tp = fp = 0
    for rank, idx in enumerate(order):
        if y[idx]:
            tp += 1
        else:
            fp += 1
        if rank == len(order) - 1 or s[order[rank + 1]] != s[idx]:
            thresholds.append(s[idx])
            precision.append(tp / (tp + fp))
            recall.append(tp / total_pos)
    return (precision + [1.0], recall + [0.0],
            thresholds + [thresholds[-1] + 1.0 if thresholds else 1.0])


def auc(xs, ys):
    """Trapezoidal area under the polyline through (xs, ys), x-sorted."""
    if len(xs) != len(ys) or len(xs) < 2:
        raise ChartError("auc needs >= 2 matched points")
    pairs = sorted(zip(xs, ys))
    total = 0.0
    for (x0, y0), (x1, y1) in zip(pairs, pairs[1:]):
        total += (x1 - x0) * (y0 + y1) / 2.0
    return total


def roc_auc_score(labels, scores):
    """Trapezoidal AUROC; equals P(pos ranked above neg), 0.5 per tie."""
    fpr, tpr, _ = roc_curve(labels, scores)
    return auc(fpr, tpr)


def average_precision(labels, scores):
    """AP = sum of (recall step x precision), no endpoint extrapolation."""
    precision, recall, _ = pr_curve(labels, scores)
    # drop the appended display endpoint; emission order IS recall-ascending
    pairs = list(zip(recall[:-1], precision[:-1]))
    total, prev_r = 0.0, 0.0
    for r, p in pairs:
        if r > prev_r:
            total += (r - prev_r) * p
            prev_r = r
    return total


def _metric_name(mode):
    return "AUROC" if mode == "roc" else "AP"


def compute_curve(mode, labels, scores, name="curve"):
    """{'points', 'auc', 'thresholds', 'n', 'positives'} for one curve."""
    if mode == "roc":
        xs, ys, th = roc_curve(labels, scores)
        area = auc(xs, ys)
    elif mode == "pr":
        ys, xs, th = pr_curve(labels, scores)  # recall on x
        area = average_precision(labels, scores)
    else:
        raise ChartError(f"mode must be 'roc' or 'pr', got {mode!r}")
    y, _ = _validate_points(labels, scores, name)
    return {"points": list(zip(xs, ys)), "auc": area, "thresholds": th,
            "n": len(y), "positives": sum(y)}


def summarise(curves, *, mode="roc"):
    """Machine-readable per-curve summary for pages/tests to embed."""
    rows = []
    for entry in _validate_curves(curves):
        c = compute_curve(mode, entry["labels"], entry["scores"],
                          entry["label"])
        rows.append({"label": entry["label"], "mode": mode,
                     "metric": _metric_name(mode), "auc": c["auc"],
                     "n": c["n"], "positives": c["positives"],
                     "points": len(c["points"])})
    return rows


def _validate_curves(curves):
    if not isinstance(curves, list) or not curves:
        raise ChartError("curves must be a non-empty list")
    out, seen = [], set()
    for entry in curves:
        if not isinstance(entry, dict):
            raise ChartError("each curve must be an object with "
                             "label/labels/scores")
        label = entry.get("label")
        if not isinstance(label, str) or not label.strip():
            raise ChartError("curve label must be a non-empty string")
        if _AIRGAP_RE.search(label):
            raise ChartError(f"label {label!r} breaks the strict L3 air-gap")
        if label in seen:
            raise ChartError(f"duplicate curve label {label!r}")
        seen.add(label)
        out.append({"label": label.strip(),
                    "labels": entry.get("labels"),
                    "scores": entry.get("scores")})
    return out


def _thin(points, max_points):
    """Deterministic even-index thinning; endpoints always survive."""
    n = len(points)
    if max_points is None or n <= max_points:
        return list(points)
    if not isinstance(max_points, int) or isinstance(max_points, bool) \
            or max_points < 3:
        raise ChartError("max_points must be an integer >= 3 or None")
    idxs = sorted({round(j * (n - 1) / (max_points - 1))
                   for j in range(max_points)})
    return [points[i] for i in idxs]


def render_roc_curve(curves, *, title, mode="roc", description=None,
                     width=480, palette=DEFAULT_PALETTE,
                     background="#ffffff", max_points=None):
    """Render validated curves as an accessible ROC or PR SVG string."""
    if mode not in ("roc", "pr"):
        raise ChartError(f"mode must be 'roc' or 'pr', got {mode!r}")
    if not isinstance(title, str) or not title.strip():
        raise ChartError("title must be a non-empty string")
    if _AIRGAP_RE.search(title):
        raise ChartError("title breaks the strict L3 air-gap")
    if not isinstance(width, int) or isinstance(width, bool) or width < 320:
        raise ChartError("width must be an integer >= 320")
    _parse_hex(background)
    if not palette:
        raise ChartError("palette must be non-empty")
    for colour in palette:
        if contrast_ratio(colour, background) < MIN_CURVE_CONTRAST:
            raise ChartError(
                f"palette colour {colour} has < {MIN_CURVE_CONTRAST}:1 "
                f"contrast against {background}")
    entries = _validate_curves(curves)
    metric = _metric_name(mode)
    ink = _ink_for(background)
    if contrast_ratio(ink, background) < MIN_TEXT_CONTRAST:
        raise ChartError(f"computed text colour {ink} unreadable on "
                         f"{background}")
    muted = _mix(ink, background)
    computed = [(e["label"], compute_curve(mode, e["labels"], e["scores"],
                                           e["label"])) for e in entries]
    esc = html.escape
    plot_w = width - _LEFT - 36
    height = _TOP + _SIZE + _XGAP + len(computed) * _LEGEND_ROW + _BOTTOM
    if max_points is not None and (not isinstance(max_points, int)
                                   or isinstance(max_points, bool)
                                   or max_points < 3):
        raise ChartError("max_points must be an integer >= 3 or None")

    def _x(v):
        return _LEFT + round(plot_w * v)

    def _y(v):
        return _TOP + _SIZE - round(_SIZE * v)

    prefix = _slug(title)
    xlabel = ("False positive rate" if mode == "roc" else "Recall")
    ylabel = ("True positive rate" if mode == "roc" else "Precision")
    default_desc = ("ROC curves: true positive rate against false positive "
                    "rate with " if mode == "roc" else
                    "Precision-recall curves with ") + \
        ", ".join(f"{label} {metric} {c['auc']:.3f}"
                  for label, c in computed)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
             f'height="{height}" viewBox="0 0 {width} {height}" '
             f'role="img" aria-labelledby="{prefix}-title {prefix}-desc" '
             f'data-schema="{SCHEMA}">',
             f'  <title id="{prefix}-title">{esc(title.strip())}</title>',
             f'  <desc id="{prefix}-desc">{esc(description or default_desc)}</desc>',
             f'  <rect x="0" y="0" width="{width}" height="{height}" '
             f'fill="{esc(background)}"/>',
             f'  <text x="{_LEFT}" y="30" font-size="16" font-weight="bold" '
             f'fill="{ink}">{esc(title.strip())}</text>']
    for tick in _TICKS:
        parts.append(
            f'  <g aria-hidden="true">'
            f'<line x1="{_x(tick)}" y1="{_TOP}" x2="{_x(tick)}" '
            f'y2="{_TOP + _SIZE}" stroke="{muted}" stroke-width="1" '
            f'stroke-dasharray="2 3"/>'
            f'<line x1="{_LEFT}" y1="{_y(tick)}" x2="{_LEFT + plot_w}" '
            f'y2="{_y(tick)}" stroke="{muted}" stroke-width="1" '
            f'stroke-dasharray="2 3"/></g>')
        parts.append(
            f'  <text x="{_x(tick)}" y="{_TOP + _SIZE + 16}" '
            f'text-anchor="middle" font-size="11" fill="{ink}">{tick:g}</text>')
        parts.append(
            f'  <text x="{_LEFT - 8}" y="{_y(tick) + 4}" text-anchor="end" '
            f'font-size="11" fill="{ink}">{tick:g}</text>')
    if mode == "roc":
        parts.append(f'  <line class="chance" aria-hidden="true" '
                     f'x1="{_x(0)}" y1="{_y(0)}" x2="{_x(1)}" y2="{_y(1)}" '
                     f'stroke="{muted}" stroke-width="1.5" '
                     f'stroke-dasharray="6 4"/>')
    for index, (label, curve) in enumerate(computed):
        colour = palette[index % len(palette)]
        drawn = _thin(curve["points"], max_points)
        coords = " ".join(f"{_x(px)},{_y(py)}" for px, py in drawn)
        tip = (f'{label}: {metric} {curve["auc"]:.3f}, n={curve["n"]}, '
               f'positives={curve["positives"]}, {len(curve["points"])} '
               f'points plotted from {len(drawn)}')
        parts.append(f'  <g class="roc-curve" data-label="{esc(label)}" '
                     f'data-{metric.lower()}="{curve["auc"]:.3f}">'
                     f'<title>{esc(tip)}</title>')
        parts.append(f'    <polyline points="{coords}" fill="none" '
                     f'stroke="{esc(colour)}" stroke-width="2.5" '
                     f'stroke-linejoin="round"/>')
        if len(drawn) <= 12:
            for px, py in drawn:
                parts.append(f'    <circle cx="{_x(px)}" cy="{_y(py)}" '
                             f'r="2.5" fill="{esc(colour)}"/>')
        parts.append('  </g>')
    parts.append(f'  <line x1="{_LEFT}" y1="{_TOP + _SIZE}" '
                 f'x2="{_LEFT + plot_w}" y2="{_TOP + _SIZE}" '
                 f'stroke="{ink}" stroke-width="1.5"/>')
    parts.append(f'  <line x1="{_LEFT}" y1="{_TOP}" x2="{_LEFT}" '
                 f'y2="{_TOP + _SIZE}" stroke="{ink}" stroke-width="1.5"/>')
    parts.append(f'  <text x="{_LEFT + plot_w / 2}" '
                 f'y="{_TOP + _SIZE + 30}" text-anchor="middle" '
                 f'font-size="13" fill="{ink}">{xlabel}</text>')
    parts.append(f'  <text x="16" y="{_TOP + _SIZE / 2}" text-anchor="middle" '
                 f'font-size="13" fill="{ink}" '
                 f'transform="rotate(-90 16 {_TOP + _SIZE / 2})">'
                 f'{ylabel}</text>')
    legend_y = _TOP + _SIZE + _XGAP + 6
    for index, (label, curve) in enumerate(computed):
        colour = palette[index % len(palette)]
        shown = label if len(label) <= 32 else label[:31] + "\u2026"
        parts.append(
            f'  <g class="legend"><title>{esc(label)}: {metric} '
            f'{curve["auc"]:.3f}</title>'
            f'<line x1="{_LEFT}" x2="{_LEFT + 22}" y1="{legend_y}" '
            f'y2="{legend_y}" stroke="{esc(colour)}" stroke-width="3"/>'
            f'<text x="{_LEFT + 30}" y="{legend_y + 4}" font-size="12" '
            f'fill="{ink}">{esc(shown)} \u2014 {metric} '
            f'{curve["auc"]:.3f}</text></g>')
        legend_y += _LEGEND_ROW
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_pr_curve(curves, **kwargs):
    """PR-mode shorthand for ``render_roc_curve(mode="pr")``."""
    kwargs.pop("mode", None)
    return render_roc_curve(curves, mode="pr", **kwargs)
