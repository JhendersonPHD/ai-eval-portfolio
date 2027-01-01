#!/usr/bin/env python3
"""leaderboard_tie_check.py — audit a shipped eval leaderboard for determinism.

Schema: ``l3-portfolio/leaderboard-tie-check/v1``. Pure stdlib, offline,
read-only, no clock. Input: a JSON document (``.json``) or JSONL of documents
(``.jsonl``), scanned from ``--root`` or selected with ``--only``.

WHY THIS EXISTS
---------------
A leaderboard's ordering is part of the evaluation protocol, not a display
detail. When two entries carry exactly the same score, whatever breaks the tie
decides the published rank. Guo, Chen, Zhu & Li, "Tie Handling Is Part of the
Evaluation Protocol: An Order-Invariance Audit for Tie-Heavy Recommender
Scores" (FRAME'26, ACM RecSys 2026), <https://arxiv.org/abs/2609.26977>,
formalise the failure: a stable sort over input rows preserves input order
among equal scores, so the ranking silently encodes *row position*. They call
an evaluator **row-order invariant** when "every permutation of the input
candidates that preserves item identities, relevance labels, and scores
produces the same final ranking", and their reporting checklist item 5 is a
permutation test. This tool implements that test on a shipped fixture, and
flags adjacent ranks whose declared confidence intervals overlap — a strict
ordering the data does not support.

WHAT IS IN SCOPE
----------------
A document is in scope when it carries a non-empty array of entry objects
under one of ``entries`` / ``rows`` / ``leaderboard`` / ``ranking`` /
``standings`` / ``models`` / ``results`` / ``candidates`` / ``tools`` /
``items``, and every entry exposes an identity key and a numeric score key.
Anything else is out of scope and counted, never silently dropped.

LAWS (schema ``l3-portfolio/leaderboard-tie-check/v1``)
------------------------------------------------------
Errors (exit 1):

  E2 ``non_finite_score``     a score is missing, non-numeric, a bool, NaN or
                              infinite. A leaderboard cannot be ordered on it.
  E3 ``duplicate_identity``   two entries share an identity value, so no total
                              order over identities exists at all.
  E4 ``order_not_determined`` a group of entries compares equal under the
                              DECLARED sort chain and no declared key
                              separates them, so the emitted order encodes
                              input row position. PROVED by permutation: the
                              tool re-sorts seeded shuffles of the entries
                              with the declared chain and reports the first
                              seed whose ranking differs. With no declared
                              chain beyond the score, any exact score tie is
                              E4.
  E5 ``rank_inversion``       the emitted order contradicts the declared
                              direction: a worse-scored entry is placed above
                              a better-scored one.
  E6 ``rank_field_mismatch``  an entry's declared ``rank``/``place``/
                              ``position`` disagrees with its emitted position.
  E7 ``interval_malformed``   ``ci_low > ci_high``, a non-numeric bound, or a
                              point estimate outside its own interval.
  E8 ``mixed_direction``      entries disagree on ``higher_is_better``, so the
                              leaderboard has no single ordering direction.

Advisories (exit 0 unless ``--strict-advisories``):

  A1 ``ci_overlap``           adjacent ranks whose declared intervals overlap.
                              The order between them is not statistically
                              supported. Comparison is UNROUNDED.
  A2 ``ci_missing``           an entry declares no interval while a sibling in
                              the same leaderboard does — the overlap flag is
                              then unavailable for that pair, and that is
                              disclosed rather than assumed clear.

Reported, never a finding: ``tie_groups`` (entries sharing an identical score
under the declared chain), ``tie_fraction``, and ``distinguishable_prefix`` —
how many leading ranks are separated from rank k+1 by non-overlapping
intervals.

DETERMINISM IS CHECKED, NOT ASSUMED
-----------------------------------
The declared chain is read from ``tie_break`` / ``tiebreak`` / ``sort_by`` /
``order_by`` / ``ranking_rule`` as a list of ``"key"``, ``"key:asc"``,
``"key:desc"``, ``"+key"`` or ``"-key"``. The score key itself is always the
primary key, in the declared direction. The chain is then tested for totality
analytically AND empirically: ``--permutations`` seeded shuffles (default 64,
seed ``--seed``) are re-sorted with the declared chain. A stable sort over
shuffled rows is exactly the failure mode the paper describes, so a single
divergent seed proves the order is not reproducible from the data.

Exit codes: 0 clean (advisories pass unless ``--strict-advisories``), 1 any
error (or any advisory under ``--strict-advisories``), 2 input law (missing
root, unreadable file, unparseable JSON, bad flag), 3 refused: a path inside
a protected archive is rejected before it is read.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from functools import cmp_to_key
from pathlib import Path

SCHEMA = "l3-portfolio/leaderboard-tie-check/v1"
VERSION = "1.0.0"

BANNED_TREES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")

ENTRY_KEYS = ("entries", "rows", "leaderboard", "ranking", "standings",
              "models", "results", "candidates", "tools", "items")
NAME_KEYS = ("name", "model", "model_id", "id", "tool", "system", "entry",
             "candidate", "label", "key", "slug")
SCORE_KEYS = ("score", "value", "accuracy", "accuracy_pct", "metric",
              "point", "point_estimate", "estimate", "rating", "mean",
              "result", "elo", "pass_rate", "win_rate")
RANK_KEYS = ("rank", "place", "position", "rank_position")
CHAIN_KEYS = ("tie_break", "tiebreak", "tie_breaks", "sort_by", "order_by",
              "ranking_rule", "sort_keys")
# A long-format scorecard repeats one identity across criterion rows. It is not
# a leaderboard: there is no single rank per identity, so ordering laws do not
# apply and must not be reported.
CRITERION_KEYS = ("criterion", "criteria", "metric", "metric_key", "dimension",
                  "aspect", "rubric", "subscore", "sub_score", "task")
LOW_KEYS = ("ci_low", "lower", "lo", "ci_lower", "interval_low", "bound_low")
HIGH_KEYS = ("ci_high", "upper", "hi", "ci_upper", "interval_high", "bound_high")
DIRECTION_KEYS = ("higher_is_better", "higher_is_best", "ascending_is_worse")

PRUNE_DIRS = {"node_modules", "__pycache__", ".git", "venv", ".venv"}


class InputError(Exception):
    """Bad usage: missing root, unreadable file, unparseable JSON, bad flag."""


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) \
        and math.isfinite(float(value))


def _finding(law, key, detail, count=1):
    severity = "advisory" if law.startswith("A") else "error"
    return {"law": law, "severity": severity, "key": key, "detail": detail,
            "count": count}


def _pick(entry, candidates):
    for candidate in candidates:
        if candidate in entry:
            return candidate, entry[candidate]
    return None, None


def _interval(entry):
    """Return (low, high, low_key, high_key) or None when undeclared."""
    low_key, low = _pick(entry, LOW_KEYS)
    high_key, high = _pick(entry, HIGH_KEYS)
    if low_key is None or high_key is None:
        pair = entry.get("ci") or entry.get("interval") or entry.get("bounds")
        if isinstance(pair, list) and len(pair) == 2:
            return pair[0], pair[1], "ci[0]", "ci[1]"
        if isinstance(pair, dict):
            lo = pair.get("low", pair.get("lower"))
            hi = pair.get("high", pair.get("upper"))
            if lo is not None and hi is not None:
                return lo, hi, "ci.low", "ci.high"
        return None
    return low, high, low_key, high_key


def _parse_chain(raw, default_key):
    """Normalise a declared sort chain to [(key, descending_bool)]."""
    if raw is None:
        return [(default_key, True)]
    if isinstance(raw, str):
        raw = [part.strip() for part in raw.split(",") if part.strip()]
    if not isinstance(raw, list) or not raw:
        raise InputError(f"sort chain must be a non-empty list or string, got {raw!r}")
    chain = []
    for item in raw:
        if isinstance(item, dict):
            key = item.get("key") or item.get("field") or item.get("name")
            order = str(item.get("order") or item.get("direction")
                        or item.get("desc") or "desc").lower()
            if not key:
                raise InputError(f"sort chain entry needs a key: {item!r}")
            chain.append((str(key), order in ("desc", "descending", "true")))
            continue
        if not isinstance(item, str):
            raise InputError(f"sort chain entry must be a string or object: {item!r}")
        text = item.strip()
        descending = True
        if text.startswith("-"):
            descending, text = True, text[1:]
        elif text.startswith("+"):
            descending, text = False, text[1:]
        if ":" in text:
            text, _, order = text.partition(":")
            order = order.strip().lower()
            if order in ("asc", "ascending"):
                descending = False
            elif order in ("desc", "descending"):
                descending = True
            else:
                raise InputError(f"unknown sort direction {order!r} in {item!r}")
        if not text:
            raise InputError(f"empty key in sort chain entry {item!r}")
        chain.append((text, descending))
    return chain


def _comparator(chain):
    """Build a cmp function over entry dicts for the declared chain."""
    def compare(left, right):
        for key, descending in chain:
            a, b = left.get(key), right.get(key)
            a_missing, b_missing = key not in left, key not in right
            if a_missing and b_missing:
                continue
            if a_missing or b_missing:
                # a missing key cannot order anything: treat as equal and let
                # the next key decide, so the chain stays total-by-declaration
                continue
            if a == b:
                continue
            if isinstance(a, (int, float)) and isinstance(b, (int, float)) \
                    and not isinstance(a, bool) and not isinstance(b, bool):
                less = float(a) < float(b)
            else:
                less = str(a) < str(b)
            if less:
                return 1 if descending else -1
            return -1 if descending else 1
        return 0
    return compare


def _sorted_order(entries, chain):
    return [id(entry) for entry in sorted(entries, key=cmp_to_key(_comparator(chain)))]


def _detect(doc):
    """Return (entries, entries_key, name_key, score_key) or None if out of scope."""
    if not isinstance(doc, dict):
        return None
    for key in ENTRY_KEYS:
        value = doc.get(key)
        if not isinstance(value, list) or not value:
            continue
        if not all(isinstance(entry, dict) for entry in value):
            continue
        name_key = next((k for k in NAME_KEYS if all(k in e for e in value)), None)
        score_key = next((k for k in SCORE_KEYS if any(k in e for e in value)), None)
        if not name_key or not score_key:
            continue
        if any(criterion in entry for entry in value for criterion in CRITERION_KEYS):
            # long-format scorecard, not a leaderboard
            continue
        if _is_long_format(value, name_key, score_key):
            continue
        return value, key, name_key, score_key
    return None


# Keys that describe the row's own measurement rather than a per-row dimension.
_ROW_META_KEYS = frozenset(NAME_KEYS + SCORE_KEYS + RANK_KEYS + LOW_KEYS
                           + HIGH_KEYS + DIRECTION_KEYS
                           + ("ci", "interval", "bounds", "n", "samples",
                              "notes", "note", "source"))


def _is_long_format(entries, name_key, score_key):
    """True when a repeated identity is explained by a per-row dimension.

    A genuine leaderboard defect repeats an identity with nothing distinguishing
    the rows; a long-format scorecard repeats it once per criterion. Only the
    latter is out of scope — the former stays in scope so E3 can fire.
    """
    groups = {}
    for entry in entries:
        groups.setdefault(entry[name_key], []).append(entry)
    for rows in groups.values():
        if len(rows) < 2:
            continue
        dimension_keys = set()
        for row in rows:
            dimension_keys |= {k for k in row if k not in _ROW_META_KEYS}
        for key in dimension_keys:
            if len({json.dumps(row.get(key), sort_keys=True) for row in rows}) > 1:
                return True
    return False


def lint_document(doc, permutations=64, seed=20270104):
    """Audit one leaderboard document. Returns a record dict."""
    detected = _detect(doc)
    if detected is None:
        return {"format": "json", "in_scope": False, "entries": 0, "metrics": 0,
                "findings": []}
    entries, entries_key, name_key, score_key = detected
    findings = []

    directions = {bool(entry[DIRECTION_KEYS[0]]) for entry in entries
                  if DIRECTION_KEYS[0] in entry}
    if len(directions) > 1:
        findings.append(_finding(
            "E8", DIRECTION_KEYS[0],
            "entries disagree on higher_is_better, so the leaderboard has no "
            "single ordering direction", len(directions)))
    higher_is_better = True
    if len(directions) == 1:
        higher_is_better = directions.pop()

    raw_chain = None
    chain_key = None
    for candidate in CHAIN_KEYS:
        if candidate in doc:
            raw_chain, chain_key = doc[candidate], candidate
            break
    declared = []
    if raw_chain is not None:
        parsed = _parse_chain(raw_chain, score_key)
        for key, descending in parsed:
            if key == score_key:
                # an explicit direction on the score key defines the ordering
                higher_is_better = descending
                break
        declared = [(key, desc) for key, desc in parsed if key != score_key]
    chain = [(score_key, higher_is_better)] + declared

    names = [entry.get(name_key) for entry in entries]
    seen = {}
    for index, name in enumerate(names):
        seen.setdefault(name, []).append(index)
    for name, indexes in sorted(seen.items(), key=lambda kv: str(kv[0])):
        if len(indexes) > 1:
            findings.append(_finding(
                "E3", name_key,
                f"identity {name!r} appears {len(indexes)} times (rows "
                + ", ".join(str(i) for i in indexes) + ") — no total order over "
                "identities exists", len(indexes)))

    bad_scores = []
    for index, entry in enumerate(entries):
        value = entry.get(score_key)
        if not _is_number(value):
            bad_scores.append(f"row {index} ({names[index]!r}): {value!r}")
    if bad_scores:
        findings.append(_finding(
            "E2", score_key,
            f"{len(bad_scores)} non-finite or non-numeric score(s): "
            + "; ".join(bad_scores[:4]), len(bad_scores)))

    intervals = []
    for index, entry in enumerate(entries):
        got = _interval(entry)
        if got is None:
            intervals.append(None)
            continue
        low, high, low_key, high_key = got
        intervals.append((low, high))
        if not _is_number(low) or not _is_number(high):
            findings.append(_finding(
                "E7", low_key,
                f"row {index} ({names[index]!r}): interval bounds must be finite "
                f"numbers, got {low!r} / {high!r}"))
            continue
        if float(low) > float(high):
            findings.append(_finding(
                "E7", low_key,
                f"row {index} ({names[index]!r}): {low_key}={low!r} > "
                f"{high_key}={high!r}"))
            continue
        score = entry.get(score_key)
        if _is_number(score) and not (float(low) - 1e-12 <= float(score) <= float(high) + 1e-12):
            findings.append(_finding(
                "E7", score_key,
                f"row {index} ({names[index]!r}): {score_key}={score!r} lies "
                f"outside its own interval [{low!r}, {high!r}]"))

    compare = _comparator(chain)
    emitted = [id(entry) for entry in entries]
    resorted = _sorted_order(entries, chain)
    if emitted != resorted and not bad_scores:
        first = next(i for i, pair in enumerate(zip(emitted, resorted)) if pair[0] != pair[1])
        findings.append(_finding(
            "E5", score_key,
            f"emitted order contradicts the declared chain at row {first}: "
            f"{names[first]!r} ({entries[first].get(score_key)!r}) is placed "
            f"above a better-scored entry under {chain_key or 'the score key'}"))

    tie_groups = []
    for index, entry in enumerate(entries):
        group = [j for j, other in enumerate(entries) if compare(entry, other) == 0]
        if len(group) > 1 and index == min(group):
            tie_groups.append(group)
    if tie_groups and not bad_scores:
        divergent_seed = None
        divergent_order = None
        for trial in range(permutations):
            # Re-seed per trial so the reported seed reproduces the divergence
            # on its own, without replaying the preceding trials.
            rng = random.Random(seed + trial)
            shuffled = list(entries)
            rng.shuffle(shuffled)
            order = _sorted_order(shuffled, chain)
            if order != resorted:
                divergent_seed = seed + trial
                divergent_order = order
                break
        if divergent_order is not None:
            first_group = tie_groups[0]
            findings.append(_finding(
                "E4", chain_key or score_key,
                f"{len(tie_groups)} tie group(s) unresolved by the declared chain "
                f"(first: rows {first_group} = "
                + ", ".join(repr(names[i]) for i in first_group)
                + f"); re-sorting a shuffle with seed {divergent_seed} yields a "
                "different ranking, so the emitted order encodes input row "
                "position", len(tie_groups)))

    for index, entry in enumerate(entries):
        rank_key, rank = _pick(entry, RANK_KEYS)
        if rank_key is None:
            continue
        if isinstance(rank, bool) or not isinstance(rank, int):
            findings.append(_finding(
                "E6", rank_key,
                f"row {index} ({names[index]!r}): {rank_key}={rank!r} is not an "
                "integer"))
        elif rank != index + 1:
            findings.append(_finding(
                "E6", rank_key,
                f"row {index} ({names[index]!r}): declares {rank_key}={rank} but "
                f"is emitted at position {index + 1}"))

    declared = [i for i, got in enumerate(intervals) if got is not None]
    overlaps = []
    for index in range(len(entries) - 1):
        left, right = intervals[index], intervals[index + 1]
        if left is None or right is None:
            continue
        if not (_is_number(left[0]) and _is_number(left[1])
                and _is_number(right[0]) and _is_number(right[1])):
            continue
        if float(left[0]) <= float(right[1]) and float(right[0]) <= float(left[1]):
            overlaps.append((index, index + 1))
            findings.append(_finding(
                "A1", score_key,
                f"ranks {index + 1}-{index + 2} ({names[index]!r} "
                f"[{left[0]!r}, {left[1]!r}] vs {names[index + 1]!r} "
                f"[{right[0]!r}, {right[1]!r}]) overlap — the order between them "
                "is not statistically supported"))

    if declared and len(declared) != len(entries):
        missing = [names[i] for i, got in enumerate(intervals) if got is None]
        findings.append(_finding(
            "A2", score_key,
            f"{len(missing)} entr{'y' if len(missing) == 1 else 'ies'} declare no "
            "interval while a sibling does, so no overlap flag is possible for "
            "their pairs: " + ", ".join(repr(n) for n in missing[:4]),
            len(missing)))

    prefix = 0
    for index in range(len(entries)):
        if index == len(entries) - 1:
            prefix = index + 1
            break
        left, right = intervals[index], intervals[index + 1]
        if left is None or right is None:
            break
        if not (_is_number(left[0]) and _is_number(left[1])
                and _is_number(right[0]) and _is_number(right[1])):
            break
        if float(left[0]) > float(right[1]):
            prefix = index + 1
        else:
            break

    tie_entries = sum(len(group) for group in tie_groups)
    findings.sort(key=lambda f: (f["law"], f["key"], f["detail"]))
    return {
        "format": "json",
        "in_scope": True,
        "entries": len(entries),
        "metrics": len(entries),
        "entries_key": entries_key,
        "name_key": name_key,
        "score_key": score_key,
        "chain": [{"key": key, "order": "desc" if desc else "asc"}
                  for key, desc in chain],
        "higher_is_better": higher_is_better,
        "tie_groups": [[names[i] for i in group] for group in tie_groups],
        "tie_fraction": round(tie_entries / len(entries), 6) if entries else 0.0,
        "ci_overlap_pairs": [[a + 1, b + 1] for a, b in overlaps],
        "distinguishable_prefix": prefix,
        "permutations": permutations,
        "findings": findings,
    }


def lint_jsonl(text, permutations=64, seed=20270104):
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
    findings = []
    if malformed:
        findings.append(_finding(
            "A0", "jsonl_line",
            f"{len(malformed)} unparseable line(s), skipped: " + "; ".join(details[:4]),
            len(malformed)))
    records = [lint_document(doc, permutations, seed) for doc in documents]
    in_scope = [r for r in records if r["in_scope"]]
    return {
        "format": "jsonl",
        "records": len(documents),
        "malformed_lines": malformed,
        "in_scope": bool(in_scope),
        "entries": sum(r["entries"] for r in in_scope),
        "metrics": sum(r["metrics"] for r in in_scope),
        "findings": findings + [f for r in records for f in r["findings"]],
    }


def _refuse_banned(path):
    resolved = str(Path(path).resolve())
    for banned in BANNED_TREES:
        if resolved == banned or resolved.startswith(banned + "/"):
            raise InputError(f"refused: {banned} is a protected archive")
    return resolved


def lint_file(path, permutations=64, seed=20270104):
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputError(f"cannot read {path.name}: {exc}") from exc
    if path.suffix == ".jsonl":
        record = lint_jsonl(text, permutations, seed)
    else:
        try:
            doc = json.loads(text)
        except ValueError as exc:
            record = {"format": "json", "in_scope": False, "entries": 0,
                      "metrics": 0,
                      "findings": [_finding("E0", path.name, f"unparseable JSON: {exc}")]}
        else:
            record = lint_document(doc, permutations, seed)
    record = dict(record)
    record["file"] = path.name
    return record


def _fixture_paths(root, max_files):
    seen = set()
    overflow = 0
    for pattern in ("*example*.json", "*example*.jsonl", "*leaderboard*.json",
                    "*leaderboard*.jsonl", "*ranking*.json", "*ranking*.jsonl"):
        for path in sorted(root.rglob(pattern)):
            if any(part in PRUNE_DIRS or part.startswith(".")
                   for part in path.relative_to(root).parts[:-1]):
                continue
            if not path.is_file() or path in seen:
                continue
            seen.add(path)
            if len(seen) > max_files:
                overflow += 1
    paths = sorted(seen)[:max_files]
    return paths, overflow


def lint_tree(root, max_files=2000, permutations=64, seed=20270104):
    root = Path(_refuse_banned(root))
    if not root.is_dir():
        raise InputError(f"not a directory: {root}")
    paths, overflow = _fixture_paths(root, max_files)
    records = []
    for path in paths:
        try:
            records.append(lint_file(path, permutations, seed))
        except InputError as exc:
            records.append({"file": path.name, "format": "json", "in_scope": False,
                            "entries": 0, "metrics": 0,
                            "findings": [_finding("E0", path.name, str(exc))]})
    errors = sum(1 for r in records for f in r["findings"] if f["severity"] == "error")
    advisories = sum(1 for r in records for f in r["findings"] if f["severity"] == "advisory")
    return {
        "schema": SCHEMA,
        "version": VERSION,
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


def render_text(report):
    lines = [f"{SCHEMA}  root={report['root']}"]
    counts = report["counts"]
    lines.append("files={files}  in_scope={in_scope}  out_of_scope={out_of_scope}"
                 "  errors={errors}  advisories={advisories}  overflow={overflow}"
                 .format(**counts))
    for record in report["files"]:
        if not record["findings"] and not record["in_scope"]:
            continue
        head = f"{record['file']}  ({record['format']}, {record['entries']} entries)"
        lines.append(head)
        if record["in_scope"] and record.get("chain"):
            lines.append("  chain: " + " > ".join(
                f"{item['key']} {item['order']}" for item in record["chain"]))
            lines.append(f"  tie_fraction={record['tie_fraction']}  "
                         f"distinguishable_prefix={record['distinguishable_prefix']}  "
                         f"ci_overlap_pairs={record['ci_overlap_pairs']}")
        for finding in record["findings"]:
            lines.append(f"  {finding['law']} [{finding['severity']}] "
                         f"{finding['key']}: {finding['detail']}"
                         + (f" (x{finding['count']})" if finding["count"] > 1 else ""))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent),
                        help="directory to scan for leaderboard-shaped fixtures")
    parser.add_argument("--only", action="append", default=None,
                        help="lint only this file name (repeatable)")
    parser.add_argument("--json", action="store_true", help="machine report on stdout")
    parser.add_argument("--strict-advisories", action="store_true",
                        help="advisories become errors (exit 1)")
    parser.add_argument("--permutations", type=int, default=64,
                        help="seeded shuffles used to prove order invariance")
    parser.add_argument("--seed", type=int, default=20270104,
                        help="seed for the permutation test")
    parser.add_argument("--max-files", type=int, default=2000)
    parser.add_argument("--quiet", action="store_true", help="suppress stdout")
    parser.add_argument("--version", action="store_true")
    args = parser.parse_args(argv)

    if args.version:
        print(json.dumps({"schema": SCHEMA, "version": VERSION}, sort_keys=True))
        return 0
    if args.permutations < 1:
        print("ERROR: --permutations must be >= 1", file=sys.stderr)
        return 2
    if args.max_files < 1:
        print("ERROR: --max-files must be >= 1", file=sys.stderr)
        return 2

    try:
        _refuse_banned(args.root)
        if args.only:
            root = Path(args.root)
            if not root.is_dir():
                raise InputError(f"not a directory: {root}")
            records = []
            for name in args.only:
                target = root / name
                if not target.is_file():
                    raise InputError(f"no such fixture: {name}")
                records.append(lint_file(target, args.permutations, args.seed))
            report = {
                "schema": SCHEMA, "version": VERSION, "root": str(root),
                "counts": {
                    "files": len(records),
                    "in_scope": sum(1 for r in records if r["in_scope"]),
                    "out_of_scope": sum(1 for r in records if not r["in_scope"]),
                    "errors": sum(1 for r in records for f in r["findings"]
                                  if f["severity"] == "error"),
                    "advisories": sum(1 for r in records for f in r["findings"]
                                      if f["severity"] == "advisory"),
                    "overflow": 0,
                },
                "files": records,
            }
        else:
            report = lint_tree(args.root, args.max_files, args.permutations, args.seed)
    except InputError as exc:
        message = str(exc)
        print(f"ERROR: {message}", file=sys.stderr)
        return 3 if message.startswith("refused:") else 2

    counts = report["counts"]
    if args.json:
        if not args.quiet:
            print(json.dumps(report, indent=2, sort_keys=True))
    elif not args.quiet:
        print(render_text(report))

    if counts["errors"]:
        return 1
    if args.strict_advisories and counts["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
