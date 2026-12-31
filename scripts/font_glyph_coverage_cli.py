#!/usr/bin/env python3
r"""font_glyph_coverage_cli.py — mm2 W325: USED-CHAR vs DECLARED-RANGE glyph coverage gate.

WHAT IT DOES (stdlib-only, offline, read-only except --json-out/--md-out):
  Extracts every VISIBLE character from local HTML files (text nodes plus the
  rendered-text attributes alt/placeholder/title, entities decoded) and matches
  each codepoint against the union of unicode-range intervals declared in a
  font JSON manifest. A used character that no declared face covers is a
  missing glyph: the browser silently falls back to a system font (or renders
  .notdef tofu) — exactly the defect a subsetted @font-face pipeline ships.

COLLISION MAP (all incumbents read 2026-12-28 before writing).
  tools/font_subset_budget.py (W216) grades BYTE BUDGETS from a build-manifest
    CSV (F1 file size, F5 wide/undeclared range). It never reads an HTML file,
    never parses a unicode-range value, and cannot know which characters any
    page actually uses.
  scripts/check_font_preload_parity.py (W203, A1) intersects face-vs-face
    unicode-ranges parsed from CSS @font-face text; range-vs-RANGE only — it
    never touches document characters.
  tools/check_webfont_hints.py / tools/check_font_family_stacks.py /
    scripts/font_preload*_cli.py own preload hints, stacks, selected-src —
    zero character coverage.
  Unowned, shipped here: the CHARACTER axis — page usage JOINED to declared
    ranges, with G2 (declared ranges no page uses: dead subset payload) as the
    converse, and G3 (glyph reachable only through an explicit fallback face).

MANIFEST (JSON, --manifest; a top-level list of faces OR {"faces": [...]}):
  family   str, optional   display name of the face
  file     str, optional    on-disk font file the face serves
  unicode_ranges  str | [str], optional  CSS `unicode-range` syntax:
      "U+0000-00FF, U+0131, U+1528-1529, U+20BD, U+4??"  (one string may hold
      a comma-separated list; a missing/empty value = whole-font face, per
      CSS the face then covers every codepoint)
  role     str, optional    "primary" | "fallback"; G3 only activates when at
      least one face declares a role.

LAWS (rc 1 on any error; advisories bump rc under --strict-advisories):
  G1 glyph_not_covered        ERROR   a visible character used by at least one
        page falls in NO declared face interval. CSS font matching: characters
        outside every unicode-range fall through to the next family — the
        subset is silently NOT what renders.
  G2 dead_declared_range      ADVISORY  a declared interval of a ranged face
        contains ZERO characters used anywhere in scope — payload/subsetting
        the pages never exercise (the character-side converse of W216 F5).
  G3 fallback_only_glyph      ADVISORY  a used character is covered ONLY by
        faces with role "fallback" (or an unrestricted fallback face) while
        primaries exist — the design intent is a primary subset.

WHITESPACE / INVISIBLES: characters in Unicode categories C* (control, format,
  surrogate, private, unassigned) and Z* (separators) are skipped — ZWJ and
  variation selectors ride inside emoji sequences whose base codepoint is what
  needs the glyph. Everything else (L, M, N, P, S) is graded.

EXIT CODES: 0 clean (advisory-only unless --strict-advisories)
  | 1 any G1 error, or any advisory under --strict-advisories
  | 2 input law: no --root/--file/--manifest, --root not a directory, no HTML
    in scope (vacuous run never exits green), manifest not valid JSON / faces
    not a list / bad unicode-range token / lo>hi / hi>U+10FFFF, unreadable
    file, bad knob (--max-examples<1)
  | 3 protected tree refused (ZWork/Probate/mnt-backup; path never echoed),
    raw RFC1918 address in an argument, or banned explicit token in scanned
    content (L2/L3 air-gap; fail-closed BEFORE any output write).
SCHEMA: l3-portfolio/font-glyph-coverage/v1
"""
from __future__ import annotations

