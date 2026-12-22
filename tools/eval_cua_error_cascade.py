"""Wave 256 - eval CUA error-cascade analyzer CLI (cuaec:).

Pure-Python stdlib CLI: JSONL synthetic CUA agent trajectories
(task_id, model, expected golden steps, actual steps) ->
deterministic Markdown report + envelope JSON: first-divergence
step attribution (substitution / truncation / extension), per-model
and pooled divergence rates, recovery rates (re-aligned suffixes),
first-divergence histogram, divergence-kind census, per-trajectory
detail table, pooled recovery gate, md_sha256 envelope.

Laws:
 1. Row law: one JSON object per line (blank lines skipped;
    bad_jsonl on non-JSON or non-object). Required keys task_id,
    model, expected, actual (bad_row); task_id/model non-empty
    strings after strip (bad_task_id, bad_model); expected/actual
    lists of strings (bad_steps); optional outcome in {pass, fail}
    and consistent with the derived outcome actual == expected
    (bad_outcome); (model, task_id) unique (bad_duplicate); >= 1
    data row (bad_rows). Trajectories sorted (model, task_id).
 2. Divergence law: first_divergence = smallest 0-based step index
    where actual departs from expected over the overlap
    min(len(expected), len(actual)); kind = substitution (a
    mismatched step inside the overlap), truncation (actual shorter
    than expected, no mismatch inside the overlap), extension
    (actual longer, no mismatch inside the overlap). Clean
    trajectories (identical sequences) get first_divergence null
    and kind "none".
 3. Cascade law: cascade_length = max(len(expected), len(actual)) -
    first_divergence for diverged trajectories; null for clean.
 4. Recovery law: a diverged trajectory recovers iff some r with
    first_divergence < r < overlap satisfies
    actual[r:overlap] == expected[r:overlap] (re-alignment on a
    non-empty matching suffix over the overlap window; trailing
    steps beyond the overlap are benign). Clean trajectories report
    recovered false and stay out of the recovery denominator.
    recovery_rate = recovered / diverged (0.0 when none).
 5. Verdict: pooled recovery_rate >= --min-recovery (default 0.50,
    inclusive, 1e-12 tolerance); rc 0 PASS, rc 3 FAIL, rc 4 with
    --fail-on-verdict, rc 2 invalid input (CuaecError).
 6. rc-2 codes (10 stable): bad_jsonl, bad_row, bad_task_id,
    bad_model, bad_steps, bad_outcome, bad_duplicate, bad_rows,
    bad_name, bad_min_recovery.
 7. Envelope: schema l3-portfolio/cua-error-cascade/v1, prefix
    cuaec, benchmark default cua-error-cascade, census
    {n_rows, n_models}, pooled + per-model stats {n, n_diverged,
    n_recovered, divergence_rate, recovery_rate,
    mean/median_first_divergence, mean_cascade_length} computed
    over diverged trajectories only (0.0 when a group has none),
    kinds census in KINDS order, first_divergence_histogram
    [{step, count}] ascending steps then {step: null, count} for
    clean, trajectories sorted (model, task_id), thresholds,
    verdict, md_sha256.
 8. Markdown: "# CUA Error Cascade Report" title, census + verdict
    lines, Pooled summary / Per-model summary / First-divergence
    step histogram / Divergence kinds / Trajectory detail tables,
    legend paragraph; zero <script>/<a href>/http links.
"""

import argparse
import hashlib
import json
import math
import statistics
import sys

SCHEMA = "l3-portfolio/cua-error-cascade/v1"
PREFIX = "cuaec"
DEFAULT_NAME = "cua-error-cascade"
DEFAULT_MIN_RECOVERY = 0.50

KINDS = ("substitution", "truncation", "extension", "none")
OUTCOMES = ("pass", "fail")

RC_PASS = 0
RC_INVALID = 2
RC_FAIL = 3
RC_FAIL_FLAG = 4

RC2_CODES = (
    "bad_jsonl", "bad_row", "bad_task_id", "bad_model", "bad_steps",
    "bad_outcome", "bad_duplicate", "bad_rows", "bad_name",
    "bad_min_recovery",
)

