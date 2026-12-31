#!/usr/bin/env python3
"""port_intro_chapter_timeline_cli.py — intro-chapter TIMELINE contract gate (W458).

Read-only, stdlib, offline, deterministic. Validates local showcase chapter
timeline JSON (the authored beat plan a renderer consumes before any frame is
drawn) for three properties the PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md
Directive A makes load-bearing:

  * timecodes strictly increasing,
  * the presenter intro boundary at ~6.5s,
  * chapter durations summing to the declared clip duration.

Schema: l3-portfolio/intro-chapter-timeline/v1

Input shape (per file):
  {"duration_s": 96.708333,
   "chapters": [{"id": "intro", "start_s": 0.0, "end_s": 6.5,
                 "duration_s": 6.5}, ...]}

WHY THIS AXIS — measured against the incumbents in this repo:
  scripts/check_chapter_cue_sheet.py (W183) owns gap / overlap / nonpositive
    duration / end-bound laws over start_s+end_s. It checks ``start < prev_start``
    only, so a DUPLICATE timestamp (a zero-length beat) passes, and it never
    reads a declared per-chapter ``duration_s`` nor reconciles any sum.
  tools/check_chapter_timestamp_laws.py owns a START-ONLY marker list
    (strict monotonicity, min gap, last-marker bound) — no ends, no sums, no
    intro boundary.
  scripts/check_chapter_cue_audit.py / check_vtt_chapters.py own VTT text.
  scripts/rebuild_intro_showcase_video.py hard-codes INTRO_S=6.5 and the frame
    budget; nothing validates an authored timeline JSON against that contract.

This CLI therefore owns: strict monotonic START timecodes (duplicates fail),
the intro boundary (first chapter opens at 0.0 and ends at ``--intro-s``
within ``--intro-tol-s``), declared-vs-measured per-chapter duration, and the
duration-sum reconciliation against ``duration_s``. Gap/overlap/nonpositive
laws stay with W183 — this gate does not re-judge them.

Laws (errors):
  X1 malformed_timeline      fail-closed: unparsable JSON, non-object top
                             level, missing/non-finite/non-positive
                             ``duration_s``, missing/empty ``chapters``, an
                             entry that is not an object, or a start_s/end_s
                             that is not a finite number. A timeline that
                             cannot be read is a finding, never a silent pass.
  M1 non_monotonic_start     a chapter whose start_s is not STRICTLY greater
                             than its predecessor's (equal = zero-length beat).
  I1 intro_boundary_mismatch the first chapter must start at 0.0 and end at
                             ``--intro-s`` (default 6.5) within
                             ``--intro-tol-s`` (default 0.25); or ``intro_s``
                             falls outside (0, duration_s).
  S1 declared_duration_lies  a chapter's ``duration_s`` disagrees with
                             end_s - start_s beyond ``--tol-s``.
  S2 duration_sum_mismatch   the sum of measured chapter durations disagrees
                             with ``duration_s`` beyond ``--tol-s``.
  S3 chapter_end_out_of_bounds  a chapter end_s exceeds ``duration_s``
                             (+``--tol-s``).

Advisories (rc-neutral unless --strict):
  A1 intro_id_missing        the first chapter's ``id`` is not ``intro``.
  A2 intro_not_declared      no top-level ``intro_s`` key, so the boundary is
                             asserted only by the CLI default.

rc 0 clean / 1 findings / 2 input law. No clock, no network, no writes.
Findings sort by (file, law, index).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys

SCHEMA = "l3-portfolio/intro-chapter-timeline/v1"
DEFAULT_INTRO_S = 6.5
DEFAULT_INTRO_TOL_S = 0.25
DEFAULT_TOL_S = 0.001


def _num(value):
    """Finite float or None. bool is not a number here."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _finding(level, law, index, detail, **extra):
    row = {"level": level, "law": law, "index": index, "detail": detail}
    row.update(extra)
    return row


