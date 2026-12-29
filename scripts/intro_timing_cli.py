#!/usr/bin/env python3
"""intro_timing_cli.py — showcase HOST-WINDOW timing gate (W519).

Read-only, stdlib, offline, deterministic. Audits local 90-second intro-showcase
timeline JSON against the one load-bearing rule of
PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md Directive A that no existing gate
checks: **Jonathon is on camera ONLY in the opening host window, and that window
is capped at 6.5 s** (`scripts/rebuild_intro_showcase_video.py` hard-codes
``INTRO_S = 6.5`` and ``FULL_VIS_STARTS_S = [6.5, 22.0, 42.0, 64.0, 84.0]`` —
the renderer asserts a number, nothing validates an authored timeline against
it).

Schema: l3-portfolio/intro-timing/v1

WHY THIS AXIS — measured against the incumbents in this repo:
  scripts/port_intro_chapter_timeline_cli.py (W458) checks the intro boundary,
    but as an EXACT contract: the first chapter must start at 0.0 and end at
    ``--intro-s`` within +/-0.25 s, and it fail-closes as X1 unless the document
    carries a top-level ``duration_s`` AND every chapter carries start+end. So a
    spec-LEGAL 4.0 s cold open FAILS W458, and the two live artifacts in this
    repo it cannot even read (``tools/chapter_timestamp_examples/*.json`` are
    start-only; ``runs/vtt-chapters/intro-chapters.json`` is a ``cues`` list)
    silently leave the host window unjudged. W458 owns "is the boundary where the
    contract says", never "does the presenter exceed his cap".
  scripts/check_chapter_cue_sheet.py (W183) owns the pairwise interval algebra
    (G1 gap / O1 overlap / M1 non-monotonic / N1 nonpositive / D1 bounds / X1
    malformed) over start+end PAIRS. It has no notion of a host window, cannot
    read a start-only marker list, and cannot see a host boundary declared as a
    TOP-LEVEL key (there is no segment for it to pair against).
  scripts/chapter_manifest_sweep_cli.py (W513) / chapter_budget_contiguity_cli.py
    (W514) own the declared / measured class ceiling (90 s showcase, 30 s
    explainer). Neither reads a host key or a host-marked segment.
  tools/check_chapter_timestamp_laws.py owns a start-only marker list (strict
    monotonicity, min gap, last-marker bound) — no host boundary at all.
  scripts/check_vtt_chapters.py / check_chapter_cue_audit.py own WebVTT text.

Pairwise gap/overlap algebra therefore STAYS with W183 and this gate adds NO
gap/overlap law of its own. What lives here is the presenter window: its cap, its
position at t=0, and its handoff to the first beat — across the three dialects
the repo actually ships (start+end pairs, start-only markers, ``cues`` lists).

Host-window resolution order (first match wins, and the source is recorded in
every finding):
  1. ``key``      a top-level ``host_end_s`` / ``intro_s`` / ``host_s`` /
                  ``presenter_end_s`` number;
  2. ``segment``  some beat is host-marked (first match) — its ``id`` /
                  ``role`` / ``kind`` / ``type`` / ``title`` / ``name`` matches
                  intro|host|opening|cold|presenter|on[- ]?camera|talking;
  3. ``cold_open`` no host mark anywhere, but the first usable beat starts after
                  0.0 — the run [0, first_start) is an unlabeled cold open;
  4. ``none``     nothing identifiable (advisory A1).

Grounding (live, fetched 2026-12-29): YouTube's own chapter rules require the
first timestamp to be 00:00, at least three timestamps in ascending order and
each chapter >= 10 s
(https://support.google.com/youtube/answer/9884579, corroborated
https://renderhour.com/blog/youtube-chapters-rules-2026); creator guidance for a
talking-head/cold-open window is 3-8 s before the first value beat. The 6.5 s
figure itself is this lane's spec constant, not a platform rule.

In the start-only marker dialect a beat's end is the NEXT beat's start; the last
beat's end comes from a declared total (``duration_s`` / ``clip_duration_s`` /
``max_duration_s``) and is unknown otherwise (advisory A3).

Laws — errors (move rc):
  X1 malformed_timeline    fail-closed: unparsable JSON, non-object top level,
                           no non-empty ``chapters``/``cues`` list, a beat that
                           is not an object, or a start that is not a finite
                           number. A file this gate was pointed at explicitly and
                           cannot read is a finding, never a silent pass.
  H1 host_window_over_cap  the resolved host-window END exceeds
                           ``--host-max-s`` (default 6.5) by more than
                           ``--tol-s``. Carries host_end_s and over_s. A shorter
                           window is CLEAN: the spec caps the presenter, it does
                           not require him.
  H2 host_window_not_first the host window (or the cold-open run) does not start
                           at 0.0 within ``--tol-s``: the presenter is not the
                           opening frame, contradicting "Jonathon FIRST".
  H3 host_boundary_split   a host window declared as a TOP-LEVEL key disagrees
                           with the first beat's start beyond ``--tol-s``, so the
                           timeline has a hole or a double-booked run between the
                           presenter and the first chapter. Suppressed when the
                           host window IS a listed segment: W183 G1/O1 already
                           judge that pair under their own ids.

Advisories (rc-neutral unless --strict-advisories):
  A1 host_window_unidentified no host key, no host-marked beat, and the first
                           beat starts at 0.0 — nothing in the document says how
                           long the presenter is on screen.
  A2 marker_dialect        beats are start-only, so every end is inferred from
                           the next start. W458/W513/W514 cannot read this
                           dialect at all; the report says so out loud.
  A3 final_end_unknown     the last beat has no inferred end (no declared total),
                           so the showcase's own length is unverifiable here
                           (class-ceiling laws are W513/W514, not this gate).

Input law (rc 2): zero sources, an explicit --files entry that is not readable
JSON, --tol-s < 0, a non-positive --host-max-s, or an output path inside a
scanned root. Protected trees (/home/jonathon/ZWork, /home/jonathon/Probate,
koopa:/mnt/backup) are refused BEFORE any read: rc 3.

A JSON file is a timeline only when its top level is an object carrying a
non-empty ``chapters`` or ``cues`` LIST of objects with a usable start; report
payloads (where those keys are integers) are counted as skipped, never audited.

Exit codes: 0 clean / 1 findings / 2 input law / 3 protected path.
Findings sort by (file, law, index). Deterministic: no wall-clock field, no
network, no writes into any scanned root.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/intro-timing/v1"
DEFAULT_HOST_MAX_S = 6.5
DEFAULT_TOL_S = 0.001
PROTECTED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate",
                      "koopa:/mnt/backup")

HOST_KEYS = ("host_end_s", "intro_s", "host_s", "presenter_end_s")
TOTAL_KEYS = ("duration_s", "clip_duration_s", "max_duration_s", "duration")
START_KEYS = ("start_s", "start")
END_KEYS = ("end_s", "end")
MARK_KEYS = ("id", "role", "kind", "type", "title", "name")
LIST_KEYS = ("chapters", "cues")
HOST_RE = re.compile(
    r"intro|host|opening|cold[-_ ]?open|presenter|on[- ]?camera|talking",
    re.IGNORECASE)

NAMES = {
    "X1": "malformed_timeline",
    "H1": "host_window_over_cap",
    "H2": "host_window_not_first",
    "H3": "host_boundary_split",
    "A1": "host_window_unidentified",
    "A2": "marker_dialect",
    "A3": "final_end_unknown",
}
LAW_ORDER = ("X1", "H1", "H2", "H3", "A1", "A2", "A3")


def _num(value: Any) -> Optional[float]:
    """Finite float or None; bools and numeric strings are rejected."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _finding(level: str, law: str, index: int, detail: str,
             **extra: Any) -> Dict[str, Any]:
    row: Dict[str, Any] = {"level": level, "law": law, "name": NAMES[law],
                           "index": index, "detail": detail}
    row.update(extra)
    return row


