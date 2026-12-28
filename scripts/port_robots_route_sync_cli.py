#!/usr/bin/env python3
"""port_robots_route_sync_cli.py — robots.txt globs & Sitemap lines vs a
static route-manifest JSON (W463).

Read-only, stdlib-only, deterministic (no clock, no network, no writes except
the optional --json-out/--md-out). Parses a robots.txt with the Google
wildcard grammar (`*` = any run, trailing `$` = end anchor, mid-pattern `$`
literal, case-sensitive paths), resolves User-agent groups, then judges every
rule against the REAL route inventory declared in a static manifest JSON
(`{"base_url": ..., "routes": [{"path": ...}]}` — bare strings accepted too),
and validates every `Sitemap:` line as a locally resolvable URL.

WHY THIS AXIS — measured against the incumbents in this repo:

  scripts/check_robots_sitemap_alignment.py (W251) asks the REVERSE question:
    "does a rule block a URL a sitemap announces?" A rule that matches NO
    route at all (deleted page, regex typo, wrong case) is invisible there —
    it never fires because nothing needs to hit it.
  tools/check_robots_crawl_traps.py audits a robots.txt DRAFT on its own text
    (orphan rules, unsupported directives, empty disallow) — no route
    inventory, no URL matching.
  scripts/check_robots_canonical.py (W342) judges Sitemap-line host/scheme
    parity only; scripts/check_robots_meta_interplay.py judges HTML meta
    tags vs robots groups.
  scripts/robots_sitemap_count_cli.py counts sitemap <loc> vs on-disk HTML —
    never robots policy.

Nothing in the repo answers: "does each Disallow/Allow GLOB actually land on
at least one real route, is each route's wildcard-group decision still the
intended one, and is each Sitemap: line a file I can open?" — the questions a
route manifest (the JSON that feeds sitemap builds) makes cheap to ask.

SPEC SOURCES:
  https://www.rfc-editor.org/rfc/rfc9309.html  — field syntax, comments at
    `#`, orphan lines ignored, EMPTY Disallow must be ignored (allows all),
    path matching is CASE-SENSITIVE, rule paths must begin with `/`.
  https://developers.google.com/search/reference/robots_txt — wildcard table
    (`*` matches zero or more chars; `$` only anchors at END, elsewhere it is
    a literal), longest-path-precedence with allow-on-tie, one group applies
    (the most specific User-agent), `googlebot*` == `googlebot`.
  https://www.sitemaps.org/protocol.html — Sitemap: lines point at
    urlset/sitemapindex documents.

LAWS (findings, each moves rc to 1):
  G1 glob_matches_no_route   an Allow/Disallow rule whose pattern matches
                             ZERO manifest routes: a stale rule for a
                             deleted page, or a typo that silently protects
                             (or exposes) nothing.
  G2 regex_lookalike         rule text using regex metacharacters that
                             robots.txt does not define (`^ + ? [ ] ( ) | \\`)
                             — crawlers read them literally, so the rule is
                             void, never approximate.
  G3 malformed_rule_path     a non-empty rule value not beginning with `/`
                             (RFC 9309 requires a path; Google ignores the
                             line) — an intended block that never applies.
  K1 wildcard_group_blocks   a manifest route that the `*` group BLOCKS —
                             every crawler, including the citing engines the
                             site policy welcomes, is shut out of a route the
                             inventory declares real.
  S1 sitemap_line_unusable   a Sitemap: line that is not absolute http(s),
                             or whose same-host URL names a file missing
                             under --site-root (the W251 "blocked by
                             robots" class starts here).
  S2 sitemap_line_duplicate  the same normalised Sitemap: URL declared twice.

ADVISORIES (rc-neutral unless --strict):
  A1 named_group_blocks      a route blocked for a NAMED group (expected
                             policy for training-collector bans; listed so
                             the owner can eyeball coverage).
  A2 case_variant_dangling   a G1 rule that WOULD match a route if case were
                             folded — the RFC's case-sensitivity is the
                             trap; the fix is the real casing, not a `*`.
  A3 sitemap_unverified      same-host Sitemap: line, but no --site-root was
                             given, so file existence could not be checked.

rc 0 clean / 1 findings / 2 input law (missing files, unparsable JSON, zero
routes, empty robots). Findings sort by (law, group, pattern).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/robots-route-manifest-sync/v1"
DEFAULT_BASE_URL = "https://jonathonhendersonphd.com"

REGEX_METACHARS = frozenset("^+?[]()|\\")


class InputLaw(Exception):
    """Raised for unusable inputs; maps to rc 2."""


# ---------------------------------------------------------------- robots ---

def parse_robots(text: str) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Split robots.txt into (groups, sitemap_lines).

    groups: [{"uas": [...], "rules": [("allow"|"disallow", raw_value)]}]
    A new User-agent line AFTER rules open a new group (RFC 9309 semantics);
    consecutive UA lines share one group. Fields other than user-agent /
    allow / disallow / sitemap are ignored; empty Disallow values are kept
    and treated as allow-everything, never as a match-all block.
    """
    groups: List[Dict[str, Any]] = []
    sitemaps: List[str] = []
    cur: Optional[Dict[str, Any]] = None
    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        if ":" in line:
            field, value = line.split(":", 1)
        else:
            field, value = line, ""
        field = field.strip().lower()
        value = value.strip()
        if field == "user-agent":
            if cur is None or cur["rules"]:
                cur = {"uas": [], "rules": []}
                groups.append(cur)
            if value:
                cur["uas"].append(value)
        elif field in ("allow", "disallow"):
            if cur is None:
                cur = {"uas": ["*"], "rules": []}
                groups.append(cur)
            cur["rules"].append((field, value))
        elif field == "sitemap":
            if value:
                sitemaps.append(value)
    return groups, sitemaps