import argparse
import fnmatch
import html.parser
import json
import os
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/font-glyph-coverage/v1"
TOOL = "font_glyph_coverage_cli.py"
ERROR_LAWS = ("G1",)
LAW_ORDER = ("G1", "G2", "G3")
MAX_CP = 0x10FFFF

PROTECTED_PREFIXES = (Path("/home/jonathon/ZWork"),
                      Path("/home/jonathon/Probate"),
                      Path("/mnt/backup"))

# Same narrowed list W309 ships (the first draft's `lip-sync`/`explicit`
# false-positive class was fixed there; reusing it keeps fleet behaviour).
BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")

# Full dotted quad only — a bare `10.5pt` must not trip this (W322 lesson).
_LAN_RE = re.compile(
    r"(?<![\d.])(?:"
    r"10(?:\.\d{1,3}){3}"
    r"|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}"
    r")(?![\d.])")

# CSS unicode-range: U+ hex{1,6} | U+ hex{0,5}?{1,6} | U+ hex{1,6}-hex{1,6}
# The ? form is wildcard-suffix only; a range end may not follow it.
_RANGE_TOKEN_RE = re.compile(r"^U\+([0-9A-Fa-f?]{1,6})(?:-([0-9A-Fa-f]{1,6}))?$",
                             re.I)

_ATTR_CHANNELS = ("alt", "placeholder", "title")


class InputLaw(Exception):
    """rc 2 — invocation or input-file problem."""


class BoundaryLaw(Exception):
    """rc 3 — protected tree / LAN literal / banned vocabulary."""


# --------------------------------------------------------------------------
# unicode-range parsing
# --------------------------------------------------------------------------

def parse_range_token(tok: str) -> Tuple[int, int]:
    """One `U+…` token -> inclusive (lo, hi). Raises InputLaw on bad syntax."""
    m = _RANGE_TOKEN_RE.match(tok.strip())
    if not m:
        raise InputLaw(f"malformed unicode-range token: {tok!r}")
    lo_s, hi_s = m.group(1), m.group(2)
    if "?" in lo_s:
        if hi_s is not None:
            raise InputLaw(f"wildcard range may not take an end: {tok!r}")
        stem = lo_s.rstrip("?")
        if "?" in stem:
            raise InputLaw(f"? only allowed as trailing run: {tok!r}")
        lo = int(stem + "0" * (len(lo_s) - len(stem)), 16)
        hi = int(stem + "F" * (len(lo_s) - len(stem)), 16)
    else:
        lo = int(lo_s, 16)
        hi = int(hi_s, 16) if hi_s is not None else lo
    if lo > hi:
        raise InputLaw(f"range start after end: {tok!r}")
    if hi > MAX_CP:
        raise InputLaw(f"codepoint above U+10FFFF: {tok!r}")
    return lo, hi


def parse_unicode_ranges(value: Any) -> List[Tuple[int, int]]:
    """str | list[str] of comma/space-separated tokens -> merged intervals."""
    if value is None:
        return []
    chunks: List[str] = value if isinstance(value, list) else [value]
    intervals: List[Tuple[int, int]] = []
    for chunk in chunks:
        if not isinstance(chunk, str):
            raise InputLaw("unicode_ranges entries must be strings")
        for tok in re.split(r"[,\s]+", chunk.strip()):
            if tok:
                intervals.append(parse_range_token(tok))
    return merge_intervals(intervals)


def merge_intervals(intervals: Iterable[Tuple[int, int]]) -> List[Tuple[int, int]]:
    out: List[List[int]] = []
    for lo, hi in sorted(intervals):
        if out and lo <= out[-1][1] + 1:
            out[-1][1] = max(out[-1][1], hi)
        else:
            out.append([lo, hi])
    return [(lo, hi) for lo, hi in out]


