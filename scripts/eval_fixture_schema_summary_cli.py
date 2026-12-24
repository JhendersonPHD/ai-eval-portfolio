#!/usr/bin/env python3
"""eval_fixture_schema_summary_cli.py — eval JSON fixtures -> field-presence summary.

Wave 262 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md: the
six case-study Deep Dive pages and their 30s explainers cite fields from
142+ heterogeneous run/fixture JSONs — which keys are guaranteed present vs.
per-study optional is currently tribal knowledge, and every explainer overlay
or CI step that reads a field needs that answer on screen).

Family position: validate_eval_runs.py (w283) checks VALUES against bounds,
diff_eval_results.py (w290) diffs two files metric-by-metric,
build_metrics_index.py indexes metric NAMES, case_study_metric_table_cli.py
(w261) renders values side-by-side. None of them answers "what is the schema
of this corpus" — this CLI is the structural twin: a field PRESENCE census
inferring required/optional like a JSON-Schema generator does over samples
(required = every sample has the key; see the Draft-07 inference precedent,
jsonformatting.org/json-schema-generator, github.com/kmikko/shape-infer).

INPUT selection (deterministic, sorted by repo-relative path):
  --fixture FILE   repeatable explicit JSON object file; STRICT (bad = rc 2).
  --runs-dir DIR   auto-scan DIR/*/results.json + DIR/*/result.json
                   (same RESULT_NAMES law as w261; default ``runs``).
  --include GLOB   repeatable repo-relative glob, e.g.
                   ``site/oss-tools/*/src/*/fixtures/*.json`` or ``fixtures/**/*.json``.
  Auto-scan runs ONLY when neither --fixture nor --include is given (explicit
  selection law inherited from w261: named inputs override the broad scan).
  Auto-scanned bad JSON / non-dicts are SKIPPED with a census counter (live
  corpus has 2 such legacy files); explicit inputs raise InputLaw rc 2.

ANALYSIS: for each cohort, every dot-path key up to --max-depth (default 1 =
top-level keys; dicts recurse, lists render as leaf ``array``, None as ``null``)
gets presence ``n/N``, a percentage, the sorted type set, and a status:
  presence*100/N >= --required-pct (default 100.0) -> ``required`` else
  ``optional`` — the exact JSON-Schema ``required`` inference law over samples.
Cohorts: --cohort DOT.PATH groups files by a scalar field value (e.g.
``--cohort schema`` splits the corpus by its ``l3-portfolio/<tool>/v1``
markers); missing key / non-scalar -> bucket ``<none>``. No --cohort = one
cohort named ``all``. Required/optional is computed PER cohort.

LAWS / advisories (pinned by tests/test_wave262_eval_fixture_schema_summary_cli.py):
  S1 type_mismatch      — a field appears with >1 JSON type in a cohort ->
      cell lists ``integer+string`` etc. ADVISORY (never flips rc).
  S2 schema_marker_split — cohort ``all`` while inputs carry >=2 distinct
      top-level ``schema`` values -> suggests --cohort schema. ADVISORY.
  S3 no_required_fields — a cohort whose census has zero required fields ->
      section note. ADVISORY.
  InputLaw -> rc 2: repo root missing; zero inputs after selection; explicit
      --fixture missing / unparseable / not a JSON object.
  rc 0 otherwise (a summary is a renderer, not a gate — same law as w261).

OUTPUT: Markdown to stdout (--md-out to save) or --json payload
(schema l3-portfolio/eval-fixture-schema-summary/v1). Zero clock, sorted
cohorts/fields/advisories -> byte-identical re-runs.

Usage::

    python3 scripts/eval_fixture_schema_summary_cli.py
    python3 scripts/eval_fixture_schema_summary_cli.py --fixture runs/judge-compare/results.json --fixture runs/vlm-grounding-eval/results.json
    python3 scripts/eval_fixture_schema_summary_cli.py --include 'site/oss-tools/*/src/*/fixtures/*.json' --max-depth 2
    python3 scripts/eval_fixture_schema_summary_cli.py --cohort schema --required-pct 80
    python3 scripts/eval_fixture_schema_summary_cli.py --json-out r.json --md-out r.md
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent

OUT_SCHEMA = "l3-portfolio/eval-fixture-schema-summary/v1"
DEFAULT_RUNS_DIR = "runs"
RESULT_NAMES = ("results.json", "result.json")
NONE_BUCKET = "<none>"

TYPE_NAMES = {
    dict: "object",
    list: "array",
    bool: "boolean",
    str: "string",
    int: "integer",
    float: "number",
    type(None): "null",
}


def _rel(p: Path, repo: Path) -> str:
    try:
        return str(p.relative_to(repo))
    except ValueError:
        return str(p)


def json_type(v: Any) -> str:
    # bool is an int subclass: check it first (jsonschema distinguishes them)
    for cls in (dict, list, bool, str, int, float):
        if isinstance(v, cls):
            return TYPE_NAMES[cls]
    return TYPE_NAMES[type(None)]


def walk_fields(doc: Dict[str, Any], max_depth: int,
                prefix: str = "") -> Dict[str, str]:
    """dot-path -> json type name, recursing into dicts up to max_depth.

    depth counts path segments: --max-depth 1 yields top-level keys only;
    2 adds one nesting level. Lists/None are leaf types, never recursed."""
    out: Dict[str, str] = {}
    if max_depth <= 0:
        return out
    for k, v in doc.items():
        path = "%s.%s" % (prefix, k) if prefix else str(k)
        out[path] = json_type(v)
        if isinstance(v, dict):
            out.update(walk_fields(v, max_depth - 1, path))
    return out


def cohort_key(doc: Dict[str, Any], key: Optional[str]) -> str:
    if key is None:
        return "all"
    node: Any = doc
    for seg in key.split("."):
        if not isinstance(node, dict) or seg not in node:
            return NONE_BUCKET
        node = node[seg]
    if isinstance(node, bool) or not isinstance(node, (str, int, float)):
        return NONE_BUCKET
    return str(node)


def sanitize_cell(text: str) -> str:
    return (text.replace("\r", " ").replace("\n", " ").replace("\t", " ")
            .replace("|", "\\|").strip())


def select_inputs(args, repo: Path) -> Tuple[List[Path], int]:
    """(sorted input files, auto_skipped_bad_json). Raises ValueError on
    InputLaw violations (bad explicit --fixture)."""
    files: List[Path] = []
    seen: set = set()
    skipped = 0

    def add(p: Path) -> None:
        r = str(_rel(p, repo))
        if r not in seen:
            seen.add(r)
            files.append(p)

    for s in args.fixtures:
        p = Path(s)
        p = p if p.is_absolute() else (repo / p)
        if not p.is_file():
            raise ValueError("explicit --fixture is not a file: %s" % _rel(p, repo))
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError("explicit --fixture unreadable/invalid JSON %s: %s"
                             % (_rel(p, repo), exc)) from exc
        if not isinstance(doc, dict):
            raise ValueError("explicit --fixture is not a JSON object: %s"
                             % _rel(p, repo))
        add(p)
    if args.include:
        for pat in args.include:
            for f in sorted(repo.glob(pat)):
                if not f.is_file():
                    continue
                try:
                    d = json.loads(f.read_text(encoding="utf-8"))
                    if not isinstance(d, dict):
                        skipped += 1
                        continue
                except (OSError, ValueError):
                    skipped += 1
                    continue
                add(f)
    if not args.fixtures and not args.include:
        root = (repo / args.runs_dir) if not Path(args.runs_dir).is_absolute() \
            else Path(args.runs_dir)
        if root.is_dir():
            for name in RESULT_NAMES:
                for f in sorted(root.glob("*/" + name)):
                    if not f.is_file():
                        continue
                    try:
                        d = json.loads(f.read_text(encoding="utf-8"))
                        if not isinstance(d, dict):
                            skipped += 1
                            continue
                    except (OSError, ValueError):
                        skipped += 1
                        continue
                    add(f)
    files.sort(key=lambda p: _rel(p, repo))
    return files, skipped



def summarize(rows: List[Tuple[str, Dict[str, Any]]], cohort_fn,
              max_depth: int, required_pct: float,
              single_cohort: bool) -> Tuple[List[Dict[str, Any]],
                                            List[Dict[str, str]]]:
    """(cohort dicts, advisories). rows = [(rel, doc)] with doc dicts."""
    advisories: List[Dict[str, str]] = []
    groups: Dict[str, List[Tuple[str, Dict[str, Any]]]] = {}
    for rel, doc in rows:
        groups.setdefault(cohort_fn(doc), []).append((rel, doc))
    cohorts: List[Dict[str, Any]] = []
    for name in sorted(groups):
        members = groups[name]
        n = len(members)
        presence: Dict[str, int] = {}
        types: Dict[str, set] = {}
        for _rel_, doc in members:
            for path, tname in walk_fields(doc, max_depth).items():
                presence[path] = presence.get(path, 0) + 1
                types.setdefault(path, set()).add(tname)
        fields = []
        for path in sorted(presence):
            cnt = presence[path]
            pct = 100.0 * cnt / n
            tset = sorted(types[path])
            status = "required" if pct >= required_pct else "optional"
            if len(tset) > 1:
                advisories.append({
                    "law": "S1", "kind": "type_mismatch", "cohort": name,
                    "detail": "%s appears as %s in %d file(s)"
                              % (path, "+".join(tset), cnt)})
            fields.append({"path": path, "presence": cnt, "files": n,
                           "types": tset, "status": status})
        if not any(f["status"] == "required" for f in fields):
            advisories.append({
                "law": "S3", "kind": "no_required_fields", "cohort": name,
                "detail": "no field reaches %.1f%% presence across %d file(s)"
                          % (required_pct, n)})
        cohorts.append({"name": name, "files": n,
                        "inputs": sorted(r for r, _d in members),
                        "fields": fields,
                        "required": [f["path"] for f in fields
                                     if f["status"] == "required"],
                        "optional": [f["path"] for f in fields
                                     if f["status"] == "optional"]})
    if single_cohort:
        markers = set()
        for _rel_, doc in rows:
            sv = doc.get("schema", doc.get("schema_version"))
            if isinstance(sv, str):
                markers.add(sv)
        if len(markers) >= 2:
            advisories.append({
                "law": "S2", "kind": "schema_marker_split", "cohort": "all",
                "detail": "%d distinct schema markers -> pass --cohort schema"
                          % len(markers)})
    advisories.sort(key=lambda a: (a["law"], a["cohort"], a["detail"]))
    return cohorts, advisories


def render_md(cohorts: List[Dict[str, Any]], threshold: float,
              notes: List[str]) -> str:
    out = ["# Eval fixture schema summary", ""]
    out.append("- cohorts: %d | required-threshold: %.1f%%"
               % (len(cohorts), threshold))
    out.append("")
    for c in cohorts:
        out.append("## Cohort: %s (%d files)"
                   % (sanitize_cell(c["name"]), c["files"]))
        out.append("")
        out.append("| field | presence | % | status | types |")
        out.append("| --- | ---: | ---: | --- | --- |")
        for f in c["fields"]:
            out.append("| %s | %d/%d | %.1f | %s | %s |" % (
                sanitize_cell(f["path"]), f["presence"], c["files"],
                100.0 * f["presence"] / c["files"], f["status"],
                "+".join(f["types"])))
        out.append("")
        out.append("Required (%d): %s" % (
            len(c["required"]), ", ".join(c["required"]) or "none"))
        out.append("")
    if notes:
        out.append("Notes:")
        out.extend("- %s" % n for n in notes)
        out.append("")
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--fixture", action="append", dest="fixtures", default=[],
                    help="explicit eval/fixture JSON file (repeatable); "
                         "overrides the runs-dir scan")
    ap.add_argument("--runs-dir", default=DEFAULT_RUNS_DIR,
                    help="auto-scan dir/*/results.json + dir/*/result.json")
    ap.add_argument("--include", action="append", default=[],
                    help="extra repo-relative glob of *.json fixtures "
                         "(repeatable); also overrides the default scan")
    ap.add_argument("--cohort", default=None, metavar="DOT.PATH",
                    help="group files by this scalar field (e.g. schema); "
                         "default one cohort 'all'")
    ap.add_argument("--max-depth", type=int, default=1,
                    help="dot-path nesting depth (1 = top-level keys only)")
    ap.add_argument("--required-pct", type=float, default=100.0,
                    help="presence %% at/above which a field is 'required'")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)
    repo = Path(args.repo)
    if not repo.is_dir():
        print("INPUT-LAW: repo root is not a directory: %s" % repo,
              file=sys.stderr)
        return 2
    if args.max_depth < 1:
        print("INPUT-LAW: --max-depth must be >= 1", file=sys.stderr)
        return 2
    try:
        files, skipped = select_inputs(args, repo)
    except ValueError as exc:
        print("INPUT-LAW: %s" % exc, file=sys.stderr)
        return 2
    if not files:
        print("INPUT-LAW: zero eval JSON inputs (--fixture/--include/"
              "--runs-dir %s)" % args.runs_dir, file=sys.stderr)
        return 2
    rows: List[Tuple[str, Dict[str, Any]]] = []
    cohort_fn = ((lambda doc: cohort_key(doc, args.cohort)) if args.cohort
                 else (lambda doc: "all"))
    for p in files:
        doc = json.loads(p.read_text(encoding="utf-8"))
        rows.append((_rel(p, repo), doc))
    cohorts, advisories = summarize(rows, cohort_fn, args.max_depth,
                                    args.required_pct, not args.cohort)
    notes = ["%s [%s]: %s" % (a["kind"], a["cohort"], a["detail"])
             for a in advisories]
    if skipped:
        notes.insert(0, "auto-skipped %d bad/non-object JSON file(s) during "
                        "scan" % skipped)
    md = render_md(cohorts, args.required_pct, notes)
    payload = {
        "schema": OUT_SCHEMA, "repo": repo.resolve().name,
        "selection": {
            "cohort_field": args.cohort, "max_depth": args.max_depth,
            "required_pct": args.required_pct,
            "auto_scan": not (args.fixtures or args.include),
        },
        "inputs": [
            {"path": rel, "cohort": cohort_fn(doc)}
            for rel, doc in sorted(rows, key=lambda r: r[0])],
        "census": {
            "files": len(rows), "cohorts": len(cohorts), "skipped_bad_json": skipped,
            "fields_total": sum(len(c["fields"]) for c in cohorts),
            "required_total": sum(len(c["required"]) for c in cohorts),
            "advisory_count": len(advisories),
        },
        "cohorts": cohorts, "advisories": advisories,
    }
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=True))
    else:
        sys.stdout.write(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
