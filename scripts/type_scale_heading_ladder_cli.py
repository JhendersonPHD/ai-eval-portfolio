#!/usr/bin/env python3
r"""type_scale_heading_ladder_cli.py — mm2 W365: HEADING-LEVEL type scale audit.

Schema ``l3-portfolio/type-scale-heading-ladder/v1``. Read-only, stdlib-only,
offline, no clock, no network, byte-deterministic. Answers the one typography
question no incumbent gate can, because every one of them reads a font size as a
value that belongs to a LADDER, never to a SEMANTIC LEVEL: *does each heading
level own a distinct, correctly ordered rung, and is body text above the floor?*

COLLISION MAP (incumbents read in full 2026-12-29 before writing).
  scripts/typography_scale_lineheight_sc_cli.py (W343, T1-T5/A1) — fits ONE
    modular ratio over the whole per-theme size ladder. It never binds a size to
    a heading LEVEL, so it cannot see h1 < h2, h2 == h3, or a level that is
    simply absent from the corpus.
  tools/css_font_step_ratio_cli.py (W349, F1-F5) — consecutive font-size STEPS on
    the sorted distinct size set. Two levels sharing one size collapse to a single
    rung there and vanish; an inverted level order is invisible because the set is
    sorted before grading.
  scripts/typography_measure_audit_cli.py (W648) — measure (max-width/ch).
  scripts/spacing_scale_audit_cli.py (W354) — margin/padding/gap grid.
  scripts/ui_contrast_fontsize_audit.py (W112, F1/F2) — EXPORTED TOKEN JSON only,
    14px floor, contrast pairs. No CSS, no heading levels.
  scripts/css_var_typo_pair_cli.py (W328) — dead custom-property join, no sizes.
  scripts/mobile_card_clamp_budget_cli.py (W228) — line-clamp, not font-size.
  The axis owned here is the LEVEL BINDING: selector -> h1..h6 (CSS) or token
  path -> level (JSON), resolved to px, graded for order, distinctness, gaps, and
  against the body floor.

DELEGATION, not a second parser: ``rules_from_css``, ``file_rules``,
``type_decls``, ``build_themes``, ``themes_for_rule``, ``resolve_value``,
``size_px``, ``split_args``, ``blank_keep_lines`` and the px/unit tables are
HARD-IMPORTED from typography_scale_lineheight_sc_cli (W343). Two px resolvers in
one repo would drift; the ladder here must agree with the ladder there.

IS THIS WCAG? NO — AND THE TOOL SAYS SO.
  WCAG 2.2 SC 1.4.4 Resize Text requires text to reach 200% without loss of
  content; it states NO minimum font size in px and NO heading-scale rule
  (https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html, retrieved
  2026-12-29). MDN's font-size reference likewise sets no floor and only advises
  relative units (https://developer.mozilla.org/en-US/docs/Web/CSS/font-size).
  The 12px default below is a HOUSE legibility convention, exposed as
  ``--min-body-px``; the level laws are design-guide conventions. That is why the
  laws are named H*/B*/X* and never SC numbers.

THE LAWS.
  Errors (rc 1):
    H1 heading_level_inverted     two adjacent declared levels resolve out of
                                  order: the deeper level is LARGER by more than
                                  --tie-eps. The visual hierarchy contradicts the
                                  document outline.
    H2 heading_rung_duplicate     two adjacent declared levels resolve to the same
                                  size (|delta| <= --tie-eps): two semantic
                                  levels, one rendered rung — the step between
                                  them is SKIPPED.
    H3 heading_level_missing      a level between the lowest and highest declared
                                  level is declared nowhere in that ladder: the
                                  scale skips a rung of the outline entirely.
    B1 body_below_min_px          a body-role rule/token resolves below
                                  --min-body-px (default 12.0).
  Advisories (rc-neutral unless --strict-advisories):
    H4 heading_below_body         a heading level resolves smaller than the body
                                  base of the same ladder.
    H5 heading_level_forked       one level resolves to several distinct sizes in
                                  the same ladder (utility/modifier/specificity
                                  fork within one context and band).
    B2 microcopy_below_min_px     a microcopy-role (caption/label/footnote) value
                                  below the floor — often intentional, so advisory.
    X1 heading_size_unresolved    a heading rule's font-size cannot be resolved to
                                  px (unresolved var(), calc(), smaller/larger);
                                  counted, never guessed, no level claim made.

LADDER KEY — what a "ladder" IS (and why the first corpus run was wrong).
  A ladder is one (file, theme, media band, ancestor context). The first run
  graded one ladder per (file, theme) and produced 27 H1 inversions on a corpus
  whose headings are all correctly ordered: it compared ``.bpt-print-brief h2``
  against ``.bpt-card-head h3`` — two components that never render on the same
  element. Level order is only a claim about sizes that can co-occur, so:
    * ancestor context = the compounds before the one carrying the level
      (``.card h2`` -> ``.card``; ``h1.hero`` -> ``""``). Combinators are
      normalised away, so ``.a > h2`` and ``.a h2`` share a context.
    * media band = the W343 band of the rule (``base`` / ``dark`` / ``light`` /
      ``other``). A phone breakpoint that inverts the scale for small screens
      is its own ladder, not a defect of the desktop one.
    * JSON token group = the parent path (``typography.h1`` and
      ``marketing.h1`` are two ladders).
  Every finding carries ``theme``/``band``/``context`` so the scope of the claim
  is visible in the output, not just in this docstring.

SIMPLIFICATIONS (disclosed): a level's size is the LAST declaration in source
order within its ladder — specificity is not modelled; em/% resolve against the
theme root, not the parent chain; clamp()/min()/max() grade at their MINIMUM
bound; a band with no body base of its own inherits the base band's; JSON numbers
are read as px; unknown-role selectors below the floor are COUNTED
(``other_below_floor``) and never convicted.
"""
from __future__ import annotations