def fmt_interval(iv: Tuple[int, int]) -> str:
    lo, hi = iv
    return f"U+{lo:04X}" if lo == hi else f"U+{lo:04X}-U+{hi:04X}"


def fmt_cp(cp: int) -> str:
    return f"U+{cp:04X}"


# --------------------------------------------------------------------------
# manifest loading
# --------------------------------------------------------------------------

class Face:
    __slots__ = ("index", "family", "file", "role", "intervals", "raw")

    def __init__(self, index: int, family: str, file: str, role: str,
                 intervals: List[Tuple[int, int]], raw: Any) -> None:
        self.index = index
        self.family = family
        self.file = file
        self.role = role
        self.intervals = intervals          # merged; [] == whole-font face
        self.raw = raw

    @property
    def unrestricted(self) -> bool:
        return not self.intervals

    def covers(self, cp: int) -> bool:
        if self.unrestricted:
            return True
        lo_i, hi_i = 0, len(self.intervals) - 1
        while lo_i <= hi_i:                        # binary: faces can be wide
            mid = (lo_i + hi_i) // 2
            lo, hi = self.intervals[mid]
            if cp < lo:
                hi_i = mid - 1
            elif cp > hi:
                lo_i = mid + 1
            else:
                return True
        return False

    def label(self) -> str:
        if self.family and self.file:
            return f"{self.family} [{self.file}]"
        return self.family or self.file or f"face#{self.index}"


def load_manifest(path: Path) -> List[Face]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise InputLaw(f"manifest is not valid JSON: {exc}") from None
    except OSError as exc:
        raise InputLaw(f"manifest unreadable: {exc}") from None
    faces_raw = raw.get("faces") if isinstance(raw, dict) else raw
    if not isinstance(faces_raw, list) or not faces_raw:
        raise InputLaw('manifest must be a non-empty list, or {"faces": [...]}')
    faces: List[Face] = []
    for i, item in enumerate(faces_raw):
        if not isinstance(item, dict):
            raise InputLaw(f"face #{i} is not an object")
        for key in ("family", "file"):
            if key in item and not isinstance(item[key], str):
                raise InputLaw(f"face #{i}.{key} must be a string")
        role = item.get("role", "")
        if role not in ("", "primary", "fallback"):
            raise InputLaw(f'face #{i}.role must be "primary" or "fallback"')
        ranges = item.get("unicode_ranges", item.get("unicode_range"))
        faces.append(Face(i, item.get("family", ""), item.get("file", ""),
                          str(role), parse_unicode_ranges(ranges), ranges))
    return faces


# --------------------------------------------------------------------------
# HTML visible-character extraction
# --------------------------------------------------------------------------

class _TextGrabber(html.parser.HTMLParser):
    """Collects characters that a browser actually renders text for."""

    SKIP_TAGS = frozenset({"script", "style", "template", "noscript", "svg",
                           "canvas", "title"})   # tab text renders with UI font


    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.node_text: List[str] = []
        self.attr_text: List[str] = []
        self._skip_depth = 0

    def _attrs(self, attrs: Sequence[Tuple[Optional[str], Optional[str]]]) -> None:
        if self._skip_depth:
            return
        for name, value in attrs:
            if name and name.lower() in _ATTR_CHANNELS and value:
                self.attr_text.append(value)

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        self._attrs(attrs)

    def handle_startendtag(self, _tag, attrs):
        self._attrs(attrs)          # self-closing never opens a skip region

    def handle_endtag(self, tag):
        if tag in self.SKIP_TAGS and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data):
        if not self._skip_depth:
            self.node_text.append(data)


def visible_text(raw_html: str) -> str:
    grab = _TextGrabber()
    grab.feed(raw_html)
    grab.close()
    return "".join(grab.node_text) + "\n" + "\n".join(grab.attr_text)


def used_codepoints(text: str) -> Dict[int, int]:
    """{codepoint: uses}; invisible/space categories skipped per docstring."""
    counts: Dict[int, int] = {}
    for ch in text:
        if unicodedata.category(ch)[0] in ("C", "Z"):
            continue
        cp = ord(ch)
        counts[cp] = counts.get(cp, 0) + 1
    return counts


