#!/usr/bin/env python3
"""css_duplicate_selector_audit_cli.py — offline read-only duplicate-selector
AUDITOR keyed on resolved selector IDENTITY, not block-text equality.
Stdlib only, zero network.

Why a second CSS-dupe tool (dedup-first): ``check_css_dupes.py`` law D2 groups
on ``(raw selector text, normalized body)`` per page — it catches ONLY
byte-similar redundant blocks and explicitly refuses same-selector/
different-body as "legal cascade". stylelint's ``no-duplicate-selectors``
(the reference implementation; fetched live 2026-12-26 from
stylelint.io/user-guide/rules/no-duplicate-selectors) treats ``.foo {} .bar {}
.foo {}`` AS a duplicate (split declarations are the maintenance hazard),
normalizes ``a d, b > c`` == ``b>c, a d``, splits selector lists, honors CSS
Nesting resolution (``a b {}`` and ``a { & b {} }`` ARE duplicates), and
exempts duplicates in different selector lists (``a {} a, b {}``) and under
different parent nodes / at-rule scopes. D2 misses all of that. This CLI owns
the selector-identity axis; no incumbent touched; distinct schema.

Identity model (each pinned by tests):
  - Selector lists split on TOP-LEVEL commas only: ``:is(a, b)`` keeps its
    inner commas (depth/quote tracking).
  - Whitespace around combinators ``> + ~ ,`` canonicalized to one space;
    other runs collapsed: ``a   >\\nb`` == ``a > b``; ``.foo,.bar`` ==
    ``.foo, .bar``.
  - TYPE selectors ASCII-case-folded — in HTML documents type selectors match
    case-insensitively (CSS Selectors L4 / CSS2.1 §5.1, MDN basic-selectors);
    class/id/pseudo/attribute parts stay case-sensitive (CSS2.1 §5.1:
    ``.Foo`` != ``.foo``).
  - CSS Nesting resolved: nested member ``& rest`` substitutes the parent's
    resolved members (cross product); bare nested member ``b`` inside a rule
    resolves to ``<parent> b`` (implicit descendant). The parent chain is
    therefore baked INTO the key — rules under different parents cannot
    collide (stylelint's exemption falls out for free).
  - Scope path = tuple of enclosing AT-RULE preludes only
    (``@media``/``@supports``/``@layer``/``@scope``/``@container``/
    ``@document``; @keyframes/@font-face bodies are leaf, never descended).
    Same selector inside and outside an @media = S4 ADVISORY (legal cascade,
    stylelint non-problem class — census for reviewers), not an error.

Laws — errors (rc 1):
  S1 selector_list_member_repeat — same resolved member 2+ times in ONE
     selector list (``.a, .b, .a {}``; the repeat provably applies the block
     once — dead weight; stricter than stylelint's optional
     disallowInList, stated here).
  S2 duplicate_selector_in_scope — the identical resolved selector LIST
     declared again under the SAME at-rule scope in one stylesheet surface,
     any bodies. One finding per redeclaration; detail names the first line
     and whether bodies are identical (merge candidate) or split.

Advisories (never flip rc unless --strict-advisories; W262 split):
  S4 cross_scope_duplicate_selector — same resolved member in the same FILE
     under DIFFERENT at-rule scopes. Legal cascade, visibility only.

Corpus: repeatable ``--root`` (dir or single .css/.html file), ``--exclude``
substring fragments; ``*.css`` files whole; HTML contributes each <style>
block with true file line offsets. Outputs --json-out/--md-out must sit
OUTSIDE scanned roots (enforced, rc 2). rc: 0 clean / 1 findings (errors, or
advisories under --strict-advisories) / 2 usage (no roots, missing root,
banned root, output inside root).

Schema: l3-portfolio/css-duplicate-selector-audit/v1
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

SCHEMA = "l3-portfolio/css-duplicate-selector-audit/v1"
CSS_SUFFIXES = {".css"}
HTML_SUFFIXES = {".html", ".htm"}
BANNED_ROOTS = ("ZWork", "Probate", "/mnt/backup")
_RECURSIVE_AT = frozenset(
    {"media", "supports", "layer", "scope", "container", "document"})
_STYLE_RE = re.compile(r"<style[^>]*>(.*?)</style>", re.IGNORECASE | re.DOTALL)
_DEFAULTS = {"root": [], "exclude": [], "max_files": 4000,
             "max_file_kib": 2048, "strict_advisories": False}


# --------------------------------------------------------------------------
# selector identity
# --------------------------------------------------------------------------

def split_selector_list(sel: str) -> list[str]:
    """Split on top-level commas; commas inside (), [] or quotes stay put."""
    parts, depth, in_str, cur = [], 0, "", []
    for ch in sel:
        if in_str:
            cur.append(ch)
            if ch == in_str:
                in_str = ""
            continue
        if ch in "\"'":
            in_str = ch
            cur.append(ch)
        elif ch in "([":
            depth += 1
            cur.append(ch)
        elif ch in ")]":
            depth -= 1
            cur.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()]


def canonical_selector(member: str) -> str:
    """Identity key: whitespace canonicalized, combinator spacing exactly one
    space, ASCII type-selector words folded (HTML case-insensitive matching);
    class/id/attribute/pseudo case and quotes preserved."""
    m = " ".join(member.split())
    m = re.sub(r"\s*([>+~])\s*", r" \1 ", m)
    out, depth, in_str, buf = [], 0, "", []

    def flush():
        seg = "".join(buf)
        seg = re.sub(r"(?<![.#:\[\w*+-])([A-Za-z][A-Za-z0-9-]*)",
                     lambda mm: mm.group(1).lower(), seg)
        out.append(seg)
        buf.clear()

    for ch in m:
        if in_str:
            buf.append(ch)
            if ch == in_str:
                in_str = ""
            continue
        if ch in "\"'":
            in_str = ch
        elif ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == " " and depth == 0:
            flush()
            out.append(" ")
        else:
            buf.append(ch)
    flush()
    return "".join(out)


def resolve_members(parent_keys: tuple[str, ...], raw_sel: str) -> list[str]:
    """CSS-Nesting resolution: with no parent, members canonicalize as-is;
    with parents, each member expands against every parent key (cross
    product). ``& rest`` spacing decides the join: ``& b`` / ``& > b`` are
    descendant/combinator joins, ``&.dark`` / ``&:hover`` concatenate into
    the parent compound; a bare nested member ``b`` gains an implicit
    descendant combinator. (``.c &:hover`` mid-& is kept literal — every
    static linter in this family documents that limit.)"""
    members = split_selector_list(raw_sel)
    if not parent_keys:
        return [canonical_selector(m) for m in members]
    out: list[str] = []
    for parent in parent_keys:
        for m in members:
            if m.startswith("&"):
                after = m[1:]
                rest = after.strip()
                if not rest:
                    out.append(parent)
                elif after[:1] == " " or rest[0] in ">+~":
                    out.append(canonical_selector(f"{parent} {rest}"))
                else:
                    out.append(canonical_selector(f"{parent}{rest}"))
            else:
                out.append(canonical_selector(f"{parent} {m}"))
    return out


# --------------------------------------------------------------------------
# CSS block scanner (scope-path aware, nesting-resolving)
# --------------------------------------------------------------------------

def strip_comments(text: str) -> str:
    """Blank /*...*/ preserving newlines and string literals (borrowed
    behaviour from check_css_dupes.py; re-implemented so this CLI stays a
    standalone stdlib tool)."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(ch if ch == "\n" else " " for ch in text[i:j]))
            i = j
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c:
                if text[j] == "\\":
                    j += 1
                j += 1
            j = min(j + 1, n)
            out.append(text[i:j])
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _norm_body(body: str) -> str:
    return ";".join(d for d in (" ".join(x.split()) for x in body.split(";"))
                    if d)


