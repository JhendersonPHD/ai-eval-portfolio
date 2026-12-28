#!/usr/bin/env python3
"""wcag_palette_contrast_cli.py — Wave 312 (mm2): design-token JSON pair matrix.

Pure stdlib, fully offline. Reads LOCAL design-token JSON (any of the shapes
a token pipeline authors) and computes WCAG 2.1 relative-luminance contrast
for EVERY derived fg/bg pair, ranked worst-first, each row carrying its
verdict band and the margin to the next threshold it has not yet reached.

INPUT SHAPES (auto-detected per file, mixable)
----------------------------------------------
  S1 DTCG nested   {"color": {"primary": {"$value": "#6750A4",
                        "$type": "color"}}}          dot-path tokens,
       "{a.b}" reference indirection resolved (cycle-capped at 16 hops).
  S2 flat map      {"--ink": "#111", "paper": "#fff"}  string leaves.
  S3 pair array    {"tokens": [{"name": "body", "fg": "#e9edf4",
                   "bg": "#0b0d12"}, ...]} (or a top-level list of such
                   dicts)  keys fg|foreground|text|ink x
                   bg|background|surface|base; optional name.
  S4 explicit      --pair path.to.fg,path.to.bg (repeatable), wins over
                   derivation; unknown path = invocation error (rc 2).

DERIVED PAIRING (deterministic, deduped, priority P1 > P2 > P3 > P4)
--------------------------------------------------------------------
  P1 explicit --pair flags.
  P2 pair-array entries (S3).
  P3 Material on-X: a leaf whose name is on[-_]X pairs with the NON-on token
     whose leaf name equals X (case-insensitive). A token never pairs with
     itself; an on-X with no X in the corpus is census (P0), not a finding.
  P4 same-object siblings: a parent object holding both a text-ish leaf
     (text|fg|foreground|ink|on|color|label) and a bg-ish leaf
     (bg|background|surface|base|fill|canvas|panel) pairs each with each.

THE MATH (normative, not the W274 approximation)
-------------------------------------------------
  Relative luminance, WCAG 2.x definition (live-verified 2026-12-28 against
  w3.org/WAI/WCAG22/Understanding/relative-luminance.html, which carries the
  May-2021 errata): linearise each 0-1 sRGB channel c at the NORMATIVE
  breakpoint 0.04045 (c/12.92 below, ((c+0.055)/1.055)^2.4 above), then
  L = 0.2126 R + 0.7152 G + 0.0722 B; ratio = (L_hi+0.05)/(L_lo+0.05).
  0.03928 is the PRE-May-2021 legacy value (taken from an older sRGB draft);
  it only diverges for channels in (0.03928, 0.04045], which no 8-bit channel
  hits (10/255 = 0.039216 <= 0.03928 < 11/255 = 0.043137), so W3C notes it
  "has no practical effect". scripts/portfolio_contrast_token_cli.py (W274)
  documents 0.04045 correctly. --legacy-cut reproduces the old boundary for
  float/non-8-bit inputs; values are never rounded before compare.
  Colours: #rgb/#rgba/#rrggbb/#rrggbbaa, rgb()/rgba() (comma or space,
  numbers or %, modern slash alpha), hsl()/hsla(), and a named subset.
  A translucent fg is source-over composited onto an OPAQUE bg and the pair
  is judged on the composite, disclosed in the row. A translucent BG cannot
  be judged (what sits behind it is unknown) -> C4.

LAWS
----
  C1 fail_normal_text   ERROR  aa_large <= ratio < --aa (4.5): normal text
                               fails AA (SC 1.4.3) while large text passes.
  C2 fail_large_text    ERROR  ratio < --aa-large (3.0): even large text /
                               UI components fail (SC 1.4.3/1.4.11). Worse.
  C3 below_aaa          ADVISORY aa <= ratio < --aaa (7.0): AA met, AAA
                               (SC 1.4.6) not.
  C4 unjudgeable        ADVISORY pair whose reference/leaf is unresolved,
                               unparseable, or on a translucent background —
                               never a pass.

verdict per measured pair: pass_aaa | pass_aa | fail_normal (large-only AA)
| fail_aa. ranked_pairs is ascending ratio; margin_to_next_threshold is the
distance up to the next of 3.0 / 4.5 / 7.0 not yet reached (null at AAA).

WHY NOT AN INCUMBENT (read before extending)
--------------------------------------------
  ai-eval-portfolio/scripts/ui_contrast_fontsize_audit.py (W306) audits DTCG
  exports but pairs on-X tokens against THEMSELVES when no X exists
  (observed live 2026-12-28: "on-primary on on-primary 1.00:1"), refuses
  flat --var maps outright, and carries font-size laws;
  scripts/portfolio_contrast_cli.py (W396) gates a hand-authored manifest
  with a `tokens` object/list contract; scripts/port_palette_wcag_cli.py
  (W336) requires fg/bg-STEM keys and refuses vacuous runs;
  scripts/portfolio_contrast_token_cli.py (W274) parses CSS custom-property
  REGISTRIES with cascade layers; scripts/h3_font_contrast_pair_cli.py
  grades video-spec pair fixtures with claim checks;
  ai-eval-portfolio/tools/palette_contrast_repair_svg.py renders repairs
  over one canvas. None derives the PAIR MATRIX from an arbitrary token
  tree with {refs}, on-X + sibling derivation, both AA bands, AAA margins
  and ranked worst-first output. That is this axis.

OUTPUT / EXIT
-------------
  Markdown report on stdout (schema `l3-portfolio/wcag-palette-contrast/v1`);
  --json-out PATH writes the machine report.
  rc: 0 clean | 1 findings (or advisories under --strict-advisories)
  | 2 invocation/input error | 3 protected tree refused (path never echoed).
"""
from __future__ import annotations

