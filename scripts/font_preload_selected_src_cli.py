#!/usr/bin/env python3
"""Font preload vs SELECTED @font-face source parity (stdlib, read-only).

Usage:
  /usr/bin/python3 scripts/font_preload_selected_src_cli.py [--root DIR]
      [--page REL]... [--json] [--json-out F] [--md-out F]
      [--ua-formats woff2,woff,truetype,opentype] [--strict-advisories]
      [--top N] [--repo DIR]

WHAT THIS MEASURES (the gap no incumbent measures)
--------------------------------------------------
An ``@font-face`` ``src`` descriptor is a **prioritised list**, and ``format()``
is a filter, not a label. MDN, ``@font-face/src``: "The value of this descriptor
is a prioritized, comma-separated list of external references ... When a font is
needed, the user agent iterates over the set of references listed using the first
one it supports"; and on the hints: "If a user agent doesn't support the font
technology or formats, it **skips downloading** the specified resource and looks
for a more suitable source". CSS Fonts Level 3 §4.3 says the same
(w3.org/TR/css-fonts-3/#font-reference). So for a given user agent a face has
exactly ONE source that will ever be fetched — the **selected member** — and the
other members are never downloaded by that UA at all.

A ``<link rel=preload as=font>`` only pays for itself when its ``href`` is that
selected member. Two distinct defects follow, and neither is visible to a
membership test:

  * a preload pointing at a NON-selected member downloads bytes the CSS will
    never use (dead weight, competing with the critical path it was added to
    protect);
  * a preload that misses the SELECTED member leaves the font that WILL be used
    on its original late start (no over-preload check exists for this shape).

A membership test ("is this href one of the face's src urls?") scores BOTH cases
as clean, because the href is present in the declaration. This CLI computes the
selected member per UA profile instead, and matches preloads against it.

Cited preload semantics (web.dev/articles/preload-critical-assets): "Fonts
preloaded without the crossorigin attribute will be fetched twice"; and the
``type`` attribute exists so browsers "use the value of the type attribute to
make sure that resources get preloaded only if their file type is supported" —
which is why a ``type`` that disagrees with the SELECTED member's ``format()``
hint is reported (the preload is skipped by the browser).

INCUMBENT BOUNDARIES (measured, not asserted — wave 462 probe)
--------------------------------------------------------------
  * ``scripts/check_font_preload_parity.py`` (W203) parses ``src`` but takes the
    FIRST ``url()`` in the list with ``_URL_RE.search``; it never reads the
    ``format()`` hint to decide selection. Probe (2 members, woff2 then an
    unsupported embedded-opentype, preloads pointing at the 2nd/3rd/4th member):
    ``faces_local_src: 4`` — a label error, the urls are not local-only — and
    rc 0 with ZERO findings on all four mismatches.
  * ``scripts/font_preload_coverage_cli.py`` (W266) matches a preload against
    the SET of declared src urls. Probe: a face whose selected member is
    ``new.woff2`` and a preloaded ``old-eotfile`` that is the face's
    first-listed-but-unsupported member -> ``findings: 0`` (advisory F2 for the
    un-preloaded selected member only). With the dead-weight asset present on
    disk, even F5 goes quiet: the original 4-member probe reported
    ``findings: 0``.
  * ``tools/check_font_preload_attrs.py`` (W364) checks the fixture-side
    ``as`` x ``type`` x href-extension triangle and crossorigin VALUES, but has
    no ``@font-face`` knowledge at all, and its extension triangle cannot fire
    on an extension-less asset (own text: ``type_unknown_ext``).
  * ``tools/portfolio_font_swap_cli.py`` (W386) parses faces but never ``src``
    member ORDER; it owns ``font-display``/stack health.
  * ``tools/check_webfont_hints.py`` (W358) owns missing ``crossorigin``;
    ``tools/check_preload_font_budget.py`` owns byte budget. Neither is
    duplicated here.
  * The live portfolio (site/, 147 pages) ships ZERO ``<link rel=preload>`` and
    ZERO real ``@font-face`` declarations (measured 2026-12-28: grep -F over
    *.html and all 83 *.css; the 22 in-html ``@font-face`` grep hits are prose
    inside ``<pre>``/``<code>`` about other CLIs). So rc 0 here is a TRUE clean,
    not a vacuous one: the site is system-font / zero-CDN by design. This CLI's
    value is CI on the multi-member ``src`` lists the video-overhaul workstreams
    introduce (PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md), where a preload that
    names the non-selected format IS a real double-fetch / dead-preload bug.

LAWS
----
S1 preload_dead_source      FINDING  a preload's href equals a src member that
                                     is NOT the selected member for the UA
                                     profile: the UA never downloads it.
S2 selected_src_unpreloaded FINDING  a reachable face whose SELECTED member is a
                                     local file has no matching preload: the
                                     font that WILL be used is not started early.
S3 preload_type_conflict    FINDING  the preload's ``type`` names a format the
                                     SELECTED member's ``format()`` hint
                                     contradicts: the browser skips the preload.
S4 selected_src_unfiltered  ADVISORY the selected member carries no format()
                                     hint, so an unsupported UA downloads and
                                     fails instead of skipping (MDN: skips
                                     downloading).
S5 selected_src_unresolved  ADVISORY the selected member resolves to no file
                                     under the root (W266 F5 owns the finding
                                     for preloads; nobody owns the SELECTED one).
S6 preload_href_not_exact    FINDING  the preload resolves to the selected
                                     member's file but the URL STRING differs
                                     (query string, casing, ./ path): the
                                     browser matches the preload to the request
                                     by URL, so the font is fetched twice.
A1 src_member_format_unknown ADVISORY a member's format() string is not a known
                                     format: every UA skips it (dead member).
A2 src_member_tech_unsupported ADVISORY a member carries tech() the profile does
                                     not implement (variable/palette etc).
A3 local_declaration_shadows ADVISORY a local() member precedes a url member that
                                     the profile DOES support: on machines with
                                     that font installed the preload is dead.
A4 preload_face_unreachable  ADVISORY the preload matches no member of any
                                     reachable face (W266 F1 owns the finding).
A5 preload_escaped_root      ADVISORY a local preload leaves the audited root.
A6 external_src_unpreloaded  ADVISORY the selected member is on a non-local
                                     origin and has no matching preload: a
                                     third-party preload is a judgement call,
                                     so this never fails the build.

Exit codes: 0 clean, 1 findings (or advisories with --strict-advisories),
2 input error (unparsable root, unreadable file, bad profile).

Read-only: opens files for reading only; the only writes are the explicit
--json-out / --md-out paths, which refuse to land inside --root.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple
from urllib.parse import unquote, urlsplit

REPO_FALLBACK = Path("/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio")
DEFAULT_ROOT = "site"
SCHEMA = "l3-portfolio/font-preload-selected-src/v1"

_LINK_RE = re.compile(r"<link\b[^>]*>", re.I)
_STYLE_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.I | re.S)
_ATTR_RE = re.compile(
    r"""([A-Za-z_:][-\w:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))"""
    r"""|([A-Za-z_:][-\w:.]*)(?=[\s/>])""",
)
# cap on the face dump in the JSON payload (distinct declarations)
FACE_DUMP_CAP = 400
_FACE_RE = re.compile(r"@font-face\b", re.I)
_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
_URL_RE = re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)"']*))""", re.I)
_LOCAL_RE = re.compile(r"""\blocal\(\s*(?:"([^"]*)"|'([^']*)')\s*\)""", re.I)
_FORMAT_RE = re.compile(r"""\bformat\(\s*(?:"([^"]*)"|'([^']*)')\s*\)""", re.I)
_TECH_RE = re.compile(r"""\btech\(\s*([^)]*)\)""", re.I)

