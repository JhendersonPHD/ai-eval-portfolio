"""Metric delta label helper (pure Python, stdlib only).

Renders a baseline -> candidate pair as a *signed improvement* percent:
for higher-is-better metrics improvement is the raw percent change; for
lower-is-better metrics (latency, cost) it is negated, so a latency drop
from 100 to 80 reads ``+20.0%`` (good), not ``-20.0%``. Distinct from
``ft7_delta_badge_fmt`` (multi-kind raw-delta badges: relative / points /
absolute / ratio) and ``metric_delta_pill`` (latency/points/percent
pills): this is single-kind, improvement-framed, and zero-baseline safe.

Zero baseline: percent change is undefined, so ``pct_change`` and
``improvement_pct`` are ``None`` and the label is ``"new"`` when
``after != 0`` (``"0.0%"`` when both are 0). Flat changes render
unsigned ``"0.0%"`` and normalize ``-0.0``.
"""
import html
import math

SCHEMA = "l3-portfolio/ft7-metric-dlt-lbl/v1"
_ARROWS = {"up": "\u25b2", "down": "\u25bc", "flat": "\u2014"}


class MetricDltError(ValueError):
    """Raised for malformed inputs."""


def _number(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise MetricDltError(f"{field} must be a finite number, got {value!r}")
    return float(value)


def format_metric_delta(before, after, *, higher_is_better=True, decimals=1,
                        metric=None):
    """Format one baseline -> candidate pair as an improvement record."""
    before = _number(before, "before")
    after = _number(after, "after")
    if not isinstance(higher_is_better, bool):
        raise MetricDltError("higher_is_better must be a bool")
    if isinstance(decimals, bool) or not isinstance(decimals, int) \
            or not 0 <= decimals <= 6:
        raise MetricDltError(f"decimals must be an int in [0, 6], got {decimals!r}")
    if metric is not None and (not isinstance(metric, str) or not metric.strip()):
        raise MetricDltError(f"metric must be a non-empty string, got {metric!r}")
    if after > before:
        direction = "up"
    elif after < before:
        direction = "down"
    else:
        direction = "flat"
    if before == 0:
        if after == 0:
            pct_change = improvement_pct = 0.0
            label, tone = f"{0.0:.{decimals}f}%", "flat"
        else:
            pct_change = improvement_pct = None
            label = "new"
            improved = (after > 0) == higher_is_better
            tone = "good" if improved else "bad"
    else:
        pct_change = (after - before) / before * 100.0
        improvement_pct = pct_change if higher_is_better else -pct_change
        if improvement_pct == 0:
            label, tone = f"{0.0:.{decimals}f}%", "flat"
        else:
            label = f"{improvement_pct:+.{decimals}f}%"
            tone = "good" if improvement_pct > 0 else "bad"
    return {
        "schema": SCHEMA, "metric": metric, "before": before, "after": after,
        "higher_is_better": higher_is_better, "pct_change": pct_change,
        "improvement_pct": improvement_pct, "direction": direction,
        "tone": tone, "label": label,
    }


def format_delta_label(before, after, **kwargs):
    """Convenience: return just the signed improvement label."""
    return format_metric_delta(before, after, **kwargs)["label"]


def format_metric_deltas(entries, **kwargs):
    """Batch-format ``{metric?, before|baseline, after|candidate}`` entries.

    Per-entry ``higher_is_better`` / ``decimals`` override the shared
    defaults. Input order is preserved; entries are not mutated.
    """
    if isinstance(entries, (str, dict)) or not isinstance(entries, (list, tuple)):
        raise MetricDltError("entries must be a list of dicts")
    records = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise MetricDltError(f"each entry must be a dict, got {entry!r}")
        if "before" in entry:
            before = entry["before"]
        elif "baseline" in entry:
            before = entry["baseline"]
        else:
            raise MetricDltError(f"entry {entry!r} needs 'before' or 'baseline'")
        if "after" in entry:
            after = entry["after"]
        elif "candidate" in entry:
            after = entry["candidate"]
        else:
            raise MetricDltError(f"entry {entry!r} needs 'after' or 'candidate'")
        call = dict(kwargs)
        for key in ("higher_is_better", "decimals", "metric"):
            if key in entry:
                call[key] = entry[key]
        if "metric" not in call and "metric" in entry:
            call["metric"] = entry["metric"]
        records.append(format_metric_delta(before, after, **call))
    return records


def build_badge(record):
    """Render a record as an accessible ``<span>`` badge."""
    tone = html.escape(str(record["tone"]))
    label = html.escape(str(record["label"]))
    arrow = _ARROWS.get(record["direction"], "")
    return (f'<span class="metric-dlt metric-dlt-{tone}" '
            f'data-tone="{tone}" data-direction="{record["direction"]}" '
            f'role="img" aria-label="improvement {label}">{arrow} {label}</span>')


def render_markdown(records):
    """Render records as a Markdown table."""
    lines = ["| metric | before | after | pct_change | improvement_pct | label | tone |",
             "|---|---|---|---|---|---|---|"]
    for record in records:
        def _fmt(value):
            return "—" if value is None else f"{value:.1f}%"
        lines.append(
            f"| {record['metric'] or ''} | {record['before']} | {record['after']} "
            f"| {_fmt(record['pct_change'])} | {_fmt(record['improvement_pct'])} "
            f"| `{record['label']}` | {record['tone']} |")
    return "\n".join(lines) + "\n"
