"""Dark-mode SVG reliability charts.

Pure string templating — no plotting library, no external assets.
GitHub-dark palette. Every chart function returns one complete,
standalone SVG document string; identical inputs produce byte-identical
output (pinned by tests/test_charts.py and tests/test_pipeline.py).
"""
from __future__ import annotations

from typing import Mapping, Sequence

__all__ = [
    "bootstrap_ci_svg",
    "confusion_matrix_svg",
    "reliability_summary_svg",
]

# --- GitHub-dark palette ---------------------------------------------------
BG = "#0d1117"
PANEL = "#161b22"
GRID = "#21262d"
AXIS = "#30363d"
ZERO = "#484f58"
TEXT = "#c9d1d9"
MUTED = "#8b949e"
BLUE = "#58a6ff"
GREEN = "#3fb950"
PURPLE = "#a371f7"
AMBER = "#d29922"
RED = "#f85149"

FONT = "-apple-system, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, monospace"


def _esc(text: object) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _trunc(value: object, limit: int) -> str:
    s = str(value)
    return s if len(s) <= limit else s[: limit - 1] + "\u2026"


def _mix(c1: str, c2: str, t: float) -> str:
    """Linear hex-color mix: t=0 -> c1, t=1 -> c2."""
    t = max(0.0, min(1.0, t))
    a = [int(c1[1 + 2 * i: 3 + 2 * i], 16) for i in range(3)]
    b = [int(c2[1 + 2 * i: 3 + 2 * i], 16) for i in range(3)]
    return "#%02x%02x%02x" % tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _svg_doc(width: int, height: int, body: str, title: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"'
        f' viewBox="0 0 {width} {height}" role="img" aria-label="{_esc(title)}">\n'
        f'<rect width="{width}" height="{height}" fill="{BG}"/>\n'
        f"{body}\n</svg>\n"
    )


def _title_block(title: str, subtitle: str) -> str:
    frags = [
        f'<text x="24" y="42" font-family="{FONT}" font-size="18" font-weight="600"'
        f' fill="{TEXT}">{_esc(title)}</text>'
    ]
    if subtitle:
        frags.append(
            f'<text x="24" y="64" font-family="{FONT}" font-size="12.5"'
            f' fill="{MUTED}">{_esc(subtitle)}</text>'
        )
    return "\n".join(frags)


def _axis_fragments(
    plot_x0: float, plot_w: float, lo: float, hi: float,
    y_top: float, y_bottom: float,
) -> list[str]:
    """Vertical gridlines + tick labels on a shared numeric axis."""
    frags: list[str] = []
    n_ticks = 5
    for i in range(n_ticks):
        v = lo + (hi - lo) * i / (n_ticks - 1)
        gx = plot_x0 + (v - lo) / (hi - lo) * plot_w
        is_zero = abs(v) < 1e-9
        stroke = ZERO if is_zero else GRID
        width_attr = "1.5" if is_zero else "1"
        frags.append(
            f'<line x1="{gx:.1f}" y1="{y_top:.1f}" x2="{gx:.1f}" y2="{y_bottom:.1f}"'
            f' stroke="{stroke}" stroke-width="{width_attr}"/>'
        )
        frags.append(
            f'<text x="{gx:.1f}" y="{y_top - 10:.1f}" font-family="{FONT}"'
            f' font-size="11" fill="{MUTED}" text-anchor="middle">{v:g}</text>'
        )
    return frags