import argparse
import colorsys
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOL = "wcag_palette_contrast_cli.py"
SCHEMA = "l3-portfolio/wcag-palette-contrast/v1"
VERSION = "1.0.0"
PROTECTED = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"))
SKIP_DIRS = {"node_modules", ".git", "__pycache__", "dist", "build", ".venv"}

RGBA = Tuple[float, float, float, float]  # channels + alpha, all 0-1
LINEAR_CUT = 0.04045  # normative since the May-2021 WCAG errata

NAMED = {
    "black": "#000000", "white": "#ffffff", "silver": "#c0c0c0",
    "gray": "#808080", "grey": "#808080", "red": "#ff0000",
    "maroon": "#800000", "yellow": "#ffff00", "olive": "#808000",
    "lime": "#00ff00", "green": "#008000", "aqua": "#00ffff",
    "cyan": "#00ffff", "teal": "#008080", "blue": "#0000ff",
    "navy": "#000080", "fuchsia": "#ff00ff", "purple": "#800080",
    "orange": "#ffa500", "transparent": "#00000000",
}

_HEX_RE = re.compile(r"^#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_RGB_RE = re.compile(
    r"^rgba?\(\s*([^,()/\s]+)\s*[, ]\s*([^,()/\s]+)\s*[, ]\s*([^,()/\s]+)"
    r"\s*(?:[,/]|:)\s*([^,()/\s]+)\s*\)$", re.I)
_HSL_RE = re.compile(
    r"^hsla?\(\s*([^,()/\s]+?)(?:deg)?\s*[, ]\s*([^,()/\s]+)%\s*[, ]\s*"
    r"([^,()/\s]+)%(?:\s*[,/:]\s*([^,()/\s]+))?\s*\)$", re.I)
_REF_RE = re.compile(r"^\{([^{}]+)\}$")

TEXT_KEYS = {"text", "fg", "foreground", "ink", "on", "color", "colour",
             "label", "body", "copy", "heading", "title", "link"}
BG_KEYS = {"bg", "background", "surface", "base", "fill", "canvas", "panel",
           "paper", "card", "sheet", "screen"}
