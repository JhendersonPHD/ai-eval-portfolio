#!/usr/bin/env python3
"""check_robots_sim.py - robots.txt directive simulator (JSON -> MD).

Wave 340 (et6_l7_repo_hygiene_and_tests, l3-portfolio/ai-eval-portfolio):
pure-stdlib CLI that evaluates a synthetic URL list against one or more
robots.txt files and renders crawlability results as a prioritized Markdown
table + optional --json payload.

Laws (RFC 9309 + Google robots.txt interpretation; cited live URLs in the
wave report):
  * Field names are case-insensitive; "#" starts a comment to end-of-line.
  * Consecutive User-agent lines join ONE group (RFC 9309 group semantics).
  * Group selection: a UA token matches when it is a case-insensitive
    substring of the simulated user-agent string; specificity = token
    length; "*" scores 0 (pure fallback); the best-scoring group wins;
    ties -> FIRST group in file order. No matching group -> every URL gets
    verdict "fallback" + one P2 no_matching_group finding per file.
  * Rule match: case-SENSITIVE prefix match of the pattern against the
    URL's path+query (fragment stripped); "*" = any characters, trailing
    "$" = end-of-string anchor. Bare paths (leading "/") are parseable;
    robots patterns are path-based (single-host simulation).
  * Conflict: the LONGEST matching pattern wins (longest-match rule);
    equal length -> ALLOW beats DISALLOW (Google tie law).
  * Empty Disallow value matches everything (allow-all); empty Allow
    value is a no-op (never matches).
  * Sitemap: lines are collected per file; a duplicate URL -> P2
    duplicate_sitemap finding at the 2nd occurrence.
  * crawl-delay / host / clean-param = ignored (recorded in JSON, never
    malformed - the Rebuilder ARS RFC-9309-subset reading); any other
    unknown field:value -> P2 unknown_field; a non-comment line without
    a colon -> P1 malformed_line; a rule before any User-agent line ->
    P1 malformed_line (dangling); an empty User-agent value -> P1
    malformed_line.
  * Verdicts: allowed / blocked / fallback. Unparseable URL (other
    schemes, schemeless non-path, empty) -> verdict fallback + P2
    url_unparseable.
  * rc 0 clean / 2 any blocked URL or any finding / 1 CLI misuse
    (argparse ap.error exits 2, so main is wrapped to return 1).
  * NO CLOCK anywhere -> byte-deterministic output; --out writes the
    same bytes it prints (parity).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/check-robots-sim/v1"
TOOL = "check_robots_sim"

KNOWN_FIELDS = ("user-agent", "allow", "disallow", "sitemap")
IGNORED_FIELDS = ("crawl-delay", "host", "clean-param")

P1 = "P1"
P2 = "P2"


class RobotsFile:
    """Parsed robots.txt: groups, sitemaps, malformed lines, advisories."""

    __slots__ = ("path", "groups", "sitemaps", "malformed", "unknown_fields",
                 "ignored_fields", "empty", "unreadable")

    def __init__(self, path: str):
        self.path = path
        self.groups = []      # [{"agents": [tok], "rules": [(field, pattern, line)], "line": int}]
        self.sitemaps = []    # [(url, line)]
        self.malformed = []   # [(line, text)]
        self.unknown_fields = []  # [(field, line)]
        self.ignored_fields = []  # [(field, line)]
        self.empty = False
        self.unreadable = False


def parse_robots(text: str, path: str) -> RobotsFile:
    """Parse robots.txt text into a RobotsFile (all laws above)."""
    rf = RobotsFile(path)
    cur = None          # current group dict
    last_ua_line = -10  # line of the previous User-agent field
    for i, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if ":" not in line:
            rf.malformed.append((i, raw.strip()))
            continue
        field, _, value = line.partition(":")
        field = field.strip().lower()
        value = value.strip()
        if field == "user-agent":
            if last_ua_line == i - 1 and cur is not None:
                # Consecutive UA lines extend the SAME group (RFC 9309).
                agents = [a.strip() for a in value.split(",") if a.strip()]
                if agents:
                    cur["agents"].extend(agents)
                else:
                    rf.malformed.append((i, raw.strip()))
            else:
                agents = [a.strip() for a in value.split(",") if a.strip()]
                cur = {"agents": list(agents), "rules": [], "line": i}
                if not agents:
                    rf.malformed.append((i, raw.strip()))
                rf.groups.append(cur)
            last_ua_line = i
        elif field in ("allow", "disallow"):
            if cur is None:
                rf.malformed.append((i, raw.strip()))
            else:
                cur["rules"].append((field, value, i))
        elif field == "sitemap":
            if not value:
                rf.malformed.append((i, raw.strip()))
            else:
                rf.sitemaps.append((value, i))
        elif field in IGNORED_FIELDS:
            rf.ignored_fields.append((field, i))
        else:
            rf.unknown_fields.append((field, i))
    rf.empty = not rf.groups
    return rf


def pattern_re(pattern: str) -> re.Pattern:
    """Compile a robots pattern: '*' -> '.*', trailing '$' -> end anchor.

    Everything else is regex-escaped; matching is case-SENSITIVE and
    anchored at the start (prefix semantics).
    """
    anchored = pattern.endswith("$") and len(pattern) >= 1
    body = pattern[:-1] if anchored else pattern
    rx = "".join(".*" if ch == "*" else re.escape(ch) for ch in body)
    return re.compile(rx + ("$" if anchored else ""))


def best_group(ua: str, groups: list):
    """Select the group whose UA token best matches `ua` (laws above)."""
    ua_l = ua.lower()
    best = None
    best_score = -1
    for g in groups:
        for tok in g["agents"]:
            tl = tok.lower()
            if not tl:
                continue
            if tl == ua_l:
                score = len(tok) + 1  # exact match beats a same-token substring
            elif tl in ua_l:
                score = len(tok)
            elif tl == "*":
                score = 0
            else:
                continue
            if score > best_score:  # strict > -> ties keep FIRST group order
                best, best_score = g, score
    return best


def resolve_rule(rules: list, target: str):
    """Longest-match resolution within one group.

    Returns (field, pattern, line) of the winning rule or None when no
    rule matches. Empty Disallow matches everything (length 0, loses to
    any longer pattern); empty Allow never matches. Equal pattern length:
    Allow beats Disallow.
    """
    best = None
    best_key = None
    for field, pattern, line in rules:
        if pattern == "":
            if field == "allow":
                continue  # empty Allow = no-op
            matched = True  # empty Disallow = match-all
        else:
            matched = pattern_re(pattern).match(target) is not None
        if not matched:
            continue
        key = (len(pattern), 1 if field == "allow" else 0)
        if best_key is None or key > best_key:
            best_key = key
            best = (field, pattern, line)
    return best


def url_target(url: str):
    """Split a URL into (ok, target). ok=False -> unparseable.

    target = path (or '/') + '?query' when a query exists; the fragment
    is stripped. http/https URLs and bare paths (leading '/') are
    parseable - robots patterns are path-based (single-host simulation).
    Anything else (other schemes, schemeless non-path) -> unparseable.
    """
    if not url or not isinstance(url, str):
        return False, ""
    try:
        parts = urlsplit(url)
    except ValueError:
        return False, ""
    if parts.scheme not in ("http", "https"):
        if not url.startswith("/"):
            return False, ""
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    return True, path


def load_urls(path: Path):
    """Load the synthetic URL list. Returns (urls, error).

    Accepted shapes: a bare JSON list, or {"urls": [...]}. Elements are
    strings or {"url": str} objects; anything else is kept as None (the
    caller reports url_unparseable).
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return None, "urls: unreadable (%s: %s)" % (type(exc).__name__, exc)
    if isinstance(data, dict):
        data = data.get("urls")
    if not isinstance(data, list):
        return None, "urls: JSON must be a list or an object with a 'urls' list"
    urls = []
    for el in data:
        if isinstance(el, str):
            urls.append(el)
        elif isinstance(el, dict) and isinstance(el.get("url"), str):
            urls.append(el["url"])
        else:
            urls.append(None)
    return urls, None


