#!/usr/bin/env python3
"""W527 mm4 — canonical route audit: duplicate paths and trailing-slash drift
across static-site route SPECS (declaration vs declaration, file vs file).

SCHEMA ``l3-portfolio/route-spec-slash-dupe/v1``. Pure stdlib, offline,
read-only, byte-deterministic (no clock, no mtime, no RNG, sorted walks,
``sort_keys=True``).

WHY THIS EXISTS — the incumbency carve (source-read 2026-12-29)
---------------------------------------------------------------
Every incumbent that looks at route duplication is blind to at least one of
the two axes this CLI owns — the CROSS-SPEC join and the slash FORM:

* ``scripts/case_route_integrity_cli.py`` (W526) judges ONE table against
  ITSELF. Its ``normalize()`` strips a trailing slash, so ``/case`` and
  ``/case/`` collide under its R3, but ``/a.html`` and ``/a/`` stay distinct
  keys BY DESIGN and the docstring says so: form equivalence against disk is
  W477's law. It never joins two FILES, never counts slash FORM, never checks
  whether one document anchors its routes consistently, and never sees the
  ``index.html`` vs ``/`` alias because those are different strings.
* ``scripts/sitemap_route_diff_cli.py`` (W477) diffs sitemap DECLARATION
  against local HTML REALITY on disk — not spec against spec.
* ``scripts/canonical_policy_lint_cli.py`` (W510) S1/E1 applies a slash policy
  and an encoding collision to canonical TAGS inside RENDERED PAGES.
* ``tools/check_canonical_hreflang.py`` (W368) S1 takes a minority-slash
  census over in-page hrefs, again over HTML.
* ``scripts/check_seo_meta.py`` (W253) R1 ``rstrip("/")`` on both sides, so
  the slash axis is invisible there by construction.
* ``scripts/robots_sitemap_count_cli.py`` R3 and ``tools/check_sitemap.py``
  U1-U3 own duplicate ``<loc>`` inside a single sitemap XML document.

What nobody owned is the JSON route manifest taken as a CORPUS: a build that
ships ``tools/route_weight_budget_example.json`` AND
``fixtures/route-weight-budget/clean.json`` declares one URL space twice, and
each file is internally clean. This CLI owns that join, plus the form
questions W526 deliberately refuses, plus the root alias no normalizer sees.

Grounding (live docs, fetched 2026-12-29, cited in the wave report):
  https://developers.google.com/search/blog/2010/04/to-slash-or-not-to-slash
  https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls
  https://datatracker.ietf.org/doc/html/rfc3986#section-6.2.3
Google: ``/foo`` and ``/foo/`` "can be two distinct resources", and serving
one with 200 while the other redirects is what REDUCES duplicate content; the
risky shape is the directory-style case where both resolve. RFC 3986 6.2.3
makes syntax-based normalization OPTIONAL for a pure indexer and keeps
adjacent empty path segments (``//``) a DIFFERENT path — so a spec that emits
one relies on host behaviour it does not control.

INPUT — JSON objects with a top-level ``routes`` list. Per route row:
  ``path``  REQUIRED string. Site-root-relative (``/about.html``), relative to
            the spec base (``about.html``), or an absolute http(s) URL.
  ``canonical``   optional; ignored here — W526 owns canonical claims.
  ``slash_policy`` optional ``trailing`` / ``none`` / ``as-declared``.
A file whose ``routes`` is missing, or whose list has no row carrying a string
``path``, is a breadcrumb/weight shape and counts as SKIPPED, never a finding:
``tools/breadcrumb_nav_example.json`` proves a ``routes`` key alone is not
enough to infer a route table in this repo. A file named with ``--spec`` is a
spec by operator declaration, so a malformed one IS an S0 finding.

LAWS — findings (rc 1)
  S0 malformed_spec           unparsable JSON, ``routes`` not a list / empty,
                              a row that is not an object, a row with no string
                              ``path``, an unusable ``path``, or a
                              non-string ``slash_policy``.
  D1 duplicate_across_specs   one normalized route claimed by >= 2 SPEC FILES:
                              the build routes the same URL twice from two
                              manifests and nothing declares which wins.
  D2 mixed_slash_form         one spec declares extension-less routes in BOTH
                              trailing-slash and bare form, so the generator
                              has no single canonical form and every bare/slash
                              pair is a duplicate-in-waiting.
  D3 anchor_form_drift        one spec mixes base-relative rows with
                              root-absolute or absolute ones, so the same route
                              resolves differently depending on which row the
                              build reads first.
  D4 host_form_conflict       specs on ONE HOST disagree on the dominant
                              extension-less slash form; whichever form the host
                              serves, the other spec's URLs are duplicate
                              content. A spec declaring ``slash_policy`` is
                              judged by its own word; ``--slash-policy``
                              overrides every spec.
  D5 unstable_path_shape      a ``path`` whose identity depends on
                              normalization the spec does not control: adjacent
                              slashes (``//``), a percent-encoded slash
                              (``%2F``, which CDNs rewrite), or ``..`` that
                              resolves above the site root.
  D6 file_under_slash         a file-looking final segment declared WITH a
                              trailing slash (``/rag.html/``): a static file is
                              never a directory on any host in this fleet.

ADVISORIES (rc-neutral unless --strict-advisories)
  A1 no_slash_policy_declared file-level: the spec has extension-less routes
                              but declares no ``slash_policy``, so D2/D4 fall
                              back to a majority census instead of its own word.
  A2 malformed_slash_policy   ``slash_policy`` present but not one of trailing /
                              none / as-declared.
  A3 off_base_host            an absolute ``path`` on a host other than the
                              spec's ``base_url`` host: it leaves this spec's
                              namespace, so D1 cannot see a collision there.
  A4 case_only_difference     two routes whose fold keys differ only in letter
                              case: static hosts disagree on path sensitivity.
  A5 index_root_alias         ``index.html`` (or ``<dir>/index.html``) AND the
                              directory route it aliases (``/`` or ``<dir>/``)
                              both declared in the corpus, cross-spec or within
                              one spec. Most static hosts serve both as one page.
  A6 route_has_query          a ``path`` carrying a query string: a route with a
                              query is not a canonical page URL.

EXIT CODES: 0 clean (advisories allowed) · 1 findings (or advisories with
--strict-advisories) · 2 usage/fail-closed (no --root and no --spec, a missing
:path, a root that is not a directory, a protected tree, no *.json found, ZERO
specs found, an output path inside the scanned set, or a bad --slash-policy).
Same gate as every other ``scripts/*_cli.py`` this joins; the inverted
conventions of ``tools/check_sitemap.py`` are not copied.

ROUTE IDENTITY (decides every join, so it is written down): a path is joined
against the spec's ``base_url`` (``--base`` when the spec omits one), reduced
to ``host + path`` with host case-folded and a default port dropped,
percent-escapes DECODED, repeated slashes collapsed, dot segments resolved, and
a trailing slash stripped EXCEPT at the root. Query and fragment never take
part in identity. Unlike W526 the raw declared FORM survives beside the key:
here the form is the subject of the audit, not something to normalize away.
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

SCHEMA = "l3-portfolio/route-spec-slash-dupe/v1"
TOOL = "route_spec_slash_dupe_cli.py"

DEFAULT_BASE = "https://jonathonhendersonphd.com"
PROTECTED_PARTS = frozenset({"ZWork", "Probate"})
SLASH_RUN_RX = re.compile(r"/{2,}")
PCT_SLASH_RX = re.compile(r"%2f", re.IGNORECASE)
FINAL_EXT_RX = re.compile(r"^[^/]*\.[^./]+$")
SLASH_POLICIES = ("trailing", "none", "as-declared")


def escapes_root(path: str) -> bool:
    """Whether resolving dot segments pops ABOVE the site root.

    ``posixpath.normpath("/a/../../x")`` answers ``/x`` and hides the escape,
    so the segments are walked by hand: a route that leaves the root has no
    stable identity on a static host.
    """
    depth = 0
    for seg in path.split("/"):
        if seg == "..":
            depth -= 1
            if depth < 0:
                return True
        elif seg and seg != ".":
            depth += 1
    return False


LAW_LABELS = {
    "S0": "malformed_spec",
    "D1": "duplicate_across_specs",
    "D2": "mixed_slash_form",
    "D3": "anchor_form_drift",
    "D4": "host_form_conflict",
    "D5": "unstable_path_shape",
    "D6": "file_under_slash",
    "A1": "no_slash_policy_declared",
    "A2": "malformed_slash_policy",
    "A3": "off_base_host",
    "A4": "case_only_difference",
    "A5": "index_root_alias",
    "A6": "route_has_query",
}


# --------------------------------------------------------------------------
# URL handling
# --------------------------------------------------------------------------
def base_of(doc: dict, opts: argparse.Namespace) -> str:
    """A spec's base URL, accepting the spellings that live in this repo."""
    for key in ("base_url", "site_base_url", "base"):
        value = doc.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip().rstrip("/")
    return (opts.base or DEFAULT_BASE).strip().rstrip("/")


