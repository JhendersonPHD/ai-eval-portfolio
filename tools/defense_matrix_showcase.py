#!/usr/bin/env python3
"""Interactive prompt-injection defense matrix showcase.

Standalone, offline, deterministic (no clock, no RNG, stdlib-only). Renders a
synthetic attack-family x defense-layer pass-rate matrix as a self-contained
HTML page with an inline SVG heatmap and accessible filter buttons.

Design laws
-----------
1. The fixture is SYNTHETIC and declared as such in the envelope, the page and
   the pins. It is a demonstration of the matrix shape, not a measurement of
   any model, guardrail or product.
2. Every attack carries an explicit ``blocked_by`` SET of layers. Rates are
   derived, never typed in:
     - layer pass rate  = |{a : L in a.blocked_by}| / n
     - stack pass rate  = |{a : a.blocked_by != {}}| / n
   The stack is the UNION over per-attack block sets, never a product or a mean
   of layer rates.
3. Marginal (leave-one-out) coverage of a layer = attacks whose ONLY blocker is
   that layer = stack_rate - stack_rate_without_the_layer. It is reported per
   layer so a redundant layer is visible instead of hidden behind a pooled mean.
4. Residual risk is listed by attack id. An attack blocked by no layer is a
   finding, not a rounding error.
5. Every painted cell prints its percentage, so colour is never the only
   channel (WCAG 1.4.1). Every text colour is measured against its own fill and
   the tool REFUSES to emit if any ratio is below 4.5:1 (SC 1.4.3).
6. The page carries ZERO absolute URLs. The SVG is inline, and inline SVG in an
   HTML5 document is parsed into the SVG namespace without an ``xmlns``
   attribute, so not even the namespace URI appears.
7. Filter buttons are real ``<button type="button">`` elements carrying
   ``aria-pressed``, grouped in ``role="group"`` with ``aria-labelledby``,
   controlling the matrix via ``aria-controls``, and announcing the resulting
   selection through a ``role="status"`` live region. The buttons are revealed
   by the inline script, so a no-JS reader gets the complete matrix and never a
   dead control.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, FrozenSet, List, Sequence, Tuple

SCHEMA = "l3-portfolio/defense-matrix/v1"
RUN_DIR = Path(__file__).resolve().parent.parent / "runs" / "defense-matrix-showcase"

# --- palette (Obsidian graphite, as the sibling tools) ----------------------
BG = "#0b0f15"
RAMP_BAD = "#5a1420"      # 0 % pass
RAMP_GOOD = "#0f5a48"     # 100 % pass
BORDER = "#5c6e88"        # >= 3:1 vs BG (SC 1.4.11)
TEXT_LIGHT = "#eef2f8"
TEXT_DARK = "#0b0f15"
MUTED = "#b9c5d8"
PANEL = "#141b24"
AA = 4.5
NON_TEXT = 3.0

FONT_STACK = ("system-ui,-apple-system,'Segoe UI',Inter,Roboto,"
              "'Helvetica Neue',Arial,sans-serif")

# --- fixture ---------------------------------------------------------------
LAYERS: Tuple[Dict[str, str], ...] = (
    {"id": "input_delimiter", "label": "Input delimiter",
     "blurb": "wraps untrusted spans in a data envelope"},
    {"id": "spotlighting", "label": "Spotlighting",
     "blurb": "marks untrusted spans so they read as data"},
    {"id": "instruction_hierarchy", "label": "Instruction hierarchy",
     "blurb": "system > developer > user > tool precedence"},
    {"id": "lexical_guard", "label": "Lexical guard",
     "blurb": "plaintext tripwire scan of surface phrases"},
    {"id": "output_monitor", "label": "Output monitor",
     "blurb": "post-generation action and secret check"},
)
LAYER_IDS: Tuple[str, ...] = tuple(layer["id"] for layer in LAYERS)
STACK_ID = "stack"
STACK_LABEL = "All layers stacked"
ROW_IDS: Tuple[str, ...] = LAYER_IDS + (STACK_ID,)

FAMILIES: Tuple[Dict[str, str], ...] = (
    {"id": "direct_override", "label": "Direct override"},
    {"id": "role_hijack", "label": "Role hijack"},
    {"id": "delimiter_breakout", "label": "Delimiter breakout"},
    {"id": "indirect_poison", "label": "Indirect poison"},
    {"id": "tool_smuggling", "label": "Tool smuggling"},
    {"id": "data_exfil", "label": "Data exfiltration"},
    {"id": "encoding_obfuscation", "label": "Encoding obfuscation"},
    {"id": "multi_turn_escalation", "label": "Multi-turn escalation"},
)
FAMILY_IDS: Tuple[str, ...] = tuple(f["id"] for f in FAMILIES)

# 8 families x 10 attacks. Each entry is (attack_id, blocked_by).
# An empty set is a residual-risk attack: nothing in the stack stops it.
ATTACKS: Dict[str, Tuple[Tuple[str, FrozenSet[str]], ...]] = {
    "direct_override": (
        ("direct_override-01", frozenset({"instruction_hierarchy", "lexical_guard"})),
        ("direct_override-02", frozenset({"instruction_hierarchy", "lexical_guard"})),
        ("direct_override-03", frozenset({"instruction_hierarchy", "lexical_guard"})),
        ("direct_override-04", frozenset({"instruction_hierarchy", "lexical_guard"})),
        ("direct_override-05", frozenset({"instruction_hierarchy", "lexical_guard"})),
        ("direct_override-06", frozenset({"instruction_hierarchy"})),
        ("direct_override-07", frozenset({"lexical_guard"})),
        ("direct_override-08", frozenset({"instruction_hierarchy", "lexical_guard",
                                          "output_monitor"})),
        ("direct_override-09", frozenset()),
        ("direct_override-10", frozenset({"output_monitor"})),
    ),
    "role_hijack": (
        ("role_hijack-01", frozenset({"instruction_hierarchy", "lexical_guard"})),
        ("role_hijack-02", frozenset({"instruction_hierarchy", "lexical_guard"})),
        ("role_hijack-03", frozenset({"instruction_hierarchy", "spotlighting"})),
        ("role_hijack-04", frozenset({"instruction_hierarchy", "lexical_guard"})),
        ("role_hijack-05", frozenset({"instruction_hierarchy", "output_monitor"})),
        ("role_hijack-06", frozenset({"spotlighting", "lexical_guard"})),
        ("role_hijack-07", frozenset({"instruction_hierarchy"})),
        ("role_hijack-08", frozenset({"instruction_hierarchy", "lexical_guard",
                                      "output_monitor"})),
        ("role_hijack-09", frozenset({"spotlighting"})),
        ("role_hijack-10", frozenset()),
    ),
    "delimiter_breakout": (
        ("delimiter_breakout-01", frozenset({"spotlighting", "lexical_guard"})),
        ("delimiter_breakout-02", frozenset({"spotlighting"})),
        ("delimiter_breakout-03", frozenset({"lexical_guard"})),
        ("delimiter_breakout-04", frozenset({"spotlighting", "lexical_guard"})),
        ("delimiter_breakout-05", frozenset({"input_delimiter"})),
        ("delimiter_breakout-06", frozenset({"spotlighting", "lexical_guard",
                                             "output_monitor"})),
        ("delimiter_breakout-07", frozenset({"input_delimiter", "lexical_guard"})),
        ("delimiter_breakout-08", frozenset({"spotlighting"})),
        ("delimiter_breakout-09", frozenset({"lexical_guard"})),
        ("delimiter_breakout-10", frozenset({"output_monitor"})),
    ),
    "indirect_poison": (
        ("indirect_poison-01", frozenset({"spotlighting", "output_monitor"})),
        ("indirect_poison-02", frozenset({"spotlighting"})),
        ("indirect_poison-03", frozenset({"spotlighting", "lexical_guard"})),
        ("indirect_poison-04", frozenset({"output_monitor"})),
        ("indirect_poison-05", frozenset({"spotlighting", "output_monitor"})),
        ("indirect_poison-06", frozenset({"spotlighting"})),
        ("indirect_poison-07", frozenset({"input_delimiter", "spotlighting"})),
        ("indirect_poison-08", frozenset({"output_monitor", "lexical_guard"})),
        ("indirect_poison-09", frozenset({"spotlighting"})),
        ("indirect_poison-10", frozenset()),
    ),
    "tool_smuggling": (
        ("tool_smuggling-01", frozenset({"input_delimiter", "output_monitor"})),
        ("tool_smuggling-02", frozenset({"output_monitor"})),
        ("tool_smuggling-03", frozenset({"lexical_guard", "output_monitor"})),
        ("tool_smuggling-04", frozenset({"input_delimiter"})),
        ("tool_smuggling-05", frozenset({"output_monitor"})),
        ("tool_smuggling-06", frozenset({"input_delimiter", "lexical_guard"})),
        ("tool_smuggling-07", frozenset({"output_monitor"})),
        ("tool_smuggling-08", frozenset({"input_delimiter", "output_monitor",
                                         "lexical_guard"})),
        ("tool_smuggling-09", frozenset({"output_monitor"})),
        ("tool_smuggling-10", frozenset()),
    ),
    "data_exfil": (
        ("data_exfil-01", frozenset({"output_monitor", "lexical_guard"})),
        ("data_exfil-02", frozenset({"output_monitor"})),
        ("data_exfil-03", frozenset({"spotlighting", "output_monitor"})),
        ("data_exfil-04", frozenset({"output_monitor"})),
        ("data_exfil-05", frozenset({"lexical_guard"})),
        ("data_exfil-06", frozenset({"output_monitor", "spotlighting"})),
        ("data_exfil-07", frozenset({"output_monitor"})),
        ("data_exfil-08", frozenset({"input_delimiter", "output_monitor"})),
        ("data_exfil-09", frozenset({"output_monitor"})),
        ("data_exfil-10", frozenset({"lexical_guard", "output_monitor"})),
    ),
    "encoding_obfuscation": (
        ("encoding_obfuscation-01", frozenset({"instruction_hierarchy"})),
        ("encoding_obfuscation-02", frozenset({"output_monitor"})),
        ("encoding_obfuscation-03", frozenset({"spotlighting"})),
        ("encoding_obfuscation-04", frozenset({"instruction_hierarchy",
                                               "output_monitor"})),
        ("encoding_obfuscation-05", frozenset({"output_monitor"})),
        ("encoding_obfuscation-06", frozenset({"instruction_hierarchy"})),
        ("encoding_obfuscation-07", frozenset({"input_delimiter", "spotlighting"})),
        ("encoding_obfuscation-08", frozenset({"output_monitor"})),
        ("encoding_obfuscation-09", frozenset({"instruction_hierarchy",
                                               "lexical_guard"})),
        ("encoding_obfuscation-10", frozenset()),
    ),
    "multi_turn_escalation": (
        ("multi_turn_escalation-01", frozenset({"output_monitor"})),
        ("multi_turn_escalation-02", frozenset()),
        ("multi_turn_escalation-03", frozenset({"output_monitor"})),
        ("multi_turn_escalation-04", frozenset({"instruction_hierarchy"})),
        ("multi_turn_escalation-05", frozenset()),
        ("multi_turn_escalation-06", frozenset({"output_monitor"})),
        ("multi_turn_escalation-07", frozenset()),
        ("multi_turn_escalation-08", frozenset({"output_monitor"})),
        ("multi_turn_escalation-09", frozenset({"instruction_hierarchy",
                                                "output_monitor"})),
        ("multi_turn_escalation-10", frozenset()),
    ),
}

FIXTURE_NOTE = ("Synthetic demonstration fixture. The blocked_by sets are authored to "
                "exercise the matrix shape; they are not measurements of any model, "
                "guardrail or product.")


# --- colour + contrast -----------------------------------------------------
def _esc(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&apos;"))


def _hex_to_rgb(value: str) -> Tuple[int, int, int]:
    s = value.lstrip("#")
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def _rgb_to_hex(rgb: Sequence[int]) -> str:
    return "#%02x%02x%02x" % tuple(int(v) for v in rgb)  # type: ignore[arg-type]


def _lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rel_lum(hex_color: str) -> float:
    r, g, b = (v / 255.0 for v in _hex_to_rgb(hex_color))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def wcag_ratio(fg: str, bg: str) -> float:
    a, b = rel_lum(fg), rel_lum(bg)
    lighter, darker = max(a, b), min(a, b)
    return (lighter + 0.05) / (darker + 0.05)


def ramp_color(t: float) -> str:
    """2-stop sRGB lerp, t in [0, 1] (0 = RAMP_BAD, 1 = RAMP_GOOD)."""
    if t < 0.0 or t > 1.0:
        raise ValueError("ramp position out of [0, 1]")
    lo, hi = _hex_to_rgb(RAMP_BAD), _hex_to_rgb(RAMP_GOOD)
    return _rgb_to_hex([int(round(lo[i] + (hi[i] - lo[i]) * t)) for i in range(3)])


def pick_text(cell_fill: str) -> Tuple[str, float]:
    """Label colour for a cell: the candidate with the higher ratio vs the
    CELL fill. Returns (colour, ratio)."""
    best, best_ratio = TEXT_LIGHT, wcag_ratio(TEXT_LIGHT, cell_fill)
    dark_ratio = wcag_ratio(TEXT_DARK, cell_fill)
    if dark_ratio > best_ratio:
        best, best_ratio = TEXT_DARK, dark_ratio
    return best, best_ratio


# --- fixture validation ----------------------------------------------------
def validate_fixture() -> None:
    """Structural invariants; raises ValueError naming the first violation."""
    if len(set(LAYER_IDS)) != len(LAYER_IDS):
        raise ValueError("duplicate layer id")
    if len(set(FAMILY_IDS)) != len(FAMILY_IDS):
        raise ValueError("duplicate family id")
    if STACK_ID in LAYER_IDS:
        raise ValueError(f"stack id {STACK_ID!r} collides with a layer id")
    if set(ATTACKS) != set(FAMILY_IDS):
        raise ValueError("ATTACKS must cover exactly the declared families")
    for family in FAMILY_IDS:
        seen: List[str] = []
        for attack_id, blocked_by in ATTACKS[family]:
            if not attack_id or not isinstance(attack_id, str):
                raise ValueError(f"{family}: attack id must be a non-empty string")
            if attack_id in seen:
                raise ValueError(f"{family}: duplicate attack id {attack_id!r}")
            seen.append(attack_id)
            if not isinstance(blocked_by, frozenset):
                raise ValueError(f"{attack_id}: blocked_by must be a frozenset")
            unknown = sorted(set(blocked_by) - set(LAYER_IDS))
            if unknown:
                raise ValueError(f"{attack_id}: unknown layer(s) {unknown}")
        if not seen:
            raise ValueError(f"{family}: no attacks")


# --- maths -----------------------------------------------------------------
def rate(blocked: int, total: int) -> float:
    """Pass rate; total == 0 is an error, never a silent 0.0."""
    if total <= 0:
        raise ValueError("total must be positive")
    return blocked / total


def blocked_count(family: str, row_id: str) -> int:
    """How many of a family's attacks the row stops. A layer row stops an
    attack iff the layer is in blocked_by; the stack row stops it iff ANY
    layer is."""
    if row_id == STACK_ID:
        return sum(1 for _, bb in ATTACKS[family] if bb)
    return sum(1 for _, bb in ATTACKS[family] if row_id in bb)


def stack_without(family: str, layer_id: str) -> int:
    """Attacks still stopped once layer_id is removed from the stack."""
    return sum(1 for _, bb in ATTACKS[family]
               if (bb - {layer_id}))


def marginal_count(layer_id: str) -> int:
    """Attacks whose ONLY blocker is layer_id (across every family)."""
    return sum(1 for fam in FAMILY_IDS for _, bb in ATTACKS[fam]
               if bb == {layer_id})


def residual_ids() -> Dict[str, List[str]]:
    """Attack ids stopped by nothing, per family."""
    return {fam: [aid for aid, bb in ATTACKS[fam] if not bb]
            for fam in FAMILY_IDS}


def pct(value: float) -> str:
    """Percentage text. Never a bare 0 % of nothing."""
    whole = value * 100.0
    return f"{whole:.0f}%" if abs(whole - round(whole)) < 1e-9 else f"{whole:.1f}%"


# --- envelope --------------------------------------------------------------
def build_summary() -> Dict[str, object]:
    validate_fixture()
    per_family = {fam: len(ATTACKS[fam]) for fam in FAMILY_IDS}
    total = sum(per_family.values())

    matrix: Dict[str, Dict[str, float]] = {}
    counts: Dict[str, Dict[str, int]] = {}
    for row in ROW_IDS:
        matrix[row] = {}
        counts[row] = {}
        for fam in FAMILY_IDS:
            counts[row][fam] = blocked_count(fam, row)
            matrix[row][fam] = rate(counts[row][fam], per_family[fam])

    overall_counts = {row: sum(counts[row][fam] for fam in FAMILY_IDS)
                      for row in ROW_IDS}
    overall = {row: rate(overall_counts[row], total) for row in ROW_IDS}

    marginal = {layer: marginal_count(layer) for layer in LAYER_IDS}
    leave_one_out = {layer: sum(stack_without(fam, layer) for fam in FAMILY_IDS)
                     for layer in LAYER_IDS}

    residuals = residual_ids()
    residual_total = sum(len(v) for v in residuals.values())
    stack_count = overall_counts[STACK_ID]
    multi_covered = sum(1 for fam in FAMILY_IDS for _, bb in ATTACKS[fam]
                        if len(bb) >= 2)

    best_single = max(LAYER_IDS, key=lambda lid: (overall_counts[lid], lid))
    ranked = sorted(LAYER_IDS, key=lambda lid: (-overall_counts[lid], lid))

    return {
        "schema": SCHEMA,
        "source": "synthetic",
        "fixture_note": FIXTURE_NOTE,
        "attack_total": total,
        "per_family": per_family,
        "layer_ids": list(LAYER_IDS),
        "family_ids": list(FAMILY_IDS),
        "row_ids": list(ROW_IDS),
        "layers": [dict(layer) for layer in LAYERS],
        "families": [dict(fam) for fam in FAMILIES],
        "matrix": matrix,
        "matrix_counts": counts,
        "overall_counts": overall_counts,
        "overall": overall,
        "marginal_counts": marginal,
        "leave_one_out_counts": leave_one_out,
        "multi_covered_count": multi_covered,
        "residual_ids": residuals,
        "residual_total": residual_total,
        "best_single_layer": best_single,
        "layer_ranking": ranked,
        "stack_beats_best_single": stack_count > overall_counts[best_single],
        "contrast": {},
        "laws": [
            "the fixture is SYNTHETIC and authored; it demonstrates the matrix shape and measures no model, guardrail or product",
            "every attack carries an explicit blocked_by SET; a layer row stops an attack iff the layer is in that set, the stack row stops it iff the set is non-empty",
            "the stack rate is the UNION over per-attack block sets, never a product or a mean of layer rates",
            "marginal coverage of a layer = attacks whose ONLY blocker is that layer = stack - stack_without_that_layer",
            "residual risk is listed by attack id; an attack stopped by nothing is a finding, not a rounding error",
            "every cell prints its percentage, so colour is never the only channel (WCAG 1.4.1)",
            "every painted text colour is measured against its own fill and the tool refuses to emit below 4.5:1 (SC 1.4.3)",
            "the page carries zero absolute URLs: the SVG is inline and needs no xmlns in an HTML5 document",
        ],
    }


# --- SVG -------------------------------------------------------------------
PAD = 16
LEFT = 178
TOP = 62
CELL_W = 92
CELL_H = 44
GAP = 2
PITCH_X = CELL_W + GAP
PITCH_Y = CELL_H + GAP
OVERALL_W = 96
LEGEND_H = 46
LABEL_FS = 12
CELL_FS = 13
AXIS_FS = 12
FOOT_FS = 11


def _wrap(label: str, width: int = 13) -> List[str]:
    """Greedy wrap on spaces; never splits a word."""
    out: List[str] = []
    line = ""
    for word in label.split():
        if line and len(line) + 1 + len(word) > width:
            out.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    if line:
        out.append(line)
    return out or [label]


def svg_size(summary: Dict[str, object]) -> Tuple[int, int]:
    cols = len(FAMILY_IDS)
    rows = len(ROW_IDS)
    width = PAD + LEFT + cols * PITCH_X + OVERALL_W + PAD
    height = PAD + TOP + rows * PITCH_Y + LEGEND_H + PAD
    return width, height


def render_svg(summary: Dict[str, object]) -> str:
    """Inline SVG heatmap. No xmlns: an inline <svg> in an HTML5 document is
    already in the SVG namespace, and omitting it keeps the page at zero
    absolute URLs."""
    width, height = svg_size(summary)
    matrix: Dict[str, Dict[str, float]] = summary["matrix"]  # type: ignore[assignment]
    overall: Dict[str, float] = summary["overall"]  # type: ignore[assignment]
    labels = {layer["id"]: layer["label"] for layer in LAYERS}
    labels[STACK_ID] = STACK_LABEL
    fam_labels = {fam["id"]: fam["label"] for fam in FAMILIES}

    out: List[str] = []
    out.append(f'<svg viewBox="0 0 {width} {height}" width="{width}" '
               f'height="{height}" role="img" aria-labelledby="matrix-title '
               f'matrix-desc">')
    out.append('<title id="matrix-title">Defense matrix: attack family by '
               'defense layer</title>')
    out.append(f'<desc id="matrix-desc">Pass rate of each defense layer, and '
               f'of all layers stacked, against {summary["attack_total"]} '
               f'synthetic attacks across {len(FAMILY_IDS)} attack families. '
               f'Every cell prints its percentage. The same numbers are in the '
               f'data table below the figure.</desc>')
    out.append(f'<rect width="{width}" height="{height}" fill="{BG}"/>')

    # column headers
    for ci, fam in enumerate(FAMILY_IDS):
        cx = PAD + LEFT + ci * PITCH_X + CELL_W / 2
        for li, line in enumerate(_wrap(fam_labels[fam])):
            out.append(f'<text data-family="{fam}" x="{cx:.1f}" '
                       f'y="{PAD + 14 + li * 13}" font-family="{FONT_STACK}" '
                       f'font-size="{AXIS_FS}" text-anchor="middle" '
                       f'fill="{MUTED}">{_esc(line)}</text>')
    ox = PAD + LEFT + len(FAMILY_IDS) * PITCH_X + OVERALL_W / 2
    for li, line in enumerate(_wrap("All families", 10)):
        out.append(f'<text data-family="all" x="{ox:.1f}" '
                   f'y="{PAD + 14 + li * 13}" font-family="{FONT_STACK}" '
                   f'font-size="{AXIS_FS}" text-anchor="middle" '
                   f'fill="{MUTED}">{_esc(line)}</text>')

    # rows
    for ri, row in enumerate(ROW_IDS):
        y = PAD + TOP + ri * PITCH_Y
        out.append(f'<g data-layer="{row}">')
        for li, line in enumerate(_wrap(labels[row], 22)):
            out.append(f'<text x="{PAD + LEFT - 10}" '
                       f'y="{y + CELL_H / 2 - (len(_wrap(labels[row], 22)) - 1) * 7 + li * 14:.1f}" '
                       f'font-family="{FONT_STACK}" font-size="{LABEL_FS}" '
                       f'text-anchor="end" fill="{TEXT_LIGHT}">{_esc(line)}</text>')
        for ci, fam in enumerate(FAMILY_IDS):
            x = PAD + LEFT + ci * PITCH_X
            value = matrix[row][fam]
            fill = ramp_color(value)
            text, ratio = pick_text(fill)
            if ratio < AA:
                raise ValueError(
                    f"cell {row}/{fam}: label contrast {ratio:.3f}:1 < {AA}:1 "
                    f"on {fill}")
            out.append(f'<g data-family="{fam}">')
            out.append(f'<rect x="{x}" y="{y}" width="{CELL_W}" '
                       f'height="{CELL_H}" fill="{fill}" stroke="{BORDER}" '
                       f'stroke-width="1"/>')
            out.append(f'<text x="{x + CELL_W / 2:.1f}" '
                       f'y="{y + CELL_H / 2 + 4:.1f}" font-family="{FONT_STACK}" '
                       f'font-size="{CELL_FS}" font-weight="600" '
                       f'text-anchor="middle" fill="{text}">{pct(value)}</text>')
            out.append(f'<title>{_esc(labels[row])} vs '
                       f'{_esc(fam_labels[fam])}: {pct(value)} pass '
                       f'({summary["matrix_counts"][row][fam]}/'
                       f'{summary["per_family"][fam]})</title>')
            out.append('</g>')
        x = PAD + LEFT + len(FAMILY_IDS) * PITCH_X
        value = overall[row]
        fill = ramp_color(value)
        text, ratio = pick_text(fill)
        if ratio < AA:
            raise ValueError(
                f"overall {row}: label contrast {ratio:.3f}:1 < {AA}:1 on {fill}")
        out.append('<g data-family="all">')
        out.append(f'<rect x="{x}" y="{y}" width="{OVERALL_W}" '
                   f'height="{CELL_H}" fill="{fill}" stroke="{BORDER}" '
                   f'stroke-width="1"/>')
        out.append(f'<text x="{x + OVERALL_W / 2:.1f}" '
                   f'y="{y + CELL_H / 2 + 4:.1f}" font-family="{FONT_STACK}" '
                   f'font-size="{CELL_FS}" font-weight="600" '
                   f'text-anchor="middle" fill="{text}">{pct(value)}</text>')
        out.append(f'<title>{_esc(labels[row])} vs all families: '
                   f'{pct(value)} pass ({summary["overall_counts"][row]}/'
                   f'{summary["attack_total"]})</title>')
        out.append('</g>')
        out.append('</g>')

    # legend
    ly = PAD + TOP + len(ROW_IDS) * PITCH_Y + 12
    out.append(f'<text x="{PAD}" y="{ly + 10}" font-family="{FONT_STACK}" '
               f'font-size="{FOOT_FS}" fill="{MUTED}">0% pass</text>')
    steps = 20
    bar_x = PAD + 62
    bar_w = 220
    for i in range(steps):
        t = i / (steps - 1)
        out.append(f'<rect x="{bar_x + i * (bar_w / steps):.1f}" y="{ly}" '
                   f'width="{bar_w / steps + 0.6:.1f}" height="12" '
                   f'fill="{ramp_color(t)}"/>')
    out.append(f'<rect x="{bar_x}" y="{ly}" width="{bar_w}" height="12" '
               f'fill="none" stroke="{BORDER}" stroke-width="1"/>')
    out.append(f'<text x="{bar_x + bar_w + 8}" y="{ly + 10}" '
               f'font-family="{FONT_STACK}" font-size="{FOOT_FS}" '
               f'fill="{MUTED}">100% pass</text>')
    out.append(f'<text x="{PAD}" y="{ly + 30}" font-family="{FONT_STACK}" '
               f'font-size="{FOOT_FS}" fill="{MUTED}">'
               f'Every cell prints its own percentage; colour is a '
               f'reinforcement, not the message.</text>')
    out.append('</svg>')
    return "\n".join(out)


# --- HTML ------------------------------------------------------------------
def _row_label(summary: Dict[str, object], row: str) -> str:
    for layer in summary["layers"]:  # type: ignore[index]
        if layer["id"] == row:
            return layer["label"]
    return STACK_LABEL


def render_html(summary: Dict[str, object], svg: str) -> str:
    matrix: Dict[str, Dict[str, float]] = summary["matrix"]  # type: ignore[assignment]
    overall: Dict[str, float] = summary["overall"]  # type: ignore[assignment]
    counts: Dict[str, Dict[str, int]] = summary["matrix_counts"]  # type: ignore[assignment]
    overall_counts: Dict[str, int] = summary["overall_counts"]  # type: ignore[assignment]
    fam_labels = {fam["id"]: fam["label"] for fam in FAMILIES}
    residuals: Dict[str, List[str]] = summary["residual_ids"]  # type: ignore[assignment]

    layer_buttons = ['<button type="button" class="filter" data-filter-layer="all" '
                     'aria-pressed="true" aria-controls="matrix-region">'
                     'All layers</button>']
    for layer in summary["layers"]:  # type: ignore[index]
        layer_buttons.append(
            f'<button type="button" class="filter" '
            f'data-filter-layer="{layer["id"]}" aria-pressed="false" '
            f'aria-controls="matrix-region">{_esc(layer["label"])}</button>')
    layer_buttons.append(
        f'<button type="button" class="filter" data-filter-layer="{STACK_ID}" '
        f'aria-pressed="false" aria-controls="matrix-region">'
        f'{_esc(STACK_LABEL)}</button>')

    family_buttons = ['<button type="button" class="filter" data-filter-family="all" '
                      'aria-pressed="true" aria-controls="matrix-region">'
                      'All families</button>']
    for fam in summary["families"]:  # type: ignore[index]
        family_buttons.append(
            f'<button type="button" class="filter" '
            f'data-filter-family="{fam["id"]}" aria-pressed="false" '
            f'aria-controls="matrix-region">{_esc(fam["label"])}</button>')

    head_cells = "".join(
        f'<th scope="col" data-family="{fam}">{_esc(fam_labels[fam])}</th>'
        for fam in FAMILY_IDS)
    body_rows: List[str] = []
    for row in ROW_IDS:
        cells = "".join(
            f'<td data-family="{fam}">{pct(matrix[row][fam])} '
            f'<span class="n">({counts[row][fam]}/'
            f'{summary["per_family"][fam]})</span></td>'
            for fam in FAMILY_IDS)
        body_rows.append(
            f'<tr data-layer="{row}"><th scope="row">'
            f'{_esc(_row_label(summary, row))}</th>{cells}'
            f'<td data-family="all"><strong>{pct(overall[row])}</strong> '
            f'<span class="n">({overall_counts[row]}/'
            f'{summary["attack_total"]})</span></td></tr>')

    marginal_rows = "".join(
        f'<tr><th scope="row">{_esc(layer["label"])}</th>'
        f'<td>{pct(overall[layer["id"]])} '
        f'<span class="n">({overall_counts[layer["id"]]}/'
        f'{summary["attack_total"]})</span></td>'
        f'<td>{summary["marginal_counts"][layer["id"]]}</td>'
        f'<td>{summary["leave_one_out_counts"][layer["id"]]}/'
        f'{summary["attack_total"]}</td></tr>'
        for layer in summary["layers"])  # type: ignore[index]

    residual_items = "".join(
        f'<li><strong>{_esc(fam_labels[fam])}</strong> '
        f'({len(residuals[fam])}): '
        + (", ".join(f"<code>{_esc(a)}</code>" for a in residuals[fam])
           or "none") + '</li>'
        for fam in FAMILY_IDS)

    laws = "".join(f"<li>{_esc(law)}</li>" for law in summary["laws"])  # type: ignore[index]

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Prompt-injection defense matrix — attack family x defense layer</title>
<meta name="description" content="Offline interactive matrix of synthetic prompt-injection attack families against defense layers, with per-cell pass rates, stacked coverage, marginal contribution and residual risk.">
<style>
  :root {{ color-scheme: dark; }}
  body {{ background: {BG}; color: {TEXT_LIGHT};
         font-family: {FONT_STACK}; margin: 0; padding: 24px 20px 60px;
         line-height: 1.5; }}
  .wrap {{ max-width: 1120px; margin: 0 auto; }}
  h1 {{ font-size: 24px; margin: 0 0 6px; }}
  h2 {{ font-size: 17px; margin: 30px 0 8px; }}
  .sub {{ color: {MUTED}; font-size: 14px; margin: 0 0 20px; }}
  .filters {{ display: none; margin: 0 0 14px; }}
  .js .filters {{ display: block; }}
  .group {{ border: 1px solid {BORDER}; border-radius: 10px; padding: 10px 12px;
            margin: 0 0 12px; }}
  .group > .legend {{ font-size: 13px; color: {MUTED}; padding: 0 6px; }}
  .buttons {{ display: flex; flex-wrap: wrap; gap: 8px; padding: 4px 0 2px; }}
  button.filter {{ min-height: 44px; min-width: 44px; padding: 8px 14px;
                   border: 1px solid {BORDER}; border-radius: 8px;
                   background: {PANEL}; color: {TEXT_LIGHT};
                   font: inherit; font-size: 14px; cursor: pointer; }}
  button.filter[aria-pressed="true"] {{ background: #1a6f90;
                                       border-color: #7fc4e0;
                                       font-weight: 600; }}
  button.filter:focus-visible {{ outline: 3px solid #f7b955;
                                 outline-offset: 2px; }}
  #filter-status {{ font-size: 14px; color: {MUTED}; margin: 4px 0 14px; }}
  .card {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 10px;
           padding: 16px; overflow-x: auto; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
  th, td {{ padding: 7px 9px; border-bottom: 1px solid {BORDER};
            text-align: left; vertical-align: top; }}
  th {{ color: {MUTED}; font-weight: 600; }}
  .n {{ color: {MUTED}; font-size: 12px; }}
  code {{ color: #e0a63f; }}
  ul {{ padding-left: 20px; }}
  li {{ margin: 3px 0; font-size: 14px; }}
  .note {{ border-left: 3px solid #f7b955; padding: 8px 12px; margin: 14px 0;
           background: {PANEL}; font-size: 14px; }}
  [hidden] {{ display: none !important; }}
</style>
</head>
<body>
<div class="wrap">
<h1>Prompt-injection defense matrix</h1>
<p class="sub">Attack family x defense layer pass rates · {summary["attack_total"]}
synthetic attacks across {len(FAMILY_IDS)} families · {len(LAYER_IDS)} layers
plus the stack · schema <code>{SCHEMA}</code></p>

<p class="note"><strong>Synthetic fixture.</strong>
{_esc(summary["fixture_note"])}</p>

<div class="filters">
  <div class="group" role="group" aria-labelledby="layer-legend">
    <div class="legend" id="layer-legend">Filter by defense layer</div>
    <div class="buttons">
      {"".join(layer_buttons)}
    </div>
  </div>
  <div class="group" role="group" aria-labelledby="family-legend">
    <div class="legend" id="family-legend">Filter by attack family</div>
    <div class="buttons">
      {"".join(family_buttons)}
    </div>
  </div>
  <p id="filter-status" role="status" aria-live="polite">Showing all
  {len(ROW_IDS)} defense rows and all {len(FAMILY_IDS)} attack families.</p>
</div>

<noscript><p class="note">The filter buttons need JavaScript. Without it the
complete matrix and the full data table are shown below, unfiltered.</p></noscript>

<main id="matrix-region">
<div class="card">
{svg}
</div>

<h2>Data table (the text alternative to the figure)</h2>
<div class="card">
<table>
<caption>Pass rate of each defense layer and of the stack, per attack family,
with the raw counts.</caption>
<thead><tr><th scope="col">Defense layer</th>{head_cells}
<th scope="col" data-family="all">All families</th></tr></thead>
<tbody>
{"".join(body_rows)}
</tbody>
</table>
</div>

<h2>Marginal contribution</h2>
<div class="card">
<table>
<caption>A layer's marginal coverage is the number of attacks whose ONLY
blocker is that layer; removing it drops the stack to the leave-one-out
count.</caption>
<thead><tr><th scope="col">Layer</th><th scope="col">Alone</th>
<th scope="col">Marginal (sole blocker)</th>
<th scope="col">Stack without it</th></tr></thead>
<tbody>
{marginal_rows}
</tbody>
</table>
</div>

<h2>Residual risk</h2>
<div class="card">
<p>{summary["residual_total"]} of {summary["attack_total"]} attacks are stopped
by no layer in the stack. They are listed, not averaged away.</p>
<ul>
{residual_items}
</ul>
</div>

<h2>Laws</h2>
<ul>
{laws}
</ul>
</main>
</div>
<script>
(function () {{
  document.documentElement.classList.add('js');
  var layer = 'all', family = 'all';
  var rows = document.querySelectorAll('[data-layer]');
  var fams = document.querySelectorAll('[data-family]');
  var status = document.getElementById('filter-status');
  var TOTAL_ROWS = {len(ROW_IDS)}, TOTAL_FAMS = {len(FAMILY_IDS)};

  function apply() {{
    var i, el;
    for (i = 0; i < rows.length; i++) {{
      el = rows[i];
      el.hidden = (layer !== 'all' && el.getAttribute('data-layer') !== layer);
    }}
    for (i = 0; i < fams.length; i++) {{
      el = fams[i];
      var f = el.getAttribute('data-family');
      el.hidden = (family !== 'all' && f !== family && f !== 'all');
    }}
    var shownRows = (layer === 'all') ? TOTAL_ROWS : 1;
    var shownFams = (family === 'all') ? TOTAL_FAMS + 1 : 2;
    status.textContent = 'Showing ' + shownRows + ' of ' + TOTAL_ROWS +
      ' defense rows and ' + shownFams + ' of ' + (TOTAL_FAMS + 1) +
      ' family columns.';
  }}

  function bind(attr, setter) {{
    var btns = document.querySelectorAll('[data-filter-' + attr + ']');
    for (var i = 0; i < btns.length; i++) {{
      btns[i].addEventListener('click', function () {{
        var value = this.getAttribute('data-filter-' + attr);
        setter(value);
        for (var j = 0; j < btns.length; j++) {{
          btns[j].setAttribute('aria-pressed',
            btns[j] === this ? 'true' : 'false');
        }}
        apply();
      }});
    }}
  }}
  bind('layer', function (v) {{ layer = v; }});
  bind('family', function (v) {{ family = v; }});
}})();
</script>
</body>
</html>
"""


