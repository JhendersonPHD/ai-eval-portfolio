#!/usr/bin/env python3
"""internal_link_anchor_integrity_cli.py — internal link/anchor INTEGRITY audit.

Wave 325 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md: the
Deep Dive re-author adds 30s explainers plus click-to-open panels, so every
render pass adds pages, asset refs and fragments that must land somewhere).

Schema ``l3-portfolio/link-anchor-integrity/v1``. Read-only, stdlib only,
deterministic, no network, no browser, no wall clock in the payload.

WHY A SIXTH LINK AUDITOR. Five incumbents already own pieces of this, and all
five were read and live-run before this file was written. The unowned axis is
**ref authenticity**: every incumbent either collects refs with a REGEX over
raw page text (W247 ``check_link_anchor_graph.py``, W282
``check_internal_links.py``, W340 ``check_fragment_targets.py``, W75
``check_anchor_jsonld.py``) or parses with HTMLParser but restricts itself to
``<a href>`` only (W318 ``tools/check_link_anchors.py``). A regex over raw
text cannot tell a real attribute from ``href="oss-tools/"`` sitting inside a
``<script>`` body — it counts both, inflating every ref census and able to
emit a broken-link finding for a string the browser never sees. Measured live
2026-12-25 on ``site/``: 3637 true start-tag refs vs 3654 regex-collected
(17 phantom, all inside ``<script>`` rawtext), and 3936 true ``id``
attributes vs 3946 regex-collected (10 phantom).

COLLECTION. One HTMLParser pass per page yields the authoritative sets:
``refs`` from start tags only (tag/attr names lowercased by the parser, so
``<A HREF>`` and unquoted/single-quoted attributes parse for free), ``ids``
from any element's ``id``, legacy ``<a name>`` anchors, complete ``<script>``
/ ``<style>`` rawtext bodies, and complete HTML comment bodies. The ref/id
regexes are then applied **only inside rawtext and comment bodies** — that is
what turns a phantom into a countable, reportable row instead of a silent
inflated census.

LAWS.

ERRORS (move the exit code):

``B1 broken_file``            file-class ref resolving to nothing on disk.
``B2 root_escape``            resolved target leaves the served site root
                              (``../`` traversal): a deployment break even
                              when the file exists on this disk.
``B3 broken_fragment``        ``#fragment`` (same-page or cross-page) whose
                              target page has no matching ``id`` / ``<a name>``.
``B4 dir_index_missing``      ``href`` resolving to a DIRECTORY with no
                              ``index.html``. **Owned by W318**
                              (``dir_index_missing``) — reproduced here
                              because W318 collects ``href`` only, so an
                              asset-class directory target never reaches it.
                              Live 2026-12-25: 8 rows, all
                              ``architecture-map.html:280``.
``E1 asset_dir_target``       NON-``href`` asset ref (``src``/``poster``/
                              ``cite``/``srcset``/``action``) resolving to a
                              DIRECTORY. ``Path.exists()`` is True, so W247's
                              L1 and W282 both pass it; a browser cannot load
                              a directory. Live: 0 rows (prospective).
``E2 case_mismatch_target``   ref missing exactly but present under different
                              case. W247 tries the raw value then its
                              percent-decoded form only. Live: 0 rows.
``E3 fragment_phantom_target`` a fragment whose target id exists ONLY as a
                              rawtext/comment literal, i.e. a regex collector
                              would call it resolved while no browser can
                              reach it. Live: 0 rows (prospective).

ADVISORIES (rc-neutral; ``--strict`` promotes them):

``A1 phantom_ref``            ref-looking pattern inside ``<script>``/
                              ``<style>`` rawtext or an HTML comment. Live:
                              17 rows.
``A2 phantom_id``             id-looking pattern in the same bodies. Live:
                              9 rows.
``A3 js_literal_unresolved``  a url-shaped string literal in an inline script
                              that resolves nowhere AND is not concatenation-
                              adjacent. Concatenation adjacency (``'a.html' +
                              x``) is skipped and counted in
                              ``js_concat_skipped``; without that filter the
                              live corpus yields 24 false rows.
``A4 data_path_outside_served_root`` a ``data-*`` path attribute that does
                              not resolve under the site root but DOES exist
                              at the repo root — a value no served route can
                              reach. Live: 2 rows (``data-cs-source``).
``A5 data_path_unresolved``   a ``data-*`` path attribute resolving nowhere.
                              ``data-intro-src`` is EXCLUDED (pinned by the
                              wave-100 root link-integrity file, per W282)
                              and counted in ``data_attr_excluded_w100``.

RESOLUTION. Relative paths resolve against the referencing page's own
directory; ``/``-prefixed paths resolve against the site root (``server.py``
serves ``site`` as ``/``). The RAW value is tried first, then its
percent-decoded form — an HTTP server decodes ``%20`` before hitting the
filesystem. ``?query`` is stripped from the path and ``#fragment`` split off
first, per browser resolution order. A ref with an empty path means the page
itself (or ``index.html`` when the value starts with ``/``). Fragments are
matched exactly, then percent-decoded (W340 law): the HTML "find a potential
indicated element" algorithm searches twice, once with the literal fragment
and once after percent-decoding and UTF-8 decoding — confirmed live
2026-12-25 at https://github.com/whatwg/html/issues/8577 (issue body +
@annevk: "I think you want percent-decoding", both the literal and the
decoded lookup). A fragment on a non-HTML target (png/mp4/svg) is a media
fragment browsers ignore: census, never a finding.

Exit codes (W259/W262 fail-closed convention): 0 clean or advisories only ·
1 errors present (or advisories under ``--strict``) · 2 usage/IO (root
missing, zero pages matched, output inside the scanned root, unwritable
output) · 3 banned tree (``/home/jonathon/ZWork``, ``/home/jonathon/Probate``)
with nothing read.

Usage::

    python3 scripts/internal_link_anchor_integrity_cli.py
    python3 scripts/internal_link_anchor_integrity_cli.py --json
    python3 scripts/internal_link_anchor_integrity_cli.py --root site --out reports/x.md
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
from urllib.parse import unquote, urlsplit

SCHEMA = "l3-portfolio/link-anchor-integrity/v1"
DEFAULT_ROOT = Path(__file__).resolve().parent.parent / "site"
BANNED = ("/home/jonathon/ZWork", "/home/jonathon/Probate")

REF_ATTRS = ("href", "src", "poster", "cite", "srcset", "action")
ASSET_ATTRS = ("src", "poster", "cite", "srcset", "action")
ERROR_LAWS = ("B1", "B2", "B3", "B4", "E1", "E2", "E3")
ADVISORY_LAWS = ("A1", "A2", "A3", "A4", "A5")
DATA_EXCLUDED = ("data-intro-src",)

# Opt-in same-origin axis (--origin). Every absolute http(s) ref is skipped
# as skip:http/skip:https today, so the site's own canonical URLs are never
# resolved against disk: 148 of the live 439 skipped refs point at this very
# site, and a renamed or deleted page behind a full URL is invisible to the
# audit. OFF by default: with no --origin the skip counts and every other
# number stay byte-identical to v1.
DEFAULT_ORIGIN = "https://jonathonhendersonphd.com"


# Default ports per scheme: an explicit `:443` on https IS the default and
# must not read as a different origin (WHATWG URL spec; RFC 6454 §4).
_DEFAULT_PORTS = {"http": 80, "https": 443}


def _netloc_key(scheme: str, host: str, port: Optional[int]) -> str:
    """``host`` or ``host:port``, with the scheme's default port elided."""
    if port is None or port == _DEFAULT_PORTS.get(scheme.lower()):
        return host
    return f"{host}:{port}"


