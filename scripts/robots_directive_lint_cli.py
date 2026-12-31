#!/usr/bin/env python3
"""robots_directive_lint_cli.py — offline robots.txt directive-lint CLI (W509).

Schema: l3-portfolio/robots-directive-lint/v1. Stdlib only, no network, no
clock, read-only, deterministic (sort_keys JSON; findings ordered by
(file, line, law-index)).

Answers the question the four robots siblings never ask about the file
*itself*: which lines in this robots.txt are DEAD TEXT — rules a conforming
crawler can never reach, subsume, or void — plus the parse facts (RFC 9309
path-pattern grammar, 500 KiB processing ceiling) that silently truncate
policy.

DIVERGENCE (verified against sibling sources 2026-12-29):
  * tools/check_robots_crawl_traps.py (T1-T7/A1-A5) audits a DRAFT for traps:
    site-wide block, sitemap URL hygiene, orphan rule-before-group. It never
    compares two rules inside one group, never measures file bytes, never
    looks across files.
  * tools/check_robots_directive_safety.py (W361 S1/S2/S3/S5, N1/N3/N5)
    RESOLVES concrete routes (--require / sitemap locs) against the file, so
    it needs a route set; its S3 is the 500-BYTE LINE cap. This CLI needs no
    routes at all: it finds structurally dead rules in the file as text, and
    L1/L2 are the 500-KiB FILE ceiling — different constant, different unit.
  * scripts/check_robots_sitemap_alignment.py (W251) joins robots against
    sitemap.xml locs: the cross-ARTIFACT axis. C1 here is the cross-FILE
    robots-policy drift axis no sibling covers (draft vs deployed).
  * scripts/check_robots_canonical.py (W342) host/scheme parity vs a rendered
    site tree; needs site/*.html.
  No sibling computes rule subsumption, conflicting-duplicate voiding,
  per-directive truncation, or cross-file policy drift.

Laws (ERROR moves rc; conservative — wildcard/anchored patterns are NEVER
judged by the literal-prefix engine, so the tool cannot false-positive on
Google's extension grammar):
  L1 file_over_processing_ceiling  bytes > --byte-limit (default 512000 =
     500 KiB). Google processes at most the first 500 KiB
     (developers.google.com/crawling/docs/robots-txt/robots-txt-spec;
     RFC 9309 2.3.1.3 sets the same floor for conforming crawlers). Every
     byte past the ceiling is silently absent — the quietest truncation in
     the format.
  L2 directives_past_ceiling       >=1 Allow/Disallow/Sitemap record starts
     at or beyond the ceiling, so THOSE directives are unenforceable; names
     the offending lines rather than the file as a whole.
  D4 non_slash_pattern             an Allow/Disallow value that is non-empty
     and does not start with '/'. RFC 9309 ABNF: path-pattern = "/"
     *UTF8-char-noctl, so a bare "secret" NEVER matches a URI path: dead text
     that reads as a block. (crawl_traps A2 owns the EMPTY disallow; this is
     the non-empty malformed case.)
  D3 conflicting_duplicate_void    the same (group, pattern) appears once as
     Allow and once as Disallow. RFC 9309 2.3.1.3 lets engines deduplicate;
     equal-length ties resolve toward Allow (Google), so the Disallow is
     silently VOIDED while the author believes a block is live. Under the
     cite-not-scrape policy (W27-336) that is a leak, hence ERROR.
  D2 subsumed_rule_dead            same group, same verdict, both patterns
     literal (no '*', no trailing '$'), one a proper prefix of the other: the
     longer rule can never decide anything the shorter didn't already decide.
     Dead text that masks edits — deleting the short line silently OPENS the
     subtree. ADVISORY (intentional redundancy exists).
  D1 exact_duplicate_rule          byte-identical (directive, value) twice in
     one group. RFC 9309: MAY be deduplicated — harmless, drift-prone.
     ADVISORY.
  G1 non_printable_pattern         a pattern with a byte outside printable
     ASCII: RFC 9309 UTF8-char-noctl excludes control chars, and non-ASCII
     patterns match inconsistently across engines. ADVISORY.
  C1 cross_file_policy_drift       a second robots source declares a literal
     '*' -group pattern the --canonical file lacks (or vice versa).
     Draft-vs-deployed divergence is how a block lands in one copy only.
     ADVISORY by default (files may legitimately target different hosts).

Skipped by design: rules before the first User-agent line (crawl_traps T7
owner), empty Disallow values (A2 owner), Sitemap URL hygiene (T2-T6 owner),
host/scheme parity (W342 owner), route resolution (W361 owner), an
all-allow/empty policy (a legitimate published choice). Parsing follows
RFC 9309: '#' starts a comment at line start or after content; consecutive
User-agent lines accumulate ONE group; a User-agent line after rule lines
starts a NEW group; the directive field is case-insensitive; whitespace
around ':' is stripped; lines without ':' and unknown directives are ignored.

EXIT CODES
  0  no ERROR (advisories alone move rc only under --strict-advisories)
  1  >=1 ERROR, or any advisory under --strict-advisories
  2  input law: neither --root nor --files, --root not a dir, zero robots
     files found, unreadable file, --byte-limit <= 0
  3  protected path refused (ZWork / Probate prefix match BEFORE any
     existence check; fail-closed)

USAGE
  python3 scripts/robots_directive_lint_cli.py --root . [--files f ...]
      [--canonical site/robots.txt] [--byte-limit 512000]
      [--strict-advisories] [--json-out OUT --md-out OUT] [--quiet]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/robots-directive-lint/v1"
PROTECTED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
DEFAULT_BYTE_LIMIT = 512000  # 500 KiB: Google spec + RFC 9309 2.3.1.3 floor

_LAW_ORDER = ["L1", "L2", "D4", "D3", "D2", "D1", "G1", "C1"]


def _protected(p: str) -> bool:
    ap = str(Path(p).absolute())
    return any(ap == pre or ap.startswith(pre + "/")
               for pre in PROTECTED_PREFIXES)


def parse_robots(text: str) -> dict:
    """RFC 9309 record/group model, with byte offsets per record.

    group = {"line": first-agent-line, "agents": [lowercased tokens],
             "rules": [{"kind","value","line","offset"}]}
    Rules appearing before any User-agent line land in a group whose agents
    list is empty; the LINT skips them (crawl_traps T7 owns that law).
    """
    groups: list[dict] = []
    sitemaps: list[dict] = []
    cur: dict | None = None
    prev_field: str | None = None
    lines = text.split("\n")
    # Byte offset of each line, so L2 can tell which records the 500 KiB
    # ceiling cuts off (text.splitlines drops the separator; +1 restores it).
    offsets: list[int] = []
    pos = 0
    for ln in lines:
        offsets.append(pos)
        pos += len(ln.encode("utf-8")) + 1
    for lineno, raw in enumerate(lines, 1):
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        field, _, value = line.partition(":")
        field = field.strip().lower()
        value = value.strip()
        off = offsets[lineno - 1]
        if field == "sitemap":
            sitemaps.append({"value": value, "line": lineno, "offset": off})
            continue
        if field == "user-agent":
            if cur is None or prev_field != "user-agent":
                cur = {"line": lineno, "agents": [], "rules": []}
                groups.append(cur)
            cur["agents"].append(value.lower())
            prev_field = field
            continue
        if field in ("allow", "disallow"):
            if cur is None:
                cur = {"line": lineno, "agents": [], "rules": []}
                groups.append(cur)
            cur["rules"].append({"kind": field, "value": value,
                                 "line": lineno, "offset": off})
            prev_field = field
            continue
        prev_field = field  # unknown directive: RFC 9309 says ignore
    return {"groups": groups, "sitemaps": sitemaps}


def _is_literal(v: str) -> bool:
    return "*" not in v and not v.endswith("$")


def _ascii_printable(v: str) -> bool:
    return all(0x20 <= ord(ch) < 0x7F for ch in v)


def lint_file(rel: str, text: str, cfg: dict) -> tuple[list[dict], dict]:
    """All single-file laws; returns (findings, per-file report)."""
    findings: list[dict] = []
    model = parse_robots(text)
    nbytes = len(text.encode("utf-8"))
    n_rules = sum(len(g["rules"]) for g in model["groups"])
    limit = cfg["byte_limit"]

    def err(law: str, line: int, detail: str) -> None:
        findings.append({"law": law, "severity": "ERROR", "line": line,
                         "file": rel, "detail": detail})

    def adv(law: str, line: int, detail: str) -> None:
        findings.append({"law": law, "severity": "ADVISORY", "line": line,
                         "file": rel, "detail": detail})

    if nbytes > limit:
        err("L1", 0, f"file is {nbytes} bytes > processing ceiling {limit} "
                     f"(500 KiB): {nbytes - limit} trailing bytes are "
                     f"silently unprocessed")
        cut = [r for g in model["groups"] for r in g["rules"]
               if r["offset"] >= limit]
        cut += [s for s in model["sitemaps"] if s["offset"] >= limit]
        if cut:
            named = ", ".join(f"L{r['line']}@{r['offset']}B" for r in cut[:5])
            more = "" if len(cut) <= 5 else f" (+{len(cut) - 5} more)"
            err("L2", cut[0]["line"],
                f"{len(cut)} directive record(s) start at or past the "
                f"ceiling and are unenforceable — {named}{more}")

    for g in model["groups"]:
        if not g["agents"]:
            continue  # orphan-prefix rules: T7 owner, skipped by design
        label = "/".join(g["agents"])
        seen: set = set()
        same_verdict: dict = {}
        conflict: dict = {}
        for r in g["rules"]:
            v = r["value"]
            if not v:
                continue  # A2 empty-disallow owner
            if not v.startswith("/"):
                err("D4", r["line"], f"'{r['kind']}: {v}' does not start with "
                                     f"'/'; RFC 9309 ABNF path-pattern must "
                                     f"begin with '/' so the rule can never "
                                     f"match a URI path — dead text that "
                                     f"reads as a block")
                continue
            if not _ascii_printable(v):
                bad = next(ch for ch in v if not (0x20 <= ord(ch) < 0x7F))
                adv("G1", r["line"], f"pattern '{v}' contains a "
                                     f"non-printable/non-ASCII char "
                                     f"U+{ord(bad):04X}: RFC 9309 "
                                     f"UTF8-char-noctl matching is "
                                     f"inconsistent across engines")
            key = (r["kind"], v)
            if key in seen:
                adv("D1", r["line"], f"duplicate '{r['kind']}: {v}' in the "
                                     f"'{label}' group — RFC 9309 lets "
                                     f"engines deduplicate; the line is "
                                     f"redundant and drift-prone")
            seen.add(key)
            conflict.setdefault(v, set()).add(r["kind"])
            if _is_literal(v):
                for oval in same_verdict.get(r["kind"], []):
                    if oval != v and (v.startswith(oval)
                                      or oval.startswith(v)):
                        adv("D2", r["line"], f"'{r['kind']}: {v}' is subsumed "
                                             f"by same-verdict '{r['kind']}: "
                                             f"{oval}' in the '{label}' group "
                                             f"— longest-match selects the "
                                             f"longer pattern, yet the "
                                             f"shorter one already decides "
                                             f"every URI it matches: dead "
                                             f"text that masks edits")
                same_verdict.setdefault(r["kind"], []).append(v)
        for v, kinds in conflict.items():
            if len(kinds) == 2:
                rline = next(r["line"] for r in g["rules"]
                             if r["value"] == v)
                err("D3", rline, f"'{v}' is both Allowed and Disallowed in "
                                 f"the '{label}' group — equal-length ties "
                                 f"resolve toward Allow (Google), so the "
                                 f"Disallow is silently VOID")

    star_patterns = sorted({
        r["value"] for g in model["groups"] if "*" in g["agents"]
        for r in g["rules"]
        if r["value"].startswith("/") and _is_literal(r["value"])})
    stats = {"bytes": nbytes, "groups": len(model["groups"]),
             "rules": n_rules, "sitemaps": len(model["sitemaps"])}
    return findings, {"file": rel, "stats": stats,
                     "star_patterns": star_patterns}


def cross_file_drift(reports: list[dict], canon_rel: str) -> list[dict]:
    """C1: literal '*' -group pattern sets differ from --canonical."""
    out: list[dict] = []
    if len(reports) < 2:
        return out
    base = next((r for r in reports if r["file"] == canon_rel), reports[0])
    for r in reports:
        if r is base:
            continue
        for p in sorted(set(r["star_patterns"]) - set(base["star_patterns"])):
            out.append({"law": "C1", "severity": "ADVISORY", "line": 0,
                        "file": r["file"],
                        "detail": f"'*'-group pattern '{p}' declared here "
                                  f"but absent from canonical "
                                  f"{base['file']} — draft/deployed policy "
                                  f"drift"})
        for p in sorted(set(base["star_patterns"]) - set(r["star_patterns"])):
            out.append({"law": "C1", "severity": "ADVISORY", "line": 0,
                        "file": base["file"],
                        "detail": f"'*'-group pattern '{p}' in canonical "
                                  f"missing from {r['file']} — policy drift"})
    return out


def render_md(doc: dict) -> str:
    lines = [f"# robots directive lint — {doc['schema']}", "",
             f"files {doc['file_count']} | groups {doc['group_count']} | "
             f"rules {doc['rule_count']} | sitemaps {doc['sitemap_count']} | "
             f"errors {doc['error_count']} | "
             f"advisories {doc['advisory_count']} | rc {doc['rc']}", "",
             f"processing ceiling {doc['byte_limit']} bytes (500 KiB, Google "
             f"spec + RFC 9309 2.3.1.3); canonical `{doc['canonical_file']}`; "
             f"strict advisories `{doc['strict_advisories']}`", ""]
    if not doc["findings"]:
        lines.append("No dead rules, no precedence voids, no truncation, "
                     "no policy drift.")
    for f in doc["findings"]:
        lines.append(f"- `{f['law']}` **{f['severity']}** `{f['file']}"
                     f":{f['line']}` — {f['detail']}")
    lines += ["", "| file | bytes | groups | rules | sitemaps |",
              "|---|---|---|---|---|"]
    for r in doc["files"]:
        s = r["stats"]
        lines.append(f"| `{r['file']}` | {s['bytes']} | {s['groups']} | "
                     f"{s['rules']} | {s['sitemaps']} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="robots_directive_lint_cli.py",
        description="Offline robots.txt dead-rule / precedence-void / "
                    "size-ceiling / policy-drift linter.")
    ap.add_argument("--root", default=None)
    ap.add_argument("--files", nargs="*", action="append", default=None)
    ap.add_argument("--canonical", default=None,
                    help="drift reference file (default: site/robots.txt or "
                         "robots.txt among the sources, else first sorted)")
    ap.add_argument("--byte-limit", type=int, default=DEFAULT_BYTE_LIMIT)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    file_args = [f for group in (args.files or []) for f in group]
    probes = ([args.root] if args.root else []) + file_args \
        + ([args.canonical] if args.canonical else [])
    for probe in probes:
        if probe and _protected(probe):
            print(f"rc 3: protected path refused: {probe}", file=sys.stderr)
            return 3
    if args.byte_limit <= 0:
        print("rc 2: --byte-limit must be positive", file=sys.stderr)
        return 2

    root: Path | None = None
    if file_args:
        sources = [Path(f) for f in file_args]
    else:
        if not args.root:
            print("rc 2: --root or --files required", file=sys.stderr)
            return 2
        root = Path(args.root)
        if _protected(str(root)):
            print("rc 3: protected root refused", file=sys.stderr)
            return 3
        if not root.is_dir():
            print(f"rc 2: --root is not a directory: {root}", file=sys.stderr)
            return 2
        sources = sorted(p for p in root.rglob("robots*.txt")
                         if p.is_file())
    if not sources:
        print("rc 2: zero robots*.txt sources", file=sys.stderr)
        return 2
    missing = sorted(str(p) for p in sources if not p.is_file())
    if missing:
        print(f"rc 2: source files missing: {', '.join(missing)}",
              file=sys.stderr)
        return 2

    def rel_of(p: Path) -> str:
        if root is not None:
            try:
                return str(p.relative_to(root))
            except ValueError:
                pass
        return str(p)  # --files mode: keep same-named sources distinct

    cfg = {"byte_limit": args.byte_limit}
    texts: dict[str, str] = {}
    for p in sources:
        rel = rel_of(p)
        try:
            texts[rel] = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            print(f"rc 2: unreadable {rel}: {exc}", file=sys.stderr)
            return 2
    canon_rel = rel_of(Path(args.canonical)) if args.canonical else None
    if canon_rel not in texts:
        canon_rel = next((r for r in sorted(texts)
                          if r.endswith("site/robots.txt")
                          or r == "robots.txt"), sorted(texts)[0])
    findings: list[dict] = []
    reports: list[dict] = []
    for rel in sorted(texts):
        fnds, rep = lint_file(rel, texts[rel], cfg)
        findings.extend(fnds)
        reports.append(rep)
    findings.extend(cross_file_drift(reports, canon_rel))

    findings.sort(key=lambda f: (f["file"], f["line"],
                                 _LAW_ORDER.index(f["law"])))
    errors = [f for f in findings if f["severity"] == "ERROR"]
    advisories = [f for f in findings if f["severity"] == "ADVISORY"]
    rc = 1 if (errors or (advisories and args.strict_advisories)) else 0
    doc = {
        "schema": SCHEMA,
        "rc": rc,
        "byte_limit": args.byte_limit,
        "canonical_file": canon_rel,
        "strict_advisories": bool(args.strict_advisories),
        "file_count": len(reports),
        "group_count": sum(r["stats"]["groups"] for r in reports),
        "rule_count": sum(r["stats"]["rules"] for r in reports),
        "sitemap_count": sum(r["stats"]["sitemaps"] for r in reports),
        "error_count": len(errors),
        "advisory_count": len(advisories),
        "law_counts": {law: sum(1 for f in findings if f["law"] == law)
                       for law in _LAW_ORDER},
        "files": [{"file": r["file"], "stats": r["stats"]} for r in reports],
        "findings": findings,
    }
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(doc, sort_keys=True, ensure_ascii=True) + "\n",
            encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(doc), encoding="utf-8")
    if not args.quiet:
        print(f"robots-directive-lint: {doc['file_count']} files, "
              f"{doc['group_count']} groups, {doc['rule_count']} rules, "
              f"{doc['sitemap_count']} sitemaps, {doc['error_count']} "
              f"errors, {doc['advisory_count']} advisories; "
              f"ceiling={args.byte_limit}B canonical={canon_rel} rc={rc}")
        for f in findings:
            print(f"  [{f['law']}/{f['severity']}] {f['file']}:{f['line']} "
                  f"{f['detail']}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