def esc(text: str) -> str:
    """Markdown-table escape: pipes become backslash-pipe."""
    return text.replace("|", "\\|")


def simulate(rf: RobotsFile, urls: list, ua: str):
    """Evaluate one robots file against the URL list.

    Returns (rows, findings):
      rows     = [{"url", "verdict", "rule", "group", "rule_line"}]
      findings = [{"priority", "kind", "file", "line", "found"}]
    """
    rows = []
    findings = []
    file = rf.path

    if rf.unreadable:
        findings.append({"priority": P1, "kind": "robots_unreadable",
                         "file": file, "line": 0, "found": file})
        for url in urls:
            rows.append({"url": url if url is not None else "(none)",
                         "verdict": "fallback", "rule": "(robots unreadable)",
                         "group": "(none)", "rule_line": 0})
        return rows, findings

    if rf.empty:
        findings.append({"priority": P1, "kind": "empty_robots",
                         "file": file, "line": 0, "found": file})

    for line, text in rf.malformed:
        findings.append({"priority": P1, "kind": "malformed_line",
                         "file": file, "line": line, "found": text})
    for field, line in rf.unknown_fields:
        findings.append({"priority": P2, "kind": "unknown_field",
                         "file": file, "line": line, "found": field})

    seen_sitemaps = set()
    for url, line in rf.sitemaps:
        if url in seen_sitemaps:
            findings.append({"priority": P2, "kind": "duplicate_sitemap",
                             "file": file, "line": line, "found": url})
        seen_sitemaps.add(url)

    group = best_group(ua, rf.groups)
    group_label = ",".join(group["agents"]) if group else "(none)"
    if group is None and not rf.empty:
        findings.append({"priority": P2, "kind": "no_matching_group",
                         "file": file, "line": 0, "found": ua})

    for idx, url in enumerate(urls, 1):
        shown = url if url is not None else "(none)"
        if url is None:
            findings.append({"priority": P2, "kind": "url_unparseable",
                             "file": file, "line": idx, "found": shown})
            rows.append({"url": shown, "verdict": "fallback",
                         "rule": "(unparseable)", "group": group_label,
                         "rule_line": 0})
            continue
        ok, target = url_target(url)
        if not ok:
            findings.append({"priority": P2, "kind": "url_unparseable",
                             "file": file, "line": idx, "found": url})
            rows.append({"url": url, "verdict": "fallback",
                         "rule": "(unparseable)", "group": group_label,
                         "rule_line": 0})
            continue
        if group is None:
            rows.append({"url": url, "verdict": "fallback",
                         "rule": "(no matching group)", "group": "(none)",
                         "rule_line": 0})
            continue
        winner = resolve_rule(group["rules"], target)
        if winner is None:
            rows.append({"url": url, "verdict": "allowed",
                         "rule": "(no matching rule)", "group": group_label,
                         "rule_line": 0})
        else:
            field, pattern, line = winner
            rows.append({
                "url": url,
                "verdict": "allowed" if field == "allow" else "blocked",
                "rule": "%s: %s" % ("Allow" if field == "allow" else "Disallow", pattern),
                "group": group_label,
                "rule_line": line,
            })
    return rows, findings