def _block_end(text: str, brace: int) -> int:
    """Index just past the matching '}' of text[brace]."""
    depth, j, n = 1, brace + 1, len(text)
    while j < n and depth:
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
        j += 1
    return j


def scan_rules(text: str, base_line: int = 0):
    """Yield (at_scope, raw_sel, keys, body_norm, line) for every style rule.
    at_scope = enclosing recursive at-rule preludes; nested rules are
    descended with their parent's resolved keys. Declaration values never
    open blocks here: strip_comments + brace walking; url(data:{...}) is a
    documented parser limit of every static CSS linter of this family."""
    yield from _scan(text, base_line, (), ())


def _scan(text: str, base_line: int, at_scope: tuple, parents: tuple):
    n, i, start = len(text), 0, 0
    while i < n:
        if text[i] != "{":
            i += 1
            continue
        sel = " ".join(text[start:i].split())
        j = _block_end(text, i)
        body = text[i + 1:j - 1]
        line = text.count("\n", 0, i) + base_line + 1
        if sel.startswith("@"):
            head = sel[1:]
            name = head.split()[0].lower() if head.split() else ""
            if name in _RECURSIVE_AT:
                prelude = "@" + " ".join(head.split())
                yield from _scan(body, base_line + text.count("\n", 0, i + 1),
                                 at_scope + (prelude,), parents)
        elif sel:
            keys = resolve_members(parents, sel)
            yield at_scope, sel, keys, _norm_body(body), line
            yield from _scan(body, base_line + text.count("\n", 0, i + 1),
                             at_scope, tuple(keys))
        start = i = j


