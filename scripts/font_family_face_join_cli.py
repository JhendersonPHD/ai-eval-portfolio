#!/usr/bin/env python3
r"""font_family_face_join_cli.py — mm2 W336: reference-vs-declaration JOIN for
font families: every name a stack asks the browser to load, checked against
every @font-face the tree actually declares (stdlib-only, offline, read-only
except --json-out/--md-out).

WHY A NEW TOOL (collision map grepped 2026-12-28 before writing):
  tools/check_font_family_stacks.py owns STACK COMPOSITION (G1 no generic,
    G2 unquoted multi-word, G3 stack length, G4 duplicate entry, A1 generic
    not last). It never builds a set of declared families; it cannot know
    `Inter` was deleted. It also reads only `font-family:` — the `font:`
    shorthand is invisible to its `_DECL_RE`, and `site/` ships it live
    (hallucination-frontier-lab.css:53).
  scripts/font_fallback_metric_cli.py (W330) owns the FACE side: font-display
    x metric overrides (F1 unbounded swap, F2 partial override, F3 no
    adjusted fallback, F4 invalid value). It tracks font-family only as the
    face's own name — never as a reference from elsewhere.
  check_font_preload_parity.py (W203) joins face srcs to DISK urls;
    font_glyph_coverage_cli.py (W325) owns the glyph axis; portfolio_font_
    swap_cli.py / check_webfont_hints.py grade display x preload hints.
  GREP PROOF: `declared_families|face_families` -> 0 hits in all six. Nobody
  answers: "a page asks for a font the tree never declares" (orphan
  reference) and "the tree ships a face no stack selects" (dead face).
  THAT JOIN IS OWNED HERE.

DOCS grounding (fetched 2026-12-28, cited):
  * MDN font shorthand (Web/CSS/font): formal grammar
    `[ <font-weight-absolute> || <font-stretch> || ... ] <font-size> [ /
    <line-height> ]? <font-family>#` — the family list is mandatory and last;
    omitted properties RESET to initial (font-family initial = UA default,
    not the stylesheet's body stack). A shorthand is a full font-family
    declaration for join purposes.
  * MDN generic font families / CSS Fonts 4: a quoted string is always a
    CUSTOM family name — `"sans-serif"` never matches the generic class.
  * MDN @font-face font-display: `auto` is UA-behaviour (Chrome/Firefox
    block-like ~3 s timeout); `block` = short block, infinite swap;
    during the block period the text renders in the FALLBACK font — with no
    generic in the stack that fallback is the UA default, not a chosen class.
  * MDN font-display + the `<system-font-family-name>` set
    (caption|icon|menu|message-box|small-caption|status-bar) — NOT in the
    stack tool's GENERIC list; here they are neither generics nor joinable
    webfonts (A2).

LAWS (rc 1 on any error; advisories bump rc under --strict-advisories):
  J1 orphan_reference    ERROR   a stack's PRIMARY (first) family is not the
        font-family of any @font-face in scope, is not a generic, is not in
        the KNOWN_SYSTEM_NAMES preinstalled list, and is not quoted-generic —
        i.e. the design references a webfont the tree never declares: the
        page silently renders in a fallback (or the UA default) because the
        font was deleted, renamed, or the stylesheet holding its face was
        dropped from the link order. G-laws cannot see this: they judge the
        stack alone.
  J2 dead_face           ADVISORY  a family declared by a `url()`-src face
        is never referenced (as any entry, in any font-family: or font:
        declaration) anywhere in scope: bytes ship for nobody.
  J3 foit_genericless    ERROR   the primary IS declared by a url()-src face
        whose effective font-display is absent/auto/block AND the referencing
        stack contains NO generic: during the block period (and after a
        failed download) text falls back past every named entry to the UA
        default — the worst pair of the two descriptors. F1 grades the face
        in isolation; J3 is the face x stack-tail join.
  A1 shorthand_blind     ADVISORY  scope contains `font:` shorthand stacks
        that a `font-family:`-only scanner (the incumbent tool) never reads;
        each such declaration is listed so its owner can be told. One
        advisory per file, not per line.
  A2 system_font_class   ADVISORY  primary is a CSS UI `<system-font-family-
        name>` (caption/icon/menu/...): renders in OS chrome font, never a
        webfont, and the join treats it as declared-but-not-needed.

JOIN NORMALIZATION: names compared case-folded, quotes stripped; a generic
or system name satisfies the reference; quoted generics never match the
generic class (CSS Fonts 4) but DO match a face declared with the same
quoted name, so they join like any custom name.

PARSING NOTES (deliberate, disclosed):
  * Comments blanked line-preserving (offsets stay exact); `<style>` chunks
    inside .html scanned with their real file offsets.
  * `font-family` INSIDE an @font-face block is a NAME DEFINITION, never a
    reference (same rule as the incumbent; ranges come from brace depth on
    string-masked text).
  * `font:` shorthand family list = substring after the first top-level `/`
    (line-height separator) or after the size token when no line-height;
    values containing `var(`/`calc(` are UNANALYZABLE (counted, never judged
    — fail-open like the incumbent's A2).
  * Duplicate descriptors: last wins. Faces in @media/@supports/@layer nest
    found at any depth. `src` with BOTH local() and url() counts as url().
  * Scope = every positional path / --root walk; an orphan whose face lives
    OUTSIDE scope is a scope artifact — the census prints `files_scanned`
    and the MD table says scope, never "the site".

EXIT CODES: 0 clean (advisory-only unless --strict-advisories)
  | 1 any J1/J3 error, or any advisory under --strict-advisories
  | 2 input law: no paths/roots, path not a file/dir, no CSS/HTML in scope,
    zero font-family AND zero @font-face declarations (vacuous run refused,
    W334 rule), bad knob (--max-examples < 1)
  | 3 boundary: protected tree (ZWork / Probate / mnt-backup) named in argv
    BEFORE any file I/O (path never echoed), or a raw RFC1918 quad in argv
    (full dotted-quad only — `10.5pt` must not trip it, W322 lesson).

SCHEMA: l3-portfolio/css-font-face-join/v1
Usage:
  python3 scripts/font_family_face_join_cli.py site/css --root site --json
  python3 scripts/font_family_face_join_cli.py site --md-out reports/join.md
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/css-font-face-join/v1"
TOOL = "font_family_face_join_cli.py"
ERROR_LAWS = ("J1", "J3")

PROTECTED_PREFIXES = (Path("/home/jonathon/ZWork"),
                      Path("/home/jonathon/Probate"),
                      Path("/mnt/backup"))

# Full dotted quad only — a bare `10.5pt` must not trip this (W322 lesson).
_LAN_RE = re.compile(
    r"(?<![\d.])(?:"
    r"10(?:\.\d{1,3}){3}"
    r"|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}"
    r")(?![\d.])")

CORE_GENERIC = frozenset(["serif", "sans-serif", "monospace", "cursive",
                          "fantasy"])
EXT_GENERIC = frozenset(["system-ui", "ui-serif", "ui-sans-serif",
                         "ui-monospace", "ui-rounded", "math", "emoji",
                         "fangsong"])
GENERIC = CORE_GENERIC | EXT_GENERIC
SYSTEM_UI_FONT = frozenset(["caption", "icon", "menu", "message-box",
                            "small-caption", "status-bar"])
CSS_WIDE = frozenset(["inherit", "initial", "unset", "revert", "revert-layer"])
FOIT_DISPLAY = frozenset({"auto", "block"})
KNOWN_SYSTEM_NAMES = frozenset([
    "arial", "arial black", "arial rounded mt bold", "blinkmacsystemfont",
    "-apple-system", "cabin", "cantarell", "comic sans ms", "consolas",
    "courier", "courier new", "dejavu sans", "dejavu sans mono",
    "dejavu serif", "fira mono", "fira sans", "franklin gothic medium",
    "garamond", "geneva", "helvetica", "helvetica neue", "impact",
    "liberation mono", "liberation sans", "liberation serif", "lucida grande",
    "lucida sans", "lucida sans unicode", "menlo", "monaco", "noto sans",
    "noto sans mono", "noto serif", "open sans", "optima", "palatino",
    "palatino linotype", "segoe ui", "sf pro", "sf pro display",
    "sf pro text", "tahoma", "times", "times new roman", "trebuchet ms",
    "ubuntu", "verdana",
])

_AT_RE = re.compile(r"@font-face\b", re.I)
_STYLE_RE = re.compile(r"<style\b[^>]*>(.*?)</style\s*>", re.I | re.S)
_FF_RE = re.compile(r"(?<![-\w])font-family[ \t]*:", re.I)
_SHORTHAND_RE = re.compile(r"(?<![-\w])font[ \t]*:", re.I)
_ATOM_RE = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|[^\s,]+')
_UNANALYZABLE_RE = re.compile(r"\b(?:var|calc|attr)\(", re.I)


class InputLaw(Exception):
    """rc 2 — invocation or input problem."""


class BoundaryLaw(Exception):
    """rc 3 — protected tree / LAN literal."""


def mask_comments(text: str) -> str:
    """Blank /* */ bodies, preserving length and newlines."""
    out = list(text)
    i, n = 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
        else:
            i += 1
    return "".join(out)


def mask_strings(text: str) -> str:
    """Blank the CONTENTS of quotes (kept), length preserved."""
    out = list(text)
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch in "\"'":
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == ch or text[j] == "\n":
                    break
                j += 1
            for k in range(i + 1, min(j, n)):
                if out[k] != "\n":
                    out[k] = " "
            i = min(j + 1, n)
        else:
            i += 1
    return "".join(out)


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def block_end(search: str, brace_at: int) -> int:
    """Index of the matching `}` for the `{` at brace_at, or -1."""
    depth, j = 0, brace_at
    while j < len(search):
        if search[j] == "{":
            depth += 1
        elif search[j] == "}":
            depth -= 1
            if depth == 0:
                return j
        j += 1
    return -1


def value_end(text: str, start: int) -> int:
    """End of a declaration value: first top-level ; } { or !."""
    depth = 0
    i = start
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        elif depth == 0 and (ch in ";}{" or ch == "!"):
            return i
        i += 1
    return n


def split_entries(value: str) -> List[Tuple[str, bool]]:
    """[(name, quoted)] top-level comma-split atoms; strings preserved."""
    out: List[Tuple[str, bool]] = []
    for chunk in re.split(r",(?![^(]*\))", value):
        chunk = chunk.strip()
        if not chunk:
            continue
        quoted = chunk[0] in "\"'"
        name = chunk.strip("\"'").strip()
        if name:
            out.append((name, quoted))
    return out


def norm(name: str) -> str:
    return name.strip().strip("\"'").casefold()


_LH_TOKEN_RE = re.compile(
    r"^(?:normal|[-+]?(?:\d+\.?\d*|\.\d+)"
    r"(?:%|rem|em|px|pt|pc|ex|ch|vh|vw|vi|vb)?)$", re.I)
_SIZE_TOKEN_RE = re.compile(
    r"^(?:[-+]?(?:\d+\.?\d*|\.\d+)"
    r"(?:%|rem|em|px|pt|pc|ex|ch|vh|vw|vi|vb)"
    r"|xx-small|x-small|small|medium|large|x-large|xx-large"
    r"|larger|smaller)$", re.I)


def family_part_of_shorthand(value: str) -> Optional[str]:
    """The `<font-family>#` tail of a font: shorthand, or None when the
    shape is not statically provable. MDN Web/CSS/font grammar: the family
    list is mandatory and LAST. With a line-height it follows the first
    top-level `/`; without one it starts after the first size token — a
    unit-bearing length or an absolute-size keyword. A bare number is a
    weight (`600`), never a size, so `600 0.78rem Inter` cannot be cut at
    the wrong token; the one-keyword system form (`font: caption`, MDN) is
    returned as the family list itself."""
    if not value.startswith(("-", "/")) and re.fullmatch(
            r"[A-Za-z-]+", value) and norm(value) in SYSTEM_UI_FONT:
        return value
    _head, sep, rest = value.partition("/")
    if sep:
        toks = rest.split(None, 1)
        if not toks or len(toks) == 1:
            return None                      # no family after line-height
        if _LH_TOKEN_RE.match(toks[0]):
            return toks[1]
        return rest                          # not a lh token: family list
    toks = value.split()
    for i, tok in enumerate(toks):
        if _SIZE_TOKEN_RE.match(tok):
            return " ".join(toks[i + 1:]) or None
    return None


# --------------------------------------------------------------------------
# parse
# --------------------------------------------------------------------------

def parse_file(path: str, text: str) -> Dict[str, Any]:
    """One stylesheet/HTML: faces, stacks, counters."""
    plain = mask_comments(text)
    search = mask_strings(plain)
    faces: List[Dict[str, Any]] = []
    face_ranges: List[Tuple[int, int]] = []
    for m in _AT_RE.finditer(search):
        b = search.find("{", m.end())
        if b < 0:
            continue
        e = block_end(search, b)
        if e < 0:
            continue
        face_ranges.append((b + 1, e))
        inner = plain[b + 1:e]
        descs: Dict[str, str] = {}
        depth, start = 0, 0
        for idx, ch in enumerate(inner):
            if ch in "([":
                depth += 1
            elif ch in ")]":
                depth = max(0, depth - 1)
            elif ch == ";" and depth == 0:
                _absorb_decl(descs, inner[start:idx])
                start = idx + 1
        if inner[start:].strip():
            _absorb_decl(descs, inner[start:])
        src = descs.get("src", "")
        src_search = mask_strings(src)
        has_url = "url(" in src_search.lower()
        has_local = "local(" in src_search.lower()
        family = descs.get("font-family", "")
        faces.append({
            "family": family.strip().strip("\"'"),
            "network": has_url or not has_local and bool(src.strip()),
            "local_only": has_local and not has_url,
            "display": (descs.get("font-display") or "").strip().lower(),
            "display_absent": "font-display" not in descs,
            "line": line_of(text, b),
        })

    def in_face(off: int) -> bool:
        return any(lo <= off < hi for lo, hi in face_ranges)

    stacks: List[Dict[str, Any]] = []
    counters = {"font_family_decls": 0, "font_shorthand_decls": 0,
                "unanalyzable": 0, "css_wide": 0}
    chunks = [(0, len(plain))]
    if path.lower().endswith((".html", ".htm")):
        chunks = [(m.start(1), m.end(1))
                  for m in _STYLE_RE.finditer(plain)]
    for lo, hi in chunks:
        for m in _FF_RE.finditer(plain, lo, hi):
            if in_face(m.start()):
                continue
            vs = m.end()
            ve = value_end(plain, vs)
            val = plain[vs:ve].strip()
            counters["font_family_decls"] += 1
            if _UNANALYZABLE_RE.search(val):
                counters["unanalyzable"] += 1
                continue
            if norm(val) in CSS_WIDE:
                counters["css_wide"] += 1
                continue
            stacks.append({"entries": split_entries(val), "line":
                           line_of(text, m.start()), "kind": "font-family",
                           "raw": val[:80]})
        for m in _SHORTHAND_RE.finditer(plain, lo, hi):
            if in_face(m.start()):
                continue
            # `font:` must not match `font-family:`/`font-size:` etc.
            vs = m.end()
            ve = value_end(plain, vs)
            val = plain[vs:ve].strip()
            if not val or val.startswith("-"):
                continue
            counters["font_shorthand_decls"] += 1
            if _UNANALYZABLE_RE.search(val):
                counters["unanalyzable"] += 1
                continue
            if norm(val) in CSS_WIDE:
                counters["css_wide"] += 1
                continue
            fam = family_part_of_shorthand(val)
            if fam is None:
                counters["unanalyzable"] += 1
                continue
            stacks.append({"entries": split_entries(fam), "line":
                           line_of(text, m.start()), "kind": "font",
                           "raw": val[:80]})
    return {"faces": faces, "stacks": stacks, "counters": counters}


def _absorb_decl(descs: Dict[str, str], chunk: str) -> None:
    body = chunk.strip()
    if ":" not in body:
        return
    prop, _, value = body.partition(":")
    prop = prop.strip().lower()
    if re.fullmatch(r"-?[a-z][a-z0-9-]*", prop):
        descs[prop] = value.strip()


# --------------------------------------------------------------------------
# join + audit
# --------------------------------------------------------------------------

def collect(paths: Sequence[str], exclude: Sequence[str]
            ) -> List[str]:
    out: List[str] = []
    for raw in paths:
        p = Path(raw)
        if p.is_file():
            out.append(str(p))
        elif p.is_dir():
            for dirpath, dirnames, filenames in os.walk(p):
                dirnames[:] = sorted(d for d in dirnames
                                     if d not in {"__pycache__",
                                                  "node_modules", ".git",
                                                  "vendor"})
                for fn in sorted(filenames):
                    if fn.endswith((".css", ".html", ".htm")):
                        rel = os.path.relpath(os.path.join(dirpath, fn))
                        if any(fnmatch.fnmatch(rel, pat) for pat in exclude):
                            continue
                        out.append(rel)
        else:
            raise InputLaw("path not a file or directory")
    return sorted(set(out))


def audit(files: List[str], *, max_examples: int,
          strict: bool) -> Dict[str, Any]:
    faces: List[Dict[str, Any]] = []
    stacks: List[Dict[str, Any]] = []
    shorthand_files: List[str] = []
    counters = {"files_scanned": 0, "font_family_decls": 0,
                "font_shorthand_decls": 0, "unanalyzable": 0, "css_wide": 0}
    for f in files:
        try:
            text = Path(f).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw("unreadable file: %s" % exc) from exc
        parsed = parse_file(f, text)
        counters["files_scanned"] += 1
        for k in ("font_family_decls", "font_shorthand_decls",
                  "unanalyzable", "css_wide"):
            counters[k] += parsed["counters"][k]
        for face in parsed["faces"]:
            face["file"] = f
            faces.append(face)
        for st in parsed["stacks"]:
            st["file"] = f
            stacks.append(st)
            if st["kind"] == "font":
                shorthand_files.append(f)

    if (counters["font_family_decls"] == 0
            and counters["font_shorthand_decls"] == 0 and not faces):
        raise InputLaw("scope declares no font-family and no @font-face: "
                       "vacuous run refused")

    declared = {}
    for face in faces:
        key = norm(face["family"])
        if key:
            declared.setdefault(key, []).append(face)
    primary_refs = {norm(st["entries"][0][0]) for st in stacks
                    if st["entries"]}
    referenced_all = set()
    for st in stacks:
        for name, _q in st["entries"]:
            referenced_all.add(norm(name))

    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    census = {
        "files_scanned": counters["files_scanned"],
        "stacks": {
            "font_family_decls": counters["font_family_decls"],
            "font_shorthand_decls": counters["font_shorthand_decls"],
            "analyzable_stacks": 0,
            "unanalyzable": counters["unanalyzable"],
            "css_wide": counters["css_wide"],
        },
        "faces": {"total": len(faces),
                  "network_src": sum(1 for x in faces if x["network"]),
                  "local_only": sum(1 for x in faces if x["local_only"]),
                  "display_absent": sum(1 for x in faces
                                        if x["display_absent"])},
        "families": {"declared": len(declared),
                     "referenced_primaries": len(primary_refs),
                     "orphan_primaries": 0, "dead_faces": 0,
                     "system_class_primaries": 0},
        "generics": {"stacks_with_generic": 0, "stacks_without_generic": 0},
    }

    def has_generic(entries: List[Tuple[str, bool]]) -> bool:
        return any(norm(n) in GENERIC and not q for n, q in entries)

    for st in stacks:
        entries = st["entries"]
        if not entries:
            continue
        census["stacks"]["analyzable_stacks"] += 1
        gen = has_generic(entries)
        census["generics"]["stacks_with_generic" if gen
                           else "stacks_without_generic"] += 1
        primary, pquoted = entries[0]
        key = norm(primary)
        faces_for = declared.get(key, [])
        if key in SYSTEM_UI_FONT:
            census["families"]["system_class_primaries"] += 1
            advisories.append({
                "law": "A2", "code": "system_font_class", "file": st["file"],
                "line": st["line"], "family": primary,
                "detail": "`%s` is a CSS UI system font keyword (MDN "
                          "<system-font-family-name>): the browser renders "
                          "OS chrome, never a webfont; not in the stack "
                          "tool's generic list" % primary})
            continue
        if key in GENERIC and not pquoted:
            continue  # generic first entry: no join needed
        if key in CSS_WIDE and not pquoted:
            continue  # `font: 600 13px/1.2 inherit`: wide, not a ref
        if not faces_for and key not in KNOWN_SYSTEM_NAMES:
            census["families"]["orphan_primaries"] += 1
            findings.append({
                "law": "J1", "code": "orphan_reference", "file": st["file"],
                "line": st["line"], "family": primary,
                "stack": st["raw"], "kind": st["kind"],
                "detail": "primary `%s` is named by a %s stack but no "
                          "@font-face in scope declares it, it is not "
                          "preinstalled-known and not a generic: the "
                          "reference is orphaned (font removed/renamed or "
                          "the declaring sheet is out of link scope)" % (
                              primary,
                              "`font-family:`" if st["kind"] == "font-family"
                              else "`font:` shorthand")})
        if not gen and faces_for:
            foit = [fc for fc in faces_for
                    if fc["network"] and (fc["display_absent"]
                                          or fc["display"] in FOIT_DISPLAY)]
            if foit:
                fc = foit[0]
                findings.append({
                    "law": "J3", "code": "foit_genericless",
                    "file": st["file"], "line": st["line"],
                    "family": primary,
                    "face_file": fc["file"], "face_line": fc["line"],
                    "display": "absent(=auto)" if fc["display_absent"]
                               else fc["display"],
                    "detail": "stack ends without any generic and its "
                              "primary `%s` face has font-display %s: "
                              "during the block period (and after a failed "
                              "download) text paints in the UA default, "
                              "bypassing every named fallback" % (
                                  primary, "absent (=auto)"
                                  if fc["display_absent"] else fc["display"])})
            elif any(fc["network"] and fc["display"] in
                     ("swap", "fallback", "optional") for fc in faces_for):
                advisories.append({
                    "law": "J3", "code": "genericless_swap_ua_default",
                    "file": st["file"], "line": st["line"],
                    "family": primary,
                    "detail": "no generic tail behind a webfont primary: on "
                              "a swap-window miss (or failed download) the "
                              "text lands on the UA default, not a chosen "
                              "metric class"})

    if max_examples > 0:
        listed = 0
        for key, fcs in sorted(declared.items()):
            if key in referenced_all or key in GENERIC \
                    or key in KNOWN_SYSTEM_NAMES:
                continue
            if any(fc["network"] for fc in fcs):
                fc = fcs[0]
                census["families"]["dead_faces"] += 1
                if listed < max_examples or max_examples <= 0:
                    advisories.append({
                        "law": "J2", "code": "dead_face", "file": fc["file"],
                        "line": fc["line"], "family": fc["family"],
                        "detail": "@font-face declares network font `%s` "
                                  "but no font-family/font: stack in scope "
                                  "references it: the download ships for "
                                  "nobody" % fc["family"]})
                listed += 1
        seen = {}
        for f in shorthand_files:
            seen[f] = seen.get(f, 0) + 1
        for f, n in sorted(seen.items())[:max_examples if max_examples > 0
                                           else len(seen)]:
            advisories.append({
                "law": "A1", "code": "shorthand_blind", "file": f, "line": 0,
                "detail": "%d `font:` shorthand stack(s) here: "
                          "tools/check_font_family_stacks.py reads only "
                          "`font-family:` so these stacks escape the "
                          "G-laws entirely" % n})

    by_law: Dict[str, int] = {}
    for x in findings:
        by_law[x["law"]] = by_law.get(x["law"], 0) + 1
    by_code: Dict[str, int] = {}
    for x in findings + advisories:
        by_code[x["code"]] = by_code.get(x["code"], 0) + 1
    findings.sort(key=lambda x: (x["law"], x["file"], x["line"],
                                 x.get("family", "")))
    advisories.sort(key=lambda x: (x["law"], x["file"], x["line"],
                                   x.get("family", "")))
    rc = 1 if findings or (strict and advisories) else 0
    return {"schema": SCHEMA, "tool": TOOL, "version": VERSION,
            "census": census, "findings": findings,
            "advisories": advisories, "by_law": by_law, "by_code": by_code,
            "rc": rc, "error_laws": list(ERROR_LAWS)}


def render_md(rep: Dict[str, Any]) -> str:
    c = rep["census"]
    lines = ["# Font reference x declaration join (%s v%s)" % (TOOL,
                                                               rep["version"]),
             "", "Schema `%s`. Scope: **%d** files -> **%d** font-family "
             "declarations + **%d** `font:` shorthand stacks (%d "
             "unanalyzable var()/calc(), %d CSS-wide), **%d** @font-face "
             "(%d network, %d local-only, %d with no font-display), **%d** "
             "distinct declared families." % (
                 rep["schema"], c["files_scanned"],
                 c["stacks"]["font_family_decls"],
                 c["stacks"]["font_shorthand_decls"],
                 c["stacks"]["unanalyzable"], c["stacks"]["css_wide"],
                 c["faces"]["total"], c["faces"]["network_src"],
                 c["faces"]["local_only"], c["faces"]["display_absent"],
                 c["families"]["declared"]),
             "", "Orphan primaries: **%d** · dead faces: **%d** · stacks "
             "without a generic: %d/%d · system-ui-font primaries: %d." % (
                 c["families"]["orphan_primaries"],
                 c["families"]["dead_faces"],
                 c["generics"]["stacks_without_generic"],
                 c["stacks"]["analyzable_stacks"],
                 c["families"]["system_class_primaries"]),
             "", "rc = %d" % rep["rc"], "",
             "## Findings (%d)" % len(rep["findings"]), ""]
    if not rep["findings"]:
        lines.append("None.")
    for f in rep["findings"][:400]:
        lines.append("- **%s %s** `%s:%d` — `%s`: %s" % (
            f["law"], f["code"], f["file"], f["line"], f.get("family", ""),
            f["detail"]))
    if len(rep["findings"]) > 400:
        lines.append("- … %d more" % (len(rep["findings"]) - 400))
    lines += ["", "## Advisories (%d)" % len(rep["advisories"]), ""]
    if not rep["advisories"]:
        lines.append("None.")
    for f in rep["advisories"][:200]:
        lines.append("- **%s %s** `%s:%s` — `%s`: %s" % (
            f["law"], f["code"], f["file"], f["line"], f.get("family", ""),
            f["detail"]))
    if len(rep["advisories"]) > 200:
        lines.append("- … %d more" % (len(rep["advisories"]) - 200))
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def boundary_check(argv_values: List[str]) -> None:
    for raw in argv_values:
        for rx in _LAN_RE.finditer(raw):
            del rx
            raise BoundaryLaw("argv")
        p = Path(raw)
        if any(p == q or q in p.parents or str(p).startswith(
                str(q) + os.sep) for q in PROTECTED_PREFIXES):
            raise BoundaryLaw("protected")


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(prog=TOOL, description=__doc__.split(
        "\n")[0], add_help=True)
    ap.add_argument("paths", nargs="*", help="files/directories to scan")
    ap.add_argument("--root", action="append", default=[],
                    help="extra scan root (repeatable)")
    ap.add_argument("--exclude", action="append", default=[],
                    help="glob relative to a root (repeatable)")
    ap.add_argument("--max-examples", type=int, default=200,
                    help="cap J2/A1 advisory listings (>=1)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    ap.add_argument("--strict-advisories", action="store_true")
    try:
        args = ap.parse_args(argv)
        boundary_check(argv)
        paths = list(args.paths) + list(args.root)
        if not paths:
            raise InputLaw("pass at least one path or --root")
        files = collect(paths, args.exclude)
        if not files:
            raise InputLaw("no CSS/HTML in scope")
        if args.max_examples < 1:
            raise InputLaw("--max-examples must be >= 1")
        rep = audit(files, max_examples=args.max_examples,
                    strict=args.strict_advisories)
    except BoundaryLaw:
        print("boundary: protected tree or private-network literal in argv "
              "(value not echoed)", file=sys.stderr)
        return 3
    except InputLaw as exc:
        print("law: %s" % exc, file=sys.stderr)
        return 2

    blob = json.dumps(rep, sort_keys=True, indent=1, ensure_ascii=False)
    if args.json_out:
        Path(args.json_out).write_text(blob + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(rep), encoding="utf-8")
    if args.json:
        print(blob)
    else:
        c = rep["census"]
        print("%s: %d files · %d stacks · %d faces · %d findings %s · %d "
              "advisories · rc %d" % (
                  TOOL, c["files_scanned"],
                  c["stacks"]["font_family_decls"]
                  + c["stacks"]["font_shorthand_decls"],
                  c["faces"]["total"], len(rep["findings"]),
                  json.dumps(rep["by_law"], sort_keys=True),
                  len(rep["advisories"]), rep["rc"]))
        for f in rep["findings"][:10]:
            print("  %s %s %s:%d :: %s" % (
                f["law"], f["file"], f.get("family", ""), f["line"],
                f["detail"][:110]))
    return rep["rc"]


if __name__ == "__main__":
    sys.exit(main())
