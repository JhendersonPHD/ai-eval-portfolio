"""Case KPI percentage precision check (pure Python, stdlib only).

Verifies that KPI percentages on a portfolio card all use the same
number of decimal places (``85.4%`` everywhere, not a mix of
``85%`` / ``85.4%`` / ``85.40%``), and that values stay in range.
Distinct from ``ft7_stat_round_rule`` (formats a numeric value by
metric kind) and ``ft7_unit_nm_q13`` (unit normalization): this
audits already-rendered percent *strings* for per-card consistency
and can rewrite them to one precision with Decimal half-up rounding.

KPI extraction: a card dict may carry ``kpis`` (list of
``{"label", "value"}`` dicts or bare percent strings) or ``metrics``
(a ``{label: percent}`` dict). Inputs are never mutated.
"""
import re
from collections import Counter
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

SCHEMA = "l3-portfolio/ft7-prec-q38/v1"
_PERCENT_RE = re.compile(r"^[+-]?\d+(?:\.(\d+))?$")


class PrecError(ValueError):
    """Raised for bad percent strings, decimals, or card shapes."""


def _validate_decimals(decimals):
    if isinstance(decimals, bool) or not isinstance(decimals, int) or decimals < 0:
        raise PrecError(f"decimals must be a non-negative int, got {decimals!r}")
    return decimals


def parse_percent(value):
    """Parse a percent string to ``(Decimal, decimal_places)``.

    Accepts ``"85.4%"``, ``"85%"``, or a bare ``"85.4"``. Rejects
    non-strings, exponents, commas, and empty strings.
    """
    if not isinstance(value, str):
        raise PrecError(f"percent must be a str, got {value!r}")
    text = value.strip()
    if text.endswith("%"):
        text = text[:-1].strip()
    match = _PERCENT_RE.match(text)
    if not match:
        raise PrecError(f"not a percent value: {value!r}")
    try:
        number = Decimal(text)
    except InvalidOperation as exc:
        raise PrecError(f"not a percent value: {value!r}") from exc
    return number, len(match.group(1) or "")


def decimal_places(value):
    """Decimal places in a percent string (``"85.40%"`` -> 2)."""
    return parse_percent(value)[1]


def format_percent(value, *, decimals=1):
    """Format a number/Decimal/percent-string with exactly *decimals* places.

    Half-up rounding via Decimal (``85.45`` -> ``85.5%`` at 1dp).
    Floats are converted through ``str`` to avoid binary artifacts.
    """
    _validate_decimals(decimals)
    if isinstance(value, str):
        number, _ = parse_percent(value)
    elif isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise PrecError(f"value must be a number or percent str, got {value!r}")
    elif isinstance(value, float):
        number = Decimal(str(value))
    else:
        number = Decimal(value)
    quantum = Decimal(1).scaleb(-decimals)
    return f"{number.quantize(quantum, rounding=ROUND_HALF_UP):f}%"


def check_percent(value, *, expected_decimals=None, min_value=0, max_value=100):
    """Check one percent string; return ``{value, decimal_places, ok, issues}``.

    Issue codes: ``bad_format``, ``out_of_range``, ``wrong_precision``.
    Range bounds are inclusive; ``expected_decimals`` may be ``None``
    (precision unchecked — used by ``check_card`` inference).
    """
    if expected_decimals is not None:
        _validate_decimals(expected_decimals)
    try:
        number, places = parse_percent(value)
    except PrecError:
        return {"value": value, "decimal_places": None, "ok": False,
                "issues": [{"code": "bad_format",
                            "message": f"not a percent value: {value!r}"}]}
    issues = []
    if number < Decimal(str(min_value)) or number > Decimal(str(max_value)):
        issues.append({"code": "out_of_range",
                       "message": f"{value!r} outside [{min_value}, {max_value}]"})
    if expected_decimals is not None and places != expected_decimals:
        issues.append({"code": "wrong_precision",
                       "message": f"{value!r} has {places} decimal place(s), "
                                  f"expected {expected_decimals}"})
    return {"value": value, "decimal_places": places, "ok": not issues,
            "issues": issues}


def _extract_kpis(card):
    """Return ``[(label, raw_value)]`` from a card dict, in order."""
    if not isinstance(card, dict):
        raise PrecError(f"card must be a dict, got {type(card).__name__}")
    extracted = []
    for key in ("kpis", "metrics"):
        if key not in card:
            continue
        payload = card[key]
        if isinstance(payload, dict):
            for label, value in payload.items():
                extracted.append((str(label), value))
        elif isinstance(payload, list):
            for index, entry in enumerate(payload):
                if isinstance(entry, dict):
                    extracted.append((str(entry.get("label", entry.get("name", f"kpi#{index}"))),
                                      entry.get("value")))
                else:
                    extracted.append((f"kpi#{index}", entry))
        else:
            raise PrecError(f"card[{key!r}] must be a list or dict, got {payload!r}")
    return extracted