def declared_policy(doc: dict) -> str:
    """The spec's own validated slash_policy, empty when absent or invalid."""
    value = doc.get("slash_policy")
    if isinstance(value, str) and value.strip().lower() in SLASH_POLICIES:
        return value.strip().lower()
    return ""


def policy_present(doc: dict) -> bool:
    """Whether the spec wrote ANY slash_policy key, valid or not.

    A malformed value is A2's business; A1 is for a spec that never said.
    """
    return doc.get("slash_policy") not in (None, "")


def usable_path(url: str) -> str | None:
    """None when the declared path can be audited, else why not."""
    if not url.strip():
        return "blank"
    if any(ch.isspace() for ch in url):
        return "contains whitespace"
    parts = urlsplit(url)
    if parts.scheme and parts.scheme.lower() not in ("http", "https"):
        return f"scheme {parts.scheme!r} is not http/https"
    if parts.scheme and not parts.netloc:
        return "no host"
    if not parts.path:
        return "empty path"
    return None


def join_against(base: str, url: str) -> str:
    if urlsplit(url).scheme:
        return url
    root = base if base.endswith("/") else base + "/"
    return urljoin(root, url)


def shape_of(joined: str) -> tuple[str | None, str | None, dict]:
    """``(fold_key, reason, detail)`` for a joined URL.

    ``detail`` keeps what the identity throws away: the normalized path WITH
    its slash form, and whether the row carried a query, a fragment, a double
    slash or a percent-encoded slash.
    """
    parts = urlsplit(joined)
    scheme = (parts.scheme or "https").lower()
    host = parts.netloc.lower()
    if scheme == "http" and host.endswith(":80"):
        host = host[:-3]
    elif scheme == "https" and host.endswith(":443"):
        host = host[:-4]
    raw_path = parts.path or "/"
    path = unquote(raw_path)
    collapsed = posixpath.normpath(SLASH_RUN_RX.sub("/", path))
    if not collapsed.startswith("/"):
        collapsed = "/" + collapsed
    # normpath eats the trailing slash; restore it so FORM survives the join.
    form = collapsed if collapsed == "/" else (
        collapsed + "/" if path.endswith("/") else collapsed)
    fold = "/" if form == "/" else form.rstrip("/")
    # The leaf is the last NON-EMPTY segment: "/rag.html/" names a file.
    leaf = (form.rstrip("/") or "/").rsplit("/", 1)[-1]
    detail = {
        "host": host,
        "path": form,
        "fold": fold,
        "bare": form == "/" or not form.endswith("/"),
        "filelike": bool(FINAL_EXT_RX.match(leaf)),
        "query": bool(parts.query),
        "fragment": bool(parts.fragment),
        "run": "//" in path,
        "pct": bool(PCT_SLASH_RX.search(raw_path)),
    }
    if not host:
        return None, "no host after joining against the spec base", detail
    if escapes_root(path):
        return None, "dot segments resolve above the site root", detail
    return f"{host}{fold}", None, detail