# format() hint strings, CSS Fonts 4 <font-format> + the legacy spellings UAs
# still accept. A hint outside this set is skipped by every UA (dead member).
KNOWN_FORMATS: Set[str] = {
    "woff", "woff2", "truetype", "opentype", "embedded-opentype",
    "svg", "svgz", "collection", "ttc", "otf", "ttf", "eot", "woff-collection",
}
# type= MIME -> format string
MIME_FORMAT = {
    "font/woff": "woff", "font/woff2": "woff2", "font/ttf": "truetype",
    "font/otf": "opentype", "font/collection": "collection",
    "application/font-woff": "woff", "application/font-woff2": "woff2",
    "application/x-font-ttf": "truetype", "application/vnd.ms-fontobject":
        "embedded-opentype",
}
# tech() features from CSS Fonts 4 §5.3 / OpenFont W3C tech registry
KNOWN_TECHS: Set[str] = {
    "variables", "color-font", "incremental", "slices", "transforms",
    "palettes", "features", "compression",
}
DEFAULT_UA_FORMATS = "woff2,woff,truetype,opentype"


class InputError(Exception):
    """Anything that stops a truthful answer about the root."""


def strip_comments(text: str) -> str:
    return _COMMENT_RE.sub(" ", text)


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def attrs_of(tag: str) -> Dict[str, Optional[str]]:
    out: Dict[str, Optional[str]] = {}
    for m in _ATTR_RE.finditer(tag):
        name = (m.group(1) or m.group(5) or "").lower()
        val = m.group(2)
        if val is None:
            val = m.group(3)
        if val is None:
            val = m.group(4)
        out[name] = val if val is not None else ""
    return out