def _origin_of(value: str) -> str:
    """Normalise an origin argument to a bare lowercase ``host[:port]``.

    A URL form drops its scheme's default port, so ``https://h:443`` and
    ``https://h`` are the same origin; a bare ``h:443`` keeps its port
    because no scheme says whether 443 is the default.
    """
    o = value.strip().lower().rstrip("/")
    if "://" not in o:
        return o.split("/")[0]
    u = urlsplit(o)
    host = (u.hostname or "").lower()
    try:
        port = u.port
    except ValueError:
        return u.netloc
    return _netloc_key(u.scheme, host, port)


def _same_origin_path(value: str, origin: str) -> Optional[str]:
    """``/path`` for a ref on ``origin``, else None.

    Deliberately LOOSER than RFC 6454 / the DOM origin, which is
    scheme+host+port (https://www.rfc-editor.org/rfc/rfc6454.txt §4): scheme
    is ignored here, because an ``http://`` or scheme-relative ``//host``
    ref to a static site resolves to the SAME file on disk as ``https://``,
    and a broken page behind such a ref is still a broken page. Host and
    port must match, so ``www.`` and a non-default port stay foreign.

    The path comes from ``urlsplit`` and the fragment from the raw value,
    because ``urlsplit`` keeps ``?query`` inside ``.path`` while
    ``split_ref`` must see none.
    """
    v = value.strip()
    low = v.lower()
    if not (low.startswith("http:") or low.startswith("https:")
            or low.startswith("//")):
        return None
    u = urlsplit(v)
    host = (u.hostname or "").lower()
    if not host:
        return None
    try:
        port = u.port
    except ValueError:  # malformed port -> never our site
        return None
    # A scheme-relative ref has no scheme, so no port can be called default.
    netloc = (host + (f":{port}" if port else "")) if not u.scheme \
        else _netloc_key(u.scheme, host, port)
    if netloc != origin:
        return None
    return u.path or "/"