def _text(value: Any) -> str:
    return value if isinstance(value, str) else ""


def is_host_marked(beat: Dict[str, Any]) -> bool:
    for key in MARK_KEYS:
        if HOST_RE.search(_text(beat.get(key))):
            return True
    if beat.get("host") is True or beat.get("presenter") is True:
        return True
    return False


def _beats_of(doc: Dict[str, Any]) -> Tuple[Optional[List[Any]], str]:
    """(list, key) for the first non-empty chapters/cues LIST, else (None, '')."""
    for key in LIST_KEYS:
        value = doc.get(key)
        if isinstance(value, list) and value:
            return value, key
    for key in LIST_KEYS:
        if key in doc:
            return None, key + ":not_a_list"
    return None, ""


def normalize(beats: List[Any]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]],
                                         bool]:
    """(usable rows, malformed beat findings, marker_dialect_seen).

    A row carries s (start), e (declared end or None), host (host-marked),
    label, index (position in the source list).
    """
    rows: List[Dict[str, Any]] = []
    bad: List[Dict[str, Any]] = []
    marker = False
    for i, beat in enumerate(beats):
        if not isinstance(beat, dict):
            bad.append(_finding("error", "X1", i,
                                "beat %d is not an object" % i))
            continue
        start = None
        for key in START_KEYS:
            if key in beat:
                start = _num(beat.get(key))
                break
        if start is None:
            bad.append(_finding("error", "X1", i,
                                "beat %d has no finite start_s/start" % i,
                                label=_text(beat.get("title")) or
                                _text(beat.get("id"))))
            continue
        end = None
        for key in END_KEYS:
            if key in beat:
                end = _num(beat.get(key))
                break
        if end is None:
            marker = True
        rows.append({"index": i, "s": start, "e": end,
                     "host": is_host_marked(beat),
                     "label": _text(beat.get("title")) or
                     _text(beat.get("id"))})
    return rows, bad, marker


