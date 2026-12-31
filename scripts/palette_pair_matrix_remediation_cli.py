#!/usr/bin/env python3
"""palette_pair_matrix_remediation_cli.py — Wave 368 (mm2): contrast PAIR MATRIX
and, more importantly, the remediation PLAN that a per-pair fix silently breaks.

Pure stdlib, fully offline, read-only, byte-deterministic. Schema:
``l3-portfolio/palette-pair-matrix-remediation/v1``.

WHAT THIS ASKS (and what no other contrast tool in this repo asks)
-----------------------------------------------------------------
Every other contrast tool answers: "is THIS pair compliant?" This tool answers
three questions about a palette treated as a SYSTEM:

  1. WHAT ACTUALLY GETS PAINTED. A translucent token graded against its literal
     value is a different colour than the one the user sees once it is composited
     through its stack. The declared number can pass while the painted number
     fails, and no per-pair grader can see the stack.
  2. IS CONTRAST EVEN TRANSITIVE. It is not. Measured, this wave:
        #101010 vs #f0f0f0 = 16.70 PASS · #f0f0f0 vs #101010 = 16.70 PASS
        #101010 vs #101010 =  1.00 FAIL
     Three tokens, two perfectly compliant adjacencies, a catastrophic third
     edge. A palette can therefore be pairwise-clean everywhere it was checked
     and still have no surface that hosts the whole text set at once.
  3. DOES THE FIX BREAK SOMETHING ELSE. The standard remediation is "nudge the
     foreground until it clears". Tokens are SHARED: the same ``--muted`` is the
     foreground of six pairs on three backgrounds and appears in two themes.
     A fix computed one pair at a time can turn a passing pair into a failing
     one. This tool computes the nearest compliant foreground in OKLab (holding
     hue and chroma), then SIMULATES the edit against every pair that token
     participates in, in every theme, and reports the whipsaw.

WHY THIS IS NOT ANOTHER COPY (census 2026-12-29, measured before writing)
-------------------------------------------------------------------------
This tree carries 20+ contrast CLIs. Read, not assumed:

  scripts/theme_token_contrast_matrix_cli.py  (W323) builds the FULL fg x bg
      Cartesian matrix per theme and grades the MIN over themes (E1/E2, A1-A4).
      Pairs are independent cells. It never composes a layer stack, never looks
      at a triple, and never proposes an edit.
  scripts/design_token_contrast_pairs_cli.py  (W471) grades an EXPLICIT pair
      manifest through the real CSS cascade; per pair, per theme, worst theme.
      No system view, no remediation.
  scripts/dark_contrast_remediation_cli.py   owns the nearest-OKLab foreground
      fix — for ONE pair at a time. Nothing checks whether the fix breaks a
      neighbouring pair.
  scripts/wcag_palette_contrast_cli.py       (W312) derived pairs, graded once,
      no theme dimension. scripts/check_color_token_contrast.py (W108) resolves
      var() across .css text. scripts/chart_palette_cvd_cli.py owns
      colour-VISION separation, NOT ratio band structure.

Unowned and shipped here: composite-stack truth (P1), non-transitivity (P2),
common-band existence (P3), the largest mutually-compliant subset (P4), fix
whipsaw (P5), unreachable-repair (P6), the hub single-edit plan (P7), and
fail-closed ungradeable input (P8).

Deliberate NON-collision: this tool does NOT re-grade a pair's AA verdict as a
finding (that is W323/W471). A failing pair is INPUT to the plan; the findings
here are all SYSTEM properties. AA/AAA thresholds are WCAG 2.2 ratios; law ids
are P*, never SC numbers.

COLOUR MATH IS NOT RE-IMPLEMENTED. parse_color / to_hex / composite /
contrast_ratio / rel_luminance / srgb_to_oklab / oklab_to_srgb /
max_achievable_ratio are hard-imported from dark_contrast_remediation_cli so
this tool cannot disagree with the repo's existing ratio oracle (precedent:
W364 imports the W334 parser/specificity model).

INPUT SHAPES ACCEPTED (all local JSON under --root / --file)
  {"--ink":"#111","--paper":"#fff"}                 flat token map
  {"light":{...},"dark":{...}} / {"themes":{...}}    theme-keyed map
  {"color":{"primary":{"$value":"#6750A4",
             "on":{"$value":"{color.primary.on}"}}}  DTCG nested + {ref}
  {"colors":[{"name":"fg","hex":"#e6edf3","role":"body"}],
   "background":"bg"}                                palette array
  {"pairs":[{"fg":"muted","bg":"bg","role":"normal"}]}          explicit pairs
  {"layers":[{"name":"chip","color":"#ffffff80","over":"bg"}],  stack chains
   "stacks":[{"name":"btn","fg":"label","layers":["chip","bg"]}]}

EXIT   0 clean (advisory-only) | 1 any P1/P2/P3/P5/P6/P8 error | 2 input law |
       3 boundary law (protected tree, raw RFC1918 literal, banned explicit
       vocabulary; the value is never echoed)
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import math
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dark_contrast_remediation_cli import (  # noqa: E402  (delegated colour oracle)
    composite,
    contrast_ratio,
    max_achievable_ratio,
    oklab_to_srgb,
    parse_color,
    srgb_to_oklab,
    to_hex,
)

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/palette-pair-matrix-remediation/v1"
TOOL = "palette_pair_matrix_remediation_cli.py"

RGBA = Tuple[float, float, float, float]

# --- law table ---------------------------------------------------------------

LAWS = ("P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8")
LAW_ORDER = LAWS
SEVERITY = {
    "P1": "error", "P2": "error", "P3": "error", "P4": "advisory",
    "P5": "error", "P6": "error", "P7": "advisory", "P8": "error",
}
ERROR_LAWS = tuple(k for k in LAWS if SEVERITY[k] == "error")
LAW_CODE = {
    "P1": "chain_composited_below_declared",
    "P2": "non_transitive_band",
    "P3": "no_common_band",
    "P4": "band_clique_smaller_than_group",
    "P5": "fix_collision_whipsaw",
    "P6": "repair_unreachable",
    "P7": "hub_single_edit",
    "P8": "unresolved_token",
}
EXPLAIN = {
    "P1": "A translucent token or declared layer stack paints a DIFFERENT "
          "colour than its literal value. The declared ratio clears the "
          "threshold, the composited (painted) ratio does not. Grading the "
          "declared number certifies a colour nobody sees.",
    "P2": "Contrast is not transitive. A~B and B~C both clear AA while A~C "
          "falls below --aa-large. A palette audited only at the checked "
          "adjacencies can hide a 1.0:1 edge between two tokens that are each "
          "fine against their neighbour.",
    "P3": "No single background in the palette hosts every text token in the "
          "group at AA. The group cannot be flipped wholesale by changing one "
          "surface; per-pair or per-component overrides are required.",
    "P4": "The largest subset of the group that DOES share one compliant "
          "background is smaller than the group. Names the tokens that must "
          "move so the remainder can adopt the common band.",
    "P5": "The recommended nearest-compliant foreground, once SIMULATED across "
          "every pair that token participates in (all themes), breaks a pair "
          "that currently passes. A per-pair fixer emits this edit happily; the "
          "palette gets worse in total.",
    "P6": "No foreground at ANY lightness can reach the pair's target against "
          "the composited backdrop (the ceiling is the black/white extreme). "
          "Emitting a foreground fix would be a lie: the BACKDROP must move.",
    "P7": "Repair-plan ranking: the single token edit that clears the most "
          "failing pairs, with its blast radius (pairs served, pairs currently "
          "passing = whipsaw exposure of that one edit).",
    "P8": "A pair, layer or token names something this tool cannot judge: an "
          "undeclared token, var(), color-mix(), a named colour, a malformed "
          "hex. Fails closed — an ungraded pair is reported, never counted as "
          "passing.",
}

# --- boundary ----------------------------------------------------------------

PROTECTED_PREFIXES = (Path("/home/jonathon/ZWork"),
                      Path("/home/jonathon/Probate"),
                      Path("/mnt/backup"))
BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "masturbation", "intercourse", "genitalia", "penis",
    "vulva", "vagina", "nipple", "nipples", "anal", "fetish", "bondage",
    "succubus", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")
_OCTET = r"(?:\d{1,3})"
LAN_CLASS_RE = re.compile(
    r"(?<![\d.])(?:"
    r"10(?:\." + _OCTET + r"){3}"
    r"|192\.168(?:\." + _OCTET + r"){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\." + _OCTET + r"){2}"
    r")(?![\d.])")


def ip_tag(text: str) -> str:
    """Never echo a private address: stable non-reversible tag instead."""
    m = LAN_CLASS_RE.search(text)
    if not m:
        return ""
    h = hashlib.sha256(("lan:" + m.group(0)).encode()).hexdigest()[:8]
    return "ip-" + h


class BoundaryLaw(Exception):
    pass


class InputLaw(Exception):
    pass


def guard_path(p: Path) -> None:
    try:
        rp = p.resolve()
    except Exception:
        raise InputLaw(f"unreadable path: {p}")
    for pre in PROTECTED_PREFIXES:
        try:
            rp.relative_to(pre)
        except ValueError:
            continue
        raise BoundaryLaw(f"protected tree: {pre}")


def guard_text(rel: str, text: str) -> None:
    words = set(w.lower() for w in _WORD_RE.findall(rel))
    hit = sorted(words & BANNED_SFW_TOKENS)
    if hit:
        raise BoundaryLaw(f"banned explicit vocabulary in path: {', '.join(hit)}")
    low = text.lower()
    wtext = set(w.lower() for w in _WORD_RE.findall(low[:4000]))
    hit2 = sorted(wtext & BANNED_SFW_TOKENS)
    if hit2:
        raise BoundaryLaw(f"banned explicit vocabulary in {rel}: "
                          f"{', '.join(hit2)}")
    tag = ip_tag(text)
    if tag:
        raise BoundaryLaw(f"private address literal in {rel} (redacted {tag})")


# --- thresholds --------------------------------------------------------------

ROLE_DEFAULT = "normal"
TEXT_HEADS = ("fg", "text", "ink", "label", "body", "copy", "heading", "title",
              "link", "muted", "subtle", "error", "danger", "success",
              "warning", "warn", "accent", "primary", "secondary", "on")
BG_HEADS = ("bg", "background", "surface", "panel", "canvas", "card", "fill",
            "base", "floor", "shell", "page", "container", "track", "well",
            "scrim", "backdrop", "paper")
_UI_WORDS = ("icon", "border", "focus", "outline", "stroke", "tick", "graph",
             "control", "divider", "ring")


class Cfg:
    def __init__(self, aa: float, aa_large: float, aaa: float):
        self.aa = aa
        self.aa_large = aa_large
        self.aaa = aaa

    def target(self, role: str) -> Tuple[float, str]:
        r = (role or ROLE_DEFAULT).strip().lower()
        if r in ("normal", "body", "text", "link", "label", "copy", ""):
            return self.aa, "normal"
        if r in ("large", "heading", "title", "display"):
            return self.aa_large, "large"
        if r in ("ui", "icon", "graphical", "component", "border", "focus"):
            return self.aa_large, "ui"
        if r == "aaa":
            return self.aaa, "aaa"
        if r == "aaa-large":
            return self.aa_large, "aaa-large"
        return self.aa, "unknown"


# --- colour input ------------------------------------------------------------

HEX_RE = re.compile(r"^#([0-9a-fA-F]{3,8})$")


def parse_any(raw: Any) -> Optional[RGBA]:
    """Colour as (r,g,b,a) in [0,1], or None. Bare CSS named colours are NOT
    guessed here: an unknown word must surface as P8, not silently become black.
    """
    if isinstance(raw, (list, tuple)) and len(raw) >= 3:
        try:
            vals = [float(v) for v in raw[:3]]
        except (TypeError, ValueError):
            return None
        if any(v > 1.5 for v in vals):
            vals = [v / 255.0 for v in vals]
        vals = [min(1.0, max(0.0, v)) for v in vals]
        a = 1.0
        if len(raw) > 3:
            try:
                a = float(raw[3])
            except (TypeError, ValueError):
                return None
            if a > 1.5:
                a /= 255.0
        return (vals[0], vals[1], vals[2], min(1.0, max(0.0, a)))
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s:
        return None
    m = HEX_RE.match(s)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) not in (6, 8):
            return None
        try:
            v = [int(h[i:i + 2], 16) / 255.0 for i in range(0, len(h), 2)]
        except ValueError:
            return None
        return (v[0], v[1], v[2], v[3] if len(v) == 4 else 1.0)
    return parse_color(s)


def rgb(rgba: RGBA) -> Tuple[float, float, float]:
    return (rgba[0], rgba[1], rgba[2])


def declared_ratio(a: RGBA, b: RGBA) -> float:
    """The naive number: alpha ignored — exactly what a per-pair grader prints."""
    return contrast_ratio(rgb(a), rgb(b))


def resolve_stack(layers: Sequence[RGBA], base: RGBA) -> RGBA:
    """Paint layers[0] (topmost) .. layers[-1] over opaque `base`."""
    under = rgb(base)
    for lay in reversed(list(layers)):
        under = composite(lay, under)
    return (under[0], under[1], under[2], 1.0)


def log_gap(a: float, b: float) -> float:
    """Symmetric log distance between two ratios; 0 = identical."""
    if a <= 0.0 or b <= 0.0:
        return 99.0
    return abs(math.log10(a) - math.log10(b))


# --- document model ----------------------------------------------------------

class Tok:
    __slots__ = ("name", "rgba", "raw", "role", "over", "layers", "line", "path")

    def __init__(self, name: str, rgba: RGBA, raw: str = "", role: str = "",
                 over: str = "", layers: Sequence[str] = (), line: int = 0,
                 path: str = ""):
        self.name = name
        self.rgba = rgba
        self.raw = raw
        self.role = role
        self.over = over
        self.layers = list(layers)
        self.line = line
        self.path = path

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"Tok({self.name},{to_hex(self.rgba)})"


class Doc:
    """One normalised palette document: themes of tokens, pairs, stacks."""

    def __init__(self, path: str, title: str = ""):
        self.path = path
        self.title = title
        self.themes: Dict[str, Dict[str, Tok]] = {}
        self.pairs: List[Dict[str, Any]] = []
        self.stacks: List[Dict[str, Any]] = []
        self.unparsed: List[Dict[str, Any]] = []
        self.shape = "flat"
        self.canvas = ""

    def add(self, theme: str, tok: Tok) -> None:
        self.themes.setdefault(theme, {})[tok.name] = tok

    def n_tokens(self) -> int:
        return sum(len(d) for d in self.themes.values())


COLOR_KEYS = ("hex", "color", "$value", "value", "colour", "fill")
NAME_KEYS = ("name", "id", "label", "token", "key")
THEME_WORDS = ("light", "dark", "system", "default", "high-contrast",
               "highcontrast", "brand", "print", "paper")
PAIR_HOSTS = ("pairs", "pairings", "combinations", "pair_matrix")
ARRAY_HOSTS = ("colors", "colour", "swatches", "palette")
SERIES_HOSTS = ("series", "seriesColors", "lines", "bars", "ticks")
REF_RE = re.compile(r"^\{\s*([^{}]+?)\s*\}$")


def norm_key(k: Any) -> str:
    s = str(k).strip()
    while s.startswith("--"):
        s = s[2:]
    return s


def _name_of(obj: Dict[str, Any], fallback: str) -> str:
    for k in NAME_KEYS:
        v = obj.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return fallback


def _color_of(obj: Dict[str, Any]) -> Optional[Any]:
    for k in COLOR_KEYS:
        if k in obj and obj[k] is not None:
            return obj[k]
    return None


def is_theme_key(k: Any, v: Any) -> bool:
    return (isinstance(v, dict) and bool(v)
            and str(k).strip().lower().replace("_", "-") in THEME_WORDS)


def classify(name: str) -> str:
    """fg / bg / ui / other from the token name (this repo's own convention)."""
    n = norm_key(name).lower()
    head = re.split(r"[-_.]", n)[0]
    if head in BG_HEADS or n in BG_HEADS:
        return "bg"
    if head in TEXT_HEADS or n in TEXT_HEADS:
        return "fg"
    if any(w in n for w in _UI_WORDS):
        return "ui"
    return "other"


def disp(path: Path) -> str:
    """Report label for an input: cwd-relative when it is, else the last two
    path components. Never an absolute path — a report must not print the
    operator's home tree.
    """
    p = Path(str(path))
    try:
        rp = p.resolve()
    except OSError:
        rp = p
    try:
        return str(rp.relative_to(Path.cwd().resolve()))
    except (ValueError, OSError):
        pass
    parts = rp.parts
    return "/".join(parts[-2:]) if len(parts) >= 2 else rp.name


def find_line(text: str, needle: str) -> int:
    """1-based line of `needle` in `text`, 0 when absent (JSON has no spans)."""
    if not needle:
        return 0
    for i, line in enumerate(text.splitlines(), 1):
        if needle in line:
            return i
    return 0


def _walk_dtcg(node: Any, prefix: str, out: List[Tuple[str, Any]]) -> None:
    """Flatten DTCG: a leaf is a dict with $value (or a bare colour string)."""
    if isinstance(node, dict):
        if "$value" in node:
            out.append((prefix, node.get("$value")))
            return
        for k, v in node.items():
            if str(k).startswith("$"):
                continue
            _walk_dtcg(v, f"{prefix}.{k}" if prefix else str(k), out)
    elif isinstance(node, str) and prefix:
        out.append((prefix, node))


def load_doc(path: Path, text: str) -> Doc:
    try:
        data = json.loads(text)
    except Exception as exc:
        raise InputLaw(f"not valid JSON: {path.name} ({type(exc).__name__})")
    if not isinstance(data, (dict, list)):
        raise InputLaw(f"top level is not an object or array: {path.name}")
    title = str(data.get("title") or "") if isinstance(data, dict) else ""
    doc = Doc(disp(path), title)

    def tok_line(raw: Any, name: str) -> int:
        return find_line(text, str(raw)) or find_line(text, '"' + name + '"')

    def add_tok(theme: str, name: str, raw: Any, role: str = "",
                over: str = "", layers: Sequence[str] = ()) -> None:
        nm = norm_key(name)
        if isinstance(raw, str) and REF_RE.match(raw.strip()):
            doc.unparsed.append({"token": nm, "theme": theme,
                                "code": "unresolved_reference",
                                "line": tok_line(raw, name)})
            return
        col = parse_any(raw)
        if col is None:
            doc.unparsed.append({"token": nm, "theme": theme,
                                "code": "unparseable_color",
                                "line": tok_line(raw, name)})
            return
        doc.add(theme, Tok(nm, col, str(raw), role, over, layers,
                           tok_line(raw, name)))

    def absorb_array(theme: str, arr: List[Any], label: str) -> None:
        for i, item in enumerate(arr):
            if isinstance(item, dict):
                raw = _color_of(item)
                if raw is None:
                    continue
                nm = _name_of(item, f"{label}{i}")
                add_tok(theme, nm, raw, str(item.get("role") or ""),
                        str(item.get("over") or ""))
            elif isinstance(item, (str, list)):
                add_tok(theme, f"{label}{i}", item)

    def walk(node: Any, theme: str, depth: int = 0) -> None:
        if depth > 8 or len(doc.themes) > 16:
            return
        if isinstance(node, list):
            absorb_array(theme, node, "color")
            return
        if not isinstance(node, dict):
            return
        for k, v in node.items():
            ks = str(k)
            if ks.startswith("$") or ks == "title":
                continue
            if ks == "themes" and isinstance(v, dict):
                for tn, tobj in v.items():
                    walk(tobj, norm_key(tn), depth + 1)
                continue
            if is_theme_key(ks, v):
                walk(v, norm_key(ks), depth + 1)
                continue
            if ks in ARRAY_HOSTS and isinstance(v, list):
                doc.shape = "palette_array"
                absorb_array(theme, v, "color")
                continue
            if ks in SERIES_HOSTS and isinstance(v, list):
                absorb_array(theme, v, "series")
                continue
            if ks in ("background", "canvas", "on") and isinstance(v, str) \
                    and parse_any(v) is None:
                doc.canvas = norm_key(v)
                continue
            if ks in PAIR_HOSTS and isinstance(v, list):
                doc.shape = "pair_manifest"
                for item in v:
                    if not isinstance(item, dict):
                        continue
                    doc.pairs.append({
                        "fg": norm_key(str(item.get("fg")
                                           or item.get("foreground")
                                           or item.get("text") or "")),
                        "bg": norm_key(str(item.get("bg")
                                           or item.get("background")
                                           or item.get("surface")
                                           or item.get("on") or "")),
                        "role": str(item.get("role") or ""),
                        "under": norm_key(str(item.get("under") or "")),
                        "theme": norm_key(str(item.get("theme") or theme)),
                        "line": find_line(text, str(item.get("fg") or "")),
                    })
                continue
            if ks == "layers" and isinstance(v, list):
                for i, item in enumerate(v):
                    if isinstance(item, dict):
                        doc.stacks.append({
                            "name": _name_of(item, f"layer{i}"),
                            "theme": theme,
                            "color": _color_of(item),
                            "over": norm_key(str(item.get("over") or "")),
                            "line": find_line(text, _name_of(item, f"layer{i}")),
                        })
                continue
            if ks == "stacks" and isinstance(v, list):
                for item in v:
                    if isinstance(item, dict):
                        lay = item.get("layers")
                        doc.stacks.append({
                            "name": _name_of(item, "stack"), "theme": theme,
                            "fg": norm_key(str(item.get("fg") or "")),
                            "layers": [norm_key(str(x)) for x in lay]
                                      if isinstance(lay, list) else [],
                            "line": find_line(text, _name_of(item, "stack")),
                        })
                continue
            if isinstance(v, dict):
                raw = _color_of(v)
                if raw is not None and len(v) <= 7:
                    add_tok(theme, ks, raw, str(v.get("role") or ""),
                            str(v.get("over") or ""))
                    continue
                walk(v, theme, depth + 1)
                continue
            if isinstance(v, (str, list)):
                add_tok(theme, ks, v)

    if isinstance(data, dict) and isinstance(data.get("color"), dict):
        leaves: List[Tuple[str, Any]] = []
        _walk_dtcg(data["color"], "", leaves)
        doc.shape = "dtcg"
        vals: Dict[str, Any] = {}
        for p, raw in leaves:
            vals[norm_key(p)] = raw
            vals[norm_key(p.split(".")[-1])] = raw
        for p, raw in leaves:
            resolved = raw
            for _ in range(8):
                if not (isinstance(resolved, str) and REF_RE.match(resolved.strip())):
                    break
                ref = norm_key(REF_RE.match(resolved.strip()).group(1))
                resolved = vals.get(ref, vals.get(norm_key(ref.split(".")[-1]),
                                                  "#00000000"))
                if resolved == "#00000000":
                    resolved = "UNRESOLVED"
                    break
            short = norm_key(p.split(".")[-1])
            nm = f"{short}" if short else norm_key(p)
            if resolved == "UNRESOLVED":
                doc.unparsed.append({"token": p, "theme": "_default",
                                    "code": "unresolved_reference",
                                    "line": find_line(text, str(raw))})
                continue
            add_tok("_default", nm, resolved)
            doc.themes["_default"][nm].path = p
    else:
        walk(data, "_default")

    # declared layer stacks become pairs against their own base
    for st in doc.stacks:
        theme = st.get("theme", "_default")
        d = doc.themes.setdefault(theme, {})
        chain = [x for x in st.get("layers", []) if x in d]
        if "color" in st:
            t = None
            nm = norm_key(st["name"])
            col = parse_any(st["color"])
            if col is None:
                doc.unparsed.append({"token": nm, "theme": theme,
                                    "code": "unparseable_color",
                                    "line": st.get("line", 0)})
            else:
                t = Tok(nm, col, str(st["color"]), "", st.get("over", ""),
                        (), st.get("line", 0))
                d[nm] = t
            if t is not None and t.over and t.over in d:
                doc.pairs.append({"fg": nm, "bg": t.over, "role": "",
                                 "under": "", "theme": theme,
                                 "line": t.line})
        elif chain and st.get("fg") in d:
            base = chain[-1]
            for lay in chain[:-1]:
                src = d[lay]
                d[lay] = Tok(lay, src.rgba, src.raw, src.role, base, (),
                             src.line, src.path)
            doc.pairs.append({"fg": st["fg"], "bg": base, "role": "",
                             "under": chain[0] if len(chain) > 1 else "",
                             "theme": theme, "line": st.get("line", 0)})

    if not doc.themes:
        doc.themes["_default"] = {}
    return doc


# --- pair derivation ---------------------------------------------------------

def pair_key(fg: str, bg: str, theme: str) -> str:
    return f"{theme}:{fg}/{bg}"


def derive_pairs(doc: Doc, cfg: Cfg, forced_role: str, no_cartesian: bool,
                 max_pairs: int) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """Pairs come from (1) an explicit manifest, (2) a declared `over`,
    (3) fg-name x bg-name, else (4) the full Cartesian grid.
    """
    out: List[Dict[str, Any]] = []
    seen = set()
    census = {"explicit": 0, "declared_over": 0, "role_derived": 0,
              "cartesian": 0}

    def push(theme, fg, bg, role, source, line, under="", stack=()):
        key = (theme, fg, bg, role)
        if not fg or not bg or key in seen:
            return
        seen.add(key)
        census[source] += 1
        out.append({"theme": theme, "fg": fg, "bg": bg, "role": role,
                    "source": source, "line": line, "under": under,
                    "stack": list(stack)})

    for pr in doc.pairs:
        th = pr["theme"] if pr["theme"] in doc.themes else "_default"
        push(th, pr["fg"], pr["bg"], forced_role or pr["role"] or ROLE_DEFAULT,
             "explicit", pr.get("line", 0), pr.get("under", ""))

    for th, d in doc.themes.items():
        for t in sorted(d.values(), key=lambda x: x.name):
            if t.over and t.over in d:
                push(th, t.name, t.over,
                     forced_role or t.role or ROLE_DEFAULT, "declared_over",
                     t.line, stack=[t.name, t.over])

    for th, d in doc.themes.items():
        names = sorted(d)
        fgs = [n for n in names if classify(n) == "fg"]
        bgs = [n for n in names if classify(n) == "bg"]
        if doc.canvas and doc.canvas in d and doc.canvas not in bgs:
            bgs = sorted(set(bgs) | {doc.canvas})
        for f in fgs:
            for b in bgs:
                if f == b:
                    continue
                if max_pairs and len(out) >= max_pairs:
                    return out, census
                push(th, f, b, forced_role or ROLE_DEFAULT, "role_derived",
                     d[f].line, stack=[f, b])

    if not no_cartesian:
        for th, d in doc.themes.items():
            if any(p["theme"] == th and p["source"] in
                   ("explicit", "role_derived") for p in out):
                continue
            names = sorted(d)
            for f in names:
                for b in names:
                    if f == b:
                        continue
                    if max_pairs and len(out) >= max_pairs:
                        return out, census
                    push(th, f, b, forced_role or ROLE_DEFAULT, "cartesian",
                         d[f].line, stack=[f, b])
    if max_pairs:
        out = out[:max_pairs]
    return out, census


# --- painting ----------------------------------------------------------------

def paint(doc: Doc, theme: str, name: str, under: str = ""
          ) -> Tuple[Optional[RGBA], List[str]]:
    """Effective painted colour of `name` in `theme`, plus the stack it walked."""
    d = doc.themes.get(theme, {})
    cur = d.get(name)
    if cur is None:
        return None, []
    layers = [cur.rgba]
    trail = [name]
    base_name = under or cur.over or ""
    seen = {name}
    guard = 0
    while base_name and base_name in d and guard < 12:
        if base_name in seen:
            break
        seen.add(base_name)
        base = d[base_name]
        if base.rgba[3] >= 0.999:
            layers.append(base.rgba)
            trail.append(base_name)
            break
        layers.append(base.rgba)
        trail.append(base_name)
        base_name = base.over
        guard += 1
    if base_name and base_name in d:
        return resolve_stack(layers[:-1] if layers[-1][3] >= 0.999 else layers,
                             d[base_name].rgba), trail
    top = layers[0]
    return (top[0], top[1], top[2], 1.0), trail


def nearest_fix(f_rgba: RGBA, base: RGBA, target: float,
                steps: int = 600) -> Tuple[Optional[str], float, str]:
    """Nearest compliant foreground in OKLab holding hue+chroma.

    -> (hex, achieved, method). method 'lightness' on success; otherwise the
    blocking reason so P6 can distinguish an unreachable backdrop from a
    gamut problem.
    """
    lab = srgb_to_oklab(f_rgba)
    a0, b0 = lab[1], lab[2]
    best: Optional[Tuple[float, str, float]] = None
    for i in range(steps + 1):
        L = i / float(steps)
        cand = oklab_to_srgb((L, a0, b0))
        if contrast_ratio(cand, rgb(base)) >= target:
            cost = abs(L - lab[0])
            if best is None or cost < best[0]:
                best = (cost, to_hex((cand[0], cand[1], cand[2], 1.0)),
                        contrast_ratio(cand, rgb(base)))
    if best is not None:
        return best[1], best[2], "lightness"
    for cs in (0.8, 0.6, 0.4, 0.2, 0.0):
        for i in range(steps + 1):
            L = i / float(steps)
            cand = oklab_to_srgb((L, a0 * cs, b0 * cs))
            if contrast_ratio(cand, rgb(base)) >= target:
                return (to_hex((cand[0], cand[1], cand[2], 1.0)),
                        contrast_ratio(cand, rgb(base)), "chroma_reduced")
    ceil = max_achievable_ratio(rgb(base))
    return None, ceil, ("backdrop_ceiling" if ceil < target
                        else "no_reachable_fg")


# --- band / clique -----------------------------------------------------------

def common_band(doc: Doc, cfg: Cfg, theme: str, members: Sequence[str],
                cands: Sequence[str], role: str
                ) -> Tuple[Optional[str], float, Dict[str, float]]:
    """Best background in `cands` hosting EVERY member; returns (band, worst, detail)."""
    tgt, _ = cfg.target(role)
    best: Optional[str] = None
    best_worst = -1.0
    detail: Dict[str, float] = {}
    for c in cands:
        eff_c, _ = paint(doc, theme, c)
        if eff_c is None:
            continue
        ratios: Dict[str, float] = {}
        for m in members:
            eff_m, _ = paint(doc, theme, m, under=c)
            if eff_m is None:
                ratios = {}
                break
            ratios[m] = round(contrast_ratio(rgb(eff_m), rgb(eff_c)), 3)
        if not ratios:
            continue
        worst = min(ratios.values())
        if worst > best_worst or (best is not None and worst == best_worst
                                  and c < best):
            best_worst, best, detail = worst, c, ratios
        if worst >= tgt:
            return c, worst, ratios
    return best, best_worst, detail


def max_clique(mutual: Dict[str, set], nodes: Sequence[str]) -> List[str]:
    """Exact maximum clique on 'two members can share one AA surface'."""
    nodes = sorted(nodes)
    if len(nodes) > 24:
        order = sorted(nodes, key=lambda n: (-len(mutual.get(n, set())), n))
        acc: List[str] = []
        for n in order:
            if all(m in mutual.get(n, set()) for m in acc):
                acc.append(n)
        return sorted(acc)
    best: List[str] = []

    def expand(perm: List[str], clique: List[str]) -> None:
        if not perm:
            if len(clique) > len(best):
                best[:] = clique
            return
        if len(clique) + len(perm) <= len(best):
            return
        for i, v in enumerate(perm):
            expand([u for u in perm[i + 1:] if u in mutual[v]], clique + [v])

    expand(nodes, [])
    return sorted(best)


# --- audit -------------------------------------------------------------------

def audit(doc: Doc, cfg: Cfg, opts):
    """-> (findings, census, matrix rows)."""
    findings: List[Dict[str, Any]] = []
    rows: List[Dict[str, Any]] = []
    pairs, src_census = derive_pairs(doc, cfg, opts.role, opts.no_cartesian,
                                    opts.max_pairs)
    cen: Dict[str, Any] = {
        "file": doc.path, "shape": doc.shape, "title": doc.title,
        "themes": len(doc.themes), "tokens": doc.n_tokens(),
        "ungradeable_tokens": len(doc.unparsed),
        "pairs_graded": len(pairs), "pair_source": dict(src_census),
        "pairs_pass": 0, "pairs_fail": 0, "triples_checked": 0,
        "stacks_declared": len(doc.stacks), "drift_flagged": 0,
        "fixes_emitted": 0, "fixes_blocked": 0, "whipsaw_pairs": 0,
        "groups_checked": 0, "cliques_computed": 0, "cartesian_capped": 0,
    }

    def add(law, theme, line, detail, extra=None):
        f = {"law": law, "code": LAW_CODE[law], "severity": SEVERITY[law],
             "file": doc.path, "theme": theme, "line": line, "detail": detail}
        if extra:
            for k, v in extra.items():
                if isinstance(v, float):
                    v = round(v, 3)
                f[k] = v
        findings.append(f)

    # P8 — fail closed on anything ungradeable.
    for u in doc.unparsed:
        add("P8", u.get("theme", "_default"), u.get("line", 0),
            f"token '{u['token']}' carries a value this tool cannot judge "
            f"({u['code']}: var()/color-mix()/named colour/malformed hex) — "
            f"every pair using it stays UNGRADED, never counted as passing",
            {"token": u["token"], "why": u["code"]})

    for theme in sorted(doc.themes):
        d = doc.themes[theme]
        if not d:
            continue

        # --- P1: declared vs painted ---------------------------------------
        for pr in pairs:
            if pr["theme"] != theme:
                continue
            fg, bg = d.get(pr["fg"]), d.get(pr["bg"])
            if fg is None or bg is None:
                miss = pr["fg"] if fg is None else pr["bg"]
                add("P8", theme, pr.get("line", 0),
                    f"pair {pr['fg']} on {pr['bg']} names token '{miss}', which "
                    f"no block in theme '{theme}' declares — the pair cannot be "
                    f"graded (fail closed)",
                    {"token": miss,
                     "pair": pair_key(pr["fg"], pr["bg"], theme)})
                continue
            tgt, role_kind = cfg.target(pr["role"])
            dec = declared_ratio(fg.rgba, bg.rgba)
            eff_fg, trail_f = paint(doc, theme, pr["fg"], pr.get("under", ""))
            eff_bg, trail_b = paint(doc, theme, pr["bg"])
            if eff_fg is None or eff_bg is None:
                continue
            eff = contrast_ratio(rgb(eff_fg), rgb(eff_bg))
            translucent = fg.rgba[3] < 0.999 or bg.rgba[3] < 0.999
            gap = log_gap(dec, eff)
            stack = " > ".join(dict.fromkeys(trail_f + trail_b))
            row = {"pair": pair_key(pr["fg"], pr["bg"], theme),
                   "theme": theme, "fg": pr["fg"], "bg": pr["bg"],
                   "role": role_kind, "target": round(tgt, 3),
                   "declared": round(dec, 3), "painted": round(eff, 3),
                   "log_gap": round(gap, 3),
                   "verdict": "pass" if eff >= tgt else "fail",
                   "translucent": bool(translucent), "stack": stack,
                   "source": pr["source"], "line": pr.get("line", 0)}
            rows.append(row)
            if row["verdict"] == "pass":
                cen["pairs_pass"] += 1
            else:
                cen["pairs_fail"] += 1
            if translucent and gap >= opts.drift:
                cen["drift_flagged"] += 1
                if dec >= tgt > eff:
                    add("P1", theme, row["line"],
                        f"{pr['fg']} on {pr['bg']}: declared {row['declared']}:1 "
                        f"clears the {tgt}:1 target, but composited through "
                        f"'{stack}' it paints {row['painted']}:1 (log gap "
                        f"{row['log_gap']}, alpha "
                        f"{round(min(fg.rgba[3], bg.rgba[3]), 3)}). Grading the "
                        f"literal certifies a colour no eye ever sees",
                        {"pair": row["pair"], "declared": dec, "painted": eff,
                         "target": tgt, "log_gap": gap, "stack": stack,
                         "remedy": "set the pair target from the painted value "
                                   "or raise the token's alpha"})

        # --- P2: non-transitivity (one finding per ordered middle token) -----
        names = sorted(d)
        if 3 <= len(names) <= opts.max_tokens:
            cache: Dict[Tuple[str, str], float] = {}

            def rr(x: str, y: str) -> float:
                k = (x, y) if x <= y else (y, x)
                if k not in cache:
                    ex, ey = paint(doc, theme, k[0]), paint(doc, theme, k[1])
                    cache[k] = (99.0 if (ex[0] is None or ey[0] is None)
                                else contrast_ratio(rgb(ex[0]), rgb(ey[0])))
                return cache[k]

            for b in names:
                hit = None
                for a in names:
                    if a == b or (hit and a >= hit[0]):
                        continue
                    for c in names:
                        if c in (a, b) or (a > c):
                            continue
                        cen["triples_checked"] += 1
                        rab, rbc, rac = rr(a, b), rr(b, c), rr(a, c)
                        if rab >= cfg.aa and rbc >= cfg.aa and \
                                rac < cfg.aa_large and rac <= 1.0 + 1e-9:
                            hit = (a, c, rab, rbc, rac)
                            break
                    if hit:
                        break
                if not hit:
                    continue
                a, c, rab, rbc, rac = hit
                add("P2", theme, d[b].line,
                    f"{a} vs {b} = {round(rab, 2)}:1 PASS and {b} vs {c} = "
                    f"{round(rbc, 2)}:1 PASS, yet {a} vs {c} = "
                    f"{round(rac, 2)}:1 — contrast is not transitive. Two "
                    f"compliant adjacencies hide a "
                    f"{round(min(rab, rbc) - rac, 2)}-point cliff",
                    {"trio": [a, b, c], "ab": rab, "bc": rbc, "ac": rac,
                     "gap": min(rab, rbc) - rac})

        # --- P3 / P4: does ANY surface host the whole text set? --------------
        fgs = [n for n in names if classify(n) == "fg"]
        bgs = [n for n in names if classify(n) == "bg"] or names
        accs = [n for n in names if classify(n) in ("other", "ui")]
        groups = []
        if len(fgs) >= 3:
            groups.append(("text", fgs))
        if len(accs) >= 3:
            groups.append(("accent", accs))
        tgt, _ = cfg.target(ROLE_DEFAULT)
        for label, members in groups:
            cen["groups_checked"] += 1
            band, worst, detail = common_band(doc, cfg, theme, members, bgs,
                                              ROLE_DEFAULT)
            if band is None:
                continue
            if worst < tgt:
                blockers = sorted(k for k, v in detail.items() if v < tgt)
                add("P3", theme, d[members[0]].line,
                    f"{label} group of {len(members)} has NO single surface in "
                    f"theme '{theme}' clearing {tgt}:1 for all of them. Best "
                    f"band is '{band}' (worst member {round(worst, 2)}:1). "
                    f"Unhostable there: {', '.join(blockers[:8])}"
                    + (f" (+{len(blockers) - 8} more)" if len(blockers) > 8 else "")
                    + " — the group cannot be flipped wholesale; needs per-pair "
                    "overrides",
                    {"group": label, "members": len(members), "band": band,
                     "worst": worst, "target": tgt, "blockers": blockers})
            cen["cliques_computed"] += 1
            mutual: Dict[str, set] = {m: set() for m in members}
            for m1, m2 in [(x, y) for x in members for y in members if x < y]:
                for c in bgs:
                    e1, _ = paint(doc, theme, m1, under=c)
                    e2, _ = paint(doc, theme, m2, under=c)
                    e3, _ = paint(doc, theme, c)
                    if None in (e1, e2, e3):
                        continue
                    if (contrast_ratio(rgb(e1), rgb(e3)) >= tgt and
                            contrast_ratio(rgb(e2), rgb(e3)) >= tgt):
                        mutual[m1].add(m2)
                        mutual[m2].add(m1)
                        break
            clique = max_clique(mutual, members)
            if len(clique) < len(members):
                excluded = sorted(set(members) - set(clique))
                add("P4", theme, d[members[0]].line,
                    f"{label} group: only {len(clique)} of {len(members)} "
                    f"tokens can share one AA surface. Largest mutual set: "
                    f"{', '.join(clique)}. Move or drop: "
                    f"{', '.join(excluded[:8])}"
                    + (f" (+{len(excluded) - 8} more)" if len(excluded) > 8 else ""),
                    {"group": label, "clique": clique, "excluded": excluded,
                     "coverage": f"{len(clique)}/{len(members)}"})
    return findings, cen, rows


def plan_remediation(doc: Doc, cfg: Cfg, opts, rows: List[Dict[str, Any]],
                     findings: List[Dict[str, Any]], cen: Dict[str, Any]
                     ) -> List[Dict[str, Any]]:
    """Compute a foreground fix for each failing pair, then SIMULATE it.

    The simulation is the point: tokens are shared, so an edit that rescues one
    pair can sink another. Nothing in the existing contrast tooling models this
    interaction.
    """
    def add(law, theme, line, detail, extra=None):
        f = {"law": law, "code": LAW_CODE[law], "severity": SEVERITY[law],
             "file": doc.path, "theme": theme, "line": line, "detail": detail}
        if extra:
            for k, v in extra.items():
                f[k] = round(v, 3) if isinstance(v, float) else v
        findings.append(f)

    failing = [r for r in rows if r["verdict"] == "fail"]
    if opts.max_edits:
        failing = failing[:opts.max_edits]
    plan: List[Dict[str, Any]] = []
    clears: Dict[Tuple[str, str], int] = {}

    for r in failing:
        d = doc.themes.get(r["theme"], {})
        fg, bg = d.get(r["fg"]), d.get(r["bg"])
        if fg is None or bg is None:
            continue
        eff_bg, _ = paint(doc, r["theme"], r["bg"])
        if eff_bg is None:
            continue
        tgt = r["target"]
        fix, val, method = nearest_fix(fg.rgba, eff_bg, tgt)
        entry = {"pair": r["pair"], "theme": r["theme"], "token": r["fg"],
                 "from": to_hex(fg.rgba), "target": round(tgt, 3),
                 "painted": r["painted"], "method": method}
        if fix is None:
            entry["blocked"] = method
            entry["ceiling"] = val
            cen["fixes_blocked"] += 1
            add("P6", r["theme"], r["line"],
                f"{r['fg']} on {r['bg']}: NO opaque foreground at any lightness "
                f"reaches {tgt}:1 against the composited backdrop "
                f"{to_hex(rgb(eff_bg))} — the ceiling is {round(val, 2)}:1, "
                f"which is pure black or pure white. Emitting a foreground fix "
                f"would be a lie; the BACKDROP has to move",
                {"pair": r["pair"], "ceiling": val, "target": tgt,
                 "backdrop": to_hex(rgb(eff_bg)),
                 "remedy": "darken/lighten the surface, or reserve this text "
                           "for large type"})
            plan.append(entry)
            continue
        entry["to"] = fix
        entry["achieved"] = val
        cen["fixes_emitted"] += 1

        newcol = parse_any(fix) or fg.rgba
        saved: Dict[str, Tok] = {}
        for th, dmap in doc.themes.items():
            if r["fg"] in dmap:
                saved[th] = dmap[r["fg"]]
                src = dmap[r["fg"]]
                dmap[r["fg"]] = Tok(src.name, newcol, fix, src.role, src.over,
                                    src.layers, src.line, src.path)
        breaks: List[Dict[str, Any]] = []
        for r2 in rows:
            if r2["pair"] == r["pair"] or r["fg"] not in (r2["fg"], r2["bg"]):
                continue
            d2 = doc.themes.get(r2["theme"], {})
            f2, b2 = d2.get(r2["fg"]), d2.get(r2["bg"])
            if f2 is None or b2 is None:
                continue
            e1, _ = paint(doc, r2["theme"], r2["fg"])
            e2, _ = paint(doc, r2["theme"], r2["bg"])
            if e1 is None or e2 is None:
                continue
            after = contrast_ratio(rgb(e1), rgb(e2))
            if r2["verdict"] == "pass" and after < r2["target"]:
                breaks.append({"pair": r2["pair"], "before": r2["painted"],
                               "after": round(after, 3),
                               "target": r2["target"]})
        for th, t in saved.items():
            doc.themes[th][t.name] = t
        if breaks:
            cen["whipsaw_pairs"] += len(breaks)
            entry["whipsaw"] = len(breaks)
            worst = sorted(breaks, key=lambda b: (b["after"], b["pair"]))[0]
            add("P5", r["theme"], r["line"],
                f"the nearest compliant {r['fg']} for {r['pair']} is {fix}; "
                f"SIMULATED across every pair that token serves, the edit "
                f"breaks {len(breaks)} passing pair(s) — worst {worst['pair']} "
                f"{worst['before']}:1 -> {worst['after']}:1 (target "
                f"{worst['target']}:1). Land it as a theme/component override, "
                f"not a token rewrite",
                {"token": r["fg"], "proposed": fix, "broken": len(breaks),
                 "worst_after": worst["after"], "breaks": breaks})
        clears[(r["theme"], r["fg"])] = clears.get((r["theme"], r["fg"]), 0) + 1
        plan.append(entry)

    for (theme, tok), cnt in sorted(clears.items(),
                                    key=lambda kv: (-kv[1], kv[0][0], kv[0][1])):
        if cnt < max(2, opts.hub_min):
            continue
        served = [r for r in rows if r["theme"] == theme
                  and tok in (r["fg"], r["bg"])]
        passing = [r for r in served if r["verdict"] == "pass"]
        line = doc.themes.get(theme, {}).get(tok)
        add("P7", theme, line.line if line else 0,
            f"one edit to {tok} clears {cnt} failing pair(s) in '{theme}' — the "
            f"highest-yield single change available. Blast radius: it serves "
            f"{len(served)} pair(s), {len(passing)} of which currently pass, so "
            f"that one write carries {len(passing)} pair(s) of regression risk",
            {"token": tok, "clears": cnt, "pairs_served": len(served),
             "pairs_passing": len(passing)})
    cen["plan_size"] = len(plan)
    cen["blocked"] = cen["fixes_blocked"]
    return plan


# --- collection --------------------------------------------------------------

SOURCE_GLOBS = ("*.json",)
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist",
             "build", ".next", "state", "vendor", ".cache"}
