"""Benchmark JSON schema linter (pure Python, stdlib only).

Verifies published eval JSON artifacts carry the three fields a reader
needs to trust a number: a ``seed`` (reproducibility), an ``n`` (sample
size), and a confidence interval (uncertainty). No CLI wrapper: import
``lint_artifact`` / ``lint_json_text`` / ``lint_file`` from Python.

Accepted shapes: a single artifact dict, a list of artifact dicts, or a
wrapper dict with one of ``results`` / ``benchmarks`` / ``artifacts`` /
``entries`` / ``runs`` holding a list. Alias fields are resolved at the
top level and one level down under ``provenance`` / ``reproducibility`` /
``run`` / ``metadata`` / ``methodology``.

CI forms: ``[low, high]``, or a dict with ``low``/``high`` (aliases
``lower``/``upper``, ``lo``/``hi``, ``ci_low``/``ci_high``). A ``ci_95``
/ ``ci95`` key implies a 95% level. When a record carries ``metrics``
(a dict or list), each metric must carry its own CI instead of the
record-level one. Missing ``name``/``id`` is a warning, not an error.
"""
import json
import math
import re
from pathlib import Path

SCHEMA = "l3-portfolio/benchmark-json-lint/v1"

_WRAPPER_KEYS = ("results", "benchmarks", "artifacts", "entries", "runs")
_NESTED = ("provenance", "reproducibility", "run", "metadata", "methodology")
_SEED_KEYS = ("seed", "random_seed", "seeds")
_N_KEYS = ("n", "sample_size", "sample_n", "num_samples", "n_samples",
           "num_examples", "sample_count", "count")
_CI_KEYS = ("ci", "confidence_interval", "interval", "ci_95", "ci95",
            "confidence_interval_95", "ci_90", "ci90", "ci_99", "ci99")