def check_card(card, *, expected_decimals=None, min_value=0, max_value=100):
    """Audit one card's KPI percents for range and precision consistency.

    With ``expected_decimals=None`` the card's modal precision among
    parseable KPIs becomes the standard and outliers get
    ``inconsistent_precision`` issues. Returns
    ``{schema, ok, expected_decimals, kpis, issues}`` where each kpi
    entry carries its label plus the ``check_percent`` result.
    """
    extracted = _extract_kpis(card)
    if not extracted:
        raise PrecError("card has no kpis/metrics to check")
    parsed = []
    for label, raw in extracted:
        result = check_percent(raw, min_value=min_value, max_value=max_value)
        parsed.append({"label": label, **result})
    if expected_decimals is None:
        counts = Counter(p["decimal_places"] for p in parsed
                         if p["decimal_places"] is not None)
        expected = counts.most_common(1)[0][0] if counts else None
    else:
        _validate_decimals(expected_decimals)
        expected = expected_decimals
    issues = []
    for entry in parsed:
        for issue in entry["issues"]:
            issues.append({"label": entry["label"], **issue})
        if expected is not None and entry["decimal_places"] is not None \
                and entry["decimal_places"] != expected:
            issues.append({"label": entry["label"], "code": "inconsistent_precision",
                           "message": f"{entry['label']}: {entry['value']!r} has "
                                      f"{entry['decimal_places']} decimal place(s), "
                                      f"card standard is {expected}"})
    return {"schema": SCHEMA, "ok": not issues,
            "expected_decimals": expected, "kpis": parsed, "issues": issues}


def check_cards(cards, **kwargs):
    """Audit a list of cards; return ``{schema, ok, total, cards}``."""
    if not isinstance(cards, (list, tuple)) or not cards:
        raise PrecError("cards must be a non-empty list")
    results = [check_card(card, **kwargs) for card in cards]
    return {"schema": SCHEMA, "ok": all(r["ok"] for r in results),
            "total": len(results), "cards": results}


def normalize_card(card, *, decimals=1, min_value=0, max_value=100):
    """Return a copy of *card* with KPI percents reformatted to *decimals*.

    Raises ``PrecError`` on bad formats or out-of-range values.
    Original card is not mutated.
    """
    _validate_decimals(decimals)
    extracted = _extract_kpis(card)
    if not extracted:
        raise PrecError("card has no kpis/metrics to normalize")
    normalized = dict(card)
    for key in ("kpis", "metrics"):
        if key not in card:
            continue
        payload = card[key]
        if isinstance(payload, dict):
            normalized[key] = {label: format_percent(value, decimals=decimals)
                               for label, value in payload.items()}
        else:
            rewritten = []
            for entry in payload:
                if isinstance(entry, dict):
                    rewritten.append({**entry, "value": format_percent(
                        entry.get("value"), decimals=decimals)})
                else:
                    rewritten.append(format_percent(entry, decimals=decimals))
            normalized[key] = rewritten
    for label, raw in extracted:
        check = check_percent(raw, min_value=min_value, max_value=max_value)
        if not check["ok"]:
            raise PrecError(f"{label}: {check['issues'][0]['message']}")
    return normalized


def render_markdown(report):
    """Render a check_card report as Markdown."""
    if "cards" in report:  # check_cards report
        lines = [f"# KPI precision — {report.get('total', 0)} cards, "
                 f"{'PASS' if report.get('ok') else 'FAIL'}", ""]
        for index, card in enumerate(report["cards"]):
            lines.append(f"## Card {index} — {'PASS' if card['ok'] else 'FAIL'} "
                         f"(standard: {card['expected_decimals']} dp)")
            for issue in card["issues"]:
                lines.append(f"- {issue['label']}: {issue['code']} — {issue['message']}")
        return "\n".join(lines) + "\n"
    lines = [f"# KPI precision — {'PASS' if report.get('ok') else 'FAIL'} "
             f"(standard: {report.get('expected_decimals')} dp)", ""]
    for entry in report.get("kpis", []):
        lines.append(f"- {entry['label']}: {entry['value']!r} "
                     f"({entry['decimal_places']} dp) — {'ok' if entry['ok'] else 'check'}")
    return "\n".join(lines) + "\n"
