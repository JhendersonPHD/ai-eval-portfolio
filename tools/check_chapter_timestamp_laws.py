#!/usr/bin/env python3
"""check_chapter_timestamp_laws.py — chapter START-timestamp linter (JSON -> MD).

Schema: l3-portfolio/chapter-timestamp-laws/v1

Answers one question about a chapter MARKER list — the shape a video
description, an MP4 chapter atom list or a hand-authored beat sheet carries —
before any cue is rendered: are the timestamps strictly increasing, is every
beat long enough to be navigable, and does every marker fall inside the clip's
declared total duration?

Divergence from the chapter tools that already exist here:

  scripts/check_chapter_cue_sheet.py (W183) validates a START/END cue sheet
    (start_s/end_s per chapter, clip_duration_s) and owns gap, overlap,
    nonpositive duration and end-bound laws. It cannot read a marker list:
    a chapter with no ``end_s`` is its fail-closed X1.
  scripts/check_vtt_chapters.py (W322) and scripts/check_chapter_cue_audit.py
    (W331) own WEBVTT text, not JSON.
  scripts/build_video_chapters.py (W332) WRITES the chapter data; it validates
    nothing.

None of them judges the START-ONLY timeline on its own terms: strict
monotonicity (a duplicate timestamp is a zero-length chapter, not a gap),
the minimum inter-marker gap (YouTube drops a chapter list whose beats run
shorter than 10s), or the total-duration bound on the LAST marker — the law
a re-cut video breaks first, because the clip shrinks and the tail markers
keep their old times. This CLI reads JSON only: no media, no ffprobe, no VTT,
no network, no clock.

Exit codes: 0 clean, 2 findings, 1 usage-or-IO.
Deterministic: no clock, no RNG; findings sort by (file, law, index).

Laws (findings, exit 2):
  X1 malformed_chapter_list  fail-closed: unparsable JSON, a non-object top
                             level, a missing/non-finite/non-positive
                             ``duration_s``, a missing or non-list
                             ``chapters``, an empty list, an entry that is
                             not an object, or a ``start_s`` that is neither
                             a finite number nor a parseable timestamp
                             string. A list that cannot be read is a finding,
                             never a silent pass.
  M1 non_monotonic_start     a marker that does not start STRICTLY after the
                             previous marker. Carries the drift in seconds
                             (0.0 for a duplicate timestamp, negative when
                             this marker precedes its predecessor).
  G1 gap_too_small           the distance to the previous marker is under
                             ``--min-gap-s`` (default 10.0). Carries the
                             measured gap and the shortfall.
  B1 start_out_of_bounds     a marker below 0.0 or above ``duration_s``
                             (+``--tol-s``). Carries the overrun/underrun
                             seconds. A marker exactly AT the duration is a
                             finding too: it names a beat that never plays.
  B2 duration_invalid        ``duration_s`` is not a finite positive number
                             (0 or negative makes every bound unjudgeable).

Advisories (rc-neutral):
  A1 first_start_not_zero    the list does not open at 0.0.
  A2 too_few_chapters        fewer than ``--min-chapters`` (default 3).
  A3 title_missing           a marker with no non-empty title.
  A4 duplicate_title         the same title on two markers.

Timestamps: ``start_s`` may be a JSON number of seconds or a string in
``m:ss`` / ``h:mm:ss`` form, with an optional 1-3 digit fraction
(``1:05.250``), matching the description-timestamp grammar YouTube reads.
A full-width colon (``：``) is NOT a timestamp: it is the classic CJK-input
copy-paste trap and fails closed under X1.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

SCHEMA = "l3-portfolio/chapter-timestamp-laws/v1"

DEFAULT_MIN_GAP_S = 10.0
DEFAULT_MIN_CHAPTERS = 3
DEFAULT_TOL_S = 0.0
DEFAULT_TITLE = "Chapter timestamp audit"

EXIT_CLEAN = 0
EXIT_USAGE = 1
EXIT_FINDINGS = 2

_TS_RE = re.compile(
    r"^(?:(?P<h>\d+):)?(?P<m>\d{1,2}):(?P<s>\d{1,2})(?:\.(?P<frac>\d{1,3}))?$"
)


def parse_start(value: Any) -> Optional[float]:
    """Seconds for a numeric or ``m:ss``/``h:mm:ss`` start, else ``None``.

    Rejects bools, NaN/inf, negative numbers (B1 owns negativity, but a
    numeric start is read as written) and full-width colons.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(float(value)) else None
    if isinstance(value, str):
        text = value.strip()
        if re.fullmatch(r"-?\d+(?:\.\d+)?", text):
            return float(text)
        match = _TS_RE.match(text)
        if not match:
            return None
        seconds = int(match.group("h") or 0) * 3600 + int(match.group("m")) * 60 \
            + int(match.group("s"))
        frac = match.group("frac")
        return seconds + (int(frac) / (10 ** len(frac)) if frac else 0.0)
    return None


