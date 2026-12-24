#!/usr/bin/env python3
"""caption_cue_overlap_cli.py — caption cue OVERLAP & INVERSION linter (VTT -> MD).

Read-only stdlib CLI. Flags the two caption-timeline defects that make a
WebVTT subtitle track unreadable in the player: a cue that starts before
an earlier cue finished (OVERLAP) and a cue whose end is not strictly
after its start (INVERSION, including zero-length). Sweeps every
**/*.vtt under --root, consolidates into Markdown + JSON, deterministic,
zero clock.

Sibling: ``check_chapter_cue_audit.py`` (W322/W330) is the CHAPTER-track
auditor with gap/duration/monotonicity/budget laws (P1-P6). This linter
is the caption-track pair of laws only (OVL/INV) — a tighter, faster
gate for published subtitle files; the two schemas do not overlap.

Laws (every finding carries MEASURED SECONDS — no boolean-only findings):

  OVL overlap    a cue whose start is strictly before the running max
                 end of any earlier cue overlaps it; the finding carries
                 overlap_s = (max_end - start). Touching chains
                 (start == max_end) are CLEAN (spec-legal caption
                 chaining, e.g. fixtures/transcripts/eval-30s.vtt
                 0->8->16->30).
  INV inverted   end <= start: zero_length when end == start, inverted
                 when end < start; the finding carries signed
                 duration_s = end - start.
  Hdr fail-closed  missing WEBVTT header -> missing_header; zero cues
                 -> zero_cues; a timing line that does not parse ->
                 bad_timing. Findings, not silent skips.

Timestamp law (W3C WebVTT, https://www.w3.org/TR/webvtt1/):
``hh:mm:ss.mmm --> hh:mm:ss.mmm`` with the hours component optional and
1-3 fractional digits (the fraction itself optional, defaulting to
``.000``); SRT-style comma decimals accepted leniently; per-cue settings
after the end timestamp ignored; NOTE/STYLE blocks and optional cue
ids skipped. Cue order = FILE order (no resorting; overlaps are measured
against the running max end, so out-of-order cues still flag).

Exit codes: 0 = clean (sources exist, zero findings), 1 = findings,
2 = InputLaw (root missing / not a dir / zero .vtt sources / a source
that cannot be read).

Payload schema: l3-portfolio/caption-cue-overlap/v1
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/caption-cue-overlap/v1"

# hh:mm:ss.mmm | mm:ss.mmm  (hours optional, fraction 1-3 digits or comma,
# fraction itself optional)
_TS = re.compile(
    r"^(?:(\d+):)?(\d{1,2}):(\d{1,2})(?:[.,](\d{1,3}))?$")


def _parse_ts(text: str):
    """Parse one WebVTT timestamp to float seconds, or None."""
    m = _TS.match(text.strip())
    if m is None:
        return None
    h = int(m.group(1) or 0)
    mi = int(m.group(2))
    s = int(m.group(3))
    frac = m.group(4) or ""
    f = float(frac) / (10 ** len(frac)) if frac else 0.0
    return h * 3600 + mi * 60 + s + f


def _is_block_start(line: str) -> bool:
    low = line.strip().lower()
    return low.startswith("note") or low.startswith("style")


def parse_vtt(text: str):
    """Return (header_ok, cues). cue = dict(id, start_s, end_s, line_no,
    bad_timing). Cues keep FILE order (no resorting)."""
    lines = text.splitlines()
    n = len(lines)
    i = 0
    # header law: the first non-empty line must start with WEBVTT
    # (W3C WebVTT §3.2; trailing text on that line is file description)
    while i < n and not lines[i].strip():
        i += 1
    header_ok = i < n and lines[i].strip().upper().startswith("WEBVTT")
    i += 1
    cues = []
    while i < n:
        line = lines[i]
        stripped = line.strip()
        if not stripped or _is_block_start(line):
            i += 1
            continue
        m = re.match(r"^(.*?)\s*-->\s*(.*)$", stripped)
        if m is None:
            i += 1
            continue
        start_s = _parse_ts(m.group(1))
        end_s = _parse_ts(m.group(2).split()[0] if m.group(2).split() else "")
        if start_s is None or end_s is None:
            cues.append({"id": None, "start_s": None, "end_s": None,
                         "line_no": i + 1, "bad_timing": True})
            i += 1
            continue
        cue_id = m.group(1).strip() or None
        cues.append({"id": cue_id, "start_s": start_s, "end_s": end_s,
                     "line_no": i + 1, "bad_timing": False})
        i += 1
    return header_ok, cues


def lint_file(path: Path) -> dict:
    """Apply OVL/INV + fail-closed laws to one .vtt file."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {"file": str(path), "cues": 0, "findings": [
            {"kind": "unreadable", "seconds": 0.0, "line": 0}],
            "readable": False}
    header_ok, cues = parse_vtt(text)
    findings = []
    if not header_ok:
        findings.append({"kind": "missing_header", "seconds": 0.0, "line": 1})
    good = [c for c in cues if not c["bad_timing"]]
    for c in cues:
        if c["bad_timing"]:
            findings.append({"kind": "bad_timing", "seconds": 0.0,
                             "line": c["line_no"]})
    if cues and not good:
        pass
    elif not cues:
        findings.append({"kind": "zero_cues", "seconds": 0.0, "line": 1})
    running_max_end = None
    for c in good:
        dur = c["end_s"] - c["start_s"]
        if dur <= 0.0:
            findings.append({
                "kind": "zero_length" if dur == 0.0 else "inverted",
                "seconds": dur, "line": c["line_no"]})
        if running_max_end is not None and c["start_s"] < running_max_end:
            findings.append({
                "kind": "overlap",
                "seconds": round(running_max_end - c["start_s"], 6),
                "line": c["line_no"]})
        running_max_end = max(running_max_end or 0.0, c["end_s"])
    findings.sort(key=lambda f: (f["line"], f["kind"]))
    return {"file": str(path), "cues": len(good), "findings": findings,
            "readable": True}