PAIR_FG_KEYS = ("fg", "foreground", "text", "ink")
PAIR_BG_KEYS = ("bg", "background", "surface", "base")
ON_RE = re.compile(r"^(.*?[-_])?on[-_](.+)$", re.I)


class CliError(Exception):
    """Invocation/input fault -> rc 2."""


class ProtectedRefused(Exception):
    """Path inside a protected tree -> rc 3, path never echoed."""


def _chan(tok: str) -> Optional[float]:
    """One 0-255-ish channel token (number or %) -> 0-1 float."""
    try:
        if tok.endswith("%"):
            return max(0.0, min(1.0, float(tok[:-1]) / 100.0))
        return max(0.0, min(1.0, float(tok) / 255.0))
    except ValueError:
        return None


def _alpha(tok: Optional[str]) -> Optional[float]:
    if tok is None:
        return 1.0
    try:
        a = float(tok[:-1]) / 100.0 if tok.endswith("%") else float(tok)
    except ValueError:
        return None
    return max(0.0, min(1.0, a))


def parse_color(value: str) -> Optional[RGBA]:
    """Parse a CSS-ish colour literal into 0-1 RGBA, or None."""
    v = value.strip()
    if not v:
        return None
    low = v.lower()
    if low in NAMED:
        return parse_color(NAMED[low])
    m = _HEX_RE.match(v)
    if m:
        d = m.group(1)
        if len(d) in (3, 4):
            ch = [int(c * 2, 16) for c in d]
        else:
            ch = [int(d[i:i + 2], 16) for i in range(0, len(d), 2)]
        alpha = (ch[3] / 255.0) if len(ch) > 3 else 1.0
        return (ch[0] / 255.0, ch[1] / 255.0, ch[2] / 255.0, alpha)
    m = _RGB_RE.match(v)
    if m:
        r, g, b = (_chan(m.group(1)), _chan(m.group(2)), _chan(m.group(3)))
        if r is None or g is None or b is None:
            return None
        a = _alpha(m.group(4))
        if a is None:
            return None
        return (r, g, b, a)
    m = _HSL_RE.match(v)
    if m:
        try:
            h = float(m.group(1)) % 360.0 / 360.0
            s = max(0.0, min(1.0, float(m.group(2)) / 100.0))
            l = max(0.0, min(1.0, float(m.group(3)) / 100.0))
        except ValueError:
            return None
        a = _alpha(m.group(4))
        if a is None:
            return None
        r, g, b = colorsys.hls_to_rgb(h, l, s)  # colorsys arg order h,l,s
        return (r, g, b, a)
    return None


def linearize(c: float) -> float:
    return c / 12.92 if c <= LINEAR_CUT else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(rgb: Sequence[float]) -> float:
    return (0.2126 * linearize(rgb[0]) + 0.7152 * linearize(rgb[1])
            + 0.0722 * linearize(rgb[2]))


def contrast_ratio(a: Sequence[float], b: Sequence[float]) -> float:
    la, lb = relative_luminance(a), relative_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def composite(fg: RGBA, bg: RGBA) -> RGBA:
    """source-over fg onto bg; premultiplied result, combined alpha."""
    a = fg[3]
    if a >= 1.0:
        return fg
    oa = a + bg[3] * (1.0 - a)
    if oa <= 0.0:
        return (0.0, 0.0, 0.0, 0.0)
    chans = [(fg[i] * a + bg[i] * bg[3] * (1.0 - a)) / oa for i in range(3)]
    return (chans[0], chans[1], chans[2], oa)


# ---------------------------------------------------------------- corpus

def _guard_protected(p: Path) -> Path:
    rp = p.expanduser()
    try:
        rp = rp.resolve()
    except OSError:
        pass
    for prot in PROTECTED:
        if rp == prot or prot in rp.parents:
            raise ProtectedRefused()
    return rp


