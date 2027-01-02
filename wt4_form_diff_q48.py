"""Form fill diff verifier (pure stdlib).

Compares submitted field dictionaries against expected canonical values.
Canonicalization: strings are stripped with internal whitespace collapsed;
when the expected value is numeric (int/float, not bool) a numeric
submitted string compares numerically; when expected is bool, submitted
``true/yes/on/1`` and ``false/no/off/0`` (case-insensitive) compare as
bools; empty string and ``None`` are equivalent. Per-field ``rules``
may set ``case_insensitive`` and ``required`` (default: required when
the expected value is non-empty). Extra submitted fields are reported
and only fail ``ok`` when ``strict=True``. No CLI.

Public API: ``normalize_value``, ``diff_forms``, ``verify_forms``.
Report schema ``l3-portfolio/wt4-form-diff-q48/v1``.
"""
SCHEMA = "l3-portfolio/wt4-form-diff-q48/v1"
_TRUE = {"true", "yes", "on", "1"}
_FALSE = {"false", "no", "off", "0"}


def _collapse(value):
    return " ".join(str(value).split())


def normalize_value(value, expected=None, case_insensitive=False):
    """Return a canonical comparable form of ``value`` given ``expected``."""
    if value is None:
        return None
    if isinstance(expected, bool):
        if isinstance(value, bool):
            return value
        text = _collapse(value).casefold()
        if text in _TRUE:
            return True
        if text in _FALSE:
            return False
        return _collapse(value)
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return value
        try:
            number = float(_collapse(value))
        except (TypeError, ValueError):
            return _collapse(value)
        return int(number) if float(expected).is_integer() and number.is_integer() else number
    if isinstance(value, str):
        text = _collapse(value)
        return text.casefold() if case_insensitive else text
    return value


def _is_empty(value):
    return value is None or (isinstance(value, str) and not value.strip())


def _rule(rules, field, key, default):
    rule = (rules or {}).get(field)
    return rule.get(key, default) if isinstance(rule, dict) else default


def diff_forms(submitted, expected, *, rules=None, case_insensitive=False,
               strict=False):
    """Diff one submitted dict against expected canonical values."""
    if not isinstance(submitted, dict) or not isinstance(expected, dict):
        raise ValueError("submitted and expected must be dicts")
    fields = {}
    matched = 0
    for field, expected_value in expected.items():
        required = _rule(rules, field, "required", not _is_empty(expected_value))
        ci = _rule(rules, field, "case_insensitive", case_insensitive)
        if field not in submitted:
            if _is_empty(expected_value) or not required:
                fields[field] = {"status": "ok", "expected": expected_value,
                                 "submitted": None}
                matched += 1
            else:
                fields[field] = {"status": "missing", "expected": expected_value,
                                 "submitted": None}
            continue
        submitted_value = submitted[field]
        if _is_empty(expected_value) and _is_empty(submitted_value):
            fields[field] = {"status": "ok", "expected": expected_value,
                             "submitted": submitted_value}
            matched += 1
            continue
        if normalize_value(submitted_value, expected_value, ci) == \
                normalize_value(expected_value, expected_value, ci):
            fields[field] = {"status": "ok", "expected": expected_value,
                             "submitted": submitted_value}
            matched += 1
        else:
            fields[field] = {"status": "mismatch", "expected": expected_value,
                             "submitted": submitted_value}
    extras = sorted(set(submitted) - set(expected))
    checked = len(expected)
    return {"schema": SCHEMA, "ok": matched == checked and (not strict or not extras),
            "checked": checked, "matched": matched,
            "accuracy": round(matched / checked, 4) if checked else 1.0,
            "missing": sorted(f for f, r in fields.items() if r["status"] == "missing"),
            "mismatched": sorted(f for f, r in fields.items() if r["status"] == "mismatch"),
            "extra": extras, "fields": fields}


def verify_forms(cases, **kwargs):
    """Verify cases: dicts ``{id, submitted, expected, ...}`` or ``(submitted, expected)`` pairs."""
    entries = []
    for case in cases:
        if isinstance(case, dict) and "submitted" in case and "expected" in case:
            entry = diff_forms(case["submitted"], case["expected"],
                               rules=case.get("rules", kwargs.get("rules")),
                               case_insensitive=case.get("case_insensitive",
                                                          kwargs.get("case_insensitive", False)),
                               strict=case.get("strict", kwargs.get("strict", False)))
            entry["id"] = case.get("id")
        else:
            submitted, expected = case
            entry = diff_forms(submitted, expected, **kwargs)
            entry["id"] = None
        entries.append(entry)
    return entries, {"schema": SCHEMA, "cases": len(entries),
                     "passed": sum(e["ok"] for e in entries),
                     "mean_accuracy": round(sum(e["accuracy"] for e in entries) / len(entries), 4)
                     if entries else 1.0,
                     "entries": entries}
