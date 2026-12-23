#!/usr/bin/env python3
"""W216 — portfolio font-subset byte-budget reporter CLI (CSV -> MD).

Reads a build manifest CSV of font assets (one row per emitted font file) and
flags (a) oversized WOFF2/TTF files, (b) redundant static weights per family,
and (c) legacy-format / wide-subset waste.  Output is Markdown (or JSON).
Pure stdlib (csv, argparse), deterministic: no clock, no network, no dogfood
paths — the example fixture names fonts.example.com and synthetic families only.

Input schema (header REQUIRED, exact column names, order free):

    page,font_family,weight,style,format,bytes,unicode_ranges,variable,preload

  page            route/page key, e.g. ``home``          (required, non-empty)
  font_family     family name, e.g. ``Inter``            (required, non-empty)
  weight          100..900                               (required, integer)
  style           ``normal`` | ``italic``                (required)
  format          ``woff2`` | ``woff`` | ``ttf`` | ``otf`` (required)
  bytes           file size in bytes                     (required, integer >=0)
  unicode_ranges  ``;``-separated subset tags, e.g. ``latin;latin-ext``
                  (optional; empty = whole font, no subsetting declared)
  variable        ``yes`` | ``no``                       (optional; default no)
  preload         ``yes`` | ``no``                       (optional; default no)

Laws (findings; any finding bumps the exit code to 1):
  F1 font_file_over_budget          HIGH
     One file over ``--max-file-bytes`` (default 100000).  A Latin-subset
     Inter variable WOFF2 measures ~35 KB, so 100 KB is already generous;
     over it the file is carrying glyphs or weight-axis data the page does not
     render.  Source: botmonster.com pyftsubset walk-through (310 KB -> ~35 KB,
     an 89% reduction from one command).
  F2 page_font_total_over_budget    HIGH
     A page's summed font bytes over ``--max-page-bytes`` (default 300000).
     Four unsubsetted static weights (Regular/Medium/SemiBold/Bold) total
     ~340 KB, so 300 KB is the "four weights, no subsetting" cost line.
  F3 redundant_static_weights       HIGH
     More than ``--max-weights`` (default 4) distinct (weight, style) pairs
     for one non-variable family on one page.  Each extra weight is another
     file and another round trip; a variable font replaces the whole stack.
     Sources: adamforrester/knowledge-base 23-typography-tokenisation ("a
     single variable WOFF2 replaces 10+ static weights"), botmonster.com
     (variable wght+opsz ~310 KB < four statics ~340 KB).
  F4 legacy_format_without_woff2    MEDIUM
     A (page, family, weight, style) group served only as woff/otf/ttf with no
     woff2 sibling.  WOFF2 is the recommended primary format for 2026 and is
     typically ~40-50% smaller than the TTF for the same glyphs.
     Sources: webfontgenerator.dev 2026 FAQ, lucky.graphics @font-face mastery.
  F5 unsubsetted_wide_unicode_range MEDIUM
     A row declaring more than ``--max-unicode-ranges`` (default 3) subset
     tags, or declaring none at all while exceeding half the file budget.  The
     published pattern is one file per script (latin ~35 KB, cyrillic ~12 KB,
     greek ~8 KB) selected by the CSS ``unicode-range`` descriptor.
  F6 duplicate_font_row             MEDIUM
     The exact same (page, family, weight, style, format, bytes) row twice:
     the same asset emitted or counted twice, which double-counts the budget.
  F7 variable_font_weight_rows      LOW
     A ``variable=yes`` family listing more than one weight row: the wght axis
     already lives inside the file, so the extra rows are redundant declarations.

Advisory (rc-neutral):
  A1 family_name_normalization_variants
     Families that collide after ``strip().casefold()`` but differ in raw text
     ("Inter" vs "inter ").  Hygiene only — but it splits the per-family
     weight census that F3 counts, so fix it before trusting F3.

Schema: l3-portfolio/font-subset-budget/v1.
Exit codes: 0 = clean, 1 = findings present, 2 = usage / IO error.

Searches (tier-1 cached router, 2026-12-23):
  1. botmonster.com/web-dev/variable-fonts-subsetting-web-performance/ —
     fetched 15,372 chars: pyftsubset 310 KB -> ~35 KB (89%); 70-85% payload
     cut; four statics ~340 KB vs one variable ~310 KB; per-script subsets
     latin 35 KB / cyrillic 12 KB / greek 8 KB; font-synthesis-weight 2026.
  2. github.com/adamforrester/knowledge-base blob 23-typography-tokenisation —
     "A single variable WOFF2 file replaces 10+ static [weights]".
  3. webfontgenerator.dev — "WOFF2 is the recommended primary format" (2026).
  4. lucky.graphics/learn/modern-font-face-mastery-2026/ — 2026 format
     landscape; EOT and SVG fonts dead, variable fonts detected in any container.
  5. wuxwebtools.com/en/blog/web-fonts-are-still-the-easiest-performance-win —
     typical production site loads six to ten font files.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from collections import defaultdict
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
REPORTS_DIR = REPO_ROOT / "reports"

SCHEMA = "l3-portfolio/font-subset-budget/v1"
TOOL_NAME = "font_subset_budget.py"

COLUMNS = ("page", "font_family", "weight", "style", "format", "bytes",
           "unicode_ranges", "variable", "preload")
REQUIRED = ("page", "font_family", "weight", "style", "format", "bytes")

FORMATS = frozenset({"woff2", "woff", "ttf", "otf"})
STYLES = frozenset({"normal", "italic"})
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}

DEFAULT_MAX_FILE_BYTES = 100_000
DEFAULT_MAX_PAGE_BYTES = 300_000
DEFAULT_MAX_WEIGHTS = 4
DEFAULT_MAX_UNICODE_RANGES = 3


class Usage(Exception):
    """Bad input: missing file, bad header, unparseable cell."""


def _flag(value, default="no"):
    v = (value or "").strip().casefold()
    if v in ("yes", "y", "true", "1"):
        return "yes"
    if v in ("no", "n", "false", "0", ""):
        return default if default else "no"
    return v


def _int(value, column, lineno):
    raw = (value or "").strip()
    if not raw:
        raise Usage("row %d: column %r is empty (integer required)" % (lineno, column))
    try:
        n = int(raw)
    except ValueError:
        raise Usage("row %d: column %r is not an integer: %r" % (lineno, column, raw))
    if n < 0:
        raise Usage("row %d: column %r is negative: %d" % (lineno, column, n))
    return n


def load_rows(text):
    """CSV text -> list of normalised row dicts.  Raises Usage on bad input."""
    if text.lstrip().startswith("{"):
        raise Usage("input looks like JSON; this tool reads a CSV build manifest")
    rdr = csv.reader(io.StringIO(text.lstrip("\ufeff")))
    rows, header, seen_header = [], None, False
    for lineno, raw in enumerate(rdr, start=1):
        if not any(cell.strip() for cell in raw):
            continue
        cells = [c.strip() for c in raw]
        if not seen_header:
            lower = [c.casefold() for c in cells]
            missing = [c for c in REQUIRED if c not in lower]
            if missing:
                raise Usage("header is missing required column(s): %s" % ", ".join(missing))
            index = {name: lower.index(name) for name in COLUMNS if name in lower}
            header = cells
            seen_header = True
            continue
        def cell(name):
            i = index.get(name)
            return cells[i] if i is not None and i < len(cells) else ""
        page = cell("page")
        family = cell("font_family")
        if not page or not family:
            raise Usage("row %d: 'page' and 'font_family' are both required" % lineno)
        weight = _int(cell("weight"), "weight", lineno)
        if not 100 <= weight <= 900:
            raise Usage("row %d: weight %d outside 100..900" % (lineno, weight))
        style = cell("style").casefold() or "normal"
        if style not in STYLES:
            raise Usage("row %d: style must be normal|italic, got %r" % (lineno, style))
        fmt = cell("format").casefold()
        if fmt not in FORMATS:
            raise Usage("row %d: format must be one of %s, got %r"
                        % (lineno, "|".join(sorted(FORMATS)), cell("format")))
        ranges = tuple(sorted({r.strip().casefold() for r in cell("unicode_ranges").split(";")
                               if r.strip()}))
        rows.append({
            "lineno": lineno,
            "page": page,
            "font_family": family,
            "family_key": family.strip().casefold(),
            "weight": weight,
            "style": style,
            "format": fmt,
            "bytes": _int(cell("bytes"), "bytes", lineno),
            "unicode_ranges": ranges,
            "variable": _flag(cell("variable")),
            "preload": _flag(cell("preload")),
        })
    if not seen_header:
        raise Usage("manifest has a header row but no data rows")
    if not rows:
        raise Usage("manifest %s has no data rows" % ", ".join(header or COLUMNS))
    return rows


def _sev_findings(findings):
    return sorted(findings, key=lambda f: (SEVERITY_ORDER.get(f["severity"], 9),
                                           f["law"], f["page"], f["font_family"],
                                           f["weight"], f["detail"]))


def audit(rows, max_file_bytes=DEFAULT_MAX_FILE_BYTES,
          max_page_bytes=DEFAULT_MAX_PAGE_BYTES,
          max_weights=DEFAULT_MAX_WEIGHTS,
          max_unicode_ranges=DEFAULT_MAX_UNICODE_RANGES):
    """Run the seven laws + one advisory.  Returns the result dict."""
    findings, advisories = [], []

    def add(severity, law, page, family, weight, detail, **extra):
        f = {"severity": severity, "law": law, "page": page,
             "font_family": family, "weight": weight, "detail": detail}
        f.update(extra)
        findings.append(f)

    # F1 oversized file -------------------------------------------------
    for r in rows:
        if r["bytes"] > max_file_bytes:
            add("high", "F1", r["page"], r["font_family"], r["weight"],
                "%s %d %s %s is %d B, %d B over the %d B per-file budget"
                % (r["font_family"], r["weight"], r["style"], r["format"],
                   r["bytes"], r["bytes"] - max_file_bytes, max_file_bytes),
                line=r["lineno"], bytes=r["bytes"], budget=max_file_bytes)

    # F2 page total ------------------------------------------------------
    per_page = defaultdict(int)
    for r in rows:
        per_page[r["page"]] += r["bytes"]
    for page in sorted(per_page):
        total = per_page[page]
        if total > max_page_bytes:
            add("high", "F2", page, "(page total)", 0,
                "%s ships %d font bytes, %d B over the %d B per-page budget "
                "(= four unsubsetted static weights)"
                % (page, total, total - max_page_bytes, max_page_bytes),
                line=0, bytes=total, budget=max_page_bytes)

    # F3 redundant static weights ---------------------------------------
    by_family = defaultdict(list)
    for r in rows:
        by_family[(r["page"], r["font_family"])].append(r)
    for (page, family), group in sorted(by_family.items()):
        if group[0]["variable"] == "yes":
            continue
        pairs = sorted({(r["weight"], r["style"]) for r in group})
        if len(pairs) > max_weights:
            add("high", "F3", page, family, pairs[0][0],
                "%s on %s ships %d static weights (%s); budget is %d — a "
                "variable WOFF2 replaces the stack"
                % (family, page, len(pairs),
                   ", ".join("%d%s" % (w, "/italic" if s == "italic" else "")
                             for w, s in pairs), max_weights),
                line=group[0]["lineno"], count=len(pairs), budget=max_weights)

    # F4 legacy format without woff2 ------------------------------------
    by_group = defaultdict(list)
    for r in rows:
        by_group[(r["page"], r["font_family"], r["weight"], r["style"])].append(r)
    for (page, family, weight, style), group in sorted(by_group.items()):
        fmts = {r["format"] for r in group}
        if "woff2" not in fmts:
            add("medium", "F4", page, family, weight,
                "%s %d %s on %s is served only as %s — no woff2 sibling; "
                "woff2 is the 2026 primary format"
                % (family, weight, style, page, "/".join(sorted(fmts))),
                line=group[0]["lineno"], formats=sorted(fmts))

    # F5 wide or undeclared unicode range --------------------------------
    for r in rows:
        n = len(r["unicode_ranges"])
        if n > max_unicode_ranges:
            add("medium", "F5", r["page"], r["font_family"], r["weight"],
                "%s declares %d unicode ranges (%s); budget is %d — ship one "
                "file per script and select it with the CSS unicode-range "
                "descriptor" % (r["font_family"], n, ";".join(r["unicode_ranges"]),
                                max_unicode_ranges),
                line=r["lineno"], count=n, budget=max_unicode_ranges)
        elif n == 0 and r["bytes"] * 2 > max_file_bytes:
            add("medium", "F5", r["page"], r["font_family"], r["weight"],
                "%s is %d B with no unicode_ranges declared — the whole font "
                "is shipped for glyphs the page may never render"
                % (r["font_family"], r["bytes"]),
                line=r["lineno"], count=0, budget=max_unicode_ranges)

    # F6 duplicate rows ---------------------------------------------------
    seen = {}
    for r in rows:
        key = (r["page"], r["font_family"], r["weight"], r["style"],
               r["format"], r["bytes"])
        if key in seen:
            add("medium", "F6", r["page"], r["font_family"], r["weight"],
                "%s %d %s %s at %d B is listed twice (rows %d and %d) — the "
                "budget double-counts it"
                % (r["font_family"], r["weight"], r["style"], r["format"],
                   r["bytes"], seen[key], r["lineno"]),
                line=r["lineno"], first_line=seen[key])
        else:
            seen[key] = r["lineno"]

    # F7 variable font split across weight rows --------------------------
    for (page, family), group in sorted(by_family.items()):
        if group[0]["variable"] != "yes":
            continue
        weights = sorted({r["weight"] for r in group})
        if len(weights) > 1:
            add("low", "F7", page, family, weights[0],
                "%s on %s is variable but lists %d weight rows (%s) — the wght "
                "axis already lives inside the file"
                % (family, page, len(weights),
                   ", ".join(str(w) for w in weights)),
                line=group[0]["lineno"], count=len(weights))

    # A1 family-name normalisation variants ------------------------------
    by_key = defaultdict(set)
    for r in rows:
        by_key[r["family_key"]].add(r["font_family"])
    for key in sorted(by_key):
        names = by_key[key]
        if len(names) > 1:
            advisories.append({
                "law": "A1", "page": sorted({r["page"] for r in rows
                                             if r["family_key"] == key})[0],
                "font_family": sorted(names)[0],
                "detail": "family names %s normalise to %r — hygiene, but it "
                          "splits the per-family weight census F3 counts"
                          % ("/".join(sorted(names)), key),
                "names": sorted(names),
            })

    findings = _sev_findings(findings)
    advisories.sort(key=lambda a: (a["law"], a["page"], a["font_family"]))

    woff2_bytes = sum(r["bytes"] for r in rows if r["format"] == "woff2")
    total_bytes = sum(r["bytes"] for r in rows)
    families = sorted({r["font_family"] for r in rows})
    formats = sorted({r["format"] for r in rows})
    per_page_census = {p: per_page[p] for p in sorted(per_page)}
    severity_counts = {"high": 0, "medium": 0, "low": 0}
    for f in findings:
        severity_counts[f["severity"]] = severity_counts.get(f["severity"], 0) + 1

    return {
        "schema": SCHEMA,
        "tool": TOOL_NAME,
        "rc": 1 if findings else 0,
        "thresholds": {
            "max_file_bytes": max_file_bytes,
            "max_page_bytes": max_page_bytes,
            "max_weights": max_weights,
            "max_unicode_ranges": max_unicode_ranges,
        },
        "census": {
            "rows": len(rows),
            "pages": len(per_page_census),
            "families": len(families),
            "family_names": families,
            "formats": formats,
            "total_bytes": total_bytes,
            "woff2_bytes": woff2_bytes,
            "woff2_share": round(woff2_bytes / total_bytes, 4) if total_bytes else 0.0,
            "largest_file_bytes": max((r["bytes"] for r in rows), default=0),
            "per_page_bytes": per_page_census,
        },
        "severity_counts": severity_counts,
        "findings": findings,
        "advisories": advisories,
    }


REMEDIATION = {
    "F1": "Subset the file (`pyftsubset --unicodes=... --flavor=woff2`) and drop "
          "unused weight-axis data; a Latin-subset Inter WOFF2 measures ~35 KB.",
    "F2": "Cut page font bytes by subsetting per script and by replacing static "
          "weights with one variable file; 300 KB is the four-statics cost line.",
    "F3": "Replace the static weight stack with a single variable WOFF2 "
          "(wght axis), then subset it to the weights the page actually uses.",
    "F4": "Emit a woff2 sibling for every family/weight/style and keep the "
          "legacy container only as a fallback the browser can skip.",
    "F5": "Split by script (latin / latin-ext / cyrillic / greek) into separate "
          "files and select them with the CSS unicode-range descriptor.",
    "F6": "De-duplicate the manifest rows: one emitted file, one row.",
    "F7": "Drop the extra weight rows for variable families — the axis is "
          "already inside the file (font-synthesis-weight covers gaps in 2026).",
}


def render_md(result, source):
    c = result["census"]
    t = result["thresholds"]
    out = []
    out.append("# Font subset byte budget — %s" % source)
    out.append("")
    out.append("Schema `%s` · generated by `tools/%s` · thresholds: "
               "per-file %s B, per-page %s B, max static weights %d, max "
               "unicode ranges %d."
               % (result["schema"], TOOL_NAME, t["max_file_bytes"],
                  t["max_page_bytes"], t["max_weights"], t["max_unicode_ranges"]))
    out.append("")
    out.append("## Summary")
    out.append("")
    out.append("| metric | value |")
    out.append("| --- | --- |")
    out.append("| manifest rows | %d |" % c["rows"])
    out.append("| pages | %d |" % c["pages"])
    out.append("| font families | %d (%s) |" % (c["families"], ", ".join(c["family_names"]) or "-"))
    out.append("| formats | %s |" % (", ".join(c["formats"]) or "-"))
    out.append("| total font bytes | %d |" % c["total_bytes"])
    out.append("| woff2 bytes / share | %d / %.1f%% |"
               % (c["woff2_bytes"], c["woff2_share"] * 100))
    out.append("| largest single file | %d B |" % c["largest_file_bytes"])
    out.append("| findings (high/medium/low) | %d (%d/%d/%d) |"
               % (len(result["findings"]), result["severity_counts"]["high"],
                  result["severity_counts"]["medium"], result["severity_counts"]["low"]))
    out.append("| advisories | %d |" % len(result["advisories"]))
    out.append("")
    out.append("## Findings")
    out.append("")
    if not result["findings"]:
        out.append("_None. Every font file is inside the per-file and per-page "
                   "budgets, and no family ships a redundant weight stack._")
    else:
        out.append("| severity | law | page | family | weight | detail |")
        out.append("| --- | --- | --- | --- | --- | --- |")
        for f in result["findings"]:
            out.append("| %s | %s | %s | %s | %s | %s |"
                       % (f["severity"], f["law"], f["page"], f["font_family"],
                          f["weight"] or "-", f["detail"]))
    out.append("")
    out.append("## Per-page font bytes")
    out.append("")
    out.append("| page | font bytes | over the %d B budget by |" % t["max_page_bytes"])
    out.append("| --- | --- | --- |")
    for page, total in c["per_page_bytes"].items():
        over = total - t["max_page_bytes"]
        out.append("| %s | %d | %s |" % (page, total,
                                         ("%d B" % over) if over > 0 else "—"))
    out.append("")
    out.append("## Remediation")
    out.append("")
    fired = sorted({f["law"] for f in result["findings"]})
    if not fired:
        out.append("_Nothing to remediate._")
    for law in fired:
        out.append("- **%s** — %s" % (law, REMEDIATION.get(law, "")))
    out.append("")
    if result["advisories"]:
        out.append("## Advisories (rc-neutral)")
        out.append("")
        for a in result["advisories"]:
            out.append("- **%s** %s: %s" % (a["law"], a["font_family"], a["detail"]))
        out.append("")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description="Flag oversized WOFF2/TTF font assets and redundant "
                    "weights across a build manifest (CSV -> MD).")
    ap.add_argument("manifest", help="CSV build manifest of font assets")
    ap.add_argument("--json", action="store_true",
                    help="print the full result as JSON on stdout")
    ap.add_argument("--md", action="store_true",
                    help="also write reports/font-subset-budget-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress stdout (exit code only)")
    ap.add_argument("--max-file-bytes", type=int, default=DEFAULT_MAX_FILE_BYTES,
                    help="per-file budget (default %d)" % DEFAULT_MAX_FILE_BYTES)
    ap.add_argument("--max-page-bytes", type=int, default=DEFAULT_MAX_PAGE_BYTES,
                    help="per-page budget (default %d)" % DEFAULT_MAX_PAGE_BYTES)
    ap.add_argument("--max-weights", type=int, default=DEFAULT_MAX_WEIGHTS,
                    help="max static weights per family per page (default %d)"
                         % DEFAULT_MAX_WEIGHTS)
    ap.add_argument("--max-unicode-ranges", type=int,
                    default=DEFAULT_MAX_UNICODE_RANGES,
                    help="max subset tags per row (default %d)"
                         % DEFAULT_MAX_UNICODE_RANGES)
    args = ap.parse_args(argv)

    try:
        text = Path(args.manifest).read_text(encoding="utf-8")
    except OSError as exc:
        print("%s: %s" % (TOOL_NAME, exc), file=sys.stderr)
        return 2
    try:
        rows = load_rows(text)
        result = audit(rows, args.max_file_bytes, args.max_page_bytes,
                       args.max_weights, args.max_unicode_ranges)
    except Usage as exc:
        print("%s: %s" % (TOOL_NAME, exc), file=sys.stderr)
        return 2

    if args.md:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        (REPORTS_DIR / "font-subset-budget-audit.md").write_text(
            render_md(result, args.manifest), encoding="utf-8")
        (REPORTS_DIR / "font-subset-budget-audit.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(result, indent=2))
    elif not args.quiet:
        print(render_md(result, args.manifest))
    return result["rc"]


if __name__ == "__main__":
    raise SystemExit(main())