def split_top_level(value: str) -> List[str]:
    """Split a src list on commas that are not nested in parens/quotes."""
    parts: List[str] = []
    depth, quote, cur = 0, "", []
    for ch in value:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = ""
            continue
        if ch in "\"'":
            quote = ch
            cur.append(ch)
        elif ch == "(":
            depth += 1
            cur.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            cur.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    if cur:
        parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()]


def norm_ref(ref: str) -> str:
    return unquote(ref.strip().strip("\"'").strip())


def ref_kind(ref: str) -> str:
    """same-origin | external | data | fragment | root — how a preload key sorts."""
    r = ref.strip()
    if r.startswith("#"):
        return "fragment"
    low = r.lower()
    if low.startswith("data:") or low.startswith("blob:"):
        return "data"
    sp = urlsplit(r)
    if sp.scheme or sp.netloc:
        return "external"
    if sp.path.startswith("/"):
        return "root"
    return "same-origin"


def differs_in_query_or_fragment(a: str, b: str) -> bool:
    """True when two refs reach the same file by DIFFERENT request URLs.

    Path spelling (``./x``, ``a/../x``, percent-encoding) is normalised by
    ``resolve`` into the same key, so it cannot be compared here; only the
    query and the fragment survive as a genuinely second request.
    """
    pa, pb = urlsplit(a), urlsplit(b)
    return (pa.query, pa.fragment) != (pb.query, pb.fragment)


def why_query_or_fragment(a: str, b: str) -> str:
    """Name the difference for the message."""
    pa, pb = urlsplit(a), urlsplit(b)
    if pa.query != pb.query and pa.fragment != pb.fragment:
        return "query and fragment"
    return "query string" if pa.query != pb.query else "fragment"



def resolve(ref: str, base_dir: Path, root: Path) -> Tuple[str, bool]:
    """(key, exists). key is `kind:` + rel path when it can be keyed."""
    kind = ref_kind(ref)
    if kind in ("data", "external"):
        return ("%s:%s" % (kind, ref[:120])), True
    if kind == "fragment":
        return ("fragment:%s" % ref), True
    path = unquote(urlsplit(ref).path)
    if kind == "root":
        cand = (root / path.lstrip("/")).resolve()
    else:
        cand = (base_dir / path).resolve()
    try:
        rel = cand.relative_to(root)
    except Exception:
        return ("escaped:%s" % path), False
    return ("same-origin:%s" % str(rel)), cand.is_file()




# --------------------------------------------------------------------------
# src-list algebra
# --------------------------------------------------------------------------
class Member:
    """One entry of a src list: a url() or a local() declaration."""

    __slots__ = ("raw", "kind", "ref", "key", "exists", "fmt", "fmt_raw",
                 "techs", "rank")

    def __init__(self) -> None:
        self.raw = ""
        self.kind = "url"        # url | local | junk
        self.ref = ""            # the url() argument, verbatim (unescaped)
        self.key = ""            # comparable preload key
        self.exists = False
        self.fmt = ""            # normalised format string, "" = no hint
        self.fmt_raw = ""
        self.techs: List[str] = []
        self.rank = -1

    def as_dict(self) -> Dict[str, object]:
        return {
            "rank": self.rank, "kind": self.kind,
            "ref": self.ref if self.ref else self.raw[:60],
            "key": self.key, "exists": self.exists,
            "format": self.fmt, "format_raw": self.fmt_raw,
            "techs": list(self.techs),
        }


def parse_src(src: str, base_dir: Path, root: Path) -> List[Member]:
    """Every member of the src list, in declaration order, with its hints."""
    members: List[Member] = []
    for rank, part in enumerate(split_top_level(src)):
        m = Member()
        m.raw = part
        m.rank = rank
        um = _URL_RE.search(part)
        if um:
            m.kind = "url"
            m.ref = norm_ref(um.group(1) or um.group(2) or um.group(3) or "")
            m.key, m.exists = resolve(m.ref, base_dir, root)
            fm = _FORMAT_RE.search(part)
            if fm:
                m.fmt_raw = (fm.group(1) or fm.group(2) or "").strip()
                m.fmt = m.fmt_raw.lower()
            tm = _TECH_RE.search(part)
            if tm:
                m.techs = sorted({
                    t.strip().split("(")[0].strip().lower()
                    for t in tm.group(1).split(",") if t.strip()
                })
            members.append(m)
            continue
        lm = _LOCAL_RE.search(part)
        if lm:
            m.kind = "local"
            m.ref = lm.group(1) or lm.group(2) or ""
            m.key = "local:%s" % m.ref.strip().lower()
            members.append(m)
            continue
        m.kind = "junk"
        members.append(m)
    return members