def summarize(paths) -> dict:
    """Lint every source path (file order kept; sorted by path first so
    two sweeps of one tree are byte-identical)."""
    results = [lint_file(p) for p in sorted(paths)]
    return {"schema": SCHEMA, "files": len(results),
            "cues": sum(r["cues"] for r in results),
            "findings": sum(len(r["findings"]) for r in results),
            "results": results}


def _fmt_sec(x: float) -> str:
    return ("%g" % x)


def render_md(summary: dict, title: str) -> str:
    lines = [f"# {title}", "",
             f"Schema `{summary['schema']}` — {summary['files']} file(s), "
             f"{summary['cues']} cue(s), **{summary['findings']} finding(s)**.",
             "",
             "Laws: OVL overlap (start < running max end, measured "
             "overlap_s), INV inverted (end <= start, signed duration_s; "
             "zero_length when equal). Touching chains are clean. "
             "Fail-closed: missing_header / zero_cues / bad_timing / "
             "unreadable.", ""]
    for r in summary["results"]:
        mark = "clean" if not r["findings"] else f"{len(r['findings'])} finding(s)"
        lines.append(f"## {r['file']} — {r['cues']} cue(s): {mark}")
        lines.append("")
        if r["findings"]:
            lines.append("| line | kind | seconds |")
            lines.append("|---:|---|---:|")
            for f in r["findings"]:
                lines.append(f"| {f['line']} | {f['kind']} | "
                             f"{_fmt_sec(f['seconds'])} |")
        else:
            lines.append("_No overlaps, no inversions._")
        lines.append("")
    return "\n".join(lines)


def _inputlaw(msg: str):
    print(f"caption-cue-overlap InputLaw: {msg}", file=sys.stderr)
    return 2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".",
                    help="directory to sweep for **/*.vtt (default: .)")
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--expected-bad", action="append", default=[],
                    help="fnmatch pattern (repeatable); findings on "
                    "matched files are expected and do not affect rc")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.exists():
        return _inputlaw(f"root missing: {root}")
    if not root.is_dir():
        return _inputlaw(f"root not a directory: {root}")
    paths = sorted(root.rglob("*.vtt"))
    if not paths:
        return _inputlaw(f"zero .vtt sources under {root}")

    summary = summarize(paths)
    unexpected = 0
    for r in summary["results"]:
        if not r["readable"]:
            unexpected += len(r["findings"])
            continue
        expected = any(fnmatch.fnmatch(r["file"], pat)
                       or fnmatch.fnmatch(Path(r["file"]).name, pat)
                       for pat in args.expected_bad)
        if not expected:
            unexpected += len(r["findings"])
    rc = 0 if unexpected == 0 else 1

    title = f"Caption cue overlap & inversion sweep — {root}"
    md = render_md(summary, title)
    js = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(js, encoding="utf-8")
    if args.md_out is None and args.json_out is None:
        print(md, end="")
        print()
        print(js, end="")
    print(f"caption-cue-overlap: {summary['files']} file(s), "
          f"{summary['cues']} cue(s), {summary['findings']} finding(s), "
          f"rc={rc}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
