"""Benchmark Delta Lab parity module (pure Python, stdlib only).

Client-side mirror of ``site/benchmark-delta-lab.js``: compare a
baseline eval run against a current run, computing signed absolute
delta, direction-aware relative %, and per-benchmark competition
ranks within each run (rank 1 = best; ``rank_delta`` positive means
the benchmark moved up). Same semantics as ``benchmark_table_sort.py``.

Public API:
    relative_improvement(baseline, current, *, higher_is_better=True)
    rank_of(scores, target, *, higher_is_better=True)
    build_delta_table(baseline, current, *, lower_is_better=())
    command_snippet(baseline_path, current_path)
    main(argv)
"""
import argparse
import json
import math
import sys

SCHEMA = "l3-portfolio/benchmark-delta-lab/v1"


class DeltaLabError(ValueError):
    """Raised for malformed run documents."""


def _number(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise DeltaLabError(f"{field} must be a finite number, got {value!r}")
    return float(value)


def relative_improvement(baseline, current, *, higher_is_better=True):
    """Direction-aware relative improvement as a fraction; None if baseline is 0."""
    base, cur = _number(baseline, "baseline"), _number(current, "current")
    if base == 0.0:
        return None
    raw = (cur - base) / abs(base)
    return raw if higher_is_better else -raw


def rank_of(scores, target, *, higher_is_better=True):
    """Competition rank of ``target`` within ``scores`` (1 = best)."""
    target_score = _number(scores.get(target), f"score for {target!r}")
    better = sum(1 for name, score in scores.items()
                 if name != target and (score > target_score if higher_is_better
                                        else score < target_score))
    return better + 1


def _parse_run(run, label):
    if not isinstance(run, dict) or not isinstance(run.get("scores"), dict) or not run["scores"]:
        raise DeltaLabError(f"{label} run needs a non-empty 'scores' dict")
    run_id = run.get("run_id")
    if not isinstance(run_id, str) or not run_id.strip():
        raise DeltaLabError(f"{label} run needs a non-empty 'run_id'")
    scores = {str(k): _number(v, f"{label} score for {k!r}") for k, v in run["scores"].items()}
    return {"run_id": run_id.strip(), "scores": scores}


def build_delta_table(baseline, current, *, lower_is_better=()):
    """Delta rows for the union of benchmarks, sorted by rank_delta desc."""
    base, curr = _parse_run(baseline, "baseline"), _parse_run(current, "current")
    if base["run_id"] == curr["run_id"]:
        raise DeltaLabError("baseline and current run_id must differ")
    lower = {str(n) for n in lower_is_better}
    rows = []
    for name in list(base["scores"]) + [n for n in curr["scores"] if n not in base["scores"]]:
        higher = name not in lower
        if name in base["scores"] and name in curr["scores"]:
            rel = relative_improvement(base["scores"][name], curr["scores"][name],
                                       higher_is_better=higher)
            if curr["scores"][name] == base["scores"][name]:
                status = "unchanged"
            elif (curr["scores"][name] > base["scores"][name]) == higher:
                status = "improved"
            else:
                status = "regressed"
            rows.append({
                "benchmark": name, "status": status,
                "baseline_score": base["scores"][name],
                "current_score": curr["scores"][name],
                "absolute_delta": curr["scores"][name] - base["scores"][name],
                "relative_pct": None if rel is None else rel * 100.0,
                "baseline_rank": rank_of(base["scores"], name, higher_is_better=higher),
                "current_rank": rank_of(curr["scores"], name, higher_is_better=higher),
            })
        else:
            rows.append({
                "benchmark": name, "status": "new" if name in curr["scores"] else "dropped",
                "baseline_score": base["scores"].get(name),
                "current_score": curr["scores"].get(name),
                "absolute_delta": None, "relative_pct": None,
                "baseline_rank": rank_of(base["scores"], name, higher_is_better=higher)
                if name in base["scores"] else None,
                "current_rank": rank_of(curr["scores"], name, higher_is_better=higher)
                if name in curr["scores"] else None,
            })
    for row in rows:
        row["rank_delta"] = (row["baseline_rank"] - row["current_rank"]
                             if row["baseline_rank"] is not None and row["current_rank"] is not None
                             else None)
    rows.sort(key=lambda r: (-(r["rank_delta"] or 0), -(r["relative_pct"] or 0.0), r["benchmark"]))
    return {"schema": SCHEMA, "baseline_run_id": base["run_id"],
            "current_run_id": curr["run_id"], "rows": rows}


def command_snippet(baseline_path="baseline.json", current_path="current.json"):
    """Reproducible offline command for the lab's current inputs."""
    return (f"python3 benchmark_delta_lab.py --baseline {baseline_path} "
            f"--current {current_path}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Benchmark delta table (baseline vs current run).")
    parser.add_argument("--baseline", required=True, help="baseline run JSON file")
    parser.add_argument("--current", required=True, help="current run JSON file")
    parser.add_argument("--lower-is-better", default="", help="comma-separated benchmark names")
    args = parser.parse_args(argv)
    with open(args.baseline, encoding="utf-8") as fh:
        baseline = json.load(fh)
    with open(args.current, encoding="utf-8") as fh:
        current = json.load(fh)
    lower = [n.strip() for n in args.lower_is_better.split(",") if n.strip()]
    report = build_delta_table(baseline, current, lower_is_better=lower)
    print(f"## Benchmark delta: {report['baseline_run_id']} -> {report['current_run_id']}")
    print("| Benchmark | Status | Baseline | Current | Delta | Relative % | Baseline rank | Current rank | Rank delta |")
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for row in report["rows"]:
        fmt = lambda v: "n/a" if v is None else f"{v:.6g}"
        print(f"| {row['benchmark']} | {row['status']} | {fmt(row['baseline_score'])} "
              f"| {fmt(row['current_score'])} | {fmt(row['absolute_delta'])} "
              f"| {fmt(row['relative_pct'])} | {fmt(row['baseline_rank'])} "
              f"| {fmt(row['current_rank'])} | {fmt(row['rank_delta'])} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
