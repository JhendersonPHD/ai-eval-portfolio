#!/usr/bin/env python3
"""Do the shipped example eval fixtures declare seed, metric units and n?

WHY THIS EXISTS
---------------
``check_benchmark_seed_fields.py`` grades artifacts under ``runs/`` and
``check_metric_consistency.py`` grades case-study prose. Neither opens
``tools/*_example.json`` — the fixtures a reviewer copies to try a tool.
Those fixtures are the portfolio's advertised reproducibility surface: if
the example input declares no seed, no unit for a bare ``value`` and no
sample size, then the chart it renders is an unlabelled number, and the
"deterministic, reproducible eval pipeline" claim has nothing under it.

THE CONTRACT
------------
Scope: a fixture is IN SCOPE when it carries at least one *metric leaf* —
a numeric leaf whose key names a measured quantity. Fixtures with no
metric leaf (nav specs, CSS token tables, sitemap shapes) are counted as
``out_of_scope`` and never graded. Keys under ``weights`` / ``thresholds``
/ ``bins`` / ``slo`` / ``budget`` / ``axes`` are configuration, not
measurements, and are never metric leaves.

Laws (schema ``l3-portfolio/eval-fixture-schema-lint/v1``):

  E0 ``unparseable``          a whole ``*.json`` fixture that does not parse.
                              Never a silent skip. A JSONL fixture's
                              unparseable LINE is A0, not E0 — a linter's
                              own example deliberately ships one.
  E1 ``seed_missing``         no seed-like key anywhere in the tree, and no
                              non-empty ``seed_policy`` string.
  E2 ``unit_undetermined``    a metric leaf whose unit cannot be
                              determined, grouped per metric key.
  E3 ``sample_size_missing``  no sample-count-like key anywhere in the tree.
  E4 ``malformed_value``      a seed key holds bool / float / negative int /
                              empty string / null; a count key holds a
                              non-positive int, a non-integer float, a
                              string or a bool. A count of 0 inside a
                              histogram bin (numeric ``lower`` and
                              ``upper``) is an empty bin — data, not a
                              malformed n.
  A1 ``sample_size_partial``  counts exist, but at least one metric-bearing
                              container declares none of its own.
  A2 ``unit_by_prose``        the unit is recoverable only from a sibling
                              ``label`` / ``name`` / ``title`` string.
  A0 ``jsonl_line_skipped``   a JSONL line that does not parse; the line is
                              skipped and the record count is the valid rows.

UNIT LAW (first match wins, per metric leaf):

  1. the leaf's own container declares a unit field (``unit`` / ``units`` /
     ``metric_unit`` / ``value_unit`` / ``unit_label`` / ``y_unit`` /
     ``axis_unit``). A non-empty string determines the unit; an EMPTY or
     non-string unit is a declared-but-undetermined unit — prose does not
     rescue it (E2).
  2. the key name carries a unit suffix (``_ms``, ``_s``, ``_pct``, ``_pp``,
     ``_bytes``, ``_kb``, ``_mb``, ``_usd``, ``_per_1k``, ``_tok``,
     ``_tokens``, ``_sec``, ``_min``).
  3. the key names a known proportion or correlation AND the value lies in
     that key's range (``pass_rate`` in [0,1], ``spearman`` in [-1,1]) —
     dimensionless, no unit required.
  4. a sibling ``label`` / ``name`` / ``title`` contains a unit word —
     advisory A2, never an error.
  5. otherwise E2.

A bare ``value`` / ``cost`` / ``tokens`` outside those cases is E2 even when
the number happens to sit in [0,1]: the linter infers dimensionlessness from
the key NAME, never from the value.

JSONL fixtures declare their sample size by construction: the record count is
the n, so E3/A1 never fire for them.

Severity law: absence = error (E1-E3); declared-but-undeterminable =
advisory (A1, A2); wrong type = error (E4). Exit codes: 0 clean (advisories
pass unless ``--strict-advisories``), 1 any error (or any advisory under
``--strict-advisories``), 2 bad usage / missing root / missing ``--only``
file, 3 banned tree — refused before any read.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/eval-fixture-schema-lint/v1"
DEFAULT_MAX_FILES = 2000
PRUNE_DIRS = {"__pycache__", "node_modules", "build", "lib", ".git"}
BANNED_ROOTS = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"))

SEED_KEYS = ("seed", "random_seed", "rng_seed", "seed_value")
SEED_POLICY_KEY = "seed_policy"
UNIT_KEYS = ("unit", "units", "metric_unit", "value_unit", "unit_label", "y_unit", "axis_unit")
PROSE_KEYS = ("label", "name", "title")
COUNT_KEYS = ("n", "n_samples", "sample_size", "num_samples", "sample_count", "count",
              "items", "n_items", "rows", "observations", "trials", "episodes",
              "queries", "prompts", "records", "tests", "cases", "k")
UNIT_SUFFIXES = ("_ms", "_s", "_pct", "_pp", "_bytes", "_kb", "_mb", "_usd",
                 "_per_1k", "_tok", "_tokens", "_sec", "_min")
SKIP_PARENTS = {"weights", "weight", "thresholds", "threshold", "bins", "slo",
                "budget", "budgets", "limits", "axes", "axis", "ticks"}

# proportion key -> inclusive (low, high)
PROPORTIONS = {
    "pass_rate": (0.0, 1.0), "accuracy": (0.0, 1.0), "f1": (0.0, 1.0),
    "precision": (0.0, 1.0), "recall": (0.0, 1.0), "auc": (0.0, 1.0),
    "roc_auc": (0.0, 1.0), "ndcg": (0.0, 1.0), "mrr": (0.0, 1.0), "map": (0.0, 1.0),
    "brier": (0.0, 1.0), "ece": (0.0, 1.0), "mce": (0.0, 1.0),
    "win_rate": (0.0, 1.0), "error_rate": (0.0, 1.0),
    "hallucination_rate": (0.0, 1.0), "refusal_rate": (0.0, 1.0),
    "hit_rate": (0.0, 1.0), "coverage": (0.0, 1.0), "grounding": (0.0, 1.0),
    "mean_confidence": (0.0, 1.0), "abs_gap": (0.0, 1.0),
    "score": (0.0, 1.0), "scores": (0.0, 1.0),
    # signed, dimensionless
    "spearman": (-1.0, 1.0), "pearson": (-1.0, 1.0), "kappa": (-1.0, 1.0),
    "alpha": (-1.0, 1.0), "gap": (-1.0, 1.0),
    "signed_overconfidence": (-1.0, 1.0),
}
# measured quantities that are NOT dimensionless and carry no unit in the name
SCALAR_METRICS = {"latency", "ttft", "tpot", "p50", "p95", "p99", "cost", "tokens",
                  "value", "delta", "improvement", "throughput", "goodput", "metric", "metrics"}

UNIT_WORDS = {
    "ms", "s", "sec", "secs", "second", "seconds", "minute", "minutes", "hour", "hours",
    "percent", "percentage", "pp", "bytes", "byte", "kb", "mb", "gb", "usd", "dollar",
    "dollars", "token", "tokens", "tok", "item", "items", "row", "rows", "test", "tests",
    "sample", "samples", "case", "cases", "query", "queries", "prompt", "prompts",
    "record", "records", "episode", "episodes", "trial", "trials", "point", "points",
    "page", "pages", "file", "files", "run", "runs", "call", "calls", "question",
    "questions", "document", "documents", "passage", "passages", "span", "spans",
    "error", "errors", "bug", "bugs", "finding", "findings", "hit", "hits", "miss",
    "misses", "win", "wins", "loss", "losses", "draw", "draws", "x",
}


class InputError(Exception):
    """Bad usage: missing root, missing --only file, unreadable path."""


def _leaves(node, path=(), container=None):
    """Yield (path, key, value, container) for every scalar leaf.

    ``container`` is the nearest enclosing dict (None for a bare scalar root).
    """
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _leaves(value, path + (key,), node)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _leaves(value, path + (f"[{index}]",), container)
    else:
        key = path[-1] if path and not path[-1].startswith("[") else ""
        yield path, key, node, container


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _valid_seed(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _valid_count(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _empty_bin_count(container):
    """Return True when ``container`` is a histogram bin whose ``n`` may be 0.

    An empty bin is measured data, not a malformed sample size:
    reliability_overlay_example.json ships bins with ``n: 0`` and
    ``direction: "empty"``. A bin is recognised by declared interval geometry
    (numeric ``lower`` and ``upper``); a count of 0 anywhere else, or a
    negative count inside a bin, stays E4.
    """
    if not isinstance(container, dict):
        return False
    low, high = container.get("lower"), container.get("upper")
    return _is_number(low) and _is_number(high) and low < high


def _prose_unit(container):
    """Return the prose field text that names a unit, or None."""
    if not isinstance(container, dict):
        return None
    for key in PROSE_KEYS:
        text = container.get(key)
        if isinstance(text, str) and text.strip():
            words = {w.strip("()[]{}:;,./%+-").lower() for w in text.split()}
            if words & UNIT_WORDS or "%" in text:
                return text
    return None


def _unit_verdict(key, value, container):
    """Return (law, detail) for one metric leaf; law is None when determined."""
    kl = key.lower()
    if isinstance(container, dict):
        for unit_key in UNIT_KEYS:
            if unit_key in container:
                declared = container[unit_key]
                if isinstance(declared, str) and declared.strip():
                    return None, f"unit={declared.strip()!r} declared by sibling {unit_key!r}"
                return "E2", f"sibling {unit_key!r} is {declared!r} — declared but undetermined"
    if any(kl.endswith(suffix) for suffix in UNIT_SUFFIXES):
        return None, "unit carried by the key suffix"
    if kl in PROPORTIONS:
        low, high = PROPORTIONS[kl]
        if _is_number(value) and low <= float(value) <= high:
            return None, f"{kl} in [{low:g},{high:g}] — dimensionless"
        return "E2", f"{kl}={value!r} is outside [{low:g},{high:g}] — scale undeclared"
    prose = _prose_unit(container)
    if prose is not None:
        return "A2", f"unit recoverable only from prose {prose!r}"
    return "E2", "no sibling unit field, no unit suffix, not a known proportion"


def _finding(law, key, detail, count=1):
    severity = "advisory" if law.startswith("A") else "error"
    return {"law": law, "severity": severity, "key": key, "detail": detail, "count": count}


def _scan(documents):
    """Shared analysis over a list of JSON documents (one per JSONL record)."""
    seeds = []
    counts = []
    metrics = []
    for doc in documents:
        for path, key, value, container in _leaves(doc):
            kl = key.lower()
            if not kl:
                continue
            parents = {p.lower() for p in path[:-1] if not p.startswith("[")}
            if kl in SEED_KEYS or kl == SEED_POLICY_KEY:
                seeds.append((kl, value))
            if kl in COUNT_KEYS:
                counts.append((kl, value, container))
            is_metric = kl in PROPORTIONS or kl in SCALAR_METRICS or any(
                kl.endswith(suffix) for suffix in UNIT_SUFFIXES
            )
            if is_metric and _is_number(value) and not (parents & SKIP_PARENTS):
                metrics.append((path, kl, value, container))

    findings = []
    if not metrics:
        return metrics, findings

    if not any(kl in SEED_KEYS for kl, _ in seeds):
        policy = [v for kl, v in seeds if kl == SEED_POLICY_KEY]
        if not (policy and isinstance(policy[0], str) and policy[0].strip()):
            findings.append(_finding("E1", "seed", "no seed-like key and no non-empty seed_policy"))
    for kl, value in seeds:
        if kl == SEED_POLICY_KEY:
            continue
        if not _valid_seed(value):
            findings.append(_finding("E4", kl, f"seed must be a non-negative integer, got {value!r}"))

    undetermined = {}
    advisory = {}
    for path, kl, value, container in metrics:
        law, detail = _unit_verdict(kl, value, container)
        if law == "E2":
            entry = undetermined.setdefault(kl, {"count": 0, "detail": detail, "path": ".".join(path)})
            entry["count"] += 1
        elif law == "A2":
            entry = advisory.setdefault(kl, {"count": 0, "detail": detail, "path": ".".join(path)})
            entry["count"] += 1
    for kl in sorted(undetermined):
        entry = undetermined[kl]
        findings.append(_finding("E2", kl, f"{entry['path']}: {entry['detail']}", entry["count"]))
    for kl in sorted(advisory):
        entry = advisory[kl]
        findings.append(_finding("A2", kl, f"{entry['path']}: {entry['detail']}", entry["count"]))

    if not counts:
        findings.append(_finding("E3", "sample_size", "no sample-count-like key anywhere in the fixture"))
    else:
        for kl, value, container in counts:
            if _valid_count(value):
                continue
            if value == 0 and isinstance(value, int) and not isinstance(value, bool) \
                    and _empty_bin_count(container):
                continue  # an empty histogram bin is data, not a malformed n
            findings.append(_finding("E4", kl, f"count must be a positive integer, got {value!r}"))
        uncovered = sorted({
            ".".join(path[:-1]) or "<root>"
            for path, _kl, _value, container in metrics
            if not (isinstance(container, dict) and any(k in container for k in COUNT_KEYS))
        })
        if uncovered:
            findings.append(
                _finding("A1", "sample_size",
                         f"{len(uncovered)} metric container(s) declare no count of their own: "
                         + ", ".join(uncovered[:4]),
                         len(uncovered))
            )

    findings.sort(key=lambda f: (f["law"], f["key"], f["detail"]))
    return metrics, findings


def lint_document(doc):
    """Lint one parsed JSON document. Returns a record dict."""
    metrics, findings = _scan([doc])
    return {
        "format": "json",
        "records": 1,
        "in_scope": bool(metrics),
        "metrics": len(metrics),
        "findings": findings,
    }


def lint_jsonl(text):
    """Lint JSONL text. The record count IS the declared sample size.

    An unparseable LINE is advisory A0, never E0: a linter's own example
    fixture deliberately carries a malformed row (``{oops``) to exercise its
    per-line error path, and both consumers in this repo
    (``canonical_host_lint.py``, ``format_changelog.py``) catch
    ``JSONDecodeError`` per line and report it. Only a whole-file
    unparseable ``*.json`` is E0.
    """
    documents = []
    malformed = []
    details = []
    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        try:
            documents.append(json.loads(stripped))
        except ValueError as exc:
            malformed.append(lineno)
            details.append(f"line {lineno}: {exc}")
    parse_findings = []
    if malformed:
        parse_findings.append(_finding(
            "A0", "jsonl_line",
            f"{len(malformed)} unparseable line(s), skipped: " + "; ".join(details[:4]),
            len(malformed)))
    if not documents:
        return {"format": "jsonl", "records": 0, "malformed_lines": malformed,
                "in_scope": False, "metrics": 0, "findings": parse_findings}
    metrics, findings = _scan(documents)
    # record count is the declared n; drop any absence law the per-row scan raised
    findings = [f for f in findings if f["law"] not in ("E3", "A1")]
    return {
        "format": "jsonl",
        "records": len(documents),
        "malformed_lines": malformed,
        "in_scope": bool(metrics),
        "metrics": len(metrics),
        "findings": parse_findings + findings,
    }


def lint_file(path):
    """Lint one fixture file, dispatching on its suffix."""
    path = Path(path)
    name = path.name
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputError(f"cannot read {name}: {exc}") from exc
    if path.suffix == ".jsonl":
        record = lint_jsonl(text)
    else:
        try:
            doc = json.loads(text)
        except ValueError as exc:
            record = {"format": "json", "records": 0, "in_scope": False, "metrics": 0,
                      "findings": [_finding("E0", name, f"unparseable JSON: {exc}")]}
        else:
            record = lint_document(doc)
    record = dict(record)
    record["file"] = name
    return record


def _fixture_paths(root, max_files):
    paths = []
    overflow = 0
    for path in sorted(root.rglob("*example*.json")) + sorted(root.rglob("*example*.jsonl")):
        if any(part in PRUNE_DIRS or part.startswith(".") for part in path.relative_to(root).parts[:-1]):
            continue
        if not path.is_file():
            continue
        if len(paths) >= max_files:
            overflow += 1
            continue
        paths.append(path)
    return paths, overflow


def lint_tree(root, max_files=DEFAULT_MAX_FILES):
    """Lint every ``*example*.json`` / ``*example*.jsonl`` under ``root``."""
    root = Path(root)
    paths, overflow = _fixture_paths(root, max_files)
    records = [lint_file(p) for p in paths]
    records.sort(key=lambda r: r["file"])
    errors = sum(1 for r in records for f in r["findings"] if f["severity"] == "error")
    advisories = sum(1 for r in records for f in r["findings"] if f["severity"] == "advisory")
    return {
        "schema": SCHEMA,
        "root": str(root),
        "counts": {
            "files": len(records),
            "in_scope": sum(1 for r in records if r["in_scope"]),
            "out_of_scope": sum(1 for r in records if not r["in_scope"]),
            "errors": errors,
            "advisories": advisories,
            "overflow": overflow,
        },
        "files": records,
    }


def _refuse_banned(root):
    resolved = Path(root).resolve()
    for banned in BANNED_ROOTS:
        if resolved == banned or banned in resolved.parents:
            return True
    return False


def _render(report):
    lines = [f"{report['schema']}  root={report['root']}",
             "  ".join(f"{k}={v}" for k, v in report["counts"].items())]
    for record in report["files"]:
        if not record["findings"]:
            continue
        lines.append(f"{record['file']}  ({record['format']}, {record['metrics']} metric leaves)")
        for finding in record["findings"]:
            lines.append(f"  {finding['law']} [{finding['severity']}] {finding['key']}: "
                         f"{finding['detail']} (x{finding['count']})")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent),
                        help="directory to scan for *example*.json / *example*.jsonl")
    parser.add_argument("--only", action="append", default=[],
                        help="lint only this fixture filename (repeatable)")
    parser.add_argument("--max-files", type=int, default=DEFAULT_MAX_FILES)
    parser.add_argument("--json", action="store_true", help="emit the JSON report")
    parser.add_argument("--strict-advisories", action="store_true",
                        help="advisories also fail the run (rc 1)")
    parser.add_argument("--quiet", action="store_true", help="suppress the text report")
    args = parser.parse_args(argv)

    if _refuse_banned(args.root):
        sys.stderr.write("refused: banned tree\n")
        return 3
    root = Path(args.root)
    if not root.is_dir():
        sys.stderr.write(f"not a directory: {root}\n")
        return 2
    try:
        if args.only:
            paths = []
            for name in args.only:
                candidate = root / name
                if not candidate.is_file():
                    raise InputError(f"--only file not found: {name}")
                paths.append(candidate)
            records = [lint_file(p) for p in paths]
            records.sort(key=lambda r: r["file"])
            report = {
                "schema": SCHEMA,
                "root": str(root),
                "counts": {
                    "files": len(records),
                    "in_scope": sum(1 for r in records if r["in_scope"]),
                    "out_of_scope": sum(1 for r in records if not r["in_scope"]),
                    "errors": sum(1 for r in records for f in r["findings"] if f["severity"] == "error"),
                    "advisories": sum(1 for r in records for f in r["findings"] if f["severity"] == "advisory"),
                    "overflow": 0,
                },
                "files": records,
            }
        else:
            report = lint_tree(root, args.max_files)
    except InputError as exc:
        sys.stderr.write(f"{exc}\n")
        return 2

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    elif not args.quiet:
        print(_render(report))

    if report["counts"]["errors"]:
        return 1
    if args.strict_advisories and report["counts"]["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
