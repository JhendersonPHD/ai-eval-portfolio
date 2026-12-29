#!/usr/bin/env python3
"""Token-budget vs recall@k Pareto table over retrieval eval JSONL.

One record per query: {query_id, ranked, gold}. ranked is a list of
{id|doc_id, tokens|cost} dicts (or plain ids with a parallel ``tokens``
list); gold is a non-empty list of relevant doc ids (or {id: grade} dict,
grade > 0 relevant). For each --budgets token budget, docs are taken in
rank order while cumulative tokens stay <= budget; recall@budget is the
mean fraction of gold retrieved. Also reports recall@k for --ks and the
Pareto frontier (non-dominated budget points: no other point with <= cost
and >= recall, one strict) plus the knee (farthest normalized distance
from the cheapest-to-best-recall chord). --max-cost selects the best
recall point within that budget; exit 2 if its recall < --min-recall.
--generate good|flat|noisy emits deterministic synthetic queries.
Schema continuous/cost-recall/v1. Stdlib only, offline.
"""
from __future__ import annotations

import argparse, json, random, sys

SCHEMA = "continuous/cost-recall/v1"
_MODES = ("good", "flat", "noisy")


def _pick(obj, keys, lineno, where):
    for k in keys:
        if k in obj and obj[k] not in (None, ""):
            return obj[k]
    raise ValueError(f"line {lineno}: {where} missing one of {keys}")


def _doc_id(value, lineno, field):
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError(f"line {lineno}: {field} entries must be str or int")
    doc = str(value).strip()
    if not doc:
        raise ValueError(f"line {lineno}: {field} entries must not be blank")
    return doc


def _tokens(value, lineno):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise ValueError(f"line {lineno}: tokens must be a number >= 0, got {value!r}")
    return float(value)


def _gold(value, lineno):
    if isinstance(value, dict):
        out = [_doc_id(k, lineno, "gold") for k, g in value.items() if isinstance(g, (int, float)) and g > 0]
    elif isinstance(value, list):
        out = [_doc_id(v, lineno, "gold") for v in value]
    else:
        raise ValueError(f"line {lineno}: gold must be a list or dict")
    if not out:
        raise ValueError(f"line {lineno}: gold must be non-empty")
    return out


def load_jsonl(path):
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    queries = []
    try:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected object")
            qid = _pick(obj, ("query_id", "id", "query"), lineno, "query_id")
            if isinstance(qid, bool) or not isinstance(qid, (str, int)) or not str(qid).strip():
                raise ValueError(f"line {lineno}: query_id must be a non-empty string or int")
            ranked_raw = _pick(obj, ("ranked", "rankings", "results"), lineno, "ranked")
            if not isinstance(ranked_raw, list) or not ranked_raw:
                raise ValueError(f"line {lineno}: ranked must be a non-empty list")
            parallel = obj.get("tokens")
            ranked = []
            for entry in ranked_raw:
                if isinstance(entry, dict):
                    doc = _doc_id(_pick(entry, ("id", "doc_id", "doc"), lineno, "ranked"), lineno, "ranked")
                    ranked.append((doc, _tokens(_pick(entry, ("tokens", "cost", "token_cost"), lineno, "ranked"), lineno)))
                else:
                    ranked.append((_doc_id(entry, lineno, "ranked"), None))
            if any(t is None for _, t in ranked):
                if not isinstance(parallel, list) or len(parallel) != len(ranked):
                    raise ValueError(f"line {lineno}: ranked ids need a parallel tokens list of equal length")
                ranked = [(d, _tokens(t, lineno)) for (d, _), t in zip(ranked, parallel)]
            if len({d for d, _ in ranked}) != len(ranked):
                raise ValueError(f"line {lineno}: duplicate ranked doc ids")
            queries.append({"query_id": str(qid), "ranked": ranked,
                            "gold": _gold(_pick(obj, ("gold", "relevance", "relevant"), lineno, "gold"), lineno)})
        if not queries:
            raise ValueError("no records")
        return queries
    finally:
        if path != "-":
            handle.close()


def _recall_at_budget(query, budget):
    gold = set(query["gold"])
    spent, hit = 0.0, set()
    for doc, cost in query["ranked"]:
        if spent + cost > budget:
            break
        spent += cost
        hit.add(doc)
    return len(gold & hit) / len(gold)


def _recall_at_k(query, k):
    gold = set(query["gold"])
    return len(gold & {d for d, _ in query["ranked"][:k]}) / len(gold)


def _frontier(points):
    front = []
    for p in points:
        if not any(q is not p and q["cost"] <= p["cost"] and q["recall"] >= p["recall"]
                   and (q["cost"] < p["cost"] or q["recall"] > p["recall"]) for q in points):
            front.append(p)
    return sorted(front, key=lambda p: p["cost"])