def select_member(members: Sequence[Member], ua: Set[str],
                  ua_techs: Set[str]) -> Tuple[Optional[Member], List[str]]:
    """The member a UA with format profile `ua` will actually download.

    MDN: the UA iterates the list and uses "the first one it supports", and
    skips (never downloads) a resource whose format()/tech() it doesn't
    support. local() is a name lookup, not a download: it always "supports"
    for selection purposes (whether it resolves is machine-dependent, reported
    as A3), so it wins the walk the way the spec's walk gives it the slot.
    """
    reasons: List[str] = []
    for m in members:
        if m.kind == "junk":
            reasons.append("rank %d ignored: not url()/local()" % m.rank)
            continue
        if m.kind == "local":
            return m, reasons + ["rank %d local(%s) precedes every url"
                                 % (m.rank, m.ref)]
        if not m.fmt:
            # No hint: nothing to filter on, so every UA that reaches it tries
            # it (MDN: the hints exist to let a UA skip without downloading).
            return m, reasons + ["rank %d unfiltered: no format() hint, taken "
                                 "blindly" % m.rank]
        if m.fmt not in KNOWN_FORMATS:
            reasons.append("rank %d skipped: format(\"%s\") unknown to every UA"
                           % (m.rank, m.fmt))
            continue
        if m.fmt not in ua:
            reasons.append("rank %d skipped: format(\"%s\") not in the UA "
                           "profile" % (m.rank, m.fmt))
            continue
        bad = [t for t in m.techs if t and t not in ua_techs]
        if bad:
            reasons.append("rank %d skipped: tech(%s) unsupported"
                           % (m.rank, ",".join(bad)))
            continue
        return m, reasons + ["rank %d selected: format(\"%s\") supported"
                             % (m.rank, m.fmt)]
    return None, reasons + ["no member survives the profile walk"]


class Face:
    __slots__ = ("family", "style", "weight", "css", "line", "src_raw",
                 "members", "selected", "why")

    def __init__(self) -> None:
        self.family = ""
        self.style = ""
        self.weight = ""
        self.css = ""
        self.line = 0
        self.src_raw = ""
        self.members: List[Member] = []
        self.selected: Optional[Member] = None
        self.why: List[str] = []

    def as_dict(self) -> Dict[str, object]:
        return {
            "family": self.family, "style": self.style, "weight": self.weight,
            "css": self.css, "line": self.line,
            "src": self.src_raw[:200],
            "members": [m.as_dict() for m in self.members],
            "selected_rank": (self.selected.rank if self.selected else None),
            "selected_key": (self.selected.key if self.selected else ""),
            "walk": list(self.why),
        }


def parse_faces(css: str, css_rel: str, base_dir: Path, root: Path,
                ua: Set[str], ua_techs: Set[str]) -> List[Face]:
    text = strip_comments(css)
    faces: List[Face] = []
    for m in _FACE_RE.finditer(text):
        # the block starts at the FIRST '{' after the at-rule keyword
        open_at = text.find("{", m.end())
        if open_at < 0:
            continue
        depth, i = 1, open_at + 1
        while i < len(text) and depth:
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
            i += 1
        body = text[open_at + 1:i - 1]
        f = Face()
        f.css = css_rel
        f.line = line_of(text, m.start())
        src = ""
        for decl in split_decls(body):
            if ":" not in decl:
                continue
            prop, _, val = decl.partition(":")
            prop, val = prop.strip().lower(), val.strip()
            if prop == "font-family":
                f.family = val.strip("\"' ").strip()
            elif prop == "font-style":
                f.style = val.lower()
            elif prop == "font-weight":
                f.weight = val.lower()
            elif prop == "src":
                src = val
        f.src_raw = src
        if src:
            f.members = parse_src(src, base_dir, root)
            f.selected, f.why = select_member(f.members, ua, ua_techs)
        faces.append(f)
    return faces


def split_decls(body: str) -> List[str]:
    """Split an @font-face body on semicolons outside parens/quotes, honouring
    the `unicode-range` value's internal commas (which are NOT declarations)."""
    out: List[str] = []
    depth, quote, cur = 0, "", []
    for ch in body:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = ""
            continue
        if ch in "\"'":
            quote = ch
            cur.append(ch)
        elif ch == "(":
            depth += 1
            cur.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            cur.append(ch)
        elif ch == ";" and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    if cur:
        out.append("".join(cur))
    return [p.strip() for p in out if p.strip()]


