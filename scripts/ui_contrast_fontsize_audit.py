#!/usr/bin/env python3
"""Wave 112 (2026-12-24) — strictly-SFW read-only audit of LOCAL style-token
JSON exports for two pre-publish UI signals: body text below the lane's 14px
floor, and colour pairs below the WCAG 2.1 SC 1.4.3 AA contrast floor.

WHY THIS IS NOT A DUPLICATE
  check_color_token_contrast.py (W108) resolves CSS custom properties through
  the page <link> cascade — it needs the stylesheet tree. This CLI consumes the
  other side of the pipeline: exported token JSON (the DTCG exchange shape or
  the lane's own {"tokens":[{name,fg,bg,size_px}]} pair export, e.g.
  runs/css-contrast/tokens/site_tokens.json) and font-size tokens, which the
  cascade auditor does not model at all (no existing tool on this tree reads
  a fontSize token). Screenshot QA needs the token-level answer BEFORE a
  browser exists, so this stays browser-free and $0.00.

SHARED MATH, NOT A SECOND CONVENTION
  The sRGB relative-luminance ratio, the colour parser, source-over alpha
  compositing and the banned-word screen are IMPORTED from the W108 sibling
  (importlib spec load, the idiom scripts/build_feed.py uses) — this file
  never re-implements contrast maths, so the two CLIs cannot drift.

LAW GROUNDS (fetched live 2026-12-24, w3.org):
  https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html
    SC 1.4.3 AA: text >= 4.5:1; large-scale text >= 3:1. "Large" per the
    spec's definition is >=18.66px bold or >=24px (1pt = 1/72in, CSS px =
    1/96in). Computed values must NOT be rounded before comparison — this
    tool compares raw floats and only formats the DISPLAYED ratio.
  https://www.w3.org/TR/WCAG21/ + resize-text.html:
    WCAG defines NO minimum pixel size for body text (1.4.4 is about the
    user's ability to resize to 200%; the TR notes 14pt is "roughly
    equivalent to 1.2 em" for many mainstream body fonts). The 14px body
    floor is therefore a HOUSE LANE CONVENTION for screenshot legibility,
    labelled as such in every report — never presented as a WCAG number.

LAWS  (own code families; deliberately NOT the sibling's E*/A* meanings)
  F1  body_below_floor       text-role font-size token resolving under
                             --min-px (default 14). HOUSE lane rule — WCAG
                             defines no px floor — so always labelled house
                             law in the report.
  F2  microcopy_below_floor  caption/footnote/label/small-role size under the
                             floor: by design for dense metadata, advisory.
  F3  size_unresolved        size in a unit refused (vw/vh/ch/calc/clamp).
                             NEVER counted as a pass; --strict-unresolved
                             promotes F3 to error.
  C1  pair_below_aa          text-role pair under --aa (default 4.5:1, SC
                             1.4.3) — or under 3:1 when the entry carries a
                             large-scale size (>= --large-px, or >=
                             --large-bold-px with weight >= 700).
  C2  ui_pair_below_31       real UI-component role (border/outline/stroke/
                             focus ring) under 3:1, SC 1.4.11. Surface-role
                             tokens (panel/card/bg layers) against the page
                             are NOT 1.4.11 — decorative layer separation is
                             advisory C3, never an error.
  C3  surface_low_separation surface under 3:1 vs base: advisory.
  C4  aa_not_aaa             text pair meets AA (>= --aa) but not AAA
                             (--aaa, default 7:1).
  C5  value_unresolved       colour unparseable (gradient, color-mix, keyword)
                             or alias cyclic/missing. NEVER guessed.

INPUT SHAPES
  legacy  {"tokens": [{"name": str, "fg": c, "bg": c,
                       "size_px"?: n, "weight"?: int}, ...]}
  DTCG    nested groups, leaves {"$value": v, "$type": color|dimension|
          fontSize|typography}; aliases "{path.to.token}"; a typography
          composite object may carry a "fontSize" member.
  DTCG pairs are derived by CONVENTION, stated in the report: every text-role
  colour is measured against the base surface token (name matches
  bg|background|base|canvas|page); an on-X token pairs with the token X and
  is not double-paired against the base.

ROLES (house convention, last path segment, substring match)
  text     fg text link heading title label body ink caption footnote copy on-
  surface  bg background base canvas panel card fill screen sheet
  ui       border outline stroke ring line divider shadow track chip gauge
  otherwise TEXT-role (fail-closed to the stricter 4.5 floor).
  Priority: text > ui > surface.

UNITS  px as-is; rem/em x root font size (--root-font-px, default 16, the
  browser default; em is resolved against the same root — a documented
  approximation, nested em is unknowable from an export); pt x 4/3; % x
  root/100; a bare number is assumed px (DTCG dimension default). Anything
  else is F3 (never guessed as a pass).

Exit codes: 0 clean, 1 law errors (or promoted unresolved advisories),
2 usage/IO/unparsable/unrecognised schema, 3 SFW fail-closed — a trip writes
nothing and the banned token is never echoed. Deterministic: no timestamps,
sorted findings (code, where), sorted-key JSON.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from importlib import util as _ilu
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
SIBLING = HERE / "check_color_token_contrast.py"
SCHEMA = "l3-portfolio/ui-contrast-fontsize/v1"
VERSION = "1.0.0"

DEFAULT_INPUTS = ["runs/css-contrast/tokens/site_tokens.json"]

TEXT_HINTS = ("fg", "text", "link", "heading", "title", "label", "body",
              "ink", "caption", "footnote", "copy", "muted", "dim")
SURFACE_HINTS = ("bg", "background", "base", "canvas", "page", "panel",
                 "card", "fill", "screen", "sheet")
# SC 1.4.11 covers visual info REQUIRED to identify a component or its state.
# A focus ring / control border qualifies; a hairline separator or a shadow
# generally does not (W3C treats decorative borders as out of scope), so only
# the first set can raise a C2 error and the rest degrade to advisory C3.
UI_ERROR_HINTS = ("border", "outline", "stroke", "ring", "focus")
UI_ADVISORY_HINTS = ("line", "divider", "shadow", "track", "chip", "gauge")
SECONDARY_HINTS = ("caption", "footnote", "label", "small", "micro",
                   "meta", "tiny", "xs", "sm", "badge")
SIZE_TYPE_HINT = ("font", "type", "text", "size")
BASE_SURFACE_RE = re.compile(
    r"(^|[/_.:\\\-])(bg|background|base|canvas|page)(\b|$|[/.:\\-])")
# Returned by value_of() when an alias is cyclic or points nowhere: the C5
# finding is already recorded there, so callers count and skip silently.
_BAD = object()

_ALIAS_RE = re.compile(r"^\{\s*([^{}]+?)\s*\}$")
_SIZEDIM_RE = re.compile(r"^([0-9]*\.?[0-9]+)(px|rem|em|pt|%)$", re.IGNORECASE)
_HEXISH_RE = re.compile(r"^#[0-9a-fA-F]{3,8}$")


class AuditError(Exception):
    """rc 2: bad input, IO, or unparsable structure."""


class SfwTrip(Exception):
    """rc 3: banned token found in scope. Never carries the token itself."""


def load_sibling():
    if not SIBLING.is_file():
        raise AuditError(f"shared WCAG math module missing: {SIBLING.name}")
    spec = _ilu.spec_from_file_location("w112_ctc_math", SIBLING)
    if spec is None or spec.loader is None:
        raise AuditError("sibling module not loadable")
    mod = _ilu.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except SfwTrip:
        raise
    except Exception as exc:  # noqa: BLE001 - surface as invocation fault
        raise AuditError(f"sibling module failed: {type(exc).__name__}") from None
    for attr in ("parse_rgba", "contrast_ratio", "composite", "sfw_scan"):
        if not hasattr(mod, attr):
            raise AuditError(f"sibling module lost {attr}()")
    return mod


def seg(name: str) -> str:
    return re.split(r"[/_.:\\\-]+", name.lower())[-1] if name else ""


def role_of(name: str) -> str:
    low = name.lower()
    if any(h in low for h in TEXT_HINTS) or "on-" in low:
        return "text"
    if any(h in low for h in UI_ERROR_HINTS):
        return "ui"
    if any(h in low for h in SURFACE_HINTS):
        return "surface"
    if any(h in low for h in UI_ADVISORY_HINTS):
        return "ui-soft"  # separator/shadow: advisory floor only
    return "text"  # fail-closed to the stricter floor


def size_role(name: str) -> str:
    low = name.lower()
    if any(h in low for h in SECONDARY_HINTS):
        return "secondary"
    return "body"  # anything not explicitly microcopy is held to the floor


def fmt_ratio(r: float) -> str:
    return f"{r:.2f}"


class Aud:
    def __init__(self, a: argparse.Namespace) -> None:
        self.a = a
        self.m = load_sibling()
        self.errors: List[Dict[str, Any]] = []
        self.advisories: List[Dict[str, Any]] = []
        self.by_law: Dict[str, int] = {}
        self.pairs_measured = 0
        self.pairs_unresolved = 0
        self.sizes_measured = 0
        self.sizes_unresolved = 0
        self.unresolved = 0  # alias faults (cycle / missing / non-leaf)
        self.seen: set = set()
        self.inputs: List[str] = []

    def add(self, code: str, sev: str, where: str, detail: str) -> None:
        key = (code, sev, where, detail)
        if key in self.seen:
            return  # exports repeat a token per theme; never double-count
        self.seen.add(key)
        self.by_law[code] = self.by_law.get(code, 0) + 1
        row = {"code": code, "severity": sev, "where": where,
               "detail": detail}
        (self.errors if sev == "error" else self.advisories).append(row)

    # ---- colour -------------------------------------------------------
    def color(self, val: Any, where: str) -> Optional[Tuple[float, float, float, float]]:
        if not isinstance(val, str):
            self.pairs_unresolved += 1
            self.add("C5", "advisory", where, "colour value is not a string")
            return None
        rgb, reason = self.m.parse_rgba(val.strip())
        if rgb is None:
            self.pairs_unresolved += 1
            self.add("C5", "advisory", where,
                     f"colour {val.strip()!r} unresolved: {reason or 'unknown'}")
            return None
        return rgb

    # ---- size ---------------------------------------------------------
    def resolve_px(self, val: Any, where: str) -> Optional[float]:
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            return float(val)  # bare number: DTCG dimension defaults to px
        if isinstance(val, str):
            m = _SIZEDIM_RE.match(val.strip())
            if m:
                n, unit = float(m.group(1)), m.group(2).lower()
                root = self.a.root_font_px
                return {"px": 1.0, "rem": root, "em": root,
                        "pt": 4.0 / 3.0, "%": root / 100.0}[unit] * n
        self.sizes_unresolved += 1
        code = "F3"
        if self.a.strict_unresolved:
            self.add(code, "error", where,
                     f"size {val!r} not resolvable to px (refuses to guess)")
        else:
            self.add(code, "advisory", where,
                     f"size {val!r} not resolvable to px (refuses to guess)")
        return None

    def check_size(self, px: float, name: str, where: str) -> None:
        self.sizes_measured += 1
        floor = self.a.min_px
        if px + 1e-9 >= floor:
            return
        role = size_role(name)
        if role == "secondary":
            self.add("F2", "advisory", where,
                     f"{px:.2f}px microcopy-role token under the {floor:g}px "
                     "body floor (house rule, by-design for captions)")
        else:
            self.add("F1", "error", where,
                     f"{px:.2f}px body-role text under the {floor:g}px "
                     "floor (house lane rule; WCAG sets no px minimum)")

    # ---- pair ---------------------------------------------------------
    def check_pair(self, fg: Tuple[float, float, float, float],
                   bg: Tuple[float, float, float, float], role: str,
                   where: str, size_px: Optional[float],
                   weight: Optional[int], label: str) -> None:
        self.pairs_measured += 1
        comp = self.m.composite(fg, bg)
        ratio = self.m.contrast_ratio(comp, bg)
        large = size_px is not None and (
            size_px >= self.a.large_px
            or (size_px >= self.a.large_bold_px and (weight or 0) >= 700))
        if role in ("surface", "ui-soft"):
            why = ("layer separation" if role == "surface"
                   else "decorative separator")
            floor, code, sev, kind = 3.0, "C3", "advisory", \
                f"{why}, outside SC 1.4.11 scope"
        elif role == "ui":
            floor, code, sev, kind = 3.0, "C2", "error", "SC 1.4.11"
        elif large:
            floor, code, sev, kind = 3.0, "C1", "error", \
                "SC 1.4.3 large-scale"
        else:
            floor, code, sev, kind = float(self.a.aa), "C1", "error", \
                "SC 1.4.3 AA"
        note = " [composited]" if comp is not fg else ""
        det = (f"{label} {fmt_ratio(ratio)}:1 vs floor {floor:g}:1"
               f" ({kind}){note}")
        if ratio < floor:  # never rounded before compare (W3C law text)
            self.add(code, sev, where, det)
        elif role == "text" and ratio < self.a.aaa:
            self.add("C4", "advisory", where,
                     f"{label} {fmt_ratio(ratio)}:1 meets AA, not AAA "
                     f"({self.a.aaa:g}:1)")

    # ---- shape A: legacy pair export ----------------------------------
    def legacy(self, doc: Dict[str, Any], src: str) -> None:
        for i, e in enumerate(doc.get("tokens") or []):
            if not isinstance(e, dict) or "name" not in e or "fg" not in e \
                    or "bg" not in e:
                raise AuditError(f"{src}: legacy entry {i} needs "
                                 "name/fg/bg")
            where = f"{src}::{e['name']}"
            role = role_of(str(e["name"]))
            size = e.get("size_px")
            px = float(size) if isinstance(size, (int, float)) \
                and not isinstance(size, bool) else None
            wt = e.get("weight")
            fg = self.color(e["fg"], where)
            bg = self.color(e["bg"], where)
            if fg and bg:
                self.check_pair(fg, bg, role, where, px,
                                int(wt) if isinstance(wt, (int, float))
                                and not isinstance(wt, bool) else None,
                                f"{e['fg']} on {e['bg']}")

    # ---- shape B: DTCG --------------------------------------------------
    def dtcg(self, doc: Dict[str, Any], src: str) -> None:
        leaves: Dict[str, Dict[str, Any]] = {}

        def walk(node: Any, path: str) -> None:
            if not isinstance(node, dict):
                raise AuditError(f"{src}: non-object at {path or '(root)'}")
            if "$value" in node:
                leaves[path] = node
                return
            for k, v in node.items():
                if str(k).startswith("$"):
                    continue
                walk(v, f"{path}.{k}" if path else str(k))

        walk(doc, "")
        if not leaves:
            raise AuditError(f"{src}: no DTCG $value leaves found")

        def alias_once(val: str) -> Optional[str]:
            m = _ALIAS_RE.match(val)
            return m.group(1) if m else None

        def value_of(path: str, seen: Optional[set] = None,
                     origin: Optional[str] = None) -> Any:
            seen = set() if seen is None else seen
            if path in seen:
                self.unresolved += 1
                self.add("C5", "advisory", f"{src}::{origin or path}",
                         f"alias cycle via {path}")
                return _BAD
            seen.add(path)
            leaf = leaves.get(path)
            if leaf is None:
                self.unresolved += 1
                self.add("C5", "advisory", f"{src}::{origin or path}",
                         f"alias target missing: {path}")
                return _BAD
            v = leaf.get("$value")
            if isinstance(v, str):
                tgt = alias_once(v)
                if tgt is not None:
                    return value_of(tgt, seen, origin)
            return v

        # sizes
        for path, leaf in sorted(leaves.items()):
            t = str(leaf.get("$type") or "").lower()
            name = path.lower()
            is_size = t in ("dimension", "fontsize", "font-size", "typography")
            raw = leaf.get("$value")
            if t == "typography" and isinstance(raw, dict) \
                    and "fontSize" in raw:
                raw = raw["fontSize"]
                is_size = True
            if not is_size and any(h in name for h in SIZE_TYPE_HINT) \
                    and isinstance(raw, (str, int, float)) \
                    and not isinstance(raw, bool):
                if isinstance(raw, str) and re.search(
                        r"(px|rem|em|pt|%|vw|ch)$", raw.strip()):
                    is_size = True
            if not is_size:
                continue
            val = raw
            if isinstance(val, str) and alias_once(val):
                val = value_of(alias_once(val), None, path)
                if val is _BAD:
                    continue  # C5 recorded; do not double-count as F3
            px = self.resolve_px(val, f"{src}::{path}")
            if px is not None:
                self.check_size(px, path, f"{src}::{path}")

        # colours
        colors: Dict[str, Tuple[float, float, float, float]] = {}
        for path, leaf in sorted(leaves.items()):
            t = str(leaf.get("$type") or "").lower()
            # only colour-typed (or untyped) leaves resolve aliases here, so
            # a dimension alias is not counted twice across both loops.
            if t not in ("", "color"):
                continue
            raw = leaf.get("$value")
            if isinstance(raw, str) and alias_once(raw):
                raw = value_of(alias_once(raw), None, path)
                if raw is _BAD:
                    continue
            looks_color = isinstance(raw, str) and t == "" and bool(
                _HEXISH_RE.match(raw.strip()))
            if t == "color" or looks_color:
                rgb = self.color(raw, f"{src}::{path}")
                if rgb is not None:
                    colors[path] = rgb
        base = None
        for path in sorted(colors):
            if BASE_SURFACE_RE.search(path.lower()):
                base = path
                break
        for path, rgb in sorted(colors.items()):
            r = role_of(path)
            onm = re.search(r"(^|[/_.:-])on-(.+)$", path.lower())
            mate: Optional[str] = None
            if onm:
                for cand in sorted(colors):
                    if cand.lower().endswith("/" + onm.group(2)) or \
                            seg(cand) == onm.group(2):
                        mate = cand
                        break
            if mate is None:
                if base is None or base == path:
                    continue
                mate = base
            self.check_pair(rgb, colors[mate], r, f"{src}::{path}",
                            None, None, f"{path} on {mate}")

    # ---- run ------------------------------------------------------------
    def run(self, paths: List[str]) -> int:
        for p in paths:
            fp = Path(p)
            if not fp.is_file():
                print(f"error: input not found: {p}", file=sys.stderr)
                return 2
            try:
                text = fp.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                print(f"error: unreadable {p}: {exc.strerror}",
                      file=sys.stderr)
                return 2
            if self.m.sfw_scan(text):
                raise SfwTrip()
            try:
                doc = json.loads(text)
            except json.JSONDecodeError:
                print(f"error: {p} is not valid JSON", file=sys.stderr)
                return 2
            if not isinstance(doc, dict):
                print(f"error: {p}: top level must be an object",
                      file=sys.stderr)
                return 2
            self.inputs.append(fp.resolve().as_posix())
            if isinstance(doc.get("tokens"), list):
                self.legacy(doc, fp.name)
            else:
                self.dtcg(doc, fp.name)
        return 1 if self.errors else 0


def render_md(a: Aud, rc: int) -> str:
    L: List[str] = []
    L.append("# UI contrast + font-size audit (token exports)")
    L.append("")
    L.append(f"Schema `{SCHEMA}` · v{VERSION} · inputs: {len(a.inputs)} · "
             f"rc **{rc}** ({'PASS' if rc == 0 else 'FAIL'})")
    L.append("")
    L.append(f"- floors: body text >= **{a.a.min_px:g}px** (HOUSE lane rule — "
             "WCAG sets no px minimum; SC 1.4.4 covers 200% resize), "
             f"text AA **{a.a.aa:g}:1** (SC 1.4.3, unrounded compare), AAA "
             f"{a.a.aaa:g}:1, large-scale >= {a.a.large_px:g}px (>= "
             f"{a.a.large_bold_px:g}px bold -> 3:1), root font "
             f"{a.a.root_font_px:g}px")
    L.append(f"- errors: **{len(a.errors)}** | advisories: "
             f"**{len(a.advisories)}** | pairs measured: {a.pairs_measured} "
             f"(unresolved {a.pairs_unresolved}) | sizes measured: "
             f"{a.sizes_measured} (unresolved {a.sizes_unresolved}) | alias "
             f"faults: {a.unresolved}")
    L.append("")
    if a.by_law:
        L.append("| law | count |")
        L.append("|---|---:|")
        for code in sorted(a.by_law):
            L.append(f"| `{code}` | {a.by_law[code]} |")
        L.append("")
    for title, rows in (("errors", a.errors), ("advisories", a.advisories)):
        if rows:
            L.append(f"### {title}")
            L.append("")
            for r in sorted(rows, key=lambda x: (x["code"], x["where"])):
                L.append(f"- `{r['code']}` {r['where']} — {r['detail']}")
            L.append("")
    L.append("Grounds: w3.org/WAI/WCAG21/Understanding/contrast-minimum.html"
             " (4.5:1 / 3:1 large; no rounding before compare), w3.org/TR/"
             "WCAG21 (14pt ~= 1.2em is guidance, not a px floor), "
             "design-tokens.github.io/community-group/format (DTCG leaves).")
    return "\n".join(L) + "\n"


def report_dict(a: Aud, rc: int) -> Dict[str, Any]:
    return {
        "schema": SCHEMA, "version": VERSION, "rc": rc,
        "inputs": sorted(a.inputs),
        "floors": {"min_px": a.a.min_px, "aa": a.a.aa, "aaa": a.a.aaa,
                   "large_px": a.a.large_px,
                   "large_bold_px": a.a.large_bold_px,
                   "root_font_px": a.a.root_font_px,
                   "strict_unresolved": bool(a.a.strict_unresolved)},
        "pairs_measured": a.pairs_measured,
        "pairs_unresolved": a.pairs_unresolved,
        "sizes_measured": a.sizes_measured,
        "sizes_unresolved": a.sizes_unresolved,
        "alias_unresolved": a.unresolved,
        "errors": len(a.errors), "advisories": len(a.advisories),
        "by_law": dict(sorted(a.by_law.items())),
        "error_list": sorted(a.errors, key=lambda x: (x["code"], x["where"])),
        "advisory_list": sorted(a.advisories,
                                key=lambda x: (x["code"], x["where"])),
        "law_note": "C1/C2/C3 are WCAG SC 1.4.3 / 1.4.11 floors; F1/F2 are "
                    "the lane's house 14px body-floor rule, not a WCAG "
                    "number.",
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="ui_contrast_fontsize_audit.py",
        description="Read-only SFW token-export audit: body text < floor px, "
                    "pairs below WCAG AA. Browser-free, deterministic.")
    ap.add_argument("inputs", nargs="*",
                    help="token JSON files (default: "
                         + ",".join(DEFAULT_INPUTS) + ")")
    ap.add_argument("--min-px", type=float, default=14.0)
    ap.add_argument("--aa", type=float, default=4.5)
    ap.add_argument("--aaa", type=float, default=7.0)
    ap.add_argument("--large-px", type=float, default=24.0)
    ap.add_argument("--large-bold-px", type=float, default=18.66)
    ap.add_argument("--root-font-px", type=float, default=16.0)
    ap.add_argument("--strict-unresolved", action="store_true",
                    help="count A3/A4 toward rc 1")
    ap.add_argument("--json", action="store_true",
                    help="machine report on stdout instead of Markdown")
    ap.add_argument("--md-out", help="write the Markdown roll-up to a file")
    ap.add_argument("--json-out", help="write the JSON report to a file")
    a = ap.parse_args(argv)
    if a.root_font_px <= 0 or a.min_px < 0 or a.aa <= 0:
        print("error: floors must be positive", file=sys.stderr)
        return 2
    paths = a.inputs or DEFAULT_INPUTS
    aud = Aud(a)
    try:
        rc = aud.run(paths)
        if a.strict_unresolved and not aud.errors \
                and aud.pairs_unresolved + aud.sizes_unresolved > 0:
            rc = 1
    except SfwTrip:
        print("SFW fail-closed: banned token in scope. No report written.",
              file=sys.stderr)
        return 3
    except AuditError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    rep = report_dict(aud, rc)
    md = render_md(aud, rc)
    blob = json.dumps(rep, sort_keys=True, indent=1)
    if aud.m.sfw_scan(md) or aud.m.sfw_scan(blob):
        print("SFW fail-closed at render. No report written.",
              file=sys.stderr)
        return 3
    if a.md_out:
        Path(a.md_out).write_text(md, encoding="utf-8")
    if a.json_out:
        Path(a.json_out).write_text(blob + "\n", encoding="utf-8")
    if a.json:
        print(blob)
    else:
        print(md, end="" if md.endswith("\n") else "\n")
    return rc


if __name__ == "__main__":
    sys.exit(main())
