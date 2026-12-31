#!/usr/bin/env python3
"""Sitemap freshness & duplicate-URL checker (XML -> Markdown).

SEVENTH ops/qa/ tool of the et6 lane (after w333 audit_html_fixes.py,
w334 check_jsonld_fields.py, w335 check_cli_flag_parity.py,
w336 check_svg_a11y.py, w337 check_css_contrast.py, w338
check_html_meta.py). Validates sitemap XML files (urlset OR
sitemapindex) against the sitemaps.org 0.9 protocol laws and emits a
prioritized Markdown fix table plus an optional --json payload.

Pure stdlib: argparse, json, re, sys, datetime, collections, pathlib,
urllib.parse, xml.parsers.expat. ZERO third-party deps. NO CLOCK:
the default as-of date is the NEWEST parseable lastmod inside the
corpus, so every run is deterministic for a given corpus.

Laws (priority order):
  P1 url_unreadable       file unreadable, XML parse error, or root not
                          urlset/sitemapindex (line 0)
  P1 empty_sitemap        zero usable <loc> entries under the root (line 0)
  P1 missing_loc          <url>/<sitemap> entry without a <loc> child
                          (line 0; found names the entry line)
  P1 blank_loc            <loc> present but whitespace-only (line 0)
  P1 duplicate_loc        same STRIPPED loc 2+ times in one file; line =
                          2nd+ occurrence; found = "<loc> (xN, lines a,b)"
  P1 malformed_lastmod    lastmod present but not W3C YYYY-MM-DD /
                          dateTime (regex + real-calendar parse; empty
                          text counts as malformed, found keeps it visible)
  P1 off_canonical_prefix the loc's scheme://netloc != the canonical
                          prefix (majority scheme://netloc across the
                          corpus, lowercased; tie -> lexicographically
                          least; --domain overrides derivation)
  P2 missing_lastmod      entry without a <lastmod> child (freshness debt)
  P2 stale_lastmod        (as_of - lastmod_date).days > stale_days
                          (default 90, STRICTLY greater; date-only
                          comparison; future dates never stale)

as-of: --as-of YYYY-MM-DD explicit, else the corpus max parseable
lastmod; if no parseable lastmod exists the stale law is skipped.

RC: 0 clean / 2 findings / 1 CLI misuse (no input paths, bad --as-of).
Sort: (priority, file, line, kind, found).
JSON schema: l3-portfolio/check-sitemap-freshness/v1.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlsplit
import xml.parsers.expat as expat

TOOL = "check_sitemap_freshness"
SCHEMA = "l3-portfolio/check-sitemap-freshness/v1"
STALE_DEFAULT_DAYS = 90
ENTRY_TAGS = ("url", "sitemap")

# sitemaps.org 0.9: lastmod is a W3C date (YYYY-MM-DD) or dateTime
# (YYYY-MM-DDThh:mm:ss[.sss][Z|+hh:mm]). Regex gates shape;
# datetime.fromisoformat gates the real calendar (month 13 etc).
LM_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}"
    r"(T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:\d{2})?)?$",
    re.IGNORECASE,
)

FIX_HINTS = {
    "url_unreadable": "fix the XML syntax or restore the file",
    "empty_sitemap": "add at least one <url> entry (or drop the file)",
    "missing_loc": "give the entry a <loc> child",
    "blank_loc": "fill the <loc> with an absolute URL",
    "duplicate_loc": "remove the repeated entry (keep the first)",
    "malformed_lastmod": "rewrite lastmod as W3C YYYY-MM-DD or dateTime",
    "off_canonical_prefix": "rewrite the loc under the canonical prefix",
    "missing_lastmod": "add a <lastmod> child (freshness signal)",
    "stale_lastmod": "refresh the content and bump <lastmod>",
}


def _local(tag: str) -> str:
    """Clark {ns}tag or prefix:tag -> lowercased local name."""
    t = tag.split("}", 1)[-1]
    return t.split(":", 1)[-1].lower()


def parse_lastmod_date(text: str) -> date | None:
    """W3C date or dateTime -> date, else None. Empty -> None."""
    t = (text or "").strip()
    if not t or not LM_RE.match(t):
        return None
    core = t
    if core[-1] in ("Z", "z"):
        core = core[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(core).date()
    except ValueError:
        return None


def loc_prefix(loc: str) -> str:
    """scheme://netloc lowercased, '' when the loc is not absolute."""
    sp = urlsplit(loc)
    if not sp.scheme or not sp.netloc:
        return ""
    return (sp.scheme.lower() + "://" + sp.netloc.lower()).rstrip("/")


