#!/usr/bin/env python3
"""check_chapter_cue_audit.py — WebVTT chapter cue overlap & duration AUDITOR.

W322's ``check_vtt_chapters.py`` is the law VALIDATOR (pass/fail payload
contract). This module is the quantitative AUDITOR: it measures the cue
timeline as interval algebra and reports every gap, overlap, duration and
monotonicity defect IN SECONDS, then renders a human-readable MD audit
(VTT -> MD) plus a machine payload (VTT -> JSON).

Laws (all findings carry measured seconds — no boolean-only findings):

  P1 gap        consecutive cues must chain: a cue whose start is after
                the previous cue's end leaves a GAP; the finding carries
                the exact gap seconds.
  P2 overlap    a cue starting before the running max end OVERLAPS; the
                finding carries the overlap seconds against the previous
                cue. The union-coverage law pins ``covered_s`` as the
                measure of the UNION of cue intervals (overlaps counted
                once), so ``covered_s <= sum(durations)`` whenever any
                overlap exists.
  P3 duration   every cue duration (end - start) must be strictly
                positive; a nonpositive duration reports the SIGNED
                deficit (0.0 for a zero-length cue, negative when the
                end precedes the start).
  P4 monotonic  cue starts (and ends) must be non-decreasing; a cue
                starting before the previous start reports the drift in
                seconds (previous_start - this_start).
  P5 coverage   span = [min start, max end]; covered = union measure;
                total_gap = span - covered. Invariant: for every clean
                chain, covered + total_gap == span (float tolerance).
                Findings are deterministically SORTED (kind, cue, index)
                so two runs on one file are byte-identical.
  P6 budget    every cue duration (end - start) must not exceed the
               chapter budget (default 90.0s, --chapter-budget); the
               budget is INCLUSIVE — exactly the budget is clean; an
               overlong cue reports the EXACT overrun seconds past the
               budget (W331; spec 90-second intro showcase law).

Fail-closed extras (findings, not silent skips): a missing WEBVTT header,
zero cues, and cue blocks whose timing line does not parse.

Timestamp law (W3C WebVTT, https://www.w3.org/TR/webvtt1/):
``hh:mm:ss.mmm --> hh:mm:ss.mmm`` with the hours component optional and
1-3 fractional digits (the fraction itself optional, defaulting to
``.000``); SRT-style comma decimals accepted leniently; per-cue settings
after the end timestamp ignored. Cues are sorted by start time for the
interval algebra; the ORIGINAL file order is preserved in ``cues``.

Payload schema: l3-portfolio/chapter-cue-audit/v1
Exit codes: 0 = clean, 2 = findings (including an unreadable source).

W330 sweep wiring: with NO positional source the CLI becomes a portfolio
SWEEP — every **/*.vtt under --root (default ".") is audited with the same
P1-P6 laws, consolidated into reports/chapter-cue-audit.{md,json} (schema
l3-portfolio/chapter-cue-audit-sweep/v2: per-file sections + totals; rc 0
only when sources exist AND unexpected findings are zero; zero sources =
fail-closed rc 2).
W332 --expected-bad PATTERN (REPEATABLE): fnmatch against each source path
(full path OR basename); findings on matched files are EXPECTED (the
intentional bad.vtt fixture) and do NOT affect the rc; findings on
unmatched files plus top-level findings count as UNEXPECTED -> rc 2 (real
regressions still exit non-zero). The payload carries "expected_bad"
(sorted matched sources) + "unexpected_findings" (the rc law's count).
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/chapter-cue-audit/v1"
FLOAT_TOL = 1e-6
SWEEP_SCHEMA = "l3-portfolio/chapter-cue-audit-sweep/v2"
SWEEP_MD_DEFAULT = "reports/chapter-cue-audit.md"
SWEEP_JSON_DEFAULT = "reports/chapter-cue-audit.json"
CHAPTER_BUDGET_S = 90.0  # W331 chapter budget law: inclusive per-cue ceiling (seconds)

_HEADER = "WEBVTT"
_TS_RE = re.compile(
    r"^(?:(?P<hh>\d{1,2}):)?(?P<mm>\d{1,2}):(?P<ss>\d{1,2})"
    r"(?:[.,](?P<frac>\d{1,3}))?"
    r"\s*-->\s*"
    r"(?:(?P<ehh>\d{1,2}):)?(?P<emm>\d{1,2}):(?P<ess>\d{1,2})"
    r"(?:[.,](?P<efrac>\d{1,3}))?"
)
_TAG_RE = re.compile(r"<[^>]*>")


def _ts_seconds(hh: Optional[str], mm: str, ss: str,
                frac: Optional[str]) -> float:
    """W3C timestamp parts -> seconds (fraction optional, comma-lenient)."""
    value = int(mm or 0) * 60 + int(ss)
    if hh:
        value += int(hh) * 3600
    if frac:
        value += int(frac) / (10 ** len(frac))
    return float(value)


def parse_vtt(text: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Parse WebVTT into (cues, findings); every law is fail-closed.

    Cue dicts keep file order and carry: index, start_s, end_s, title.
    """
    findings: List[Dict[str, Any]] = []
    cues: List[Dict[str, Any]] = []
    lines = text.splitlines()

    if not lines or not lines[0].strip().startswith(_HEADER):
        findings.append({"kind": "missing_header", "cue": -1, "detail":
                         "file does not start with a WEBVTT header"})
        return cues, findings

    blocks: List[List[str]] = []
    current: List[str] = []
    for line in lines[1:]:
        if line.strip() == "":
            if current:
                blocks.append(current)
                current = []
            continue
        current.append(line)
    if current:
        blocks.append(current)

    for block in blocks:
        timing_idx = -1
        for i, line in enumerate(block):
            if "-->" in line:
                timing_idx = i
                break
        if timing_idx < 0:
            findings.append({"kind": "malformed_cue", "cue": len(cues),
                             "detail": "no timing line in cue block"})
            continue
        timing = block[timing_idx]
        m = _TS_RE.match(timing.strip())
        if m is None:
            findings.append({"kind": "malformed_cue", "cue": len(cues),
                             "detail": "timing line does not parse: "
                                       + timing.strip()[:60]})
            continue
        g = m.groupdict()
        start = _ts_seconds(g["hh"], g["mm"], g["ss"], g["frac"])
        end = _ts_seconds(g["ehh"], g["emm"], g["ess"], g["efrac"])
        title_lines = block[timing_idx + 1:]
        title = ""
        for tl in title_lines:
            stripped = _TAG_RE.sub("", tl).strip()
            if stripped:
                title = stripped
                break
        cues.append({"index": len(cues), "start_s": start, "end_s": end,
                     "title": title})

    if not cues and not any(f["kind"] == "missing_header" for f in findings):
        findings.append({"kind": "no_cues", "cue": -1,
                         "detail": "header present but zero cue blocks"})
    return cues, findings


