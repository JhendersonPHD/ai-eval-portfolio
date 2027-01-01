"""Benchmark delta table builder (pure Python, stdlib only).

Compare a baseline eval run against a current eval run across many
benchmarks: signed absolute delta, relative percent improvement, and
the change in each benchmark's rank within its own run (rank 1 = best,
per-benchmark direction). Render as Markdown or HTML for showcase
case studies.

Public API:
    relative_improvement(baseline, current, *, higher_is_better=True)
    rank_scores(scores, *, higher_is_better=True)
    build_delta_table(runs, *, higher_is_better=None, baseline_run_id=None,
                      current_run_id=None, sort="rank_delta")
    render_markdown(report), render_html(report)

Input runs: a list of ``{"run_id": str, "scores": {benchmark: number}}``
in chronological order. By default the first run is the baseline and
the last run is the current run; override with explicit run ids.
``higher_is_better`` maps benchmark name -> bool (default True for
benchmarks not listed). Ranking uses competition ranking (1, 2, 2, 4):
tied scores share a rank and the next rank skips. ``rank_delta`` is
``baseline_rank - current_rank`` so positive means the benchmark moved
up the leaderboard. Relative improvement is direction-aware: for
lower-is-better metrics a score drop is a positive improvement.
Relative percent is ``None`` when the baseline score is zero.
"""
import html
import math
import re

SCHEMA = "l3-portfolio/benchmark-table-sort/v1"
_SORTS = ("rank_delta", "relative", "benchmark", "input")
_AIR_GAP_RE = re.compile(r"\bL2\b|GlassThorn|Probate", re.I)


class BenchmarkTableError(ValueError):
    """Raised for malformed runs, directions, or sort keys."""


def _name(value, field):
    if not isinstance(value, str) or not value.strip():
        raise BenchmarkTableError(f"{field} must be a non-empty string")
    name = value.strip()
    if _AIR_GAP_RE.search(name):
        raise BenchmarkTableError(f"{field} {name!r} breaks the L3 air-gap")
    return name