import argparse
import fnmatch
import importlib.util as _ilu
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/type-scale-heading-ladder/v1"
TOOL = "type_scale_heading_ladder_cli.py"

SIBLING = Path(__file__).resolve().parent / "typography_scale_lineheight_sc_cli.py"

BANNED_RE = re.compile(r"\b(?:porn|nude|explicit[-_ ]?content)\b", re.I)
SKIP_DIRS = ("node_modules", "__pycache__", ".git", "dist", "build", "vendor")
CSS_EXT = (".css",)
HTML_EXT = (".html", ".htm")
JSON_EXT = (".json",)
SUPPORTED_EXT = CSS_EXT + HTML_EXT + JSON_EXT

# ---- role vocab ----------------------------------------------------------
# A heading level is an ELEMENT token: ``h1``, ``.card h2``, ``:is(h1, h2)``.
# ``.h1``/``#h1``/``hero-1``/``h12`` are NOT levels and must not match.
HEAD_RE = re.compile(r"(?<![\w.\-#])h([1-6])(?![\w\-])")
BODY_EL_RE = re.compile(
    r"(?<![\w.\-#])(p|body|html|li|td|th|dd|dt|blockquote|main|article)"
    r"(?![\w\-])")
BODY_CLASS_RE = re.compile(
    r"\.(?:body|paragraph|para|prose|copy|content|lead|base|default)(?![\w\-])")
MICRO_CLASS_RE = re.compile(
    r"\.(?:caption|footnote|foot|label|small|micro|meta|tiny|xs|sm|badge"
    r"|eyebrow|kicker|legal|disclaimer|overline|helper|hint)(?![\w\-])")
ATTR_RE = re.compile(r"\[[^\]]*\]")
STR_RE = re.compile(r"\"[^\"]*\"|'[^']*'")

JSON_HEAD_SEG_RE = re.compile(r"^(?:h|heading|title|level)[-_]?([1-6])$")
# ``heading-1``/``heading 1``/``heading_1`` also arrive as TWO segments once the
# path is split on separators, so the pair form needs its own match.
JSON_HEAD_PAIR_RE = re.compile(r"^(?:heading|title|level)$")
JSON_BODY_SEGS = frozenset((
    "body", "paragraph", "para", "prose", "copy", "text", "base", "default",
    "root", "p", "content", "lead", "article", "main", "regular", "normal"))
JSON_MICRO_SEGS = frozenset((
    "caption", "footnote", "foot", "label", "small", "micro", "meta", "tiny",
    "xs", "sm", "badge", "eyebrow", "kicker", "legal", "disclaimer", "overline",
    "helper", "hint"))
SIZE_KEYS = ("size_px", "fontSize", "font-size", "size")
SIZE_TYPES = frozenset(("fontsize", "dimension"))
SIZE_HINT_RE = re.compile(r"(?:font|size|text|type)", re.I)
ALIAS_RE = re.compile(r"^\{([^{}]+)\}$")

LAW_ORDER = ("H1", "H2", "H3", "H4", "H5", "B1", "B2", "X1")
LAW_TITLE = {
    "H1": "heading_level_inverted",
    "H2": "heading_rung_duplicate",
    "H3": "heading_level_missing",
    "H4": "heading_below_body",
    "H5": "heading_level_forked",
    "B1": "body_below_min_px",
    "B2": "microcopy_below_min_px",
    "X1": "heading_size_unresolved",
}


