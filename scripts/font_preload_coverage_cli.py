#!/usr/bin/env python3
"""font_preload_coverage_cli.py — font PRELOAD <-> @font-face coverage audit.

Wave 266 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md: the
Deep Dive / explainer pages are being re-authored one by one, and a page that
gains a web font without a matching preload pays a full FOUT/FOIT round trip
on its first paint. This CLI is the per-page table that re-author pass is
measured against: which declared faces are preloaded, which preloads point at
nothing, and which preloads are malformed in ways browsers silently drop.)

SCOPE / DIVERGENCE (overlap measured 2026-12-24, stated so no law is
double-owned):
  * ``scripts/check_asset_refs.py`` (W265) owns CSS/JS reference RESOLUTION and
    ``?v=`` cache-bust consistency over ``<link href>`` / ``<script src>``. It
    never looks at ``as=``/``type=``/``crossorigin``, never opens a CSS file,
    and never reads ``@font-face`` — a preload pointing at a font no stylesheet
    declares is invisible to it.
  * ``scripts/check_css_usage.py`` (W290) owns class-level CSS/HTML parity
    (orphan_class / unused_class) and blanks ``url(...)`` tokens. It has no
    font or preload law at all.
  * ``scripts/check_css_dupes.py`` / ``check_css_custom_props.py`` /
    ``css_breakpoint_summary_cli.py`` are CSS-internal; none reads HTML
    ``<link>`` tags.
  * ``scripts/check_page_asset_weight.py`` / ``check_asset_budgets.py`` own
    BYTES. A 40 KB woff2 that is never preloaded is not over budget.
  * ``scripts/check_third_party_origins.py`` owns external-origin policy; a
    font preload on a third-party origin is reported here as an A3 census row
    and judged nowhere.
  THIS CLI owns the PRELOAD <-> DECLARATION JOIN: for every HTML page, the
  ``@font-face`` faces reachable from that page's own stylesheets (linked
  ``.css`` files plus its inline ``<style>`` blocks) versus the page's
  ``<link rel=preload as=font>`` tags. It performs no byte, no contrast, no
  class and no external-origin analysis.

GUIDANCE (cited, not invented):
  * A font preload is only honoured as a font preload when ``as="font"`` is
    present (the ``as`` attribute sets the request destination and priority),
    and font files are ALWAYS fetched in CORS mode even same-origin, so a
    preload without a bare ``crossorigin`` attribute is fetched twice
    (the preload is discarded and the font re-requested by the CSS)
    (web-font-optimization.com/font-loading-delivery-strategies/preloading-resource-hints/crossorigin-attribute-for-font-preload/,
    blackseoanalyzer.com/en/blog/font-crossorigin,
    edge-cases.com/css/font-preload-performance).
  * Preloading is not free: over-preloading competes with the critical
    resources it is meant to protect, so a preload of a face the page's CSS
    never declares is waste rather than optimisation
    (edge-cases.com/css/font-preload-performance, "When rel=preload Backfires").
  * ``type`` is optional; when present it must match the font MIME type or the
    preload is skipped by the browser (developer.mozilla.org preload link type).

LAWS
----
F1 preload_without_face   a page preloads ``as=font`` for a URL that NO
                          ``@font-face`` reachable from that page declares
                          (wrong file, renamed file, or a stylesheet that was
                          dropped in the re-author pass). rc-affecting.
                          F1 and F5 are INDEPENDENT and can both fire on one
                          tag: F5 says the file is not on disk, F1 says no
                          declaration asks for it. An unresolvable preload is
                          therefore reported twice, deliberately, because a
                          file that does not exist can never be declared and
                          collapsing the two would hide which defect the
                          re-author pass has to fix first.
F2 face_without_preload   a page's reachable ``@font-face`` src URL has no
                          ``as=font`` preload on that page. ADVISORY: a page
                          that deliberately lets a secondary weight load
                          lazily is a legitimate choice, so this is reported,
                          never gated — that is exactly the "preload only the
                          primary body font" strategy the guidance recommends.
F3 crossorigin_missing    a font preload without the ``crossorigin``
                          attribute (any value, including the empty string).
                          rc-affecting: the browser discards it and fetches the
                          font twice.
F4 type_mismatch          a font preload whose ``type`` attribute is present
                          and is not a font MIME type
                          (``font/*``). rc-affecting.
F5 preload_unresolved     a font preload whose href is LOCAL and resolves to no
                          file under the audited root. rc-affecting.
A1 as_font_absent         a ``rel=preload`` tag whose ``as`` is not ``font``
                          (image/style/script preloads) — census only, never a
                          finding, and never confused with a font preload.
A2 no_web_fonts           the page declares no ``@font-face`` and preloads no
                          font (the current site's steady state). rc-neutral
                          census row.
A3 external_font_ref      an ``@font-face`` src or font preload on a
                          non-local origin. rc-neutral census; external-origin
                          POLICY stays with check_third_party_origins.py.
Exit: 0 clean · 1 findings (or advisories with --strict-advisories) ·
2 InputLaw (--repo/--root not a dir, zero HTML pages selected).

RESOLUTION MODEL (every decision stated):
  * Comments are stripped from both HTML (``<!-- -->``) and CSS (``/* */``)
    before extraction; a commented-out preload or face is not live.
  * ``rel`` is matched as a space-separated TOKEN LIST, case-insensitively, so
    ``rel="preload"`` and ``rel="preload stylesheet"`` both count (HTML spec).
  * ``@font-face`` blocks are parsed by brace matching from the ``{`` to the
    first ``}``; ``src`` URLs are collected from ``url(...)`` tokens with
    surrounding quotes stripped, and ``local("X")`` sources are counted
    separately (a local() face has no network URL, so it can never be
    preloaded and is never F2).
  * A page's reachable CSS = its own inline ``<style>`` blocks PLUS every
    ``<link rel=stylesheet href=...>`` that resolves to a file under the root,
    followed one level deep into ``@import url(...)`` (an imported stylesheet
    declares faces the page really uses). Unresolvable stylesheets are counted
    in the census, never judged — resolution is W265's law.
  * URL comparison is normalised: ``?query`` and ``#fragment`` stripped,
    relative hrefs resolved against the page's directory, ``/``-prefixed
    against the root, percent-decoded retry (W247's law that an HTTP server
    decodes before hitting the filesystem), and compared as root-relative
    POSIX paths. External URLs compare on their full string.
  * Read-only apart from --md-out/--json-out. No network, no browser, no
    third-party parser, no wall clock: rows are sorted, so two runs are
    byte-identical.

Usage::

    python3 scripts/font_preload_coverage_cli.py
    python3 scripts/font_preload_coverage_cli.py --json
    python3 scripts/font_preload_coverage_cli.py --root site --md-out reports/x.md
    python3 scripts/font_preload_coverage_cli.py --strict-advisories
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import unquote

REPO = Path(__file__).resolve().parent.parent
OUT_SCHEMA = "l3-portfolio/font-preload-coverage/v1"
DEFAULT_ROOT = "site"

_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
_LINK_RE = re.compile(r"<link\b[^>]*>", re.I)
_STYLE_RE = re.compile(r"<style\b[^>]*>(.*?)</style\s*>", re.I | re.S)
_ATTR_RE = re.compile(
    r"""([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""")
_FONT_FACE_RE = re.compile(r"@font-face\b", re.I)
_URL_RE = re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*?))\s*\)""", re.I)
_LOCAL_RE = re.compile(r"""local\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*?))\s*\)""",
                       re.I)
_IMPORT_RE = re.compile(r"""@import\b[^;]*?"""
                        r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*?))\s*\)""",
                        re.I | re.S)
_FONT_MIME_RE = re.compile(r"^font/[a-z0-9.+-]+$", re.I)
_SKIP_PREFIXES: Tuple[Tuple[str, str], ...] = (
    ("data:", "data"),
    ("mailto:", "mailto"),
    ("tel:", "tel"),
    ("javascript:", "javascript"),
    ("http://", "http"),
    ("https://", "https"),
    ("//", "protocol-relative"),
)


def _rel(p: Path, base: Path) -> str:
    try:
        return p.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def _attrs(tag: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in _ATTR_RE.finditer(tag):
        key = m.group(1).lower()
        val = m.group(2)
        if val is None:
            val = m.group(3) if m.group(3) is not None else (m.group(4) or "")
        out.setdefault(key, val)
    return out


def _has_attr(tag: str, name: str) -> bool:
    """True for a valueless attribute (``crossorigin`` with no ``=``)."""
    return re.search(r"(?<![\w-])%s(?=[\s/>])" % re.escape(name), tag,
                     re.I) is not None


def strip_html_comments(text: str) -> str:
    return _HTML_COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def is_external(value: str) -> bool:
    low = value.strip().lower()
    return any(low.startswith(p) for p, _ in _SKIP_PREFIXES)


def strip_suffix(value: str) -> str:
    v = value.strip()
    if "#" in v:
        v = v.split("#", 1)[0]
    if "?" in v:
        v = v.split("?", 1)[0]
    return v


def resolve_local(value: str, page: Path, root: Path) -> Optional[Path]:
    """Filesystem target for a local href, or None (escapes root / absent)."""
    part = strip_suffix(value)
    if not part:
        return None
    for cand in (part, unquote(part)):
        if not cand:
            continue
        base = root if cand.startswith("/") else page.parent
        try:
            target = (base / cand.lstrip("/")).resolve()
        except (OSError, ValueError):
            continue
        try:
            target.relative_to(root.resolve())
        except ValueError:
            continue
        if target.is_dir():
            target = target / "index.html"
        if target.is_file():
            return target
    return None


def local_key(value: str, origin: Path, root: Path) -> Optional[str]:
    """Root-relative POSIX key for a local URL, computed LEXICALLY.

    The key must not depend on the file existing: a font URL and its preload
    have to join even when the asset is missing, otherwise a single missing
    file would break the join and report a phantom F1 on top of the real F5.
    ``resolve()`` is non-strict, so a non-existent path still normalises.
    Returns None when the URL escapes the root (a deployment break, not a
    joinable target).
    """
    part = strip_suffix(value)
    if not part:
        return None
    for cand in (part, unquote(part)):
        if not cand:
            continue
        base = root if cand.startswith("/") else origin.parent
        try:
            target = (base / cand.lstrip("/")).resolve()
            rel = target.relative_to(root.resolve())
        except (OSError, ValueError):
            continue
        return rel.as_posix()
    return None


def normalise_url(value: str, origin: Path, root: Path) -> Tuple[str, str, bool]:
    """``(kind, key, exists)``.

    kind is ``local`` / ``external`` / ``skip`` / ``escaped``. Local keys are
    root-relative POSIX paths; external keys are the URL with query/fragment
    stripped, so an external face and an external preload still join. ``exists``
    is True only for a local URL whose target is a real file under the root —
    it drives F5 and never the join.
    """
    v = value.strip()
    if not v:
        return "skip", "", False
    if v.lower().startswith("data:"):
        return "skip", v, False
    if is_external(v):
        return "external", strip_suffix(v), False
    key = local_key(v, origin, root)
    if key is None:
        return "escaped", strip_suffix(v), False
    target = root / key
    return "local", key, target.is_file()


def extract_links(text: str):
    """Yield ``(line, tag, attrs, has_crossorigin)`` for every ``<link>``."""
    stripped = strip_html_comments(text)
    for m in _LINK_RE.finditer(stripped):
        tag = m.group(0)
        line = stripped.count("\n", 0, m.start()) + 1
        yield line, tag, _attrs(tag), _has_attr(tag, "crossorigin")


def inline_styles(text: str) -> List[Tuple[int, str]]:
    out = []
    stripped = strip_html_comments(text)
    for m in _STYLE_RE.finditer(stripped):
        line = stripped.count("\n", 0, m.start()) + 1
        out.append((line, m.group(1)))
    return out


def font_face_blocks(css: str) -> List[str]:
    """Every ``@font-face`` block body, by brace matching."""
    css = _CSS_COMMENT_RE.sub("", css)
    blocks: List[str] = []
    for m in _FONT_FACE_RE.finditer(css):
        i = css.find("{", m.end())
        if i < 0:
            continue
        depth = 0
        for j in range(i, len(css)):
            ch = css[j]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    blocks.append(css[i + 1:j])
                    break
        else:
            blocks.append(css[i + 1:])
    return blocks


def face_sources(block: str):
    """``(urls, local_names)`` declared by one ``@font-face`` body."""
    urls: List[str] = []
    for m in _URL_RE.finditer(block):
        raw = m.group(1)
        if raw is None:
            raw = m.group(2) if m.group(2) is not None else (m.group(3) or "")
        raw = raw.strip()
        if raw:
            urls.append(raw)
    locals_: List[str] = []
    for m in _LOCAL_RE.finditer(block):
        raw = m.group(1)
        if raw is None:
            raw = m.group(2) if m.group(2) is not None else (m.group(3) or "")
        raw = raw.strip()
        if raw:
            locals_.append(raw)
    return urls, locals_


def css_imports(css: str) -> List[str]:
    css = _CSS_COMMENT_RE.sub("", css)
    out: List[str] = []
    for m in _IMPORT_RE.finditer(css):
        raw = m.group(1)
        if raw is None:
            raw = m.group(2) if m.group(2) is not None else (m.group(3) or "")
        raw = raw.strip()
        if raw:
            out.append(raw)
    return out


def collect_page_css(page: Path, root: Path, text: str):
    """Reachable CSS text for one page: inline blocks + linked sheets + one
    level of ``@import``. Returns ``(sources, unresolved_sheets)`` where each
    source is ``(label, css_text)``."""
    # (label, css_text, origin_path): a url() inside a stylesheet resolves
    # against THAT stylesheet's directory (CSS spec), not the page's — while a
    # preload href in the HTML resolves against the page.
    sources: List[Tuple[str, str, Path]] = [
        ("inline@%d" % line, css, page) for line, css in inline_styles(text)]
    unresolved = 0
    seen: Set[Path] = set()
    queue: List[Tuple[Path, int]] = []
    for _line, _tag, attrs, _xo in extract_links(text):
        rel = attrs.get("rel", "").lower().split()
        if "stylesheet" not in rel:
            continue
        href = attrs.get("href", "").strip()
        if not href or is_external(href):
            continue
        target = resolve_local(href, page, root)
        if target is None or target.suffix.lower() != ".css":
            unresolved += 1
            continue
        queue.append((target, 0))
    while queue:
        target, depth = queue.pop(0)
        if target in seen or depth > 1:
            continue
        seen.add(target)
        try:
            css = target.read_text(encoding="utf-8", errors="replace")
        except OSError:
            unresolved += 1
            continue
        label = _rel(target, root)
        sources.append((label, css, target))
        if depth < 1:
            for href in css_imports(css):
                if is_external(href):
                    continue
                nxt = resolve_local(href, target, root)
                if nxt is not None and nxt.suffix.lower() == ".css":
                    queue.append((nxt, depth + 1))
                else:
                    unresolved += 1
    return sources, unresolved


def audit_page(page: Path, root: Path) -> Dict:
    """Preload <-> @font-face coverage for one HTML page."""
    page_rel = _rel(page, root)
    text = page.read_text(encoding="utf-8", errors="replace")
    sources, unresolved_sheets = collect_page_css(page, root, text)

    faces: List[Dict] = []
    for label, css, origin in sources:
        for block in font_face_blocks(css):
            urls, locals_ = face_sources(block)
            for u in urls:
                kind, key, exists = normalise_url(u, origin, root)
                faces.append({"source": label, "kind": kind, "key": key,
                              "raw": u, "exists": exists})
            for name in locals_:
                faces.append({"source": label, "kind": "local-name",
                              "key": name, "raw": name})

    preloads: List[Dict] = []
    as_font_absent = 0
    for line, tag, attrs, has_xo in extract_links(text):
        rel_tokens = attrs.get("rel", "").lower().split()
        if "preload" not in rel_tokens:
            continue
        as_value = attrs.get("as", "").strip().lower()
        href = attrs.get("href", "").strip()
        if as_value != "font":
            as_font_absent += 1
            continue
        kind, key, exists = normalise_url(href, page, root)
        preloads.append({
            "line": line,
            "href": href,
            "kind": kind,
            "key": key,
            "exists": exists,
            "type": attrs.get("type", "").strip(),
            "crossorigin": has_xo,
        })

    face_keys = {(f["kind"], f["key"]) for f in faces
                 if f["kind"] in ("local", "external")}
    preload_keys = {(p["kind"], p["key"]) for p in preloads
                    if p["kind"] in ("local", "external")}
    # an escaped URL joins nothing: it is a deployment break (W247 L2 owns the
    # law), reported here as F5 only.

    findings: List[Dict[str, str]] = []
    advisories: List[Dict[str, str]] = []
    for p in preloads:
        if p["kind"] == "local" and not p["exists"]:
            findings.append({
                "rule": "F5 preload_unresolved", "page": page_rel,
                "detail": "line %d href %s resolves to no file under the root"
                          % (p["line"], p["href"]),
            })
        if p["kind"] == "escaped":
            findings.append({
                "rule": "F5 preload_unresolved", "page": page_rel,
                "detail": "line %d href %s leaves the audited root"
                          % (p["line"], p["href"]),
            })
        if (p["kind"], p["key"]) not in face_keys:
            findings.append({
                "rule": "F1 preload_without_face", "page": page_rel,
                "detail": "line %d preloads %s but no reachable @font-face "
                          "declares it" % (p["line"], p["href"]),
            })
        if not p["crossorigin"]:
            findings.append({
                "rule": "F3 crossorigin_missing", "page": page_rel,
                "detail": "line %d %s has no crossorigin attribute; the "
                          "preload is discarded and the font is fetched twice"
                          % (p["line"], p["href"]),
            })
        if p["type"] and not _FONT_MIME_RE.match(p["type"]):
            findings.append({
                "rule": "F4 type_mismatch", "page": page_rel,
                "detail": "line %d type=%s is not a font/* MIME type"
                          % (p["line"], p["type"]),
            })
        if p["kind"] == "external":
            advisories.append({
                "rule": "A3 external_font_ref", "page": page_rel,
                "detail": "font preload on a non-local origin: %s" % p["href"],
            })
    for key in sorted(face_keys - preload_keys):
        kind, k = key
        if kind == "external":
            advisories.append({
                "rule": "A3 external_font_ref", "page": page_rel,
                "detail": "@font-face src on a non-local origin: %s" % k,
            })
            continue
        advisories.append({
            "rule": "F2 face_without_preload", "page": page_rel,
            "detail": "@font-face src %s has no as=font preload on this page"
                      % k,
        })
    if as_font_absent:
        advisories.append({
            "rule": "A1 as_font_absent", "page": page_rel,
            "detail": "%d rel=preload tag(s) with as!=font (not font "
                      "preloads)" % as_font_absent,
        })
    # A2 is NOT emitted per page: a page with no faces and no preloads is the
    # corpus steady state, and 89 identical rows would bury the rows that
    # carry information. The per-page fact stays in ``web_fonts`` and the
    # aggregate row is built in main().
    return {
        "page": page_rel,
        "css_sources": [label for label, _css, _origin in sources],
        "unresolved_stylesheets": unresolved_sheets,
        "faces": faces,
        "preloads": preloads,
        "non_font_preloads": as_font_absent,
        "web_fonts": bool(faces or preloads),
        "findings": findings,
        "advisories": advisories,
    }


def select_pages(root: Path) -> List[Path]:
    return sorted(p for p in root.rglob("*.html") if p.is_file())


def render_md(payload: Dict) -> str:
    c = payload["census"]
    out: List[str] = []
    out.append("# Font preload coverage audit\n")
    out.append("Schema `%s` · root `%s`\n"
               % (payload["schema"], payload["root"]))
    out.append("## Census\n")
    out.append("| metric | value |")
    out.append("|---|---|")
    out.append("| pages | %d |" % c["pages"])
    out.append("| pages with @font-face | %d |" % c["pages_with_faces"])
    out.append("| @font-face src URLs | %d |" % c["face_urls"])
    out.append("| @font-face local() names | %d |" % c["face_local_names"])
    out.append("| font preloads | %d |" % c["font_preloads"])
    out.append("| non-font preloads | %d |" % c["non_font_preloads"])
    out.append("| pages without web fonts | %d |"
               % c["pages_without_web_fonts"])
    out.append("| unresolved stylesheets | %d |" % c["unresolved_stylesheets"])
    out.append("| findings | %d |" % c["findings"])
    out.append("| advisories | %d |" % c["advisories"])
    out.append("")
    out.append("## Pages with font faces or preloads\n")
    rows = [r for r in payload["pages"]
            if r["faces"] or r["preloads"]]
    if rows:
        out.append("| page | faces | preloads | findings | advisories |")
        out.append("|---|---|---|---|---|")
        for r in rows:
            out.append("| `%s` | %d | %d | %d | %d |"
                       % (r["page"], len(r["faces"]), len(r["preloads"]),
                          len(r["findings"]), len(r["advisories"])))
    else:
        out.append("None — no page in the corpus declares an `@font-face` or "
                   "preloads a font.")
    out.append("")
    out.append("## Findings\n")
    if payload["findings"]:
        for f in payload["findings"]:
            out.append("* **%s** `%s` — %s"
                       % (f["rule"], f["page"], f["detail"]))
    else:
        out.append("None.")
    out.append("")
    out.append("## Advisories\n")
    if payload["advisories"]:
        for f in payload["advisories"]:
            out.append("* **%s** `%s` — %s"
                       % (f["rule"], f["page"], f["detail"]))
    else:
        out.append("None.")
    out.append("")
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--root", default=DEFAULT_ROOT,
                    help="directory swept for *.html (default: site)")
    ap.add_argument("--page", action="append", dest="pages", default=[],
                    help="explicit HTML file (repeatable)")
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)

    repo = Path(args.repo)
    if not repo.is_dir():
        print("INPUT-LAW: repo root is not a directory: %s" % repo,
              file=sys.stderr)
        return 2
    root = Path(args.root)
    if not root.is_absolute():
        root = repo / root
    if not root.is_dir():
        print("INPUT-LAW: --root is not a directory: %s" % root,
              file=sys.stderr)
        return 2
    if args.pages:
        files = []
        for s in args.pages:
            p = Path(s)
            if not p.is_absolute():
                p = root / s
            if not p.is_file():
                print("INPUT-LAW: --page is not a file: %s" % s,
                      file=sys.stderr)
                return 2
            files.append(p)
        files.sort()
    else:
        files = select_pages(root)
    if not files:
        print("INPUT-LAW: zero HTML pages selected under %s" % root,
              file=sys.stderr)
        return 2

    rows = [audit_page(p, root) for p in files]
    rows.sort(key=lambda r: r["page"])
    findings: List[Dict[str, str]] = []
    advisories: List[Dict[str, str]] = []
    for r in rows:
        findings.extend(r["findings"])
        advisories.extend(r["advisories"])
    no_web = [r["page"] for r in rows if not r["web_fonts"]]
    if no_web:
        advisories.append({
            "rule": "A2 no_web_fonts", "page": "-",
            "detail": "%d page(s) declare no @font-face and preload no font "
                      "(first: %s)" % (len(no_web), no_web[0]),
        })
    findings.sort(key=lambda f: (f["rule"], f["page"], f["detail"]))
    advisories.sort(key=lambda f: (f["rule"], f["page"], f["detail"]))

    payload = {
        "schema": OUT_SCHEMA,
        "root": _rel(root, repo),
        "census": {
            "pages": len(rows),
            "pages_with_faces": sum(1 for r in rows if r["faces"]),
            "face_urls": sum(1 for r in rows for f in r["faces"]
                             if f["kind"] in ("local", "external")),
            "face_local_names": sum(1 for r in rows for f in r["faces"]
                                    if f["kind"] == "local-name"),
            "font_preloads": sum(len(r["preloads"]) for r in rows),
            "pages_without_web_fonts": len(no_web),
            "non_font_preloads": sum(r["non_font_preloads"] for r in rows),
            "unresolved_stylesheets": sum(r["unresolved_stylesheets"]
                                          for r in rows),
            "findings": len(findings),
            "advisories": len(advisories),
        },
        "pages": rows,
        "findings": findings,
        "advisories": advisories,
    }
    md = render_md(payload)
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=True))
    else:
        sys.stdout.write(md)
    if findings:
        return 1
    if advisories and args.strict_advisories:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