def validate_timeline(doc, intro_s=DEFAULT_INTRO_S,
                      intro_tol_s=DEFAULT_INTRO_TOL_S,
                      tol_s=DEFAULT_TOL_S):
    """Return (findings, stats) for one parsed timeline document."""
    findings = []
    if not isinstance(doc, dict):
        return [_finding("error", "X1", -1, "top level is not an object")], {}

    duration = _num(doc.get("duration_s"))
    chapters = doc.get("chapters")
    # One structural defect makes every downstream law unjudgeable: report that
    # single cause rather than a cascade of derived findings.
    if duration is None or duration <= 0:
        return [_finding("error", "X1", -1,
                         "duration_s missing, non-finite or non-positive")], {
            "chapters": 0, "duration_s": duration, "measured_sum_s": 0.0}
    if not isinstance(chapters, list) or not chapters:
        return [_finding("error", "X1", -1, "chapters missing or empty")], {
            "chapters": 0, "duration_s": duration, "measured_sum_s": 0.0}

    rows = []
    for index, raw in enumerate(chapters):
        if not isinstance(raw, dict):
            findings.append(_finding("error", "X1", index, "chapter is not an object"))
            continue
        start = _num(raw.get("start_s"))
        end = _num(raw.get("end_s"))
        if start is None or end is None:
            findings.append(_finding("error", "X1", index,
                                     "start_s/end_s missing or not a finite number"))
            continue
        declared = _num(raw.get("duration_s"))
        rows.append((index, raw, start, end, declared))

    if len(rows) != len(chapters):
        return findings, {"chapters": len(rows), "duration_s": duration,
                          "measured_sum_s": 0.0}

    measured_sum = 0.0
    prev_start = None
    for index, raw, start, end, declared in rows:
        if prev_start is not None and start <= prev_start:
            findings.append(_finding(
                "error", "M1", index,
                "start %.6f does not follow previous start %.6f strictly"
                % (start, prev_start),
                drift_s=round(start - prev_start, 6)))
        prev_start = start

        measured = end - start
        measured_sum += measured
        if declared is not None and abs(declared - measured) > tol_s:
            findings.append(_finding(
                "error", "S1", index,
                "declared duration_s %.6f != end-start %.6f" % (declared, measured),
                delta_s=round(declared - measured, 6)))
        if end > duration + tol_s:
            findings.append(_finding(
                "error", "S3", index,
                "end %.6f exceeds duration_s %.6f" % (end, duration),
                overrun_s=round(end - duration, 6)))

    first_index, first_raw, first_start, first_end, _ = rows[0]
    if abs(first_start) > tol_s or abs(first_end - intro_s) > intro_tol_s:
        findings.append(_finding(
            "error", "I1", first_index,
            "intro chapter spans %.6f-%.6f; expected 0.0-%.3f (+-%.3f)"
            % (first_start, first_end, intro_s, intro_tol_s),
            start_s=first_start, end_s=first_end))
    if not (0.0 < intro_s < duration):
        findings.append(_finding(
            "error", "I1", -1,
            "intro_s %.6f is outside (0, duration_s %.6f)" % (intro_s, duration)))
    if first_raw.get("id") != "intro":
        findings.append(_finding("advisory", "A1", first_index,
                                 "first chapter id is %r, not 'intro'"
                                 % (first_raw.get("id"),)))
    if "intro_s" not in doc:
        findings.append(_finding("advisory", "A2", -1,
                                 "no top-level intro_s; boundary asserted by CLI default"))

    if abs(measured_sum - duration) > tol_s:
        findings.append(_finding(
            "error", "S2", -1,
            "chapter durations sum to %.6f; duration_s is %.6f"
            % (measured_sum, duration),
            delta_s=round(measured_sum - duration, 6)))

    findings.sort(key=lambda f: (f["law"], f["index"]))
    return findings, {"chapters": len(rows), "duration_s": duration,
                      "measured_sum_s": round(measured_sum, 6)}