class InputLaw(Exception):
    """rc 2: bad invocation, unreadable input, or a vacuous scope."""


class BoundaryLaw(Exception):
    """rc 3: protected tree, raw LAN literal, or banned vocabulary."""


# ---- sibling delegation --------------------------------------------------

def load_sibling():
    if not SIBLING.is_file():
        raise InputLaw(f"shared typography module missing: {SIBLING.name}")
    spec = _ilu.spec_from_file_location("w343_type_scale", SIBLING)
    if spec is None or spec.loader is None:
        raise InputLaw("shared typography module not loadable")
    mod = _ilu.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as exc:  # noqa: BLE001 - surface as invocation fault
        raise InputLaw(
            f"shared typography module failed: {type(exc).__name__}") from None
    for attr in ("rules_from_css", "file_rules", "type_decls", "build_themes",
                 "themes_for_rule", "resolve_value", "size_px", "split_args",
                 "check_boundary", "ROOTISH", "ROOT_DEFAULT"):
        if not hasattr(mod, attr):
            raise InputLaw(f"shared typography module lost {attr}")
    return mod


# ---- guards --------------------------------------------------------------

def guard_args(raw: Sequence[str], mod) -> None:
    for a in raw:
        try:
            mod.check_boundary(a)
        except Exception:  # noqa: BLE001 - W343 BoundaryLaw, value never echoed
            raise BoundaryLaw("boundary: protected tree or LAN literal in "
                              "arguments (not echoed)") from None
    if BANNED_RE.search(" ".join(raw)):
        raise BoundaryLaw("boundary: banned explicit vocabulary in arguments")


def guard_text(text: str, mod) -> None:
    if mod.LAN_RE.search(text):
        raise BoundaryLaw("boundary: raw private-LAN literal in scanned content")
    if BANNED_RE.search(text):
        raise BoundaryLaw("boundary: banned explicit vocabulary in scanned content")


# ---- scope ---------------------------------------------------------------

def iter_files(root: Path, exclude: Sequence[str]):
    if root.is_file():
        yield root
        return
    for f in sorted(root.rglob("*")):
        if not f.is_file() or f.suffix.lower() not in SUPPORTED_EXT:
            continue
        if any(part in SKIP_DIRS for part in f.parts):
            continue
        rel = str(f)
        if any(fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(f.name, p)
               for p in exclude):
            continue
        yield f


# ---- CSS side ------------------------------------------------------------

def css_role(sel: str) -> Tuple[str, Optional[int]]:
    """(role, heading level) for one selector part.

    The SUBJECT compound (the last one) decides the role: a rule applies to the
    element its subject matches, so ``body.landing-page .eyebrow`` styles an
    eyebrow, not the body, and ``h2 span`` styles a span inside a heading, not
    the heading. Ancestors are consulted only for body/microcopy evidence
    (``.prose span`` is body text), never to bind a heading level.

    Subject precedence is heading > microcopy > body: ``p.caption`` is small
    print (advisory), not a body-floor error."""
    comps = split_compounds(sel)
    if not comps:
        return "other", None
    subject = STR_RE.sub(" ", ATTR_RE.sub(" ", comps[-1]))
    hm = HEAD_RE.search(subject)
    if hm:
        return "heading", int(hm.group(1))
    if MICRO_CLASS_RE.search(subject):
        return "microcopy", None
    if BODY_EL_RE.search(subject) or BODY_CLASS_RE.search(subject):
        return "body", None
    ancestors = STR_RE.sub(" ", ATTR_RE.sub(" ", " ".join(comps[:-1])))
    if BODY_EL_RE.search(ancestors) or BODY_CLASS_RE.search(ancestors):
        return "body", None
    if MICRO_CLASS_RE.search(ancestors):
        return "microcopy", None
    return "other", None


def split_compounds(sel: str) -> List[str]:
    """Selector compounds, combinators dropped.

    Splits only at whitespace/combinators OUTSIDE ``[]`` and quotes, so an
    attribute value containing a space (``[title="a b"] .x h2``) stays one
    compound instead of being torn in half."""
    out: List[str] = []
    cur: List[str] = []
    depth = 0
    quote = ""
    for ch in sel:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = ""
            continue
        if ch in "\"'":
            quote = ch
            cur.append(ch)
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth = max(0, depth - 1)
        elif depth == 0 and (ch in ">+~" or ch.isspace()):
            if cur:
                out.append("".join(cur))
                cur = []
            continue
        cur.append(ch)
    if cur:
        out.append("".join(cur))
    return out


