#!/usr/bin/env python3
"""cua_trajectory_failure_taxonomy.py — wave 241 (wt4_cua_grounding_v2).

Pure-Python stdlib CLI: synthetic GUI-agent (CUA) step logs -> obsidian
dark-theme, inline-SVG failure-taxonomy HTML card (zero CDN, strict
L2/L3 air-gap). Computes per-category failure counts + shares,
per-trajectory rows (first-failure-step law, sorted distinct categories),
success-rate census, and a verdict gate (success_rate >= min, bench-level
override wins over CLI). Deterministic: no timestamps anywhere.

Schema: l3-portfolio/cua-trajectory-failure-taxonomy/v1   (prefix ftx:)
rc: 0 PASS / 3 FAIL / 4 FAIL+--fail-on-verdict / 2 invalid or missing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from html import escape as hesc

PREFIX = "ftx"
SCHEMA = "l3-portfolio/cua-trajectory-failure-taxonomy/v1"

#: Closed failure-taxonomy set (sorted; output order is this order).
CATEGORIES = (
    "hallucinated-element",
    "loop-repeat",
    "misclick",
    "premature-submit",
    "scroll-miss",
    "stale-state",
    "wrong-target",
)
ACTIONS = ("click", "drag", "key", "scroll", "type", "wait")

DEFAULT_MIN_SUCCESS_RATE = 0.5

RC_PASS = 0
RC_FAIL = 3
RC_FAIL_FLAG = 4
RC_INVALID = 2

#: SVG bar area: x=200..620 (420 px max bar width).
BAR_MAX_PX = 420.0
BAR_ORIGIN_X = 200.0


class FtxError(Exception):
    """Violation with a stable code (printed as '<code>: <message>')."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__("%s: %s" % (code, message))
        self.code = code


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def bar_width(count: int, max_count: int) -> float:
    """Law: bar percentage = round(100*count/max_count, 1); max<=0 -> 0.0."""
    if max_count <= 0:
        return 0.0
    return round(100.0 * count / max_count, 1)


def _bar_px(pct: float) -> float:
    return round(pct * BAR_MAX_PX / 100.0, 1)


def _str_field(d: dict, key: str, code: str) -> str:
    v = d.get(key)
    if not isinstance(v, str) or not v:
        raise FtxError(code, "%s must be a non-empty string, got %r" % (key, v))
    return v


def _rate(v, code: str):
    """Numeric rate in [0, 1]; None (absent or explicit null) -> None."""
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise FtxError(code, "rate must be numeric in [0, 1], got %r" % (v,))
    v = float(v)
    if v < 0.0 or v > 1.0:
        raise FtxError(code, "rate must be in [0, 1], got %r" % (v,))
    return v


