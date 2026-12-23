#!/usr/bin/env python3
"""W194 (2026-12-23) — canonical-host & redirect-chain linter CLI (JSONL->MD).

Reads a JSONL trace log of portfolio route fetches — one JSON object per line,
each line one route's crawl trace — and checks three things the video overhaul
and the published site both depend on:

* **Multi-hop redirects.** Every extra hop is a round trip a crawler and a
  visitor both pay for, and a chain is how a site ends up served at two
  addresses at once.
* **Mixed HTTP/HTTPS links.** An inbound ``http://`` link into an ``https://``
  canonical buys a redirect on every click and splits the link signal.
* **Trailing-slash inconsistency.** ``/case-studies`` and ``/case-studies/``
  are two addresses for one page unless the server says otherwise. Google
  Search Central's own guidance ("To slash or not to slash",
  developers.google.com/search/blog/2010/04/to-slash-or-not-to-slash) is that
  BOTH spellings answer ``200`` unless you pick one — which is exactly why
  ``slash_policy`` defaults to ``"any"`` (measure, do not police) and why C6
  only fires when the site disagrees WITH ITSELF.

One page, one address. That is the whole law.

Pure stdlib; deterministic; NO CLOCK; fail-closed.

Trace-log shape (l3-portfolio/canonical-host-lint/v1), ONE JSON OBJECT PER LINE::

    {"id": "home",
     "url": "http://jonathonhendersonphd.com/",
     "canonical": "https://jonathonhendersonphd.com/",
     "slash_policy": "none",
     "links": ["https://jonathonhendersonphd.com/case-studies/",
               "http://jonathonhendersonphd.com/case-studies"],
     "chain": [{"status": 301, "location": "https://www.jonathonhendersonphd.com/"},
               {"status": 200, "location": null}]}

``chain`` is read in order: hop *i* is the response to the URL the previous hop
redirected to, and ``location`` is where to go next. The terminal hop is the
first non-3xx response. ``links`` are hrefs observed ON that route — the
mixed-scheme and trailing-slash evidence. ``slash_policy`` is optional
(``none`` | ``always`` | ``any``); absent, no slash law is applied to a route's
own URLs and only INTERNAL inconsistency between two observed links fires C6.

The JSONL boundary, stated because it is a design decision and not an accident:
a line that fails to decode is **E0**, not R0 — failing the whole audit on one
corrupt line of a hundred hides the other ninety-nine, and the line number plus
the reason is the fixer's whole input. R0 is reserved for a file that is not a
trace log at all. Three shapes are accepted as "a trace log": one object per
line, a pretty-printed JSON array of records, and a manifest carrying a
``lines`` or ``records`` list. A single JSON object that is NOT one of those
(and has no ``chain`` key) is R0, because a manifest of prose is not a trace.

Cap resolution (first hit wins; every finding names its ``source``)
-------------------------------------------------------------------
1. the line's own ``max_hops``
2. the log's own ``defaults.max_hops``
3. the built-in ``DEFAULT_MAX_HOPS`` (1)

The built-in is 1 because Google *recommends* one hop, not because Google
*tolerates* only one: Googlebot follows up to 10 redirects by default, and
several SEO guides quote five. Tolerating ten is not the same as recommending
ten — this tool enforces the recommendation and reports the tolerance in the
report header so the gap is visible rather than hidden.

Laws
----
C1 ``redirect_chain_too_long``   — redirect hops over the resolved ``max_hops``.
C2 ``redirect_loop``             — the chain revisits a URL it already visited.
C3 ``chain_ends_not_2xx``        — the terminal hop is not 2xx (a chain that
                                   dies at 404/500, or ends on a redirect with
                                   no continuation).
C4 ``canonical_host_mismatch``   — the final URL's HOST is not the canonical's.
C5 ``mixed_scheme_links``        — an observed link uses the other scheme.
C6 ``trailing_slash_inconsistency`` — two observed links differ ONLY by a
                                   trailing slash, or a declared ``slash_policy``
                                   is contradicted by the canonical or a link.
C7 ``final_url_not_canonical``   — the final URL differs from the canonical in
                                   scheme, path, port or slash (the HOST is
                                   C4's law, so it is never double-counted).
C8 ``redirect_not_permanent``    — a 302/303/307 hop where the chain's whole
                                   purpose is canonicalisation: MDN splits
                                   permanent (301, 308) from temporary
                                   (302, 303, 307), and a temporary redirect
                                   hands the crawler no signal that the target
                                   is canonical.
C9 ``canonical_host_not_unique`` — MORE THAN ONE distinct canonical host across
                                   the whole log, so the site is served at two
                                   addresses and every page is crawled twice.
E0 ``entry_incomplete``          — ONE finding per line naming EVERY reason it
                                   could not be read (bad JSON, missing required
                                   key, ``chain`` not a list, a hop that is not
                                   an object, a non-numeric ``status``, a 3xx
                                   with no ``location``).
A1 ``hops_at_the_cap``           — ADVISORY (rc-neutral): hops == ``max_hops``.
A2 ``link_host_off_canonical``   — ADVISORY: an observed link's host is not the
                                   canonical host.
A3 ``uppercase_in_url``          — ADVISORY: uppercase anywhere in a URL; the
                                   host is case-insensitive but the path is not.
A4 ``default_port_in_url``       — ADVISORY: an explicit ``:80``/``:443``.
A5 ``canonical_with_query_or_fragment`` — ADVISORY: the canonical carries ``?``
                                   or ``#``, so it is not one address.
A6 ``canonical_url_shared``      — ADVISORY: the same canonical declared by two
                                   routes, so one of them is mis-described.
R0                               — IO/parse fail-closed: log missing or
                                   unreadable, empty, no records, or a single
                                   JSON value that is not one of the three
                                   accepted log shapes.

Exit codes: 0 clean (advisories never change rc) · 2 findings · 1 usage/IO error.
This is the lane's dominant convention (``keyframe_bitrate_budget.py`` W193,
``route_weight_budget.py`` W192, ``check_reduced_motion.py`` W191);
``og_image_budget.py`` (W353) uses 0/1/2.

Grounding (search_hub web, 2026-12-23)
--------------------------------------
- developers.google.com/search/docs/crawling-indexing/301-redirects — "Google
  Search uses certain types of redirects as a signal that the redirect target
  should be canonical." The authority for C8: a redirect TYPE carries meaning,
  so a temporary one does not transfer the canonical signal.
- seoagencyleeds.com/blog/redirect-chain — "Google's own documentation says its
  crawlers follow up to 10 redirect hops by default, which is more than the
  five hops that several SEO guides quote." The authority for reporting the
  TOLERANCE next to the RECOMMENDED cap instead of silently using one number.
- cometweb.io/blog/redirect-chains — "Google recommends redirecting directly to
  the final destination during site moves. The practical reasons to shorten
  chains are simpler crawling, clearer attribution…" The authority for C1.
- seofix.ai/blog/redirect-chains — "point every old URL straight at its final
  200 URL in one hop, and update your links, sitemap and canonicals so nothing
  on your site needs the redirect at all." The authority for C1's default of 1
  AND for C5/C6 being about LINKS and not just about the chain: fixing the
  chain without fixing the inbound links leaves the hops in place.
- MDN — Choosing between www and non-www URLs — "Yes, you need to choose one
  and stick with it. The choice of which one to have as your canonical location
  is yours." The authority for C9 being a LOG-LEVEL law rather than a per-route
  one: the choice is made ONCE, for the whole site.
- crawlcheck.io/guides/canonical-url-audit-one-page-one-address — "One page
  should have one address that answers 200, and every other way of reaching it
  (www or not, http or https, with or without a trailing slash) should redirect
  there in one hop. The canonical tag should name exactly that address." The
  single densest statement of this tool's whole law: one address, 200, one hop,
  and www/http/slash all folded into it. Authority for C1+C3+C4+C5+C6+C7 at once.
- crawlcheck.io/blog/our-canonical-was-right-and-the-site-was-still-served-twice
  — "A canonical tag tells a crawler which address to prefer only after it has
  already fetched the page, so if both www and the bare domain return 200,
  every page is crawled twice." The authority for C9 firing on the LOG and not
  waiting for a per-route comparison, and for why a canonical tag alone cannot
  fix a two-host site.
- crawlito.com/blog/www-vs-non-www-canonical-host — "the other three variants
  of your domain answer with a single permanent redirect to it." The authority
  for C4 and for C8 applying to the host variants too.
- MDN — Redirections in HTTP — the 301/302/303/307/308 table and its permanent
  vs temporary categories, and the method-handling column. The authority for
  C8's split and for 308 counting as permanent.
- developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls
  — the canonical URL and its alternatives, in the order Google weighs them.
  The authority for treating the declared ``canonical`` as the address of record
  and every other form as a redirect source.

Usage
-----
::

    python3 tools/canonical_host_lint.py --trace tools/canonical_host_lint_example.jsonl
    python3 tools/canonical_host_lint.py --trace T.jsonl --md
    python3 tools/canonical_host_lint.py --trace T.jsonl --json
    python3 tools/canonical_host_lint.py --trace T.jsonl --quiet
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parents[1]

SCHEMA = "l3-portfolio/canonical-host-lint/v1"

# A hop that sends the client somewhere else.
REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
# MDN's permanent category. 308 is permanent AND method-preserving, so it
# carries the canonical signal exactly as 301 does.
PERMANENT_STATUSES = frozenset({301, 308})

TRACE_REQUIRED = ("id", "url", "canonical", "chain")
SLASH_POLICIES = ("none", "always", "any")

DEFAULT_MAX_HOPS = 1
DEFAULT_SLASH_POLICY = "any"
DEFAULTS = {"max_hops": DEFAULT_MAX_HOPS,
            "slash_policy": DEFAULT_SLASH_POLICY}

# Googlebot's tolerance, reported so the recommended cap is not mistaken for a
# crawler limit (seoagencyleeds.com/blog/redirect-chain).
CRAWLER_TOLERANCE_HOPS = 10

# A manifest key that turns a JSON object into a list of trace records.
MANIFEST_LIST_KEYS = ("lines", "records")


# ---------------------------------------------------------------------------
# Small helpers — the same conventions as the sibling tools in this lane
# ---------------------------------------------------------------------------
def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _num_or_none(v: Any) -> Optional[float]:
    """A declared number, or None when the key is absent/blank/non-numeric."""
    if v is None:
        return None
    if _is_num(v):
        return float(v)
    if isinstance(v, str) and v.strip():
        try:
            return float(v.strip())
        except ValueError:
            return None
    return None


def _num(v: float) -> str:
    """A number with NO exponent notation (the W192 ``%g`` lesson)."""
    if v == int(v):
        return f"{int(v):,}" if abs(v) >= 10_000 else str(int(v))
    return f"{v:,.1f}"


def _cell(v: Any) -> str:
    """One GFM table cell: collapse whitespace, then escape the pipe.

    W191/W192 lesson — a value that spanned source lines split the row in two,
    and a literal ``|`` inside a cell ends the cell early even inside a code
    span.
    """
    s = " ".join(str(v).split())
    return s.replace("|", "\\|")


def _add(bucket: List[Dict[str, Any]], subject: str, law: str, kind: str,
         detail: str) -> None:
    bucket.append({"subject": subject, "law": law, "kind": kind,
                   "detail": " ".join(detail.split())})


# ---------------------------------------------------------------------------
# URL normalisation
# ---------------------------------------------------------------------------
def _default_port(scheme: str) -> Optional[int]:
    return {"http": 80, "https": 443}.get(scheme)


def _split_url(u: Any) -> Dict[str, Any]:
    """Split a URL into the parts every law below compares.

    ``urllib.parse.urlsplit`` does the splitting; the normalisation here is the
    policy, and it is deliberately small: lowercase the scheme and the host,
    drop a DEFAULT port, keep the path's case (paths ARE case-sensitive), and
    record the trailing slash separately because C6 is entirely about it.

    IPv6 literals are handled only as far as not mistaking the colons for a
    port; a portfolio site has none, and a second bracket-stripping convention
    would be return-free.
    """
    raw = "" if u is None else str(u).strip()
    p = urlsplit(raw)
    scheme = (p.scheme or "").lower()
    netloc = (p.netloc or "").lower()
    host, port_txt = netloc, None
    if netloc.startswith("["):
        close = netloc.find("]")
        if close != -1:
            host = netloc[:close + 1]
            rest = netloc[close + 1:]
            if rest.startswith(":"):
                port_txt = rest[1:]
    elif ":" in netloc:
        host, _, port_txt = netloc.rpartition(":")
    port: Optional[int] = None
    if port_txt:
        try:
            port = int(port_txt)
        except ValueError:
            port = None
    path = p.path or ""
    trailing = path.endswith("/") and len(path) > 1
    return {"raw": raw, "scheme": scheme, "host": host, "port": port,
            "path": path, "query": p.query or "", "fragment": p.fragment or "",
            "trailing_slash": trailing,
            "default_port": port is not None
            and port == _default_port(scheme)}


def _slash_key(u: Dict[str, Any]) -> str:
    """host + path with the trailing slash removed — the C6 collision key."""
    p = u["path"]
    return f"{u['host']}{p[:-1] if u['trailing_slash'] else p}"


def _address(u: Dict[str, Any]) -> str:
    """scheme://host[:port]/path — everything C7 compares, slash included."""
    port = f":{u['port']}" if u["port"] is not None else ""
    return f"{u['scheme']}://{u['host']}{port}{u['path']}"