def normalize_ua(ua: str) -> str:
    """Google UA token semantics: version suffix and trailing `*` are
    equivalent (`googlebot/1.2` == `googlebot*` == `googlebot`)."""
    token = ua.strip().lower()
    token = token.rstrip("*")
    if "/" in token:
        token = token.split("/", 1)[0]
    return token


def is_wildcard_group(group: Dict[str, Any]) -> bool:
    return all(normalize_ua(u) in ("", "*") for u in group["uas"])


def pattern_to_regex(pattern: str) -> Optional[re.Pattern]:
    """Compile the robots path-match. Returns None for an empty pattern
    (RFC 9309: an empty Disallow must be ignored). Matching is case-
    sensitive; non-anchored patterns are PREFIX matches; a trailing `$`
    anchors the whole pattern; a mid-pattern `$` is a literal character."""
    if not pattern:
        return None
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    parts = ["^"]
    for ch in body:
        if ch == "*":
            parts.append(".*")
        else:
            parts.append(re.escape(ch))
    if anchored:
        parts.append("$")
    return re.compile("".join(parts))


def route_matches(pattern: str, route: str) -> bool:
    rx = pattern_to_regex(pattern)
    if rx is None:
        return False
    return rx.match(route) is not None


def decide(group: Dict[str, Any], route: str) -> Optional[str]:
    """'allow'|'disallow'|None. Longest matching rule wins; allow wins the
    tie (Google precedence). None when the group has no matching rule."""
    best_len = -1
    best_kind: Optional[str] = None
    for kind, value in group["rules"]:
        if not value:
            continue
        if route_matches(value, route):
            n = len(value)
            if n > best_len or (n == best_len and kind == "allow"):
                best_len, best_kind = n, kind
    return best_kind


# -------------------------------------------------------------- manifest ---

