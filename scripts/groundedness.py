#!/usr/bin/env python3
"""Groundedness claim-support ratio scorer over JSONL fact-check rows.

Each input line is either a single claim, ``{"claim": <str>, "support": <v>}``
(``--claim-field``/``--support-field`` override the keys), or a record
carrying a ``"claims"`` list of such claim dicts. ``support`` accepts a bool
(True=supported, False=unsupported) or a string: supported/yes/true/1,
partial/half, unsupported/no/false/0, contradicted. ``claim_support_ratio``
weights supported=1, partial=0.5, others=0 over all claims; ``strict_ratio``
counts only full support. ``--min-ratio`` / ``--min-strict-ratio`` exit 2
iff the respective ratio falls below the threshold. Schema
``continuous/groundedness/v1``.
"""
from __future__ import annotations

import argparse
import json
import sys

SCHEMA = "continuous/groundedness/v1"

_WEIGHTS = {"supported": 1.0, "partial": 0.5, "unsupported": 0.0, "contradicted": 0.0}
_ALIASES = {
    "supported": "supported", "yes": "supported", "true": "supported", "1": "supported",
    "partial": "partial", "half": "partial",
    "unsupported": "unsupported", "no": "unsupported", "false": "unsupported", "0": "unsupported",
    "contradicted": "contradicted",
}


def _normalize_support(value, lineno: int) -> str:
    if isinstance(value, bool):
        return "supported" if value else "unsupported"
    if isinstance(value, str) and value.strip().lower() in _ALIASES:
        return _ALIASES[value.strip().lower()]
    raise ValueError(f"line {lineno}: support must be bool or one of {sorted(_ALIASES)}")


def _claim_verdict(obj, lineno: int, claim_field: str, support_field: str) -> str:
    if not isinstance(obj, dict) or claim_field not in obj or support_field not in obj:
        raise ValueError(f"line {lineno}: missing {claim_field!r} or {support_field!r}")
    claim = obj[claim_field]
    if not isinstance(claim, str) or not claim.strip():
        raise ValueError(f"line {lineno}: claim must be a non-empty string")
    return _normalize_support(obj[support_field], lineno)


def load_jsonl(path: str, claim_field: str, support_field: str) -> list[str]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    verdicts: list[str] = []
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
            if "claims" in obj:
                claims = obj["claims"]
                if not isinstance(claims, list) or not claims:
                    raise ValueError(f"line {lineno}: claims must be a non-empty list")
                verdicts.extend(_claim_verdict(c, lineno, claim_field, support_field) for c in claims)
            else:
                verdicts.append(_claim_verdict(obj, lineno, claim_field, support_field))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not verdicts:
        raise ValueError("no claims found")
    return verdicts


def analyze(verdicts: list[str]) -> dict:
    if not verdicts:
        raise ValueError("no claims found")
    counts = {name: verdicts.count(name) for name in _WEIGHTS}
    total = len(verdicts)
    weighted = sum(_WEIGHTS[v] for v in verdicts)
    return {
        "schema": SCHEMA,
        "claims_total": total,
        "counts": counts,
        "claim_support_ratio": weighted / total,
        "strict_ratio": counts["supported"] / total,
        "weighted_support": weighted,
    }


def _check_threshold(name: str, value: float | None) -> None:
    if value is not None and not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be between 0 and 1")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Groundedness claim-support ratio over JSONL fact-check rows")
    p.add_argument("--input", required=True, help="JSONL path, or '-' for stdin")
    p.add_argument("--json", action="store_true")
    p.add_argument("--claim-field", default="claim")
    p.add_argument("--support-field", default="support")
    p.add_argument("--min-ratio", type=float, default=None, help="exit 2 iff claim_support_ratio < threshold")
    p.add_argument("--min-strict-ratio", type=float, default=None, help="exit 2 iff strict_ratio < threshold")
    args = p.parse_args(argv)
    try:
        _check_threshold("--min-ratio", args.min_ratio)
        _check_threshold("--min-strict-ratio", args.min_strict_ratio)
        result = analyze(load_jsonl(args.input, args.claim_field, args.support_field))
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"claim_support_ratio={result['claim_support_ratio']:.4f} strict_ratio={result['strict_ratio']:.4f} "
              f"claims={result['claims_total']} counts={result['counts']}")
    if args.min_ratio is not None and result["claim_support_ratio"] < args.min_ratio:
        return 2
    if args.min_strict_ratio is not None and result["strict_ratio"] < args.min_strict_ratio:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