# ---------------------------------------------------------------------------
# Chain walk
# ---------------------------------------------------------------------------
def _walk(chain: List[Any], url: str) -> Dict[str, Any]:
    """Follow ``chain`` from ``url``.

    Returns the visited URLs, the redirect count, the terminal status, the
    terminal URL, whether it looped, and every reason a hop could not be read.
    Fail-closed: a hop that cannot be read STOPS the walk rather than being
    skipped, because skipping it would report a chain the log does not contain.
    """
    visited: List[str] = []
    bad: List[str] = []
    redirects = 0
    cur = url
    terminal: Optional[int] = None
    loop = False
    i = 0
    while i < len(chain):
        hop = chain[i]
        if not isinstance(hop, dict):
            bad.append(f"chain[{i}] is not an object")
            break
        st = hop.get("status")
        if not _is_num(st):
            bad.append(f"chain[{i}].status is not numeric")
            break
        st = int(st)
        if cur in visited:
            loop = True
            break
        visited.append(cur)
        if st not in REDIRECT_STATUSES:
            terminal = st
            break
        redirects += 1
        loc = hop.get("location")
        if not isinstance(loc, str) or not loc.strip():
            bad.append(f"chain[{i}] is {st} with no location")
            break
        cur = loc.strip()
        i += 1
    # No `else` branch here on purpose. A chain that simply RUNS OUT of hops
    # was still perfectly readable — every hop decoded — so it is C3's law
    # ("no confirmed 200"), not E0's. `bad_hops` is reserved for a hop the log
    # never finished describing: a non-object, a non-numeric status, or a 3xx
    # with no location. Mixing the two would report a truncated trace as an
    # unreadable one and send the fixer to the wrong place.
    return {"visited": visited, "redirects": redirects, "terminal": terminal,
            "terminal_url": cur, "loop": loop, "bad_hops": bad}


