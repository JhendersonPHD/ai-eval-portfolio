#!/usr/bin/env python3
"""FT5 W363 — portfolio case-study metric consistency checker CLI (MD -> MD).

Cross-checks the synthetic summary statistics of a Markdown case study
against the figures in its body prose: every unique numeric stat claimed
in a "summary" section (any ATX heading whose text contains "summary",
case-insensitive — the portfolio convention is "## Executive Summary")
must reappear, value- and unit-consistently, in the body prose outside
the summary sections. Fenced code blocks are not prose and never count
on either side.

Laws (schema l3-portfolio/metric-consistency/v1):
  S1 summary_section_missing  no heading containing "summary" — nothing
                              to cross-check (major, rc 1)
  S2 stat_not_in_body         a unique summary stat value appears nowhere
                              in the body prose (major, rc 1)
  U1 unit_mismatch            the value appears in the body but never
                              with the stat's unit (summary "72.0 pp"
                              vs body "72.0%") (major, rc 1)
  A1 summary_without_numbers  advisory (rc-neutral): summary sections
                              exist but carry no numeric stats

Number law:
  - token: optional +/- sign, digits with optional thousands commas,
    optional decimal part; a leading word char or "." blocks the match
    (protects versions and in-word decimals such as v1.5.17).
  - units normalized: %/percent -> pct; pp/"percentage points" -> pp;
    x/× -> mult; ms/min/s/units kept as-is; absent unit -> None.
  - the sign stays in the value ("+40.34 pp" and "40.34 pp" are the
    same stat; first occurrence wins for display and dedup).
  - a unitless summary stat matches ANY body occurrence of the value;
    a stat carrying a unit matches only that unit in the body (else U1).
  - stats dedup on (value, unit); findings dedup on (law, line, stat,
    detail) and sort deterministically.

Citations (live, 2026-12-23):
  - studocu.com/row/document/foundation-university/software-engineering/
    how-to-write-a-good-technical-report/106376222 — the executive
    summary outlines the major findings of the report; the findings live
    in the body, so summary figures must agree with them.
  - examples.com/business/technical-report-writing-samples-pdf.html —
    technical report structure: summary up front, results argued below.
  - uic-library.github.io/RMarkdown/07-code-chunks-2/index.html —
    summary statistics are discussed in the manuscript prose, not in
    code chunks (hence fenced blocks excluded).

Exit codes: 0 clean, 1 findings, 2 usage/IO (fail-closed). NO CLOCK.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
REPORTS_DIR = REPO_ROOT / "reports"

SCHEMA = "l3-portfolio/metric-consistency/v1"

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_FENCE_RE = re.compile(r"^\s*(?:```|~~~)")
_NUM_RE = re.compile(
    r"(?<![\w.])([+-]?\d[\d,]*(?:\.\d+)?)"
    r"(?:\s*(%|percent|pp|percentage\s+points|[×x]|ms|min|s|units)(?!\w))?"
)

_UNIT_MAP = {
    "%": "pct",
    "percent": "pct",
    "pp": "pp",
    "percentage points": "pp",
    "×": "mult",
    "x": "mult",
    "ms": "ms",
    "min": "min",
    "s": "s",
    "units": "units",
}


def _norm_unit(raw):
    """Normalized unit key or None."""
    if not raw:
        return None
    return _UNIT_MAP.get(re.sub(r"\s+", " ", raw).lower())


def _scan(text):
    """Split the document into summary-section lines and body lines.

    Returns (spans, non_fence, lines): spans = [(start, end_exclusive)]
    1-based line ranges of every heading containing "summary";
    non_fence = [(lineno, line)] for every line outside fenced code
    blocks; lines = text.splitlines(). Fenced blocks and their fence
    markers belong to neither side.
    """
    lines = text.splitlines()
    in_fence = False
    non_fence = []
    headings = []  # (lineno, level, text)
    for i, ln in enumerate(lines, 1):
        if _FENCE_RE.match(ln):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        non_fence.append((i, ln))
        m = _HEADING_RE.match(ln)
        if m:
            headings.append((i, len(m.group(1)), m.group(2)))

    spans = []
    for idx, (hl, lvl, htext) in enumerate(headings):
        if "summary" not in htext.lower():
            continue
        end = len(lines) + 1
        for (nl, nvl, _nt) in headings[idx + 1:]:
            if nvl <= lvl:
                end = nl
                break
        spans.append((hl, end))
    return spans, non_fence, lines


def _extract(lines_subset):
    """[(value, unit, lineno, display)] in first-occurrence order."""
    out = []
    for (lineno, ln) in lines_subset:
        for m in _NUM_RE.finditer(ln):
            raw = m.group(1)
            unit = _norm_unit(m.group(2))
            value = float(raw.replace(",", ""))
            display = re.sub(r"\s+", " ", m.group(0))
            out.append((value, unit, lineno, display))
    return out


def _dedup_sorted(items):
    seen = set()
    out = []
    for it in sorted(items, key=lambda d: (d["law"], d["line"],
                                           d["stat"], d["detail"])):
        key = (it["law"], it["line"], it["stat"], it["detail"])
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out


def check(text: str) -> dict:
    spans, non_fence, _lines = _scan(text)
    by_line = {n: l for (n, l) in non_fence}
    summary_subset = [(n, by_line[n]) for n in sorted(by_line)
                      if any(a <= n < b for (a, b) in spans)]
    body_subset = [(n, by_line[n]) for n in sorted(by_line)
                   if not any(a <= n < b for (a, b) in spans)]

    stats = _extract(summary_subset)
    unique = {}
    for (value, unit, lineno, display) in stats:
        unique.setdefault((value, unit), (lineno, display))

    body_idx = {}
    for (value, unit, _lineno, _display) in _extract(body_subset):
        body_idx.setdefault(value, set()).add(unit)

    findings = []
    advisories = []
    matched = missing = umism = 0

    for (value, unit), (lineno, display) in unique.items():
        if value not in body_idx:
            missing += 1
            findings.append({
                "law": "stat_not_in_body",
                "line": lineno,
                "stat": display,
                "detail": ("summary stat %s appears nowhere in the body "
                           "prose" % display),
            })
            continue
        units = body_idx[value]
        if unit is not None and unit not in units:
            umism += 1
            found = ", ".join("(unitless)" if u is None else u
                              for u in sorted(units, key=str))
            findings.append({
                "law": "unit_mismatch",
                "line": lineno,
                "stat": display,
                "detail": ("summary stat %s carries unit %r but the body "
                           "writes the value as %s" % (display, unit,
                                                       found)),
            })
            continue
        matched += 1

    if not spans:
        findings.append({
            "law": "summary_section_missing",
            "line": 0,
            "stat": "",
            "detail": ("no heading containing 'summary'; nothing to "
                       "cross-check"),
        })
    elif not unique:
        advisories.append({
            "law": "summary_without_numbers",
            "line": spans[0][0],
            "stat": "",
            "detail": ("summary section(s) present but carrying zero "
                       "numeric stats"),
        })

    findings = _dedup_sorted(findings)
    advisories = _dedup_sorted(advisories)

    by_law = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    by_code = {}
    for a in advisories:
        by_code[a["law"]] = by_code.get(a["law"], 0) + 1

    return {
        "schema": SCHEMA,
        "census": {
            "summary_sections": len(spans),
            "summary_stats": len(unique),
            "stats_matched": matched,
            "stats_missing": missing,
            "unit_mismatches": umism,
            "body_numbers": len(body_idx),
        },
        "findings": findings,
        "advisories": advisories,
        "by_law": by_law,
        "by_code": by_code,
        "rc": 1 if findings else 0,
    }


def render_md(result: dict, source: str) -> str:
    c = result["census"]
    out = [
        "# Metric consistency audit",
        "",
        "- Source: %s" % source,
        "- Schema: %s" % result["schema"],
        "- Census: summary_sections=%d, summary_stats=%d, stats_matched=%d,"
        " stats_missing=%d, unit_mismatches=%d, body_numbers=%d"
        % (c["summary_sections"], c["summary_stats"], c["stats_matched"],
           c["stats_missing"], c["unit_mismatches"], c["body_numbers"]),
        "",
        "## Findings (laws)",
        "",
    ]
    if result["findings"]:
        out.extend("- %s @ L%d%s: %s"
                   % (f["law"], f["line"],
                      (" stat %s" % f["stat"]) if f["stat"] else "",
                      f["detail"])
                   for f in result["findings"])
    else:
        out.append("- none")
    out.extend(["", "## Advisories (rc-neutral)", ""])
    if result["advisories"]:
        out.extend("- %s @ L%d%s: %s"
                   % (a["law"], a["line"],
                      (" stat %s" % a["stat"]) if a["stat"] else "",
                      a["detail"])
                   for a in result["advisories"])
    else:
        out.append("- none")
    out.append("")
    out.append("Verdict: %d finding(s), %d advisory(ies) - rc %d"
               % (len(result["findings"]), len(result["advisories"]),
                  result["rc"]))
    out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="check_metric_consistency.py",
        description="Cross-check summary stats vs body prose figures in "
                    "Markdown case studies (MD -> MD).")
    ap.add_argument("md_file", help="Markdown case study to audit")
    ap.add_argument("--json", action="store_true",
                    help="print the full result as JSON on stdout")
    ap.add_argument("--md", action="store_true",
                    help="write reports/metric-consistency-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary on stdout")
    args = ap.parse_args(argv)

    try:
        text = Path(args.md_file).read_text(encoding="utf-8")
    except OSError as exc:
        print("check_metric_consistency: %s" % exc, file=sys.stderr)
        return 2

    result = check(text)

    if args.md:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        (REPORTS_DIR / "metric-consistency-audit.md").write_text(
            render_md(result, args.md_file), encoding="utf-8")
        (REPORTS_DIR / "metric-consistency-audit.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(result, indent=2))
    elif not args.quiet:
        c = result["census"]
        print("sections=%d stats=%d matched=%d missing=%d unit_mismatch=%d "
              "body_numbers=%d findings=%d advisories=%d"
              % (c["summary_sections"], c["summary_stats"],
                 c["stats_matched"], c["stats_missing"],
                 c["unit_mismatches"], c["body_numbers"],
                 len(result["findings"]), len(result["advisories"])))
        for f in result["findings"][:40]:
            print("  %s @ L%d%s: %s"
                  % (f["law"], f["line"],
                     (" stat %s" % f["stat"]) if f["stat"] else "",
                     f["detail"]))
        for a in result["advisories"][:40]:
            print("  (advisory) %s @ L%d%s: %s"
                  % (a["law"], a["line"],
                     (" stat %s" % a["stat"]) if a["stat"] else "",
                     a["detail"]))

    return result["rc"]


if __name__ == "__main__":
    raise SystemExit(main())