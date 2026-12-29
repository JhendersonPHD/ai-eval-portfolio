#!/usr/bin/env python3
"""spacing_scale_audit_cli — CSS spacing-token grid-multiple & off-scale auditor.

Answers: every margin/padding/gap/inset value in a stylesheet set, measured in
px at a declared root font-size, and checked against a spacing grid (default
4px, Tailwind's --spacing unit) or an explicit declared scale. Off-grid values
become errors (E1) or outliers (E2); unresolvable paints (var()/calc() chains,
relative units) raise A6 and claim NO compliance. Laws:

  E1 off_grid        value within outlier distance of the nearest grid step
  E2 outlier         value at or beyond --outlier-px from any allowed step
  A1 off_scale_on_grid  (only with --scale) multiple of --grid but not of scale
  A2 token_off_grid     :root spacing-named token whose value is off grid
  A3 magic_cluster      off-grid literal repeated >= --magic-count times
  A4 token_unused       spacing token defined but never referenced
  A5 name_value_mismatch --space-N style token whose value != N * grid
  A6 unresolved           a value this tool cannot measure; no ratio claimed

Exit codes: 0 clean, 1 >=1 error (or any finding with --strict), 2 input law.
Stdlib only, offline, no clock, byte-deterministic.
Schema: l3-portfolio/spacing-scale-audit/v1
Sources:
  https://atlassian.design/foundations/spacing
  https://tailwindcss.com/docs/width  (--spacing theme variable, 0.25rem unit)
  https://www.w3.org/TR/css-values-4/ (length units, calc(), var())
"""

from __future__ import annotations

import argparse
import json
import re
import sys

TOOL = "spacing_scale_audit_cli"
VERSION = "1.0.0"
SCHEMA = "l3-portfolio/spacing-scale-audit/v1"
SOURCES = [
    "https://atlassian.design/foundations/spacing",
    "https://tailwindcss.com/docs/width",
    "https://www.w3.org/TR/css-values-4/",
]

SIZES = {
    "tool": TOOL,
    "version": VERSION,
    "schema": SCHEMA,
    "sources": SOURCES,
}

ERROR_LAWS = {"E1", "E2"}
ADVISORY_LAWS = {"A1", "A2", "A3", "A4", "A5", "A6"}

LAW_TEXT = {
    "E1": "off_grid — a measured spacing value is not a multiple of the grid",
    "E2": "outlier — a measured spacing value is far from every allowed step",
    "A1": "off_scale_on_grid — multiple of the grid but not of the declared scale",
    "A2": "token_off_grid — a spacing-named custom property is off grid",
    "A3": "magic_cluster — an off-grid literal repeats across the stylesheet set",
    "A4": "token_unused — a spacing custom property is defined, never referenced",
    "A5": "name_value_mismatch — --space-N style token disagrees with N * grid",
    "A6": "unresolved — a value this tool cannot measure; no compliance claimed",
}

# properties whose slots are spacing (all margin/padding/gap/inset families)
SPACING_PROP = re.compile(
    r"^(?:scroll-)?(?:margin|padding|inset)(?:-[a-z][a-z-]*)?$"
    r"|^(?:(?:row|column)-)?gap$|^grid-gap$|^gap-(?:column|row)$"
    r"|^(?:margin|padding)-(?:block|inline)(?:-(?:start|end))?$"
    r"|^inset-(?:block|inline)(?:-(?:start|end))?$",
)
SKIP_KEYWORDS = {
    "auto", "inherit", "initial", "unset", "revert", "revert-layer", "none",
    "0", "", "thick", "thin",
}
LENGTH_UNIT = re.compile(r"^([+-]?(?:\d+\.?\d*|\.\d+))(px|rem|em|%)$")
VAR_REF = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,\s*(.+))?\)$", re.DOTALL)
TOKEN_DEF = re.compile(r"(--[A-Za-z0-9-]+)\s*:\s*([^;{}]+)")
SPACING_TOKEN_NAME = re.compile(
    r"^--(?:space|spacing|gap|pad|padding|margin|gutter|indent|mt|mb|ml|mr|m|s)"
    r"(?:-|$|\d)", re.IGNORECASE
)
NAMED_STEP = re.compile(r"^--(?:space|spacing|gap|pad|s)-(\d+)(?:-|$)", re.IGNORECASE)
STYLE_BLOCK = re.compile(r"<\s*style[^>]*>(.*?)<\s*/\s*style\s*>", re.DOTALL | re.IGNORECASE)
DECL = re.compile(r"([a-zA-Z-][a-zA-Z0-9-]*|--[\w-]+)\s*:\s*([^;{}]+)")
COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)