MAX_BYTES = 400_000


def discover(root: Path, include: Sequence[str], exclude: Sequence[str]
             ) -> List[Path]:
    out: List[Path] = []
    for p in sorted(root.rglob("*.json")):
        if any(part in SKIP_DIRS for part in p.relative_to(root).parts[:-1]):
            continue
        rel = str(p.relative_to(root))
        if include and not any(fnmatch.fnmatch(rel, g) for g in include):
            continue
        if exclude and any(fnmatch.fnmatch(rel, g) for g in exclude):
            continue
        try:
            if not p.is_file() or p.stat().st_size > MAX_BYTES:
                continue
        except OSError:
            continue
        out.append(p)
    return out


def collect(inputs: Sequence[Path], root: Optional[Path], include, exclude
            ) -> Tuple[List[Tuple[Path, str]], List[Dict[str, Any]]]:
    files: List[Tuple[Path, str]] = []
    notes: List[Dict[str, Any]] = []
    seen = set()

    def take(p: Path, text: str) -> None:
        rp = str(p.resolve() if p.exists() else p)
        if rp in seen:
            return
        seen.add(rp)
        files.append((p, text))

    for p in list(inputs):
        guard_path(p)
        if not p.exists():
            notes.append({"code": "missing_file", "file": disp(p),
                          "detail": "path given on the command line does not exist"})
            continue
        if p.is_dir():
            for q in discover(p, include, exclude):
                guard_path(q)
                try:
                    take(q, q.read_text(encoding="utf-8", errors="replace"))
                except OSError as exc:
                    notes.append({"code": "unreadable", "file": disp(q),
                                  "detail": type(exc).__name__})
            continue
        try:
            take(p, p.read_text(encoding="utf-8", errors="replace"))
        except OSError as exc:
            notes.append({"code": "unreadable", "file": disp(p),
                          "detail": type(exc).__name__})
    if root is not None:
        guard_path(root)
        if not root.is_dir():
            notes.append({"code": "missing_root", "file": disp(root),
                          "detail": "--root is not a directory"})
        else:
            for q in discover(root, include, exclude):
                guard_path(q)
                try:
                    take(q, q.read_text(encoding="utf-8", errors="replace"))
                except OSError as exc:
                    notes.append({"code": "unreadable", "file": disp(q),
                                  "detail": type(exc).__name__})
    return files, notes


