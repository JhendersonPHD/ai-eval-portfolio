"""Latency percentile table builder for eval comparisons.

Pure Python, stdlib only. Percentiles use linear interpolation
(the NumPy ``linear`` method): rank ``p/100 * (n - 1)`` into the
sorted samples, interpolating between neighbours. Tail ratios
(``p95/p50``, ``p99/p50``, ``p99/p95``, ``p90/p50``) expose how
heavy the tail is relative to the median; a ratio of None means the
denominator was 0.

Inputs are a ``{name: values}`` mapping or a list of
``{name, values}`` rows (``samples``/``latencies`` accepted as
aliases for ``values``).
"""

import html as _html
import math
import re

SCHEMA = "l3-portfolio/latency-percentile-tbl/v1"

_DEFAULT_PERCENTILES = (50, 90, 95, 99)
_AIR_GAP_RE = re.compile(r"\bL2\b|\bGlassThorn\b|\bconsulting\b|\bSOW\b", re.IGNORECASE)


class LatencyError(ValueError):
    pass


def _number(value, field):
    if isinstance(value, bool):
        raise LatencyError(f"{field} must be a number, got {value!r}")
    if isinstance(value, str):
        try:
            value = float(value.strip())
        except ValueError:
            raise LatencyError(f"{field} must be a number, got {value!r}") from None
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        raise LatencyError(f"{field} must be a finite number, got {value!r}")
    return float(value)


def _check_air_gap(name):
    if _AIR_GAP_RE.search(name):
        raise LatencyError(f"name breaks the strict L3 air-gap: {name!r}")


def _validate_values(values, name):
    if not isinstance(values, (list, tuple)) or not values:
        raise LatencyError(f"{name!r} requires a non-empty list of latencies")
    numbers = [_number(v, f"{name} latency") for v in values]
    if any(v < 0 for v in numbers):
        raise LatencyError(f"{name!r} latencies must be non-negative")
    return numbers


def percentile(values, p, *, method="linear"):
    """Percentile of ``values`` at ``p`` (0-100) via linear interpolation.

    Only ``method="linear"`` is supported; anything else raises.
    """
    if method != "linear":
        raise LatencyError(f"method must be 'linear', got {method!r}")
    if isinstance(p, bool) or not isinstance(p, (int, float)) or not 0 <= p <= 100:
        raise LatencyError(f"p must be in [0, 100], got {p!r}")
    numbers = sorted(_validate_values(values, "values"))
    if len(numbers) == 1:
        return numbers[0]
    rank = (p / 100.0) * (len(numbers) - 1)
    lower = math.floor(rank)
    upper = math.ceil(rank)
    if lower == upper:
        return numbers[int(rank)]
    fraction = rank - lower
    return numbers[lower] + fraction * (numbers[upper] - numbers[lower])


def _ratio(numerator, denominator):
    if denominator == 0:
        return None
    return round(numerator / denominator, 3)


def _extract_samples(samples):
    if isinstance(samples, dict):
        return [(str(name), values) for name, values in samples.items()]
    if not isinstance(samples, (list, tuple)):
        raise LatencyError("samples must be a dict or a list of {name, values} rows")
    rows = []
    for entry in samples:
        if not isinstance(entry, dict):
            raise LatencyError(f"sample row must be a dict, got {entry!r}")
        name = entry.get("name") or entry.get("id") or entry.get("label")
        if not isinstance(name, str) or not name.strip():
            raise LatencyError("sample row requires a non-empty name")
        values = entry.get("values")
        if values is None:
            values = entry.get("samples", entry.get("latencies"))
        if values is None:
            raise LatencyError(f"sample row {name!r} requires values")
        rows.append((name.strip(), values))
    return rows


