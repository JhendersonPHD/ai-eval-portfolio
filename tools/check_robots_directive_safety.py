#!/usr/bin/env python3
"""check_robots_directive_safety.py — W361 robots.txt ROUTE-RESOLUTION auditor.

Schema: ``l3-portfolio/robots-directive-safety/v1``. Stdlib only, offline,
read-only. Deterministic: no clock, no RNG, no network.

The question this tool answers — the one the sibling robots auditors cannot:

    **Given the production robots.txt, does every public portfolio route and
    every declared sitemap URL actually RESOLVE to allow for the crawlers that
    must see them — and do the deliberately-blocked agents actually stay
    blocked?**

Division of labour (verified against the sibling docstrings):
  * ``check_robots_crawl_traps.py`` (T1-T7)  — robots.txt DRAFT syntax traps:
    site-wide lockout of ``*``, sitemap URL absolute/https/missing/duplicate,
    rule-before-group. It never resolves a concrete route against the rules.
  * ``scripts/check_robots_canonical.py`` (W342) — robots vs a RENDERED site
    tree, host/scheme parity against a canonical host constant.
  * THIS tool — the RFC 9309 matching engine (§2.2.2.1: wildcard ``*``,
    end-anchor ``$``, LONGEST-MATCH-WINS; Google's documented equal-length tie
    -> Allow; §3.2.1 first-matching-group precedence) applied per user-agent
    to a set of REAL required routes taken from the sitemap locs
    (``--sitemap``), declared ``Sitemap:`` paths, and ``--require`` paths. It
    catches the class a syntax linter cannot: a permissive-looking file whose
    specific Allow/Disallow interactions silently lock a portfolio page out of
    a citing bot, or whose block-intent group LEAKS pages to a training-data
    collector — contradicting the 2026-11-30 cite-not-scrape policy (W27-336).

Laws (SEVERE — findings; exit code 1):
  S1 public_route_blocked        a required route resolves to Disallow for a
                                 --check-agent (default ``*``). Production
                                 rules must never block public portfolio
                                 routes or sitemap links.
  S2 block_intent_leaks_route    an explicit-agent group carrying a non-empty
                                 Disallow (evidence of intent to block) still
                                 resolves a required route to allow — the
                                 block is incomplete; those agents keep
                                 crawling portfolio pages.
  S3 rule_line_ignored_overlong  a rule or sitemap line exceeding 500 bytes is
                                 silently dropped per RFC 9309 §2.2.2.2 — a
                                 directive the author believes is enforced is
                                 dead text.
  S5 sitemap_host_not_canonical  a declared ``Sitemap:`` URL whose host differs
                                 from --canonical-host (Google: sitemaps must
                                 be served from, or verified for, the same
                                 host as the declaring robots.txt).
Advisories (never change the exit code):
  N1 agent_case_drift            one crawler token appears in two groups
                                 differing only by case; §3.2.1 makes the
                                 SECOND group dead text.
  N3 block_intent_subpath_only   a block-intent group never disallows a bare
                                 ``/`` or ``/*`` — most routes stay open to
                                 that collector; verify this is deliberate.
  N5 tie_precedence_ambiguous    an equal-length Allow and Disallow both match
                                 a checked route; RFC 9309 leaves ties
                                 undefined (Google resolves Allow-first;
                                 other parsers may not).

Exit codes: 0 = clean, 1 = findings, 2 = unreadable input / bad arguments.
(Same 0/1/2 family as check_h3_archetype_diversity.py and
check_sitemap_lastmod_freshness.py; the older robots tools use 0/2/1.)

CLI:
    robots_paths...               robots.txt documents (positional, repeatable)
    --sitemap PATH                sitemap XML; its <loc> paths join the
                                  required-route set (parser imported from the
                                  priority sibling — no duplicated XML code)
    --require /PATH               extra required public route (repeatable)
    --check-agent AGENT           agent to simulate besides '*' (repeatable)
    --canonical-host HOST         expected host for declared Sitemap URLs (S5)
    --json / --md / --quiet       payload forms

Importable API: ``parse_robots(text)``; ``resolve(groups, agent, path)`` ->
None (allowed) or {verb, pattern, line, tie}; ``audit(...)`` -> payload.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_sitemap_lastmod_priority import parse_sitemap  # noqa: E402

SCHEMA = "l3-portfolio/robots-directive-safety/v1"
SEVERE = ("S1", "S2", "S3", "S5")
ADVISORY = ("N1", "N3", "N5")
_KINDS = {
    "S1": "public_route_blocked",
    "S2": "block_intent_leaks_route",
    "S3": "rule_line_ignored_overlong",
    "S5": "sitemap_host_not_canonical",
    "N1": "agent_case_drift",
    "N3": "block_intent_subpath_only",
    "N5": "tie_precedence_ambiguous",
}
_LINE_CAP = 500  # RFC 9309 §2.2.2.2: lines longer than 500 chars MUST be ignored


def _pattern_regex(pattern):
    """RFC 9309 §2.2.2.1 path-pattern -> compiled prefix-matching regex.
    '*' matches any sequence; a trailing '$' anchors the end; an inner '$' is
    literal; every other metacharacter (path dots, +, ?) is escaped."""
    out = []
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    for ch in body:
        out.append(".*" if ch == "*" else re.escape(ch))
    src = "^" + "".join(out) + ("$" if anchored else "")
    return re.compile(src)


def pattern_matches(pattern, path):
    """Empty pattern never blocks (an empty Disallow MEANS allow)."""
    if pattern == "":
        return False
    return bool(_pattern_regex(pattern).match(path))


def parse_robots(text):
    """robots.txt text -> {groups, sitemaps, errors}.

    Each group: {line, agents:[(token,line)], rules:[(verb,pattern,line)],
    ignored:[{line,verb,detail}], orphan:bool}. Consecutive user-agent lines
    open ONE group (RFC 9309 §2.2.1); the first rule closes the agent list,
    later rules join the same group; a rule with no preceding group is
    recorded as an ORPHAN wildcard group (crawl_traps' T7 owns that fault).
    Over-cap rule/sitemap lines land in ``ignored`` (S3), excluded from
    matching exactly as a conformant crawler excludes them.
    """
    groups = []
    sitemaps = []
    ignored_sitemaps = []
    errors = []
    cur = None            # group whose agent-list is still open
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        over = len(line) > _LINE_CAP
        if ":" not in line:
            errors.append({"line": lineno, "kind": "malformed_line",
                           "detail": "non-blank line without ':'"})
            cur = None
            continue
        field, _, value = line.partition(":")
        field = field.strip().lower()
        value = value.strip()
        if field == "user-agent":
            if cur is None or cur["rules"]:
                cur = {"line": lineno, "agents": [], "rules": [],
                       "ignored": []}
                groups.append(cur)
            if value:
                cur["agents"].append((value, lineno))
            else:
                errors.append({"line": lineno, "kind": "empty_user_agent",
                               "detail": "user-agent line with no token"})
        elif field in ("allow", "disallow"):
            verb = "allow" if field == "allow" else "disallow"
            if cur is None:
                cur = {"line": lineno, "agents": [("*", lineno)], "rules": [],
                       "ignored": [], "orphan": True}
                groups.append(cur)
            if over:
                cur["ignored"].append(
                    {"line": lineno, "verb": verb,
                     "detail": "%s line is %d characters (> %d); RFC 9309 "
                               "§2.2.2.2 requires parsers to IGNORE the line "
                               "— the directive is dead text"
                               % (field, len(line), _LINE_CAP)})
            else:
                cur["rules"].append((verb, value, lineno))
        elif field == "sitemap":
            if over:
                ignored_sitemaps.append({"line": lineno,
                                         "detail": "Sitemap line exceeds %d "
                                                   "characters; ignored"
                                                   % _LINE_CAP})
            else:
                sitemaps.append((value, lineno))
        # any other field: unknown directive — crawl_traps A1 owns it here
    return {"groups": groups, "sitemaps": sitemaps,
            "ignored_sitemaps": ignored_sitemaps, "errors": errors}



def resolve(groups, agent, path):
    """Simulate one crawler's decision for `agent` visiting `path`.

    None => no rule matched => the crawler MAY fetch. Otherwise
    {verb, pattern, line, tie}: 'disallow' => blocked. Group selection:
    the FIRST group whose agent list contains `agent` (case-folded, RFC 9309
    §2.2.2.3 + §3.2.1); with no exact group, the first wildcard ``*`` group.
    Within the group the LONGEST matching pattern wins; an equal-length
    Allow/Disallow conflict resolves to allow (Google's documented tie-break)
    with ``tie`` set for N5.
    """
    chosen = None
    wildcard = None
    for g in groups:
        toks = [a.lower() for a, _ in g["agents"]]
        if chosen is None and agent.lower() in toks:
            chosen = g
            break
        if wildcard is None and "*" in toks:
            wildcard = g
    g = chosen if chosen is not None else wildcard
    if g is None:
        return None
    best = None
    tie = False
    for (verb, pattern, line) in g["rules"]:
        if pattern_matches(pattern, path):
            key = len(pattern)
            if best is None or key > best[0]:
                best = (key, verb, pattern, line)
            elif key == best[0] and verb != best[1]:
                tie = True
                if verb == "allow":
                    best = (key, "allow", pattern, line)
    if best is None:
        return None
    return {"verb": best[1], "pattern": best[2], "line": best[3], "tie": tie}


def routes_from_sitemap(path):
    """<loc> paths from a sitemap XML, or None when unreadable/unparseable."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    doc = parse_sitemap(text, str(path))
    if doc["errors"]:
        return None
    out = []
    for e in doc["entries"]:
        loc = e["loc"]
        if not loc:
            continue
        m = re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://[^/]*(/[^?#]*)", loc)
        if m:
            out.append(m.group(1))
    return out


def audit_file(robots_path, routes, check_agents, canonical_host,
               findings, advisories):
    try:
        text = Path(robots_path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return {"file": str(robots_path), "read_error": str(exc)}
    parsed = parse_robots(text)
    groups = parsed["groups"]

    def fire(law, line, detail, extra=None):
        rec = {"file": str(robots_path), "line": line, "law": law,
               "kind": _KINDS[law], "detail": detail}
        if extra:
            rec.update(extra)
        findings.append(rec)

    def adv(law, line, detail, extra=None):
        rec = {"file": str(robots_path), "line": line, "law": law,
               "kind": _KINDS[law], "detail": detail}
        if extra:
            rec.update(extra)
        advisories.append(rec)

    for g in groups:
        for ig in g["ignored"]:
            fire("S3", ig["line"], ig["detail"])
    for ig in parsed["ignored_sitemaps"]:
        fire("S3", ig["line"], ig["detail"])

    # S5: declared sitemap host must be the canonical host
    for (url, line) in parsed["sitemaps"]:
        if canonical_host:
            m = re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://([^/?#:]+)", url)
            host = m.group(1).lower() if m else ""
            if host and host != canonical_host.lower():
                fire("S5", line, "declared Sitemap host %r differs from the "
                                  "canonical host %r; a sitemap must be "
                                  "served from (or separately verified for) "
                                  "the host whose robots.txt declares it — "
                                  "cross-host declarations are ignored by "
                                  "Google" % (host, canonical_host))

    # required routes: explicit --require, --sitemap locs, declared Sitemap:
    req = list(routes)
    declared = []
    for (url, _line) in parsed["sitemaps"]:
        m = re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://[^/]*(/[^?#]*)", url)
        if m and m.group(1) not in req:
            req.append(m.group(1))
            declared.append(m.group(1))

    # S1 + N5: per required route, per check agent
    for path in req:
        for agent in check_agents:
            res = resolve(groups, agent, path)
            if res is None:
                continue
            if res["verb"] == "disallow":
                fire("S1", res["line"], "required public route %r is BLOCKED "
                                        "for agent %r by 'Disallow: %s' — "
                                        "production rules must not lock "
                                        "portfolio routes or sitemap links "
                                        "away from crawlers that must see "
                                        "them" % (path, agent,
                                                  res["pattern"]),
                     {"route": path, "agent": agent})
            if res["tie"]:
                adv("N5", res["line"], "route %r for agent %r matches "
                                        "equal-length Allow and Disallow "
                                        "patterns ('%s'); RFC 9309 leaves ties "
                                        "undefined (Google: Allow wins, other "
                                        "parsers may block)"
                    % (path, agent, res["pattern"]),
                    {"route": path, "agent": agent})

    # S2 + N3: block-intent groups (explicit agents, >=1 non-empty disallow)
    for g in groups:
        dis = [r for r in g["rules"] if r[0] == "disallow" and r[1]]
        if not dis or any(a == "*" for a, _ in g["agents"]):
            continue
        intent_line = dis[0][2]
        for agent, aline in g["agents"]:
            for path in req:
                res = resolve(groups, agent, path)
                if res and res["verb"] == "disallow":
                    continue
                fire("S2", intent_line, "group '%s' (user-agent line %d) "
                                        "carries Disallow rules (block intent) "
                                        "yet required route %r resolves to "
                                        "ALLOW for it — the block leaks; the "
                                        "collector still crawls portfolio "
                                        "content (cite-not-scrape policy "
                                        "W27-336)" % (agent, aline, path),
                     {"route": path, "agent": agent})
        if not any(r[1] in ("/", "/*") for r in dis):
            adv("N3", intent_line, "group %s only disallows subpaths, never a "
                                   "bare '/' — the agent can still crawl "
                                   "routes outside the listed subpaths; "
                                   "confirm this is deliberate"
                % ", ".join(a for a, _ in g["agents"]))

    # N1: same crawler token in two groups, case-only difference
    first_seen = {}
    for g in groups:
        for (agent, aline) in g["agents"]:
            key = agent.lower()
            if key in first_seen and first_seen[key][0] != agent:
                adv("N1", aline, "user-agent '%s' (line %d) duplicates '%s' "
                                 "(line %d) differing only by case; §3.2.1 "
                                 "gives the FIRST matching group precedence, "
                                 "so the later group's rules are dead text"
                    % (agent, aline, first_seen[key][0], first_seen[key][1]))
            elif key not in first_seen:
                first_seen[key] = (agent, aline)
    return {"file": str(robots_path), "groups": len(groups),
            "rules": sum(len(g["rules"]) for g in groups),
            "sitemaps": len(parsed["sitemaps"]),
            "parse_notes": len(parsed["errors"]),
            "required_routes": len(req), "declared_paths": declared}


def audit(robots_paths, sitemaps=(), requires=(), check_agents=("*",),
          canonical_host=None):
    routes = list(requires)
    for sp in sitemaps:
        locs = routes_from_sitemap(sp)
        if locs is None:
            return {"schema": SCHEMA, "error": "unreadable or unparseable "
                                               "sitemap: %s" % sp,
                    "findings": [], "advisories": [], "files": [],
                    "routes_required": [], "check_agents": list(check_agents),
                    "canonical_host": canonical_host, "files_scanned": 0,
                    "read_errors": 0,
                    "by_law": {k: 0 for k in SEVERE},
                    "advisories_by_law": {k: 0 for k in ADVISORY}}
        routes += locs
    routes = list(dict.fromkeys(routes))
    findings = []
    advisories = []
    files = [audit_file(rp, routes, check_agents, canonical_host, findings,
                        advisories) for rp in robots_paths]
    routes = list(dict.fromkeys(
        routes + [p for f in files for p in f.get("declared_paths", [])]))
    order = {str(rp): i for i, rp in enumerate(robots_paths)}
    key = lambda x: (order.get(x["file"], 0), x["line"], x["law"])
    findings.sort(key=key)
    return {"schema": SCHEMA, "routes_required": routes,
            "check_agents": list(check_agents),
            "canonical_host": canonical_host,
            "files_scanned": len(files),
            "read_errors": sum(1 for f in files if "read_error" in f),
            "by_law": {k: sum(1 for f in findings if f["law"] == k)
                       for k in SEVERE},
            "advisories_by_law": {k: sum(1 for a in advisories
                                         if a["law"] == k) for k in ADVISORY},
            "findings": findings, "advisories": advisories, "files": files}


def render_md(res):
    L = ["# robots directive safety audit", "",
         "schema: %s" % SCHEMA,
         "required routes: %d | check agents: %s | canonical host: %s"
         % (len(res["routes_required"]), ", ".join(res["check_agents"]),
            res["canonical_host"]), ""]
    for k in SEVERE:
        L.append("%s %s: %d" % (k, _KINDS[k], res["by_law"][k]))
    for k in ADVISORY:
        L.append("%s %s (advisory): %d" % (k, _KINDS[k],
                                           res["advisories_by_law"][k]))
    L.append("")
    for f in res["files"]:
        L.append("## %s" % f["file"])
        if "read_error" in f:
            L.append("read error: %s" % f["read_error"])
            L.append("")
            continue
        L.append("groups: %d | rules: %d | sitemaps: %d | parse notes: %d"
                 % (f["groups"], f["rules"], f["sitemaps"], f["parse_notes"]))
        rows = [x for x in res["findings"] if x["file"] == f["file"]]
        advs = [x for x in res["advisories"] if x["file"] == f["file"]]
        if rows:
            L.append("")
            L.append("### Findings")
            for x in rows:
                L.append("- line %d: [%s] %s" % (x["line"], x["law"],
                                                 x["detail"]))
        if advs:
            L.append("")
            L.append("### Advisories")
            for x in advs:
                L.append("- line %d: [%s] %s" % (x["line"], x["law"],
                                                 x["detail"]))
        L.append("")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Simulate RFC 9309 route resolution for portfolio robots"
                    " .txt: required routes must stay open, block intents"
                    " must stay closed")
    ap.add_argument("robots_paths", nargs="+")
    ap.add_argument("--sitemap", action="append", default=[], dest="sitemaps")
    ap.add_argument("--require", action="append", default=[], dest="requires")
    ap.add_argument("--check-agent", action="append", default=["*"],
                    dest="agents")
    ap.add_argument("--canonical-host", default=None)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--json", action="store_true")
    g.add_argument("--md", action="store_true")
    g.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    for rp in args.robots_paths:
        if not os.path.isfile(rp):
            sys.stderr.write("error: robots file not found: %s\n" % rp)
            return 2
    for sp in args.sitemaps:
        if not os.path.isfile(sp):
            sys.stderr.write("error: sitemap not found: %s\n" % sp)
            return 2
    res = audit(args.robots_paths, sitemaps=args.sitemaps,
                requires=args.requires, check_agents=tuple(args.agents),
                canonical_host=args.canonical_host)
    if res.get("error"):
        sys.stderr.write("error: %s\n" % res["error"])
        return 2
    if not args.quiet:
        if args.json:
            print(json.dumps(res, indent=2, sort_keys=True))
        elif args.md:
            print(render_md(res))
        else:
            for x in res["findings"]:
                print("%s:%d: [%s] %s" % (x["file"], x["line"], x["law"],
                                          x["detail"]))
            for x in res["advisories"]:
                print("%s:%d: (advisory) [%s] %s" % (x["file"], x["line"],
                                                     x["law"], x["detail"]))
    return 1 if res["findings"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