def heading_context(sel: str) -> str:
    """Ancestor chain of the compound that carries the heading level.

    ``h1.hero`` -> ``""`` (the modifier is on the heading itself);
    ``.card h2`` -> ``".card"``; ``.card > h2`` -> ``".card"``.

    WHY: a heading level's size is a property of its CONTEXT, not of the file.
    ``.print-brief h2 { 14px }`` next to ``.card-head h3 { 15.68px }`` is two
    components, not an inverted outline — grading one ladder per (theme, level)
    across every context convicts the whole corpus for a difference that never
    renders on one element. Combinators are normalised away, so ``.a > h2`` and
    ``.a h2`` share a context (disclosed simplification).

    The subject is the RIGHTMOST compound (MDN: selectors read right to left;
    https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Selectors/Selector_structure,
    retrieved 2026-12-29), so the context is everything before it. Only called
    for selectors whose subject carries a level (see ``css_role``)."""
    comps = split_compounds(sel)
    if len(comps) < 2:
        return ""
    return " ".join(comps[:-1])


def root_element_rule(sel: str) -> bool:
    """True when EVERY part of the selector list addresses the root element.
    ``rem`` resolves against ``html``/``:root`` only, so a ``body`` font-size
    must never become the root size (W343's ROOTISH includes ``body`` because it
    also reads leading from there; using it here would shrink every rem by the
    body ratio)."""
    parts = [p.strip().lower() for p in sel.split(",") if p.strip()]
    return bool(parts) and all(p in (":root", "html") for p in parts)


def base_element_rule(sel: str) -> bool:
    """True when the selector list is only root/body element selectors — the
    declarations that define a ladder's BODY BASE."""
    parts = [p.strip().lower() for p in sel.split(",") if p.strip()]
    return bool(parts) and all(p in (":root", "html", "body") for p in parts)


def css_entries(path: Path, text: str, mod, stats: Dict[str, int]):
    """-> ({(theme, level): [(px, line, selector)]},
           [(role, level, px, line, selector, theme)],
           {theme: body-base px})"""
    rules, inline = mod.file_rules(path)
    rules = list(rules) + list(inline)
    themes = mod.build_themes(rules)
    stats["css_rules"] += len(rules)
    # W343's build_themes only mints ``media-dark``/``media-light`` when that
    # band declares custom properties, yet themes_for_rule still returns the band
    # name for every rule inside it. A band with no token overrides resolves
    # var() against the DEFAULT map, so synthesise the band here rather than
    # dropping its ladder.
    for r in rules:
        if r.media in ("dark", "light"):
            name = f"media-{r.media}"
            if name not in themes:
                themes[name] = dict(themes.get("default", {}))

    root_px: Dict[str, float] = {}
    for tn in sorted(themes):
        tmap = themes[tn]
        root = None
        for r in rules:
            if not root_element_rule(r.sel):
                continue
            decls = mod.type_decls(r)
            if "font-size" not in decls:
                continue
            if tn not in mod.themes_for_rule(r.sel, r.media, themes):
                continue
            ev = mod.size_px(
                mod.resolve_value(decls["font-size"], tmap, stats) or "",
                mod.ROOT_DEFAULT, None, stats)
            if ev:
                root = ev.px
        if root is None:
            stats["root_default_16"] += 1
            root = mod.ROOT_DEFAULT
        else:
            stats["root_from_theme"] += 1
        root_px[tn] = root

    ladders: Dict[Tuple[str, str, str, int], List[Tuple[float, int, str]]] = {}
    plain: List[Tuple[str, Optional[int], Optional[float], int, str, str]] = []
    base: Dict[Any, float] = {}
    for r in rules:
        decls = mod.type_decls(r)
        if "font-size" not in decls:
            continue
        for tn in sorted(mod.themes_for_rule(r.sel, r.media, themes)):
            tmap = themes[tn]
            raw = mod.resolve_value(decls["font-size"], tmap, stats)
            ev = mod.size_px(raw or "", root_px[tn], None, stats)
            px = ev.px if ev else None
            if ev and ev.fluid:
                stats["clamp_sizes"] += 1
            if ev is None:
                stats["unresolved_sizes"] += 1
            if px is not None and base_element_rule(r.sel):
                # Keyed by (theme, band) so a print/phone body size never
                # becomes the base for the screen ladder. The theme-wide
                # fallback is the BASE band's last declaration (cascade order);
                # a band's own base always wins over it.
                band = r.media or "base"
                base[(tn, band)] = px
                if band == "base":
                    base[tn] = px
            for sel in mod.split_args(r.sel):
                sel = sel.strip()
                if not sel:
                    continue
                role, level = css_role(sel)
                stats[f"role_{role}"] += 1
                plain.append((role, level, px, r.line, sel, tn))
                if role == "heading" and level is not None:
                    ladders.setdefault(
                        (tn, r.media or "base", heading_context(sel), level),
                        []).append(
                        (px if px is not None else -1.0, r.line, sel))
    return ladders, plain, base


