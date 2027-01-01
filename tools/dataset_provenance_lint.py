#!/usr/bin/env python3
"""Dataset provenance linter: benchmark specs -> source, license, split, checksum.

Pure Python, stdlib only. Accepts a JSON list, or an object with
``datasets`` / ``benchmarks`` / ``entries`` / ``items`` / ``specs``.
Each spec must record: a name (``name``/``id``), a source
(``source``/``source_id``/``hf_id``/``url``/``path``), a license
(``license``/``license_id``; not unknown/tbd/n-a), a split
(``split``) with a positive split size (``split_size``/``n_items``/
``size``/``count``/``examples``), and a checksum (``checksum``/
``sha256``/``md5``) in hex form of length 32/40/64, optionally
``algo:hex``. --require-revision also flags missing revision.
--json emits schema l3-portfolio/dataset-provenance/v1.
Exit 0 clean, 1 issues, 2 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/dataset-provenance/v1"
_LIST_KEYS = ("datasets", "benchmarks", "entries", "items", "specs")
_NAME_KEYS = ("name", "id", "dataset", "benchmark")
_SOURCE_KEYS = ("source", "source_id", "hf_id", "url", "path")
_LICENSE_KEYS = ("license", "license_id")
_SIZE_KEYS = ("split_size", "n_items", "size", "count", "examples")
_CHECKSUM_KEYS = ("checksum", "sha256", "md5", "sha1")
_PLACEHOLDER_LICENSES = {"unknown", "tbd", "n/a", "na", "none", "-", ""}
_HEX = re.compile(r"^[0-9a-fA-F]+$")
_ALGO_LENGTHS = {"md5": 32, "sha1": 40, "sha256": 64}
_VALID_LENGTHS = {32, 40, 64}


def _first(entry, keys):
    for key in keys:
        value = entry.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return value
    return None


def _checksum_issue(value):
    if ":" in value:
        algo, _, hexpart = value.partition(":")
        algo = algo.strip().lower()
        if algo not in _ALGO_LENGTHS:
            return f"unknown checksum algorithm {algo!r}"
        if len(hexpart) != _ALGO_LENGTHS[algo]:
            return f"{algo} checksum length {len(hexpart)} != {_ALGO_LENGTHS[algo]}"
    elif len(value) not in _VALID_LENGTHS:
        return f"checksum length {len(value)} not in 32/40/64"
    if not _HEX.match(value.rsplit(":", 1)[-1]):
        return "checksum is not hex"
    return None


def check_entry(entry, require_revision=False):
    name = _first(entry, _NAME_KEYS)
    label = str(name) if name is not None else f"entry[{entry.get('_index', '?')}]"
    issues = []
    if name is None:
        issues.append(f"{label}: missing name/id")
    if _first(entry, _SOURCE_KEYS) is None:
        issues.append(f"{label}: missing source (source/source_id/hf_id/url/path)")
    license_ = _first(entry, _LICENSE_KEYS)
    if license_ is None:
        issues.append(f"{label}: missing license")
    elif str(license_).strip().lower() in _PLACEHOLDER_LICENSES:
        issues.append(f"{label}: placeholder license {license_!r}")
    if _first(entry, ("split",)) is None:
        issues.append(f"{label}: missing split")
    size = _first(entry, _SIZE_KEYS)
    if size is None:
        issues.append(f"{label}: missing split size (split_size/n_items/size/count/examples)")
    elif not isinstance(size, (int, float)) or isinstance(size, bool) or size <= 0:
        issues.append(f"{label}: split size must be a positive number, got {size!r}")
    checksum = _first(entry, _CHECKSUM_KEYS)
    if checksum is None:
        issues.append(f"{label}: missing checksum (checksum/sha256/md5)")
    else:
        problem = _checksum_issue(str(checksum))
        if problem:
            issues.append(f"{label}: {problem}")
    if require_revision and _first(entry, ("revision", "commit", "version")) is None:
        issues.append(f"{label}: missing revision")
    return label, issues


def check_entries(entries, require_revision=False):
    issues = []
    for index, entry in enumerate(entries):
        _, entry_issues = check_entry(dict(entry, _index=index), require_revision)
        issues.extend(entry_issues)
    return issues


def extract_entries(data):
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        for key in _LIST_KEYS:
            if isinstance(data.get(key), list):
                rows = data[key]
                break
        else:
            return None, "expected a JSON list or an object with datasets/benchmarks/entries/items/specs"
    else:
        return None, "expected a JSON list or object"
    if not rows:
        return None, "no dataset specs"
    if not all(isinstance(r, dict) for r in rows):
        return None, "every dataset spec must be a JSON object"
    return rows, None


def build_report(entries, require_revision=False):
    issues = check_entries(entries, require_revision)
    return {"schema": SCHEMA, "dataset_count": len(entries),
            "issue_count": len(issues), "issues": issues,
            "require_revision": require_revision}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="dataset/benchmark spec JSON file")
    ap.add_argument("--require-revision", action="store_true")
    ap.add_argument("--json", action="store_true", help="emit the JSON report")
    ap.add_argument("--out", help="write the JSON report here (implies --json)")
    args = ap.parse_args(argv)
    try:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    entries, error = extract_entries(data)
    if error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    report = build_report(entries, args.require_revision)
    if args.json or args.out:
        payload = json.dumps(report, indent=2) + "\n"
        if args.out:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(payload, encoding="utf-8")
        else:
            sys.stdout.write(payload)
    else:
        for issue in report["issues"]:
            print(issue)
        print(f"{report['dataset_count']} dataset(s): {report['issue_count']} issue(s)")
    return 1 if report["issues"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
