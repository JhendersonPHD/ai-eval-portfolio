#!/usr/bin/env python3
"""svg_asset_fixture_gate_cli.py — W309 standalone-SVG ASSET-FIXTURE gate:
pixel MAGNITUDE of hardcoded boxes, joined with scalability and the
accessible name. Read-only, pure stdlib, offline, byte-deterministic.

WHY THIS CLI EXISTS (collision disclosed, not implied)
------------------------------------------------------
Twelve sibling CLIs already grade SVG in this lane, and every one of them
stops at the SAME side of the box: they check whether a viewBox EXISTS and
whether a NAME EXISTS; none ever asks how BIG the authored asset is.

  * ``scripts/check_svg_viewbox_budget.py`` (W103) — V1/V2 own viewBox
    PRESENCE and well-formedness; V3 is a BYTE budget. A 40 KB file that
    declares ``width="20000"`` passes V3 untouched.
  * ``scripts/portfolio_svg_viewbox_audit_cli.py`` (W128) — E1/E2/E3 +
    A1-A4: viewBox validity and accessible-name hygiene. No magnitude.
  * ``scripts/check_svg_viewbox_aspect_cli.py`` (W213) — F1-F3: viewBox
    ratio vs the DECLARED box; F3 gates only ``<= 0`` boxes. It converts
    absolute units to px and then compares RATIOS: a 12 800 px wide
    letterbox-perfect chart is F3-clean and ratio-clean.
  * ``scripts/check_svg_charts.py`` (et6 w289), ``check_svg_a11y_labels.py``
    (W114), ``check_svg_title_a11y.py`` (W336),
    ``svg_role_title_conformance_cli.py`` (W195), ``check_svg_contrast.py``
    (W173 A1/A2/A3) — the NAME/DESC/CONTRAST axis for standalone files.
  * ``tools/check_inline_svg_budget.py``, ``portfolio_inline_svg_title_cli.py``
    (W282) — the INLINE population; this CLI never opens HTML.

The unowned axis is MAGNITUDE and its two joins: (a) a hardcoded absolute
box with NO viewBox is a fixed-size bitmap-in-disguise — W103 V1 calls the
missing viewBox an error and W213 refuses to gate a box without a parseable
viewBox, so the COMPOUND defect (fixed AND unscalable) is filed by nobody;
(b) an oversized asset that ALSO names nothing is the double defect a
content reviewer must catch in one pass — the single-axis ``title absent``
result is census'd here but NOT gated, because W173/W114 own that error.
Pixel magnitude for SVG is gated nowhere in the tree: the only ``max_dim``
laws (``check_portfolio_shots.py``, ``check_social_card_image_assets.py``
A7) measure decoded RASTER images, never an authored SVG box.

Laws (schema ``l3-portfolio/svg-asset-fixture-gate/v1``)
--------------------------------------------------------
  G1 fixture_oversize        [error]    an effective absolute box side
       (inline ``style`` width/height wins over the attribute, W213 A2
       precedent; unitless == px per SVG2, pt/pc/in/cm/mm/q converted)
       exceeds ``--max-dim`` (default 4096 px). A hardcoded 5-digit box
       forces huge rasterizations in previewers, ships a misleading
       intrinsic size to every ``<img>`` that inherits it, and is the
       signature of an uncleaned design-tool export (MDN viewBox: without
       a viewBox an SVG cannot scale to its container; html-eslint
       svg-require-viewbox makes presence a lint rule — magnitude is the
       missing companion).
  G2 fixed_size_unscalable   [error]    the root declares NO viewBox and
       at least one effective absolute width/height: the asset is pinned
       to authored pixels with no user-space to scale from.
  G3 oversize_unnamed        [error]    G1 fired AND the root has no
       accessible name source (non-empty descendant ``<title>`` text
       outside comments, or non-empty root ``aria-label``). The compound
       "huge AND silent" asset. Non-oversized unnamed roots are census
       only — that error axis belongs to W173 A2 / W114.

Advisories (rc-neutral unless ``--strict-advisories``)
------------------------------------------------------
  A1 relative_only_box       every declared box side is relative (%, em,
     rem, vw, vh, ch, auto) or unparseable: magnitude is container-
     dependent, statically ungateable. Recorded, never an error (W213
     relative_box precedent).
  A2 viewbox_axis_incumbent  root has no viewBox and NO absolute box side
     (so G2 cannot fire) — recorded so the W103 V1 rollup cross-checks
     without this CLI re-implementing V1.
  A3 name_axis_incumbent     root carries no name source but is not
     oversized; W173/W114 own that error, this CLI reports coverage only.

Usage:
    svg_asset_fixture_gate_cli.py [--root DIR]... [--include GLOB]...
        [--exclude GLOB]... [--max-dim N] [--strict-advisories]
        [--json] [--md-out F.md] [--json-out F.json] [--quiet]

Exit codes: 0 clean | 1 findings (errors, or advisories under --strict) |
2 usage (no root given that is a directory, bad --max-dim) | 3 protected-
tree path refused (nothing read, path NOT echoed) or banned explicit
vocabulary found in a scanned svg path/content (nothing written).
"""
from __future__ import annotations

