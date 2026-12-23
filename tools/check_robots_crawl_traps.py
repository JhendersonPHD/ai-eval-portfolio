#!/usr/bin/env python3
"""check_robots_crawl_traps.py — robots.txt crawl-trap & HTTPS sitemap
declaration verifier (TXT -> MD).

Schema: l3-portfolio/robots-crawl-traps/v1

Answers one question about a robots.txt DRAFT, before it is deployed: does it
trap the crawler it is supposed to guide, and does it declare a sitemap the
crawler can actually fetch?

Divergence from ``scripts/check_robots_canonical.py`` (W342, schema
``l3-portfolio/robots-canonical/v1``): that auditor cross-checks robots.txt
against a RENDERED site tree — it needs ``--site`` with ``*.html`` pages, and
its sitemap laws are host-and-scheme parity against a canonical host constant.
It cannot run on a bare file, so a robots.txt that is wrong on its own terms
ships unnoticed until the site it describes exists. This tool reads ONLY the
robots.txt text: no site, no HTML, no host constant, no network. The one
deliberate overlap is the HTTPS requirement — W342's ``robots_sitemap_scheme``
cannot fire without a site tree, and a pre-deploy draft is exactly when a
downgraded scheme is cheapest to fix.

Everything here is grounded in RFC 9309 (Robots Exclusion Protocol) and
Google's published interpretation of it; see SOURCES below.

Exit codes: 0 clean, 2 findings, 1 usage-or-IO.
Deterministic: no clock, no RNG, no network.

Laws (findings, exit 2):
  T1 site_wide_disallow    ``Disallow: /`` (or ``/*``) in a group whose
                           user-agent is ``*``. The crawler is locked out of
                           the whole site; per Google, blocked URLs can still
                           be INDEXED without ever being crawled, so this also
                           destroys the snippets. A named-agent group blocking
                           itself is intentional and never flagged.
  T2 sitemap_blocked       a declared ``Sitemap:`` URL whose own path is
                           disallowed for ``*``. The file advertises a sitemap
                           and forbids the fetch in the same breath.
  T3 sitemap_not_absolute  a ``Sitemap:`` value that is not a fully qualified
                           URL. Google's spec: it "must be a fully qualified
                           URL, including the protocol and host".
  T4 sitemap_not_https     a ``Sitemap:`` URL whose scheme is not ``https``.
  T5 sitemap_missing       no ``Sitemap:`` directive at all.
  T6 sitemap_duplicate     the same Sitemap URL declared more than once.
  T7 rule_outside_group    an ``Allow``/``Disallow`` rule before any
                           ``User-agent`` line. RFC 9309 §2.2.1 groups are
                           opened by user-agent lines, so a leading rule is
                           not in any group and is silently ignored — the
                           quietest trap in the format.

Advisories (rc-neutral, W262 warning-vs-violation split):
  A1 unsupported_directive crawl-delay / noindex / host / request-rate. Google
                           ignores these in robots.txt; ``noindex`` in
                           particular is a trap because it looks like it works
                           and cannot.
  A2 empty_disallow        ``Disallow:`` with no path. Google: "Crawlers ignore
                           the rule without a path" — it means allow-everything,
                           almost never the intent.
  A3 group_without_rules   a user-agent group carrying no rules (RFC 9309: the
                           last group may have no rules, meaning allow all).
  A4 malformed_line        a non-blank, non-comment line with no ``:``.
  A5 sitemap_not_xml       a declared sitemap path with no ``.xml``/``.xml.gz``
                           suffix. A sitemap index may be named anything, so
                           this is disclosed, never a finding.

SOURCES (live, 2026-12-23):
  https://www.rfc-editor.org/rfc/rfc9309.html — group grammar (§2.2.1), the
    user-agent line opening a group, the last group may have no rules.
  https://developers.google.com/crawling/docs/robots-txt/robots-txt-spec —
    "The absoluteURL line points to the location of a sitemap or sitemap index
    file. It must be a fully qualified URL, including the protocol and host,
    and doesn't have to be URL-encoded. The URL doesn't have to be on the same
    host as the robots.txt file."
  https://developers.google.com/search/reference/robots_txt — "Crawlers ignore
    the rule without a path."
  https://developers.google.com/search/docs/crawling-indexing/block-indexing —
    "For the noindex rule to be effective, the page or resource must not be
    blocked by a robots.txt file."
  https://developers.google.com/crawling/docs/robots-txt/useful-robots-txt-rules —
    URLs from a fully blocked site may still be indexed.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/robots-crawl-traps/v1"
DEFAULT_TITLE = "robots.txt crawl-trap & sitemap audit"

EXIT_CLEAN = 0
EXIT_USAGE = 1
EXIT_FINDINGS = 2

GROUP_FIELDS = ("user-agent",)
RULE_FIELDS = ("allow", "disallow")
# Directives a crawler reads but Google does not act on, plus the classic
# noindex trap. Disclosed as A1 so a draft does not ship believing in them.
UNSUPPORTED_FIELDS = ("crawl-delay", "noindex", "host", "request-rate")
KNOWN_FIELDS = GROUP_FIELDS + RULE_FIELDS + ("sitemap",) + UNSUPPORTED_FIELDS

SITEMAP_SUFFIXES = (".xml", ".xml.gz")
SITE_WIDE_PATTERNS = ("/", "/*")


def _strip_comment(line: str) -> str:
    """RFC 9309 §2.1: a comment begins at the first ``#`` and runs to EOL."""
    return line.split("#", 1)[0].strip()