def die(msg: str) -> int:
    print(f"input law: {msg}", file=sys.stderr)
    return 2


def _clip(text: str, limit: int = 72) -> str:
    return text if len(text) <= limit else text[:limit] + "…"


def strip_comments(text: str) -> str:
    # keep line count stable so line numbers survive comment removal
    def blank(m: re.Match) -> str:
        return re.sub(r"[^\n]", " ", m.group(0))

    return COMMENT.sub(blank, text)


def css_sources(paths: list[str]) -> dict[str, str]:
    """file -> CSS text. .html inputs contribute only their <style> blocks."""
    out: dict[str, str] = {}
    for path in paths:
        try:
            raw = open(path, encoding="utf-8", errors="replace").read()
        except OSError as exc:
            raise SystemExit(die(f"unreadable file {path}: {exc.strerror}"))
        if path.lower().endswith((".html", ".htm")):
            blocks = STYLE_BLOCK.findall(raw)
            out[path] = "\n".join(blocks)
        else:
            out[path] = strip_comments(raw)
    return out


def split_slots(value: str) -> list[str]:
    """split a declaration value on whitespace outside functions/brackets."""
    slots, depth, cur = [], 0, []
    for ch in value:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch.isspace() and depth == 0:
            if cur:
                slots.append("".join(cur))
                cur = []
        else:
            cur.append(ch)
    if cur:
        slots.append("".join(cur))
    return slots


def _num(text: str) -> float | None:
    try:
        return float(text)
    except ValueError:
        return None


def measure(slot: str, root_px: float, tokens: dict[str, str],
            seen: frozenset[str] = frozenset()):
    """(px, kind) kind in {ok, contextual, unresolved}. ok covers 0 too."""
    if slot.lower() in SKIP_KEYWORDS:
        return 0.0, "ok" if slot == "0" else "skip"
    m = LENGTH_UNIT.match(slot)
    if m:
        n, unit = float(m.group(1)), m.group(2)
        if unit == "%":
            return n, "contextual"
        return n * (root_px if unit in ("rem", "em") else 1.0), "ok"
    if slot.startswith("calc(") and slot.endswith(")"):
        return _measure_calc(slot[5:-1], root_px, tokens, seen)
    vm = VAR_REF.match(slot)
    if vm:
        name, fallback = vm.group(1), vm.group(2)
        if name not in seen and name in tokens:
            inner = split_slots(tokens[name])
            if len(inner) == 1:
                px, kind = measure(inner[0], root_px, tokens, seen | {name})
                if kind == "ok":
                    return px, "ok"
        if fallback:
            return measure(fallback.strip(), root_px, tokens, seen | {name})
        return 0.0, "unresolved"
    return 0.0, "unresolved"


def _measure_calc(expr: str, root_px: float, tokens: dict[str, str],
                  seen: frozenset[str]):
    """additive/subtractive calc over measurable absolutes; else unresolved."""
    total, sign, i = 0.0, 1.0, 0
    expr = expr.strip()
    while i < len(expr):
        if expr[i].isspace():
            i += 1
            continue
        if expr[i] in "+-":
            # a sign belongs to the next term unless the tail ends in a number
            j = i + 1
            while j < len(expr) and expr[j].isspace():
                j += 1
            if j < len(expr) and not (expr[i] == "-" and i == 0):
                sign = 1.0 if expr[i] == "+" else -1.0
                i = j
                continue
            if i == 0 and expr[i] == "-":
                i += 1
                sign = -1.0
                continue
        # scan a term: number+unit, var(), nested calc()
        depth, k = 0, i
        while k < len(expr):
            ch = expr[k]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif expr[k:].startswith("var("):
                depth += 1
                k += 3
            if depth == 0 and ch in " \t" and k > i:
                break
            k += 1
            if depth == 0 and k <= i:
                k = i + 1
        term = expr[i:k].strip()
        if not term:
            return 0.0, "unresolved"
        if term.startswith("var("):
            vm = VAR_REF.match(term)
            if vm and vm.group(1) in tokens and vm.group(1) not in seen:
                px, kind = measure(tokens[vm.group(1)].strip(), root_px, tokens,
                                   seen | {vm.group(1)})
                if kind != "ok":
                    return 0.0, "unresolved"
                total += sign * px
            else:
                return 0.0, "unresolved"
        elif term.startswith("calc(") and term.endswith(")"):
            px, kind = _measure_calc(term[5:-1], root_px, tokens, seen)
            if kind != "ok":
                return 0.0, "unresolved"
            total += sign * px
        else:
            lm = LENGTH_UNIT.match(term)
            if not lm or lm.group(2) == "%":
                return 0.0, "unresolved"
            total += sign * float(lm.group(1)) * (root_px if lm.group(2) in ("rem", "em") else 1.0)
        i = k
        sign = 1.0
    return total, "ok"


