#!/usr/bin/env python3
"""W183 — video-chapter cue-sheet validator (JSON -> MD/JSON).

Validates the chapter cue sheet a producer emits for a 30-second explainer
against the clip duration it declares, offline, with no media decoding:

  {"clip_duration_s": 30.0,
   "chapters": [{"start_s": 0.0, "end_s": 7.5, "title": "Hook"}, ...]}

`start`/`end` are accepted as aliases of `start_s`/`end_s`; a chapter missing
both is a fail-closed X1, never a silent skip. Timestamps are floats in
seconds — this CLI does NOT parse VTT (W322 `check_vtt_chapters.py` and W331
`check_chapter_cue_audit.py` own .vtt files); it validates the JSON cue sheet
that a renderer or a hand-authored spec carries before any VTT exists.

Laws — findings (rc=2):
  M1 non_monotonic_start — a chapter starting before the previous chapter's
     start. Carries the drift in seconds (previous_start - this_start).
  G1 gap — a chapter starting after the previous chapter's end (or after 0.0
     for the first chapter) leaves an uncovered run. Carries gap seconds.
  O1 overlap — a chapter starting before the previous chapter's end.
     Carries overlap seconds.
  N1 nonpositive_duration — end <= start. Carries the signed deficit
     (0.0 for a zero-length chapter, negative when end precedes start).
  D1 out_of_bounds — a chapter end above --tol-s past clip_duration_s, or a
     start below 0. Carries the overrun/underrun seconds.
  X1 malformed_cue_sheet — fail-closed: unparsable JSON, a non-object top
     level, a missing/invalid clip_duration_s, zero chapters, a chapter that
     is not an object, or a start/end that is not a finite number.

Advisories (rc-independent):
  A1 title_missing — a chapter with no non-empty title.
  A2 duplicate_title — the same title on two chapters.
  A3 short_chapter — a chapter shorter than --min-chapter-s (default 2.0):
     too brief to be a navigable beat.

Comparison tolerance: --tol-s (default 0.0) is applied to the D1 bound only,
so a cue sheet authored in milliseconds against a rounded clip duration can
declare its own slack; every other law is exact.

Every finding carries measured seconds. Rows keep document order; findings
sort by (law, index). Deterministic: no wall-clock field.

Exit codes: 0 clean / 2 findings / 1 bad args or unreadable input.
Schema: l3-portfolio/chapter-cue-sheet/v1
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/chapter-cue-sheet/v1"


def _num(value) -> float | None:
    """Finite float or None; bools and numeric strings are rejected."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    f = float(value)
    return f if math.isfinite(f) else None


def load_sheet(text: str) -> tuple[dict | None, list[dict]]:
    """(clip_duration, chapters) or (None, []) with a fail-closed reason."""
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, [{"law": "X1", "index": -1, "detail": "invalid JSON: %s" % exc.msg}]
    if not isinstance(doc, dict):
        return None, [{"law": "X1", "index": -1, "detail": "top level is not an object"}]
    duration = _num(doc.get("clip_duration_s"))
    if duration is None or duration <= 0:
        return None, [
            {
                "law": "X1",
                "index": -1,
                "detail": "clip_duration_s missing, non-numeric or non-positive",
            }
        ]
    chapters = doc.get("chapters")
    if not isinstance(chapters, list) or not chapters:
        return None, [
            {"law": "X1", "index": -1, "detail": "chapters missing or empty"}
        ]
    return {"clip_duration_s": duration}, chapters


