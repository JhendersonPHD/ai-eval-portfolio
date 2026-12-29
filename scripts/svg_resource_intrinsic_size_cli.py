#!/usr/bin/env python3
"""svg_resource_intrinsic_size_cli.py — W351 standalone-SVG RESOURCE-SIZING
gate: the SVG file's own declarations JOINED to how the page references it.

Read-only, pure stdlib, offline, no clock, no network, no pixels, byte-
deterministic (sort_keys + fixed finding order).

WHY THIS AXIS IS UNOWNED (collision mapped before writing, not after).
Twelve SVG tools already ship in scripts/. Every one grades the SVG
DOCUMENT and stops there:

  * check_svg_viewbox_budget.py (W103)   — viewBox presence/parseability +
      byte budget on standalone files. Never asks WHO references the file.
  * svg_asset_fixture_gate_cli.py (W309) — pixel MAGNITUDE of hardcoded
      boxes + the name join, per file. Reads no reference site.
  * check_svg_viewbox_aspect_cli.py (W213) — viewBox ratio vs the w/h
      attributes OF THE SAME TAG, inline HTML population.
  * svg_viewport_box_consistency_cli.py (W339) — resolved CSS box vs the
      viewBox for INLINE <svg> elements. An <img src="x.svg"> element gets
      no viewport-box law here: the tool walks <svg> start tags only.
  * svg_viewbox_title_host_cli.py (W492), svg_role_title_conformance_cli.py,
      check_svg_title_a11y.py, portfolio_svg_viewbox_audit_cli.py —
      name/role/host-element laws INSIDE the markup.
  * port_svg_viewbox_clip_cli.py, svg_node_precision_budget_cli.py,
      svg_path_complexity_cli.py — geometry axes.
  * asset_reachability_closure_cli.py (W481) — is a file referenced at all;
      never how, never with what box.

None of them joins the two sides of the seam. An .svg file is not one
artifact; it is up to THREE, and the browser contract changes with the
context (SVG 2 § "SVG images", W3C Intrinsic Sizing wiki):

  referenced via <img>/<embed>/CSS url()  -> SECURE STATIC mode: scripts
      MUST NOT run, external references MUST NOT load; the image box is
      sized from the file's INTRINSIC size — width/height attributes in
      absolute units; if absent, engines diverge on whether the viewBox
      supplies a ratio (Chromium yes, WebKit historically falls back to
      the 300x150 default object size).
  referenced via <object>                -> dynamic browsing context:
      scripts DO run. Same file, different behaviour, no markup change.
  referenced via <link rel=icon>          -> rasterised tiny; no box laws
      apply here (favicon context is counted, never gated).

LAWS (schema ``l3-portfolio/svg-resource-intrinsic-size/v1``).

  R1 undefined_intrinsic_size   ERROR (no ratio anywhere) / ADVISORY
      (viewBox-only). An <img>/<object>/<embed> reference with NO reserved
      box on the tag (width+height attrs or inline style on both axes) and
      a file with no absolute width+height attributes. Neither axis is
      knowable before the file loads, so layout reflows at paint time —
      CLS. With a viewBox the engines at least disagree about the ratio
      (advisory); with neither attrs nor viewBox, every engine uses the
      300x150 default object size (error).
  R2 img_box_ratio_conflict     ERROR. The reference tag reserves BOTH
      axes and the reserved ratio disagrees with the file's determinable
      intrinsic ratio beyond --tol. In image mode the element box BECOMES
      the SVG viewport: preserveAspectRatio="meet"/absent -> dead-space
      bars around the art; "none"/"slice" variants -> the drawing itself
      is stretched (text and strokes included). Detail names which.
  R3 dead_promise_in_static_ctx ERROR. The file ships a capability that
      secure-static mode deletes — <script>, an <a> link target,
      <foreignObject>, an external href/url() (http:, //host) — and is
      referenced via <img>/<embed>/CSS url(). Renders "fine": the missing
      interaction leaves no console error in any engine.
  R4 nameless_resource          ERROR. The file carries no <title> with
      content AND the <img> reference has NO alt attribute at all and no
      aria-label/aria-labelledby/role=presentation|none/whole-tag <a>
      wrapper. alt="" (decorative) and any text alt SUPPRESS the law:
      missing-alt means the author never decided — the double blind spot
      (no name inside, undecided name outside) is what no single-side
      tool sees.
  R5 css_bg_no_ratio            ADVISORY. CSS url(x.svg) in a background*/
      mask* declaration with no background-size/mask-size in the same
      block, on a file with no absolute attrs AND no viewBox: paint size
      is default-object-size, engine-graded.

COUNTED, NOT GATED (owned elsewhere, disclosed per W309 precedent):
viewBox presence/malformedness (W103 V1/V2), dangling refs (W481),
byte budget (W103 V3), case mismatch like lowercase ``viewbox`` on a
standalone XML-parsed file (W492 H4), title QUALITY (svg_name_quality).
Inline <svg> in HTML is out of scope entirely (W339/W213 own it).

rc law: 0 no findings; 1 >=1 error, or any finding with --strict;
2 input law (no root, non-dir root, tol<0, top<1, out file inside a
scanned root, unresolved --root symlink escape); 3 boundary law —
protected tree, raw RFC1918 LAN literal, or banned explicit token in
scanned content — fail-closed, nothing written.

Usage:
  python3 scripts/svg_resource_intrinsic_size_cli.py --root site --root runs \
      --json-out /tmp/w351.json --md-out reports/W351-SVG-RESOURCE.md
  knobs: --tol 0.02  --strict  --top N  --json  --exclude GLOB...
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/svg-resource-intrinsic-size/v1"
VERSION = "1.0.0"
TOOL = "svg_resource_intrinsic_size_cli"

PROTECTED_PREFIXES = (
    "/home/jonathon/ZWork", "/home/jonathon/Probate",
    "/mnt/backup", "koopa:/mnt/backup",
)
LAN_RE = re.compile(                       # RFC1918 only; 127.0.0.1 in
    r"\b(?:10(?:\.\d{1,3}){3}|"            # docs is loopback, not a secret
    r"192\.168(?:\.\d{1,3}){2}|"
    r"172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})\b")
BANNED_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})

LAW_ORDER = ("R1", "R2", "R3", "R4", "R5")
LAW_CODE = {"R1": "undefined_intrinsic_size", "R2": "img_box_ratio_conflict",
            "R3": "dead_promise_in_static_ctx", "R4": "nameless_resource",
            "R5": "css_bg_no_ratio"}
SEVERITY = {"R1": "error", "R2": "error", "R3": "error", "R4": "error",
            "R5": "advisory"}


class InputLaw(Exception):
    pass


class BoundaryLaw(Exception):
    pass


# --------------------------------------------------------------- scanning
def _check_boundary_path(p: Path) -> None:
    s = str(p)
    for pref in PROTECTED_PREFIXES:
        if s == pref or s.startswith(pref.rstrip("/") + "/"):
            raise BoundaryLaw(
                f"refusing to read a protected tree (name only: {pref!r})")


def _guard_content(where: str, text: str) -> None:
    m = LAN_RE.search(text)
    if m:
        raise BoundaryLaw(f"raw RFC1918 literal in scanned content: {where}")
    for pref in PROTECTED_PREFIXES:
        if pref in text:
            # name-only echo: the prefix itself, never surrounding content
            raise BoundaryLaw(f"protected tree path in scanned content: "
                              f"{where} (name: {pref!r})")
    low = text.lower()
    for tok in BANNED_TOKENS:
        if re.search(rf"\b{tok}\b", low):
            raise BoundaryLaw(f"banned explicit token in scanned "
                              f"content: {where}")


def iter_files(roots: Sequence[Path], excludes: Sequence[str]
               ) -> Tuple[List[Path], List[Path], List[Path]]:
    html: List[Path] = []
    css: List[Path] = []
    svg: List[Path] = []
    for root in roots:
        for p in sorted(root.rglob("*")):
            if not p.is_file():
                continue
            rel = str(p.relative_to(root))
            if any(fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(
                    p.name, g) for g in excludes):
                continue
            suf = p.suffix.lower()
            if suf in (".html", ".htm"):
                html.append(p)
            elif suf == ".css":
                css.append(p)
            elif suf == ".svg":
                svg.append(p)
    return html, css, svg


ATTR_RE = re.compile(r'([a-zA-Z:_][\w:.:-]*)\s*=\s*'
                     r'("([^"]*)"|\'([^\']*)\'|([^\s"\'>]+))')


def parse_attrs(tag: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in ATTR_RE.finditer(tag):
        key = m.group(1).lower()
        val = m.group(3) if m.group(3) is not None else (
            m.group(4) if m.group(4) is not None else m.group(5))
        if key not in out:                     # first occurrence wins
            out[key] = val
    return out


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1



# ------------------------------------------------- the SVG side of the seam
ABS_UNIT_RE = re.compile(r"^\d+(?:\.\d+)?(?:px)?$")


def _abs_len(v: Optional[str]) -> Optional[float]:
    if v is None:
        return None
    v = v.strip().lower()
    if not ABS_UNIT_RE.match(v):               # % em rem vw pt => not intrinsic
        return None
    return float(v.rstrip("px") or "0") if v.endswith("px") else float(v)


class SvgAsset:
    """Everything this tool reads from a standalone .svg file."""

    def __init__(self, text: str, rel: str) -> None:
        self.rel = rel
        m = re.search(r"<svg\b[^>]*>", text, re.I)
        self.has_root = m is not None
        self.attrs = parse_attrs(m.group(0)) if m else {}
        self.w = _abs_len(self.attrs.get("width"))
        self.h = _abs_len(self.attrs.get("height"))
        vb = (self.attrs.get("viewbox") or "").replace(",", " ").split()
        self.vbw: Optional[float] = None
        self.vbh: Optional[float] = None
        if len(vb) == 4:
            try:
                self.vbw, self.vbh = float(vb[2]), float(vb[3])
            except ValueError:
                pass
        par = (self.attrs.get("preserveaspectratio") or "meet").strip().lower()
        self.par = par
        self.has_title = re.search(r"<title[^>]*>\s*\S", text) is not None
        low = text.lower()
        self.dead_promises: List[str] = []
        if "<script" in low:
            self.dead_promises.append("<script>")
        if re.search(r"<a[\s>]", low):
            self.dead_promises.append("<a href> (never activates)")
        if "<foreignobject" in low:
            self.dead_promises.append("<foreignObject>")
        if re.search(r"""(?:xlink:)?href\s*=\s*["'](?:https?:)?//""", low):
            self.dead_promises.append("external href")
        if re.search(r"""url\(\s*["']?(?:https?:)?//""", low):
            self.dead_promises.append("external url()")
        if re.search(r"""@import|<link[^>]+href\s*=""", low):
            self.dead_promises.append("external css")

    # intrinsic contracts -------------------------------------------------
    def intrinsic_ratio(self) -> Optional[float]:
        if self.w and self.h:
            return self.w / self.h
        if self.vbw and self.vbh:
            return self.vbw / self.vbh
        return None

    def has_intrinsic_size(self) -> bool:
        return bool(self.w and self.h)


