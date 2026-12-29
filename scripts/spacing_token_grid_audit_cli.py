#!/usr/bin/env python3
"""spacing_token_grid_audit_cli.py — W377 (mm2): does a JSON SPACING TOKEN MAP
land on the grid, resolve, and stay ordered?

WHAT THIS IS NOT. scripts/spacing_scale_audit_cli.py (W354) already owns the
CSS-DECLARATION axis: it reads .css/.html text, measures every margin/padding/
gap/inset, and fires E1 off_grid / E2 outlier there. This tool grades a
different input — a **spacing token map**: a JSON file of named tokens (DTCG
`{"$value": ...}` boxes, bare numbers, `"{space-100}"` references, and
per-density-mode objects). No prior tool in this tree resolves a token's
reference chain, detects a reference cycle, splits one token across density
modes, or grades whether `space-300` actually exceeds `space-200`. That is the
unowned axis, proven by measurement in the wave report.

ANSWERS, per token:
  - what is its resolved length in CSS px (never a silent pass if it can't tell),
  - is that length a multiple of the grid (default 4px — Tailwind's --spacing
    unit; Material 3 ships a 4dp sub-step on an 8dp major),
  - does it sit on the declared scale (when one is passed),
  - does it resolve at all: an unknown `{ref}` or a `{a}`->`{b}`->`{a}` cycle is
    an ERROR, never a gap reported as clean,
  - across a family, does the size rise with the numeric step (space-100 < 200 <
    300), or does the scale reverse / leap,
  - across density modes (compact/comfortable/spacious — Equinor EDS, NVIDIA
    KUI), does ONE mode go off-grid while another is fine.

LAW VOCABULARY. Errors G1 off_grid · G2 reference_cycle · G3 unknown_reference ·
G4 scale_order_reversal · G5 negative_on_nongressive_family · U1
unresolvable_field. Advisories A1 alias_duplicate_value · A2 sub_step_on_grid ·
A3 scale_jump · A4 magic_cluster · A5 token_outside_family · A6 sub_pixel.

IS THIS WCAG? NO. Grid alignment is a consistency convention, not an
accessibility law. WCAG 2.2 SC 2.5.8 Target Size (Minimum, 24 CSS px) is about
interactive targets, not token multiples, and is out of scope: this tool grades
the declared map, never what element consumes a token. So no law is named with
an SC number.

LIVE-GROUNDED CONSTANTS (fetched 2026-12-29; URLs in the wave report)
--------------------------------------------------------------------
Material 3 spacing (m3.material.io/styles/spacing/tokens) system tokens
  0/2/4/8/10/12/14/16/20/24/32/40/48 dp; overview: "measured on an 8dp scale,
  where space100 = 8dp" — a 4dp sub-step under an 8dp major grid.
Tailwind CSS `--spacing` theme variable = 0.25rem, i.e. 4px at a 16px root, the
  default multiple every spacing utility snaps to (W354 cites the same source).
Equinor EDS spacing-reference & NVIDIA KUI spacing-and-density ship each token
  as a triple under compact / comfortable / relaxed|spacious modes — real
  published multi-mode scales, which is why density is a first-class input here.
CSS Values 4 (w3.org/TR/css-values-4): px is absolute; rem scales with the root
  font; % and em resolve against a context this file does not carry, so those
  are U1 unresolvable here, NOT silently assumed to be root-relative.

INPUT MODEL
-----------
{
  "grid": 4, "rootPx": 16,                 // optional per-file overrides
  "families": ["space","inset","gap","pad"],   // optional vocabulary
  "nonNegative": ["inset","gap","pad"],         // families that must be >= 0
  "scale": [0,4,8,12,16,24,32,48],              // optional allowed steps
  "tokens": [
    {"name": "space-100", "value": "8px"},
    {"name": "space-200", "$value": "{space-100}", "$type": "dimension"},
    {"name": "space-150", "value": {"compact":"4px","comfortable":"8px",
                                     "spacious":"16px"}},
    {"name": "hair", "value": 6}                // bare number = px
  ]
}
A value resolves from: a bare number (px), a numeric string (px), a dimension
string (px/rem), a `{reference}`, a DTCG `$value`/`value` box wrapping any of
those, or a density-mode object keyed by --modes. Everything else is U1.

OFFLINE & DETERMINISTIC. stdlib only, no clock, no network at run time. Tokens
are walked in input order; findings sort by `(law, file, token, message)`, so
two runs on one input are byte-identical. Exit codes: 0 clean (advisory-only
passes unless --strict-advisories) · 1 any error (or any advisory under
--strict-advisories) · 2 input law (no file, unparseable JSON, empty map, bad
knob) · 3 boundary law (protected path, raw RFC1918 address, banned explicit
vocabulary — the offending value is reported as [redacted], never echoed).

Schema: l3-portfolio/spacing-token-grid/v1
Sources:
  https://m3.material.io/styles/spacing/tokens
  https://m3.material.io/styles/spacing/overview
  https://tailwindcss.com/docs/width
  https://eds.equinor.com/docs/Next/foundation/design-tokens/spacing-reference
  https://www.w3.org/TR/css-values-4/
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

TOOL = "spacing_token_grid_audit_cli.py"
VERSION = "1.0.0"
SCHEMA = "l3-portfolio/spacing-token-grid/v1"
SOURCES = [
    "https://m3.material.io/styles/spacing/tokens",
    "https://m3.material.io/styles/spacing/overview",
    "https://tailwindcss.com/docs/width",
    "https://eds.equinor.com/docs/Next/foundation/design-tokens/"
    "spacing-reference",
    "https://www.w3.org/TR/css-values-4/",
]

PROTECTED_MARKERS = ("zwork", "probate", "mnt/backup", "mediafactory")
LAN = re.compile(
    r"(?<![0-9])(?:"
    r"10(?:\.(?:25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])){3}"
    r"|(?:192\.168|\b172\.(?:[12][0-9]|3[01]))"
    r"(?:\.(?:25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])){2}"
    r")(?![0-9])"
)
BANNED = re.compile(
    r"(?<![a-z])(?:n[s|f]\s*w?|porn(?:ographic)?|nsfw|explicit(?:ly)?|"
    r"adult\b|er(?:o|o)t(?:ic|ica)|x rated|x-rated|xxx)(?![a-z])",
    re.I,
)

LAW_NAMES = {
    "G1": "off_grid",
    "G2": "reference_cycle",
    "G3": "unknown_reference",
    "G4": "scale_order_reversal",
    "G5": "negative_on_nongressive_family",
    "U1": "unresolvable_field",
    "A1": "alias_duplicate_value",
    "A2": "sub_step_on_grid",
    "A3": "scale_jump",
    "A4": "magic_cluster",
    "A5": "token_outside_family",
    "A6": "sub_pixel",
}
ERROR_LAWS = ("G1", "G2", "G3", "G4", "G5", "U1")
ADVISORY_LAWS = ("A1", "A2", "A3", "A4", "A5", "A6")

EXPLAIN = {
    "G1": "a spacing length is a multiple of the grid or it is not; 6px on a 4px "
          "grid is real drift a designer shipped, not rounding",
    "G2": "a token that resolves through a cycle has no value at all; emitting "
          "0 or the last hop would invent a measurement",
    "G3": "a reference to a name that is absent is unresolvable, not zero",
    "G4": "a numeric-step family (space-100/200/300) must not run backwards; "
          "the suffix is the intended order, the value is the truth",
    "G5": "inset/gap/padding cannot be negative and still mean what their name "
          "says; only margin-style families may pull inward",
    "U1": "unresolved input must never read as a clean map",
    "A1": "two names, one length: the vocabulary drifted while the space did not",
    "A2": "on the grid but off the declared scale — a value a step should have "
          "covered but does not",
    "A3": "adjacent steps that leap past --max-ratio give a scale no "
          "composition could interpolate",
    "A4": "the same off-scale literal repeated across tokens is a hand-tuned "
          "cluster, not a token system",
    "A5": "a name in no declared family cannot be ordered or scale-checked; "
          "disclosed as a gap, never counted as passing",
    "A6": "a sub-pixel dimension is on the grid only in float; it renders as a "
          "half line at 1x",
}

NUM_RE = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)$")
DIM_RE = re.compile(r"^([+-]?(?:\d+\.?\d*|\.\d+))\s*(px|rem|em|%)?$", re.I)
REF_RE = re.compile(r"^\{\s*([^{}]+?)\s*\}$")
SUFFIX_RE = re.compile(r"(\d+)$")
DEFAULT_MODES = ("compact", "comfortable", "spacious")
MAX_CHAIN = 64


class Boundary(Exception):
    """rc-3 refusal; the message never echoes the offending value."""


class InputError(Exception):
    """rc-2 input law."""


# ---------------------------------------------------------------- boundary

def guard_text(label: str, value: str) -> None:
    if LAN.search(value):
        raise Boundary(f"{label} contains a raw RFC1918 address")
    if BANNED.search(value):
        raise Boundary(f"{label} matches banned explicit vocabulary [redacted]")


def guard_path(label: str, raw: str) -> Path:
    p = Path(str(raw).strip())
    joined = "/".join(x.lower() for x in p.parts)
    for marker in PROTECTED_MARKERS:
        if marker in joined:
            raise Boundary(f"{label} points into a protected tree")
    if LAN.search(p.name.lower()):
        raise Boundary(f"{label} path segment is a raw RFC1918 address")
    return p


# -------------------------------------------------------------- value model

def unwrap(raw):
    """A bare value or a DTCG {"$value": ...}/{"value": ...} box. A dict with
    neither key (a density-mode map) passes through for the caller to split."""
    if isinstance(raw, dict):
        for key in ("$value", "value"):
            if key in raw:
                return unwrap(raw[key])
        return raw
    return raw


def resolve_scalar(v) -> Tuple[Optional[float], str, str]:
    """Return (px_or_None, kind, why). `kind` is '' when unresolvable, else
    'literal'. A number and a unitless string are px (DTCG dimension); a
    dimension string resolves px/rem; em and % resolve against a context this
    map does not carry, so they are U1 — guessing root-relative would certify a
    value we never measured."""
    if isinstance(v, bool):
        return (None, "", "is a boolean")
    if isinstance(v, (int, float)):
        return (float(v), "literal", "")
    if not isinstance(v, str):
        return (None, "", f"is a {type(v).__name__}")
    s = v.strip()
    if NUM_RE.match(s):
        return (float(s), "literal", "")
    m = DIM_RE.match(s)
    if not m:
        return (None, "", f"{s!r} is not a length")
    n = float(m.group(1))
    unit = (m.group(2) or "px").lower()
    if unit == "rem":
        return (None, "rem", "needs root font-size")
    if unit in ("em", "%"):
        return (None, "", f"{unit} is context-relative")
    return (n, "literal", "")


class Resolver:
    """Resolves token names within one file's table, following reference chains
    and detecting cycles. Density maps are handled by grade_one, not here: a
    reference that lands on a mode map has no single length, reported U1."""

    def __init__(self, table: Dict[str, object], root_px: float):
        self.table = table
        self.root_px = root_px

    def _to_px(self, v) -> Tuple[Optional[float], str, str]:
        px, kind, why = resolve_scalar(v)
        if kind == "rem":
            raw = v.strip() if isinstance(v, str) else str(v)
            m = DIM_RE.match(raw)
            if m:
                return (float(m.group(1)) * self.root_px, "literal", "")
        return (px, kind, why)

    def resolve(self, raw) -> Tuple[Optional[float], str, List[str], str]:
        """Return (px_or_None, kind, chain, why). `chain` lists the reference
        names followed (for messages); `kind` is 'reference' when any hop was a
        `{ref}`, 'literal' otherwise. `why` explains a None."""
        return self._walk(raw, [], set(), False)

    def _walk(self, raw, chain: List[str], seen: set,
              via_ref: bool) -> Tuple[Optional[float], str,
                                     List[str], str]:
        v = unwrap(raw)
        if isinstance(v, dict):
            # a density-mode map reached through a reference: no single length
            return (None, "reference", list(chain),
                    "resolves to a density-mode map, not one length")
        if isinstance(v, str):
            m = REF_RE.match(v.strip())
            if m:
                name = m.group(1).strip()
                key = name.lower()
                if key in seen:
                    return (None, "reference", chain + [name], "cycle")
                if key not in self.table:
                    return (None, "reference", chain + [name],
                            f"unknown reference {name!r}")
                if len(chain) >= MAX_CHAIN:
                    return (None, "reference", chain + [name],
                            "reference chain too deep")
                seen = seen | {key}
                return self._walk(self.table[key], chain + [name], seen, True)
        px, kind, why = self._to_px(v)
        out_kind = "reference" if via_ref else kind
        return (px, out_kind, list(chain), why)


def is_density_map(v) -> bool:
    return (isinstance(v, dict)
            and "$value" not in v and "value" not in v
            and bool(v) and all(str(k) for k in v))


def nearest_grid(px: float, grid: float) -> Tuple[float, float]:
    """(lower_multiple, remainder_to_nearest_line). rem==0 lands on a line."""
    import math
    lo = math.floor(px / grid) * grid
    rem = px - lo
    return (lo, min(rem, grid - rem))


# ---------------------------------------------------------------- grading

def family_of(name: str) -> str:
    for ch in "-_./ ":
        if ch in name:
            return name.split(ch, 1)[0].lower()
    return name.lower()


def suffix_of(name: str) -> Optional[int]:
    m = SUFFIX_RE.search(name.strip())
    return int(m.group(1)) if m else None


def grade_one(tok: dict, index: int, fname: str, resolver: Resolver,
              args, table: Dict[str, object]) -> Tuple[List[dict], dict]:
    findings: List[dict] = []

    def add(law: str, message: str, severity: str) -> None:
        findings.append({"law": law, "name": LAW_NAMES[law], "severity":
                        severity, "group": fname, "token": tok.get("name",
                        f"[{index}]"), "message": message})

    name = tok.get("name")
    if not isinstance(name, str) or not name.strip():
        add("U1", f"tokens[{index}] has no usable name; nothing can key it",
            "error")
        return findings, {"file": fname, "index": index, "name": f"[{index}]",
                          "family": None, "suffix": None, "primary": None,
                          "kind": "unnamed", "modes": {}, "orderable": False,
                          "resolvable": False, "in_family": False,
                          "in_scale": None}
    name = name.strip()
    fam = family_of(name)
    suf = suffix_of(name)
    raw = unwrap(tok.get("value", tok.get("$value")))

    fam_list = args.families
    nonneg = args.nonnegative
    grid = args.grid if args.grid_file is None else args.grid_file
    modes_order = args.modes

    in_family = (not fam_list) or (fam in {f.lower() for f in fam_list})
    if fam_list and not in_family:
        add("A5", f"family {fam!r} is outside the declared vocabulary "
                  f"{sorted(f.lower() for f in fam_list)}; no order or scale "
                  f"check can apply", "advisory")

    row = {"file": fname, "index": index, "name": name, "family": fam,
           "suffix": suf, "primary": None, "kind": "unresolved",
           "modes": {}, "orderable": False, "resolvable": False,
           "in_family": in_family, "in_scale": None}

    # ---- density-mode map: grade each mode, primary drives ordering ----
    if isinstance(raw, dict) and is_density_map(raw):
        primaries = []
        for mk in sorted(raw, key=lambda k: (modes_order.index(k)
                         if k in modes_order else len(modes_order), k)):
            mv = unwrap(raw[mk])
            px, kind, chain, why = resolver.resolve(mv)
            row["modes"][mk] = None if px is None else round(px, 4)
            if px is None:
                law = "G2" if why == "cycle" else (
                    "G3" if why.startswith("unknown reference") else "U1")
                sev = "error"
                detail = ("reference cycle through "
                          + "->".join([name] + chain)) if law == "G2" else (
                    why if law == "G3" else f"mode {mk!r}: {why or 'no length'}")
                add(law, f"mode {mk!r} {detail}", sev)
                continue
            primaries.append((mk, px, kind, chain))
            check_grid_and_pixel(add, name, f"mode {mk!r}", px, grid, args)
            if fam in {f.lower() for f in nonneg} and px < 0:
                add("G5", f"mode {mk!r} is {px:g}px in family {fam!r}, which "
                          f"is declared non-negative", "error")
        if primaries:
            pmode = next((p for p in primaries if p[0] == args.density),
                         primaries[0])
            row["primary"] = round(pmode[1], 4)
            row["kind"] = pmode[2]
            row["resolvable"] = True
            row["orderable"] = (suf is not None and in_family)
        else:
            add("U1", "a density map with no resolvable mode "
                      "(see the mode errors above)", "error")
        return findings, row

    # ---- scalar / reference ----
    px, kind, chain, why = resolver.resolve(raw)
    row["kind"] = kind or "literal"
    if px is None:
        if why == "cycle":
            add("G2", "reference cycle: " + "->".join([name] + chain), "error")
        elif why.startswith("unknown reference"):
            add("G3", f"{why} (chain "
                      + "->".join([name] + chain) + ")", "error")
        else:
            add("U1", f"cannot measure {name!r}: {why or 'not a length'}",
                "error")
        return findings, row

    row["primary"] = round(px, 4)
    row["resolvable"] = True
    row["orderable"] = (suf is not None and in_family)
    check_grid_and_pixel(add, name, "", px, grid, args)
    if fam in {f.lower() for f in nonneg} and px < 0:
        add("G5", f"{px:g}px is negative in family {fam!r}, declared "
                  f"non-negative", "error")
    return findings, row


def check_grid_and_pixel(add, name: str, scope: str, px: float, grid: float,
                         args) -> None:
    lo, dist = nearest_grid(px, grid)
    if dist > args.tol_px:
        hi = lo + grid
        near = lo if px - lo <= hi - px else hi
        add("G1", f"{px:g}px is off the {grid:g}px grid (nearest {near:g}, "
                  f"{round(abs(px - near), 4):g}px away)", "error")
    if abs(px - round(px)) > 1e-9:
        add("A6", f"{px:g}px is sub-pixel; it renders as a partial line even "
                  f"where it is a grid multiple", "advisory")


# ------------------------------------------------------------- scale check

def check_scale(rows: List[dict], args, findings: List[dict]) -> None:
    scale = args.scale_file if args.scale_file is not None else args.scale
    if not scale:
        return
    for r in rows:
        if not r["resolvable"] or r["primary"] is None:
            continue
        px = r["primary"]
        hit = min((s for s in scale), key=lambda s: abs(s - px)) if scale \
            else None
        on_scale = hit is not None and abs(hit - px) <= args.tol_px
        r["in_scale"] = on_scale
        grid = args.grid if args.grid_file is None else args.grid_file
        lo, dist = nearest_grid(px, grid)
        on_grid = dist <= args.tol_px
        if on_grid and not on_scale:
            findings.append({"law": "A2", "name": LAW_NAMES["A2"],
                             "severity": "advisory", "group": r["file"],
                             "token": r["name"],
                             "message": f"{px:g}px is on the {grid:g}px grid "
                                        f"but off the declared scale (nearest "
                                        f"step {hit:g})"})


# --------------------------------------------------------- ordering / jump

def check_family_order(rows: List[dict], args, findings: List[dict]) -> None:
    if args.expect == "none":
        return
    fams: Dict[Tuple[str, str], List[dict]] = {}
    for r in rows:
        if r["orderable"] and r["resolvable"]:
            fams.setdefault((r["file"], r["family"]), []).append(r)
    for (fname, fam), members in sorted(fams.items()):
        members.sort(key=lambda r: (r["suffix"], r["name"]))
        prev: Optional[dict] = None
        for cur in members:
            if prev is not None:
                d = cur["primary"] - prev["primary"]
                if args.expect == "ascending" and d < -args.tol_px:
                    findings.append({
                        "law": "G4", "name": LAW_NAMES["G4"], "severity":
                        "error", "group": fname, "token": cur["name"],
                        "message": f"{cur['name']} ({cur['primary']:g}px) is "
                                   f"smaller than {prev['name']} "
                                   f"({prev['primary']:g}px): a step up in "
                                   f"suffix must not shrink the length"})
                p, c = prev["primary"], cur["primary"]
                if p > args.tol_px and c / p > args.max_ratio:
                    findings.append({
                        "law": "A3", "name": LAW_NAMES["A3"], "severity":
                        "advisory", "group": fname, "token": cur["name"],
                        "message": f"{prev['name']} ({p:g}px) -> {cur['name']} "
                                   f"({c:g}px) leaps {round(c / p, 2)}x, past "
                                   f"--max-ratio {args.max_ratio:g}"})
            prev = cur


# --------------------------------------------------- cross-token advisories

def check_alias_and_magic(rows: List[dict], args,
                          findings: List[dict]) -> None:
    by_px: Dict[float, List[dict]] = {}
    for r in rows:
        if r["resolvable"] and r["kind"] != "reference" and r["primary"] \
                is not None:
            by_px.setdefault(r["primary"], []).append(r)
    for px in sorted(by_px):
        owners = sorted(by_px[px], key=lambda r: (r["file"], r["name"]))
        names = sorted({f"{o['file']}:{o['name']}" for o in owners})
        if len(names) > 1:
            findings.append({
                "law": "A1", "name": LAW_NAMES["A1"], "severity": "advisory",
                "group": owners[0]["file"], "token": owners[0]["name"],
                "message": f"{len(names)} distinct tokens all resolve to "
                           f"{px:g}px ({', '.join(names)}): the vocabulary "
                           f"drifted, the spacing did not"})

    scale = args.scale_file if args.scale_file is not None else args.scale
    if not scale:
        return
    offscale: Dict[float, List[dict]] = {}
    for r in rows:
        if (r["resolvable"] and r["kind"] != "reference"
                and r.get("in_scale") is False and r["primary"] is not None):
            offscale.setdefault(r["primary"], []).append(r)
    for px in sorted(offscale):
        owners = sorted(offscale[px], key=lambda r: (r["file"], r["name"]))
        if len(owners) >= args.magic_count:
            findings.append({
                "law": "A4", "name": LAW_NAMES["A4"], "severity": "advisory",
                "group": owners[0]["file"], "token": owners[0]["name"],
                "message": f"{px:g}px repeats off-scale across {len(owners)} "
                           f"tokens ({', '.join(o['name'] for o in owners)}): "
                           f"a hand-tuned cluster, not a scale step"})


# ------------------------------------------------------------- file loading

def parse_file(path: Path) -> Tuple[List[dict], dict]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputError(f"{path.name} is not readable ({exc.strerror})")
    guard_text(path.name, text)
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise InputError(f"{path.name} is not valid JSON ({exc.msg} "
                         f"line {exc.lineno})")
    if not isinstance(doc, dict) or not isinstance(doc.get("tokens"), list):
        raise InputError(f"{path.name} has no top-level 'tokens' list")
    table: Dict[str, object] = {}
    for tok in doc["tokens"]:
        if isinstance(tok, dict) and isinstance(tok.get("name"), str):
            table[tok["name"].strip().lower()] = unwrap(
                tok.get("value", tok.get("$value")))
    grid_file = doc.get("grid", doc.get("gridPx"))
    scale_file = doc.get("scale")
    root_file = doc.get("rootPx", doc.get("root-px"))
    fam_file = doc.get("families")
    nonneg_file = doc.get("nonNegative", doc.get("non-negative"))
    return doc["tokens"], {
        "grid_file": float(grid_file) if isinstance(grid_file, (int, float))
        and not isinstance(grid_file, bool) and grid_file > 0 else None,
        "scale_file": [float(s) for s in scale_file if isinstance(
            s, (int, float)) and not isinstance(s, bool)]
        if isinstance(scale_file, list) else None,
        "root_file": float(root_file) if isinstance(root_file, (int, float))
        and not isinstance(root_file, bool) and root_file > 0 else None,
        "families_file": fam_file if isinstance(fam_file, list) else None,
        "nonneg_file": nonneg_file if isinstance(nonneg_file, list) else None,
        "name": path.name, "table": table,
    }


def collect_and_load(args) -> Tuple[List[Tuple[List[dict], dict]], dict]:
    named: List[Path] = []
    for raw in args.file:
        p = guard_path("--file", raw)
        if not p.is_file():
            raise InputError(f"--file {p.name} is not a readable file")
        named.append(p)
    walked: List[Path] = []
    for raw in args.root:
        root = guard_path("--root", raw)
        if not root.is_dir():
            raise InputError(f"--root {root.name} is not a directory")
        walked.extend(p for p in sorted(root.rglob("*.json"))
                      if p.is_file() and "__pycache__" not in p.parts)
    paths: List[Path] = []
    for p in named + walked:
        if p not in paths:
            paths.append(p)
    if not paths:
        raise InputError("no token files selected (pass --file and/or --root)")
    docs: List[Tuple[List[dict], dict]] = []
    census = {"files": 0, "tokens": 0}
    for p in paths:
        tokens, info = parse_file(p)
        if not tokens:
            raise InputError(f"{p.name}: 'tokens' is empty")
        census["files"] += 1
        census["tokens"] += len(tokens)
        docs.append((tokens, info))
    return docs, census


# -------------------------------------------------------------------- report

def build_report(docs, args) -> dict:
    findings: List[dict] = []
    rows: List[dict] = []
    modes_counts: Dict[str, int] = {}
    for tokens, info in docs:
        root = info["root_file"] or args.root_px
        resolver = Resolver(info["table"], root)
        local_args = _file_args(args, info)
        for i, tok in enumerate(tokens):
            if not isinstance(tok, dict):
                findings.append({"law": "U1", "name": LAW_NAMES["U1"],
                                 "severity": "error", "group": info["name"],
                                 "token": f"[{i}]",
                                 "message": f"tokens[{i}] is not an object"})
                continue
            f, row = grade_one(tok, i, info["name"], resolver, local_args,
                               info["table"])
            findings.extend(f)
            if row["modes"]:
                for mk in row["modes"]:
                    modes_counts[mk] = modes_counts.get(mk, 0) + 1
            rows.append(row)
        check_scale([r for r in rows if r["file"] == info["name"]],
                    local_args, findings)
        check_family_order([r for r in rows if r["file"] == info["name"]],
                           local_args, findings)
        check_alias_and_magic([r for r in rows if r["file"] == info["name"]],
                              local_args, findings)

    findings.sort(key=lambda f: (f["law"], f["group"], f["token"],
                                 f["message"]))
    by_law = {law: sum(1 for f in findings if f["law"] == law)
              for law in ERROR_LAWS + ADVISORY_LAWS}
    errors = sum(1 for f in findings if f["severity"] == "error")
    advisories = len(findings) - errors
    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "version": VERSION,
        "sources": SOURCES,
        "knobs": {"grid": args.grid, "root_px": args.root_px,
                  "tol_px": args.tol_px, "max_ratio": args.max_ratio,
                  "magic_count": args.magic_count, "density": args.density,
                  "modes": list(args.modes), "expect": args.expect,
                  "scale": args.scale, "families": args.families,
                  "nonnegative": args.nonnegative,
                  "strict_advisories": bool(args.strict_advisories)},
        "entries": rows,
        "findings": findings,
        "counts": {
            "files": len(docs),
            "tokens": len(rows),
            "resolvable": sum(1 for r in rows if r["resolvable"]),
            "density_token": sum(1 for r in rows if r["modes"]),
            "modes_seen": dict(sorted(modes_counts.items())),
            "off_grid": by_law["G1"],
            "errors": errors,
            "advisories": advisories,
            "by_law": by_law,
        },
        "ok": errors == 0 and not (args.strict_advisories and advisories),
    }


def _file_args(args, info: dict):
    """A file's own grid/scale/families/nonNegative keys override the CLI
    default for its tokens, without mutating the shared namespace."""
    import copy
    fa = copy.copy(args)
    if info.get("grid_file") is not None:
        fa.grid = info["grid_file"]
    fa.grid_file = info.get("grid_file")
    fa.scale_file = info.get("scale_file")
    if info.get("families_file") is not None:
        fa.families = info["families_file"]
    if info.get("nonneg_file") is not None:
        fa.nonnegative = info["nonneg_file"]
    return fa


def render_md(rep: dict) -> str:
    c, k = rep["counts"], rep["knobs"]
    scale_txt = (",".join(f"{s:g}" for s in k["scale"]) if k["scale"]
                 else "none declared")
    fam_txt = ",".join(k["families"]) or "any"
    lines = [
        "# Spacing token map — grid, references, density modes and order",
        "",
        f"Schema `{rep['schema']}` · tool `{rep['tool']}` v{rep['version']}",
        "",
        f"- files: **{c['files']}** · tokens: **{c['tokens']}** "
        f"(resolvable {c['resolvable']}, density-mapped "
        f"{c['density_token']})",
        f"- grid: **{k['grid']:g}px** · root {k['root_px']:g}px · tolerance "
        f"{k['tol_px']:g}px · max step ratio {k['max_ratio']:g} · magic count "
        f"{k['magic_count']} · density '{k['density']}' modes "
        f"{'/'.join(k['modes'])}",
        f"- scale: {scale_txt} · families {fam_txt} · order expect "
        f"'{k['expect']}'",
        f"- errors: **{c['errors']}** · advisories: **{c['advisories']}**",
        "",
        "## Tokens",
        "",
        "| file | token | family | suffix | px | kind | modes | scale? |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rep["entries"]:
        px = "—" if r["primary"] is None else f"{r['primary']:g}"
        suf = "—" if r["suffix"] is None else str(r["suffix"])
        md = "—" if not r["modes"] else ", ".join(
            f"{mk}:{(str(v) if v is not None else 'U1')}"
            for mk, v in sorted(r["modes"].items()))
        isc = {True: "on", False: "off", None: "—"}[r.get("in_scale")]
        lines.append(f"| {r['file']} | {r['name']} | {r['family'] or '—'} "
                     f"| {suf} | {px} | {r['kind']} | {md} | {isc} |")
    lines += ["", "## Findings", ""]
    if not rep["findings"]:
        lines.append("No findings.")
    else:
        lines.append("| law | severity | file | token | message |")
        lines.append("|---|---|---|---|---|")
        for f in rep["findings"]:
            lines.append(f"| {f['law']} {f['name']} | {f['severity']} "
                         f"| {f['group']} | {f['token']} | {f['message']} |")
    lines += ["", "## Law census", "", "| law | hits |", "|---|---|"]
    for law in ERROR_LAWS + ADVISORY_LAWS:
        lines.append(f"| {law} {LAW_NAMES[law]} | {c['by_law'][law]} |")
    lines += ["", "## Not audited (disclosed)", "",
              "- **CSS declarations.** W354's spacing_scale_audit_cli.py owns "
              "measuring margin/padding/gap in .css/.html; this grades the "
              "token map those declarations consume, not the sheet.",
              "- **What a token is used for.** A map has no cascade and no "
              "element; whether `space-150` becomes a real 15px gap is the "
              "emitter's contract (W323/W367), not this file's.",
              "- **% and em.** Both resolve against a context a token map does "
              "not carry, so they are U1 here — assuming root-relative would "
              "certify a length never measured.",
              "- **Tap-target size.** WCAG 2.2 SC 2.5.8 (24 CSS px) is about "
              "interactive targets, not token multiples; no law here claims an "
              "SC number or a target-size guarantee.",
              "- **Naming convention.** The ordering law trusts the trailing "
              "integer as the intended step; two families that disagree on "
              "that convention are A5, not G4.",
              ""]
    return "\n".join(lines)


def atomic_write(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


# --------------------------------------------------------------------- CLI

def _floats(raw: Optional[str]) -> Optional[List[float]]:
    if raw is None:
        return None
    out = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if not NUM_RE.match(part):
            raise InputError(f"{part!r} is not a number")
        out.append(float(part))
    return out or None


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=TOOL,
        description="Audit a JSON spacing token map for grid multiples, "
                    "reference resolution, density modes and scale order "
                    "(offline, stdlib).")
    ap.add_argument("--file", action="append", default=[],
                    help="a token map to grade; no 'tokens' list is rc 2")
    ap.add_argument("--root", action="append", default=[],
                    help="tree to walk for *.json token maps")
    ap.add_argument("--grid", type=float, default=4.0,
                    help="grid step in px (default 4 = Tailwind --spacing)")
    ap.add_argument("--root-px", type=float, default=16.0, dest="root_px",
                    help="1rem in px (default 16)")
    ap.add_argument("--tol-px", type=float, default=0.01, dest="tol_px",
                    help="grid/scale match tolerance (default 0.01)")
    ap.add_argument("--max-ratio", type=float, default=4.0, dest="max_ratio",
                    help="A3 advisory bound on adjacent-step growth "
                         "(default 4)")
    ap.add_argument("--magic-count", type=int, default=3, dest="magic_count",
                    help="A4 repeats of an off-scale literal (default 3)")
    ap.add_argument("--density", default="comfortable",
                    help="mode used as the ordering primary (default "
                         "comfortable)")
    ap.add_argument("--modes", default=",".join(DEFAULT_MODES),
                    help="comma list of density mode keys, in order")
    ap.add_argument("--expect", choices=("ascending", "none"),
                    default="ascending",
                    help="G4 ordering convention (default ascending; "
                         "'none' disables)")
    ap.add_argument("--scale", default=None,
                    help="comma list of allowed px steps (enables A2/A4)")
    ap.add_argument("--families", default=None,
                    help="comma list of families to order/scale (else any)")
    ap.add_argument("--nonnegative", default=None,
                    help="comma list of families that must be >= 0")
    ap.add_argument("--strict-advisories", action="store_true",
                    dest="strict_advisories")
    ap.add_argument("--explain", choices=sorted(LAW_NAMES), metavar="LAW",
                    help="print one law's rationale and exit 0")
    ap.add_argument("--json-out", default=None, dest="json_out")
    ap.add_argument("--md-out", default=None, dest="md_out")
    ap.add_argument("--quiet", action="store_true")
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.explain:
        print(f"{args.explain} {LAW_NAMES[args.explain]}")
        print(EXPLAIN.get(args.explain, "rationale recorded in the header only"))
        return 0
    try:
        if args.grid <= 0:
            raise InputError("--grid must be positive")
        if args.root_px <= 0:
            raise InputError("--root-px must be positive")
        if args.tol_px < 0:
            raise InputError("--tol-px must be non-negative")
        if args.max_ratio < 1:
            raise InputError("--max-ratio must be at least 1")
        if args.magic_count < 2:
            raise InputError("--magic-count must be at least 2")
        args.modes = [m.strip().lower() for m in args.modes.split(",")
                      if m.strip()]
        if not args.modes:
            raise InputError("--modes must name at least one mode")
        if args.density.strip().lower() not in args.modes:
            raise InputError(
                f"--density {args.density!r} is not one of --modes")
        args.density = args.density.strip().lower()
        args.scale = _floats(args.scale)
        args.families = ([f.strip().lower() for f in args.families.split(",")
                          if f.strip()] if args.families else [])
        args.nonnegative = ([f.strip().lower()
                             for f in args.nonnegative.split(",")
                             if f.strip()] if args.nonnegative else [])
        # output paths are boundary-checked before any file is read or graded
        json_out = guard_path("--json-out", args.json_out) if args.json_out \
            else None
        md_out = guard_path("--md-out", args.md_out) if args.md_out else None
        docs, _ = collect_and_load(args)
        rep = build_report(docs, args)
    except Boundary as exc:
        print(f"{TOOL}: boundary law: {exc}", file=sys.stderr)
        return 3
    except InputError as exc:
        print(f"{TOOL}: input law: {exc}", file=sys.stderr)
        return 2

    if json_out is not None:
        atomic_write(json_out, json.dumps(rep, indent=2, sort_keys=True) + "\n")
    if md_out is not None:
        atomic_write(md_out, render_md(rep))
    if not args.quiet:
        print(render_md(rep))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