def build_percentile_table(samples, *, percentiles=_DEFAULT_PERCENTILES, unit="ms"):
    """Build percentile rows for each named latency sample set.

    Row keys: ``name, n, mean, min, max, p50, p90, p95, p99,
    p90_p50, p95_p50, p99_p50, p99_p95, unit``. Percentile keys are
    derived from the requested ``percentiles`` (e.g. ``p50``); tail
    ratios are only present when 50/90/95/99 were requested.
    """
    if not isinstance(unit, str) or not unit.strip():
        raise LatencyError("unit must be a non-empty string")
    unit = unit.strip()
    if not percentiles:
        raise LatencyError("at least one percentile is required")
    for p in percentiles:
        if isinstance(p, bool) or not isinstance(p, (int, float)) or not 0 <= p <= 100:
            raise LatencyError(f"percentile must be in [0, 100], got {p!r}")
    rows = _extract_samples(samples)
    if not rows:
        raise LatencyError("at least one sample set is required")
    out = []
    seen = set()
    for name, raw_values in rows:
        if name in seen:
            raise LatencyError(f"duplicate sample name: {name!r}")
        seen.add(name)
        _check_air_gap(name)
        values = _validate_values(raw_values, name)
        row = {
            "name": name,
            "n": len(values),
            "mean": round(sum(values) / len(values), 2),
            "min": min(values),
            "max": max(values),
            "unit": unit,
        }
        computed = {}
        for p in percentiles:
            computed[int(p)] = round(percentile(values, p), 2)
            row[f"p{int(p)}"] = computed[int(p)]
        if all(p in computed for p in (50, 90, 95, 99)):
            row["p90_p50"] = _ratio(computed[90], computed[50])
            row["p95_p50"] = _ratio(computed[95], computed[50])
            row["p99_p50"] = _ratio(computed[99], computed[50])
            row["p99_p95"] = _ratio(computed[99], computed[95])
        out.append(row)
    return out


def best_by(rows, *, percentile="p95"):
    """Name of the row with the lowest value for ``percentile`` (e.g. ``"p95"``)."""
    if not rows:
        raise LatencyError("rows must be non-empty")
    candidates = [r for r in rows if r.get(percentile) is not None]
    if not candidates:
        raise LatencyError(f"no row has a {percentile} value")
    return min(candidates, key=lambda r: (r[percentile], r["name"]))["name"]


def _fmt(value, *, decimals=2):
    return "—" if value is None else f"{value:.{decimals}f}"


def render_percentile_table_markdown(rows):
    """Markdown table: name, n, mean, p50/p90/p95/p99, tail ratios."""
    if not rows:
        raise LatencyError("rows must be non-empty")
    has_ratios = "p95_p50" in rows[0]
    header = "| Name | n | mean | p50 | p90 | p95 | p99"
    separator = "|---|---:|---:|---:|---:|---:|---:|"
    if has_ratios:
        header += " | p90/p50 | p95/p50 | p99/p50 | p99/p95"
        separator += "---:|---:|---:|---:|"
    header += " |"
    separator += "|"
    lines = [header, separator]
    for row in rows:
        cells = [
            row["name"].replace("|", "\\|"),
            str(row["n"]),
            _fmt(row["mean"]),
            _fmt(row.get("p50")),
            _fmt(row.get("p90")),
            _fmt(row.get("p95")),
            _fmt(row.get("p99")),
        ]
        if has_ratios:
            cells += [
                _fmt(row.get("p90_p50"), decimals=3),
                _fmt(row.get("p95_p50"), decimals=3),
                _fmt(row.get("p99_p50"), decimals=3),
                _fmt(row.get("p99_p95"), decimals=3),
            ]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def render_percentile_table_html(rows):
    """Accessible HTML table (caption, scoped headers, row headers)."""
    if not rows:
        raise LatencyError("rows must be non-empty")
    has_ratios = "p95_p50" in rows[0]
    unit = rows[0].get("unit", "ms")
    headers = ["Name", "n", "mean", "p50", "p90", "p95", "p99"]
    if has_ratios:
        headers += ["p90/p50", "p95/p50", "p99/p50", "p99/p95"]
    parts = [
        f'<table class="latency-percentiles">',
        f"  <caption>Latency percentiles ({_html.escape(unit)})</caption>",
        "  <thead><tr>"
        + "".join(f'<th scope="col">{_html.escape(h)}</th>' for h in headers)
        + "</tr></thead>",
        "  <tbody>",
    ]
    for row in rows:
        cells = [
            f'<th scope="row">{_html.escape(row["name"])}</th>',
            f"<td>{row['n']}</td>",
            f"<td>{_fmt(row['mean'])}</td>",
            f"<td>{_fmt(row.get('p50'))}</td>",
            f"<td>{_fmt(row.get('p90'))}</td>",
            f"<td>{_fmt(row.get('p95'))}</td>",
            f"<td>{_fmt(row.get('p99'))}</td>",
        ]
        if has_ratios:
            cells += [
                f"<td>{_fmt(row.get('p90_p50'), decimals=3)}</td>",
                f"<td>{_fmt(row.get('p95_p50'), decimals=3)}</td>",
                f"<td>{_fmt(row.get('p99_p50'), decimals=3)}</td>",
                f"<td>{_fmt(row.get('p99_p95'), decimals=3)}</td>",
            ]
        parts.append("    <tr>" + "".join(cells) + "</tr>")
    parts += ["  </tbody>", "</table>"]
    return "\n".join(parts)