def _finding(name: str, index: int, law: str, kind: str, detail: str,
             seconds: Optional[float] = None) -> Dict[str, Any]:
    return {"file": name, "index": index, "law": law, "kind": kind,
            "detail": detail, "seconds": seconds}


def _advisory(name: str, index: int, code: str, kind: str,
              detail: str) -> Dict[str, Any]:
    return {"file": name, "index": index, "advisory": code, "kind": kind,
            "detail": detail}


def _fail(name: str, detail: str) -> Dict[str, Any]:
    return {"name": name, "chapters": 0, "duration_s": None,
            "markers": [], "findings": [_finding(name, 0, "X1",
                                                  "malformed_chapter_list",
                                                  detail)],
            "advisories": []}


def analyze_payload(payload: Any, name: str = "chapters.json",
                    min_gap_s: float = DEFAULT_MIN_GAP_S,
                    min_chapters: int = DEFAULT_MIN_CHAPTERS,
                    tol_s: float = DEFAULT_TOL_S) -> Dict[str, Any]:
    """Lint one parsed chapter list. Pure function of its arguments."""
    if isinstance(payload, str) and payload.startswith("__unparsable__:"):
        return _fail(name, f"unparsable JSON ({payload.split(':', 1)[1]})")
    if not isinstance(payload, dict):
        return _fail(name, f"top level is {type(payload).__name__}, not an "
                           f"object: a chapter list is a mapping")

    raw_duration = payload.get("duration_s")
    duration_valid = (not isinstance(raw_duration, bool)
                      and isinstance(raw_duration, (int, float))
                      and math.isfinite(float(raw_duration))
                      and float(raw_duration) > 0.0)
    duration = float(raw_duration) if duration_valid else None

    raw_chapters = payload.get("chapters")
    if not isinstance(raw_chapters, list):
        return _fail(name, "no 'chapters' list: a chapter list declares its "
                           "markers under 'chapters'")
    if not raw_chapters:
        return _fail(name, "'chapters' is empty: there is no timeline to judge")

    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    markers: List[Dict[str, Any]] = []

    if not duration_valid:
        findings.append(_finding(
            name, 0, "B2", "duration_invalid",
            f"duration_s={raw_duration!r} is not a finite positive number: "
            f"the total-duration bound cannot be judged"))

    previous: Optional[float] = None
    for index, entry in enumerate(raw_chapters):
        if not isinstance(entry, dict):
            findings.append(_finding(
                name, index, "X1", "malformed_chapter_list",
                f"chapter {index} is {type(entry).__name__}, not an object"))
            continue
        start = parse_start(entry.get("start_s", entry.get("start")))
        if start is None:
            findings.append(_finding(
                name, index, "X1", "malformed_chapter_list",
                f"chapter {index} start {entry.get('start_s', entry.get('start'))!r} "
                f"is neither a finite number nor an m:ss / h:mm:ss timestamp"))
            continue

        title = entry.get("title")
        title = title.strip() if isinstance(title, str) else ""
        markers.append({"index": index, "start_s": start, "title": title})

        if previous is not None:
            drift = start - previous
            if drift <= 0.0:
                findings.append(_finding(
                    name, index, "M1", "non_monotonic_start",
                    f"start {start:g}s does not follow the previous marker at "
                    f"{previous:g}s ({'duplicate timestamp' if drift == 0.0 else 'goes backwards'}): "
                    f"a repeated or reversed marker yields a zero-length or "
                    f"negative chapter", drift))
            elif drift < min_gap_s:
                findings.append(_finding(
                    name, index, "G1", "gap_too_small",
                    f"gap {drift:g}s to the previous marker at {previous:g}s "
                    f"is under --min-gap-s {min_gap_s:g}s (short by "
                    f"{min_gap_s - drift:g}s): a beat this short is not "
                    f"navigable", drift))
        previous = start

        if start < 0.0:
            findings.append(_finding(
                name, index, "B1", "start_out_of_bounds",
                f"start {start:g}s is below 0.0: no part of a clip plays "
                f"before it", start))
        elif duration is not None and start > duration + tol_s:
            findings.append(_finding(
                name, index, "B1", "start_out_of_bounds",
                f"start {start:g}s runs {start - duration:g}s past "
                f"duration_s {duration:g}s: the marker names a beat that "
                f"never plays", start - duration))
        elif duration is not None and start == duration:
            findings.append(_finding(
                name, index, "B1", "start_out_of_bounds",
                f"start {start:g}s equals duration_s: the last frame has "
                f"already played, so the beat is empty", 0.0))

        if not title:
            advisories.append(_advisory(
                name, index, "A3", "title_missing",
                f"marker at {start:g}s has no title: the seek bar shows a "
                f"blank segment"))

    if markers and markers[0]["start_s"] != 0.0:
        advisories.append(_advisory(
            name, 0, "A1", "first_start_not_zero",
            f"the list opens at {markers[0]['start_s']:g}s, not 0.0: "
            f"chapters that do not start at the top never render"))
    if len(markers) < min_chapters:
        advisories.append(_advisory(
            name, 0, "A2", "too_few_chapters",
            f"{len(markers)} marker(s) is under --min-chapters "
            f"{min_chapters}: a short list is dropped rather than rendered"))
    seen: Dict[str, int] = {}
    for marker in markers:
        key = marker["title"].casefold()
        if not key:
            continue
        if key in seen:
            advisories.append(_advisory(
                name, marker["index"], "A4", "duplicate_title",
                f"title {marker['title']!r} already names marker "
                f"{seen[key]}"))
        else:
            seen[key] = marker["index"]

    findings.sort(key=lambda f: (f["file"], f["law"], f["index"], f["kind"]))
    advisories.sort(key=lambda a: (a["file"], a["advisory"], a["index"],
                                   a["kind"]))
    return {"name": name, "chapters": len(markers), "duration_s": duration,
            "markers": markers, "findings": findings, "advisories": advisories}