def load_tokens(files: dict[str, str]) -> dict[str, str]:
    """custom-property -> value map, last definition wins."""
    tokens: dict[str, str] = {}
    for _path, text in files.items():
        for m in TOKEN_DEF.finditer(strip_comments(text)):
            tokens[m.group(1)] = m.group(2).strip()
    return tokens


def nearest(value: float, steps: list[float]) -> tuple[float, float]:
    """(distance, step) distance from value to the nearest allowed step."""
    best, bstep = float("inf"), 0.0
    for s in steps:
        d = abs(value - s)
        if d < best - 1e-12:
            best, bstep = d, s
    return best, bstep


def grid_steps(value: float, grid: float) -> tuple[float, float]:
    k = round(value / grid)
    step = k * grid
    return abs(value - step), step


def parse_scale(spec: str | None) -> list[float] | None:
    if not spec:
        return None
    out = []
    for chunk in spec.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        n = _num(chunk)
        if n is None or n < 0:
            raise SystemExit(die(f"bad --scale value {chunk!r}"))
        out.append(n)
    if not out:
        raise SystemExit(die("--scale had no numeric values"))
    return sorted(out)


def scale_from_tokens(files: dict[str, str], root_px: float) -> list[float]:
    """allowed steps implied by spacing-named custom properties, deduped."""
    tokens = load_tokens(files)
    steps: list[float] = []
    for name, value in tokens.items():
        if not SPACING_TOKEN_NAME.match(name):
            continue
        slots = split_slots(value)
        if len(slots) != 1:
            continue
        others = {k: v for k, v in tokens.items() if k != name}
        px, kind = measure(slots[0], root_px, others)
        if kind == "ok" and abs(px) > 1e-9:
            steps.append(abs(px))
    return sorted(set(steps))


def _finding(law: str, where: str, detail: dict) -> dict:
    return {"law": law, "where": where, "message": LAW_TEXT[law],
            "severity": "error" if law in ERROR_LAWS else "advisory",
            "detail": detail}