def derive_prefix(locs: list[str]) -> tuple[str | None, str]:
    """Majority scheme://netloc; tie -> lexicographically least."""
    counter = Counter(p for p in (loc_prefix(x) for x in locs) if p)
    if not counter:
        return None, "none"
    best = max(counter.values())
    winners = sorted(p for p, n in counter.items() if n == best)
    return winners[0], "derived"


def discover_paths(paths: list[str]) -> tuple[list[tuple[Path, str]], list[str]]:
    """Files or dirs -> (sorted (path, rel) pairs, missing raw paths).
    Dir walk is recursive over *.xml; rel = the child path relative to
    the GIVEN dir (posix), so two dirs can contribute colliding rels
    (last wins). A raw path that is neither file nor dir is returned as
    missing and surfaces as a P1 url_unreadable finding."""
    out: dict[str, Path] = {}
    missing: list[str] = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            for child in sorted(p.rglob("*.xml")):
                out[child.relative_to(p).as_posix()] = child
        elif p.is_file():
            out[p.as_posix()] = p
        else:
            missing.append(raw)
    return [(out[k], k) for k in sorted(out)], missing


def collect(file_rel: str, path: Path, findings: list[dict]) -> list[dict]:
    """Parse one sitemap file; return entries + structural findings.

    Uses xml.parsers.expat because stdlib ElementTree elements carry no
    line numbers in this build (no sourceline attribute at all); expat's
    CurrentLineNumber is meaningful inside handlers and pins every
    finding to its <loc> line (or the <url>/<sitemap> line when the
    entry has no loc).
    """

    def add(priority: int, line: int, kind: str, found: str) -> None:
        findings.append(
            {
                "priority": priority,
                "file": file_rel,
                "line": line,
                "kind": kind,
                "found": found,
            }
        )

    try:
        raw = path.read_bytes()
    except OSError as exc:
        add(1, 0, "url_unreadable", f"{type(exc).__name__}: {exc}")
        return []

    parser = expat.ParserCreate()
    root_local: str | None = None
    stack: list[dict] = []
    text_target: str | None = None
    raw_entries: list[dict] = []

    def start(name: str, _attrs: dict) -> None:
        nonlocal root_local, text_target
        local = _local(name)
        line = parser.CurrentLineNumber
        if root_local is None:
            root_local = local
            return
        if local in ENTRY_TAGS:
            stack.append(
                {
                    "tag": local,
                    "url_line": line,
                    "loc_line": None,
                    "loc": None,
                    "has_lastmod": False,
                    "lastmod": None,
                }
            )
        elif stack and local == "loc" and stack[-1]["loc_line"] is None:
            stack[-1]["loc_line"] = line
            text_target = "loc"
        elif stack and local == "lastmod" and not stack[-1]["has_lastmod"]:
            stack[-1]["has_lastmod"] = True
            stack[-1]["lastmod"] = ""
            text_target = "lastmod"

    def data(chunk: str) -> None:
        if text_target is not None and stack:
            top = stack[-1]
            top[text_target] = (top[text_target] or "") + chunk

    def end(name: str) -> None:
        nonlocal text_target
        local = _local(name)
        if local in ("loc", "lastmod"):
            text_target = None
        elif local in ENTRY_TAGS and stack:
            e = stack.pop()
            e["line"] = e["loc_line"] if e["loc_line"] is not None else e["url_line"]
            raw_entries.append(e)

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = data
    try:
        parser.Parse(raw, True)
    except expat.ExpatError as exc:
        add(1, 0, "url_unreadable", str(exc))
        return []
    if root_local not in ("urlset", "sitemapindex"):
        add(1, 0, "url_unreadable", f"root <{root_local}> not urlset/sitemapindex")
        return []

    entries: list[dict] = []
    for e in raw_entries:
        if e["loc_line"] is None:
            add(1, 0, "missing_loc", f"entry at line {e['line']}")
            continue
        loc_text = (e["loc"] or "").strip()
        if not loc_text:
            add(1, 0, "blank_loc", f"entry at line {e['line']}")
            continue
        entries.append(
            {
                "file": file_rel,
                "tag": e["tag"],
                "line": e["line"],
                "loc": loc_text,
                "lastmod": (e["lastmod"] or "").strip() if e["has_lastmod"] else None,
                "has_lastmod": e["has_lastmod"],
            }
        )
    if not entries:
        add(1, 0, "empty_sitemap", "zero usable <loc> entries")
    return entries