def declared_total(doc: Dict[str, Any]) -> Optional[float]:
    for key in TOTAL_KEYS:
        if key in doc:
            num = _num(doc.get(key))
            if num is not None:
                return num
    return None


def host_end_s(doc: Dict[str, Any]) -> Optional[float]:
    for key in HOST_KEYS:
        if key in doc:
            num = _num(doc.get(key))
            if num is not None:
                return num
    return None


def infer_ends(rows: List[Dict[str, Any]], total: Optional[float]) -> \
        Tuple[List[Optional[float]], bool]:
    """Per-row inferred end + final_end_unknown flag.

    Declared ends are kept verbatim (they are what W183 judges); marker rows take
    the next row's start, and the last marker row takes the declared total.
    """
    ends: List[Optional[float]] = []
    open_tail = False
    for i, row in enumerate(rows):
        if row["e"] is not None:
            ends.append(float(row["e"]))
            continue
        if i + 1 < len(rows):
            ends.append(float(rows[i + 1]["s"]))
        elif total is not None:
            ends.append(float(total))
        else:
            ends.append(None)
            open_tail = True
    return ends, open_tail


def resolve_host(rows: List[Dict[str, Any]], ends: List[Optional[float]],
                 key_end: Optional[float]) -> Tuple[Optional[Dict[str, Any]], str]:
    """(host window | None, source) — source in key/segment/cold_open/none."""
    if key_end is not None:
        return {"start": 0.0, "end": float(key_end)}, "key"
    for i, row in enumerate(rows):
        if row["host"]:
            return {"start": row["s"], "end": ends[i],
                    "index": row["index"], "label": row["label"]}, "segment"
    if rows and rows[0]["s"] > 0.0:
        return {"start": 0.0, "end": float(rows[0]["s"]),
                "index": rows[0]["index"]}, "cold_open"
    return None, "none"