def flatten(node: Any, path: str, leaves: Dict[str, str],
            arrays: List[List[dict]]) -> None:
    """Collect dot-path string leaves + pair-array candidate lists."""
    if isinstance(node, dict):
        if isinstance(node.get("$value"), str) and node["$value"].strip():
            leaves[path] = node["$value"].strip()
            return
        for k, v in node.items():
            if str(k).startswith("$"):
                continue
            child = f"{path}.{k}" if path else str(k)
            if isinstance(v, str):
                leaves[child] = v.strip()
            else:
                if isinstance(v, list) and v \
                        and all(isinstance(e, dict) for e in v) \
                        and any(str(ek).lower() in PAIR_FG_KEYS
                                for e in v for ek in e):
                    arrays.append(v)
                flatten(v, child, leaves, arrays)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            child = f"{path}[{i}]"
            if isinstance(v, str):
                leaves[child] = v.strip()
            else:
                flatten(v, child, leaves, arrays)


def pick(d: dict, keys: Sequence[str]) -> Optional[str]:
    low = {str(k).lower(): k for k in d}
    for key in keys:
        if key in low and isinstance(d[low[key]], str) \
                and d[low[key]].strip():
            return d[low[key]].strip()
    return None


def resolve(refs: Dict[str, str], path: str) -> Tuple[Optional[str], bool]:
    """Follow {a.b} indirection; returns (raw value, unresolvable)."""
    seen = set()
    cur = path
    while True:
        key = cur.lower()
        if key in seen or len(seen) > 16:
            return None, True  # cycle
        seen.add(key)
        val = refs.get(key)
        if val is None:
            return None, True  # missing
        m = _REF_RE.match(val)
        if not m:
            return val, False
        cur = m.group(1).strip()


def color_of(refs: Dict[str, str], path: str) -> Tuple[Optional[RGBA], str]:
    val, bad = resolve(refs, path)
    if bad or val is None:
        return None, "unresolved-reference"
    col = parse_color(val)
    if col is None:
        return None, "not-a-color"
    return col, ""


# ---------------------------------------------------------------- pairing

def synth_key(value: str) -> str:
    """Addressable key for a bare colour literal, normalised to #rrggbb[aa].
    Callers pass either '#e9edf4' or 'rgb(233,237,244)'; both must land on
    the same key so --pair can name a value that only appears in an array."""
    c = parse_color(value)
    if c is None:
        return f"#{value.strip().lower()}"
    r, g, b, a = c
    if a >= 1.0:
        return "#%02x%02x%02x" % (round(r * 255), round(g * 255),
                                 round(b * 255))
    return "#%02x%02x%02x%02x" % (round(r * 255), round(g * 255),
                                 round(b * 255), round(a * 255))


