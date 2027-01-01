"""Metric source tracer (pure Python, stdlib only).

Ensures every headline metric card maps to an existing JSON artifact
key and a parseable timestamp, so a published number can be re-found
in the run data that produced it. No CLI wrapper.

Cards: list, or wrapper dict ``{cards|entries|items}``. Each card needs
a metric label, an artifact reference (``artifact``/``source``/``path``)
and a dot-path key (``key``/``json_path``/``path_in_artifact``) into
that artifact's JSON. Artifacts: a dict ``{ref: parsed_json}`` or a
list of ``{id|path, data}``. The timestamp comes from the card's
``timestamp_field`` dot-path, else the first known timestamp field at
the artifact top level; a card-level ``timestamp`` value must match it.

Public API: ``trace_cards``, ``trace_from_files``, ``resolve_key``,
``parse_timestamp``. Report: ``{schema, ok, checked, issues, traces}``.
"""
import json
from datetime import datetime
from pathlib import Path

SCHEMA = "l3-portfolio/metric-source-trace/v1"
_WRAPPER_KEYS = ("cards", "entries", "items")
_TIMESTAMP_FIELDS = ("generated_at", "measured_at", "timestamp",
                     "last_run", "created_at", "run_at", "benchmark_date")


def _issue(code, message, *, card=None, severity="error"):
    return {"code": code, "message": message, "card": card, "severity": severity}


def _first(mapping, keys):
    for key in keys:
        if isinstance(mapping, dict) and mapping.get(key) not in (None, ""):
            return mapping[key]
    return None


def resolve_key(data, path):
    """Resolve a dot-path (dict keys, list indices) -> (found, value)."""
    if not isinstance(path, str) or not path:
        return False, None
    current = data
    for part in path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        elif isinstance(current, list) and part.isdigit() and int(part) < len(current):
            current = current[int(part)]
        else:
            return False, None
    return True, current


def parse_timestamp(value):
    """Parse an ISO-8601 date/datetime (``Z`` allowed) or return None."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None


def _normalize_artifacts(artifacts):
    """Return {ref: data} plus a basename index for lookup."""
    by_ref = {}
    if isinstance(artifacts, dict):
        for ref, data in artifacts.items():
            by_ref[str(ref)] = data
    elif isinstance(artifacts, list):
        for entry in artifacts:
            if isinstance(entry, dict) and "data" in entry:
                ref = _first(entry, ("id", "path", "name"))
                if ref:
                    by_ref[str(ref)] = entry["data"]
    return by_ref


def _lookup_artifact(by_ref, ref):
    if ref in by_ref:
        return by_ref[ref]
    base = Path(str(ref)).name
    for key, data in by_ref.items():
        if Path(key).name == base:
            return data
    return None


def _artifact_timestamp(card, data):
    """Return (found, value, source_description) for the timestamp."""
    field = _first(card, ("timestamp_field", "timestamp_key", "timestamp_path"))
    if field:
        found, value = resolve_key(data, field)
        return found, value, f"timestamp_field {field!r}"
    for name in _TIMESTAMP_FIELDS:
        if isinstance(data, dict) and data.get(name) not in (None, ""):
            return True, data[name], f"top-level {name!r}"
    return False, None, "top-level timestamp field"


def _as_number(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


def _trace_one(card, by_ref):
    name = _first(card, ("id", "name", "metric", "label")) if isinstance(card, dict) else None
    if not isinstance(card, dict):
        return None, [_issue("not_object", "card must be an object")]
    issues = []
    metric = _first(card, ("metric", "label"))
    if not metric:
        issues.append(_issue("missing_metric", "card needs a metric label", card=name))
    ref = _first(card, ("artifact", "source", "path"))
    if not ref:
        issues.append(_issue("missing_source", "card needs an artifact/source ref", card=name))
    key = _first(card, ("key", "json_path", "path_in_artifact"))
    if not key:
        issues.append(_issue("missing_key_field", "card needs a JSON key path", card=name))
    if not ref or not key:
        return None, issues
    data = _lookup_artifact(by_ref, ref)
    if data is None:
        issues.append(_issue("missing_artifact", f"no artifact {ref!r}", card=name))
        return None, issues
    found, value = resolve_key(data, key)
    if not found:
        issues.append(_issue("missing_key", f"key {key!r} not in artifact {ref!r}", card=name))
    ts_found, ts_value, ts_source = _artifact_timestamp(card, data)
    if not ts_found:
        issues.append(_issue("missing_timestamp",
                             f"no timestamp in artifact {ref!r} ({ts_source})", card=name))
    elif parse_timestamp(ts_value) is None:
        issues.append(_issue("invalid_timestamp",
                             f"timestamp {ts_value!r} is not ISO-8601", card=name))
    elif card.get("timestamp") not in (None, "") and str(card["timestamp"]) != str(ts_value):
        issues.append(_issue("timestamp_mismatch",
                             f"card timestamp {card['timestamp']!r} != artifact "
                             f"{ts_value!r}", card=name))
    if found and card.get("value") not in (None, ""):
        expected, actual = _as_number(card["value"]), _as_number(value)
        if expected is not None and actual is not None and abs(expected - actual) > 1e-9:
            issues.append(_issue("value_mismatch",
                                 f"card value {card['value']!r} != artifact "
                                 f"{value!r} at {key!r}", card=name))
    trace = {"card": name, "metric": metric, "artifact": str(ref), "key": key,
             "value": value if found else None,
             "timestamp": ts_value if ts_found else None,
             "ok": not any(i["severity"] == "error" for i in issues)}
    return trace, issues


def trace_cards(cards, artifacts):
    """Trace every card against the artifact map; return a report."""
    if isinstance(cards, dict):
        for key in _WRAPPER_KEYS:
            if key in cards:
                cards = cards[key]
                break
        else:
            cards = [cards]
    if not isinstance(cards, list):
        raise ValueError("cards must be a list or wrapper dict")
    by_ref = _normalize_artifacts(artifacts)
    traces, issues = [], []
    for card in cards:
        trace, card_issues = _trace_one(card, by_ref)
        if trace is not None:
            traces.append(trace)
        issues.extend(card_issues)
    return {"schema": SCHEMA, "ok": not issues, "checked": len(cards),
            "traces": traces, "issues": issues}


def trace_from_files(cards_path, artifact_paths):
    """Load a cards JSON file and artifact JSON files, then trace them."""
    cards = json.loads(Path(cards_path).read_text(encoding="utf-8"))
    artifacts = {}
    for path in artifact_paths:
        artifacts[str(path)] = json.loads(Path(path).read_text(encoding="utf-8"))
    return trace_cards(cards, artifacts)
