#!/usr/bin/env python3
"""check_vtt_chapters.py — WebVTT chapter-cue validator (VTT -> JSON).

Parses a .vtt file into a JSON chapter payload and checks every chapter
cue against three laws:

  bounds    monotonic chapter bounds — every cue must satisfy
            start < end, cue starts must be non-decreasing, and no cue
            may start before the previous cue ends (chained,
            non-overlapping intervals).
  title     non-empty title — the first non-blank cue-text line (inline
            <tags> stripped) must exist and be non-empty.
  overrun   no chapter may run longer than --max-duration-s
            (default 90.0s, the portfolio video-chapter budget); the
            law is strict — exactly 90.0s is clean.

Fail-closed extras: a missing WEBVTT header, zero cues, and cue blocks
whose timing line does not parse are findings, not silent skips.

Timestamp law (W3C WebVTT, https://www.w3.org/TR/webvtt1/):
``hh:mm:ss.mmm --> hh:mm:ss.mmm`` with the hours component optional and
1-3 fractional digits (the fraction itself is optional, defaulting to
`.000`); SRT-style comma decimals are accepted leniently;
cue settings after the end timestamp (``line:``, ``align:``, positions)
are ignored.

Payload schema: l3-portfolio/vtt-chapter-validator/v1
Exit codes: 0 = clean, 2 = findings (including an unreadable source).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/vtt-chapter-validator/v1"
DEFAULT_MAX_DURATION_S = 90.0

_HEADER = "WEBVTT"
_TS_RE = re.compile(
    r"^(?:(?P<hh>\d{1,2}):)?(?P<mm>\d{1,2}):(?P<ss>\d{1,2})"
    r"(?:[.,](?P<frac>\d{1,3}))?"
    r"\s*-->\s*"
    r"(?:(?P<ehh>\d{1,2}):)?(?P<emm>\d{1,2}):(?P<ess>\d{1,2})"
    r"(?:[.,](?P<efrac>\d{1,3}))?"
)
_TAG_RE = re.compile(r"<[^>]*>")


def _seconds(hh: Optional[str], mm: str, ss: str,
             frac: Optional[str]) -> float:
    """WebVTT timestamp components -> seconds (fraction optional, 1-3 digits)."""
    total = (int(hh) if hh else 0) * 3600 + int(mm) * 60 + int(ss)
    return total + int((frac or "0").ljust(3, "0")) / 1000.0


def _title_of(lines: List[str]) -> str:
    """First non-blank line, inline tags stripped; "" when none exists."""
    for ln in lines:
        stripped = _TAG_RE.sub("", ln).strip()
        if stripped:
            return stripped
    return ""


def parse_vtt(text: str, max_duration_s: float) -> Tuple[List[Dict[str, Any]],
                                                         List[Dict[str, Any]]]:
    """Parse WebVTT into (cues, violations); every law is fail-closed."""
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    violations: List[Dict[str, Any]] = []
    cues: List[Dict[str, Any]] = []

    first_idx = next((i for i, ln in enumerate(lines) if ln.strip()), None)
    if first_idx is None or not lines[first_idx].startswith(_HEADER):
        first = lines[first_idx].strip() if first_idx is not None else ""
        violations.append({
            "kind": "missing_header", "cue": -1,
            "detail": f"first non-blank line {first!r} "
                      f"does not start with WEBVTT",
        })
    else:
        lines = lines[first_idx + 1:]

    blocks: List[List[str]] = []
    cur: List[str] = []
    for ln in lines:
        if ln.strip():
            cur.append(ln)
        elif cur:
            blocks.append(cur)
            cur = []
    if cur:
        blocks.append(cur)

    prev_start: Optional[float] = None
    prev_end: Optional[float] = None
    for block in blocks:
        timing_idx = next((i for i, ln in enumerate(block)
                           if _TS_RE.match(ln.strip())), None)
        if timing_idx is None:
            violations.append({
                "kind": "malformed_cue", "cue": len(cues),
                "detail": f"cue block without a timing line: "
                          f"{block[0].strip()[:40]!r}",
            })
            continue
        m = _TS_RE.match(block[timing_idx].strip())
        assert m is not None  # narrowed by timing_idx
        start = _seconds(m.group("hh"), m.group("mm"), m.group("ss"),
                         m.group("frac"))
        end = _seconds(m.group("ehh"), m.group("emm"), m.group("ess"),
                       m.group("efrac"))
        identifier = block[timing_idx - 1].strip() if timing_idx > 0 else ""
        title = _title_of(block[timing_idx + 1:])
        index = len(cues)

        if start >= end:
            violations.append({
                "kind": "non_monotonic_bounds", "cue": index,
                "detail": f"inverted_or_empty interval "
                          f"{start:.3f}s --> {end:.3f}s (start >= end)",
            })
        if prev_start is not None and start < prev_start:
            violations.append({
                "kind": "non_monotonic_bounds", "cue": index,
                "detail": f"out_of_order start {start:.3f}s < previous "
                          f"{prev_start:.3f}s",
            })
        elif prev_end is not None and start < prev_end:
            violations.append({
                "kind": "non_monotonic_bounds", "cue": index,
                "detail": f"overlap with previous chapter (start "
                          f"{start:.3f}s < prev end {prev_end:.3f}s)",
            })
        if not title:
            violations.append({
                "kind": "empty_title", "cue": index,
                "detail": f"cue {index} has no non-blank title text",
            })
        duration = end - start
        if duration > max_duration_s + 1e-9:
            violations.append({
                "kind": "chapter_overrun", "cue": index,
                "detail": f"chapter runs {duration:.3f}s > "
                          f"{max_duration_s:g}s budget",
            })
        cues.append({
            "index": index, "identifier": identifier, "title": title,
            "start_s": round(start, 3), "end_s": round(end, 3),
            "duration_s": round(duration, 3),
        })
        prev_start, prev_end = start, end

    if not cues:
        violations.append({
            "kind": "no_cues", "cue": -1,
            "detail": "file parsed to zero chapter cues",
        })
    return cues, violations


def check_vtt(text: str, source: str,
              max_duration_s: float) -> Dict[str, Any]:
    """Full VTT->JSON payload: parsed cues + findings + clean flag."""
    cues, violations = parse_vtt(text, max_duration_s)
    return {
        "schema": SCHEMA,
        "source": source,
        "max_duration_s": max_duration_s,
        "cue_count": len(cues),
        "clean": not violations,
        "violations": violations,
        "cues": cues,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Validate WebVTT chapter cues (monotonic bounds, "
                    "non-empty titles, overrun) and emit VTT->JSON.")
    ap.add_argument("vtt", help="path to the .vtt chapter file")
    ap.add_argument("--out", help="also write the JSON payload to this path")
    ap.add_argument("--max-duration-s", type=float,
                    default=DEFAULT_MAX_DURATION_S,
                    help=f"chapter overrun budget in seconds "
                         f"(default {DEFAULT_MAX_DURATION_S:g})")
    args = ap.parse_args(argv)

    path = Path(args.vtt)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        payload: Dict[str, Any] = {
            "schema": SCHEMA, "source": str(path),
            "max_duration_s": args.max_duration_s, "cue_count": 0,
            "clean": False,
            "violations": [{"kind": "unreadable_source", "cue": -1,
                            "detail": str(exc)}],
            "cues": [],
        }
        rc = 2
    else:
        payload = check_vtt(text, str(path), args.max_duration_s)
        rc = 2 if payload["violations"] else 0

    blob = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(blob, encoding="utf-8")
    sys.stdout.write(blob)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
