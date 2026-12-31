#!/usr/bin/env python3
"""diff_eval_results.py — eval results.json diff & regression summary (et6 wave 291).

Compares two ``results.json`` files (the w283 validate_eval_runs contract;
38 live corpus files) metric-by-metric and prints deltas with
pass/regression flags — the engine a month-over-month regression gate needs
(seeded demo-1 agentic-bench-radar, et6-w303):

  * every numeric scalar leaf becomes a metric at its dot path
    (``headline.grounding_accuracy``); lists (Wilson intervals, case
    arrays) and booleans are NOT metrics; ints coerce to float
  * delta = new - old; status ``same`` when |delta| <= --tolerance
    (default 0 → exact equality), else ``improved`` / ``regressed``
    according to direction
  * direction: a metric whose LAST dot-segment contains one of
    loss|error|drift|latency|mae|cost|wrong|missed|overhead|tokens is
    LOWER-is-better; everything else is higher-is-better; exact-dot-path
    overrides ``--lower-better`` / ``--higher-better`` win (a key given to
    BOTH lists → higher wins — pinned law)
  * keys present in only one file → ``added`` / ``removed`` (never a
    regression; structural drift between different studies is not a
    quality signal)

Contract mirrors the siblings (w282 check_internal_links, w283
validate_eval_runs, w285/288 check_dup_json_keys, w289 check_svg_charts,
w290 check_md_code_blocks):

  rc 0  no regressions        rc 2  >=1 regression (CI gate)
  rc 1  usage / IO / bad JSON

  --json   {old_file, new_file, tolerance, metrics, counts,
            old_study, new_study}
  --tolerance FLOAT  |delta| <= tolerance counts as ``same``
  --lower-better KEY / --higher-better KEY  repeatable exact dot-path
  direction overrides (see above).

Stdlib only, read-only, deterministic.
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Dict, List, Optional

_LOWER_KEYWORDS = (
    "loss", "error", "drift", "latency", "mae", "cost",
    "wrong", "missed", "overhead", "tokens",
)
_STATUSES = ("same", "improved", "regressed", "added", "removed")


def numeric_leaves(obj: Any, prefix: str = "") -> Dict[str, float]:
    """Flatten numeric scalar leaves of nested dicts to dot-path → float.

    Lists (any depth), booleans, strings, None, and empty dicts contribute
    no leaves.
    """
    out: Dict[str, float] = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{prefix}.{k}" if prefix else str(k)
            out.update(numeric_leaves(v, p))
    elif isinstance(obj, bool):
        pass  # bools are flags, not metrics (law, pinned)
    elif isinstance(obj, (int, float)):
        out[prefix] = float(obj)
    return out


def _direction(key: str, lower: frozenset, higher: frozenset) -> str:
    if key in higher:
        return "higher"
    if key in lower:
        return "lower"
    leaf = key.rsplit(".", 1)[-1]
    return "lower" if any(kw in leaf for kw in _LOWER_KEYWORDS) else "higher"


def diff_metrics(
    old: Dict[str, Any],
    new: Dict[str, Any],
    tol: float = 0.0,
    lower: Optional[List[str]] = None,
    higher: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """Metric-by-metric diff of two results dicts; sorted by key.

    Each row: {key, old, new, delta, status, direction} with status in
    same|improved|regressed|added|removed and delta = new - old (None for
    added/removed).
    """
    ol, nl = numeric_leaves(old), numeric_leaves(new)
    low, high = frozenset(lower or ()), frozenset(higher or ())
    out: List[Dict[str, Any]] = []
    for key in sorted(set(ol) | set(nl)):
        d = _direction(key, low, high)
        o, n = ol.get(key), nl.get(key)
        if o is None:
            out.append({"key": key, "old": None, "new": n, "delta": None,
                        "status": "added", "direction": d})
            continue
        if n is None:
            out.append({"key": key, "old": o, "new": None, "delta": None,
                        "status": "removed", "direction": d})
            continue
        delta = n - o
        if abs(delta) <= tol:
            status = "same"
        elif d == "lower":
            status = "improved" if delta < 0 else "regressed"
        else:
            status = "improved" if delta > 0 else "regressed"
        out.append({"key": key, "old": o, "new": n, "delta": delta,
                    "status": status, "direction": d})
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("old", help="baseline results.json")
    ap.add_argument("new", help="candidate results.json")
    ap.add_argument("--tolerance", type=float, default=0.0,
                    help="|delta| <= tolerance counts as same (default: exact)")
    ap.add_argument("--lower-better", action="append", default=[], metavar="KEY",
                    help="repeatable exact dot path; direction override")
    ap.add_argument("--higher-better", action="append", default=[], metavar="KEY",
                    help="repeatable exact dot path; wins over --lower-better")
    ap.add_argument("--json", action="store_true", help="print the JSON payload")
    args = ap.parse_args(argv)

    docs: List[Any] = []
    for p in (args.old, args.new):
        try:
            with open(p, encoding="utf-8") as fh:
                docs.append(json.load(fh))
        except (OSError, json.JSONDecodeError) as e:
            print(f"{p}: {e}", file=sys.stderr)
            return 1
    if not all(isinstance(d, dict) for d in docs):
        print("top level must be a JSON object", file=sys.stderr)
        return 1

    metrics = diff_metrics(
        docs[0], docs[1], args.tolerance, args.lower_better, args.higher_better
    )
    counts = {s: 0 for s in _STATUSES}
    for m in metrics:
        counts[m["status"]] += 1

    if args.json:
        payload = {
            "old_file": args.old,
            "new_file": args.new,
            "tolerance": args.tolerance,
            "metrics": metrics,
            "counts": {s: counts[s] for s in _STATUSES},
            "old_study": docs[0].get("study"),
            "new_study": docs[1].get("study"),
        }
        print(json.dumps(payload, indent=1))
    else:
        for m in metrics:
            if m["status"] in ("added", "removed"):
                val = m["old"] if m["status"] == "removed" else m["new"]
                print(f"{m['status']:>9} {m['key']} ({val})")
            else:
                print(
                    f"{m['status']:>9} {m['key']}: {m['old']} -> {m['new']} "
                    f"(delta {m['delta']:+g}, {m['direction']}-is-better)"
                )
        print(
            f"metrics={len(metrics)} same={counts['same']} "
            f"improved={counts['improved']} regressed={counts['regressed']} "
            f"added={counts['added']} removed={counts['removed']}"
        )
    return 2 if counts["regressed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