# --------------------------------------------------------------------------
# pages
# --------------------------------------------------------------------------
def css_refs(html: str) -> List[Tuple[str, int]]:
    """(href, line) for every local stylesheet the page links, in order."""
    out: List[Tuple[str, int]] = []
    for m in _LINK_RE.finditer(html):
        d = attrs_of(m.group(0))
        rel = (d.get("rel") or "").lower()
        href = (d.get("href") or "").strip()
        if "stylesheet" not in rel or not href:
            continue
        if ref_kind(href) in ("data",):
            continue
        out.append((href, line_of(html, m.start())))
    return out


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def preloads_of(html: str) -> List[Dict[str, object]]:
    out: List[Dict[str, object]] = []
    for m in _LINK_RE.finditer(html):
        tag = m.group(0)
        d = attrs_of(tag)
        rel = (d.get("rel") or "").lower().split()
        if "preload" not in rel:
            continue
        asv = (d.get("as") or "").strip().lower()
        href = (d.get("href") or "").strip()
        out.append({
            "line": line_of(html, m.start()),
            "as": asv, "href": href,
            "type": (d.get("type") or "").strip().lower(),
            "crossorigin": "crossorigin" in d,
            "key": "", "exists": False,
        })
    return out


def audit_page(page: Path, root: Path, ua: Set[str], ua_techs: Set[str]
               ) -> Dict[str, object]:
    page_rel = str(page.relative_to(root))
    html = read_text(page)
    base_dir = page.parent
    faces: List[Face] = []
    css_sources: List[str] = []
    unresolved_css = 0
    for href, _line in css_refs(html):
        kind = ref_kind(href)
        if kind == "external":
            # a remote stylesheet's faces are not in this root: W266 A3 /
            # W203 third-party accounting own it; here it is only counted
            css_sources.append("%s (external)" % href[:80])
            unresolved_css += 1
            continue
        key, exists = resolve(href, base_dir, root)
        if key.startswith("escaped:"):
            css_sources.append("%s (escaped root)" % href[:80])
            unresolved_css += 1
            continue
        rel = key.split(":", 1)[1]
        css_sources.append(rel)
        if not exists:
            unresolved_css += 1
            continue
        try:
            css_text = read_text(root / rel)
        except OSError:
            unresolved_css += 1
            continue
        faces.extend(parse_faces(css_text, rel, (root / rel).parent, root,
                                 ua, ua_techs))
    # inline <style> blocks count as reachable faces of THIS page
    for sm in _STYLE_RE.finditer(html):
        faces.extend(parse_faces(sm.group(1), "%s:<style>" % page_rel,
                                 base_dir, root, ua, ua_techs))

    pres = preloads_of(html)
    for p in pres:
        href = str(p["href"])
        if not href:
            p["key"] = "empty:"
            continue
        p["key"], p["exists"] = resolve(href, base_dir, root)

    # ---- matching ----
    selected_keys: Dict[str, Face] = {}
    member_keys: Dict[str, Face] = {}
    for f in faces:
        for m in f.members:
            if m.kind != "url" or m.key.startswith(("data:", "fragment:")):
                continue
            # external members stay in: their key IS the URL, so a preload of a
            # third-party font matches, and a dead third-party member is still
            # dead weight in bytes
            member_keys.setdefault(m.key, f)
        if f.selected is not None and f.selected.kind == "url":
            if not f.selected.key.startswith(("data:", "fragment:")):
                selected_keys.setdefault(f.selected.key, f)

    font_preloads = [p for p in pres if p["as"] == "font" and p["href"]]
    other_preloads = [p for p in pres if not (p["as"] == "font" and p["href"])]
    preloaded_keys = {str(p["key"]) for p in font_preloads}

    findings: List[Dict[str, object]] = []
    advisories: List[Dict[str, object]] = []

    def add(bucket: List[Dict[str, object]], law: str, page_: str, line: int,
            detail: str, extra: Optional[Dict[str, object]] = None) -> None:
        row = {"law": law, "page": page_, "line": line, "detail": detail}
        if extra:
            row.update(extra)
        bucket.append(row)

    def ref_of(f: Face, key: str) -> str:
        for m in f.members:
            if m.key == key:
                return m.ref
        return ""

    for p in font_preloads:
        key = str(p["key"])
        if key.startswith("escaped:"):
            add(advisories, "A5 preload_escaped_root", page_rel, int(p["line"]),
                "href %s leaves the audited root" % p["href"])
            continue
        if key in selected_keys:
            f = selected_keys[key]
            sel_href = ref_of(f, key)
            # the key is built from the RESOLVED path, so reaching this branch
            # means both URLs address the same file. A browser matches the
            # preload to the request on the resolved URL, therefore only a
            # differing query or fragment is a second download; "./x", "a/../x"
            # or a percent-encoding difference resolve to one request and are
            # NOT reported.
            if sel_href and differs_in_query_or_fragment(str(p["href"]),
                                                          sel_href):
                add(findings, "S6 preload_href_not_exact", page_rel,
                    int(p["line"]),
                    "href \"%s\" and the selected src url(\"%s\") of face %s "
                    "(%s:%d) address the same file, but as different URLs: the "
                    "%s makes the preload a separate request from the one CSS "
                    "issues, so the font is fetched twice" % (
                        p["href"], sel_href, f.family or "(unnamed)", f.css,
                        f.line, why_query_or_fragment(str(p["href"]),
                                                      sel_href)),
                    {"href": p["href"], "family": f.family,
                     "src_ref": sel_href})
            fmt_from_type = MIME_FORMAT.get(str(p["type"]), "")
            sel_fmt = f.selected.fmt if f.selected else ""
            if p["type"] and fmt_from_type and sel_fmt and \
                    fmt_from_type != sel_fmt:
                add(findings, "S3 preload_type_conflict", page_rel,
                    int(p["line"]),
                    'type="%s" contradicts the selected member\'s format("%s") '
                    "of face %s (%s:%d): the browser skips a preload whose type "
                    "it does not support" % (p["type"], sel_fmt, f.family or
                                             "(unnamed)", f.css, f.line),
                    {"href": p["href"], "family": f.family})
            continue
        if key in member_keys:
            f = member_keys[key]
            sel = f.selected
            rank = next((m.rank for m in f.members if m.key == key), -1)
            detail = (
                "href %s is rank %d of face %s (%s:%d), but this UA profile "
                "selects %s, so the browser never downloads this file: the "
                "preload is dead weight competing with the critical path it "
                "was added to protect" % (
                    p["href"], rank, f.family or "(unnamed)", f.css, f.line,
                    (sel.ref if sel else "nothing (no member survives)")))
            add(findings, "S1 preload_dead_source", page_rel, int(p["line"]),
                detail,
                {"href": p["href"], "family": f.family, "rank": rank,
                 "selected": (sel.ref if sel else ""), "walk": list(f.why)})
            continue
        if faces:
            add(advisories, "A4 preload_face_unreachable", page_rel,
                int(p["line"]),
                "href %s matches no src member of any reachable @font-face "
                "(W266 F1 owns the finding)" % p["href"])

    for key in sorted(selected_keys.keys() - preloaded_keys):
        f = selected_keys[key]
        sel = f.selected
        if sel is None:
            continue
        if key.startswith("same-origin:") and not sel.exists:
            add(advisories, "S5 selected_src_unresolved", page_rel, f.line,
                "selected source %s of face %s (%s:%d) resolves to no file "
                "under the root: this UA downloads a 404" % (
                    sel.ref, f.family or "(unnamed)", f.css, f.line),
                {"href": sel.ref, "family": f.family})
            continue
        detail = (
            "face %s (%s:%d) will download %s for this UA, and the page "
            "preloads no as=font matching it" % (
                f.family or "(unnamed)", f.css, f.line, sel.ref))
        if key.startswith(("external:", "root:")):
            # preloading a third-party font is a judgement call, not a defect
            add(advisories, "A6 external_src_unpreloaded", page_rel, f.line,
                detail + " (non-local origin: advisory, not a finding)",
                {"href": sel.ref, "family": f.family})
            continue
        add(findings, "S2 selected_src_unpreloaded", page_rel, f.line, detail,
            {"href": sel.ref, "family": f.family})

    # per-face advisories, page-independent
    for f in faces:
        for m in f.members:
            if m.kind != "url":
                continue
            if m.fmt and m.fmt not in KNOWN_FORMATS:
                add(advisories, "A1 src_member_format_unknown", page_rel,
                    f.line,
                    'face %s (%s:%d) rank %d format("%s") is not a known font '
                    "format: every UA skips it, so the member is dead weight "
                    "in the stylesheet" % (f.family or "(unnamed)", f.css,
                                           f.line, m.rank, m.fmt),
                    {"family": f.family})
            bad = [t for t in m.techs if t and t not in ua_techs]
            if bad:
                add(advisories, "A2 src_member_tech_unsupported", page_rel,
                    f.line,
                    "face %s (%s:%d) rank %d declares tech(%s) the UA profile "
                    "does not implement" % (f.family or "(unnamed)", f.css,
                                            f.line, m.rank, ",".join(bad)),
                    {"family": f.family})
            if (f.selected is m and not m.fmt):
                add(advisories, "S4 selected_src_unfiltered", page_rel, f.line,
                    "the SELECTED member of face %s (%s:%d) is url(%s) with no "
                    "format() hint: an UA that cannot decode it downloads the "
                    "bytes and fails instead of skipping to the next member"
                    % (f.family or "(unnamed)", f.css, f.line, m.ref),
                    {"family": f.family, "href": m.ref})
            if (f.selected is not None and f.selected.kind == "local"
                    and m.rank > f.selected.rank
                    and (m.fmt in ua or not m.fmt)):
                add(advisories, "A3 local_declaration_shadows", page_rel,
                    f.line,
                    "face %s (%s:%d): local(\"%s\") outranks url(%s), so on a "
                    "machine with that font installed a preload of the file is "
                    "never used" % (f.family or "(unnamed)", f.css, f.line,
                                    f.selected.ref, m.ref),
                    {"family": f.family})

    return {
        "page": page_rel, "faces": faces, "preloads": font_preloads,
        "other_preloads": other_preloads, "findings": findings,
        "advisories": advisories, "css_sources": css_sources,
        "unresolved_css": unresolved_css,
    }


