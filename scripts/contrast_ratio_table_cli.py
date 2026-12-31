#!/usr/bin/env python3
"""contrast_ratio_table_cli.py — WCAG 2.2 ratio AND APCA Lc grade table for
declared hex foreground/background pairs (W374 mm2). Read-only, stdlib-only,
offline: no network, no browser, no colour library, no clock, byte-deterministic.

WHY THIS IS NOT CONTRAST TOOL NUMBER TWENTY-TWO. This tree ships 20+ contrast
CLIs. Every one of them grades the SAME model — the WCAG 2.x relative-luminance
ratio — and they differ only in where the pairs come from:

  wcag_palette_contrast_cli.py        W312  token-JSON tree -> derived matrix
  ui_contrast_fontsize_audit.py       W306  DTCG export + fontSize tokens
  design_token_contrast_pairs_cli.py  W471  CSS files + --pairs manifest
  check_contrast_pairs.py             W181  pairs DECLARED IN MARKDOWN
  palette_mix_contrast_cli.py         W359  color-mix() families
  theme_token_contrast_matrix_cli.py  W323  theme-keyed Cartesian matrix
  focus_ring_contrast_cli.py                :focus-visible geometry
  gradient_backdrop_contrast_cli.py   W353  gradient backdrops
  dark_contrast_remediation_cli.py          nearest passing hex in OKLab
  palette_pair_matrix_remediation_cli.py W368 transitivity / painted stack

The axis measured as unowned before writing (grep -niE 'apca|sa98g' over
scripts/*.py: ZERO implementations; every hit was a false positive on the
substring "Lc"): **no tool in this repo emits an APCA Lc number, grades a pair
against APCA's use-case bands, or compares the two models on the same row.**
WCAG 2.2's ratio is symmetric and flat — it cannot tell a 4.5:1 pair that
reads well from one that reads badly at 12px, and it is known to be wrong for
dark-mode pairs. APCA (the WCAG 3 / Silver candidate) is asymmetric, polarity
aware, and use-case banded. A pair can pass one model and fail the other, and
that disagreement is the signal a publisher wants BEFORE a browser exists.

LAWS (schema ``l3-portfolio/contrast-ratio-table/v1``):

  errors (exit 1)
    T1 fail_normal_text   aa_large <= ratio < aa on a text-role pair: large
                          text passes SC 1.4.3 while normal text fails.
    T2 fail_aa            ratio < aa_large on ANY role: fails even the 3:1
                          floor (SC 1.4.3 large text / SC 1.4.11 non-text).
  advisories
    T3 below_aaa          AA met, AAA (SC 1.4.6) not — for roles that define
                          an AAA threshold.
    A1 apca_below_role_min   |Lc| under the APCA minimum for the pair's role
                          and declared size. Advisory, NOT an error: APCA is
                          a WCAG 3 candidate, not a WCAG 2.2 conformance
                          criterion.
    A2 model_disagreement  the two models disagree — WCAG AA passes while
                          APCA is under the role minimum, or WCAG AA fails
                          while APCA clears it. The headline row of this tool.
    U1 unjudgeable        a colour is not a supported opaque hex. Never a pass.
    P1 polarity_asymmetric  both orders of the same colour pair are present
                          and their |Lc| differ: the ratio is identical, the
                          perceptual contrast is not.

ROLE -> THRESHOLDS (WCAG 2.2, REC 2024-12-12) and APCA minimum |Lc|:
  text        AA 4.5  AAA 7.0   Lc 90 under 18px, Lc 75 at 18px and up
  large-text  AA 3.0  AAA 4.5   Lc 45
  ui          AA 3.0  AAA none  Lc 15 (non-text minimum)
  --aa / --aa-large / --aaa / --aaa-large override the WCAG side.

SOURCES (verified live 2026-12-29). APCA 0.0.98G-4g constants and exponents:
git.apcacontrast.com/documentation/README.html, the W3C WAI Silver wiki
"User:Myndex/APCA model", and the published expansion at
tryclew.io/tools/color-contrast-checker —
  Y = 0.2126729*(R/255)^2.4 + 0.7151522*(G/255)^2.4 + 0.0721750*(B/255)^2.4
  dark text on light bg  Lc = ((Ybg^0.56 - Ytxt^0.57) * 1.14 - 0.027) * 100
  light text on dark bg  Lc = ((Ybg^0.65 - Ytxt^0.62) * 1.14 + 0.027) * 100
with the documented soft toe for Y < 0.022 ((0.022 - Y)^1.414 + Y), a
deltaYmin of 0.0005, and a loClip of 0.1. Reference values this CLI reproduces:
#000 on #fff = Lc 106.04, #fff on #000 = Lc -107.88. Bands per
git.apcacontrast.com/documentation/minimum_compliance — Lc 90 preferred body
text, Lc 75 minimum body text (18px/400), Lc 60 minimum fluent content text,
Lc 45 large text, Lc 30 placeholder/disabled, Lc 15 minimum non-text.
WCAG relative luminance uses the 0.04045 cutoff; 0.03928 is the pre-May-2021
legacy value and diverges only in (0.03928, 0.04045], which no 8-bit channel
hits. Thresholds: SC 1.4.3 AA 4.5 / 3.0, SC 1.4.6 AAA 7.0 / 4.5, SC 1.4.11
non-text 3.0 with no AAA level defined.

EXIT CODES. 0 clean (advisories pass unless --strict-advisories) · 1 any
T1/T2 error · 2 input law (no input, unreadable file, unparseable JSON, entry
that is not an object, missing fg/bg, unknown role, knob < 1, aaa < aa) ·
3 boundary law (protected tree, raw RFC1918 dotted quad, banned explicit
vocabulary) — refusals are fail-closed and never echo the offending value.

Usage::

    contrast_ratio_table_cli.py --pairs pairs.json --json-out out.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/contrast-ratio-table/v1"

LAW_TEXT = {
    "T1": "fail_normal_text — large text passes SC 1.4.3 but normal text "
          "does not reach --aa",
    "T2": "fail_aa — below even the 3:1 floor (SC 1.4.3 large / SC 1.4.11)",
    "T3": "below_aaa — AA met, AAA (SC 1.4.6) not",
    "A1": "apca_below_role_min — |Lc| under the APCA minimum for this role "
          "and size (WCAG 3 candidate, so advisory)",
    "A2": "model_disagreement — WCAG AA and the APCA role minimum disagree "
          "on this pair",
    "U1": "unjudgeable — a colour is not a supported opaque hex; never a pass",
    "P1": "polarity_asymmetric — both orders of this colour pair are present "
          "and their |Lc| differ while the ratio is identical",
}
SEVERITY = {
    "T1": "error", "T2": "error", "T3": "advisory", "A1": "advisory",
    "A2": "advisory", "U1": "advisory", "P1": "advisory",
}
ERROR_LAWS = tuple(k for k, v in SEVERITY.items() if v == "error")

ROLES = {
    "text": "text", "body": "text", "normal": "text", "small": "text",
    "large-text": "large-text", "large": "large-text", "heading": "large-text",
    "headline": "large-text", "title": "large-text",
    "ui": "ui", "non-text": "ui", "nontext": "ui", "component": "ui",
    "icon": "ui", "border": "ui", "focus": "ui",
}
DEFAULT_AA = 4.5
DEFAULT_AA_LARGE = 3.0
DEFAULT_AAA = 7.0
DEFAULT_AAA_LARGE = 4.5
APCA_TEXT_SMALL = 90.0     # fluent body text under 18px
APCA_TEXT_BODY = 75.0      # minimum body text at 18px/400
APCA_LARGE = 45.0
APCA_UI = 15.0
APCA_FLOOR = 18.0          # px at which the text band relaxes 90 -> 75

APCA_BANDS = (
    (90.0, "preferred body text (>=14px/400)"),
    (75.0, "minimum body text (>=18px/400)"),
    (60.0, "minimum fluent content text"),
    (45.0, "large text / headline"),
    (30.0, "placeholder / disabled"),
    (15.0, "minimum non-text"),
)

HEX = re.compile(r"^#?(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
PAIR_LIST_KEYS = ("pairs", "entries", "items", "records", "rows")

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv",
             ".pytest_cache", "dist", "build"}
MAX_BYTES = 2 * 1024 * 1024

# ---------------------------------------------------------------- boundary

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


class Boundary(Exception):
    """rc-3 refusal; the message never echoes the offending value."""


class InputError(Exception):
    """rc-2 input law."""


class NotAPairFile(InputError):
    """A JSON document with no pair list: an input law when named, a skip
    when a directory walk merely met it."""


def guard_text(label: str, value: str) -> None:
    if LAN.search(value):
        raise Boundary(f"{label} contains a raw RFC1918 address")
    if BANNED.search(value):
        raise Boundary(f"{label} content matches banned explicit vocabulary "
                       "[redacted]")


def guard_path(label: str, raw: str) -> Path:
    p = Path(str(raw).strip())
    joined = "/".join(x.lower() for x in p.parts)
    for marker in PROTECTED_MARKERS:
        if marker in joined:
            raise Boundary(f"{label} points into a protected tree")
    if LAN.search(p.name.lower()):
        raise Boundary(f"{label} path segment is a raw RFC1918 address")
    return p


# ---------------------------------------------------------------- colour

def parse_hex(raw):
    """Return (r, g, b) ints 0-255 for #rgb / #rrggbb, else None.

    Deliberately strict: 4/8-digit alpha, rgb(), hsl(), named colours and
    color-mix() are NOT supported — every one of them needs a compositing or
    colour-space decision that belongs to the walker that owns that surface,
    not to a hex pair table. They are U1, never a pass."""
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not HEX.match(text):
        return None
    digits = text.lstrip("#")
    if len(digits) == 3:
        digits = "".join(ch * 2 for ch in digits)
    return (int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16))


def rel_luminance(rgb) -> float:
    """WCAG 2.x relative luminance, 0.04045 cutoff, never rounded."""
    out = 0.0
    for channel, weight in zip(rgb, (0.2126, 0.7152, 0.0722)):
        c = channel / 255.0
        lin = c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        out += weight * lin
    return out


def wcag_ratio(fg, bg) -> float:
    a, b = rel_luminance(fg), rel_luminance(bg)
    hi, lo = (a, b) if a >= b else (b, a)
    return (hi + 0.05) / (lo + 0.05)


def apca_y(rgb) -> float:
    """APCA 0.0.98G-4g luminance: sRGB^(2.4) with its own coefficients, then
    the documented soft toe below 0.022."""
    y = (0.2126729 * (rgb[0] / 255.0) ** 2.4
         + 0.7151522 * (rgb[1] / 255.0) ** 2.4
         + 0.0721750 * (rgb[2] / 255.0) ** 2.4)
    if y < 0.022:
        y = (0.022 - y) ** 1.414 + y
    return y


def apca_lc(fg, bg) -> float:
    """Signed APCA Lc: positive for dark text on a light background."""
    ytxt, ybg = apca_y(fg), apca_y(bg)
    if abs(ybg - ytxt) < 0.0005:
        return 0.0
    if ybg > ytxt:      # dark text on light background
        sapc = (ybg ** 0.56 - ytxt ** 0.57) * 1.14 - 0.027
    else:               # light text on dark background
        sapc = (ybg ** 0.65 - ytxt ** 0.62) * 1.14 + 0.027
    lc = sapc * 100.0
    return 0.0 if abs(lc) < 0.1 else lc


def apca_band(abs_lc: float) -> str:
    for floor, label in APCA_BANDS:
        if abs_lc >= floor:
            return label
    return "below any documented use"


def apca_minimum(role: str, size_px) -> float:
    if role == "large-text":
        return APCA_LARGE
    if role == "ui":
        return APCA_UI
    if size_px is not None and size_px >= APCA_FLOOR:
        return APCA_TEXT_BODY
    return APCA_TEXT_SMALL


# ---------------------------------------------------------------- input

def _pairs_of(payload, path: Path):
    if isinstance(payload, list):
        entries = payload
    elif isinstance(payload, dict):
        entries = None
        for key in PAIR_LIST_KEYS:
            if isinstance(payload.get(key), list):
                entries = payload[key]
                break
        if entries is None:
            raise NotAPairFile(f"{path.name}: no pair list "
                               f"(looked for {', '.join(PAIR_LIST_KEYS)})")
    else:
        raise NotAPairFile(f"{path.name}: root is neither list nor object")
    return entries


def load_pairs(path: Path) -> list:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputError(f"{path.name}: unreadable ({exc.strerror or exc})")
    # Guard the WHOLE document, not just the fields this tool consumes: a
    # value this tool ignores must not be a way to smuggle a boundary
    # violation past a per-field check.
    guard_text(f"{path.name} content", raw)
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise InputError(f"{path.name}: unparseable JSON ({exc.msg} at line "
                         f"{exc.lineno})")
    out = []
    for idx, entry in enumerate(_pairs_of(payload, path)):
        if not isinstance(entry, dict):
            raise InputError(f"{path.name}: pair {idx} is not an object")
        lower = {str(k).lower(): v for k, v in entry.items()}
        fg = lower.get("fg", lower.get("foreground", lower.get("text")))
        bg = lower.get("bg", lower.get("background", lower.get("surface")))
        if fg is None or bg is None:
            raise InputError(f"{path.name}: pair {idx} lacks fg/bg")
        role_raw = str(lower.get("role", lower.get("usage", "text"))).strip()
        role_raw = role_raw.lower()
        if role_raw not in ROLES:
            raise InputError(f"{path.name}: pair {idx} has unknown role "
                             f"{role_raw!r}")
        size = lower.get("size_px", lower.get("size", lower.get("font_px")))
        if size is not None:
            try:
                size = float(size)
            except (TypeError, ValueError):
                raise InputError(f"{path.name}: pair {idx} size_px is not a "
                                 "number")
            if size <= 0:
                raise InputError(f"{path.name}: pair {idx} size_px must be > 0")
        name = str(lower.get("name", lower.get("label", f"pair[{idx}]")))
        out.append({
            "file": path.name, "name": name, "fg": fg, "bg": bg,
            "role": ROLES[role_raw], "size_px": size,
        })
    return out


def collect(pairs, roots):
    files, explicit = [], set()
    for raw in pairs:
        path = guard_path("--pairs", raw)
        if not path.exists():
            raise InputError(f"--pairs not found: {path.name}")
        files.append(path)
        explicit.add(str(path))
    for raw in roots:
        root = guard_path("--root", raw)
        if not root.exists():
            raise InputError(f"--root not found: {root.name}")
        if root.is_file():
            files.append(root)
            explicit.add(str(root))
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            for name in sorted(filenames):
                if name.lower().endswith(".json"):
                    files.append(Path(dirpath) / name)
    records, skipped = [], []
    for path in sorted(set(files), key=lambda p: str(p)):
        guard_path("input file", str(path))
        try:
            if path.stat().st_size > MAX_BYTES:
                skipped.append({"file": path.name, "reason": "over 2 MiB"})
                continue
        except OSError as exc:
            raise InputError(f"{path.name}: unreadable ({exc.strerror or exc})")
        try:
            recs = load_pairs(path)
        except NotAPairFile:
            if str(path) in explicit:
                raise
            skipped.append({"file": path.name, "reason": "no pair list"})
            continue
        for rec in recs:
            guard_text(f"{path.name} fg", str(rec["fg"]))
            guard_text(f"{path.name} bg", str(rec["bg"]))
            guard_text(f"{path.name} name", rec["name"])
            records.append(rec)
    records.sort(key=lambda r: (r["file"], r["name"]))
    return records, skipped


# ---------------------------------------------------------------- grading

def grade(records, knobs):
    rows, findings = [], []
    by_law = {law: 0 for law in LAW_TEXT}

    def add(law, rec, message):
        by_law[law] += 1
        findings.append({
            "law": law, "severity": SEVERITY[law], "file": rec["file"],
            "name": rec["name"], "message": message,
        })

    for rec in records:
        fg, bg = parse_hex(rec["fg"]), parse_hex(rec["bg"])
        if fg is None or bg is None:
            add("U1", rec, "a colour is not #rgb/#rrggbb (alpha, functional "
                           "and named colours are out of scope, never a pass)")
            rows.append({
                "file": rec["file"], "name": rec["name"], "role": rec["role"],
                "size_px": rec["size_px"], "fg": rec["fg"], "bg": rec["bg"],
                "judgeable": False, "ratio": None, "verdict": "unjudgeable",
                "lc": None, "abs_lc": None, "apca_band": None,
                "apca_min": apca_minimum(rec["role"], rec["size_px"]),
                "aa_pass": None, "aaa_pass": None, "apca_pass": None,
                "margin_to_aa": None,
            })
            continue
        role = rec["role"]
        aa = knobs["aa_large"] if role != "text" else knobs["aa"]
        aaa = None if role == "ui" else (
            knobs["aaa_large"] if role == "large-text" else knobs["aaa"])
        ratio = wcag_ratio(fg, bg)
        lc = apca_lc(fg, bg)
        abs_lc = abs(lc)
        apca_min = apca_minimum(role, rec["size_px"])
        aa_pass = ratio >= aa
        aaa_pass = None if aaa is None else ratio >= aaa
        apca_pass = abs_lc >= apca_min
        if ratio < knobs["aa_large"]:
            add("T2", rec, f"ratio {ratio:.2f}:1 is under the "
                           f"{knobs['aa_large']:.2f}:1 floor")
        elif not aa_pass:
            add("T1", rec, f"ratio {ratio:.2f}:1 passes large text but not "
                           f"normal text at {aa:.2f}:1")
        if aa_pass and aaa_pass is False:
            add("T3", rec, f"ratio {ratio:.2f}:1 meets AA but not AAA at "
                           f"{aaa:.2f}:1")
        if not apca_pass:
            add("A1", rec, f"|Lc| {abs_lc:.2f} is under the {apca_min:.0f} "
                           f"minimum for {role}")
        if aa_pass != apca_pass:
            add("A2", rec, f"WCAG AA {'passes' if aa_pass else 'fails'} while "
                           f"APCA {'clears' if apca_pass else 'is under'} the "
                           f"role minimum")
        rows.append({
            "file": rec["file"], "name": rec["name"], "role": role,
            "size_px": rec["size_px"], "fg": rec["fg"], "bg": rec["bg"],
            "judgeable": True, "ratio": round(ratio, 2),
            "verdict": ("pass_aaa" if aaa_pass else
                        "pass_aa" if aa_pass else
                        "fail_normal" if ratio >= knobs["aa_large"] else
                        "fail_aa"),
            "lc": round(lc, 2), "abs_lc": round(abs_lc, 2),
            "apca_band": apca_band(abs_lc), "apca_min": apca_min,
            "aa_pass": aa_pass, "aaa_pass": aaa_pass, "apca_pass": apca_pass,
            "margin_to_aa": round(ratio - aa, 2),
        })

    seen = {}
    for row in rows:
        if not row["judgeable"]:
            continue
        key = frozenset({str(row["fg"]).strip().lower(),
                         str(row["bg"]).strip().lower()})
        seen.setdefault(key, []).append(row)
    for key in sorted(seen, key=lambda k: sorted(k)):
        group = seen[key]
        if len(group) < 2:
            continue
        abs_values = {row["abs_lc"] for row in group}
        if len(abs_values) < 2:
            continue
        for row in group:
            rec = {"file": row["file"], "name": row["name"]}
            add("P1", rec, f"both orders of this colour pair are present; "
                           f"ratio is identical at {row['ratio']:.2f}:1 while "
                           f"|Lc| ranges {min(abs_values):.2f}-"
                           f"{max(abs_values):.2f}")

    findings.sort(key=lambda f: (f["file"], f["name"], f["law"]))
    return rows, findings, by_law


def build_report(rows, findings, by_law, skipped, knobs, sources):
    errors = sum(1 for f in findings if f["severity"] == "error")
    return {
        "schema": SCHEMA,
        "tool": "contrast_ratio_table_cli.py",
        "inputs": [Path(str(s)).name for s in sources],
        "knobs": knobs,
        "skipped": skipped,
        "counts": {"pairs": len(rows),
                   "judgeable": sum(1 for r in rows if r["judgeable"]),
                   "findings": len(findings), "errors": errors,
                   "advisories": len(findings) - errors},
        "by_law": {k: v for k, v in by_law.items() if v},
        "laws": {k: {"severity": SEVERITY[k], "text": LAW_TEXT[k]}
                 for k in sorted(LAW_TEXT)},
        "rows": rows,
        "findings": findings,
    }


def render_md(report) -> str:
    lines = [
        "# Contrast ratio + APCA Lc table",
        "",
        f"- schema: `{report['schema']}`",
        f"- pairs: {report['counts']['pairs']} "
        f"({report['counts']['judgeable']} judgeable)",
        f"- findings: {report['counts']['findings']} "
        f"({report['counts']['errors']} errors, "
        f"{report['counts']['advisories']} advisories)",
        "",
        "| name | role | fg | bg | ratio | verdict | Lc | APCA band | "
        "min | models |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in report["rows"]:
        if not row["judgeable"]:
            lines.append(f"| {row['name']} | {row['role']} | {row['fg']} | "
                         f"{row['bg']} | — | unjudgeable | — | — | "
                         f"{row['apca_min']:.0f} | — |")
            continue
        models = ("agree" if row["aa_pass"] == row["apca_pass"]
                  else "DISAGREE")
        lines.append(
            f"| {row['name']} | {row['role']} | {row['fg']} | {row['bg']} | "
            f"{row['ratio']:.2f} | {row['verdict']} | {row['lc']:.2f} | "
            f"{row['apca_band']} | {row['apca_min']:.0f} | {models} |")
    lines += ["", "| law | severity | count |", "|---|---|---|"]
    for law in sorted(report["by_law"]):
        lines.append(f"| {law} | {SEVERITY[law]} | {report['by_law'][law]} |")
    if not report["by_law"]:
        lines.append("| — | — | 0 |")
    lines += ["", "| file | name | law | message |", "|---|---|---|---|"]
    for f in report["findings"]:
        lines.append(f"| {f['file']} | {f['name']} | {f['law']} | "
                     f"{f['message']} |")
    if not report["findings"]:
        lines.append("| — | — | — | clean |")
    lines.append("")
    return "\n".join(lines)


def atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


# ---------------------------------------------------------------- cli

def run(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="contrast_ratio_table_cli.py",
        description="WCAG 2.2 ratio and APCA Lc grade table for declared hex "
                    "foreground/background pairs.")
    ap.add_argument("--pairs", action="append", default=[],
                    help="pair JSON file (repeatable)")
    ap.add_argument("--root", action="append", default=[],
                    help="directory of pair JSON files (repeatable)")
    ap.add_argument("--aa", type=float, default=DEFAULT_AA)
    ap.add_argument("--aa-large", type=float, default=DEFAULT_AA_LARGE)
    ap.add_argument("--aaa", type=float, default=DEFAULT_AAA)
    ap.add_argument("--aaa-large", type=float, default=DEFAULT_AAA_LARGE)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json-out", help="write the payload JSON here")
    ap.add_argument("--md-out", help="write the Markdown report here")
    args = ap.parse_args(argv)

    try:
        if not args.pairs and not args.root:
            raise InputError("at least one --pairs or --root is required")
        for name, value in (("--aa", args.aa),
                            ("--aa-large", args.aa_large),
                            ("--aaa", args.aaa),
                            ("--aaa-large", args.aaa_large)):
            if value < 1:
                raise InputError(f"{name} must be >= 1")
        if args.aa_large > args.aa:
            raise InputError("--aa-large must be <= --aa")
        if args.aaa < args.aa:
            raise InputError("--aaa must be >= --aa")
        if args.aaa_large < args.aa_large:
            raise InputError("--aaa-large must be >= --aa-large")
        knobs = {"aa": args.aa, "aa_large": args.aa_large, "aaa": args.aaa,
                 "aaa_large": args.aaa_large,
                 "strict_advisories": bool(args.strict_advisories)}
        records, skipped = collect(args.pairs, args.root)
        rows, findings, by_law = grade(records, knobs)
        report = build_report(rows, findings, by_law, skipped, knobs,
                              list(args.pairs) + list(args.root))
    except InputError as exc:
        print(f"input law: {exc}", file=sys.stderr)
        return 2

    for out, text in ((args.json_out,
                       json.dumps(report, indent=2, sort_keys=True) + "\n"),
                      (args.md_out, render_md(report))):
        if out:
            try:
                atomic_write(Path(out), text)
            except OSError as exc:
                print(f"output law: {exc.strerror or exc}", file=sys.stderr)
                return 2

    counts = report["counts"]
    print(f"{SCHEMA}: {counts['pairs']} pairs "
          f"({counts['judgeable']} judgeable), {counts['errors']} errors, "
          f"{counts['advisories']} advisories")
    for law in sorted(report["by_law"]):
        print(f"  {law} {report['by_law'][law]:>4}  {SEVERITY[law]}")
    if counts["errors"] or (args.strict_advisories and counts["advisories"]):
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run())
    except Boundary as exc:
        print(f"boundary law: {exc}", file=sys.stderr)
        sys.exit(3)