def char_preview(cp: int) -> str:
    ch = chr(cp)
    if unicodedata.category(ch)[0] in ("L", "M", "N", "P", "S"):
        return ch
    try:
        return f"<{unicodedata.name(ch)}>"
    except ValueError:
        return f"<U+{cp:04X}>"


# --------------------------------------------------------------------------
# audit
# --------------------------------------------------------------------------

def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def check_boundary_arg(text: str) -> None:
    if _LAN_RE.search(text):
        raise BoundaryLaw("raw RFC1918 address in an argument")


def is_protected(path: Path) -> bool:
    s = path.as_posix()
    return any(s == p.as_posix() or s.startswith(p.as_posix() + "/")
               for p in PROTECTED_PREFIXES)


def resolve_input(arg: str) -> Path:
    check_boundary_arg(arg)
    p = Path(arg).expanduser().resolve()
    if is_protected(p):
        raise BoundaryLaw("protected tree refused")
    return p


def gather_html(roots: List[str], files: List[str],
                excludes: List[str]) -> List[Path]:
    collected: List[Path] = []
    seen = set()
    for raw in files:
        p = resolve_input(raw)
        if not p.is_file():
            raise InputLaw(f"--file is not a file: {p.name if p.parent != Path() else p}")
        key = str(p)
        if key not in seen:
            seen.add(key)
            collected.append(p)
    for raw in roots:
        root = resolve_input(raw)
        if not root.is_dir():
            raise InputLaw(f"--root is not a directory: {raw}")
        for p in sorted(root.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in (".html", ".htm"):
                continue
            rp = p.resolve()
            if is_protected(rp):
                raise BoundaryLaw("protected tree refused")
            rel = rp.relative_to(root).as_posix() if rp.is_relative_to(root) else rp.as_posix()
            if any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(rp.as_posix(), pat)
                   for pat in excludes):
                continue
            key = str(rp)
            if key not in seen:
                seen.add(key)
                collected.append(rp)
    return collected


def face_union(faces: Sequence[Face]) -> List[Tuple[int, int]]:
    """Covered interval set; a whole-font (no unicode_ranges) face = all CPs."""
    if any(f.unrestricted for f in faces):
        return [(0, MAX_CP)]
    return merge_intervals([iv for f in faces for iv in f.intervals])


def in_union(cp: int, union: Sequence[Tuple[int, int]]) -> bool:
    return any(lo <= cp <= hi for lo, hi in union)


def audit(faces: List[Face], pages: List[Tuple[Path, Dict[int, int]]],
          max_examples: int) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    primaries = [f for f in faces if f.role != "fallback"]
    roles_active = any(f.role for f in faces)
    union_all = face_union(faces)
    union_primary = face_union(primaries)

    used: Dict[int, int] = {}
    per_page: Dict[int, List[Tuple[str, int]]] = {}
    for path, counts in pages:
        for cp, n in counts.items():
            used[cp] = used.get(cp, 0) + n
            per_page.setdefault(cp, []).append((path.as_posix(), n))

    findings: List[Dict[str, Any]] = []
    uncovered = 0
    fallback_only = 0
    for cp in sorted(used):
        pages_hit = sorted(per_page[cp])
        row_ctx = {
            "codepoint": fmt_cp(cp),
            "char": char_preview(cp),
            "uses": used[cp],
            "pages": [{"file": f, "uses": n} for f, n in pages_hit[:max_examples]],
            "pages_capped": max(0, len(pages_hit) - max_examples),
        }
        if not in_union(cp, union_all):
            findings.append({"law": "G1", "severity": "error", **row_ctx})
            uncovered += 1
        elif roles_active and not in_union(cp, union_primary):
            carriers = [f.label() for f in faces
                        if f.role == "fallback" and f.covers(cp)]
            findings.append({"law": "G3", "severity": "advisory",
                             "faces": carriers, **row_ctx})
            fallback_only += 1

    used_cps = set(used)
    dead = 0
    for face in faces:
        for iv in face.intervals:               # unrestricted face: no rows
            lo, hi = iv
            if not any(lo <= cp <= hi for cp in used_cps):
                findings.append({
                    "law": "G2", "severity": "advisory",
                    "face": face.label(), "face_index": face.index,
                    "interval": fmt_interval(iv),
                    "detail": "no character in scope falls in this interval",
                })
                dead += 1

    census = {
        "files_scanned": len(pages),
        "faces_declared": len(faces),
        "faces_unrestricted": sum(1 for f in faces if f.unrestricted),
        "chars_unique": len(used),
        "chars_uses": sum(used.values()),
        "chars_uncovered": uncovered,
        "chars_fallback_only": fallback_only,
        "ranges_declared": sum(len(f.intervals) for f in faces),
        "ranges_dead": dead,
    }
    findings.sort(key=lambda r: (LAW_ORDER.index(r["law"]),
                                 r.get("codepoint", r.get("face_index", 0)),
                                 r.get("interval", "")))
    return findings, census


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------