def _resolve_max_hops(line: Dict[str, Any],
                      manifest_defaults: Dict[str, Any]) -> Tuple[int, str]:
    """(cap, source) — line > log ``defaults`` > built-in."""
    for container, label in ((line, "line max_hops"),
                             (manifest_defaults, "defaults.max_hops")):
        v = _num_or_none(container.get("max_hops")) if isinstance(container, dict) else None
        if v is not None and v >= 0:
            return int(v), label
    return DEFAULT_MAX_HOPS, "builtin DEFAULT_MAX_HOPS"


def _resolve_slash_policy(line: Dict[str, Any],
                          manifest_defaults: Dict[str, Any]) -> Tuple[str, str]:
    """(policy, source) — line > log ``defaults`` > built-in."""
    for container, label in ((line, "line slash_policy"),
                             (manifest_defaults, "defaults.slash_policy")):
        v = container.get("slash_policy") if isinstance(container, dict) else None
        if isinstance(v, str) and v.strip().lower() in SLASH_POLICIES:
            return v.strip().lower(), label
    return DEFAULT_SLASH_POLICY, "builtin DEFAULT_SLASH_POLICY"


# ---------------------------------------------------------------------------
# The audit
# ---------------------------------------------------------------------------
def _empty_report(error: Optional[str]) -> Dict[str, Any]:
    return {"schema": SCHEMA, "lines_seen": 0, "lines_unreadable": 0,
            "manifest_lines": 0,
            "routes": [], "findings": [], "advisories": [],
            "finding_kinds": {}, "advisory_kinds": {},
            "canonical_hosts": {},
            "defaults": {"max_hops": DEFAULT_MAX_HOPS,
                         "slash_policy": DEFAULT_SLASH_POLICY,
                         "crawler_tolerance_hops": CRAWLER_TOLERANCE_HOPS,
                         "log_overrides": {}},
            "error": error}