# ------------------------------------------------- the page side of the seam
TAG_RE = re.compile(r"<(img|object|embed|link)\b([^>]*)/?>", re.I)
STYLE_ATTR_RE = re.compile(r'style\s*=\s*"([^"]*)"', re.I)
CSS_URL_RE = re.compile(
    r"url\(\s*[\"']?([^\"')]+?)[\"']?\s*\)")
CSS_DECL_RE = re.compile(r"([a-zA-Z-]+)\s*:\s*([^;{}]+)")


def style_wh(vals: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in CSS_DECL_RE.finditer(vals or ""):
        out.setdefault(m.group(1).lower().strip(), m.group(2).strip())
    return out


DANGLING = "!dangling!"


def resolve_src(src: str, base_dir: Path,
                roots: Sequence[Path]) -> Optional[str]:
    src = strip_src(src)
    if not src or src.startswith(("data:", "http:", "https:", "//", "mailto:")):
        return None
    if not src.lower().endswith(".svg"):
        return None          # raster / other: not this tool's subject
    cand = Path(src)
    tries: List[Path] = []
    if cand.is_absolute():
        for r in roots:
            tries.append(r / src.lstrip("/"))
    else:
        tries.append((base_dir / src).resolve())
        for r in roots:
            tries.append(r / src)
    for t in tries:
        try:
            if t.is_file():
                for r in roots:
                    try:
                        return str(t.resolve().relative_to(r.resolve()))
                    except ValueError:
                        continue
                return str(t)
        except OSError:
            continue
    return DANGLING + src    # .svg-shaped but nothing on disk (W481 owns it)


def strip_src(src: str) -> str:
    src = src.strip()
    # a referrer query bust like x.svg?v=3, or x.svg#id for <use>/<object>
    src = src.split("?", 1)[0].split("#", 1)[0]
    src = src.split("&", 1)[0] if "%23" in src else src
    return src.strip()


class Reference:
    def __init__(self, page: str, line: int, kind: str, target_rel: str,
                 attrs: Dict[str, str], style: Dict[str, str],
                 wrapped: bool = False) -> None:
        self.page = page
        self.line = line
        self.kind = kind                # img | object | embed | css | favicon
        self.target = target_rel
        self.attrs = attrs
        self.style = style
        self.wrapped = wrapped          # img sits inside an <a>…</a> span


def scan_html(p: Path, root: Path, text: str,
              roots: Sequence[Path]) -> List[Reference]:
    rel = str(p.relative_to(root))
    refs: List[Reference] = []
    anchor_spans = [(m.start(), m.end()) for m in re.finditer(
        r"<a\b[^>]*>.*?</a\s*>", text, re.I | re.S)]
    for m in TAG_RE.finditer(text):
        kind = m.group(1).lower()
        a = parse_attrs(m.group(2))
        src = a.get("src") or a.get("data") or a.get("href") or ""
        tgt = resolve_src(src, p.parent, roots)
        if tgt is None:
            continue
        line = line_of(text, m.start())
        if kind == "link":
            linkrel = a.get("rel", "").lower()
            if "icon" not in linkrel:
                continue
            kind = "favicon"
        sm = STYLE_ATTR_RE.search(m.group(0))
        refs.append(Reference(rel, line, kind, tgt, a,
                              style_wh(sm.group(1)) if sm else {},
                              wrapped=any(s <= m.start() < e for s, e
                                          in anchor_spans)))
    return refs


def scan_css(p: Path, root: Path, text: str,
             roots: Sequence[Path]) -> List[Reference]:
    rel = str(p.relative_to(root))
    refs: List[Reference] = []
    # walk declaration blocks so background-size suppression sees its block
    for block in re.finditer(r"\{([^{}]*)\}", text):
        body = block.group(1)
        props = {}
        for d in CSS_DECL_RE.finditer(body):
            props.setdefault(d.group(1).lower(), d.group(2))
        for m in CSS_URL_RE.finditer(body):
            raw = m.group(1)
            tgt = resolve_src(raw, p.parent, roots)
            if tgt is None:
                continue
            prop = None
            for name in props:
                if raw in props[name]:
                    prop = name
                    break
            refs.append(Reference(rel, line_of(text, block.start() + m.start()),
                                  "css", tgt, {"prop": prop or ""}, props))
    return refs


def _any_len(v: Optional[str]) -> bool:
    return bool(v and v.strip() and v.strip().lower() != "auto")


def reserved_pair(ref: Reference) -> Tuple[Optional[float], Optional[float]]:
    """Reserved box on the reference TAG: attrs then inline style, absolute
    lengths only (px/unitless). Percentages resolve against the container,
    so they count as reserved for R1 but give no ratio for R2."""
    w = _abs_len(ref.attrs.get("width"))
    h = _abs_len(ref.attrs.get("height"))
    sw = _abs_len(ref.style.get("width"))
    sh = _abs_len(ref.style.get("height"))
    return (w if w is not None else sw, h if h is not None else sh)


def reserves_box(ref: Reference) -> bool:
    return (_any_len(ref.attrs.get("width")) or _any_len(ref.style.get("width"))
            ) and (_any_len(ref.attrs.get("height"))
                   or _any_len(ref.style.get("height")))


def css_aspect_ratio(ref: Reference) -> Optional[float]:
    raw = (ref.style.get("aspect-ratio") or "").strip().lower()
    if not raw or raw == "auto":
        return None
    if "/" in raw:
        a, _, b = raw.partition("/")
        try:
            w, h = float(a), float(b)
        except ValueError:
            return None
        return w / h if h else None
    try:
        return float(raw) or None
    except ValueError:
        return None


def judge(asset: SvgAsset, ref: Reference, tol: float) -> List[dict]:
    out: List[dict] = []

    def finding(law: str, detail: str, sev: str) -> None:
        out.append({"law": law, "severity": sev, "file": ref.page,
                    "line": ref.line, "target": asset.rel,
                    "context": ref.kind, "detail": detail})

    rw, rh = reserved_pair(ref)
    if ref.kind in ("img", "object", "embed"):
        # R1 — reservation contract (any-unit width+height reserves a box)
        if not reserves_box(ref) and not asset.has_intrinsic_size():
            if asset.intrinsic_ratio() is None:
                finding("R1", f"{ref.kind} reserves no box and {asset.rel} "
                              "declares neither absolute width/height nor a "
                              "viewBox: every engine lays out at the "
                              "300x150 default object size, then reflows",
                        "error")
            else:
                finding("R1", f"{ref.kind} reserves no box and {asset.rel} "
                              f"has ratio only (viewBox "
                              f"{asset.vbw:g}x{asset.vbh:g}, no absolute "
                              "attrs): intrinsic sizing is engine-divergent "
                              "(W3C Intrinsic Sizing)", "advisory")
        # R2 — reserved ratio vs file ratio (abs box, or aspect-ratio)
        ar = asset.intrinsic_ratio()
        box_ratio: Optional[float] = None
        if rw and rh and rw > 0 and rh > 0:
            box_ratio = rw / rh
        else:
            box_ratio = css_aspect_ratio(ref)
        if ar and box_ratio:
            diff = abs(box_ratio - ar) / max(box_ratio, ar)
            if diff > tol:
                mode = ("stretched (preserveAspectRatio=none: strokes and "
                        "text distort)" if asset.par.startswith("none") else
                        "letterboxed (meet: dead-space bars around art)")
                finding("R2", f"{ref.kind} box ratio "
                              f"{box_ratio:.3f} vs file ratio {ar:.3f} — "
                              f"off by {diff * 100:.1f}%: image mode {mode}",
                        "error")
        # R3 — secure-static mode deletions
        if ref.kind in ("img", "embed") and asset.dead_promises:
            finding("R3", f"{asset.rel} ships {', '.join(asset.dead_promises)} "
                          f"but is used via <{ref.kind}>: secure-static image "
                          "mode must not run scripts or load external refs "
                          "(SVG 2) — the capability is silently dead",
                    "error")
        # R4 — name double-blind
        if ref.kind == "img" and not asset.has_title:
            if "alt" not in ref.attrs:
                labels = [k for k in ("aria-label", "aria-labelledby")
                          if k in ref.attrs]
                role = ref.attrs.get("role", "").lower()
                if not labels and role not in ("presentation", "none"):
                    if not ref.wrapped:
                        finding("R4", f"{asset.rel} has no <title> and the "
                                      "<img> has no alt/aria-*/role and no "
                                      "<a> wrapper: no accessible name "
                                      "exists on either side of the seam",
                                "error")
    elif ref.kind == "css":
        if asset.dead_promises:
            finding("R3", f"{asset.rel} ships "
                          f"{', '.join(asset.dead_promises)} but is used as a "
                          "CSS image resource: secure-static mode — the "
                          "capability is silently dead", "error")
        prop = ref.attrs.get("prop", "")
        sized = any(k.startswith(("background-size", "mask-size", "border-image"))
                    for k in ref.style)
        if (("background" in prop or "mask" in prop) and not sized
                and not asset.has_intrinsic_size()
                and asset.intrinsic_ratio() is None):
            finding("R5", f"CSS {prop}: url({asset.rel}) with no "
                          "background-size and a file with no intrinsic size "
                          "or ratio: painted at default object size, "
                          "engine-graded", "advisory")
    return out


# ------------------------------------------------------------------ main
def collect(roots: Sequence[Path], excludes: Sequence[str], tol: float,
            ) -> Tuple[List[dict], Dict[str, int], Dict[str, dict]]:
    html_files: List[Tuple[Path, Path, str]] = []
    css_files: List[Tuple[Path, Path, str]] = []
    assets: Dict[str, SvgAsset] = {}
    counts = {"html_files": 0, "css_files": 0, "svg_files": 0,
              "svg_referenced": 0, "refs_img": 0, "refs_object": 0,
              "refs_embed": 0, "refs_css": 0, "refs_favicon": 0,
              "unresolved_refs": 0, "titles_present": 0,
              "viewbox_present": 0, "abs_size_present": 0}

    for root in roots:
        hf, cf, sf = iter_files([root], excludes)
        for p in hf:
            html_files.append((p, root, p.read_text(encoding="utf-8",
                                                    errors="replace")))
        for p in cf:
            css_files.append((p, root, p.read_text(encoding="utf-8",
                                                   errors="replace")))
        for p in sf:
            text = p.read_text(encoding="utf-8", errors="replace")
            _guard_content(str(p), text)
            rel = str(p.relative_to(root))
            a = SvgAsset(text, rel)
            assets.setdefault(rel, a)
            counts["svg_files"] += 1
            if a.has_title:
                counts["titles_present"] += 1
            if a.vbw:
                counts["viewbox_present"] += 1
            if a.has_intrinsic_size():
                counts["abs_size_present"] += 1
    counts["html_files"] = len(html_files)
    counts["css_files"] = len(css_files)

    refs: List[Reference] = []
    for p, root, text in html_files:
        _guard_content(str(p), text)
        refs.extend(scan_html(p, root, text, roots))
    for p, root, text in css_files:
        _guard_content(str(p), text)
        refs.extend(scan_css(p, root, text, roots))

    kind_key = {"img": "refs_img", "object": "refs_object",
                "embed": "refs_embed", "css": "refs_css",
                "favicon": "refs_favicon"}
    referenced = set()
    findings: List[dict] = []
    for ref in refs:
        asset = assets.get(ref.target)
        if asset is None:
            counts["unresolved_refs"] += 1
            continue
        referenced.add(ref.target)
        counts[kind_key[ref.kind]] += 1
        if ref.kind == "favicon":
            continue            # rasterised tiny: no box laws apply
        findings.extend(judge(asset, ref, tol))
    counts["svg_referenced"] = len(referenced)
    findings.sort(key=lambda f: (f["file"], f["line"], f["law"],
                                 f["target"], f["detail"]))
    return findings, counts, {"assets": assets}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=TOOL)
    ap.add_argument("--root", action="append", default=[],
                    help="directory to scan (repeatable), e.g. site")
    ap.add_argument("--exclude", action="append", default=[],
                    help="glob on relative path or basename (repeatable)")
    ap.add_argument("--tol", type=float, default=0.02,
                    help="relative ratio tolerance for R2")
    ap.add_argument("--strict", action="store_true",
                    help="any finding (incl. advisory) exits 1")
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    args = ap.parse_args(argv)
    try:
        return run(args)
    except InputLaw as e:
        print(f"input law: {e}", file=sys.stderr)
        return 2
    except BoundaryLaw as e:
        print(f"boundary: {e}", file=sys.stderr)
        return 3