def validate_text(text, **kwargs):
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        return [_finding("error", "X1", -1, "unparsable JSON: %s" % exc)], {}
    return validate_timeline(doc, **kwargs)


def _iter_timelines(root):
    out = []
    for base, dirs, files in os.walk(root):
        dirs.sort()
        for name in sorted(files):
            if name.endswith(".json") and "timeline" in name.lower():
                out.append(os.path.join(base, name))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--timeline", action="append", default=[],
                    help="timeline JSON file (repeatable)")
    ap.add_argument("--root", default=None,
                    help="directory scanned for *timeline*.json files")
    ap.add_argument("--intro-s", type=float, default=DEFAULT_INTRO_S,
                    help="required presenter intro boundary in seconds")
    ap.add_argument("--intro-tol-s", type=float, default=DEFAULT_INTRO_TOL_S,
                    help="tolerance on the intro boundary")
    ap.add_argument("--tol-s", type=float, default=DEFAULT_TOL_S,
                    help="tolerance on duration sums and bounds")
    ap.add_argument("--md", action="store_true", help="Markdown report to stdout")
    ap.add_argument("--strict", action="store_true",
                    help="advisories also fail the run (rc 1)")
    ap.add_argument("--json", dest="json_out", default=None,
                    help="also write the full finding set as JSON to this path")
    args = ap.parse_args(argv)

    paths = list(args.timeline)
    if args.root is not None:
        if not os.path.isdir(args.root):
            print("input law: --root %r is not a directory" % args.root, file=sys.stderr)
            return 2
        paths.extend(_iter_timelines(args.root))
    if not paths:
        print("input law: no timelines selected (--timeline or --root)", file=sys.stderr)
        return 2
    for path in paths:
        if not os.path.isfile(path):
            print("input law: %r is not a file" % path, file=sys.stderr)
            return 2
    if args.intro_tol_s < 0 or args.tol_s < 0:
        print("input law: tolerances must be non-negative", file=sys.stderr)
        return 2

    all_findings = []
    stats = {}
    for path in sorted(set(paths)):
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except OSError as exc:
            print("input law: cannot read %s: %s" % (path, exc), file=sys.stderr)
            return 2
        found, file_stats = validate_text(
            text, intro_s=args.intro_s, intro_tol_s=args.intro_tol_s,
            tol_s=args.tol_s)
        stats[path] = file_stats
        for row in found:
            row = dict(row)
            row["file"] = path
            all_findings.append(row)

    all_findings.sort(key=lambda f: (f["file"], f["law"], f["index"]))
    errors = [f for f in all_findings if f["level"] == "error"]
    advisories = [f for f in all_findings if f["level"] == "advisory"]
    rc = 1 if errors or (args.strict and advisories) else 0

    if args.md:
        print("# Intro-chapter timeline report (`%s`)" % SCHEMA)
        print()
        print("timelines=%d errors=%d advisories=%d rc=%d"
              % (len(stats), len(errors), len(advisories), rc))
        print()
        if all_findings:
            print("| file | law | level | index | detail |")
            print("|---|---|---|---|---|")
            for f in all_findings:
                detail = f["detail"].replace("|", "\\|")
                print("| %s | %s | %s | %d | %s |"
                      % (f["file"], f["law"], f["level"], f["index"], detail))
        else:
            print("No timeline findings.")
    else:
        for f in all_findings:
            print("%s %s [%s#%d] %s"
                  % (f["level"].upper(), f["law"], f["file"], f["index"], f["detail"]))
        print("timelines=%d errors=%d advisories=%d rc=%d"
              % (len(stats), len(errors), len(advisories), rc))

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump({"schema": SCHEMA, "timelines": len(stats),
                       "errors": len(errors), "advisories": len(advisories),
                       "stats": stats, "findings": all_findings},
                      fh, indent=1, sort_keys=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
