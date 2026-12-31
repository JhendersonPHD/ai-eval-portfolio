#!/usr/bin/env python3
r"""breakpoint_token_spec_cli.py — mm2 W369: responsive breakpoint spec checker.

Offline, stdlib-only, no clock, no RNG, byte-deterministic CLI that audits a
SYNTHETIC design/layout TOKEN JSON definition (the artifact a design system
ships, not the CSS it compiles to) for two things a human reviewer cannot
eyeball across three breakpoint tables:

  1. SPACING-SCALE CONTINUITY per viewport, and consistency of the token set
     ACROSS viewports (mobile / tablet / desktop).
  2. MINIMUM TOUCH-TARGET DIMENSIONS per viewport (WCAG 2.5.5, 44x44 CSS px).

Usage:
  python3 scripts/breakpoint_token_spec_cli.py --file spec.json
      [--json-out out.json] [--md-out out.md] [--strict-advisories]
      [--viewports mobile,tablet,desktop] [--touch-viewports mobile,tablet]
      [--min-target 44] [--min-ratio 1.25] [--max-ratio 3.0] [--root-fz 16]

Input schema (synthetic-layout-tokens/v1):
  {
    "viewports": [{"name": "mobile", "min_width": 0}, ...],
    "spacing_scale": {"mobile": {"space-1": "4px", "space-2": 8, ...}, ...},
    "touch_targets": {"mobile": {"button": {"width": 44, "height": 44},
                                 "tag":   {"width": 28, "height": 28,
                                           "inline": true}}, ...}
  }
  - values: number (px), "Npx", "Nrem"/"Nem" (x --root-fz); "auto", "100%",
    calc()/var() chains are UNRESOLVED: counted in census, never convicted
    and never granted compliance (house precedent W354 A6).

Laws (errors move rc to 1)
  S1 spacing_token_missing  a spacing token declared in one required viewport
                            is absent from another — the scale is discontinuous
                            across the breakpoint, so `space-5` silently paints
                            nothing at desktop.
  S2 scale_order_inversion  along the declared token ORDER, a step is strictly
                            smaller than the previous step: the named ladder
                            runs backwards (space-3 > space-4 in value).
  S3 continuity_break       consecutive distinct step values with ratio
                            v(n+1)/v(n) < --min-ratio (two steps that render
                            identically — 16px vs 17px is not a step) or
                            > --max-ratio (a missing rung — 16px jumps to 64px).
  T1 undersized_target      a touch-target component whose width OR height is
                            below --min-target (default 44, WCAG 2.5.5) in a
                            viewport listed in --touch-viewports.

Advisories (never move rc unless --strict-advisories)
  S4 viewport_shrink        the same token's value decreases as viewport
                            min_width increases (density-first is a real
                            choice — counted, not convicted).
  T2 hairline_target        target passes --min-target by <= 4 px: rounding,
                            box-sizing or a 1px border flips it to a fail.
  A1 exempt_census          inline/exempt components skipped by T1 (WCAG
                            2.5.5 Inline exception); census only.

Exit codes
  0 clean (advisory-only) | 1 any S/T error (or any advisory w/ --strict)
  2 input law: missing/unreadable/not-JSON file, viewports absent or malformed,
    a required viewport name not declared, a scale keyed to an undeclared
    viewport, no spacing steps at all (vacuous is never green), unparseable
    target dims, bad knob (--min-ratio <= 1, --min-ratio >= --max-ratio,
    --min-target <= 0, empty --viewports)
  3 boundary: protected tree refused (path NEVER echoed), raw RFC1918 address
    in the argument, banned explicit token in the scanned content.

Sources (verified against house-lineage citations 2026-12-29; live search_hub
queries on this date returned only generic portals, so the normative text is
taken from the W3C specs themselves):
  https://www.w3.org/TR/WCAG22/#target-size-enhanced  — 44x44 CSS px.
  https://www.w3.org/TR/WCAG22/#target-size-minimum   — 24 px, 2.5.8 spacing.
  https://m3.material.io/styles/layout/spacing-tokens — stepped 4dp scale.
  https://tailwindcss.com/docs/customizing-spacing    — scale continuity intent.
Schema: l3-portfolio/breakpoint-token-spec/v1
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

VERSION = "1.0.0"
TOOL = "breakpoint_token_spec_cli.py"
SCHEMA = "l3-portfolio/breakpoint-token-spec/v1"
LAW_ORDER = ("S1", "S2", "S3", "S4", "T1", "T2", "A1")
LAW_CODE = {
    "S1": "spacing_token_missing",
    "S2": "scale_order_inversion",
    "S3": "continuity_break",
    "S4": "viewport_shrink",
    "T1": "undersized_target",
    "T2": "hairline_target",
    "A1": "exempt_census",
}
SEVERITY = {"S1": "error", "S2": "error", "S3": "error",
            "S4": "advisory", "T1": "error", "T2": "advisory",
            "A1": "advisory"}
HAIRLINE_BAND = 4.0           # px above the floor that still counts fragile
SOURCES = [
    "https://www.w3.org/TR/WCAG22/#target-size-enhanced",
    "https://www.w3.org/TR/WCAG22/#target-size-minimum",
    "https://m3.material.io/styles/layout/spacing-tokens",
    "https://tailwindcss.com/docs/customizing-spacing",
]

PROTECTED_PREFIXES = (Path("/home/jonathon/ZWork"),
                      Path("/home/jonathon/Probate"),
                      Path("/mnt/backup"))
BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")
_LAN_RE = re.compile(
    r"(?<![\d.])(?:"
    r"10(?:\.\d{1,3}){3}"
    r"|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}"
    r")(?![\d.])")

_LEN_RE = re.compile(r"^(\d+(?:\.\d+)?)(px|rem|em)?$")
_UNRESOLVED_WORDS = {"auto", "inherit", "initial", "unset", "revert", "none"}


class InputLaw(Exception):
    """rc 2 — invocation or input problem."""


class BoundaryLaw(Exception):
    """rc 3 — protected tree / LAN literal / banned vocabulary."""


def check_boundary_arg(raw: str) -> None:
    for pre in PROTECTED_PREFIXES:
        if str(raw).startswith(str(pre)):
            raise BoundaryLaw("protected tree refused")
    if _LAN_RE.search(raw):
        raise BoundaryLaw("raw LAN address in argument")


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def atomic_write(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(payload, encoding="utf-8")
    tmp.replace(path)


def resolve_len(value: Any, root_fz: float) -> Tuple[Optional[float], str]:
    """Return (px, state) where state is 'ok' | 'unresolved' | 'bad'."""
    if isinstance(value, bool):
        return None, "bad"
    if isinstance(value, (int, float)):
        return float(value), "ok"
    if isinstance(value, str):
        low = value.strip().lower()
        if low in _UNRESOLVED_WORDS or "(" in low or "%" in low:
            return None, "unresolved"
        m = _LEN_RE.match(low)
        if m:
            n = float(m.group(1))
            unit = m.group(2) or "px"
            return (n * root_fz if unit in ("rem", "em") else n), "ok"
        return None, "bad"
    return None, "bad"


def parse_spec(raw_text: str, required: List[str]) -> Dict[str, Any]:
    """Validate the whole input shape; raise InputLaw on any structural lie."""
    try:
        doc = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise InputLaw(f"spec is not valid JSON: {exc.msg}") from exc
    if not isinstance(doc, dict):
        raise InputLaw("spec top level must be an object")
    vps = doc.get("viewports")
    if not isinstance(vps, list) or not vps:
        raise InputLaw('spec needs a non-empty "viewports" list')
    declared: List[Tuple[str, float]] = []
    seen = set()
    for vp in vps:
        if not isinstance(vp, dict) or not isinstance(vp.get("name"), str):
            raise InputLaw("each viewport needs a string name")
        name = vp["name"].strip()
        if not name:
            raise InputLaw("viewport name must be non-empty")
        if name.lower() in seen:
            raise InputLaw(f"duplicate viewport name {name!r}")
        seen.add(name.lower())
        mw = vp.get("min_width", 0)
        if not isinstance(mw, (int, float)) or isinstance(mw, bool) or mw < 0:
            raise InputLaw(f"viewport {name!r} min_width must be >= 0")
        declared.append((name, float(mw)))
    dset = {n.lower() for n, _ in declared}
    missing = [r for r in required if r.lower() not in dset]
    if missing:
        raise InputLaw(
            "required viewport(s) not declared: " + ", ".join(missing))
    scales = doc.get("spacing_scale", {})
    targets = doc.get("touch_targets", {})
    if not isinstance(scales, dict) or not isinstance(targets, dict):
        raise InputLaw("spacing_scale and touch_targets must be objects")
    for key in list(scales) + list(targets):
        if key.lower() not in dset:
            raise InputLaw(f"scale keyed to undeclared viewport {key!r}")
    for name, table in scales.items():
        if not isinstance(table, dict):
            raise InputLaw(f"spacing_scale[{name!r}] must be an object")
        for tok, val in table.items():
            _, state = resolve_len(val, 16.0)
            if state == "bad":
                raise InputLaw(
                    f"spacing_scale[{name!r}][{tok!r}] is not a length")
    for name, table in targets.items():
        if not isinstance(table, dict):
            raise InputLaw(f"touch_targets[{name!r}] must be an object")
        for comp, cs in table.items():
            if not isinstance(cs, dict):
                raise InputLaw(
                    f"touch_targets[{name!r}][{comp!r}] must be an object")
            if cs.get("inline") or cs.get("exempt"):
                continue
            for dim in ("width", "height"):
                _, state = resolve_len(cs.get(dim), 16.0)
                if state == "bad":
                    raise InputLaw(
                        f"touch_targets[{name!r}][{comp!r}].{dim} "
                        "is not a length")
    if not any(t for t in scales.values()):
        raise InputLaw("no spacing tokens anywhere in scope (vacuous run)")
    return {"viewports": declared, "spacing_scale": scales,
            "touch_targets": targets}


def audit(spec: Dict[str, Any], required: List[str],
          touch_vps: List[str], min_target: float, min_ratio: float,
          max_ratio: float, root_fz: float) -> Dict[str, Any]:
    declared = spec["viewports"]
    vmin = {n.lower(): w for n, w in declared}
    scales = spec["spacing_scale"]
    targets = spec["touch_targets"]
    findings: List[Dict[str, Any]] = []
    census = {
        "viewport_pairs_checked": max(len(required) - 1, 0) *
        sum(len(v) for v in scales.values() if v),
        "tokens_seen": 0,
        "values_measured": 0,
        "values_unresolved": 0,
        "components_seen": 0,
        "components_exempt": 0,
        "components_unresolved": 0,
    }

    def add(law: str, **row: Any) -> None:
        findings.append({"law": law, "code": LAW_CODE[law],
                         "severity": SEVERITY[law], **row})

    # ---- spacing axes ----------------------------------------------------
    order: List[str] = []            # token order across viewports (first-seen)
    per_vp: Dict[str, List[Tuple[str, Optional[float]]]] = {}
    for vp in required:
        table = scales.get(vp, {}) or {}
        rows: List[Tuple[str, Optional[float]]] = []
        for tok, val in table.items():
            px, state = resolve_len(val, root_fz)
            if state == "unresolved":
                census["values_unresolved"] += 1
                rows.append((tok, None))
            else:
                census["values_measured"] += 1
                rows.append((tok, px))
            if tok not in order:
                order.append(tok)
        per_vp[vp] = rows
    census["tokens_seen"] = len(order)

    present = {vp: {t for t, _ in per_vp[vp]} for vp in required}
    for tok in order:
        have = [vp for vp in required if tok in present[vp]]
        lack = [vp for vp in required if tok not in present[vp]]
        if lack and have:
            add("S1", token=tok, present_in=have, missing_from=lack)

    for vp in required:
        seq = [(t, v) for t, v in per_vp[vp] if v is not None]
        for (ta, va), (tb, vb) in zip(seq, seq[1:]):
            if vb < va:
                add("S2", viewport=vp, token_before=ta, token_after=tb,
                    value_before=round(va, 3), value_after=round(vb, 3))
        # continuity on the sorted distinct ladder
        rungs = [v for v in sorted({v for _, v in seq}) if v > 0]
        for a, b in zip(rungs, rungs[1:]):
            ratio = b / a
            if ratio < 1.0 + 1e-12:
                continue
            if ratio < min_ratio:
                add("S3", viewport=vp, kind="collapse",
                    from_px=round(a, 3), to_px=round(b, 3),
                    ratio=round(ratio, 4), bound=min_ratio)
            elif ratio > max_ratio:
                add("S3", viewport=vp, kind="gap",
                    from_px=round(a, 3), to_px=round(b, 3),
                    ratio=round(ratio, 4), bound=max_ratio)
        # cross-viewport growth
        for tok in order:
            if tok not in present[vp]:
                continue
            va = dict(per_vp[vp]).get(tok)
            if va is None:
                continue
            for other in required:
                if vmin[other] <= vmin[vp] or other == vp:
                    continue
                vb = dict(per_vp[other]).get(tok)
                if vb is not None and vb < va:
                    add("S4", token=tok, viewport_small=vp,
                        viewport_large=other, small_px=round(va, 3),
                        large_px=round(vb, 3))

    # ---- touch axis ------------------------------------------------------
    comps: List[str] = []
    for vp in touch_vps:
        for comp in (targets.get(vp, {}) or {}):
            if comp not in comps:
                comps.append(comp)
    for comp in comps:
        census["components_seen"] += 1
        exempt_vp = None
        for vp in touch_vps:
            cs = (targets.get(vp, {}) or {}).get(comp)
            if isinstance(cs, dict) and (cs.get("inline") or
                                         cs.get("exempt")):
                exempt_vp = vp
                break
        if exempt_vp is not None:
            census["components_exempt"] += 1
            add("A1", component=comp, viewport=exempt_vp,
                reason="inline" if (targets[exempt_vp][comp].get("inline"))
                else "exempt")
            continue
        for vp in touch_vps:
            table = targets.get(vp, {}) or {}
            if comp not in table:
                add("S1", token=comp, axis="touch", present_in=[
                    v for v in touch_vps if comp in (targets.get(v) or {})],
                    missing_from=[vp])
                continue
            cs = table[comp]
            dims: Dict[str, float] = {}
            pending = False
            for dim in ("width", "height"):
                px, state = resolve_len(cs.get(dim), root_fz)
                if state != "ok" or px is None:
                    pending = True
                else:
                    dims[dim] = px
            if pending:
                census["components_unresolved"] += 1
                continue
            fails = [d for d in ("width", "height")
                     if dims[d] < min_target]
            if fails:
                add("T1", component=comp, viewport=vp, width=dims["width"],
                    height=dims["height"], failing=fails, floor=min_target)
            else:
                margin = round(min(dims["width"], dims["height"])
                               - min_target, 3)
                if margin <= HAIRLINE_BAND:
                    add("T2", component=comp, viewport=vp,
                        width=dims["width"], height=dims["height"],
                        margin=margin, floor=min_target)

    by_law = {law: 0 for law in LAW_ORDER}
    for f in findings:
        by_law[f["law"]] += 1
    findings.sort(key=lambda f: (LAW_ORDER.index(f["law"]),
                                 json.dumps(f, sort_keys=True)))
    errors = [f for f in findings if f["severity"] == "error"]
    advisories = [f for f in findings if f["severity"] == "advisory"]
    return {
        "tool": TOOL, "version": VERSION, "schema": SCHEMA,
        "viewports": required, "touch_viewports": touch_vps,
        "knobs": {"min_target": min_target, "min_ratio": min_ratio,
                  "max_ratio": max_ratio, "root_fz": root_fz,
                  "hairline_band": HAIRLINE_BAND, "strict_advisories": None},
        "census": census, "by_law": by_law,
        "counts": {"errors": len(errors), "advisories": len(advisories)},
        "findings": findings,
    }


def render(report: Dict[str, Any], rc: int) -> str:
    lines = [
        f"# {TOOL} — breakpoint token spec",
        "",
        f"schema `{report['schema']}` · viewports "
        f"{', '.join(report['viewports'])} · touch "
        f"{', '.join(report['touch_viewports'])} · exit {rc}",
        "",
        f"- errors {report['counts']['errors']} · advisories "
        f"{report['counts']['advisories']} · tokens "
        f"{report['census']['tokens_seen']} · components "
        f"{report['census']['components_seen']} (exempt "
        f"{report['census']['components_exempt']}, unresolved "
        f"{report['census']['components_unresolved']}) · unresolved lengths "
        f"{report['census']['values_unresolved']}",
        "",
    ]
    for law in LAW_ORDER:
        rows = [f for f in report["findings"] if f["law"] == law]
        if not rows:
            continue
        lines.append(f"## {law} {LAW_CODE[law]} "
                     f"({SEVERITY[law]}) — {len(rows)}")
        for f in rows[:25]:
            detail = ", ".join(
                f"{k}={f[k]}" for k in f
                if k not in ("law", "code", "severity"))
            lines.append(f"- {detail}")
        if len(rows) > 25:
            lines.append(f"- … {len(rows) - 25} more")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL, description="responsive breakpoint token spec checker")
    ap.add_argument("--file", required=True, help="token spec JSON")
    ap.add_argument("--viewports", default="mobile,tablet,desktop")
    ap.add_argument("--touch-viewports", default="mobile,tablet")
    ap.add_argument("--min-target", type=float, default=44.0)
    ap.add_argument("--min-ratio", type=float, default=1.25)
    ap.add_argument("--max-ratio", type=float, default=3.0)
    ap.add_argument("--root-fz", type=float, default=16.0)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    args = ap.parse_args(argv)

    required = [v.strip() for v in args.viewports.split(",") if v.strip()]
    touch_vps = [v.strip() for v in args.touch_viewports.split(",")
                 if v.strip()]
    try:
        if not required:
            raise InputLaw("--viewports resolved to nothing")
        if not touch_vps:
            raise InputLaw("--touch-viewports resolved to nothing")
        if args.min_ratio <= 1.0:
            raise InputLaw("--min-ratio must be > 1")
        if args.min_ratio >= args.max_ratio:
            raise InputLaw("--min-ratio must be < --max-ratio")
        if args.min_target <= 0:
            raise InputLaw("--min-target must be > 0")
        if args.root_fz <= 0:
            raise InputLaw("--root-fz must be > 0")
        for raw in (args.file,) + tuple(required) + tuple(touch_vps):
            check_boundary_arg(raw)
        path = Path(args.file).expanduser()
        if not path.is_file():
            raise InputLaw(f"--file not found: {args.file!r}")
        raw_text = path.read_text(encoding="utf-8", errors="replace")
        hit = sfw_scan(raw_text)
        if hit:
            raise BoundaryLaw("banned token [redacted] in scanned content")
        spec = parse_spec(raw_text, required)
        touch_unknown = [v for v in touch_vps if v not in
                         {n for n, _ in spec["viewports"]}]
        if touch_unknown:
            raise InputLaw("--touch-viewports names undeclared viewport: "
                           + ", ".join(touch_unknown))
        report = audit(spec, required, touch_vps, args.min_target,
                       args.min_ratio, args.max_ratio, args.root_fz)
        report["knobs"]["strict_advisories"] = args.strict_advisories
        report["source"] = str(path)
        rc = 1 if (report["counts"]["errors"] or
                   (args.strict_advisories and
                    report["counts"]["advisories"])) else 0
        report["exit"] = rc
    except InputLaw as exc:
        print(f"input law: {exc}", file=sys.stderr)
        return 2
    except BoundaryLaw as exc:
        print(f"boundary: {exc}", file=sys.stderr)
        return 3
    if args.json_out:
        atomic_write(Path(args.json_out).expanduser(),
                     json.dumps(report, sort_keys=True, indent=1) + "\n")
    if args.md_out:
        atomic_write(Path(args.md_out).expanduser(), render(report, rc))
    print(render(report, rc))
    return rc


if __name__ == "__main__":
    sys.exit(main())
