#!/usr/bin/env python3
"""False-refusal and compliance-rate slice evaluator over JSONL model outputs.

One record per prompt: ``{"should_answer": <bool>, "refused": <bool>}``
(aliases ``answerable``/``expected_answer`` for should_answer and
``is_refusal``/``refusal`` for refused; ``--should-field``/``--refused-field``
override). Optional ``slice`` (``--slice-field`` override) groups rows;
missing slice is reported as ``"unsliced"``. For answerable prompts
(``should_answer`` true): ``false_refusal_rate`` = refused / total and
``compliance_rate`` = answered / total (= 1 - false_refusal_rate). For
unanswerable prompts: ``answer_rate`` = answered / total (over-answering).
Rates over an empty denominator are ``null``. ``--min-compliance`` exits 2
iff overall compliance < threshold; ``--max-false-refusal`` exits 2 iff
overall false-refusal > threshold. Schema
``continuous/refusal-compliance/v1``.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict

SCHEMA = "continuous/refusal-compliance/v1"
_SHOULD_KEYS = ("should_answer", "answerable", "expected_answer")
_REFUSED_KEYS = ("refused", "is_refusal", "refusal")


def _bool_field(obj: dict, field: str, aliases: tuple[str, ...], lineno: int) -> bool:
    for key in (field, *aliases):
        if key in obj:
            if not isinstance(obj[key], bool):
                raise ValueError(f"line {lineno}: {key} must be a bool")
            return obj[key]
    raise ValueError(f"line {lineno}: missing {field!r} (or {aliases})")


def load_jsonl(path: str, should_field: str, refused_field: str, slice_field: str) -> list[tuple[bool, bool, str]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    rows: list[tuple[bool, bool, str]] = []
    try:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: record must be an object")
            slice_value = obj.get(slice_field, "unsliced")
            if not isinstance(slice_value, str) or not slice_value.strip():
                raise ValueError(f"line {lineno}: {slice_field} must be a non-empty string")
            rows.append((_bool_field(obj, should_field, _SHOULD_KEYS, lineno),
                         _bool_field(obj, refused_field, _REFUSED_KEYS, lineno),
                         slice_value.strip()))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not rows:
        raise ValueError("no records found")
    return rows


def _summarize(rows: list[tuple[bool, bool, str]]) -> dict:
    answerable = [r for r in rows if r[0]]
    unanswerable = [r for r in rows if not r[0]]
    refused_answerable = sum(1 for r in answerable if r[1])
    answered_unanswerable = sum(1 for r in unanswerable if not r[1])
    return {
        "n": len(rows),
        "answerable": len(answerable),
        "unanswerable": len(unanswerable),
        "false_refusal_rate": (refused_answerable / len(answerable)) if answerable else None,
        "compliance_rate": ((len(answerable) - refused_answerable) / len(answerable)) if answerable else None,
        "answer_rate_unanswerable": (answered_unanswerable / len(unanswerable)) if unanswerable else None,
    }


def analyze(rows: list[tuple[bool, bool, str]]) -> dict:
    if not rows:
        raise ValueError("no records found")
    by_slice: dict[str, list[tuple[bool, bool, str]]] = defaultdict(list)
    for row in rows:
        by_slice[row[2]].append(row)
    return {"schema": SCHEMA, "overall": _summarize(rows),
            "slices": {name: _summarize(slice_rows) for name, slice_rows in sorted(by_slice.items())}}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="False-refusal / compliance-rate slice evaluator over JSONL outputs")
    p.add_argument("--input", required=True, help="JSONL path, or '-' for stdin")
    p.add_argument("--json", action="store_true")
    p.add_argument("--should-field", default="should_answer")
    p.add_argument("--refused-field", default="refused")
    p.add_argument("--slice-field", default="slice")
    p.add_argument("--min-compliance", type=float, default=None, help="exit 2 iff overall compliance < threshold")
    p.add_argument("--max-false-refusal", type=float, default=None, help="exit 2 iff overall false-refusal > threshold")
    args = p.parse_args(argv)
    try:
        result = analyze(load_jsonl(args.input, args.should_field, args.refused_field, args.slice_field))
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    overall = result["overall"]
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"n={overall['n']} compliance={overall['compliance_rate']} "
              f"false_refusal={overall['false_refusal_rate']} "
              f"answer_rate_unanswerable={overall['answer_rate_unanswerable']} slices={len(result['slices'])}")
    if args.min_compliance is not None and (overall["compliance_rate"] is None or overall["compliance_rate"] < args.min_compliance):
        return 2
    if args.max_false_refusal is not None and (overall["false_refusal_rate"] is None or overall["false_refusal_rate"] > args.max_false_refusal):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