def _tally(values) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for v in values:
        out[v] = out.get(v, 0) + 1
    return out


def _has_upper(s: str) -> bool:
    return s != s.lower()


def audit_trace(records: List[Tuple[int, Any]],
                manifest_defaults: Optional[Dict[str, Any]] = None
                ) -> Dict[str, Any]:
    """Audit a parsed trace log.

    ``records`` is ``[(line_number, payload), ...]``; a payload that is not a
    dict, or a dict carrying ``__e0__``, is an E0 line. Returns the report
    envelope.
    """
    md = manifest_defaults if isinstance(manifest_defaults, dict) else {}
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    rows: List[Dict[str, Any]] = []
    canonical_hosts: Dict[str, List[str]] = {}
    canonical_owners: Dict[str, List[str]] = {}

    for lineno, payload in records:
        if not isinstance(payload, dict) or "__e0__" in payload:
            reason = (payload.get("__e0__") if isinstance(payload, dict)
                      else "record is not a JSON object")
            _add(findings, f"line {lineno}", "E0", "entry_incomplete", reason)
            rows.append({"line": lineno, "id": f"line {lineno}", "url": "—",
                         "canonical": "—", "hops": None, "cap": None,
                         "cap_source": "—", "terminal": None, "final": "—",
                         "host_ok": None, "canonical_ok": None, "links": 0,
                         "mixed_scheme": 0, "slash_pairs": 0,
                         "slash_policy": "—", "slash_policy_source": "—",
                         "verdict": "E0"})
            continue

        rid = payload.get("id")
        rid = rid.strip() if isinstance(rid, str) and rid.strip() else f"line {lineno}"

        reasons: List[str] = []
        missing = [k for k in TRACE_REQUIRED if k not in payload]
        if missing:
            reasons.append("missing required key(s): " + ", ".join(sorted(missing)))
        chain = payload.get("chain")
        if "chain" in payload and not isinstance(chain, list):
            reasons.append("chain is not a list")
            chain = None
        links = payload.get("links")
        if "links" in payload and not isinstance(links, list):
            reasons.append("links is not a list")
            links = None

        url_raw = payload.get("url")
        canon_raw = payload.get("canonical")
        url = _split_url(url_raw if isinstance(url_raw, str) else None)
        canon = _split_url(canon_raw if isinstance(canon_raw, str) else None)
        if not url["raw"]:
            reasons.append("url is missing or not a string")
        if not canon["raw"]:
            reasons.append("canonical is missing or not a string")

        if reasons:
            _add(findings, rid, "E0", "entry_incomplete", "; ".join(reasons))
            rows.append({"line": lineno, "id": rid,
                         "url": url["raw"] or "—",
                         "canonical": canon["raw"] or "—",
                         "hops": None, "cap": None, "cap_source": "—",
                         "terminal": None, "final": "—", "host_ok": None,
                         "canonical_ok": None, "links": len(links or []),
                         "mixed_scheme": 0, "slash_pairs": 0,
                         "slash_policy": "—", "slash_policy_source": "—",
                         "verdict": "E0"})
            continue

        cap, cap_source = _resolve_max_hops(payload, md)
        policy, policy_source = _resolve_slash_policy(payload, md)
        walked = _walk(chain, url["raw"])
        final = _split_url(walked["terminal_url"])
        hops = walked["redirects"]
        bad_hops = walked["bad_hops"]
        if bad_hops:
            # A hop that cannot be read stops the walk, so the chain is partly
            # unreadable. Name it once, as E0, and suppress C3 below: C3's
            # message is about where a chain ENDS, and the real defect here is
            # a hop the log never finished describing.
            _add(findings, rid, "E0", "entry_incomplete",
                 "; ".join(bad_hops))
        # -- C1 / A1 the hop count ------------------------------------------
        if hops > cap:
            _add(findings, rid, "C1", "redirect_chain_too_long",
                 f"{hops} redirect hops exceed the cap of {cap} "
                 f"({cap_source}); Googlebot tolerates up to "
                 f"{CRAWLER_TOLERANCE_HOPS}, but the recommendation is one hop "
                 "to the final 200")
        elif hops == cap and cap > 0:
            _add(advisories, rid, "A1", "hops_at_the_cap",
                 f"{hops} redirect hop(s) is exactly the cap of {cap} "
                 f"({cap_source}) — on the limit, not over it")

        # -- C2 the loop -----------------------------------------------------
        if walked["loop"]:
            _add(findings, rid, "C2", "redirect_loop",
                 "the chain revisits a URL it already visited: "
                 + " -> ".join(walked["visited"][-3:]))

        # -- C3 the terminal status -----------------------------------------
        term = walked["terminal"]
        if term is None and not bad_hops and not walked["loop"]:
            _add(findings, rid, "C3", "chain_ends_not_2xx",
                 "the chain ends on a redirect with no continuation, so the "
                 "route has no confirmed 200 at all")
        elif term is not None and not 200 <= term <= 299:
            _add(findings, rid, "C3", "chain_ends_not_2xx",
                 f"the chain ends on {term}, not 2xx: a redirect into a {term} "
                 "is a detour, not an address")

        # -- C4 / C7 the canonical address ----------------------------------
        host_ok = bool(final["host"]) and final["host"] == canon["host"]
        if not host_ok:
            _add(findings, rid, "C4", "canonical_host_mismatch",
                 f"final host '{final['host'] or '—'}' is not the canonical "
                 f"host '{canon['host'] or '—'}'")
        else:
            diffs = []
            if final["scheme"] != canon["scheme"]:
                diffs.append(f"scheme {final['scheme']} != {canon['scheme']}")
            if (final["port"] or None) != (canon["port"] or None):
                diffs.append(f"port {final['port']} != {canon['port']}")
            if final["path"] != canon["path"]:
                diffs.append(f"path {final['path'] or '/'} != "
                             f"{canon['path'] or '/'}")
            if final["trailing_slash"] != canon["trailing_slash"]:
                diffs.append("trailing slash differs")
            if diffs:
                _add(findings, rid, "C7", "final_url_not_canonical",
                     "the final URL is not the canonical address: "
                     + "; ".join(diffs))

        # -- C5 / C6 the observed links -------------------------------------
        mixed = 0
        slash_pairs = 0
        seen_paths: Dict[str, List[Dict[str, Any]]] = {}
        for i, href in enumerate(links or []):
            if not isinstance(href, str) or not href.strip():
                continue
            link = _split_url(href)
            if canon["scheme"] and link["scheme"] and link["scheme"] != canon["scheme"]:
                mixed += 1
                _add(findings, rid, "C5", "mixed_scheme_links",
                     f"links[{i}] is {link['scheme']}:// while the canonical is "
                     f"{canon['scheme']}://: every click pays a redirect and "
                     "the link signal splits")
            if link["host"] and canon["host"] and link["host"] != canon["host"]:
                _add(advisories, rid, "A2", "link_host_off_canonical",
                     f"links[{i}] host '{link['host']}' is not the canonical "
                     f"host '{canon['host']}'")
            if _has_upper(href.strip()):
                _add(advisories, rid, "A3", "uppercase_in_url",
                     f"links[{i}] '{href.strip()}' carries uppercase; the host "
                     "is case-insensitive but the path is not")
            if link["default_port"]:
                _add(advisories, rid, "A4", "default_port_in_url",
                     f"links[{i}] carries an explicit default port "
                     f":{_default_port(link['scheme'])}")
            seen_paths.setdefault(_slash_key(link), []).append(link)
        for key in sorted(seen_paths):
            group = seen_paths[key]
            if len(group) > 1 and len({g["trailing_slash"] for g in group}) > 1:
                forms = ", ".join(sorted({g["path"] for g in group}))
                slash_pairs += 1
                _add(findings, rid, "C6", "trailing_slash_inconsistency",
                     f"two observed links resolve to '{key}' and disagree on "
                     f"the trailing slash: {forms}")

        if policy != "any":
            want = policy == "always"
            if canon["path"] and canon["trailing_slash"] != want:
                _add(findings, rid, "C6", "trailing_slash_inconsistency",
                     f"the canonical path "
                     f"{'ends' if canon['trailing_slash'] else 'does not end'} "
                     f"in a slash but the declared slash_policy is "
                     f"'{policy}' ({policy_source})")
            for i, href in enumerate(links or []):
                if not isinstance(href, str) or not href.strip():
                    continue
                link = _split_url(href)
                if link["path"] and link["trailing_slash"] != want:
                    _add(findings, rid, "C6", "trailing_slash_inconsistency",
                         f"links[{i}] '{link['path']}' contradicts the declared "
                         f"slash_policy '{policy}' ({policy_source})")

        # -- C8 the redirect types ------------------------------------------
        for i, hop in enumerate(chain or []):
            if not isinstance(hop, dict):
                continue
            st = hop.get("status")
            if not _is_num(st):
                continue
            st = int(st)
            if st in REDIRECT_STATUSES and st not in PERMANENT_STATUSES:
                _add(findings, rid, "C8", "redirect_not_permanent",
                     f"chain[{i}] is {st} (temporary): MDN splits permanent "
                     "(301, 308) from temporary (302, 303, 307), and Google "
                     "reads a redirect type as a signal that the target should "
                     "be canonical — a temporary one sends no such signal")

        # -- A4 / A5 / A6 the canonical itself ------------------------------
        if canon["query"] or canon["fragment"]:
            _add(advisories, rid, "A5", "canonical_with_query_or_fragment",
                 f"the canonical carries "
                 f"{'a query' if canon['query'] else ''}"
                 f"{' and ' if canon['query'] and canon['fragment'] else ''}"
                 f"{'a fragment' if canon['fragment'] else ''}: it is not one "
                 "address")
        if canon["default_port"]:
            _add(advisories, rid, "A4", "default_port_in_url",
                 f"the canonical carries an explicit default port "
                 f":{_default_port(canon['scheme'])}")
        if _has_upper(canon["raw"]):
            _add(advisories, rid, "A3", "uppercase_in_url",
                 f"the canonical '{canon['raw']}' carries uppercase")
        if canon["host"]:
            canonical_hosts.setdefault(canon["host"], []).append(rid)
        if canon["raw"]:
            canonical_owners.setdefault(canon["raw"], []).append(rid)

        rows.append({"line": lineno, "id": rid, "url": url["raw"],
                     "canonical": canon["raw"], "hops": hops, "cap": cap,
                     "cap_source": cap_source, "terminal": term,
                     "final": _address(final), "host_ok": host_ok,
                     "canonical_ok": host_ok
                     and final["scheme"] == canon["scheme"]
                     and final["path"] == canon["path"]
                     and final["trailing_slash"] == canon["trailing_slash"],
                     "links": len(links or []), "mixed_scheme": mixed,
                     "slash_pairs": slash_pairs, "slash_policy": policy,
                     "slash_policy_source": policy_source, "verdict": "ok"})

    # -- C9 the log-level law ------------------------------------------------
    if len(canonical_hosts) > 1:
        hosts = ", ".join(sorted(canonical_hosts))
        _add(findings, "log", "C9", "canonical_host_not_unique",
             f"{len(canonical_hosts)} distinct canonical hosts are declared "
             f"across the log ({hosts}): the site is served at two addresses "
             "and every page is crawled twice, which a canonical tag cannot "
             "fix because it is only read after the fetch")

    for canon_url in sorted(canonical_owners):
        owners = canonical_owners[canon_url]
        if len(owners) > 1:
            _add(advisories, canon_url, "A6", "canonical_url_shared",
                 "declared as the canonical by " + str(len(owners))
                 + " routes: " + ", ".join(owners))

    for row in rows:
        if row["verdict"] == "ok":
            row["verdict"] = ("**finding**"
                              if any(f["subject"] == row["id"] for f in findings)
                              else "ok")

    lines_unreadable = sum(1 for r in rows if r["verdict"] == "E0")
    return {"schema": SCHEMA,
            "lines_seen": len(records),
            "lines_unreadable": lines_unreadable,
            "routes": rows,
            "findings": findings,
            "advisories": advisories,
            "finding_kinds": dict(sorted(_tally(k["kind"] for k in findings).items())),
            "advisory_kinds": dict(sorted(_tally(k["kind"] for k in advisories).items())),
            "canonical_hosts": {h: sorted(v) for h, v in
                                sorted(canonical_hosts.items())},
            "defaults": {"max_hops": DEFAULT_MAX_HOPS,
                         "slash_policy": DEFAULT_SLASH_POLICY,
                         "crawler_tolerance_hops": CRAWLER_TOLERANCE_HOPS,
                         "log_overrides": md},
            "error": None}


