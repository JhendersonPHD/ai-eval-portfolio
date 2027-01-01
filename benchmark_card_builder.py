"""Benchmark summary card builder (pure Python, stdlib only).

Formats verified L3 eval metrics into accessible HTML/JSON showcase
cards. ``build_card`` validates one metric dict (id, title,
benchmark_id, metric_name, value, source; optional baseline, unit,
sample_size ``n``, confidence_interval ``[lo, hi]``, verified flag),
computes delta/delta_pct against the baseline, and enforces the strict
L3 air-gap (no L2/GlassThorn in title, benchmark_id, or source).
``render_html`` emits an escaped ``<article>`` with an aria-labelled
heading and a ``<dl>`` of facts; ``to_json`` emits deterministic JSON.
No I/O, no CLI wrapper.
"""
import html
import json
import math
import re

SCHEMA = "l3-portfolio/benchmark-card/v1"
_REQUIRED_TEXT = ("id", "title", "benchmark_id", "metric_name", "source")


class CardError(ValueError):
    pass


def _text(metric, field):
    value = metric.get(field)
    if not isinstance(value, str) or not value.strip():
        raise CardError(f"{field} must be a non-empty string")
    return value.strip()


def _number(metric, field, required=False):
    value = metric.get(field)
    if value is None:
        if required:
            raise CardError(f"{field} is required")
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CardError(f"{field} must be a number")
    if not math.isfinite(value):
        raise CardError(f"{field} must be finite")
    return value


def build_card(metric):
    """Validate one metric dict -> card dict (raises CardError)."""
    if not isinstance(metric, dict):
        raise CardError("metric must be an object")
    card = {field: _text(metric, field) for field in _REQUIRED_TEXT}
    for field in ("title", "benchmark_id", "source"):
        if re.search(r"\bL2\b|GlassThorn", card[field], re.I):
            raise CardError(f"{field} breaks the strict L3 air-gap")
    card["value"] = _number(metric, "value", required=True)
    card["baseline"] = _number(metric, "baseline")
    unit = metric.get("unit", "")
    if not isinstance(unit, str):
        raise CardError("unit must be a string")
    card["unit"] = unit.strip()
    n = metric.get("sample_size")
    if n is not None and (not isinstance(n, int) or isinstance(n, bool) or n <= 0):
        raise CardError("sample_size must be a positive integer")
    card["sample_size"] = n
    ci = metric.get("confidence_interval")
    if ci is not None:
        if not isinstance(ci, (list, tuple)) or len(ci) != 2 \
                or any(isinstance(v, bool) or not isinstance(v, (int, float))
                       or not math.isfinite(v) for v in ci):
            raise CardError("confidence_interval must be [lo, hi] numbers")
        lo, hi = ci
        if lo > hi:
            raise CardError("confidence_interval lo must be <= hi")
        if not lo <= card["value"] <= hi:
            raise CardError("confidence_interval must contain value")
        card["confidence_interval"] = [lo, hi]
    else:
        card["confidence_interval"] = None
    card["verified"] = bool(metric.get("verified", False))
    if card["baseline"] is None:
        card["delta"] = card["delta_pct"] = None
    else:
        card["delta"] = card["value"] - card["baseline"]
        card["delta_pct"] = None if card["baseline"] == 0 else \
            card["delta"] / card["baseline"] * 100
    card["schema"] = SCHEMA
    return card


def build_cards(metrics):
    """Validate a list of metric dicts -> cards; duplicate ids rejected."""
    if not isinstance(metrics, list) or not metrics:
        raise CardError("metrics must be a non-empty list")
    cards, seen = [], set()
    for metric in metrics:
        card = build_card(metric)
        if card["id"] in seen:
            raise CardError(f"duplicate card id {card['id']!r}")
        seen.add(card["id"])
        cards.append(card)
    return cards


def to_json(card):
    """Deterministic JSON for one built card."""
    return json.dumps(card, indent=2, sort_keys=True) + "\n"


def _fmt(value):
    return f"{value:g}" if isinstance(value, (int, float)) else html.escape(str(value))


def render_html(card):
    """Accessible HTML fragment for one built card."""
    esc = html.escape
    heading_id = f"benchmark-card-{esc(card['id'])}"
    facts = [("Metric", esc(card["metric_name"])),
             ("Value", _fmt(card["value"]) + (f" {esc(card['unit'])}" if card["unit"] else ""))]
    if card["baseline"] is not None:
        facts.append(("Baseline", _fmt(card["baseline"])
                      + (f" {esc(card['unit'])}" if card["unit"] else "")))
        facts.append(("Delta", _fmt(card["delta"])
                      + (f" ({_fmt(card['delta_pct'])}%)" if card["delta_pct"] is not None else "")))
    if card["sample_size"] is not None:
        facts.append(("Sample size (n)", str(card["sample_size"])))
    if card["confidence_interval"] is not None:
        lo, hi = card["confidence_interval"]
        facts.append(("95% confidence interval", f"[{_fmt(lo)}, {_fmt(hi)}]"))
    facts.append(("Source", esc(card["source"])))
    facts.append(("Benchmark", esc(card["benchmark_id"])))
    status = "Verified" if card["verified"] else "Unverified"
    dl = "\n".join(f"      <dt>{label}</dt>\n      <dd>{value}</dd>"
                   for label, value in facts)
    return (f'<article class="benchmark-card" data-benchmark-id="{esc(card["benchmark_id"])}" '
            f'data-metric="{esc(card["metric_name"])}">\n'
            f'  <h2 id="{heading_id}">{esc(card["title"])}</h2>\n'
            f'  <p class="benchmark-card-status">{status}</p>\n'
            f'  <dl aria-labelledby="{heading_id}">\n{dl}\n  </dl>\n</article>\n')


def render_gallery(cards):
    """HTML fragment wrapping every built card in a labelled gallery."""
    if not isinstance(cards, list) or not cards:
        raise CardError("cards must be a non-empty list")
    body = "\n".join(render_html(card) for card in cards)
    return ('<div class="benchmark-cards" role="region" '
            'aria-label="Benchmark summary cards">\n'
            f"{body}</div>\n")