def _union_seconds(intervals: List[Tuple[float, float]]) -> float:
    """Lebesgue measure of the union of [start, end) intervals."""
    merged: List[List[float]] = []
    for s, e in sorted(intervals):
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return sum(e - s for s, e in merged)


def audit_cues(cues: List[Dict[str, Any]],
              budget: float = CHAPTER_BUDGET_S) -> List[Dict[str, Any]]:
    """P1-P4 interval-algebra + P6 chapter-budget findings over the cues
    (file order kept)."""
    findings: List[Dict[str, Any]] = []
    if not cues:
        return findings

    ordered = sorted(cues, key=lambda c: (c["start_s"], c["index"]))

    # P3: duration per cue (file order, exact seconds).
    for cue in cues:
        deficit = cue["end_s"] - cue["start_s"]
        if deficit <= 0.0:
            findings.append({"kind": "nonpositive_duration", "cue": cue["index"],
                             "seconds": round(deficit, 6),
                             "detail": "duration end-start <= 0"})

    # P4: monotonic starts AND ends in FILE order — the file is the
    # timeline the author wrote; sorted-order starts are monotonic by
    # construction, so drift must be measured against the previous cue
    # in file order.
    for i in range(1, len(cues)):
        prev, cue = cues[i - 1], cues[i]
        if cue["start_s"] < prev["start_s"] - FLOAT_TOL:
            findings.append({"kind": "non_monotonic_cue", "cue": cue["index"],
                             "seconds": round(prev["start_s"] - cue["start_s"], 6),
                             "detail": "start precedes the previous cue start"})
        if cue["end_s"] < prev["end_s"] - FLOAT_TOL:
            findings.append({"kind": "non_monotonic_end", "cue": cue["index"],
                             "seconds": round(prev["end_s"] - cue["end_s"], 6),
                             "detail": "end precedes the previous cue end"})

    # P6 (W331): per-cue duration vs the chapter budget law — the
    # budget is INCLUSIVE (exactly 90.0s is clean); overruns report
    # the exact seconds past the budget.
    for cue in cues:
        dur = cue["end_s"] - cue["start_s"]
        if dur > budget + FLOAT_TOL:
            findings.append({"kind": "chapter_budget_overrun",
                             "cue": cue["index"],
                             "seconds": round(dur - budget, 6),
                             "detail": "duration %.3fs exceeds the %.3fs chapter budget"
                                       % (dur, budget)})

    # P1/P2: gap + overlap over the chained sorted order.
    running_max_end = ordered[0]["end_s"]
    prev = ordered[0]
    for cue in ordered[1:]:
        if cue["start_s"] > running_max_end + FLOAT_TOL:
            findings.append({"kind": "chapter_gap", "cue": cue["index"],
                             "seconds": round(cue["start_s"] - running_max_end, 6),
                             "detail": "start after previous chain end"})
        if cue["start_s"] < prev["end_s"] - FLOAT_TOL:
            findings.append({"kind": "cue_overlap", "cue": cue["index"],
                             "seconds": round(prev["end_s"] - cue["start_s"], 6),
                             "detail": "start before previous cue end"})
        running_max_end = max(running_max_end, cue["end_s"])
        prev = cue

    findings.sort(key=lambda f: (f["kind"], f["cue"],
                                 f.get("seconds", 0.0)))
    return findings


