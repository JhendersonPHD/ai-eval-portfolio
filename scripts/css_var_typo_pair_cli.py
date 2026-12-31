#!/usr/bin/env python3
r"""css_var_typo_pair_cli.py — mm2 W328: join a dead custom property to the
misspelled var() reference that killed it.

Pure stdlib, offline, read-only except --json-out/--md-out. Walks --root for
`.css`, `.html`/`.htm` (<style> blocks + style="" attributes) and `.js`
(template-literal var() + setProperty), builds the exact-name declare/reference
sets, then classifies the residue that set arithmetic alone cannot explain.
No network, no clock, no third-party imports.

COLLISION MAP (incumbents read 2026-12-28 before writing a line)
---------------------------------------------------------------
  scripts/check_css_custom_props.py        (W176) naive name-level set diff.
  scripts/css_unused_custom_prop_cli.py    (W269) liveness fixed point, dangling
      sets, A2 redundant fallback, **L4 case_mismatch_reference**.
  scripts/css_unused_var_audit_cli.py      (W306) dead-cluster pruning.
  scripts/port_css_dead_token_cli.py       (W458) PER-FILE D1/U1/U2/S1/F1.
  tools/check_css_custom_properties.py          D1/D2/A1 over *.css only.
  scripts/port_css_var_cli.py / port_css_reach_cli.py (lane tree) dependency
      graph + per-document stylesheet reachability.
Unowned, shipped here: the JOIN and the SUGGESTION. Set arithmetic reports a
declaration with zero references and an undefined reference with zero
declarations as two unrelated findings, pages apart in different sections —
when they are ONE defect: the reference is misspelled, and the fix a set-diff
advises (delete the dead declaration) is the opposite of the correct fix
(rename the references onto it). No incumbent scores similarity between the
two residue sets, none separates a misspelling whose target is dead from one
whose target is still alive, and none records WHY an undefined name stays
unresolved: a tie between equally-near candidates (the corpus `--jcc-line`
family) is reported as "nothing near it" or not at all.

NON-OVERLAP RULES (rows never double-convict an incumbent finding)
------------------------------------------------------------------
  * Case is deferred, never judged. Custom-property names are case-sensitive
    (css-variables-1, w3.org/TR/css-variables-1), and W269 L4 owns
    case-variant mismatch. An undefined name whose lowercase form matches some
    declaration byte-differently goes to census `case_variant_deferred` and is
    excluded from N1/N3/A1 — and the mirror case too: a declaration with no
    exact reference whose only near-names are its own case-twins goes to
    census `case_variant_dead_declarations`, never N2. All comparison here is
    byte-exact first.
  * Per-file verdicts stay W458's. This CLI is corpus-scoped: one exact
    reference anywhere in scope keeps a declaration alive.
  * Dynamic surfaces count. A token declared via JS setProperty is a real
    declaration (W269 A5 owns the dynamic-only census, not the pairing).

LAWS (one row per root cause; errors move rc; --strict-advisories gates A1)
---------------------------------------------------------------------------
  N1 dead_declaration_paired_typo ERROR declared T, ZERO exact references, and
        an undefined referenced U exists with dl(T,U) <= --max-distance, T the
        unique nearest (ties never convict). The rename is U -> T. T is NOT
        dead weight: deleting it, as a set-diff tool advises, breaks the
        render the author was aiming at.
  N2 declaration_unused           ERROR declared, zero exact references, no
        near-miss undefined partner: genuinely dead (corpus-scoped sibling of
        W458 D1 minus its per-file false positives).
  N3 undefined_near_live_token    ERROR undefined U whose nearest within-cap
        candidate T is EXACTLY referenced elsewhere (T alive): a second
        spelling of the same token living next to the right one.
  A1 undefined_unresolved       ADVISORY undefined, nothing within distance OR
        several candidates TIE at the best distance (never a guessed rename):
        runtime-injected, cross-page, sibling-family ambiguity, or missing.

DISTANCE: restricted Damerau-Levenshtein, a.k.a. optimal string alignment —
the simple DP recurrence computes OSA, not the unrestricted distance, and an
adjacent transposition costs 1 (en.wikipedia.org/wiki/Damerau%E2%80%93
Levenshtein_distance, retrieved 2026-12-28). Compared on the name minus its
leading `--`. A single swap scores 1; the corpus `--ccj-line`/`--jcc-line`
shape is a rotation scoring 2, where it usually TIES against sibling-family
names (`--cck-line` etc.) — and a tie never convicts: those rows stay A1
census, never a guessed rename. `kind` reports `transposition` when one
adjacent swap closes the gap, else `edit`.

NOT AUDITED (disclosed): selector scope, cascade order, stylesheet-to-document
linking (W451), var() fallback semantics (W458 F1), case-variant equality
(W269 L4), per-file verdicts (W458), @property registration.

EXIT CODES: 0 no error rows (advisory-only exits clean) | 1 any N-law error, or
A1 under --strict-advisories | 2 input law: no --root/--file, both given,
--root not a directory, unsupported --file extension, no scannable file in
scope (vacuous run never exits green), unreadable file, --max-distance outside
1..4 | 3 boundary law: path inside a protected tree (path NEVER echoed), raw
RFC1918 literal in an argument.

SCHEMA: l3-portfolio/css-var-typo-pair/v1
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/css-var-typo-pair/v1"
TOOL = "css_var_typo_pair_cli.py"

PROTECTED_PREFIXES = (Path("/home/jonathon/ZWork"),
                      Path("/home/jonathon/Probate"),
                      Path("/mnt/backup"))
LAN_RE = re.compile(
    r"(?<![\d.])(?:"
    r"10(?:\.\d{1,3}){3}"
    r"|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}"
    r")(?![\d.])")

NAME = r"--[A-Za-z0-9_-]+"
DECL_RE = re.compile(NAME + r"\s*:")
VAR_RE = re.compile(r"var\(\s*(" + NAME + r")")
PROP_CALL_RE = re.compile(r"(setProperty|getPropertyValue|removeProperty)"
                          r"\s*\(\s*['\"`](" + NAME + r")['\"`]")
BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
LINE_COMMENT_RE = re.compile(r"//[^\n]*")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.S | re.I)
STYLE_ATTR_RE = re.compile(r"""\bstyle\s*=\s*(["'])(.*?)\1""", re.S | re.I)
SUPPORTED_EXT = (".css", ".html", ".htm", ".js")


class InputLaw(Exception):
    """rc 2 — invocation or input problem."""


class BoundaryLaw(Exception):
    """rc 3 — protected tree or LAN literal."""


def check_boundary(raw: str) -> None:
    for pre in PROTECTED_PREFIXES:
        if str(raw).startswith(str(pre)):
            raise BoundaryLaw("protected tree refused")
    if LAN_RE.search(raw):
        raise BoundaryLaw("raw LAN address in argument")


def atomic_write(path: Path, payload: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(payload, encoding="utf-8")
    tmp.replace(path)


def blank_keep_lines(text: str, pattern: re.Pattern) -> str:
    """Blank matched spans in place so line numbers stay true (W269 lesson:
    deleting comment bytes invents documents that never existed)."""
    out: List[str] = []
    last = 0
    for m in pattern.finditer(text):
        out.append(text[last:m.start()])
        out.append("".join("\n" if ch == "\n" else " " for ch in m.group(0)))
        last = m.end()
    out.append(text[last:])
    return "".join(out)


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def osa(a: str, b: str, cap: int) -> int:
    """Restricted Damerau-Levenshtein (optimal string alignment) via the full
    matrix — names are short; the bail check is the row minimum. Returns
    cap+1 when the cap is unreachable."""
    if a == b:
        return 0
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    n, m = len(a), len(b)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        d[i][0] = i
    for j in range(m + 1):
        d[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            val = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                val = min(val, d[i - 2][j - 2] + cost)
            d[i][j] = val
        if min(d[i][1:]) > cap:
            return cap + 1
    return d[n][m]


def is_transposition(a: str, b: str) -> bool:
    """A single adjacent swap turns a into b."""
    if len(a) != len(b):
        return False
    diff = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
    return (len(diff) == 2 and diff[1] - diff[0] == 1
            and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])


def bare(name: str) -> str:
    return name[2:] if name.startswith("--") else name


def scan_file(path: Path) -> Tuple[Dict[str, List[Tuple[str, int]]],
                                   Dict[str, List[Tuple[str, int]]]]:
    """Return (declarations, references) as name -> [(kind, line), ...]."""
    decls: Dict[str, List[Tuple[str, int]]] = {}
    refs: Dict[str, List[Tuple[str, int]]] = {}
    try:
        raw = path.read_text(encoding="utf-8", errors="ignore")
    except OSError as exc:
        raise InputLaw(f"unreadable file: {path.name} ({exc.strerror or exc})")
    suf = path.suffix.lower()

    if suf == ".js":
        text = blank_keep_lines(raw, LINE_COMMENT_RE)
        for m in VAR_RE.finditer(text):
            refs.setdefault(m.group(1), []).append(
                ("js", line_of(text, m.start())))
        for m in PROP_CALL_RE.finditer(text):
            if m.group(1).lower() == "setproperty":
                decls.setdefault(m.group(2), []).append(
                    ("js", line_of(text, m.start())))
        return decls, refs

    css = blank_keep_lines(raw, BLOCK_COMMENT_RE)
    if suf in (".html", ".htm"):
        css = blank_keep_lines(css, HTML_COMMENT_RE)
        for m in STYLE_BLOCK_RE.finditer(css):
            inner = m.start(1)
            body = blank_keep_lines(m.group(1), BLOCK_COMMENT_RE)
            for d in DECL_RE.finditer(body):
                decls.setdefault(d.group(0)[:-1].strip(), []).append(
                    ("style_block", line_of(css, inner + d.start())))
            for r in VAR_RE.finditer(body):
                refs.setdefault(r.group(1), []).append(
                    ("style_block", line_of(css, inner + r.start())))
        for m in STYLE_ATTR_RE.finditer(css):
            body, off = m.group(2), m.start(2)
            for d in DECL_RE.finditer(body):
                decls.setdefault(d.group(0)[:-1].strip(), []).append(
                    ("style_attr", line_of(css, off + d.start())))
            for r in VAR_RE.finditer(body):
                refs.setdefault(r.group(1), []).append(
                    ("style_attr", line_of(css, off + r.start())))
        return decls, refs

    for m in DECL_RE.finditer(css):
        decls.setdefault(m.group(0)[:-1].strip(), []).append(
            ("css", line_of(css, m.start())))
    for m in VAR_RE.finditer(css):
        refs.setdefault(m.group(1), []).append(
            ("css", line_of(css, m.start())))
    return decls, refs


def collect_files(root: Optional[Path], explicit: Sequence[Path]) -> List[Path]:
    files: List[Path] = []
    if explicit:
        for p in explicit:
            if not p.is_file():
                raise InputLaw(f"not a file: {p.name}")
            if p.suffix.lower() not in SUPPORTED_EXT:
                raise InputLaw(f"unsupported extension: {p.name}")
            files.append(p)
        return sorted(set(files))
    assert root is not None
    for pat in ("**/*.css", "**/*.html", "**/*.htm", "**/*.js"):
        files.extend(p for p in root.glob(pat) if p.is_file())
    return sorted(set(files))


def _sites(sites: Sequence[Tuple[str, int, str]], cap: int = 4) -> List[str]:
    return [f"{rel}:{line}"
            for rel, line, _k in sorted(set(sites))][:cap]


def _row(law: str, code: str, sev: str, subject: str, msg: str,
         details: Dict[str, object]) -> Dict[str, object]:
    return {"law": law, "code": code, "severity": sev, "subject": subject,
            "message": msg, "details": details}


LAW_TABLE = {"N1": "dead_declaration_paired_typo",
             "N2": "declaration_unused",
             "N3": "undefined_near_live_token",
             "A1": "undefined_unresolved"}


def build_report(root: Optional[Path], files: List[Path], max_distance: int,
                 include_js: bool) -> Dict[str, Any]:
    decl_sites: Dict[str, List[Tuple[str, int, str]]] = {}
    ref_sites: Dict[str, List[Tuple[str, int, str]]] = {}
    per_kind = {"css": 0, "style_block": 0, "style_attr": 0, "js": 0}
    for path in files:
        rel = path.relative_to(root).as_posix() if root else path.name
        decls, refs = scan_file(path)
        for name, sites in decls.items():
            for k, line in sites:
                decl_sites.setdefault(name, []).append((rel, line, k))
                per_kind[k] += 1
        for name, sites in refs.items():
            for k, line in sites:
                ref_sites.setdefault(name, []).append((rel, line, k))
                per_kind[k] += 1
    if not include_js:
        for table in (decl_sites, ref_sites):
            for name in list(table):
                kept = [s for s in table[name] if s[2] != "js"]
                if kept:
                    table[name] = kept
                else:
                    del table[name]

    declared, referenced = set(decl_sites), set(ref_sites)
    exact_live = declared & referenced
    dead_declared = declared - referenced
    undefined = referenced - declared

    lower_map: Dict[str, List[str]] = {}
    for d in declared:
        lower_map.setdefault(d.lower(), []).append(d)

    deferred, candidates = [], []
    for u in sorted(undefined):
        variants = [x for x in lower_map.get(u.lower(), []) if x != u]
        (deferred if variants else candidates).append(u)
    case_paired_dead: set = set()
    for u in deferred:
        case_paired_dead.update(x for x in lower_map.get(u.lower(), [])
                                if x != u and x in dead_declared)

    def nearest(name: str, pool: Iterable[str]) -> List[Tuple[int, str]]:
        scored = [(osa(bare(c), bare(name), max_distance), c)
                  for c in pool if c != name]
        return sorted(s for s in scored if s[0] <= max_distance)

    findings: List[Dict[str, object]] = []
    paired_dead: set = set()
    ties: Dict[str, List[Tuple[int, str]]] = {}
    resolved: set = set()

    for u in candidates:
        near_dead = nearest(u, dead_declared - paired_dead)
        if near_dead:
            dist, t = near_dead[0]
            if len([c for dd, c in near_dead if dd == dist]) > 1:
                ties[u] = [(dd, c) for dd, c in near_dead if dd == dist]
                continue      # ambiguous rename target: never convict
            paired_dead.add(t)
            resolved.add(u)
            findings.append(_row(
                "N1", "dead_declaration_paired_typo", "error", t,
                f"{t} is declared but only ever spelled {u} "
                f"(dead declaration paired with misspelled reference)",
                {"declared": t, "referenced_as": u, "distance": dist,
                 "kind": "transposition"
                 if is_transposition(bare(t), bare(u)) else "edit",
                 "declared_at": _sites(decl_sites[t]),
                 "reference_sites": _sites(ref_sites[u], 6),
                 "reference_count": len(ref_sites[u]),
                 "fix": f"rename {u} -> {t} (do not delete {t})"}))
            continue
        near_live = nearest(u, exact_live)
        if near_live:
            dist, t = near_live[0]
            if len([c for dd, c in near_live if dd == dist]) > 1:
                ties[u] = [(dd, c) for dd, c in near_live if dd == dist]
                continue
            resolved.add(u)
            findings.append(_row(
                "N3", "undefined_near_live_token", "error", u,
                f"{u} is a misspelling of the live token {t}",
                {"undefined": u, "nearest_declared": t, "distance": dist,
                 "kind": "transposition"
                 if is_transposition(bare(t), bare(u)) else "edit",
                 "correct_sites": _sites(ref_sites[t], 3),
                 "typo_sites": _sites(ref_sites[u], 6),
                 "typo_count": len(ref_sites[u]),
                 "fix": f"rename {u} -> {t} (correct spelling also used)"}))

    for d in sorted(dead_declared - paired_dead - case_paired_dead):
        findings.append(_row(
            "N2", "declaration_unused", "error", d,
            f"{d} is declared and never referenced",
            {"declared": d, "declared_at": _sites(decl_sites[d]),
             "declared_kinds": sorted({k for _, _, k in decl_sites[d]})}))

    for u in candidates:
        if u in resolved:
            continue
        d = ties.get(u)
        findings.append(_row(
            "A1", "undefined_unresolved", "advisory", u,
            (f"undefined and {len(d)} candidates tie at distance "
             f"{d[0][0]}: {'/'.join(c for _, c in d[:4])} — never a guessed "
             "rename" if d else
             "referenced but never declared and nothing is near it"),
            {"undefined": u, "reference_count": len(ref_sites[u]),
             "reference_sites": _sites(ref_sites[u], 6),
             **({"nearest_ties": [f"{c}@{dd}" for dd, c in d[:6]]} if d else {})})
        )

    findings.sort(key=lambda r: (r["law"], r["subject"], r["message"]))
    census = {
        "files_scanned": len(files),
        "files_by_ext": {e: sum(1 for f in files if f.suffix.lower() == e)
                         for e in SUPPORTED_EXT},
        "declaration_sites": sum(len(v) for v in decl_sites.values()),
        "reference_sites": sum(len(v) for v in ref_sites.values()),
        "distinct_declared": len(declared),
        "distinct_referenced": len(referenced),
        "exact_live": len(exact_live),
        "dead_declared": len(dead_declared),
        "undefined": len(undefined),
        "case_variant_deferred": len(deferred),
        "case_variant_deferred_names": sorted(deferred)[:20],
        "case_variant_dead_declarations": len(case_paired_dead - paired_dead),
        "case_variant_dead_names": sorted(case_paired_dead - paired_dead)[:20],
        "sites_by_kind": per_kind,
        "max_distance": max_distance,
        "include_js": include_js,
    }
    return {"schema": SCHEMA, "tool": TOOL, "version": VERSION,
            "root": (str(root) if root else None), "laws": LAW_TABLE,
            "census": census, "findings": findings}


def render_md(report: Dict[str, object]) -> str:
    c = report["census"]
    findings = report["findings"]
    ext = c["files_by_ext"]
    L = ["# CSS custom-property typo pairing (W328)", "",
         f"Root: `{report['root']}` — schema `{SCHEMA}` v{VERSION}", "",
         f"- files: **{c['files_scanned']}** (css {ext['.css']}, "
         f"html {ext['.html']}, htm {ext['.htm']}, js {ext['.js']})",
         f"- declaration sites: **{c['declaration_sites']}** | reference sites: "
         f"**{c['reference_sites']}**",
         f"- distinct declared **{c['distinct_declared']}**, referenced "
         f"**{c['distinct_referenced']}**, exact-live **{c['exact_live']}**",
         f"- dead declarations **{c['dead_declared']}**, undefined references "
         f"**{c['undefined']}**, case-variant deferred "
         f"**{c['case_variant_deferred']}** (W269 L4 owns those)", ""]
    for law in ("N1", "N3", "N2", "A1"):
        rows = [f for f in findings if f["law"] == law]
        if not rows:
            continue
        L += [f"## {law} — {LAW_TABLE[law]} ({len(rows)})", ""]
        for f in rows:
            d = f["details"]
            L.append(f"- **`{f['subject']}`** — {f['message']}")
            if law == "N1":
                L += [f"  - `{d['declared']}` declared at "
                      f"{', '.join(d['declared_at'])}",
                      f"  - referenced as `{d['referenced_as']}` "
                      f"{d['reference_count']}x ({d['kind']}, distance "
                      f"{d['distance']}): {', '.join(d['reference_sites'])}",
                      "  - fix: rename the references, do NOT delete the "
                      "declaration"]
            elif law == "N3":
                L += [f"  - correct spelling used at "
                      f"{', '.join(d['correct_sites'])}; typo used "
                      f"{d['typo_count']}x at {', '.join(d['typo_sites'])}"]
            elif law == "N2":
                L.append(f"  - declared at {', '.join(d['declared_at'])} "
                         f"({'/'.join(d['declared_kinds'])})")
            else:
                L.append(f"  - {d['reference_count']} reference site(s): "
                         f"{', '.join(d['reference_sites'])}")
        L.append("")
    counts = {law: sum(1 for f in findings if f["law"] == law)
              for law in ("N1", "N2", "N3", "A1")}
    L += ["## Summary", "",
          f"- N1 paired (rename the reference): **{counts['N1']}**",
          f"- N3 second-spelling bugs: **{counts['N3']}**",
          f"- N2 truly dead: **{counts['N2']}**",
          f"- A1 undefined, no candidate: **{counts['A1']}**", ""]
    return "\n".join(L)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL, description="Pair dead CSS custom properties with the "
        "misspelled var() references that orphaned them.")
    ap.add_argument("--root", help="directory to scan for *.css/*.html/*.js")
    ap.add_argument("--file", action="append", default=[],
                    help="explicit file (repeatable); exclusive with --root")
    ap.add_argument("--max-distance", type=int, default=2,
                    help="name-distance cutoff on the bare token (default 2)")
    ap.add_argument("--no-js", action="store_true",
                    help="ignore .js declaration/reference sites")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="A1 findings also move rc")
    ap.add_argument("--json-out", help="write the JSON report here")
    ap.add_argument("--md-out", help="write the Markdown report here")
    ap.add_argument("-q", "--quiet", action="store_true")
    args = ap.parse_args(argv)

    fnd: List[Dict[str, object]] = []
    try:
        if args.root and args.file:
            raise InputLaw("--root and --file are mutually exclusive")
        if not args.root and not args.file:
            raise InputLaw("one of --root or --file is required")
        if not 1 <= args.max_distance <= 4:
            raise InputLaw("--max-distance must be 1..4")
        for raw in ([args.root] if args.root else []) + list(args.file):
            check_boundary(raw)
        root: Optional[Path] = None
        if args.root:
            root = Path(args.root).expanduser()
            if not root.is_dir():
                raise InputLaw(f"--root is not a directory: {args.root}")
        files = collect_files(root, [Path(p).expanduser() for p in args.file])
        if not files:
            raise InputLaw("no CSS/HTML/JS files in scope (vacuous run)")
        report = build_report(root, files, args.max_distance, not args.no_js)
        fnd = report["findings"]
    except BoundaryLaw as exc:
        print(f"BOUNDARY: {exc}", file=sys.stderr)
        return 3
    except InputLaw as exc:
        print(f"INPUT: {exc}", file=sys.stderr)
        return 2

    payload = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        atomic_write(Path(args.json_out), payload)
    if args.md_out:
        atomic_write(Path(args.md_out), render_md(report))
    if not args.quiet:
        c = report["census"]
        n = {law: sum(1 for f in fnd if f["law"] == law)
             for law in ("N1", "N2", "N3", "A1")}
        print(f"{TOOL}: {c['files_scanned']} files, "
              f"declared={c['distinct_declared']} "
              f"referenced={c['distinct_referenced']} | "
              f"N1={n['N1']} N2={n['N2']} N3={n['N3']} A1={n['A1']} "
              f"case_deferred={c['case_variant_deferred']}")
        for f in fnd:
            if f["severity"] == "error" or args.strict_advisories:
                print(f"  {f['law']} {f['subject']}: {f['message']}")
    errors = [f for f in fnd if f["severity"] == "error"]
    gated = errors + ([f for f in fnd if f["severity"] == "advisory"]
                      if args.strict_advisories else [])
    return 1 if gated else 0


if __name__ == "__main__":
    sys.exit(main())