def analyze_documents(documents: Dict[str, Any],
                      min_gap_s: float = DEFAULT_MIN_GAP_S,
                      min_chapters: int = DEFAULT_MIN_CHAPTERS,
                      tol_s: float = DEFAULT_TOL_S) -> Dict[str, Any]:
    """Lint several parsed chapter lists into one deterministic report."""
    docs: List[Dict[str, Any]] = []
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    for name in sorted(documents):
        doc = analyze_payload(documents[name], name, min_gap_s,
                              min_chapters, tol_s)
        docs.append({k: v for k, v in doc.items()
                     if k not in ("findings", "advisories")})
        findings.extend(doc["findings"])
        advisories.extend(doc["advisories"])
    findings.sort(key=lambda f: (f["file"], f["law"], f["index"], f["kind"]))
    advisories.sort(key=lambda a: (a["file"], a["advisory"], a["index"],
                                   a["kind"]))
    return {
        "schema": SCHEMA,
        "min_gap_s": min_gap_s,
        "min_chapters": min_chapters,
        "tol_s": tol_s,
        "documents": docs,
        "findings": findings,
        "advisories": advisories,
        "exit_code": EXIT_FINDINGS if findings else EXIT_CLEAN,
    }


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_markdown(report: Dict[str, Any], title: Optional[str] = None) -> str:
    out: List[str] = []
    out.append(f"# {title or DEFAULT_TITLE} — {len(report['documents'])} file(s)")
    out.append("")
    out.append(f"_Schema: {report['schema']} · min gap "
               f"{report['min_gap_s']:g}s · min chapters "
               f"{report['min_chapters']} · tolerance {report['tol_s']:g}s_")
    out.append("")
    out.append("## Documents")
    out.append("")
    out.append("| File | Markers | Duration | First | Last |")
    out.append("|------|--------:|---------:|------:|-----:|")
    for d in report["documents"]:
        markers: Sequence[Dict[str, Any]] = d["markers"]
        first = f"{markers[0]['start_s']:g}s" if markers else "—"
        last = f"{markers[-1]['start_s']:g}s" if markers else "—"
        duration = ("—" if d["duration_s"] is None
                    else f"{d['duration_s']:g}s")
        out.append(f"| {d['name']} | {d['chapters']} | {duration} | "
                   f"{first} | {last} |")
    out.append("")
    out.append("## Findings")
    out.append("")
    if not report["findings"]:
        out.append("_None._")
    else:
        out.append("| File | Marker | Law | Kind | Seconds | Detail |")
        out.append("|------|-------:|-----|------|--------:|--------|")
        for f in report["findings"]:
            seconds = "—" if f["seconds"] is None else f"{f['seconds']:g}"
            out.append(f"| {f['file']} | {f['index']} | {f['law']} | "
                       f"{f['kind']} | {seconds} | {_cell(f['detail'])} |")
    out.append("")
    out.append("## Advisories")
    out.append("")
    if not report["advisories"]:
        out.append("_None._")
    else:
        out.append("| File | Marker | Advisory | Kind | Detail |")
        out.append("|------|-------:|----------|------|--------|")
        for a in report["advisories"]:
            out.append(f"| {a['file']} | {a['index']} | {a['advisory']} | "
                       f"{a['kind']} | {_cell(a['detail'])} |")
    out.append("")
    out.append(f"_Total: {len(report['findings'])} finding(s), "
               f"{len(report['advisories'])} advisory(ies)._")
    out.append("")
    return "\n".join(out)


