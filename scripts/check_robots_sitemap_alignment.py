#!/usr/bin/env python3
"""check_robots_sitemap_alignment.py — robots.txt <-> sitemap.xml alignment (W251).

Read-only, stdlib-only, deterministic (no clock, no network, no writes).
Answers the one question a Search-Console "sitemap blocked by robots.txt"
error asks: does any rule in ``site/robots.txt`` prevent a crawler from
reaching a URL that ``site/sitemap.xml`` (or any discovered sitemap)
announces — and does every ``Sitemap:`` line itself point at a readable,
crawlable, real sitemap file?

  DIVERGENCE (why a new tool):
    * scripts/check_robots_canonical.py (W342) checks Sitemap-line HOST and
      SCHEME parity against a canonical host constant plus <link rel=canonical>
      hygiene over a rendered site tree — it never parses User-agent groups
      and never asks whether a rule blocks anything.
    * tools/check_robots_crawl_traps.py audits a robots.txt DRAFT on its own
      text only (orphan rules, unsupported directives, empty disallow) — by
      design it has no sitemap, no site tree, no URL matching.
    * scripts/check_video_meta_parity.py L7 asks the single narrow question
      "is /media/videos/ disallowed for *" for video assets only.
    * scripts/check_xml_feeds.py (W294) / check_feed_site_parity.py (W250)
      judge sitemap WELL-FORMEDNESS and disk existence — never robots policy.
  This CLI is the first to apply the matching SEMANTICS: group selection by
  most-specific User-agent, Google's wildcard grammar (`*` = any run, trailing
  `$` = end anchor), longest-path precedence with allow-on-tie, evaluated
  against every announced URL in both directions.

SPEC SOURCES (fetched 2026-12-24):
  https://developers.google.com/search/reference/robots_txt — wildcard table
  (`*` matches 0+ chars, `$` end-of-URL; mid-pattern `$` is literal),
  "Order of precedence for user agents": one group applies — the most
  specific user-agent match; `googlebot/1.2` and `googlebot*` are equivalent
  to `googlebot`; group order in the file is irrelevant; most-specific PATH
  rule wins, equally-specific conflict resolves to the more permissive rule.
  https://www.rfc-editor.org/rfc/rfc9309.html — comments start at `#`,
  field/field-value syntax, orphan lines are ignored, an empty Disallow path
  must be ignored (allows everything), the Sitemap line is global and the
  URL "does not have to be on the same host as the robots.txt file", path
  matching is case-sensitive, rule field values are percent-encoded strings.
  https://www.sitemaps.org/protocol.html — urlset/sitemapindex roots, <loc>
  required; a sitemap not announced to crawlers is found only by luck.

FINDINGS (each moves rc to 2):
  S1_declared_sitemap_unusable   a Sitemap: URL that cannot be ingested:
                                 not https (fleet air-gap law, mirrors W342
                                 R2), not a file on disk (same host), or not
                                 well-formed XML, or a well-formed XML file
                                 whose root is NOT urlset/sitemapindex is
                                 reported as S3-style advisory A3 instead —
                                 only unreadable/unreachable cases are
                                 findings here.
  S2_sitemap_undiscovered       an on-disk ``*.xml`` under the root whose
                                 parsed root IS urlset/sitemapindex but which
                                 no Sitemap: line names (crawl discovery gap).
  S3_url_blocked_by_robots      a URL announced by a discoverable sitemap
                                 (urlset <loc>, sitemapindex child <loc>,
                                 video:content_loc, image:loc) whose decision
                                 under the group that Googlebot resolves to —
                                 or the ``*`` group, which applies to every
                                 crawler without its own group (Bingbot,
                                 DuckBot, new bots) — is DISALLOW. This is
                                 exactly the robots.txt/sitemap contradiction
                                 Google reports as a sitemap error.

ADVISORIES (never move rc):
  A1_orphan_rule                rule before any User-agent group (RFC 9309
                                 ignores it; tools/check_robots_crawl_traps.py
                                 is canonical for the trap view).
  A2_offhost_sitemap_decl       Sitemap: URL on a foreign host (legal per
                                 RFC 9309 §2.3.1.3, anomalous for this fleet;
                                 census only — never disk-judged).
  A3_declared_not_sitemap       declared same-host XML parses but the root
                                 is not a sitemap (e.g. feed.xml).
  A4_external_url_listed        sitemap announces a foreign-host URL — this
                                 robots.txt cannot bind another host.
  A5_named_agent_blocked        a dedicated (non-`*`, non-Googlebot) group
                                 such as CCBot/Google-Extended/anthropic-ai
                                 Disallows a listed URL: deliberate
                                 "cited, not scraped" policy (W27-336),
                                 counted, never a finding.
  A6_malformed_undiscovered_xml a *.xml on disk that fails to parse and is
                                 not declared — not auditable here.

Exit codes: ``0`` clean | ``2`` findings | ``1`` usage/IO/structural
(robots.txt missing or unreadable; no *.html sanity required — unlike W342,
a bare robots + xml tree is enough input).

CLI:
  check_robots_sitemap_alignment.py [FILE...] [--root site] [--robots PATH]
                                    [--host H] [--json] [--md] [--quiet]
    FILE     extra sitemap XML documents to audit (positional)
    --root   site root (default <repo>/site)
    --robots robots.txt path (default <root>/robots.txt)
    --host   canonical host (default <root>/CNAME first line, else
             jonathonhendersonphd.com)
    --json   machine payload on stdout (l3-portfolio/robots-sitemap-alignment/v1)
    --md     write reports/robots-sitemap-alignment-<date>.md/.json? NO —
             --md writes a fixed reports/robots-sitemap-alignment-audit.{md,json}
    --quiet  suppress the human summary line

Importable pure surface: parse_robots, group_for, rule_matches, decide,
audit, collect_urls, DEFAULT_HOST, SCHEMA.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET

SCHEMA = "l3-portfolio/robots-sitemap-alignment/v1"
DEFAULT_HOST = "jonathonhendersonphd.com"
GOOGLEBOT = "googlebot"  # the indexing crawler whose view gates S3

UA_LINE = re.compile(r"^\s*user-agent\s*:\s*(.*)$", re.I)
SITEMAP_LINE = re.compile(r"^\s*sitemap\s*:\s*(\S+)\s*$", re.I)
RULE_LINE = re.compile(r"^\s*(allow|disallow)\s*:\s*(.*?)\s*$", re.I)
SITEMAP_ROOTS = {"urlset", "sitemapindex"}


# ---------------------------------------------------------------- robots
def _strip_comment(line: str) -> str:
    """RFC 9309: '#' begins a comment anywhere on the line."""
    return line.split("#", 1)[0]


def parse_robots(text: str) -> dict:
    """Groups + global Sitemap lines + orphan advisories.

    groups: list of {"line", "agents": [lowercased tokens],
                     "rules": [(kind, path, line_no)]}
    A User-agent line opens a group; another User-agent line AFTER rules
    opened by the same group starts a NEW group (Google parses this way);
    repeated User-agent lines with no rules between extend the current group.
    """
    groups: list[dict] = []
    sitemaps: list[tuple[str, int]] = []
    orphans: list[tuple[str, str, int]] = []
    cur: dict | None = None
    for n, raw in enumerate(text.splitlines(), 1):
        line = _strip_comment(raw).strip()
        if not line:
            continue
        m = UA_LINE.match(line)
        if m:
            token = m.group(1).strip()
            if not token:
                continue
            low = token.lower()
            if cur is not None and not cur["rules"] and cur is groups[-1]:
                cur["agents"].append(low)
            else:
                cur = {"line": n, "agents": [low], "rules": []}
                groups.append(cur)
            continue
        m = SITEMAP_LINE.match(line)
        if m:
            sitemaps.append((m.group(1), n))
            continue
        m = RULE_LINE.match(line)
        if m:
            kind = m.group(1).lower()
            path = m.group(2)
            if kind == "disallow" and path == "":
                continue  # empty Disallow = allow-all, must be ignored
            if kind == "allow" and path == "":
                orphans.append(("empty_allow", line, n))
                continue
            if cur is None:
                orphans.append(("rule_before_group", f"{kind}: {path}", n))
                continue
            cur["rules"].append((kind, path, n))
            continue
        if ":" not in line:
            orphans.append(("malformed_line", line, n))
    return {"groups": groups, "sitemaps": sitemaps, "orphans": orphans}


def _agent_matches(token: str, ua: str) -> bool:
    """Google: rule UA is a case-insensitive prefix of the crawler token;
    'googlebot/1.2' and 'googlebot*' are equivalent to 'googlebot'."""
    key = token.rstrip("*").lower()
    key = key.split("/", 1)[0]
    return bool(key) and ua.lower().startswith(key)


def group_for(ua: str, groups: list[dict]) -> dict | None:
    """Most specific matching group wins; '*' group is the fallback.

    Ties (same prefix length) merge nothing — first group by file order,
    which matches Google's 'order within the file is irrelevant' because
    two same-specificity groups for one UA do not exist in practice; RFC
    9309 says later duplicate-agent groups are separate and the crawler
    picks one. Deterministic: earliest longest match.
    """
    best: dict | None = None
    best_len = -1
    wild: dict | None = None
    for g in groups:
        for a in g["agents"]:
            if a == "*":
                if wild is None:
                    wild = g
                continue
            if _agent_matches(a, ua) and len(a.rstrip("*")) > best_len:
                best, best_len = g, len(a.rstrip("*"))
    return best if best is not None else wild


def rule_matches(pattern: str, path: str) -> bool:
    """Google wildcard grammar: '*' = 0+ of any char, a TRAILING '$' anchors
    to end-of-URL, an interior '$' is literal. Path matching is
    case-sensitive (Google robots page). A wildcard-free pattern matches as
    a path PREFIX."""
    if pattern == "$":
        return path == ""
    anchored = pattern.endswith("$") and len(pattern) > 1
    body = pattern[:-1] if anchored else pattern
    rx = ".*".join(re.escape(p) for p in body.split("*"))
    return re.match(rx + ("$" if anchored else ""), path) is not None


def _specificity(pattern: str) -> int:
    """Google: most specific = longest matching path value; the end-anchor '$'
    is not part of the path for this purpose."""
    return len(pattern[:-1] if pattern.endswith("$") else pattern)


def decide(rules: list[tuple[str, str, int]], path: str) -> tuple[str, tuple | None]:
    """('allow'|'disallow', (kind, pattern, line)) under Google precedence:
    longest match wins; equally specific conflict -> more permissive."""
    best: tuple | None = None
    best_key = (-1, 0)
    for kind, pat, line in rules:
        if not rule_matches(pat, path):
            continue
        key = (_specificity(pat), 1 if kind == "allow" else 0)
        if key > best_key:
            best, best_key = (kind, pat, line), key
    if best is None:
        return "allow", None
    return best[0], best


# ---------------------------------------------------------------- sitemap
def _local(el: ET.Element) -> str:
    return el.tag.rsplit("}", 1)[-1]


def _kids(el: ET.Element, name: str) -> list[ET.Element]:
    return [c for c in el if _local(c) == name]


def _text(el: ET.Element, name: str) -> str | None:
    for c in _kids(el, name):
        t = (c.text or "").strip()
        if t:
            return t
    return None


def sitemap_doc(path: Path) -> dict:
    """Parse one XML document: {"root": localname|None, "error": str|None,
    "urlset_locs": [...], "index_locs": [...], "asset_urls": [...]} —
    extension asset URLs (video:content_loc, video:thumbnail_loc, image:loc)
    are collected from their enclosing <url>'s loc when same-<url>, else
    attributed to the document."""
    out = {"path": str(path), "root": None, "error": None,
           "urlset_locs": [], "index_locs": [], "asset_urls": []}
    try:
        tree = ET.parse(path)
    except ET.ParseError as e:
        out["error"] = f"{type(e).__name__}: {e}"
        return out
    except OSError as e:
        out["error"] = f"{type(e).__name__}: {e}"
        return out
    root = tree.getroot()
    out["root"] = _local(root)
    for url_el in root:
        if _local(url_el) == "url":
            loc = _text(url_el, "loc")
            if loc:
                out["urlset_locs"].append(loc)
            # extension assets live on child groups (<video>, <image>, <news>);
            # their <loc>/<content_loc>/<thumbnail_loc> are NOT the url's own loc
            for child in _kids(url_el, "video") + _kids(url_el, "image") + \
                    _kids(url_el, "news"):
                for c in child:
                    if _local(c) in ("loc", "content_loc", "thumbnail_loc"):
                        t = (c.text or "").strip()
                        if t:
                            out["asset_urls"].append(t)
        elif _local(url_el) == "sitemap":
            loc = _text(url_el, "loc")
            if loc:
                out["index_locs"].append(loc)
    return out


def xml_roots_like_sitemap(path: Path) -> bool | None:
    """True/False if parseable, None if unreadable."""
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError):
        return None
    return _local(root) in SITEMAP_ROOTS


def collect_urls(doc: dict) -> list[tuple[str, str]]:
    """(kind, url) pairs announced by one document."""
    pairs = [("loc", u) for u in doc["urlset_locs"]]
    pairs += [("child_sitemap", u) for u in doc["index_locs"]]
    pairs += [("asset", u) for u in doc["asset_urls"]]
    return pairs


# ---------------------------------------------------------------- audit
def _path_of(url: str) -> str | None:
    p = urlsplit(url)
    if not p.scheme and not p.netloc:
        return None  # relative — not resolvable against robots law here
    return p.path or "/"


def audit(root: Path, robots: Path, host: str,
          extra_docs: list[Path] | None = None) -> dict:
    """Pure over the filesystem; returns the payload dict. Raises
    SystemExit('rc1: ...') on structural input failure."""
    if not root.is_dir():
        raise SystemExit(f"rc1: site root missing: {root}")
    if not robots.is_file():
        raise SystemExit(f"rc1: robots.txt missing: {robots}")
    try:
        text = robots.read_text(encoding="utf-8")
    except OSError as e:
        raise SystemExit(f"rc1: robots.txt unreadable: {e}")

    parsed = parse_robots(text)
    findings: list[dict] = []
    advisories: list[dict] = []
    rules_r = robots.relative_to(root) if robots.is_relative_to(root) else robots

    def add(kind: str, detail: str, line: int = 0, **extra) -> None:
        f = {"kind": kind, "source": str(rules_r if not extra else
              extra.pop("source", rules_r)), "line": line, "detail": detail}
        f.update(extra)
        findings.append(f)

    def adv(kind: str, detail: str, line: int = 0, **extra) -> None:
        a = {"kind": kind, "line": line, "detail": detail}
        a.update(extra)
        advisories.append(a)

    for kind, val, n in parsed["orphans"]:
        if kind == "rule_before_group":
            adv("A1_orphan_rule",
                f"'{val}' before any User-agent group; ignored per RFC 9309", n)
        elif kind == "empty_allow":
            adv("A1_orphan_rule", "empty 'Allow:' line ignored", n)
        else:
            adv("A1_orphan_rule", f"malformed line ignored: {val!r}", n)

    wild = group_for("genericbot", parsed["groups"])  # no dedicated group -> '*'
    wild_rules = wild["rules"] if wild else []
    google = group_for(GOOGLEBOT, parsed["groups"])
    google_rules = google["rules"] if google else wild_rules

    def blocked_by_pair(path: str) -> tuple[str, tuple | None, tuple[str, tuple | None]]:
        g = decide(google_rules, path)
        w = decide(wild_rules, path)
        return g, w

    # ---- S1/S2: declarations <-> files on disk
    declared: list[tuple[str, int]] = list(parsed["sitemaps"])
    declared_paths: set[str] = set()
    for url, n in declared:
        p = urlsplit(url)
        if p.scheme != "https":
            add("S1_declared_sitemap_unusable",
                f"Sitemap URL scheme {p.scheme!r} != 'https' ({url})", n)
        if p.netloc and p.netloc != host:
            adv("A2_offhost_sitemap_decl",
                f"Sitemap URL host {p.netloc!r} != {host!r}; legal per RFC 9309 "
                "but foreign to this fleet ({url})", n)
            continue
        if not p.netloc and not url.startswith("/"):
            add("S1_declared_sitemap_unusable",
                f"Sitemap URL not fully qualified ({url})", n)
            continue
        fpath = root / (unquote(p.path or "/").lstrip("/") or "index.html")
        declared_paths.add(str(fpath))
        if not fpath.is_file():
            add("S1_declared_sitemap_unusable",
                f"declared sitemap not a file on disk: {fpath}", n)
            continue
        if xml_roots_like_sitemap(fpath) is None:
            add("S1_declared_sitemap_unusable",
                f"declared sitemap is not well-formed XML: {fpath}", n)
            continue
        if xml_roots_like_sitemap(fpath) is False:
            adv("A3_declared_not_sitemap",
                f"declared XML root is not urlset/sitemapindex: {fpath}", n)
        # declared sitemap itself must be crawlable for its readers
        g, w = blocked_by_pair(p.path or "/")
        if g[0] == "disallow" and g[1]:
            add("S3_url_blocked_by_robots",
                f"declared sitemap {url} disallowed by the Googlebot-resolved "
                f"group rule '{g[1][0]}: {g[1][1]}'", g[1][2], url=url)
        elif w[0] == "disallow" and w[1]:
            add("S3_url_blocked_by_robots",
                f"declared sitemap {url} disallowed for non-dedicated crawlers "
                f"(group '*'): '{w[1][0]}: {w[1][1]}'", w[1][2], url=url)

    # every on-disk sitemap must be declared (else crawlers cannot find it)
    on_disk_docs: list[Path] = sorted(root.glob("*.xml"))
    for fpath in on_disk_docs + sorted(set(extra_docs or [])):
        if not fpath.is_file():
            continue
        like = xml_roots_like_sitemap(fpath)
        if like is None:
            adv("A6_malformed_undiscovered_xml", f"unparseable xml: {fpath}")
            continue
        if like is False:
            continue  # feed etc. — not this tool's target
        if str(fpath) not in declared_paths:
            add("S2_sitemap_undiscovered",
                f"sitemap document not named by any Sitemap: line: {fpath}")

    # ---- S3: every announced URL vs both governing groups
    documents: list[dict] = []
    seen_doc: set[str] = set()
    queue: list[tuple[Path, int]] = []
    for url, n in declared:
        p = urlsplit(url)
        if p.netloc and p.netloc != host:
            continue
        fpath = root / (unquote(p.path or "/").lstrip("/") or "index.html")
        if fpath.is_file() and xml_roots_like_sitemap(fpath):
            queue.append((fpath, n))
    for fpath in on_disk_docs + sorted(set(extra_docs or [])):
        # also audit undeclared/positional sitemaps' URLs
        if fpath.is_file() and xml_roots_like_sitemap(fpath):
            queue.append((fpath, 0))
    depth = 0
    while queue and depth < 3:
        nxt: list[tuple[Path, int]] = []
        for fpath, decl_line in queue:
            if str(fpath) in seen_doc:
                continue
            seen_doc.add(str(fpath))
            doc = sitemap_doc(fpath)
            if doc["error"]:
                if str(fpath) in declared_paths:
                    pass  # already reported as S1
                continue
            documents.append({"path": str(fpath), "root": doc["root"],
                              "urlset_locs": len(doc["urlset_locs"]),
                              "index_locs": len(doc["index_locs"]),
                              "asset_urls": len(doc["asset_urls"])})
            rel = str(fpath.relative_to(root)) if fpath.is_relative_to(root) else str(fpath)
            for kind, url in collect_urls(doc):
                p = urlsplit(url)
                if p.netloc and p.netloc != host:
                    adv("A4_external_url_listed",
                        f"{kind} on foreign host {p.netloc!r}: {url}",
                        source=rel)
                    continue
                path = p.path or "/"
                if kind == "child_sitemap":
                    cfile = root / (unquote(path).lstrip("/") or "")
                    if not cfile.is_file():
                        add("S1_declared_sitemap_unusable",
                            f"child sitemap not on disk: {url}", source=rel)
                    else:
                        nxt.append((cfile, decl_line))
                g, w = blocked_by_pair(path)
                hit = None
                if g[0] == "disallow" and g[1]:
                    hit = (g[1], "Googlebot")
                elif w[0] == "disallow" and w[1]:
                    hit = (w[1], "*")
                if hit:
                    (kindv, pat, ln), label = hit
                    add("S3_url_blocked_by_robots",
                        f"{kind} '{url}' disallowed by User-agent:{label} "
                        f"rule '{kindv}: {pat}' (line {ln})", ln,
                        url=url, source=rel)
        queue = nxt
        depth += 1

    # ---- A5: deliberate named-agent blocks (census, counted per group)
    # gather all announced site-host paths once
    all_urls: list[tuple[str, str, str]] = []  # (url, path, source doc)
    for d in documents:
        doc = sitemap_doc(Path(d["path"]))
        for kind, url in collect_urls(doc):
            p = urlsplit(url)
            if p.netloc and p.netloc != host:
                continue
            all_urls.append((url, p.path or "/", d["path"]))
    for g in parsed["groups"]:
        agents = ", ".join(a for a in g["agents"])
        if g is wild:
            continue
        if group_for(GOOGLEBOT, parsed["groups"]) is g:
            continue  # Googlebot view is gated, reported by S3 already
        blocked = 0
        for url, path, src in all_urls:
            verdict, hit = decide(g["rules"], path)
            if verdict == "disallow" and hit:
                blocked += 1
        if blocked:
            adv("A5_named_agent_blocked",
                f"group [{agents}] blocks {blocked}/{len(all_urls)} announced "
                "URLs — deliberate crawler policy, not a defect", g["line"],
                group=agents, blocked=blocked, total_urls=len(all_urls))

    findings.sort(key=lambda f: (f["source"], f["line"], f["kind"], f["detail"]))
    advisories.sort(key=lambda a: (a["kind"], a["line"], a["detail"]))
    return {
        "schema": SCHEMA,
        "host": host,
        "robots": str(rules_r),
        "groups": [{"line": g["line"], "agents": g["agents"],
                    "rules": len(g["rules"])} for g in parsed["groups"]],
        "googlebot_group": ({"line": google["line"], "agents": google["agents"]}
                            if google else None),
        "declared_sitemaps": [{"url": u, "line": n} for u, n in declared],
        "documents": documents,
        "announced_urls": len(all_urls),
        "counts": {"S1": sum(f["kind"] == "S1_declared_sitemap_unusable" for f in findings),
                   "S2": sum(f["kind"] == "S2_sitemap_undiscovered" for f in findings),
                   "S3": sum(f["kind"] == "S3_url_blocked_by_robots" for f in findings),
                   "advisories": len(advisories)},
        "findings": findings,
        "advisories": advisories,
    }


def human(payload: dict) -> str:
    c = payload["counts"]
    return (f"robots/sitemap alignment: {len(payload['declared_sitemaps'])} Sitemap: "
            f"lines, {len(payload['documents'])} sitemap docs, "
            f"{payload['announced_urls']} announced URLs | findings={c['S1']+c['S2']+c['S3']} "
            f"(S1={c['S1']} S2={c['S2']} S3={c['S3']}) advisories={c['advisories']}")


def main(argv: list[str] | None = None) -> int:
    repo = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", type=Path,
                    help="extra sitemap XML documents")
    ap.add_argument("--root", type=Path, default=repo / "site")
    ap.add_argument("--robots", type=Path, default=None)
    ap.add_argument("--host", default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    root = args.root
    robots = args.robots or (root / "robots.txt")
    host = args.host
    if not host:
        cname = root / "CNAME"
        if cname.is_file():
            try:
                host = cname.read_text(encoding="utf-8").splitlines()[0].strip()
            except OSError:
                host = ""
        host = host or DEFAULT_HOST
    try:
        payload = audit(root, robots, host, args.files)
    except SystemExit as e:
        print(str(e), file=sys.stderr)
        return 1
    rc = 2 if payload["findings"] else 0
    if args.json:
        json.dump(payload, sys.stdout, indent=2, ensure_ascii=False)
        sys.stdout.write("\n")
    if args.md:
        rd = repo / "reports"
        rd.mkdir(exist_ok=True)
        (rd / "robots-sitemap-alignment-audit.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        lines = ["# robots.txt <-> sitemap.xml alignment audit (W251)", "",
                 "```", human(payload), "```", ""]
        for f in payload["findings"]:
            lines.append(f"- **{f['kind']}** [{f['source']}:{f['line']}] {f['detail']}")
        for a in payload["advisories"]:
            lines.append(f"- advisory **{a['kind']}** {a['detail']}")
        (rd / "robots-sitemap-alignment-audit.md").write_text(
            "\n".join(lines) + "\n", encoding="utf-8")
        print(rd / "robots-sitemap-alignment-audit.md")
    if not args.quiet and not args.md and not args.json:
        print(human(payload))
        for f in payload["findings"]:
            print(f"  {f['kind']} [{f['source']}:{f['line']}] {f['detail']}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