_CI_LOW = ("low", "lower", "lo", "ci_low", "min")
_CI_HIGH = ("high", "upper", "hi", "ci_high", "max")
_LEVEL_KEYS = ("level", "confidence_level", "ci_level")
_NAME_KEYS = ("name", "id", "benchmark", "dataset")
_AIR_GAP_RE = re.compile(r"\bL2\b|GlassThorn", re.I)


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _is_num(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def _issue(path, code, field, message, severity="error"):
    return {"path": path, "code": code, "field": field,
            "message": message, "severity": severity}


def _lookup(record, keys, *, nested=True):
    """Return (found, value) for first alias, top level then nested dicts."""
    for key in keys:
        if isinstance(record, dict) and key in record:
            return True, record[key]
    if nested:
        for container in _NESTED:
            sub = record.get(container) if isinstance(record, dict) else None
            if isinstance(sub, dict):
                for key in keys:
                    if key in sub:
                        return True, sub[key]
    return False, None


def _check_seed(record, path, issues):
    found, value = _lookup(record, _SEED_KEYS)
    if not found:
        issues.append(_issue(path, "missing_seed", "seed",
                             "missing seed (or random_seed/seeds)"))
    elif isinstance(value, list):
        if not value or not all(_is_int(v) and v >= 0 for v in value):
            issues.append(_issue(path, "invalid_seed", "seed",
                                 "seeds must be a non-empty list of non-negative ints"))
    elif not _is_int(value) or value < 0:
        issues.append(_issue(path, "invalid_seed", "seed",
                             "seed must be a non-negative integer"))


def _check_n(record, path, issues):
    found, value = _lookup(record, _N_KEYS)
    if not found:
        issues.append(_issue(path, "missing_n", "n",
                             "missing n (sample size)"))
    elif not _is_int(value) or value <= 0:
        issues.append(_issue(path, "invalid_n", "n",
                             "n must be a positive integer"))


def _ci_level_from_key(key):
    m = re.search(r"(\d{2,3})$", key or "")
    return int(m.group(1)) if m else None


def _check_ci_value(value, path, field, issues, *, implied_level=None):
    """Validate one CI value; append issues. Return True if usable."""
    if isinstance(value, (list, tuple)):
        if len(value) != 2 or not all(_is_num(v) for v in value):
            issues.append(_issue(path, "invalid_ci", field,
                                 "CI list must be [low, high] numbers"))
            return False
        low, high = value
    elif isinstance(value, dict):
        found_low = next(((k, value[k]) for k in _CI_LOW if k in value), None)
        found_high = next(((k, value[k]) for k in _CI_HIGH if k in value), None)
        if not found_low or not found_high:
            issues.append(_issue(path, "invalid_ci", field,
                                 "CI dict needs low/high (or lower/upper)"))
            return False
        low, high = found_low[1], found_high[1]
        if not _is_num(low) or not _is_num(high):
            issues.append(_issue(path, "invalid_ci", field,
                                 "CI bounds must be finite numbers"))
            return False
        level = None
        for lk in _LEVEL_KEYS:
            if lk in value:
                level = value[lk]
                break
        if level is None and implied_level is None:
            issues.append(_issue(path, "missing_ci_level", field,
                                 "CI dict has no level (e.g. 0.95 or 95)",
                                 severity="warning"))
        elif level is not None and not (
                (_is_num(level) and 0 < level < 1)
                or (_is_num(level) and 50 <= level <= 99.9)):
            issues.append(_issue(path, "invalid_ci_level", field,
                                 "CI level must be in (0, 1) or 50-99.9"))
    else:
        issues.append(_issue(path, "invalid_ci", field,
                             "CI must be [low, high] or {low, high}"))
        return False
    if low > high:
        issues.append(_issue(path, "ci_inverted", field,
                             f"CI low {low} > high {high}"))
        return False
    return True


def _check_ci(record, path, issues):
    found, value = _lookup(record, _CI_KEYS)
    if not found:
        issues.append(_issue(path, "missing_ci", "ci",
                             "missing confidence interval (ci / confidence_interval)"))
    else:
        # Implied level only when the matched key itself encodes one.
        key = next((k for k in _CI_KEYS if k in record), None)
        _check_ci_value(value, path, "ci", issues,
                        implied_level=_ci_level_from_key(key))


def _check_metric_ci(metric, path, issues):
    if isinstance(metric, dict):
        found, value = _lookup(metric, _CI_KEYS, nested=False)
        if not found:
            issues.append(_issue(path, "missing_ci", "ci",
                                 "metric has no confidence interval"))
        else:
            key = next((k for k in _CI_KEYS if k in metric), None)
            _check_ci_value(value, path, "ci", issues,
                            implied_level=_ci_level_from_key(key))
        if "value" in metric and not _is_num(metric["value"]):
            issues.append(_issue(path, "invalid_value", "value",
                                 "metric value must be a finite number"))
    else:
        issues.append(_issue(path, "invalid_metric", "metrics",
                             "metric entries must be objects"))


def _check_name(record, path, issues):
    found, value = _lookup(record, _NAME_KEYS, nested=False)
    if not found:
        issues.append(_issue(path, "missing_name", "name",
                             "no name/id/benchmark/dataset identifier",
                             severity="warning"))
    elif not isinstance(value, str) or not value.strip():
        issues.append(_issue(path, "invalid_name", "name",
                             "name/id must be a non-empty string"))
    elif _AIR_GAP_RE.search(value):
        issues.append(_issue(path, "air_gap", "name",
                             "name breaks the strict L3 air-gap (L2/GlassThorn)"))


def lint_record(record, path="$"):
    """Lint one artifact dict; return a list of issue dicts."""
    if not isinstance(record, dict):
        return [_issue(path, "not_object", "", "artifact must be a JSON object")]
    issues = []
    _check_name(record, path, issues)
    _check_seed(record, path, issues)
    _check_n(record, path, issues)
    metrics = record.get("metrics")
    if isinstance(metrics, dict):
        for name, metric in metrics.items():
            _check_metric_ci(metric, f"{path}.metrics.{name}", issues)
    elif isinstance(metrics, list):
        for i, metric in enumerate(metrics):
            _check_metric_ci(metric, f"{path}.metrics[{i}]", issues)
    else:
        _check_ci(record, path, issues)
    return issues


def _records(data):
    """Normalize input to (records, root_path) or raise ValueError."""
    if isinstance(data, list):
        return data, "$"
    if isinstance(data, dict):
        for key in _WRAPPER_KEYS:
            if key in data:
                if not isinstance(data[key], list):
                    raise ValueError(f"wrapper {key!r} must be a list")
                return data[key], f"$.{key}"
        return [data], "$"
    raise ValueError("benchmark JSON must be an object or a list")


def lint_artifact(data):
    """Lint parsed JSON data; return a report dict (schema, ok, issues)."""
    try:
        records, root = _records(data)
    except ValueError as exc:
        return {"schema": SCHEMA, "ok": False, "checked": 0,
                "issues": [_issue("$", "invalid_shape", "", str(exc))]}
    issues = []
    for i, record in enumerate(records):
        issues.extend(lint_record(record, f"{root}[{i}]"))
    return {"schema": SCHEMA, "ok": not any(
                i["severity"] == "error" for i in issues),
            "checked": len(records), "issues": issues}


def lint_json_text(text):
    """Lint a JSON string; parse errors become a single issue."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return {"schema": SCHEMA, "ok": False, "checked": 0,
                "issues": [_issue("$", "invalid_json", "",
                                  f"invalid JSON: {exc.msg} at line {exc.lineno}")]}
    return lint_artifact(data)


def lint_file(path):
    """Lint a JSON file on disk."""
    return lint_json_text(Path(path).read_text(encoding="utf-8"))


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description="Lint benchmark JSON artifacts.")
    parser.add_argument("paths", nargs="+", help="JSON files to lint")
    parser.add_argument("--json", action="store_true", help="print JSON report")
    args = parser.parse_args(argv)
    reports = [{"file": str(p), **lint_file(p)} for p in args.paths]
    if args.json:
        print(json.dumps({"schema": SCHEMA, "reports": reports}, indent=2))
    else:
        for r in reports:
            print(f"{r['file']}: {'OK' if r['ok'] else 'FAIL'} "
                  f"({r['checked']} checked, {len(r['issues'])} issues)")
            for i in r["issues"]:
                print(f"  [{i['severity']}] {i['path']} {i['code']}: {i['message']}")
    return 0 if all(r["ok"] for r in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
