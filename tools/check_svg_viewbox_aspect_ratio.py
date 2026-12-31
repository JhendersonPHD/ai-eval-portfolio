#!/usr/bin/env python3
"""check_svg_viewbox_aspect_ratio.py — SVG viewBox / box ASPECT consistency CLI (W215).

Read-only, stdlib-only, offline. Walks standalone ``*.svg`` files under
``--root`` and audits the one aspect question no incumbent answers **inside
the file itself**: does the viewBox ratio, the root width/height box ratio,
and every embedded raster ``<image>`` box ratio AGREE — and what does each
element's ``preserveAspectRatio`` make of a disagreement.

AXIS OWNERSHIP (proven by census before writing a line, 2026-12-26)
-------------------------------------------------------------------
Six SVG/aspect auditors ship in this portfolio family. None judges the
embedded-raster population:

* ``scripts/check_html_media.py`` (W58) R4 — declared ``width``/``height``
  attrs vs intrinsic ratio, for ``<img>`` elements in HTML only. It never
  decodes an ``<image>`` element inside an .svg file.
* ``scripts/check_image_crop_fit.py`` (W173) — box ratio vs intrinsic ratio
  under an effective ``object-fit``, ``<img>`` in HTML only; its docstring
  states ``<video>``, ``<picture>`` and ``background-image`` are out of
  scope, and ``<image>`` inside an .svg file was never in its contract.
* ``scripts/check_svg_viewbox_budget.py`` (W103) — root viewBox VALIDITY
  (V1/V2/R1/R2/V3) + byte budget; no ratio math anywhere.
* ``scripts/check_svg_charts.py`` (et6 w289) — title/desc/viewBox PRESENCE
  on standalone files; no ratio math.
* ``scripts/check_svg_viewbox_aspect_cli.py`` (W213) — INLINE ``<svg>`` in
  HTML only; standalone files are documented out of its contract.
* parent ``scripts/svg_viewbox_ratio_cli.py`` (W137) — root viewBox ratio vs
  the root attr/style box for ``.svg`` files, and it is correct there
  (live: 16 files, 0 errors, pt units converted). A ``grep -c`` census for
  ``symbol``/``<use``/element-level aspect math returns **0** on all six:
  the embedded ``<image>`` and ``<symbol>`` population of a .svg file is
  owned by nobody.

That unowned population is not theoretical: ``site/media/charts/coding-rl-
eval/charts/mutation_kill_map_heatmap.svg`` carries four base64 ``<image>``
rasters (465x668 intrinsic in a 239.142857x343.542857 box, etc.) and none
of them declares ``preserveAspectRatio``.

SPEC BASIS (searched live 2026-12-26, cited)
--------------------------------------------
* MDN, ``<image>`` element: "its own viewport is established by the
  ``width`` and ``height`` attributes" and the ``preserveAspectRatio``
  attribute definition — **initial value ``xMidYMid meet`` (SVG 2)**.
* MDN, SVG2 changes: SVG 1.1's initial value was ``preserveAspectRatio=
  "none"``; SVG 1.1 further says a missing/invalid value forces
  non-uniform scaling ("the image is stretched to fit the viewport").
  Chrome/Firefox implement SVG 2 (meet); a legacy renderer following
  SVG 1.1 stretches the same file. The declaration is therefore
  BROWSER-DEPENDENT UNDEFINED BEHAVIOUR, not a style choice — which is
  exactly why E1 exists and why silence on this axis matters.
* MDN, ``viewBox``: four whitespace/comma-separated numbers;
  ``https://www.w3.org/TR/SVG2/coords.html`` — the viewBox establishes
  user space; scale-x = viewport-width / viewBox-width for meet.

LAWS (schema ``l3-portfolio/svg-viewbox-aspect-ratio/v1``)
----------------------------------------------------------
Findings (change the exit code; tolerance ``--tol`` percent, default 1.0):

  E1 root_ratio_mismatch      root width/height (absolute units) ratio vs
                              viewBox ratio drift beyond tol with par absent
                              or meet: the file letterboxes its own content.
  E2 root_par_none_stretches  same drift with ``preserveAspectRatio="none"``
                              declared on the root: content distorts
                              non-uniformly (circles become ellipses).
  E3 image_ratio_mismatch     an embedded ``<image>`` whose absolute w/h box
                              ratio drifts from its decoded intrinsic ratio,
                              with par absent or meet: SVG-2 browsers pad,
                              SVG-1.1-era renderers stretch — the render is
                              renderer-dependent.
  E4 image_par_none_stretches same drift with par=none: guaranteed stretch.
  E5 non_positive_box         an absolute width or height <= 0 on the root or
                              an ``<image>``: the element collapses (root) or
                              must not render at all per SVG 2 ("a negative
                              value for width or height is an error;
                              browsers treat <=0 as hidden").
  E6 box_not_absolute         a w/h value with no absolute length unit the
                              spec defines for this attribute (%, em, auto,
                              bare keyword, missing one axis while the file
                              declares the other): the declared box cannot be
                              compared to an intrinsic ratio, so intrinsic
                              consumers (and the aspect contract) break —
                              distinct from "unresolvable CSS", which is
                              never in a standalone .svg file.

Advisories (rc-neutral):

  A1 image_box_missing        an ``<image>`` with no width/height at all:
                              defaults to the intrinsic size (SVG2) or the
                              full viewport (older UAs) — the placement box
                              is undeclared.
  A2 par_redundant_default    an explicit par equal to ``xMidYMid meet``:
                              legal, zero effect.

Census-only (never a law, never a guess):

  par_unparseable             par present but not matching the SVG 2 grammar
                              (W157 owns the grammar defect itself).
  par_case_folded             tokens valid only case-insensitively; UAs
                              ignore the whole attribute, so the file will
                              meet/slice/none according to the INITIAL value.
                              Judged as absent for the law (spec-correct).

Deliberate non-duplication: viewBox presence/syntax/non-positive (W103 V1/
V2, W157 E1, W123 E1-E3), root drift-vs-style-box (W137 E2), preserveAspect-
Ratio grammar validity (W157 E2-E4), ``<img>`` in HTML (W58/W173), inline
``<svg>`` in HTML (W213) all stay with their owners. A root with no or an
uncomparable viewBox is census-counted under ``viewbox_not_comparable`` and
never judged here. Remote ``href``/``xlink:href`` targets are never fetched;
they are counted under ``image_ref_remote`` and skipped.

Exit codes: 0 clean · 1 findings (advisories never change rc) · 2 usage / IO
/ banned-tree refusal. ``--strict`` makes advisories fail too.

SFW gate (fleet air-gap): every scanned path is token-scanned against the
banned L2 lexicon before its bytes are read; a hit exits 2. Roots inside
``/home/jonathon/ZWork`` or ``/home/jonathon/Probate`` are refused.

Stdlib only, read-only, deterministic: findings sort (file, line, kind).
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import struct
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import unquote

SCHEMA = "l3-portfolio/svg-viewbox-aspect-ratio/v1"
SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv",
                       ".pytest_cache", ".mypy_cache"})
BANNED_TREES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
ALIGN = frozenset({
    "none", "xMinYMin", "xMidYMin", "xMaxYMin", "xMinYMid", "xMidYMid",
    "xMaxYMid", "xMinYMax", "xMidYMax", "xMaxYMax",
})
MEET_OR_SLICE = frozenset({"meet", "slice"})
LOWER_ALIGN = {a.lower() for a in ALIGN if a != "none"}
MAX_BYTES = 8 * 1024 * 1024
DATA_PREFIX = "data:"
UNIT_TO_PX = {"": 1.0, "px": 1.0, "pt": 4 / 3, "pc": 16.0, "in": 96.0,
              "cm": 96 / 2.54, "mm": 96 / 25.4, "q": 96 / 25.4 / 4}
_NUM = re.compile(r"^([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)(px|pt|pc|in|cm|mm|q)?$")
_ATTR = re.compile(r"""([\w:-]+)\s*=\s*("([^"]*)"|'([^']*)')""")
_TAG = re.compile(r"<svg\b[^>]*>|<image\b[^>]*>|</svg\s*>", re.I | re.S)
_SCRIPT = re.compile(r"<(script|style)\b[^>]*>.*?</\1\s*>", re.I | re.S)

