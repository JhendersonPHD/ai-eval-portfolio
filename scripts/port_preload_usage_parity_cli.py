#!/usr/bin/env python3
r"""port_preload_usage_parity_cli.py — preload <-> CONSUMER usage parity (W497).

Standalone pure-stdlib, read-only, deterministic (no clock, no mtime, no
network, no RNG; findings sorted by (page, line, law, detail); JSON emitted
with ``sort_keys=True``). For every HTML page: each local ``<link
rel=preload|modulepreload>`` href is joined, by ROOT-RELATIVE KEY, against the
set of CONSUMER references collected from the page's whole reachable graph —
document elements, inline ``<style>`` blocks, every linked stylesheet plus one
level of ``@import``, document ``<script>`` literals, and local ``.js`` files
referenced by ``<script src>`` — and each consumer is TYPED with the WHATWG
``as`` destination its fetch will carry.

WHY THIS AXIS — incumbency measured 2026-12-29 before writing:
  scripts/font_preload_coverage_cli.py (W266) joins preload hrefs to
    @font-face DECLARATIONS. Declared is not used: a face can be declared in
    a reachable sheet, never referenced by any stack anywhere, and its
    preload passes W266 F1 while downloading bytes no render will request.
    W266 is font-only and never types destinations.
  scripts/port_preload_hint_audit_cli.py (W466) owns U1
    preload_ref_unconsumed, but its consumer set is SAME-DOCUMENT only:
    element attrs, inline-CSS url(), and a basename excuse under --scan-js.
    It never opens a linked .css or .js file, resolves against the PAGE dir
    only, and never compares a consumer's destination to the preload's
    ``as``. A preload whose only consumer is ``url(font.woff2)`` inside a
    linked stylesheet reads U1 (dead) there and clean here; a preload
    ``as=script`` whose consumer is a CSS ``url()`` (destination image) reads
    clean in BOTH — the double-fetch this CLI calls E2.
  tools/check_font_preload_attrs.py grades attr hygiene (as/type/crossorigin
    presence, extension-vs-as heuristics); it never looks for a consumer.
  scripts/font_preload_selected_src_cli.py joins preload to the ONE src a UA
    profile selects within a face — declaration-side again, font-only.
  scripts/font_family_face_join_cli.py (W336) joins family NAMES to faces;
    no URL, no preload, no destination.
  GREP PROOF: no incumbent mentions ``destination`` except as attr hygiene.
  THE CONSUMER-TYPED CROSS-FILE JOIN IS OWNED HERE.

Spec grounding (cited, not invented):
  WHATWG HTML living standard, link type "preload" — "as attribute … the
    appropriate value for the as attribute depends on the value of rel": the
    preload request carries a DESTINATION, and browsers match preloaded
    responses against the real request by URL *and* destination (and CORS
    mode); a preload whose destination differs from the consumer's request
    is never reused — it is fetched twice.
  MDN rel="preload" — "Note: font and fetch preloading requires the
    crossorigin attribute"; preload does not execute or instantiate, the
    consumer must request the SAME URL in the SAME mode.
  web.dev/preload-critical-assets — preloading assets the page never uses
    costs bandwidth and priority against the resources that ARE used.
  CSS spec — a url() inside a stylesheet resolves against THAT stylesheet's
    directory, not the page's; a JS string literal in an external script
    resolves (for fetch/import) against that script's URL too. Same
    origin-carrying discipline W266 learned the hard way, reused here.

FINDINGS (move rc 1):
  E1 dead_preload        ERROR   a local, root-internal preload href has zero
        consumer references anywhere in the reachable graph: the browser
        downloads bytes at high priority that no request will ever match.
  E2 destination_mismatch ERROR  consumers exist, but NO consumer's fetch
        destination equals the preload's ``as`` token (modulepreload implies
        ``script``). The preload and the real request are different cache
        entries: the preloaded response is discarded and the asset refetched.
        Preloads with a missing/invalid ``as`` are EXCLUDED from E2 (owned by
        W466 A1/A2) and censused instead; pages whose only consumers are
        generic (JS string / manifest) demote E2 to A2.

ADVISORIES (rc-neutral unless --strict-advisories):
  A1 split_destinations  the asset is consumed at 2+ destination classes, so
        at most one preload token can ever match — the other path refetches.
  A2 generic_only        consumers are only generic (a JS string literal or a
        manifest/link), which static analysis cannot type to a destination.

CENSUS / SKIPS (never judged):
  external               preload to another origin (owned elsewhere:
        check_third_party_origins, W456 CORS handoff).
  unresolvable_escaped   href lexical-resolves outside the root or to "".
  no_as_token / bad_as   W466's A1/A2 territory — counted, E2 skipped.
  empty_consumer         consumer registry empty and page had no local
        subresource refs at all: E1 still fires (the preload is alone).

rc: 0 clean / 1 any ERROR (advisories move it under --strict-advisories) /
2 input law: --root missing or not a dir, zero pages found, --page not a
readable .html file. Crashes are bugs, not rc 2.

CLI:
  --repo PATH        repo root for display paths (default: parent of scripts/)
  --root PATH        dir scanned recursively for *.html (default: <repo>/site)
  --page PATH        explicit page (repeatable; overrides --root)
  --strict-advisories  advisories move exit code
  --json             payload to stdout
  --md               markdown to stdout
  --json-out FILE    payload to file
  --md-out FILE      markdown to file
  --quiet            suppress the stderr summary line
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

SCHEMA = "l3-portfolio/preload-usage-parity/v1"
HERE = Path(os.path.realpath(__file__))
REPO = HERE.parent.parent

MAX_ASSET_BYTES = 2 * 1024 * 1024

AS_TOKENS = {
    "audio", "document", "embed", "fetch", "font", "image", "object",
    "script", "style", "track", "video", "worker",
}

_EXT_DEST = {
    ".woff2": "font", ".woff": "font", ".ttf": "font", ".otf": "font",
    ".eot": "font",
    ".js": "script", ".mjs": "script",
    ".css": "style",
    ".png": "image", ".jpg": "image", ".jpeg": "image", ".gif": "image",
    ".webp": "image", ".avif": "image", ".svg": "image", ".ico": "image",
    ".bmp": "image",
    ".mp4": "video", ".webm": "video", ".mov": "video", ".m4v": "video",
    ".mp3": "audio", ".m4a": "audio", ".wav": "audio", ".ogg": "audio",
    ".vtt": "track",
}

_SKIP_PREFIXES = ("http://", "https://", "//", "data:", "blob:", "about:",
                  "mailto:", "tel:", "javascript:")

_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
_URL_RE = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.I)
_IMPORT_RE = re.compile(
    r"@import\s+(?:url\(\s*)?(['\"])(.*?)\1", re.I)
_FONT_FACE_RE = re.compile(r"@font-face\b", re.I)
_STR_RE = re.compile(r"""(?:"([^"\n]{2,256})"|'([^'\n]{2,256})')""")
_PATHISH_RE = re.compile(
    r"(^|[/\\])|^.*\.(woff2?|ttf|otf|eot|js|mjs|css|png|jpe?g|gif|webp|avif|"
    r"svg|ico|bmp|mp4|webm|m4v|mov|mp3|m4a|wav|ogg|vtt|json|wasm)$", re.I)