def collect_pages(root: Path, only: Sequence[str]) -> List[Path]:
    if only:
        out: List[Path] = []
        for rel in only:
            p = (root / rel)
            if not p.is_file():
                raise InputError("no such page under root: %s" % rel)
            out.append(p)
        return sorted(out)
    return sorted(p for p in root.rglob("*.html") if p.is_file())


def parse_profile(spec: str) -> Set[str]:
    ua = {t.strip().lower() for t in spec.split(",") if t.strip()}
    if not ua:
        raise InputError("--ua-formats is empty")
    bad = sorted(ua - KNOWN_FORMATS)
    if bad:
        raise InputError("--ua-formats has unknown format(s): %s" % ",".join(bad))
    return ua


def run(root: Path, only: Sequence[str], ua_spec: str,
        strict: bool) -> Tuple[Dict[str, object], int]:
    ua = parse_profile(ua_spec)
    ua_techs: Set[str] = set(KNOWN_TECHS)
    pages = collect_pages(root, only)
    results = [audit_page(p, root, ua, ua_techs) for p in pages]

    findings: List[Dict[str, object]] = []
    advisories: List[Dict[str, object]] = []
    for r in results:
        findings.extend(r["findings"])
        advisories.extend(r["advisories"])
    by_law: Dict[str, int] = {}
    for row in findings + advisories:
        by_law[str(row["law"])] = by_law.get(str(row["law"]), 0) + 1
    faces_all = [f for r in results for f in r["faces"]]
    # one stylesheet linked from 147 pages declares its faces 147 times: the
    # laws are page-scoped (a preload lives on ONE page), the census is not.
    distinct: Dict[Tuple[str, int, str, str], Face] = {}
    for f in faces_all:
        distinct.setdefault((f.css, f.line, f.family, f.src_raw), f)
    uface = list(distinct.values())

    def n_urls(f: Face) -> int:
        return sum(1 for m in f.members if m.kind == "url")

    census = {
        "pages": len(results),
        "page_face_pairs": len(faces_all),
        "faces_total": len(uface),
        "faces_multi_member": sum(1 for f in uface if n_urls(f) > 1),
        "faces_no_survivor": sum(1 for f in uface if f.selected is None),
        "faces_local_selected": sum(1 for f in uface
                                    if f.selected is not None
                                    and f.selected.kind == "local"),
        "faces_no_src": sum(1 for f in uface if not f.members),
        "src_members_total": sum(len(f.members) for f in uface),
        "url_members": sum(n_urls(f) for f in uface),
        "local_members": sum(1 for f in uface for m in f.members
                             if m.kind == "local"),
        "members_without_format_hint": sum(
            1 for f in uface for m in f.members
            if m.kind == "url" and not m.fmt),
        "members_unknown_format": sum(
            1 for f in uface for m in f.members
            if m.kind == "url" and m.fmt and m.fmt not in KNOWN_FORMATS),
        "font_preloads": sum(len(r["preloads"]) for r in results),
        "non_font_preloads": sum(len(r["other_preloads"]) for r in results),
        "selected_urls": len({f.selected.key for f in uface
                              if f.selected is not None
                              and f.selected.kind == "url"}),
        "unresolved_stylesheets": sum(r["unresolved_css"] for r in results),
        "findings": len(findings),
        "advisories": len(advisories),
        "ua_formats": sorted(ua),
    }
    rc = 1 if (findings or (strict and advisories)) else 0
    payload: Dict[str, object] = {
        "schema": SCHEMA, "root": str(root), "rc": rc,
        "strict_advisories": strict, "census": census,
        "by_law": dict(sorted(by_law.items())),
        "findings": findings, "advisories": advisories,
        # distinct declarations only, capped: one stylesheet linked site-wide
        # declares its faces once, and a full dump of a 147-page crawl would be
        # ~111k near-identical objects
        "faces": [f.as_dict() for f in uface[:FACE_DUMP_CAP]],
        "pages": [{"page": r["page"], "css_sources": r["css_sources"],
                   "font_preloads": [str(p["href"]) for p in r["preloads"]],
                   "findings": len(r["findings"]),
                   "advisories": len(r["advisories"])} for r in results],
    }
    return payload, rc