def summarize(source: str,
              cues: List[Dict[str, Any]],
              findings: List[Dict[str, Any]]) -> Dict[str, Any]:
    """P5 coverage algebra + duration statistics (measured seconds)."""
    if not cues:
        return {"cue_count": 0, "span_s": 0.0, "covered_s": 0.0,
                "coverage_pct": 0.0, "total_gap_s": 0.0,
                "duration_min_s": 0.0, "duration_max_s": 0.0,
                "duration_mean_s": 0.0, "overlap_total_s": 0.0,
                "sum_durations_s": 0.0}
    starts = [c["start_s"] for c in cues]
    ends = [c["end_s"] for c in cues]
    span_lo, span_hi = min(starts), max(ends)
    span = span_hi - span_lo
    covered = _union_seconds([(c["start_s"], c["end_s"]) for c in cues])
    durations = [c["end_s"] - c["start_s"] for c in cues]
    overlap_total = sum(f["seconds"] for f in findings
                        if f["kind"] == "cue_overlap")
    gap_total = span - covered
    return {
        "cue_count": len(cues),
        "span_s": round(span, 6),
        "covered_s": round(covered, 6),
        "coverage_pct": round(100.0 * covered / span, 6) if span > 0 else 0.0,
        "total_gap_s": round(gap_total, 6),
        "duration_min_s": round(min(durations), 6),
        "duration_max_s": round(max(durations), 6),
        "duration_mean_s": round(sum(durations) / len(durations), 6),
        "overlap_total_s": round(float(overlap_total), 6),
        "sum_durations_s": round(sum(durations), 6),
    }