def reliability_summary_svg(
    bars: Sequence[tuple[str, float, str]],
    *,
    title: str = "Judge agreement metrics",
    subtitle: str = "",
    footnote: str = "",
    width: int = 760,
    domain: tuple[float, float] = (-1.0, 1.0),
) -> str:
    """Horizontal bar chart of agreement metrics on a shared axis.

    ``bars``: (label, value, color) triples. Values outside the domain are
    clamped for drawing; the exact value is always annotated next to the
    bar (right of the zero line for negatives).
    """
    if not bars:
        raise ValueError("bars must not be empty")
    for label, value, _color in bars:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"bar value for {label!r} is not numeric")

    label_w, pad_l, pad_r = 218, 24, 100
    plot_x0 = pad_l + label_w
    plot_w = width - plot_x0 - pad_r
    row_h, bar_h = 58, 18
    top = 108
    height = top + row_h * len(bars) + 64
    lo, hi = domain

    def x(v: float) -> float:
        t = (min(hi, max(lo, v)) - lo) / (hi - lo)
        return plot_x0 + t * plot_w

    body: list[str] = [_title_block(title, subtitle)]
    body.extend(_axis_fragments(plot_x0, plot_w, lo, hi, top - 8, height - 44))
    for i, (label, value, color) in enumerate(bars):
        y = top + i * row_h
        body.append(
            f'<text x="{pad_l}" y="{y + bar_h / 2 + 4.5:.1f}" font-family="{FONT}"'
            f' font-size="13" fill="{TEXT}">{_esc(label)}</text>'
        )
        body.append(
            f'<rect x="{plot_x0}" y="{y}" width="{plot_w:.1f}" height="{bar_h}"'
            f' rx="4" fill="{PANEL}"/>'
        )
        x0, x1 = sorted((x(0.0), x(value)))
        body.append(
            f'<rect x="{x0:.1f}" y="{y}" width="{max(x1 - x0, 1.0):.1f}"'
            f' height="{bar_h}" rx="3" fill="{color}"/>'
        )
        if value >= 0:
            vx, anchor = x1 + 8, "start"
        else:
            vx, anchor = x0 - 8, "end"
        body.append(
            f'<text x="{vx:.1f}" y="{y + bar_h / 2 + 4.5:.1f}" font-family="{MONO}"'
            f' font-size="12.5" fill="{TEXT}" text-anchor="{anchor}">{value:.3f}</text>'
        )
    if footnote:
        body.append(
            f'<text x="{pad_l}" y="{height - 20}" font-family="{FONT}"'
            f' font-size="11.5" fill="{MUTED}">{_esc(footnote)}</text>'
        )
    return _svg_doc(width, height, "\n".join(body), title)


def confusion_matrix_svg(
    counts: Mapping[tuple[object, object], int],
    categories: Sequence[object],
    *,
    row_label: str = "Rater 1 (rows)",
    col_label: str = "Rater 2 (cols)",
    title: str = "Confusion matrix",
    cell: int = 64,
) -> str:
    """Dark-mode heatmap of (row, col) label-pair counts with row/column totals.

    Diagonal cells use a green ramp, off-diagonal a blue ramp; cell fill
    intensity scales with count / max_count.
    """
    cats = list(categories)
    if not cats:
        raise ValueError("categories must not be empty")
    max_count = max(counts.values(), default=0)
    scale = float(max_count) if max_count > 0 else 1.0

    label_w, pad = 150, 24
    x0 = pad + label_w
    y0 = 104
    totals_w = 84
    grid_w = cell * len(cats)
    width = x0 + grid_w + totals_w + pad
    height = y0 + grid_w + 72

    body: list[str] = [_title_block(title, "")]
    body.append(
        f'<text x="{pad}" y="{y0 - 34}" font-family="{FONT}" font-size="12"'
        f' fill="{MUTED}">{_esc(row_label)}</text>'
    )
    for j, cat in enumerate(cats):
        cx = x0 + (j + 0.5) * cell
        body.append(
            f'<text x="{cx:.1f}" y="{y0 - 12}" font-family="{FONT}" font-size="12"'
            f' fill="{TEXT}" text-anchor="middle">{_esc(_trunc(cat, 10))}</text>'
        )
        col_total = sum(v for (_a, b), v in counts.items() if b == cat)
        body.append(
            f'<text x="{cx:.1f}" y="{y0 + grid_w + 22}" font-family="{MONO}"'
            f' font-size="12" fill="{MUTED}" text-anchor="middle">{col_total}</text>'
        )
    body.append(
        f'<text x="{x0 + grid_w / 2:.1f}" y="{y0 + grid_w + 38}" font-family="{FONT}"'
        f' font-size="10.5" fill="{MUTED}" text-anchor="middle">column totals</text>'
    )
    body.append(
        f'<text x="{x0 + grid_w / 2:.1f}" y="{y0 + grid_w + 54}" font-family="{FONT}"'
        f' font-size="12" fill="{MUTED}" text-anchor="middle">{_esc(col_label)}</text>'
    )

    for i, cat in enumerate(cats):
        ry = y0 + i * cell
        body.append(
            f'<text x="{x0 - 10}" y="{ry + cell / 2 + 4.5:.1f}" font-family="{FONT}"'
            f' font-size="12" fill="{TEXT}" text-anchor="end">{_esc(_trunc(cat, 14))}</text>'
        )
        row_total = sum(v for (a, _b), v in counts.items() if a == cat)
        body.append(
            f'<text x="{x0 + grid_w + 14}" y="{ry + cell / 2 + 4.5:.1f}"'
            f' font-family="{MONO}" font-size="12.5" fill="{MUTED}">{row_total}</text>'
        )
        for j, cat2 in enumerate(cats):
            n = counts.get((cat, cat2), 0)
            t = n / scale
            ramp = GREEN if i == j else BLUE
            fill = _mix(BG, ramp, 0.06 + 0.94 * t)
            body.append(
                f'<rect x="{x0 + j * cell}" y="{ry}" width="{cell - 2}"'
                f' height="{cell - 2}" rx="6" fill="{fill}"'
                f' stroke="{GRID}" stroke-width="1"/>'
            )
            if n > 0:
                txt_fill = BG if t > 0.5 else TEXT
                body.append(
                    f'<text x="{x0 + (j + 0.5) * cell - 1:.1f}"'
                    f' y="{ry + cell / 2 + 4.5:.1f}" font-family="{MONO}"'
                    f' font-size="14" fill="{txt_fill}" text-anchor="middle">{n}</text>'
                )
    return _svg_doc(width, height, "\n".join(body), title)