# --- reporting ---------------------------------------------------------------


def build_file(doc: Doc, cfg: Cfg, opts, findings, cen, rows, plan) -> Dict[str, Any]:
    """Per-file result: the pair matrix plus the system findings on it."""
    counts = {k: sum(1 for f in findings if f["law"] == k) for k in LAW_ORDER}
    worst = min((r["painted"] for r in rows), default=None)
    return {
        "file": doc.path, "title": doc.title, "shape": doc.shape,
        "census": cen, "counts": counts,
        "pass_rate": (round(cen["pairs_pass"] / cen["pairs_graded"], 4)
                      if cen["pairs_graded"] else None),
        "worst_painted": worst,
        "matrix": rows, "findings": findings, "remediation_plan": plan,
    }


def aggregate(files: List[Dict[str, Any]], cfg: Cfg, opts, notes, started: float
              ) -> Dict[str, Any]:
    """One deterministic document over every audited palette."""
    findings: List[Dict[str, Any]] = []
    rows: List[Dict[str, Any]] = []
    plan: List[Dict[str, Any]] = []
    for f in files:
        findings.extend(f["findings"])
        rows.extend(f["matrix"])
        plan.extend(f["remediation_plan"])
    ranked = top_findings(findings, opts.top)
    counts = {k: sum(1 for f in findings if f["law"] == k) for k in LAW_ORDER}
    blocking = sorted(set(f["law"] for f in findings
                          if f["severity"] == "error"))
    advisories = sorted(set(f["law"] for f in findings
                            if f["severity"] == "advisory"))
    ec = exit_code(findings, opts)
    verdict = "clean"
    if counts["P8"]:
        verdict = "incomplete"
    if blocking:
        verdict = "block"
    if not findings:
        verdict = "clean"
    cen_keys = ("themes", "tokens", "ungradeable_tokens", "pairs_graded",
                "pairs_pass", "pairs_fail", "triples_checked", "stacks_declared",
                "drift_flagged", "fixes_emitted", "fixes_blocked",
                "whipsaw_pairs", "groups_checked", "cliques_computed",
                "plan_size")
    tot = {k: sum(int(f["census"].get(k) or 0) for f in files) for k in cen_keys}
    src: Dict[str, int] = {}
    for f in files:
        for k, v in (f["census"].get("pair_source") or {}).items():
            src[k] = src.get(k, 0) + v
    tot["pair_source"] = src
    tot["files"] = len(files)
    tot["blocked"] = tot["fixes_blocked"]
    tot["shown"] = len(ranked)
    tot["hidden"] = max(0, len(findings) - len(ranked))
    return {
        "schema": SCHEMA, "tool": TOOL, "version": VERSION,
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
        "runtime_s": round(time.time() - started, 3),
        "thresholds": {"aa": cfg.aa, "aa_large": cfg.aa_large,
                       "aaa": cfg.aaa, "drift": opts.drift,
                       "role": opts.role or "auto"},
        "census": tot,
        "laws": [{"id": k, "code": LAW_CODE[k], "severity": SEVERITY[k],
                  "count": counts[k]} for k in LAW_ORDER],
        "counts": counts,
        "summary": {"verdict": verdict, "exit": ec, "error_laws": blocking,
                    "advisory_laws": advisories,
                    "worst_painted": min((r["painted"] for r in rows),
                                         default=None),
                    "pass_rate": (round(tot["pairs_pass"] / tot["pairs_graded"], 4)
                                  if tot["pairs_graded"] else None)},
        "findings": ranked,
        "matrix": rows,
        "remediation_plan": plan,
        "files": files,
        "scan_notes": notes,
        "_top": opts.top,
    }