# --------------------------------------------------------------------------
# audit
# --------------------------------------------------------------------------

def audit_stylesheet(rel_page: str, text: str,
                     base_line: int = 0) -> tuple[list[dict], dict]:
    """All laws for one stylesheet surface (a .css file body or one <style>
    block, comments already stripped)."""
    findings: list[dict] = []
    seen_lists: dict[tuple, dict] = {}   # (at_scope, frozenset(keys)) -> rec
    first_member: dict[tuple, int] = {}  # (at_scope, key) -> first line
    blocks = list(scan_rules(text, base_line))
    census = {"rules": len(blocks), "members": 0}

    for at_scope, raw_sel, keys, body, line in blocks:
        census["members"] += len(keys)

        # S1: same resolved member 2+ times inside ONE list.
        per_rule = Counter(keys)
        for key, cnt in sorted(per_rule.items()):
            if cnt > 1:
                findings.append({
                    "page": rel_page, "line": line, "law": "S1",
                    "kind": "selector_list_member_repeat",
                    "severity": "error", "selector": key,
                    "detail": (f'"{key}" listed {cnt}x in one selector list '
                               f"({raw_sel!r}) — the repeat applies the same "
                               f"block once; dead weight")})

        # S2: identical selector LIST redeclared in the SAME at-rule scope.
        # Different lists sharing one member (a {} then a, b {}) are exempt
        # (stylelint grouping convention); different parents never collide
        # because the parent chain is baked into the keys.
        list_key = frozenset(keys)
        prior = seen_lists.get((at_scope, list_key))
        if prior:
            why = ("bodies identical (merge candidate)"
                   if prior["body"] == body
                   else "bodies differ (declarations split across rules)")
            findings.append({
                "page": rel_page, "line": line, "law": "S2",
                "kind": "duplicate_selector_in_scope", "severity": "error",
                "selector": ", ".join(sorted(list_key)),
                "detail": (f"list [{', '.join(sorted(list_key))}] "
                           f"redeclared; first at line {prior['line']} in "
                           f"scope {' '.join(at_scope) or '[top]'} "
                           f"— {why}")})
        seen_lists.setdefault((at_scope, list_key),
                              {"line": line, "body": body})

        # S4: member already seen in this file under a DIFFERENT at-rule
        # scope — legal cascade, one advisory per (scope, member, line).
        for key in sorted(per_rule):
            if (at_scope, key) in first_member:
                continue
            other_scopes = sorted({s for (s, k) in first_member
                                   if k == key and s != at_scope})
            if other_scopes:
                o = other_scopes[0]
                findings.append({
                    "page": rel_page, "line": line, "law": "S4",
                    "kind": "cross_scope_duplicate_selector",
                    "severity": "advisory", "selector": key,
                    "detail": (f'"{key}" also declared under scope '
                               f"{' '.join(o) or '[top]'} (first at line "
                               f"{first_member[(o, key)]}); this scope: "
                               f"{' '.join(at_scope) or '[top]'} — legal "
                               f"cascade, census visibility only")})
            first_member[(at_scope, key)] = line

    findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["detail"]))
    return findings, census