def _knee(frontier):
    if len(frontier) < 3:
        return None
    lo, hi = frontier[0], frontier[-1]
    if lo["cost"] == hi["cost"] or lo["recall"] == hi["recall"]:
        return None
    best, best_d = None, -1.0
    for p in frontier[1:-1]:
        # Perpendicular distance in (cost, recall) range-normalized space.
        x = (p["cost"] - lo["cost"]) / (hi["cost"] - lo["cost"])
        y = (p["recall"] - lo["recall"]) / (hi["recall"] - lo["recall"])
        d = abs(y - x)  # chord is y=x in normalized space
        if d > best_d:
            best, best_d = p, d
    return best


def analyze(queries, budgets, ks):
    if not queries:
        raise ValueError("no records")
    table = [{"cost": b, "recall": sum(_recall_at_budget(q, b) for q in queries) / len(queries),
              "n_queries": len(queries)} for b in budgets]
    frontier = _frontier(table)
    result = {"schema": SCHEMA, "n_queries": len(queries), "budget_table": table,
              "pareto_frontier": frontier, "knee": _knee(frontier),
              "recall_at_k": {str(k): sum(_recall_at_k(q, k) for q in queries) / len(queries) for k in ks}}
    return result


def generate(n, seed, mode):
    if n < 1:
        raise ValueError("n must be >= 1")
    if mode not in _MODES:
        raise ValueError(f"unknown mode {mode!r}")
    rng = random.Random(seed)
    queries = []
    for i in range(n):
        gold = [f"g{i}-{j}" for j in range(rng.randint(1, 3))]
        distractors = [f"d{i}-{j}" for j in range(rng.randint(5, 12))]
        pool = gold + distractors
        if mode == "good":
            rng.shuffle(distractors)
            ranked_ids = gold[:1] + distractors[:3] + gold[1:] + distractors[3:]
        elif mode == "flat":
            rng.shuffle(pool)
            ranked_ids = pool
        else:  # noisy: gold early-ish but shuffled with distractors
            rng.shuffle(pool)
            ranked_ids = pool
        ranked = [(d, float(rng.randint(50, 400))) for d in ranked_ids]
        queries.append({"query_id": f"q{i}", "ranked": ranked, "gold": gold})
    return queries


def main(argv=None):
    p = argparse.ArgumentParser(description="Token-budget vs recall@k Pareto table")
    p.add_argument("--input", default=None, help="JSONL {query_id, ranked, gold} (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N synthetic queries")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", default="good", choices=list(_MODES))
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print queries instead of analysis")
    p.add_argument("--budgets", default="0,100,500,1000,2000,5000", help="comma-separated token budgets")
    p.add_argument("--ks", default="1,3,5,10", help="comma-separated k values for recall@k")
    p.add_argument("--max-cost", type=float, default=None, help="select best recall point with cost <= this")
    p.add_argument("--min-recall", type=float, default=None, help="with --max-cost, exit 2 iff selected recall below this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        budgets = sorted({float(x) for x in args.budgets.split(",") if x.strip()})
        ks = sorted({int(x) for x in args.ks.split(",") if x.strip()})
        if not budgets or any(b < 0 for b in budgets):
            raise ValueError("budgets must be non-empty and >= 0")
        if not ks or any(k < 1 for k in ks):
            raise ValueError("ks must be non-empty and >= 1")
        if args.generate is not None:
            queries = generate(args.generate, args.seed, args.mode)
            if args.emit_jsonl:
                for q in queries:
                    print(json.dumps({"query_id": q["query_id"], "gold": q["gold"],
                                      "ranked": [{"id": d, "tokens": t} for d, t in q["ranked"]]}))
                return 0
        elif args.input:
            queries = load_jsonl(args.input)
        else:
            p.error("--input or --generate required")
        result = analyze(queries, budgets, ks)
        if args.max_cost is not None:
            eligible = [pt for pt in result["budget_table"] if pt["cost"] <= args.max_cost]
            if not eligible:
                raise ValueError(f"no budget point <= max-cost {args.max_cost}")
            result["selected"] = max(eligible, key=lambda pt: pt["recall"])
    except (OSError, ValueError) as exc:
        print(f"cost-recall: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        rows = " ".join(f"cost={pt['cost']:g}:recall={pt['recall']:.4f}" for pt in result["budget_table"])
        print(f"n_queries={result['n_queries']} {rows} frontier_costs={[pt['cost'] for pt in result['pareto_frontier']]}")
    if args.max_cost is not None and args.min_recall is not None and result["selected"]["recall"] < args.min_recall:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