def exit_code(findings: List[Dict[str, Any]], opts) -> int:
    for f in findings:
        if f["law"] in ERROR_LAWS:
            return 1
    if opts.strict_advisories and any(
            f["severity"] == "advisory" for f in findings):
        return 1
    return 0


def top_findings(findings: List[Dict[str, Any]], top: int
                 ) -> List[Dict[str, Any]]:
    order = {k: i for i, k in enumerate(LAW_ORDER)}
    sev = {"error": 0, "advisory": 1}
    ranked = sorted(findings, key=lambda f: (
        sev.get(f["severity"], 2), order.get(f["law"], 99), f["file"],
        f["theme"], f["line"], f["detail"]))
    return ranked if not top else ranked[:top]


def next_actions(rep: Dict[str, Any]) -> List[str]:
    out: List[str] = []
    c = rep["counts"]
    if c["P8"]:
        out.append(f"resolve {c['P8']} ungradeable token/pair reference(s) first — "
                   f"the matrix is incomplete, so no 'pass' here is final")
    if c["P1"]:
        out.append(f"re-grade the {c['P1']} drifting pair(s) against their "
                   f"COMPOSITED colour, then raise the token alpha or fix the "
                   f"text colour to the painted value")
    if c["P2"]:
        out.append(f"add an explicit adjacency rule for the {c['P2']} "
                   f"non-transitive trio(s): tokens that are each compliant "
                   f"against a neighbour are NOT guaranteed compliant with each other")
    if c["P3"]:
        out.append(f"pick a per-component surface for the {c['P3']} group(s) with "
                   f"no common AA band instead of trying to flip one token")
    if c["P5"]:
        out.append(f"land the {c['P5']} whipsaw fix(es) as scoped overrides — a "
                   f"global token rewrite would regress passing pairs")
    if c["P6"]:
        out.append(f"move the BACKDROP for the {c['P6']} unreachable pair(s); no "
                   f"foreground value can reach the target")
    if c["P4"] or c["P7"]:
        out.append(f"work the {c['P7']} hub token(s) first (highest pairs cleared "
                   f"per edit), then re-run with --top 0 to re-derive the {c['P4']} "
                   f"band cliques")
    if not out:
        out.append("nothing blocking: wire this command into CI so any token edit "
                   "that breaks a passing pair fails the build")
    return out


