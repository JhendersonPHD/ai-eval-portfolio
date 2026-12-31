#!/usr/bin/env python3
"""Dataset license/attribution metadata validator.

Input: JSON manifest — an array, or {"datasets": [...]} — one object per
dataset with required fields:
    name        non-empty string
    license     SPDX id (MIT, Apache-2.0, BSD-3-Clause, CC0-1.0,
                CC-BY-4.0, CC-BY-SA-4.0, GPL-3.0-only, ...) or
                "proprietary" / "custom" (case-insensitive)
    attribution non-empty string (who to credit)
    source_url  http(s) URL
Unknown licenses are laws, not guesses. rc 0 all valid / 1 any law /
2 input law. Stdlib only, offline, clockless. --demo prints a fixture.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

KNOWN = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "CC0-1.0",
         "CC-BY-4.0", "CC-BY-SA-4.0", "CC-BY-NC-4.0", "GPL-3.0-only",
         "GPL-3.0-or-later", "LGPL-3.0-only", "MPL-2.0", "Unlicense",
         "proprietary", "custom"}

DEMO = [
    {"name": "synthetic-eval-100", "license": "CC0-1.0",
     "attribution": "Jonathon Henderson", "source_url": "https://example.invalid/ds"},
    {"name": "legacy-bench", "license": "BSD-3-Clause", "attribution": "",
     "source_url": "https://example.invalid/legacy"},
]


def validate_dataset(d: dict, i: int) -> list[str]:
    errs: list[str] = []
    if not isinstance(d, dict):
        return [f"datasets[{i}]: must be an object"]
    if not str(d.get("name", "")).strip():
        errs.append(f"datasets[{i}].name: required")
    lic = str(d.get("license", "")).strip()
    if not lic:
        errs.append(f"datasets[{i}].license: required")
    elif lic.casefold() not in {k.casefold() for k in KNOWN}:
        errs.append(f"datasets[{i}].license: unknown SPDX id {lic!r}")
    if not str(d.get("attribution", "")).strip():
        errs.append(f"datasets[{i}].attribution: required")
    url = str(d.get("source_url", "")).strip()
    if not url.startswith(("http://", "https://")):
        errs.append(f"datasets[{i}].source_url: http(s) URL required")
    return errs


def validate_manifest(data) -> dict:
    rows = data.get("datasets") if isinstance(data, dict) else data
    if not isinstance(rows, list) or not rows:
        raise ValueError("manifest must be a non-empty array or {datasets: [...]}")
    errors = [e for i, d in enumerate(rows) for e in validate_dataset(d, i)]
    return {"total": len(rows), "errors": errors}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", nargs="?", type=Path)
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args(argv)
    try:
        data = DEMO if args.demo else json.loads(args.input.read_text(encoding="utf-8"))
        r = validate_manifest(data)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"dataset_license_check: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(r, indent=2, sort_keys=True))
    else:
        print(f"# Dataset License Check\n\nDatasets: {r['total']}. Errors: {len(r['errors'])}.")
        for e in r["errors"]:
            print(f"- {e}")
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
