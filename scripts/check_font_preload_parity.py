#!/usr/bin/env python3
"""check_font_preload_parity.py — @font-face <-> font-file parity auditor (W203).

Read-only, stdlib-only, offline, deterministic (no clock, no mtime; findings
sorted by file -> line -> law; JSON emitted with ``sort_keys=True``). Walks
every ``*.css`` under ``--root`` RECURSIVELY PLUS every inline ``<style>``
block of every ``*.html``, parses each ``@font-face`` rule the way CSS Font
Loading Level 3 says a UA must, and cross-checks it against the files that
actually exist on disk and against its sibling faces:

  E1 url_missing          (error)   the (first) ``src`` url() token resolves
        LOCAL (relative path, or absolute path that stays inside the root)
        and no file exists at that resolved path. An unresolvable font URL
        silently degrades to the fallback stack at paint time — bytes never
        arrive, the block is dead weight forever.
  E2 family_format_mismatch (error) the face declares exactly ONE format()
        hint but the src url() carries a different file extension
        (``format("woff2")`` on ``…x.woff``). The format() hint is a FILTER:
        browsers that do not support the hinted format skip the entire src
        list member; a wrong hint means every modern browser skips the only
        source (or an old browser downloads bytes it cannot decode).
  F1 external_source      (shadow/advisory)  a src url that points at another
        ORIGIN (``https://…``). Owned by
        ``scripts/check_third_party_origins.py`` — counted in census
        ``external_src_faces_w_third_party`` and emitted as an advisory ONLY
        under ``--strict-advisories``; never re-judged (W163 discipline).
  F2 preload_without_face (shadow/advisory) the same url referenced by a
        ``<link rel="preload" as="font">`` on some page while NO face in the
        corpus declares it. Owned by ``scripts/font_preload_coverage_cli.py``
        (W266 F1, per-page join). Census
        ``preload_orphans_w266_f1``.
  A1 unicode_range_overlap (advisory)  two faces of the SAME family+style
        declare intersecting ``unicode-range`` values. CSS says when two
        declared faces overlap, the LAST declaration wins for the shared
        codepoints, so the earlier face never downloads for those
        characters — usually unintended subsetting collision (e.g. a Latin
        subset and a "full" copy both claiming U+0041).
  A2 family_descriptor_mismatch (advisory) a face is the only member of a
        family yet declares a non-default ``font-weight``/``font-style`` —
        nothing can select it via ``font:``/``font-weight:`` (a face at
        ``font-weight: 700`` alone in a family will never serve normal text).

WHY THIS TOOL EXISTS (incumbents read first, all stay in force):
  * ``scripts/font_preload_coverage_cli.py`` (W266) owns the PER-PAGE join
    between ``<link rel=preload as=font>`` tags and reachable ``@font-face``
    blocks (F1 face-less preload, F5 unresolvable preload, F3 crossorigin,
    F4 type). It never audits face-to-face relationships, never checks a
    face's own src against the disk, never reads format() hints against the
    extension, and never compares unicode-ranges. 0 preloads exist in the
    live corpus today, so its join axis has nothing to join.
  * ``scripts/check_css_dupes.py`` D2 SKIPS ``@font-face`` bodies entirely
    (leaf blocks) — face content parity was measured by nobody.
  * ``reports/webfont-hints-audit.json`` / ``font-subset-budget-audit.json``
    are SNAPSHOT reports (W126/W138/W158/W159 lineage) whose producing
    scripts predate this repo layout; they judge font-display policy and
    byte budgets, not url-existence or range parity.
  * ``scripts/check_third_party_origins.py`` owns external-origin POLICY.
    This CLI counts externals as census F1 shadow only.
  THIS CLI owns the INSIDE-the-stylesheet parity axis: declaration <-> disk,
  declaration <-> its own format hint, and face <-> face within a family.

GUIDANCE (cited, live-checked 2026-12-26 via search_hub):
  * MDN @font-face: a font resource URL that fails to load makes the whole
    face fall back to the next family silently — no console error in most
    engines ("If the font fails to load…"). developer.mozilla.org/en-US/docs/Web/CSS/@font-face
  * CSS Font Loading Level 3: ``src`` is an ordered list; UA tries entries
    in order, using ``format()`` as a HINT to skip unsupported sources —
    a wrong hint inverts the skip. w3.org/TR/css-font-loading-3/
  * ``unicode-range``: "The face is used only for characters in the range;
    overlapping ranges resolved by cascade order (later wins)".
    css-tricks.com/almanac/properties/u/unicode-range/ and the sitepoint
    unicode-range screencast (search_hub web result, 2026-12-26).
  * web.dev (self-hosted font best practice): preload the EXACT resolved
    url the @font-face src will fetch — a preload whose path does not match
    the src path is a guaranteed double download.

QUIRKS pinned by the tests:
  * url() syntax: quotes optional, ``url`` case-insensitive, inner whitespace
    legal (``URL( "a.woff2" )``). Multiple src entries split on commas; the
    FIRST url() decides E1/E2; later local() entries never do.
  * ``local("…")`` sources are on-disk-installed fonts — exempt from E1.
  * Absolute paths starting with ``/`` resolve against ``--root``; if the
    resolved path escapes the root it is NOT judged (census
    ``out_of_root_abs_urls``) — an unknown mount must not fabricate errors.
  * Data URIs, protocol-relative URLs and any scheme (http/https//) are
    external: counted, never E1.
  * ``@font-face`` bodies inside ``@media``/``@supports`` blocks ARE parsed
    (cascade still applies); a face body never nests.
  * CSS comments /* */ stripped BEFORE parsing, newlines preserved so line
    numbers stay true (W176 convention).
  * descriptors are case-insensitive; values are; unicode-range hex is not
    (U+0041 == U+0041; the parser lower-cases).
  * An EMPTY or unparseable ``src`` raises no E1 (nothing to resolve).

rc semantics: 0 clean, 1 findings (errors, or advisories with
``--strict-advisories``), 2 InputLaw (root missing, --top < 1), 3 SFW refusal
(shared ``BANNED_SFW_TOKENS`` from ``check_srcset_width_audit``, word-boundary
match; offending page names reported, text never echoed). ``site/page.html``
is NEVER READ (hard-excluded at walk time, per standing directive).

Usage:
    python3 scripts/check_font_preload_parity.py --root site \
        --json reports/W203-FONT-PRELOAD-PARITY-2026-12-26.json \
        --md   reports/W203-FONT-PRELOAD-PARITY-2026-12-26.md
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from check_srcset_width_audit import BANNED_SFW_TOKENS  # noqa: E402

SCHEMA = "l3-portfolio/font-face-parity/v1"
DEFAULT_ROOT = str(HERE.parent / "site")
EXCLUDED_NAME = "page.html"  # owner directive: never read

ERROR_LAWS = ("E1", "E2")
ALL_LAWS = ("E1", "E2", "F1", "F2", "A1", "A2")

_WORD_RE = re.compile(r"[a-z]+")

# ---------------------------------------------------------------------------
# SFW gate (shared list, word-boundary match, token never echoed)
# ---------------------------------------------------------------------------

def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


# ---------------------------------------------------------------------------
# CSS lexing helpers
# ---------------------------------------------------------------------------

_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)


def strip_comments(text: str) -> str:
    """Blank comments but keep every newline so line numbers stay true."""
    def _b(m: re.Match) -> str:
        return re.sub(r"[^\n]", " ", m.group(0))
    return _COMMENT_RE.sub(_b, text)


def split_top_level(body: str, sep: str = ";") -> List[str]:
    """Split on `sep` outside {} AND () at depth 0, quote-aware; keep order.
    Paren awareness is load-bearing: src:url(data:font/woff2;base64,AAA)
    contains a ';' INSIDE url() and local("x"),url(y) a comma — a
    brace-only split shreds both values."""
    parts, depth, cur, q = [], 0, [], ""
    for ch in body:
        if q:
            cur.append(ch)
            if ch == q:
                q = ""
            continue
        if ch in "\"'":
            q = ch
            cur.append(ch)
            continue
        if ch in "{(":
            depth += 1
        elif ch in "})":
            depth -= 1
        if ch == sep and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return parts


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


_URL_RE = re.compile(r"""url\(\s*(?P<q>["']?)(?P<u>.*?)(?P=q)\s*\)""", re.I)
_LOCAL_RE = re.compile(r"""local\(\s*(?P<q>["']?)(?P<n>.*?)(?P=q)\s*\)""", re.I)
_FORMAT_RE = re.compile(r"""format\(\s*(?P<q>["']?)(?P<f>.*?)(?P=q)\s*\)""", re.I)


def src_first_entry(src_val: str) -> str:
    """First comma-separated src list member that carries a url() — the
    entry that decides E1/E2. local() ahead of it is legal fallback order
    (MDN @font-face src) and must not exempt a dead url from E1, and must
    not be judged as a file either."""
    for piece in split_top_level(src_val, ","):
        if piece.strip() and _URL_RE.search(piece):
            return piece.strip()
    return ""


def classify_url(u: str) -> str:
    if not u:
        return "empty"
    low = u.lower()
    if low.startswith("data:"):
        return "data"
    if re.match(r"^[a-z][a-z0-9+.-]*:", low) or low.startswith("//"):
        return "external"
    return "local"


def ext_of(u: str) -> str:
    """File extension of a (possibly query-suffixed) path, lower-case, '' ok."""
    path = u.split("?", 1)[0].split("#", 1)[0]
    base = path.rsplit("/", 1)[-1]
    if "." not in base:
        return ""
    return base.rsplit(".", 1)[-1].lower()


FONT_EXTS = {"woff": "woff", "woff2": "woff2", "ttf": "truetype",
             "otf": "opentype", "eot": "embedded-opentype"}
FMT_ALIASES = {"truetype": "ttf", "opentype": "otf", "truetype-aat": "ttf",
               "embedded-opentype": "eot", "woff": "woff", "woff2": "woff2",
               "svg": "svg", "svg2": "svg"}


def fmt_matches_ext(fmt: str, ext: str) -> bool:
    return FMT_ALIASES.get(fmt.lower(), fmt.lower()) == ext.lower()


# ---------------------------------------------------------------------------
# unicode-range parsing
# ---------------------------------------------------------------------------

_UR_PIECE_RE = re.compile(r"u\+\s*([0-9a-f?]{1,6})"
                          r"(?:\s*-\s*([0-9a-f]{1,6}))?", re.I)


def _expand(tok: str, fill: str) -> Tuple[int, int]:
    """'4??' -> (0x400, 0x4FF) with fill '0'/'F'; '41' -> (0x41, 0x41).
    A bare '??' token (no hex core) is the whole BMP+ range per spec."""
    wild = len(tok) - len(tok.rstrip("?"))
    core = tok.rstrip("?")
    if not core:
        return (0x0, 0x10FFFF) if fill == "F" else (0x0, 0x0)
    if not wild:
        v = int(core, 16)
        return (v, v)
    return (int(core + "0" * wild, 16), int(core + "F" * wild, 16))


def parse_ranges(val: str) -> List[Tuple[int, int]]:
    """[(lo,hi)] for a unicode-range descriptor. Spec forms: 'U+41',
    'U+41-5A', 'U+4??' (wildcards trailing); 'U+0-7F??' is NOT valid CSS
    (hyphenated ranges forbid '?') and the regex simply ignores its tail."""
    out: List[Tuple[int, int]] = []
    for m in _UR_PIECE_RE.finditer(val):
        lo_s, hi_s = m.group(1), m.group(2)
        lo, lo_hi = _expand(lo_s, "0")
        if hi_s is not None and "?" not in lo_s:
            out.append((lo, int(hi_s, 16)))
        else:
            out.append((lo, lo_hi))
    return out


def ranges_intersect(a: List[Tuple[int, int]], b: List[Tuple[int, int]]) -> Optional[Tuple[int, int]]:
    for alo, ahi in a:
        for blo, bhi in b:
            lo, hi = max(alo, blo), min(ahi, bhi)
            if lo <= hi:
                return (lo, hi)
    return None


def fmt_cp(cp: int) -> str:
    return f"U+{cp:04X}"


# ---------------------------------------------------------------------------
# @font-face extraction
# ---------------------------------------------------------------------------

_FACE_RE = re.compile(r"@font-face\s*\{", re.I)


class Face:
    __slots__ = ("file", "line", "family", "style", "weight", "range",
                 "range_raw", "src_raw", "url", "url_class", "fmt", "local",
                 "_srcpath")

    def key(self) -> Tuple[str, str, str]:
        return (self.family.lower(), self.style.lower(), self.weight.lower())


def read_faces(css_text: str, fname: str) -> List[Face]:
    """Parse every @font-face in a stylesheet or <style> block."""
    text = strip_comments(css_text)
    faces: List[Face] = []
    for m in _FACE_RE.finditer(text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
            i += 1
        body = text[m.end():i - 1]
        f = Face()
        f.file, f.line = fname, line_of(text, m.start())
        f.family = f.style = f.weight = ""
        f.range = f.range_raw = f.src_raw = ""
        f.url = f.url_class = f.fmt = f.local = ""
        for decl in split_top_level(body):
            if ":" not in decl:
                continue
            prop, _, val = decl.partition(":")
            prop = prop.strip().lower()
            val = val.strip()
            if prop == "font-family":
                f.family = val.strip("\"' ").strip()
            elif prop == "font-style":
                f.style = val.lower() or f.style
            elif prop == "font-weight":
                f.weight = val.lower() or f.weight
            elif prop == "unicode-range":
                f.range_raw = val
                f.range = parse_ranges(val)
            elif prop == "src":
                f.src_raw = val
        entry = src_first_entry(f.src_raw)
        um = _URL_RE.search(entry)
        if um:
            f.url = um.group("u").strip()
            f.url_class = classify_url(f.url)
            fm = _FORMAT_RE.search(entry)
            if fm:
                f.fmt = fm.group("f").strip()
        lm = _LOCAL_RE.search(entry)
        if lm:
            f.local = lm.group("n").strip()
        if f.src_raw or f.family:
            faces.append(f)
    return faces


# ---------------------------------------------------------------------------
# HTML <style> block + preload harvesting
# ---------------------------------------------------------------------------

_STYLE_RE = re.compile(r"<style\b[^>]*>(.*?)</style\s*>", re.I | re.S)
_LINK_RE = re.compile(r"<link\b[^>]*>", re.I)
_ATTR_RE = re.compile(r"""(?P<k>[a-zA-Z-]+)\s*=\s*(?:"(?P<d>[^"]*)"|'(?P<s>[^']*)'|(?P<n>[^\s"'<>`]+))""")


def style_blocks(html: str) -> List[Tuple[int, str]]:
    """[(start_line, inner_text)] for each inline <style> block."""
    out = []
    for m in _STYLE_RE.finditer(html):
        out.append((line_of(html, m.start()), m.group(1)))
    return out


def harvest_preloads(html: str) -> List[Tuple[int, str, bool]]:
    """[(line, href, is_font)] for every <link rel=preload>. A preload tag
    without href is ignored. as= defaults per spec to nothing -> non-font."""
    out = []
    for m in _LINK_RE.finditer(html):
        tag = m.group(0)
        attrs = {a.group("k").lower(): (a.group("d") if a.group("d") is not None
                                        else a.group("s") if a.group("s") is not None
                                        else a.group("n"))
                 for a in _ATTR_RE.finditer(tag)}
        if attrs.get("rel", "").lower() != "preload":
            continue
        href = attrs.get("href", "").strip()
        if not href:
            continue
        is_font = attrs.get("as", "").lower() == "font"
        out.append((line_of(html, m.start()), href, is_font))
    return out


# ---------------------------------------------------------------------------
# resolution against disk
# ---------------------------------------------------------------------------

def resolve_local(url: str, src_file: Path, root: Path) -> Tuple[Optional[Path], bool]:
    """(path_or_None, escaped_root). Relative urls resolve against the
    stylesheet's directory; '/'-absolute against root. Escapes -> no judge."""
    if url.startswith("/"):
        p = (root / url.lstrip("/")).resolve()
    else:
        p = (src_file.parent / url).resolve()
    try:
        inside = p == root.resolve() or root.resolve() in p.parents
    except OSError:
        inside = False
    if not inside:
        return None, True
    return p, False


# ---------------------------------------------------------------------------
# audit
# ---------------------------------------------------------------------------

def audit(root: Path, strict: bool = False) -> Dict[str, Any]:
    root = root.resolve()
    css_files = sorted(p for p in root.rglob("*.css") if p.is_file())
    html_files = sorted(p for p in root.rglob("*.html")
                        if p.is_file() and p.name != EXCLUDED_NAME)

    sfw_pages: List[str] = []
    faces: List[Face] = []
    preloads: List[Tuple[str, int, str, bool]] = []  # page,line,href,is_font
    styles_with_faces = 0
    parse_note: List[str] = []

    for cf in css_files:
        try:
            text = cf.read_text(encoding="utf-8", errors="replace")
        except OSError as e:                       # unreadable -> note, skip
            parse_note.append(f"{cf.name}: {type(e).__name__}")
            continue
        rel = str(cf.relative_to(root))
        tok = sfw_scan(text)
        if tok:
            sfw_pages.append(rel)
            continue
        fs = read_faces(text, rel)
        for f in fs:
            f_src_file = cf
            faces.append(f)
            f._srcpath = f_src_file  # type: ignore[attr-defined]
        if fs:
            styles_with_faces += 1

    for hf in html_files:
        try:
            text = hf.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            parse_note.append(f"{hf.name}: {type(e).__name__}")
            continue
        rel = str(hf.relative_to(root))
        tok = sfw_scan(text)
        if tok:
            sfw_pages.append(rel)
            continue
        for off, block in style_blocks(text):
            fs = read_faces(block, rel)
            for f in fs:
                f.line += off - 1
                f._srcpath = hf  # type: ignore[attr-defined]
                faces.append(f)
            if fs:
                styles_with_faces += 1
        for ln, href, is_font in harvest_preloads(text):
            preloads.append((rel, ln, href, is_font))

    findings: List[Dict[str, Any]] = []
    census = {
        "css_files_scanned": len(css_files),
        "html_files_scanned": len(html_files),
        "font_faces_total": len(faces),
        "styles_with_faces": styles_with_faces,
        "faces_local_src": 0, "faces_local_src_missing": 0,
        "faces_local_only_src": 0, "faces_no_src": 0,
        "faces_external_src": 0, "faces_data_src": 0,
        "out_of_root_abs_urls": 0,
        "faces_with_unicode_range": 0,
        "faces_with_format_hint": 0,
        "preload_tags_total": 0, "preload_font_tags": 0,
        "families": 0,
    }

    # src/disk join -----------------------------------------------------
    declared_local: set = set()
    for f in faces:
        if f.range:
            census["faces_with_unicode_range"] += 1
        entry_fmt = bool(f.fmt)
        if entry_fmt:
            census["faces_with_format_hint"] += 1
        cls = f.url_class
        if cls == "local":
            census["faces_local_src"] += 1
            p, escaped = resolve_local(f.url, f._srcpath, root)  # type: ignore[attr-defined]
            if escaped:
                census["out_of_root_abs_urls"] += 1
            elif p is not None:
                declared_local.add(str(p.relative_to(root)))
                if not p.is_file():
                    census["faces_local_src_missing"] += 1
                    findings.append({
                        "law": "E1", "file": f.file, "line": f.line,
                        "family": f.family, "src": f.url,
                        "detail": (f"src url {f.url!r} resolves to "
                                   f"{str((p.relative_to(root)))!r} which "
                                   "does not exist on disk — the face "
                                   "silently falls back at paint time")})
                elif entry_fmt and ext_of(f.url) in FONT_EXTS:
                    want = FONT_EXTS[ext_of(f.url)]
                    if not fmt_matches_ext(f.fmt, ext_of(f.url)):
                        findings.append({
                            "law": "E2", "file": f.file, "line": f.line,
                            "family": f.family, "src": f.url,
                            "detail": (f"first src entry hints "
                                       f"format({f.fmt!r}) but the file ends "
                                       f".{ext_of(f.url)} (expected "
                                       f"format({want!r})) — browsers that "
                                       "skip the hinted format will skip the "
                                       "only source")})
        elif cls == "external":
            census["faces_external_src"] += 1
            findings.append({
                "law": "F1", "file": f.file, "line": f.line,
                "family": f.family, "src": f.url,
                "shadow_owner": "check_third_party_origins.py",
                "detail": "external-origin src counted, judged there "
                          "(census-only unless --strict-advisories)"})
        elif cls == "data":
            census["faces_data_src"] += 1
        else:  # empty / local-only / no url
            if _LOCAL_RE.search(f.src_raw):
                census["faces_local_only_src"] += 1
            elif not f.url and not f.src_raw:
                census["faces_no_src"] += 1

    # preload harvest + F2 shadow join ------------------------------------
    font_preload_hrefs = set()
    for page, ln, href, is_font in preloads:
        census["preload_tags_total"] += 1
        if not is_font:
            continue
        census["preload_font_tags"] += 1
        # W266 per-page join stays owner; we census corpus-wide orphans
        if classify_url(href) == "local":
            p2, escaped2 = resolve_local(href, root / page, root)
            if escaped2 or p2 is None:
                continue
            key = str(p2.relative_to(root))
            font_preload_hrefs.add(key)
            if key not in declared_local:
                findings.append({
                    "law": "F2", "file": page, "line": ln, "src": href,
                    "shadow_owner": "font_preload_coverage_cli.py",
                    "detail": "preloaded font url declared by no "
                              "@font-face src in the corpus — W266 F1 "
                              "per-page join owns the judgment "
                              "(census-only unless --strict-advisories)"})

    # family pairing -------------------------------------------------------
    fam_keys: Dict[str, Dict[Tuple[str, str, str], List[Face]]] = {}
    for f in faces:
        fam_keys.setdefault(f.family.lower(), {}).setdefault(f.key(), []).append(f)
    census["families"] = len(fam_keys)

    # A1 overlap within a family (same or default style/weight pairing) ---
    for _fam_low, bykey in fam_keys.items():
        for key, members in bykey.items():
            for i in range(len(members)):
                for j in range(i + 1, len(members)):
                    a, b = members[i], members[j]
                    if not (a.range and b.range):
                        continue
                    hit = ranges_intersect(a.range, b.range)
                    if hit:
                        findings.append({
                            "law": "A1", "file": b.file, "line": b.line,
                            "family": a.family,
                            "detail": (f"unicode-range {fmt_cp(hit[0])}"
                                       f"-{fmt_cp(hit[1])} shared with face "
                                       f"at {a.file}:{a.line}; the LATER "
                                       "declaration wins those codepoints "
                                       "and the earlier face never serves "
                                       "them (subsetting collision)")})

    # A2 lone non-default face --------------------------------------------
    DEFAULT_WEIGHTS = {"", "normal", "400"}
    DEFAULT_STYLES = {"", "normal"}
    for _fam_low, bykey in fam_keys.items():
        if len(bykey) > 1:
            continue
        (key, members), = bykey.items()
        fam_name = members[0].family
        for m in members:
            odd_w = m.weight not in DEFAULT_WEIGHTS
            odd_s = m.style not in DEFAULT_STYLES
            if odd_w or odd_s:
                why = " and ".join(
                    x for x in ((f"font-weight: {m.weight}" if odd_w else ""),
                                (f"font-style: {m.style}" if odd_s else "")) if x)
                findings.append({
                    "law": "A2", "file": m.file, "line": m.line,
                    "family": fam_name,
                    "detail": (f"only face of family {fam_name!r} declares "
                               f"{why}; normal text never selects it — the "
                               "family is invisible to default font-style "
                               "weight requests")})

    # census extras --------------------------------------------------------
    census["preload_orphans_w266_f1"] = sum(
        1 for x in findings if x["law"] == "F2")
    census["external_src_faces_w_third_party"] = sum(
        1 for x in findings if x["law"] == "F1")
    census["page_html_excluded"] = True

    errors = sum(1 for x in findings if x["law"] in ERROR_LAWS)
    adv = sum(1 for x in findings if x["law"] not in ERROR_LAWS)
    blocking = findings if strict else [x for x in findings
                                        if x["law"] in ERROR_LAWS]
    law_counts = {law: sum(1 for x in findings if x["law"] == law)
                  for law in ALL_LAWS}

    findings.sort(key=lambda x: (x["file"], x["line"], x["law"]))
    rc = 3 if sfw_pages else (1 if blocking else 0)
    return {
        "schema": SCHEMA,
        "rc": rc,
        "errors": errors,
        "advisories": adv,
        "law_counts": law_counts,
        "census": census,
        "findings": [x for x in findings if x["law"] in ERROR_LAWS],
        "advisory_findings": [x for x in findings
                              if x["law"] not in ERROR_LAWS],
        "sfw_pages": sorted(set(sfw_pages)),
        "parse_note": sorted(parse_note),
        "root": str(root),
    }


# ---------------------------------------------------------------------------
# render
# ---------------------------------------------------------------------------

def render_md(rep: Dict[str, Any], top: int) -> str:
    c = rep["census"]
    L: List[str] = []
    L.append("# W203 — @font-face <-> font-file parity audit")
    L.append("")
    L.append(f"schema: `{rep['schema']}`  rc: **{rep['rc']}**  "
             f"errors: {rep['errors']}  advisories: {rep['advisories']}")
    L.append("")
    L.append("| census | value |")
    L.append("|---|---|")
    for k in ("css_files_scanned", "html_files_scanned", "font_faces_total",
              "styles_with_faces", "families", "faces_local_src",
              "faces_local_src_missing", "faces_local_only_src", "faces_no_src",
              "faces_external_src", "faces_data_src", "out_of_root_abs_urls",
              "faces_with_unicode_range", "faces_with_format_hint",
              "preload_tags_total", "preload_font_tags",
              "preload_orphans_w266_f1",
              "external_src_faces_w_third_party"):
        L.append(f"| {k} | {c.get(k)} |")
    L.append("")
    L.append("## law counts")
    L.append("")
    L.append("| law | count |")
    L.append("|---|---|")
    for law in ALL_LAWS:
        L.append(f"| {law} | {rep['law_counts'][law]} |")
    L.append("")
    allf = rep["findings"] + rep["advisory_findings"]
    if allf:
        L.append(f"## findings (top {top})")
        L.append("")
        for x in allf[:top]:
            L.append(f"- **{x['law']}** `{x['file']}:{x['line']}` — "
                     f"{x['detail']}")
        L.append("")
    else:
        L.append("No findings.")
        L.append("")
    if rep["sfw_pages"]:
        L.append("## SFW refusals (rc 3)")
        L.append("")
        for p in rep["sfw_pages"]:
            L.append(f"- {p}")
    if rep["parse_note"]:
        L.append("## parse notes")
        L.append("")
        for p in rep["parse_note"]:
            L.append(f"- {p}")
    L.append("")
    L.append("Laws: E1 url_missing(error) E2 family_format_mismatch(error) "
             "F1 external_source(shadow third-party) "
             "F2 preload_without_face(shadow W266) "
             "A1 unicode_range_overlap A2 family_descriptor_mismatch.")
    L.append("")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="@font-face font-file parity audit (W203)")
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--json", dest="json_out", default=None)
    ap.add_argument("--md", dest="md_out", default=None)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"input law: --root {args.root!r} is not a directory",
              file=sys.stderr)
        return 2
    if args.top < 1:
        print("input law: --top must be >= 1", file=sys.stderr)
        return 2

    rep = audit(root, strict=args.strict_advisories)
    rc = rep["rc"]
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(rep, sort_keys=True, indent=1) + "\n",
            encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(rep, args.top),
                                     encoding="utf-8")
    if not args.quiet:
        c = rep["census"]
        print(f"font-parity {SCHEMA}: rc={rc} "
              f"css={c['css_files_scanned']} html={c['html_files_scanned']} "
              f"faces={c['font_faces_total']} "
              f"local_src={c['faces_local_src']} "
              f"missing={c['faces_local_src_missing']} "
              f"ext={c['faces_external_src']} "
              f"preload_font={c['preload_font_tags']} "
              f"errors={rep['errors']} advisories={rep['advisories']} "
              f"laws={rep['law_counts']}")
        if rc == 3:
            print("SFW refusal — files: " + ", ".join(rep["sfw_pages"]),
                  file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