# Applied ONLY inside rawtext/comment bodies. Same attr set as W247 so the
# phantom count reconciles exactly against regex_collector_refs - true_refs.
_PHANTOM_REF_RE = re.compile(
    r"""(?<![\w-])(href|src|poster|cite|srcset|action)\s*=\s*(?:"([^"]*)"|'([^']*)')""",
    re.I,
)
_PHANTOM_ID_RE = re.compile(r"""(?<![\w-])id\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)

_SKIP_PREFIXES: Tuple[Tuple[str, str], ...] = (
    ("data:", "data"),
    ("mailto:", "mailto"),
    ("tel:", "tel"),
    ("javascript:", "javascript"),
    ("http:", "http"),
    ("https:", "https"),
    ("//", "protocol-relative"),
)

# Inline-script string literals that may be URLs: `key: "lit"` and
# setAttribute("href", "lit").
_JS_KV_RE = re.compile(r"""\b([A-Za-z_]\w*)\s*:\s*("([^"]*)"|'([^']*)')""")
_JS_SETATTR_RE = re.compile(
    r"""setAttribute\(\s*["'](href|src|poster)["']\s*,\s*("([^"]*)"|'([^']*)')"""
)
_JS_URL_KEYS = {
    "src", "href", "poster", "url", "image", "video", "thumb", "thumbnail",
    "walk", "study", "demo", "envelope", "kappa", "tiebreak", "sim", "cliff",
    "matrix", "playground", "multiturn", "pm", "collapse", "seamlips",
}
_JS_PATHISH_RE = re.compile(r"^[\w./~-]+\.[A-Za-z0-9]{2,5}(?:[?#].*)?$|^[\w./~-]+/")
_DATA_EXT_RE = re.compile(
    r"\.(png|jpe?g|webp|avif|gif|svg|ico|mp4|webm|mov|css|js|mjs|json|pdf|"
    r"xml|txt|md|html?|csv|woff2?)$",
    re.I,
)
# One path token: no whitespace, quotes or shell metacharacters.
_DATA_PATH_RE = re.compile(r"^[\w.@~/-]+(?:[?#][\w.%@~/?=&+-]*)?$")