def render_md(rep: Dict[str, Any]) -> str:
    opts_top = rep["_top"]
    L: List[str] = []
    ap = L.append
    c, s, cen = rep["counts"], rep["summary"], rep["census"]
    ap("# Palette contrast pair matrix & remediation safety report")
    ap("")
    ap(f"`{SCHEMA}` · `{TOOL}` v{VERSION} · offline · read-only · deterministic")
    ap("")
    ap("## Verdict")
    ap("")
    ap(f"- **{s['verdict'].upper()}** — exit {s['exit']} · "
       f"{cen['files']} palette file(s)")
    ap(f"- pairs graded **{cen['pairs_graded']}** "
       f"(pass {cen['pairs_pass']} / fail {cen['pairs_fail']}, "
       f"pass rate {s['pass_rate']}); worst painted ratio "
       f"**{s['worst_painted']}:1**")
    ap(f"- {cen['themes']} theme block(s), {cen['tokens']} token(s), "
       f"{cen['ungradeable_tokens']} ungradeable, "
       f"{cen['triples_checked']} triple(s) checked for transitivity, "
       f"{cen['groups_checked']} band group(s) / {cen['cliques_computed']} clique(s)")
    ap(f"- declared-vs-painted drift flags: **{cen['drift_flagged']}**")
    ap(f"- repair plan: {cen['fixes_emitted']} fix(es) emitted, "
       f"{cen['fixes_blocked']} unreachable, **{cen['whipsaw_pairs']} currently "
       f"passing pair(s) would be broken** by the naive per-pair fixes")
    ap(f"- findings shown {len(rep['findings'])} of "
       f"{sum(c.values())} (`--top {opts_top}`)")
    ap("")
    ap("## Laws")
    ap("")
    ap("|law|code|severity|count|")
    ap("|---|---|---|---|")
    for k in LAW_ORDER:
        ap(f"|{k}|`{LAW_CODE[k]}`|{SEVERITY[k]}|{c[k]}|")
    ap("")
    if rep["scan_notes"]:
        ap("## Scan notes")
        ap("")
        for n in rep["scan_notes"][: (opts_top or 40)]:
            ap(f"- `{n['code']}` — {n['file']}: {n['detail']}")
        ap("")
    ap("## Findings")
    ap("")
    for law in LAW_ORDER:
        sel = [f for f in rep["findings"] if f["law"] == law]
        if not sel:
            continue
        ap(f"### {law} · `{LAW_CODE[law]}` — {SEVERITY[law]} ({len(sel)} shown "
           f"of {c[law]})")
        ap("")
        for f in sel:
            ap(f"- **{f['file']}** · `{f['theme']}` · L{f['line']} — {f['detail']}")
        ap("")
    if rep["remediation_plan"]:
        ap("## Remediation plan (nearest compliant foreground, simulated)")
        ap("")
        ap("|pair|theme|token|from|to|target|painted|method|whipsaw|")
        ap("|---|---|---|---|---|---|---|---|---|")
        for p in rep["remediation_plan"]:
            ap(f"|`{p['pair']}`|{p['theme']}|`{p['token']}`|`{p['from']}`|"
               f"{('`' + p['to'] + '`') if p.get('to') else 'BLOCKED'}|"
               f"{p['target']}|{p['painted']}|{p['method']}|{p.get('whipsaw', 0)}|")
        ap("")
        ap("A `whipsaw` value above 0 means the edit is safe for its own pair and "
           "unsafe for the palette: land it as a theme- or component-scoped "
           "override. `BLOCKED` rows have no foreground answer at all (P6).")
        ap("")
    ap("## Pair matrix")
    ap("")
    ap("|pair|role|target|declared|painted|log gap|verdict|stack|")
    ap("|---|---|---|---|---|---|---|---|")
    shown = rep["matrix"] if not opts_top else rep["matrix"][:opts_top]
    for r in shown:
        ap(f"|`{r['pair']}`|{r['role']}|{r['target']}|{r['declared']}|"
           f"{r['painted']}|{r['log_gap']}|{r['verdict']}|`{r['stack']}`|")
    ap("")
    if opts_top and len(rep["matrix"]) > len(shown):
        ap(f"_(showing {len(shown)} of {len(rep['matrix'])} pairs; "
           f"`--top 0` prints every row)_")
        ap("")
    ap("## Method")
    ap("")
    ap("- Ratios come from the imported WCAG 2.2 oracle "
       "(`dark_contrast_remediation_cli.contrast_ratio`); thresholds stay as "
       "declared numbers and are never redefined here. Alpha handling is "
       "source-over compositing, also imported.")
    ap("- **P1** paints each pair's declared stack before grading; it fires only "
       "when the declared ratio clears the target and the composited ratio does "
       "not, with log distance ≥ `--drift`.")
    ap("- **P2** enumerates distinct token triples and fires when `a~b` and "
       "`b~c` both clear AA while `a~c` sits below `--aa-large` — proof that "
       "pairwise auditing cannot certify a palette.")
    ap("- **P3** searches every background for one hosting the whole text group "
       "at AA; **P4** computes the largest mutually-hostable subset as an exact "
       "maximum clique (greedy above 24 members, disclosed in census).")
    ap("- **P5** re-runs every pair a token serves with the proposed value in "
       "place, in every theme, and reports the regressions the fix would cause. "
       "**P6** checks the backdrop's black/white ceiling before promising a fix. "
       "**P7** ranks hub tokens by failing pairs cleared per single edit.")
    ap("- **P8** fails closed: unparseable colours, `var()`/`color-mix()`/named "
       "colours, and pairs naming an undeclared token are findings, never passes.")
    ap("")
    ap("## Next actions")
    ap("")
    for n in next_actions(rep):
        ap(f"- {n}")
    ap("")
    ap("## Not this tool")
    ap("")
    ap("- Not a browser audit: `color-mix()`, filters, `backdrop-filter`, "
       "gradients, images and blend modes stay unmodelled — P8 names them, the "
       "paint stays unknown.")
    ap("- Not a colour-vision test: `chart_palette_cvd_cli.py` owns CVD "
       "separation. This tool owns ratio band structure and fix safety.")
    ap("- Not a per-pair compliance grader: `theme_token_contrast_matrix_cli.py` "
       "(W323) and `design_token_contrast_pairs_cli.py` (W471) already own that. "
       "A failing pair is input here, not a finding.")
    ap("")
    ap(f"_generated {rep['generated_at_utc']} · {rep['runtime_s']}s · "
       f"AA {rep['thresholds']['aa']} / large {rep['thresholds']['aa_large']} / "
       f"AAA {rep['thresholds']['aaa']} / drift {rep['thresholds']['drift']}_")
    ap("")
    return "\n".join(L)


