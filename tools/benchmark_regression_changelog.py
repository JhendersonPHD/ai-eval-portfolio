#!/usr/bin/env python3
"""Benchmark regression changelog table builder (JSON -> Markdown).

Pure-Python, stdlib-only, offline, deterministic. Diffs TWO synthetic eval
run summaries (one baseline, one candidate) and emits a clean Markdown delta
table that highlights gains and drops — the metric-level complement of wave
82's ``prompt_regression_diff.py`` (task-level pass/fail flips + McNemar).

Input shape::

    {"title": "optional heading override",
     "directions": {"latency_ms": "lower"},        # optional, per metric
     "baseline":  {"run_name": "synth-base", "metrics": {"acc": 0.712}},
     "candidate": {"run_name": "synth-cand", "metrics": {"acc": 0.781}}}

Laws (all disclosed in the emitted artefacts, none hidden):

  - UNION law: rows are the union of both metrics keys, sorted ASC by metric
    name (deterministic). A metric present in only one run is ``+ added`` /
    ``- removed`` with ``—`` cells and NEVER a delta.
  - DIRECTION law: a metric is better when it rises unless declared
    ``"lower"`` in ``directions`` (default ``"higher"``). Verdicts:
    ``▲ gain`` / ``▼ drop`` / ``= tie`` on the RAW difference (exact zero,
    never a tolerance).
  - DELTA law: ``Δ = round(candidate - baseline, 4)``; ``Δ% =
    round(Δ / baseline * 100, 2)`` — ``null`` (``—`` cell) when the baseline
    is exactly 0 (division law, not an epsilon fudge).
  - VALUE law: metric values must be finite ints/floats; BOOLS REJECTED
    (``True == 1`` trap), NaN/inf rejected, non-numeric rejected ->
    ``bad_metric`` violation, metric excluded from rows.
  - ESCAPE law: ``|`` in a metric name becomes ``\\|`` (table-safe), newlines
    become spaces.
  - GATE law (CI-friendly, wave-82 lineage): rc 3 iff at least one DROP
    exists (violations outrank it); otherwise rc 0 clean / 1 unreadable
    input / 2 violations (incl. ``bad_direction``).
  - METADATA law: ``--check DIR`` regenerates into a temp dir and compares
    sha256 of both artefacts AND every ARTIFACT_METADATA_FIELDS field.
  - LEAK law: committed artefacts never spell the private absolute root;
    ``input`` is repo-root-relative when inside the repo.

Outputs (``--out`` dir, default ``runs/benchmark-regression-changelog``):
``benchmark_regression_changelog.md`` + ``results.json`` envelope
(schema ``l3-portfolio/benchmark-regression-changelog/v1``). ``--json`` also
prints the envelope to stdout (it is followed by the wrote-line; parse with
``JSONDecoder().raw_decode``).

Usage:
    python3 tools/benchmark_regression_changelog.py            # dogfood
    python3 tools/benchmark_regression_changelog.py --check runs/benchmark-regression-changelog
    python3 tools/benchmark_regression_changelog.py --json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/benchmark-regression-changelog/v1"

MD_NAME = "benchmark_regression_changelog.md"
JSON_NAME = "results.json"

DEFAULT_TITLE = "Benchmark regression changelog"
DEFAULT_INPUT = Path(__file__).resolve().parent / "benchmark_regression_example.json"
DEFAULT_OUT = Path("runs/benchmark-regression-changelog")

REPO_ROOT = Path(__file__).resolve().parent.parent

DIRECTIONS = ("higher", "lower")
VERDICTS = {"gain": "▲ gain", "drop": "▼ drop", "tie": "= tie",
            "added": "+ added", "removed": "- removed"}

ARTIFACT_METADATA_FIELDS = (
    "schema", "title", "baseline_run", "candidate_run", "n_metrics",
    "n_gains", "n_drops", "n_ties", "n_added", "n_removed",
)


def relocatable(path: Path) -> str:
    """Repo-root-relative spelling when inside the repo (wave-100 leak law)."""
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _violation(kind: str, name: str, detail: str) -> dict:
    return {"kind": kind, "name": name, "detail": detail}


# ---------------------------------------------------------------- parse


def _parse_metrics(run: object, viol: List[dict]) -> Dict[str, float]:
    if not isinstance(run, dict):
        viol.append(_violation("bad_json", "run",
                               "run missing or not an object"))
        return {}
    metrics = run.get("metrics")
    if not isinstance(metrics, dict):
        viol.append(_violation("bad_json", "run",
                               "metrics missing or not an object"))
        return {}
    out: Dict[str, float] = {}
    for key, val in metrics.items():
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            viol.append(_violation("bad_metric", str(key),
                                   f"value {val!r} not a finite number"))
            continue
        if not math.isfinite(val):
            viol.append(_violation("bad_metric", str(key),
                                   f"value {val!r} not finite"))
            continue
        out[str(key)] = float(val)
    return out


def _run_name(run: object, fallback: str) -> str:
    if isinstance(run, dict):
        name = run.get("run_name")
        if isinstance(name, str) and name:
            return name
    return fallback


def parse_input(doc: object) -> Tuple[Dict[str, float], Dict[str, float],
                                      Dict[str, str], List[dict], str, str,
                                      str]:
    """(baseline, candidate, directions, violations, title, brun, crun)."""
    viol: List[dict] = []
    if not isinstance(doc, dict):
        return {}, {}, {}, [_violation("bad_json", "root",
                                       "top level is not an object")], "", "", ""
    title = doc.get("title")
    title = title if isinstance(title, str) and title else DEFAULT_TITLE
    directions_raw = doc.get("directions", {})
    if not isinstance(directions_raw, dict):
        directions_raw = {}
        viol.append(_violation("bad_json", "directions",
                               "directions not an object"))
    directions: Dict[str, str] = {}
    for key, val in directions_raw.items():
        if val not in DIRECTIONS:
            viol.append(_violation("bad_direction", str(key),
                                   f"direction {val!r} not in "
                                   f"{list(DIRECTIONS)}"))
            continue
        directions[str(key)] = val
    baseline = _parse_metrics(doc.get("baseline"), viol)
    candidate = _parse_metrics(doc.get("candidate"), viol)
    for side in ("baseline", "candidate"):
        if side not in doc:
            viol.append(_violation("bad_json", side, "run missing"))
    if not baseline and not candidate and not viol:
        viol.append(_violation("empty_input", "", "no metrics on either side"))
    viol.sort(key=lambda v: (v["kind"], v["name"]))
    brun = _run_name(doc.get("baseline"), "baseline")
    crun = _run_name(doc.get("candidate"), "candidate")
    return baseline, candidate, directions, viol, title, brun, crun


# ---------------------------------------------------------------- report


def build_rows(baseline: Dict[str, float], candidate: Dict[str, float],
               directions: Dict[str, str]) -> List[dict]:
    """UNION + DIRECTION + DELTA laws. Rows sorted ASC by metric name."""
    rows: List[dict] = []
    for name in sorted(set(baseline) | set(candidate)):
        b = baseline.get(name)
        c = candidate.get(name)
        direction = directions.get(name, "higher")
        row: Dict[str, Any] = {
            "metric": name, "direction": direction,
            "baseline": b, "candidate": c,
            "delta": None, "delta_pct": None, "verdict": None,
        }
        if b is None:
            row["verdict"] = "added"
        elif c is None:
            row["verdict"] = "removed"
        else:
            delta = c - b
            row["delta"] = round(delta, 4)
            row["delta_pct"] = (round(delta / b * 100.0, 2)
                                if b != 0.0 else None)
            if delta == 0.0:
                row["verdict"] = "tie"
            elif (delta > 0.0) == (direction == "higher"):
                row["verdict"] = "gain"
            else:
                row["verdict"] = "drop"
        rows.append(row)
    return rows


def fmt_num(v: Optional[float]) -> str:
    if v is None:
        return "—"
    r = round(v, 4)
    s = f"{r:.4f}".rstrip("0").rstrip(".")
    return s if s not in ("", "-0") else "0"


def fmt_delta(row: dict) -> Tuple[str, str]:
    if row["delta"] is None:
        return "—", "—"
    d = row["delta"]
    sign = "+" if d > 0 else ("-" if d < 0 else "")
    dtxt = f"{sign}{fmt_num(abs(d))}" if d != 0 else "0"
    if row["delta_pct"] is None:
        return dtxt, "—"
    p = row["delta_pct"]
    ptxt = f"{'+' if p > 0 else ('-' if p < 0 else '')}{abs(p):.2f}%"
    return dtxt, ptxt


def esc(name: str) -> str:
    """ESCAPE law: table-safe metric spelling."""
    return name.replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ")


def render_markdown(env: dict, rows: List[dict]) -> str:
    s = env
    out = [f"# {s['title']}", ""]
    out.append(f"Baseline `{esc(s['baseline_run'])}` → candidate "
               f"`{esc(s['candidate_run'])}` — benchmark regression "
               "changelog (metric-level deltas; gains ▲, drops ▼).")
    out += ["", "| Metric | Baseline | Candidate | Δ | Δ% | Verdict |",
            "| --- | ---: | ---: | ---: | ---: | :-- |"]
    for row in rows:
        dtxt, ptxt = fmt_delta(row)
        out.append(f"| {esc(row['metric'])} | {fmt_num(row['baseline'])} "
                   f"| {fmt_num(row['candidate'])} | {dtxt} | {ptxt} "
                   f"| {VERDICTS[row['verdict']]} |")
    summ = s["summary"]
    out += ["",
            f"**Summary:** {summ['n_metrics']} metrics — {summ['n_gains']} "
            f"gains, {summ['n_drops']} drops, {summ['n_ties']} ties, "
            f"{summ['n_added']} added, {summ['n_removed']} removed.",
            "",
            f"Gate: rc {s['gate_rc']} "
            + ("(a drop exists — CI regression gate fires)."
               if s["gate_rc"] == 3 else
               "(no drops; violations would force rc 2)."),
            "",
            f"Schema `{SCHEMA}`. Deterministic, offline, stdlib-only.", ""]
    return "\n".join(out)


def build_report(doc: object, title: str | None = None,
                 source_path: Optional[Path] = None,
                 ) -> Tuple[str, dict, int]:
    """(markdown, envelope, rc). rc 0 clean / 1 (caller) / 2 violations /
    3 drop gate."""
    baseline, candidate, directions, viol, doc_title, brun, crun = \
        parse_input(doc)
    heading = title if isinstance(title, str) and title else doc_title
    rows = build_rows(baseline, candidate, directions)
    counts = {"gain": 0, "drop": 0, "tie": 0, "added": 0, "removed": 0}
    for row in rows:
        counts[row["verdict"]] += 1
    gate_rc = 3 if counts["drop"] else 0
    rc = 2 if viol else gate_rc
    env: Dict[str, Any] = {
        "schema": SCHEMA,
        "title": heading,
        "input": relocatable(source_path) if source_path is not None
                 else "inline",
        "baseline_run": brun,
        "candidate_run": crun,
        "n_metrics": len(rows),
        "n_gains": counts["gain"], "n_drops": counts["drop"],
        "n_ties": counts["tie"], "n_added": counts["added"],
        "n_removed": counts["removed"],
        "gate_rc": gate_rc,
        "summary": {"n_metrics": len(rows),
                    "n_gains": counts["gain"], "n_drops": counts["drop"],
                    "n_ties": counts["tie"], "n_added": counts["added"],
                    "n_removed": counts["removed"]},
        "rows": rows,
        "violations": viol,
    }
    return render_markdown(env, rows), env, rc


# ------------------------------------------------------------------ main


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="benchmark_regression_changelog",
        description="Diff two eval run summaries into a Markdown delta "
        "table. rc 0 clean / 1 unreadable / 2 violations / 3 drop gate.")
    ap.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT,
                    help=f"two-run JSON (default {DEFAULT_INPUT.name})")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help=f"output directory (default {DEFAULT_OUT})")
    ap.add_argument("--check", type=Path, default=None, metavar="DIR",
                    help="regenerate into a temp dir and compare sha256 + "
                         "metadata fields")
    ap.add_argument("--title", default=None,
                    help="heading override (default: input title or house "
                         "default)")
    ap.add_argument("--json", action="store_true",
                    help="print the results envelope to stdout")
    args = ap.parse_args(argv)

    try:
        doc = json.loads(args.input.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    md, env, rc = build_report(doc, args.title, source_path=args.input)
    rendered = {
        MD_NAME: md,
        JSON_NAME: json.dumps(env, indent=1, sort_keys=True) + "\n",
    }
    if args.json:
        print(rendered[JSON_NAME], end="")

    if args.check is not None:
        target = args.check
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "out"
            tmp.mkdir(parents=True)
            for name, text in rendered.items():
                (tmp / name).write_text(text, encoding="utf-8")
            mismatches: List[str] = []
            for name in rendered:
                live, fresh = target / name, tmp / name
                if not live.exists():
                    mismatches.append(f"{name}: missing")
                elif sha256_file(live) != sha256_file(fresh):
                    mismatches.append(f"{name}: sha256 differs")
            fresh_json = tmp / JSON_NAME
            try:
                payload = json.loads(fresh_json.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                mismatches.append(f"{JSON_NAME}: unreadable ({exc})")
                payload = {}
            for field in ARTIFACT_METADATA_FIELDS:
                if field not in payload:
                    mismatches.append(f"{JSON_NAME}: field {field!r} absent")
                elif payload[field] is None:
                    mismatches.append(f"{JSON_NAME}: field {field!r} is null")
            live_json = target / JSON_NAME
            if live_json.exists() and payload:
                try:
                    live_payload = json.loads(
                        live_json.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    live_payload = {}
                for field in ARTIFACT_METADATA_FIELDS:
                    if field in live_payload and field in payload:
                        if live_payload[field] != payload[field]:
                            mismatches.append(
                                f"{JSON_NAME}: field {field!r} drifted")
        if mismatches:
            for m in mismatches:
                print(f"drift: {m}", file=sys.stderr)
            return rc if rc else 1
        print(f"check: {target} stable ({len(rendered)} artefacts, "
              f"{len(ARTIFACT_METADATA_FIELDS)} metadata fields)")
        return rc

    args.out.mkdir(parents=True, exist_ok=True)
    for name, text in rendered.items():
        (args.out / name).write_text(text, encoding="utf-8")
    print(f"wrote {len(rendered)} artefacts to {args.out}: "
          + ", ".join(sorted(rendered)))
    return rc


if __name__ == "__main__":
    sys.exit(main())
