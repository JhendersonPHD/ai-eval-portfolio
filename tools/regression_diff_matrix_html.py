#!/usr/bin/env python3
"""Eval-run regression diff MATRIX (JSON -> HTML) — wave 193, stdlib-only.

Compares two synthetic benchmark runs (baseline vs candidate, task-level
pass/fail + optional scores) and renders an accessible dark-theme HTML
pass/fail regression matrix with ZERO external CDN (inline <style> only,
no <script>/<link>/src=). Every verdict is a WORD plus colour — colour is
never the only channel (WCAG law, same as wave 189/192).

    python3 tools/regression_diff_matrix_html.py [input.json] \
        [--out runs/regression-diff-matrix] [--title "..."] [--check DIR]

Input schema ``l3-portfolio/regression-diff-matrix/v1``::

    {
      "title": "optional",
      "baseline":  {"run_name": "...", "results": [{"task": "t", "passed": true, "score": 0.87}]},
      "candidate": {"run_name": "...", "results": [{"task": "t", "passed": true, "score": 0.91}]}
    }

LAWS (house lineage disclosed; external search weak — accessiq-style badge
tables reviewed 2026-12-21 but house laws chosen over invented ones):
  * ROWS = union of baseline+candidate task names, sorted ASC (wave-191
    union law). A task absent from a run renders "—" and yields the NEW
    (candidate-only) or REMOVED (baseline-only) verdict.
  * VERDICT: PASS (pass+pass) / FAIL (fail+fail) / REGRESSED (pass->fail)
    / IMPROVED (fail->pass) / NEW / REMOVED.
  * SCORE-DELTA law: round4(candidate - baseline) iff BOTH scores are
    finite ints/floats; else "—". Informational only — the verdict is
    pass/fail based, scores never flip a verdict (no directions map;
    score semantics vary per task, disclosed divergence from wave 191).
  * VIOLATIONS: bad_json / bad_run / bad_record / bad_passed (not bool) /
    bad_score (bool, non-finite, non-number) / duplicate (first wins) /
    empty_input, sorted by (kind, task).
  * RC LAW: 0 clean, 3 iff >=1 REGRESSED or REMOVED (wave-191 gate law),
    2 violations, 1 missing input file.
  * TOTALS LAW: n_pass+n_fail+n_regressed+n_improved+n_new+n_removed
    == n_tasks, always.
  * BYTE-DETERMINISM: no clock, no hostname; two builds of one input are
    sha256-identical. Envelope carries html_sha256 (wave-187 self-hash).
  * --check (wave-191 law): regenerate into a temp dir FROM THE SAME
    INPUT; compare sha256 of both artefacts + the 8 ARTIFACT_METADATA_
    FIELDS present/non-null/equal (drift -> 1, meta gap -> 2, stable ->
    the gate rc 0/3).
  * LEAK: committed artefacts never contain the private root
    (str(Path.home())); the input is recorded via a repo-root-relative
    relocatable() path, else "—").

Outputs (default ``runs/regression-diff-matrix/``):
  regression_diff_matrix.html + results.json
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import shutil
import sys
import tempfile
from pathlib import Path
from typing import List, Optional, Tuple

SCHEMA = "l3-portfolio/regression-diff-matrix/v1"
DEFAULT_OUT = Path(__file__).resolve().parent.parent / "runs" / "regression-diff-matrix"
MD_NAME = "regression_diff_matrix.html"

VERDICTS = ("PASS", "FAIL", "REGRESSED", "IMPROVED", "NEW", "REMOVED")
VERDICT_COLORS = {
    "PASS": "#7ae582",
    "FAIL": "#ff6b6b",
    "REGRESSED": "#ff9e00",
    "IMPROVED": "#4dabf7",
    "NEW": "#b197fc",
    "REMOVED": "#868e96",
}
COUNT_KEYS = ("n_pass", "n_fail", "n_regressed", "n_improved", "n_new",
              "n_removed")
ARTIFACT_METADATA_FIELDS = (
    "schema", "title", "baseline_run", "candidate_run", "n_tasks",
    "n_regressed", "n_improved", "html_sha256",
)

BG = "#0d1b2a"
FG = "#e6e7e3"
LINE = "#2a3b52"


# -------------------------------------------------------------------- parse


def _is_str(x: object) -> bool:
    return isinstance(x, str) and x != ""


def _finite_number(x: object) -> bool:
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return False
    return math.isfinite(x)


def parse_run(payload: object, name: str,
              viol: List[dict]) -> Tuple[str, dict]:
    """(run_name, {task: {"passed": bool, "score": float|None}})."""
    if not isinstance(payload, dict) or not _is_str(payload.get("run_name")) \
            or not isinstance(payload.get("results"), list):
        viol.append({"kind": "bad_run", "task": "",
                     "detail": f"{name} needs run_name + results[]"})
        return "", {}
    run_name = payload["run_name"]
    out: dict = {}
    for rec in payload["results"]:
        if not isinstance(rec, dict) or not _is_str(rec.get("task")) \
                or "passed" not in rec:
            if isinstance(rec, dict) and _is_str(rec.get("task")):
                viol.append({"kind": "bad_record", "task": rec["task"],
                             "detail": f"{name}: record lacks passed"})
            else:
                viol.append({"kind": "bad_record", "task": "",
                             "detail": f"{name}: record is not usable"})
            continue
        task = rec["task"]
        if not isinstance(rec["passed"], bool):
            viol.append({"kind": "bad_passed", "task": task,
                         "detail": f"{name}: passed {rec['passed']!r} "
                                   "is not a bool"})
            continue
        score = rec.get("score")
        if score is not None and not _finite_number(score):
            viol.append({"kind": "bad_score", "task": task,
                         "detail": f"{name}: score {score!r} is not a "
                                   "finite number"})
            score = None
        if task in out:
            viol.append({"kind": "duplicate", "task": task,
                         "detail": f"{name}: first occurrence wins"})
            continue
        out[task] = {"passed": rec["passed"], "score": score}
    return run_name, out


def build_rows(base: dict, cand: dict) -> Tuple[List[dict], List[dict]]:
    """(rows, violations-duplicates-already-in-parse). Rows sorted ASC."""
    tasks = sorted(set(base) | set(cand))
    rows: List[dict] = []
    for t in tasks:
        b = base.get(t)
        c = cand.get(t)
        if b and c:
            if b["passed"] and c["passed"]:
                verdict = "PASS"
            elif not b["passed"] and not c["passed"]:
                verdict = "FAIL"
            elif b["passed"]:
                verdict = "REGRESSED"
            else:
                verdict = "IMPROVED"
        elif b:
            verdict = "REMOVED"
        else:
            verdict = "NEW"
        delta = None
        if b and c and b["score"] is not None and c["score"] is not None:
            delta = round(c["score"] - b["score"], 4)
        rows.append({"task": t, "baseline": b, "candidate": c,
                     "verdict": verdict, "score_delta": delta})
    return rows, []


def build_report(doc: object, title_override: Optional[str] = None,
                 source_path: Optional[Path] = None) -> Tuple[str, dict, int]:
    """(html, envelope, rc)."""
    viol: List[dict] = []
    base = cand = {}
    base_name = cand_name = ""
    if not isinstance(doc, dict):
        viol.append({"kind": "bad_json", "task": "",
                     "detail": "root is not an object"})
    else:
        base_name, base = parse_run(doc.get("baseline"), "baseline", viol)
        cand_name, cand = parse_run(doc.get("candidate"), "candidate", viol)
    title = title_override or (doc.get("title") if isinstance(doc, dict)
                               else None) or "Eval-run regression diff matrix"
    rows, _ = build_rows(base, cand) if not viol or all(
        v["kind"] != "bad_json" for v in viol) else ([], [])
    if not rows and not any(v["kind"] == "bad_json" for v in viol):
        viol.append({"kind": "empty_input", "task": "",
                     "detail": "no usable task records in either run"})
    counts = {k: sum(1 for r in rows if r["verdict"] == v)
              for k, v in zip(COUNT_KEYS, VERDICTS)}
    env = {
        "schema": SCHEMA,
        "title": title,
        "baseline_run": base_name or None,
        "candidate_run": cand_name or None,
        "n_tasks": len(rows),
        **counts,
        "rows": rows,
        "violations": sorted(viol, key=lambda v: (v["kind"], v["task"])),
        "input": None,
    }
    if source_path is not None:
        rel = relocatable(source_path)
        env["input"] = rel if rel is not None else "—"
    svg_html = render_html(title, base_name, cand_name, rows, counts, env)
    env["html_sha256"] = hashlib.sha256(svg_html.encode("utf-8")).hexdigest()
    if viol:
        rc = 2
    elif counts["n_regressed"] + counts["n_removed"] > 0:
        rc = 3
    else:
        rc = 0
    return svg_html, env, rc


def relocatable(path: Path) -> Optional[str]:
    """Repo-root-relative spelling of *path* (leak law), else None."""
    try:
        rel = path.resolve().relative_to(DEFAULT_OUT.parent.parent)
        return str(rel)
    except (ValueError, OSError):
        return None


# ------------------------------------------------------------------- render


def _status_cell(run: Optional[dict]) -> str:
    if run is None:
        return "—"
    return "PASS" if run["passed"] else "FAIL"


def _delta_cell(delta: Optional[float]) -> str:
    if delta is None:
        return "—"
    return f"{delta:+.4f}" if delta else "0.0000"


def render_html(title: str, base_name: str, cand_name: str,
                rows: List[dict], counts: dict, env: dict) -> str:
    esc = lambda s: html.escape(str(s), quote=False)
    style = "\n".join([
        "body{background:%s;color:%s;font-family:'DejaVu Sans',"
        "'Segoe UI',sans-serif;margin:2rem;line-height:1.5}" % (BG, FG),
        "h1{font-size:1.5rem;margin:0 0 .5rem}",
        ".rdm-summary{color:#b8c4d0;max-width:70rem}",
        "table{border-collapse:collapse;margin-top:1rem;font-size:.95rem}",
        "caption{text-align:left;color:#b8c4d0;padding-bottom:.5rem}",
        "th,td{border:1px solid %s;padding:.45rem .8rem;text-align:left}"
        % LINE,
        "thead th{background:#13233a}",
        "tbody tr:nth-child(even){background:#101d30}",
        "tfoot td{background:#13233a;color:#b8c4d0}",
        ".rdm-badge{font-weight:700}",
        ""] + [
        ".rdm-%s{color:%s}" % (v.lower(), VERDICT_COLORS[v])
        for v in VERDICTS])
    body: List[str] = []
    body.append("<!DOCTYPE html>")
    body.append('<html lang="en"><head><meta charset="utf-8">')
    body.append("<title>%s</title>" % esc(title))
    body.append("<style>\n%s\n</style></head><body>" % style)
    body.append("<h1>%s</h1>" % esc(title))
    body.append(
        '<p class="rdm-summary">Baseline <strong>%s</strong> vs candidate '
        "<strong>%s</strong> — %d task rows: %d pass, %d fail, %d regressed, "
        "%d improved, %d new, %d removed. Verdicts are words plus colour; "
        "colour is never the only channel.</p>"
        % (esc(base_name or "—"), esc(cand_name or "—"), len(rows),
           counts["n_pass"], counts["n_fail"], counts["n_regressed"],
           counts["n_improved"], counts["n_new"], counts["n_removed"]))
    body.append("<table>")
    body.append("<caption>Regression diff matrix — one row per task, "
                "sorted A→Z; absent run cells render —.</caption>")
    body.append("<thead><tr>"
                '<th scope="col">Task</th>'
                '<th scope="col">Baseline</th>'
                '<th scope="col">Candidate</th>'
                '<th scope="col">Δ Score</th>'
                '<th scope="col">Verdict</th></tr></thead><tbody>')
    for r in rows:
        v = r["verdict"]
        body.append(
            "<tr><th scope=\"row\">%s</th><td>%s</td><td>%s</td>"
            "<td>%s</td><td><span class=\"rdm-badge rdm-%s\">%s</span>"
            "</td></tr>"
            % (esc(r["task"]), _status_cell(r["baseline"]),
               _status_cell(r["candidate"]), _delta_cell(r["score_delta"]),
               v.lower(), v))
    body.append("</tbody><tfoot><tr><td colspan=\"5\">Totals: %d tasks — "
                "%d pass, %d fail, %d regressed, %d improved, %d new, "
                "%d removed.</td></tr></tfoot></table>"
        % (len(rows), counts["n_pass"], counts["n_fail"],
           counts["n_regressed"], counts["n_improved"], counts["n_new"],
           counts["n_removed"]))
    body.append('<p class="rdm-summary">%s · wave 193 · stdlib-only · '
                "zero-CDN (inline style, no script/link/src).</p>"
        % esc(env.get("input") or "input: —"))
    body.append("</body></html>")
    return "\n".join(body) + "\n"


# ---------------------------------------------------------------------- io


def read_doc(path: Path) -> Tuple[object, int]:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        print(f"error: cannot read {path}", file=sys.stderr)
        return None, 1
    try:
        return json.loads(raw), 0
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON: {exc}", file=sys.stderr)
        return None, 1


def write_out(out_dir: Path, svg_html: str, env: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / MD_NAME).write_text(svg_html, encoding="utf-8")
    (out_dir / "results.json").write_text(
        json.dumps(env, indent=2) + "\n", encoding="utf-8")


def cmd_check(args: argparse.Namespace) -> int:
    src = Path(args.input)
    doc, err = read_doc(src)
    if err:
        return err
    _, env, rc = build_report(doc, args.title, source_path=src)
    if rc == 2:
        print(f"check: {src} — {len(env['violations'])} violation(s) "
              "(input never builds)", file=sys.stderr)
        return 2
    tmp = Path(tempfile.mkdtemp(prefix="rdm-check-", dir="/tmp"))
    try:
        out = tmp / "fresh"
        fresh_env = json.loads(json.dumps(env))
        write_out(out, render_html(fresh_env["title"],
                                   fresh_env["baseline_run"] or "—",
                                   fresh_env["candidate_run"] or "—",
                                   fresh_env["rows"],
                                   {k: fresh_env[k] for k in COUNT_KEYS},
                                   fresh_env), fresh_env)
        fresh = json.loads((out / "results.json").read_text("utf-8"))
        committed_dir = Path(args.dir)
        try:
            committed = json.loads(
                (committed_dir / "results.json").read_text("utf-8"))
        except (OSError, json.JSONDecodeError):
            committed = None
        if committed is None:
            print("check: results.json missing — DRIFT", file=sys.stderr)
            return 1
        # meta-gap law FIRST: a committed envelope missing a metadata field
        # is a gap (rc 2), outranking byte drift.
        for f in ARTIFACT_METADATA_FIELDS:
            if committed.get(f) in (None, "") or fresh.get(f) != committed.get(f):
                print(f"check: metadata field {f!r} missing or unequal",
                      file=sys.stderr)
                return 2
        for name in (MD_NAME, "results.json"):
            a = hashlib.sha256((out / name).read_bytes()).hexdigest()
            p = committed_dir / name
            b = hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None
            if b is None or a != b:
                print(f"check: {name} DRIFT", file=sys.stderr)
                return 1
        print(f"check: {args.dir} stable "
              f"({len(ARTIFACT_METADATA_FIELDS)} metadata fields)")
        return rc
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", nargs="?", default=str(
        Path(__file__).resolve().parent.parent / "tools" /
        "regression_diff_matrix_example.json"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--title", default=None)
    ap.add_argument("--check", metavar="DIR", default=None,
                    help="verify DIR artefacts byte-stable from this input")
    ap.add_argument("--json", action="store_true", help="envelope to stdout")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    if args.check is not None:
        args.dir = args.check
        return cmd_check(args)
    src = Path(args.input)
    doc, err = read_doc(src)
    if err:
        return 1
    svg_html, env, rc = build_report(doc, args.title, source_path=src)
    out = Path(args.out) if args.out else DEFAULT_OUT
    write_out(out, svg_html, env)
    if not args.quiet:
        print(f"wrote 2 artefacts to {out}: {MD_NAME}, results.json")
    if args.json:
        print(json.dumps(env, indent=2))
    return rc


if __name__ == "__main__":
    sys.exit(main())