# ---- JSON side -----------------------------------------------------------

def json_role(path_str: str) -> Tuple[str, Optional[int]]:
    segs = [s for s in re.split(r"[/_.:\-]+", path_str.lower()) if s]
    for i, s in enumerate(segs):
        m = JSON_HEAD_SEG_RE.match(s)
        if m:
            return "heading", int(m.group(1))
        if JSON_HEAD_PAIR_RE.match(s) and i + 1 < len(segs) \
                and segs[i + 1] in ("1", "2", "3", "4", "5", "6"):
            return "heading", int(segs[i + 1])
    if any(s in JSON_MICRO_SEGS for s in segs):
        return "microcopy", None
    if any(s in JSON_BODY_SEGS for s in segs):
        return "body", None
    return "other", None


class JsonLine:
    """Token-path -> line lookup over the raw text (deterministic).

    A leaf's line is the line of its OWNING KEY: the last path segment that is
    not an array index. The key is anchored to a word boundary so ``"p"`` never
    matches inside ``"px"``, and the search starts after the previous leaf's
    position so repeated names resolve in document order. Unfound -> line 1."""

    def __init__(self, raw: str):
        self.raw = raw
        self.cursor = 0

    def line(self, tpath: str) -> int:
        segs = [s for s in re.split(r"\.", tpath) if s]
        key = ""
        for s in reversed(segs):
            if re.fullmatch(r"\[\d+\]", s):
                continue
            key = re.sub(r"\[\d+\]", "", s)
            break
        if not key:
            return 1
        needle = '"' + key + '"'
        idx = -1
        for m in re.finditer(re.escape(needle), self.raw):
            if m.start() >= self.cursor:
                idx = m.start()
                break
        if idx < 0:
            idx = self.raw.find(needle)
        if idx < 0:
            return 1
        self.cursor = idx
        return 1 + self.raw.count("\n", 0, idx)


def json_leaves(doc: Any, path: str, out: List[Tuple[str, Any, str, str]]) -> None:
    """Collect (token_path, raw_value, size_key, name_key) size leaves."""
    if isinstance(doc, dict):
        size_key = next((k for k in SIZE_KEYS if k in doc), None)
        if size_key is not None and not isinstance(doc[size_key], (dict, list)):
            out.append((path, doc[size_key], size_key, str(doc.get("name", ""))))
            return
        if "$value" in doc:
            val = doc["$value"]
            typ = str(doc.get("$type", "")).lower()
            hinted = bool(SIZE_HINT_RE.search(path))
            if isinstance(val, dict):
                if "fontSize" in val:
                    out.append((path, val["fontSize"], "fontSize",
                                str(doc.get("name", ""))))
                    return
            elif typ in SIZE_TYPES or (not typ and hinted):
                out.append((path, val, "$value", str(doc.get("name", ""))))
                return
        for k in sorted(doc):
            if k.startswith("$"):
                continue
            json_leaves(doc[k], f"{path}.{k}" if path else k, out)
    elif isinstance(doc, list):
        for i, item in enumerate(doc):
            json_leaves(item, f"{path}[{i}]", out)


def json_px(val: Any, mod, stats: Dict[str, int]) -> Optional[float]:
    if isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        ev = mod.size_px(val, mod.ROOT_DEFAULT, None, stats)
        return ev.px if ev else None
    if isinstance(val, dict):
        for k in ("value", "$value", "px", "size"):
            if k in val:
                return json_px(val[k], mod, stats)
    return None