def parse(text: str) -> Dict[str, Any]:
    """Parse robots.txt into groups, sitemaps and per-line anomalies.

    ``Sitemap:`` is deliberately NOT group-scoped: the directive is global, so
    a ``Sitemap:`` line written inside a group still applies to every crawler.
    """
    groups: List[Dict[str, Any]] = []
    sitemaps: List[Dict[str, Any]] = []
    anomalies: List[Dict[str, Any]] = []

    current: Optional[Dict[str, Any]] = None
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = _strip_comment(raw)
        if not line:
            continue
        if ":" not in line:
            anomalies.append({"line": lineno, "kind": "malformed_line", "text": line})
            continue
        name, _, value = line.partition(":")
        name = name.strip().lower()
        value = value.strip()

        if name == "user-agent":
            if current is None or current["rules"]:
                current = {"agents": [], "rules": [], "line": lineno}
                groups.append(current)
            current["agents"].append(value)
        elif name in RULE_FIELDS:
            if current is None or not current["agents"]:
                anomalies.append({"line": lineno, "kind": "rule_outside_group",
                                  "text": f"{name}: {value}"})
                continue
            current["rules"].append({"field": name, "value": value, "line": lineno})
        elif name == "sitemap":
            sitemaps.append({"value": value, "line": lineno})
        elif name in UNSUPPORTED_FIELDS:
            anomalies.append({"line": lineno, "kind": "unsupported_directive",
                              "text": f"{name}: {value}"})
        else:
            anomalies.append({"line": lineno, "kind": "unknown_field",
                              "text": f"{name}: {value}"})

    return {"groups": groups, "sitemaps": sitemaps, "anomalies": anomalies}


def _rule_regex(pattern: str) -> "re.Pattern[str]":
    """RFC 9309 §2.2.2 path matching: ``*`` is any sequence, a trailing ``$``
    anchors, otherwise the pattern is a prefix match."""
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    out = []
    for char in body:
        if char == "*":
            out.append(".*")
        else:
            out.append(re.escape(char))
    return re.compile("^" + "".join(out) + ("$" if anchored else ""))


def _matches(pattern: str, path: str) -> bool:
    if not pattern:
        return False  # a rule with no path is ignored, so it never matches
    return bool(_rule_regex(pattern).match(path))


def decide(rules: List[Dict[str, Any]], path: str) -> Optional[str]:
    """Most-specific-rule-wins, ties to the less restrictive ``allow``.

    Google: the longest matching pattern decides; when an Allow and a Disallow
    tie on length, the less restrictive one (allow) wins.
    """
    best: Optional[Tuple[int, str]] = None
    for rule in rules:
        value = rule["value"]
        if not _matches(value, path):
            continue
        length = len(value)
        field = rule["field"]
        if best is None or length > best[0] or (length == best[0] and field == "allow"):
            best = (length, field)
    return best[1] if best else None