def derive_pairs(refs: Dict[str, str], arrays: List[List[dict]],
                 explicit: List[Tuple[str, str]]
                 ) -> Tuple[List[dict], List[str]]:
    """Return (pair specs, P0 census of on-X tokens with no base)."""
    pairs: List[dict] = []
    seen = set()

    def add(fg: str, bg: str, rule: str,
            label: Optional[str] = None) -> None:
        key = (fg.lower(), bg.lower())
        if key in seen:
            return
        seen.add(key)
        pairs.append({"fg": fg, "bg": bg, "rule": rule, "label": label})

    # pair-array literals become addressable refs FIRST so --pair can name
    # a colour that only ever appears as a value (e.g. "#0b0d12").
    for arr in arrays:
        for entry in arr:
            for key in PAIR_FG_KEYS + PAIR_BG_KEYS:
                val = pick(entry, (key,))
                if val:
                    refs.setdefault(synth_key(val), val)

    for fg, bg in explicit:
        if fg.lower() not in refs:
            raise CliError(f"unknown --pair token path: {fg}")
        if bg.lower() not in refs:
            raise CliError(f"unknown --pair token path: {bg}")
        add(fg, bg, "P1-explicit")

    for arr in arrays:
        for entry in arr:
            fg = pick(entry, PAIR_FG_KEYS)
            bg = pick(entry, PAIR_BG_KEYS)
            if fg is None or bg is None:
                continue
            nm = entry.get("name")
            label = nm.strip() if isinstance(nm, str) and nm.strip() \
                else f"{fg}/{bg}"
            refs.setdefault(synth_key(fg), fg)
            refs.setdefault(synth_key(bg), bg)
            add(synth_key(fg), synth_key(bg), "P2-array", label=label)

    leaf_names: Dict[str, List[str]] = {}
    for path in refs:
        if path.startswith("#"):
            continue
        leaf = path.rsplit(".", 1)[-1]
        leaf_names.setdefault(leaf.lower(), []).append(path)

    census: List[str] = []
    for path in sorted(refs, key=str.lower):
        if path.startswith("#"):
            continue
        val = refs[path]
        leaf = path.rsplit(".", 1)[-1]
        m = ON_RE.match(leaf)
        if not m or _REF_RE.match(val):
            continue
        prefix = (m.group(1) or "").lower()
        base = m.group(2).lower()
        matched = False
        # Material: inverse-on-surface pairs with inverse-surface (prefix
        # carried), else on-X pairs with plain X.
        for want in (prefix + base, base):
            if not want:
                continue
            for cand in sorted(leaf_names.get(want, []), key=str.lower):
                if cand.lower() == path.lower() \
                        or ON_RE.match(cand.rsplit(".", 1)[-1]):
                    continue
                add(path, cand, "P3-on-X")
                matched = True
                break
            if matched:
                break
        if not matched:
            census.append(path)

    def role(path: str) -> Optional[str]:
        """Role by name SEGMENT (so --ink-body -> text, --paper -> bg).
        on-X names are P3's axis, never bucketed here."""
        leaf = path.rsplit(".", 1)[-1]
        if ON_RE.match(leaf):
            return None
        segs = [s for s in re.split(r"[-_./:\s]+", leaf.lower()) if s]
        if any(s in TEXT_KEYS for s in segs):
            return "text"
        if any(s in BG_KEYS for s in segs):
            return "bg"
        return None

    by_parent: Dict[str, Dict[str, List[str]]] = {}
    for path in refs:
        if path.startswith("#"):
            continue
        r = role(path)
        if r is None:
            continue
        parent = path.rpartition(".")[0] or "(root)"
        by_parent.setdefault(parent, {"text": [], "bg": []})[r].append(path)
    for parent in sorted(by_parent):
        bucket = by_parent[parent]
        for fg in sorted(bucket["text"], key=str.lower):
            for bg in sorted(bucket["bg"], key=str.lower):
                add(fg, bg, "P4-sibling")
    # global fallback: exactly one base surface in the whole corpus pairs
    # with every bucketed text token not already measured
    surfaces = [p for p in refs if not p.startswith("#")
                and role(p) == "bg"
                and (p.rsplit(".", 1)[-1].lower()
                     in ("surface", "base", "bg", "background", "canvas",
                         "page", "paper"))]
    if len(surfaces) == 1:
        already = {(x["fg"].lower(), x["bg"].lower()) for x in pairs}
        for p in sorted((q for q in refs if role(q) == "text"),
                        key=str.lower):
            if (p, surfaces[0]) not in already \
                    and (p, surfaces[0].lower()) not in already:
                add(p, surfaces[0], "P4-base")
    return pairs, census


# ---------------------------------------------------------------- grading

def margin_to_next(ratio: float, aa: float, aa_large: float,
                   aaa: float) -> Optional[float]:
    nxt = [t for t in (aa_large, aa, aaa) if ratio < t]
    return round(min(nxt) - ratio, 3) if nxt else None


def _display(spec: dict) -> str:
    return spec.get("label") or f"{spec['fg']} / {spec['bg']}"


