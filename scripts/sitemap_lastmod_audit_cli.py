#!/usr/bin/env python3
"""sitemap_lastmod_audit_cli.py — offline sitemap.xml URL-uniqueness, HTTPS
scheme and ISO/W3C-Datetime lastmod validator, with STRUCTURAL line numbers.

Read-only, stdlib-only, offline, no clock, no RNG, byte-deterministic.
Schema: ``l3-portfolio/sitemap-lastmod-audit/v1``.

Usage
-----
    python3 scripts/sitemap_lastmod_audit_cli.py --sitemap site/sitemap.xml
    python3 scripts/sitemap_lastmod_audit_cli.py --sitemap S.xml --as-of 2026-12-29 \
        --json-out reports/x.json --md-out reports/x.md

Exit codes: 0 no findings · 1 findings (2 with --strict-advisories) ·
2 usage / input-law error (unreadable, not well-formed, wrong root or
namespace, zero entries) · 3 protected-path refusal.

Why this tool exists and not another regex on a sibling (measured 2026-12-29)
---------------------------------------------------------------------------
``tools/check_sitemap.py`` (W357, schema ``l3-portfolio/sitemap-audit/v1``) is
the incumbent and it is a TEXT SCRAPER: ``_URL_RE = <url\\b[^>]*>(.*?)</url>``
plus ``_LOC_RE``/``_LASTMOD_RE`` over a comment-stripped buffer. Four
blindnesses were measured locally, not asserted (all four are pinned by
``tests/test_wave507_sitemap_lastmod_audit_cli.py``):

  1. **A namespaced-with-prefix sitemap reads CLEAN.** ``<sm:url><sm:loc>``
     matches no regex, so a 100-entry sitemap reports ``entries_seen: 0`` and
     ``rc 0``. Same for a document whose elements carry attributes in a way the
     ``[^>]*`` cannot cross — a self-closing ``<url/>`` is not matched either,
     so the empty entry silently vanishes instead of reporting an empty loc.
  2. **Entities and CDATA are never decoded.** ``/a?x=1&amp;y=2`` and
     ``/a?x=1&y=2`` are the SAME url; the regex compares raw bytes and reports
     them as two distinct entries, while ``<![CDATA[…]]>`` keeps its brackets
     out of the match entirely.
  3. **Case-folding the whole URL manufactures duplicates.** ``key =
     loc.lower()`` makes ``/CaseStudy.html`` and ``/casestudy.html`` one key.
     Per RFC 3986 §6.2.2 the scheme and host are case-insensitive but the
     PATH is case-sensitive, so a blanket ``.lower()`` is wrong in the
     collision direction and right in the identity direction at once: it
     reports a duplicate where the URI says "two documents" and cannot say
     "these two are the same document on THIS host" (GitHub Pages, the actual
     origin here, is case-insensitive on the wire).
  4. **No calendar validation, and no zone law.** ``_DATE_RE`` is
     ``^\\d{4}-\\d{2}-\\d{2}$``, so ``2026-13-01`` and ``2026-02-30`` pass.
     ``_DATETIME_RE`` accepts ``2026-12-25T23:10`` with no offset, although
     W3C Datetime (NOTE-datetime, cited by sitemaps.org §lastmod) requires a
     zone designator whenever a time is present — and Google drops a lastmod
     it cannot parse, which is the exact failure the video-overhaul sitemap
     regeneration cannot afford: an ignored lastmod means re-crawl heuristics
     on the six new 30s case-study explainer pages.

Also missing repo-wide: element ORDER and MULTIPLICITY. ``sitemap.xsd``
(http://www.sitemaps.org/schemas/sitemap/0.9/sitemap.xsd) declares ``<url>`` as
an ``xs:sequence`` of loc, lastmod, priority, changefreq with
``maxOccurs=1`` each, so ``<lastmod>`` before ``<loc>`` or two ``<lastmod>``
are schema violations that no incumbent reads (regex order-insensitive; the
XSD is never applied). Line numbers in W357 come from ``text[:pos].count
('\\n')`` on a comment-blanked buffer, which cannot survive the prefix/CDATA
cases above at all — here they come from an ``expat`` start-element pass, so an
offending value is addressable in an editor.

Grounding (live URLs, fetched via ops/research/search_hub.py 2026-12-29)
----------------------------------------------------------------------
  * https://www.sitemaps.org/protocol.html — lastmod "should be in W3C
    Datetime format"; ``<loc>`` MUST be escaped XML entities; all URLs in a
    sitemap must live under the sitemap's own host; one entry per page.
  * https://www.sitemaps.org/faq.html — "Use W3C Datetime encoding … this
    encoding allows you to omit the time component"; a time component means
    the offset is mandatory.
  * https://www.w3.org/TR/NOTE-datetime — level 4/5: a time MUST be followed
    by a zone offset ``Z`` or ``+hh:mm`` (colon-form, not ``+hhmm``).
  * https://www.sitemaps.org/schemas/sitemap/0.9/siteindex.xsd — sequence and
    maxOccurs constraints for urlset/entry children.
  * https://datatracker.ietf.org/doc/html/rfc3986#section-6.2.2 — syntax-based
    normalization: lowercase scheme+host, remove default port, empty path ->
    "/"; path case is preserved (case comparison is only for host).
  * https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap
    — Google ignores lastmod once dates prove inaccurate; do not re-date
    unchanged pages.
GATE (any present -> rc 1; --strict-advisories also escalates advisories)
  S1 ``duplicate_url``            two entries whose IDENTITY key (scheme+host
                                  lowercased, default port dropped, fragment
                                  removed, path case preserved) repeats. First
                                  occurrence wins; each repeat is one row.
  S2 ``case_colliding_duplicate`` two entries identical except for path/query
                                  CASE. On a case-INSENSITIVE origin (default:
                                  ``--host-case insensitive``; GitHub Pages)
                                  they are the same document announced twice;
                                  under ``--host-case sensitive`` they demote
                                  to advisory A7.
  S3 ``non_https_scheme``         ``<loc>`` whose scheme is not ``https``
                                  (compared case-insensitively, so the legal
                                  ``HTTPS://`` passes — W357 fails it);
                                  includes protocol-relative, single-slash
                                  ``https:/x``, empty and missing ``<loc>``.
  S4 ``host_mismatch_or_inabsolute`` authority missing, or host != the
                                  resolved origin (majority host, or
                                  ``--origin``); an IPv4/IPv6-literal host is
                                  reported REDACTED (``[ipv4-literal]``) so no
                                  raw LAN address can reach a report.
  S5 ``malformed_uri``            invalid percent-escape (``%zz``, truncated
                                  ``%2``), a space or control char, an
                                  unescaped ``<>"{}|\\^` `` char, or raw
                                  non-ASCII (an IRI, not a URI).
  S6 ``lastmod_invalid_iso``      ``<lastmod>`` is not a real W3C/ISO-8601
                                  date or date-time: strict calendar
                                  validation rejects ``2026-13-01``,
                                  ``2026-02-30``, ``20261225``, ``12/25/2026``,
                                  ``2026-12-25T``, trailing garbage.
  S7 ``lastmod_time_without_zone`` time component present, no ``Z``/``+hh:mm``
                                  offset, an offset in the colon-less
                                  ``+hhmm``/``+hh`` form, or the
                                  SPACE-separated ``2026-12-25 23:10`` that
                                  ``datetime.fromisoformat`` accepts and
                                  W3C Datetime does not.
  S8 ``lastmod_future``           value (UTC-normalized) after ``--as-of``.
                                  Skipped entirely without ``--as-of`` so the
                                  tool stays clock-free; census says
                                  ``future_check: "off"``.
  S9 ``schema_child_violation``   a child of ``<url>`` IN THE SITEMAP 0.9
                                  NAMESPACE that is unknown, or one repeated
                                  (sitemap.xsd ``maxOccurs=1``). Foreign-
                                  namespace extension children (video:,
                                  image:, news:) are census-only — this site
                                  ships 25 ``<video:video>`` blocks and they
                                  are valid, so flagging them would be noise.

ADVISORY (rc-neutral unless --strict-advisories)
  A1 ``entry_without_lastmod``    a ``<url>`` with no ``<lastmod>``.
  A2 ``near_duplicate_slash_pair`` ``/a`` and ``/a/`` both announced: distinct
                                  documents to Google, one document after
                                  redirect on most static hosts (route-level
                                  404s belong to sitemap_route_diff_cli, not
                                  here).
  A3 ``default_document_alias``   ``/index.html`` (or ``/index.htm``) and ``/``
                                  announced: the same document on every host.
  A4 ``precision_mixed``          the corpus mixes date-only and date-time
                                  lastmods (one aggregate row).
  A5 ``builder_default_date``     lastmod is 1970-01-01 or any date before
                                  1995 — a builder default, not a claim.
  A6 ``loc_has_fragment``         ``#fragment`` in a loc: crawlers drop it, so
                                  the entry cannot be distinguished from the
                                  bare path.
  A7 ``case_colliding_pair``      S2 demoted under ``--host-case sensitive``.
  A8 ``value_whitespace``         the raw ``<loc>``/``<lastmod>`` text needed
                                  stripping (a tolerant-parser dependency).
  A9 ``child_order_deviation``    ``<url>`` children outside the XSD sequence
                                  (loc, lastmod, priority, changefreq). ADVISORY
                                  because Google and Bing parse leniently while
                                  the published XSD is strict — a real schema
                                  deviation worth fixing, not a crawl blocker.

Input laws (rc 2, fail-closed)
-----------------------------
  missing/unreadable file · not well-formed XML (line:column from the parser,
  never guessed) · root element not ``urlset`` (``sitemapindex`` is named in
  the message instead of being silently walked) · namespace present but not
  ``http://www.sitemaps.org/schemas/sitemap/0.9`` · zero ``<url>`` entries
  (the signature of pointing at the wrong file, or of W357's prefix blindness).

Determinism: no clock, no RNG, no iteration order dependency — rows sort by
``(law, line, detail)``; the origin is the mode host with a lexicographic tie
break; two runs are byte-identical.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import xml.etree.ElementTree as ET
import xml.parsers.expat as expat
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/sitemap-lastmod-audit/v1"
SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
CHILD_ORDER = ("loc", "lastmod", "priority", "changefreq")
DEFAULT_PORTS = {"http": "80", "https": "443"}
PROTECTED_MARKERS = ("ZWork", "Probate", "koopa:/mnt/backup")

_DATE_ONLY_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_DATE_TIME_RE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})"
    r"T(\d{2}):(\d{2})(?::(\d{2})(?:\.(\d+))?)?"
    r"(Z|z|[+-]\d{2}:\d{2})$"
)
# same shape with the zone OMITTED: parseable as a local time, so S7 can name
# that specific mistake instead of burying it in "not a W3C Datetime value".
# +hhmm / +hh offsets are NOT valid W3C Datetime and stay S6 invalid.
_DATE_TIME_NOZONE_RE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})"
    r"T(\d{2}):(\d{2})(?::(\d{2})(?:\.(\d+))?)?$"
)
_PCT_RE = re.compile(r"%[0-9A-Fa-f]{2}")
_ASCII_FORBIDDEN = set(' <>"{}|\\^`')
_INDEX_ALIASES = ("/index.html", "/index.htm")


class InputLaw(Exception):
    """Fatal: the document cannot be audited as a sitemap."""


# --------------------------------------------------------------------------
# values
# --------------------------------------------------------------------------

def local_name(tag: str) -> str:
    """``{ns}url`` / ``sm:url`` -> ``url``."""
    if tag.startswith("{"):
        return tag.rsplit("}", 1)[-1]
    return tag.rsplit(":", 1)[-1]


def element_lines(text: str, wanted: Sequence[str]) -> Dict[str, List[int]]:
    """Document-order start line for every element in ``wanted``.

    ``xml.etree`` exposes no ``sourceline`` (that is an lxml extension), and
    counting newlines in a comment-blanked buffer drifts the moment a value is
    CDATA or prefixed. expat is the tokenizer ElementTree itself sits on, so
    its start-element events and the tree's document-order children agree.
    """
    acc: Dict[str, List[int]] = {w: [] for w in wanted}
    parser = expat.ParserCreate()
    names = set(wanted)

    def start(raw_name: str, _attrs: Dict[str, str]) -> None:
        ln = local_name(raw_name)
        if ln in names:
            acc[ln].append(parser.CurrentLineNumber)

    parser.StartElementHandler = start
    try:
        parser.Parse(text.encode("utf-8", "surrogateescape"), True)
    except expat.ExpatError:
        return {}
    return acc


def child_text(el: ET.Element) -> str:
    """Raw-ish value: character data only, no recursive tail stealing."""
    return "".join(part for part in (el.text,) if part is not None)


# --------------------------------------------------------------------------
# URL identity
# --------------------------------------------------------------------------

def is_ip_literal(host: str) -> bool:
    if host.startswith("["):
        return True
    if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", host):
        return True
    return host.count(":") >= 2 and ":" in host  # bare IPv6 form


def redact_host(host: str) -> str:
    """Never emit a raw IP literal into a report (fleet rule)."""
    if is_ip_literal(host):
        return "[ipv6-literal]" if (":" in host or host.startswith("[")) else "[ipv4-literal]"
    return host


def split_url(value: str) -> Optional[Dict[str, str]]:
    """Parse a loc into parts. None when the authority is absent/unparseable."""
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    return {
        "scheme": parts.scheme,
        "host": parts.hostname or "",
        "port": str(parts.port) if parts.port is not None else "",
        "path": parts.path,
        "query": parts.query,
        "fragment": parts.fragment,
        "netloc": parts.netloc,
    }


def identity_key(parts: Dict[str, str]) -> str:
    """RFC 3986 §6.2.2 syntax-normalized identity; path case PRESERVED;
    fragment removed (crawlers ignore it)."""
    scheme = parts["scheme"].lower()
    host = parts["host"].lower()
    port = parts["port"]
    if port and port == DEFAULT_PORTS.get(scheme):
        port = ""
    path = parts["path"] or "/"
    if path.startswith("//"):
        path = re.sub(r"^/+", "/", path)
    key = "%s://%s" % (scheme, host)
    if port:
        key += ":" + port
    key += path
    if parts["query"]:
        key += "?" + parts["query"]
    return key


def case_key(key: str) -> str:
    """Identity key folded on path/query case too — the collision probe."""
    head, sep, rest = key.partition("://")
    if not sep:
        return key.lower()
    auth, slash, pathq = rest.partition("/")
    if not slash:
        return (head + "://" + auth.lower() + "/").lower()
    return "%s://%s/%s" % (head.lower(), auth.lower(), pathq.lower())


def slash_sibling(key: str) -> str:
    """The trailing-slash counterpart of an origin-form path key."""
    head, sep, rest = key.partition("://")
    auth, slash, path = rest.partition("/")
    if not slash:
        return key
    return ("%s://%s/%s" % (head, auth, path.rstrip("/"))) if path.endswith("/") \
        else ("%s://%s/%s/" % (head, auth, path))


def check_uri_chars(value: str) -> str:
    """Why this value is not a usable URI, or '' when it is."""
    for i, ch in enumerate(value):
        o = ord(ch)
        if ch.isspace():
            return "unencoded space at offset %d (must be %%20)" % i
        if o < 0x20 or o == 0x7F:
            return "control character U+%04X at offset %d" % (o, i)
        if ch in _ASCII_FORBIDDEN:
            return "unescaped %r at offset %d (RFC 3986 §2.2/2.4)" % (ch, i)
        if o > 0x7E:
            return "raw non-ASCII U+%04X at offset %d (an IRI; percent-encode it)" % (o, i)
    pos = 0
    while True:
        at = value.find("%", pos)
        if at < 0:
            break
        if not _PCT_RE.match(value, at):
            bad = value[at:at + 3]
            if re.match(r"^%$", bad):
                return "truncated percent-escape %r at offset %d" % (bad, at)
            return "invalid percent-escape %r at offset %d" % (bad, at)
        pos = at + 3
    return ""


# --------------------------------------------------------------------------
# lastmod
# --------------------------------------------------------------------------

def parse_lastmod(value: str) -> Tuple[Optional[dt.datetime], str, str]:
    """Return (instant_or_None, kind, reason).

    kind is one of ``date``, ``datetime``, ``invalid``. Only the W3C Datetime
    forms sitemaps.org names are accepted: full date, or date-time with a
    colon-form (or ``Z``) offset. ``+hhmm``, a bare ``+hh``, a space separator
    and a non-existent calendar day are all rejected with a specific reason.
    """
    m = _DATE_ONLY_RE.match(value)
    if m:
        try:
            d = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError as exc:
            return None, "invalid", "not a real calendar date: %s" % exc
        return dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc), "date", ""
    nozone = _DATE_TIME_NOZONE_RE.match(value)
    if nozone:
        # structurally a W3C datetime minus the zone (siteindex.xsd allows the
        # zone group to be optional, the FAQ says a time requires one): parse it
        # so the specific law S7 fires instead of a generic invalid
        ny, nmo, nda, nh, nmi = (int(nozone.group(i)) for i in (1, 2, 3, 4, 5))
        ns = int(nozone.group(6)) if nozone.group(6) else 0
        if nh > 23 or nmi > 59 or ns > 59:
            return None, "invalid", "time component out of range: %r" % value
        try:
            dt.date(ny, nmo, nda)
        except ValueError as exc:
            return None, "invalid", "not a real calendar date: %s" % exc
        return (dt.datetime(ny, nmo, nda, nh, nmi, ns,
                            tzinfo=dt.timezone.utc), "nozone", "")
    m = _DATE_TIME_RE.match(value)
    if not m:
        y, mo, da = value[:4], value[5:7], value[8:10]
        if (len(value) >= 10 and value[4] == "-" and value[7] == "-"
                and re.fullmatch(r"\d{4}", y) and re.fullmatch(r"\d{2}", mo)
                and re.fullmatch(r"\d{2}", da)):
            # date prefix looks fine; the time part is what broke
            rest = value[10:]
            if re.match(r"^\s\d", rest):
                return None, "invalid", ("space-separated date-time %r is not W3C "
                                         "Datetime (use T)" % value)
            if "T" in rest or "t" in rest:
                if rest[:1].lower() != "t":
                    return None, "invalid", "unexpected character before the time component"
                body = rest[1:]
                if not re.match(r"^\d{2}:\d{2}", body):
                    return None, "invalid", "time component must be hh:mm (got %r)" % body
                tail = re.sub(r"^\d{2}:\d{2}(:\d{2}(\.\d+)?)?", "", body)
                if not tail:
                    return None, "invalid", ("time component with no zone offset "
                                             "(W3C Datetime requires Z or +hh:mm)")
                if re.fullmatch(r"[+-]\d{4}", tail):
                    return None, "invalid", ("zone offset %r must use the colon form "
                                             "+hh:mm" % tail)
                if re.fullmatch(r"[+-]\d{2}", tail):
                    return None, "invalid", ("zone offset %r must be +hh:mm, not hours only" % tail)
                return None, "invalid", "malformed time/zone component %r" % rest
            return None, "invalid", "not a W3C Datetime value: %r" % value
        if re.fullmatch(r"\d{8}.*", value):
            return None, "invalid", ("basic-format %r needs the hyphenated extended "
                                     "form (YYYY-MM-DD)" % value)
        if re.fullmatch(r"\d{2,4}/\d{1,2}/\d{1,2}.*", value):
            return None, "invalid", "US/EU slash date is not ISO-8601: %r" % value
        return None, "invalid", "not a W3C Datetime value: %r" % value
    y, mo, da, hh, mi = (int(m.group(i)) for i in (1, 2, 3, 4, 5))
    ss = int(m.group(6)) if m.group(6) else 0
    frac = m.group(7)
    zone = m.group(8)
    if hh > 23:
        return None, "invalid", "hour %d out of range" % hh
    if mi > 59:
        return None, "invalid", "minute %d out of range" % mi
    if ss > 60:
        return None, "invalid", "second %d out of range" % ss
    if ss == 60:
        return None, "invalid", "leap seconds are not expressible in W3C Datetime"
    try:
        d = dt.date(y, mo, da)
    except ValueError as exc:
        return None, "invalid", "not a real calendar date: %s" % exc
    if zone in ("Z", "z"):
        off = dt.timedelta(0)
    else:
        sign = 1 if zone[0] == "+" else -1
        off = sign * dt.timedelta(hours=int(zone[1:3]), minutes=int(zone[4:6]))
        delta = off
        if abs(delta) > dt.timedelta(hours=23, minutes=59):
            return None, "invalid", "zone offset %r out of range" % zone
    micro = int(round(float("0." + frac) * 1_000_000)) if frac else 0
    try:
        instant = dt.datetime(y, mo, da, hh, mi, ss, micro, tzinfo=dt.timezone(off))
    except ValueError as exc:
        return None, "invalid", str(exc)
    return instant, "datetime", ""


def as_of_instant(value: str) -> dt.datetime:
    m = _DATE_ONLY_RE.match(value)
    if m:
        try:
            d = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError as exc:
            raise InputLaw("--as-of is not a real date: %s" % exc)
        return dt.datetime(d.year, d.month, d.day, 23, 59, 59, tzinfo=dt.timezone.utc)
    instant, kind, reason = parse_lastmod(value)
    if kind == "invalid" or instant is None:
        raise InputLaw("--as-of is not a W3C Datetime value (%s)" % (reason or value))
    return instant


# --------------------------------------------------------------------------
# audit
# --------------------------------------------------------------------------

def audit(text: str, *, source: str, as_of: Optional[dt.datetime],
          host_case: str, origin: Optional[str]) -> dict:
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        pos = getattr(exc, "position", None)
        where = "line %d column %d" % (pos[0], pos[1] + 1) if pos else "position unknown"
        raise InputLaw("%s: XML is not well-formed (%s): %s" % (source, where, exc))

    if local_name(root.tag) == "sitemapindex":
        raise InputLaw("%s: root is <sitemapindex>, not <urlset> — this file "
                       "lists child sitemaps; audit each of those instead" % source)
    if local_name(root.tag) != "urlset":
        raise InputLaw("%s: root element is <%s>, expected <urlset>"
                       % (source, local_name(root.tag)))
    if root.tag.startswith("{"):
        ns = root.tag[1:].split("}", 1)[0]
        if ns != SITEMAP_NS:
            raise InputLaw("%s: namespace %r is not the sitemap 0.9 namespace %r"
                           % (source, ns, SITEMAP_NS))

    entries = [c for c in root if local_name(c.tag) == "url"]
    if not entries:
        raise InputLaw("%s: <urlset> declares zero <url> entries — a sitemap "
                       "that announces nothing is the wrong file, not a pass"
                       % source)

    lines = element_lines(text, ("url", "loc", "lastmod"))
    url_lines = lines.get("url") or []
    loc_lines = lines.get("loc") or []
    lastmod_lines = lines.get("lastmod") or []

    findings: List[dict] = []
    advisories: List[dict] = []

    def add(bucket: List[dict], law: str, line: Optional[int], detail: str) -> None:
        bucket.append({"law": law, "line": line, "detail": detail})

    # pass 1: per-entry structural + value checks
    parsed: List[Tuple[Optional[dict], str, int, Optional[int]]] = []
    raw_locs: List[Tuple[str, Optional[int]]] = []
    raw_lms: List[Tuple[str, Optional[int]]] = []
    kinds: Dict[str, int] = {"date": 0, "datetime": 0, "nozone": 0, "invalid": 0}
    loc_iter = iter(range(len(loc_lines)))
    lm_iter = iter(range(len(lastmod_lines)))
    loc_cursors: List[int] = []
    lm_cursors: List[int] = []

    extension_children: Dict[str, int] = {}

    for eidx, entry in enumerate(entries):
        eline = url_lines[eidx] if eidx < len(url_lines) else None
        children = list(entry)

        # S9 (sitemap-0.9-namespace children only) + A9 (XSD order). Google's
        # video:/image:/news: extensions are valid children with their own
        # namespace; flagging the 25 <video:video> blocks on this site would
        # be pure noise, so they are census-counted instead.
        seen_order: List[str] = []
        problems: List[str] = []
        counts: Dict[str, int] = {}
        for c in children:
            if c.tag.startswith("{"):
                ns = c.tag[1:].split("}", 1)[0]
            else:
                ns = None
            name = local_name(c.tag)
            if ns not in (SITEMAP_NS, None):
                key = "%s (foreign ns)" % name
                extension_children[key] = extension_children.get(key, 0) + 1
                continue
            seen_order.append(name)
            counts[name] = counts.get(name, 0) + 1
        for name, n in sorted(counts.items()):
            if name not in CHILD_ORDER:
                problems.append("unknown child <%s> in the sitemap namespace" % name)
            elif n > 1:
                problems.append("<%s> repeated %d times (maxOccurs=1)" % (name, n))
        if problems:
            add(findings, "schema_child_violation", eline,
                "<url> at line %s: %s" % (eline, "; ".join(problems)))
        known = [n for n in seen_order if n in CHILD_ORDER]
        if known != sorted(known, key=CHILD_ORDER.index):
            stable_first: List[str] = []
            for want in CHILD_ORDER:
                stable_first.extend([n for n in known if n == want])
            add(advisories, "child_order_deviation", eline,
                "<url> at line %s: children in order %s, XSD sequence requires %s"
                % (eline, ",".join(known), ",".join(stable_first)))

        # loc
        loc_children = [c for c in children if local_name(c.tag) == "loc"]
        raw_loc = child_text(loc_children[0]) if loc_children else None
        line_no = None
        if loc_children:
            i = next(loc_iter, None)
            if i is not None and i < len(loc_lines):
                line_no = loc_lines[i]
            loc_cursors.append(i if i is not None else -1)
        else:
            loc_cursors.append(-1)
        if raw_loc is not None:
            raw_locs.append((raw_loc, line_no))
        value = (raw_loc or "").strip()
        if raw_loc is not None and raw_loc != value:
            add(advisories, "value_whitespace", line_no,
                "<loc> value has surrounding whitespace: %r" % value)
        parts = split_url(value) if value else None
        parsed.append((parts, value, eidx, line_no))

        if parts is None:
            add(findings, "non_https_scheme", line_no,
                "empty or unparseable <loc>: %s"
                % (("<loc> absent" if raw_loc is None else repr(value))))
        else:
            scheme = parts["scheme"].lower()
            if scheme != "https":
                why = "scheme %r is not https" % (parts["scheme"] or "")
                if not parts["scheme"] and parts["netloc"] == "" and value.startswith("//"):
                    why = "protocol-relative <loc> has no scheme"
                elif not parts["scheme"] and value:
                    why = "<loc> is not an absolute URL (no scheme): %r" % value
                elif parts["scheme"] and not value.lower().startswith("https://"):
                    why = "scheme %r is not https" % parts["scheme"]
                add(findings, "non_https_scheme", line_no, why)
            if not parts["host"]:
                add(findings, "host_mismatch_or_inabsolute", line_no,
                    "<loc> has no authority/host: %s" % redact_detail(value))
            else:
                bad = check_uri_chars(value)
                if bad:
                    add(findings, "malformed_uri", line_no,
                        "%s in %s" % (bad, redact_detail(value)))
                if parts["fragment"]:
                    add(advisories, "loc_has_fragment", line_no,
                        "<loc> carries a #fragment (%s); crawlers ignore it"
                        % redact_detail("#" + parts["fragment"]))
                if is_ip_literal(parts["host"]):
                    add(findings, "host_mismatch_or_inabsolute", line_no,
                        "host is an IP literal (%s), not the sitemap origin"
                        % redact_host(parts["host"]))

        # lastmod
        lm_children = [c for c in children if local_name(c.tag) == "lastmod"]
        if not lm_children:
            add(advisories, "entry_without_lastmod", eline,
                "<url> at line %s has no <lastmod>" % eline)
            continue
        raw_lm = child_text(lm_children[0])
        j = next(lm_iter, None)
        lm_line = lastmod_lines[j] if j is not None and j < len(lastmod_lines) else None
        lm_cursors.append(j if j is not None else -1)
        raw_lms.append((raw_lm, lm_line))
        lm_value = raw_lm.strip()
        if raw_lm != lm_value:
            add(advisories, "value_whitespace", lm_line,
                "<lastmod> value has surrounding whitespace: %r" % lm_value)
        instant, kind, reason = parse_lastmod(lm_value)
        kinds[kind] += 1
        if kind == "invalid":
            add(findings, "lastmod_invalid_iso", lm_line,
                "<lastmod> %s" % reason)
            continue
        if kind == "nozone":
            add(findings, "lastmod_time_without_zone", lm_line,
                "<lastmod> %s gives a time but no zone offset "
                "(sitemaps.org requires W3C Datetime: Z or +hh:mm)" % lm_value)
        assert instant is not None
        if as_of is not None and instant > as_of:
            add(findings, "lastmod_future", lm_line,
                "<lastmod> %s is after --as-of (%s)"
                % (lm_value, as_of.date().isoformat()))
        if instant.year == 1970 or instant.year < 1995:
            add(advisories, "builder_default_date", lm_line,
                "<lastmod> %s looks like a builder default, not a modification"
                % lm_value)

    # pass 2: cross-entry uniqueness
    first_ident: Dict[str, Tuple[int, Optional[int], str]] = {}
    first_case: Dict[str, Tuple[int, Optional[int], str]] = {}
    ident_paths: Dict[str, List[Tuple[Optional[int], str]]] = {}
    for idx, (parts, value, _eidx, line_no) in enumerate(parsed):
        if parts is None or not parts["host"]:
            continue
        key = identity_key(parts)
        ident_paths.setdefault(key, []).append((line_no, value))
        if key in first_ident:
            f_line = first_ident[key][1]
            add(findings, "duplicate_url", line_no,
                "duplicate <loc> (identity %s, first seen line %s): %s"
                % (redact_detail(key), f_line, redact_detail(value)))
        else:
            first_ident[key] = (idx, line_no, value)
        ck = case_key(key)
        if ck in first_case and first_case[ck][2] != key:
            bucket = findings if host_case == "insensitive" else advisories
            law = ("case_colliding_duplicate" if host_case == "insensitive"
                   else "case_colliding_pair")
            add(bucket, law, line_no,
                "differs from the entry at line %s only by case (%s vs %s)"
                % (first_case[ck][1], redact_detail(first_case[ck][2]),
                   redact_detail(key)))
        else:
            first_case.setdefault(ck, (idx, line_no, key))

    # A2 / A3: slash pairs + default-document alias on identity keys
    keys = set(ident_paths)
    for key in sorted(keys):
        siblings = sorted(k for k in keys if k != key and slash_sibling(k) == key)
        for sib in siblings:
            if sib < key:      # emit each pair once, lexicographically
                continue
            line_no = ident_paths[key][0][0]
            add(advisories, "near_duplicate_slash_pair", line_no,
                "%s and %s are both announced (distinct to Google, one after "
                "redirect on most static hosts)"
                % (redact_detail(sib), redact_detail(key)))
    for key in sorted(keys):
        head, sep, rest = key.partition("://")
        auth, slash, path = rest.partition("/")
        if not slash:
            continue
        path = "/" + path          # partition("/") dropped the leading slash
        alias_form = "%s://%s%s" % (head, auth, path)
        bare = "%s://%s/" % (head, auth)
        if path in _INDEX_ALIASES and bare in keys:
            add(advisories, "default_document_alias", ident_paths[key][0][0],
                "%s and %s are the same document" % (redact_detail(alias_form),
                                                     redact_detail(bare)))

    # A4 aggregate precision
    if kinds["date"] and (kinds["datetime"] + kinds["nozone"]):
        add(advisories, "precision_mixed", None,
            "corpus mixes %d date-only and %d date-time <lastmod> values"
            % (kinds["date"], kinds["datetime"] + kinds["nozone"]))

    # origin / one-host law
    hosts = [p["host"].lower() for p, v, _i, _l in parsed if p and p["host"]]
    resolved_origin = origin
    if resolved_origin is None and hosts:
        best: Dict[str, int] = {}
        for h in hosts:
            best[h] = best.get(h, 0) + 1
        resolved_origin = sorted(best.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
    if resolved_origin:
        resolved_origin = resolved_origin.lower()
        for parts, value, _eidx, line_no in parsed:
            if parts is None or not parts["host"]:
                continue
            h = parts["host"].lower()
            if h != resolved_origin and not is_ip_literal(h):
                add(findings, "host_mismatch_or_inabsolute", line_no,
                    "host %s is not the sitemap origin %s (cross-host <loc> is "
                    "outside this sitemap's authority)"
                    % (redact_host(h), redact_host(resolved_origin)))

    findings = sorted(dedupe(findings), key=lambda f: (f["law"], f["line"] or 0, f["detail"]))
    advisories = sorted(dedupe(advisories), key=lambda f: (f["law"], f["line"] or 0, f["detail"]))
    by_law = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    by_adv = {}
    for f in advisories:
        by_adv[f["law"]] = by_adv.get(f["law"], 0) + 1

    return {
        "schema": SCHEMA,
        "source": source,
        "entries": len(entries),
        "origin": redact_host(resolved_origin) if resolved_origin else None,
        "host_case": host_case,
        "future_check": "on" if as_of else "off",
        "as_of": as_of.date().isoformat() if as_of else None,
        "census": {
            "entries": len(entries),
            "locs_seen": len(loc_lines) or sum(1 for p, _v, _i, _l in parsed if p),
            "lastmods_seen": len(lastmod_lines),
            "lines_from_parser": bool(loc_lines),
            "distinct_identity_keys": len(keys),
            "hosts": len(set(hosts)),
            "lastmod_kinds": dict(sorted(kinds.items())),
            "schemes": len({p["scheme"].lower() for p, _v, _i, _l in parsed if p}),
            "extension_children": dict(sorted(extension_children.items())),
        },
        "findings": findings,
        "advisories": advisories,
        "by_law": by_law,
        "by_advisory": by_adv,
    }


def redact_detail(value: str) -> str:
    """Redact any IP literal inside a printable detail string."""
    out = re.sub(r"\d{1,3}(?:\.\d{1,3}){3}", "[ipv4-literal]", value)
    return out


def dedupe(items: List[dict]) -> List[dict]:
    seen = set()
    out = []
    for it in items:
        t = (it["law"], it["line"], it["detail"])
        if t not in seen:
            seen.add(t)
            out.append(it)
    return out


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------

LAW_LABELS = {
    "duplicate_url": ("S1", "ERROR"),
    "case_colliding_duplicate": ("S2", "ERROR"),
    "non_https_scheme": ("S3", "ERROR"),
    "host_mismatch_or_inabsolute": ("S4", "ERROR"),
    "malformed_uri": ("S5", "ERROR"),
    "lastmod_invalid_iso": ("S6", "ERROR"),
    "lastmod_time_without_zone": ("S7", "ERROR"),
    "lastmod_future": ("S8", "ERROR"),
    "schema_child_violation": ("S9", "ERROR"),
    "entry_without_lastmod": ("A1", "ADVISORY"),
    "near_duplicate_slash_pair": ("A2", "ADVISORY"),
    "default_document_alias": ("A3", "ADVISORY"),
    "precision_mixed": ("A4", "ADVISORY"),
    "builder_default_date": ("A5", "ADVISORY"),
    "loc_has_fragment": ("A6", "ADVISORY"),
    "case_colliding_pair": ("A7", "ADVISORY"),
    "value_whitespace": ("A8", "ADVISORY"),
    "child_order_deviation": ("A9", "ADVISORY"),
}


def render_md(result: dict) -> str:
    c = result["census"]
    lines = [
        "# Sitemap lastmod / URL audit",
        "",
        "Schema: `%s`" % result["schema"],
        "",
        "|field|value|",
        "|---|---|",
        "|source|`%s`|" % result["source"],
        "|entries|%d|" % result["entries"],
        "|origin|%s|" % (result["origin"] or "(none)"),
        "|host case|%s|" % result["host_case"],
        "|future check|%s (as-of %s)|" % (result["future_check"], result["as_of"] or "-"),
        "|distinct identity keys|%d|" % c["distinct_identity_keys"],
        "|locs / lastmods|%d / %d|" % (c["locs_seen"], c["lastmods_seen"]),
        "|lastmod kinds|%s|" % json.dumps(c["lastmod_kinds"]),
        "|ERROR findings|%d|" % len(result["findings"]),
        "|advisories|%d|" % len(result["advisories"]),
        "",
    ]
    if result["by_law"]:
        lines += ["## Findings", "", "|law|id|count|", "|---|---|---|"]
        for law, n in sorted(result["by_law"].items(),
                             key=lambda kv: (LAW_LABELS.get(kv[0], ("zz", ""))[0], kv[0])):
            lines.append("|`%s`|%s|%d|" % (law, LAW_LABELS.get(law, ("?", "?"))[0], n))
        lines.append("")
        for f in result["findings"]:
            where = ":%s" % f["line"] if f["line"] else ""
            lines.append("- **%s** `%s`%s — %s"
                         % (LAW_LABELS.get(f["law"], ("?", "?"))[0], f["law"], where,
                            f["detail"]))
        lines.append("")
    if result["by_advisory"]:
        lines += ["## Advisories", "", "|law|id|count|", "|---|---|---|"]
        for law, n in sorted(result["by_advisory"].items(),
                             key=lambda kv: (LAW_LABELS.get(kv[0], ("zz", ""))[0], kv[0])):
            lines.append("|`%s`|%s|%d|" % (law, LAW_LABELS.get(law, ("?", "?"))[0], n))
        lines.append("")
        for f in result["advisories"][:60]:
            where = ":%s" % f["line"] if f["line"] else ""
            lines.append("- **%s** `%s`%s — %s"
                         % (LAW_LABELS.get(f["law"], ("?", "?"))[0], f["law"], where,
                            f["detail"]))
        if len(result["advisories"]) > 60:
            lines.append("- … %d more rows in the JSON" % (len(result["advisories"]) - 60))
        lines.append("")
    if not result["findings"] and not result["advisories"]:
        lines += ["**CLEAN** — no findings, no advisories.", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# cli
# --------------------------------------------------------------------------

def guarded(path: Path) -> None:
    s = str(path)
    for marker in PROTECTED_MARKERS:
        if marker in s:
            raise InputLaw("refusing to read a protected path: %s" % marker)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="sitemap_lastmod_audit_cli.py",
        description="Offline sitemap.xml URL-uniqueness / HTTPS / ISO-lastmod auditor.")
    ap.add_argument("--sitemap", required=True,
                    help="path to sitemap.xml (a urlset, not a sitemapindex)")
    ap.add_argument("--origin", default=None,
                    help="expected host; default = the majority host of the locs")
    ap.add_argument("--as-of", dest="as_of", default=None,
                    metavar="YYYY-MM-DD[THH:MM[:SS]Z]",
                    help="enable the future-lastmod law against this instant (no clock is read)")
    ap.add_argument("--host-case", dest="host_case",
                    choices=("insensitive", "sensitive"), default="insensitive",
                    help="origin path-case semantics (GitHub Pages is insensitive)")
    ap.add_argument("--json-out", default=None, help="write the JSON payload here")
    ap.add_argument("--md-out", default=None, help="write the Markdown report here")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also affect the exit code")
    ap.add_argument("--quiet", action="store_true", help="no stdout report")
    args = ap.parse_args(argv)

    path = Path(args.sitemap)
    try:
        guarded(path)
        text = path.read_text(encoding="utf-8")
    except (OSError, InputLaw) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 3 if isinstance(exc, InputLaw) and "protected path" in str(exc) else 2

    try:
        as_of = as_of_instant(args.as_of) if args.as_of else None
        result = audit(text, source=str(path), as_of=as_of,
                       host_case=args.host_case, origin=args.origin)
    except InputLaw as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2

    payload = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if args.json_out:
        out = Path(args.json_out)
        try:
            guarded(out)
        except InputLaw as exc:
            print("error: %s" % exc, file=sys.stderr)
            return 3
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(payload, encoding="utf-8")
    if not args.quiet:
        sys.stdout.write(render_md(result) + "\n")
    if args.md_out:
        out = Path(args.md_out)
        try:
            guarded(out)
        except InputLaw as exc:
            print("error: %s" % exc, file=sys.stderr)
            return 3
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_md(result) + "\n", encoding="utf-8")

    if result["findings"]:
        return 1
    if args.strict_advisories and result["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
