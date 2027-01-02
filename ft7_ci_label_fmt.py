"""Eval result confidence label (pure Python, stdlib only).

Renders a point estimate with Wilson score 95% confidence bounds,
e.g. ``85.4% (95% CI 79.7–89.7%, n=192)``, plus a width-based
confidence tier (high / moderate / low / very low). Wilson bounds
stay in [0, 1] and behave at 0/n and n/n, unlike normal-approx
intervals.

Distinct from the per-run Wilson helpers scattered in ``runs/``:
this is the one shared display formatter for showcase labels.

Verified against the Wilson score interval formula (z=1.96 for 95%)
via search_hub (SearXNG tier1, 2027-01-02).
"""
import html
import math

SCHEMA = "l3-portfolio/ft7-ci-label-fmt/v1"
_Z = {90: 1.645, 95: 1.96, 99: 2.576}


class CiLabelError(ValueError):
    """Raised for malformed counts, confidence levels, or styles."""


def _count(value, field):
    if isinstance(value, bool) or not isinstance(value, int):
        raise CiLabelError(f"{field} must be an int, got {value!r}")
    return value


def wilson_interval(successes, n, *, confidence=95):
    """Wilson score interval for successes/n; return (low, high) in [0, 1]."""
    successes = _count(successes, "successes")
    n = _count(n, "n")
    if confidence not in _Z:
        raise CiLabelError(f"confidence must be one of {sorted(_Z)}, got {confidence!r}")
    if n < 1:
        raise CiLabelError(f"n must be >= 1, got {n}")
    if not 0 <= successes <= n:
        raise CiLabelError(f"successes must be in [0, {n}], got {successes}")
    z = _Z[confidence]
    phat = successes / n
    denom = 1.0 + z * z / n
    centre = (phat + z * z / (2 * n)) / denom
    half = z * math.sqrt(phat * (1 - phat) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def confidence_tier(width):
    """Tier from interval width (proportion units)."""
    if width <= 0.05:
        return "high"
    if width <= 0.10:
        return "moderate"
    if width <= 0.20:
        return "low"
    return "very low"


def _fmt(value, style, decimals):
    if style == "percent":
        return f"{value * 100:.{decimals}f}%"
    return f"{value:.{decimals}f}"


def format_ci_label(successes, n, *, confidence=95, style="percent",
                    decimals=None, include_n=True):
    """Format one result as a confidence label record."""
    if style not in ("percent", "proportion"):
        raise CiLabelError(f"style must be 'percent' or 'proportion', got {style!r}")
    if decimals is None:
        decimals = 3 if style == "proportion" else 1
    if isinstance(decimals, bool) or not isinstance(decimals, int) or not 0 <= decimals <= 4:
        raise CiLabelError(f"decimals must be an int in [0, 4], got {decimals!r}")
    low, high = wilson_interval(successes, n, confidence=confidence)
    point = successes / n
    text = (f"{_fmt(point, style, decimals)} "
            f"({confidence}% CI {_fmt(low, style, decimals)}–{_fmt(high, style, decimals)}"
            + (f", n={n}" if include_n else "") + ")")
    return {"schema": SCHEMA, "successes": successes, "n": n, "point": point,
            "low": low, "high": high, "width": high - low,
            "confidence": confidence, "style": style, "tier": confidence_tier(high - low),
            "label": text}


def format_ci_label_text(successes, n, **kwargs):
    """Return only the label text."""
    return format_ci_label(successes, n, **kwargs)["label"]


def build_badge(record, *, metric=None):
    """Render a label record as an HTML span (escaped)."""
    label = html.escape(record["label"])
    metric_attr = f' data-metric="{html.escape(metric)}"' if metric else ""
    return f'<span class="ci-label ci-label--{record["tier"].replace(" ", "-")}"{metric_attr}>{label}</span>'


def format_ci_labels(records, **kwargs):
    """Format a batch of ``{successes, n, metric?}`` dicts."""
    results = []
    for index, record in enumerate(records):
        if not isinstance(record, dict) or "successes" not in record or "n" not in record:
            raise CiLabelError(f"record[{index}] needs 'successes' and 'n'")
        label = format_ci_label(record["successes"], record["n"], **kwargs)
        label["metric"] = record.get("metric")
        results.append(label)
    return results


def render_markdown(results):
    """Render label records as a Markdown table."""
    lines = ["| metric | label | tier |", "|---|---|---|"]
    for result in results:
        lines.append(f"| {result.get('metric') or '—'} | {result['label']} | {result['tier']} |")
    return "\n".join(lines) + "\n"