class _PageParser(HTMLParser):
    """One authoritative pass: true refs, true ids, rawtext + comment bodies."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.refs: List[Tuple[int, str, str]] = []
        self.data_attrs: List[Tuple[int, str, str]] = []
        self.ids: List[Tuple[int, str]] = []
        self.names: List[Tuple[int, str]] = []
        self.rawtext: List[Tuple[int, str, str]] = []
        self.comments: List[Tuple[int, str]] = []
        self._buf: Optional[List[str]] = None
        self._buftag = ""
        self._bufline = 0

    def handle_starttag(self, tag: str, attrs: Sequence[Tuple[str, Optional[str]]]) -> None:
        for key, value in attrs:
            if key is None or value is None:
                continue
            k = key.lower()
            if k in REF_ATTRS:
                line = self.getpos()[0]
                if k == "srcset":
                    for cand in value.split(","):
                        stripped = cand.strip()
                        if stripped:
                            self.refs.append((line, k, stripped.split()[0]))
                else:
                    self.refs.append((line, k, value))
            elif k == "id":
                self.ids.append((self.getpos()[0], value))
            elif k == "name" and tag.lower() == "a":
                self.names.append((self.getpos()[0], value))
            elif k.startswith("data-"):
                self.data_attrs.append((self.getpos()[0], k, value))
        if tag.lower() in ("script", "style"):
            self._flush()  # a second <script> never closes the first
            self._buf = []
            self._buftag = tag.lower()
            self._bufline = self.getpos()[0]

    def handle_startendtag(self, tag: str, attrs: Sequence[Tuple[str, Optional[str]]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag.lower() in ("script", "style"):
            self._flush()  # `<script/>` self-closes with an empty body

    def handle_endtag(self, tag: str) -> None:
        if self._buf is not None and tag.lower() == self._buftag:
            self._flush()

    def _flush(self) -> None:
        if self._buf is None:
            return
        self.rawtext.append((self._bufline, self._buftag, "".join(self._buf)))
        self._buf = None

    def close(self) -> None:
        """Collect an unclosed ``<script>``/``<style>`` body, then close.

        ``HTMLParser`` buffers a cdata body and emits it via ``handle_data``
        only when the end tag arrives or ``close()`` flushes the tail — and
        that flush is version-dependent (CPython issue 86155,
        https://github.com/python/cpython/issues/86155: close() used to drop
        a cdata-mode buffer entirely). Delegating FIRST and flushing AFTER
        covers both behaviours: on a version that flushes, ``handle_data``
        has already filled ``_buf``; on one that drops it, the buffer is
        whatever arrived before, and nothing is lost silently. A page whose
        script never closes would otherwise undercount phantoms and break
        the ``regex - true == phantom`` reconciliation.
        """
        super().close()
        self._flush()

    def handle_data(self, data: str) -> None:
        if self._buf is not None:
            self._buf.append(data)

    def handle_comment(self, data: str) -> None:
        self.comments.append((self.getpos()[0], data))


def classify(value: str) -> str:
    """Skip-class label for a raw attr value, or ``"file"`` for a local path."""
    v = value.strip()
    if not v:
        return "empty"
    low = v.lower()
    if low.startswith("#"):
        return "fragment"
    for prefix, label in _SKIP_PREFIXES:
        if low.startswith(prefix):
            return "skip:" + label
    if "'" in v and "+" in v:
        return "skip:js-expression"
    return "file"


def split_ref(value: str) -> Tuple[str, str]:
    """``(path_part, fragment)`` with ``?query`` stripped before the fragment."""
    v = value.strip()
    frag = ""
    if "#" in v:
        v, frag = v.split("#", 1)
    if "?" in v:
        v = v.split("?", 1)[0]
    return v, frag


def _resolve(page_dir: Path, site: Path, path_part: str) -> Path:
    if path_part.startswith("/"):
        return (site / path_part.lstrip("/")).resolve()
    return (page_dir / path_part).resolve()


# Linux PATH_MAX is 4096 and NAME_MAX is 255. Prose and data payloads pasted
# into an attribute (live: a case-study card whose `href` holds a whole
# paragraph ending in a URL) blow past both, and `Path.exists()` then raises
# OSError(ENAMETOOLONG) out of the audit. Such a value can never be a real
# link, so treat it as a non-ref and count it instead of crashing.
_MAX_REF = 1024


def _exists(path: Path) -> bool:
    """``Path.exists()`` that cannot raise: ENAMETOOLONG/ENOTDIR/ELOOP → False."""
    try:
        return path.exists()
    except OSError:
        return False


def _under(target: Path, root: Path) -> bool:
    s = str(target)
    return s == str(root) or s.startswith(str(root) + "/")


def _rel(target: Path, root: Path) -> Optional[str]:
    return target.relative_to(root).as_posix() if _under(target, root) else None


def _is_data_path(value: str) -> bool:
    """Is this ``data-*`` value a single path token, not prose or a command?

    A4/A5 fire only on values that are exactly one path token: no whitespace,
    no quotes, no shell punctuation. Measured 2026-12-25 on ``site/``: the
    naive "contains a slash or an extension" test produced 128 rows, 126 of
    them prose (``data-demand``/``data-proof``/``data-share`` payloads),
    citation blobs (``data-cite``) and shell one-liners (``data-copy-cmd``).
    A value qualifies only when it is path-shaped AND either carries a known
    file extension or ends in ``/``; a bare label such as ``H3/Video`` is a
    filter token, not a path.
    """
    v = value.strip()
    if not v or len(v) > _MAX_REF:
        return False
    if any(v.lower().startswith(p) for p, _ in _SKIP_PREFIXES):
        return False
    if "#" in v and not v.split("#", 1)[0]:
        return False
    if not _DATA_PATH_RE.match(v):
        return False
    head = v.split("?", 1)[0].split("#", 1)[0]
    return head.endswith("/") or bool(_DATA_EXT_RE.search(head))


def _line_of(base_line: int, body: str, offset: int) -> int:
    return base_line + body.count("\n", 0, offset)


def audit_site(root: Path, pattern: str = "**/*.html",
               origin: Optional[str] = None) -> Dict[str, Any]:
    """One pass: B/E errors, A advisories, census. Never writes anything.

    ``origin`` (opt-in) resolves absolute refs on that host against disk
    instead of skipping them. ``true_refs`` already counts every start-tag
    ref regardless of scheme, so the reconciliation
    ``regex_collector_refs - true_refs == phantom_refs`` is untouched; only
    the ``skip:http(s)`` counts move, into ``census.same_origin_refs``.
    """
    site = root.resolve()
    origin = _origin_of(origin) if origin else None
    repo_root = site.parent
    pages = sorted((p for p in site.glob(pattern) if p.is_file()),
                   key=lambda p: p.relative_to(site).as_posix())

    parsed: Dict[str, _PageParser] = {}
    true_ids: Dict[str, Set[str]] = {}
    phantom_ids: Dict[str, Set[str]] = {}
    phantom_ref_rows: List[Dict[str, Any]] = []
    phantom_id_rows: List[Dict[str, Any]] = []
    regex_refs = 0
    true_refs = 0
    regex_ids = 0
    true_id_count = 0

    for page in pages:
        rel = page.relative_to(site).as_posix()
        text = page.read_text(encoding="utf-8", errors="replace")
        parser = _PageParser()
        parser.feed(text)
        parser.close()
        parsed[rel] = parser
        true_refs += len(parser.refs)
        true_id_count += len(parser.ids) + len(parser.names)
        regex_refs += sum(1 for _ in _PHANTOM_REF_RE.finditer(text))
        regex_ids += sum(1 for _ in _PHANTOM_ID_RE.finditer(text))

        ids = {v for _line, v in parser.ids} | {v for _line, v in parser.names}
        true_ids[rel] = ids
        ph_ids: Set[str] = set()
        for base_line, tag, body in parser.rawtext:
            for m in _PHANTOM_REF_RE.finditer(body):
                attr = m.group(1).lower()
                value = m.group(2) if m.group(2) is not None else (m.group(3) or "")
                phantom_ref_rows.append({
                    "page": rel, "line": _line_of(base_line, body, m.start()),
                    "attr": attr, "value": value, "law": "A1",
                    "kind": "rawtext:" + tag, "detail": tag,
                })
            for m in _PHANTOM_ID_RE.finditer(body):
                value = m.group(1) if m.group(1) is not None else (m.group(2) or "")
                ph_ids.add(value)
                phantom_id_rows.append({
                    "page": rel, "line": _line_of(base_line, body, m.start()),
                    "attr": "id", "value": value, "law": "A2",
                    "kind": "rawtext:" + tag, "detail": tag,
                })
        for base_line, body in parser.comments:
            for m in _PHANTOM_REF_RE.finditer(body):
                attr = m.group(1).lower()
                value = m.group(2) if m.group(2) is not None else (m.group(3) or "")
                phantom_ref_rows.append({
                    "page": rel, "line": _line_of(base_line, body, m.start()),
                    "attr": attr, "value": value, "law": "A1",
                    "kind": "comment", "detail": "comment",
                })
            for m in _PHANTOM_ID_RE.finditer(body):
                value = m.group(1) if m.group(1) is not None else (m.group(2) or "")
                ph_ids.add(value)
                phantom_id_rows.append({
                    "page": rel, "line": _line_of(base_line, body, m.start()),
                    "attr": "id", "value": value, "law": "A2",
                    "kind": "comment", "detail": "comment",
                })
        phantom_ids[rel] = ph_ids - ids

    # Case-insensitive indexes for E2 (relpath first, basename fallback).
    relcase: Dict[str, str] = {}
    namecase: Dict[str, str] = {}
    for entry in sorted(site.rglob("*")):
        r = entry.relative_to(site).as_posix()
        relcase.setdefault(r.lower(), r)
        namecase.setdefault(entry.name.lower(), r)

    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = list(phantom_ref_rows) + list(phantom_id_rows)
    skips: Dict[str, int] = {}
    census = {
        "ok_fragment": 0,
        "non_html_fragment_target": 0,
        "bare_hash": 0,
        "dir_index_ok": 0,
        "js_concat_skipped": 0,
        "data_attr_excluded_w100": 0,
    }

    def bump(key: str) -> None:
        census[key] = census.get(key, 0) + 1

    def add(page_rel: str, line: int, attr: str, value: str, law: str,
            kind: str, detail: str) -> None:
        findings.append({"page": page_rel, "line": line, "attr": attr,
                         "value": value, "law": law, "kind": kind,
                         "detail": detail})

    def check_fragment(page_rel: str, line: int, attr: str, value: str,
                       frag: str, target_rel: str) -> None:
        if not frag:
            bump("bare_hash")
            return
        ids = true_ids.get(target_rel)
        if ids is None:
            return
        if frag in ids or unquote(frag) in ids:
            bump("ok_fragment")
            return
        if frag in phantom_ids.get(target_rel, set()) or \
                unquote(frag) in phantom_ids.get(target_rel, set()):
            add(page_rel, line, attr, value, "E3", "fragment-phantom-only",
                target_rel + "#" + frag)
            return
        add(page_rel, line, attr, value, "B3",
            "same-page-missing-id" if target_rel == page_rel
            else "cross-page-missing-id",
            target_rel + "#" + frag)

    for page in pages:
        rel = page.relative_to(site).as_posix()
        parser = parsed[rel]
        page_dir = page.parent

        for line, attr, value in parser.refs:
            klass = classify(value)
            probe = value  # resolution input; `value` stays raw for reports
            if klass != "file" and origin is not None and klass != "fragment":
                o_path = _same_origin_path(value, origin)
                if o_path is not None:
                    klass = "file"
                    probe = o_path + ("#" + value.split("#", 1)[1]
                                      if "#" in value else "")
                    bump("same_origin_refs")
            if klass != "file":
                skips[klass] = skips.get(klass, 0) + 1
                if klass == "fragment":
                    check_fragment(rel, line, attr, value,
                                   value.strip()[1:].split("?")[0], rel)
                continue
            path_part, frag = split_ref(probe)
            if len(path_part) > _MAX_REF:
                skips["oversize-ref"] = skips.get("oversize-ref", 0) + 1
                continue
            if not path_part:
                target_rel = "index.html" if probe.strip().startswith("/") else rel
                if not frag:
                    skips["empty-path"] = skips.get("empty-path", 0) + 1
                else:
                    check_fragment(rel, line, attr, value, frag, target_rel)
                continue

            cands = [_resolve(page_dir, site, path_part)]
            if "%" in path_part:
                decoded = unquote(path_part)
                if decoded != path_part:
                    cands.append(_resolve(page_dir, site, decoded))
            hit = next((c for c in cands if _exists(c)), None)
            escaped = all(not _under(c, site) for c in cands)

            if hit is None:
                if escaped:
                    add(rel, line, attr, value, "B2", "root-escape", path_part)
                    continue
                target_rel = _rel(cands[0], site)
                alt = None
                if target_rel is not None:
                    alt = relcase.get(target_rel.lower())
                    if alt == target_rel:
                        alt = None
                if alt is None:
                    alt = namecase.get(cands[0].name.lower())
                    if alt == target_rel:
                        alt = None
                if alt is not None:
                    add(rel, line, attr, value, "E2", "case-mismatch", alt)
                else:
                    add(rel, line, attr, value, "B1", "target-missing", path_part)
                continue

            if escaped:
                add(rel, line, attr, value, "B2", "root-escape",
                    _rel(hit, site) or str(hit))
                continue

            if hit.is_dir():
                if attr == "href":
                    if (hit / "index.html").is_file():
                        bump("dir_index_ok")
                    else:
                        add(rel, line, attr, value, "B4", "dir-index-missing",
                            (_rel(hit, site) or str(hit)) + "/index.html")
                else:
                    add(rel, line, attr, value, "E1", "asset-dir-target",
                        _rel(hit, site) or str(hit))
                continue

            if frag:
                if hit.suffix.lower() == ".html":
                    trel = _rel(hit, site)
                    if trel is not None:
                        check_fragment(rel, line, attr, value, frag, trel)
                else:
                    bump("non_html_fragment_target")

        # A3: url-shaped literals in inline scripts.
        for base_line, tag, body in parser.rawtext:
            if tag != "script":
                continue
            seen_offsets: Set[int] = set()
            for rx in (_JS_KV_RE, _JS_SETATTR_RE):
                for m in rx.finditer(body):
                    if m.start() in seen_offsets:
                        continue
                    seen_offsets.add(m.start())
                    if rx is _JS_KV_RE:
                        key = m.group(1)
                        value = m.group(3) if m.group(3) is not None else (m.group(4) or "")
                    else:
                        key = m.group(1)
                        value = m.group(3) if m.group(3) is not None else (m.group(4) or "")
                    if key.lower() not in _JS_URL_KEYS:
                        continue
                    v = value.strip()
                    if not v or classify(v) != "file":
                        continue
                    if not _JS_PATHISH_RE.match(v):
                        continue
                    before = body[:m.start(2)].rstrip()
                    after = body[m.end(2):].lstrip()
                    if before.endswith("+") or after.startswith("+"):
                        bump("js_concat_skipped")
                        continue
                    path_part, _frag = split_ref(v)
                    if not path_part or len(path_part) > _MAX_REF:
                        continue
                    cands = [_resolve(page_dir, site, path_part)]
                    if "%" in path_part:
                        cands.append(_resolve(page_dir, site, unquote(path_part)))
                    if not any(_exists(c) for c in cands):
                        advisories.append({
                            "page": rel,
                            "line": _line_of(base_line, body, m.start()),
                            "attr": "js:" + key.lower(), "value": v, "law": "A3",
                            "kind": "js-literal-unresolved", "detail": path_part,
                        })

        # A4/A5: data-* path attributes (true start-tag attrs only; a
        # `data-x="…"` inside a script body is a phantom, already A1).
        for line, attr, value in parser.data_attrs:
            value = value.strip()
            if not _is_data_path(value):
                continue
            if attr in DATA_EXCLUDED:
                bump("data_attr_excluded_w100")
                continue
            path_part, _frag = split_ref(value)
            if not path_part or len(path_part) > _MAX_REF:
                continue
            cands = [_resolve(page_dir, site, path_part)]
            if "%" in path_part:
                cands.append(_resolve(page_dir, site, unquote(path_part)))
            if any(_exists(c) for c in cands):
                continue
            repo_hit = _resolve(repo_root, repo_root, path_part)
            if _exists(repo_hit):
                advisories.append({
                    "page": rel, "line": line, "attr": attr, "value": value,
                    "law": "A4", "kind": "data-path-outside-served-root",
                    "detail": _rel(repo_hit, repo_root) or str(repo_hit),
                })
            else:
                advisories.append({
                    "page": rel, "line": line, "attr": attr, "value": value,
                    "law": "A5", "kind": "data-path-unresolved",
                    "detail": path_part,
                })

    findings.sort(key=lambda f: (f["page"], f["line"], f["attr"], f["value"], f["law"]))
    advisories.sort(key=lambda f: (f["page"], f["line"], f["attr"], f["value"], f["law"]))

    return {
        "schema": SCHEMA,
        "site_root": str(site),
        "pattern": pattern,
        "pages": len(pages),
        "true_refs": true_refs,
        "regex_collector_refs": regex_refs,
        "phantom_refs": len(phantom_ref_rows),
        "true_ids": true_id_count,
        "regex_collector_ids": regex_ids,
        "phantom_ids": len(phantom_id_rows),
        "skips": dict(sorted(skips.items())),
        "census": dict(sorted(census.items())),
        "findings": findings,
        "advisories": advisories,
        "law_counts": {
            law: sum(1 for f in findings if f["law"] == law) for law in ERROR_LAWS
        },
        "advisory_counts": {
            law: sum(1 for f in advisories if f["law"] == law) for law in ADVISORY_LAWS
        },
        "clean": not findings,
    }


def render_md(payload: Dict[str, Any]) -> str:
    lc = payload["law_counts"]
    ac = payload["advisory_counts"]
    lines = [
        "# Internal link & anchor integrity audit",
        "",
        f"- schema: `{payload['schema']}`",
        f"- site root: `{payload['site_root']}` · pattern: `{payload['pattern']}`",
        f"- pages: {payload['pages']}",
        f"- refs: {payload['true_refs']} true start-tag refs "
        f"(regex collectors count {payload['regex_collector_refs']}; "
        f"{payload['phantom_refs']} phantom)",
        f"- ids: {payload['true_ids']} true ids "
        f"(regex collectors count {payload['regex_collector_ids']}; "
        f"{payload['phantom_ids']} phantom)",
        f"- **errors: {len(payload['findings'])}** "
        + " · ".join(f"{law} {lc[law]}" for law in ERROR_LAWS),
        f"- advisories: {len(payload['advisories'])} "
        + " · ".join(f"{law} {ac[law]}" for law in ADVISORY_LAWS),
        f"- census: {payload['census']}",
        f"- skips: {payload['skips']}",
    ]
    for title, rows in (("Errors", payload["findings"]),
                        ("Advisories", payload["advisories"])):
        if not rows:
            continue
        lines += ["", f"## {title}", "",
                  "| page | line | attr | value | law | kind | detail |",
                  "|---|---|---|---|---|---|---|"]
        for f in rows:
            lines.append(
                f"| `{f['page']}` | {f['line']} | {f['attr']} | "
                f"`{f['value']}` | {f['law']} | {f['kind']} | `{f['detail']}` |"
            )
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT,
                        help=f"HTML root (default {DEFAULT_ROOT})")
    parser.add_argument("--pattern", default="**/*.html",
                        help="page glob relative to root (default **/*.html)")
    parser.add_argument("--out", type=Path, help="write the Markdown report here")
    parser.add_argument("--json-out", type=Path, help="write the JSON payload here")
    parser.add_argument("--json", action="store_true",
                        help="print the machine payload on stdout")
    parser.add_argument("--origin", nargs="?", const=DEFAULT_ORIGIN, default=None,
                        metavar="HOST",
                        help="also resolve absolute refs on this origin against "
                             "disk (bare host, or a URL whose netloc is used); "
                             "default off, bare --origin uses "
                             + DEFAULT_ORIGIN)
    parser.add_argument("--strict", action="store_true",
                        help="advisories also move the exit code")
    parser.add_argument("--quiet", action="store_true",
                        help="suppress the human report")
    args = parser.parse_args(argv)

    root = args.root.resolve() if args.root.exists() else args.root
    if any(str(root).startswith(b) for b in BANNED):
        print(f"link-anchor-integrity: banned tree, nothing read: {root}",
              file=sys.stderr)
        return 3
    if not root.is_dir():
        print(f"link-anchor-integrity: root not a directory: {root}", file=sys.stderr)
        return 2
    for out in (args.out, args.json_out):
        if out is None:
            continue
        resolved = out.resolve()
        if _under(resolved, root.resolve()):
            print(f"link-anchor-integrity: output inside the scanned root: {out}",
                  file=sys.stderr)
            return 2

    payload = audit_site(root, args.pattern, args.origin)
    if payload["pages"] == 0:
        print(f"link-anchor-integrity: zero pages matched {args.pattern!r} under {root}",
              file=sys.stderr)
        return 2

    md = render_md(payload)
    for out, text in ((args.out, md),
                      (args.json_out,
                       json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True)
                       + "\n")):
        if out is None:
            continue
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text, encoding="utf-8")
        except OSError as exc:
            print(f"link-anchor-integrity: cannot write {out}: {exc}", file=sys.stderr)
            return 2

    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True))
    elif not args.quiet:
        print(md, end="")

    if payload["findings"]:
        return 1
    if args.strict and payload["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