def compute(doc) -> dict:
    """Validate + compute the full envelope core (no verdict/thresholds)."""
    if not isinstance(doc, dict):
        raise FtxError("bad_json", "top level must be an object")
    bench = doc.get("benchmark")
    if not isinstance(bench, dict):
        raise FtxError("missing_benchmark", "benchmark object is required")
    name = _str_field(bench, "name", "bad_name")
    bench_min = _rate(bench.get("min_success_rate"), "bad_min_success_rate")
    trajs = bench.get("trajectories")
    if not isinstance(trajs, list):
        raise FtxError("bad_trajectories",
                       "trajectories must be a list, got %r" % (trajs,))
    if not trajs:
        raise FtxError("empty_trajectories", "trajectories must not be empty")

    rows = []
    seen = set()
    cat_counts = {c: 0 for c in CATEGORIES}
    n_steps = 0
    n_failed = 0
    for t in trajs:
        if not isinstance(t, dict):
            raise FtxError("bad_trajectory",
                           "trajectory must be an object, got %r" % (t,))
        tid = _str_field(t, "id", "bad_traj_id")
        if tid in seen:
            raise FtxError("duplicate_traj_id", "duplicate trajectory id %r" % tid)
        seen.add(tid)
        task = _str_field(t, "task", "bad_task")
        steps = t.get("steps")
        if not isinstance(steps, list):
            raise FtxError("bad_steps", "steps must be a list, got %r" % (steps,))
        if not steps:
            raise FtxError("empty_steps", "steps must not be empty")
        first_fail = None
        t_failed_cats = set()
        t_fail = 0
        for i, s in enumerate(steps):
            if not isinstance(s, dict):
                raise FtxError("bad_step", "step must be an object, got %r" % (s,))
            st = s.get("step")
            if not _is_int(st) or st < 1 or st != i + 1:
                raise FtxError(
                    "bad_step_index",
                    "step %d must have integer step == position+1, got %r" % (i, st))
            act = s.get("action")
            if act not in ACTIONS:
                raise FtxError("bad_action",
                               "action %r not in %s" % (act, list(ACTIONS)))
            fail = s.get("failure")
            n_steps += 1
            if fail is not None:
                if fail not in CATEGORIES:
                    raise FtxError("bad_failure_category",
                                   "failure %r not in closed taxonomy" % (fail,))
                cat_counts[fail] += 1
                t_fail += 1
                t_failed_cats.add(fail)
                n_failed += 1
                if first_fail is None:
                    first_fail = st
        rows.append({
            "id": tid,
            "task": task,
            "n_steps": len(steps),
            "n_failures": t_fail,
            "first_failure_step": first_fail,
            "failed_categories": sorted(t_failed_cats),
        })
    rows.sort(key=lambda r: r["id"])

    n_traj = len(rows)
    zero = sum(1 for r in rows if r["n_failures"] == 0)
    success_rate = round(zero / n_traj, 4)
    categories = {}
    for c in CATEGORIES:  # closed set is already sorted
        n = cat_counts[c]
        categories[c] = {
            "count": n,
            "share_of_failed_steps": round(n / n_failed, 4) if n_failed else 0.0,
            "share_of_all_steps": round(n / n_steps, 4) if n_steps else 0.0,
        }
    census = {
        "n_trajectories": n_traj,
        "n_steps": n_steps,
        "n_failed_steps": n_failed,
        "zero_failure_trajectories": zero,
        "success_rate": success_rate,
    }
    return {
        "schema": SCHEMA,
        "prefix": PREFIX,
        "benchmark": name,
        "_bench_min_success_rate": bench_min,
        "census": census,
        "categories": categories,
        "trajectories": rows,
    }


_CSS = """
body{background:#11131a;color:#e6e6e6;font:14px/1.5 system-ui,sans-serif;
margin:0;padding:24px}
h1{font-size:20px;margin:0 0 4px}
.meta{color:#9aa0ae;margin:0 0 16px}
.cards{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:16px}
.card{background:#1a1d27;border:1px solid #2a2e3d;border-radius:8px;
padding:12px 16px;min-width:150px}
.card .k{color:#9aa0ae;font-size:12px}
.card .v{font-size:22px;font-weight:600}
.panel{background:#1a1d27;border:1px solid #2a2e3d;border-radius:8px;
padding:16px;margin-bottom:16px}
h2{font-size:15px;margin:0 0 12px;color:#c0caf5}
table{border-collapse:collapse;width:100%}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid #2a2e3d;
font-size:13px}
th{color:#9aa0ae}
.pass{color:#9ece6a}.fail{color:#f7768e}
.verdict{font-size:16px;font-weight:700}
.bar-label{fill:#e6e6e6;font-size:12px}
.bar-count{fill:#9aa0ae;font-size:12px}
footer{color:#9aa0ae;font-size:12px;margin-top:16px}
"""