def render(rfs: list, rows_by_file: dict, findings: list, ua: str) -> str:
    """Render the full Markdown report (deterministic; no clock)."""
    out = []
    total = len(rfs)
    n_urls = len(next(iter(rows_by_file.values()))) if rfs else 0
    verdicts = Counter()
    for rows in rows_by_file.values():
        for r in rows:
            verdicts[r["verdict"]] += 1
    p1 = sum(1 for f in findings if f["priority"] == P1)
    p2 = sum(1 for f in findings if f["priority"] == P2)

    out.append("# Robots.txt crawlability simulation")
    out.append("")
    out.append("robots: %d file(s) | user-agent: %s | URLs: %d per file"
               % (total, esc(ua), n_urls))
    out.append("")
    for rf in rfs:
        rows = rows_by_file[rf.path]
        v = Counter(r["verdict"] for r in rows)
        out.append("## %s" % rf.path)
        out.append("")
        out.append("group(s): %d | sitemap(s): %d | URLs: %d (allowed %d / blocked %d / fallback %d)"
                   % (len(rf.groups), len(rf.sitemaps), len(rows),
                      v.get("allowed", 0), v.get("blocked", 0), v.get("fallback", 0)))
        out.append("")
        out.append("| Verdict | URL | Matched rule | Group | Rule line |")
        out.append("|---|---|---|---|---|")
        for r in rows:
            out.append("| %s | %s | %s | %s | %d |"
                       % (r["verdict"].upper(), esc(r["url"]), esc(r["rule"]),
                          esc(r["group"]), r["rule_line"]))
        out.append("")
        if rf.sitemaps:
            out.append("### Sitemaps declared")
            out.append("")
            for url, line in rf.sitemaps:
                out.append("- %s (line %d)" % (esc(url), line))
            out.append("")
    if findings:
        out.append("## Findings (%d)" % len(findings))
        out.append("")
        out.append("| Priority | Kind | File | Line | Found |")
        out.append("|---|---|---|---|---|")
        for f in findings:
            out.append("| %s | %s | %s | %d | %s |"
                       % (f["priority"], f["kind"], esc(f["file"]),
                          f["line"], esc(f["found"])))
        out.append("")
    out.append("robots: %d file(s); URL evaluations: %d; allowed: %d; blocked: %d; "
               "fallback: %d; findings: %d (P1 %d / P2 %d)."
               % (total, sum(verdicts.values()), verdicts.get("allowed", 0),
                  verdicts.get("blocked", 0), verdicts.get("fallback", 0),
                  len(findings), p1, p2))
    out.append("")
    return "\n".join(out)