import argparse
import fnmatch
import html
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/svg-asset-fixture-gate/v1"
TOOL = "svg_asset_fixture_gate_cli.py"
DEFAULT_ROOT = Path(__file__).resolve().parents[1]  # portfolio root
DEFAULT_MAX_DIM = 4096

BANNED = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"),
          Path("/mnt/backup"))

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})

LAWS = {
    "G1": "fixture_oversize",
    "G2": "fixed_size_unscalable",
    "G3": "oversize_unnamed",
    "A1": "relative_only_box",
    "A2": "viewbox_axis_incumbent",
    "A3": "name_axis_incumbent",
}

_ROOT_TAG_RE = re.compile(r"<svg\b[^>]*>", re.I | re.S)
_ATTR_RE = re.compile(r"""([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*("([^"]*)"|'([^']*)')""")
_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_TITLE_RE = re.compile(r"<title\b[^>]*>(.*?)</title\s*>", re.I | re.S)
_STYLE_DECL_RE = re.compile(r"(width|height)\s*:\s*([^;\"']*)", re.I)
_WORD_RE = re.compile(r"[a-z]+")
# number + optional absolute unit; unitless == px (SVG2 length semantics).
_ABS_LEN_RE = re.compile(r"^([+-]?(?:\d+\.?\d*|\.\d+))\s*(px|pt|pc|in|cm|mm|q)?$",
                         re.I)
_UNIT_TO_PX = {"px": 1.0, "pt": 96.0 / 72.0, "pc": 16.0, "in": 96.0,
               "cm": 96.0 / 2.54, "mm": 96.0 / 25.4, "q": 96.0 / 25.4 / 4.0}


class ProtectedRootError(RuntimeError):
    """A --root resolves onto a banned tree; path never echoed."""


class SfwViolation(RuntimeError):
    """Banned explicit vocabulary in a scanned path or svg body."""


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def _on_banned(p: Path) -> bool:
    s = p.as_posix()
    return any(s == b.as_posix() or s.startswith(b.as_posix() + "/")
               for b in BANNED)


def parse_abs_len(raw: str) -> Tuple[Optional[float], str]:
    """(px_value, kind). kind: 'abs' | 'rel' | 'bad'. 'abs' -> px float."""
    v = raw.strip()
    if not v:
        return None, "bad"
    m = _ABS_LEN_RE.match(v)
    if m:
        unit = (m.group(2) or "px").lower()
        return float(m.group(1)) * _UNIT_TO_PX[unit], "abs"
    if v.lower() == "auto" or re.match(
            r"^[+-]?(\d+\.?\d*|\.\d+)(em|rem|ex|ch|vw|vh|vmin|vmax|%)$",
            v, re.I):
        return None, "rel"
    return None, "bad"


def root_svg_tag(text: str) -> str:
    m = _ROOT_TAG_RE.search(text)
    return m.group(0) if m else ""