def json_entries(path: Path, text: str, mod, stats: Dict[str, int]):
    try:
        doc = json.loads(text)
    except ValueError:
        raise InputLaw(f"unparsable JSON fixture: {path.name}")
    raw_leaves: List[Tuple[str, Any, str, str]] = []
    json_leaves(doc, "", raw_leaves)
    if not raw_leaves:
        return {}, [], {}

    alias_map: Dict[str, Any] = {}
    for tpath, val, _key, _name in raw_leaves:
        alias_map[tpath] = val

    def resolve(val: Any, depth: int = 0) -> Optional[Any]:
        if depth > 4:
            return None
        if isinstance(val, str):
            m = ALIAS_RE.match(val.strip())
            if m:
                target = m.group(1).strip()
                if target not in alias_map:
                    stats["json_alias_unresolved"] += 1
                    return None
                stats["json_aliases_resolved"] += 1
                return resolve(alias_map[target], depth + 1)
        return val

    lines = JsonLine(text)
    ladders: Dict[Tuple[str, str, str, int], List[Tuple[float, int, str]]] = {}
    plain: List[Tuple[str, Optional[int], Optional[float], int, str, str]] = []
    body_px: List[float] = []
    for tpath, val, _key, name in raw_leaves:
        stats["json_leaves"] += 1
        px = json_px(resolve(val), mod, stats)
        if px is None:
            stats["unresolved_sizes"] += 1
        role, level = json_role(name or tpath)
        stats[f"role_{role}"] += 1
        line = lines.line(tpath)
        label = name or tpath
        plain.append((role, level, px, line, label, "json"))
        if role == "body" and px is not None:
            body_px.append(px)
        if role == "heading" and level is not None:
            # The token GROUP is the context: ``typography.h1`` and
            # ``marketing.h1`` are two ladders, not one merged set.
            group = tpath.rsplit(".", 1)[0] if "." in tpath else ""
            ladders.setdefault(("json", "base", group, level), []).append(
                (px if px is not None else -1.0, line, label))
    # A token file has no element cascade, so the body base is the largest
    # body-role token; H4 compares headings against it.
    base = {"json": max(body_px)} if body_px else {}
    return ladders, plain, base


# ---- grading -------------------------------------------------------------

