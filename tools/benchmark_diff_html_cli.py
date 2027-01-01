#!/usr/bin/env python3
"""Color-coded side-by-side HTML diff of two eval JSON runs (stdlib only).

Input shapes (each file independently):
  * ``{"metrics": {name: number | {"value": n, "direction": "higher"|"lower",
    "higher_is_better": bool}}, "slices": {slice: {name: ...}}}``
  * ``{"results": [{"metric"|"name": str, "value": number, ...}, ...]}``
  * flat object ``{metric: number}`` (non-numeric leaves ignored).

Rows are classified gain / regression / unchanged (within ``--tolerance``),
added, or removed. Direction defaults to higher-is-better; per-metric
``direction``/``higher_is_better`` and ``--direction NAME:higher|lower``
overrides decide gain vs regression. Renders a standalone, dependency-free
HTML page: one table for top-level metrics plus one per slice, rows tinted
by status, all values HTML-escaped, no external assets. ``--json`` prints
the structured diff instead. Exit 0 no regressions, 1 >=1 regression, 2 bad input.
"""
import argparse
import html
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/benchmark-diff-html/v1"
_DIRECTIONS = ("higher", "lower")
_STATUSES = ("gain", "regression", "unchanged", "added", "removed")


class InputError(ValueError):
    pass


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _parse_metric(entry, where):
    if _is_number(entry):
        return float(entry), "higher"
    if isinstance(entry, dict) and _is_number(entry.get("value")):
        if "direction" in entry:
            if entry["direction"] not in _DIRECTIONS:
                raise InputError(f"{where}: direction must be higher or lower")
            return float(entry["value"]), entry["direction"]
        if isinstance(entry.get("higher_is_better"), bool):
            return float(entry["value"]), "higher" if entry["higher_is_better"] else "lower"
        return float(entry["value"]), "higher"
    raise InputError(f"{where}: metric must be a number or {{value, direction}}")


def load_run(path):
    """Return (metrics, slices): {name: (value, direction)} / {slice: {...}}."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InputError(f"{path}: {exc}") from exc
    if not isinstance(doc, dict):
        raise InputError(f"{path}: eval run must be a JSON object")
    if isinstance(doc.get("metrics"), dict):
        metrics = {name: _parse_metric(e, f"{path} metrics.{name}")
                   for name, e in doc["metrics"].items()}
    elif isinstance(doc.get("results"), list):
        metrics = {}
        for n, row in enumerate(doc["results"], 1):
            if not isinstance(row, dict):
                raise InputError(f"{path} results[{n}]: object required")
            name = next((row[a] for a in ("metric", "name", "key") if isinstance(row.get(a), str)), None)
            if not name or "value" not in row:
                raise InputError(f"{path} results[{n}]: non-empty metric/name and value required")
            metrics[name] = _parse_metric(row, f"{path} results[{n}]")
    else:
        metrics = {name: (float(v), "higher") for name, v in doc.items() if _is_number(v)}
        if not metrics:
            raise InputError(f"{path}: no numeric metrics found")
    slices = {}
    for slice_name, body in doc.get("slices", {}).items():
        if not isinstance(body, dict):
            raise InputError(f"{path} slices.{slice_name}: must be an object")
        slices[slice_name] = {name: _parse_metric(e, f"{path} slices.{slice_name}.{name}")
                              for name, e in body.items()}
    return metrics, slices


def _classify(old, new, direction, tolerance):
    if abs(new - old) <= tolerance:
        return "unchanged"
    improved = new > old if direction == "higher" else new < old
    return "gain" if improved else "regression"


def _diff_section(old, new, tolerance, directions):
    rows = []
    for name in sorted(set(old) | set(new)):
        if name not in old:
            rows.append({"metric": name, "status": "added", "old": None,
                         "new": new[name][0], "delta": None,
                         "direction": directions.get(name, new[name][1])})
        elif name not in new:
            rows.append({"metric": name, "status": "removed", "old": old[name][0],
                         "new": None, "delta": None,
                         "direction": directions.get(name, old[name][1])})
        else:
            ov, nv = old[name][0], new[name][0]
            direction = directions.get(name, old[name][1])
            rows.append({"metric": name, "status": _classify(ov, nv, direction, tolerance),
                         "old": ov, "new": nv, "delta": nv - ov, "direction": direction})
    return rows


def diff_runs(old_metrics, old_slices, new_metrics, new_slices,
              tolerance=0.0, directions=None):
    """Structured diff: top-level metrics + per-slice rows, with status counts."""
    directions = directions or {}
    metrics = _diff_section(old_metrics, new_metrics, tolerance, directions)
    slices = {name: _diff_section(old_slices.get(name, {}), new_slices.get(name, {}),
                                  tolerance, directions)
              for name in sorted(set(old_slices) | set(new_slices))}
    counts = {status: 0 for status in _STATUSES}
    for row in metrics + [r for rows in slices.values() for r in rows]:
        counts[row["status"]] += 1
    return {"schema": SCHEMA, "metrics": metrics, "slices": slices, "counts": counts,
            "regressions": counts["regression"]}


def _fmt(value, signed=False):
    if value is None:
        return "—"
    if abs(value) < 10:
        return f"{value:+.4f}" if signed else f"{value:.4f}"
    return f"{value:+,.2f}" if signed else f"{value:,.2f}"


def _table(rows, caption, baseline_label, candidate_label):
    body = []
    for r in rows:
        body.append(
            f'<tr class="{r["status"]}"><td>{html.escape(r["metric"])}</td>'
            f'<td>{_fmt(r["old"])}</td><td>{_fmt(r["new"])}</td>'
            f'<td>{_fmt(r["delta"], signed=True)}</td>'
            f'<td>{html.escape(r["status"])}</td></tr>')
    return (f'<table><caption>{html.escape(caption)}</caption>'
            f'<thead><tr><th scope="col">Metric</th>'
            f'<th scope="col">{html.escape(baseline_label)}</th>'
            f'<th scope="col">{html.escape(candidate_label)}</th>'
            f'<th scope="col">Delta</th><th scope="col">Status</th></tr></thead>'
            f'<tbody>\n' + "\n".join(body) + '\n</tbody></table>')


def render_html(diff, baseline_label="Baseline", candidate_label="Candidate",
                title="Model run diff"):
    counts = diff["counts"]
    summary = ", ".join(f"{counts[s]} {s}" for s in _STATUSES if counts[s])
    tables = [_table(diff["metrics"], "Top-level metrics", baseline_label, candidate_label)]
    for slice_name in sorted(diff["slices"]):
        tables.append(_table(diff["slices"][slice_name], f"Slice: {slice_name}",
                             baseline_label, candidate_label))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>{html.escape(title)}</title>
<style>body{{font-family:system-ui,sans-serif;background:#0d1117;color:#c9d1d9;margin:2rem}}
table{{border-collapse:collapse;margin-bottom:2rem}}th,td{{border:1px solid #30363d;padding:.5rem 1rem;text-align:left}}
th{{background:#161b22}}tr.gain td{{background:#1f3a2d}}tr.regression td{{background:#3a1f24}}
tr.added td{{background:#1f2f3a}}tr.removed td{{background:#33302a}}tr.unchanged td{{background:#161b22}}</style>
</head><body><main>
<h1>{html.escape(title)}</h1>
<p>Comparing {html.escape(baseline_label)} vs {html.escape(candidate_label)}: {html.escape(summary or "no differences")}.</p>
{chr(10).join(tables)}
</main></body></html>
"""