def _number(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise BenchmarkTableError(f"{field} must be a number, got {value!r}")
    if not math.isfinite(value):
        raise BenchmarkTableError(f"{field} must be finite, got {value!r}")
    return float(value)


def relative_improvement(baseline, current, *, higher_is_better=True):
    """Direction-aware relative improvement as a fraction (0.05 = +5%).

    Returns ``None`` when ``baseline`` is zero. Negative means worse.
    """
    base = _number(baseline, "baseline")
    cur = _number(current, "current")
    if base == 0.0:
        return None
    raw = (cur - base) / abs(base)
    return raw if higher_is_better else -raw


def rank_scores(scores, *, higher_is_better=True):
    """Competition ranks for ``{name: score}``; rank 1 is best."""
    if not isinstance(scores, dict) or not scores:
        raise BenchmarkTableError("scores must be a non-empty dict")
    cleaned = {_name(k, "benchmark"): _number(v, f"score for {k!r}")
               for k, v in scores.items()}
    ordered = sorted(cleaned.items(),
                     key=lambda kv: kv[1] if higher_is_better else -kv[1],
                     reverse=True)
    ranks = {}
    prev_score, prev_rank = None, 0
    for position, (name, score) in enumerate(ordered, start=1):
        rank = prev_rank if score == prev_score else position
        ranks[name] = rank
        prev_score, prev_rank = score, rank
    return ranks


def _parse_runs(runs):
    if not isinstance(runs, (list, tuple)) or not runs:
        raise BenchmarkTableError("runs must be a non-empty list")
    parsed, seen = [], set()
    for idx, run in enumerate(runs):
        if not isinstance(run, dict):
            raise BenchmarkTableError(f"runs[{idx}] must be a dict")
        run_id = _name(run.get("run_id"), f"runs[{idx}].run_id")
        if run_id in seen:
            raise BenchmarkTableError(f"duplicate run_id {run_id!r}")
        seen.add(run_id)
        raw_scores = run.get("scores")
        if not isinstance(raw_scores, dict) or not raw_scores:
            raise BenchmarkTableError(f"runs[{idx}].scores must be a non-empty dict")
        scores = {_name(k, f"runs[{idx}] benchmark"): _number(v, f"score for {k!r}")
                  for k, v in raw_scores.items()}
        parsed.append({"run_id": run_id, "scores": scores})
    return parsed


def _parse_directions(higher_is_better):
    if higher_is_better is None:
        return {}
    if not isinstance(higher_is_better, dict):
        raise BenchmarkTableError("higher_is_better must be a dict or None")
    directions = {}
    for name, flag in higher_is_better.items():
        if not isinstance(flag, bool):
            raise BenchmarkTableError(f"higher_is_better[{name!r}] must be a bool")
        directions[_name(name, "higher_is_better key")] = flag
    return directions


def build_delta_table(runs, *, higher_is_better=None, baseline_run_id=None,
                      current_run_id=None, sort="rank_delta"):
    """Build the delta report comparing baseline vs current run.

    Defaults: baseline = first run, current = last run. Rows cover the
    union of benchmarks in the two runs; benchmarks in only one run get
    status ``new``/``dropped`` and ``None`` deltas. ``sort`` is one of
    ``rank_delta`` (default: biggest rank gain first, then relative
    improvement), ``relative`` (direction-aware improvement desc),
    ``benchmark`` (alphabetical), or ``input`` (first-seen order).
    """
    if sort not in _SORTS:
        raise BenchmarkTableError(f"sort must be one of {_SORTS}, got {sort!r}")
    parsed = _parse_runs(runs)
    directions = _parse_directions(higher_is_better)

    def _pick(run_id, default, label):
        if run_id is None:
            return default
        for run in parsed:
            if run["run_id"] == run_id:
                return run
        raise BenchmarkTableError(f"{label} run_id {run_id!r} not found")

    baseline = _pick(baseline_run_id, parsed[0], "baseline")
    current = _pick(current_run_id, parsed[-1], "current")
    if baseline["run_id"] == current["run_id"]:
        raise BenchmarkTableError("baseline and current runs must differ")

    def _direction(name):
        return directions.get(name, True)

    # Rank each benchmark within its own run against the other
    # benchmarks in that run, using its own direction (rank 1 = best).
    def _ranks_for(run):
        ranks = {}
        for name in run["scores"]:
            ranks[name] = _rank_of(run["scores"], name, _direction(name))
        return ranks

    def _rank_of(scores, target, higher_is_better):
        target_score = scores[target]
        better = sum(1 for other, score in scores.items()
                     if other != target and (score > target_score if higher_is_better
                                             else score < target_score))
        return better + 1

    baseline_ranks = _ranks_for(baseline)
    current_ranks = _ranks_for(current)

    order = list(baseline["scores"]) + [n for n in current["scores"]
                                        if n not in baseline["scores"]]
    rows = []
    for name in order:
        in_base, in_curr = name in baseline["scores"], name in current["scores"]
        if in_base and in_curr:
            base, cur = baseline["scores"][name], current["scores"][name]
            rel = relative_improvement(base, cur, higher_is_better=_direction(name))
            if cur == base:
                status = "unchanged"
            elif (cur > base) == _direction(name):
                status = "improved"
            else:
                status = "regressed"
            rows.append({
                "benchmark": name, "status": status,
                "baseline_score": base, "current_score": cur,
                "absolute_delta": cur - base, "relative_pct": None if rel is None else rel * 100.0,
                "baseline_rank": baseline_ranks[name], "current_rank": current_ranks[name],
                "rank_delta": baseline_ranks[name] - current_ranks[name],
            })
        else:
            rows.append({
                "benchmark": name, "status": "new" if in_curr else "dropped",
                "baseline_score": baseline["scores"].get(name),
                "current_score": current["scores"].get(name),
                "absolute_delta": None, "relative_pct": None,
                "baseline_rank": baseline_ranks.get(name),
                "current_rank": current_ranks.get(name),
                "rank_delta": None,
            })

    def _sort_key(row):
        if sort == "rank_delta":
            return (-(row["rank_delta"] or 0),
                    -(row["relative_pct"] or 0.0), row["benchmark"])
        if sort == "relative":
            return (-(row["relative_pct"] or 0.0), row["benchmark"])
        if sort == "benchmark":
            return (row["benchmark"],)
        return (order.index(row["benchmark"]),)

    if sort != "input":
        rows.sort(key=_sort_key)
    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return {
        "schema": SCHEMA, "baseline_run_id": baseline["run_id"],
        "current_run_id": current["run_id"], "sort": sort,
        "counts": counts, "rows": rows,
    }


def _fmt_score(value):
    return "n/a" if value is None else f"{value:.6g}"


def _fmt_signed(value, digits=2):
    return "n/a" if value is None else f"{value:+.{digits}f}"


def render_markdown(report):
    """Markdown table for a report from :func:`build_delta_table`."""
    lines = [
        f"## Benchmark delta: {report['baseline_run_id']} → {report['current_run_id']}",
        "",
        "| Benchmark | Status | Baseline | Current | Delta | Relative % | Baseline rank | Current rank | Rank delta |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in report["rows"]:
        lines.append(
            f"| {row['benchmark']} | {row['status']} | {_fmt_score(row['baseline_score'])} "
            f"| {_fmt_score(row['current_score'])} | {_fmt_signed(row['absolute_delta'], 6)} "
            f"| {_fmt_signed(row['relative_pct'])} | {_fmt_score(row['baseline_rank'])} "
            f"| {_fmt_score(row['current_rank'])} | {_fmt_signed(row['rank_delta'], 0)} |")
    return "\n".join(lines) + "\n"


def render_html(report):
    """Escaped HTML table for a report from :func:`build_delta_table`."""
    cells = "".join(
        "<tr>"
        f"<td>{html.escape(row['benchmark'])}</td><td>{html.escape(row['status'])}</td>"
        f"<td>{_fmt_score(row['baseline_score'])}</td><td>{_fmt_score(row['current_score'])}</td>"
        f"<td>{_fmt_signed(row['absolute_delta'], 6)}</td><td>{_fmt_signed(row['relative_pct'])}</td>"
        f"<td>{_fmt_score(row['baseline_rank'])}</td><td>{_fmt_score(row['current_rank'])}</td>"
        f"<td>{_fmt_signed(row['rank_delta'], 0)}</td></tr>"
        for row in report["rows"])
    return (
        f"<table><caption>Benchmark delta: {html.escape(report['baseline_run_id'])} "
        f"→ {html.escape(report['current_run_id'])}</caption>"
        "<thead><tr><th>Benchmark</th><th>Status</th><th>Baseline</th><th>Current</th>"
        "<th>Delta</th><th>Relative %</th><th>Baseline rank</th><th>Current rank</th>"
        "<th>Rank delta</th></tr></thead>"
        f"<tbody>{cells}</tbody></table>")