def build_payload(source: str, text: str,
                  budget: float = CHAPTER_BUDGET_S) -> Dict[str, Any]:
    cues, parse_findings = parse_vtt(text)
    law_findings = audit_cues(cues, budget)
    findings = parse_findings + law_findings
    findings.sort(key=lambda f: (f["kind"], f["cue"], f.get("seconds", 0.0)))
    return {
        "schema": SCHEMA,
        "source": source,
        "clean": not findings,
        "findings": findings,
        "summary": summarize(source, cues, law_findings),
        "cues": [{"index": c["index"], "start_s": c["start_s"],
                  "end_s": c["end_s"],
                  "duration_s": round(c["end_s"] - c["start_s"], 6),
                  "title": c["title"]} for c in cues],
    }


def discover_vtt_sources(root: Path) -> List[Path]:
    """W330 sweep law: every **/*.vtt under root, .git excluded, sorted."""
    return sorted(p for p in root.rglob("*.vtt")
                  if ".git" not in p.relative_to(root).parts)


def audit_source(src: Path,
                 budget: float = CHAPTER_BUDGET_S) -> Dict[str, Any]:
    """One source -> one payload; unreadable files fail closed."""
    try:
        text = src.read_text(encoding="utf-8")
    except OSError as exc:
        return {"schema": SCHEMA, "source": str(src), "clean": False,
                "findings": [{"kind": "source_unreadable", "cue": -1,
                              "detail": str(exc)[:120]}],
                "summary": summarize(str(src), [], []), "cues": []}
    return build_payload(str(src), text, budget)


def _demote_headings(md: str) -> str:
    """Per-file MD -> sweep subsection (# -> ##, ## -> ###)."""
    out: List[str] = []
    for line in md.splitlines():
        if line.startswith("## "):
            out.append("### " + line[3:])
        elif line.startswith("# "):
            out.append("## " + line[2:])
        else:
            out.append(line)
    return "\n".join(out)


def _is_expected_bad(source: str, patterns: List[str]) -> bool:
    """W332: fnmatch the FULL source path or its basename against patterns."""
    if not patterns:
        return False
    base = Path(source).name
    return any(fnmatch.fnmatch(source, p) or fnmatch.fnmatch(base, p)
               for p in patterns)


def build_sweep_payload(root: Path,
                        sources: List[Path],
                        budget: float = CHAPTER_BUDGET_S,
                        expected_bad: Optional[List[str]] = None) -> Dict[str, Any]:
    files = [audit_source(s, budget) for s in sources]
    pats = expected_bad or []
    expected_sources = sorted(f["source"] for f in files
                              if _is_expected_bad(f["source"], pats))
    unexpected = sum(len(f["findings"]) for f in files
                     if not _is_expected_bad(f["source"], pats))
    top: List[Dict[str, Any]] = []
    if not sources:
        top.append({"kind": "no_vtt_sources", "cue": -1,
                    "detail": "sweep root holds zero *.vtt files"})
    return {
        "schema": SWEEP_SCHEMA,
        "mode": "sweep",
        "root": str(root),
        "n_files": len(files),
        "n_clean": sum(1 for f in files if f["clean"]),
        "n_findings": sum(len(f["findings"]) for f in files) + len(top),
        "total_cues": sum(f["summary"]["cue_count"] for f in files),
        "expected_bad": expected_sources,
        "unexpected_findings": unexpected + len(top),
        "findings": top,
        "files": files,
    }


def render_sweep_md(payload: Dict[str, Any]) -> str:
    """Sweep MD: totals header + one demoted section per source."""
    out: List[str] = []
    out.append("# Chapter cue audit sweep — %s" % payload["root"])
    out.append("")
    out.append("- Schema: %s" % payload["schema"])
    out.append("- Files: %d | clean: %d | findings: %d | cues: %d" %
               (payload["n_files"], payload["n_clean"],
                payload["n_findings"], payload["total_cues"]))
    if payload.get("expected_bad"):
        out.append("- Expected-bad: %s | unexpected findings: %d" %
                   (", ".join(payload["expected_bad"]),
                    payload["unexpected_findings"]))
    for f in payload["findings"]:
        out.append("- **%s** — %s" % (f["kind"], f.get("detail", "")))
    out.append("")
    for f in payload["files"]:
        out.append(_demote_headings(render_md(f)))
        out.append("")
    return "\n".join(out)


