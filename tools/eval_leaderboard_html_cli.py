#!/usr/bin/env python3
"""Static eval leaderboard: ranked HTML table from eval result JSON.

Input JSON: a list of results, or {"results": [...]}. Each result needs a
``model`` (aliases name/system) and a numeric metric (default ``accuracy``;
--metric selects another, --direction higher|lower). Results missing the
metric are listed last with an em-dash. Renders a standalone, dependency-free
HTML page (escaped, <table> with caption, rank column, top row highlighted,
no external assets/scripts). Exit 0 ok, 2 bad input. Stdlib only.
"""
import argparse, html, json, sys
from pathlib import Path

SCHEMA = "l3-portfolio/eval-leaderboard/v1"
MODEL_ALIASES = ("model", "name", "system")


class InputError(ValueError):
    pass


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def load_results(data):
    if isinstance(data, dict) and isinstance(data.get("results"), list):
        rows = data["results"]
    elif isinstance(data, list):
        rows = data
    else:
        raise InputError("input must be a list of results or {results: [...]}")
    if not rows:
        raise InputError("no results")
    out = []
    for n, r in enumerate(rows, 1):
        if not isinstance(r, dict):
            raise InputError(f"result {n}: object required")
        model = next((r[a] for a in MODEL_ALIASES if r.get(a)), None)
        if not isinstance(model, str) or not model.strip():
            raise InputError(f"result {n}: non-empty model required")
        out.append({"model": model.strip(), "metrics": r})
    return out


def rank(results, metric="accuracy", direction="higher"):
    if direction not in ("higher", "lower"):
        raise InputError("--direction must be higher or lower")
    scored = [r for r in results if _is_number(r["metrics"].get(metric))]
    missing = [r for r in results if not _is_number(r["metrics"].get(metric))]
    scored.sort(key=lambda r: r["metrics"][metric], reverse=(direction == "higher"))
    return [{"rank": i + 1, "model": r["model"], "value": r["metrics"][metric], "missing": False}
            for i, r in enumerate(scored)] + [
            {"rank": None, "model": r["model"], "value": None, "missing": True} for r in missing]


def render_html(ranked, metric, direction, title="Eval leaderboard"):
    rows = []
    for r in ranked:
        value = "—" if r["missing"] else f"{r['value']:.4f}"
        cls = ' class="top"' if r["rank"] == 1 else ""
        rows.append(f'<tr{cls}><td>{r["rank"] if r["rank"] else "—"}</td>'
                    f'<td>{html.escape(r["model"])}</td><td>{value}</td></tr>')
    body = "\n".join(rows)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>{html.escape(title)}</title>
<style>body{{font-family:system-ui,sans-serif;background:#0d1117;color:#c9d1d9;margin:2rem}}
table{{border-collapse:collapse}}th,td{{border:1px solid #30363d;padding:.5rem 1rem;text-align:left}}
th{{background:#161b22}}tr.top td{{background:#1f3a2d;font-weight:600}}</style>
</head><body><main>
<h1>{html.escape(title)}</h1>
<p>Ranked by {html.escape(metric)} ({html.escape(direction)} is better).</p>
<table><caption>Benchmark leaderboard</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Model</th><th scope="col">{html.escape(metric)}</th></tr></thead>
<tbody>
{body}
</tbody></table></main></body></html>
"""


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON eval results file, or - for stdin")
    ap.add_argument("--metric", default="accuracy")
    ap.add_argument("--direction", default="higher", choices=("higher", "lower"))
    ap.add_argument("--title", default="Eval leaderboard")
    ap.add_argument("--out", help="write HTML to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text()
        ranked = rank(load_results(json.loads(text)), args.metric, args.direction)
    except (InputError, OSError, json.JSONDecodeError) as e:
        print(f"eval_leaderboard: {e}", file=sys.stderr)
        return 2
    page = render_html(ranked, args.metric, args.direction, args.title)
    if args.out:
        Path(args.out).write_text(page)
    else:
        print(page)
    return 0


if __name__ == "__main__":
    sys.exit(main())
