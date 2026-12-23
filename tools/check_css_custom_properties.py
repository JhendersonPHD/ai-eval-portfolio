#!/usr/bin/env python3
"""check_css_custom_properties.py — CSS custom-property usage ledger (CSS -> MD).

Lists every ``--token`` custom property across the audited stylesheets and
judges it against its own ``var()`` references:

  * declared but never referenced          -> D1 finding
  * referenced, never declared, NO fallback -> D2 finding (resolves to nothing)
  * declared more than once                 -> D3 finding (last-wins drift)
  * referenced, never declared, WITH fallback -> A1 advisory (the fallback rescues it)
  * declared outside any rule block         -> A2 advisory (browsers drop it)

Input: one or more CSS files (``--file``) or every ``*.css`` under ``--root``.
Output: a Markdown ledger (declared-vs-referenced table + findings + advisories)
and, with ``--json``, the machine envelope (schema SCHEMA below).

Laws (findings, move the exit code)
  D1_unused_declared_token     a token declared somewhere in the audited set
                               with zero ``var()`` references anywhere in it.
  D2_undefined_reference_no_fallback
                               ``var(--x)`` with no top-level fallback comma and
                               ``--x`` declared nowhere in the set: the property
                               resolves to the guaranteed-invalid value.
  D3_duplicate_declaration     ``--x`` declared two or more times in the set;
                               the last declaration in source order wins, which
                               is drift waiting to happen.

Advisories (never move the exit code)
  A1_undefined_reference_with_fallback
                               ``var(--x, fallback)`` for an undeclared ``--x``:
                               the fallback rescues it, but the token is still
                               missing from the ledger.
  A2_declaration_outside_block a ``--x: value`` at brace depth 0 (no enclosing
                               rule): CSS custom properties only take effect
                               inside a declaration block, so browsers drop it.

Measurement laws (stated because they are observable)
  * ``/* ... */`` comments are stripped first (newlines preserved, so line
    numbers stay true); a commented-out ``var(--x)`` is NOT a reference and a
    commented-out ``--x: v`` is NOT a declaration.
  * Quoted strings are blanked (same length, newlines kept) before scanning:
    ``content: "--x"`` is neither declaration nor reference, and a comma inside
    a string cannot fake a fallback. Each string keeps its OPENING QUOTE as a
    non-whitespace marker so a string-only fallback (``var(--x, "a,b")``) stays
    distinguishable from an empty one (``var(--x,)``). Approximation, stated.
  * Token names are ``--[A-Za-z0-9_-]+`` and CASE-SENSITIVE: ``--Brand`` and
    ``--brand`` are different tokens.
  * A ``var()`` reference counts its first argument; a NESTED ``var()`` inside a
    fallback counts too (``var(--a, var(--b))`` references both a and b).
  * "has fallback" means the ``var()`` call contains a top-level comma WITH
    non-whitespace content before its matching close paren (nesting-aware),
    tracked PER REFERENCE — two ``var()`` calls on one line are judged
    independently. MDN: an EMPTY fallback (``var(--a,)``) does not rescue;
    it resolves to guaranteed-invalid exactly like an omitted one.
  * A token is judged across the WHOLE audited set, not per file: a token
    declared in one stylesheet and referenced in another is ``ok`` (custom
    properties cascade across stylesheets of one document). Per-file placement
    is still reported in the ledger.
  * Depth at a match = ``{`` count before it minus ``}`` count before it, over
    the comment-stripped, string-blanked text (braces inside strings/comments
    are already neutralised).
  * ``@supports`` feature-query names (``@supports (--x: 1)``) are counted as
    depth-0 declarations — an approximation, stated.

Divergence check (why a new tool)
  tools/dark_token_parity.py reads custom properties but judges LIGHT/DARK
  PLANE PARITY (which base-plane tokens the prefers-color-scheme block never
  re-declares); there, duplicate declarations are an approximation, never a
  finding, and ``var()`` references are never counted. tools/check_color_contrast.py
  judges computed colors, not token usage. None builds a declared-vs-referenced
  ledger. Disjoint judgment, so a new tool.

Exit contract: 0 = clean, 2 = findings, 1 = usage/IO error (fail-closed).
Same ordering as tools/check_table_unit_alignment.py (W206); the 0/1/2 family
of W365/W366/W367 diverges — deliberate, recorded here.

Stdlib only: argparse, json, os, re, sys. No clock, no hostname, no randomness.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

SCHEMA = "l3-portfolio/css-custom-property-audit/v1"
TOOL_NAME = "tools/check_css_custom_properties.py"

FINDING_LAWS = (
    "D1_unused_declared_token",
    "D2_undefined_reference_no_fallback",
    "D3_duplicate_declaration",
)
ADVISORY_LAWS = (
    "A1_undefined_reference_with_fallback",
    "A2_declaration_outside_block",
)

_NAME = r"--[A-Za-z0-9_-]+"
_DECL_RE = re.compile(rf"({_NAME})\s*:")
_VAR_RE = re.compile(rf"var\(\s*({_NAME})")
_COMMENT_RE = re.compile(r"(/\*.*?(?:\*/|$))", re.S)
_STRING_RE = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'')


def _line_of(text: str, idx: int) -> int:
    return text.count("\n", 0, idx) + 1


def _depth_at(text: str, idx: int) -> int:
    return text.count("{", 0, idx) - text.count("}", 0, idx)


def strip_comments(text: str) -> str:
    """Blank /* */ comments, preserving length and newlines."""
    parts = _COMMENT_RE.split(text)
    out = []
    for k, part in enumerate(parts):
        if k % 2 == 0:
            out.append(part)
        else:
            out.append("".join("\n" if c == "\n" else " " for c in part))
    return "".join(out)


def blank_strings(text: str) -> str:
    """Blank quoted strings, preserving length and newlines.

    Each string keeps its opening quote as a non-whitespace marker so a
    string-only fallback (var(--x, "a,b")) stays distinguishable from an
    empty one (var(--x,)).
    """
    return _STRING_RE.sub(
        lambda m: m.group(0)[0] + " " * (len(m.group(0)) - 1), text)


def _scan_var(text: str, paren_idx: int):
    """paren_idx = index of the '(' of var(.

    Returns (has_fallback, closed). has_fallback is True only when a
    top-level comma AND non-whitespace content follow it before the matching
    ')': MDN says ``var(--a,)`` (empty fallback) is valid but resolves to
    guaranteed-invalid when --a is missing, exactly like an omitted fallback.
    closed is False for an unterminated var(.
    """
    depth = 0
    i = paren_idx
    n = len(text)
    comma_at = -1
    while i < n:
        c = text[i]
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                fb = comma_at >= 0 and text[comma_at + 1:i].strip() != ""
                return fb, True
        elif c == "," and depth == 1 and comma_at < 0:
            comma_at = i
        i += 1
    tail = text[comma_at + 1:].strip() if comma_at >= 0 else ""
    return tail != "", False


def _inside_var(css: str, idx: int) -> bool:
    """True when idx sits inside a var( ... ) call.

    Walks backwards counting parens: the position is inside a var() iff the
    nearest enclosing unmatched '(' belongs to a 'var' prefix.
    """
    depth = 0
    i = idx - 1
    while i >= 0:
        c = css[i]
        if c == ")":
            depth += 1
        elif c == "(":
            if depth == 0:
                prefix = css[max(0, i - 3):i]
                return prefix.endswith("var")
            depth -= 1
        i -= 1
    return False


def scan(css: str):
    """Scan comment-stripped, string-blanked CSS.

    Returns (decls, refs):
      decls = [(name, line, depth), ...]   in source order
      refs  = [(name, line, has_fallback), ...] in source order
    An unterminated ``var(`` still counts as a reference (has_fallback False).
    """
    decls = []
    for m in _DECL_RE.finditer(css):
        idx = m.start()
        if _inside_var(css, idx):
            continue
        decls.append((m.group(1), _line_of(css, idx), _depth_at(css, idx)))
    refs = []
    for m in _VAR_RE.finditer(css):
        open_idx = m.start() + css[m.start():m.end()].index("(")
        has_fb, _closed = _scan_var(css, open_idx)
        refs.append((m.group(1), _line_of(css, m.start()), has_fb))
    return decls, refs


def _esc(s: str) -> str:
    return s.replace("|", "\\|")


def _sort_key(item: dict):
    return (item["law"], item["file"], item["line"], item["detail"])


def audit(paths: list) -> dict:
    """Audit every stylesheet; return the machine envelope (schema SCHEMA)."""
    token_decl = {}        # token -> {path: [lines]}
    token_ref = {}         # token -> {path: [(line, has_fallback), ...]}
    decl_count = {}        # token -> total declarations in set
    a2 = []                # depth-0 declarations

    for path in paths:
        with open(path, encoding="utf-8") as fh:
            raw = fh.read()
        css = blank_strings(strip_comments(raw))
        decls, refs = scan(css)
        for name, line, depth in decls:
            token_decl.setdefault(name, {}).setdefault(path, []).append(line)
            decl_count[name] = decl_count.get(name, 0) + 1
            if depth == 0:
                a2.append({"law": "A2_declaration_outside_block",
                           "file": path, "line": line,
                           "column_index": -1, "column_label": "",
                           "rows": [],
                           "detail": f"{name} declared at brace depth 0; "
                                     "browsers drop it (needs a rule block)"})
        for name, line, has_fb in refs:
            token_ref.setdefault(name, {}).setdefault(path, []).append(
                (line, has_fb))

    tokens = []
    findings = []
    advisories = list(a2)

    for name in sorted(set(token_decl) | set(token_ref)):
        d_files = token_decl.get(name, {})
        r_files = token_ref.get(name, {})
        declared = bool(d_files)
        referenced = bool(r_files)
        n_decl = decl_count.get(name, 0)
        all_fb = all(fb for f in r_files.values() for _, fb in f)
        no_fb_refs = [(path, ln) for path, f in sorted(r_files.items())
                      for ln, fb in f if not fb]

        if declared and not referenced:
            verdict = "unused"
        elif referenced and not declared:
            verdict = "undefined-rescued" if all_fb else "undefined"
        elif declared and referenced and n_decl >= 2:
            verdict = "duplicate"
        else:
            verdict = "ok"

        tokens.append({
            "token": name,
            "verdict": verdict,
            "declaration_count": n_decl,
            "reference_count": sum(len(f) for f in r_files.values()),
            "declared_in": [{"file": p, "lines": sorted(ls)}
                            for p, ls in sorted(d_files.items())],
            "referenced_in": [{"file": p,
                               "lines": sorted(ln for ln, _ in f),
                               "fallback_lines": sorted(ln for ln, fb in f
                                                        if fb)}
                              for p, f in sorted(r_files.items())],
        })

        if verdict == "unused":
            first_p, first_ls = next(
                (p, ls) for p, ls in sorted(d_files.items()))
            findings.append({
                "law": "D1_unused_declared_token", "file": first_p,
                "line": min(first_ls), "column_index": -1,
                "column_label": "", "rows": [],
                "detail": f"{name} declared at line(s) "
                          f"{sorted(first_ls)} but never referenced by any "
                          "var() in the audited set"})
        elif verdict in ("undefined", "undefined-rescued"):
            if verdict == "undefined" and no_fb_refs:
                findings.append({
                    "law": "D2_undefined_reference_no_fallback",
                    "file": no_fb_refs[0][0], "line": no_fb_refs[0][1],
                    "column_index": -1, "column_label": "", "rows": [],
                    "detail": f"{name} referenced without fallback at "
                              f"{os.path.basename(no_fb_refs[0][0])}:"
                              f"{no_fb_refs[0][1]}; declared nowhere in the "
                              "audited set"})
            else:
                first_p, first_f = next(
                    (p, f) for p, f in sorted(r_files.items()))
                advisories.append({
                    "law": "A1_undefined_reference_with_fallback",
                    "file": first_p,
                    "line": min(ln for ln, _ in first_f),
                    "column_index": -1, "column_label": "", "rows": [],
                    "detail": f"{name} undeclared but rescued by fallback at "
                              f"line(s) "
                              f"{sorted(ln for ln, fb in first_f if fb)}"})
        elif verdict == "duplicate":
            second = _second_decl_line(d_files, n_decl)
            findings.append({
                "law": "D3_duplicate_declaration", "file": second[0],
                "line": second[1], "column_index": -1,
                "column_label": "", "rows": [],
                "detail": f"{name} declared {n_decl} times; the last "
                          "declaration wins (source order)"})

    findings.sort(key=_sort_key)
    advisories.sort(key=_sort_key)
    return {
        "schema": SCHEMA,
        "tool": TOOL_NAME,
        "files": list(paths),
        "tokens": tokens,
        "findings": findings,
        "advisories": advisories,
        "counts": {
            "files": len(paths),
            "tokens": len(tokens),
            "declared_tokens": sum(1 for t in tokens
                                   if t["declaration_count"] > 0),
            "referenced_tokens": sum(1 for t in tokens
                                     if t["reference_count"] > 0),
            "findings": len(findings),
            "advisories": len(advisories),
        },
    }


def _second_decl_line(d_files: dict, n_decl: int):
    """(file, line) of the n_decl-th declaration in sorted source order."""
    occ = sorted((p, ln) for p, ls in d_files.items() for ln in ls)
    return occ[min(n_decl - 1, len(occ) - 1)]


def render_md(env: dict, title: str) -> str:
    out = []
    out.append(f"# {title}")
    out.append("")
    out.append(f"`{env['tool']}` — schema `{env['schema']}` — exit contract "
               "0 clean / 2 findings / 1 error")
    out.append("")
    out.append("## Summary")
    out.append("")
    c = env["counts"]
    out.append(f"- Stylesheets scanned: {c['files']}")
    out.append(f"- Tokens: {c['tokens']} "
               f"({c['declared_tokens']} declared, "
               f"{c['referenced_tokens']} referenced)")
    out.append(f"- Findings: {c['findings']} | Advisories: {c['advisories']}")
    out.append(f"- Verdict: {'FINDINGS' if c['findings'] else 'CLEAN'}")
    out.append("")
    out.append("## Token ledger (declared vs referenced)")
    out.append("")
    out.append("| Token | Verdict | Declarations | References "
               "| Declared in | Referenced in |")
    out.append("|---|---|---:|---:|---|---|")
    for t in env["tokens"]:
        decl = ", ".join(
            f"{os.path.basename(d['file'])}:{','.join(map(str, d['lines']))}"
            for d in t["declared_in"]) or "—"
        refs = ", ".join(
            f"{os.path.basename(r['file'])}:{','.join(map(str, r['lines']))}"
            for r in t["referenced_in"]) or "—"
        out.append(f"| `{_esc(t['token'])}` | {t['verdict']} "
                   f"| {t['declaration_count']} | {t['reference_count']} "
                   f"| {_esc(decl)} | {_esc(refs)} |")
    if not env["tokens"]:
        out.append("| — | — | 0 | 0 | — | — |")
    out.append("")
    out.append("## Findings")
    out.append("")
    out.append("| # | File | Line | Law | Detail |")
    out.append("|---:|---|---:|---|---|")
    for i, f in enumerate(env["findings"], 1):
        out.append(f"| {i} | {_esc(f['file'])} | {f['line']} "
                   f"| {f['law']} | {_esc(f['detail'])} |")
    if not env["findings"]:
        out.append("| — | — | — | — | none |")
    out.append("")
    out.append("## Advisories")
    out.append("")
    out.append("| # | File | Line | Law | Detail |")
    out.append("|---:|---|---:|---|---|")
    for i, a in enumerate(env["advisories"], 1):
        out.append(f"| {i} | {_esc(a['file'])} | {a['line']} "
                   f"| {a['law']} | {_esc(a['detail'])} |")
    if not env["advisories"]:
        out.append("| — | — | — | — | none |")
    out.append("")
    return "\n".join(out) + "\n"


def _write_atomic(path: str, text: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description="CSS custom-property usage ledger (CSS -> MD).")
    ap.add_argument("files", nargs="*", help="CSS files to audit")
    ap.add_argument("--root", action="append", default=[],
                    help="directory whose *.css files are audited "
                         "(repeatable)")
    ap.add_argument("--json", action="store_true",
                    help="print the machine envelope")
    ap.add_argument("--md", action="store_true",
                    help="force the Markdown report even with --quiet")
    ap.add_argument("--out", metavar="PATH",
                    help="write the Markdown report to PATH (atomic); with "
                         "--json also write <stem>.json")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the Markdown report")
    ap.add_argument("--title", metavar="TEXT", help="report title")
    args = ap.parse_args(argv)

    paths = list(args.files)
    for root in args.root:
        if not os.path.isdir(root):
            print(f"error: --root is not a directory: {root}", file=sys.stderr)
            return 1
        paths.extend(sorted(
            os.path.join(root, name) for name in os.listdir(root)
            if name.endswith(".css")
            and os.path.isfile(os.path.join(root, name))))
    if not paths:
        print("error: no input files (pass FILE... or --root DIR)",
              file=sys.stderr)
        return 1
    for p in paths:
        if not os.path.isfile(p):
            print(f"error: not a file: {p}", file=sys.stderr)
            return 1

    try:
        env = audit(paths)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    title = args.title or (
        f"CSS Custom Property Audit \u2014 {os.path.basename(paths[0])}")
    md = render_md(env, title)
    payload = json.dumps(env, indent=2)

    if args.json:
        print(payload)
    if not args.quiet or args.md:
        print(md, end="")
    if args.out:
        _write_atomic(args.out, md)
        if args.json:
            stem, _ext = os.path.splitext(args.out)
            _write_atomic(stem + ".json", payload + "\n")

    return 2 if env["counts"]["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