# --------------------------------------------------------------------------
# Guards / discovery
# --------------------------------------------------------------------------
def is_protected(path: Path) -> bool:
    return bool(PROTECTED_PARTS.intersection(path.parts))


def rel_of(path: Path, roots: list[Path]) -> str:
    for root in sorted(roots, key=lambda r: len(r.parts), reverse=True):
        try:
            return path.relative_to(root).as_posix()
        except ValueError:
            continue
    return path.as_posix()


def discover(roots: list[Path], explicit: list[Path]) -> list[Path]:
    found: set[Path] = set(explicit)
    for root in roots:
        for path in sorted(root.rglob("*.json")):
            resolved = path.resolve()
            if path.is_file() and not is_protected(resolved):
                found.add(resolved)
    return sorted(found, key=lambda p: p.as_posix())


def is_route_spec(doc: dict) -> bool:
    """Whether a --root-discovered document claims to be an auditable spec.

    A top-level ``routes`` key is not enough (breadcrumb rows are
    ``{label, chain}``), but a NON-list ``routes`` IS worth reporting: the
    document claims the key and got the type wrong.
    """
    routes = doc.get("routes")
    if not isinstance(routes, list):
        return True
    return any(isinstance(row, dict) and isinstance(row.get("path"), str)
               for row in routes)


