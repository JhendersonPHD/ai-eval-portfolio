"""Ablation study delta table (pure Python, stdlib only).

Given a baseline metric and one ablated run per removed component,
compute signed deltas, relative percent change, and each component's
share of the total absolute impact — then render a clean markdown or
HTML table for benchmark reports.

Public API:
    build_table(data, *, higher_is_better=True, sort="impact")
    render_markdown(report), render_html(report)
"""
import html
import math
import re

SCHEMA = "l3-portfolio/ablation-delta-tbl/v1"
_AIR_GAP_RE = re.compile(r"\bL2\b|GlassThorn", re.I)


def _number(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise ValueError(f"{field} must be a finite number")
    return float(value)


def _name(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    if _AIR_GAP_RE.search(value):
        raise ValueError(f"{field} breaks the strict L3 air-gap (L2/GlassThorn)")
    return value.strip()


def _parse(data):
    if isinstance(data, dict):
        baseline = data.get("baseline")
        ablations = data.get("ablations")
    else:
        raise ValueError("input must be {'baseline': ..., 'ablations': [...]}")
    if not isinstance(baseline, dict) or "value" not in baseline:
        raise ValueError("baseline needs a numeric 'value'")
    if not isinstance(ablations, list) or not ablations:
        raise ValueError("ablations must be a non-empty list")
    baseline_value = _number(baseline["value"], "baseline.value")
    parsed = []
    seen = set()
    for entry in ablations:
        if not isinstance(entry, dict) or "component" not in entry \
                or "value" not in entry:
            raise ValueError("each ablation needs 'component' and 'value'")
        component = _name(entry["component"], "ablation.component")
        if component in seen:
            raise ValueError(f"duplicate ablation component: {component!r}")
        seen.add(component)
        parsed.append({"component": component,
                       "value": _number(entry["value"], "ablation.value")})
    return baseline_value, parsed


def build_table(data, *, higher_is_better=True, sort="impact"):
    """Compute delta rows; sort by absolute impact unless sort='input'."""
    if sort not in ("impact", "input"):
        raise ValueError("sort must be 'impact' or 'input'")
    baseline_value, ablations = _parse(data)
    rows = []
    for entry in ablations:
        delta = entry["value"] - baseline_value
        relative_pct = (delta / baseline_value * 100.0
                        if baseline_value != 0 else None)
        impact = -delta if higher_is_better else delta
        rows.append({"component": entry["component"],
                     "ablated_value": entry["value"],
                     "delta": delta, "relative_pct": relative_pct,
                     "impact": impact, "direction": (
                         "drop" if impact > 0 else "gain" if impact < 0
                         else "no_change")})
    total_abs = sum(abs(r["impact"]) for r in rows)
    for row in rows:
        row["share_pct"] = (abs(row["impact"]) / total_abs * 100.0
                            if total_abs else 0.0)
    if sort == "impact":
        rows.sort(key=lambda r: (-abs(r["impact"]), r["component"]))
    return {"schema": SCHEMA, "baseline_value": baseline_value,
            "higher_is_better": higher_is_better,
            "total_abs_impact": total_abs, "rows": rows}


def _fmt(value, digits=4):
    return "n/a" if value is None else f"{value:+.{digits}f}"


def render_markdown(report):
    lines = ["| Component | Ablated | Delta | Relative % | Share % |",
             "|---|---|---|---|---|"]
    for row in report["rows"]:
        lines.append(
            f"| {row['component']} | {row['ablated_value']:.4f} | "
            f"{_fmt(row['delta'])} | {_fmt(row['relative_pct'], 2)} | "
            f"{row['share_pct']:.2f} |")
    return "\n".join(lines) + "\n"


def render_html(report):
    rows = "".join(
        f"<tr><td>{html.escape(row['component'])}</td>"
        f"<td>{row['ablated_value']:.4f}</td>"
        f"<td>{_fmt(row['delta'])}</td>"
        f"<td>{_fmt(row['relative_pct'], 2)}</td>"
        f"<td>{row['share_pct']:.2f}</td></tr>"
        for row in report["rows"])
    return ('<table><thead><tr><th>Component</th><th>Ablated</th>'
            '<th>Delta</th><th>Relative %</th><th>Share %</th></tr></thead>'
            f"<tbody>{rows}</tbody></table>")
