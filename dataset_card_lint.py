"""Dataset card schema checker (pure Python, stdlib only).

Enforces provenance, license, size, and split fields in benchmark
dataset cards (Hugging Face / Datasheets-style metadata), so a card
can be cited without re-checking its source by hand.

Public API:
    validate_card(card) -> list[issue]          (issue: code/field/message)
    lint_card(card) -> {"ok": bool, "issues": [...]}
    lint_cards(data) -> {"ok", "checked", "issues"}  (dict, list, or wrapper)
    lint_json_text(text), lint_file(path), main(argv)
"""
import json
import re
from pathlib import Path

SCHEMA = "l3-portfolio/dataset-card-lint/v1"

_NAME_KEYS = ("name", "id", "dataset", "dataset_id")
_PROVENANCE_KEYS = ("provenance", "source_info", "origin")
_PROV_SOURCE_KEYS = ("source", "source_url", "url", "origin", "creator",
                     "created_by", "author")
_LICENSE_KEYS = ("license", "licenses", "licence")
_SIZE_KEYS = ("size", "num_examples", "total_examples", "num_rows",
              "total_rows", "example_count")
_SPLIT_KEYS = ("splits", "split_info", "data_splits")
_RECOGNIZED_SPLITS = {"train", "validation", "valid", "dev", "test",
                      "eval", "evaluation", "held_out", "holdout"}
_PLACEHOLDER_LICENSES = {"", "unknown", "tbd", "n/a", "na", "none", "-"}
_AIR_GAP_RE = re.compile(r"\bL2\b|GlassThorn", re.I)
_URL_RE = re.compile(r"^https?://\S+$")


def _issue(code, field, message, severity="error"):
    return {"code": code, "field": field, "message": message,
            "severity": severity}


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _lookup(card, keys):
    for key in keys:
        if key in card:
            return True, card[key]
    return False, None


def _check_name(card, issues):
    found, value = _lookup(card, _NAME_KEYS)
    if not found or not isinstance(value, str) or not value.strip():
        issues.append(_issue("missing_name", "name",
                             "dataset card needs a non-empty name/id"))
    elif _AIR_GAP_RE.search(value):
        issues.append(_issue("air_gap", "name",
                             "name breaks the strict L3 air-gap (L2/GlassThorn)"))


def _check_provenance(card, issues):
    found, value = _lookup(card, _PROVENANCE_KEYS)
    if not found or not isinstance(value, dict):
        issues.append(_issue("missing_provenance", "provenance",
                             "provenance must be an object with source/creator"))
        return
    if not any(isinstance(value.get(k), str) and value[k].strip()
               for k in _PROV_SOURCE_KEYS):
        issues.append(_issue("missing_provenance_source", "provenance",
                             "provenance needs a non-empty source, source_url, "
                             "origin, or creator"))
    for key in ("source_url", "url"):
        if key in value and (not isinstance(value[key], str)
                             or not _URL_RE.match(value[key].strip())):
            issues.append(_issue("invalid_provenance_url", f"provenance.{key}",
                                 f"provenance.{key} must be an http(s) URL"))


def _check_license(card, issues):
    found, value = _lookup(card, _LICENSE_KEYS)
    if not found:
        issues.append(_issue("missing_license", "license",
                             "dataset card needs a license"))
        return
    values = value if isinstance(value, list) else [value]
    if not values or any(not isinstance(v, str) or v.strip().lower() in _PLACEHOLDER_LICENSES
                         for v in values):
        issues.append(_issue("invalid_license", "license",
                             "license must be a non-empty, non-placeholder "
                             "string (or list of strings)"))


def _total_size(card):
    """Return (found, value) for the card-level example count, if any."""
    for key in _SIZE_KEYS:
        if key in card:
            return True, card[key]
    return False, None


def _check_size(card, issues):
    found, value = _total_size(card)
    if not found:
        issues.append(_issue("missing_size", "size",
                             "card needs a positive size / num_examples"))
    elif not _is_int(value) or value <= 0:
        issues.append(_issue("invalid_size", "size",
                             "size / num_examples must be a positive integer"))
    return value if _is_int(value) and value > 0 else None


def _split_counts(card):
    """Normalize splits to {name: count-or-None}; None if unusable shape."""
    found, value = _lookup(card, _SPLIT_KEYS)
    if not found:
        return None
    counts = {}
    if isinstance(value, dict):
        for name, entry in value.items():
            counts[str(name)] = entry.get("num_examples") if isinstance(entry, dict) else entry
    elif isinstance(value, list):
        for entry in value:
            if isinstance(entry, dict) and isinstance(entry.get("name"), str):
                counts[entry["name"]] = entry.get("num_examples")
    else:
        return "invalid"
    return counts


def _check_splits(card, issues, total):
    found, _ = _lookup(card, _SPLIT_KEYS)
    if not found:
        issues.append(_issue("missing_splits", "splits",
                             "dataset card needs a non-empty splits mapping"))
        return
    counts = _split_counts(card)
    if counts == "invalid" or not counts:
        issues.append(_issue("invalid_splits", "splits",
                             "splits must be a non-empty object or list"))
        return
    if not any(name.lower() in _RECOGNIZED_SPLITS for name in counts):
        issues.append(_issue("no_standard_split", "splits",
                             "splits needs at least one of train/validation/test"))
    for name, count in counts.items():
        if not _is_int(count) or count <= 0:
            issues.append(_issue("invalid_split_size", f"splits.{name}",
                                 f"splits.{name} needs a positive integer num_examples"))
    if total is not None and all(_is_int(c) for c in counts.values()):
        if sum(counts.values()) != total:
            issues.append(_issue("split_sum_mismatch", "splits",
                                 "split num_examples must sum to the card size"))


def validate_card(card):
    """Validate one dataset-card dict; return a list of issue dicts."""
    if not isinstance(card, dict):
        return [_issue("not_object", "", "dataset card must be an object")]
    issues = []
    _check_name(card, issues)
    _check_provenance(card, issues)
    _check_license(card, issues)
    total = _check_size(card, issues)
    _check_splits(card, issues, total)
    return issues


def lint_card(card):
    issues = validate_card(card)
    return {"schema": SCHEMA, "ok": not issues, "issues": issues}


def lint_cards(data):
    """Lint a card, a list of cards, or a {cards|datasets|entries: [...]} wrapper."""
    if isinstance(data, dict) and not any(k in data for k in _NAME_KEYS + _PROVENANCE_KEYS):
        for key in ("cards", "datasets", "entries", "artifacts"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
    if isinstance(data, dict):
        cards = [data]
    elif isinstance(data, list):
        cards = data
    else:
        return {"schema": SCHEMA, "ok": False, "checked": 0,
                "issues": [_issue("invalid_shape", "", "expected an object or list")]}
    issues = []
    for index, card in enumerate(cards):
        for issue in validate_card(card):
            issues.append({**issue, "index": index})
    return {"schema": SCHEMA, "ok": not issues, "checked": len(cards),
            "issues": issues}


def lint_json_text(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return {"schema": SCHEMA, "ok": False, "checked": 0,
                "issues": [_issue("invalid_json", "", f"invalid JSON: {exc}")]}
    return lint_cards(data)


def lint_file(path):
    return lint_json_text(Path(path).read_text(encoding="utf-8"))


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description="Validate dataset cards.")
    parser.add_argument("paths", nargs="+", help="JSON dataset card file(s)")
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