def render_json(findings: List[Dict[str, Any]], census: Dict[str, int],
                rc: int) -> str:
    payload = {
        "schema": SCHEMA, "tool": TOOL, "version": VERSION,
        "laws": list(LAW_ORDER), "exit_code": rc,
        "census": census, "findings": findings,
        "counts": {law: sum(1 for f in findings if f["law"] == law)
                   for law in LAW_ORDER},
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def render_md(findings: List[Dict[str, Any]], census: Dict[str, int]) -> str:
    counts = {law: sum(1 for f in findings if f["law"] == law)
              for law in LAW_ORDER}
    lines = [
        f"# Font glyph coverage — {TOOL}",
        "",
        f"v{VERSION} · schema `{SCHEMA}` · used-characters × declared "
        "`unicode-range` join over local HTML.",
        "",
        f"**Census**: {census['files_scanned']} pages · "
        f"{census['chars_unique']} unique characters ({census['chars_uses']} uses) · "
        f"{census['faces_declared']} faces ({census['faces_unrestricted']} whole-font) · "
        f"{census['ranges_declared']} declared intervals.",
        "",
        "| law | kind | hits |",
        "|---|---|---|",
        f"| G1 glyph_not_covered | error | {counts['G1']} |",
        f"| G2 dead_declared_range | advisory | {counts['G2']} |",
        f"| G3 fallback_only_glyph | advisory | {counts['G3']} |",
        "",
    ]
    g1 = [f for f in findings if f["law"] == "G1"]
    if g1:
        lines += ["## G1 — characters no declared face covers", "",
                  "| codepoint | char | uses | pages (first wins) |",
                  "|---|---|---|---|"]
        for f in g1:
            page_txt = ", ".join(f"{Path(p['file']).name}:{p['uses']}"
                                 for p in f["pages"][:4])
            if f["pages_capped"]:
                page_txt += f" (+{f['pages_capped']} more)"
            lines.append(f"| {f['codepoint']} | `{f['char']}` | {f['uses']} "
                         f"| {page_txt} |")
        lines += ["", "Fix: extend the subset (`pyftsubset --unicodes=…`) or add "
                  "the codepoint to a face's `unicode-range`; until then the "
                  "browser silently falls back to a system font.", ""]
    g2 = [f for f in findings if f["law"] == "G2"]
    if g2:
        lines += ["## G2 — declared ranges no page uses", "",
                  "| face | interval |", "|---|---|"]
        lines += [f"| {f['face']} | {f['interval']} |" for f in g2]
        lines.append("")
    g3 = [f for f in findings if f["law"] == "G3"]
    if g3:
        lines += ["## G3 — reachable only via a fallback face", "",
                  "| codepoint | char | uses | fallback faces |",
                  "|---|---|---|---|"]
        lines += [f"| {f['codepoint']} | `{f['char']}` | {f['uses']} "
                  f"| {', '.join(f['faces'])} |"
                  for f in g3]
        lines.append("")
    if not findings:
        lines += ["No findings: every rendered character falls inside a "
                  "declared range, and every declared range is exercised.", ""]
    return "\n".join(lines) + "\n"


def atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=TOOL, description="HTML used-characters vs font unicode-range "
        "manifest coverage gate (missing glyphs, dead ranges, fallback-only "
        "glyphs). Stdlib-only, offline.")
    ap.add_argument("--root", action="append", default=[],
                    help="directory to scan for *.html/*.htm (repeatable)")
    ap.add_argument("--file", action="append", default=[],
                    help="single HTML file (repeatable)")
    ap.add_argument("--manifest", required=True,
                    help="font unicode-range JSON manifest")
    ap.add_argument("--exclude", action="append", default=[],
                    help="glob against path relative to --root (repeatable)")
    ap.add_argument("--max-examples", type=int, default=12,
                    help="pages listed per uncovered character (default 12)")
    ap.add_argument("--json", action="store_true", dest="json_stdout",
                    help="print the JSON payload to stdout")
    ap.add_argument("--json-out", help="write the JSON payload here")
    ap.add_argument("--md-out", help="write the Markdown report here")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="G2/G3 advisories also bump the exit code to 1")
    return ap


