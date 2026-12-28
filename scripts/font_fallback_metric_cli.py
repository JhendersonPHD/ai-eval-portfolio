#!/usr/bin/env python3
r"""font_fallback_metric_cli.py — mm2 W330: font-display × fallback-metric CLS-risk gate.

WHAT IT DOES (stdlib-only, offline, read-only except --json-out/--md-out):
  Parses every `@font-face` block in local stylesheets (`.css` files and
  `<style>` chunks inside `.html`) and grades the two descriptor families
  that decide whether a web-font swap moves the page:

    font-display                       -> how long the swap window stays open
    size-adjust / ascent-override /
    descent-override / line-gap-override -> whether the fallback's metrics
                                          were normalized to the primary's

COLLISION MAP (incumbents read 2026-12-28 before writing).
  scripts/check_font_preload_parity.py (W203) intersects face-vs-face
    `unicode-range` values and flags preload parity; it never reads
    font-display and never reads a metric descriptor.
  scripts/font_glyph_coverage_cli.py (W325) owns the CHARACTER axis
    (page usage JOINED to declared ranges). Zero descriptors.
  scripts/font_preload_coverage_cli.py / font_preload_selected_src_cli.py own
    preload hints and selected-src; tools/font_subset_budget.py (W216) owns
    byte budgets; scripts/check_img_lazy_cls.py owns image box reservation.
  tools/check_webfont_hints.py mentions FOIT but grades preload/crossorigin
    hints, never the swap-window × metric-override pair.
  Unowned, shipped here: the SWAP-WINDOW × FALLBACK-METRIC axis.

LAWS (rc 1 on any error; advisories bump rc under --strict-advisories):
  F1 unbounded_swap        ERROR   a face with a NETWORK source (`url(` or a
        non-`local()` src) whose effective `font-display` is auto, block or
        swap — MDN: block/swap give an INFINITE swap period, auto defers to
        the UA (browsers behave block-like). Any metric mismatch between the
        fallback and the web font therefore lands as layout shift, however
        late the font arrives. `fallback` (short swap period) and `optional`
        (no swap period) do not fire. A face whose src is `local()`-only
        never downloads, so it can never swap.
  F2 partial_metric_override  ADVISORY  a face declares SOME but not all of
        size-adjust / ascent-override / descent-override / line-gap-override.
        size-adjust scales every metric of that face, but the recommended
        seamless-swap recipe overrides the vertical metrics explicitly; a
        partial set leaves the line box free to change height on swap.
  F3 no_adjusted_fallback  ADVISORY  at least one F1 face exists in scope and
        NO face in scope is a local()-only face carrying a metric override —
        nothing absorbs the swap. Scope-level (one finding, file "(scope)"):
        a static scanner cannot see link order, JS-injected faces or a
        cross-origin stack, so this is a lower bound, never a proof.
  F4 invalid_descriptor   ERROR   a descriptor value that CSS rejects:
        `font-display` outside {auto, block, swap, fallback, optional};
        `size-adjust` that is not a `<percentage>` (MDN: initial 100%);
        an override that is neither `normal` nor one/two `<percentage [0,∞)>`
        values (MDN formal syntax `[ normal | <percentage [0,∞]> ]{1,2}`).

PARSING NOTES (deliberate, disclosed):
  * Comments are blanked (newlines preserved) so line numbers stay exact;
    string literals are blanked for BLOCK SEARCH and for declaration
    splitting, but descriptor VALUES are read from the comment-masked text
    so `font-family: "Inter"` keeps its name. `;` inside `url(data:…;base64)`
    is respected via paren depth.
  * Duplicate descriptors in one block: LAST wins (declaration order inside
    the at-rule) and the duplicate is counted, never silently dropped.
  * `font-display` absent == `auto` == unbounded (the initial value).
  * `@font-face` nested in `@media`/`@supports`/`@layer` is found at any depth.

EXIT CODES: 0 clean (advisory-only unless --strict-advisories)
  | 1 any F1/F4 error, or any advisory under --strict-advisories
  | 2 input law: no --root/--file, --root not a directory, no CSS/HTML in
    scope (a vacuous run never exits green), unreadable file, bad knob
    (--max-examples < 1)
  | 3 protected tree refused (ZWork/Probate/mnt-backup; path never echoed),
    raw RFC1918 address in an argument, or banned explicit token in scanned
    content (L2/L3 air-gap; fail-closed BEFORE any output write)
SCHEMA: l3-portfolio/font-fallback-metric/v1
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
SCHEMA = "l3-portfolio/font-fallback-metric/v1"
TOOL = "font_fallback_metric_cli.py"
ERROR_LAWS = ("F1", "F4")
LAW_ORDER = ("F1", "F2", "F3", "F4")

PROTECTED_PREFIXES = (Path("/home/jonathon/ZWork"),
                      Path("/home/jonathon/Probate"),
                      Path("/mnt/backup"))

# Same narrowed list W309/W325 ship; reusing it keeps fleet behaviour identical.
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

FONT_DISPLAY_VALUES = ("auto", "block", "swap", "fallback", "optional")
UNBOUNDED_DISPLAY = frozenset({"auto", "block", "swap"})
METRIC_DESCRIPTORS = ("size-adjust", "ascent-override", "descent-override",
                      "line-gap-override")
OVERRIDE_DESCRIPTORS = METRIC_DESCRIPTORS[1:]
TRACKED = ("font-family", "src", "font-display") + METRIC_DESCRIPTORS

_AT_RE = re.compile(r"@font-face\b", re.I)
_STYLE_RE = re.compile(r"<style\b[^>]*>(.*?)</style\s*>", re.I | re.S)
_PCT_RE = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$")


class InputLaw(Exception):
    """rc 2 — invocation or input-file problem."""


class BoundaryLaw(Exception):
    """rc 3 — protected tree / LAN literal / banned vocabulary."""


# --------------------------------------------------------------------------
# masking + block extraction
# --------------------------------------------------------------------------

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
    """Blank the CONTENTS of '…' and "…" (quotes kept), length preserved."""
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


def find_font_face_blocks(text: str) -> List[Tuple[int, int, int]]:
    """[(at_offset, inner_start, inner_end)] for every `@font-face { … }`."""
    search = mask_strings(mask_comments(text))
    spans: List[Tuple[int, int, int]] = []
    for m in _AT_RE.finditer(search):
        i = m.end()
        while i < len(search) and search[i] not in "{;":
            i += 1
        if i >= len(search) or search[i] != "{":
            continue                                   # statement form: no block
        depth, j = 1, i + 1
        while j < len(search) and depth:
            if search[j] == "{":
                depth += 1
            elif search[j] == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        if depth == 0:
            spans.append((m.start(), i + 1, j))
    return spans


def split_declarations(inner: str, base: int) -> List[Tuple[str, str, int]]:
    """[(prop, value, abs_offset)] — `;` inside url(…) parens is not a split."""
    masked = mask_strings(inner)
    out: List[Tuple[str, str, int]] = []
    depth, start = 0, 0
    for idx, ch in enumerate(masked):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        elif ch == ";" and depth == 0:
            out.append(_decl(inner[start:idx], base + start))
            start = idx + 1
    if inner[start:].strip():
        out.append(_decl(inner[start:], base + start))
    return [d for d in out if d[0]]


def _decl(chunk: str, offset: int) -> Tuple[str, str, int]:
    lead = len(chunk) - len(chunk.lstrip())
    body = chunk.strip()
    if not body or ":" not in body:
        return ("", "", offset)
    prop, _, value = body.partition(":")
    prop = prop.strip().lower()
    if not re.fullmatch(r"-?[a-z][a-z0-9-]*", prop):
        return ("", "", offset)
    return (prop, value.strip(), offset + lead)


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


# --------------------------------------------------------------------------
# descriptor validation
# --------------------------------------------------------------------------

def clean_value(value: str) -> str:
    """Drop `!important` and collapse whitespace."""
    v = re.sub(r"!\s*important\s*$", "", value.strip(), flags=re.I)
    return re.sub(r"\s+", " ", v).strip()


def valid_metric(prop: str, value: str) -> bool:
    if prop == "size-adjust":
        # MDN: <percentage>, initial 100%. `normal` is NOT a size-adjust value.
        return value.endswith("%") and _PCT_RE.match(value[:-1]) is not None \
            and float(value[:-1]) >= 0.0
    tokens = value.split(" ")
    if len(tokens) not in (1, 2):
        return False
    for tok in tokens:
        if tok == "normal":
            continue
        if not (tok.endswith("%") and _PCT_RE.match(tok[:-1])
                and float(tok[:-1]) >= 0.0):
            return False
    return True


# --------------------------------------------------------------------------
# faces
# --------------------------------------------------------------------------

class Face:
    __slots__ = ("file", "line", "family", "src", "display", "display_declared",
                 "metrics", "values", "dupes", "invalid")

    def __init__(self, file: str, line: int) -> None:
        self.file = file
        self.line = line
        self.family = ""
        self.src = ""
        self.display = "auto"            # initial value
        self.display_declared = False
        self.metrics: Dict[str, str] = {}
        self.values: Dict[str, str] = {}
        self.dupes = 0
        self.invalid: List[Tuple[str, str, int]] = []

    # --- derived -----------------------------------------------------------
    @property
    def network(self) -> bool:
        """A face that can be DOWNLOADED (and therefore can swap in)."""
        s = self.src.lower()
        return "url(" in s or ("local(" not in s and bool(s.strip()))

    @property
    def local_only(self) -> bool:
        s = self.src.lower()
        return bool(s.strip()) and "local(" in s and "url(" not in s

    @property
    def swap_risk(self) -> str:
        if not self.network:
            return "none"
        if self.display in UNBOUNDED_DISPLAY:
            return "unbounded"
        return "short" if self.display == "fallback" else "none"

    @property
    def override_count(self) -> int:
        return len(self.metrics)

    def label(self) -> str:
        fam = self.family or "(unnamed)"
        return f"{fam} @ {Path(self.file).name}:{self.line}"


def parse_faces(text: str, file_label: str) -> List[Face]:
    faces: List[Face] = []
    for at_off, start, end in find_font_face_blocks(text):
        face = Face(file_label, line_of(text, at_off))
        seen: Dict[str, int] = {}
        for prop, raw, off in split_declarations(text[start:end], start):
            if prop not in TRACKED:
                continue
            value = clean_value(raw)
            if prop in seen:
                face.dupes += 1
            seen[prop] = off
            face.values[prop] = value
            if prop == "font-family":
                face.family = value.strip("\"'").strip()
            elif prop == "src":
                face.src = value
            elif prop == "font-display":
                face.display_declared = True
                face.display = value.lower()
                if face.display not in FONT_DISPLAY_VALUES:
                    face.invalid.append((prop, value, line_of(text, off)))
                    # CSS drops the invalid declaration, so the descriptor
                    # falls back to its initial value `auto` — unbounded.
                    face.display = "auto"
            else:
                face.metrics[prop] = value
                if not valid_metric(prop, value):
                    face.invalid.append((prop, value, line_of(text, off)))
        faces.append(face)
    return faces


# --------------------------------------------------------------------------
# audit
# --------------------------------------------------------------------------

def audit(faces: Sequence[Face]) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    findings: List[Dict[str, Any]] = []
    for face in faces:
        if face.swap_risk == "unbounded":
            findings.append({
                "law": "F1", "severity": "error", "kind": "unbounded_swap",
                "file": face.file, "line": face.line, "family": face.family,
                "font_display": face.display,
                "display_declared": face.display_declared,
                "metric_overrides": sorted(face.metrics),
                "detail": ("effective font-display "
                           f"{face.display}{'' if face.display_declared else ' (absent = auto)'}"
                           " keeps an infinite swap period"),
            })
        if 0 < face.override_count < len(METRIC_DESCRIPTORS):
            missing = [d for d in METRIC_DESCRIPTORS if d not in face.metrics]
            findings.append({
                "law": "F2", "severity": "advisory",
                "kind": "partial_metric_override",
                "file": face.file, "line": face.line, "family": face.family,
                "declared": {k: face.metrics[k] for k in sorted(face.metrics)},
                "missing": missing,
                "detail": "line box can still change height on swap",
            })
        for prop, value, line in face.invalid:
            findings.append({
                "law": "F4", "severity": "error", "kind": "invalid_descriptor",
                "file": face.file, "line": line, "family": face.family,
                "descriptor": prop, "value": value,
                "detail": f"{prop}: {value} is not a valid descriptor value",
            })

    adjusted_fallbacks = [f for f in faces if f.local_only and f.override_count]
    if any(f["law"] == "F1" for f in findings) and not adjusted_fallbacks:
        findings.append({
            "law": "F3", "severity": "advisory", "kind": "no_adjusted_fallback",
            "file": "(scope)", "line": 0, "family": "",
            "detail": ("no local()-only face in scope carries a metric "
                       "override to absorb the swap (lower bound: static "
                       "scan cannot see link order or JS-injected faces)"),
        })

    census = {
        "files_scanned": len({f.file for f in faces}) if faces else 0,
        "faces": len(faces),
        "network_faces": sum(1 for f in faces if f.network),
        "local_only_faces": sum(1 for f in faces if f.local_only),
        "faces_with_overrides": sum(1 for f in faces if f.override_count),
        "adjusted_fallback_faces": len(adjusted_fallbacks),
        "descriptor_dupes": sum(f.dupes for f in faces),
        "swap_unbounded": sum(1 for f in faces if f.swap_risk == "unbounded"),
        "swap_short": sum(1 for f in faces if f.swap_risk == "short"),
        "swap_none": sum(1 for f in faces if f.swap_risk == "none"),
    }
    findings.sort(key=lambda r: (LAW_ORDER.index(r["law"]), r["file"],
                                 r["line"], r.get("descriptor", ""),
                                 r.get("family", "")))
    return findings, census


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------

def render_json(findings: List[Dict[str, Any]], census: Dict[str, int],
                files: int, rc: int) -> str:
    payload = {
        "schema": SCHEMA, "tool": TOOL, "version": VERSION,
        "laws": list(LAW_ORDER), "exit_code": rc,
        "census": {**census, "files_scanned": files},
        "findings": findings,
        "counts": {law: sum(1 for f in findings if f["law"] == law)
                   for law in LAW_ORDER},
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def render_md(findings: List[Dict[str, Any]], census: Dict[str, int],
              files: int) -> str:
    counts = {law: sum(1 for f in findings if f["law"] == law)
              for law in LAW_ORDER}
    lines = [
        f"# Font fallback metric risk — {TOOL}",
        "",
        f"v{VERSION} · schema `{SCHEMA}` · `font-display` swap window × "
        "fallback metric overrides over local stylesheets.",
        "",
        f"**Census**: {files} files · {census['faces']} faces "
        f"({census['network_faces']} network, {census['local_only_faces']} "
        f"local-only, {census['faces_with_overrides']} with overrides) · "
        f"swap unbounded {census['swap_unbounded']} / short "
        f"{census['swap_short']} / none {census['swap_none']} · "
        f"{census['descriptor_dupes']} duplicate descriptors.",
        "",
        "| law | kind | severity | hits |",
        "|---|---|---|---|",
        f"| F1 unbounded_swap | error | error | {counts['F1']} |",
        f"| F2 partial_metric_override | advisory | advisory | {counts['F2']} |",
        f"| F3 no_adjusted_fallback | advisory | advisory | {counts['F3']} |",
        f"| F4 invalid_descriptor | error | error | {counts['F4']} |",
        "",
    ]
    f1 = [f for f in findings if f["law"] == "F1"]
    if f1:
        lines += ["## F1 — unbounded swap window", "",
                  "| face | font-display | overrides |", "|---|---|---|"]
        lines += [f"| {f['family'] or '(unnamed)'} @ {Path(f['file']).name}:"
                  f"{f['line']} | {f['font_display']} | "
                  f"{', '.join(f['metric_overrides']) or '—'} |" for f in f1]
        lines += ["", "Fix: `font-display: optional` (no swap) or `fallback` "
                  "(short swap), plus a `local()` fallback face carrying "
                  "`size-adjust` + the three vertical overrides.", ""]
    f2 = [f for f in findings if f["law"] == "F2"]
    if f2:
        lines += ["## F2 — partial metric override", "",
                  "| face | declared | missing |", "|---|---|---|"]
        lines += [f"| {f['family'] or '(unnamed)'} @ {Path(f['file']).name}:"
                  f"{f['line']} | {', '.join(f['declared'])} | "
                  f"{', '.join(f['missing'])} |" for f in f2]
        lines.append("")
    f3 = [f for f in findings if f["law"] == "F3"]
    if f3:
        lines += ["## F3 — no adjusted fallback in scope", "",
                  f3[0]["detail"], ""]
    f4 = [f for f in findings if f["law"] == "F4"]
    if f4:
        lines += ["## F4 — invalid descriptor values", "",
                  "| face | descriptor | value |", "|---|---|---|"]
        lines += [f"| {Path(f['file']).name}:{f['line']} | "
                  f"`{f['descriptor']}` | `{f['value']}` |" for f in f4]
        lines.append("")
    if not findings:
        lines += ["No findings: no face keeps an unbounded swap window and "
                  "every metric override set is complete.", ""]
    return "\n".join(lines) + "\n"


def atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


# --------------------------------------------------------------------------
# boundaries + discovery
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


def gather(roots: List[str], files: List[str],
           excludes: List[str]) -> List[Path]:
    collected: List[Path] = []
    seen = set()
    for raw in files:
        p = resolve_input(raw)
        if not p.is_file():
            raise InputLaw("--file is not a file")
        if str(p) not in seen:
            seen.add(str(p))
            collected.append(p)
    for raw in roots:
        root = resolve_input(raw)
        if not root.is_dir():
            raise InputLaw(f"--root is not a directory: {raw}")
        for p in sorted(root.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in (".css", ".html", ".htm"):
                continue
            rp = p.resolve()
            if is_protected(rp):
                raise BoundaryLaw("protected tree refused")
            rel = (rp.relative_to(root).as_posix()
                   if rp.is_relative_to(root) else rp.as_posix())
            if any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(rp.as_posix(), pat)
                   for pat in excludes):
                continue
            if str(rp) not in seen:
                seen.add(str(rp))
                collected.append(rp)
    return collected


def chunks_of(path: Path, raw: str) -> List[Tuple[str, str]]:
    """[(label, css_text)] — a .css file is one chunk; HTML yields <style>."""
    if path.suffix.lower() in (".html", ".htm"):
        out = []
        for i, m in enumerate(_STYLE_RE.finditer(raw)):
            out.append((f"{path.as_posix()}#style{i}", m.group(1)))
        return out
    return [(path.as_posix(), raw)]


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=TOOL, description="@font-face font-display swap window × fallback "
        "metric-override CLS-risk gate. Stdlib-only, offline.")
    ap.add_argument("--root", action="append", default=[],
                    help="directory to scan for *.css/*.html (repeatable)")
    ap.add_argument("--file", action="append", default=[],
                    help="single .css/.html file (repeatable)")
    ap.add_argument("--exclude", action="append", default=[],
                    help="glob against path relative to --root (repeatable)")
    ap.add_argument("--max-examples", type=int, default=12,
                    help="findings listed per law in Markdown (default 12)")
    ap.add_argument("--json", action="store_true", dest="json_stdout",
                    help="print the JSON payload to stdout")
    ap.add_argument("--json-out", help="write the JSON payload here")
    ap.add_argument("--md-out", help="write the Markdown report here")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="F2/F3 advisories also bump the exit code to 1")
    return ap


def run(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    for raw in list(args.root) + list(args.file) + [args.json_out or "",
                                                    args.md_out or ""]:
        if raw:
            check_boundary_arg(raw)
    if args.max_examples < 1:
        raise InputLaw("--max-examples must be >= 1")
    if not args.root and not args.file:
        raise InputLaw("pass at least one --root or --file")

    targets = gather(args.root, args.file, args.exclude)
    if not targets:
        raise InputLaw("no .css/.html files in scope (vacuous run)")

    faces: List[Face] = []
    files_with_chunks = 0
    for path in sorted(targets, key=lambda p: p.as_posix()):
        try:
            raw = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            raise InputLaw(f"unreadable file {exc}") from None
        if sfw_scan(raw):
            raise BoundaryLaw("banned vocabulary in scanned content")
        chunks = chunks_of(path, raw)
        files_with_chunks += 1 if chunks else 0
        for label, css in chunks:
            faces.extend(parse_faces(css, label))

    findings, census = audit(faces)
    errors = any(f["severity"] == "error" for f in findings)
    advisories = any(f["severity"] == "advisory" for f in findings)
    rc = 1 if errors or (advisories and args.strict_advisories) else 0

    payload = render_json(findings, census, len(targets), rc)
    if args.json_out:
        out = resolve_input(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(out, payload)
    if args.md_out:
        out = resolve_input(args.md_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(out, render_md(findings, census, len(targets)))
    if args.json_stdout:
        sys.stdout.write(payload)
    if not args.json_stdout and not args.json_out and not args.md_out:
        summary = " · ".join(
            f"{law} {sum(1 for f in findings if f['law'] == law)}"
            for law in LAW_ORDER)
        print(f"[font-fallback] {len(targets)} files, {census['faces']} faces "
              f"— {summary} → rc {rc}")
    return rc


def main() -> None:
    try:
        sys.exit(run())
    except InputLaw as exc:
        print(f"[font-fallback] input error: {exc}", file=sys.stderr)
        sys.exit(2)
    except BoundaryLaw as exc:
        print(f"[font-fallback] boundary refused ({exc})", file=sys.stderr)
        sys.exit(3)


if __name__ == "__main__":
    main()