# --------------------------------------------------------------------------
# corpus walk + payload
# --------------------------------------------------------------------------

def iter_files(roots: list[Path], excludes: list[str], max_files: int,
               max_file_kib: int):
    emitted = 0
    seen: set[Path] = set()
    for root in roots:
        files = [root] if root.is_file() else sorted(root.rglob("*"))
        for path in files:
            suffix = path.suffix.lower()
            if not path.is_file() or (suffix not in CSS_SUFFIXES
                                      and suffix not in HTML_SUFFIXES):
                continue
            try:
                if path.stat().st_size > max_file_kib * 1024:
                    continue
                rp = path.resolve()
            except OSError:
                continue
            if rp in seen:
                continue
            seen.add(rp)
            if any(f in rp.as_posix() for f in excludes):
                continue
            if emitted >= max_files:
                return
            rel = (rp.relative_to(root.parent).as_posix() if root.is_file()
                   else path.relative_to(root).as_posix())
            emitted += 1
            yield rel, path


def build_payload(roots: list[Path], excludes: list[str], strict: bool,
                  max_files: int, max_file_kib: int) -> dict:
    all_findings: list[dict] = []
    law_counts: Counter = Counter()
    files_scanned = 0
    census = {"rules": 0, "members": 0}
    for rel, path in iter_files(roots, excludes, max_files, max_file_kib):
        files_scanned += 1
        body = path.read_text(encoding="utf-8", errors="replace")
        if path.suffix.lower() in CSS_SUFFIXES:
            surfaces = [(body, 0)]
        else:
            # One HTML document is one cascade: join every <style> body into
            # a single surface with newlines preserved so reported line
            # numbers stay true; everything else (tags, HTML comments —
            # commented-out CSS must not audit) blanks to spaces.
            chunks, pos = [], 0
            for m in _STYLE_RE.finditer(body):
                gap = body[pos:m.start(1)]
                chunks.append("".join(ch if ch == "\n" else " "
                                      for ch in gap))
                chunks.append(m.group(1))
                pos = m.end(1)
            tail = body[pos:]
            chunks.append("".join(ch if ch == "\n" else " "
                                  for ch in tail))
            surfaces = [("", 0)] if not chunks else [
                ("".join(chunks), 0)]
        for css_text, line_off in surfaces:
            findings, c = audit_stylesheet(rel, strip_comments(css_text),
                                           line_off)
            all_findings.extend(findings)
            for f in findings:
                law_counts[f["law"]] += 1
            for k in census:
                census[k] += c[k]

    errors = law_counts.get("S1", 0) + law_counts.get("S2", 0)
    advisories = law_counts.get("S4", 0)
    all_findings.sort(key=lambda f: (f["page"], f["line"], f["law"],
                                     f["detail"]))
    return {
        "schema": SCHEMA,
        "config": {"roots": [str(r) for r in roots], "excludes": excludes,
                   "strict_advisories": strict, "max_files": max_files,
                   "max_file_kib": max_file_kib},
        "summary": {
            "files_scanned": files_scanned,
            "style_rules": census["rules"],
            "selector_members": census["members"],
            "errors": errors,
            "advisories": advisories,
            "clean": errors == 0 and (advisories == 0 if strict else True),
            "by_law": dict(sorted(law_counts.items())),
        },
        "findings": all_findings,
    }