def run(argv: Optional[List[str]] = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    for raw in list(args.root) + list(args.file) + [args.manifest,
                                                    args.json_out or "",
                                                    args.md_out or ""]:
        if raw:
            check_boundary_arg(raw)
    if args.max_examples < 1:
        raise InputLaw("--max-examples must be >= 1")
    if not args.root and not args.file:
        raise InputLaw("pass at least one --root or --file")

    manifest_path = resolve_input(args.manifest)
    if not manifest_path.is_file():
        raise InputLaw("manifest file not found")
    faces = load_manifest(manifest_path)

    targets = gather_html(args.root, args.file, args.exclude)
    if not targets:
        raise InputLaw("no .html/.htm files in scope (vacuous run)")

    pages: List[Tuple[Path, Dict[int, int]]] = []
    for path in sorted(targets, key=lambda p: p.as_posix()):
        try:
            raw = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            raise InputLaw(f"unreadable page {exc}") from None
        token = sfw_scan(raw)
        if token:
            raise BoundaryLaw("banned vocabulary in scanned content")
        pages.append((path, used_codepoints(visible_text(raw))))

    findings, census = audit(faces, pages, args.max_examples)
    errors = any(f["severity"] == "error" for f in findings)
    advisories = any(f["severity"] == "advisory" for f in findings)
    rc = 1 if errors or (advisories and args.strict_advisories) else 0

    payload = render_json(findings, census, rc)
    if args.json_out:
        out = resolve_input(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(out, payload)
    if args.md_out:
        out = resolve_input(args.md_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(out, render_md(findings, census))
    if args.json_stdout:
        sys.stdout.write(payload)
    if not args.json_stdout and not args.json_out and not args.md_out:
        summary = " · ".join(
            f"{law} {sum(1 for f in findings if f['law'] == law)}"
            for law in LAW_ORDER)
        print(f"[font-glyph] {census['files_scanned']} pages, "
              f"{census['chars_unique']} chars, "
              f"{census['faces_declared']} faces — {summary} → rc {rc}")
    return rc


def main() -> None:
    try:
        sys.exit(run())
    except InputLaw as exc:
        print(f"[font-glyph] input error: {exc}", file=sys.stderr)
        sys.exit(2)
    except BoundaryLaw as exc:
        print(f"[font-glyph] boundary refused ({exc})", file=sys.stderr)
        sys.exit(3)


if __name__ == "__main__":
    main()