def audit_doc(doc: Dict[str, Any], host_max_s: float = DEFAULT_HOST_MAX_S,
              tol_s: float = DEFAULT_TOL_S) -> Dict[str, Any]:
    """Findings + facts for one parsed timeline document."""
    findings: List[Dict[str, Any]] = []
    beats, why = _beats_of(doc)
    if beats is None:
        findings.append(_finding("error", "X1", -1,
                                 "no non-empty chapters/cues list (%s)" %
                                 (why or "neither key present")))
        return {"findings": findings, "beats": 0, "usable": 0,
                "host_source": "none", "host_end_s": None,
                "host_start_s": None, "marker_dialect": False,
                "total_s": declared_total(doc), "dialect": "malformed",
                "errors": 1, "advisories": 0}

    rows, bad, marker = normalize(beats)
    findings.extend(bad)
    total = declared_total(doc)
    key_end = host_end_s(doc)
    ends, open_tail = infer_ends(rows, total)
    host, source = resolve_host(rows, ends, key_end)

    dialect = "marker" if marker else "pairs"
    if not rows:
        dialect = "malformed"

    if host is None:
        if rows:
            findings.append(_finding("advisory", "A1", rows[0]["index"],
                                     "no host_end_s/intro_s key and no "
                                     "host-marked first beat; presenter window "
                                     "unstated", measured_first_start_s=
                                     round(rows[0]["s"], 6)))
    else:
        start = host["start"]
        end = host["end"]
        index = host.get("index", 0)
        if end is None:
            findings.append(_finding("error", "X1", index,
                                     "host window has no resolvable end"))
        else:
            if end > host_max_s + tol_s:
                findings.append(_finding(
                    "error", "H1", index,
                    "host window ends %.3fs > %.3gs cap by %.3fs (source: %s)"
                    % (end, host_max_s, end - host_max_s, source),
                    host_end_s=round(end, 6), over_s=round(end - host_max_s, 6),
                    source=source))
            if start > tol_s:
                findings.append(_finding(
                    "error", "H2", index,
                    "host window starts %.3fs, not at 0.0 (source: %s)"
                    % (start, source), host_start_s=round(start, 6),
                    source=source))
            if source == "key" and rows:
                first_start = rows[0]["s"]
                if abs(first_start - end) > tol_s:
                    delta = first_start - end
                    findings.append(_finding(
                        "error", "H3", rows[0]["index"],
                        "declared host end %.3fs vs first beat start %.3fs: %s "
                        "%.3fs" % (end, first_start,
                                   "uncovered hole" if delta > 0
                                   else "double-booked run", abs(delta)),
                        host_end_s=round(end, 6),
                        first_start_s=round(first_start, 6),
                        delta_s=round(delta, 6)))
    if marker and rows:
        findings.append(_finding("advisory", "A2", rows[0]["index"],
                                 "start-only marker beats: every end is "
                                 "inferred from the next start"))
    if open_tail:
        findings.append(_finding("advisory", "A3", rows[-1]["index"],
                                 "last beat has no declared total "
                                 "(duration_s/clip_duration_s/max_duration_s), "
                                 "so its end is unverifiable here"))

    errors = sum(1 for f in findings if f["level"] == "error")
    advisories = sum(1 for f in findings if f["level"] == "advisory")
    return {"findings": findings, "beats": len(beats), "usable": len(rows),
            "host_source": source,
            "host_start_s": round(host["start"], 6) if host else None,
            "host_end_s": (round(host["end"], 6)
                           if host and host["end"] is not None else None),
            "marker_dialect": marker, "total_s": total, "dialect": dialect,
            "errors": errors, "advisories": advisories}


def _rel(path: Path, roots: List[Path]) -> str:
    for root in roots:
        try:
            return str(path.relative_to(root))
        except ValueError:
            continue
    return str(path)