def render_md(payload: Dict[str, Any]) -> str:
    """VTT -> MD: the human-readable audit surface."""
    s = payload["summary"]
    out: List[str] = []
    out.append("# Chapter cue audit — %s" % payload["source"])
    out.append("")
    out.append("- Schema: %s" % payload["schema"])
    out.append("- Result: %s" % ("CLEAN" if payload["clean"]
                                 else "%d findings" % len(payload["findings"])))
    out.append("- Cues: %d | span: %.3fs | covered (union): %.3fs "
               "(%.2f%%) | gaps: %.3fs" %
               (s["cue_count"], s["span_s"], s["covered_s"],
                s["coverage_pct"], s["total_gap_s"]))
    if s["cue_count"]:
        out.append("- Durations: min %.3fs / max %.3fs / mean %.3fs | "
                   "overlap total: %.3fs | sum-of-durations: %.3fs" %
                   (s["duration_min_s"], s["duration_max_s"],
                    s["duration_mean_s"], s["overlap_total_s"],
                    s["sum_durations_s"]))
    out.append("")
    out.append("## Cue timeline")
    out.append("")
    out.append("| # | start (s) | end (s) | duration (s) | title |")
    out.append("|---|-----------|---------|--------------|-------|")
    for c in payload["cues"]:
        out.append("| %d | %.3f | %.3f | %.3f | %s |" %
                   (c["index"], c["start_s"], c["end_s"], c["duration_s"],
                    c["title"].replace("|", "\\|")))
    out.append("")
    out.append("## Findings")
    out.append("")
    if not payload["findings"]:
        out.append("(none — timeline chains clean)")
    else:
        for f in payload["findings"]:
            sec = (" %.3fs" % f["seconds"]) if "seconds" in f else ""
            out.append("- **%s** @ cue %d%s — %s" %
                       (f["kind"], f["cue"], sec, f.get("detail", "")))
    out.append("")
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="WebVTT chapter cue overlap & duration auditor "
                    "(VTT -> MD + JSON); no positional source = portfolio sweep.")
    ap.add_argument("vtt", nargs="?", default=None,
                    help="path to the .vtt source (omit to sweep --root)")
    ap.add_argument("--root", default=".",
                    help="sweep root when no source is given (default: .)")
    ap.add_argument("--md", default=None,
                    help="write the MD audit here (default: stdout; sweep: "
                         "reports/chapter-cue-audit.md)")
    ap.add_argument("--json", dest="json_out", default=None,
                    help="write the JSON payload here (sweep: "
                         "reports/chapter-cue-audit.json)")
    ap.add_argument("--chapter-budget", type=float,
                    default=CHAPTER_BUDGET_S,
                    help="per-cue duration budget in seconds (default "
                         "90.0; inclusive — exactly the budget is clean)")
    ap.add_argument("--expected-bad", action="append", default=None,
                    dest="expected_bad", metavar="PATTERN",
                    help="fnmatch pattern (repeatable): findings on matched "
                         "source files are expected (intentional bad "
                         "fixtures) and do not affect the sweep rc")
    args = ap.parse_args(argv)

    if args.vtt is None:
        # W330 sweep: every **/*.vtt under --root, consolidated reports.
        root = Path(args.root)
        sources = discover_vtt_sources(root)
        payload = build_sweep_payload(root, sources, args.chapter_budget,
                                      args.expected_bad)
        md = render_sweep_md(payload)
        md_path = Path(args.md) if args.md else root / SWEEP_MD_DEFAULT
        json_path = (Path(args.json_out) if args.json_out
                     else root / SWEEP_JSON_DEFAULT)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(md, encoding="utf-8")
        json_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        return 0 if (sources and payload["unexpected_findings"] == 0) else 2

    payload = audit_source(Path(args.vtt), args.chapter_budget)
    md = render_md(payload)
    if args.md:
        Path(args.md).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
    if not args.md:
        sys.stdout.write(md)
    return 0 if payload["clean"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
