#!/usr/bin/env python3
r"""check_css_var_usage.py — per-file declared-vs-referenced CSS custom-property ledger.

W338 (mm4, 2026-12-26). Offline stdlib-only, read-only. Audits every
``*.css`` under ``--root`` (default ``site``) and reports, PER FILE, the
requested axis: which ``--tokens`` that file DECLARES (``--x:``) versus which
it REFERENCES (``var(--x)``), resolving each reference against the whole
corpus — this CSS file (local), another CSS file (cross-file), a non-CSS
surface (HTML ``style=`` attribute / JS ``setProperty``), or nowhere
(dangling). W176/W269 group by TOKEN; neither emits a per-file ledger.

NOT a third copy. The requested law already exists twice:
  * scripts/check_css_custom_props.py (W176, l3-portfolio/css-custom-props/v1)
    — naive name-level unused set-difference over css+html.
  * scripts/css_unused_custom_prop_cli.py (W269,
    l3-portfolio/css-unused-custom-prop/v1) — fixed-point liveness, dangling
    L2/L4, case near-miss, linked-stylesheet graph, fallback advisories.
Both answer "is this token used/dead globally". Neither answers the operator
question this CLI owns: which stylesheet lines would break, and WHY the
resolution isn't global-only —
  F1 ``dangling_no_fallback``   a var(--x) in a .css whose name is declared on
     NO surface and carries no fallback text -> invalid at computed-value
     time (css-variables-1; MDN var()). W269's L2 fires over css+html+js with
     liveness fixed-points; F1 is the plain per-file ledger gate and marks the
     JS-declared class as A2 instead of erroring (a runtime setProperty IS a
     declaration for that element subtree).
  F2 ``conditional_scope_gap``  every CSS declaration of --x lives inside a
     conditional at-rule (@media/@supports/@container) while some CSS
     reference sits unconditionally OUTSIDE any at-rule -> the reference
     misses at computed-value time whenever the condition is false (e.g. a
     light-mode page reading a token declared only under
     @media (prefers-color-scheme: dark)). No sibling judges scope at all:
     W176 explicitly treats same-file at-rule duplicates as "never an
     advisory", W269 parses @import and <link> but never at-rule conditions.
  A1 ``resolved_cross_file``    reference satisfied only by another CSS file:
     the file silently depends on co-load order. Census advisory, ranked.
  A2 ``declared_outside_css``   reference satisfied only by an HTML style
     attribute or JS setProperty. Advisory (fragile coupling, not a defect).
  A3 ``fallback_only``          reference dangling in CSS yet carrying a
     fallback: the render is the fallback, never the design token. Advisory.

Declarations counted: ``--name\s*:`` outside comments/strings, and
``@property --name`` headers (guaranteed-value API, w3.org/TR/css-properties-
values-api/ — never a dangling target). References counted via balanced-paren
``var(`` scan (fallback = top-level comma after the name; nested var( in the
fallback still counts). Comments/strings blanked IN PLACE (newlines survive,
so line numbers are real — W269 point 3). At-rule stack from a linear
brace walk; selectors tracked, conditions = @media/@supports/@container only
(@keyframes/@font-face children are not conditions).

Exit codes: 0 clean (no F1/F2), 1 findings, 2 InputLaw (missing root / not a
directory / zero *.css files). Outputs: Markdown stdout or --md-out, JSON
--json-out. Deterministic: files sorted, sites in document order, sorted keys.
Schema l3-portfolio/css-var-usage/v1.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/css-var-usage/v1"
ERROR_LAWS = ("dangling_no_fallback", "conditional_scope_gap")
ADVISORY_LAWS = ("resolved_cross_file", "declared_outside_css",
                 "fallback_only")

NAME = r"--[-\w]+"
DECL_RE = re.compile(rf"({NAME})\s*:")
PROP_RE = re.compile(rf"@property\s+({NAME})", re.I)
COND_RE = re.compile(r"^@(media|supports|container)\b", re.I)
COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
STR_RE = re.compile(r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'")
STYLE_ATTR_RE = re.compile(
    r"style\s*=\s*(\"[^\"]*\"|'[^']*')", re.I | re.S)
STYLE_BLOCK_RE = re.compile(
    r"<style\b[^>]*>(.*?)</style>", re.I | re.S)
SETPROP_RE = re.compile(
    rf"setProperty\(\s*[\"']({NAME})[\"']", re.I)


def _blank(match: re.Match) -> str:
    """Replace with same-length, newline-preserving filler."""
    return "".join("\n" if ch == "\n" else " " for ch in match.group(0))


def scrub(text: str, strings: bool = True) -> str:
    """Comments (always) then strings (optional) blanked in place, so
    positions/lines are preserved. HTML/JS scans pass strings=False: the
    declaration lives INSIDE a quoted attribute or setProperty() argument."""
    out = COMMENT_RE.sub(_blank, text)
    return STR_RE.sub(_blank, out) if strings else out


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def at_rule_stack(text: str) -> List[Tuple[int, Tuple[str, ...]]]:
    """Sorted (content_start, enclosing_blocks) breakpoints from a brace walk.

    Blocks are the pending selector/at-rule prelude, outermost first.
    """
    stack: List[str] = []
    out: List[Tuple[int, Tuple[str, ...]]] = []
    pending: List[str] = []
    for pos, ch in enumerate(text):
        if ch == "{":
            block = re.sub(r"\s+", " ", "".join(pending).strip())
            stack.append(block)
            out.append((pos + 1, tuple(stack)))
            pending = []
        elif ch == "}":
            if stack:
                stack.pop()
            pending = []
        elif ch == ";":
            pending = []
        else:
            pending.append(ch)
    return out


class _Ctx:
    """Binary search the breakpoints for the enclosing blocks at a position."""

    def __init__(self, text: str) -> None:
        self.marks = at_rule_stack(text)

    def blocks(self, pos: int) -> Tuple[str, ...]:
        lo, hi = 0, len(self.marks) - 1
        best: Tuple[str, ...] = ()
        while lo <= hi:
            mid = (lo + hi) // 2
            if self.marks[mid][0] <= pos:
                best = self.marks[mid][1]
                lo = mid + 1
            else:
                hi = mid - 1
        return best

    def conditions(self, pos: int) -> Tuple[str, ...]:
        return tuple(b for b in self.blocks(pos) if COND_RE.match(b))


NAME_RE = re.compile(NAME)


def var_sites(text: str) -> List[Tuple[str, bool, int]]:
    """(name, has_fallback, pos) for every var(--x…) call, balanced-paren.

    A nested var() inside a fallback is still a reference site and is
    reported too; strings/comments must already be scrubbed.
    """
    sites: List[Tuple[str, bool, int]] = []
    i = 0
    low = text.lower()
    while True:
        j = low.find("var(", i)
        if j < 0:
            return sites
        if j and (text[j - 1].isalnum() or text[j - 1] in "-_"):
            i = j + 4
            continue
        k = j + 4
        while k < len(text) and text[k].isspace():
            k += 1
        m = NAME_RE.match(text, k)
        if not m or m.start() != k:
            i = j + 4
            continue
        name = m.group(0)
        depth = 1
        p = k + len(name)
        fallback_top_comma = False
        while p < len(text) and depth:
            c = text[p]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
            elif c == "," and depth == 1:
                fallback_top_comma = True
            p += 1
        sites.append((name, fallback_top_comma, j))
        i = k + len(name)  # keep scanning: nested var() is its own site


def _noncss_declared(root: Path) -> set:
    """Tokens declared outside .css files: HTML <style> blocks + style=
    attributes, JS setProperty('name',…) and JS template-literal ``--x:``.
    A page-scoped declaration is still a declaration; F1 only fires when the
    name exists nowhere (a false gate is worse than a missed one)."""
    names: set = set()
    for f in sorted(list(root.rglob("*.html")) + list(root.rglob("*.js"))):
        if not f.is_file():
            continue
        text = scrub(f.read_text(encoding="utf-8", errors="replace"), strings=False)
        for block in STYLE_BLOCK_RE.findall(text):
            names.update(m.group(1) for m in DECL_RE.finditer(block))
        for attr in STYLE_ATTR_RE.finditer(text):
            names.update(m.group(1) for m in DECL_RE.finditer(attr.group(1)))
        names.update(m.group(1) for m in SETPROP_RE.finditer(text))
        if f.suffix == ".js":
            names.update(m.group(1) for m in DECL_RE.finditer(text))
    return {n for n in names if n}


def audit_css_file(path: Path, root: Path, ctx: _Ctx,
                   text: str) -> Dict[str, Any]:
    decls = []
    for m in PROP_RE.finditer(text):
        decls.append({"name": m.group(1), "line": _line_of(text, m.start()),
                      "kind": "property"})
    for m in DECL_RE.finditer(text):
        cond = bool(ctx.conditions(m.start()))
        decls.append({"name": m.group(1), "line": _line_of(text, m.start()),
                      "kind": "conditional" if cond else "plain"})
    refs = [{"name": n, "fallback": fb, "line": _line_of(text, pos)}
            for n, fb, pos in var_sites(text)]
    return {"file": path.relative_to(root).as_posix(),
            "declared": decls, "referenced": refs}


def summarize(root: Path) -> Dict[str, Any]:
    css = sorted(p for p in root.rglob("*.css") if p.is_file())
    results = []
    for p in css:
        text = scrub(p.read_text(encoding="utf-8", errors="replace"))
        results.append(audit_css_file(p, root, _Ctx(text), text))
    decl_css: Dict[str, List[Tuple[str, bool]]] = {}
    for res in results:
        for d in res["declared"]:
            decl_css.setdefault(d["name"], []).append(
                (res["file"], d["kind"] == "conditional"))
    outside = _noncss_declared(root)
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    per_file_rows: List[Dict[str, Any]] = []
    for res in results:
        local = {d["name"] for d in res["declared"]}
        row = {"file": res["file"], "declared": len(local),
               "referenced": len({r["name"] for r in res["referenced"]}),
               "local": 0, "cross_file": 0, "outside_css": 0,
               "dangling": 0}
        for r in res["referenced"]:
            n = r["name"]
            if n in local:
                row["local"] += 1
                continue
            css_decl = decl_css.get(n)
            if css_decl:
                row["cross_file"] += 1
                advisories.append({"file": res["file"], "law":
                                   "resolved_cross_file", "name": n,
                                   "line": r["line"],
                                   "declared_in": sorted({f for f, _ in
                                                           css_decl})})
                continue
            if n in outside:
                row["outside_css"] += 1
                advisories.append({"file": res["file"], "law":
                                   "declared_outside_css", "name": n,
                                   "line": r["line"]})
                continue
            row["dangling"] += 1
            law = "fallback_only" if r["fallback"] \
                else "dangling_no_fallback"
            rec = {"file": res["file"], "law": law, "name": n,
                   "line": r["line"]}
            (advisories if law in ADVISORY_LAWS else
             findings).append(rec)
        per_file_rows.append(row)
    # F2: declared only under conditional at-rules, referenced outside them
    uncond_refs: Dict[str, Tuple[str, int]] = {}
    for res in results:
        text = scrub(Path(root, res["file"]).read_text(
            encoding="utf-8", errors="replace"))
        ctx = _Ctx(text)
        for name, _fb, pos in var_sites(text):
            if name not in uncond_refs and not ctx.conditions(pos):
                uncond_refs[name] = (res["file"], _line_of(text, pos))
    for n, sites in sorted(decl_css.items()):
        if not all(cond for _, cond in sites):
            continue
        hit = uncond_refs.get(n)
        if hit:
            findings.append({
                "file": hit[0], "law": "conditional_scope_gap",
                "name": n, "line": hit[1],
                "declared_in": sorted({f for f, _ in sites})})
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    by_advisory: Dict[str, int] = {}
    for a in advisories:
        by_advisory[a["law"]] = by_advisory.get(a["law"], 0) + 1
    return {
        "schema": SCHEMA,
        "root": str(root),
        "summary": {
            "css_files": len(css),
            "declared_tokens_css": len(decl_css),
            "declared_tokens_outside_css": len(outside),
            "reference_sites": sum(len(r["referenced"]) for r in results),
            "findings": len(findings),
            "advisories": len(advisories),
            "by_law": dict(sorted(by_law.items())),
            "by_advisory": dict(sorted(by_advisory.items())),
            "clean": not findings,
        },
        "findings": findings,
        "advisories": advisories,
        "files": per_file_rows,
        "pages": results,
    }


def render_md(payload: Dict[str, Any], title: str) -> str:
    s = payload["summary"]
    lines = [f"# {title}", "",
             f"- schema: `{payload['schema']}`",
             f"- root: `{payload['root']}`",
             f"- css files: {s['css_files']}  tokens declared(css): "
             f"{s['declared_tokens_css']}  declared(outside css): "
             f"{s['declared_tokens_outside_css']}  reference sites: "
             f"{s['reference_sites']}",
             f"- findings: {s['findings']}  advisories: {s['advisories']}  "
             f"by_law: {json.dumps(s['by_law'], sort_keys=True)}",
             f"- by_advisory: "
             f"{json.dumps(s['by_advisory'], sort_keys=True)}",
             f"- verdict: {'CLEAN' if s['clean'] else 'FINDINGS'}", ""]
    if payload["findings"]:
        lines += ["## Findings", "", "|file|line|law|token|",
                  "|---|---|---|---|"]
        for f in payload["findings"]:
            lines.append(f"|{f['file']}|{f['line']}|{f['law']}|{f['name']}|")
        lines.append("")
    if payload["advisories"]:
        lines += ["## Advisories (rc-neutral)", "",
                  "|law|count|", "|---|---|"]
        for k, v in sorted(payload["summary"]["by_advisory"].items()):
            lines.append(f"|{k}|{v}|")
        lines.append("")
    lines += ["## Per-file ledger", "",
              "|file|declared|referenced|local|cross_file|outside_css|"
              "dangling|", "|---|---|---|---|---|---|---|"]
    for row in payload["files"]:
        lines.append(f"|{row['file']}|{row['declared']}|{row['referenced']}"
                     f"|{row['local']}|{row['cross_file']}"
                     f"|{row['outside_css']}|{row['dangling']}|")
    lines.append("")
    return "\n".join(lines)


def _inputlaw(msg: str) -> int:
    print(f"css-var-usage InputLaw: {msg}", file=sys.stderr)
    return 2


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="site",
                    help="root to scan for *.css (default: site)")
    ap.add_argument("--md-out", default=None,
                    help="write the Markdown report here (default: stdout)")
    ap.add_argument("--json-out", default=None,
                    help="write the JSON payload here")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.exists():
        return _inputlaw(f"root missing: {root}")
    if not root.is_dir():
        return _inputlaw(f"root not a directory: {root}")
    payload = summarize(root)
    if payload["summary"]["css_files"] == 0:
        return _inputlaw(f"zero CSS files under {root}")

    md = render_md(payload,
                   "CSS custom-property usage ledger (declared vs referenced)")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    else:
        print(md)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    s = payload["summary"]
    print(f"css-var-usage: files={s['css_files']} "
          f"tokens={s['declared_tokens_css']} refs={s['reference_sites']}"
          f" findings={s['findings']} advisories={s['advisories']}"
          f" by_law={json.dumps(s['by_law'], sort_keys=True)}")
    return 0 if s["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
