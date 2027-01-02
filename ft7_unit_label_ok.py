"""Benchmark metric key -> axis unit label map (pure Python, stdlib only).

Pairs raw metric keys (``latency_ms``, ``tokens_per_sec``,
``accuracy_pct``) with a human display label and a concise axis unit
string (``ms``, ``tok/s``, ``%``). Distinct from
``ft7_metric_unit_fmt`` (normalizes a unit string alone): here the unit
is *derived from the key suffix*, the remaining tokens become the
label, and unknown suffixes are reported, not guessed.
"""
import re

SCHEMA = "l3-portfolio/ft7-unit-label-ok/v1"
# Longest suffix sequences first; values are axis unit strings.
_SUFFIX_UNITS = {
    ("tokens", "per", "second"): "tok/s", ("tok", "per", "sec"): "tok/s",
    ("tokens", "per", "sec"): "tok/s", ("tok", "per", "second"): "tok/s",
    ("requests", "per", "second"): "req/s", ("req", "per", "sec"): "req/s",
    ("requests", "per", "sec"): "req/s",
    ("per", "second"): "/s", ("per", "sec"): "/s",
    ("milliseconds",): "ms", ("millisecond",): "ms", ("ms",): "ms",
    ("microseconds",): "us", ("microsecond",): "us", ("us",): "us",
    ("nanoseconds",): "ns", ("nanosecond",): "ns", ("ns",): "ns",
    ("seconds",): "s", ("second",): "s", ("sec",): "s", ("s",): "s",
    ("percent",): "%", ("percentage",): "%", ("pct",): "%", ("%",): "%",
    ("tokens",): "tokens", ("token",): "tokens", ("tok",): "tok",
    ("requests",): "req", ("request",): "req", ("req",): "req",
    ("bytes",): "bytes", ("byte",): "bytes", ("b",): "bytes",
    ("gib",): "GiB", ("gb",): "GB", ("mib",): "MiB", ("mb",): "MB",
    ("kilobytes",): "KB", ("kb",): "KB",
    ("usd",): "$", ("dollars",): "$", ("dollar",): "$",
    ("count",): "count", ("counts",): "count", ("n",): "count",
    ("ratio",): "ratio", ("fraction",): "ratio",
    ("score",): "score", ("scores",): "score",
    ("errors",): "errors", ("error",): "errors",
    ("users",): "users", ("user",): "users",
}
_ACRONYMS = {"llm", "api", "gpu", "cpu", "tps", "rps", "p95", "p99", "p50",
             "sla", "slo", "ai", "ml", "rag", "sql", "http", "tls"}
_TOKEN_RE = re.compile(r"[a-z0-9%]+")
_LABEL_WORD_RE = re.compile(r"[a-z0-9]+")


class UnitLabelError(ValueError):
    """Raised for malformed keys, overrides, or key lists."""


def _tokens(key):
    return _TOKEN_RE.findall(key.lower())


def _humanize(tokens):
    words = []
    for token in tokens:
        if token in _ACRONYMS:
            words.append(token.upper())
        elif token.startswith("p") and token[1:].isdigit():
            words.append(token.upper())
        else:
            words.append(token.capitalize())
    return " ".join(words)


def _split_key(key, overrides):
    if overrides and key in overrides:
        return overrides[key], True, []
    tokens = _tokens(key)
    for length in (3, 2, 1):
        if len(tokens) >= length and tuple(tokens[-length:]) in _SUFFIX_UNITS:
            return _SUFFIX_UNITS[tuple(tokens[-length:])], True, tokens[:-length]
    return None, False, tokens


def unit_for_key(key, *, overrides=None, default=None):
    """Axis unit for a metric key, or ``default`` when suffix unknown."""
    if not isinstance(key, str) or not key.strip():
        raise UnitLabelError(f"metric key must be a non-empty string, got {key!r}")
    if overrides is not None and not isinstance(overrides, dict):
        raise UnitLabelError("overrides must be a dict of key -> unit")
    unit, found, _ = _split_key(key, overrides)
    if found:
        return unit
    if default is not None:
        return default
    raise UnitLabelError(f"no known unit suffix in metric key: {key!r}")


def format_metric_label(key, *, overrides=None, default_unit=None):
    """Return ``{key, label, unit, ok}`` for one metric key."""
    if not isinstance(key, str) or not key.strip():
        raise UnitLabelError(f"metric key must be a non-empty string, got {key!r}")
    unit, found, label_tokens = _split_key(key, overrides)
    if not found and default_unit is not None:
        unit, found = default_unit, True
    label = _humanize(label_tokens) or _humanize(_tokens(key))
    return {"key": key, "label": label, "unit": unit if found else None,
            "ok": found}


def build_unit_label_map(keys, *, overrides=None, default_unit=None):
    """Ordered map of metric key -> label/unit entry (duplicates rejected)."""
    if isinstance(keys, (str, dict)) or not isinstance(keys, (list, tuple)) or not keys:
        raise UnitLabelError("keys must be a non-empty list of metric keys")
    result, seen = {}, set()
    for key in keys:
        if key in seen:
            raise UnitLabelError(f"duplicate metric key: {key!r}")
        seen.add(key)
        result[key] = format_metric_label(
            key, overrides=overrides, default_unit=default_unit)
    return {"schema": SCHEMA, "ok": all(e["ok"] for e in result.values()),
            "total": len(result), "units": result}


def render_markdown(unit_map):
    """Render a ``build_unit_label_map`` result as Markdown."""
    lines = ["| key | label | unit | ok |", "|---|---|---|---|"]
    for entry in unit_map["units"].values():
        lines.append(f"| `{entry['key']}` | {entry['label']} "
                     f"| {entry['unit'] or '-'} | {entry['ok']} |")
    return "\n".join(lines) + "\n"