def analyze(files: list[tuple[Path, str]], missing: list[str], stale_days: int,
            as_of_arg: str | None, domain_arg: str | None) -> dict:
    findings: list[dict] = []
    for raw in missing:
        findings.append(
            {
                "priority": 1,
                "file": raw,
                "line": 0,
                "kind": "url_unreadable",
                "found": "no such file or directory",
            }
        )
    entries_by_file: dict[str, list[dict]] = defaultdict(list)
    all_locs: list[str] = []
    for path, rel in files:
        entries_by_file[rel] = collect(rel, path, findings)
        all_locs.extend(e["loc"] for e in entries_by_file[rel])

    # canonical prefix
    if domain_arg is not None:
        prefix = domain_arg.rstrip("/")
        prefix_source = "override"
    else:
        prefix, prefix_source = derive_prefix(all_locs)
        if prefix is not None:
            prefix = prefix.rstrip("/")

    # duplicate loc per file (stripped exact match)
    for rel, entries in entries_by_file.items():
        by_loc: dict[str, list[int]] = defaultdict(list)
        for e in entries:
            by_loc[e["loc"]].append(e["line"])
        for loc, lines in by_loc.items():
            if len(lines) < 2:
                continue
            lines_sorted = sorted(lines)
            for line in lines_sorted[1:]:
                findings.append(
                    {
                        "priority": 1,
                        "file": rel,
                        "line": line,
                        "kind": "duplicate_loc",
                        "found": f"{loc} (x{len(lines)}, lines "
                        + ",".join(str(x) for x in lines_sorted)
                        + ")",
                    }
                )

    # canonical prefix law
    if prefix is not None:
        for rel, entries in entries_by_file.items():
            for e in entries:
                got = loc_prefix(e["loc"])
                if got != prefix:
                    findings.append(
                        {
                            "priority": 1,
                            "file": rel,
                            "line": e["line"],
                            "kind": "off_canonical_prefix",
                            "found": e["loc"],
                        }
                    )

    # lastmod laws: parse everything first (as-of default = max parsed)
    parsed: dict[int, date] = {}
    for rel, entries in entries_by_file.items():
        for idx, e in enumerate(entries):
            key = (rel, idx)
            if e["has_lastmod"]:
                d = parse_lastmod_date(e["lastmod"] or "")
                if d is None:
                    findings.append(
                        {
                            "priority": 1,
                            "file": rel,
                            "line": e["line"],
                            "kind": "malformed_lastmod",
                            "found": f"{e['loc']} | lastmod={e['lastmod'] or ''}",
                        }
                    )
                else:
                    parsed[key] = d

    as_of: date | None = None
    as_of_source = "none"
    if as_of_arg is not None:
        as_of = date.fromisoformat(as_of_arg)
        as_of_source = "explicit"
    elif parsed:
        as_of = max(parsed.values())
        as_of_source = "derived-max-lastmod"

    for rel, entries in entries_by_file.items():
        for idx, e in enumerate(entries):
            if not e["has_lastmod"]:
                if e["tag"] == "url":
                    findings.append(
                        {
                            "priority": 2,
                            "file": rel,
                            "line": e["line"],
                            "kind": "missing_lastmod",
                            "found": e["loc"],
                        }
                    )
                continue
            d = parsed.get((rel, idx))
            if d is None or as_of is None:
                continue
            age = (as_of - d).days
            if age > stale_days:
                findings.append(
                    {
                        "priority": 2,
                        "file": rel,
                        "line": e["line"],
                        "kind": "stale_lastmod",
                        "found": f"{e['loc']} lastmod {d.isoformat()} ({age}d old)",
                    }
                )

    findings.sort(key=lambda f: (f["priority"], f["file"], f["line"], f["kind"], f["found"]))
    total_locs = sum(len(v) for v in entries_by_file.values())
    return {
        "files": [rel for _, rel in files],
        "entries": entries_by_file,
        "findings": findings,
        "total_locs": total_locs,
        "prefix": prefix,
        "prefix_source": prefix_source,
        "as_of": as_of,
        "as_of_source": as_of_source,
        "stale_days": stale_days,
    }