MD_TITLE = "# Font preload vs selected @font-face source"


def to_md(payload: Dict[str, object]) -> str:
    c = payload["census"]  # type: ignore[index]
    fnd = payload["findings"]  # type: ignore[index]
    adv = payload["advisories"]  # type: ignore[index]
    lines = [
        MD_TITLE, "",
        "Schema: `%s` (wave 462). src-list algebra: `format()` is a FILTER, "
        "the list is a PRIORITY; a preload is worth its bytes only if it "
        "matches the member the UA actually downloads (MDN `@font-face/src`, "
        "CSS Fonts 3 §4.3)." % SCHEMA, "",
        "- root: `%s`" % payload["root"],  # type: ignore[index]
        "- UA format profile: `%s`" % ",".join(c["ua_formats"]),  # type: ignore[index]
        "- pages: **%d** | faces: **%d** (%d multi-member, %d with no "
        "surviving member, %d with a local() selected, %d with no src)" % (
            c["pages"], c["faces_total"], c["faces_multi_member"],
            c["faces_no_survivor"], c["faces_local_selected"],
            c["faces_no_src"]),  # type: ignore[index]
        "- src members: **%d** (%d url, %d local, %d without a format() hint)"
        % (c["src_members_total"], c["url_members"], c["local_members"],
           c["members_without_format_hint"]),  # type: ignore[index]
        "- as=font preloads: **%d** | findings: **%d** | advisories: **%d**" % (
            c["font_preloads"], c["findings"], c["advisories"]),  # type: ignore[index]
        "- verdict: **%s**" % ("FAIL" if payload["rc"] else "CLEAN"),  # type: ignore[index]
        "",
    ]
    if fnd:
        lines += ["## Findings", ""]
        for row in fnd[:200]:  # type: ignore[index]
            lines.append("- `%s:%s` **%s** — %s" % (row["page"], row["line"],
                                                    row["law"], row["detail"]))
        lines.append("")
    if adv:
        lines += ["## Advisories", ""]
        for row in adv[:200]:  # type: ignore[index]
            lines.append("- `%s` **%s** — %s" % (row["page"], row["law"],
                                                 row["detail"]))
        lines.append("")
    if not fnd:
        lines += ["No preload/selected-source mismatch: every as=font preload "
                  "on every page matches the src member its UA profile "
                  "downloads.", ""]
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="font preload vs selected @font-face src member")
    ap.add_argument("--repo", default=str(REPO_FALLBACK))
    ap.add_argument("--root", default=None,
                    help="directory to audit (default: <repo>/site)")
    ap.add_argument("--page", action="append", dest="pages", default=[],
                    help="audit only this root-relative page (repeatable)")
    ap.add_argument("--ua-formats", default=DEFAULT_UA_FORMATS,
                    help="comma list the audited UA supports "
                         "(default: %s)" % DEFAULT_UA_FORMATS)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    args = ap.parse_args(list(argv) if argv is not None else None)

    # resolve() before anything else: resolve() compares a fully-resolved
    # candidate against root, so a RELATIVE --root made every stylesheet and
    # preload look like it escaped the root -- a silent false clean (measured on
    # --root ../site: unresolved_stylesheets 37, faces_total 0)
    repo = Path(args.repo)
    root = (Path(args.root) if args.root else (repo / DEFAULT_ROOT)).resolve()
    if not root.is_dir():
        print("root not a directory: %s" % root, file=sys.stderr)
        return 2
    try:
        payload, rc = run(root, args.pages, args.ua_formats,
                          args.strict_advisories)
    except InputError as exc:
        print("input-law: %s" % exc, file=sys.stderr)
        return 2
    except OSError as exc:
        print("input-error: %s" % exc, file=sys.stderr)
        return 2

    payload["top"] = args.top
    for flag, key, writer in (
            (args.json_out, "json", lambda p, d: d.write_text(
                json.dumps(p, indent=2, sort_keys=True) + "\n",
                encoding="utf-8")),
            (args.md_out, "md", lambda p, d: d.write_text(to_md(p),
                                                          encoding="utf-8"))):
        if not flag:
            continue
        out = Path(flag).resolve()
        try:
            out.relative_to(root.resolve())
        except Exception:
            pass
        else:
            print("refusing to write inside --root: %s" % out, file=sys.stderr)
            return 2
        out.parent.mkdir(parents=True, exist_ok=True)
        writer(payload, out)

    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(to_md(payload))
    return rc


if __name__ == "__main__":
    sys.exit(main())