def tally(rows: list[dict], key: str) -> dict:
    out: dict[str, int] = {}
    for row in rows:
        out[row[key]] = out.get(row[key], 0) + 1
    return dict(sorted(out.items()))


# --------------------------------------------------------------------------
# Per-spec scan
# --------------------------------------------------------------------------
def scan_spec(doc: dict, rel: str, opts: argparse.Namespace, census: dict
              ) -> tuple[list[dict], list[dict], list[dict]]:
    """Rows, findings and advisories contributed by one spec file."""
    findings: list[dict] = []
    advisories: list[dict] = []
    rows: list[dict] = []

    def finding(law: str, index: int, detail: str) -> None:
        findings.append({"path": rel, "spec": rel, "index": index,
                         "law": law, "detail": detail})

    def advisory(law: str, index: int, detail: str) -> None:
        advisories.append({"path": rel, "spec": rel, "index": index,
                           "law": law, "detail": detail})

    policy = doc.get("slash_policy")
    if policy is not None and not isinstance(policy, str):
        finding("S0", -1, "slash_policy is present but not a string")
    elif isinstance(policy, str) and policy.strip():
        if policy.strip().lower() not in SLASH_POLICIES:
            advisory("A2", -1, f"slash_policy {policy!r} is not one of "
                               f"{', '.join(SLASH_POLICIES)}")

    base = base_of(doc, opts)
    base_host = (urlsplit(base).netloc or "localhost").lower()

    routes = doc.get("routes")
    if not isinstance(routes, list):
        finding("S0", -1, "routes is present but not a list")
        return rows, findings, advisories
    if not routes:
        finding("S0", -1, "routes is an empty list")
        return rows, findings, advisories

    extless = {"slash": 0, "bare": 0}
    anchors = {"root": 0, "relative": 0, "absolute": 0}
    for index, route in enumerate(routes):
        if not isinstance(route, dict):
            finding("S0", index, "route row is not an object")
            continue
        raw = route.get("path")
        if not isinstance(raw, str):
            finding("S0", index, "route row carries no string path")
            continue
        reason = usable_path(raw)
        if reason:
            finding("S0", index, f"path {raw!r} is unusable: {reason}")
            continue
        parts = urlsplit(raw)
        if parts.scheme:
            anchors["absolute"] += 1
        elif parts.path.startswith("/"):
            anchors["root"] += 1
        else:
            anchors["relative"] += 1
        key, why, detail = shape_of(join_against(base, raw))
        if key is None:
            finding("D5", index, f"path {raw!r} is unstable: {why}")
            continue
        if detail["run"] or detail["pct"]:
            bits = []
            if detail["run"]:
                bits.append("adjacent slashes in the path")
            if detail["pct"]:
                bits.append("a percent-encoded slash")
            finding("D5", index, f"path {raw!r} is unstable: "
                                 f"{', '.join(bits)}; RFC 3986 6.2.3 makes "
                                 "normalization optional and CDNs rewrite "
                                 "%2F, so this route's identity is the "
                                 "host's choice")
        leaf = detail["path"].rsplit("/", 1)[-1]
        if detail["filelike"] and detail["path"].endswith("/"):
            finding("D6", index, f"path {raw!r} declares {leaf!r} — a file — "
                                 "under a trailing slash; a static file is "
                                 "never a directory")
        if detail["query"]:
            advisory("A6", index, f"path {raw!r} carries a query string; a "
                                  "route URL with a query is not a canonical "
                                  "page address")
        host = detail["host"]
        if parts.scheme and host != base_host:
            advisory("A3", index, f"path {raw!r} is absolute to host "
                                  f"{host!r}, not the spec base host "
                                  f"{base_host!r}: it leaves this spec's "
                                  "namespace, so D1 cannot see a collision "
                                  "there")
        # The root "/" has no bare/slash pair to disagree about, and a file
        # route (x.html) is pinned to its form by the filesystem, so neither
        # feeds the extension-less slash census.
        counted = detail["fold"] != "/" and not detail["filelike"]
        if counted:
            extless["slash" if not detail["bare"] else "bare"] += 1
        rows.append({
            "spec": rel, "path": raw, "index": index, "host": host,
            "key": key, "fold": detail["fold"], "form": detail["path"],
            "slash_form": "bare" if detail["bare"] else "slash",
            "anchor": ("absolute" if parts.scheme else
                       ("root" if parts.path.startswith("/") else "relative")),
            "filelike": detail["filelike"], "fragment": detail["fragment"],
            "form_counted": counted,
        })
        census["routes"] += 1

    census["extless_slash"] += extless["slash"]
    census["extless_bare"] += extless["bare"]
    if extless["slash"] and extless["bare"]:
        finding("D2", -1, f"spec mixes extension-less slash forms "
                          f"({extless['slash']} trailing, {extless['bare']} "
                          "bare); with no single form the generator emits "
                          "duplicate content")
    elif not declared_policy(doc) and not policy_present(doc) and (
            extless["slash"] or extless["bare"]):
        advisory("A1", -1, "spec declares extension-less routes with no "
                           "slash_policy; D2/D4 fall back to a majority "
                           "census instead of the spec's own word")
    forms_used = [name for name in ("root", "relative", "absolute")
                  if anchors[name]]
    if len(forms_used) > 1 and "relative" in forms_used:
        finding("D3", -1, f"spec mixes path anchor forms "
                          f"({', '.join(forms_used)}); a base-relative row "
                          "resolves against the spec base while a root-"
                          "absolute row does not, so one file describes no "
                          "single URL space")
    return rows, findings, advisories