def sort_findings(findings: list) -> list:
    prio = {P1: 0, P2: 1}
    return sorted(findings,
                  key=lambda f: (prio.get(f["priority"], 9), f["file"],
                                 f["line"], f["kind"], f["found"]))


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=TOOL,
        description="robots.txt directive simulator (JSON -> MD): evaluate a "
                    "synthetic URL list against robots.txt Allow/Disallow/"
                    "Sitemap rules and print crawlability results.",
    )
    ap.add_argument("--robots", required=True, nargs="+", metavar="FILE",
                    help="one or more robots.txt files (each simulated independently)")
    ap.add_argument("--urls", required=True, metavar="FILE",
                    help="JSON URL list: a bare list, or {\"urls\": [...]}; elements are strings or {\"url\": ...}")
    ap.add_argument("--user-agent", default="*", metavar="UA",
                    help="simulated user-agent string (default: '*')")
    ap.add_argument("--json", action="store_true",
                    help="append the JSON payload (schema %s) after the Markdown" % SCHEMA)
    ap.add_argument("--out", metavar="FILE",
                    help="also write the exact printed bytes to FILE (parity)")
    return ap


def run(args) -> int:
    rfs = []
    for path in args.robots:
        rf = RobotsFile(path)
        try:
            text = Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            rf.unreadable = True
        else:
            parsed = parse_robots(text, path)
            rf.groups = parsed.groups
            rf.sitemaps = parsed.sitemaps
            rf.malformed = parsed.malformed
            rf.unknown_fields = parsed.unknown_fields
            rf.ignored_fields = parsed.ignored_fields
            rf.empty = parsed.empty
        rfs.append(rf)

    urls, err = load_urls(Path(args.urls))
    if err:
        print(err, file=sys.stderr)
        return 1

    rows_by_file = {}
    findings = []
    for rf in rfs:
        rows, fnds = simulate(rf, urls, args.user_agent)
        rows_by_file[rf.path] = rows
        findings.extend(fnds)
    findings = sort_findings(findings)

    blocked = sum(1 for rows in rows_by_file.values() for r in rows
                  if r["verdict"] == "blocked")
    rc = 2 if (blocked or findings) else 0

    text = render(rfs, rows_by_file, findings, args.user_agent)
    payload = None
    if args.json:
        payload = json.dumps({
            "schema": SCHEMA,
            "tool": TOOL,
            "rc": rc,
            "user_agent": args.user_agent,
            "robots": [{
                "file": rf.path,
                "unreadable": rf.unreadable,
                "empty": rf.empty,
                "groups": len(rf.groups),
                "sitemaps": [{"url": u, "line": ln} for u, ln in rf.sitemaps],
                "malformed": [{"line": ln, "text": t} for ln, t in rf.malformed],
                "unknown_fields": [{"field": f, "line": ln} for f, ln in rf.unknown_fields],
                "ignored_fields": [{"field": f, "line": ln} for f, ln in rf.ignored_fields],
                "rows": rows_by_file[rf.path],
            } for rf in rfs],
            "totals": {
                "robots": len(rfs),
                "urls": len(urls),
                "allowed": sum(1 for rows in rows_by_file.values()
                               for r in rows if r["verdict"] == "allowed"),
                "blocked": blocked,
                "fallback": sum(1 for rows in rows_by_file.values()
                                for r in rows if r["verdict"] == "fallback"),
                "findings": len(findings),
                "findings_by_kind": dict(Counter(f["kind"] for f in findings)),
                "findings_by_priority": dict(Counter(f["priority"] for f in findings)),
            },
        }, indent=1, sort_keys=False)

    print(text, end="")
    if payload is not None:
        print(payload)
    if args.out:
        Path(args.out).write_text(
            text + (payload + "\n" if payload is not None else ""),
            encoding="utf-8")
    return rc


def main(argv=None) -> int:
    ap = build_parser()
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 0
        return code if code == 0 else 1
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