_CONSUMER_TAGS = {
    # tag -> [(attr, destination)] ; 'media' means pick by parent kind below
    "img": [("src", "image"), ("srcset", "image"), ("data-src", "image")],
    "input": [("src", "image")],
    "script": [("src", "script")],
    "audio": [("src", "audio")],
    "video": [("src", "video"), ("poster", "image")],
    "source": [("src", "video"), ("srcset", "image")],
    "track": [("src", "track")],
    "object": [("data", "object")],
    "embed": [("src", "embed")],
    "iframe": [("src", "document")],
}
_ICON_RELS = {"icon", "shortcut", "apple-touch-icon", "mask-icon", "fluid-icon"}


def _rel(p: Path, base: Path) -> str:
    try:
        return p.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def strip_suffix(value: str) -> str:
    v = value.strip()
    if "#" in v:
        v = v.split("#", 1)[0]
    if "?" in v:
        v = v.split("?", 1)[0]
    return v


def is_external(value: str) -> bool:
    low = value.strip().lower()
    return low.startswith(_SKIP_PREFIXES) or "://" in low


def lexical_key(value: str, origin_dir: Path, root: Path):
    """Root-relative POSIX key computed lexically (existence-independent), or
    None when the URL escapes the root. Mirrors W266's join discipline: the
    key must not depend on the file existing, or a missing asset breaks the
    join and manufactures phantom findings."""
    part = strip_suffix(value)
    if not part:
        return None
    for cand in (part, unquote(part)):
        if not cand or is_external(cand):
            continue
        raw = cand.lstrip("/")
        base = root if cand.startswith("/") else origin_dir
        joined = os.path.normpath(os.path.join(str(base), raw))
        try:
            rel = os.path.relpath(joined, str(root))
        except ValueError:
            continue
        if rel == os.pardir or rel.startswith(os.pardir + os.sep):
            continue
        return Path(rel).as_posix()
    return None