def _star_rules(groups: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Every rule from every group whose user-agent is ``*``, merged.

    A file may repeat ``User-agent: *`` in more than one group; all of them
    apply to the same crawler, so the trap analysis has to see them together.
    """
    merged: List[Dict[str, Any]] = []
    for group in groups:
        if any(agent.strip() == "*" for agent in group["agents"]):
            merged.extend(group["rules"])
    return merged


def _finding(name: str, line: int, law: str, kind: str, detail: str) -> Dict[str, Any]:
    return {"file": name, "line": line, "law": law, "kind": kind, "detail": detail}


def _advisory(name: str, line: int, code: str, kind: str, detail: str) -> Dict[str, Any]:
    return {"file": name, "line": line, "advisory": code, "kind": kind, "detail": detail}


def analyze_text(text: str, name: str = "robots.txt") -> Dict[str, Any]:
    """Audit one robots.txt document. Pure function of ``(text, name)``."""
    parsed = parse(text)
    groups = parsed["groups"]
    sitemaps = parsed["sitemaps"]
    star = _star_rules(groups)

    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []

    # T1 — a wildcard group that locks the crawler out of everything.
    for group in groups:
        if not any(agent.strip() == "*" for agent in group["agents"]):
            continue
        for rule in group["rules"]:
            if rule["field"] == "disallow" and rule["value"] in SITE_WIDE_PATTERNS:
                findings.append(_finding(
                    name, rule["line"], "T1", "site_wide_disallow",
                    f"Disallow: {rule['value']} for User-agent: * blocks the whole "
                    f"site; blocked URLs can still be indexed without being "
                    f"crawled, so snippets break too"))

    # T5 — no sitemap declaration at all.
    if not sitemaps:
        findings.append(_finding(
            name, 0, "T5", "sitemap_missing",
            "no Sitemap: directive: crawlers must guess or read the sitemap "
            "from elsewhere"))

    seen: Dict[str, int] = {}
    for entry in sitemaps:
        value = entry["value"]
        line = entry["line"]

        # T6 — the same sitemap advertised twice.
        if value in seen:
            findings.append(_finding(
                name, line, "T6", "sitemap_duplicate",
                f"Sitemap: {value} already declared on line {seen[value]}"))
        else:
            seen[value] = line

        parts = urlsplit(value)
        absolute = bool(parts.scheme and parts.netloc)

        # T3 — not a fully qualified URL.
        if not absolute:
            findings.append(_finding(
                name, line, "T3", "sitemap_not_absolute",
                f"Sitemap: {value} is not a fully qualified URL; the spec "
                f"requires protocol and host"))
            continue

        # T4 — a scheme that is not https.
        if parts.scheme.lower() != "https":
            findings.append(_finding(
                name, line, "T4", "sitemap_not_https",
                f"Sitemap: {value} uses scheme {parts.scheme!r}, not https"))

        # T2 — the sitemap's own path is disallowed for the wildcard crawler.
        target = parts.path + (f"?{parts.query}" if parts.query else "")
        verdict = decide(star, target)
        if verdict == "disallow":
            findings.append(_finding(
                name, line, "T2", "sitemap_blocked",
                f"Sitemap: {value} is declared while path {target!r} is "
                f"disallowed for User-agent: *: the file forbids the fetch it "
                f"advertises"))

        # A5 — a declared sitemap that does not look like one.
        if not parts.path.lower().endswith(SITEMAP_SUFFIXES):
            advisories.append(_advisory(
                name, line, "A5", "sitemap_not_xml",
                f"Sitemap: {value} has no .xml/.xml.gz suffix; a sitemap index "
                f"may legitimately be named anything"))

    for group in groups:
        # A3 — a group that carries no rules.
        if not group["rules"]:
            advisories.append(_advisory(
                name, group["line"], "A3", "group_without_rules",
                f"User-agent: {', '.join(group['agents'])} has no rules, which "
                f"means allow-all"))
        for rule in group["rules"]:
            # A2 — an empty Disallow, which means the opposite of what it reads like.
            if rule["field"] == "disallow" and not rule["value"]:
                advisories.append(_advisory(
                    name, rule["line"], "A2", "empty_disallow",
                    "Disallow: with no path is ignored, so it means "
                    "allow-everything"))

    for anomaly in parsed["anomalies"]:
        kind = anomaly["kind"]
        if kind == "rule_outside_group":
            findings.append(_finding(
                name, anomaly["line"], "T7", "rule_outside_group",
                f"{anomaly['text']} appears before any User-agent line, so it "
                f"is in no group and is silently ignored"))
        elif kind == "unsupported_directive":
            advisories.append(_advisory(
                name, anomaly["line"], "A1", "unsupported_directive",
                f"{anomaly['text']} is not acted on in robots.txt; noindex in "
                f"particular cannot work here"))
        elif kind == "malformed_line":
            advisories.append(_advisory(
                name, anomaly["line"], "A4", "malformed_line",
                f"{anomaly['text']!r} has no ':' and is not a directive"))
        else:
            advisories.append(_advisory(
                name, anomaly["line"], "A4", "unknown_field",
                f"{anomaly['text']} is not a robots.txt field"))

    findings.sort(key=lambda f: (f["file"], f["law"], f["line"], f["kind"]))
    advisories.sort(key=lambda a: (a["file"], a["advisory"], a["line"], a["kind"]))

    return {
        "name": name,
        "groups": len(groups),
        "user_agents": sorted({a.strip() for g in groups for a in g["agents"]}),
        "rules": sum(len(g["rules"]) for g in groups),
        "sitemaps": [s["value"] for s in sitemaps],
        "site_wide_disallow": any(f["law"] == "T1" for f in findings),
        "findings": findings,
        "advisories": advisories,
    }


def analyze_files(documents: Dict[str, str]) -> Dict[str, Any]:
    """Audit several robots.txt documents into one deterministic report."""
    docs: List[Dict[str, Any]] = []
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    for name in sorted(documents):
        doc = analyze_text(documents[name], name)
        docs.append({k: v for k, v in doc.items()
                     if k not in ("findings", "advisories")})
        findings.extend(doc["findings"])
        advisories.extend(doc["advisories"])
    findings.sort(key=lambda f: (f["file"], f["law"], f["line"], f["kind"]))
    advisories.sort(key=lambda a: (a["file"], a["advisory"], a["line"], a["kind"]))
    return {
        "schema": SCHEMA,
        "documents": docs,
        "findings": findings,
        "advisories": advisories,
        "exit_code": EXIT_FINDINGS if findings else EXIT_CLEAN,
    }


def render_markdown(report: Dict[str, Any], title: Optional[str] = None) -> str:
    out: List[str] = []
    out.append(f"# {title or DEFAULT_TITLE} — {len(report['documents'])} file(s)")
    out.append("")
    out.append(f"_Schema: {report['schema']}_")
    out.append("")
    out.append("## Documents")
    out.append("")
    out.append("| File | Groups | Rules | Sitemaps | Site-wide block |")
    out.append("|------|-------:|------:|---------:|:---------------:|")
    for d in report["documents"]:
        out.append(f"| {d['name']} | {d['groups']} | {d['rules']} | "
                   f"{len(d['sitemaps'])} | "
                   f"{'yes' if d['site_wide_disallow'] else 'no'} |")
    out.append("")
    out.append("## Findings")
    out.append("")
    if not report["findings"]:
        out.append("_None._")
    else:
        out.append("| File | Line | Law | Kind | Detail |")
        out.append("|------|-----:|-----|------|--------|")
        for f in report["findings"]:
            out.append(f"| {f['file']} | {f['line']} | {f['law']} | "
                       f"{f['kind']} | {f['detail']} |")
    out.append("")
    out.append("## Advisories")
    out.append("")
    if not report["advisories"]:
        out.append("_None._")
    else:
        out.append("| File | Line | Advisory | Kind | Detail |")
        out.append("|------|-----:|----------|------|--------|")
        for a in report["advisories"]:
            out.append(f"| {a['file']} | {a['line']} | {a['advisory']} | "
                       f"{a['kind']} | {a['detail']} |")
    out.append("")
    out.append(f"_Total: {len(report['findings'])} finding(s), "
               f"{len(report['advisories'])} advisory(ies)._")
    out.append("")
    return "\n".join(out)


def render_json(report: Dict[str, Any], title: Optional[str] = None) -> str:
    payload = dict(report)
    if title:
        payload["title"] = title
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="check_robots_crawl_traps.py",
        description="Audit robots.txt drafts for crawl traps and HTTPS sitemap "
                    "declarations.")
    parser.add_argument("paths", nargs="+", metavar="ROBOTS",
                        help="robots.txt file(s) to audit")
    parser.add_argument("--json", action="store_true",
                        help="emit JSON instead of Markdown")
    parser.add_argument("--out", metavar="PATH", help="write the report here")
    parser.add_argument("--title", metavar="TEXT", help="override the H1 title")
    parser.add_argument("--quiet", action="store_true",
                        help="suppress stdout (implies --out)")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return EXIT_USAGE if exc.code else EXIT_CLEAN

    documents: Dict[str, str] = {}
    for raw in args.paths:
        path = Path(raw)
        try:
            documents[path.name] = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"check_robots_crawl_traps.py: cannot read {path}: {exc}",
                  file=sys.stderr)
            return EXIT_USAGE

    report = analyze_files(documents)
    rendered = (render_json(report, args.title) if args.json
                else render_markdown(report, args.title))

    if args.out:
        out_path = Path(args.out)
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(rendered, encoding="utf-8")
        except OSError as exc:
            print(f"check_robots_crawl_traps.py: cannot write {out_path}: {exc}",
                  file=sys.stderr)
            return EXIT_USAGE

    if not args.quiet:
        sys.stdout.write(rendered)

    return report["exit_code"]


if __name__ == "__main__":  # pragma: no cover - CLI entry
    sys.exit(main())