def validate(duration: float, chapters: list, tol_s: float = 0.0,
             min_chapter_s: float = 2.0) -> dict:
    findings: list[dict] = []
    advisories: list[dict] = []
    rows: list[dict] = []

    prev_start = 0.0
    prev_end = 0.0
    seen_titles: set[str] = set()

    for index, raw in enumerate(chapters):
        if not isinstance(raw, dict):
            findings.append(
                {
                    "law": "X1",
                    "index": index,
                    "detail": "chapter is not an object",
                }
            )
            continue
        start = _num(raw.get("start_s", raw.get("start")))
        end = _num(raw.get("end_s", raw.get("end")))
        title = raw.get("title")
        title = title.strip() if isinstance(title, str) else ""
        if start is None or end is None:
            findings.append(
                {
                    "law": "X1",
                    "index": index,
                    "detail": "start_s/end_s missing or not a finite number",
                }
            )
            continue

        row = {
            "index": index,
            "start_s": start,
            "end_s": end,
            "duration_s": round(end - start, 6),
            "title": title,
        }
        rows.append(row)

        if start < prev_start:
            findings.append(
                {
                    "law": "M1",
                    "index": index,
                    "seconds": round(prev_start - start, 6),
                    "detail": "start %.3f precedes previous start %.3f"
                    % (start, prev_start),
                }
            )
        if index > 0 and start > prev_end:
            findings.append(
                {
                    "law": "G1",
                    "index": index,
                    "seconds": round(start - prev_end, 6),
                    "detail": "%.3fs uncovered after previous end %.3f"
                    % (start - prev_end, prev_end),
                }
            )
        if index == 0 and start > 0:
            findings.append(
                {
                    "law": "G1",
                    "index": index,
                    "seconds": round(start, 6),
                    "detail": "%.3fs uncovered before the first chapter" % start,
                }
            )
        if index > 0 and start < prev_end:
            findings.append(
                {
                    "law": "O1",
                    "index": index,
                    "seconds": round(prev_end - start, 6),
                    "detail": "%.3fs overlaps previous end %.3f" % (prev_end - start, prev_end),
                }
            )
        if end <= start:
            findings.append(
                {
                    "law": "N1",
                    "index": index,
                    "seconds": round(end - start, 6),
                    "detail": "duration %.3fs is not positive" % (end - start),
                }
            )
        if end > duration + tol_s:
            findings.append(
                {
                    "law": "D1",
                    "index": index,
                    "seconds": round(end - duration, 6),
                    "detail": "end %.3f exceeds clip duration %.3f" % (end, duration),
                }
            )
        if start < 0:
            findings.append(
                {
                    "law": "D1",
                    "index": index,
                    "seconds": round(-start, 6),
                    "detail": "start %.3f is negative" % start,
                }
            )

        if not title:
            advisories.append(
                {"law": "A1", "index": index, "detail": "chapter has no title"}
            )
        elif title in seen_titles:
            advisories.append(
                {"law": "A2", "index": index, "detail": "duplicate title %r" % title}
            )
        else:
            seen_titles.add(title)
        if end - start > 0 and (end - start) < min_chapter_s:
            advisories.append(
                {
                    "law": "A3",
                    "index": index,
                    "detail": "duration %.3fs below --min-chapter-s %.3f"
                    % (end - start, min_chapter_s),
                }
            )

        prev_start = start
        prev_end = end

    findings.sort(key=lambda f: (f["law"], f["index"]))
    advisories.sort(key=lambda a: (a["law"], a["index"]))
    by_law: dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    return {
        "schema": SCHEMA,
        "clip_duration_s": duration,
        "tol_s": tol_s,
        "min_chapter_s": min_chapter_s,
        "chapters": len(rows),
        "findings_total": len(findings),
        "advisories_total": len(advisories),
        "by_law": dict(sorted(by_law.items())),
        "rows": rows,
        "findings": findings,
        "advisories": advisories,
    }


def validate_text(text: str, tol_s: float = 0.0, min_chapter_s: float = 2.0) -> dict:
    meta, chapters = load_sheet(text)
    if meta is None:
        findings = chapters
        by_law: dict[str, int] = {}
        for f in findings:
            by_law[f["law"]] = by_law.get(f["law"], 0) + 1
        return {
            "schema": SCHEMA,
            "clip_duration_s": None,
            "tol_s": tol_s,
            "min_chapter_s": min_chapter_s,
            "chapters": 0,
            "findings_total": len(findings),
            "advisories_total": 0,
            "by_law": dict(sorted(by_law.items())),
            "rows": [],
            "findings": findings,
            "advisories": [],
        }
    return validate(meta["clip_duration_s"], chapters, tol_s, min_chapter_s)


def render_md(report: dict, source: str) -> str:
    out = ["# Chapter cue-sheet validation (W183)", ""]
    out.append(
        "Schema `%s` — source=%s clip_duration_s=%s chapters=%d findings=%d advisories=%d by_law=%s"
        % (report["schema"], source, report["clip_duration_s"], report["chapters"],
           report["findings_total"], report["advisories_total"],
           json.dumps(report["by_law"]))
    )
    out.append("")
    out.append("tol_s=%s min_chapter_s=%s" % (report["tol_s"], report["min_chapter_s"]))
    out.append("")
    if report["rows"]:
        out.append("| # | start_s | end_s | duration_s | title |")
        out.append("|---|---|---|---|---|")
        for r in report["rows"]:
            out.append(
                "| %d | %.3f | %.3f | %.3f | %s |"
                % (r["index"], r["start_s"], r["end_s"], r["duration_s"], r["title"] or "")
            )
        out.append("")
    if report["findings"]:
        out.append("## Findings")
        out.append("")
        for f in report["findings"]:
            secs = f.get("seconds")
            out.append(
                "- `%s` chapter %d%s — %s"
                % (f["law"], f["index"],
                   "" if secs is None else " (%.3fs)" % secs, f["detail"])
            )
        out.append("")
    if report["advisories"]:
        out.append("## Advisories")
        out.append("")
        for a in report["advisories"]:
            out.append("- `%s` chapter %d — %s" % (a["law"], a["index"], a["detail"]))
        out.append("")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON cue sheet")
    ap.add_argument("--tol-s", type=float, default=0.0)
    ap.add_argument("--min-chapter-s", type=float, default=2.0)
    ap.add_argument("--json", dest="json_out", default=None)
    ap.add_argument("--md", dest="md_out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if args.tol_s < 0 or args.min_chapter_s < 0:
        print("error: --tol-s and --min-chapter-s must be >= 0", file=sys.stderr)
        return 1
    path = Path(args.input)
    if not path.is_file():
        print("error: input %s is not a file" % path, file=sys.stderr)
        return 1

    report = validate_text(path.read_text(encoding="utf-8", errors="replace"),
                           args.tol_s, args.min_chapter_s)
    md = render_md(report, path.name)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                       encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if not args.quiet:
        sys.stdout.write(md)
    return 2 if report["findings_total"] else 0


if __name__ == "__main__":
    sys.exit(main())