def load_manifest(path: Path) -> Tuple[str, List[str]]:
    """Return (base_url, routes-as-absolute-paths). Accepts {"routes":[...]}
    with dict or string entries, a bare list, and paths with or without a
    leading slash."""
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise InputLaw(f"manifest not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise InputLaw(f"manifest unparsable JSON: {path}: {exc}") from exc
    if isinstance(doc, list):
        entries: Any = doc
    elif isinstance(doc, dict) and isinstance(doc.get("routes"), list):
        entries = doc["routes"]
    else:
        raise InputLaw("manifest must be a list or an object with a 'routes' list")
    base_url = DEFAULT_BASE_URL
    if isinstance(doc, dict) and isinstance(doc.get("base_url"), str) and doc["base_url"]:
        base_url = doc["base_url"]
    routes: List[str] = []
    for ent in entries:
        p = ent if isinstance(ent, str) else (ent.get("path") if isinstance(ent, dict) else None)
        if not isinstance(p, str) or not p.strip():
            continue
        if not p.startswith("/"):
            p = "/" + p
        routes.append(p)
    if not routes:
        raise InputLaw("manifest declares zero usable routes")
    return base_url, routes


# ---------------------------------------------------------------- audit ----

def audit(robots_text: str, base_url: str, routes: List[str],
          site_root: Optional[Path]) -> Dict[str, Any]:
    findings: List[Dict[str, str]] = []
    advisories: List[Dict[str, str]] = []
    groups, sitemap_lines = parse_robots(robots_text)

    def add(bucket: List[Dict[str, str]], law: str, group: str,
            pattern: str, detail: str) -> None:
        bucket.append({"law": law, "group": group, "pattern": pattern,
                       "detail": detail})

    for group in groups:
        label = ",".join(group["uas"]) if group["uas"] else "*"
        for kind, value in group["rules"]:
            if not value:
                continue  # empty Disallow = allow all, never a match rule
            meta = sorted({c for c in value if c in REGEX_METACHARS})
            if meta:
                add(findings, "G2 regex_lookalike", label, value,
                    "crawlers read %s literally; robots.txt defines only * and trailing $"
                    % "".join(meta))
            if not value.startswith("/"):
                add(findings, "G3 malformed_rule_path", label, value,
                    "rule path must begin with '/' (RFC 9309); the line is ignored")
                continue
            if any(route_matches(value, r) for r in routes):
                continue
            hit_fold = next((r for r in routes
                             if route_matches(value, r.lower())
                             or route_matches(value.lower(), r)), None)
            add(findings, "G1 glob_matches_no_route", label, value,
                "matches zero of %d manifest routes" % len(routes))
            if hit_fold is not None:
                add(advisories, "A2 case_variant_dangling", label, value,
                    f"would match route {hit_fold} if case folded — paths match case-sensitively")

    wildcard_groups = [g for g in groups if is_wildcard_group(g)]
    named_groups = [g for g in groups if not is_wildcard_group(g)]
    for route in routes:
        for g in wildcard_groups:
            if decide(g, route) == "disallow":
                add(findings, "K1 wildcard_group_blocks", ",".join(g["uas"]) or "*",
                    route, "route is real in the manifest but blocked for every crawler")
        for g in named_groups:
            if decide(g, route) == "disallow":
                add(advisories, "A1 named_group_blocks", ",".join(g["uas"]),
                    route, "blocked for this named group (verify policy intent)")

    base_netloc = urlsplit(base_url).netloc.lower()
    seen: set = set()
    for line in sitemap_lines:
        parts = urlsplit(line)
        scheme = parts.scheme.lower()
        if scheme not in ("http", "https") or not parts.netloc:
            add(findings, "S1 sitemap_line_unusable", "global", line,
                "not an absolute http(s) URL")
            continue
        if parts.query or parts.fragment:
            add(findings, "S1 sitemap_line_unusable", "global", line,
                "Sitemap: URL must be a plain document location (no query/fragment)")
        norm = f"{scheme}://{parts.netloc.lower()}{parts.path}"
        if norm in seen:
            add(findings, "S2 sitemap_line_duplicate", "global", line,
                "same normalised sitemap URL declared twice")
            continue
        seen.add(norm)
        if parts.netloc.lower() == base_netloc and parts.path:
            rel = parts.path.lstrip("/")
            if site_root is not None:
                if not (site_root / rel).is_file():
                    add(findings, "S1 sitemap_line_unusable", "global", line,
                        f"same-host sitemap names {rel}, which is not a file under {site_root}")
            else:
                add(advisories, "A3 sitemap_unverified", "global", line,
                    "same-host sitemap line, but no --site-root: existence unchecked")

    findings.sort(key=lambda f: (f["law"], f["group"], f["pattern"]))
    advisories.sort(key=lambda f: (f["law"], f["group"], f["pattern"]))
    return {
        "schema": SCHEMA,
        "base_url": base_url,
        "route_count": len(routes),
        "group_count": len(groups),
        "sitemap_lines": len(sitemap_lines),
        "findings": findings,
        "advisories": advisories,
    }


# ----------------------------------------------------------------- main ----

def render_md(result: Dict[str, Any]) -> str:
    lines = [
        "# robots.txt ↔ route-manifest sync (W463)",
        "",
        f"- schema: `{result['schema']}`",
        f"- base_url: {result['base_url']}",
        f"- routes: {result['route_count']} · robots groups: {result['group_count']} · sitemap lines: {result['sitemap_lines']}",
        f"- findings: {len(result['findings'])} · advisories: {len(result['advisories'])}",
        "",
    ]
    for title, key in (("Findings", "findings"), ("Advisories", "advisories")):
        lines.append(f"## {title}")
        lines.append("")
        if not result[key]:
            lines.append("_none_")
        else:
            lines.append("|law|group|pattern|detail|")
            lines.append("|---|---|---|---|")
            for f in result[key]:
                pat = f["pattern"].replace("|", "\\|")
                lines.append(f"|{f['law']}|{f['group']}|`{pat}`|{f['detail']}|")
        lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--robots", default="site/robots.txt")
    ap.add_argument("--manifest", required=True,
                    help="static route JSON: {'base_url':..., 'routes':[{'path':...}]}")
    ap.add_argument("--site-root", default=None,
                    help="local directory mirroring the host (enables Sitemap file checks)")
    ap.add_argument("--base-url", default=None,
                    help="override base_url for same-host sitemap resolution")
    ap.add_argument("--strict", action="store_true",
                    help="advisories also move rc to 1")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    args = ap.parse_args(argv)

    robots_path = Path(args.robots)
    if not robots_path.is_file():
        print(f"input law: robots.txt not found: {robots_path}", file=sys.stderr)
        return 2
    robots_text = robots_path.read_text(encoding="utf-8")
    if not robots_text.strip():
        print("input law: robots.txt is empty", file=sys.stderr)
        return 2
    try:
        base_url, routes = load_manifest(Path(args.manifest))
    except InputLaw as exc:
        print(f"input law: {exc}", file=sys.stderr)
        return 2
    if args.base_url:
        base_url = args.base_url
    site_root = Path(args.site_root) if args.site_root else None

    result = audit(robots_text, base_url, routes, site_root)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(result), encoding="utf-8")

    n = len(result["findings"])
    m = len(result["advisories"])
    for f in result["findings"]:
        print(f"FINDING {f['law']} [{f['group']}] {f['pattern']} — {f['detail']}")
    for f in result["advisories"]:
        print(f"advisory {f['law']} [{f['group']}] {f['pattern']} — {f['detail']}")
    print(f"robots-route-sync: {result['route_count']} routes, "
          f"{result['group_count']} groups, {n} findings, {m} advisories")
    if n or (args.strict and m):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
