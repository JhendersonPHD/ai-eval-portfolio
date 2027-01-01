#!/usr/bin/env python3
"""Reproducible eval delta badge formatter (stdlib only).

Baseline-vs-variant comparisons (``{comparisons: [...]}`` or a bare list;
each entry needs ``id`` and ``metric`` plus ``baseline``/``variant`` values,
also accepted as ``baseline_value``/``base`` and ``variant_value``/
``candidate``/``new_value``, as numbers or numeric strings) -> clean,
rounded badge JSON: absolute delta, relative delta in percent, and an
improved/regressed/unchanged verdict honouring ``direction``
(``higher_better`` default, or ``lower_better`` for latency/error rates).
Rounding is Decimal ROUND_HALF_UP at ``--decimals`` (default 2) so the
same input always yields byte-identical badges. Relative delta is null
when baseline is 0. Strict L3 air-gap: L2/GlassThorn leaks are issues.
Exit 0 when every entry formats, 2 on bad input, --json/--out.
"""
import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

SCHEMA = "l3-portfolio/metric-delta-fmt/v1"
_DIRECTIONS = ("higher_better", "lower_better")
_BASE_KEYS = ("baseline", "baseline_value", "base")
_VARIANT_KEYS = ("variant", "variant_value", "candidate", "new_value")


class InputError(ValueError):
    pass


def _to_decimal(value, field, index):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise InputError(f"entry {index}: {field} must be a number")
    try:
        dec = Decimal(str(value).strip())
    except InvalidOperation:
        raise InputError(f"entry {index}: {field} is not numeric: {value!r}") from None
    if not dec.is_finite():
        raise InputError(f"entry {index}: {field} must be finite")
    return dec


def _pick(entry, keys):
    for key in keys:
        if key in entry:
            return entry[key]
    return None


def _fmt(dec, decimals):
    """Round HALF_UP and render with exactly ``decimals`` places."""
    quantum = Decimal(1).scaleb(-decimals)
    return format(dec.quantize(quantum, rounding=ROUND_HALF_UP), f".{decimals}f")


def _signed(text):
    return text if text.startswith("-") else "+" + text


def format_comparisons(data, decimals=2, default_direction="higher_better"):
    if not isinstance(decimals, int) or isinstance(decimals, bool) or not 0 <= decimals <= 6:
        raise InputError("--decimals must be an integer 0..6")
    if default_direction not in _DIRECTIONS:
        raise InputError(f"direction must be one of {_DIRECTIONS}")
    if isinstance(data, dict):
        entries = next((data[k] for k in ("comparisons", "deltas", "entries", "metrics")
                        if isinstance(data.get(k), list)), None)
    elif isinstance(data, list):
        entries = data
    else:
        entries = None
    if not entries:
        raise InputError("input must be {comparisons: [...]} or a bare entry list")
    rows, seen = [], set()
    for index, entry in enumerate(entries, 1):
        if not isinstance(entry, dict):
            raise InputError(f"entry {index}: object required")
        entry_id = entry.get("id") or entry.get("name")
        metric = entry.get("metric")
        if not isinstance(entry_id, str) or not entry_id.strip():
            raise InputError(f"entry {index}: non-empty id/name required")
        if not isinstance(metric, str) or not metric.strip():
            raise InputError(f"entry {index}: non-empty metric required")
        if entry_id.strip() in seen:
            raise InputError(f"entry {index}: duplicate id {entry_id.strip()!r}")
        seen.add(entry_id.strip())
        baseline = _to_decimal(_pick(entry, _BASE_KEYS), "baseline", index)
        variant = _to_decimal(_pick(entry, _VARIANT_KEYS), "variant", index)
        direction = entry.get("direction", default_direction)
        if direction not in _DIRECTIONS:
            raise InputError(f"entry {index}: direction must be one of {_DIRECTIONS}")
        abs_delta = variant - baseline
        rel_pct = None if baseline == 0 else abs_delta / baseline * 100
        if abs_delta == 0:
            verdict, color = "unchanged", "gray"
        elif (abs_delta > 0) == (direction == "higher_better"):
            verdict, color = "improved", "green"
        else:
            verdict, color = "regressed", "red"
        issues = []
        for field in ("id", "metric"):
            if re.search(r"\bL2\b|GlassThorn", str(entry.get(field, "")), re.IGNORECASE):
                issues.append({"kind": "air_gap",
                               "detail": f"{field} breaks the strict L3 air-gap"})
        abs_text = _signed(_fmt(abs_delta, decimals))
        rel_text = None if rel_pct is None else _signed(_fmt(rel_pct, decimals))
        badge = abs_text if rel_text is None else f"{abs_text} ({rel_text}%)"
        rows.append({
            "id": entry_id.strip(), "metric": metric.strip(),
            "baseline": float(_fmt(baseline, decimals)),
            "variant": float(_fmt(variant, decimals)),
            "absolute_delta": float(_fmt(abs_delta, decimals)),
            "relative_delta_pct": None if rel_pct is None else float(_fmt(rel_pct, decimals)),
            "direction": direction, "verdict": verdict, "color": color,
            "badge": badge,
            "label": f"{metric.strip()}: {_fmt(baseline, decimals)} -> "
                     f"{_fmt(variant, decimals)} ({badge})",
            "ok": not issues, "issues": issues,
        })
    summary = {"schema": SCHEMA, "entries": len(rows),
               "pass": sum(r["ok"] for r in rows), "fail": sum(not r["ok"] for r in rows),
               "improved": sum(r["verdict"] == "improved" for r in rows),
               "regressed": sum(r["verdict"] == "regressed" for r in rows),
               "unchanged": sum(r["verdict"] == "unchanged" for r in rows)}
    return rows, summary


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="comparisons JSON file, or - for stdin")
    ap.add_argument("--decimals", type=int, default=2, help="rounding places 0..6 (default 2)")
    ap.add_argument("--direction", default="higher_better", choices=_DIRECTIONS,
                    help="default direction for entries without one")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write JSON report to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        rows, summary = format_comparisons(json.loads(text), args.decimals, args.direction)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        print(f"metric_delta_fmt: {exc}", file=sys.stderr)
        return 2
    if args.json:
        payload = json.dumps({"rows": rows, **summary}, indent=2) + "\n"
    else:
        lines = [f"{r['id']}: {r['label']} [{r['verdict']}]"
                 + (f" ({'; '.join(i['detail'] for i in r['issues'])})" if r["issues"] else "")
                 for r in rows]
        lines.append(f"{summary['improved']} improved, {summary['regressed']} regressed, "
                     f"{summary['unchanged']} unchanged")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 0 if summary["fail"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
