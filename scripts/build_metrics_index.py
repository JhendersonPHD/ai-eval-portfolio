#!/usr/bin/env python3
"""Wave 174 (2026-12-21) — benchmark-table JSON schema + sorted-index builder.

Queue head ``wt4_cua_grounding_v2-w2280-2``: "Add interactive benchmark table
JSON schema & sorting helper". Pure stdlib, offline, deterministic — the same
contract family as ``scripts/validate_eval_runs.py`` (wave 283) and
``scripts/check_internal_links.py`` (wave 282).

Schema ``l3-portfolio/benchmark-table/v1`` — one JSON document:

    {
      "schema_version": "l3-portfolio/benchmark-table/v1",
      "entries": [
        {
          "id":        "<kebab-case, document-unique>",
          "study":     "<kebab-case run/case-study slug>",
          "metric":    "<non-empty metric name>",
          "value":     <finite int|float>,
          "unit":      "<non-empty unit token: ratio|ms|s|tokens|count|...>",
          "direction": "higher_is_better" | "lower_is_better",
          "source":    "<repo-relative path or URL>",
          "n":         <optional non-negative int>,
          "notes":     <optional string>
        }, ...
      ]
    }

Validation rules (B-family), each producing ``{"rule", "locator", "detail"}``
findings sorted by ``(rule, locator, detail)`` so repeated runs are
byte-identical:

  B1  schema_version is the exact schema string
  B2  entries is a non-empty list
  B3  entry.id is kebab-case and document-unique
  B4  entry.study is kebab-case
  B5  entry.metric is a non-empty string
  B6  entry.value is a finite int/float (bool rejected, NaN/inf rejected)
  B7  entry.direction is in the closed set
  B8  entry.unit is a non-empty string
  B9  entry.source is a non-empty string
  B10 optional entry.n is a non-negative int (bool rejected)
  B11 optional entry.notes is a string
  C1  corpus rule: a runs/<study>/results.json that exists but fails to parse
      (only in ``collect_from_runs`` mode)

Sorting helper ``sort_entries(entries, sort_by)`` — a TOTAL order, ties broken
by ``id``, so output is byte-identical across runs:

  metric  (metric.lower(), study, id)          — default; table alphabetically
  study   (study, metric.lower(), id)          — grouped by study
  value   (-value, metric.lower(), study, id)  — biggest number first
  best    (metric.lower(), direction-aware rank, study, id) — per-metric
          best-first table row order (higher_is_better -> value desc,
          lower_is_better -> value asc)
  id      (id,)

``collect_from_runs(runs_dir)`` builds entries from the live corpus
``runs/*/results.json`` ``headline`` metric dicts: id ``<study>--<metric>``,
unit heuristics (``*_s``->``s``, ``*_tokens``->``tokens``, rate-like keys per
``validate_eval_runs.py`` RATE_KEY_RE -> ``ratio``, else ``count``), direction
heuristics (fpr/asr/misses/latency/failures/truncations/errors/timeouts/costs
-> ``lower_is_better``, else ``higher_is_better``), source
``runs/<study>/results.json``.

Exit codes: ``0`` = clean, ``2`` = violations found, ``1`` = usage/IO error —
identical contract to the wave-282/283 siblings. CLI:

    build_metrics_index.py (--doc FILE | --runs DIR) [--out FILE]
                           [--sort-by metric|study|value|best|id]

With ``--out`` the sorted document (indent 2, trailing newline) is written
there; without it, to stdout. Violations print the findings JSON and exit 2.

Pure functions (``validate_document``, ``validate_entry``, ``sort_entries``,
``build_index``, ``collect_from_runs``) are importable for pytest (see
``test_wave174_build_metrics_index_pins.py``).
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO = Path(__file__).resolve().parent.parent
DEFAULT_RUNS = REPO / "runs"

SCHEMA_VERSION = "l3-portfolio/benchmark-table/v1"
KEBAB_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
DIRECTIONS = ("higher_is_better", "lower_is_better")
SORT_KEYS = ("metric", "study", "value", "best", "id")

RATE_KEY_RE = re.compile(
    r"(rate|accuracy|f1|auc|precision|recall|purity|ratio|jaccard|"
    r"agreement|consistency|coverage|wilson)",
    re.I,
)
LOWER_BETTER_RE = re.compile(
    r"(fpr|asr|misses|latency|failures|truncations|errors?|timeouts?|costs?)",
    re.I,
)

Finding = Tuple[str, str, str]  # (rule, locator, detail)


# --------------------------------------------------------------------------- #
# validation
# --------------------------------------------------------------------------- #

def _kebab_finding(rule: str, locator: str, value: Any) -> Finding:
    return (rule, locator, f"expected kebab-case ^[a-z0-9][a-z0-9-]*$, got {value!r}")


def validate_entry(entry: Any, index: int) -> List[Finding]:
    """B3-B11 for one entry. ``index`` is the entries-list position (locator)."""
    loc = f"entries[{index}]"
    out: List[Finding] = []
    if not isinstance(entry, dict):
        return [(("B2"), loc, f"entry is {type(entry).__name__}, expected object")]
    for key in ("id", "study", "metric", "value", "unit", "direction", "source"):
        if key not in entry:
            out.append(("B3" if key == "id" else "B3", loc, f"missing required key {key!r}"))
    eid = entry.get("id")
    if isinstance(eid, str) and not KEBAB_RE.match(eid):
        out.append(_kebab_finding("B3", f"{loc}.id", eid))
    study = entry.get("study")
    if isinstance(study, str) and not KEBAB_RE.match(study):
        out.append(_kebab_finding("B4", f"{loc}.study", study))
    metric = entry.get("metric")
    if not (isinstance(metric, str) and metric.strip()):
        out.append(("B5", f"{loc}.metric", f"expected non-empty string, got {metric!r}"))
    value = entry.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        out.append(("B6", f"{loc}.value", f"expected finite int/float, got {value!r}"))
    elif isinstance(value, float) and not math.isfinite(value):
        out.append(("B6", f"{loc}.value", f"expected finite int/float, got {value!r}"))
    direction = entry.get("direction")
    if direction not in DIRECTIONS:
        out.append(("B7", f"{loc}.direction",
                    f"expected one of {DIRECTIONS}, got {direction!r}"))
    unit = entry.get("unit")
    if not (isinstance(unit, str) and unit.strip()):
        out.append(("B8", f"{loc}.unit", f"expected non-empty string, got {unit!r}"))
    source = entry.get("source")
    if not (isinstance(source, str) and source.strip()):
        out.append(("B9", f"{loc}.source", f"expected non-empty string, got {source!r}"))
    if "n" in entry:
        n = entry["n"]
        if isinstance(n, bool) or not isinstance(n, int) or n < 0:
            out.append(("B10", f"{loc}.n", f"expected non-negative int, got {n!r}"))
    if "notes" in entry and not isinstance(entry["notes"], str):
        out.append(("B11", f"{loc}.notes",
                    f"expected string, got {type(entry['notes']).__name__}"))
    return out


def validate_document(doc: Any) -> List[Finding]:
    """B1-B11 for a whole benchmark-table document; sorted findings."""
    findings: List[Finding] = []
    if not isinstance(doc, dict):
        return [("B2", "$", f"document is {type(doc).__name__}, expected object")]
    sv = doc.get("schema_version")
    if sv != SCHEMA_VERSION:
        findings.append(("B1", "$.schema_version",
                         f"expected {SCHEMA_VERSION!r}, got {sv!r}"))
    entries = doc.get("entries")
    if not isinstance(entries, list):
        findings.append(("B2", "$.entries",
                         f"expected list, got {type(entries).__name__}"))
        entries = []
    elif not entries:
        findings.append(("B2", "$.entries", "expected non-empty list"))
    seen: Dict[str, int] = {}
    for i, entry in enumerate(entries):
        findings.extend(validate_entry(entry, i))
        if isinstance(entry, dict) and isinstance(entry.get("id"), str):
            seen[entry["id"]] = seen.get(entry["id"], 0) + 1
    for eid, count in seen.items():
        if count > 1:
            findings.append(("B3", f"entries[id={eid}]", f"id repeated {count}x"))
    findings.sort()
    return findings


# --------------------------------------------------------------------------- #
# sorting helper
# --------------------------------------------------------------------------- #

def _best_rank(entry: Dict[str, Any]) -> Tuple[int, float]:
    """Direction-aware within-metric rank: best row first."""
    value = float(entry.get("value", 0.0))
    if entry.get("direction") == "lower_is_better":
        return (0, value)
    return (0, -value)


def sort_entries(entries: List[Dict[str, Any]], sort_by: str = "metric") -> List[Dict[str, Any]]:
    """Return a NEW list sorted into a total order; ties break on ``id``."""
    if sort_by not in SORT_KEYS:
        raise ValueError(f"sort_by must be one of {SORT_KEYS}, got {sort_by!r}")

    def key(e: Dict[str, Any]) -> Tuple:
        metric = str(e.get("metric", "")).lower()
        study = str(e.get("study", ""))
        eid = str(e.get("id", ""))
        if sort_by == "study":
            return (study, metric, eid)
        if sort_by == "value":
            return (-float(e.get("value", 0.0)), metric, study, eid)
        if sort_by == "best":
            return (metric, _best_rank(e), study, eid)
        if sort_by == "id":
            return (eid,)
        return (metric, study, eid)  # "metric" (default)

    return sorted(entries, key=key)


def build_index(doc: Dict[str, Any], sort_by: str = "metric") -> Dict[str, Any]:
    """Sorted-index builder: deep-copy ``doc`` with ``entries`` in sort order.

    The input document is never mutated; the output validates clean whenever
    the input does (sorting permutes entries, findings are order-stable).
    """
    out = json.loads(json.dumps(doc))  # deep copy, stdlib law
    entries = out.get("entries")
    if isinstance(entries, list):
        out["entries"] = sort_entries(entries, sort_by)
    return out


# --------------------------------------------------------------------------- #
# live-corpus collector
# --------------------------------------------------------------------------- #

def _unit_for(key: str) -> str:
    if "_tokens" in key:
        return "tokens"
    if re.search(r"(^|_)ms($|[_])", key):
        return "ms"
    if key.endswith(("_s", "_sec")):
        return "s"
    if RATE_KEY_RE.search(key):
        return "ratio"
    return "count"


def _direction_for(key: str) -> str:
    return "lower_is_better" if LOWER_BETTER_RE.search(key) else "higher_is_better"


def _kebab(token: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", token.lower()).strip("-") or "metric"


def collect_from_runs(runs_dir: Path) -> Tuple[List[Dict[str, Any]], List[Finding]]:
    """Build benchmark-table entries from ``runs/*/results.json`` headlines.

    Directories without ``results.json`` are skipped silently; a
    ``results.json`` that exists but fails to parse yields a C1 finding; a
    run without a ``headline`` dict contributes no rows (skipped silently).
    Entries are UNSORTED here (sort via ``sort_entries``/``build_index``).
    """
    entries: List[Dict[str, Any]] = []
    findings: List[Finding] = []
    if not runs_dir.is_dir():
        return entries, [("C1", str(runs_dir), "runs directory missing")]
    for run_dir in sorted(runs_dir.iterdir()):
        if not run_dir.is_dir() or run_dir.name.startswith("."):
            continue
        results = run_dir / "results.json"
        if not results.is_file():
            continue
        try:
            data = json.loads(results.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            findings.append(("C1", f"runs/{run_dir.name}/results.json", f"unparseable: {exc}"))
            continue
        study = data.get("study") if isinstance(data, dict) else None
        if not (isinstance(study, str) and study):
            study = run_dir.name
        headline = data.get("headline") if isinstance(data, dict) else None
        if not isinstance(headline, dict):
            continue  # runs without headline metrics contribute no rows
        for metric in sorted(headline):
            value = headline[metric]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                continue  # non-numeric headline fields are not table rows
            entries.append({
                "id": f"{_kebab(study)}--{_kebab(metric)}",
                "study": _kebab(study),
                "metric": metric,
                "value": value,
                "unit": _unit_for(metric),
                "direction": _direction_for(metric),
                "source": f"runs/{run_dir.name}/results.json",
            })
    findings.sort()
    return entries, findings


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def _emit(doc: Dict[str, Any], out: Path | None) -> None:
    text = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    if out is not None:
        out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--doc", type=Path, help="benchmark-table JSON document to validate/sort")
    src.add_argument("--runs", type=Path, default=None,
                     help=f"runs directory to collect headline metrics from (default {DEFAULT_RUNS})")
    ap.add_argument("--out", type=Path, default=None, help="write sorted JSON here (default stdout)")
    ap.add_argument("--sort-by", choices=SORT_KEYS, default="metric")
    args = ap.parse_args(argv)

    if args.doc is not None:
        try:
            doc = json.loads(args.doc.read_text(encoding="utf-8"))
        except FileNotFoundError:
            print(json.dumps([("B0", str(args.doc), "file not found")]), file=sys.stdout)
            return 1
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            print(json.dumps([("B0", str(args.doc), f"unparseable: {exc}")]), file=sys.stdout)
            return 1
        findings = validate_document(doc)
        if findings:
            print(json.dumps([list(f) for f in findings], indent=2))
            return 2
        _emit(build_index(doc, args.sort_by), args.out)
        return 0

    # --runs mode
    entries, findings = collect_from_runs(args.runs if args.runs is not None else DEFAULT_RUNS)
    hard = [f for f in findings if f[0] == "C1"]
    doc = {"schema_version": SCHEMA_VERSION, "entries": entries}
    doc_findings = validate_document(doc)
    if hard or doc_findings:
        print(json.dumps([list(f) for f in sorted(hard + doc_findings)], indent=2))
        return 2
    _emit(build_index(doc, args.sort_by), args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
