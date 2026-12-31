#!/usr/bin/env python3
r"""css_zindex_cascade_conflict_cli.py — mm2 W334: z-index CASCADE CONFLICT map.

WHAT IT DOES (stdlib-only, offline, read-only except --json-out / --md-out):
  Walks local *.css / *.html (<style> blocks + inline style="") fixtures, resolves
  every z-index through the cross-file custom-property registry, and maps the
  layering stack by the axis NO other z-index tool reads: the CASCADE. A number is
  not a promise — whether it wins depends on origin/importance (author !important,
  inline style), specificity, and source order. This tool flags where the declared
  magic number and the cascade DISAGREE, so a "stack map" is honest about what
  actually paints.

COLLISION MAP (four incumbents read 2026-12-28 before writing).
  scripts/css_zindex_layer_budget_cli.py (W317, Z1-Z5) — properties of ONE
    declaration per page (over ceiling, same-integer two selectors one page,
    static no-effect, bad value, outside a rule). Reads inline style="" but only
    for its own per-page checks; NEVER computes specificity, NEVER reads
    "!important" (grep: 0 hits).
  scripts/portfolio_zindex_gap_cli.py (W252, S1-S4) — ancestor-chain axis via the
    RENDERED DOM only ("a stylesheet cannot say .modal is a descendant of .card").
  ai-eval-portfolio/scripts/css_zindex_layering_audit_cli.py (W311, E1/N1/N2/D1/
    A1-A3) — layer TOPOLOGY: extremes, NEGATIVE traps, duplicate layer TOKENS,
    ratchet gaps. grep: 0 hits for importance or specificity.
  ai-eval-portfolio/scripts/portfolio_zindex_layer_map_cli.py (W324, X1/C1/C2/S1/
    A1-A2) — cross-file magic-band collision, same-selector cascade FORK,
    stacking-context clamp. C2 forks two values of one selector; it never compares
    TWO selectors by specificity, never reads !important, never reads inline attrs.
  UNOWNED, shipped here — the three cascade axes:
    I*  !IMPORTANT. An author `z-index:!important` beats every NORMAL author
        declaration regardless of specificity or source order (MDN "Introduction
        to the CSS cascade": origin & importance is the FIRST filter). It freezes
        a tier: nothing later can outbid it without its own !important, which is
        exactly how escalation wars start. No incumbent reads the flag at all.
    V*  SPECIFICITY vs NUMBER. Stacking inside one context is decided by the
        z-INDEX, not by selector specificity — but authors refactor by adding
        ancestors to "promote" a rule, and when the more-specific selector carries
        the LOWER number the promoted layer silently drops UNDER what the loose
        selector already covered. Only a specificity comparator sees that.
    N*  INLINE ORIGIN. A `style="z-index:…"` attribute outranks every normal
        author rule, so the stylesheet's token-driven map UNDER-reports what
        renders; W317 gathers inline decls but never joins them to the CSS tier
        for the same target.

LAWS (schema l3-portfolio/css-zindex-cascade-conflict/v1):
  I1 important_zindex        error    any author `z-index:…!important` (tier frozen)
  I2 important_ceiling_lock  error    !important AND |resolved| > --ceiling (1000):
                                      runaway number + lock together. CO-FILES the
                                      W317 Z1 magnitude ON PURPOSE (disclosed);
                                      the *combination* is the finding.
  I3 important_ratchet_pair  advisory 2+ !important z-index in the tree — the war
                                      is live, not hypothetical.
  V1 specificity_number_flip error    two rules, SAME final compound, same file,
                                      where the HIGHER-specificity selector carries
                                      the LOWER resolved number: a specificity
                                      "promotion" that loses to the number.
  V2 source_order_flip       advisory equal specificity + equal compound, different
                                      numbers, same file — source order decides, so
                                      cross-<link> order is a silent coin flip.
  N1 inline_origin_override  advisory inline style z-index on an element whose class
                                      or id ALSO gets a different number from a CSS
                                      rule anywhere; the inline value wins unless the
                                      CSS rule is !important.
  G1 magic_number_tier       advisory census: the stack is built from round magic
                                      numbers (9/99/999/9999… or 10/100/1000…) —
                                      reports how many DECLARATIONS and how many
                                      DISTINCT magic values; no real number is safe.

EXIT CODES: 0 clean | 1 errors (advisories too under --strict-advisories)
  | 2 bad invocation / missing path / zero z-index declarations | 3 protected
  tree or raw LAN IP in an argument.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/css-zindex-cascade-conflict/v1"
ERROR_LAWS = ("I1", "I2", "V1")
LAW_ORDER = ("I1", "I2", "I3", "V1", "V2", "N1", "G1")
LAW_TITLE = {
    "I1": "important_zindex", "I2": "important_ceiling_lock",
    "I3": "important_ratchet_pair", "V1": "specificity_number_flip",
    "V2": "source_order_flip", "N1": "inline_origin_override",
    "G1": "magic_number_tier",
}

PROTECTED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
# Full dotted quad only; a bare `10.5pt` must not trip this (W323 D184 lesson).
BANNED_RE = re.compile(
    r"\b(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}|127(?:\.\d{1,3}){3})\b")

VAR_RE = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,((?:[^()]|\([^()]*\))*))?\)", re.I)
CUSTOM_PROP_RE = re.compile(r"^--[A-Za-z0-9_-]+$")
INT_RE = re.compile(r"^[+-]?\d+$")
ZIDX_RE = re.compile(r"z-index\s*:\s*([^;{}]*)", re.I)
STYLE_ATTR_RE = re.compile(r"<\s*[a-zA-Z][\w-]*([^>]*?)\bstyle\s*=\s*([\"'])(.*?)\2", re.S | re.I)
CLASS_ATTR_RE = re.compile(r"\bclass\s*=\s*([\"'])(.*?)\1", re.I | re.S)
ID_ATTR_RE = re.compile(r"\bid\s*=\s*([\"'])(.*?)\1", re.I)
MAGIC = {9, 99, 999, 9999, 99999, 999999, 10, 100, 1000, 10000, 100000}


def strip_comments(text: str) -> str:
    """Blanks /* */ but keeps newlines so every offset stays file-accurate."""
    out: List[str] = []
    i, n, quote = 0, len(text), ""
    while i < n:
        c = text[i]
        if quote:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1]); i += 2; continue
            if c == quote:
                quote = ""
            i += 1; continue
        if c in "\"'":
            quote = c; out.append(c); i += 1; continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(ch if ch == "\n" else " " for ch in text[i:j]))
            i = j; continue
        out.append(c); i += 1
    return "".join(out)


def top_blocks(src: str, start: int, end: int) -> List[Tuple[int, int, int]]:
    """Top-level (prelude_start, brace_open, body_close) triples in src[start:end]."""
    out: List[Tuple[int, int, int]] = []
    i, depth, pstart, instr = start, 0, start, ""
    while i < end:
        c = src[i]
        if instr:
            if c == "\\" and i + 1 < end:
                i += 2; continue
            if c == instr:
                instr = ""
            i += 1; continue
        if c in "\"'":
            instr = c; i += 1; continue
        if c == "{":
            if depth == 0:
                brace = i
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                out.append((pstart, brace, i))
                pstart = i + 1
        elif c == ";" and depth == 0:
            pstart = i + 1
        i += 1
    return out


def split_decls(body: str) -> List[Tuple[int, str]]:
    """[(offset_in_body, declaration_text)] split on top-level semicolons."""
    out, start, depth, instr = [], 0, 0, ""
    for i, c in enumerate(body):
        if instr:
            if c == instr:
                instr = ""
            continue
        if c in "\"'":
            instr = c
        elif c in "({[":
            depth += 1
        elif c in ")}]":
            depth -= 1
        elif c == ";" and depth == 0:
            out.append((start, body[start:i]))
            start = i + 1
    if body[start:].strip():
        out.append((start, body[start:]))
    return out


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def specificity(sel: str) -> Tuple[int, int, int]:
    """Standard (a,b,c) = (id, class/attr/pseudo-class, type/pseudo-element).
    :not/:is/:has take their argument's specificity; :where contributes 0.
    A pragmatic approximation, deterministic and documented."""
    sel = sel.strip()
    a = b = c = 0
    # functional pseudos
    for m in re.finditer(r":(not|is|has|where)\(([^()]*(?:\([^()]*\)[^()]*)*)\)", sel, re.I):
        inner = m.group(2)
        sub = (0, 0, 0)
        for part in inner.split(","):
            s = specificity(part)
            if s > sub:
                sub = s
        if m.group(1).lower() != "where":
            a, b, c = a + sub[0], b + sub[1], c + sub[2]
        sel = sel.replace(m.group(0), " ", 1)
    a += len(re.findall(r"#[\w-]+", sel))
    b += len(re.findall(r"\.[\w-]+", sel)) + len(re.findall(r"\[[^\]]+\]", sel))
    b += len(re.findall(r":(?!:)(?:[\w-]+)(?:\([^)]*\))?", sel))
    c += len(re.findall(r"::[\w-]+", sel))
    # type selectors: a leading word not already consumed as class/attr/pseudo
    for token in re.split(r"[\s>+~]+", sel):
        token = token.strip()
        if not token or token == "*":
            continue
        base = re.sub(r"[.:#\[][\w-]*", "", token)  # drop class/id/pseudo/attr bits
        if re.fullmatch(r"[A-Za-z][\w-]*", base):
            c += 1
    return (a, b, c)


def final_compound(sel: str) -> str:
    """Normalized last compound (element + classes + id) for target matching."""
    tail = re.split(r"[\s>+~]+", sel.strip())[-1] if sel.strip() else ""
    tail = re.sub(r":[\w-]+(?:\([^)]*\))?", "", tail)  # drop pseudo-classes/elements
    tail = re.sub(r"\[[^\]]*\]", "", tail)             # drop attribute tests
    name = ""
    m = re.match(r"([A-Za-z][\w-]*)?", tail)
    if m and m.group(1):
        name = m.group(1).lower()
    classes = tuple(sorted(re.findall(r"\.([\w-]+)", tail)))
    ids = tuple(re.findall(r"#([\w-]+)", tail))
    return f"{name}|{','.join(ids)}|{','.join(classes)}"


def parse_css(text: str) -> Tuple[Dict[str, str], List[dict]]:
    """Return (custom_prop_map, [decl records]) for a stylesheet fragment.
    decl record: selector, value_raw, important, line, spec, compound."""
    src = strip_comments(text)
    props: Dict[str, str] = {}
    decls: List[dict] = []

    def walk(start: int, end: int, parents: List[str]) -> None:
        for (pstart, brace, close) in top_blocks(src, start, end):
            prelude = src[pstart:brace].strip()
            body_start, body_end = brace + 1, close
            if prelude.startswith("@"):
                if re.match(r"^@(media|supports|container|layer|scope)\b", prelude, re.I):
                    walk(body_start, body_end, parents)
                continue
            if not prelude:
                continue
            for sel in prelude.split(","):
                sel = sel.strip()
                if not sel:
                    continue
                for (off, dtext) in split_decls(src[body_start:body_end]):
                    dm = re.match(r"\s*(--[\w-]+)\s*:\s*(.+)", dtext, re.S)
                    if dm and CUSTOM_PROP_RE.match(dm.group(1)):
                        props.setdefault(dm.group(1).strip(), dm.group(2).strip())
                    zm = ZIDX_RE.search(dtext)
                    if zm:
                        raw = zm.group(1).strip()
                        important = "important" in raw.lower()
                        clean = re.sub(r"!important", "", raw, flags=re.I).strip()
                        decls.append({
                            "selector": sel, "value_raw": clean, "important": important,
                            "line": line_of(src, body_start + off),
                            "spec": specificity(sel), "compound": final_compound(sel),
                        })
    walk(0, len(src), [])
    return props, decls


def resolve_value(raw: str, props: Dict[str, str]) -> Optional[int]:
    """Resolve a z-index value through the custom-prop registry to an int, or None."""
    v = raw.strip()
    seen = set()
    while True:
        vm = VAR_RE.fullmatch(v)
        if vm:
            name = vm.group(1)
            if name in seen:
                return None
            seen.add(name)
            if name in props:
                v = props[name].strip()
                continue
            if vm.group(2):
                v = vm.group(2).strip()
                continue
            return None
        break
    if v in ("auto", "inherit", "initial", "unset", "revert"):
        return None
    m = re.match(r"^([+-]?\d+)", v)
    return int(m.group(1)) if m and INT_RE.match(m.group(1)) else None


def guard(argv: List[str]) -> int:
    joined = " ".join(argv)
    for p in PROTECTED_PREFIXES:
        if p in joined:
            print(f"refused: protected path in arguments: {p}", file=sys.stderr)
            return 3
    m = BANNED_RE.search(joined)
    if m:
        print(f"refused: raw LAN IP in arguments: {m.group(0)}", file=sys.stderr)
        return 3
    return 0


def iter_files(root: Path, exclude: List[str]):
    if root.is_file():
        yield root; return
    for f in sorted(root.rglob("*")):
        if not f.is_file() or f.suffix.lower() not in (".css", ".html", ".htm"):
            continue
        rel = str(f)
        if any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(f.name, pat) for pat in exclude):
            continue
        if any(part in ("node_modules", "__pycache__", ".git", "dist", "build") for part in f.parts):
            continue
        yield f


def collect(roots: List[Path], exclude: List[str]):
    all_props: Dict[str, str] = {}
    rules: List[dict] = []           # every z-index decl, file-tagged, resolved
    inline: List[dict] = []          # inline style z-index, file+classes+id tagged
    files_scanned = 0
    for root in roots:
        for f in iter_files(root, exclude):
            files_scanned += 1
            try:
                text = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            props, decls = parse_css(text)
            for k, v in props.items():
                all_props.setdefault(k, v)
            for d in decls:
                d = dict(d)
                d["file"] = str(f)
                d["resolved"] = resolve_value(d["value_raw"], props)
                rules.append(d)
            # inline style attrs
            body = strip_comments(text)
            for m in STYLE_ATTR_RE.finditer(body):
                zm = ZIDX_RE.search(m.group(3))
                if not zm:
                    continue
                raw = zm.group(1).strip()
                important = "important" in raw.lower()
                clean = re.sub(r"!important", "", raw, flags=re.I).strip()
                attrs = m.group(1)
                cm = CLASS_ATTR_RE.search(attrs) or CLASS_ATTR_RE.search(m.group(0))
                im = ID_ATTR_RE.search(attrs) or ID_ATTR_RE.search(m.group(0))
                classes = tuple(cm.group(2).split()) if cm else ()
                elid = im.group(2).strip() if im else None
                inline.append({
                    "file": str(f), "line": line_of(body, m.start()),
                    "value_raw": clean, "important": important,
                    "resolved": resolve_value(clean, all_props),
                    "classes": classes, "id": elid,
                })
    return all_props, rules, inline, files_scanned


def audit(roots: List[Path], args) -> Tuple[dict, List[dict]]:
    props, rules, inline, files_scanned = collect(roots, args.exclude)
    findings: List[dict] = []

    def flag(code: str, file: str, line: int, detail: str, **extra):
        f = {"kind": f"{code} {LAW_TITLE[code]}", "file": file, "line": line,
             "message": detail}
        f.update(extra)
        findings.append(f)

    resolved = [r for r in rules if r["resolved"] is not None]
    importants = [r for r in rules if r["important"]]

    # ---- I1 / I2 ----
    for r in importants:
        v = r["resolved"]
        if v is not None and abs(v) > args.ceiling:
            flag("I2", r["file"], r["line"],
                 f'z-index: {r["value_raw"]} !important is BOTH a runaway magnitude '
                 f'(>|{args.ceiling}|) and a lock — nothing can outbid it without its own !important',
                 value=v)
        else:
            flag("I1", r["file"], r["line"],
                 f'z-index: {r["value_raw"]} !important freezes a tier; '
                 f'cascade origin/importance outranks every normal rule regardless of specificity',
                 value=v)
    # ---- I3 ----
    if len(importants) >= 2:
        first = sorted(importants, key=lambda r: (r["file"], r["line"]))[0]
        flag("I3", first["file"], first["line"],
             f'{len(importants)} !important z-index declarations in the tree — '
             f'the escalation war is live, not theoretical',
             count=len(importants))
    # ---- V1 / V2 : same final compound, same file ----
    by_key: Dict[Tuple[str, str], List[dict]] = {}
    for r in resolved:
        if not r["important"]:
            by_key.setdefault((r["file"], r["compound"]), []).append(r)
    for (file, compound), group in by_key.items():
        if len(group) < 2 or "|" not in compound:
            continue
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                if a["spec"] == b["spec"]:
                    if a["resolved"] != b["resolved"]:
                        lo, hi = (a, b) if a["line"] > b["line"] else (b, a)
                        flag("V2", file, lo["line"],
                             f'selector "{lo["selector"]}" and "{hi["selector"]}" equal '
                             f'specificity, same target {compound}, different z-index '
                             f'({lo["resolved"]} vs {hi["resolved"]}) — source order decides, '
                             f'cross-<link> order is a coin flip',
                             a_sel=lo["selector"], b_sel=hi["selector"],
                             a_val=lo["resolved"], b_val=hi["resolved"])
                    continue
                # strict specificity vs number inversion
                hi_spec, lo_spec = (a, b) if a["spec"] > b["spec"] else (b, a)
                if hi_spec["resolved"] < lo_spec["resolved"]:
                    flag("V1", file, hi_spec["line"],
                         f'more-specific selector "{hi_spec["selector"]}" '
                         f'(spec {hi_spec["spec"]}) declares z-index {hi_spec["resolved"]}, '
                         f'BELOW looser "{lo_spec["selector"]}" (spec {lo_spec["spec"]}) at '
                         f'{lo_spec["resolved"]} — specificity "promotion" loses to the number',
                         hi_spec_val=hi_spec["resolved"], lo_spec_val=lo_spec["resolved"])
    # ---- N1 : inline origin vs a CSS rule for the same target ----
    for inl in inline:
        if inl["resolved"] is None:
            continue
        hits = []
        for r in resolved:
            cids = r["compound"].split("|")
            sel_classes = set(cids[2].split(",")) if len(cids) > 2 and cids[2] else set()
            sel_ids = set(cids[1].split(",")) if len(cids) > 1 and cids[1] else set()
            matched = bool(sel_ids & ({inl["id"]} if inl["id"] else set())) or \
                bool(sel_classes & set(inl["classes"]))
            if matched and r["resolved"] != inl["resolved"]:
                hits.append(r)
        for r in hits:
            shield = " (its !important would override the inline value)" if r["important"] else ""
            flag("N1", inl["file"], inl["line"],
                 f'inline style z-index: {inl["resolved"]} outranks CSS rule '
                 f'"{r["selector"]}" ({r["resolved"]}) for the same target{shield} — '
                 f'the stylesheet map under-reports what paints',
                 inline_val=inl["resolved"], css_val=r["resolved"],
                 css_rule=r["selector"], css_important=r["important"])
    # ---- G1 : magic number census ----
    magic_decls = [r for r in resolved if not r["important"] and abs(r["resolved"]) in MAGIC]
    magic_vals = sorted({r["resolved"] for r in magic_decls})
    if magic_decls and (len(magic_vals) >= 1):
        worst_file = magic_decls[0]
        flag("G1", worst_file["file"], worst_file["line"],
             f'{len(magic_decls)} z-index declarations use round magic numbers '
             f'({", ".join(str(v) for v in magic_vals)}) instead of an ordered token scale',
             magic_values=magic_vals, count=len(magic_decls))

    counts = {code: sum(1 for f in findings if f["kind"].startswith(code + " "))
              for code in LAW_ORDER}
    errors = sum(1 for f in findings if f["kind"].split()[0] in ERROR_LAWS)
    advisories = len(findings) - errors
    findings.sort(key=lambda f: (f["file"], f["line"], f["kind"]))
    report = {
        "schema": SCHEMA, "version": VERSION,
        "files_scanned": files_scanned,
        "zindex_declarations": len(rules),
        "inline_zindex": len(inline),
        "layer_tokens": sum(1 for k in props if re.match(r"^--(z|layer|stack|tier|depth|elev)", k, re.I)),
        "important_count": len(importants),
        "magic_declarations": len(magic_decls),
        "findings": findings, "counts_by_kind": counts,
        "errors": errors, "advisories": advisories,
    }
    return report, findings


def render_md(rep: dict) -> str:
    out = [f"# z-index cascade conflict map ({SCHEMA})", "",
           f"- files: {rep['files_scanned']} | declarations: {rep['zindex_declarations']}"
           f" | inline: {rep['inline_zindex']} | !important: {rep['important_count']}",
           f"- errors: {rep['errors']} | advisories: {rep['advisories']}", "",
           "| kind | file | line | detail |", "|---|---|---|---|"]
    for f in rep["findings"]:
        out.append(f"| {f['kind']} | {Path(f['file']).name} | {f['line']} | {f['message']} |")
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    rc = guard(argv)
    if rc:
        return rc
    ap = argparse.ArgumentParser(prog="css_zindex_cascade_conflict_cli.py")
    ap.add_argument("roots", nargs="*", type=Path)
    ap.add_argument("--root", action="append", type=Path, dest="roots", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--ceiling", type=int, default=1000)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out", type=Path)
    ap.add_argument("--md-out", type=Path)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--version", action="store_true")
    args = ap.parse_args(argv)
    if args.version:
        print(VERSION); return 0
    if not args.roots:
        print("error: at least one --root or positional path is required", file=sys.stderr)
        return 2
    for r in args.roots:
        if not r.exists():
            print(f"error: no such path: {r}", file=sys.stderr)
            return 2
    if args.ceiling < 1:
        print("error: --ceiling must be >= 1", file=sys.stderr)
        return 2
    rep, findings = audit(args.roots, args)
    if rep["zindex_declarations"] == 0 and rep["inline_zindex"] == 0:
        print("error: zero z-index declarations found", file=sys.stderr)
        return 2
    payload = json.dumps(rep, indent=2, ensure_ascii=False)
    if args.json:
        print(payload)
    elif not args.quiet:
        print(render_md(rep))
    if args.json_out:
        args.json_out.write_text(payload + "\n", encoding="utf-8")
    if args.md_out:
        args.md_out.write_text(render_md(rep), encoding="utf-8")
    if rep["errors"]:
        return 1
    if args.strict_advisories and rep["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