def render_json(report: Dict[str, Any], title: Optional[str] = None) -> str:
    payload = dict(report)
    if title:
        payload["title"] = title
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="check_chapter_timestamp_laws.py",
        description="Lint chapter start timestamps for strict monotonicity, "
                    "minimum gap and total-duration bounds (JSON -> MD).")
    parser.add_argument("paths", nargs="+", metavar="JSON",
                        help="chapter list JSON file(s)")
    parser.add_argument("--min-gap-s", type=float, default=DEFAULT_MIN_GAP_S,
                        help=f"minimum distance between markers in seconds "
                             f"(default {DEFAULT_MIN_GAP_S:g})")
    parser.add_argument("--min-chapters", type=int,
                        default=DEFAULT_MIN_CHAPTERS,
                        help=f"advisory marker count (default "
                             f"{DEFAULT_MIN_CHAPTERS})")
    parser.add_argument("--tol-s", type=float, default=DEFAULT_TOL_S,
                        help=f"slack on the upper duration bound only "
                             f"(default {DEFAULT_TOL_S:g})")
    parser.add_argument("--json", action="store_true",
                        help="emit JSON instead of Markdown")
    parser.add_argument("--out", metavar="PATH", help="write the report here")
    parser.add_argument("--title", metavar="TEXT", help="override the H1 title")
    parser.add_argument("--quiet", action="store_true",
                        help="suppress stdout (implies --out)")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return EXIT_USAGE if exc.code else EXIT_CLEAN

    if args.min_gap_s < 0:
        print(f"check_chapter_timestamp_laws.py: --min-gap-s must be >= 0, "
              f"got {args.min_gap_s}", file=sys.stderr)
        return EXIT_USAGE
    if args.min_chapters < 1:
        print(f"check_chapter_timestamp_laws.py: --min-chapters must be >= 1, "
              f"got {args.min_chapters}", file=sys.stderr)
        return EXIT_USAGE
    if args.tol_s < 0:
        print(f"check_chapter_timestamp_laws.py: --tol-s must be >= 0, got "
              f"{args.tol_s}", file=sys.stderr)
        return EXIT_USAGE

    documents: Dict[str, Any] = {}
    for raw in args.paths:
        path = Path(raw)
        try:
            documents[path.name] = json.loads(path.read_text(encoding="utf-8"))
        except OSError as exc:
            print(f"check_chapter_timestamp_laws.py: cannot read {path}: "
                  f"{exc}", file=sys.stderr)
            return EXIT_USAGE
        except json.JSONDecodeError as exc:
            documents[path.name] = f"__unparsable__:{exc}"

    report = analyze_documents(documents, args.min_gap_s, args.min_chapters,
                               args.tol_s)
    rendered = (render_json(report, args.title) if args.json
                else render_markdown(report, args.title))

    if args.out:
        out_path = Path(args.out)
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(rendered, encoding="utf-8")
        except OSError as exc:
            print(f"check_chapter_timestamp_laws.py: cannot write {out_path}: "
                  f"{exc}", file=sys.stderr)
            return EXIT_USAGE

    if not args.quiet:
        sys.stdout.write(rendered)
    return report["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
