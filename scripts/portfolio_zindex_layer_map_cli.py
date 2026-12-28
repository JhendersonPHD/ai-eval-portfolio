#!/usr/bin/env python3
r"""portfolio_zindex_layer_map_cli.py — mm2 W324: z-index LAYER MAP, collision + clamp audit.

WHAT IT DOES (stdlib-only, offline, read-only except --json-out):
  Parses local *.css / *.html <style> blocks with NO rendered DOM, resolves every
  z-index through the cross-file custom-property registry, prints the tree's whole
  layer map (ranked band -> decl / selector / file span), and judges which declared
  tiers are actually reachable.

COLLISION MAP (all three incumbents read in full 2026-12-28 before writing).
  scripts/css_zindex_layer_budget_cli.py (W317, Z1-Z5) judges PROPERTIES OF ONE
  DECLARATION per page; Z2 is "two selectors ONE page same integer". It never
  joins files, never reads the token registry, never maps bands.
  scripts/css_zindex_layering_audit_cli.py (W311, E1/N1/N2/D1/A1-A3) owns layer
  TOPOLOGY: extremes, NEGATIVE traps, duplicate layer TOKENS, ratchet gaps.
  scripts/portfolio_zindex_gap_cli.py (W252, S1-S4) owns the ancestor-chain axis
  but only through the RENDERED HTML tree — its own docstring: "a stylesheet
  cannot say that .modal is a descendant of .card".
  Unowned, shipped here:
    C1 cross-file magic-tier collision: one resolved integer declared LITERALLY by
       two different selectors in two different unscoped rules. W317 Z2 needs one
       page; W311 D1 needs the same TOKEN. Neither sees `.nav{z-index:900}` in
       a.css and `.drawer{z-index:900}` in b.css co-owning a tier nothing holds.
    C2 same-selector cascade fork: one selector carrying two different base-scoped
       values; the winner is source order, not intent. W317 compares different
       selectors; W311 never compares two declarations of one selector.
    S1 stacking-context clamp: a high descendant (>= --clamp) whose PROvable CSS
       combinator-chain ancestor creates a stacking context with low/absent
       z-index. CSS 2.1 Appendix E: that child's value only orders its SIBLINGS
       inside the parent's context, so its page-level intent is void. W252 needs
       the DOM; W311 N1 only judges negatives; W317 Z2 ignores nesting.
    X1 extreme: |resolved| >= --extreme (9999). CO-FILES W311 E1 ON PURPOSE (the
       task names extremes); disclosed duplicate, same threshold, own row class.
  A1 unanchored_owner   advisory: context owner with z-index:auto hosting a clamped
                        high tier (why the context exists + where).
  A2 token_divergence   advisory: one layer token resolving to 2+ integers (the
                        per-token half W311 D1 needs anyway to judge C1 spans).

EXIT CODES: 0 clean | 1 errors (advisories too under --strict-advisories)
  | 2 bad invocation / missing path / zero z-index declarations | 3 protected
  tree or raw LAN IP in an argument.
SCHEMA: l3-portfolio/portfolio-zindex-layer-map/v1
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/portfolio-zindex-layer-map/v1"
ERROR_LAWS = ("X1", "C1", "C2", "S1")
LAW_ORDER = ("X1", "C1", "C2", "S1", "A1", "A2")

PROTECTED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
# Full dotted quad only: a bare `10.5pt` must not trip this (W323 D184 lesson).
BANNED_RE = re.compile(
    r"\b(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}|127(?:\.\d{1,3}){3})\b"
)

RECURSE_AT = re.compile(r"^@(media|supports|container|layer|scope|when)\b", re.I)
SKIP_AT = re.compile(
    r"^@(import|charset|namespace|font-face|page|counter-style|property|keyframes"
    r"|viewport|position-try)\b", re.I)
VAR_RE = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,((?:[^()]|\([^()]*\))*))?\)", re.I)
CUSTOM_PROP_RE = re.compile(r"^--[A-Za-z0-9_-]+$")
LAYER_TOKEN_RE = re.compile(r"^--(z|layer|stack|tier|depth|elev)[\w-]*$", re.I)
INT_RE = re.compile(r"^[+-]?\d+$")

# Properties that create a stacking context (CSS 2.1 App-E + css-position-3).
CONTEXT_NEUTRAL = ("none", "normal", "auto", "inherit", "initial", "unset", "revert")
CONTEXT_VALUE_PROPS = (
    "transform", "perspective", "filter", "backdrop-filter", "mix-blend-mode",
    "will-change", "contain", "container-type", "mask", "mask-image",
)
# position:fixed always; sticky in modern engines; relative/absolute only with z.
ALWAYS_CONTEXT_POS = ("fixed",)
MODERN_CONTEXT_POS = ("sticky",)


def strip_comments(text: str) -> str:
    """Blanks /* */ but keeps newlines so every offset stays file-accurate."""
    out: List[str] = []
    i, n, quote = 0, len(text), ""
    while i < n:
        c = text[i]
        if quote:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == quote:
                quote = ""
            i += 1
            continue
        if c in "\"'":
            quote = c
            out.append(c)
            i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(ch if ch == "\n" else " " for ch in text[i:j]))
            i = j
            continue
        out.append(c)
        i += 1
    return "".join(out)


def top_blocks(src: str, start: int, end: int) -> List[Tuple[int, int, int]]:
    """Top-level (prelude_start, brace_open, body_close) triples in src[start:end]."""
    out: List[Tuple[int, int, int]] = []
    depth, i, seg, open_at = 0, start, start, -1
    while i < end:
        c = src[i]
        if c == "{":
            if depth == 0:
                open_at = i
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                out.append((seg, open_at, i))
                seg = i + 1
        i += 1
    return out


def split_selectors(prelude: str) -> List[str]:
    parts: List[str] = []
    depth, cur = 0, []
    for ch in prelude:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(" ".join("".join(cur).split()))
            cur = []
        else:
            cur.append(ch)
    parts.append(" ".join("".join(cur).split()))
    return [p for p in parts if p]


def iter_decls(src: str, s: int, e: int) -> Iterable[Tuple[str, str, int]]:
    """(prop, value, offset) for the declarations of a rule body, skipping nested blocks."""
    i, seg = s, s
    depth = 0
    while i <= e:
        if i == e or (depth == 0 and src[i] == ";"):
            stmt = src[seg:i]
            idx = stmt.find(":")
            if idx > 0:
                prop = stmt[:idx].strip().lower()
                val = " ".join(stmt[idx + 1:].split())
                if prop and val and not prop.startswith("@") and "{" not in prop:
                    yield prop, val, seg + stmt[:idx].count("\n")
            seg = i + 1
            i += 1
            continue
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
        i += 1


class Rule:
    __slots__ = ("selector", "at", "decls", "line")

    def __init__(self, selector: str, at: str, decls: List[Tuple[str, str, int]], line: int):
        self.selector, self.at, self.decls, self.line = selector, at, decls, line



def parse_rules(src: str, base_line: int) -> List[Rule]:
    """Every declaration rule in a comment-stripped sheet, recursing at-rules."""
    out: List[Rule] = []

    def walk(s: int, e: int, at: str) -> None:
        for ps, ob, ce in top_blocks(src, s, e):
            prelude = " ".join(src[ps:ob].split())
            if not prelude:
                continue
            if SKIP_AT.match(prelude):
                continue
            if RECURSE_AT.match(prelude):
                walk(ob + 1, ce, (at + " " + prelude).strip())
                continue
            if prelude.startswith("@"):
                continue
            line = base_line + src.count("\n", 0, ob)
            for sel in split_selectors(prelude):
                out.append(Rule(sel, at, list(iter_decls(src, ob + 1, ce)), line))

    walk(0, len(src), "")
    return out


def style_chunks(path: Path) -> List[Tuple[int, str]]:
    """(base_line, css) streams for a file: whole sheet, or each <style> block."""
    raw = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() not in (".html", ".htm"):
        return [(1, raw)]
    out: List[Tuple[int, str]] = []
    low = raw.lower()
    pos = 0
    while True:
        o = low.find("<style", pos)
        if o < 0:
            break
        gt = low.find(">", o)
        close = low.find("</style", gt + 1 if gt >= 0 else o + 1)
        if gt < 0 or close < 0:
            break
        out.append((raw.count("\n", 0, gt + 1) + 1, raw[gt + 1:close]))
        pos = close + 1
    return out


def collect_files(root: Path, include: List[str], exclude: List[str]) -> List[Tuple[str, Path]]:
    if root.is_file():
        cands, rel = [root], (lambda p: p.name)
    else:
        cands = sorted(p for p in root.rglob("*")
                       if p.is_file() and p.suffix.lower() in (".css", ".html", ".htm"))
        rel = lambda p: str(p.relative_to(root))  # noqa: E731
    picked: List[Tuple[str, Path]] = []
    for p in cands:
        s = rel(p)
        if include and not any(fnmatch.fnmatch(s, pat) or fnmatch.fnmatch(p.name, pat) for pat in include):
            continue
        if exclude and any(fnmatch.fnmatch(s, pat) or fnmatch.fnmatch(p.name, pat) for pat in exclude):
            continue
        picked.append((s, p))
    return picked


class Decl:
    __slots__ = ("file", "line", "selector", "at", "prop", "raw", "role", "z")

    def __init__(self, file: str, line: int, selector: str, at: str, prop: str, raw: str, role: str):
        self.file, self.line, self.selector = file, line, selector
        self.at, self.prop, self.raw, self.role = at, prop, raw, role


def load(root: Path, include: List[str], exclude: List[str]) -> Tuple[List[Decl], List[Decl]]:
    """(z-or-context decls, custom-property decls)."""
    decls: List[Decl] = []
    props: List[Decl] = []
    for rel, path in collect_files(root, include, exclude):
        try:
            chunks = style_chunks(path)
        except OSError:
            continue
        for base_line, raw in chunks:
            src = strip_comments(raw)
            for rule in parse_rules(src, base_line):
                for prop, val, off in rule.decls:
                    line = base_line + src.count("\n", 0, off)
                    if prop == "z-index":
                        decls.append(Decl(rel, line, rule.selector, rule.at, prop, val, "z"))
                    elif prop == "position" or prop in CONTEXT_VALUE_PROPS or prop in ("opacity", "isolation"):
                        decls.append(Decl(rel, line, rule.selector, rule.at, prop, val, "ctx"))
                    elif CUSTOM_PROP_RE.match(prop):
                        props.append(Decl(rel, line, rule.selector, rule.at, prop, val, "prop"))
    return decls, props


def resolve_int(raw: str, registry: Dict[str, List[str]], depth: int = 0) -> Optional[int]:
    """Integer z-index, following var(--token) then its fallback; None if unresolvable."""
    if depth > 8 or not raw:
        return None
    v = raw.strip()
    if INT_RE.match(v):
        return int(v)
    m = VAR_RE.fullmatch(v)
    if not m:
        return None
    name, fallback = m.group(1), (m.group(2) or "").strip()
    for cand in reversed(registry.get(name, [])):  # last declaration wins (cascade)
        r = resolve_int(cand, registry, depth + 1)
        if r is not None:
            return r
    return resolve_int(fallback, registry, depth + 1) if fallback else None


def context_reason(props: Dict[str, str], z: Optional[int]) -> Optional[str]:
    """Why does this selector create a stacking context? None if it does not."""
    pos = props.get("position", "").lower()
    if pos in ALWAYS_CONTEXT_POS:
        return "position:fixed"
    if pos in MODERN_CONTEXT_POS:
        return "position:sticky"
    for p in CONTEXT_VALUE_PROPS:
        v = props.get(p, "").lower()
        if v and v not in CONTEXT_NEUTRAL:
            return f"{p}:{v}"
    iso = props.get("isolation", "").lower()
    if iso == "isolate":
        return "isolation:isolate"
    op = props.get("opacity")
    if op:
        try:
            if float(op) < 1:
                return f"opacity:{op}"
        except ValueError:
            if op.lower().startswith("var"):
                return f"opacity:{op} (var, check < 1)"
    if pos in ("relative", "absolute") and z is not None:
        return f"position:{pos}+z-index"
    return None


def chain(sel: str) -> Tuple[str, ...]:
    # re.split yields None for the unmatched combinator group; drop empty tokens.
    return tuple(t for t in (str(x).strip().lower() for x in
                             re.split(r"\s*(>|\+|~)\s*|\s+", sel.strip()) if x) if t)


def is_ancestor(a: Tuple[str, ...], b: Tuple[str, ...]) -> bool:
    """Provable containment from selectors alone: strict descendant combinator chain."""
    return bool(a) and len(a) < len(b) and a == b[: len(a)]


def audit(args: argparse.Namespace) -> Tuple[Dict[str, Any], int]:
    decls, props = load(Path(args.root), args.include, args.exclude)
    registry: Dict[str, List[str]] = {}
    for d in props:
        registry.setdefault(d.prop, []).append(d.raw)

    zrows = [d for d in decls if d.role == "z"]
    if not zrows:
        return ({"schema": SCHEMA, "version": VERSION, "root": str(args.root),
                 "error": "zero z-index declarations in scope",
                 "thresholds": {"extreme": args.extreme, "clamp": args.clamp,
                                "strict_advisories": bool(args.strict_advisories)},
                 "files_scanned": len({d.file for d in decls}),
                 "z_decls": 0, "resolved": 0, "unresolved": [], "context_owners": 0,
                 "band_count": 0, "bands": [],
                 "counts": {l: 0 for l in LAW_ORDER},
                 "errors": 0, "advisories": 0, "findings": []}, 2)
    for d in zrows:
        d.role = "lit" if INT_RE.match(d.raw.strip()) else "var"

    owner_props: Dict[Tuple[str, str, str], Dict[str, str]] = {}
    owner_line: Dict[Tuple[str, str, str], int] = {}
    z_by_key: Dict[Tuple[str, str, str], Optional[int]] = {}
    for d in decls:
        if d.role in ("z", "ctx"):
            key = (d.file, d.selector, d.at)
            owner_line.setdefault(key, d.line)
            if d.role == "ctx":
                owner_props.setdefault(key, {})[d.prop] = d.raw
    for d in zrows:
        d.z = resolve_int(d.raw, registry)  # per-declaration: one selector twice is legal
        z_by_key.setdefault((d.file, d.selector, d.at), d.z)

    owners: List[Dict[str, Any]] = []
    for key in sorted(owner_props, key=lambda k: (owner_line[k], k)):
        reason = context_reason(owner_props[key], z_by_key.get(key))
        if not reason:
            continue
        owners.append({"file": key[0], "selector": key[1], "at": key[2],
                       "line": owner_line[key], "z": z_by_key.get(key), "reason": reason})

    findings: List[Dict[str, Any]] = []

    def add(law: str, sev: str, detail: str, sites: List[Dict[str, Any]],
            z: Optional[int] = None, selector: str = "") -> None:
        findings.append({"law": law, "severity": sev, "z": z, "selector": selector,
                         "detail": detail,
                         "sites": [{"file": s["file"], "line": s["line"],
                                    "selector": s.get("selector", ""), "at": s.get("at", "")}
                                   for s in sites[:8]]})

    def site(d: Any) -> Dict[str, Any]:
        return {"file": d.file, "line": d.line, "selector": d.selector, "at": d.at,
                "z": getattr(d, "z", None), "raw": d.raw}


    # X1 extremes (tree-wide, both signs, ranked)
    for d in sorted(zrows, key=lambda x: (x.file, x.line)):
        z = d.z  # type: ignore[attr-defined]
        if z is not None and abs(z) >= args.extreme:
            add("X1", "error", f"|z-index {z}| >= --extreme {args.extreme} (raw `{d.raw}`)",
                [site(d)], z, d.selector)

    # C1 cross-file literal tier collision (base scope only)
    by_z: Dict[int, List[Decl]] = {}
    for d in zrows:
        if d.at == "" and d.z is not None:  # type: ignore[attr-defined]
            by_z.setdefault(d.z, []).append(d)  # type: ignore[arg-type]
    for z in sorted(by_z):
        rows = by_z[z]
        literals = [r for r in rows if r.role == "lit"]
        sels = {r.selector for r in literals}
        files = {r.file for r in literals}
        if len(sels) >= 2 and len(files) >= 2:
            add("C1", "error",
                f"tier {z} co-owned literally by {len(sels)} selectors across {len(files)} files "
                f"({', '.join(sorted(sels)[:4])}) — no layer token holds the tier",
                sorted((site(r) for r in literals), key=lambda s: (s["file"], s["line"])),
                z, ", ".join(sorted(sels)[:2]))

    # C2 same-selector cascade fork (base scope only)
    by_sel: Dict[str, List[Decl]] = {}
    for d in zrows:
        if d.at == "" and d.z is not None:  # type: ignore[attr-defined]
            by_sel.setdefault(d.selector, []).append(d)  # type: ignore[arg-type]
    for sel in sorted(by_sel):
        rows = by_sel[sel]
        vals = {r.z for r in rows}  # type: ignore[attr-defined]
        srcs = {(r.file, r.line) for r in rows}
        if len(vals) >= 2 and len(srcs) >= 2:
            add("C2", "error",
                f"selector `{sel}` declares {sorted(vals)} in base scope; the winner is "
                f"source order, not intent",
                sorted((site(r) for r in rows), key=lambda s: (s["file"], s["line"])),
                min(vals), sel)

    # S1 stacking-context clamp + A1 unanchored owner
    owner_chains = [(o, chain(o["selector"])) for o in owners]
    clamped_owners: List[Dict[str, Any]] = []
    for d in sorted(zrows, key=lambda x: (x.file, x.line, x.selector)):
        z = d.z  # type: ignore[attr-defined]
        if z is None or z < args.clamp or d.at:
            continue
        ch = chain(d.selector)
        best: Optional[Tuple[Dict[str, Any], Tuple[str, ...]]] = None
        for o, och in owner_chains:
            if not is_ancestor(och, ch):
                continue
            if (o["z"] or 0) >= args.clamp:
                continue
            if best is None or len(och) > len(best[1]):
                best = (o, och)
        if best is None:
            continue
        o = best[0]
        add("S1", "error",
            f"tier {z} is clamped: ancestor `{o['selector']}` ({o['file']}:{o['line']}, "
            f"{o['reason']}, z={'auto' if o['z'] is None else o['z']}) starts a new stacking "
            f"context, so {z} only orders siblings — page-level intent void",
            [site(d), o], z, d.selector)
        if o["z"] is None:
            clamped_owners.append(o)

    seen_owner = set()
    for o in clamped_owners:
        k = (o["file"], o["selector"], o["at"])
        if k in seen_owner:
            continue
        seen_owner.add(k)
        add("A1", "advisory",
            f"context owner `{o['selector']}` ({o['reason']}) has z-index:auto while hosting a "
            f"tier >= {args.clamp}: nothing anchors the layer",
            [o], None, o["selector"])

    # A2 layer-token registry divergence
    tok_ints: Dict[str, Dict[int, List[Decl]]] = {}
    for d in props:
        if not LAYER_TOKEN_RE.match(d.prop):
            continue
        r = resolve_int(d.raw, registry)
        if r is None:
            continue
        tok_ints.setdefault(d.prop, {}).setdefault(r, []).append(d)
    for tok in sorted(tok_ints):
        ints = tok_ints[tok]
        if len(ints) >= 2:
            sites = sorted((site(x) for lst in ints.values() for x in lst),
                           key=lambda s: (s["file"], s["line"]))
            add("A2", "advisory",
                f"layer token {tok} resolves to {len(ints)} integers {sorted(ints)} — "
                f"the registry itself diverges", sites, None, tok)

    sev_rank = {"error": 0, "advisory": 1}
    law_rank = {l: i for i, l in enumerate(LAW_ORDER)}
    findings.sort(key=lambda f: (sev_rank[f["severity"]], law_rank[f["law"]],
                                 f["sites"][0]["file"] if f["sites"] else "",
                                 f["sites"][0]["line"] if f["sites"] else 0,
                                 f["selector"], f["detail"]))

    bands: List[Dict[str, Any]] = []
    for z in sorted(by_z):
        rows = by_z[z]
        bands.append({"z": z, "decls": len(rows),
                      "selectors": len({r.selector for r in rows}),
                      "files": len({r.file for r in rows}),
                      "literal": sum(1 for r in rows if r.role == "lit"),
                      "sample": sorted({r.selector for r in rows})[:3]})
    unresolved = sorted((site(d) for d in zrows if d.z is None),  # type: ignore[attr-defined]
                        key=lambda s: (s["file"], s["line"]))

    errors = sum(1 for f in findings if f["severity"] == "error")
    advs = len(findings) - errors
    payload = {
        "schema": SCHEMA, "version": VERSION, "root": str(args.root),
        "thresholds": {"extreme": args.extreme, "clamp": args.clamp,
                       "strict_advisories": bool(args.strict_advisories)},
        "files_scanned": len({d.file for d in decls}),
        "z_decls": len(zrows),
        "resolved": sum(1 for d in zrows if d.z is not None),  # type: ignore[attr-defined]
        "unresolved": unresolved,
        "context_owners": len(owners),
        "band_count": len(bands), "bands": bands,
        "counts": {l: sum(1 for f in findings if f["law"] == l) for l in LAW_ORDER},
        "errors": errors, "advisories": advs, "findings": findings,
    }
    return payload, 1 if (errors or (advs and args.strict_advisories)) else 0


def render(payload: Dict[str, Any], top: int) -> str:
    th = payload["thresholds"]
    L = [f"# z-index layer map (`portfolio_zindex_layer_map_cli.py` {payload['version']})", ""]
    L.append(f"- Schema: `{payload['schema']}`")
    L.append(f"- Thresholds: |z| >= {th['extreme']} extreme, tier >= {th['clamp']} checked for clamping"
             + (", advisories fail the run" if th["strict_advisories"] else ""))
    L.append("- Laws: X1 extreme | C1 cross-file tier collision | C2 selector fork | "
             "S1 context clamp | A1 unanchored owner | A2 token divergence")
    L.append(f"- Files {payload['files_scanned']} | z-index decls {payload['z_decls']} "
             f"({payload['resolved']} resolved, {len(payload['unresolved'])} unresolved) | "
             f"context owners {payload['context_owners']} | bands {payload['band_count']}")
    L.append("")
    L.append("## Findings")
    L.append("")
    L.append("| law | severity | count |")
    L.append("|---|---|---|")
    for law in LAW_ORDER:
        L.append(f"| {law} | {'error' if law in ERROR_LAWS else 'advisory'} | {payload['counts'][law]} |")
    total = payload["errors"] + payload["advisories"]
    L.append("")
    L.append(f"### Worst {min(top, total)} of {total} findings")
    L.append("")
    if payload["findings"]:
        L.append("| law | sev | z | selector | sites | detail |")
        L.append("|---|---|---|---|---|---|")
        for f in payload["findings"][:top]:
            sites = "; ".join(f"{s['file']}:{s['line']}" for s in f["sites"][:3])
            sel = f["selector"].replace("|", "\\|")[:40]
            det = f["detail"].replace("|", "\\|")[:150]
            L.append(f"| {f['law']} | {'err' if f['severity'] == 'error' else 'adv'} | "
                     f"{f['z'] if f['z'] is not None else '-'} | `{sel}` | {sites} | {det} |")
    else:
        L.append("No findings.")
    L.append("")
    L.append(f"### Layer map ({payload['band_count']} bands, most-crowded first)")
    L.append("")
    L.append("| z | decls | selectors | files | literal | sample selectors |")
    L.append("|---|---|---|---|---|---|")
    for b in sorted(payload["bands"], key=lambda x: (-x["decls"], x["z"]))[:max(top, 10)]:
        samp = ", ".join(f"`{s[:34]}`" for s in b["sample"])
        L.append(f"| {b['z']} | {b['decls']} | {b['selectors']} | {b['files']} | {b['literal']} | {samp} |")
    L.append("")
    if payload["unresolved"]:
        L.append(f"### Unresolved z-index expressions ({len(payload['unresolved'])})")
        L.append("")
        for u in payload["unresolved"][:top]:
            L.append(f"- {u['file']}:{u['line']} `{u['selector']}` -> `{u['raw']}`")
        L.append("")
    return "\n".join(L) + "\n"


def guard(text: str) -> Optional[str]:
    for pre in PROTECTED_PREFIXES:
        if text == pre or text.startswith(pre + "/"):
            return f"protected tree refused: {text}"
    m = BANNED_RE.search(text)
    if m:
        return f"raw LAN IP refused in argument: {text}"
    return None


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Portfolio z-index layer map + collision/clamp audit")
    ap.add_argument("--root", default=".", help="CSS/HTML tree or single file to map")
    ap.add_argument("--include", action="append", default=[], help="glob allow-list (repeatable)")
    ap.add_argument("--exclude", action="append", default=[], help="glob deny-list (repeatable)")
    ap.add_argument("--extreme", type=int, default=9999, help="|z| error threshold (default 9999)")
    ap.add_argument("--clamp", type=int, default=1000, help="tier treated as page-level (default 1000)")
    ap.add_argument("--top", type=int, default=15, help="rows per table (default 15)")
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out", type=Path)
    args = ap.parse_args(argv)

    for check in (guard(args.root), *[guard(p) for p in args.include + args.exclude]):
        if check:
            print(f"portfolio_zindex_layer_map_cli: {check}", file=sys.stderr)
            return 3
    root = Path(args.root)
    if not root.exists():
        print(f"portfolio_zindex_layer_map_cli: {args.root} is not a file or directory", file=sys.stderr)
        return 2

    payload, rc = audit(args)
    if args.json_out:
        args.json_out.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True))
    elif not args.quiet:
        sys.stdout.write(render(payload, args.top))
    if rc == 2:
        print(f"portfolio_zindex_layer_map_cli: {payload.get('error', 'vacuous input')}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