def tag_attrs(tag: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in _ATTR_RE.finditer(tag):
        val = m.group(3) if m.group(3) is not None else (m.group(4) or "")
        out[m.group(1).lower()] = html.unescape(val)
    return out


def effective_box(a: Dict[str, str]) -> Dict[str, Tuple[Optional[float], str, str]]:
    """side -> (px, kind, origin) honouring style-over-attribute."""
    style = a.get("style", "")
    decls = {m.group(1).lower(): m.group(2)
             for m in _STYLE_DECL_RE.finditer(style)}
    out = {}
    for side in ("width", "height"):
        if side in decls and decls[side].strip():
            px, kind = parse_abs_len(decls[side])
            out[side] = (px, kind, "style")
        elif side in a and a[side].strip():
            px, kind = parse_abs_len(a[side])
            out[side] = (px, kind, "attr")
        else:
            out[side] = (None, "none", "")
    return out


def has_name_source(text: str, root_attrs: Dict[str, str]) -> bool:
    if root_attrs.get("aria-label", "").strip():
        return True
    body = _COMMENT_RE.sub(" ", text)
    for m in _TITLE_RE.finditer(body):
        inner = re.sub(r"<[^>]+>", " ", m.group(1))
        if html.unescape(inner).strip():
            return True
    return False


def judge_svg_text(rel: str, text: str, max_dim: float) -> Tuple[List[dict], dict]:
    """Findings + census for one standalone svg file body."""
    findings: List[dict] = []
    tag = root_svg_tag(text)
    if not tag:
        return [], {"no_root": 1}
    a = tag_attrs(tag)
    box = effective_box(a)
    abs_sides = {s: v for s, v in box.items() if v[1] == "abs"}
    rel_sides = {s: v for s, v in box.items() if v[1] == "rel"}
    bad_sides = {s: v for s, v in box.items() if v[1] == "bad"}
    has_viewbox = "viewbox" in a
    oversized = {s: v for s, v in abs_sides.items()
                 if v[0] is not None and v[0] > max_dim}
    named = has_name_source(text, a)

    if oversized:
        worst = max(oversized.items(), key=lambda kv: kv[1][0] or 0.0)
        findings.append({
            "file": rel, "law": "G1", "severity": "error",
            "detail": (f"{worst[0]}={worst[1][0]:g}px via {worst[1][2]} "
                       f"exceeds max-dim {max_dim:g}px")})
        if not named:
            findings.append({
                "file": rel, "law": "G3", "severity": "error",
                "detail": "oversized root carries no <title> text and no "
                          "non-empty aria-label"})
    if not has_viewbox and abs_sides:
        dims = "x".join(f"{abs_sides[s][0]:g}" for s in ("width", "height")
                        if s in abs_sides)
        findings.append({
            "file": rel, "law": "G2", "severity": "error",
            "detail": (f"no viewBox and absolute box {dims}px: fixed-size, "
                       f"cannot scale to container")})
    if not has_viewbox and not abs_sides and (rel_sides or bad_sides):
        findings.append({
            "file": rel, "law": "A2", "severity": "advisory",
            "detail": "no viewBox, no gateable absolute box (W103 V1 "
                      "incumbent axis)"})
    if not has_viewbox and not box["width"][1] and not box["height"][1]:
        findings.append({
            "file": rel, "law": "A2", "severity": "advisory",
            "detail": "no viewBox and no box at all (W103 V1 incumbent "
                      "axis)"})
    if not abs_sides and (rel_sides or bad_sides) and has_viewbox:
        findings.append({
            "file": rel, "law": "A1", "severity": "advisory",
            "detail": "declared box is relative/unparseable; magnitude "
                      "container-dependent"})
    if not named and not oversized:
        findings.append({
            "file": rel, "law": "A3", "severity": "advisory",
            "detail": "no name source (W173 A2 / W114 own this error)"})
    return findings, {"no_root": 0}


def iter_svgs(root: Path, includes: List[str],
              excludes: List[str]) -> List[Path]:
    out = []
    for p in root.rglob("*.svg"):
        if any(part.startswith(".") for part in p.relative_to(root).parts):
            continue
        rel = p.relative_to(root).as_posix()
        if includes and not any(fnmatch.fnmatch(rel, g) for g in includes):
            continue
        if any(fnmatch.fnmatch(rel, g) for g in excludes):
            continue
        out.append(p)
    return sorted(out, key=lambda p: p.relative_to(root).as_posix())


def audit_roots(roots: List[Path], max_dim: float, includes: List[str],
                excludes: List[str]) -> Dict[str, Any]:
    files = 0
    no_root = 0
    findings: List[dict] = []
    rel_roots: List[str] = []
    for root in roots:
        rel_roots.append(root.name if root != root.parent else root.as_posix())
        for fp in iter_svgs(root, includes, excludes):
            rel = fp.relative_to(root).as_posix()
            where = f"{rel_roots[-1]}/{rel}" if len(roots) > 1 else rel
            if _on_banned(fp):
                raise ProtectedRootError()
            hit = sfw_scan(where)
            if hit:
                raise SfwViolation(f"banned token {hit!r} in a scanned path")
            try:
                text = fp.read_text(encoding="utf-8", errors="replace")
            except OSError:
                text = ""
            hit = sfw_scan(text)
            if hit:
                raise SfwViolation(f"banned token {hit!r} in svg body {rel}")
            files += 1
            fs, cen = judge_svg_text(where, text, max_dim)
            findings.extend(fs)
            no_root += cen["no_root"]
    findings.sort(key=lambda f: (f["file"], f["law"]))
    by_law = {k: sum(1 for f in findings if f["law"] == k) for k in LAWS}
    return {
        "schema": SCHEMA, "tool": TOOL,
        "roots": rel_roots, "max_dim": max_dim,
        "summary": {
            "files": files, "unparsable_no_root": no_root,
            "errors": sum(1 for f in findings if f["severity"] == "error"),
            "advisories": sum(1 for f in findings
                              if f["severity"] == "advisory"),
            "by_law": by_law,
        },
        "findings": findings,
    }


def render_md(rep: Dict[str, Any]) -> str:
    s = rep["summary"]
    lines = [
        f"# SVG asset-fixture gate ({TOOL}, W309)",
        "",
        f"roots: {', '.join(rep['roots'])} | max-dim: {rep['max_dim']:g}px | "
        f"files: {s['files']} | errors: {s['errors']} | "
        f"advisories: {s['advisories']}",
        "",
        "| law | name | count |",
        "|---|---|---|",
    ]
    for k in LAWS:
        lines.append(f"| {k} | {LAWS[k]} | {s['by_law'][k]} |")
    lines += ["", "| file | law | severity | detail |", "|---|---|---|---|"]
    for f in rep["findings"]:
        det = f["detail"].replace("|", "\\|")
        lines.append(f"| {f['file']} | {f['law']} | {f['severity']} | {det} |")
    if not rep["findings"]:
        lines.append("| - | - | - | clean |")
    lines.append("")
    return "\n".join(lines)


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".w309-",
                               suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp, str(path))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL,
        description="standalone-SVG asset-fixture gate: pixel magnitude "
                    "of hardcoded boxes joined with scalability and the "
                    "accessible name")
    ap.add_argument("--root", type=str, action="append", default=None,
                    help="directory to scan for *.svg (repeatable; "
                         "default: portfolio root)")
    ap.add_argument("--include", action="append", default=[],
                    help="root-relative fnmatch glob (repeatable)")
    ap.add_argument("--exclude", action="append", default=[],
                    help="root-relative fnmatch glob (repeatable)")
    ap.add_argument("--max-dim", type=float, default=DEFAULT_MAX_DIM)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true", help="JSON to stdout")
    ap.add_argument("--md-out", type=str, default=None)
    ap.add_argument("--json-out", type=str, default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    raw_roots = args.root if args.root else [str(DEFAULT_ROOT)]
    roots: List[Path] = []
    for r in raw_roots:
        p = Path(r)
        if _on_banned(p.resolve()) or _on_banned(p):
            print("ERROR: protected-tree path refused (nothing read)",
                  file=sys.stderr)
            return 3
        roots.append(p)
    roots = [p for p in roots if p.is_dir()]
    if not roots:
        print("ERROR: no scan root is a directory", file=sys.stderr)
        return 2
    if args.max_dim <= 0:
        print("ERROR: --max-dim must be positive", file=sys.stderr)
        return 2

    try:
        rep = audit_roots(roots, args.max_dim, args.include, args.exclude)
    except ProtectedRootError:
        print("ERROR: protected-tree path refused (nothing read)",
              file=sys.stderr)
        return 3
    except SfwViolation as e:
        print(f"SFW LAW VIOLATION (nothing written): {e}", file=sys.stderr)
        return 3

    s = rep["summary"]
    rc = 1 if s["errors"] or (args.strict_advisories and s["advisories"]) else 0

    js = json.dumps(rep, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    md = render_md(rep)
    if args.json_out:
        atomic_write(Path(args.json_out), js)
    if args.md_out:
        atomic_write(Path(args.md_out), md)
    if args.json:
        sys.stdout.write(js)
    elif not args.quiet and (args.md_out is None):
        sys.stdout.write(md)
    if not args.quiet and rc:
        print(f"GATE rc={rc}: errors={s['errors']} "
              f"advisories={s['advisories']}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
