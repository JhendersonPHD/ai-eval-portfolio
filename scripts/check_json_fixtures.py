#!/usr/bin/env python3
"""JSON fixture validator (pure Python, stdlib only).

Every sample eval fixture must parse cleanly, be non-empty, stay
within a size budget, and carry no duplicate object keys. Deterministic:
sorted files, no clock/RNG/network.

Default roots: fixtures/ and site/oss-tools/**/fixtures/. A few
fixtures are intentionally broken (schema-drift / bad-parse demos) —
they live in ALLOW_BROKEN and are skipped, not fixed.

Usage: python3 scripts/check_json_fixtures.py [--max-kib 64] [--json]
Exit 0 clean, 1 drift.
"""
import argparse
import json
import sys
from pathlib import Path

DEFAULT_MAX_KIB = 64
ALLOW_BROKEN = {
    "fixtures/json-schema-drift/candidate/broken.json",
    "fixtures/json-schema-drift/baseline/broken.json",
    "fixtures/fixture-schema/doc-d-badparse.json",
}


def _no_dupes(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate key: {key!r}")
        obj[key] = value
    return obj


def check_file(path, repo, max_kib=DEFAULT_MAX_KIB):
    """Return issue strings for one JSON fixture (empty = clean)."""
    rel = str(path.relative_to(repo)) if path.is_relative_to(repo) else str(path)
    if rel in ALLOW_BROKEN:
        return []
    try:
        raw = path.read_bytes()
    except OSError as exc:
        return [f"unreadable: {exc}"]
    if not raw.strip():
        return ["empty file"]
    if len(raw) > max_kib * 1024:
        return [f"{len(raw) / 1024:.1f} KiB > {max_kib} KiB budget"]
    try:
        json.loads(raw.decode("utf-8"), object_pairs_hook=_no_dupes)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        return [f"parse error: {exc}"]
    return []


def discover(repo):
    roots = [repo / "fixtures"]
    roots += sorted(p for p in (repo / "site" / "oss-tools").rglob("fixtures")
                    if p.is_dir())
    files = []
    for root in roots:
        if root.is_dir():
            files += sorted(root.rglob("*.json"))
    return sorted(set(files))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--max-kib", type=int, default=DEFAULT_MAX_KIB)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    repo = Path(__file__).resolve().parents[1]
    results = {}
    for path in discover(repo):
        issues = check_file(path, repo, args.max_kib)
        if issues:
            results[str(path.relative_to(repo))] = issues
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for name, issues in sorted(results.items()):
            for issue in issues:
                print(f"  {name}: {issue}")
        print(f"checked {len(discover(repo))} fixture(s), "
              f"{len(results)} with issues")
    return 0 if not results else 1


if __name__ == "__main__":
    raise SystemExit(main())