def _guard_out(out: Optional[str], roots: Sequence[Path]) -> None:
    if not out:
        return
    p = Path(out).resolve()
    for r in roots:
        try:
            p.relative_to(r.resolve())
        except ValueError:
            continue
        raise InputLaw("output path inside a scanned root "
                       "(would contaminate the corpus)")


def run(args) -> int:
    if args.tol < 0:
        raise InputLaw("--tol must be >= 0")
    if args.top < 1:
        raise InputLaw("--top must be >= 1")
    if not args.root:
        raise InputLaw("at least one --root required")
    roots: List[Path] = []
    for r in args.root:
        q = Path(r)
        _check_boundary_path(q.resolve() if q.exists() else q)
        if not q.is_dir():
            raise InputLaw(f"root is not a directory: {r}")
        roots.append(q)
    _guard_out(args.json_out, roots)
    _guard_out(args.md_out, roots)

    findings, counts, _ = collect(roots, args.exclude, args.tol)
    if not roots or (counts["html_files"] + counts["css_files"]
                     + counts["svg_files"]) == 0:
        raise InputLaw("scope contains no html/css/svg files")

    errors = sum(1 for f in findings if f["severity"] == "error")
    advs = len(findings) - errors
    by_law = {law: sum(1 for f in findings if f["law"] == law)
              for law in LAW_ORDER}
    rc = 0
    if errors or (advs and args.strict):
        rc = 1

    payload = {
        "schema": SCHEMA, "version": VERSION, "tool": TOOL, "rc": rc,
        "knobs": {"tol": args.tol, "strict": args.strict,
                  "roots": sorted(str(r) for r in roots),
                  "excludes": list(args.exclude)},
        "census": counts,
        "counts": {"errors": errors, "advisories": advs},
        "by_law": by_law,
        "findings": findings[: args.top * 20],
    }
    text = json.dumps(payload, sort_keys=True, indent=1, ensure_ascii=False)
    if args.json_out:
        Path(args.json_out).write_text(text + "\n", encoding="utf-8")
    if args.json:
        print(text)
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload, findings),
                                     encoding="utf-8")
    if not args.json and not args.json_out and not args.md_out:
        print(render_md(payload, findings))
    return rc