def _parse_direction_overrides(pairs):
    overrides = {}
    for pair in pairs or []:
        if ":" not in pair:
            raise InputError(f"--direction expects NAME:higher|lower, got {pair!r}")
        name, direction = pair.rsplit(":", 1)
        if not name or direction not in _DIRECTIONS:
            raise InputError(f"--direction expects NAME:higher|lower, got {pair!r}")
        overrides[name] = direction
    return overrides


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("baseline", help="baseline eval run JSON")
    ap.add_argument("candidate", help="candidate eval run JSON")
    ap.add_argument("--tolerance", type=float, default=0.0,
                    help="absolute delta at or below this counts as unchanged")
    ap.add_argument("--direction", action="append", default=[],
                    help="NAME:higher|lower override (repeatable)")
    ap.add_argument("--baseline-label", default=None, help="header label (default: baseline file name)")
    ap.add_argument("--candidate-label", default=None, help="header label (default: candidate file name)")
    ap.add_argument("--title", default="Model run diff")
    ap.add_argument("--json", action="store_true", help="print structured diff JSON instead of HTML")
    ap.add_argument("--out", help="write HTML to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.tolerance < 0:
            raise InputError("--tolerance must be >= 0")
        directions = _parse_direction_overrides(args.direction)
        old_metrics, old_slices = load_run(args.baseline)
        new_metrics, new_slices = load_run(args.candidate)
    except InputError as exc:
        print(f"benchmark_diff_html: {exc}", file=sys.stderr)
        return 2
    diff = diff_runs(old_metrics, old_slices, new_metrics, new_slices,
                     tolerance=args.tolerance, directions=directions)
    if args.json:
        print(json.dumps(diff, indent=2))
    else:
        page = render_html(diff, args.baseline_label or Path(args.baseline).name,
                           args.candidate_label or Path(args.candidate).name, args.title)
        if args.out:
            Path(args.out).write_text(page, encoding="utf-8")
        else:
            print(page)
    return 1 if diff["regressions"] else 0


if __name__ == "__main__":
    sys.exit(main())