def render_html(env: dict, title: str | None = None) -> str:
    """Obsidian dark-theme card; zero CDN, zero external refs."""
    name = env["benchmark"]
    c = env["census"]
    t = title or ("CUA Trajectory Failure Taxonomy — %s" % name)
    eff = env["thresholds"]["min_success_rate"]
    sr = c["success_rate"]
    vclass = "pass" if env["verdict"] == "PASS" else "fail"

    max_count = max((v["count"] for v in env["categories"].values()), default=0)
    bars = []
    for i, (cat, v) in enumerate(env["categories"].items()):
        y = 24 + i * 30
        pct = bar_width(v["count"], max_count)
        px = _bar_px(pct)
        bars.append(
            '<text class="bar-label" x="8" y="%d">%s</text>'
            '<rect x="%s" y="%d" width="%s" height="16" rx="3" '
            'fill="#7aa2f7"></rect>'
            '<text class="bar-count" x="%s" y="%d">%d (%s%%)</text>'
            % (y, hesc(cat), BAR_ORIGIN_X, y, px,
               round(BAR_ORIGIN_X + px + 8.0, 1), y, v["count"], pct))
    svg_h = 24 + len(env["categories"]) * 30 + 10

    trows = []
    for r in env["trajectories"]:
        ffs = "—" if r["first_failure_step"] is None else str(r["first_failure_step"])
        cats = "—" if not r["failed_categories"] else ", ".join(r["failed_categories"])
        trows.append(
            "<tr><td>%s</td><td>%s</td><td>%d</td><td>%d</td><td>%s</td>"
            "<td>%s</td></tr>"
            % (hesc(r["id"]), hesc(r["task"]), r["n_steps"], r["n_failures"],
               ffs, hesc(cats)))

    parts = [
        "<!DOCTYPE html>",
        '<html lang="en"><head><meta charset="utf-8">',
        "<title>%s</title>" % hesc(t),
        "<style>%s</style></head><body>" % _CSS,
        "<h1>%s</h1>" % hesc(t),
        '<p class="meta">Benchmark: <code>%s</code> · trajectories: %d · '
        'steps: %d · failed steps: %d</p>'
        % (hesc(name), c["n_trajectories"], c["n_steps"], c["n_failed_steps"]),
        '<div class="cards">',
        '<div class="card"><div class="k">success rate</div><div class="v %s">'
        "%s</div></div>" % (vclass, sr),
        '<div class="card"><div class="k">failed steps</div><div class="v fail">'
        "%d</div></div>" % c["n_failed_steps"],
        '<div class="card"><div class="k">clean trajectories</div>'
        '<div class="v pass">%d</div></div>' % c["zero_failure_trajectories"],
        "</div>",
        '<div class="panel"><h2>Failure taxonomy</h2>',
        '<svg viewBox="0 0 760 %d" width="760" height="%d" role="img">'
        % (svg_h, svg_h),
        "".join(bars),
        "</svg></div>",
        '<div class="panel"><h2>Trajectories</h2><table>',
        "<tr><th>id</th><th>task</th><th>steps</th><th>failures</th>"
        "<th>first failure</th><th>categories</th></tr>",
        "".join(trows),
        "</table></div>",
        '<div class="panel"><span class="verdict %s">VERDICT: %s</span>'
        " — success_rate %s &gt;= min %s</div>"
        % (vclass, env["verdict"], sr, eff),
        "<footer><code>%s</code> · %s · deterministic (no timestamps)</footer>"
        % (hesc(SCHEMA), PREFIX),
        "</body></html>",
    ]
    return "\n".join(parts) + "\n"


def run(text: str, title: str | None = None,
        min_success_rate: float | None = None) -> tuple:
    """(env, html) for one document text. Raises FtxError on violations."""
    try:
        doc = json.loads(text)
    except json.JSONDecodeError:
        raise FtxError("bad_json", "input is not valid JSON") from None
    core = compute(doc)
    bench_min = core.pop("_bench_min_success_rate")
    # Bench-level override wins over the CLI value (law).
    eff = bench_min
    if eff is None:
        eff = DEFAULT_MIN_SUCCESS_RATE if min_success_rate is None \
            else _rate(min_success_rate, "bad_min_success_rate")
    sr = core["census"]["success_rate"]
    env = {
        "schema": SCHEMA,
        "prefix": PREFIX,
        "benchmark": core["benchmark"],
        "thresholds": {"min_success_rate": eff},
        "verdict": "PASS" if sr >= eff else "FAIL",
        "census": core["census"],
        "categories": core["categories"],
        "trajectories": core["trajectories"],
    }
    html = render_html(env, title=title)
    env["html_sha256"] = hashlib.sha256(html.encode("utf-8")).hexdigest()
    return env, html


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="CUA trajectory failure-taxonomy HTML card (JSON -> HTML).")
    ap.add_argument("json_path", help="input JSON document")
    ap.add_argument("--min-success-rate", type=float, default=None,
                    help="verdict gate (default %.2f; bench value wins)"
                         % DEFAULT_MIN_SUCCESS_RATE)
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 instead of 3 on FAIL")
    ap.add_argument("--out", default=None, help="write the HTML card here")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope JSON instead of the HTML")
    a = ap.parse_args(argv)
    try:
        with open(a.json_path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        print("%s: cannot read %s" % (PREFIX, a.json_path), file=sys.stderr)
        return RC_INVALID
    try:
        env, html = run(text, min_success_rate=a.min_success_rate)
    except FtxError as exc:
        print(exc, file=sys.stderr)
        return RC_INVALID
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(html)
    if a.json:
        print(json.dumps(env, indent=2, sort_keys=True))
    else:
        print(html)
    if env["verdict"] == "FAIL":
        return RC_FAIL_FLAG if a.fail_on_verdict else RC_FAIL
    return RC_PASS


if __name__ == "__main__":
    sys.exit(main())
