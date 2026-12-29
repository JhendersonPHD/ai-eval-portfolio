#!/usr/bin/env python3
"""svg_viewport_box_consistency_cli.py -- inline SVG viewBox vs RESOLVED CSS box.

Wave 339 (mm2_visual_media_qa, 2026-12-28). Read-only, pure stdlib, offline,
no clock, no network, no pixels. Walks local ``.html`` under ``--root``,
cascades the real stylesheet set for every ``<svg>`` element and compares the
box the element ACTUALLY gets in the layout against the user-space viewport it
DECLARES (``viewBox``) and the crop policy it declares (``preserveAspectRatio``,
``overflow``).

WHY THIS AXIS IS UNOWNED. Six SVG viewBox tools exist and every one of them
reads the ELEMENT ATTRIBUTES:

  * ``check_svg_viewbox_aspect_cli.py`` (W213) -- viewBox ratio vs the
    ``width``/``height`` ATTRIBUTE, with a narrow inline-``style=`` peek. It
    reports 0 findings on the live site because 128 of 200 inline SVGs are
    sized by STYLESHEET rules, not attributes.
  * ``check_svg_viewbox_budget.py`` -- viewBox presence/parseability + byte
    budget. Never compares a ratio.
  * ``port_svg_viewbox_clip_cli.py`` -- drawn geometry vs the viewBox rect.
    Reads no CSS box at all.
  * ``portfolio_svg_viewbox_audit_cli.py`` -- role/aria/name metadata.
  * ``check_html_media.py`` R5 -- viewBox PRESENCE only.
  * ``svg_node_precision_budget_cli.py`` / ``svg_path_complexity_cli.py`` --
    coordinate precision and path complexity.

Cascade-aware element linting exists only for tables
(``check_mobile_390.py``, W51) and text (W223). The box an SVG renders in is a
CSS fact, not an attribute fact: ``.chart svg{width:240px;height:60px}``
overrides ``width="800" height="200"`` and the attribute-only linter cannot see
either the override or the resulting mismatch. This CLI imports the W51
cascade rather than retyping it, so it cannot disagree with the mobile law
about which declaration wins at 390px.

LAWS (schema ``l3-portfolio/svg-viewport-box-consistency/v1``).

  S1 aspect_ratio_conflicts_with_viewbox   ERROR. A resolved CSS
      ``aspect-ratio`` (a real ratio, not ``auto``) disagrees with the viewBox
      ratio by more than --tol, and at least one axis is automatic so the
      declaration is live. MDN aspect-ratio: "If neither the width nor height
      is an automatic size, then the provided aspect ratio has no effect on the
      box's preferred sizes" -- and for a replaced element the CSS ratio
      SUPPLEDES the intrinsic one, so the artwork is letterboxed or cropped
      inside the ratio the author asked for instead of the ratio the drawing
      was authored in.
  S2 aspect_ratio_inert                    ADVISORY. CSS ``aspect-ratio`` on an
      SVG whose CSS width AND height are both concrete lengths: per the same
      MDN sentence the declaration has no effect. Dead CSS, not a render bug.
  S3 resolved_box_ratio_mismatch           ERROR. Both CSS axes resolve to
      fixed lengths and their ratio disagrees with the viewBox ratio beyond
      --tol. The renderer then either pads (``meet``/absent -> dead space,
      W213's F1 by CASCADE) or stretches (``preserveAspectRatio="none"`` ->
      distorted text and strokes, W213's F2). Attribute-only linting is blind
      to this whenever a stylesheet overrides the attribute pair.
  S4 overflow_makes_scroll_container       ERROR. Resolved ``overflow`` (or one
      axis) is ``auto`` or ``scroll`` on the ``<svg>`` itself. MDN's SVG
      ``overflow`` attribute: "For [svg] elements, a scrollbar or panner is
      normally shown for the SVG viewport whether or not any of its content is
      clipped" -- an author adding ``overflow:auto`` to "un-clip" art gets a
      scrollbox frame around inline graphics instead.
  S5 overflow_clips_viewport               ADVISORY. Resolved overflow is
      ``hidden`` or ``clip`` on the SVG: legal and the documented way to crop
      (SVG 2 clips to the viewport anyway), but it is what silently discards
      any geometry that runs past the viewBox, so it is named for a human look.
  A1 auto_axis_without_ratio               ADVISORY. One CSS axis is ``auto``
      and no ratio source exists (no static parseable viewBox, no live CSS
      ``aspect-ratio``, no absolute width+height attribute pair): CSS 2.2
      leaves the used size of a replaced element with an auto axis and an
      intrinsic RATIO but no intrinsic size undefined
      (w3c/csswg-drafts#951); browsers fall back to the 300x150 default so the
      drawing is scaled into an arbitrary box. Overlap disclosed:
      ``check_html_media.py`` R5 already errors on the MISSING viewBox, which
      is the presence axis; A1 fires on the sizing consequence and also fires
      where a viewBox exists but is JS-templated, which R5 cannot resolve.

Deliberate census, never gated: SVGs with no CSS box at all (attribute-sized or
unsized), percentage/em/vw axes that need the containing block, unresolved
``var()``, ``calc()`` and templated values, documents whose linked stylesheet
could not be read (counted, reported in ``census.stylesheet_missing``, so a
clean run is never a silent miss), and nested ``<svg>`` elements, which get
their own viewport and are therefore judged as their own element.

CLI: ``--root`` (repeatable) ``--fixture`` (repeatable; only the named files,
which may live outside a root) ``--out`` ``--json-out`` ``--tol`` ``--quiet``.
rc: 0 no errors (advisories rc-neutral), 1 >= 1 error, 2 input law (missing
root, no HTML files, tol outside [0, 0.5], a report path inside a scanned
root). Deterministic byte output; zero writes under a scanned tree.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import check_mobile_390 as mobile_law  # noqa: E402  (the cascade IS the law)

TOOL = "svg_viewport_box_consistency_cli.py"
VERSION = "1.0.0"
SCHEMA = "l3-portfolio/svg-viewport-box-consistency/v1"

LAWS: Dict[str, Tuple[str, str]] = {
    "S1": ("aspect_ratio_conflicts_with_viewbox", "error"),
    "S2": ("aspect_ratio_inert", "advisory"),
    "S3": ("resolved_box_ratio_mismatch", "error"),
    "S4": ("overflow_makes_scroll_container", "error"),
    "S5": ("overflow_clips_viewport", "advisory"),
    "A1": ("auto_axis_without_ratio", "advisory"),
}

VIEWPORT_PX = mobile_law.VIEWPORT_PX
AXES = ("width", "height")
OVERFLOW_SCROLL = frozenset({"auto", "scroll"})
OVERFLOW_CLIP = frozenset({"hidden", "clip"})
_NUM = re.compile(r"^[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?$")
_TEMPLATED = re.compile(r"""\$\{|@|['"]\s*\+|\+\s*['"]""")
_BOX_PROPS = ("width", "height", "max-width", "min-width", "max-height",
              "min-height", "aspect-ratio", "overflow", "overflow-x",
              "overflow-y", "position", "display")


# --------------------------------------------------------------- viewBox ----

def viewbox_ratio(attrs: Dict[str, str]) -> Tuple[Optional[float], str]:
    """(ratio, state) for the declared user-space viewport.

    state in: ok | absent | templated | malformed
    """
    raw = attrs.get("viewbox")
    if raw is None:
        return None, "absent"
    if _TEMPLATED.search(raw):
        return None, "templated"
    parts = [p for p in re.split(r"[\s,]+", raw.strip()) if p]
    if len(parts) != 4 or not all(_NUM.match(p) for p in parts):
        return None, "malformed"
    w, h = float(parts[2]), float(parts[3])
    if w <= 0 or h <= 0:
        return None, "malformed"
    return w / h, "ok"


def par_class(attrs: Dict[str, str]) -> str:
    """meet | slice | none for the declared crop policy (meet is default)."""
    v = (attrs.get("preserveaspectratio") or "").strip().lower()
    if v.startswith("defer"):
        v = v[5:].strip()
    if v == "none":
        return "none"
    if v.endswith("slice"):
        return "slice"
    return "meet"


# ----------------------------------------------------------------- CSS ----

def css_text(node: Any) -> str:
    out = "".join(node.text_parts)
    for child in node.children:
        out += "".join(child.text_parts)
    return out


def build_engine(html: str, page_dir: Path
                 ) -> Tuple[Any, Any, List[str]]:
    """One document -> (root, StyleEngine at 390px, unreadable hrefs)."""
    root = mobile_law.parse_html(html)
    rules: List[Any] = []
    order = 0
    missing: List[str] = []
    for node in mobile_law._iter_nodes(root):
        if node.tag == "style":
            parsed, order = mobile_law.parse_css(css_text(node), VIEWPORT_PX,
                                                 order)
            rules.extend(parsed)
        elif node.tag == "link":
            rels = node.attrs.get("rel", "").lower().split()
            href = node.attrs.get("href", "").strip()
            if "stylesheet" not in rels or not href:
                continue
            if href.lower().startswith(("http://", "https://", "//", "data:")):
                continue
            target = (page_dir / href.split("?")[0].split("#")[0]).resolve()
            try:
                css = target.read_text(encoding="utf-8")
            except OSError:
                missing.append(href)
                continue
            parsed, order = mobile_law.parse_css(css, VIEWPORT_PX, order)
            rules.extend(parsed)
    return root, mobile_law.StyleEngine(rules), missing


def fixed_px(value: Optional[str]) -> Tuple[Optional[float], str]:
    """(px, kind) for a resolved CSS length. kind: fixed | auto | fluid | bad.

    ``auto`` and an absent declaration are the same used value for a replaced
    element, so the caller treats both as automatic; percentages, viewport and
    font units need the containing block and are ``fluid``; anything the
    cascade could not reduce (var(), calc() with a var, env()) is ``bad``.
    """
    if value is None:
        return None, "auto"
    v = value.strip().lower()
    if not v or v == "auto":
        return None, "auto"
    if any(u in v for u in ("%", "em", "rem", "vw", "vh", "vmin", "vmax",
                            "ch", "ex", "svh", "dvh")):
        return None, "fluid"
    px = mobile_law.length_px(v)
    if px is None:
        return None, "bad"
    if px <= 0:
        return None, "fixed0"
    return px, "fixed"


def aspect_ratio(value: Optional[str]
                 ) -> Tuple[Optional[float], str]:
    """(ratio, kind) for a resolved CSS aspect-ratio. kind none|auto|ratio."""
    if not value:
        return None, "none"
    v = value.strip().lower()
    parts = [p for p in re.split(r"\s+", v) if p]
    if not parts or parts == ["auto"] or (parts and parts[0] == "auto"):
        return None, "auto"
    if "/" in v:
        nums = [p.strip() for p in v.split("/", 1)]
        if not all(_NUM.match(n) for n in nums):
            return None, "none"
        den = float(nums[1])
        if den <= 0:
            return None, "none"
        return float(nums[0]) / den, "ratio"
    if _NUM.match(v):
        r = float(v)
        return (r, "ratio") if r > 0 else (None, "none")
    return None, "none"


def overflow_axes(style: Dict[str, str]) -> List[Tuple[str, str]]:
    """[(axis, value)] for the overflow declarations that actually win."""
    out: List[Tuple[str, str]] = []
    shorthand = (style.get("overflow") or "").strip().lower()
    base: Dict[str, Optional[str]] = {"x": None, "y": None}
    if shorthand:
        parts = [p for p in shorthand.split() if p]
        if len(parts) == 1:
            base["x"] = base["y"] = parts[0]
        elif len(parts) >= 2:
            base["x"], base["y"] = parts[0], parts[1]
    for axis, prop in (("x", "overflow-x"), ("y", "overflow-y")):
        v = (style.get(prop) or "").strip().lower()
        if v:
            base[axis] = v
    for axis in ("x", "y"):
        v = base[axis]
        if v:
            out.append((axis, v))
    return out


# ------------------------------------------------------------- judging ----

def rel_diff(a: float, b: float) -> float:
    return abs(a - b) / max(a, b) if a > 0 and b > 0 else 0.0


def judge_svg(where: str, index: int, node: Any, style: Dict[str, str],
              tol: float, census: Dict[str, int]) -> List[dict]:
    out: List[dict] = []
    attrs = {k.lower(): v for k, v in node.attrs.items()}
    vb_ratio, vb_state = viewbox_ratio(attrs)
    par = par_class(attrs)
    census[f"viewbox_{vb_state}"] += 1
    stamp = f"{where}#svg{index}"

    def finding(law: str, detail: str) -> dict:
        name, severity = LAWS[law]
        return {"where": stamp, "law": law, "name": name,
                "severity": severity, "detail": detail}

    axes: Dict[str, Tuple[Optional[float], str]] = {}
    for ax in AXES:
        px, kind = fixed_px(style.get(ax))
        axes[ax] = (px, kind)
    ar_ratio, ar_kind = aspect_ratio(style.get("aspect-ratio"))
    if ar_kind == "ratio":
        census["css_aspect_ratio"] += 1

    # S1 / S2 -- the CSS ratio vs the authored ratio. MDN's inert clause is
    # about "automatic size": an auto axis is automatic, a percentage axis is
    # fluid (container-dependent, never gated here), two concrete lengths make
    # the declaration have no effect.
    if ar_ratio is not None and vb_ratio is not None:
        ar_gap = rel_diff(ar_ratio, vb_ratio)
        auto_axis = [ax for ax in AXES if axes[ax][1] == "auto"]
        fluid_axis = [ax for ax in AXES if axes[ax][1] in ("fluid", "bad")]
        if ar_gap > tol and auto_axis:
            out.append(finding(
                "S1", f"CSS aspect-ratio {ar_ratio:.4f} overrides the "
                      f"intrinsic viewBox ratio {vb_ratio:.4f} "
                      f"(viewBox=\"{attrs.get('viewbox')}\") by "
                      f"{ar_gap * 100:.1f}% > tol {tol * 100:.1f}%; "
                      f"{', '.join(auto_axis)} is an automatic size so the "
                      f"ratio is live and supplants the replaced-element "
                      f"intrinsic one -> the artwork is letterboxed or cropped "
                      f"in a box it was not drawn for (preserveAspectRatio="
                      f"{par})"))
        elif ar_gap > tol and not fluid_axis:
            out.append(finding(
                "S2", f"CSS aspect-ratio {ar_ratio:.4f} disagrees with the "
                      f"viewBox ratio {vb_ratio:.4f} but is inert: width "
                      f"{style.get('width')!r} and height "
                      f"{style.get('height')!r} are both concrete, and 'if "
                      f"neither the width nor height is an automatic size, "
                      f"then the provided aspect ratio has no effect on the "
                      f"box's preferred sizes'"))
        elif ar_gap > tol:
            census["aspect_ratio_fluid_axis"] += 1

    # S3 -- both CSS axes fixed: the rendered box vs the authored ratio.
    wpx, wkind = axes["width"]
    hpx, hkind = axes["height"]
    if (wkind == "fixed" and hkind == "fixed" and vb_ratio is not None
            and wpx is not None and hpx is not None):
        box_ratio = wpx / hpx
        box_gap = rel_diff(box_ratio, vb_ratio)
        if box_gap > tol:
            consequence = ("preserveAspectRatio='none' stretches it: text and "
                           "stroke widths distort" if par == "none" else
                           "slice: the overflow is cropped away" if par ==
                           "slice" else
                           "meet (the default): the artwork shrinks to fit "
                           "and pads the rest with dead space")
            out.append(finding(
                "S3", f"resolved CSS box {wpx:g}x{hpx:g}px is ratio "
                      f"{box_ratio:.4f} but viewBox=\"{attrs.get('viewbox')}\" "
                      f"declares {vb_ratio:.4f} ({box_gap * 100:.1f}% > tol "
                      f"{tol * 100:.1f}%); "
                      f"{consequence}. W213's attribute linter is blind here "
                      f"because the stylesheet overrides the attribute pair "
                      f"(attr width={attrs.get('width')!r} "
                      f"height={attrs.get('height')!r})"))

    # S4 / S5 -- overflow on the viewport itself.
    for axis, value in overflow_axes(style):
        if value in OVERFLOW_SCROLL:
            census["overflow_scroll"] += 1
            out.append(finding(
                "S4", f"resolved overflow-{axis}: {value} on the inline <svg> "
                      f"turns the viewport into a scroll container: 'for [svg] "
                      f"elements, a scrollbar or panner is normally shown for "
                      f"the SVG viewport whether or not any of its content is "
                      f"clipped'. Inline art gets a scrollbox frame; clip the "
                      f"wrapper instead"))
        elif value in OVERFLOW_CLIP:
            census["overflow_clip"] += 1
            out.append(finding(
                "S5", f"resolved overflow-{axis}: {value} on the inline <svg>: "
                      f"the viewport is clipped to exactly its own box ('if the "
                      f"overflow property has the value hidden or scroll, a "
                      f"clip of the exact size of the SVG viewport is "
                      f"applied'), so any geometry running past "
                      f"viewBox=\"{attrs.get('viewbox')}\" is silently "
                      f"discarded while still exposed to assistive tech"))

    # A1 -- an automatic axis with nothing to resolve it from.
    auto_axes = [ax for ax in AXES if axes[ax][1] == "auto"]
    if auto_axes and vb_ratio is None and ar_kind != "ratio":
        aw, ah = attrs.get("width"), attrs.get("height")
        aok = all(fixed_px(x)[0] for x in (aw, ah)) if aw and ah else False
        if not aok:
            out.append(finding(
                "A1", f"{', '.join(auto_axes)} is auto and no ratio source "
                      f"exists (viewBox {vb_state}"
                      + (f", attr width={aw!r} height={ah!r} unresolvable"
                         if aw or ah else ", no width/height attributes")
                      + "): a replaced element with an intrinsic ratio but no "
                        "intrinsic size is undefined in CSS 2.2 "
                        "(w3c/csswg-drafts#951), so browsers fall back to "
                        "300x150 and the drawing is scaled into an arbitrary "
                        "box"))
        else:
            census["auto_axis_attr_pair_ok"] += 1
    return out


def judge_page(path: Path, root_dir: Path, tol: float,
               census: Dict[str, int]) -> Tuple[List[dict], int]:
    html = path.read_text(encoding="utf-8", errors="replace")
    tree, engine, missing = build_engine(html, path.parent)
    if missing:
        census["stylesheet_missing"] += len(missing)
        census["pages_with_missing_css"] += 1
    where = str(path.relative_to(root_dir)) if path.is_relative_to(root_dir) \
        else str(path)
    findings: List[dict] = []
    index = 0
    for node in mobile_law._iter_nodes(tree):
        if node.tag != "svg":
            continue
        index += 1
        style = engine.style(node)
        census["svg_elements"] += 1
        if not any(style.get(p) for p in _BOX_PROPS):
            census["svg_without_css_box"] += 1
        findings.extend(judge_svg(where, index, node, style, tol, census))
    return findings, index


CENSUS_KEYS = (
    "svg_elements", "svg_without_css_box", "viewbox_ok", "viewbox_absent",
    "viewbox_templated", "viewbox_malformed", "css_aspect_ratio",
    "aspect_ratio_fluid_axis", "overflow_scroll", "overflow_clip",
    "auto_axis_attr_pair_ok", "stylesheet_missing", "pages_with_missing_css",
    "html_files")


def new_census() -> Dict[str, int]:
    return {k: 0 for k in CENSUS_KEYS}


def analyze(roots: Sequence[Path], targets: Sequence[Path],
            tol: float) -> Tuple[dict, List[dict]]:
    """Judge explicit files against their owning root (label base)."""
    census = new_census()
    findings: List[dict] = []
    for path in sorted(set(targets)):
        census["html_files"] += 1
        root = next((r for r in roots if path.is_relative_to(r)),
                    path.parent)
        page_findings, _ = judge_page(path, root, tol, census)
        findings.extend(page_findings)
    findings.sort(key=lambda f: (f["where"], f["law"]))
    by_page: Dict[str, int] = {}
    for f in findings:
        page = f["where"].split("#")[0]
        by_page[page] = by_page.get(page, 0) + 1
    by_law = {law: {"name": LAWS[law][0], "severity": LAWS[law][1],
                    "count": sum(1 for f in findings if f["law"] == law)}
              for law in LAWS}
    errors = sum(1 for f in findings if f["severity"] == "error")
    rep = {"tool": TOOL, "version": VERSION, "schema": SCHEMA,
           "roots": [str(r) for r in roots], "viewport_px": VIEWPORT_PX,
           "tol": tol, "census": census, "by_law": by_law,
           "errors": errors, "advisories": len(findings) - errors,
           "pages_with_findings": len(by_page),
           "pages_by_findings": dict(sorted(by_page.items())),
           "findings": findings}
    return rep, findings


def render_text(rep: dict, findings: List[dict], max_examples: int) -> str:
    c = rep["census"]
    lines = [f"{TOOL} {VERSION} ({rep['schema']})",
             f"roots={','.join(rep['roots'])} viewport={rep['viewport_px']:g}px"
             f" tol={rep['tol']:g}",
             f"html_files={c['html_files']} svg_elements={c['svg_elements']} "
             f"(no css box: {c['svg_without_css_box']})",
             f"viewBox ok={c['viewbox_ok']} absent={c['viewbox_absent']} "
             f"templated={c['viewbox_templated']} "
             f"malformed={c['viewbox_malformed']}",
             f"css aspect-ratio={c['css_aspect_ratio']} overflow scroll="
             f"{c['overflow_scroll']} clip={c['overflow_clip']}",
             f"stylesheet reads failed: {c['stylesheet_missing']} on "
             f"{c['pages_with_missing_css']} page(s)"]
    for law in sorted(LAWS):
        rec = rep["by_law"][law]
        lines.append(f"  {law} {rec['name']:<40} {rec['severity']:<8} "
                     f"{rec['count']}")
    lines.append(f"errors={rep['errors']} advisories={rep['advisories']}")
    for f in findings[:max_examples]:
        lines.append(f"  {f['law']} {f['where']}: {f['detail']}")
    if len(findings) > max_examples:
        lines.append(f"  ... {len(findings) - max_examples} more")
    return "\n".join(lines) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or __name__).splitlines()[0])
    ap.add_argument("--root", action="append", default=[],
                    help="tree to scan (repeatable); default site")
    ap.add_argument("--fixture", action="append", default=[],
                    help="scan only these .html files (repeatable)")
    ap.add_argument("--tol", type=float, default=0.02,
                    help="relative ratio tolerance, [0, 0.5]")
    ap.add_argument("--out", default="", help="write the text report here")
    ap.add_argument("--json-out", default="", help="write JSON here")
    ap.add_argument("--max-examples", type=int, default=40, dest="max_examples")
    ap.add_argument("--strict", action="store_true",
                    help="advisories also fail the run")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    def fail(msg: str) -> int:
        print(f"input law: {msg}", file=sys.stderr)
        return 2

    if not 0.0 <= args.tol < 0.5:
        return fail("--tol must be in [0, 0.5)")
    if args.max_examples < 0:
        return fail("--max-examples must be >= 0")

    if args.fixture:
        targets: List[Path] = []
        for f in args.fixture:
            p = Path(f)
            if not p.is_file() or p.suffix.lower() not in (".html", ".htm"):
                return fail(f"fixture is not an .html file: {f}")
            targets.append(p)
        roots = sorted({p.parent for p in targets})
        if not roots:
            return fail("no fixtures given")
    else:
        roots = [Path(r) for r in (args.root or ["site"])]
        for r in roots:
            if not r.is_dir():
                return fail(f"root not a directory: {r}")
        targets = []
        for r in roots:
            targets.extend(p for p in sorted(r.rglob("*.html"))
                           if ".git" not in p.parts)
        if not targets:
            return fail(f"no .html files under {', '.join(str(r) for r in roots)}")
        roots = list(dict.fromkeys(roots))

    for out in (args.out, args.json_out):
        if out:
            op = Path(out).resolve()
            for r in roots:
                try:
                    op.relative_to(r.resolve())
                except ValueError:
                    continue
                return fail("output path is inside a scanned root")

    rep, findings = analyze(roots, targets, args.tol)
    text = render_text(rep, findings, args.max_examples)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(rep, indent=2,
                                                 sort_keys=True) + "\n",
                                       encoding="utf-8")
    if not args.quiet:
        print(text, end="")
    return 1 if (rep["errors"] or (args.strict and findings)) else 0


if __name__ == "__main__":
    raise SystemExit(main())