def grade(pairs: List[dict], refs: Dict[str, str], aa: float,
          aa_large: float, aaa: float) -> Tuple[List[dict], List[dict]]:
    rows: List[dict] = []
    findings: List[dict] = []

    def color(spec: dict, which: str) -> Tuple[Optional[RGBA], str]:
        return color_of(refs, spec[which])

    for spec in pairs:
        label = _display(spec)
        fgc, fgr = color(spec, "fg")
        bgc, bgr = color(spec, "bg")
        if fgc is None or bgc is None:
            why = fgr if fgc is None else bgr
            findings.append({"law": "C4", "pair": label,
                             "detail": f"unjudgeable ({why})"})
            rows.append({"fg": spec["fg"], "bg": spec["bg"], "label": label,
                         "rule": spec["rule"], "ratio": None,
                         "verdict": "unjudgeable", "composited": False,
                         "margin_to_next_threshold": None, "laws": ["C4"]})
            continue
        if bgc[3] < 1.0:
            findings.append({"law": "C4", "pair": label,
                             "detail": "unjudgeable (translucent background)"})
            rows.append({"fg": spec["fg"], "bg": spec["bg"], "label": label,
                         "rule": spec["rule"], "ratio": None,
                         "verdict": "unjudgeable", "composited": False,
                         "margin_to_next_threshold": None, "laws": ["C4"]})
            continue
        comp = fgc[3] < 1.0
        used = composite(fgc, bgc) if comp else fgc
        ratio = round(contrast_ratio(used, bgc), 3)
        laws: List[str] = []
        if ratio < aa_large:
            laws.append("C2")
        elif ratio < aa:
            laws.append("C1")
        elif ratio < aaa:
            laws.append("C3")
        for law in laws:
            findings.append({"law": law, "pair": label, "detail":
                             f"{ratio:.2f}:1 vs floors {aa_large:g} (large/"
                             f"UI) / {aa:g} (normal AA) / {aaa:g} (AAA)"})
        verdict = ("fail_aa" if ratio < aa_large else
                   "fail_normal" if ratio < aa else
                   "pass_aa" if ratio < aaa else "pass_aaa")
        rows.append({"fg": spec["fg"], "bg": spec["bg"], "label": label,
                     "rule": spec["rule"], "ratio": ratio,
                     "verdict": verdict, "composited": comp,
                     "margin_to_next_threshold":
                         margin_to_next(ratio, aa, aa_large, aaa),
                     "laws": laws})
    rows.sort(key=lambda r: (r["ratio"] is None,
                             r["ratio"] or 0.0,
                             str(r["label"]).lower()))
    return rows, findings


# ---------------------------------------------------------------- report

def render_md(report: dict, strict: bool) -> str:
    c = report["counts"]
    t = report["thresholds"]
    lines = [
        f"# WCAG palette contrast matrix ({report['input_count']} file(s))",
        "",
        f"Schema `{SCHEMA}` · v{VERSION} · rc **{report['rc']}**",
        "",
        f"- floors: AA normal **{t['aa']:g}:1** (SC 1.4.3) · "
        f"AA large/UI **{t['aa_large']:g}:1** · "
        f"AAA normal **{t['aaa']:g}:1** (SC 1.4.6) · "
        f"linearisation cut {t['linear_cut']} "
        f"({'pre-May-2021 legacy' if t['linear_cut'] < 0.04 else 'normative (May-2021 errata)'})",
        f"- errors: **{c['errors']}** | advisories: **{c['advisories']}** | "
        f"pairs measured: {c['measured']} (unjudgeable {c['unjudgeable']}) | "
        f"composited α rows: {c['composited']} | "
        f"unpaired on-X census: {c['unpaired_onx']}",
        "",
        "| law | count |",
        "|---|---:|",
    ]
    for law in ("C1", "C2", "C3", "C4"):
        lines.append(f"| `{law}` | {c['by_law'].get(law, 0)} |")
    lines += ["", "### ranked pairs (worst first)", "",
              "| rank | pair | ratio | verdict | margin | rule |",
              "|---:|---|---:|---|---:|---|"]
    for i, r in enumerate(report["ranked_pairs"], 1):
        ratio = f"{r['ratio']:.2f}" if r["ratio"] is not None else "n/j"
        m = r.get("margin_to_next_threshold")
        marg = f"{m:.2f}" if isinstance(m, (int, float)) else "—"
        pair = r["label"]
        if r["label"] is None or pair == f"{r['fg']} / {r['bg']}":
            pair = f"`{r['fg']}` / `{r['bg']}`"
        lines.append(f"| {i} | {pair} | {ratio} | {r['verdict']} | "
                     f"{marg} | {r['rule']}{' +α' if r['composited'] else ''} |")
    if report["findings"]:
        lines += ["", "### findings", ""]
        for f in report["findings"]:
            lines.append(f"- `{f['law']}` {f['pair']} — {f['detail']}")
    if report["census"]:
        lines += ["", "### census (on-X with no base X; not judged)", ""]
        lines += [f"- `{p}`" for p in report["census"]]
    lines += ["", "Grounds: w3.org/WAI/WCAG21/Understanding/"
            "relative-luminance.html · contrast-minimum.html "
            "(SC 1.4.3/1.4.6/1.4.11) · design-tokens.github.io "
            "community-group/format · verified live 2026-12-28.", ""]
    if strict:
        lines.insert(4, "- strict-advisories: ON (advisories fail the run)")
    return "\n".join(lines)