def _looks_pathish(s: str) -> bool:
    s = s.strip()
    if not s or len(s) > 256 or any(c.isspace() for c in s):
        return False
    if s.startswith(("./", "../", "/")) or "/" in s:
        return not s.startswith("//")
    return bool(_PATHISH_RE.match(s))


def css_font_ranges(css: str):
    """[(start, end)] byte ranges of @font-face block bodies (brace matched)."""
    ranges = []
    for m in _FONT_FACE_RE.finditer(css):
        i = css.find("{", m.end())
        if i < 0:
            continue
        depth = 0
        for j in range(i, len(css)):
            if css[j] == "{":
                depth += 1
            elif css[j] == "}":
                depth -= 1
                if depth == 0:
                    ranges.append((i, j))
                    break
        else:
            ranges.append((i, len(css)))
    return ranges


def classify_css_urls(css: str, origin_dir: Path, root: Path, out: dict):
    """Add every resolvable local url() in ``css`` to ``out`` (key -> set of
    destinations). Inside an @font-face block the destination is font; a
    .css url() is an @import and its destination is style; any other CSS
    url() is a paint resource whose destination follows the extension
    (background/mask/border content is normally image)."""
    css = _CSS_COMMENT_RE.sub("", css)
    ranges = css_font_ranges(css)
    for m in _URL_RE.finditer(css):
        raw = (m.group(2) or "").strip()
        if not raw or is_external(raw) or raw.lower().startswith("data:"):
            continue
        key = lexical_key(raw, origin_dir, root)
        if not key:
            continue
        if any(a <= m.start() < b for a, b in ranges):
            dest = "font"
        elif key.lower().endswith(".css"):
            dest = "style"
        else:
            dest = _EXT_DEST.get(Path(strip_suffix(raw)).suffix.lower(),
                                 "image")
        out.setdefault(key, set()).add(dest)


def css_imports(css: str):
    css = _CSS_COMMENT_RE.sub("", css)
    out = []
    for m in _IMPORT_RE.finditer(css):
        raw = (m.group(2) or "").strip()
        if raw:
            out.append(raw)
    return out


def js_literals(text: str, origin_dir: Path, root: Path, out: dict):
    """Generic (untypeable) consumers: quoted string literals in JS that look
    like paths. Destination cannot be proven statically (fetch vs import vs
    Image.src), so class 'generic'."""
    for m in _STR_RE.finditer(text):
        raw = (m.group(1) or m.group(2) or "").strip()
        if not raw or not _looks_pathish(raw) or is_external(raw):
            continue
        key = lexical_key(raw, origin_dir, root)
        if key:
            out.setdefault(key, set()).add("generic")


def _attrs_from_parser_attrs(attrs):
    out = {}
    for k, v in attrs:
        k = (k or "").lower()
        if k and k not in out:
            out[k] = (v if v is not None else "").strip()
    return out


