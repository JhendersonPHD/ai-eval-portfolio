#!/usr/bin/env python3
"""typography_ratio_monotonic_cli.py — W375 (mm2): is a JSON typography token
ladder MONOTONE in both axes, and does its leading ratio ever reverse direction?

Schema ``l3-portfolio/typography-ratio-monotonic/v1``. Pure stdlib, offline,
read-only except ``--json-out`` / ``--md-out``, no clock, no randomness,
byte-deterministic.

WHAT IT ANSWERS
---------------
A token export declares one ``size`` and one ``line_height`` per rung, so each
rung looks legal alone. The defect lives in the SEQUENCE: a ladder whose sizes
do not strictly rise, and — the part no incumbent grades — a leading RATIO
(line-height / font-size) that changes direction as the size grows. Direction
reversal is what makes a scale look accidental: the author tightens leading for
display type, then a later rung loosens it again, and no single declaration is
wrong.

WHY THIS IS NOT ANOTHER COPY (collision map measured 2026-12-29, by reading
the incumbents, not their names)
----------------------------------------------------------------------------
  scripts/typography_scale_lineheight_sc_cli.py (W343, T1-T5/A1) — reads
      ``.css``/``.html`` only (CSS_EXT/HTML_EXT at its lines 89-90); never opens
      a token JSON, and its T2 is a per-rule 1.5 floor, never a sequence.
  scripts/type_scale_heading_ladder_cli.py (W365, H1-H5/B1-B2) — binds a size
      to a heading LEVEL; ``grep -c 'line_height\\|line-height'`` over that file
      = **0 hits**. It cannot see leading at all.
  scripts/spacing_rhythm_stack_cli.py (W357, R1-R4/A1-A3) — quantizes the
      composed block stack to a px unit; per rule, no ladder, no ratio sequence.
  scripts/typography_measure_audit_cli.py (W648, E1/E2) — measure (max-width/ch).
  tools/css_font_step_ratio_cli.py (W349, F1-F5) — adjacent font-size STEPS on
      the sorted distinct size set. It grades size steps and never reads a
      line-height.
  scripts/ui_contrast_fontsize_audit.py (W112/W306, F1/F2) — EXPORTED TOKEN
      JSON, but one 14px floor plus contrast pairs; ``grep -c 'line_height'`` =
      **0 hits**.
The axis owned here is the RATIO SEQUENCE over declared token JSON: strict size
monotonicity, ratio direction reversal, the sub-em line box, and the optional
"never loosen as size grows" expectation.

IS THIS WCAG? NO — AND THE TOOL SAYS SO.
  WCAG 2.2 SC 1.4.12 Text Spacing is a USER-OVERRIDE test (line-height 1.5x the
  font size, letter/word/paragraph spacing), not a declaration audit; SC 1.4.4
  Resize Text sets no minimum px size and no scale rule. MDN's ``line-height``
  reference states only "use a minimum value of 1.5 for main paragraph content"
  and recommends a UNITLESS value so the leading survives inheritance and zoom
  (https://developer.mozilla.org/en-US/docs/Web/CSS/line-height, retrieved
  2026-12-29). So every law below is named M*/A*/U* — never an SC number — and
  only M3 is a physical claim (a line box shorter than the em box overlaps
  glyphs), not a taste claim.

LAWS
  errors (exit 1)
    M1 size_not_increasing        consecutive rungs in a ladder whose resolved
                                  font-size px does not strictly rise (a tie or
                                  an inversion). Two rungs at one size are not
                                  a scale.
    M2 ratio_direction_reversal   the leading ratio moves one way and then the
                                  other within a ladder (last non-zero delta
                                  opposes the current one). A flat step sets no
                                  direction; it never hides a reversal.
    M3 leading_below_em           resolved ratio < --min-ratio (1.0): the line
                                  box is shorter than the em box, so consecutive
                                  lines overlap.
    M4 ratio_loosens              ONLY under ``--expect nonincreasing``: a rung
                                  whose ratio is higher than the previous rung's
                                  (the conventional "tighter leading on larger
                                  type" rule). Off by default — see EVIDENCE.
    U1 unresolvable_value         a size or line-height this tool cannot resolve
                                  to px (bad unit, ``normal``, missing). Never a
                                  silent pass: an ungraded rung is an error.
  advisories
    A1 ratio_above_ceiling        ratio > --max-ratio (2.0): leading so loose
                                  the block stops reading as a block.
    A2 ratio_step_large           |delta ratio| between adjacent rungs >
                                  --max-ratio-step (0.25).
    A3 duplicate_name             two rungs share a name.

EVIDENCE THAT M4 IS OFF BY DEFAULT (live fetch 2026-12-29)
----------------------------------------------------------
Google Material 3's own shipped type scale
(https://raw.githubusercontent.com/material-components/material-web/main/tokens/versions/v0_192/_md-sys-typescale.scss)
resolves to these family ladders, and two of five REVERSE direction:
  label     0.6875/1.0 -> 1.4545, 0.75/1.0 -> 1.3333, 0.875/1.25 -> 1.4286  (M2)
  body      0.75/1.0 -> 1.3333, 0.875/1.25 -> 1.4286, 1.0/1.5 -> 1.5      (M4)
  title     0.875/1.25 -> 1.4286, 1.0/1.5 -> 1.5, 1.375/1.75 -> 1.2727    (M2)
  headline  1.5/2.0 -> 1.3333, 1.75/2.25 -> 1.2857, 2.0/2.5 -> 1.25       clean
  display   2.25/2.75 -> 1.2222, 2.8125/3.25 -> 1.1556, 3.5625/4.0 -> 1.1228 clean
So "ratio must never rise with size" is a convention a shipping design system
does not obey, while "ratio must not reverse direction" is a claim that holds
for three of its five families and fails for two. M4 therefore exists but is
opt-in; M2 is the default law.

RESOLUTION MODEL (disclosed, no layout engine)
----------------------------------------------
  font-size    px = v; rem = v * --root-px; em = v * --root-px (an em size is
               parent-relative in CSS; a token ladder has no parent, so it is
               resolved against the root and that is disclosed per rung);
               pt = v * 96/72; % = v/100 * --root-px; unitless = INVALID.
  line-height  unitless = v * own font-size; px = v; rem = v * --root-px;
               em = v * own font-size (CSS: em/% line-height resolve against
               the element's OWN font-size); % = v/100 * own font-size;
               ``normal`` = unresolvable (UA-dependent, roughly 1.2).
  ratio = line_height_px / font_size_px.

LADDER ORDER
------------
Rungs are graded in DECLARED order inside each ``group``. When every rung
declares a ``group``, each group is its own ladder; when no rung declares one,
the whole list is a single ladder. A file that mixes the two is an input law
(rc 2): the intended ladder is ambiguous and guessing would be a false green.

Exit codes: 0 clean or advisory-only | 1 >=1 error, or any advisory under
--strict-advisories | 2 input law (missing/unreadable file, invalid JSON, no
tokens, <2 rungs in the whole file, mixed grouping, bad knob) | 3 boundary law
(protected tree, raw RFC1918 literal, banned explicit vocabulary; the offending
value is never echoed).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TOOL = "typography_ratio_monotonic_cli.py"
SCHEMA = "l3-portfolio/typography-ratio-monotonic/v1"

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

VALUE_RE = re.compile(r"^\s*([+-]?(?:\d+\.?\d*|\.\d+))\s*([a-z%]*)\s*$", re.I)

LAW_NAMES = {
    "M1": "size_not_increasing",
    "M2": "ratio_direction_reversal",
    "M3": "leading_below_em",
    "M4": "ratio_loosens",
    "U1": "unresolvable_value",
    "A1": "ratio_above_ceiling",
    "A2": "ratio_step_large",
    "A3": "duplicate_name",
}
ERROR_LAWS = ("M1", "M2", "M3", "M4", "U1")
ADVISORY_LAWS = ("A1", "A2", "A3")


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


# ---------------------------------------------------------------- resolve

def _num(raw):
    """Return (value, unit) or None when the token is not a bare CSS value."""
    if isinstance(raw, bool) or raw is None:
        return None
    if isinstance(raw, (int, float)):
        return (float(raw), "")
    if not isinstance(raw, str):
        return None
    m = VALUE_RE.match(raw)
    if not m:
        return None
    try:
        return (float(m.group(1)), m.group(2).lower())
    except ValueError:
        return None


def resolve_size_px(raw, root_px: float):
    """Return (px, unit, note) or None when unresolvable.

    A bare JSON NUMBER size is read as px — that is how token exports (DTCG
    dimension values, ``size_px`` fields) carry a size, and a number carries no
    unit that could be wrong. A bare numeric STRING is NOT: a hand-authored
    "16" dropped its unit, and guessing px there would hide the defect.
    """
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        if raw <= 0:
            return None
        return (float(raw), "px", "bare numeric size read as px")
    got = _num(raw)
    if got is None:
        return None
    val, unit = got
    if val <= 0:
        return None
    if unit == "px":
        return (val, "px", "")
    if unit == "rem":
        return (val * root_px, "rem", "")
    if unit == "em":
        return (val * root_px, "em", "em size resolved against --root-px "
                                    "(parent-relative in CSS)")
    if unit == "pt":
        return (val * 96.0 / 72.0, "pt", "")
    if unit == "%":
        return (val / 100.0 * root_px, "%", "")
    return None  # unitless / unknown unit: not a valid CSS <length>


def resolve_line_height_px(raw, size_px: float, root_px: float):
    """Return (px, unit, note) or None when unresolvable."""
    got = _num(raw)
    if got is None:
        return None
    val, unit = got
    if val <= 0:
        return None
    if unit == "":
        return (val * size_px, "unitless", "")
    if unit == "px":
        return (val, "px", "")
    if unit == "rem":
        return (val * root_px, "rem", "")
    if unit == "em":
        return (val * size_px, "em", "em line-height resolved against the "
                                     "rung's own font-size")
    if unit == "%":
        return (val / 100.0 * size_px, "%", "")
    return None


# ---------------------------------------------------------------- ladder

def load_tokens(path: Path) -> list:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputError(f"cannot read token file ({exc.__class__.__name__})")
    try:
        doc = json.loads(text)
    except ValueError:
        raise InputError("token file is not valid JSON")
    if not isinstance(doc, dict):
        raise InputError("token file top level is not an object")
    tokens = doc.get("tokens")
    if not isinstance(tokens, list) or not tokens:
        raise InputError("token file has no non-empty 'tokens' list")
    for i, tok in enumerate(tokens):
        if not isinstance(tok, dict):
            raise InputError(f"token #{i} is not an object")
        name = tok.get("name")
        if not isinstance(name, str) or not name.strip():
            raise InputError(f"token #{i} has no usable string name")
    return tokens


def group_ladders(tokens: list) -> "dict[str, list]":
    """Ordered {group: [token, ...]} in declared order. Mixed grouping is an
    input law: the intended ladder would be a guess."""
    grouped = [("group" in t and t.get("group") not in (None, "")) for t in tokens]
    if any(grouped) and not all(grouped):
        raise InputError("tokens mix grouped and ungrouped rungs; the intended "
                         "ladder is ambiguous")
    if not any(grouped):
        return {"__all__": list(tokens)}
    ladders: dict = {}
    for tok in tokens:
        key = str(tok.get("group"))
        ladders.setdefault(key, []).append(tok)
    # A single-rung group is NOT refused: the per-rung laws (M3/A1/U1) still
    # apply to it. Only the pair laws (M1/M2/M4/A2) have nothing to grade there.
    return ladders


def resolve_rung(tok: dict, root_px: float) -> dict:
    """Resolve one rung to px + ratio. Never raises on a bad value: an
    unresolvable rung is a U1 finding, not a crash and not a silent pass."""
    name = str(tok.get("name"))
    size_raw = tok.get("size", tok.get("font_size", tok.get("fontSize")))
    lh_raw = tok.get("line_height", tok.get("lineHeight"))
    rung = {
        "name": name,
        "group": str(tok.get("group")) if tok.get("group") not in (None, "") else None,
        "size_raw": size_raw,
        "line_height_raw": lh_raw,
        "size_px": None,
        "size_unit": None,
        "line_height_px": None,
        "line_height_unit": None,
        "ratio": None,
        "notes": [],
        "resolvable": False,
    }
    size = resolve_size_px(size_raw, root_px)
    if size is None:
        rung["notes"].append("font-size not resolvable to px")
        return rung
    rung["size_px"], rung["size_unit"], note = size
    if note:
        rung["notes"].append(note)
    lh = resolve_line_height_px(lh_raw, rung["size_px"], root_px)
    if lh is None:
        rung["notes"].append("line-height not resolvable to px")
        return rung
    rung["line_height_px"], rung["line_height_unit"], note = lh
    if note:
        rung["notes"].append(note)
    rung["ratio"] = rung["line_height_px"] / rung["size_px"]
    rung["resolvable"] = True
    return rung


def grade_ladder(group: str, rungs: list, args) -> list:
    """Emit findings for one ladder. Rungs with U1 are graded for the laws they
    can support and skipped for the pair laws they cannot (never a pass)."""
    findings = []
    resolvable = [r for r in rungs if r["resolvable"]]

    for rung in rungs:
        if not rung["resolvable"]:
            findings.append({
                "law": "U1", "severity": "error", "group": group,
                "token": rung["name"],
                "message": "size or line-height could not be resolved to px; "
                           "the rung is ungraded",
                "detail": {"size_raw": _safe(rung["size_raw"]),
                           "line_height_raw": _safe(rung["line_height_raw"])},
            })
            continue
        if rung["ratio"] < args.min_ratio:
            findings.append({
                "law": "M3", "severity": "error", "group": group,
                "token": rung["name"],
                "message": f"leading ratio {rung['ratio']:.4f} is below the "
                           f"{args.min_ratio:g} em floor: the line box is "
                           "shorter than the em box",
                "detail": {"ratio": rung["ratio"],
                           "size_px": rung["size_px"],
                           "line_height_px": rung["line_height_px"]},
            })
        if rung["ratio"] > args.max_ratio:
            findings.append({
                "law": "A1", "severity": "advisory", "group": group,
                "token": rung["name"],
                "message": f"leading ratio {rung['ratio']:.4f} exceeds the "
                           f"{args.max_ratio:g} ceiling",
                "detail": {"ratio": rung["ratio"]},
            })

    for prev, cur in zip(resolvable, resolvable[1:]):
        # A rise SMALLER than --size-eps is a tie, not a step: comparing the
        # DELTA (not prev+eps) is what lets the knob actually absorb a
        # sub-pixel near-tie at any magnitude.
        if cur["size_px"] - prev["size_px"] <= args.size_eps:
            findings.append({
                "law": "M1", "severity": "error", "group": group,
                "token": cur["name"],
                "message": f"size {cur['size_px']:.4f}px does not rise above "
                           f"the previous rung {prev['name']} "
                           f"({prev['size_px']:.4f}px)",
                "detail": {"prev": prev["name"], "prev_size_px": prev["size_px"],
                           "size_px": cur["size_px"]},
            })
        delta = cur["ratio"] - prev["ratio"]
        if abs(delta) > args.max_ratio_step:
            findings.append({
                "law": "A2", "severity": "advisory", "group": group,
                "token": cur["name"],
                "message": f"leading ratio moves {delta:+.4f} from "
                           f"{prev['name']} ({prev['ratio']:.4f}) to "
                           f"{cur['name']} ({cur['ratio']:.4f}), past the "
                           f"{args.max_ratio_step:g} step",
                "detail": {"prev": prev["name"], "prev_ratio": prev["ratio"],
                           "ratio": cur["ratio"], "delta": delta},
            })
        if args.expect == "nonincreasing" and delta > args.ratio_eps:
            findings.append({
                "law": "M4", "severity": "error", "group": group,
                "token": cur["name"],
                "message": f"leading ratio loosens from {prev['ratio']:.4f} "
                           f"({prev['name']}) to {cur['ratio']:.4f} under "
                           "--expect nonincreasing",
                "detail": {"prev": prev["name"], "prev_ratio": prev["ratio"],
                           "ratio": cur["ratio"], "delta": delta},
            })

    last_dir = 0
    last_name = None
    for prev, cur in zip(resolvable, resolvable[1:]):
        delta = cur["ratio"] - prev["ratio"]
        if abs(delta) <= args.ratio_eps:
            continue  # a flat step sets no direction
        direction = 1 if delta > 0 else -1
        if last_dir and direction != last_dir:
            findings.append({
                "law": "M2", "severity": "error", "group": group,
                "token": cur["name"],
                "message": f"leading ratio reverses direction at {cur['name']} "
                           f"({cur['ratio']:.4f}): it moved "
                           f"{'up' if last_dir > 0 else 'down'} into "
                           f"{last_name} and now moves "
                           f"{'up' if direction > 0 else 'down'}",
                "detail": {"prev_direction_token": last_name,
                           "prev_direction": "up" if last_dir > 0 else "down",
                           "direction": "up" if direction > 0 else "down",
                           "ratio": cur["ratio"], "delta": delta},
            })
        last_dir, last_name = direction, cur["name"]

    seen = set()
    for rung in rungs:
        if rung["name"] in seen:
            findings.append({
                "law": "A3", "severity": "advisory", "group": group,
                "token": rung["name"],
                "message": "duplicate rung name in this ladder",
                "detail": {},
            })
        seen.add(rung["name"])
    return findings


def _safe(value):
    """Never echo a raw value that trips the boundary screen."""
    if isinstance(value, str):
        try:
            guard_text("token value", value)
        except Boundary:
            return "[redacted]"
    return value


def build_report(ladders: dict, args, origin: str) -> dict:
    rungs = []
    findings = []
    for group, tokens in ladders.items():
        resolved = [resolve_rung(t, args.root_px) for t in tokens]
        for rung in resolved:
            rung["ladder"] = group
        rungs.extend(resolved)
        findings.extend(grade_ladder(group, resolved, args))

    findings.sort(key=lambda f: (f["law"], f["group"], f["token"]))
    by_law: dict = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    errors = sum(1 for f in findings if f["severity"] == "error")
    advisories = len(findings) - errors
    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "origin": origin,
        "knobs": {
            "root_px": args.root_px,
            "expect": args.expect,
            "min_ratio": args.min_ratio,
            "max_ratio": args.max_ratio,
            "max_ratio_step": args.max_ratio_step,
            "size_eps": args.size_eps,
            "ratio_eps": args.ratio_eps,
            "strict_advisories": bool(args.strict_advisories),
        },
        "ladders": {g: [r["name"] for r in rungs if r["ladder"] == g]
                    for g in ladders},
        "rungs": rungs,
        "findings": findings,
        "counts": {
            "ladders": len(ladders),
            "rungs": len(rungs),
            "resolvable_rungs": sum(1 for r in rungs if r["resolvable"]),
            "errors": errors,
            "advisories": advisories,
            "by_law": {law: by_law.get(law, 0)
                       for law in ERROR_LAWS + ADVISORY_LAWS},
        },
        "ok": errors == 0 and not (args.strict_advisories and advisories),
    }


def render_md(rep: dict) -> str:
    c = rep["counts"]
    lines = [
        f"# Typography ratio monotonicity — {rep['origin']}",
        "",
        f"Schema `{rep['schema']}` · tool `{rep['tool']}`",
        "",
        f"- ladders: **{c['ladders']}** · rungs: **{c['rungs']}** "
        f"(resolvable {c['resolvable_rungs']})",
        f"- errors: **{c['errors']}** · advisories: **{c['advisories']}**",
        f"- knobs: root_px={rep['knobs']['root_px']:g} "
        f"expect={rep['knobs']['expect']} "
        f"min_ratio={rep['knobs']['min_ratio']:g} "
        f"max_ratio={rep['knobs']['max_ratio']:g} "
        f"max_ratio_step={rep['knobs']['max_ratio_step']:g}",
        "",
        "## Ladders",
        "",
        "| ladder | rung | size px | line-height px | ratio |",
        "|---|---|---|---|---|",
    ]
    for r in rep["rungs"]:
        size = "—" if r["size_px"] is None else f"{r['size_px']:.4f}"
        lh = "—" if r["line_height_px"] is None else f"{r['line_height_px']:.4f}"
        ratio = "—" if r["ratio"] is None else f"{r['ratio']:.4f}"
        lines.append(f"| {r['ladder']} | {r['name']} | {size} | {lh} | {ratio} |")
    lines += ["", "## Findings", ""]
    if not rep["findings"]:
        lines.append("No findings.")
    else:
        lines.append("| law | severity | ladder | rung | message |")
        lines.append("|---|---|---|---|---|")
        for f in rep["findings"]:
            lines.append(f"| {f['law']} {LAW_NAMES[f['law']]} | {f['severity']} "
                         f"| {f['group']} | {f['token']} | {f['message']} |")
    lines.append("")
    return "\n".join(lines)


def atomic_write(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL,
        description="Grade a JSON typography token ladder for size monotonicity "
                    "and leading-ratio direction reversal (offline, stdlib).")
    ap.add_argument("--file", required=True, help="typography token JSON")
    ap.add_argument("--root-px", type=float, default=16.0,
                    help="root font-size used for rem/em/%% sizes (default 16)")
    ap.add_argument("--expect", choices=("either", "nonincreasing"),
                    default="either",
                    help="'either' (default) forbids direction reversal only; "
                         "'nonincreasing' also forbids a looser ratio on a "
                         "larger rung (M4)")
    ap.add_argument("--min-ratio", type=float, default=1.0,
                    help="M3 floor: ratio below this is an error (default 1.0)")
    ap.add_argument("--max-ratio", type=float, default=2.0,
                    help="A1 ceiling (default 2.0)")
    ap.add_argument("--max-ratio-step", type=float, default=0.25,
                    help="A2 adjacent ratio step (default 0.25)")
    ap.add_argument("--size-eps", type=float, default=1e-6,
                    help="M1 tolerance in px (default 1e-6)")
    ap.add_argument("--ratio-eps", type=float, default=1e-9,
                    help="flat-step tolerance for M2/M4 (default 1e-9)")
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    try:
        if args.root_px <= 0:
            raise InputError("--root-px must be positive")
        if args.min_ratio <= 0:
            raise InputError("--min-ratio must be positive")
        if args.max_ratio <= 0:
            raise InputError("--max-ratio must be positive")
        if args.max_ratio_step < 0:
            raise InputError("--max-ratio-step must not be negative")
        if args.size_eps < 0 or args.ratio_eps < 0:
            raise InputError("--size-eps/--ratio-eps must not be negative")
        if args.min_ratio > args.max_ratio:
            raise InputError("--min-ratio must not exceed --max-ratio")

        path = guard_path("--file", args.file)
        if not path.is_file():
            raise InputError("--file is not a readable file")
        guard_text("--file content", path.read_text(encoding="utf-8",
                                                    errors="replace"))
        tokens = load_tokens(path)
        ladders = group_ladders(tokens)
        if len(tokens) < 2:
            raise InputError("fewer than 2 rungs: monotonicity is not gradeable")
        rep = build_report(ladders, args, path.name)
    except Boundary as exc:
        print(f"{TOOL}: boundary law: {exc}", file=sys.stderr)
        return 3
    except InputError as exc:
        print(f"{TOOL}: input law: {exc}", file=sys.stderr)
        return 2

    if args.json_out:
        out = guard_path("--json-out", args.json_out)
        atomic_write(out, json.dumps(rep, indent=2, sort_keys=True) + "\n")
    if args.md_out:
        out = guard_path("--md-out", args.md_out)
        atomic_write(out, render_md(rep))
    if not args.quiet:
        print(render_md(rep))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