def build_report(inputs: List[Path], refs: Dict[str, str],
                 arrays: List[List[dict]], explicit: List[Tuple[str, str]],
                 aa: float, aa_large: float, aaa: float,
                 strict: bool) -> dict:
    pairs, census = derive_pairs(refs, arrays, explicit)
    rows, findings = grade(pairs, refs, aa, aa_large, aaa)
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    errors = sum(1 for f in findings if f["law"] in ("C1", "C2"))
    advisories = sum(1 for f in findings if f["law"] in ("C3", "C4"))
    rc = 1 if (errors or (strict and advisories)) else 0
    return {
        "schema": SCHEMA, "version": VERSION, "rc": rc,
        "inputs": [str(p) for p in inputs], "input_count": len(inputs),
        "thresholds": {"aa": aa, "aa_large": aa_large, "aaa": aaa,
                       "linear_cut": LINEAR_CUT},
        "counts": {"errors": errors, "advisories": advisories,
                   "measured": sum(1 for r in rows
                                   if r["ratio"] is not None),
                   "unjudgeable": by_law.get("C4", 0),
                   "composited": sum(1 for r in rows if r["composited"]),
                   "unpaired_onx": len(census),
                   "by_law": by_law},
        "ranked_pairs": rows,
        "findings": findings,
        "census": census,
    }


def load_docs(files: List[Path], use_stdin: bool) -> List[Tuple[Path, Any]]:
    docs: List[Tuple[Path, Any]] = []
    for f in files:
        try:
            docs.append((f, json.loads(f.read_text(encoding="utf-8"))))
        except FileNotFoundError:
            raise CliError(f"no such file: {f}") from None
        except (OSError, json.JSONDecodeError) as exc:
            raise CliError(f"unreadable {f.name}: {exc}") from exc
    if use_stdin:
        try:
            docs.append((Path("<stdin>"), json.loads(sys.stdin.read())))
        except json.JSONDecodeError as exc:
            raise CliError(f"unreadable <stdin>: {exc}") from exc
    if not docs:
        raise CliError("no input JSON (pass files, --root, or --stdin)")
    return docs


