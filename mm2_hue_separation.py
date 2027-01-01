#!/usr/bin/env python3
"""mm2_hue_separation.py — Wave 558 (mm2, 2027-01-01): chart SERIES HUE
separation — pure-stdlib colour-distance helper verifying the HUE channel
of a categorical palette stays a working identity channel for readers.
Offline, read-only, NO CLOCK, byte-deterministic.

Schema ``l3-portfolio/mm2-hue-separation/v1``.

WHAT THE TASK ASKS
------------------
"Verify chart series hues remain distinct for readers."  A benchmark
chart with six lines encodes series identity in THREE channels (hue,
lightness, dash/marker — docs/chart-palette-a11y.md rule 1).  The hue
channel is the one readers name in the legend ("the blue line"), the one
a printed figure at 8 cm still carries, and the one a palette builder
silently corrupts when an index shifts.  This module grades HUE ALONE,
as its own channel, which is a different question from every sibling.

COLLISION MAP (read in source 2027-01-01 before writing a line)
---------------------------------------------------------------
  mm2_chart_palette_ok.py (W555)  normal-vision PAIR collapse in OKLCh:
      E1 needs total dE < JND; E2 (twin) needs hue <= 15 deg AND
      |dL| <= 0.08 AND |dC| <= 0.08; A2 fires only when >= 3 chromatic
      hues ALL live inside one 60 deg arc.  It never measures a pair's
      hue gap when lightness is far apart (a 9 deg gap at dL 0.18 reads
      clean there), never clusters the wheel, never reports capacity or
      dead arcs, never reads series NAMES.
  chart_color_cvd_chk.py / tools/cvd_palette_chk.py  simulated
      dichromat dE under Machado — the CVD axis, adjacent-only there.
  tools/svg_legend_contrast_audit.py (W445)  RENDERED legend geometry,
      swatch-vs-panel luminance; never palette hue angles.
  tools/palette_luma_cli.py / wcag_palette_contrast_cli.py  token
      luminance windows and fg/bg ratios; no hue at all.
Unowned, shipped here: the per-pair HUE-CHANNEL floor at any lightness
distance (HS1/HS2), the circular CLUSTERING + hue-capacity census, the
DEAD-ARC law (HS3), the NAME-vs-HUE family law enforcing docs rule 4's
fixed series->hue order (HS4), and the hue-identity OVERFLOW count
(HS5).  A pair W555 acquits on lightness and a CVD tool acquits on
simulation can still be an HS2 finding here: the hue NAMED in the
legend is not distinguishable.

Colour maths is NOT re-derived: ``oklch``, ``hue_gap``, ``HUE_FLOOR_C``
come from ``mm2_chart_palette_ok`` (itself the sole OKLab implementer),
``parse_hex`` / ``parse_palette`` / ``PaletteQAError`` come from
``palette_contrast_qa`` — the one-source-of-truth pattern W555 already follows.

Thresholds are measured, not guessed (this wave's probe):
  committed dark palette red 27.0 deg vs coral 34.1  -> gap 7.1
  Okabe-Ito    sky 236.2 vs navy 244.1               -> gap 7.8
  off-brand blues #66a3e0 vs #5b9bd5                 -> gap 2.2
  #58a6ff 253.3 vs #0072b2 244.1                     -> gap 9.3, dL 0.18
                                                     (W555 CLEAN — HS2 here)
  3 deg is the level at which two hexes share one XKCD/normalised colour
  name under any naming scheme (Heer & Stone's name-distance argument,
  Colorgorical, Gramazio et al., IEEE TVCG 2017,
  https://gramaz.io/colorgorical/): hue <= 3 deg is not two hues.

LAWS  ("chromatic" = OKLCh C >= HUE_FLOOR_C = 0.03, the sibling floor;
"pair" = unordered 2-subset of chromatic series)
  HS1_identical_hue      ERROR   chromatic pair with hue gap <= SAME_HUE_DEG
        (3.0): the hue channel is a no-op — the two series can never be
        told apart by colour NAME, at any lightness.
  HS2_hue_gap_below_floor  WARN  chromatic pair with 3 deg < gap <
        MIN_HUE_GAP (15.0, the sibling's own twin-family radius): the hue
        channel cannot carry series identity; separation (if any) rides
        on lightness or markers, and the message says which.
  HS3_dead_arc           WARN    >= 3 chromatic series whose largest
        empty arc on the wheel exceeds DEAD_ARC_DEG (120): the palette
        crowds one side of the wheel while most of it is unused —
        the crowding HS1/HS2 convict and the spread that would cure it,
        in one finding.
  HS4_name_hue_mismatch  WARN    a series whose NAME contains colour
        words (token-exact, casefold) that no listed family arc contains
        its actual hue — e.g. "blue" at 27 deg.  Achromatic members
        (C < HUE_FLOOR_C) never fire: their hue angle is meaningless.
        This is the index-shift bug docs rule 4 ("fixed series->hue
        order across the site") was written for; no auditor checks it.
  HS5_series_overflow    WARN    more than MAX_HUE_IDENTITIES (8)
        series: past the documented Okabe-Ito ceiling (8 hues incl.
        black; safe colour-alone clique on the committed set is 3-5)
        hue is exhausted as an identity channel — dash/marker/facet is
        mandatory per docs rule 1.
Census (no finding): sorted hue table, per-series nearest hue neighbour,
15 deg circular cluster count = hue capacity, dead-arc value.

Input shapes: any ``parse_palette`` shape (list of hex, name->hex map,
``{"series": [...]}`` docs), plus ``{"palette": {...}}`` /
``{"colors": [...]}`` envelope keys, and ``--palette`` inline CSV.

Exit codes: 0 pass (warnings allowed) · 1 errors · 2 usage / bad input
(a PaletteQAError is an INPUT fault, never a verdict).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from mm2_chart_palette_ok import HUE_FLOOR_C, hue_gap, oklch
from palette_contrast_qa import (PaletteQAError, parse_hex, parse_palette)

SCHEMA = "l3-portfolio/mm2-hue-separation/v1"
VERSION = "1.0.0"

#: Two chromatic hues this close share one colour name; the hue channel
#: is literally duplicated.  Measured level at which distinct hexes read
#: as the same name (probe: #66a3e0 x #5b9bd5 = 2.2 deg).
SAME_HUE_DEG = 3.0

#: Per-pair hue floor for the hue channel to carry series identity.  The
#: sibling's twin-family radius (TWIN_HUE_DEG = 15) measured two ways —
#: below it, two swatches are one family even when lightness separates
#: them (#58a6ff x #0072b2: gap 9.3, dL 0.18, clean under W555).
MIN_HUE_GAP = 15.0

#: A categorical wheel should be used.  >= 3 chromatic hues leaving an
#: arc this empty means crowding somewhere else while most of the wheel
#: is unused (committed palette max arc 66 deg, Okabe-Ito max arc 85 —
#: both well clear).
DEAD_ARC_DEG = 120.0

#: Documented ceiling for hue-as-sole-identity: Okabe & Ito's universal
#: design set is 8 members incl. black (docs/chart-palette-a11y.md s.4);
#: past it the palette is recycling families (W476 note: slots past 5
#: repeat the blue/vermilion/purple families).
MAX_HUE_IDENTITIES = 8

#: Envelope keys tried before the bare parse_palette shapes, so a
#: builder's {"palette": {...}} / {"colors": [...]} document feeds in
#: directly.
ENVELOPE_KEYS = ("palette", "colors", "series", "entries")

MAX_FILE_BYTES = 1 * 1024 * 1024

ERROR = "error"
WARN = "warning"

#: Circular hue arcs per colour word, degrees, start inclusive / span
#: clockwise.  Overlaps are deliberate: HS4 is disjunctive — a name
#: matches if its hue sits in the arc of AT LEAST ONE colour token in
#: the name, so "bluish green" (165 deg) passes on "green", "sky blue"
#: (236 deg) on both.  Arcs calibrated against the two reference
#: palettes: red 27/coral 34/orange 77/amber 80 (name d29922 sits at
#: 79.9)/yellow 105/green 146/blu-green 165/cyan 202/sky 236/blue
#: 253/navy 244 (name "blue")/purple 302/reddish-purple 346/pink 350.
HUE_FAMILIES: Dict[str, Tuple[float, float]] = {
    "red": (345.0, 45.0),          # 345 -> 30 (committed #f85149 at 27.0)
    "coral": (15.0, 30.0),         # 15 -> 45
    "vermilion": (15.0, 40.0),
    "vermillion": (15.0, 40.0),
    "orange": (30.0, 50.0),        # 30 -> 80
    "amber": (45.0, 50.0),         # 45 -> 95
    "yellow": (80.0, 30.0),        # 80 -> 110
    "green": (95.0, 80.0),         # 95 -> 175
    "teal": (160.0, 45.0),         # 160 -> 205
    "cyan": (175.0, 40.0),         # 175 -> 215
    "azure": (195.0, 45.0),
    "sky": (195.0, 65.0),          # 195 -> 260
    "blue": (205.0, 60.0),         # 205 -> 265
    "navy": (220.0, 50.0),
    "indigo": (255.0, 40.0),
    "violet": (270.0, 45.0),
    "purple": (265.0, 90.0),       # 265 -> 355 (reddish-purple 346 lives here)
    "magenta": (300.0, 40.0),
    "pink": (320.0, 30.0),         # 320 -> 350
    "rose": (330.0, 30.0),
    "magenta_": (0.0, 0.0),        # placeholder never matched (no token)
}
del HUE_FAMILIES["magenta_"]

#: Tokens in a series name that denote a colour family.  Matching is
#: EXACT token membership after casefold + split on non-letters, so
#: "series_02", "brand-primary" or "greendream" never trigger HS4.
_NAME_SPLIT_RE = re.compile(r"[^a-z]+")


# ---------------------------------------------------------------------------
# geometry helpers (imported maths; no colour science re-derived)
# ---------------------------------------------------------------------------

def hue_of(hex_color: str) -> float:
    """Hex -> OKLCh hue angle, degrees in [0, 360)."""
    return oklch(parse_hex(hex_color))[2]


def chroma_of(hex_color: str) -> float:
    """Hex -> OKLCh chroma (0..~0.33 in sRGB gamut)."""
    return oklch(parse_hex(hex_color))[1]


def is_chromatic(hex_color: str, floor: float = HUE_FLOOR_C) -> bool:
    """True when the hue angle is meaningful (C >= sibling floor 0.03)."""
    return chroma_of(hex_color) >= floor


def family_arc(word: str) -> Optional[Tuple[float, float]]:
    """Arc (start, span) for a colour word, or None if unknown."""
    return HUE_FAMILIES.get(word)


def in_arc(hue: float, arc: Tuple[float, float]) -> bool:
    """Circular membership: hue within start..start+span clockwise."""
    start, span = arc
    return hue_gap(hue, (start + span / 2.0) % 360.0) <= span / 2.0 + 1e-9


def name_tokens(name: str) -> List[str]:
    """Casefold, split on non-letters — 'Sky-Blue_02' -> [sky, blue]."""
    return [t for t in _NAME_SPLIT_RE.split(name.casefold()) if t]


def color_words(name: str) -> List[str]:
    """Colour-family tokens present in a series name, deduped in order."""
    out: List[str] = []
    for tok in name_tokens(name):
        if tok in HUE_FAMILIES and tok not in out:
            out.append(tok)
    return out


def nearest_hue_neighbours(
        hues: Sequence[Tuple[str, float]]) -> List[Dict[str, Any]]:
    """Per series: nearest OTHER hue and the gap.  hues = [(name, deg)].

    Deterministic: ties broken by partner name then input index.
    Returns [] for < 2 series.
    """
    out: List[Dict[str, Any]] = []
    for i, (name, h) in enumerate(hues):
        best: Optional[Tuple[float, str]] = None
        for j, (other, oh) in enumerate(hues):
            if j == i:
                continue
            g = hue_gap(h, oh)
            if best is None or (g, other) < (best[0], best[1]):
                best = (g, other)
        out.append({"name": name,
                    "hue": round(h, 2),
                    "nearest": best[1] if best else None,
                    "gap": round(best[0], 2) if best else None})
    return out


def hue_clusters(hues: Sequence[float], floor: float = MIN_HUE_GAP) -> int:
    """Circular single-linkage cluster count at separation ``floor``.

    Two hues join a cluster when their gap <= floor; the wheel is a
    circle, so the wrap pair (last, first) can merge end clusters.
    Sorted input-free; deterministic regardless of input order.
    """
    hs = sorted(h % 360.0 for h in hues)
    n = len(hs)
    if n == 0:
        return 0
    if n == 1:
        return 1
    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int) -> None:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[max(ri, rj)] = min(ri, rj)

    for i in range(n - 1):
        if hs[i + 1] - hs[i] <= floor:
            union(i, i + 1)
    if n >= 2 and (360.0 - hs[-1] + hs[0]) <= floor:
        union(0, n - 1)
    return len({find(i) for i in range(n)})


def largest_empty_arc(hues: Sequence[float]) -> Optional[float]:
    """Biggest gap on the wheel between consecutive hues (None if < 2).

    A single hue leaves the whole wheel empty of NEIGHBOURS, which is a
    different fact (HS5/A5 territory), so the census reports None.
    """
    hs = sorted(h % 360.0 for h in hues)
    if len(hs) < 2:
        return None
    worst = 360.0 - hs[-1] + hs[0]
    for i in range(len(hs) - 1):
        worst = max(worst, hs[i + 1] - hs[i])
    return round(worst, 2)


# ---------------------------------------------------------------------------
# entries normalisation
# ---------------------------------------------------------------------------

def _entries(value: Any) -> List[Tuple[str, str]]:
    """Any accepted document shape -> ordered [(name, hex), ...].

    parse_palette already understands a list, a name->hex map and a
    {"series": [...]} document.  The only shapes it would misread are
    dicts carrying a different envelope key ({"palette": [...]}), where
    the key itself becomes a bogus series name — those get unwrapped.
    """
    payload = value
    if isinstance(value, dict) and "series" not in value:
        for key in ENVELOPE_KEYS:
            if key in value:
                payload = value[key]
                break
    return [(name, hexc) for name, hexc, _rgb in parse_palette(payload)]


# ---------------------------------------------------------------------------
# the five laws
# ---------------------------------------------------------------------------

def _finding(code: str, severity: str, message: str,
             series: List[str], detail: Dict[str, Any]) -> Dict[str, Any]:
    return {"code": code, "severity": severity, "message": message,
            "series": series, "detail": detail}


def separation_findings(
        entries: Sequence[Tuple[str, str]]) -> List[Dict[str, Any]]:
    """Pure law pass over [(name, hex-normalised), ...]."""
    findings: List[Dict[str, Any]] = []
    # chromatic members as (name, hue, L) — L rides along so HS2's
    # channel message measures dL without a second lookup per pair.
    chrom: List[Tuple[str, float, float]] = []
    for name, hexc in entries:
        L, C, h = oklch(parse_hex(hexc))
        if C >= HUE_FLOOR_C:
            chrom.append((name, h, L))

    # HS1 / HS2 — per-pair hue-channel floor (any lightness distance).
    for i in range(len(chrom)):
        for j in range(i + 1, len(chrom)):
            (na, ha, La), (nb, hb, Lb) = chrom[i], chrom[j]
            gap = hue_gap(ha, hb)
            pair = sorted([na, nb])
            if gap <= SAME_HUE_DEG:
                findings.append(_finding(
                    "HS1_identical_hue", ERROR,
                    "series %s and %s sit %.1f deg apart in OKLCh hue "
                    "(<= %.1f): the hue channel is a duplicate, readers "
                    "cannot name these two series apart at any lightness"
                    % (na, nb, gap, SAME_HUE_DEG),
                    pair, {"gap": round(gap, 2),
                           "hues": [round(ha, 2), round(hb, 2)]}))
            elif gap < MIN_HUE_GAP:
                dl = abs(La - Lb)
                channel = ("lightness (dL %.2f) may still separate them — "
                           "see mm2_chart_palette_ok A1 for greyscale "
                           "survival" % dl if dl >= 0.08 else
                           "no channel separates them well — run "
                           "mm2_chart_palette_ok for the collapse verdict")
                findings.append(_finding(
                    "HS2_hue_gap_below_floor", WARN,
                    "series %s and %s are hue family neighbours "
                    "(%.1f deg < %.1f floor): the legend cannot rely on "
                    "colour name; %s"
                    % (na, nb, gap, MIN_HUE_GAP, channel),
                    pair, {"gap": round(gap, 2),
                           "hues": [round(ha, 2), round(hb, 2)]}))

    # HS3 — dead arc: crowding while the wheel is mostly unused.
    if len(chrom) >= 3:
        dead = largest_empty_arc([h for _, h, _ in chrom])
        if dead is not None and dead > DEAD_ARC_DEG:
            findings.append(_finding(
                "HS3_dead_arc", WARN,
                "largest empty arc %.0f deg (> %.0f): the palette crowds "
                "one side of the hue wheel and leaves most of it unused — "
                "spread hues before adding series"
                % (dead, DEAD_ARC_DEG),
                sorted(n for n, _, _ in chrom),
                {"dead_arc": dead, "chromatic": len(chrom)}))

    # HS4 — name/hue family mismatch (docs rule 4 index-shift).
    for name, hexc in entries:
        words = color_words(name)
        if not words:
            continue
        h = hue_of(hexc)
        if not is_chromatic(hexc):
            continue
        if not any(in_arc(h, HUE_FAMILIES[w]) for w in words):
            findings.append(_finding(
                "HS4_name_hue_mismatch", WARN,
                "series %r sits at hue %.0f deg, outside every family its "
                "colour words %s claim — legend names will not match the "
                "lines (docs rule 4: fixed series->hue order)"
                % (name, h, "/".join(words)),
                [name], {"hue": round(h, 2), "words": words}))

    # HS5 — hue identities exhausted.
    if len(entries) > MAX_HUE_IDENTITIES:
        findings.append(_finding(
            "HS5_series_overflow", WARN,
            "%d series exceeds the %d documented hue identities "
            "(Okabe-Ito ceiling): past this the palette recycles families "
            "— dash/marker/facet is mandatory (docs rule 1)"
            % (len(entries), MAX_HUE_IDENTITIES),
            [n for n, _ in entries][:1] if entries else [],
            {"n_series": len(entries)}))

    order = {ERROR: 0, WARN: 1}
    findings.sort(key=lambda f: (order[f["severity"]], f["code"], f["series"]))
    return findings


# ---------------------------------------------------------------------------
# reporting
# ---------------------------------------------------------------------------

def _r(x: float, nd: int = 2) -> float:
    return round(x, nd)


def separation_report(value: Any, *, source: str = "<inline>"
                      ) -> Dict[str, Any]:
    """One palette document -> full census + verdict (raises on bad input)."""
    entries = _entries(value)
    table = []
    for name, hexc in entries:
        L, C, h = oklch(parse_hex(hexc))
        table.append({"name": name, "hex": hexc, "hue": _r(h),
                      "chroma": _r(C, 4), "lightness": _r(L),
                      "chromatic": C >= HUE_FLOOR_C})
    hues = [(r["name"], hue_of(r["hex"])) for r in table if r["chromatic"]]
    findings = separation_findings(entries)
    counts = {"error": 0, "warning": 0}
    by_code: Dict[str, int] = {}
    for f in findings:
        counts[f["severity"]] += 1
        by_code[f["code"]] = by_code.get(f["code"], 0) + 1
    return {
        "schema": SCHEMA,
        "source": source,
        "n_series": len(table),
        "n_chromatic": len(hues),
        "series": table,
        "nearest": nearest_hue_neighbours(hues),
        "hue_capacity": hue_clusters([h for _, h in hues]),
        "largest_empty_arc": largest_empty_arc([h for _, h in hues]),
        "findings": findings,
        "counts": counts,
        "codes": by_code,
        "policy": {"same_hue_deg": SAME_HUE_DEG,
                   "min_hue_gap": MIN_HUE_GAP,
                   "dead_arc_deg": DEAD_ARC_DEG,
                   "chroma_floor": HUE_FLOOR_C,
                   "max_hue_identities": MAX_HUE_IDENTITIES},
        "ok": not any(f["severity"] == ERROR for f in findings),
    }


def format_report(rep: Dict[str, Any]) -> str:
    """Human block; no clock, stable across runs."""
    lines = ["== mm2 hue separation: %s ==" % rep["source"],
             "%d series (%d chromatic) · hue capacity %d · dead arc %s"
             % (rep["n_series"], rep["n_chromatic"], rep["hue_capacity"],
                ("%s deg" % rep["largest_empty_arc"])
                if rep["largest_empty_arc"] is not None else "n/a")]
    for f in rep["findings"]:
        lines.append("  [%s] %s: %s" % (f["severity"].upper(), f["code"],
                                        f["message"]))
    lines.append("verdict: %s (%d error / %d warning)"
                 % ("PASS" if rep["ok"] else "FAIL",
                    rep["counts"]["error"], rep["counts"]["warning"]))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# files / JSON docs
# ---------------------------------------------------------------------------

def audit_files(paths: Iterable[Path]) -> List[Dict[str, Any]]:
    """Audit each file; unreadable/bad JSON becomes an input fault upstream."""
    out = []
    for p in paths:
        text = p.read_bytes()
        if len(text) > MAX_FILE_BYTES:
            raise PaletteQAError("%s exceeds %d bytes"
                                 % (p, MAX_FILE_BYTES))
        doc = json.loads(text.decode("utf-8", errors="replace"))
        out.append(separation_report(doc, source=str(p)))
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="mm2_hue_separation",
        description="Chart series HUE separation audit (mm2, W558).")
    ap.add_argument("--file", action="append", default=[],
                    help="palette JSON file (repeatable)")
    ap.add_argument("--palette", action="append", default=[],
                    help="inline palette: comma-separated hexes "
                         "(names series_NN); repeatable")
    ap.add_argument("--json", action="store_true", help="machine output")
    ap.add_argument("--quiet", action="store_true",
                    help="verdict line only")
    args = ap.parse_args(argv)

    reps: List[Dict[str, Any]] = []
    try:
        for raw in args.palette:
            hexes = [t.strip() for t in raw.split(",") if t.strip()]
            reps.append(separation_report(hexes, source="--palette"))
        for f in args.file:
            reps.extend(audit_files([Path(f)]))
    except (PaletteQAError, json.JSONDecodeError, OSError, ValueError) as exc:
        sys.stderr.write("input fault: %s\n" % exc)
        return 2
    if not reps:
        sys.stderr.write("no input: pass --file and/or --palette\n")
        return 2

    if args.json:
        print(json.dumps(reps if len(reps) > 1 else reps[0], indent=2,
                         sort_keys=True))
    elif args.quiet:
        for rep in reps:
            print("%s: %s (%d error, %d warning)"
                  % (rep["source"], "PASS" if rep["ok"] else "FAIL",
                     rep["counts"]["error"], rep["counts"]["warning"]))
    else:
        print("\n\n".join(format_report(r) for r in reps))
    return 0 if all(r["ok"] for r in reps) else 1


if __name__ == "__main__":
    sys.exit(main())