# --- self-test ---------------------------------------------------------------

class Opts:
    """Resolved knob bag (the shape argparse produces)."""

    def __init__(self, **kw):
        self.aa = kw.get("aa", 4.5)
        self.aa_large = kw.get("aa_large", 3.0)
        self.aaa = kw.get("aaa", 7.0)
        self.drift = kw.get("drift", 0.5)
        self.top = kw.get("top", 0)
        self.max_pairs = kw.get("max_pairs", 0)
        self.max_edits = kw.get("max_edits", 0)
        self.max_tokens = kw.get("max_tokens", 24)
        self.hub_min = kw.get("hub_min", 2)
        self.role = kw.get("role", "")
        self.no_cartesian = kw.get("no_cartesian", False)
        self.strict_advisories = kw.get("strict_advisories", False)


def run_self_test() -> int:
    cfg = Cfg(4.5, 3.0, 7.0)
    checks: List[Tuple[str, bool]] = []

    def ok(label: str, cond: Any) -> None:
        checks.append((label, bool(cond)))

    def audit_of(payload, **kw):
        o = Opts(**kw)
        doc = load_doc(Path("mem.json"), json.dumps(payload))
        fnd, cen, rows = audit(doc, cfg, o)
        plan = plan_remediation(doc, cfg, o, rows, fnd, cen)
        return fnd, cen, rows, plan, doc, o

    def laws_of(fnd):
        return set(f["law"] for f in fnd)

    # colour parsing, delegated to the imported oracle
    ok("parse 6-hex", parse_any("#101010") == (0x10 / 255.0,) * 3 + (1.0,))
    ok("parse 3-hex expands", parse_any("#fff") == (1.0, 1.0, 1.0, 1.0))
    ok("parse 8-hex keeps alpha", abs(parse_any("#00000080")[3] - 0.502) < 2e-3)
    ok("parse rgb()", parse_any("rgb(255,0,0)")[:3] == (1.0, 0.0, 0.0))
    ok("named colour refused", parse_any("rebeccapurple") is None)
    ok("css function refused", parse_any("var(--x)") is None)
    ok("oracle ratio black/white", abs(declared_ratio(parse_any("#000000"),
       parse_any("#ffffff")) - 21.0) < 1e-6)

    # the non-transitivity witness measured this wave
    ok("witness a~b = 16.7", abs(contrast_ratio(rgb(parse_any("#f0f0f0")),
       rgb(parse_any("#101010"))) - 16.7) < 0.05)
    ok("witness a~a = 1.0", abs(declared_ratio(parse_any("#101010"),
       parse_any("#101010")) - 1.0) < 1e-9)
    fnd, cen, rows, plan, doc, o = audit_of(
        {"fg": "#f0f0f0", "fg2": "#f0f0f0", "bg": "#101010", "bg2": "#101010"})
    ok("P2 fires on duplicate-value trio", "P2" in laws_of(fnd))
    ok("P2 census counted triples", cen["triples_checked"] > 0)
    ok("P2 names the trio", any(len(f.get("trio", [])) == 3 for f in fnd
                               if f["law"] == "P2"))

    # P1: declared pass, painted fail (10% black on white)
    fnd, cen, rows, plan, doc, o = audit_of(
        {"bg": "#ffffff", "ink": "#000000",
         "ghost": {"hex": "#0000001a", "over": "bg"}})
    ghost = [r for r in rows if r["fg"] == "ghost"]
    ok("P1 drift flagged", cen["drift_flagged"] >= 1)
    ok("P1 law emitted", "P1" in laws_of(fnd))
    ok("P1 declared overstates painted",
       ghost and ghost[0]["declared"] > 4.5 > ghost[0]["painted"])
    ok("P1 records the stack", ghost and "bg" in ghost[0]["stack"])

    # P8: pair naming an undeclared token + unparseable colour
    fnd, cen, rows, plan, doc, o = audit_of(
        {"colors": [{"name": "fg", "hex": "#111111"},
                    {"name": "bg", "hex": "#eeeeee"}],
         "pairs": [{"fg": "fg", "bg": "bg"}, {"fg": "nope", "bg": "bg"}]})
    ok("P8 missing token in pair", any(f["law"] == "P8" and f["token"] == "nope"
                                      for f in fnd))
    ok("explicit pair graded", any(r["source"] == "explicit" for r in rows))
    ok("explicit pair passes", all(r["verdict"] == "pass" for r in rows
                                  if r["source"] == "explicit"))
    fnd, cen, rows, plan, doc, o = audit_of(
        {"colors": [{"name": "fg", "hex": "color-mix(in oklab, red, blue)"},
                    {"name": "bg", "hex": "#ffffff"}]})
    ok("P8 unparseable token", any(f["law"] == "P8" and f["why"] ==
                                  "unparseable_color" for f in fnd))
    ok("ungradeable counted", cen["ungradeable_tokens"] == 1)

    # P3/P4: text group with no single AA host
    fnd, cen, rows, plan, doc, o = audit_of(
        {"bg": "#ffffff", "panel": "#101010", "ink": "#e8e8e8",
         "muted": "#3a3a3a", "link": "#808080"})
    ok("band groups evaluated", cen["groups_checked"] >= 1)
    ok("P3 or P4 emitted", bool({"P3", "P4"} & laws_of(fnd)))
    ok("cliques computed", cen["cliques_computed"] >= 1)

    # P6: no foreground can reach an AAA target on a mid-grey backdrop
    fnd, cen, rows, plan, doc, o = audit_of(
        {"bg": "#808080", "fg": "#8a8a8a"}, role="aaa")
    ok("P6 unreachable emitted", "P6" in laws_of(fnd))
    ok("P6 blocks the fix", cen["fixes_blocked"] >= 1)
    ok("P6 emits no fake value", all("to" not in p for p in plan
                                    if p.get("method") == "backdrop_ceiling"))

    # P5: rescuing one pair sinks another through the shared token
    fnd, cen, rows, plan, doc, o = audit_of(
        {"bg": "#1b1b1b", "panel": "#f2f2f2", "muted": "#6b6b6b"})
    ok("P5 whipsaw emitted", "P5" in laws_of(fnd))
    ok("P5 names broken pairs", any(f["law"] == "P5" and f.get("breaks")
                                   for f in fnd))
    ok("whipsaw counted", cen["whipsaw_pairs"] >= 1)

    # two themes, separated pairs, deterministic
    two = {"light": {"bg": "#ffffff", "fg": "#111111"},
           "dark": {"bg": "#111111", "fg": "#111111"}}
    fnd, cen, rows, plan, doc, o = audit_of(two)
    ok("two theme blocks", cen["themes"] == 2)
    ok("themes separated in matrix", len(set(r["theme"] for r in rows)) == 2)
    ok("dark theme fails", any(r["theme"] == "dark" and r["verdict"] == "fail"
                              for r in rows))
    ok("light theme passes", any(r["theme"] == "light" and r["verdict"] == "pass"
                                for r in rows))

    # DTCG with a {ref}
    fnd, cen, rows, plan, doc, o = audit_of(
        {"color": {"surface": {"$value": "#ffffff"},
                   "on": {"$value": "{color.surface}"}}})
    ok("DTCG flattened", doc.n_tokens() == 2)
    ok("DTCG shape tagged", doc.shape == "dtcg")
    fnd, cen, rows, plan, doc, o = audit_of(
        {"color": {"gone": {"$value": "{color.missing}"}}})
    ok("DTCG dangling ref -> P8", any(f["law"] == "P8" and f["why"] ==
                                     "unresolved_reference" for f in fnd))

    # declared layer stacks
    fnd, cen, rows, plan, doc, o = audit_of(
        {"canvas": "#ffffff", "label": {"hex": "#111111"},
         "layers": [{"name": "chip", "color": "#00000040", "over": "canvas"}],
         "stacks": [{"name": "btn", "fg": "label",
                    "layers": ["chip", "canvas"]}]})
    ok("stacks recorded", cen["stacks_declared"] >= 1)
    ok("stack produced fg/base pair", any(r["fg"] == "label" and
                                       r["bg"] == "canvas" for r in rows))

    # threshold + exit ladder
    ok("exit 1 on error law", exit_code([{"law": "P2", "severity": "error"}],
                                       Opts()) == 1)
    ok("exit 0 advisory by default", exit_code(
        [{"law": "P4", "severity": "advisory"}], Opts()) == 0)
    ok("exit 1 strict advisories", exit_code(
        [{"law": "P4", "severity": "advisory"}],
        Opts(strict_advisories=True)) == 1)
    ok("exit 0 no findings", exit_code([], Opts()) == 0)

    # role -> target
    ok("role normal 4.5", cfg.target("normal") == (4.5, "normal"))
    ok("role large 3.0", cfg.target("large") == (3.0, "large"))
    ok("role icon 3.0 ui", cfg.target("icon") == (3.0, "ui"))
    ok("role aaa 7.0", cfg.target("aaa") == (7.0, "aaa"))
    ok("role empty -> normal", cfg.target("") == (4.5, "normal"))

    # boundary guards
    ok("protected tree blocked", _raises(guard_path, Path("/home/jonathon/ZWork/x.json")))
    ok("probate blocked", _raises(guard_path, Path("/home/jonathon/Probate/y.json")))
    ok("lan literal blocked", _raises_tag(guard_text, "a.json",
                                         '{"note":"see 192.168.1.20"}'))
    ok("lan literal never echoed", not _echoes("10.1.2.3", guard_text, "a.json",
                                              '{"n":"10.1.2.3"}'))
    ok("172.16 range blocked", _raises(guard_text, "a.json", '{"n":"172.16.0.1"}'))
    ok("public ip allowed", not _raises(guard_text, "a.json", '{"n":"8.8.8.8"}'))
    ok("banned vocab blocked", _raises(guard_text, "porn-theme.json", "{}"))
    ok("clean file passes guard", not _raises(guard_text, "theme.json",
                                             '{"bg":"#ffffff"}'))

    # fix engine
    fx, val, meth = nearest_fix(parse_any("#777777"), parse_any("#111111"), 4.5)
    ok("nearest_fix emits hex", bool(fx) and fx.startswith("#") and len(fx) == 7)
    ok("nearest_fix meets target", val >= 4.5 - 1e-6 and meth == "lightness")
    ok("nearest_fix holds hue/chroma",
       abs(srgb_to_oklab(parse_any(fx))[1] - srgb_to_oklab(parse_any("#777777"))[1]) < 0.06)
    fx2, ceil2, meth2 = nearest_fix(parse_any("#808080"), parse_any("#808080"), 7.0)
    ok("impossible fix blocked", fx2 is None and meth2 == "backdrop_ceiling")
    ok("ceiling reported sanely", 1.0 <= ceil2 <= 21.0)

    # clique
    ok("max_clique exact", max_clique({"a": {"b", "c"}, "b": {"a", "c"},
                                      "c": {"a", "b"}, "d": set()},
                                     ["a", "b", "c", "d"]) == ["a", "b", "c"])
    ok("max_clique isolated", max_clique({"x": set()}, ["x"]) == ["x"])
    ok("max_clique empty graph", len(max_clique({"a": set(), "b": set()},
                                               ["a", "b"])) == 1)

    # painting
    pd = load_doc(Path("p.json"), json.dumps(
        {"bg": "#ffffff", "veil": {"hex": "#00000000", "over": "bg"}}))
    pd.themes["_default"]["veil"].rgba = (0.0, 0.0, 0.0, 0.5)
    eff, trail = paint(pd, "_default", "veil")
    ok("veil composites to mid grey", to_hex(eff) == "#808080")
    ok("trail names both layers", trail == ["veil", "bg"])
    ok("opaque token untouched", to_hex(paint(pd, "_default", "bg")[0]) == "#ffffff")
    ok("unknown token -> None", paint(pd, "_default", "ghost")[0] is None)
    ok("log_gap zero for equal", log_gap(4.5, 4.5) == 0.0)
    ok("log_gap grows with ratio", log_gap(21.0, 1.0) > log_gap(5.0, 4.5))

    # ordering
    f1 = top_findings([{"law": "P3", "severity": "error", "file": "b.json",
                       "theme": "dark", "line": 3, "detail": "z"},
                      {"law": "P1", "severity": "error", "file": "a.json",
                       "theme": "light", "line": 1, "detail": "a"}], 0)
    ok("ranked by law then file", [f["law"] for f in f1] == ["P1", "P3"])
    ok("top truncates", len(top_findings(f1, 1)) == 1)

    # report renders
    fnd, cen, rows, plan, doc, o = audit_of(two)
    rep = aggregate([build_file(doc, cfg, o, fnd, cen, rows, plan)], cfg, o, [],
                    time.time())
    md = render_md(rep)
    ok("md has verdict + matrix", "## Verdict" in md and "## Pair matrix" in md)
    ok("md disclaims scope", "## Not this tool" in md)
    ok("md lists every law", all(f"|{k}|`{LAW_CODE[k]}`" in md for k in LAW_ORDER))
    ok("md has next actions", "## Next actions" in md)
    ok("json serialises", bool(json.dumps(rep, sort_keys=True)))
    ok("actions non-empty", bool(next_actions(rep)))

    fails = [c for c, v in checks if not v]
    for label, passed in checks:
        print(("PASS  " if passed else "FAIL  ") + label)
    print(f"self-test: {len(checks) - len(fails)}/{len(checks)} passed")
    return 1 if fails else 0