def audit(roots: Sequence[Path], exclude: Sequence[str], mod,
          min_body_px: float, tie_eps: float) -> Tuple[Dict[str, Any],
                                                      List[Dict[str, Any]]]:
    stats: Dict[str, int] = {
        "files_scanned": 0, "css_files": 0, "json_files": 0, "css_rules": 0,
        "role_heading": 0, "role_body": 0, "role_microcopy": 0, "role_other": 0,
        "unresolved_sizes": 0, "clamp_sizes": 0, "root_from_theme": 0,
        "root_default_16": 0, "json_leaves": 0, "json_aliases_resolved": 0,
        "json_alias_unresolved": 0, "other_below_floor": 0, "ladders_graded": 0,
        # W343's resolver indexes these unconditionally; a shared stats dict
        # keeps one counter set for both modules.
        "calc_skipped": 0, "size_unparsed": 0, "keyword_sizes": 0,
        "kw_relative_skipped": 0, "var_unresolved": 0, "var_fallback_used": 0,
        "lineheight_normal": 0, "lineheight_unparsed": 0,
        "lineheight_no_own_size": 0, "vw_only": 0,
    }
    findings: List[Dict[str, Any]] = []
    seen: set = set()
    levels_seen: set = set()

    def add(code: str, sev: str, f: str, line: int, msg: str,
            **extra: Any) -> None:
        k = (code, f, line, msg)
        if k in seen:
            return
        seen.add(k)
        rec = {"code": code, "law": LAW_TITLE[code], "severity": sev,
               "file": f, "line": line, "message": msg}
        rec.update(extra)
        findings.append(rec)

    for root in roots:
        for path in iter_files(root, exclude):
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                raise InputLaw(f"unreadable file: {path.name}")
            guard_text(text, mod)
            stats["files_scanned"] += 1
            key = str(path)
            if path.suffix.lower() in JSON_EXT:
                stats["json_files"] += 1
                ladders, plain, base_of = json_entries(path, text, mod, stats)
            else:
                stats["css_files"] += 1
                ladders, plain, base_of = css_entries(path, text, mod, stats)

            for role, _level, px, line, label, theme in plain:
                if px is None or px >= min_body_px:
                    continue
                if role == "body":
                    add("B1", "error", key, line,
                        f"{label} resolves to {px:.2f}px, below the "
                        f"{min_body_px:.2f}px body floor (house convention, "
                        f"not WCAG)", role=role, px=round(px, 4), theme=theme)
                elif role == "microcopy":
                    add("B2", "advisory", key, line,
                        f"{label} resolves to {px:.2f}px, below the "
                        f"{min_body_px:.2f}px floor — microcopy is often "
                        f"intentional", role=role, px=round(px, 4), theme=theme)
                else:
                    stats["other_below_floor"] += 1

            for theme, band, ctx in sorted(
                    {(t, b, c) for t, b, c, _ in ladders}):
                levels = sorted(lv for (t, b, c, lv) in ladders
                                if t == theme and b == band and c == ctx)
                if not levels:
                    continue
                levels_seen.update(levels)
                stats["ladders_graded"] += 1
                where = ""
                if ctx:
                    where += f" in {ctx}"
                if band != "base":
                    where += f" under @media {band}"
                size_of: Dict[int, float] = {}
                for lv in levels:
                    decls = sorted(ladders[(theme, band, ctx, lv)],
                                   key=lambda d: (d[1], d[2]))
                    px = decls[-1][0]
                    line = decls[-1][1]
                    label = decls[-1][2]
                    if px < 0:
                        add("X1", "advisory", key, line,
                            f"heading level h{lv} ({label}){where} has no "
                            f"resolvable font-size — no level claim made",
                            level=lv, theme=theme,
                            context=ctx, band=band)
                        continue
                    size_of[lv] = px
                    distinct = sorted({round(d[0], 4) for d in decls if d[0] >= 0})
                    if len(distinct) > 1:
                        add("H5", "advisory", key, line,
                            f"h{lv}{where} resolves to {len(distinct)} distinct "
                            f"sizes "
                            f"({', '.join(f'{d:.2f}px' for d in distinct)}) in "
                            f"one ladder — the level is forked",
                            level=lv, theme=theme,
                            context=ctx, band=band,
                            sizes=[round(d, 4) for d in distinct])
                graded = [lv for lv in levels if lv in size_of]
                # H3 is about the OUTLINE, not the sizes: a level that is
                # declared but unresolvable still exists, so the span is taken
                # over every declared level, not over the graded subset.
                for lv in range(levels[0] + 1, levels[-1]):
                    if lv not in levels:
                        # Anchor the finding at the deepest declared level ABOVE
                        # the gap: that is the rung the outline jumps from.
                        above = max(x for x in levels if x < lv)
                        anchor = sorted(ladders[(theme, band, ctx, above)],
                                        key=lambda d: (d[1], d[2]))[-1]
                        add("H3", "error", key, anchor[1],
                            f"heading level h{lv} is declared nowhere in this "
                            f"ladder{where} (declared: "
                            f"{', '.join('h' + str(x) for x in levels)}) — the "
                            f"scale skips a rung of the outline",
                            level=lv, theme=theme,
                            context=ctx, band=band)
                for a, b in zip(graded, graded[1:]):
                    pa, pb = size_of[a], size_of[b]
                    la = sorted(ladders[(theme, band, ctx, a)],
                                key=lambda d: (d[1], d[2]))[-1]
                    lb = sorted(ladders[(theme, band, ctx, b)],
                                key=lambda d: (d[1], d[2]))[-1]
                    if pb > pa + tie_eps:
                        add("H1", "error", key, lb[1],
                            f"h{b} ({pb:.2f}px, {lb[2]}){where} is LARGER than "
                            f"h{a} ({pa:.2f}px, {la[2]}) — the visual hierarchy "
                            f"inverts the document outline",
                            levels=[a, b], theme=theme,
                            context=ctx, band=band,
                            px=[round(pa, 4), round(pb, 4)])
                    elif abs(pb - pa) <= tie_eps:
                        add("H2", "error", key, lb[1],
                            f"h{a} ({pa:.2f}px) and h{b} ({pb:.2f}px){where} "
                            f"share one rung — the step between them is skipped",
                            levels=[a, b], theme=theme,
                            context=ctx, band=band,
                            px=[round(pa, 4), round(pb, 4)])
                # H4 compares against the ladder's DECLARED body base
                # (:root/html/body in CSS, largest body token in JSON), never
                # against an arbitrary body-role rule: a stray `p{font-size:9px}`
                # must not make every heading look too small. A context ladder
                # with no base of its own inherits the theme's base.
                base = base_of.get((theme, band))
                if base is None:
                    base = base_of.get(theme)
                if base is not None:
                    for lv in graded:
                        if size_of[lv] < base - tie_eps:
                            dl = sorted(ladders[(theme, band, ctx, lv)],
                                        key=lambda d: (d[1], d[2]))[-1]
                            add("H4", "advisory", key, dl[1],
                                f"h{lv} ({size_of[lv]:.2f}px, {dl[2]}){where} "
                                f"renders smaller than this ladder's body base "
                                f"({base:.2f}px)",
                                level=lv, theme=theme, context=ctx,
                                band=band,
                                px=[round(size_of[lv], 4), round(base, 4)])

    findings.sort(key=lambda f: (f["file"], f["line"], f["code"], f["message"]))
    census = dict(stats)
    census["levels_declared"] = sorted(levels_seen)
    return census, findings