def render_md(payload: dict) -> str:
    s = payload["summary"]
    out = ["# CSS duplicate-selector audit (W350)\n",
           f"- schema: `{payload['schema']}`",
           "- roots: " + ", ".join(f"`{r}`"
                                   for r in payload["config"]["roots"]),
           f"- files scanned: {s['files_scanned']}",
           f"- style rules: {s['style_rules']}; selector members: "
           f"{s['selector_members']}",
           "- laws: S1 selector_list_member_repeat (error) / S2 "
           "duplicate_selector_in_scope (error) / S4 cross_scope_"
           "duplicate_selector (advisory)",
           "- identity: top-level comma split, combinator spacing canonical, "
           "type selectors ASCII-folded (HTML), class/id case-sensitive, "
           "nesting (&) resolved against parents, at-rule scope paths",
           f"- findings: {len(payload['findings'])} "
           f"({s['errors']} error, {s['advisories']} advisory)\n"]
    if payload["findings"]:
        out.append("| page | line | law | selector | detail |")
        out.append("|---|---|---|---|---|")
        for f in payload["findings"]:
            out.append(f"| {f['page']} | {f['line']} | {f['law']} "
                       f"| `{f['selector']}` | {f['detail']} |")
    else:
        out.append("No duplicate selectors under these roots.")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="css_duplicate_selector_audit_cli.py",
        description="Offline duplicate-CSS-selector audit by resolved "
                    "selector identity (stylelint no-duplicate-selectors "
                    "semantics).")
    ap.add_argument("--root", action="append", dest="roots",
                    default=list(_DEFAULTS["root"]))
    ap.add_argument("--exclude", action="append", dest="excludes",
                    default=list(_DEFAULTS["exclude"]))
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--max-files", type=int, default=_DEFAULTS["max_files"])
    ap.add_argument("--max-file-kib", type=int,
                    default=_DEFAULTS["max_file_kib"])
    args = ap.parse_args(argv)

    roots = [Path(r) for r in args.roots]
    if not roots or any(not p.exists() for p in roots):
        print(f"{SCHEMA}: at least one existing --root is required",
              file=sys.stderr)
        return 2
    for p in roots:
        s = p.resolve().as_posix()
        if any(b in s for b in BANNED_ROOTS):
            print(f"{SCHEMA}: root {s} sits on a banned tree "
                  "(ZWork/Probate/backup)", file=sys.stderr)
            return 2
    resolved_roots = [x.resolve() for x in roots]
    for out in (args.json_out, args.md_out):
        if out:
            op = Path(out).resolve()
            if any(op == r or r in op.parents for r in resolved_roots):
                print(f"{SCHEMA}: output {op} sits inside a scanned root",
                      file=sys.stderr)
                return 2

    payload = build_payload(roots, args.excludes, args.strict_advisories,
                            args.max_files, args.max_file_kib)
    s = payload["summary"]
    rc = 1 if (s["errors"] or (args.strict_advisories and s["advisories"])) \
        else 0

    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")

    print(f"{SCHEMA}: files {s['files_scanned']}, rules "
          f"{s['style_rules']}, members {s['selector_members']}, errors "
          f"{s['errors']}, advisories {s['advisories']} -> rc {rc}")
    for f in payload["findings"]:
        if f["severity"] == "error" or args.strict_advisories:
            print(f"  {f['law']} {f['kind']} ({f['severity']}): "
                  f"{f['page']}:{f['line']} — {f['detail']}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