# --------------------------------------------------------------------------
# Cross-spec joins
# --------------------------------------------------------------------------
def cross_spec_joins(rows: list[dict], findings: list[dict],
                     advisories: list[dict], policy_of: dict[str, str],
                     majority_of: dict[str, str]) -> tuple[int, int]:
    """Return ``(collision_keys, alias_pairs)`` for the census."""
    by_key: dict[str, list[dict]] = {}
    for row in rows:
        by_key.setdefault(row["key"], []).append(row)

    # D1 — one route key claimed by more than one spec file.
    collisions = 0
    for key in sorted(by_key):
        group = sorted(by_key[key], key=lambda r: (r["spec"], r["index"]))
        specs = sorted({r["spec"] for r in group})
        if len(specs) < 2:
            continue
        collisions += 1
        forms = sorted({r["form"] for r in group})
        for row in group:
            findings.append({
                "path": row["spec"], "spec": row["spec"],
                "index": row["index"], "law": "D1",
                "detail": (f"route {row['fold']!r} on host {row['host']!r} is "
                           f"declared by {len(specs)} specs "
                           f"({', '.join(specs)}) as "
                           f"{' or '.join(repr(f) for f in forms)}; the build "
                           "routes one URL twice with no winner")})

    # A4 — fold keys differing only in letter case.
    by_case: dict[str, list[str]] = {}
    for key in sorted(by_key):
        by_case.setdefault(key.lower(), []).append(key)
    for low in sorted(by_case):
        keys = sorted(set(by_case[low]))
        if len(keys) < 2:
            continue
        for key in keys:
            others = [k for k in keys if k != key]
            for row in sorted(by_key[key], key=lambda r: (r["spec"],
                                                           r["index"])):
                advisories.append({
                    "path": row["spec"], "spec": row["spec"],
                    "index": row["index"], "law": "A4",
                    "detail": (f"route {row['fold']!r} on host {row['host']!r} "
                               f"collides with {others[0]!r} up to letter case; "
                               "static hosts disagree on path case "
                               "sensitivity")})

    # A5 — index.html and the directory route it aliases.
    alias_pairs = 0
    declared = set(by_key)
    for key in sorted(declared):
        host, fold = key.split("/", 1)
        fold = "/" + fold
        if fold.rsplit("/", 1)[-1] != "index.html":
            continue
        dirroute = ("/" if fold == "/index.html"
                    else fold[: -len("index.html")])
        dirkey = host + (dirroute if dirroute == "/"
                         else dirroute.rstrip("/"))
        if dirkey not in declared or dirkey == key:
            continue
        alias_pairs += 1
        for row in sorted(by_key[key] + by_key[dirkey],
                          key=lambda r: (r["spec"], r["index"])):
            advisories.append({
                "path": row["spec"], "spec": row["spec"],
                "index": row["index"], "law": "A5",
                "detail": (f"the corpus declares {fold!r} and the directory "
                           f"route {dirroute!r} it aliases on host {host!r}; "
                           "most static hosts serve both as one page, so they "
                           "are duplicate URLs")})

    # D4 — per host, specs disagreeing on the dominant slash form.
    host_rows: dict[str, list[dict]] = {}
    for row in rows:
        if row["form_counted"]:
            host_rows.setdefault(row["host"], []).append(row)
    for host in sorted(host_rows):
        cells: dict[str, dict[str, int]] = {}
        for row in host_rows[host]:
            cell = cells.setdefault(row["spec"], {"slash": 0, "bare": 0})
            cell[row["slash_form"]] += 1
        if len(cells) < 2:
            continue
        winners: dict[str, str] = {}
        for spec in sorted(cells):
            policy = policy_of.get(spec, "")
            if policy == "trailing":
                winners[spec] = "slash"
            elif policy == "none":
                winners[spec] = "bare"
            elif cells[spec]["slash"] and cells[spec]["bare"]:
                continue  # D2 owns this spec already
            elif cells[spec]["slash"] or cells[spec]["bare"]:
                winners[spec] = "slash" if cells[spec]["slash"] else "bare"
        if len(set(winners.values())) < 2:
            continue
        majority = majority_of.get(host)
        for spec in sorted(winners):
            if winners[spec] == majority:
                continue
            for row in sorted((r for r in host_rows[host]
                               if r["spec"] == spec),
                              key=lambda r: (r["spec"], r["index"])):
                findings.append({
                    "path": row["spec"], "spec": row["spec"],
                    "index": row["index"], "law": "D4",
                    "detail": (f"spec {spec!r} declares extension-less routes "
                               f"on host {host!r} in {winners[spec]} form "
                               "while the host's other specs use "
                               f"{majority} form; whichever the host serves, "
                               "the other form is duplicate content")})
    return collisions, alias_pairs