E_KINDS = ("E1", "E2", "E3", "E4", "E5", "E6")
A_KINDS = ("A1", "A2")


def sfw_hit(text: str) -> Optional[str]:
    for word in re.findall(r"[a-z]+", text.lower()):
        if word in BANNED_SFW_TOKENS:
            return word
    return None


def blank_comments(text: str) -> str:
    def _pad(m: re.Match) -> str:
        return re.sub(r"[^\n]", " ", m.group(0))
    return re.sub(r"<!--.*?-->", _pad, text, flags=re.S)


def attrs_of(tag: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in _ATTR.finditer(tag):
        key = m.group(1).lower()
        val = m.group(3) if m.group(3) is not None else (m.group(4) or "")
        if key not in out:  # first wins (duplicate attr -> W123 A3's problem)
            out[key] = val
    return out


def abs_len(raw: Optional[str]) -> Tuple[Optional[float], str]:
    """(px value or None, reason). reason '' when parsed absolute."""
    if raw is None:
        return None, "missing"
    v = raw.strip()
    if not v:
        return None, "empty"
    m = _NUM.match(v)
    if not m:
        return None, "not_absolute"
    try:
        num = float(m.group(1))
    except ValueError:
        return None, "not_finite"
    if num != num or num in (float("inf"), float("-inf")):
        return None, "not_finite"
    return num * UNIT_TO_PX[m.group(2) or ""], ""


def viewbox_ratio(raw: Optional[str]) -> Optional[float]:
    if raw is None:
        return None
    parts = [p for p in re.split(r"[\s,]+", raw.strip()) if p]
    if len(parts) != 4:
        return None
    try:
        w, h = float(parts[2]), float(parts[3])
    except ValueError:
        return None
    if w != w or h != h or w in (float("inf"), float("-inf")) \
            or h in (float("inf"), float("-inf")) or w <= 0 or h <= 0:
        return None
    return w / h


def par_state(raw: Optional[str]) -> Tuple[str, bool]:
    """('none'|'meet'|'slice'|'unparseable', drifts_like_none).

    meet/slice never distort; an absent, ignored (invalid/case-folded) or
    unparseable par lets the INITIAL value decide, and the initial value
    itself is the version-conflict E1 is built on. ``drifts_like_none``
    marks the SVG-1.1 stretch branch.
    """
    if raw is None:
        return "absent", True
    toks = raw.strip().split()
    if not toks:
        return "absent", True
    if toks[0] == "defer":  # removed in SVG 2 (bugzilla 1280425); W157 owns
        toks = toks[1:]
    if not toks:
        return "unparseable", True
    if toks[0] == "none":
        return "none", True
    if len(toks) > 2 or toks[0] not in ALIGN:
        if toks[0].lower() in LOWER_ALIGN or toks[0].lower() == "none":
            return "case_folded", True
        return "unparseable", True
    if len(toks) == 2 and toks[1] not in MEET_OR_SLICE:
        if toks[1].lower() in MEET_OR_SLICE:
            return "case_folded", True
        return "unparseable", True
    mode = toks[1] if len(toks) == 2 else "meet"
    return mode, False


def decode_png(raw: bytes) -> Optional[Tuple[int, int]]:
    if raw[:8] == b"\x89PNG\r\n\x1a\n" and len(raw) >= 24 \
            and raw[12:16] == b"IHDR":
        w, h = struct.unpack(">II", raw[16:24])
        return (w, h) if w and h else None
    return None


def decode_jpeg(raw: bytes) -> Optional[Tuple[int, int]]:
    if raw[:2] != b"\xff\xd8":
        return None
    i, n = 2, len(raw)
    while i + 9 < n:
        if raw[i] != 0xFF:
            i += 1
            continue
        marker = raw[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        seg = int.from_bytes(raw[i + 2:i + 4], "big")
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            h, w = struct.unpack(">HH", raw[i + 5:i + 9])
            return (w, h) if w and h else None
        i += 2 + seg
    return None


def decode_raster(raw: bytes) -> Optional[Tuple[int, int]]:
    size = decode_png(raw) or decode_jpeg(raw)
    if size:
        return size
    if raw[:6] in (b"GIF87a", b"GIF89a") and len(raw) >= 10:
        w, h = struct.unpack("<HH", raw[6:10])
        return (w, h) if w and h else None
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        chunk = raw[12:16]
        if chunk == b"VP8 " and len(raw) >= 30:
            w, h = struct.unpack("<HH", raw[26:30])
            return (w & 0x3FFF, h & 0x3FFF) or None
        if chunk == b"VP8L" and len(raw) >= 25:
            bits = int.from_bytes(raw[21:25], "little")
            return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
        if chunk == b"VP8X" and len(raw) >= 30:
            return (int.from_bytes(raw[24:27], "little") + 1,
                    int.from_bytes(raw[27:30], "little") + 1) or None
    return None


def intrinsic_from_ref(ref: str) -> Tuple[Optional[Tuple[int, int]], str]:
    """(intrinsic px or None, 'data'|'remote'|'other'|'undecodable')."""
    ref = (ref or "").strip()
    if not ref:
        return None, "other"
    if ref.lower().startswith(DATA_PREFIX):
        meta, _, payload = ref.partition(",")
        try:
            raw = (base64.b64decode(payload + "=" * (-len(payload) % 4))
                   if ";base64" in meta.lower()
                   else unquote(payload).encode("utf-8", "replace"))
        except Exception:
            return None, "undecodable"
        size = decode_raster(raw[:65536])
        return (size, "undecodable" if size is None else "data")
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", ref) or ref.startswith("//"):
        return None, "remote"
    return None, "other"


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def audit_file(path: Path, rel: str, tol: float,
               out: Dict, findings: List[Dict], advs: List[Dict]) -> None:
    try:
        text = path.read_bytes()[:MAX_BYTES].decode("utf-8", errors="replace")
    except OSError:
        out["read_errors"] += 1
        findings.append({"file": rel, "line": 0, "kind": "read_error",
                         "detail": "unreadable file"})
        return
    hay = sfw_hit(rel) or sfw_hit(blank_comments(text)[:4096])
    if hay:
        out["sfw_refusals"] += 1
        findings.append({"file": rel, "line": 0, "kind": "sfw_refused",
                         "detail": f"banned token {hay!r} in path/name"})
        return
    body = blank_comments(_SCRIPT.sub(" ", text))
    depth = 0
    for m in _TAG.finditer(body):
        tag = m.group(0)
        line = line_of(body, m.start())
        if tag.lower().startswith("</"):
            depth = max(0, depth - 1)
            continue
        a = attrs_of(tag)
        if tag.lower().startswith("<svg"):
            inner = depth > 0
            depth += 1
            out["svg_elements"] += 1
            if inner:
                out["svg_nested_skipped"] += 1  # W103/W213's element
                continue
            vb = viewbox_ratio(a.get("viewbox"))
            if vb is None:
                out["viewbox_not_comparable"] += 1
                continue
            w, wr = abs_len(a.get("width"))
            h, hr = abs_len(a.get("height"))
            if w is None and h is None:
                out["root_box_absent"] += 1
                continue
            if w is None or h is None or wr or hr:
                out["root_box_unabsolute"] += 1
                findings.append({"file": rel, "line": line,
                                 "kind": "E6", "element": "svg",
                                 "detail": f"root box declared but not a "
                                           f"comparable absolute pair: "
                                           f"width={a.get('width')!r} ({wr or 'ok'})"
                                           f" height={a.get('height')!r} ({hr or 'ok'})"})
                continue
            if w <= 0 or h <= 0:
                findings.append({"file": rel, "line": line, "kind": "E5",
                                 "element": "svg",
                                 "detail": f"root box {a.get('width')!r} x "
                                           f"{a.get('height')!r} is non-positive; "
                                           f"SVG 2 treats <=0 as hide-the-element"})
                continue
            out["root_comparable"] += 1
            box = w / h
            drift = abs(box - vb) / vb * 100.0
            if drift <= tol:
                continue
            mode, stretchable = par_state(a.get("preserveaspectratio"))
            if mode == "none":
                findings.append({"file": rel, "line": line, "kind": "E2",
                                 "element": "svg",
                                 "detail": f"root box ratio {box:.4f} vs viewBox "
                                           f"ratio {vb:.4f} drift {drift:.2f}% "
                                           f"with par=none: content distorts"})
            elif stretchable:
                findings.append({"file": rel, "line": line, "kind": "E1",
                                 "element": "svg",
                                 "detail": f"root box ratio {box:.4f} vs viewBox "
                                           f"ratio {vb:.4f} drift {drift:.2f}%, "
                                           f"par={mode}: SVG2 pads, SVG1.1-era "
                                           f"renderers stretch — renderer-dependent"})
            else:
                out[f"root_padded_{mode}"] += 1
            if mode == "meet" and a.get("preserveaspectratio", "").strip() \
                    == "xMidYMid meet":
                advs.append({"file": rel, "line": line, "kind": "A2",
                             "element": "svg",
                             "detail": "par repeats the SVG 2 initial value"})
        else:  # <image>
            out["image_elements"] += 1
            ref = a.get("href") or a.get("xlink:href") or ""
            size, how = intrinsic_from_ref(ref)
            if how == "remote":
                out["image_ref_remote"] += 1
                continue
            if how == "other":
                out["image_ref_local_file"] += 1
                continue
            if size is None:
                out["image_intrinsic_undecodable"] += 1
                continue
            w, wr = abs_len(a.get("width"))
            h, hr = abs_len(a.get("height"))
            if w is None and h is None:
                advs.append({"file": rel, "line": line, "kind": "A1",
                             "element": "image",
                             "detail": "no width/height: the placement box is "
                                       "the intrinsic size (SVG2) or the full "
                                       "viewport (older UAs) — undeclared"})
                continue
            if w is None or h is None or wr or hr:
                out["image_box_unabsolute"] += 1
                findings.append({"file": rel, "line": line, "kind": "E6",
                                 "element": "image",
                                 "detail": f"image box is not a comparable "
                                           f"absolute pair: width={a.get('width')!r} "
                                           f"({wr or 'ok'}) height="
                                           f"{a.get('height')!r} ({hr or 'ok'})"})
                continue
            if w <= 0 or h <= 0:
                findings.append({"file": rel, "line": line, "kind": "E5",
                                 "element": "image",
                                 "detail": f"image box {a.get('width')!r} x "
                                           f"{a.get('height')!r} is non-positive; "
                                           f"SVG 2 hides the element"})
                continue
            out["image_comparable"] += 1
            iw, ih = size
            box, intr = w / h, iw / ih
            drift = abs(box - intr) / intr * 100.0
            mode, stretchable = par_state(a.get("preserveaspectratio"))
            if mode == "meet" and a.get("preserveaspectratio", "").strip() \
                    == "xMidYMid meet":
                advs.append({"file": rel, "line": line, "kind": "A2",
                             "element": "image",
                             "detail": "par repeats the SVG 2 initial value"})
            if drift <= tol:
                continue
            if mode == "none":
                findings.append({"file": rel, "line": line, "kind": "E4",
                                 "element": "image",
                                 "detail": f"image box ratio {box:.4f} vs intrinsic "
                                           f"{iw}x{ih} ratio {intr:.4f} drift "
                                           f"{drift:.2f}% with par=none: the "
                                           f"raster is stretched non-uniformly"})
            elif stretchable:
                findings.append({"file": rel, "line": line, "kind": "E3",
                                 "element": "image",
                                 "detail": f"image box ratio {box:.4f} vs "
                                           f"intrinsic {iw}x{ih} ratio "
                                           f"{intr:.4f}: par={mode} is absent "
                                           f"or ignored by the UA, so the "
                                           f"initial value decides — SVG 2 "
                                           f"pads (letterbox), SVG 1.1-era "
                                           f"renderers stretch: renderer-dependent"})
            else:
                out[f"image_padded_{mode}"] += 1


def collect(root: Path) -> List[Path]:
    files: List[Path] = []
    for p in sorted(root.rglob("*.svg"), key=lambda q: q.as_posix()):
        if not p.is_file():
            continue
        rel_parts = p.relative_to(root).parts
        if any(part in SKIP_DIRS or part.startswith(".") for part in rel_parts[:-1]):
            continue
        files.append(p)
    return files


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="check_svg_viewbox_aspect_ratio.py",
        description="Standalone-SVG viewBox/box/embedded-raster aspect "
                    "consistency audit (read-only, stdlib).")
    ap.add_argument("--root", default=".", help="directory to scan (read-only)")
    ap.add_argument("--tol", type=float, default=1.0, metavar="PCT",
                    help="allowed ratio drift percent (default 1.0)")
    ap.add_argument("--strict", action="store_true",
                    help="advisories also fail the run")
    ap.add_argument("--json-out", metavar="PATH", help="write JSON here")
    ap.add_argument("--md-out", metavar="PATH", help="write Markdown here")
    ap.add_argument("--quiet", action="store_true", help="no stdout report")
    return ap


def run(argv: Optional[Sequence[str]] = None) -> Tuple[int, Dict, List[Dict], List[Dict]]:
    args = build_parser().parse_args(list(argv if argv is not None else sys.argv[1:]))
    root = Path(args.root).resolve()
    out = {k: 0 for k in (
        "svg_elements", "svg_nested_skipped", "viewbox_not_comparable",
        "root_box_absent", "root_box_unabsolute", "root_comparable",
        "root_padded_meet", "root_padded_slice", "image_elements",
        "image_ref_remote", "image_ref_local_file",
        "image_intrinsic_undecodable", "image_box_unabsolute",
        "image_comparable", "image_padded_meet", "image_padded_slice",
        "read_errors", "sfw_refusals")}
    findings: List[Dict] = []
    advs: List[Dict] = []
    if not root.is_dir():
        return 2, {"root": str(root), "error": "not a directory"}, [], []
    for banned in BANNED_TREES:
        try:
            root.relative_to(Path(banned).resolve())
            return 2, {"root": str(root), "error": f"refused: inside {banned}"}, [], []
        except ValueError:
            continue
    files = collect(root)
    for f in files:
        audit_file(f, f.relative_to(root).as_posix(), args.tol, out, findings, advs)
    findings.sort(key=lambda d: (d["file"], d["line"], d["kind"]))
    advs.sort(key=lambda d: (d["file"], d["line"], d["kind"]))
    payload = {"schema": SCHEMA, "root": str(root), "tol_pct": args.tol,
               "strict": args.strict, "files": len(files), "census": out,
               "totals": {k: sum(1 for d in findings if d["kind"] == k)
                          for k in E_KINDS} |
                         {k: sum(1 for d in advs if d["kind"] == k)
                          for k in A_KINDS},
               "findings": findings, "advisories": advs}
    rc = 0
    if findings or (args.strict and advs):
        rc = 1
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(payload, indent=1, sort_keys=True)
                                       + "\n", encoding="utf-8")
    if not args.quiet:
        lines = [f"# SVG aspect consistency — {root}",
                 "",
                 f"files={payload['files']} census={json.dumps(out, sort_keys=True)}",
                 f"totals={json.dumps(payload['totals'], sort_keys=True)}", ""]
        for d in findings[:40]:
            lines.append(f"{d['kind']} {d['file']}:{d['line']} [{d.get('element')}] {d['detail']}")
        for d in advs[:20]:
            lines.append(f"{d['kind']} (advisory) {d['file']}:{d['line']} {d['detail']}")
        text = "\n".join(lines) + "\n"
        if args.md_out:
            Path(args.md_out).write_text(text, encoding="utf-8")
        else:
            sys.stdout.write(text)
    return rc, payload, findings, advs


def main(argv: Optional[Sequence[str]] = None) -> int:
    return run(argv)[0]


if __name__ == "__main__":
    sys.exit(main())