def bootstrap_ci_svg(
    estimates: Sequence[tuple[str, float, float, float, str]],
    *,
    title: str = "Bootstrap confidence intervals",
    subtitle: str = "percentile method — resample units with replacement",
    width: int = 760,
    domain: tuple[float, float] = (-1.0, 1.0),
) -> str:
    """Dot-and-whisker plot: point estimate + percentile CI per statistic.

    ``estimates``: (name, point, ci_low, ci_high, color) tuples.
    """
    if not estimates:
        raise ValueError("estimates must not be empty")

    label_w, pad_l, pad_r = 218, 24, 190
    plot_x0 = pad_l + label_w
    plot_w = width - plot_x0 - pad_r
    row_h = 64
    top = 112
    height = top + row_h * len(estimates) + 56
    lo, hi = domain

    def x(v: float) -> float:
        t = (min(hi, max(lo, v)) - lo) / (hi - lo)
        return plot_x0 + t * plot_w

    body: list[str] = [_title_block(title, subtitle)]
    body.extend(_axis_fragments(plot_x0, plot_w, lo, hi, top - 8, height - 40))
    for i, (name, point, ci_lo, ci_hi, color) in enumerate(estimates):
        y = top + i * row_h
        cy = y + 20.0
        body.append(
            f'<text x="{pad_l}" y="{cy + 4.5:.1f}" font-family="{FONT}" font-size="13"'
            f' fill="{TEXT}">{_esc(name)}</text>'
        )
        xl, xp, xh = x(ci_lo), x(point), x(ci_hi)
        body.append(
            f'<line x1="{xl:.1f}" y1="{cy}" x2="{xh:.1f}" y2="{cy}"'
            f' stroke="{color}" stroke-width="2.5"/>'
        )
        for cx in (xl, xh):
            body.append(
                f'<line x1="{cx:.1f}" y1="{cy - 8:.1f}" x2="{cx:.1f}" y2="{cy + 8:.1f}"'
                f' stroke="{color}" stroke-width="2.5"/>'
            )
        body.append(
            f'<circle cx="{xp:.1f}" cy="{cy}" r="6" fill="{color}"'
            f' stroke="{BG}" stroke-width="1.5"/>'
        )
        body.append(
            f'<text x="{xh + 12:.1f}" y="{cy + 4.5:.1f}" font-family="{MONO}"'
            f' font-size="12" fill="{TEXT}">{point:.3f}  [{ci_lo:.3f}, {ci_hi:.3f}]</text>'
        )
    return _svg_doc(width, height, "\n".join(body), title)