def majority_form(rows: list[dict]) -> dict[str, str]:
    """Per host, the extension-less slash form the corpus leans toward."""
    counts: dict[str, dict[str, int]] = {}
    for row in rows:
        if not row["form_counted"]:
            continue
        cell = counts.setdefault(row["host"], {"slash": 0, "bare": 0})
        cell[row["slash_form"]] += 1
    return {host: ("slash" if cell["slash"] >= cell["bare"] else "bare")
            for host, cell in sorted(counts.items())}


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------
def render_markdown(report: dict) -> str:
    census = report["census"]
    summary = report["summary"]
    lines = [
        f"# {TOOL} — canonical route audit (duplicate paths, slash drift)",
        "",
        f"Schema `{report['schema']}` · pure stdlib · offline · read-only · "
        "byte-deterministic.",
        "",
        f"**Exit code {report['exit_code']}** — {summary['findings_total']} "
        f"finding(s), {summary['advisories_total']} advisory(ies).",
        "",
        "## Census", "", "|metric|value|", "|---|---|",
    ]
    for key in ("files_scanned", "specs", "skipped", "malformed", "routes",
                "hosts", "extless_slash", "extless_bare", "collision_keys",
                "alias_pairs"):
        lines.append(f"|`{key}`|{census.get(key)}|")
    for heading, tally_key, bucket in (
            ("Findings", "findings_by_law", "findings"),
            ("Advisories", "advisories_by_law", "advisories")):
        lines += ["", f"## {heading} by law", "", "|law|name|count|",
                  "|---|---|---|"]
        counts = summary[tally_key]
        for law in sorted(counts):
            lines.append(f"|`{law}`|{LAW_LABELS.get(law, '?')}|{counts[law]}|")
        if not counts:
            lines.append(f"|-|no {heading.lower()}|0|")
        detail = report[bucket]
        lines += ["", f"## {heading} detail ({len(detail)})", ""]
        if not detail:
            lines.append(f"None. The corpus is clean against "
                         f"{heading.lower()}.")
            continue
        lines += ["|law|spec|row|detail|", "|---|---|---|---|"]
        for row in detail:
            index = "-" if row["index"] < 0 else str(row["index"])
            text = row["detail"].replace("|", "\\|")
            lines.append(f"|`{row['law']}`|`{row['spec']}`|{index}|{text}|")
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=TOOL,
        description="Audit JSON static-route specs for duplicate paths and "
                    "trailing-slash drift across specs. Offline, stdlib only.")
    parser.add_argument("--root", action="append", default=[], metavar="DIR",
                        help="directory to walk for *.json specs (repeatable)")
    parser.add_argument("--spec", action="append", default=[], metavar="FILE",
                        help="name one spec file explicitly; a malformed named "
                             "file is an S0 finding (repeatable)")
    parser.add_argument("--base", default=DEFAULT_BASE,
                        help="fallback base_url for specs that omit one")
    parser.add_argument("--slash-policy", choices=SLASH_POLICIES, default=None,
                        help="override every spec's own slash_policy when "
                             "deciding D4")
    parser.add_argument("--strict-advisories", action="store_true",
                        help="promote advisories to findings (exit 1)")
    parser.add_argument("--json-out", metavar="PATH")
    parser.add_argument("--md-out", metavar="PATH")
    return parser