# ---- reporting -----------------------------------------------------------

def render_md(payload: Dict[str, Any]) -> str:
    lines = [f"# type scale heading ladder audit ({payload['schema']})", ""]
    c = payload["census"]
    lines.append("| census | value |")
    lines.append("|---|---|")
    for k in sorted(c):
        v = c[k]
        lines.append(f"| {k} | {', '.join(map(str, v)) if isinstance(v, list) else v} |")
    lines.append("")
    lines.append(f"errors: {payload['errors']} · advisories: {payload['advisories']}")
    lines.append("")
    lines.append("## scope")
    lines.append("")
    lines.append("- A ladder is one (theme, media band, ancestor context, file): "
                 "levels in different components or bands are never compared.")
    lines.append("- Media bands come from the shared W343 parser: "
                 "`dark` / `light` / `other`; a band with no band-specific "
                 "body base inherits the base band's. Every non-colour-scheme "
                 "query collapses into ONE `other` band, so two width "
                 "breakpoints that both restyle a level surface as an H5 fork.")
    lines.append("- Cascade specificity is NOT modelled: within one ladder the "
                 "last declaration of a level wins, and H5 reports the distinct "
                 "sizes it saw.")
    lines.append("- Fluid `clamp()` sizes are graded at the MINIMUM bound.")
    lines.append("- `--min-body-px` is a house convention; WCAG 2.2 SC 1.4.4 "
                 "sets no px floor and no heading-scale rule.")
    lines.append("")
    for f in payload["findings"]:
        lines.append(f"- **{f['code']}** {f['file']}:{f['line']} — {f['message']}")
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--root", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--min-body-px", type=float, default=12.0)
    ap.add_argument("--tie-eps", type=float, default=0.5)
    ap.add_argument("--max-findings", type=int, default=0)
    ap.add_argument("--top", type=int, default=0)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    args = build_parser().parse_args(argv)
    try:
        mod = load_sibling()
    except InputLaw as exc:
        print(f"input law: {exc}", file=sys.stderr)
        return 2
    try:
        guard_args(argv, mod)
        if not args.root:
            raise InputLaw("no --root given")
        if args.max_findings < 0 or args.top < 0:
            raise InputLaw("--max-findings/--top must be >= 0")
        if args.min_body_px <= 0 or args.tie_eps < 0:
            raise InputLaw("--min-body-px must be > 0 and --tie-eps >= 0")
        roots: List[Path] = []
        for r in args.root:
            p = Path(r)
            if not p.exists():
                raise InputLaw("root does not exist")
            roots.append(p)
        for out in (args.json_out, args.md_out):
            if out:
                guard_args([out], mod)
        census, findings = audit(roots, args.exclude, mod, args.min_body_px,
                                 args.tie_eps)
    except InputLaw as exc:
        print(f"input law: {exc}", file=sys.stderr)
        return 2
    except BoundaryLaw as exc:
        print(str(exc), file=sys.stderr)
        return 3

    if census["files_scanned"] == 0:
        print("input law: no CSS/HTML/JSON in scope", file=sys.stderr)
        return 2
    if (census["role_heading"] + census["role_body"]
            + census["role_microcopy"]) == 0:
        print("input law: vacuous run (no heading, body or microcopy "
              "font-size declarations)", file=sys.stderr)
        return 2

    errors = sum(1 for f in findings if f["severity"] == "error")
    advisories = len(findings) - errors
    shown = findings
    if args.max_findings:
        shown = shown[:args.max_findings]
    if args.top:
        shown = shown[:args.top]
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["code"]] = by_law.get(f["code"], 0) + 1
    payload = {
        "schema": SCHEMA, "tool": TOOL, "version": VERSION,
        "roots": [str(r) for r in roots],
        "min_body_px": args.min_body_px, "tie_eps": args.tie_eps,
        "census": census, "errors": errors, "advisories": advisories,
        "by_law": {k: by_law[k] for k in LAW_ORDER if k in by_law},
        "findings": shown,
    }
    text = json.dumps(payload, sort_keys=True, indent=2)
    if args.json_out:
        Path(args.json_out).write_text(text, encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")
    if args.json or not (args.json_out or args.md_out):
        print(text)
    rc = 1 if errors else 0
    if args.strict_advisories and advisories:
        rc = 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