def collect_refs(docs: List[Tuple[Path, Any]]
                 ) -> Tuple[Dict[str, str], List[List[dict]]]:
    refs: Dict[str, str] = {}
    arrays: List[List[dict]] = []
    for _, doc in docs:
        leaves: Dict[str, str] = {}
        file_arrays: List[List[dict]] = []
        flat_doc = doc
        if isinstance(doc, dict) and isinstance(doc.get("tokens"), list) \
                and doc["tokens"] \
                and all(isinstance(e, dict) for e in doc["tokens"]):
            arrays.append(doc["tokens"])
            flat_doc = {k: v for k, v in doc.items() if k != "tokens"}
        elif isinstance(doc, list) and doc \
                and all(isinstance(e, dict) for e in doc):
            arrays.append(doc)
            flat_doc = {}
        flatten(flat_doc, "", leaves, file_arrays)
        arrays.extend(file_arrays)
        for path, val in leaves.items():
            refs.setdefault(path.lower(), val)
    return refs, arrays


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog=TOOL,
                                 description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", type=Path, help="token JSON files")
    ap.add_argument("--root", action="append", default=[], type=Path,
                    help="walk a directory for token JSON")
    ap.add_argument("--glob", default="*.json",
                    help="filename pattern under --root (default *.json)")
    ap.add_argument("--stdin", action="store_true",
                    help="read one JSON document from stdin")
    ap.add_argument("--pair", action="append", default=[],
                    metavar="FG,BG", help="explicit token-path pair")
    ap.add_argument("--aa", type=float, default=4.5)
    ap.add_argument("--aa-large", type=float, default=3.0, dest="aa_large")
    ap.add_argument("--aaa", type=float, default=7.0)
    ap.add_argument("--legacy-cut", action="store_true", dest="legacy_cut",
                    help="use the pre-May-2021 0.03928 linearisation cut")
    ap.add_argument("--strict-advisories", action="store_true", dest="strict")
    ap.add_argument("--json-out", type=Path, default=None, dest="json_out")
    args = ap.parse_args(argv)

    global LINEAR_CUT
    if args.legacy_cut:
        LINEAR_CUT = 0.03928
    if args.aa <= 0 or args.aa_large <= 0 or args.aaa < args.aa:
        print(f"{TOOL}: bad floors (--aaa must be >= --aa, all > 0)",
              file=sys.stderr)
        return 2

    explicit: List[Tuple[str, str]] = []
    for spec in args.pair:
        parts = spec.split(",")
        if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
            print(f"{TOOL}: --pair needs FG,BG got {spec!r}", file=sys.stderr)
            return 2
        explicit.append((parts[0].strip(), parts[1].strip()))

    files: List[Path] = []
    try:
        for f in args.files:
            files.append(_guard_protected(f))
        for root in args.root:
            root = _guard_protected(root)
            if not root.is_dir():
                print(f"{TOOL}: --root not a directory: {root}",
                      file=sys.stderr)
                return 2
            files.extend(sorted(p for p in root.rglob(args.glob)
                                if p.is_file()
                                and not any(d in p.parts for d in SKIP_DIRS)))
    except ProtectedRefused:
        print(f"{TOOL}: refused protected tree", file=sys.stderr)
        return 3
    # de-dup walk+positional overlap, keep first-seen order
    uniq: List[Path] = []
    seenp = set()
    for p in files:
        if str(p) not in seenp:
            seenp.add(str(p))
            uniq.append(p)
    files = uniq

    try:
        docs = load_docs(files, args.stdin)
    except CliError as exc:
        print(f"{TOOL}: {exc}", file=sys.stderr)
        return 2

    refs, arrays = collect_refs(docs)
    try:
        report = build_report([f for f, _ in docs], refs, arrays, explicit,
                              args.aa, args.aa_large, args.aaa, args.strict)
    except CliError as exc:
        print(f"{TOOL}: {exc}", file=sys.stderr)
        return 2

    print(render_md(report, args.strict))
    if args.json_out:
        try:
            out = _guard_protected(args.json_out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n",
                           encoding="utf-8")
        except ProtectedRefused:
            print(f"{TOOL}: refused protected tree", file=sys.stderr)
            return 3
        except OSError as exc:
            print(f"{TOOL}: cannot write --json-out: {exc}", file=sys.stderr)
            return 2
    return report["rc"]


if __name__ == "__main__":
    sys.exit(main())
