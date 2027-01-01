"""Reproducible seed manifest check (pure Python, stdlib only).

An eval spec is reproducible only if a reader can re-run it exactly:
explicit random seed(s), a pinned model ID (never "latest"), and a
SHA-256 dataset hash. This validator enforces all three.

Public API:
    validate_manifest(spec) -> list[issue]
    lint_manifest(spec), lint_manifests(data)
    lint_json_text(text), lint_file(path), main(argv)
"""
import json
import re
from pathlib import Path

SCHEMA = "l3-portfolio/eval-seed-manifest/v1"
_NAME_KEYS = ("name", "id", "spec_id")
_MODEL_KEYS = ("model", "model_id", "model_name")
_DATASET_KEYS = ("dataset", "dataset_id", "dataset_name")
_HASH_KEYS = ("dataset_hash", "hash", "sha256", "checksum")
_N_KEYS = ("n", "sample_size", "sample_n", "num_examples")
_PLACEHOLDERS = {"", "latest", "default", "unknown", "tbd", "n/a", "none"}
_SHA256_RE = re.compile(r"^(?:sha256:)?[0-9a-fA-F]{64}$")
_AIR_GAP_RE = re.compile(r"\bL2\b|GlassThorn", re.I)


def _issue(code, field, message):
    return {"code": code, "field": field, "message": message}


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _lookup(spec, keys):
    for key in keys:
        if key in spec:
            return True, spec[key]
    return False, None


def _check_name(spec, issues):
    found, value = _lookup(spec, _NAME_KEYS)
    if not found or not isinstance(value, str) or not value.strip():
        issues.append(_issue("missing_name", "name",
                             "manifest needs a non-empty name/id"))
    elif _AIR_GAP_RE.search(value):
        issues.append(_issue("air_gap", "name",
                             "name breaks the strict L3 air-gap (L2/GlassThorn)"))


def _check_seeds(spec, issues):
    if "seeds" in spec:
        value = spec["seeds"]
        if not isinstance(value, list) or not value:
            issues.append(_issue("invalid_seeds", "seeds",
                                 "seeds must be a non-empty list of integers"))
        elif any(not _is_int(s) or s < 0 for s in value):
            issues.append(_issue("invalid_seeds", "seeds",
                                 "every seed must be a non-negative integer"))
        elif len(set(value)) != len(value):
            issues.append(_issue("duplicate_seeds", "seeds",
                                 "seeds must be distinct"))
        return
    found, value = _lookup(spec, ("seed", "random_seed"))
    if not found:
        issues.append(_issue("missing_seed", "seed",
                             "manifest needs an explicit seed (or seeds list)"))
    elif not _is_int(value) or value < 0:
        issues.append(_issue("invalid_seed", "seed",
                             "seed must be a non-negative integer"))


def _check_model(spec, issues):
    found, value = _lookup(spec, _MODEL_KEYS)
    model_id = None
    if isinstance(value, dict):
        for key in ("id", "name", "model_id"):
            if isinstance(value.get(key), str):
                model_id = value[key]
                break
    elif isinstance(value, str):
        model_id = value
    if not found or not isinstance(model_id, str) or not model_id.strip():
        issues.append(_issue("missing_model", "model",
                             "manifest needs a pinned model id"))
    elif model_id.strip().lower() in _PLACEHOLDERS:
        issues.append(_issue("unpinned_model", "model",
                             "model id must be pinned, not 'latest'/'default'"))


def _check_dataset(spec, issues):
    found, value = _lookup(spec, _DATASET_KEYS)
    dataset_name = None
    dataset_hash = None
    if isinstance(value, dict):
        for key in ("name", "id", "dataset_id"):
            if isinstance(value.get(key), str):
                dataset_name = value[key]
                break
        for key in _HASH_KEYS:
            if isinstance(value.get(key), str):
                dataset_hash = value[key]
                break
    elif isinstance(value, str):
        dataset_name = value
    if not found or not isinstance(dataset_name, str) or not dataset_name.strip():
        issues.append(_issue("missing_dataset", "dataset",
                             "manifest needs a dataset name/id"))
    if dataset_hash is None:
        found_hash, dataset_hash = _lookup(spec, _HASH_KEYS)
        if not found_hash:
            issues.append(_issue("missing_dataset_hash", "dataset_hash",
                                 "manifest needs a SHA-256 dataset hash"))
    if isinstance(dataset_hash, str) and not _SHA256_RE.match(dataset_hash.strip()):
        issues.append(_issue("invalid_dataset_hash", "dataset_hash",
                             "dataset hash must be 64 hex chars (SHA-256)"))


def _check_n(spec, issues):
    found, value = _lookup(spec, _N_KEYS)
    if found and (not _is_int(value) or value <= 0):
        issues.append(_issue("invalid_n", "n",
                             "n / sample_size must be a positive integer"))


def validate_manifest(spec):
    """Validate one eval spec; return a list of issue dicts."""
    if not isinstance(spec, dict):
        return [_issue("not_object", "", "manifest must be an object")]
    issues = []
    _check_name(spec, issues)
    _check_seeds(spec, issues)
    _check_model(spec, issues)
    _check_dataset(spec, issues)
    _check_n(spec, issues)
    return issues


def lint_manifest(spec):
    issues = validate_manifest(spec)
    return {"schema": SCHEMA, "ok": not issues, "issues": issues}


def lint_manifests(data):
    """Lint a manifest, a list, or a {manifests|specs|entries} wrapper."""
    if isinstance(data, dict) and not any(k in data for k in _NAME_KEYS + _MODEL_KEYS):
        for key in ("manifests", "specs", "entries", "evals"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
    if isinstance(data, dict):
        specs = [data]
    elif isinstance(data, list):
        specs = data
    else:
        return {"schema": SCHEMA, "ok": False, "checked": 0,
                "issues": [_issue("invalid_shape", "", "expected an object or list")]}
    issues = []
    for index, spec in enumerate(specs):
        for issue in validate_manifest(spec):
            issues.append({**issue, "index": index})
    return {"schema": SCHEMA, "ok": not issues, "checked": len(specs),
            "issues": issues}


def lint_json_text(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return {"schema": SCHEMA, "ok": False, "checked": 0,
                "issues": [_issue("invalid_json", "", f"invalid JSON: {exc}")]}
    return lint_manifests(data)


def lint_file(path):
    return lint_json_text(Path(path).read_text(encoding="utf-8"))


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description="Validate eval seed manifests.")
    parser.add_argument("paths", nargs="+", help="JSON manifest file(s)")
    args = parser.parse_args(argv)
    reports = [lint_file(p) for p in args.paths]
    for path, report in zip(args.paths, reports):
        print(f"{path}: {'OK' if report['ok'] else 'FAIL'} "
              f"({report['checked']} checked, {len(report['issues'])} issues)")
        for issue in report["issues"]:
            print(f"  [{issue['code']}] {issue.get('field')}: {issue['message']}")
    return 0 if all(r["ok"] for r in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