# ---------------------------------------------------------------------------
# Reading the log
# ---------------------------------------------------------------------------
_sentinel = object()


def read_trace(path: Path) -> Tuple[Optional[List[Tuple[int, Any]]], Optional[str]]:
    """Parse a trace log. ``(records, error)`` — exactly one of the two is None.

    ``records`` is ``[(line_number, payload), ...]``. A payload that is not a
    dict is a bad-JSON marker: the E0 carries the reason and the line number.
    R0 is reserved for a file that is not a trace log at all.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"trace log unreadable: {exc}"
    stripped = text.strip()
    if not stripped:
        return None, "trace log is empty"
    try:
        whole: Any = json.loads(stripped)
    except json.JSONDecodeError:
        whole = _sentinel
    if whole is not _sentinel:
        # Shape 2: a pretty-printed JSON array of records.
        if isinstance(whole, list):
            return [(i, v) for i, v in enumerate(whole, start=1)], None
        # Shape 3: a manifest carrying a list of records.
        if isinstance(whole, dict):
            for key in MANIFEST_LIST_KEYS:
                v = whole.get(key)
                if isinstance(v, list):
                    return [(i, x) for i, x in enumerate(v, start=1)], None
            # Shape 1 degenerate: a single object that IS a trace record.
            if "chain" in whole:
                return [(1, whole)], None
        return None, ("trace log parses as a single JSON value that is not a "
                      "list, a manifest with a `lines`/`records` list, or a "
                      "record with a `chain`")
    out: List[Tuple[int, Any]] = []
    for i, raw_line in enumerate(text.splitlines(), start=1):
        if not raw_line.strip():
            continue
        try:
            out.append((i, json.loads(raw_line)))
        except json.JSONDecodeError as exc:
            out.append((i, {"__e0__": f"line {i} is not valid JSON: {exc}"}))
    if not out:
        return None, "trace log has no records"
    return out, None


def audit_file(path: Path) -> Dict[str, Any]:
    """Read + audit. Lifts a log-level ``defaults`` block out of the records.

    A line carrying ``defaults`` and NO ``chain`` is a MANIFEST LINE, not a
    route: it exists to declare the cap and the slash policy, and auditing it
    as a route would E0 it for missing keys it was never meant to have. A route
    that ALSO carries ``defaults`` declares its own cap, and a second
    ``defaults`` block is reported rather than merged silently — two blocks
    that disagree are a defect, not something to average.
    """
    raw, err = read_trace(path)
    if err is not None:
        return _empty_report(err)
    manifest_defaults: Dict[str, Any] = {}
    decoded: List[Tuple[int, Any]] = []
    for lineno, payload in raw:
        if not isinstance(payload, dict):
            decoded.append((lineno, {"__e0__": "record is not a JSON object"}))
            continue
        d = payload.get("defaults")
        if not isinstance(d, dict):
            decoded.append((lineno, payload))
            continue
        if "chain" not in payload:
            if not manifest_defaults:
                manifest_defaults = d
            continue
        rest = {k: v for k, v in payload.items() if k != "defaults"}
        decoded.append((lineno, rest))
        if manifest_defaults:
            decoded.append((lineno,
                            {"__e0__": "a second `defaults` block: the log "
                                       "declares two and neither wins"}))
        else:
            manifest_defaults = d
    report = audit_trace(decoded, manifest_defaults)
    # `lines_seen` counts the FILE's lines, not the decoded entries: a route
    # that also carries `defaults` yields two entries (the route plus the E0
    # for the second block), and a manifest line yields none. Counting decoded
    # entries would report a number the log does not have.
    report["lines_seen"] = len(raw)
    report["manifest_lines"] = sum(
        1 for _, p in raw
        if isinstance(p, dict) and isinstance(p.get("defaults"), dict)
        and "chain" not in p)
    return report


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------
ROUTE_HDR = ["line", "route", "url", "canonical", "hops", "cap", "terminal",
             "final == canonical", "links", "mixed-scheme", "slash clashes",
             "slash policy", "verdict"]


def _render_md(report: Dict[str, Any], trace_path: str) -> str:
    r = report
    lines = [
        "# Canonical-host & redirect-chain lint (W194)",
        "",
        f"- schema: `{r['schema']}`",
        f"- trace log: `{trace_path}`",
        f"- lines read: {r['lines_seen']}"
        + (f" ({r['manifest_lines']} of them manifest lines carrying "
           "`defaults`, never audited as routes)"
           if r.get("manifest_lines") else "")
        + (f", {r['lines_unreadable']} unreadable" if r["lines_unreadable"] else ""),
        f"- **findings: {len(r['findings'])}**"
        + (f" ({', '.join(f'{k} x{v}' for k, v in r['finding_kinds'].items())})"
           if r["finding_kinds"] else ""),
        f"- advisories (rc-neutral): {len(r['advisories'])}"
        + (f" ({', '.join(f'{k} x{v}' for k, v in r['advisory_kinds'].items())})"
           if r["advisory_kinds"] else ""),
        "",
        "One page, one address. Every other way of reaching it — www or not, "
        "http or https, with or without a trailing slash — should redirect "
        "there in ONE hop, and the canonical should name exactly that address. "
        "A canonical tag alone cannot fix a two-host site: it is read only "
        "after the fetch, so both hosts answer 200 and every page is crawled "
        "twice.",
        "",
        "## Caps in force",
        "",
        f"- redirect-hop cap (built-in): **{_num(r['defaults']['max_hops'])}** "
        "(the recommendation); Googlebot's tolerance is "
        f"{_num(r['defaults']['crawler_tolerance_hops'])} hops, reported so "
        "the cap is not mistaken for a crawler limit",
        f"- slash policy (built-in): **{r['defaults']['slash_policy']}**",
    ]
    if r["defaults"]["log_overrides"]:
        lines.append(f"- log `defaults` override: "
                     f"`{json.dumps(r['defaults']['log_overrides'], sort_keys=True)}`")
    lines += ["", "## Canonical hosts", ""]
    if r["canonical_hosts"]:
        lines += ["| host | routes |", "|---|---|"]
        for host, routes in sorted(r["canonical_hosts"].items()):
            lines.append(f"| `{_cell(host)}` | {len(routes)} |")
    else:
        lines.append("_No canonical host could be read._")
    lines += ["", "## Routes", ""]
    lines += ["| " + " | ".join(ROUTE_HDR) + " |",
              "|" + "|".join(["---"] * len(ROUTE_HDR)) + "|"]
    for row in r["routes"]:
        lines.append("| " + " | ".join([
            _num(row["line"]),
            f"`{_cell(row['id'])}`",
            _cell(row["url"]),
            _cell(row["canonical"]),
            "—" if row["hops"] is None else _num(row["hops"]),
            "—" if row["cap"] is None else _num(row["cap"]),
            "—" if row["terminal"] is None else _num(row["terminal"]),
            "—" if row["canonical_ok"] is None
            else ("yes" if row["canonical_ok"] else "**no**"),
            _num(row["links"]), _num(row["mixed_scheme"]),
            _num(row["slash_pairs"]),
            _cell(row["slash_policy"]),
            _cell(row["verdict"]),
        ]) + " |")
    lines += ["",
              "`hops` counts the 3xx responses actually walked; `cap` is the "
              "resolved maximum and `—` marks a route E0 could not read. "
              "`final == canonical` is true only when scheme, host, path and "
              "trailing slash all agree.",
              "",
              "## Findings",
              "",
              ]
    if r["findings"]:
        lines += ["| route | law | kind | detail |", "|---|---|---|---|"]
        for f in r["findings"]:
            lines.append(f"| `{_cell(f['subject'])}` | {f['law']} | "
                         f"`{f['kind']}` | {_cell(f['detail'])} |")
    else:
        lines.append("_No findings._")
    if r["advisories"]:
        lines += ["", "## Advisories (rc-neutral)", ""]
        for a in r["advisories"]:
            lines.append(f"- `{_cell(a['subject'])}` [{a['law']}] {a['kind']}: "
                         f"{_cell(a['detail'])}")
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--trace", required=True,
                    help="path to the JSONL route trace log")
    ap.add_argument("--json", action="store_true",
                    help="print the machine report on stdout")
    ap.add_argument("--md", action="store_true",
                    help="emit reports/canonical-host-lint-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary")
    args = ap.parse_args(argv)

    tpath = Path(args.trace)
    if not tpath.is_file():
        print(f"canonical-host-lint: trace log not found: {tpath}",
              file=sys.stderr)
        return 1

    report = audit_file(tpath)
    if report["error"]:
        print(f"canonical-host-lint: {report['error']}", file=sys.stderr)
        return 1

    if args.md:
        out = REPO / "reports"
        out.mkdir(parents=True, exist_ok=True)
        (out / "canonical-host-lint-audit.md").write_text(
            _render_md(report, str(tpath)), encoding="utf-8")
        (out / "canonical-host-lint-audit.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(f"lines={report['lines_seen']} "
              f"findings={len(report['findings'])} "
              f"advisories={len(report['advisories'])}")
        for row in report["routes"]:
            if row["verdict"] == "E0":
                print(f"  {row['id']}: E0 (unreadable)")
                continue
            print(f"  {row['id']}: hops={row['hops']} cap={row['cap']} "
                  f"terminal={row['terminal']} "
                  f"{'HOST OK' if row['host_ok'] else 'HOST MISMATCH'} "
                  f"{'canonical' if row['canonical_ok'] else 'NOT canonical'}")
        for f in report["findings"][:40]:
            print(f"  [{f['law']}] {f['subject']} {f['kind']}: {f['detail']}")
        if len(report["findings"]) > 40:
            print(f"  ... {len(report['findings']) - 40} more")

    return 2 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
