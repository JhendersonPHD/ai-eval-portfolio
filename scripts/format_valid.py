#!/usr/bin/env python3
"""JSON-schema structured-output adherence & repair-rate scorer over JSONL.

Input JSONL, one record per completion:
  {"id": str, "schema": {<JSON Schema subset>},
   "completion": str (JSON text) | object,
   "repaired_completion": str | object (optional)}

Supported schema subset: type (string/object/array/number/integer/boolean/
null, or list of types), required, properties, additionalProperties (bool),
enum, items (schema), minLength, minimum, maximum.

Metrics: parse_rate (JSON parses), valid_rate (parses AND validates),
repair_rate (among invalid completions with a repaired_completion, fraction
whose repaired value parses AND validates). Records without a repair are
excluded from repair denominator, not counted as failures.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA = "continuous/format-valid/v1"
_TYPE_CHECKS = {
    "string": lambda v: isinstance(v, str),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "null": lambda v: v is None,
}


def validate(value, schema: dict, path: str = "$") -> list[str]:
    """Return list of error strings; empty = valid."""
    if not isinstance(schema, dict):
        raise TypeError(f"schema at {path} must be an object")
    errors: list[str] = []
    types = schema.get("type")
    if types is not None:
        allowed = [types] if isinstance(types, str) else list(types)
        if not any(_TYPE_CHECKS[t](value) for t in allowed if t in _TYPE_CHECKS):
            return [f"{path}: expected type {allowed}, got {type(value).__name__}"]
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} not in enum {schema['enum']!r}")
    if isinstance(value, str) and "minLength" in schema and len(value) < schema["minLength"]:
        errors.append(f"{path}: length {len(value)} < minLength {schema['minLength']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: {value} < minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: {value} > maximum {schema['maximum']}")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing required {key!r}")
        props = schema.get("properties", {})
        for key, subschema in props.items():
            if key in value:
                errors += validate(value[key], subschema, f"{path}.{key}")
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    errors.append(f"{path}: additional property {key!r}")
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        for i, item in enumerate(value):
            errors += validate(item, schema["items"], f"{path}[{i}]")
    return errors


def _parse_and_validate(raw, schema: dict) -> tuple[bool, bool, list[str]]:
    """Return (parsed, valid, errors). Non-strings are already parsed."""
    if isinstance(raw, str):
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as exc:
            return False, False, [f"$: invalid JSON: {exc.msg}"]
    else:
        value = raw
    errors = validate(value, schema)
    return True, not errors, errors


def score_record(record: dict) -> dict:
    if "schema" not in record or "completion" not in record:
        raise ValueError(f"record needs 'schema' and 'completion': {record!r}")
    parsed, valid, errors = _parse_and_validate(record["completion"], record["schema"])
    repaired = None
    if "repaired_completion" in record and record["repaired_completion"] is not None:
        r_parsed, r_valid, r_errors = _parse_and_validate(
            record["repaired_completion"], record["schema"])
        repaired = {"parsed": r_parsed, "valid": r_valid, "errors": r_errors}
    return {"id": record.get("id"), "parsed": parsed, "valid": valid,
            "errors": errors, "repaired": repaired}


def load_records(path: Path) -> list[dict]:
    records = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{lineno}: invalid JSON: {exc.msg}") from exc
        if not isinstance(record, dict):
            raise ValueError(f"{path}:{lineno}: record must be an object")
        records.append(record)
    return records


def score(records: list[dict]) -> dict:
    per_record = [score_record(r) for r in records]
    n = len(per_record)
    with_repair = [r for r in per_record if not r["valid"] and r["repaired"] is not None]
    return {
        "schema": SCHEMA,
        "total": n,
        "parse_rate": (sum(r["parsed"] for r in per_record) / n) if n else 0.0,
        "valid_rate": (sum(r["valid"] for r in per_record) / n) if n else 0.0,
        "repair_rate": (sum(r["repaired"]["valid"] for r in with_repair) / len(with_repair)) if with_repair else None,
        "repair_denominator": len(with_repair),
        "per_record": per_record,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Structured-output adherence & repair-rate scorer")
    p.add_argument("--input", required=True, help="input JSONL path")
    p.add_argument("--json", action="store_true", help="emit JSON instead of plain text")
    args = p.parse_args(argv)
    path = Path(args.input)
    if not path.is_file():
        print(f"error: no such file: {path}", file=sys.stderr)
        return 1
    try:
        result = score(load_records(path))
    except (ValueError, TypeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"total: {result['total']}")
        print(f"parse_rate: {result['parse_rate']:.4f}")
        print(f"valid_rate: {result['valid_rate']:.4f}")
        print(f"repair_rate: {result['repair_rate'] if result['repair_rate'] is None else f'{result['repair_rate']:.4f}'} (n={result['repair_denominator']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