REQUIRED_KEYS = ("task_id", "model", "expected", "actual")


class CuaecError(Exception):
    def __init__(self, code: str, msg: str) -> None:
        super().__init__("%s: %s" % (PREFIX, msg))
        self.code = code


def _num(value, lo: float, hi: float, code: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CuaecError(code, "must be a number, got %r" % (value,))
    v = float(value)
    if not math.isfinite(v) or v < lo or v > hi:
        raise CuaecError(code, "out of range [%s, %s]: %r" % (lo, hi, value))
    return v


def _steps(value, field: str, line_no: int) -> list:
    if (not isinstance(value, list)
            or any(not isinstance(s, str) for s in value)):
        raise CuaecError("bad_steps", "line %d: %s must be a list of "
                         "strings" % (line_no, field))
    return value


def parse(text: str) -> list:
    out = []
    seen = set()
    for n, raw in enumerate(text.splitlines(), start=1):
        if not raw.strip():
            continue
        try:
            row = json.loads(raw)
        except json.JSONDecodeError:
            raise CuaecError("bad_jsonl", "line %d: not JSON" % n)
        if not isinstance(row, dict):
            raise CuaecError("bad_jsonl", "line %d: not an object" % n)
        for key in REQUIRED_KEYS:
            if key not in row:
                raise CuaecError("bad_row", "line %d: missing %s"
                                 % (n, key))
        task_id = row["task_id"]
        model = row["model"]
        if not isinstance(task_id, str) or not task_id.strip():
            raise CuaecError("bad_task_id", "line %d: %r" % (n, task_id))
        if not isinstance(model, str) or not model.strip():
            raise CuaecError("bad_model", "line %d: %r" % (n, model))
        task_id = task_id.strip()
        model = model.strip()
        expected = _steps(row["expected"], "expected", n)
        actual = _steps(row["actual"], "actual", n)
        derived = "pass" if actual == expected else "fail"
        if "outcome" in row:
            outcome = row["outcome"]
            if outcome not in OUTCOMES:
                raise CuaecError("bad_outcome", "line %d: %r" % (n, outcome))
            if outcome != derived:
                raise CuaecError("bad_outcome",
                                 "line %d: outcome %r contradicts derived "
                                 "%r" % (n, outcome, derived))
        key = (model, task_id)
        if key in seen:
            raise CuaecError("bad_duplicate", "duplicate %r" % (key,))
        seen.add(key)
        out.append({"task_id": task_id, "model": model,
                    "expected": expected, "actual": actual,
                    "outcome": derived})
    if not out:
        raise CuaecError("bad_rows", "no data rows")
    out.sort(key=lambda r: (r["model"], r["task_id"]))
    return out


def analyze(traj: dict) -> dict:
    exp = traj["expected"]
    act = traj["actual"]
    overlap = min(len(exp), len(act))
    div = None
    kind = "none"
    for i in range(overlap):
        if act[i] != exp[i]:
            div = i
            kind = "substitution"
            break
    if div is None and len(act) < len(exp):
        div, kind = overlap, "truncation"
    elif div is None and len(act) > len(exp):
        div, kind = overlap, "extension"
    recovered = False
    cascade = None
    if div is not None:
        cascade = max(len(exp), len(act)) - div
        for r in range(div + 1, overlap):
            if act[r:overlap] == exp[r:overlap]:
                recovered = True
                break
    return {"first_divergence": div, "kind": kind,
            "recovered": recovered, "cascade_length": cascade}


def _stats(rows: list) -> dict:
    n = len(rows)
    div = [r for r in rows if r["first_divergence"] is not None]
    n_div = len(div)
    n_rec = sum(1 for r in div if r["recovered"])
    fds = [r["first_divergence"] for r in div]
    cascades = [r["cascade_length"] for r in div]
    return {
        "n": n,
        "n_diverged": n_div,
        "n_recovered": n_rec,
        "divergence_rate": n_div / n if n else 0.0,
        "recovery_rate": n_rec / n_div if n_div else 0.0,
        "mean_first_divergence": sum(fds) / n_div if n_div else 0.0,
        "median_first_divergence": statistics.median(fds) if n_div else 0.0,
        "mean_cascade_length": sum(cascades) / n_div if n_div else 0.0,
    }


def _envelope(rows: list, name: str, min_recovery: float) -> dict:
    models = sorted({r["model"] for r in rows})
    per_model = []
    for mdl in models:
        st = _stats([r for r in rows if r["model"] == mdl])
        per_model.append(dict({"model": mdl}, **st))
    pooled = _stats(rows)
    kinds = {k: sum(1 for r in rows if r["kind"] == k) for k in KINDS}
    hist_counts = {}
    for r in rows:
        if r["first_divergence"] is None:
            continue
        hist_counts[r["first_divergence"]] = \
            hist_counts.get(r["first_divergence"], 0) + 1
    hist = [{"step": s, "count": hist_counts[s]} for s in sorted(hist_counts)]
    hist.append({"step": None,
                 "count": sum(1 for r in rows
                              if r["first_divergence"] is None)})
    trajectories = [
        {"task_id": r["task_id"], "model": r["model"],
         "first_divergence": r["first_divergence"], "kind": r["kind"],
         "recovered": r["recovered"],
         "cascade_length": r["cascade_length"], "outcome": r["outcome"]}
        for r in rows]
    verdict = ("PASS"
               if pooled["recovery_rate"] >= min_recovery - 1e-12
               else "FAIL")
    return {
        "schema": SCHEMA,
        "prefix": PREFIX,
        "benchmark": name,
        "census": {"n_rows": len(rows), "n_models": len(models)},
        "pooled": pooled,
        "models": per_model,
        "kinds": kinds,
        "first_divergence_histogram": hist,
        "trajectories": trajectories,
        "thresholds": {"min_recovery": min_recovery},
        "verdict": verdict,
    }


def render_md(env: dict) -> str:
    p = env["pooled"]
    parts = []
    parts.append("# CUA Error Cascade Report \u2014 %s" % env["benchmark"])
    parts.append("")
    parts.append("- schema: %s" % env["schema"])
    parts.append("- trajectories: %d across %d model(s)"
                 % (env["census"]["n_rows"], env["census"]["n_models"]))
    parts.append("- verdict: **%s** (pooled recovery_rate %.4f vs "
                 "min_recovery %.4f)"
                 % (env["verdict"], p["recovery_rate"],
                    env["thresholds"]["min_recovery"]))
    parts.append("")
    parts.append("## Pooled summary")
    parts.append("")
    parts.append("| metric | value |")
    parts.append("|---|---|")
    for label, key in (("trajectories", "n"),
                       ("diverged", "n_diverged"),
                       ("recovered (of diverged)", "n_recovered")):
        parts.append("| %s | %d |" % (label, p[key]))
    for label, key in (("divergence_rate", "divergence_rate"),
                       ("recovery_rate", "recovery_rate"),
                       ("mean_first_divergence (diverged)",
                        "mean_first_divergence"),
                       ("median_first_divergence (diverged)",
                        "median_first_divergence"),
                       ("mean_cascade_length (diverged)",
                        "mean_cascade_length")):
        parts.append("| %s | %.4f |" % (label, p[key]))
    parts.append("")
    parts.append("## Per-model summary")
    parts.append("")
    parts.append("| model | trajectories | diverged | recovered | "
                 "divergence_rate | recovery_rate | "
                 "mean_first_divergence | median_first_divergence | "
                 "mean_cascade_length |")
    parts.append("|---|---|---|---|---|---|---|---|---|")
    for m in env["models"]:
        parts.append("| %s | %d | %d | %d | %.4f | %.4f | %.4f | %.4f "
                     "| %.4f |"
                     % (m["model"], m["n"], m["n_diverged"],
                        m["n_recovered"], m["divergence_rate"],
                        m["recovery_rate"], m["mean_first_divergence"],
                        m["median_first_divergence"],
                        m["mean_cascade_length"]))
    parts.append("")
    parts.append("## First-divergence step histogram")
    parts.append("")
    parts.append("| first_divergence | trajectories |")
    parts.append("|---|---|")
    for h in env["first_divergence_histogram"]:
        label = ("(clean, no divergence)" if h["step"] is None
                 else str(h["step"]))
        parts.append("| %s | %d |" % (label, h["count"]))
    parts.append("")
    parts.append("## Divergence kinds")
    parts.append("")
    parts.append("| kind | trajectories |")
    parts.append("|---|---|")
    for k in KINDS:
        parts.append("| %s | %d |" % (k, env["kinds"][k]))
    parts.append("")
    parts.append("## Trajectory detail")
    parts.append("")
    parts.append("| task_id | model | first_divergence | kind | recovered "
                 "| cascade_length | outcome |")
    parts.append("|---|---|---|---|---|---|---|")
    for t in env["trajectories"]:
        fd = ("(clean)" if t["first_divergence"] is None
              else str(t["first_divergence"]))
        casc = ("n/a" if t["cascade_length"] is None
                else str(t["cascade_length"]))
        rec = "true" if t["recovered"] else "false"
        parts.append("| %s | %s | %s | %s | %s | %s | %s |"
                     % (t["task_id"], t["model"], fd, t["kind"], rec,
                        casc, t["outcome"]))
    parts.append("")
    parts.append("_Legend: first_divergence = 0-based index of the first "
                 "step where `actual` departs from `expected`; "
                 "(clean) = identical sequences. kinds: substitution = "
                 "mismatched step inside the overlap; truncation = "
                 "actual shorter than expected; extension = actual "
                 "longer. Recovery counts only diverged trajectories "
                 "that re-align on a non-empty matching suffix over the "
                 "overlap window; clean trajectories report `false` and "
                 "stay out of the recovery denominator. cascade_length = "
                 "trajectory length from first divergence to the end. "
                 "mean/median first-divergence and cascade stats are "
                 "computed over diverged trajectories only (0.0000 when "
                 "a group has none)._")
    parts.append("")
    return "\n".join(parts)


def run(text: str, name=None, min_recovery=None):
    rows = parse(text)
    for r in rows:
        r.update(analyze(r))
    nm = DEFAULT_NAME if name is None else name
    if not isinstance(nm, str) or not nm.strip():
        raise CuaecError("bad_name", "name must be a non-empty string")
    nm = nm.strip()
    if min_recovery is None:
        min_recovery = DEFAULT_MIN_RECOVERY
    else:
        min_recovery = _num(min_recovery, 0.0, 1.0, "bad_min_recovery")
    env = _envelope(rows, nm, min_recovery)
    doc = render_md(env)
    env["md_sha256"] = hashlib.sha256(doc.encode("utf-8")).hexdigest()
    return env, doc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Eval CUA error-cascade analyzer (JSONL trajectories "
                    "-> Markdown report + envelope JSON).")
    ap.add_argument("jsonl_path", help="input trajectories JSONL")
    ap.add_argument("--min-recovery", type=float, default=None,
                    help="pooled recovery-rate gate (default %.2f)"
                         % DEFAULT_MIN_RECOVERY)
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 instead of 3 on FAIL")
    ap.add_argument("--name", default=None,
                    help="benchmark name override")
    ap.add_argument("--out", default=None, help="write the Markdown here")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope JSON instead of the "
                         "Markdown")
    a = ap.parse_args(argv)
    try:
        with open(a.jsonl_path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        print("%s: cannot read %s" % (PREFIX, a.jsonl_path),
              file=sys.stderr)
        return RC_INVALID
    try:
        env, doc = run(text, name=a.name, min_recovery=a.min_recovery)
    except CuaecError as exc:
        print(exc, file=sys.stderr)
        return RC_INVALID
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(doc)
    if a.json:
        print(json.dumps(env, indent=2, sort_keys=True))
    else:
        print(doc)
    if env["verdict"] == "FAIL":
        return RC_FAIL_FLAG if a.fail_on_verdict else RC_FAIL
    return RC_PASS


if __name__ == "__main__":
    sys.exit(main())