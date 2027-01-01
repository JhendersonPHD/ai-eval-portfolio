"""Case-study metadata validator (pure Python, stdlib + PyYAML optional).

Verifies portfolio case-study YAML/JSON entries carry reproducible,
grounded metrics and zero secrets, under the strict L3 air-gap.
``validate_case_study`` requires id/title/benchmark_id/summary,
``reproducible: true`` with a ``reproduce_command``, ``license: MIT``,
and a non-empty ``metrics`` list whose entries carry a numeric value,
a source artifact, and (when present) a positive sample size and a
confidence interval containing the value. All strings are scanned for
secrets (key prefixes, IPv4 addresses, ``op://`` refs, key-named
fields). ``parse_entry`` accepts JSON or YAML text. No file I/O.
"""
import json
import math
import re

try:
    import yaml
except ImportError:  # pragma: no cover - PyYAML present in fleet env
    yaml = None

SCHEMA = "l3-portfolio/case-study/v1"
_TEXT_FIELDS = ("id", "title", "benchmark_id", "summary", "reproduce_command")
_SECRET_PATTERNS = (re.compile(r"\b(?:sk|pk|ghp|gho|AKIA)-[A-Za-z0-9]{8,}"),
                    re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b"),
                    re.compile(r"op://"))


class ValidationError(ValueError):
    pass


def _text(entry, field):
    value = entry.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field} must be a non-empty string")
    return value.strip()


def _number(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise ValidationError(f"{field} must be a finite number")
    return value


def _scan_secrets(node, path="$"):
    if isinstance(node, dict):
        for key, value in node.items():
            if re.search(r"key|token|secret|password", str(key), re.I):
                raise ValidationError(f"{path}.{key} looks like a plaintext secret field")
            _scan_secrets(value, f"{path}.{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            _scan_secrets(value, f"{path}[{index}]")
    elif isinstance(node, str):
        for pattern in _SECRET_PATTERNS:
            if pattern.search(node):
                raise ValidationError(f"{path} contains a secret-like value")


def _validate_metric(metric, index):
    if not isinstance(metric, dict):
        raise ValidationError(f"metrics[{index}] must be an object")
    name = _text(metric, "name")
    source = _text(metric, "source")
    if re.search(r"\bL2\b|GlassThorn", name + " " + source, re.I):
        raise ValidationError(f"metrics[{index}] breaks the strict L3 air-gap")
    value = _number(metric.get("value"), f"metrics[{index}].value")
    unit = metric.get("unit", "")
    if not isinstance(unit, str):
        raise ValidationError(f"metrics[{index}].unit must be a string")
    n = metric.get("sample_size")
    if n is not None and (not isinstance(n, int) or isinstance(n, bool) or n <= 0):
        raise ValidationError(f"metrics[{index}].sample_size must be a positive integer")
    ci = metric.get("confidence_interval")
    if ci is not None:
        if not isinstance(ci, (list, tuple)) or len(ci) != 2 \
                or any(isinstance(v, bool) or not isinstance(v, (int, float))
                       or not math.isfinite(v) for v in ci) or ci[0] > ci[1] \
                or not ci[0] <= value <= ci[1]:
            raise ValidationError(
                f"metrics[{index}].confidence_interval must be [lo, hi] containing value")
    return {"name": name, "value": value, "unit": unit.strip(),
            "source": source, "sample_size": n,
            "confidence_interval": list(ci) if ci is not None else None,
            "baseline": _number(metric["baseline"], f"metrics[{index}].baseline")
            if metric.get("baseline") is not None else None}


def validate_case_study(entry):
    """Validate one case-study entry -> normalized dict (raises ValidationError)."""
    if not isinstance(entry, dict):
        raise ValidationError("case study must be an object")
    normalized = {field: _text(entry, field) for field in _TEXT_FIELDS}
    for field in ("title", "benchmark_id", "summary"):
        if re.search(r"\bL2\b|GlassThorn", normalized[field], re.I):
            raise ValidationError(f"{field} breaks the strict L3 air-gap")
    if entry.get("reproducible") is not True:
        raise ValidationError("reproducible must be true")
    if entry.get("license") != "MIT":
        raise ValidationError("license must be MIT")
    metrics = entry.get("metrics")
    if not isinstance(metrics, list) or not metrics:
        raise ValidationError("metrics must be a non-empty list")
    normalized["reproducible"] = True
    normalized["license"] = "MIT"
    normalized["metrics"] = [_validate_metric(m, i) for i, m in enumerate(metrics)]
    _scan_secrets(entry)
    normalized["schema"] = SCHEMA
    return normalized


def validate_entries(entries):
    """Validate a list of entries; duplicate ids rejected."""
    if not isinstance(entries, list) or not entries:
        raise ValidationError("entries must be a non-empty list")
    normalized, seen = [], set()
    for entry in entries:
        item = validate_case_study(entry)
        if item["id"] in seen:
            raise ValidationError(f"duplicate case-study id {item['id']!r}")
        seen.add(item["id"])
        normalized.append(item)
    return normalized


def parse_entry(text):
    """Parse JSON or YAML text -> dict (auto-detected)."""
    if not isinstance(text, str) or not text.strip():
        raise ValidationError("entry text must be a non-empty string")
    stripped = text.strip()
    try:
        if stripped[0] in "{[":
            parsed = json.loads(stripped)
        else:
            if yaml is None:
                raise ValidationError("PyYAML is required for YAML entries")
            parsed = yaml.safe_load(stripped)
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValidationError(f"entry parse error: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValidationError("entry must parse to an object")
    return parsed