def fail_closed_payload(census: dict, findings: list[dict]) -> str:
    return json.dumps(
        {"schema": SCHEMA, "tool": TOOL, "census": census,
         "summary": {"findings_total": len(findings), "advisories_total": 0,
                     "findings_by_law": tally(findings, "law"),
                     "advisories_by_law": {}},
         "exit_code": 1}, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        opts = parser.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0

    if not opts.root and not opts.spec:
        print("fail-closed: no --root and no --spec", file=sys.stderr)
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
        if is_protected(path.resolve()):
            print(f"fail-closed: {raw!r} is a protected tree", file=sys.stderr)
            return 2
        roots.append(path.resolve())
    explicit: list[Path] = []
    for raw in opts.spec:
        path = Path(raw)
        if not path.is_file():
            print(f"fail-closed: no such spec {raw!r}", file=sys.stderr)
            return 2
        if is_protected(path.resolve()):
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
        target = Path(out).resolve()
        # Writing a report into the scanned set poisons the next sweep: the
        # file itself, or any descendant of a root, is refused.
        if target in scanned or any(target != root and root in target.parents
                                    for root in list(roots) + explicit):
            print(f"fail-closed: output {out!r} sits inside the scanned set",
                  file=sys.stderr)
            return 2

    for out in (opts.json_out, opts.md_out):
        if out:
            Path(out).resolve().parent.mkdir(parents=True, exist_ok=True)
    census = {"files_scanned": len(files), "specs": 0, "skipped": 0,
              "malformed": 0, "routes": 0, "hosts": 0, "extless_slash": 0,
              "extless_bare": 0, "collision_keys": 0, "alias_pairs": 0}
    explicit_set = set(explicit)
    rows: list[dict] = []
    findings: list[dict] = []
    advisories: list[dict] = []
    policy_of: dict[str, str] = {}

    for path in files:
        rel = rel_of(path, roots)
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            census["malformed"] += 1
            if path not in explicit_set:
                census["skipped"] += 1
                continue
            census["specs"] += 1
            findings.append({"path": rel, "spec": rel, "index": -1, "law": "S0",
                             "detail": f"unreadable or unparsable JSON: {exc}"})
            continue
        if not isinstance(doc, dict) or "routes" not in doc:
            if path not in explicit_set:
                census["skipped"] += 1
                continue
            census["specs"] += 1
            findings.append({"path": rel, "spec": rel, "index": -1, "law": "S0",
                             "detail": "no top-level routes key"})
            continue
        if path not in explicit_set and not is_route_spec(doc):
            census["skipped"] += 1
            continue
        census["specs"] += 1
        if not isinstance(doc.get("routes"), list):
            census["malformed"] += 1
        spec_rows, spec_findings, spec_advisories = scan_spec(
            doc, rel, opts, census)
        policy_of[rel] = opts.slash_policy or declared_policy(doc)
        rows += spec_rows
        findings += spec_findings
        advisories += spec_advisories

    if census["specs"] == 0:
        if opts.json_out:
            Path(opts.json_out).write_text(
                fail_closed_payload(census, findings), encoding="utf-8")
        print("fail-closed: zero route specs found", file=sys.stderr)
        return 2

    collisions, alias_pairs = cross_spec_joins(
        rows, findings, advisories, policy_of, majority_form(rows))
    census["hosts"] = len({row["host"] for row in rows})
    census["collision_keys"] = collisions
    census["alias_pairs"] = alias_pairs

    if opts.strict_advisories:
        findings = sorted(findings + advisories,
                          key=lambda r: (r["path"], r["index"], r["law"],
                                         r["detail"]))
        advisories = []

    for row in rows:
        row["findings"] = [f for f in findings
                           if (f["spec"], f["index"]) == (row["spec"],
                                                           row["index"])]
        row["advisories"] = [a for a in advisories
                             if (a["spec"], a["index"]) == (row["spec"],
                                                             row["index"])]
    findings.sort(key=lambda r: (r["path"], r["index"], r["law"], r["detail"]))
    advisories.sort(key=lambda r: (r["path"], r["index"], r["law"],
                                   r["detail"]))
    rows.sort(key=lambda r: (r["spec"], r["index"]))

    exit_code = 1 if findings else 0
    report = {
        "schema": SCHEMA,
        "tool": TOOL,
        "inputs": {
            "roots": sorted(r.as_posix() for r in roots),
            "specs": sorted(p.as_posix() for p in explicit),
            "base": opts.base,
            "slash_policy": opts.slash_policy,
            "strict_advisories": opts.strict_advisories,
        },
        "census": census,
        "summary": {
            "findings_total": len(findings),
            "advisories_total": len(advisories),
            "findings_by_law": tally(findings, "law"),
            "advisories_by_law": tally(advisories, "law"),
        },
        "rows": rows,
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
