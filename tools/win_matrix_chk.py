#!/usr/bin/env python3
"""Pairwise win-matrix symmetry / position-bias audit.

Input JSON: {"labels": [...], "matrix": [[...]], "ties": [[...]]?}
matrix[i][j] = times i, presented FIRST, beat j presented second.
ties[i][j] (optional) = ties for that ordered presentation.
For each unordered pair {i, j}: skew = (wins_ij - wins_ji) /
(wins_ij + wins_ji + ties_ij + ties_ji) — positive means the first
presentation was favoured. Overall skew aggregates all pairs the
same way. Diagonal must be 0. Exit 0 symmetric within --max-skew,
1 some pair exceeds it, 2 bad input. Pairs with total < --min-n are
reported but excluded from the gate. Stdlib only.
"""
import argparse, json, sys
from pathlib import Path

SCHEMA = "l3-portfolio/win-matrix/v1"


class InputError(ValueError):
    pass


def _check_matrix(m, n, name):
    if not isinstance(m, list) or len(m) != n or any(not isinstance(r, list) or len(r) != n for r in m):
        raise InputError(f"{name}: must be a {n}x{n} array")
    for i, row in enumerate(m):
        for j, v in enumerate(row):
            if isinstance(v, bool) or not isinstance(v, int) or v < 0:
                raise InputError(f"{name}[{i}][{j}]: non-negative int required, got {v!r}")
            if i == j and v != 0:
                raise InputError(f"{name}[{i}][{i}]: diagonal must be 0")
    return m


def ingest(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise InputError(f"bad JSON: {e}")
    if not isinstance(data, dict):
        raise InputError("top level must be an object with labels and matrix")
    labels = data.get("labels")
    if not isinstance(labels, list) or not labels or not all(isinstance(x, str) and x for x in labels):
        raise InputError("labels: non-empty list of strings required")
    if len(set(labels)) != len(labels):
        raise InputError("labels: duplicates not allowed")
    if "matrix" not in data:
        raise InputError("matrix: required")
    wins = _check_matrix(data["matrix"], len(labels), "matrix")
    ties = _check_matrix(data["ties"], len(labels), "ties") if "ties" in data and data["ties"] is not None else [[0] * len(labels) for _ in labels]
    return labels, wins, ties


def audit(labels, wins, ties, max_skew=0.2, min_n=1):
    pairs = []
    first = second = 0
    for i in range(len(labels)):
        for j in range(i + 1, len(labels)):
            w_ij, w_ji = wins[i][j], wins[j][i]
            t = ties[i][j] + ties[j][i]
            total = w_ij + w_ji + t
            first += w_ij; second += w_ji
            pairs.append({"a": labels[i], "b": labels[j], "wins_a_first": w_ij,
                          "wins_b_first": w_ji, "ties": t, "total": total,
                          "skew": round((w_ij - w_ji) / total, 12) if total else None,
                          "gated": total >= min_n})
    denom = first + second
    overall = round((first - second) / denom, 12) if denom else None
    gated = [p for p in pairs if p["gated"] and p["skew"] is not None]
    failures = [p for p in gated if abs(p["skew"]) > max_skew]
    return {"schema": SCHEMA, "n_labels": len(labels), "max_skew": max_skew,
            "min_n": min_n, "overall_skew": overall, "first_wins": first,
            "second_wins": second, "max_abs_skew": max((abs(p["skew"]) for p in gated), default=None),
            "mean_abs_skew": round(sum(abs(p["skew"]) for p in gated) / len(gated), 12) if gated else None,
            "pairs": pairs, "failures": failures, "ok": not failures}


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON file, or '-' for stdin")
    ap.add_argument("--max-skew", type=float, default=0.2)
    ap.add_argument("--min-n", type=int, default=1)
    ap.add_argument("--json", action="store_true")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    if not 0.0 <= args.max_skew <= 1.0 or args.min_n < 1:
        print("win_matrix_chk: --max-skew in [0,1], --min-n >= 1", file=sys.stderr)
        return 2
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8-sig")
        result = audit(*ingest(text), max_skew=args.max_skew, min_n=args.min_n)
    except (InputError, OSError) as e:
        print(f"win_matrix_chk: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"overall skew={result['overall_skew']} first_wins={result['first_wins']} "
              f"second_wins={result['second_wins']} max_abs_skew={result['max_abs_skew']} "
              f"failures={len(result['failures'])}/{len(result['pairs'])}")
        for p in result["failures"]:
            print(f"  {p['a']} vs {p['b']}: skew={p['skew']} (first {p['wins_a_first']}, second {p['wins_b_first']}, ties {p['ties']})")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