def render_md(result: dict, shown: list[dict]) -> str:
    findings = result["findings"]
    p1 = sum(1 for f in findings if f["priority"] == 1)
    p2 = sum(1 for f in findings if f["priority"] == 2)
    as_of_txt = (
        result["as_of"].isoformat() + f" ({result['as_of_source']})"
        if result["as_of"] is not None
        else "n/a (no parseable lastmod; stale law skipped)"
    )
    prefix_txt = (
        f"{result['prefix']} ({result['prefix_source']})"
        if result["prefix"] is not None
        else f"none derivable ({result['prefix_source']}; law skipped)"
    )
    lines = [
        "# Sitemap freshness & duplicate-URL check",
        "",
        f"corpus: {len(result['files'])} file(s), {result['total_locs']} loc entries",
        f"canonical prefix: {prefix_txt}",
        f"as-of: {as_of_txt}",
        f"stale threshold: {result['stale_days']} days (strictly greater)",
        f"findings: {len(findings)} (P1 {p1} / P2 {p2})",
        "",
        "| priority | file | line | kind | found | fix |",
        "|---|---|---|---|---|---|",
    ]
    for f in shown:
        found = str(f["found"]).replace("|", "\\|")
        lines.append(
            f"| {f['priority']} | {f['file']} | {f['line']} | {f['kind']} "
            f"| {found} | {FIX_HINTS.get(f['kind'], 'review')} |"
        )
    if not shown:
        lines.append("| 0 | - | 0 | clean | no findings | - |")
    return "\n".join(lines) + "\n"


def render_json(result: dict, shown: list[dict]) -> str:
    by_priority: dict[str, int] = {"1": 0, "2": 0}
    by_kind: dict[str, int] = Counter()
    for f in result["findings"]:
        by_priority[str(f["priority"])] += 1
        by_kind[f["kind"]] += 1
    payload = {
        "tool": TOOL,
        "schema": SCHEMA,
        "files": result["files"],
        "total_locs": result["total_locs"],
        "canonical_prefix": result["prefix"],
        "canonical_prefix_source": result["prefix_source"],
        "as_of": result["as_of"].isoformat() if result["as_of"] else None,
        "as_of_source": result["as_of_source"],
        "stale_days": result["stale_days"],
        "findings": shown,
        "totals": {
            "findings": len(result["findings"]),
            "by_priority": by_priority,
            "by_kind": dict(sorted(by_kind.items())),
        },
        "rc": 0 if not result["findings"] else 2,
    }
    return json.dumps(payload, indent=1, sort_keys=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL,
        description="Sitemap freshness & duplicate-URL checker (XML -> Markdown).",
    )
    ap.add_argument("paths", nargs="*", help="sitemap files or directories (recursive *.xml)")
    ap.add_argument("--domain", default=None, help="canonical prefix override (scheme://host)")
    ap.add_argument("--as-of", default=None, metavar="DATE",
                    help="YYYY-MM-DD reference date (default: corpus max lastmod)")
    ap.add_argument("--stale-days", type=int, default=STALE_DEFAULT_DAYS,
                    help=f"staleness threshold, strictly greater (default {STALE_DEFAULT_DAYS})")
    ap.add_argument("--json", action="store_true", help="emit the JSON payload instead of Markdown")
    ap.add_argument("--out", default=None, help="write the rendered report to this path")
    ap.add_argument("--limit", type=int, default=None, help="cap rendered findings (totals stay full)")
    args = ap.parse_args(argv)

    if not args.paths:
        print(f"{TOOL}: no input paths", file=sys.stderr)
        return 1
    if args.as_of is not None:
        try:
            date.fromisoformat(args.as_of)
        except ValueError:
            print(f"{TOOL}: --as-of is not a W3C date: {args.as_of!r}", file=sys.stderr)
            return 1
    if args.stale_days < 0:
        print(f"{TOOL}: --stale-days must be >= 0", file=sys.stderr)
        return 1

    files, missing = discover_paths(args.paths)
    if not files and not missing:
        print(f"{TOOL}: no *.xml input found in {args.paths}", file=sys.stderr)
        return 1
    result = analyze(files, missing, args.stale_days, args.as_of, args.domain)
    shown = result["findings"][: args.limit] if args.limit is not None else result["findings"]
    text = render_json(result, shown) if args.json else render_md(result, shown)
    print(text, end="")
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    return 0 if not result["findings"] else 2


if __name__ == "__main__":
    sys.exit(main())