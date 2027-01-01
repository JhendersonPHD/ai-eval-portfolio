#!/usr/bin/env python3
"""Tie-adjusted Spearman rho with exact small-n permutation p-value.

Pure Python, stdlib only. Input is JSONL (or a JSON list / ``{"pairs":
...}`` wrapper), one paired observation per line::

    {"x": 0.9, "y": 1}
    {"judge_score": 0.9, "human_score": 1}

X aliases: ``x`` / ``first`` / ``a`` / ``pred`` / ``judge_score``; Y
aliases: ``y`` / ``second`` / ``b`` / ``gold`` / ``human_score`` (numbers
only). Rho is the Pearson correlation of midranks (average ranks for
ties), which is the tie-adjusted Spearman coefficient. The exact
two-sided permutation p-value enumerates all ``n!`` permutations of the
Y values and counts ``|rho_perm| >= |rho_obs|``; it is computed only for
``n <= --max-exact-n`` (default 8, i.e. 40320 permutations), otherwise
``p_value`` is null. A constant X or Y (zero rank variance) gives
``rho``/``p_value`` null.

Schema ``l3-portfolio/spearman-rank/v1``. ``--out`` writes the JSON
report (stdout default). Exit 0 ok, 2 bad input.
"""
import argparse
import itertools
import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/spearman-rank/v1"
_X_KEYS = ("x", "first", "a", "pred", "judge_score")
_Y_KEYS = ("y", "second", "b", "gold", "human_score")


def parse_pairs(data):
    """Normalize JSONL text or parsed JSON into [(x, y)] float pairs."""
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
    elif isinstance(data, dict) and isinstance(data.get("pairs"), list):
        items = data["pairs"]
    else:
        raise ValueError("expected JSONL, a list, or {\"pairs\": [...]}")
    pairs = []
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise ValueError(f"pair {index}: expected an object")
        values = []
        for keys in (_X_KEYS, _Y_KEYS):
            value = next((item[k] for k in keys
                          if isinstance(item.get(k), (int, float))
                          and not isinstance(item.get(k), bool)), None)
            if value is None:
                raise ValueError(f"pair {index}: need numeric x and y")
            values.append(float(value))
        pairs.append(tuple(values))
    if len(pairs) < 2:
        raise ValueError("need at least 2 pairs")
    return pairs


def midranks(values):
    """Average (1-based) ranks; tied values share the mean rank."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        mean_rank = (i + j) / 2 + 1  # 1-based average of positions i..j
        for k in range(i, j + 1):
            ranks[order[k]] = mean_rank
        i = j + 1
    return ranks


def _pearson(xs, ys):
    n = len(xs)
    mean_x, mean_y = sum(xs) / n, sum(ys) / n
    cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    var_x = sum((x - mean_x) ** 2 for x in xs)
    var_y = sum((y - mean_y) ** 2 for y in ys)
    if var_x == 0 or var_y == 0:
        return None
    return cov / (var_x * var_y) ** 0.5


def spearman_rho(pairs):
    """Tie-adjusted Spearman rho; None when either side is constant."""
    return _pearson(midranks([x for x, _ in pairs]), midranks([y for _, y in pairs]))


def exact_p_value(pairs, max_exact_n=8):
    """Two-sided exact permutation p-value, or None when n > max_exact_n."""
    if len(pairs) > max_exact_n:
        return None
    observed = spearman_rho(pairs)
    if observed is None:
        return None
    x_ranks = midranks([x for x, _ in pairs])
    hits = sum(1 for perm in itertools.permutations([y for _, y in pairs])
               if abs(_pearson(x_ranks, midranks(list(perm)))) >= abs(observed) - 1e-12)
    return hits / math.factorial(len(pairs))


def build_report(pairs, max_exact_n=8):
    rho = spearman_rho(pairs)
    p_value = exact_p_value(pairs, max_exact_n)
    return {"schema": SCHEMA, "n": len(pairs), "rho": rho, "p_value": p_value,
            "method": "exact_permutation" if p_value is not None else "n_too_large_or_constant",
            "max_exact_n": max_exact_n}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSONL or JSON file of {x, y} pairs")
    ap.add_argument("--max-exact-n", type=int, default=8)
    ap.add_argument("--json", action="store_true",
                    help="print JSON report (default output)")
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    args = ap.parse_args(argv)
    if args.max_exact_n < 2:
        print("spearman_rank_cli: --max-exact-n must be >= 2", file=sys.stderr)
        return 2
    try:
        text = Path(args.input).read_text(encoding="utf-8")
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = text  # JSONL
        pairs = parse_pairs(data)
    except (OSError, ValueError) as exc:
        print(f"spearman_rank_cli: {exc}", file=sys.stderr)
        return 2
    report = build_report(pairs, args.max_exact_n)
    text_out = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text_out, encoding="utf-8")
    print(text_out, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