def _raises(fn, *a) -> bool:
    try:
        fn(*a)
    except Exception:
        return True
    return False


def _raises_tag(fn, *a) -> bool:
    """True only if the guard fired AND redacted the literal to an ip- tag."""
    try:
        fn(*a)
    except Exception as exc:
        return "ip-" in str(exc)
    return False


def _echoes(needle: str, fn, *a) -> bool:
    """True if a guard message leaks `needle` verbatim."""
    try:
        fn(*a)
    except Exception as exc:
        return needle in str(exc)
    return False


# --- CLI ---------------------------------------------------------------------

def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog=TOOL, description="Offline WCAG contrast PAIR-MATRIX and "
        "remediation-safety audit of colour-token JSON: composite truth (P1), "
        "non-transitivity (P2), common-band structure (P3/P4), fix whipsaw "
        "(P5/P6/P7), fail-closed input (P8).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="exit 0 clean | 1 findings | 2 input law | 3 boundary law")
    p.add_argument("--file", action="append", default=[], metavar="PATH",
                   help="colour-token JSON (repeatable; a directory is walked)")
    p.add_argument("--root", default="", metavar="DIR",
                   help="scan this tree for *.json palettes")
    p.add_argument("--include", action="append", default=[], metavar="GLOB",
                   help="only paths matching this --root-relative glob")
    p.add_argument("--exclude", action="append", default=[], metavar="GLOB")
    p.add_argument("--aa", type=float, default=4.5,
                   help="normal-text target (default 4.5)")
    p.add_argument("--aa-large", dest="aa_large", type=float, default=3.0,
                   help="large-text / non-text target (default 3.0)")
    p.add_argument("--aaa", type=float, default=7.0,
                   help="target for role=aaa (default 7.0)")
    p.add_argument("--drift", type=float, default=0.5,
                   help="P1 log10 distance between declared and painted "
                        "ratios that counts as drift (default 0.5)")
    p.add_argument("--max-pairs", dest="max_pairs", type=int, default=0,
                   help="cap the derived pair list (0 = no cap)")
    p.add_argument("--max-edits", dest="max_edits", type=int, default=0,
                   help="compute at most N remediations (0 = every failing pair)")
    p.add_argument("--max-tokens", dest="max_tokens", type=int, default=24,
                   help="skip the O(n^3) P2 scan above this many tokens/theme")
    p.add_argument("--hub-min", dest="hub_min", type=int, default=2,
                   help="pairs a single token must fail to rank as a P7 hub")
    p.add_argument("--role", default="",
                   help="force one role (normal|large|ui|aaa) for every pair")
    p.add_argument("--no-cartesian", action="store_true",
                   help="never expand a full fg x bg grid for theme-less files")
    p.add_argument("--strict-advisories", action="store_true",
                   help="make P4/P7 advisories block (exit 1)")
    p.add_argument("--top", type=int, default=0,
                   help="cap findings/matrix rows in the report (0 = all)")
    p.add_argument("--json", action="store_true", help="print machine JSON only")
    p.add_argument("--json-out", default="", metavar="PATH")
    p.add_argument("--md-out", default="", metavar="PATH")
    p.add_argument("--quiet", action="store_true", help="suppress stdout report")
    p.add_argument("--explain", default="", metavar="LAW",
                   help="print the law rationale and exit 0")
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--version", action="store_true")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    opts = parser().parse_args(argv)
    if opts.version:
        print(f"{TOOL} {VERSION} ({SCHEMA})")
        return 0
    if opts.self_test:
        return run_self_test()
    if opts.explain:
        law = opts.explain.strip().upper()
        if law == "ALL":
            for k in LAW_ORDER:
                print(f"{k} [{SEVERITY[k]}] {LAW_CODE[k]}: {EXPLAIN[k]}")
            return 0
        if law not in EXPLAIN:
            print(f"INPUT: unknown law '{opts.explain}'; "
                  f"expected one of {', '.join(LAW_ORDER)} or ALL",
                  file=sys.stderr)
            return 2
        print(f"{law} [{SEVERITY[law]}] {LAW_CODE[law]}: {EXPLAIN[law]}")
        return 0
    started = time.time()
    try:
        if not opts.file and not opts.root:
            raise InputLaw("no input: pass --file PATH or --root DIR")
        inputs = [Path(x) for x in opts.file]
        root = Path(opts.root) if opts.root else None
        files, notes = collect(inputs, root, opts.include, opts.exclude)
        # A report written into the scanned tree is not a palette: never
        # re-ingest this run's own --json-out/--md-out target.
        outs = {Path(x).resolve() for x in (opts.json_out, opts.md_out) if x}
        if outs:
            kept: List[Any] = []
            for path, text in files:
                if path.resolve() in outs:
                    notes.append({"code": "self_output", "file": disp(path),
                                  "detail": "skipped: this run's own report "
                                            "target sits inside the scanned "
                                            "tree and is not a colour source"})
                    continue
                kept.append((path, text))
            files = kept
        if not files:
            notes.append({"code": "no_palettes", "file": opts.root or "(--file)",
                          "detail": "no JSON palette file matched the filters"})
        cfg = Cfg(opts.aa, opts.aa_large, opts.aaa)
        built: List[Dict[str, Any]] = []
        for path, text in files:
            try:
                guard_text(path.name, text)
            except BoundaryLaw as exc:
                notes.append({"code": "boundary", "file": disp(path),
                              "detail": str(exc)})
                continue
            try:
                doc = load_doc(path, text)
            except InputLaw as exc:
                notes.append({"code": "input", "file": disp(path),
                              "detail": str(exc)})
                continue
            if not doc.n_tokens() and not doc.unparsed:
                notes.append({"code": "no_colors", "file": disp(path),
                              "detail": "JSON holds no colour token this schema "
                                        "recognises; skipped, not graded"})
                continue
            fnd, cen, rows = audit(doc, cfg, opts)
            plan = plan_remediation(doc, cfg, opts, rows, fnd, cen)
            built.append(build_file(doc, cfg, opts, fnd, cen, rows, plan))
        rep = aggregate(built, cfg, opts, notes, started)
    except BoundaryLaw as exc:
        print(f"BOUNDARY: {exc}", file=sys.stderr)
        return 3
    except InputLaw as exc:
        print(f"INPUT: {exc}", file=sys.stderr)
        return 2

    for n in rep["scan_notes"]:
        if n["code"] in ("input", "boundary", "missing_file", "unreadable",
                         "missing_root"):
            print(f"{n['code'].upper()}: {n['file']}: {n['detail']}",
                  file=sys.stderr)
    jtxt = json.dumps(rep, sort_keys=True, indent=2) + "\n"
    mtxt = render_md(rep)
    if opts.json_out:
        out = Path(opts.json_out)
        guard_path(out.parent if str(out.parent) else Path("."))
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(jtxt, encoding="utf-8")
    if opts.md_out:
        out = Path(opts.md_out)
        guard_path(out.parent if str(out.parent) else Path("."))
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(mtxt + "\n", encoding="utf-8")
    if not opts.quiet:
        print(jtxt if opts.json else mtxt)
    if any(n["code"] == "boundary" for n in rep["scan_notes"]):
        return 3
    if not built:
        return 2
    return int(rep["summary"]["exit"])


if __name__ == "__main__":
    sys.exit(main())
