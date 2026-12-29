#!/usr/bin/env python3
"""state_token_contrast_cli.py — W348 (mm2): STATE-aware design-token contrast.

Schema ``l3-portfolio/state-token-contrast/v1``. Pure stdlib, offline,
read-only except --json-out/--md-out. No clock, no network, byte-deterministic.

WHY THIS IS NOT ANOTHER COPY (census measured 2026-12-28, before writing)
-------------------------------------------------------------------------
  scripts/wcag_palette_contrast_cli.py        (W312) token JSON, no theme,
      grades each pair ONCE.
  scripts/theme_token_contrast_matrix_cli.py  (W323) theme-keyed JSON, fg x bg
      matrix, cross-theme verdict.
  scripts/design_token_contrast_pairs_cli.py  (W471) CSS + --pairs manifest,
      worst-theme verdict.
  scripts/css_contrast_rule_site_sc_cli.py    (W342) CSS rule sites, SC routed
      by painted property.
  tools/check_css_contrast_pairs.py           (W219) color-mix compositing.
  grep -ci "hover|focus|disabled|state" over W312/W323/W471/W342 = 0/0/0/0 in
  every one of them. None of them can answer: *is this pair legal in the HOVER
  state, and is the DISABLED state correctly exempt?* A state-blind auditor
  makes two opposite errors — it convicts a disabled control the standard
  exempts, and it passes a hover state that dropped under the bar.

THE RULES (WCAG 2.2, live-verified 2026-12-28)
----------------------------------------------
  SC 1.4.3 Contrast (Minimum), AA: 4.5:1 normal text, 3:1 large-scale text
  (18pt = 24px; 14pt bold = 18.66px; 1pt = 1.333px).
  https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
    * "computed values should not be rounded (e.g., 4.499:1 would not meet
      the 4.5:1 threshold)" -> thresholds are compared UNROUNDED.
    * "This success criterion applies to text in the page, including
      placeholder text and text that is shown when a pointer is hovering over
      an object or when an object has keyboard focus." -> hover/focus/
      placeholder text pairs are IN SCOPE.
    * Incidental exception: text "part of an inactive user interface
      component" has NO contrast requirement -> disabled states are exempt.
  SC 1.4.11 Non-text Contrast, AA: 3:1 against ADJACENT color(s).
  https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html
    * "any visual information necessary to indicate state, such as whether a
      component is selected or focused must also ensure ... 3:1".
    * Adjacency: an outline drawn OUTSIDE the component is adjacent to the
      surface the component sits on; an indicator INSIDE the component (the
      check in a checkbox, the thumb of a slider) is adjacent to another part
      of the component (its own background).
    * "there is not a new requirement that visited links contrast with the
      default color, or that mouse hover indicators contrast with the default
      state. However, the component must not lose contrast with the adjacent
      colors" -> state-vs-state contrast is NOT required; a state that LOSES
      compliance against its own adjacent colors is a defect.
    * Inactive components are exempt.
  Relative luminance: c <= 0.04045 ? c/12.92 : ((c+0.055)/1.055)^2.4,
  L = 0.2126R + 0.7152G + 0.0722B, ratio = (Lhi+0.05)/(Llo+0.05).
  https://www.w3.org/TR/WCAG22/#dfn-relative-luminance

LAWS
  S1 text_below_sc143            (error)    active-state text pair under its
       1.4.3 bar (4.5 normal / 3.0 large).
  S2 nontext_below_sc1411        (error)    active-state indicator under 3:1
       against its ADJACENT color.
  S3 state_contrast_regression   (error)    the component's DEFAULT state
       complies and this state does not — the "must not lose contrast with
       the adjacent colors" clause. Carries the default ratio.
  A1 aaa_miss                    (advisory) passes AA, misses AAA
       (7.0 normal / 4.5 large).
  A2 hover_supplemental          (advisory) a hover/active state that restyles
       the component; per 1.4.11 it need NOT contrast with the default state.
       Reported so the reader knows the silence is deliberate, not a pass.
EXEMPTIONS (never a finding, always disclosed in ``exemptions``)
  E1 inactive_exempt — a disabled/inactive state pair under the bar. WCAG
       exempts it; convicting it would be the auditor's own defect.
CENSUS (counted, never convicted): unresolvable colour syntax, unresolved
  token refs, ref cycles, alpha-composited pairs, large-text pairs, states
  with no pair, token refs resolved.

INPUT (JSON, one or more files or directories of *.json)
  {
    "surface": "#ffffff",                     # optional page canvas
    "tokens": {"color": {"brand": {"600": {"$value": "#0b57d0"}}}},
    "components": [
      {"name": "btn-primary",
       "states": {
         "default":  {"fg": "#ffffff", "bg": "{color.brand.600}"},
         "hover":    {"fg": "#ffffff", "bg": "#a8c7fa"},
         "focus":    {"outline": "#0b57d0"},
         "disabled": {"fg": "#9aa0a6", "bg": "#e8eaed"}
       }}
    ]
  }
  Per state: text pair = fg|text|color|foreground|label x bg|background|
  surface|fill; indicator = border|outline|ring|check|thumb|icon|indicator;
  adjacency override = adjacent|against|on|canvas. size: "normal" | "large",
  or px (+ "bold": true) which is classified by the 24px / 18.66px-bold rule.
  backdrop = the colour that actually paints BEHIND this state. A translucent
  bg (glass nav, rgba tint) is composited over ``backdrop`` when present and
  over the file's ``surface`` otherwise; a translucent bg with neither is
  unmeasurable and is counted, never convicted. A translucent indicator is
  likewise composited over the pair's own (already composited) background.

EXIT: 0 clean | 1 unreadable/absent input | 2 findings, vacuous scope (zero
components must not read clean), or --strict-advisories with advisories.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Dict, List, Optional, Sequence, Tuple

TOOL = "state_token_contrast_cli.py"
SCHEMA = "l3-portfolio/state-token-contrast/v1"
WAVE = 348

AA_NORMAL, AA_LARGE = 4.5, 3.0
AAA_NORMAL, AAA_LARGE = 7.0, 4.5
NON_TEXT = 3.0
LARGE_PX, LARGE_BOLD_PX = 24.0, 18.66

TEXT_KEYS = ("fg", "text", "color", "foreground", "label")
BG_KEYS = ("bg", "background", "surface", "fill")
IND_KEYS = ("border", "outline", "ring", "check", "thumb", "icon", "indicator")
ADJ_KEYS = ("adjacent", "against", "on", "canvas")
INNER_INDICATORS = ("check", "thumb", "icon", "indicator")
INACTIVE_STATES = ("disabled", "inactive", "aria-disabled")
SUPPLEMENTAL_STATES = ("hover", "active")

LAW_ORDER = ("S1", "S2", "S3", "A1", "A2")
LAW_NAMES = {
    "S1": "text_below_sc143",
    "S2": "nontext_below_sc1411",
    "S3": "state_contrast_regression",
    "A1": "aaa_miss",
    "A2": "hover_supplemental",
}
LAW_SEVERITY = {"S1": "error", "S2": "error", "S3": "error",
                "A1": "advisory", "A2": "advisory"}

REF_RE = re.compile(r"^\{([A-Za-z0-9_.\-]+)\}$")
HEX_RE = re.compile(r"^#([0-9a-fA-F]{3,8})$")
RGB_RE = re.compile(r"^rgba?\(([^)]*)\)$", re.I)


# ---------------------------------------------------------------------------
# colour
# ---------------------------------------------------------------------------
def parse_color(value: object) -> Optional[Tuple[float, float, float, float]]:
    """Return (r,g,b,a) with channels 0-255 and alpha 0-1, or None."""
    if not isinstance(value, str):
        return None
    s = value.strip().lower()
    if s == "transparent":
        return (0.0, 0.0, 0.0, 0.0)
    m = HEX_RE.match(s)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(ch * 2 for ch in h)
        if len(h) not in (6, 8):
            return None
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
        a = int(h[6:8], 16) / 255.0 if len(h) == 8 else 1.0
        return (float(r), float(g), float(b), a)
    m = RGB_RE.match(s)
    if m:
        parts = [p.strip() for p in re.split(r"[,/\s]+", m.group(1))
                 if p.strip()]
        if len(parts) not in (3, 4):
            return None
        chans: List[float] = []
        for p in parts[:3]:
            if p.endswith("%"):
                chans.append(float(p[:-1]) * 255.0 / 100.0)
            else:
                chans.append(float(p))
        a = 1.0
        if len(parts) == 4:
            a = float(parts[3][:-1]) / 100.0 if parts[3].endswith("%") \
                else float(parts[3])
        if any(c < 0 or c > 255 for c in chans) or not 0.0 <= a <= 1.0:
            return None
        return (chans[0], chans[1], chans[2], a)
    return None


def composite(fg: Tuple[float, float, float, float],
              bg: Tuple[float, float, float, float]
              ) -> Tuple[float, float, float, float]:
    """Source-over: out = fg*a + bg*(1-a). CSS Color 4."""
    a = fg[3]
    if a >= 1.0:
        return fg
    return (fg[0] * a + bg[0] * (1.0 - a),
            fg[1] * a + bg[1] * (1.0 - a),
            fg[2] * a + bg[2] * (1.0 - a),
            1.0)


def _lin(c: float) -> float:
    v = c / 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def luminance(rgb: Tuple[float, float, float, float]) -> float:
    return (0.2126 * _lin(rgb[0]) + 0.7152 * _lin(rgb[1])
            + 0.0722 * _lin(rgb[2]))


def contrast(a: Tuple[float, float, float, float],
             b: Tuple[float, float, float, float]) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = (la, lb) if la >= lb else (lb, la)
    return (hi + 0.05) / (lo + 0.05)


def hexify(rgb: Tuple[float, float, float, float]) -> str:
    return "#" + "".join(f"{int(round(max(0.0, min(255.0, c)))):02x}"
                         for c in rgb[:3])


# ---------------------------------------------------------------------------
# token refs
# ---------------------------------------------------------------------------
def lookup(tokens: object, path: str) -> Optional[object]:
    cur = tokens
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    if isinstance(cur, dict) and "$value" in cur:
        return cur["$value"]
    return cur


def resolve(value: object, tokens: object, depth: int = 0
            ) -> Tuple[Optional[str], str]:
    """Return (resolved_string_or_None, status).

    status: ``literal`` | ``ref`` (resolved through ``tokens``) |
    ``unresolved_ref`` | ``cycle`` | ``unresolvable`` (not a string).
    """
    if not isinstance(value, str):
        return None, "unresolvable"
    m = REF_RE.match(value.strip())
    if not m:
        return value, "literal"
    if depth >= 8:
        return None, "cycle"
    target = lookup(tokens, m.group(1))
    if target is None:
        return None, "unresolved_ref"
    text, status = resolve(target, tokens, depth + 1)
    return text, ("ref" if status in ("literal", "ref") else status)


# ---------------------------------------------------------------------------
# size -> threshold
# ---------------------------------------------------------------------------
def is_large(state: dict) -> bool:
    size = state.get("size")
    if isinstance(size, str):
        return size.strip().lower() == "large"
    if isinstance(size, (int, float)):
        px = float(size)
        return px >= LARGE_PX or (bool(state.get("bold"))
                                  and px >= LARGE_BOLD_PX)
    return False


# ---------------------------------------------------------------------------
# audit
# ---------------------------------------------------------------------------
def _pick(state: dict, keys: Sequence[str]) -> Optional[object]:
    for k in keys:
        if k in state:
            return state[k]
    return None


def audit_component(file: str, comp: dict, tokens: object,
                    surface: Optional[Tuple[float, float, float, float]],
                    cen: Dict[str, int], exemptions: List[dict]) -> List[dict]:
    """Two passes: pass 1 measures every state pair, pass 2 emits findings.

    Two passes are required because S3 compares a state against the component's
    DEFAULT state, and JSON object order is not a contract — "active" sorts
    before "default".
    """
    out: List[dict] = []
    name = str(comp.get("name", "<unnamed>"))
    states = comp.get("states")
    if not isinstance(states, dict) or not states:
        cen["states_without_pairs"] += 1
        return out
    cen["components"] += 1

    def color_of(raw: object):
        text, status = resolve(raw, tokens)
        if text is None:
            return None, status
        if status == "ref":
            cen["token_refs_resolved"] += 1
        col = parse_color(text)
        if col is None:
            # a resolvable string that is not a colour we parse (lab, hwb,
            # color-mix, named, a bad channel) — counted, never convicted
            return None, "unresolvable"
        return col, status

    # ---- pass 1: measure -------------------------------------------------
    rows: List[dict] = []
    for sname in sorted(states):
        state = states[sname]
        if not isinstance(state, dict):
            continue
        low = sname.strip().lower()
        inactive = low in INACTIVE_STATES or state.get("disabled") is True
        large = is_large(state)
        if inactive:
            cen["inactive_states"] += 1
        else:
            cen["active_states"] += 1
        if low in SUPPLEMENTAL_STATES:
            cen["supplemental_states"] += 1

        fg_raw, bg_raw = _pick(state, TEXT_KEYS), _pick(state, BG_KEYS)
        specs: List[Tuple[str, object, object, Optional[str]]] = []
        if fg_raw is not None and bg_raw is not None:
            specs.append(("text", fg_raw, bg_raw, None))
        for ikey in IND_KEYS:
            if ikey not in state:
                continue
            adj = _pick(state, ADJ_KEYS)
            if adj is None:
                # 1.4.11 adjacency: an indicator INSIDE the component is
                # adjacent to the component's own background; an outline drawn
                # OUTSIDE it is adjacent to the surface it sits on.
                adj = bg_raw if ikey in INNER_INDICATORS else "__surface__"
            specs.append(("nontext", state[ikey], adj, ikey))

        # Per-state ``backdrop``: what actually paints BEHIND this state. A
        # component rarely sits on the page canvas — a translucent glass nav
        # or a gradient panel puts its own backdrop under it. Compositing a
        # translucent bg over the global ``surface`` instead is silently
        # WRONG (this wave's first fixture did exactly that, by hand, and
        # produced a ratio off by ~0.7). With no ``backdrop`` the global
        # surface is used, which is the previous behaviour.
        #
        # ``backdrop`` is a colour, a token ref, or a LIST of them, bottom
        # layer first, so a real stack (nav glass over the page, then the
        # nav::before sheen) needs no hand arithmetic. A backdrop that will
        # not resolve leaves the state UNMEASURED (fail-closed) — the last
        # thing wanted is a ratio computed against a guessed colour.
        backdrop, backdrop_status = surface, (
            "literal" if surface is not None else "missing")
        bd_raw = state.get("backdrop")
        if bd_raw is not None:
            base, ok, fail = surface, True, None
            for lay in (bd_raw if isinstance(bd_raw, list) else [bd_raw]):
                col, lay_status = color_of(lay)
                if col is None:
                    ok, fail = False, lay_status
                    break
                if col[3] < 1.0:
                    if base is None:
                        # a translucent layer over NOTHING has no determinate
                        # colour — fail closed, never guess white
                        ok, fail = False, "missing_base"
                        break
                    col = composite(col, base)
                base = col
            if ok:
                backdrop, backdrop_status = base, "literal"
                cen["backdrop_overrides"] += 1
            else:
                # counted once per state; backdrop_status cleared so the pair
                # loop cannot re-count the same failure per colour pair
                backdrop, backdrop_status = None, None
                if fail == "missing_base":
                    cen["missing_backdrop"] += 1
                elif fail == "unresolvable":
                    cen["unresolvable_colors"] += 1
                elif fail == "unresolved_ref":
                    cen["unresolved_refs"] += 1
                elif fail == "cycle":
                    cen["ref_cycles"] += 1

        for kind, f_raw, b_raw, ikey in specs:
            fg, fg_status = color_of(f_raw)
            if b_raw == "__surface__":
                bg = backdrop
                bg_status = backdrop_status
            else:
                bg, bg_status = color_of(b_raw)
            for st in (fg_status, bg_status):
                if st == "unresolvable":
                    cen["unresolvable_colors"] += 1
                elif st == "unresolved_ref":
                    cen["unresolved_refs"] += 1
                elif st == "cycle":
                    cen["ref_cycles"] += 1
                elif st == "missing":
                    cen["missing_adjacent"] += 1
            if fg is None or bg is None:
                continue
            if fg[3] < 1.0 or bg[3] < 1.0:
                cen["alpha_composited_pairs"] += 1
                if bg[3] < 1.0:
                    if backdrop is None:
                        # a translucent background with nothing behind it is
                        # not measurable — counted, never convicted. A DECLARED
                        # backdrop that failed is already counted under its own
                        # failure reason, never also called "missing".
                        if bd_raw is None:
                            cen["missing_backdrop"] += 1
                        continue
                    bg = composite(bg, backdrop)
                if fg[3] < 1.0:
                    fg = composite(fg, bg)
            ratio = contrast(fg, bg)
            if kind == "text":
                bar = AA_LARGE if large else AA_NORMAL
                aaa = AAA_LARGE if large else AAA_NORMAL
                cen["text_pairs"] += 1
                if large:
                    cen["large_text_pairs"] += 1
                key = "text"
            else:
                bar = aaa = NON_TEXT
                cen["nontext_pairs"] += 1
                key = f"ind:{ikey}"
            rows.append({
                "file": file, "component": name, "state": sname,
                "kind": kind, "indicator": ikey, "key": key,
                "fg": hexify(fg), "bg": hexify(bg), "threshold": bar,
                "aaa": aaa, "large": large, "low": low,
                "inactive": inactive, "raw_ratio": ratio,
            })

    # ---- pass 2: judge ---------------------------------------------------
    default_ratio: Dict[str, float] = {}
    for r in rows:
        if r["low"] == "default" and not r["inactive"]:
            default_ratio[r["key"]] = r["raw_ratio"]

    for r in rows:
        ratio, bar, aaa = r["raw_ratio"], r["threshold"], r["aaa"]
        sname, kind, low = r["state"], r["kind"], r["low"]
        row = {k: v for k, v in r.items()
               if k not in ("key", "low", "inactive", "aaa", "raw_ratio")}
        row["ratio"] = round(ratio, 4)
        if r["inactive"]:
            # WCAG exempts inactive components outright, so this pair is never
            # a finding. It is disclosed as an exemption only when it would
            # have FAILED had the component been active — otherwise the
            # exemption list would be padded with already-compliant pairs.
            cen["inactive_pairs"] += 1
            if ratio >= bar:
                continue
            cen["inactive_exempt_pairs"] += 1
            ex = {**row, "law": "E1", "reason": "inactive_exempt"}
            ex["message"] = (
                f"{name}/{sname}: {ratio:.4f}:1 under {bar}:1 but EXEMPT — "
                "WCAG exempts text/indicators that are part of an inactive "
                "user interface component")
            exemptions.append(ex)
            continue
        # unrounded comparison: 4.499:1 does not meet 4.5:1 (SC 1.4.3 note)
        fails = ratio < bar
        if fails:
            law = "S1" if kind == "text" else "S2"
            sc = "SC 1.4.3" if kind == "text" else "SC 1.4.11"
            row["law"], row["severity"] = law, "error"
            row["message"] = (f"{name}/{sname}: {kind} {row['fg']} on "
                              f"{row['bg']} = {ratio:.4f}:1 under {bar}:1 "
                              f"({sc})")
            out.append(row)
            d = default_ratio.get(r["key"])
            if d is not None and d >= bar and low != "default":
                s3 = {**row, "law": "S3", "severity": "error",
                      "default_ratio": round(d, 4)}
                s3["message"] = (
                    f"{name}/{sname}: state LOSES contrast — default "
                    f"{d:.4f}:1 complies, this state {ratio:.4f}:1 under "
                    f"{bar}:1 (SC 1.4.11: a state must not lose contrast "
                    "with the adjacent colors)")
                out.append(s3)
            continue
        if ratio < aaa:
            a1 = {**row, "law": "A1", "severity": "advisory"}
            a1["message"] = (f"{name}/{sname}: {ratio:.4f}:1 passes AA "
                             f"({bar}:1), misses AAA ({aaa}:1)")
            out.append(a1)
        if low in SUPPLEMENTAL_STATES:
            a2 = {**row, "law": "A2", "severity": "advisory"}
            a2["message"] = (
                f"{name}/{sname}: restyled state; per SC 1.4.11 a hover/active "
                "treatment need NOT contrast with the default state — this "
                "silence is deliberate, not a pass of a state-vs-state check")
            out.append(a2)
    return out


def load(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError("top-level JSON must be an object")
    return data


def audit_file(path: str, cen: Dict[str, int], exemptions: List[dict]
               ) -> List[dict]:
    data = load(path)
    tokens = data.get("tokens", {})
    surface = None
    if isinstance(data.get("surface"), str):
        txt, _ = resolve(data["surface"], tokens)
        surface = parse_color(txt) if txt else None
    comps = data.get("components")
    if not isinstance(comps, list):
        return []
    findings: List[dict] = []
    for comp in comps:
        if isinstance(comp, dict):
            findings.extend(audit_component(path, comp, tokens, surface,
                                            cen, exemptions))
    return findings


def collect(paths: Sequence[str]) -> List[str]:
    out: List[str] = []
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs[:] = sorted(d for d in dirs
                                 if d not in ("node_modules", ".git"))
                for f in sorted(files):
                    if f.endswith(".json"):
                        out.append(os.path.join(root, f))
        elif os.path.isfile(p):
            out.append(p)
    return out


def law_counts(findings: Sequence[dict]) -> Dict[str, int]:
    out = {f"{law}:{LAW_NAMES[law]}": 0 for law in LAW_ORDER}
    for f in findings:
        out[f"{f['law']}:{LAW_NAMES[f['law']]}"] += 1
    return out


def sort_key(f: dict) -> Tuple[int, str, str, str]:
    return (LAW_ORDER.index(f["law"]), f["component"], f["state"], f["kind"])


def render_json(findings: Sequence[dict], exemptions: Sequence[dict],
                cen: Dict[str, int], args, rc: int) -> dict:
    errs = sum(1 for f in findings if f["severity"] == "error")
    return {
        "schema": SCHEMA, "tool": TOOL, "wave": WAVE,
        "inputs": list(args.paths),
        "laws": {law: {"name": LAW_NAMES[law], "severity": LAW_SEVERITY[law]}
                 for law in LAW_ORDER},
        "summary": {"errors": errs, "advisories": len(findings) - errs,
                    "exemptions": len(exemptions),
                    "law_counts": law_counts(findings), "exit_code": rc},
        "census": cen,
        "findings": sorted(findings, key=sort_key),
        "exemptions": sorted(exemptions,
                             key=lambda e: (e["component"], e["state"])),
    }


def render_md(findings: Sequence[dict], exemptions: Sequence[dict],
              cen: Dict[str, int], args, rc: int) -> str:
    L: List[str] = []
    L.append(f"# State-aware design-token contrast audit — wave {WAVE} (mm2)")
    L.append("")
    L.append(f"- schema `{SCHEMA}` · inputs: {', '.join(args.paths)}")
    L.append(f"- components {cen['components']} · states "
             f"{cen['active_states']} active / {cen['inactive_states']} "
             f"inactive · pairs {cen['text_pairs']} text / "
             f"{cen['nontext_pairs']} non-text · large-text "
             f"{cen['large_text_pairs']}")
    L.append(f"- excluded: {cen['unresolvable_colors']} unresolvable colours, "
             f"{cen['unresolved_refs']} unresolved refs, {cen['ref_cycles']} "
             f"ref cycles, {cen['missing_adjacent']} missing adjacent, "
             f"{cen['alpha_composited_pairs']} alpha-composited, "
             f"{cen['backdrop_overrides']} states with a per-state backdrop, "
             f"{cen['missing_backdrop']} unmeasurable (translucent bg with "
             f"no backdrop)")
    L.append(f"- exemptions (never a finding): {len(exemptions)}")
    L.append("")
    L.append("| law | name | severity | count |")
    L.append("|---|---|---|---|")
    counts = law_counts(findings)
    for law in LAW_ORDER:
        L.append(f"| {law} | {LAW_NAMES[law]} | {LAW_SEVERITY[law]} | "
                 f"{counts[f'{law}:{LAW_NAMES[law]}']} |")
    multi = len({f["file"] for f in findings} |
                 {e["file"] for e in exemptions}) > 1

    def tag(row: dict) -> str:
        # With several fixtures in one run (dark + light) an unlabelled row is
        # ambiguous: the same component/state name appears in both files with
        # different colours. Name the fixture so a reader can tell them apart.
        if not multi:
            return ""
        return f"[{os.path.basename(row['file'])}] "

    if not findings:
        L.append("**No state-scoped contrast failures.** Every active state "
                 "clears its bar; inactive states are exempt by WCAG.")
    for f in sorted(findings, key=sort_key)[: args.max_rows]:
        L.append(f"- `{f['law']}` {f['severity']} — {tag(f)}{f['message']}")
    if exemptions:
        L.append("")
        L.append("## Exemptions")
        for e in exemptions[: args.max_rows]:
            L.append(f"- `{e['law']}` {tag(e)}{e['message']}")
    L.append("")
    L.append(f"rc={rc}")
    return "\n".join(L) + "\n"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=TOOL,
        description="State-aware design-token WCAG contrast auditor.")
    ap.add_argument("paths", nargs="*", default=["."],
                    help="token JSON files or directories")
    ap.add_argument("--max-rows", type=int, default=200)
    ap.add_argument("--json", action="store_true", dest="json_stdout")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--show-findings", action="store_true")
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--version", action="store_true")
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    opts = build_parser().parse_args(argv)
    if opts.version:
        print(f"{TOOL} schema={SCHEMA} wave={WAVE}")
        return 0
    files = collect(opts.paths)
    if not files:
        print(f"ERROR: no token JSON under {opts.paths}", file=sys.stderr)
        return 1
    cen = {"components": 0, "active_states": 0, "inactive_states": 0,
           "supplemental_states": 0, "text_pairs": 0, "nontext_pairs": 0,
           "large_text_pairs": 0, "inactive_exempt_pairs": 0,
           "inactive_pairs": 0,
           "unresolvable_colors": 0, "unresolved_refs": 0, "ref_cycles": 0,
           "missing_adjacent": 0, "alpha_composited_pairs": 0,
           "states_without_pairs": 0, "token_refs_resolved": 0,
           "backdrop_overrides": 0, "missing_backdrop": 0,
           "files_scanned": 0}
    findings: List[dict] = []
    exemptions: List[dict] = []
    for path in files:
        try:
            findings.extend(audit_file(path, cen, exemptions))
            cen["files_scanned"] += 1
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"ERROR: {path}: {exc}", file=sys.stderr)
            return 1
    if cen["components"] == 0:
        # vacuous scope must never read clean
        print("ERROR: zero components found — vacuous scope", file=sys.stderr)
        return 2
    errs = sum(1 for f in findings if f["severity"] == "error")
    advs = len(findings) - errs
    rc = 2 if errs or (advs and opts.strict_advisories) else 0
    if opts.json_out:
        os.makedirs(os.path.dirname(opts.json_out) or ".", exist_ok=True)
        with open(opts.json_out, "w", encoding="utf-8") as fh:
            json.dump(render_json(findings, exemptions, cen, opts, rc), fh,
                      indent=2)
            fh.write("\n")
    if opts.md_out:
        os.makedirs(os.path.dirname(opts.md_out) or ".", exist_ok=True)
        with open(opts.md_out, "w", encoding="utf-8") as fh:
            fh.write(render_md(findings, exemptions, cen, opts, rc))
    if opts.json_stdout:
        print(json.dumps(render_json(findings, exemptions, cen, opts, rc),
                         indent=2))
    elif not opts.quiet:
        print(render_md(findings, exemptions, cen, opts, rc))
    if opts.show_findings and not opts.json_stdout:
        for f in sorted(findings, key=sort_key)[: opts.max_rows]:
            print(f"  {f['severity']:8s} {f['law']} {f['message']}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