def audit(files: dict[str, str], opts: dict) -> tuple[list[dict], dict]:
    grid: float = opts["grid"]
    root_px: float = opts["root_px"]
    tol: float = opts["tol_px"]
    outlier: float = opts["outlier_px"]
    scale: list[float] | None = opts["scale"]
    magic_count: int = opts["magic_count"]
    tokens = load_tokens(files)
    refs: dict[str, int] = {}
    findings: list[dict] = []
    records: dict[str, dict] = {}
    offgrid_counts: dict[float, list[str]] = {}

    for path, text in sorted(files.items()):
        clean = strip_comments(text)
        for m in DECL.finditer(clean):
            prop, value = m.group(1).strip(), m.group(2).strip()
            line = clean.count("\n", 0, m.start()) + 1
            for vm in re.finditer(r"var\(\s*(--[\w-]+)", value):
                refs[vm.group(1)] = refs.get(vm.group(1), 0) + 1
            if prop.startswith("--"):
                continue
            # a token referenced by ANY declaration is in use: A4 must not flag
            # design-namespace tokens consumed by non-spacing properties
            if not SPACING_PROP.match(prop):
                continue
            slots = split_slots(value)
            if len(slots) > 4:
                findings.append(_finding("A6", f"{path}:{line} {prop}",
                                         {"paint": _clip(value),
                                          "reason": "more than 4 slots; not a spacing shorthand"}))
                continue
            rec = records.setdefault(path, {"file": path, "values": [],
                                            "counts": {"decls": 0, "ok": 0,
                                                       "contextual": 0, "unresolved": 0}})
            for slot in slots:
                rec["counts"]["decls"] += 1
                px, kind = measure(slot, root_px, tokens)
                if kind == "skip":
                    continue
                if kind == "contextual":
                    rec["counts"]["contextual"] += 1
                    findings.append(_finding("A6", f"{path}:{line} {prop}",
                                             {"paint": _clip(slot), "kind": "contextual",
                                              "reason": "percentage resolves against the "
                                                        "containing box; no grid verdict"}))
                    continue
                if kind == "unresolved":
                    rec["counts"]["unresolved"] += 1
                    findings.append(_finding("A6", f"{path}:{line} {prop}",
                                             {"paint": _clip(slot), "kind": "unresolved",
                                              "reason": "var()/calc()/unit this tool cannot "
                                                        "measure; no compliance claimed"}))
                    continue
                if abs(px) < 1e-9:
                    rec["counts"]["ok"] += 1
                    continue
                dist, step = grid_steps(abs(px), grid)
                rec["worst"] = max(rec.get("worst", 0.0), round(dist, 4))
                if not opts.get("no_values"):
                    rec["values"].append({"prop": prop, "line": line, "slot": _clip(slot),
                                          "px": round(abs(px), 4), "dist": round(dist, 4),
                                          "on_grid": dist <= tol})
                if dist > tol:
                    if dist >= outlier:
                        findings.append(_finding("E2", f"{path}:{line} {prop}",
                                                 {"paint": _clip(slot), "px": round(abs(px), 4),
                                                  "nearest_step": step, "dist": round(dist, 4),
                                                  "outlier_px": outlier, "grid": grid}))
                    else:
                        findings.append(_finding("E1", f"{path}:{line} {prop}",
                                                 {"paint": _clip(slot), "px": round(abs(px), 4),
                                                  "nearest_step": step, "dist": round(dist, 4),
                                                  "tol_px": tol, "grid": grid}))
                    offgrid_counts.setdefault(abs(px), []).append(f"{path}:{line} {prop}")
                    rec["counts"]["unresolved"] += 1
                else:
                    rec["counts"]["ok"] += 1
                    if scale is not None:
                        d2, s2 = nearest(abs(px), scale)
                        if d2 > tol:
                            findings.append(_finding("A1", f"{path}:{line} {prop}",
                                                     {"paint": _clip(slot),
                                                      "px": round(abs(px), 4),
                                                      "nearest_scale": s2, "dist": round(d2, 4)}))
    for pxv in sorted(offgrid_counts):
        spots = offgrid_counts[pxv]
        if len(spots) >= magic_count:
            findings.append(_finding("A3", spots[0],
                                     {"px": round(pxv, 4), "count": len(spots),
                                      "also": spots[1:4], "grid": grid}))
    for name in sorted(tokens):
        if not SPACING_TOKEN_NAME.match(name):
            continue
        value = tokens[name]
        if refs.get(name, 0) == 0:
            findings.append(_finding("A4", f"token {name}", {"value": _clip(value)}))
        slots = split_slots(value)
        if len(slots) != 1:
            continue
        others = {k: v for k, v in tokens.items() if k != name}
        px, kind = measure(slots[0], root_px, others)
        if kind != "ok" or abs(px) < 1e-9:
            continue
        dist, step = grid_steps(abs(px), grid)
        if dist > tol:
            findings.append(_finding("A2", f"token {name}",
                                     {"value": _clip(value), "px": round(abs(px), 4),
                                      "nearest_step": step, "dist": round(dist, 4),
                                      "grid": grid}))
        sm = NAMED_STEP.match(name)
        if sm:
            want = int(sm.group(1)) * grid
            if abs(abs(px) - want) > tol:
                findings.append(_finding("A5", f"token {name}",
                                         {"value": _clip(value), "px": round(abs(px), 4),
                                          "expected_px": want, "grid": grid}))
    return findings, {"records": [records[p] for p in sorted(records)],
                      "tokens_defined": sum(1 for n in tokens if SPACING_TOKEN_NAME.match(n)),
                      "tokens_referenced": len(refs)}


def totals(findings: list[dict]) -> dict:
    by_law = {law: 0 for law in sorted(ERROR_LAWS | ADVISORY_LAWS)}
    for f in findings:
        by_law[f["law"]] += 1
    errors = sum(1 for f in findings if f["law"] in ERROR_LAWS)
    return {"findings": len(findings), "errors": errors,
            "advisories": len(findings) - errors, "by_law": by_law}


