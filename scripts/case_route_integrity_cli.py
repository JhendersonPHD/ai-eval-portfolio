#!/usr/bin/env python3
"""W526 — build route-table integrity: deep-dive link resolution + canonical
uniqueness, judged TABLE-INTERNALLY (declaration vs declaration).

SCHEMA ``l3-portfolio/case-route-integrity/v1``. Pure stdlib, offline,
read-only, byte-deterministic (no clock, no mtime, no RNG, sorted walks).

WHY THIS EXISTS — the incumbency carve (source-read 2026-12-29)
---------------------------------------------------------------
Every incumbent that touches these two questions resolves against something
OUTSIDE the table:

* ``scripts/deep_dive_link_integrity_cli.py`` (W515) reads explainer CARD JSON
  and resolves each declared ``#fragment`` against the target page's real
  ``id`` / ``<a name>`` in HTML. Its A2 records an unresolvable target as an
  advisory because disk existence belongs to other tools. A deep-dive href
  that points at a route NOBODY DECLARES is therefore never an error there.
* ``scripts/sitemap_route_diff_cli.py`` (W477) diffs sitemap DECLARATION vs
  local HTML REALITY on a normalized route key, with rename pairing.
* ``scripts/local_href_contract_cli.py`` (W496) reads the QUERY-STRING
  contract (``?chapter=``, ``?case=``) out of HTML hrefs.
* ``scripts/canonical_policy_lint_cli.py`` owns canonical POLICY per HTML page
  (P1 outside-head, S1 slash policy, H1 http scheme, E1 encoding collision
  between two DIFFERENT PAGES, X1 commented-out, H2/D1 advisories). E1 needs
  two rendered pages; it never sees a route table.
* ``scripts/robots_sitemap_count_cli.py`` R3 and ``tools/check_sitemap.py``
  (W357) U1-U3 own duplicate ``<loc>`` inside a sitemap document.

So this CLI owns the table against ITSELF: every ``deep_dive`` href must
resolve to a route the table declares, no two rows may claim one canonical,
and no two rows may declare one path. No disk, no HTML, no network.

INPUT — a JSON object with a ``routes`` list. Per route:
  ``path``       REQUIRED. Site-root-relative or absolute URL.
  ``canonical``  optional; defaults to ``path``. Absolute or relative.
  ``deep_dive``  optional; a string or a list of hrefs (relative to THIS
                 route's own URL, so ``../case-studies/x.html#deep`` works).
  ``anchors``    optional list of fragment ids the route declares.
Any JSON file without a top-level ``routes`` list is not a table and is
counted as skipped, never a finding.

LAWS — findings (rc 1)
  S0 malformed_table            a scanned ``*.json`` is unparsable, or its
                                ``routes`` is not a list, or a row is not an
                                object / carries no ``path``.
  R1 broken_deep_dive_link      a ``deep_dive`` href resolves to no route the
                                table declares (after resolution + query and
                                fragment strip). The click-to-open target does
                                not exist in the build.
  R2 duplicate_canonical        one canonical normalizes to a URL claimed by
                                >= 2 routes that are THEMSELVES deep-dive
                                targets: a click-through may open two
                                different pages and the table gives no single
                                answer. Consolidation on its own (duplicates
                                pointing at a winner) is what Google asks for,
                                so it is NOT a finding.
  R3 duplicate_route_path       two or more rows declaring ONE normalized
                                path: the table routes one URL twice.
  R4 canonical_target_unknown   a same-host canonical that resolves to no
                                declared route — the canonical page is not in
                                the build.
  R5 deep_dive_fragment_unanchored
                                the href's ``#fragment`` is absent from the
                                target route's declared ``anchors``.
  R6 unusable_url               a path / canonical / deep_dive href that is
                                empty, carries whitespace, uses a scheme
                                outside http/https, or escapes the site root
                                after ``..`` resolution.
  R7 deep_dive_self_link        a route whose deep dive opens ITSELF: the
                                click-to-open affordance is a no-op.

ADVISORIES (rc-neutral unless --strict-advisories)
  A1 canonical_differs_from_path  canonical points at a DIFFERENT declared
                                route (legal duplicate consolidation, but it
                                must be deliberate).
  A2 target_declares_no_anchors  the target route declares no ``anchors``, so
                                R5 is undecidable for this link.
  A3 canonical_has_fragment     Google "generally doesn't support URL
                                fragments" as canonical.
  A4 canonical_not_absolute     relative canonical; supported but discouraged.
  A5 off_host_canonical         canonical on a host other than ``base_url``.
  A6 unlinked_route             a route that neither carries a deep_dive link
                                nor is the target of one, in a table that
                                declares links at all. (A card's own page is
                                legitimately unlinked, so sources are exempt.)
  A7 canonical_has_query        canonical carries a query string.
  A8 no_deep_dive_links         file-level: the table declares ZERO deep-dive
                                hrefs, so the click-to-open contract is absent.

EXIT CODES: 0 clean (advisories allowed) · 1 findings (or advisories with
--strict-advisories) · 2 usage/fail-closed (no --root/--table, a missing path,
a protected tree, a root that is not a directory, no JSON found, ZERO route
tables found, or an output path that is one of the scanned files). Matches
every ``scripts/*_cli.py`` gate this joins; the inverted conventions of
``tools/check_sitemap.py`` and ``scripts/check_sitemap_sync.py`` are not copied.

ROUTE IDENTITY (documented, because it decides every join): a URL is joined
against the declaring route's own URL (or ``base_url`` for ``path`` /
``canonical``), then reduced to ``scheme://host/path`` with scheme and host
case-folded, a default port dropped, percent-escapes DECODED, repeated
slashes collapsed, dot segments resolved, and a trailing slash stripped
(except the root). Query and fragment never take part in identity, so
``?case=cs01`` and ``#deep-dive`` survive as R5/A7 material rather than
splitting a route into two. ``/a.html`` and ``/a/`` stay DISTINCT keys here:
form equivalence against disk is W477's law, not this one's.
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

SCHEMA = "l3-portfolio/case-route-integrity/v1"
TOOL = "case_route_integrity_cli.py"

DEFAULT_BASE = "https://jonathonhendersonphd.com"
PROTECTED_PARTS = frozenset({"ZWork", "Probate"})
SLASH_RUN_RX = re.compile(r"/{2,}")


def usable_url(url: str) -> str | None:
    """None when usable, else the reason it is not (identity-independent)."""
    if not url:
        return "empty"
    if any(ch.isspace() for ch in url):
        return "contains whitespace"
    parts = urlsplit(url)
    if parts.scheme and parts.scheme.lower() not in ("http", "https"):
        return f"scheme {parts.scheme!r} is not http/https"
    if parts.scheme and not parts.netloc:
        return "no host"
    if not parts.scheme and not parts.path:
        return "empty"
    return None


def normalize(joined: str) -> tuple[str | None, str | None]:
    """Reduce a joined URL to its route-identity key."""
    parts = urlsplit(joined)
    scheme = (parts.scheme or "https").lower()
    host = parts.netloc.lower()
    if scheme == "http" and host.endswith(":80"):
        host = host[:-3]
    elif scheme == "https" and host.endswith(":443"):
        host = host[:-4]
    path = unquote(parts.path or "/")
    path = SLASH_RUN_RX.sub("/", path)
    if not path.startswith("/"):
        path = "/" + path
    collapsed = posixpath.normpath(path)
    if collapsed.startswith("/..") or collapsed == "..":
        return None, "escapes the site root after .. resolution"
    if collapsed != "/" and collapsed.endswith("/"):
        collapsed = collapsed.rstrip("/")
    return f"{scheme}://{host}{collapsed}", None


def join_against(base: str, url: str) -> str:
    if urlsplit(url).scheme:
        return url
    root = base if base.endswith("/") else base + "/"
    return urljoin(root, url)


def escapes_root(base_url: str, url: str) -> bool:
    """True when a relative ``url`` ascends above ``base_url``'s directory.

    ``urljoin`` silently CLAMPS such an ascent at the root, so without this
    check ``../../../x.html`` from a shallow route would be scored as a
    resolution of ``/x.html`` instead of a broken reference.
    """
    parts = urlsplit(url)
    if parts.scheme or parts.path.startswith("/"):
        return False
    base_path = urlsplit(base_url).path
    depth = len([seg for seg in base_path.split("/") if seg])
    if not base_path.endswith("/"):
        depth -= 1  # the trailing segment is a file, not a directory
    ascents = 0
    for seg in parts.path.split("/"):
        if seg == "..":
            ascents += 1
        elif seg not in ("", "."):
            break
    return ascents > max(depth, 0)


def href_parts(joined: str) -> tuple[str, str]:
    """(query, fragment) of a joined URL, percent-decoded fragment."""
    parts = urlsplit(joined)
    return parts.query, unquote(parts.fragment)


def as_list(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [v for v in value if isinstance(v, str)]
    return []


def is_route_table(doc: dict) -> bool:
    """Whether a --root-discovered document is meant to be a route table.

    A top-level ``routes`` key is not enough: sibling tools in this repo ship
    JSON whose ``routes`` are breadcrumb rows (``{label, chain}``) or weights.
    Inference requires a list whose rows are objects and where AT LEAST ONE
    row carries a string ``path``. A non-list ``routes`` is reported rather
    than skipped, because that document claims the key and got the type wrong.
    """
    routes = doc.get("routes")
    if not isinstance(routes, list):
        return True
    return any(isinstance(row, dict) and isinstance(row.get("path"), str)
               for row in routes)


def scan_table(doc: dict, rel: str, opts: argparse.Namespace,
               census: dict) -> tuple[list[dict], list[dict], list[dict]]:
    findings: list[dict] = []
    advisories: list[dict] = []
    rows: list[dict] = []

    def finding(law: str, index: int, detail: str) -> None:
        findings.append({"path": rel, "index": index, "law": law,
                         "detail": detail})

    def advisory(law: str, index: int, detail: str) -> None:
        advisories.append({"path": rel, "index": index, "law": law,
                           "detail": detail})

    base = doc.get("base_url") or opts.base
    if not isinstance(base, str) or not base.strip():
        finding("S0", -1, "base_url is not a non-empty string")
        return rows, findings, advisories
    base = base.strip().rstrip("/")
    base_host = urlsplit(base).netloc.lower()

    routes = doc.get("routes")
    if not isinstance(routes, list):
        finding("S0", -1, "routes is absent or not a list")
        return rows, findings, advisories
    if not routes:
        finding("S0", -1, "routes is an empty list")
        return rows, findings, advisories

    # Pass 1 — identity for every row. A row rejected by S0/R6 does not enter
    # the route universe, so a deep dive that points at it is reported by R1
    # as well: the row and the link are two independent declarations of the
    # same missing page, and both are worth a line in the report.
    for index, route in enumerate(routes):
        if not isinstance(route, dict):
            finding("S0", index, "route row is not an object")
            continue
        raw_path = route.get("path")
        if not isinstance(raw_path, str) or not raw_path.strip():
            finding("S0", index, "route row carries no non-empty path")
            continue
        reason = usable_url(raw_path)
        if reason:
            finding("R6", index, f"path {raw_path!r} is unusable: {reason}")
            continue
        if escapes_root(base, raw_path):
            finding("R6", index, f"path {raw_path!r} is unusable: ascends "
                                "above the site root")
            continue
        key, norm_reason = normalize(join_against(base, raw_path))
        if key is None:
            finding("R6", index,
                    f"path {raw_path!r} is unusable: {norm_reason}")
            continue
        rows.append({"index": index, "raw_path": raw_path, "key": key,
                     "raw": route})

    by_key: dict[str, dict] = {}
    claimed: dict[str, list[dict]] = {}
    for row in rows:
        claimed.setdefault(row["key"], []).append(row)
    # R3 — one route key, more than one row. Every member is reported; the
    # lowest index survives as the route so downstream joins stay 1:1.
    for key in sorted(claimed):
        group = sorted(claimed[key], key=lambda r: r["index"])
        if len(group) > 1:
            for row in group:
                finding("R3", row["index"],
                        f"path {row['raw_path']!r} normalizes to {key!r}, "
                        f"declared by {len(group)} rows "
                        f"({', '.join(str(r['index']) for r in group)})")
        by_key[key] = group[0]
    rows = [by_key[key] for key in sorted(by_key)]

    # Pass 2 — canonical identity + per-row laws.
    canonical_claims: dict[str, list[dict]] = {}
    for row in rows:
        index, raw = row["index"], row["raw"]
        raw_canonical = raw.get("canonical")
        if raw_canonical is None:
            row["canonical_key"] = row["key"]
            row["canonical_raw"] = row["raw_path"]
        elif not isinstance(raw_canonical, str) or not raw_canonical.strip():
            finding("S0", index, "canonical is present but not a non-empty "
                                 "string")
            row["canonical_key"] = row["key"]
            row["canonical_raw"] = row["raw_path"]
        else:
            reason = usable_url(raw_canonical)
            if reason:
                finding("R6", index,
                        f"canonical {raw_canonical!r} is unusable: {reason}")
                row["canonical_key"] = None
                row["canonical_raw"] = raw_canonical
            elif escapes_root(base, raw_canonical):
                finding("R6", index, f"canonical {raw_canonical!r} is "
                                    "unusable: ascends above the site root")
                row["canonical_key"] = None
                row["canonical_raw"] = raw_canonical
            else:
                joined = join_against(base, raw_canonical)
                key, norm_reason = normalize(joined)
                if key is None:
                    finding("R6", index, f"canonical {raw_canonical!r} is "
                                        f"unusable: {norm_reason}")
                    row["canonical_key"] = None
                else:
                    row["canonical_key"] = key
                    query, fragment = href_parts(joined)
                    if fragment:
                        advisory("A3", index, f"canonical {raw_canonical!r} "
                                              "carries a fragment; Google "
                                              "generally does not support URL "
                                              "fragments as canonical")
                    if query:
                        advisory("A7", index, f"canonical {raw_canonical!r} "
                                              "carries a query string")
                    if not urlsplit(raw_canonical).scheme:
                        advisory("A4", index, f"canonical {raw_canonical!r} "
                                              "is relative; absolute is "
                                              "recommended")
                    host = urlsplit(joined).netloc.lower()
                    if host and base_host and host != base_host:
                        advisory("A5", index, f"canonical {raw_canonical!r} "
                                              f"is on host {host!r}, not the "
                                              f"table base host {base_host!r}")
                row["canonical_raw"] = raw_canonical
        if row.get("canonical_key"):
            canonical_claims.setdefault(row["canonical_key"], []).append(row)
            if row["canonical_key"] != row["key"]:
                if row["canonical_key"] in by_key:
                    advisory("A1", index,
                             f"canonical {row['canonical_raw']!r} points at a "
                             f"different declared route "
                             f"{row['canonical_key']!r}")
                elif urlsplit(row["canonical_key"]).netloc.lower() == base_host:
                    finding("R4", index,
                            f"canonical {row['canonical_raw']!r} resolves to "
                            f"{row['canonical_key']!r}, which no route "
                            "declares")

    # Pass 3 — deep-dive links.
    links_total = 0
    targeted: set[str] = set()
    for row in rows:
        index, raw = row["index"], row["raw"]
        row["deep_dive"] = []
        for href in as_list(raw.get("deep_dive")):
            links_total += 1
            reason = usable_url(href)
            if reason:
                finding("R6", index,
                        f"deep_dive {href!r} is unusable: {reason}")
                continue
            if escapes_root(row["key"], href):
                finding("R6", index, f"deep_dive {href!r} is unusable: "
                                    "ascends above the site root")
                continue
            joined = urljoin(row["key"], href)
            key, norm_reason = normalize(joined)
            if key is None:
                finding("R6", index, f"deep_dive {href!r} is unusable: "
                                    f"{norm_reason}")
                continue
            query, fragment = href_parts(joined)
            row["deep_dive"].append({"href": href, "key": key,
                                     "fragment": fragment, "query": query})
            if key not in by_key:
                finding("R1", index,
                        f"deep_dive {href!r} resolves to {key!r}, which no "
                        "route declares")
                continue
            targeted.add(key)
            if key == row["key"]:
                finding("R7", index,
                        f"deep_dive {href!r} opens this route itself "
                        f"({key!r})")
                continue
            if not fragment:
                continue
            declared = set(as_list(by_key[key]["raw"].get("anchors")))
            if not declared:
                advisory("A2", index,
                         f"deep_dive {href!r} carries fragment "
                         f"#{fragment} but target {key!r} declares no anchors, "
                         "so R5 is undecidable")
            elif fragment not in declared:
                finding("R5", index,
                        f"deep_dive {href!r} fragment #{fragment} is absent "
                        f"from target {key!r} anchors "
                        f"({', '.join(sorted(declared)) or 'none'})")

    # R2 — several routes claiming one canonical is LEGAL consolidation (the
    # duplicates point at the winner, which is exactly what Google asks for).
    # It is a finding only when >= 2 members of the group are themselves
    # deep-dive targets: then one canonical names two different pages a
    # click-through may open, and the table has no single answer.
    for key in sorted(canonical_claims):
        group = canonical_claims[key]
        if len(group) < 2:
            continue
        linked = sorted({row["index"] for row in group
                         if row["key"] in targeted})
        if len(linked) < 2:
            continue
        for row in group:
            if row["index"] not in linked:
                continue
            finding("R2", row["index"],
                    f"canonical {row['canonical_raw']!r} normalizes to {key!r}, "
                    f"claimed by {len(group)} routes, of which "
                    f"{len(linked)} are deep-dive targets "
                    f"({', '.join(str(i) for i in linked)})")

    if links_total == 0:
        advisory("A8", -1, "the table declares zero deep_dive hrefs, so the "
                           "click-to-open contract is absent")
    else:
        # A6 asks whether a deep-dive CARD exists for a route, so it is scored
        # only on routes that are not link SOURCES. A card's own page is
        # legitimately unlinked.
        for row in rows:
            if row["raw"].get("deep_dive") or row["key"] in targeted:
                continue
            advisory("A6", row["index"],
                     f"route {row['raw_path']!r} neither carries a deep_dive "
                     "link nor is the target of one")

    census["routes"] += len(rows)
    census["deep_dive_links"] += links_total
    census["canonical_declared"] += sum(
        1 for row in rows if row["raw"].get("canonical") is not None)
    census["anchored_routes"] += sum(
        1 for row in rows if as_list(row["raw"].get("anchors")))
    entries = [{"path": rel, "index": row["index"], "route": row["raw_path"],
                "key": row["key"],
                "canonical": row.get("canonical_raw"),
                "canonical_key": row.get("canonical_key"),
                "deep_dive": row["deep_dive"]} for row in rows]
    entries.sort(key=lambda e: (e["path"], e["index"]))
    return entries, findings, advisories


def discover(roots: list[Path], explicit: list[Path]) -> list[Path]:
    found: dict[Path, None] = {}
    for path in explicit:
        found[path.resolve()] = None
    for root in roots:
        for path in sorted(root.rglob("*.json")):
            if not path.is_file():
                continue
            if ".git" in path.relative_to(root).parts:
                continue
            found[path.resolve()] = None
    return sorted(found)


def rel_of(path: Path, roots: list[Path]) -> str:
    for root in roots:
        try:
            return path.relative_to(root).as_posix()
        except ValueError:
            continue
    return path.name


def is_protected(path: Path) -> bool:
    return any(part in PROTECTED_PARTS for part in path.resolve().parts)


def tally(rows: list[dict], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        counts[row[key]] = counts.get(row[key], 0) + 1
    return dict(sorted(counts.items()))


def render_markdown(report: dict) -> str:
    census = report["census"]
    summary = report["summary"]
    lines = [
        "# Case route-table integrity audit",
        "",
        f"- schema: `{report['schema']}`",
        f"- tool: `{report['tool']}`",
        f"- tables: {census['tables']} · routes: {census['routes']} · "
        f"deep-dive links: {census['deep_dive_links']} · routes declaring a "
        f"canonical: {census['canonical_declared']} · routes declaring "
        f"anchors: {census['anchored_routes']}",
        f"- files scanned: {census['files_scanned']} · skipped non-tables: "
        f"{census['skipped']} · malformed: {census['malformed']}",
        f"- findings: {summary['findings_total']} · advisories: "
        f"{summary['advisories_total']} · exit: {report['exit_code']}",
        "",
        "## Routes with findings or advisories",
        "",
        "| table | route | canonical | findings | advisories |",
        "| --- | --- | --- | --- | --- |",
    ]
    for entry in report["entries"]:
        laws = [f["law"] for f in entry["findings"]]
        adv = [a["law"] for a in entry["advisories"]]
        if not laws and not adv:
            continue
        lines.append(f"| `{entry['path']}` | `{entry['route']}` | "
                     f"`{entry['canonical']}` | {', '.join(laws) or '-'} | "
                     f"{', '.join(adv) or '-'} |")
    if len(lines) == 12:
        lines.append("| - | - | - | - | - |")
    lines += ["", "## Totals by law", "",
              "| law | count |", "| --- | --- |"]
    for law, count in summary["findings_by_law"].items():
        lines.append(f"| {law} | {count} |")
    for law, count in summary["advisories_by_law"].items():
        lines.append(f"| {law} (advisory) | {count} |")
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=TOOL,
        description="Validate a build route table against itself: deep-dive "
                    "link resolution and canonical uniqueness.")
    parser.add_argument("--root", action="append", default=[],
                        help="directory walked recursively for *.json")
    parser.add_argument("--table", action="append", default=[],
                        help="explicit route-table JSON file")
    parser.add_argument("--base", default=DEFAULT_BASE,
                        help="base URL used when a table declares none")
    parser.add_argument("--md-out")
    parser.add_argument("--json-out")
    parser.add_argument("--strict-advisories", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        opts = parser.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0

    if not opts.root and not opts.table:
        print("fail-closed: no --root and no --table", file=sys.stderr)
        return 2

    roots: list[Path] = []
    for raw in opts.root:
        path = Path(raw)
        if not path.exists():
            print(f"fail-closed: no such path {raw!r}", file=sys.stderr)
            return 2
        if not path.is_dir():
            print(f"fail-closed: {raw!r} is not a directory", file=sys.stderr)
            return 2
        if is_protected(path):
            print(f"fail-closed: {raw!r} is a protected tree", file=sys.stderr)
            return 2
        roots.append(path.resolve())
    explicit: list[Path] = []
    for raw in opts.table:
        path = Path(raw)
        if not path.is_file():
            print(f"fail-closed: no such table {raw!r}", file=sys.stderr)
            return 2
        if is_protected(path):
            print(f"fail-closed: {raw!r} is a protected tree", file=sys.stderr)
            return 2
        explicit.append(path.resolve())

    files = discover(roots, explicit)
    if not files:
        print("fail-closed: no *.json found", file=sys.stderr)
        return 2

    scanned = set(files)
    for out in (opts.md_out, opts.json_out):
        if not out:
            continue
        if Path(out).resolve() in scanned:
            print(f"fail-closed: output {out!r} is one of the scanned files",
                  file=sys.stderr)
            return 2

    census = {"files_scanned": len(files), "tables": 0, "routes": 0,
              "deep_dive_links": 0, "canonical_declared": 0,
              "anchored_routes": 0, "skipped": 0, "malformed": 0}
    entries: list[dict] = []
    findings: list[dict] = []
    advisories: list[dict] = []
    explicit_set = set(explicit)
    for path in files:
        rel = rel_of(path, roots)
        # A file named with --table is a table by the operator's declaration,
        # so a malformed one is a FINDING (S0), never a silent skip. Only a
        # --root walk infers "is a table" from a top-level ``routes`` key.
        is_explicit = path in explicit_set
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            census["malformed"] += 1
            if not is_explicit:
                census["skipped"] += 1
                continue
            census["tables"] += 1
            findings.append({"path": rel, "index": -1, "law": "S0",
                             "detail": f"unreadable or unparsable JSON: {exc}"})
            continue
        if not isinstance(doc, dict) or "routes" not in doc:
            if not is_explicit:
                census["skipped"] += 1
                continue
            census["tables"] += 1
            findings.append({"path": rel, "index": -1, "law": "S0",
                             "detail": "no top-level routes key"})
            continue
        if not is_explicit and not is_route_table(doc):
            # A ``routes`` key alone does not make a route table: this repo
            # ships ``tools/breadcrumb_nav_example.json`` whose routes are
            # ``{label, chain}`` breadcrumb rows. Inference therefore requires
            # at least one row carrying a string ``path`` (or the shape being
            # unusable enough to be worth reporting — a non-list ``routes``).
            census["skipped"] += 1
            continue
        census["tables"] += 1
        if not isinstance(doc.get("routes"), list):
            census["malformed"] += 1
        table_entries, table_findings, table_advisories = scan_table(
            doc, rel, opts, census)
        entries += table_entries
        findings += table_findings
        advisories += table_advisories

    if census["tables"] == 0:
        if opts.json_out:
            Path(opts.json_out).write_text(
                json.dumps({"schema": SCHEMA, "tool": TOOL,
                            "census": census, "summary": {
                                "findings_total": len(findings),
                                "advisories_total": 0,
                                "findings_by_law": tally(findings, "law"),
                                "advisories_by_law": {}},
                            "exit_code": 1}, indent=2, sort_keys=True) + "\n",
                encoding="utf-8")
        print("fail-closed: zero route tables found", file=sys.stderr)
        return 2

    if opts.strict_advisories:
        findings = sorted(findings + advisories,
                          key=lambda r: (r["path"], r["index"], r["law"]))
        advisories = []

    for entry in entries:
        entry["findings"] = [f for f in findings
                             if f["path"] == entry["path"]
                             and f["index"] == entry["index"]]
        entry["advisories"] = [a for a in advisories
                               if a["path"] == entry["path"]
                               and a["index"] == entry["index"]]
    findings.sort(key=lambda r: (r["path"], r["index"], r["law"], r["detail"]))
    advisories.sort(key=lambda r: (r["path"], r["index"], r["law"],
                                   r["detail"]))
    entries.sort(key=lambda e: (e["path"], e["index"]))

    exit_code = 1 if findings else 0
    report = {
        "schema": SCHEMA,
        "tool": TOOL,
        "inputs": {
            "roots": sorted(r.as_posix() for r in roots),
            "tables": sorted(p.as_posix() for p in explicit),
            "base": opts.base,
            "strict_advisories": opts.strict_advisories,
        },
        "census": census,
        "summary": {
            "findings_total": len(findings),
            "advisories_total": len(advisories),
            "findings_by_law": tally(findings, "law"),
            "advisories_by_law": tally(advisories, "law"),
        },
        "entries": entries,
        "findings": findings,
        "advisories": advisories,
        "file_level_findings": [f for f in findings if f["index"] == -1],
        "file_level_advisories": [a for a in advisories if a["index"] == -1],
        "exit_code": exit_code,
    }

    if opts.json_out:
        Path(opts.json_out).write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
    if opts.md_out:
        Path(opts.md_out).write_text(render_markdown(report), encoding="utf-8")
    if not opts.json_out and not opts.md_out:
        print(json.dumps(report["summary"], indent=2, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
