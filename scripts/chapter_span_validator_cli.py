#!/usr/bin/env python3
"""chapter_span_validator_cli.py — chapter manifest SPAN/total validator.

Schema: ``l3-portfolio/chapter-span-validator/v1``

Read-only, pure stdlib, offline, deterministic (no clock, no mtime, no RNG,
no network; sources sorted by path; JSON via ``json.dumps(sort_keys=True)``
so two runs over one tree are byte-identical).

WHAT IT ANSWERS
  For every authored chapter-manifest JSON under the scan roots: do the
  chapter timestamps run MONOTONIC (equal starts are a zero-length chapter,
  not a tie), does every chapter carry a NON-ZERO POSITIVE SPAN, and does
  the chapter list MATCH the video's declared total duration (tail gap or
  past-the-end overrun)? Plus the YouTube chapter-display floor rules that
  sit on the same rows: first chapter opens at 0, at least three chapters,
  each chapter at least --min-span-s long.

WHY THIS AXIS — incumbency census (sources read 2026-12-29; every incumbent
below stays in force and owns its shape; this CLI owns the GENERAL shape
none of them can fully read):
  * ``scripts/check_chapter_cue_sheet.py`` (W183) owns G1/O1/N1/D1/M1/X1
    over a NUMERIC ``{clip_duration_s, chapters:[{start_s,end_s}]}`` sheet.
    It fail-closes X1 on any string timestamp ("start_s/end_s missing or
    not a finite number"), cannot read a ``duration_s``-keyed sheet, and
    its M1 fires only on ``start < prev_start`` — an EQUAL start (two
    chapters opening at 40.0, a zero-length chapter whenever end_s is
    absent or equal) passes M1 clean. S1/S2 below catch exactly that.
  * ``scripts/chapter_manifest_sweep_cli.py`` (W513) owns T1 tail-uncovered
    / B1 class-budget / I1 duplicate-id — declared ``clip_duration_s``
    numeric sheets only; a ``duration_s`` sheet is not even ``is_manifest``
    there, and no string timestamp is ever parsed.
  * ``scripts/chapter_budget_contiguity_cli.py`` (W514) owns the MEASURED
    sum vs class cap and delegates pairwise algebra to W183 verbatim —
    numeric-only, same M1 equal-start blind spot inherited.
  * ``scripts/port_intro_chapter_timeline_cli.py`` (W458) reconciles
    declared per-chapter ``duration_s`` sums (S1/S2 there) — one INTRO
    timeline path, and a sheet without per-chapter duration keys
    fail-closes X1, so the plain start+end corpus is unreadable there.
  * ``tools/check_chapter_timestamp_laws.py`` owns the START-ONLY marker
    list: it parses m:ss strings (grammar reused in spirit here) but never
    reads ``end_s`` — a span law is undecidable on markers alone, so its
    non-monotonicity law cannot distinguish a tie from a zero span, and
    total match is bound-only (B1), not coverage.
  * ``scripts/video_chapter_ld_parity_cli.py`` (W522) joins JSON-LD nodes
    to manifests — the JOIN axis; this CLI never opens HTML and never
    re-judges the join.

  The GENERAL sheet — string timestamps (``"0:10"``, ``"1:05.250"``), a
  duration declared under either key, open spans with no ``end_s`` at all —
  is what this validator reads. On the narrow numeric+clip_duration_s shape
  S3 deliberately restates the total-match law whose two halves W183 D1
  (overrun) and W513 T1 (tail) own separately; this tool is the single
  both-directions total-match owner across the full input grammar.

LAWS — findings (rc 1):
  S1 non_monotonic_or_equal_start  a chapter starting at or before the
      previous chapter's start (drift in seconds; 0.0 for an equal start).
  S2 zero_or_negative_span         a chapter whose end is at or before its
      start (signed deficit).
  S3 total_duration_mismatch       a declared total the chapter list does
      not match: any end more than --tol-s past it, or the last end more
      than --tol-s short of it (carries the overrun/dead-air seconds).
  S4 first_chapter_not_at_zero     the first chapter opens after --tol-s.
      (YouTube rule: the first timestamp is 00:00; a head gap also leaves
      the video's opening unchaptered for every consumer of this sheet.)
  S5 chapter_below_min_span        a chapter span under --min-span-s
      (default 10.0, the YouTube floor). Emitted as advisory A5 unless
      --strict-advisories promotes each A5 to hard S5; the always-hard
      list is S0-S4.
  S0 malformed_manifest            fail-closed per entry/file: unparsable
      JSON is only read for shape; a ``chapters`` key that is not a list,
      an entry that is not an object, or a timestamp that is not a finite
      non-negative number nor a parseable clock string (a full-width colon
      ``1：05`` is the CJK copy-paste trap and is NOT a timestamp).

ADVISORIES (rc-neutral unless --strict-advisories):
  A1 too_few_chapters              fewer than --min-chapters (3): YouTube
      needs at least three timestamps or chapters do not render.
  A2 chapter_title_missing         a chapter with no non-empty ``title``
      (alias ``name``) — nothing to label the cue with.
  A3 duration_key_absent           neither ``clip_duration_s`` nor
      ``duration_s`` declares a total: S3 skipped for this manifest.
  A4 open_spans_only               no chapter carries an end key: span and
      total-coverage laws (S2/S3/S5) are undecidable; the start-only
      incumbent owns that axis and this CLI says so instead of guessing.
  A5 below_min_span                a chapter under --min-span-s; promoted
      to S5 (hard) with --strict-advisories.

EXIT CODES: 0 clean (no findings; advisories allowed unless strict) ·
1 findings (or advisories with --strict-advisories) · 2 usage/fail-closed
(no roots and no manifests, a missing path, a protected tree, a scanned
root that is not a directory, zero manifests found, output inside a
scanned root, negative --min-span-s, --tol-s < 0, --min-chapters < 1).

GROUNDING: YouTube Video Chapters help —
https://support.google.com/youtube/answer/9884579 (live-fetched 2026-12-29):
first timestamp 00:00, at least three timestamps in ascending order, each
chapter at least 10 seconds long. schema.org/Google VideoObject hasPart
carries the same clip list into search; no minimum span is imposed there,
which is why S5/A5 stays advisory by default.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/chapter-span-validator/v1"
TOOL = "chapter_span_validator_cli.py"

DEFAULT_TOL_S = 0.05
DEFAULT_MIN_SPAN_S = 10.0
DEFAULT_MIN_CHAPTERS = 3

END_TOL = 1e-9
_CLOCK_RE = re.compile(
    r"^(?:(?P<h>\d{1,2}):)?(?P<m>\d{1,2}):(?P<s>\d{1,2}(?:\.\d{1,3})?)$"
)
_PLAIN_NUM_RE = re.compile(r"^\d+(?:\.\d{1,6})?$")
_PROTECTED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")

HARD_LAWS = ("S0", "S1", "S2", "S3", "S4")
SOFT_LAWS = ("A1", "A2", "A3", "A4", "A5")
LAW_TEXT = {
    "S0": "malformed_manifest",
    "S1": "non_monotonic_or_equal_start",
    "S2": "zero_or_negative_span",
    "S3": "total_duration_mismatch",
    "S4": "first_chapter_not_at_zero",
    "A1": "too_few_chapters",
    "A2": "chapter_title_missing",
    "A3": "duration_key_absent",
    "A4": "open_spans_only",
    "A5": "chapter_below_min_span",
}


def _round(value: float) -> float:
    return round(value, 6)


def parse_timestamp(value: Any) -> Tuple[Optional[float], Optional[str]]:
    """Return (seconds, error). Numbers and m:ss / h:mm:ss(.frac) strings."""
    if isinstance(value, bool):
        return None, "boolean is not a timestamp"
    if isinstance(value, (int, float)):
        if not math.isfinite(float(value)):
            return None, "timestamp is not finite"
        if float(value) < 0.0:
            return None, "timestamp is negative"
        return float(value), None
    if isinstance(value, str):
        text = value.strip()
        if _PLAIN_NUM_RE.match(text):
            return float(text), None
        match = _CLOCK_RE.match(text)
        if match is None:
            return None, "unparsable timestamp string %r" % value
        hours = int(match.group("h") or 0)
        minutes = int(match.group("m"))
        seconds = float(match.group("s"))
        return hours * 3600.0 + minutes * 60.0 + seconds, None
    return None, "timestamp is neither a number nor a string"


def resolve_duration(doc: Dict[str, Any]) -> Tuple[Optional[float], Optional[str]]:
    """Declared total under either incumbent key, clip_duration_s first."""
    for key in ("clip_duration_s", "duration_s"):
        raw = doc.get(key)
        if raw is None:
            continue
        value, error = parse_timestamp(raw)
        if error is not None or value is None:
            return None, None
        if value <= 0.0:
            return None, None
        return value, key
    return None, None


def discover(roots: List[Path]) -> List[Path]:
    seen: Dict[str, Path] = {}
    for root in roots:
        for path in root.rglob("*.json"):
            if path.is_file():
                seen[str(path)] = path
    return [seen[key] for key in sorted(seen)]


def validate_manifest(
    doc: Dict[str, Any],
    tol_s: float,
    min_span_s: float,
    min_chapters: int,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    """One manifest -> (findings, advisories, stats). Pure, deterministic."""
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []

    chapters = doc.get("chapters")
    if not isinstance(chapters, list):
        findings.append(
            {
                "law": "S0",
                "index": -1,
                "detail": "chapters is %s, not a list" % type(chapters).__name__,
            }
        )
        return findings, advisories, {"chapter_count": 0}

    duration, duration_key = resolve_duration(doc)
    rows: List[Dict[str, Any]] = []
    for index, raw in enumerate(chapters):
        if not isinstance(raw, dict):
            findings.append(
                {
                    "law": "S0",
                    "index": index,
                    "detail": "chapter is %s, not an object" % type(raw).__name__,
                }
            )
            continue
        start, start_err = parse_timestamp(raw.get("start_s", raw.get("start")))
        if start is None:
            findings.append(
                {"law": "S0", "index": index, "detail": start_err or "start missing"}
            )
            continue
        end: Optional[float] = None
        raw_end = raw.get("end_s", raw.get("end"))
        if raw_end is not None:
            end, end_err = parse_timestamp(raw_end)
            if end is None:
                findings.append(
                    {"law": "S0", "index": index, "detail": end_err or "end invalid"}
                )
                continue
        title_raw = raw.get("title", raw.get("name"))
        title = title_raw.strip() if isinstance(title_raw, str) else ""
        rows.append({"index": index, "start": start, "end": end, "title": title})

    stats: Dict[str, Any] = {
        "chapter_count": len(chapters),
        "parsed_count": len(rows),
        "duration_declared": duration,
        "duration_key": duration_key,
    }

    if duration is None:
        advisories.append(
            {
                "law": "A3",
                "index": -1,
                "detail": "no positive clip_duration_s/duration_s total; S3 skipped",
            }
        )

    if not rows:
        stats["coverage_end_s"] = None
        return findings, advisories, stats

    if all(row["end"] is None for row in rows):
        advisories.append(
            {
                "law": "A4",
                "index": -1,
                "detail": "no chapter carries an end key; S2/S3/S5 undecidable "
                "(start-only axis belongs to the marker incumbent)",
            }
        )

    if len(rows) < min_chapters:
        advisories.append(
            {
                "law": "A1",
                "index": -1,
                "chapters": len(rows),
                "detail": "fewer than %d chapters: consumers will not render "
                "a chapter bar" % min_chapters,
            }
        )

    first = rows[0]
    if first["start"] > tol_s + END_TOL:
        findings.append(
            {
                "law": "S4",
                "index": first["index"],
                "seconds": _round(first["start"]),
                "detail": "first chapter opens at %.3fs, not 0" % first["start"],
            }
        )

    prev: Optional[Dict[str, Any]] = None
    for row in rows:
        if not row["title"]:
            advisories.append(
                {
                    "law": "A2",
                    "index": row["index"],
                    "detail": "chapter has no non-empty title/name",
                }
            )
        if prev is not None:
            if row["start"] <= prev["start"] + END_TOL:
                findings.append(
                    {
                        "law": "S1",
                        "index": row["index"],
                        "seconds": _round(row["start"] - prev["start"]),
                        "detail": "start %.3fs is at or before previous start "
                        "%.3fs (equal starts are a zero-length chapter)"
                        % (row["start"], prev["start"]),
                    }
                )
        if row["end"] is not None:
            span = row["end"] - row["start"]
            if span <= END_TOL:
                findings.append(
                    {
                        "law": "S2",
                        "index": row["index"],
                        "seconds": _round(span),
                        "detail": "span %.3fs is zero or negative (start %.3fs, "
                        "end %.3fs)" % (span, row["start"], row["end"]),
                    }
                )
            elif span < min_span_s - tol_s:
                advisories.append(
                    {
                        "law": "A5",
                        "index": row["index"],
                        "seconds": _round(span),
                        "detail": "chapter spans %.3fs, under the %.1fs floor "
                        "(S5-class: hard with --strict-advisories)"
                        % (span, min_span_s),
                    }
                )
        prev = row

    closed_ends = [row["end"] for row in rows if row["end"] is not None]
    last_end = max(closed_ends) if closed_ends else None
    stats["coverage_end_s"] = _round(last_end) if last_end is not None else None
    stats["open_rows"] = len(rows) - len(closed_ends)

    if duration is not None and closed_ends:
        for row in rows:
            if row["end"] is not None and row["end"] > duration + tol_s + END_TOL:
                findings.append(
                    {
                        "law": "S3",
                        "index": row["index"],
                        "seconds": _round(row["end"] - duration),
                        "detail": "end %.3fs runs %.3fs past declared total %.3fs"
                        % (row["end"], row["end"] - duration, duration),
                    }
                )
        if len(closed_ends) == len(rows) and last_end < duration - tol_s - END_TOL:
            findings.append(
                {
                    "law": "S3",
                    "index": rows[-1]["index"],
                    "seconds": _round(duration - last_end),
                    "detail": "coverage ends at %.3fs, %.3fs of the declared "
                    "%.3fs total left uncovered"
                    % (last_end, duration - last_end, duration),
                }
            )

    return findings, advisories, stats


def load_candidate(path: Path) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return None, "unreadable: %s" % exc
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, "invalid JSON: %s" % exc
    if not isinstance(doc, dict):
        return None, "top level is %s" % type(doc).__name__
    return doc, None


def rel_of(path: Path, roots: List[Path]) -> str:
    for root in sorted(roots, key=str):
        try:
            return str(path.relative_to(root))
        except ValueError:
            continue
    return str(path)


def build_report(
    manifests: List[Tuple[str, Dict[str, Any]]],
    roots: List[Path],
    explicit: List[Path],
    tol_s: float,
    min_span_s: float,
    min_chapters: int,
    strict: bool,
    scanned: int,
) -> Tuple[Dict[str, Any]]:
    hard_counts: Dict[str, int] = {}
    soft_counts: Dict[str, int] = {}
    entries: List[Dict[str, Any]] = []

    for rel, doc in manifests:
        findings, advisories, stats = validate_manifest(doc, tol_s, min_span_s, min_chapters)
        promoted = 0
        if strict:
            kept = []
            for adv in advisories:
                if adv["law"] == "A5":
                    hard = dict(adv)
                    hard["law"] = "S5"
                    findings.append(hard)
                    promoted += 1
                else:
                    kept.append(adv)
            advisories = kept
        entry = {
            "path": rel,
            "stats": stats,
            "findings": sorted(findings, key=lambda f: (f["law"], f["index"])),
            "advisories": sorted(advisories, key=lambda a: (a["law"], a["index"])),
        }
        if promoted:
            entry["promoted_a5_to_s5"] = promoted
        entries.append(entry)
        for item in findings:
            hard_counts[item["law"]] = hard_counts.get(item["law"], 0) + 1
        for item in advisories:
            soft_counts[item["law"]] = soft_counts.get(item["law"], 0) + 1

    entries.sort(key=lambda e: e["path"])

    report = {
        "schema": SCHEMA,
        "tool": TOOL,
        "inputs": {
            "roots": [str(root) for root in sorted(roots, key=str)],
            "manifests": [str(path) for path in sorted(explicit, key=str)],
            "tol_s": tol_s,
            "min_span_s": min_span_s,
            "min_chapters": min_chapters,
            "strict_advisories": strict,
        },
        "census": {
            "manifests": len(entries),
            "scanned_json": scanned,
        },
        "summary": {
            "findings_by_law": dict(sorted(hard_counts.items())),
            "advisories_by_law": dict(sorted(soft_counts.items())),
            "findings_total": sum(hard_counts.values()),
            "advisories_total": sum(soft_counts.values()),
        },
        "manifests": entries,
    }
    return (report,)


def render_md(report: Dict[str, Any]) -> str:
    lines: List[str] = []
    census = report["census"]
    summary = report["summary"]
    inputs = report["inputs"]
    lines.append("# Chapter span validation — %s" % SCHEMA)
    lines.append("")
    lines.append(
        "Manifests: %d · findings: %d · advisories: %d · tol_s %.3f · "
        "min_span_s %.1f · min_chapters %d · strict %s"
        % (
            census["manifests"],
            summary["findings_total"],
            summary["advisories_total"],
            inputs["tol_s"],
            inputs["min_span_s"],
            inputs["min_chapters"],
            inputs["strict_advisories"],
        )
    )
    lines.append("")
    lines.append("| law | name | count |")
    lines.append("|---|---|---|")
    laws = sorted(set(summary["findings_by_law"]) | set(summary["advisories_by_law"]))
    for law in laws:
        count = summary["findings_by_law"].get(law, 0) + summary[
            "advisories_by_law"
        ].get(law, 0)
        lines.append("| %s | %s | %d |" % (law, LAW_TEXT.get(law, "?"), count))
    lines.append("")
    for entry in report["manifests"]:
        if not entry["findings"] and not entry["advisories"]:
            continue
        stats = entry["stats"]
        lines.append("## %s" % entry["path"])
        lines.append(
            "- chapters %s · parsed %s · declared total %s (%s) · coverage end %s"
            % (
                stats.get("chapter_count"),
                stats.get("parsed_count"),
                stats.get("duration_declared"),
                stats.get("duration_key") or "absent",
                stats.get("coverage_end_s"),
            )
        )
        for item in entry["findings"]:
            lines.append("- **%s** [%s] %s" % (item["law"], item["index"], item["detail"]))
        for item in entry["advisories"]:
            lines.append("- _%s_ [%s] %s" % (item["law"], item["index"], item["detail"]))
        lines.append("")
    if summary["findings_total"] == 0:
        lines.append("No hard span/monotonicity/total-match findings.")
        lines.append("")
    return "\n".join(lines) + "\n"


def guard_output(out: Path, roots: List[Path]) -> Optional[str]:
    resolved = out.resolve()
    for root in roots:
        try:
            resolved.relative_to(root.resolve())
            return "output path %s is inside scanned root %s" % (out, root)
        except ValueError:
            continue
    return None


def guarded_root(path: Path) -> Optional[str]:
    resolved = str(path.resolve())
    for prefix in _PROTECTED_PREFIXES:
        if resolved == prefix or resolved.startswith(prefix + "/"):
            return "protected tree: %s" % resolved
    return None


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="chapter_span_validator_cli.py",
        description="Validate chapter-manifest spans, monotonicity and total "
        "duration match (offline, stdlib, deterministic).",
    )
    parser.add_argument("--root", action="append", default=[], metavar="DIR")
    parser.add_argument("--manifest", action="append", default=[], metavar="JSON")
    parser.add_argument("--tol-s", type=float, default=DEFAULT_TOL_S)
    parser.add_argument("--min-span-s", type=float, default=DEFAULT_MIN_SPAN_S)
    parser.add_argument("--min-chapters", type=int, default=DEFAULT_MIN_CHAPTERS)
    parser.add_argument("--strict-advisories", action="store_true")
    parser.add_argument("--md-out", metavar="PATH")
    parser.add_argument("--json-out", metavar="PATH")
    args = parser.parse_args(argv)

    if not args.root and not args.manifest:
        print("usage error: at least one --root or --manifest is required", file=sys.stderr)
        return 2
    if args.tol_s < 0:
        print("usage error: --tol-s must be >= 0", file=sys.stderr)
        return 2
    if args.min_span_s < 0:
        print("usage error: --min-span-s must be >= 0", file=sys.stderr)
        return 2
    if args.min_chapters < 1:
        print("usage error: --min-chapters must be >= 1", file=sys.stderr)
        return 2

    roots: List[Path] = []
    for raw in args.root:
        path = Path(raw)
        error = guarded_root(path)
        if error:
            print("usage error: %s" % error, file=sys.stderr)
            return 2
        if not path.is_dir():
            print("usage error: --root is not a directory: %s" % raw, file=sys.stderr)
            return 2
        roots.append(path)

    explicit: List[Path] = []
    for raw in args.manifest:
        path = Path(raw)
        error = guarded_root(path)
        if error:
            print("usage error: %s" % error, file=sys.stderr)
            return 2
        if not path.is_file():
            print("usage error: --manifest is not a file: %s" % raw, file=sys.stderr)
            return 2
        explicit.append(path)

    out_errors: List[str] = []
    for flag, raw in (("--md-out", args.md_out), ("--json-out", args.json_out)):
        if raw:
            problem = guard_output(Path(raw), roots)
            if problem:
                out_errors.append("%s: %s" % (flag, problem))
    if out_errors:
        for problem in out_errors:
            print("usage error: %s" % problem, file=sys.stderr)
        return 2

    uniq: Dict[str, Path] = {}
    for path in explicit:
        uniq[str(path.resolve())] = path
    for path in discover(roots):
        uniq.setdefault(str(path.resolve()), path)
    candidates = [uniq[key] for key in sorted(uniq)]

    manifests: List[Tuple[str, Dict[str, Any]]] = []
    fail_closed: List[str] = []
    for path in candidates:
        doc, error = load_candidate(path)
        if error is not None:
            if path in explicit:
                fail_closed.append("%s: %s" % (rel_of(path, roots), error))
            continue
        if "chapters" in doc:
            manifests.append((rel_of(path, roots), doc))

    if fail_closed:
        for problem in fail_closed:
            print("fail-closed: %s" % problem, file=sys.stderr)
        return 2
    if not manifests:
        print("usage error: zero chapter manifests found in the given roots", file=sys.stderr)
        return 2

    (report,) = build_report(
        manifests, roots, explicit, args.tol_s, args.min_span_s,
        args.min_chapters, args.strict_advisories, len(candidates),
    )

    rc = 1 if report["summary"]["findings_total"] > 0 else 0
    report["exit_code"] = rc

    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    if args.md_out:
        Path(args.md_out).write_text(render_md(report), encoding="utf-8")

    summary = report["summary"]
    print(
        "%s: %d manifests · %d findings %s · %d advisories %s · rc %d"
        % (
            TOOL,
            report["census"]["manifests"],
            summary["findings_total"],
            json.dumps(summary["findings_by_law"], sort_keys=True),
            summary["advisories_total"],
            json.dumps(summary["advisories_by_law"], sort_keys=True),
            rc,
        )
    )
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