def collect_files(roots: List[Path], files: List[Path]) -> Tuple[List[Tuple[Path, bool]], List[str]]:
    """[(path, explicit)], notes."""
    seen: Dict[Path, bool] = {}
    notes: List[str] = []
    for root in roots:
        if not root.is_dir():
            notes.append("root is not a directory: %s" % root)
            continue
        for path in sorted(root.rglob("*.json")):
            if not path.is_file() or ".git" in path.parts:
                continue
            seen.setdefault(path, False)
    for path in files:
        if path.is_file():
            seen[path] = True
        else:
            notes.append("explicit file missing: %s" % path)
    return list(seen.items()), notes


def build(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="intro_timing_cli",
        description="Showcase host-window timing gate (W519, read-only).")
    ap.add_argument("--root", action="append", default=[],
                    help="directory to sweep for *.json (repeatable)")
    ap.add_argument("--files", action="append", nargs="*", default=[],
                    help="explicit timeline JSON (repeatable)")
    ap.add_argument("--host-max-s", type=float, default=DEFAULT_HOST_MAX_S,
                    help="presenter-window cap in seconds (default 6.5)")
    ap.add_argument("--tol-s", type=float, default=DEFAULT_TOL_S,
                    help="comparison tolerance (default 0.001)")
    ap.add_argument("--out", help="write the Markdown report here")
    ap.add_argument("--json-out", help="write the JSON payload here")
    ap.add_argument("--json", action="store_true", help="print JSON payload")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the per-file summary lines")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories move rc as well")
    args = ap.parse_args(argv)

    if args.tol_s < 0:
        sys.stderr.write("intro_timing: --tol-s must be >= 0\n")
        return 2
    if args.host_max_s <= 0:
        sys.stderr.write("intro_timing: --host-max-s must be positive\n")
        return 2

    roots = [Path(r).resolve() for r in args.root]
    explicit: List[Path] = []
    for group in args.files:
        for name in group:
            explicit.append(Path(name).resolve())
    if not roots and not explicit:
        sys.stderr.write("intro_timing: pass --root and/or --files\n")
        return 2

    for probe in roots + explicit + [Path(p).resolve() for p in
                                     ([args.out] if args.out else []) +
                                     ([args.json_out] if args.json_out else [])]:
        text = str(probe)
        for prefix in PROTECTED_PREFIXES:
            if text == prefix or text.startswith(prefix.rstrip("/") + "/"):
                sys.stderr.write("intro_timing: protected tree refused: %s\n"
                                 % text)
                return 3
    for out in (args.out, args.json_out):
        if out:
            target = Path(out).resolve()
            for root in roots:
                if target == root or root in target.parents:
                    sys.stderr.write(
                        "intro_timing: refusing output inside scanned root: "
                        "%s\n" % out)
                    return 2

    pairs, notes = collect_files(roots, explicit)
    if not pairs:
        sys.stderr.write("intro_timing: no JSON sources found (%s)\n"
                         % "; ".join(notes) if notes
                         else "intro_timing: no JSON sources found\n")
        return 2

    entries: List[Dict[str, Any]] = []
    findings: List[Dict[str, Any]] = []
    audited = skipped = 0
    for path, is_explicit in pairs:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            if is_explicit:
                sys.stderr.write("intro_timing: unreadable %s: %s\n"
                                 % (path, exc))
                return 2
            notes.append("skipped (unreadable): %s" % _rel(path, roots))
            skipped += 1
            continue
        rel = _rel(path, roots)
        result = audit_doc(doc if isinstance(doc, dict) else {},
                           args.host_max_s, args.tol_s)
        shaped = isinstance(doc, dict) and any(
            isinstance(doc.get(k), list) and doc.get(k) for k in LIST_KEYS)
        if shaped:
            audited += 1
        elif not is_explicit:
            skipped += 1
            notes.append("skipped (not a timeline): %s" % rel)
            continue
        entries.append({"file": rel, "beats": result["beats"],
                        "usable": result["usable"],
                        "dialect": result["dialect"],
                        "host_source": result["host_source"],
                        "marker_dialect": result["marker_dialect"],
                        "host_start_s": result["host_start_s"],
                        "host_end_s": result["host_end_s"],
                        "total_s": (round(result["total_s"], 6)
                                    if result["total_s"] is not None else None),
                        "errors": result["errors"],
                        "advisories": result["advisories"]})
        for f in result["findings"]:
            findings.append(dict(f, file=rel))

    findings.sort(key=lambda f: (f["file"], LAW_ORDER.index(f["law"]),
                                 f["index"]))
    errors = sum(1 for f in findings if f["level"] == "error")
    advisories = len(findings) - errors
    payload = {
        "schema": SCHEMA,
        "config": {"host_max_s": args.host_max_s, "tol_s": args.tol_s,
                   "strict_advisories": args.strict_advisories,
                   "roots": [str(r) for r in roots]},
        "sources": len(pairs), "audited": audited, "skipped": skipped,
        "entries": sorted(entries, key=lambda e: e["file"]),
        "findings": findings,
        "errors": errors, "advisories": advisories,
        "notes": sorted(set(notes))[:20],
    }
    payload["clean"] = not (errors or (advisories and args.strict_advisories))

    if args.out:
        Path(args.out).write_text(render_md(payload), encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, sort_keys=True, indent=1) + "\n",
            encoding="utf-8")
    if args.json or not (args.out or args.json_out):
        sys.stdout.write(json.dumps(payload, sort_keys=True, indent=1) + "\n")
    if not args.quiet and not args.json:
        for entry in payload["entries"]:
            sys.stdout.write("%s %s beats=%d dialect=%s host=%s -> %dE/%dA\n" % (
                "FIND" if entry["errors"] or entry["advisories"] else "ok  ",
                entry["file"], entry["beats"], entry["dialect"],
                "%s@%s" % (entry["host_source"],
                           "-" if entry["host_end_s"] is None
                           else "%.3f" % entry["host_end_s"]),
                entry["errors"], entry["advisories"]))
    return 0 if payload["clean"] else 1