class PageCollector(HTMLParser):
    """One-pass document scan: hints, consumer attrs, raw style/script text,
    linked stylesheet hrefs, linked script srcs — each with a line number."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.preloads = []      # dicts: line, href, as, rel, media, crossorigin
        self.styles = []        # (line, href, media)
        self.scripts = []       # (line, src)
        self.inline_css = []    # (line, text)
        self.inline_js = []     # (line, text)
        self.consumers = {}     # key -> set(dest)
        self.other_links = []   # (rel tokens, href) for generic consumption
        self._raw = None        # 'style' | 'script' while in CDATA
        self._buf = []

    def handle_starttag(self, tag, attrs):
        a = _attrs_from_parser_attrs(attrs)
        line = self.getpos()[0]
        if tag == "link":
            rel = a.get("rel", "").lower().split()
            href = a.get("href", "").strip()
            if "preload" in rel or "modulepreload" in rel:
                self.preloads.append({
                    "line": line, "href": href,
                    "as": a.get("as", "").strip().lower(),
                    "rel": rel, "media": a.get("media", "").strip(),
                    "crossorigin": ("crossorigin" in a),
                    "module": "modulepreload" in rel,
                })
            elif "stylesheet" in rel:
                self.styles.append((line, href, a.get("media", "")))
            elif "prefetch" in rel or "preconnect" in rel or \
                    "dns-prefetch" in rel or "modulepreload" in rel:
                pass
            else:
                self.other_links.append((rel, href))
        elif tag == "script":
            src = a.get("src", "").strip()
            if src:
                self.scripts.append((line, src))
                self._consume(src, "script", line)
            self._raw = "script"
            self._buf = [str(line)]
        elif tag in _CONSUMER_TAGS:
            for attr, dest in _CONSUMER_TAGS[tag]:
                self._consume(a.get(attr, ""), dest, line)

    def handle_endtag(self, tag):
        if tag in ("style", "script") and self._raw == tag:
            first = self._buf[0]
            body = "".join(self._buf[1:])
            if tag == "style":
                if body.strip():
                    self.inline_css.append((int(first), body))
            elif body.strip():
                self.inline_js.append((int(first), body))
            self._raw = None
            self._buf = []

    def handle_data(self, data):
        if self._raw is not None:
            self._buf.append(data)

    def _consume(self, value, dest, line):
        value = value.strip()
        if not value:
            return
        for part in value.split(","):          # srcset candidate lists
            tok = part.strip().split(" ")[0].strip()
            if not tok or is_external(tok):
                continue
            key = lexical_key(tok, self._page_dir, self._root)
            if key:
                self.consumers.setdefault(key, set()).add(dest)

    # page dir/root injected before feed
    _page_dir: Path
    _root: Path


def collect_page_consumers(page: Path, root: Path, text: str):
    col = PageCollector()
    col._page_dir = page.parent
    col._root = root
    try:
        col.feed(strip_html_comments(text))
        col.close()
    except Exception:
        pass  # partial parse still yields attr data
    # inline CSS + inline JS resolve against the page dir
    for _line, css in col.inline_css:
        classify_css_urls(css, page.parent, root, col.consumers)
    for _line, js in col.inline_js:
        js_literals(js, page.parent, root, col.consumers)
    # non-hint links: rel=icon is an image destination; others generic
    for rels, href in col.other_links:
        if not href or is_external(href):
            continue
        key = lexical_key(href, page.parent, root)
        if not key:
            continue
        dest = "image" if any(r in _ICON_RELS for r in rels) else "generic"
        col.consumers.setdefault(key, set()).add(dest)
    unresolved = 0
    # linked stylesheets + ONE level of @import (W266 reachability model),
    # urls resolved against the DECLARING sheet's directory
    seen_css = set()
    queue = []
    for _line, href, _media in col.styles:
        if not href or is_external(href):
            continue
        key = lexical_key(href, page.parent, root)
        if not key:
            unresolved += 1
            continue
        # the stylesheet link itself consumes its file at destination
        # `style` — preload as=style + rel=stylesheet is the canonical pair
        col.consumers.setdefault(key, set()).add("style")
        queue.append((root / key, 0))
    while queue:
        sheet, depth = queue.pop(0)
        if sheet in seen_css or depth > 1:
            continue
        seen_css.add(sheet)
        try:
            if sheet.stat().st_size > MAX_ASSET_BYTES:
                continue
            css = sheet.read_text(encoding="utf-8", errors="replace")
        except OSError:
            unresolved += 1
            continue
        classify_css_urls(css, sheet.parent, root, col.consumers)
        if depth < 1:
            for imp in css_imports(css):
                k = lexical_key(imp, sheet.parent, root)
                if k and k.endswith(".css"):
                    # the @import itself consumes the imported sheet at
                    # destination style — preload as=style + @import is a
                    # real (if unusual) pair
                    col.consumers.setdefault(k, set()).add("style")
                    queue.append((root / k, depth + 1))
                elif not is_external(imp):
                    unresolved += 1
    # linked local scripts: a literal may resolve against the SCRIPT URL
    # (import()/new Worker) or the DOCUMENT base (fetch()/XHR/Image.src) —
    # the destination is untypeable, so register BOTH candidate keys
    seen_js = set()
    for _line, src in col.scripts:
        if is_external(src):
            continue
        key = lexical_key(src, page.parent, root)
        if not key:
            unresolved += 1
            continue
        jf = root / key
        if jf in seen_js or jf.suffix.lower() not in (".js", ".mjs"):
            continue
        seen_js.add(jf)
        try:
            if jf.stat().st_size > MAX_ASSET_BYTES:
                continue
            js = jf.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        js_literals(js, jf.parent, root, col.consumers)
        js_literals(js, page.parent, root, col.consumers)
    return col, col.consumers, unresolved


def strip_html_comments(text: str) -> str:
    return _HTML_COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def grade_preload(pre: dict, consumers: dict) -> list:
    """Law findings for one preload. Returns list of (law, grade, detail)."""
    out = []
    href = pre["href"]
    if not href:
        out.append(("C", "empty", "preload href is empty"))
        return out
    if is_external(href):
        out.append(("C", "external", "external-origin preload (skipped)"))
        return out
    key = lexical_key(href, Path(pre["_dir"]), Path(pre["_root"]))
    if key is None:
        out.append(("C", "escaped", "href resolves outside the root"))
        return out
    dests = consumers.get(key)
    if not dests:
        out.append(("E1", "error",
                    "no consumer of '%s' in document, linked CSS/@import or "
                    "linked JS — the preloaded response matches no request"
                    % key))
        return out
    specific = {d for d in dests if d != "generic"}
    want = "script" if pre["module"] else pre["as"]
    if not want or want not in AS_TOKENS:
        out.append(("C", "no_as_token" if not want else "bad_as",
                    "E2 skipped (W466 A1/A2 territory); destinations: "
                    + ",".join(sorted(specific or dests))))
        return out
    if want in dests:
        if len(specific) > 1:
            out.append(("A1", "advisory",
                        "consumed at %s — one preload token can match at "
                        "most one destination; the other path refetches"
                        % ",".join(sorted(specific))))
        return out
    if not specific:
        out.append(("A2", "advisory",
                    "only generic consumers (JS literal/manifest, key %s); "
                    "static analysis cannot type the destination to confirm "
                    "as=%s" % (key, want)))
        return out
    out.append(("E2", "error",
                "preload as=%s but every consumer fetches as %s (key %s) — "
                "browsers key preload reuse on URL+destination, so the "
                "preloaded response is discarded and the asset refetched"
                % (want, ",".join(sorted(specific)), key)))
    if len(specific) > 1:
        out.append(("A1", "advisory",
                    "also consumed at %s (key %s)"
                    % (",".join(sorted(specific)), key)))
    return out


def select_pages(root: Path, explicit: list):
    if explicit:
        return [Path(p) for p in explicit]
    return sorted(root.rglob("*.html"))


def audit(root: Path, pages: list):
    findings = []
    census = {
        "pages": 0, "preloads_total": 0, "preloads_error": 0,
        "preloads_local_judged": 0, "preloads_clean": 0,
        "preloads_advisories": 0,
        "skipped_external": 0, "skipped_empty": 0,
        "skipped_escaped": 0, "skipped_no_as_token": 0,
        "skipped_bad_as": 0, "consumers_registered": 0,
        "unresolved_refs": 0, "pages_with_preloads": 0,
    }
    for page in pages:
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            findings.append({"page": _rel(page, root), "line": 0,
                             "law": "IO", "grade": "input",
                             "detail": str(exc)})
            continue
        census["pages"] += 1
        col, consumers, unresolved = collect_page_consumers(page, root, text)
        census["unresolved_refs"] += unresolved
        census["consumers_registered"] += len(consumers)
        if col.preloads:
            census["pages_with_preloads"] += 1
        for pre in col.preloads:
            census["preloads_total"] += 1
            pre["_dir"] = str(page.parent)
            pre["_root"] = str(root)
            laws = grade_preload(pre, consumers)
            if laws and laws[0][0] == "C":
                census["skipped_" + laws[0][1]] = \
                    census.get("skipped_" + laws[0][1], 0) + 1
                continue
            census["preloads_local_judged"] += 1
            if not laws:
                census["preloads_clean"] += 1
            for law, grade, detail in laws:
                if grade == "error":
                    census["preloads_error"] += 1
                elif grade == "advisory":
                    census["preloads_advisories"] += 1
                findings.append({
                    "page": _rel(page, root), "line": pre["line"],
                    "law": law, "grade": grade, "detail": detail,
                    "href": strip_suffix(pre["href"]),
                    "as": "script" if pre["module"] else pre.get("as", ""),
                })
    findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["detail"]))
    return findings, census


def render_md(payload: dict) -> str:
    c = payload["census"]
    lines = [
        "# Preload usage parity — `port_preload_usage_parity_cli.py` (%s)"
        % payload["schema"],
        "",
        "Root: `%s` · rc semantics: 0 clean · 1 ERROR (E1/E2)%s · 2 input."
        % (payload["root"], " / advisory under --strict-advisories"
           if payload["strict_advisories"] else ""),
        "",
        "|census|value|",
        "|---|---:|",
    ]
    for k in sorted(c):
        lines.append("| %s | %d |" % (k, c[k]))
    errs = [f for f in payload["findings"] if f["grade"] == "error"]
    advs = [f for f in payload["findings"] if f["grade"] == "advisory"]
    lines += ["", "## Errors (%d)" % len(errs), ""]
    lines.append("|page:line|law|as|href|detail|")
    lines.append("|---|---|---|---|---|")
    for f in errs or []:
        lines.append("| %s:%d | %s | %s | %s | %s |"
                     % (f["page"], f["line"], f["law"], f["as"], f["href"],
                        f["detail"]))
    if not errs:
        lines.append("| — | — | — | — | no E1/E2 findings |")
    lines += ["", "## Advisories (%d)" % len(advs), ""]
    lines.append("|page:line|law|href|detail|")
    lines.append("|---|---|---|---|")
    for f in advs or []:
        lines.append("| %s:%d | %s | %s | %s |"
                     % (f["page"], f["line"], f["law"], f["href"],
                        f["detail"]))
    if not advs:
        lines.append("| — | — | — | none |")
    lines += ["",
              "Laws: E1 dead_preload (no consumer anywhere in the reachable "
              "graph) · E2 destination_mismatch (consumers exist, none at the "
              "preload's `as` destination → discarded preload + refetch) · "
              "A1 split_destinations · A2 generic_only.",
              ""]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--root", default=None,
                    help="dir of *.html (default <repo>/site)")
    ap.add_argument("--page", action="append", default=[],
                    help="explicit page (repeatable; overrides --root)")
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    repo = Path(args.repo)
    root = Path(args.root) if args.root else repo / "site"
    try:
        if not root.is_dir():
            print("error: --root is not a directory: %s" % root,
                  file=sys.stderr)
            return 2
        pages = select_pages(root, args.page)
        for p in args.page:
            pp = Path(p)
            if not pp.is_file():
                print("error: --page not a file: %s" % p, file=sys.stderr)
                return 2
    except OSError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    if not pages:
        print("error: zero pages selected under %s" % root, file=sys.stderr)
        return 2

    findings, census = audit(root, pages)
    errors = sum(1 for f in findings if f["grade"] == "error")
    advs = sum(1 for f in findings if f["grade"] == "advisory")
    rc = 1 if errors or (advs and args.strict_advisories) else 0
    payload = {
        "schema": SCHEMA,
        "root": _rel(root, root.parent) if root.parent == repo else
        _rel(root, repo),
        "strict_advisories": args.strict_advisories,
        "census": census,
        "findings": findings,
        "rc": rc,
    }
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, sort_keys=True, indent=1) + "\n",
            encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")
    if args.json:
        print(json.dumps(payload, sort_keys=True, indent=1))
    elif args.md:
        print(render_md(payload))
    if not args.quiet:
        print("port_preload_usage_parity_cli: %d pages, %d preloads "
              "(%d judged), %d errors, %d advisories, %d unresolved refs "
              "-> rc %d" % (census["pages"], census["preloads_total"],
                            census["preloads_local_judged"], errors, advs,
                            census["unresolved_refs"], rc), file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