def render_md(payload: Dict, findings: List[dict]) -> str:
    c, n = payload["census"], payload["knobs"]
    lines = [f"# {TOOL} — standalone-SVG resource sizing (W351)",
             "",
             f"schema `{payload['schema']}` v{payload['version']}  |  "
             f"tol **{n['tol']:g}**, strict **{n['strict']}**",
             "",
             f"- files: HTML **{c['html_files']}**, CSS **{c['css_files']}**, "
             f"SVG **{c['svg_files']}** ({c['svg_referenced']} referenced); "
             f"refs by context: img **{c['refs_img']}**, object "
             f"**{c['refs_object']}**, embed **{c['refs_embed']}**, CSS "
             f"**{c['refs_css']}**, favicon **{c['refs_favicon']}**, "
             f"unresolved **{c['unresolved_refs']}**",
             f"- asset declarations: viewBox **{c['viewbox_present']}**, "
             f"absolute size **{c['abs_size_present']}**, title "
             f"**{c['titles_present']}**",
             f"- **errors {payload['counts']['errors']}**, advisories "
             f"**{payload['counts']['advisories']}** → rc **{payload['rc']}**",
             "",
             "| law | code | severity | count |",
             "|---|---|---|---|"]
    for law in LAW_ORDER:
        lines.append(f"| {law} | `{LAW_CODE[law]}` | {SEVERITY[law]} | "
                     f"{payload['by_law'][law]} |")
    lines.append("")
    shown = findings[:80]
    if shown:
        lines.append("| law | sev | context | page:line | target | detail |")
        lines.append("|---|---|---|---|---|---|")
        for f in shown:
            d = f["detail"].replace("|", "\\|")
            lines.append(f"| {f['law']} | {f['severity'][:4]} | "
                         f"{f['context']} | {f['file']}:{f['line']} | "
                         f"{f['target']} | {d} |")
        if len(findings) > len(shown):
            lines.append(f"| … | | | | | {len(findings) - len(shown)} more |")
    lines.append("")
    lines.append("Laws: R1 undefined_intrinsic_size (img/object/embed with "
                 "no reserved box on a file with no absolute size — error "
                 "when no ratio either), R2 img_box_ratio_conflict, "
                 "R3 dead_promise_in_static_ctx (script/a/foreignObject/external "
                 "refs in secure-static image mode), R4 nameless_resource "
                 "(no title inside AND no alt decision outside), R5 "
                 "css_bg_no_ratio. Counted-not-gated: viewBox presence "
                 "(W103), dangling refs (W481), inline <svg> (W339/W213).")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