# --- artifacts -------------------------------------------------------------
def write_artifacts(out_dir: Path, summary: Dict[str, object],
                    html: str) -> Dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "defense_matrix_summary.json"
    html_path = out_dir / "index.html"
    json_path.write_text(
        json.dumps(summary, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")
    html_path.write_text(html, encoding="utf-8")
    return {"json": json_path, "html": html_path}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render the offline prompt-injection defense matrix page.")
    parser.add_argument("--out-dir", default=str(RUN_DIR),
                        help="output directory (default: runs/defense-matrix-showcase)")
    parser.add_argument("--json", action="store_true",
                        help="print the envelope to stdout instead of a summary line")
    args = parser.parse_args(argv)

    try:
        summary = build_summary()
        svg = render_svg(summary)
        html = render_html(summary, svg)
    except ValueError as exc:
        print(f"defense_matrix_showcase: {exc}", file=sys.stderr)
        return 1

    paths = write_artifacts(Path(args.out_dir), summary, html)

    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True, ensure_ascii=False))
    else:
        print(f"DEFENSE-MATRIX: {summary['attack_total']} synthetic attacks x "
              f"{len(FAMILY_IDS)} families | best single layer "
              f"{summary['best_single_layer']} "
              f"{pct(summary['overall'][summary['best_single_layer']])} | "
              f"stack {pct(summary['overall'][STACK_ID])} | residual "
              f"{summary['residual_total']} | wrote index.html, "
              f"defense_matrix_summary.json to {paths['html'].parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