def render_markdown(doc: dict, top: int) -> str:
    t = doc["totals"]
    lines = [
        "# CSS spacing-scale audit",
        "",
        f"Schema `{doc['schema']}` · tool {doc['tool']} {doc['version']} · deterministic (no clock).",
        "",
        f"Grid **{doc['knobs']['grid']}px** · root {doc['knobs']['root_px']}px · "
        f"tol ±{doc['knobs']['tol_px']}px · outlier {doc['knobs']['outlier_px']}px · "
        f"magic-count {doc['knobs']['magic_count']}",
        "",
        f"**{len(doc['records'])} files · {t['errors']} errors · {t['advisories']} advisories** · "
        f"by_law `{json.dumps(t['by_law'])}`",
        "",
        "## Files",
        "",
        "| file | slots | on-grid | contextual/unresolved | worst dist |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in doc["records"]:
        c = r["counts"]
        worst = r.get("worst", max((v["dist"] for v in r["values"]), default=0.0))
        lines.append(f"| `{r['file']}` | {c['decls']} | {c['ok']} | "
                     f"{c['contextual']}/{c['unresolved']} | {round(worst, 2)} |")
    lines += ["", "## Findings", ""]
    shown = doc["findings"] if top <= 0 else doc["findings"][:top]
    for f in shown:
        lines.append(f"- **{f['law']}** `{f['where']}` — {f['message']} · "
                     f"`{json.dumps(f['detail'], sort_keys=True)}`")
    if len(shown) < t["findings"]:
        lines.append(f"- … {t['findings'] - len(shown)} more (totals unchanged)")
    lines += ["", "## Sources", ""]
    lines += [f"- {s}" for s in doc["sources"]]
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog=TOOL,
                                description="Audit CSS spacing values against a grid/scale.")
    p.add_argument("files", nargs="*", help="CSS or HTML files to audit")
    p.add_argument("--file", action="append", default=[], dest="more",
                   help="extra input file (repeatable)")
    p.add_argument("--grid", type=float, default=4.0, help="grid step in px (default 4)")
    p.add_argument("--scale", default=None, help="comma list of allowed px steps")
    p.add_argument("--root-px", type=float, default=16.0, help="1rem in px (default 16)")
    p.add_argument("--tol-px", type=float, default=1.0, help="distance tolerated (default 1)")
    p.add_argument("--outlier-px", type=float, default=8.0,
                   help="distance at which E1 becomes E2 (default 8)")
    p.add_argument("--magic-count", type=int, default=3,
                   help="repeats of an off-grid literal that raise A3 (default 3)")
    p.add_argument("--top", type=int, default=40, help="print first N findings (0 = all)")
    p.add_argument("--strict", action="store_true", help="advisories move the exit code")
    p.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    p.add_argument("--scale-from-tokens", action="store_true", dest="scale_from_tokens",
                   help="derive the allowed scale from spacing-named custom properties")
    p.add_argument("--json-out", default=None, help="also write the JSON payload here")
    p.add_argument("--out", default=None, help="also write the Markdown report here")
    p.add_argument("--no-values", action="store_true", dest="no_values",
                   help="omit per-value dumps from records (lean report payloads)")
    p.add_argument("--max-findings", type=int, default=0, dest="max_findings",
                   help="persist at most N findings (0 = all); totals unaffected")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    paths = list(args.files) + list(args.more)
    if not paths:
        return die("no input files")
    if args.grid <= 0:
        return die(f"--grid must be > 0, got {args.grid}")
    if args.tol_px < 0 or args.outlier_px <= 0 or args.root_px <= 0:
        return die("tol/outlier/root-px must be positive (tol >= 0)")
    if args.magic_count < 2:
        return die("--magic-count must be >= 2")
    try:
        scale = parse_scale(args.scale)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    files = css_sources(paths)
    if args.scale_from_tokens:
        derived = scale_from_tokens(files, args.root_px)
        scale = sorted(set(scale or []) | set(derived)) or None
    opts = {"grid": args.grid, "root_px": args.root_px, "tol_px": args.tol_px,
            "outlier_px": args.outlier_px, "scale": scale,
            "magic_count": args.magic_count, "no_values": args.no_values}
    findings, extra = audit(files, opts)
    findings.sort(key=lambda f: (f["law"], f["where"]))
    doc = {"schema": SCHEMA, "tool": TOOL, "version": VERSION,
           "knobs": {"grid": args.grid, "root_px": args.root_px, "tol_px": args.tol_px,
                    "outlier_px": args.outlier_px, "magic_count": args.magic_count,
                    "scale": scale, "no_values": args.no_values},
           "inputs": sorted(paths), "totals": totals(findings),
           "findings": findings[:args.max_findings] if args.max_findings > 0 else findings,
           "sources": SOURCES, **extra}
    md = render_markdown(doc, args.top)
    if args.json:
        sys.stdout.write(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    else:
        sys.stdout.write(md)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=1, sort_keys=True)
            fh.write("\n")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
    if args.strict:
        return 1 if doc["findings"] else 0
    return 1 if doc["totals"]["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