def render_md(payload: Dict[str, Any]) -> str:
    out = ["# Intro host-window timing audit (W519)", ""]
    cfg = payload["config"]
    out.append("- schema: `%s`" % payload["schema"])
    out.append("- host cap: **%.3gs** (+/-%g s tolerance); strict advisories: "
               "`%s`" % (cfg["host_max_s"], cfg["tol_s"],
                         cfg["strict_advisories"]))
    out.append("- sources swept: %d | timelines audited: %d | skipped: %d" % (
        payload["sources"], payload["audited"], payload["skipped"]))
    out.append("- verdict: **%s** (%d error, %d advisory)" % (
        "clean" if payload["clean"] else "FINDINGS", payload["errors"],
        payload["advisories"]))
    out.append("")
    out.append("## Findings")
    out.append("")
    if not payload["findings"]:
        out.append("No findings.")
        out.append("")
    else:
        out.append("| level | law | file | # | detail |")
        out.append("|---|---|---|---|---|")
        for f in payload["findings"]:
            out.append("| %s | %s %s | `%s` | %s | %s |" % (
                f["level"], f["law"], f["name"], f["file"],
                f["index"], f["detail"].replace("|", "\\|")))
        out.append("")
    out.append("## Timelines")
    out.append("")
    out.append("| file | beats | dialect | host source | host end | total | "
               "E | A |")
    out.append("|---|---|---|---|---|---|---|---|")
    for entry in payload["entries"]:
        out.append("| `%s` | %d | %s | %s | %s | %s | %d | %d |" % (
            entry["file"], entry["beats"], entry["dialect"],
            entry["host_source"],
            "n/a" if entry["host_end_s"] is None
            else "%.3f" % entry["host_end_s"],
            "n/a" if entry["total_s"] is None else "%.3f" % entry["total_s"],
            entry["errors"], entry["advisories"]))
    out.append("")
    if payload["notes"]:
        out.append("## Notes")
        out.append("")
        for note in payload["notes"]:
            out.append("- %s" % note)
        out.append("")
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    return build(argv)


if __name__ == "__main__":
    raise SystemExit(main())
