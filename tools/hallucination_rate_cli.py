#!/usr/bin/env python3
"""Groundedness claim-rate: supported/unsupported ratios with Wilson CIs.

Pure Python, stdlib only. Input is JSONL (or a JSON list / ``{"claims":
...}`` wrapper), one claim per line::

    {"supported": true, "slice": "retrieval"}
    {"verdict": "unsupported", "group": "generation"}

Verdict aliases: ``supported`` / ``grounded`` / ``verdict`` accepting
true/false, 0/1, or ``"supported"``/``"unsupported"`` (case-insensitive).
Optional ``slice`` / ``group`` / ``category`` / ``difficulty`` gives
per-slice breakdowns; claims without one land in ``"unspecified"``.

For each slice (and overall) reports ``n``, ``n_supported``,
``n_unsupported``, ``supported_rate``, ``unsupported_rate`` (the
hallucination rate) and a Wilson score interval for the supported rate
at ``--level`` (90/95/99; z = 1.6448536269514722 / 1.959963984540054 /
2.5758293035489004). The unsupported CI is the complement (bounds
swapped). Wilson intervals stay in [0, 1] and behave at the edges
(p = 0 or 1), unlike the normal approximation.

Schema ``l3-portfolio/hallucination-rate/v1``. ``--out`` writes the JSON
report (stdout default). Exit 0 ok, 2 bad input.
"""
import argparse
import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/hallucination-rate/v1"
_VERDICT_KEYS = ("supported", "grounded", "verdict")
_SLICE_KEYS = ("slice", "group", "category", "difficulty")
_Z_BY_LEVEL = {90: 1.6448536269514722, 95: 1.959963984540054, 99: 2.5758293035489004}


def parse_claims(data):
    """Normalize JSONL text or parsed JSON into [(supported, slice)]."""
    if isinstance(data, str):
        items = []
        for lineno, line in enumerate(data.splitlines(), 1):
            if not line.strip():
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: bad JSON: {exc}") from exc
    elif isinstance(data, list):
        items = data
    elif isinstance(data, dict) and isinstance(data.get("claims"), list):
        items = data["claims"]
    else:
        raise ValueError("expected JSONL, a list, or {\"claims\": [...]}")
    claims = []
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise ValueError(f"claim {index}: expected an object")
        verdict = next((item[k] for k in _VERDICT_KEYS if item.get(k) is not None), None)
        if isinstance(verdict, bool):
            supported = verdict
        elif verdict in (0, 1):
            supported = bool(verdict)
        elif isinstance(verdict, str) and verdict.strip().lower() in ("supported", "unsupported"):
            supported = verdict.strip().lower() == "supported"
        else:
            raise ValueError(f"claim {index}: supported must be true/false, 0/1, or supported/unsupported")
        slice_name = next((item[k] for k in _SLICE_KEYS
                           if isinstance(item.get(k), str) and item[k].strip()), "unspecified")
        claims.append((supported, slice_name))
    if not claims:
        raise ValueError("need at least 1 claim")
    return claims


def wilson_interval(successes, n, level=95):
    """Wilson score interval (lo, hi) for a binomial proportion."""
    if n == 0:
        return None, None
    z = _Z_BY_LEVEL[level]
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def _summary(claims, level):
    n = len(claims)
    supported = sum(1 for ok, _ in claims if ok)
    lo, hi = wilson_interval(supported, n, level)
    return {
        "n": n, "n_supported": supported, "n_unsupported": n - supported,
        "supported_rate": supported / n if n else None,
        "unsupported_rate": (n - supported) / n if n else None,
        "supported_ci": {"lo": lo, "hi": hi} if lo is not None else None,
        "unsupported_ci": {"lo": 1 - hi, "hi": 1 - lo} if lo is not None else None,
    }


def build_report(claims, level=95):
    report = {"schema": SCHEMA, "level": level,
              "overall": _summary(claims, level), "slices": {}}
    for slice_name in sorted({name for _, name in claims}):
        report["slices"][slice_name] = _summary(
            [claim for claim in claims if claim[1] == slice_name], level)
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSONL or JSON file of claim verdicts")
    ap.add_argument("--level", type=int, default=95, choices=sorted(_Z_BY_LEVEL))
    ap.add_argument("--json", action="store_true",
                    help="print JSON report (default output)")
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    args = ap.parse_args(argv)
    try:
        text = Path(args.input).read_text(encoding="utf-8")
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = text  # JSONL
        claims = parse_claims(data)
    except (OSError, ValueError) as exc:
        print(f"hallucination_rate_cli: {exc}", file=sys.stderr)
        return 2
    report = build_report(claims, args.level)
    text_out = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text_out, encoding="utf-8")
    print(text_out, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
