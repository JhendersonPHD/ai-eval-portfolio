#!/usr/bin/env python3
"""css_dark_mode_token_parity_cli.py — W322: static CSS custom-property
theme-parity auditor for the portfolio.

Schema: l3-portfolio/css-dark-mode-token-parity/v1

When a page ships a dark (or forced-light) theme scope, every COLOR token
defined in a base scope that the theme scope forgets keeps its opposite-theme
literal — the classic inverted-contrast bug (dark text on dark background).
This CLI walks local CSS files (and <style> blocks in HTML), classifies each
rule's theme scope, and audits parity:

  T1  error     a color-ish token defined at root in a base scope
                (:root / html / body / :host) has NO root-level override in
                an explicit theme scope of that direction that the file
                actually maintains — via selector markers
                ([data-theme="dark"], .dark, ...) or
                @media (prefers-color-scheme: dark|light). Tokens whose base
                value uses light-dark() are natively paired (MDN light-dark)
                and exempt; non-color tokens (spacing, durations) are
                intentionally shared, counted in census only.
  T2  error     var(--token) consumed with NO fallback while --token is
                defined nowhere in the file and nowhere in the scanned
                corpus — resolves to the guaranteed-invalid value.
  T3  advisory  a token defined ONLY inside theme scopes is consumed in a
                base/local rule with no fallback — invisible outside the
                theme.
  A1  advisory  a theme override whose value equals the base literal
                verbatim — dead weight or an unfinished pass.

Census (never findings): lightdark_tokens, theme_driven_value_exempt (base
values containing var() — they follow their source tokens' overrides),
noncolor_missing, fallback_ok, cross_file_defined, theme_local_defs
(component-scoped theme rules), local_defs, consumers, files_with_dark_scope,
files_with_light_scope, files_with_media_pcs.

Exit codes: 0 clean · 1 findings (T1/T2, or +advisories under
--strict-advisories) · 2 bad knobs / non-dir root / vacuous run (zero custom
properties scanned) · 3 protected tree (ZWork/Probate) or banned token
(RFC1918 literal) in a scanned path or content.

Stdlib only; fully offline; deterministic (sorted files, stable finding
order). Grounding: MDN prefers-color-scheme, MDN light-dark(), web.dev
"prefers-color-scheme: Hello darkness, my old friend" — a dark scheme must
override every color token the light scheme sets.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

SCHEMA = "l3-portfolio/css-dark-mode-token-parity/v1"
TOOL = "css_dark_mode_token_parity_cli"
VERSION = "1.0.0"

PROTECTED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
# RFC1918 literals must never enter the audit surface (fleet air-gap rule).
_BANNED = re.compile(
    r"(?<![\d.])(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}|"
    r"172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})(?![\d.])")

_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_VAR_REF = re.compile(r"var\(\s*(--[\w-]+)\s*(,)?", re.I)
_LIGHTDARK = re.compile(r"\blight-dark\s*\(", re.I)
_PCS_DARK = re.compile(r"prefers-color-scheme\s*:\s*dark", re.I)
_PCS_LIGHT = re.compile(r"prefers-color-scheme\s*:\s*light", re.I)
_NOT_PAREN = re.compile(r":not\s*\([^)]*\)", re.I)
_COMBINATOR = re.compile(r"[\s>+~]")
_CONTAINERS = ("@media", "@supports", "@container", "@layer", "@scope")

# theme markers on selectors (checked after stripping :not(...) guards —
# :not(.dark) restyles the LIGHT side, it does not select the dark theme)
_SEL_DARK = re.compile(
    r"\[\s*data-(?:theme|scheme|mode|color-scheme)\s*=\s*[\"']?dark"
    r"(?![\w-])"
    r"|\.(?:dark|theme-dark|dark-mode|is-dark)(?![\w-])", re.I)
_SEL_LIGHT = re.compile(
    r"\[\s*data-(?:theme|scheme|mode|color-scheme)\s*=\s*[\"']?light"
    r"(?![\w-])"
    r"|\.(?:light|theme-light|light-mode|is-light)(?![\w-])", re.I)
_BASE_ANCHOR = re.compile(r"(^|[\s,>+~])(?::root|:host|html|body)(?![\w-])",
                          re.I)

# color-valued heuristics (CSS Color 4 function forms + full named list)
_COLOR_FN = re.compile(
    r"(?<![\w-])(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color|color-mix"
    r"|image-set|linear-gradient|radial-gradient|conic-gradient)\s*\(", re.I)
_HEX = re.compile(r"#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})(?![\w-])", re.I)

_NAMED_COLORS = frozenset("""
aliceantique antiquewhite aqua aquamarine azure beige bisque black blanchedalmond
blue blueviolet brown burlywood cadetblue chartreuse chocolate coral cornflowerblue
cornsilk crimson cyan darkblue darkcyan darkgoldenrod darkgray darkgreen darkgrey
darkkhaki darkmagenta darkolivegreen darkorange darkorchid darkred darksalmon
darkseagreen darkslateblue darkslategray darkslategrey darkturquoise darkviolet
deeppink deepskyblue dimgray dimgrey dodgerblue firebrick floralwhite forestgreen
fuchsia gainsboro ghostwhite gold goldenrod gray green greenyellow grey honeydew
hotpink indianred indigo ivory khaki lavender lavenderblush lawngreen lemonchiffon
lightblue lightcoral lightcyan lightgoldenrodyellow lightgray lightgreen lightgrey
lightpink lightsalmon lightseagreen lightskyblue lightslategray lightslategrey
lightsteelblue lightyellow lime limegreen linen magenta maroon mediumaquamarine
mediumblue mediumorchid mediumpurple mediumseagreen mediumslateblue
mediumspringgreen mediumturquoise mediumvioletred midnightblue mintcream mistyrose
moccasin navajowhite navy oldlace olive olivedrab orange orangered orchid
palegoldenrod palegreen paleturquoise palevioletred papayawhip peachpuff peru pink
plum powderblue purple rebeccapurple red rosybrown royalblue saddlebrown salmon
sandybrown seagreen seashell sienna silver skyblue slateblue slategray slategrey
snow springgreen steelblue tan teal thistle tomato turquoise violet wheat white
whitesmoke yellow yellowgreen transparent currentcolor
""".split())


def is_color_literal(value: str) -> bool:
    if _LIGHTDARK.search(value) or _COLOR_FN.search(value) or _HEX.search(value):
        return True
    words = re.split(r"[\s,()/]+", value.strip().lower())
    return any(w in _NAMED_COLORS for w in words)


def norm_value(value: str) -> str:
    v = re.sub(r"\s+", " ", value).strip().lower()
    return re.sub(r"\s*,\s*", ",", v).rstrip(";").strip()


# ---------------------------------------------------------------- parsing

def strip_comments(css: str) -> str:
    """Blank out /* */ but keep every newline so line numbers survive."""
    return _COMMENT.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), css)


def walk_rules(css: str, base_line: int,
               ctx: Tuple[str, ...] = ()) -> List[Tuple[str, str, int,
                                                         Tuple[str, ...]]]:
    """[(selector, body, ABSOLUTE line, at-rule-stack)]. Recurses through
    @media/@supports/@container/@layer/@scope; other at-blocks emit as
    leaves. Comments must already be stripped."""
    out: List[Tuple[str, str, int, Tuple[str, ...]]] = []
    i, n = 0, len(css)
    buf: List[str] = []
    while i < n:
        ch = css[i]
        if ch == "{":
            prelude = "".join(buf).strip()
            buf = []
            depth = 1
            j = i + 1
            while j < n and depth:
                if css[j] == "{":
                    depth += 1
                elif css[j] == "}":
                    depth -= 1
                j += 1
            body = css[i + 1:j - 1]
            line = base_line + css.count("\n", 0, i)
            if prelude.lower().startswith(_CONTAINERS):
                out.extend(walk_rules(body, base_line + css.count("\n", 0, i),
                                      ctx + (prelude,)))
            else:
                out.append((prelude, body, line, ctx))
            i = j
            continue
        if ch == "}":  # stray closer while buffering
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    return out


def parse_decls(body: str) -> List[Tuple[str, str]]:
    """Top-level (prop, value) pairs split on ';' outside parens/quotes."""
    decls: List[Tuple[str, str]] = []
    depth = 0
    chunk: List[str] = []
    quote = ""
    for ch in body:
        if quote:
            chunk.append(ch)
            if ch == quote:
                quote = ""
            continue
        if ch in "\"'":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == ";" and depth <= 0:
            pair = _one_decl("".join(chunk))
            if pair:
                decls.append(pair)
            chunk = []
        else:
            chunk.append(ch)
    pair = _one_decl("".join(chunk))
    if pair:
        decls.append(pair)
    return decls


def _one_decl(chunk: str) -> Optional[Tuple[str, str]]:
    chunk = chunk.strip()
    if ":" not in chunk or chunk.startswith("@"):
        return None
    prop, _, val = chunk.partition(":")
    prop = prop.strip().lower()
    if not prop:
        return None
    return prop, val.strip()


# ------------------------------------------------------- scope classify

def classify_scope(sel: str, media: Tuple[str, ...]) -> str:
    """'base' | 'dark' | 'light' | 'dark-local' | 'light-local' | 'local'.
    dark/light = ROOT-LEVEL theme scope (defines theme tokens). A marker on a
    descendant compound (.dark .btn) or inside @media-pcs with a component
    selector is *-local: a restyle, not a token source of truth."""
    bare = _NOT_PAREN.sub("", sel).strip()
    if not bare:
        return "local"
    dark = bool(_SEL_DARK.search(bare))
    light = bool(_SEL_LIGHT.search(bare))
    if dark and light:
        return "local"  # ambiguous — one rule restyles both sides
    theme: Optional[str] = "dark" if dark else ("light" if light else None)
    media_theme: Optional[str] = None
    if any(_PCS_DARK.search(m) for m in media):
        media_theme = "dark"
    elif any(_PCS_LIGHT.search(m) for m in media):
        media_theme = "light"
    anchor = bool(_BASE_ANCHOR.search(bare))
    compound_alone = bool(theme) and not _COMBINATOR.search(bare)
    if theme:
        if anchor or compound_alone:
            return theme
        return theme + "-local"
    if media_theme and anchor:
        return media_theme   # @media pcs { :root/html/body { --tok } }
    if anchor:
        return "base"
    return "local"


# ---------------------------------------------------------------- audit

class FileAudit:
    def __init__(self, rel: str):
        self.rel = rel
        self.base: Dict[str, Tuple[str, int]] = {}
        self.dark: Dict[str, Tuple[str, int]] = {}
        self.light: Dict[str, Tuple[str, int]] = {}
        self.local: Dict[str, int] = {}
        self.every: Dict[str, str] = {}   # name -> first-seen value
        self.theme_local = 0
        self.shared: Set[str] = set()   # base+theme in ONE rule (not dead)
        self.has_pcs = False
        self.consumers: List[Tuple[str, bool, bool, int, str]] = []
        #            name   fallback in_theme_ctx line selector


def audit_css(css: str, fa: FileAudit, base_line: int = 1) -> None:
    for sel, body, line, media in walk_rules(strip_comments(css), base_line):
        parts = [p.strip() for p in sel.split(",") if p.strip()]
        scopes = {classify_scope(p, media) for p in parts}
        in_theme = bool({"dark", "light", "dark-local", "light-local"}
                        & scopes) or any(_PCS_DARK.search(m) or
                                         _PCS_LIGHT.search(m) for m in media)
        if any(_PCS_DARK.search(m) or _PCS_LIGHT.search(m) for m in media):
            fa.has_pcs = True
        decls = parse_decls(body)
        for prop, val in decls:
            if not prop.startswith("--"):
                # an ordinary property can itself consume theme tokens, so
                # box-shadow: var(--glow) inside a base rule is a T3 site.
                for m in _VAR_REF.finditer(val):
                    fa.consumers.append((m.group(1), bool(m.group(2)),
                                         in_theme, line, sel.strip()))
                continue
            if scopes >= {"base", "dark"} or scopes >= {"base", "light"}:
                fa.shared.add(prop)
            if "base" in scopes:
                fa.base.setdefault(prop, (val, line))
            if "dark" in scopes:
                fa.dark.setdefault(prop, (val, line))
            if "light" in scopes:
                fa.light.setdefault(prop, (val, line))
            if not ({"base", "dark", "light"} & scopes):
                if any(s.endswith("-local") for s in scopes):
                    fa.theme_local += 1
                else:
                    fa.local.setdefault(prop, line)
            fa.every.setdefault(prop, val)
            for m in _VAR_REF.finditer(val):
                fa.consumers.append((m.group(1), bool(m.group(2)), in_theme,
                                     line, sel.strip()))


# ---------------------------------------------------------------- main

def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog=TOOL, description=SCHEMA)
    ap.add_argument("--root", action="append", default=[],
                    help="directory to scan (repeatable)")
    ap.add_argument("--file", action="append", default=[],
                    help="single CSS/HTML file (repeatable)")
    ap.add_argument("--no-html", action="store_true",
                    help="skip <style> blocks inside .html files")
    ap.add_argument("--json", action="store_true", help="JSON to stdout")
    ap.add_argument("--json-out", help="write JSON payload to this path")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories make rc 1 too")
    ap.add_argument("--max-examples", type=int, default=12)
    args = ap.parse_args(argv)

    def die(msg: str, code: int) -> int:
        print("%s: %s" % (TOOL, msg), file=sys.stderr)
        return code

    if args.max_examples < 0:
        return die("invalid --max-examples", 2)

    files: List[Path] = []
    for r in args.root:
        for pref in PROTECTED_PREFIXES:
            if r == pref or r.startswith(pref + "/"):
                return die("refused: protected tree %s" % pref, 3)
        if _BANNED.search(r):
            return die("refused: banned token in path", 3)
        p = Path(r)
        if not p.is_dir():
            return die("not a directory: %s" % r, 2)
        files.extend(f for f in sorted(p.rglob("*"))
                     if f.is_file() and f.suffix.lower()
                     in (".css", ".html", ".htm"))
    for r in args.file:
        for pref in PROTECTED_PREFIXES:
            if r == pref or r.startswith(pref + "/"):
                return die("refused: protected tree %s" % pref, 3)
        if _BANNED.search(r):
            return die("refused: banned token in path", 3)
        p = Path(r)
        if not p.is_file():
            return die("not a file: %s" % r, 2)
        files.append(p)
    if not files:
        return die("nothing to scan", 2)

    for f in files:                      # guards run BEFORE any reading
        s = str(f)
        for pref in PROTECTED_PREFIXES:
            if s == pref or s.startswith(pref + "/"):
                return die("refused: protected tree %s" % pref, 3)
        if _BANNED.search(s):
            return die("refused: banned token in path", 3)

    texts: List[Tuple[str, str]] = []    # (rel, text)
    for f in files:
        try:
            texts.append((str(f), f.read_text(encoding="utf-8",
                                              errors="replace")))
        except OSError as e:
            return die("read failed: %s" % e, 2)
    for rel, text in texts:
        if _BANNED.search(text):
            return die("refused: banned token in content of %s" % rel, 3)

    audits: List[FileAudit] = []
    for rel, text in texts:
        fa = FileAudit(rel)
        if rel.lower().endswith(".css"):
            audit_css(text, fa)
        elif not args.no_html:
            for m in re.finditer(r"<style[^>]*>(.*?)</style>", text,
                                 re.S | re.I):
                audit_css(m.group(1), fa,
                          text.count("\n", 0, m.start(1)) + 1)
        audits.append(fa)

    token_names: Set[str] = set()
    base_defined: Set[str] = set()
    for fa in audits:
        token_names |= set(fa.every) | set(fa.base) | set(fa.dark) | \
            set(fa.light) | set(fa.local)
        base_defined |= set(fa.base) | set(fa.local)
    if not token_names:
        return die("vacuous run: no custom properties found", 2)
    global_defs = token_names          # defined anywhere in the corpus
    never_at_base = token_names - base_defined   # theme-scope-only tokens

    findings: List[dict] = []
    census: Dict[str, int] = {
        "files": len(files), "token_names": len(token_names),
        "base_tokens": 0, "dark_tokens": 0, "light_tokens": 0,
        "files_with_dark_scope": 0, "files_with_light_scope": 0,
        "files_with_media_pcs": 0,
        "lightdark_tokens": 0, "noncolor_missing": 0,
        "theme_local_defs": 0, "local_defs": 0, "consumers": 0,
        "fallback_ok": 0, "cross_file_defined": 0,
        "html_skipped": 1 if args.no_html else 0,
        "theme_driven_value_exempt": 0,
    }

    def emit(target: FileAudit, line: int, sel: str, code: str, sev: str,
             token: str, msg: str) -> None:
        findings.append({"file": target.rel, "line": line, "selector": sel,
                         "code": code, "severity": sev, "token": token,
                         "message": msg})

    for fa in audits:
        census["base_tokens"] += len(fa.base)
        census["dark_tokens"] += len(fa.dark)
        census["light_tokens"] += len(fa.light)
        census["theme_local_defs"] += fa.theme_local
        census["local_defs"] += len(fa.local)
        census["consumers"] += len(fa.consumers)
        if fa.dark:
            census["files_with_dark_scope"] += 1
        if fa.light:
            census["files_with_light_scope"] += 1
        if fa.has_pcs:
            census["files_with_media_pcs"] += 1

        for theme, tdefs in (("dark", fa.dark), ("light", fa.light)):
            if not tdefs:
                continue    # file maintains no such theme: parity n/a
            for name, (bval, bline) in sorted(fa.base.items()):
                if name in tdefs:
                    # one rule declaring ':root, [data-theme=dark]' shares the
                    # value on purpose — only a SEPARATE theme rule that
                    # repeats the base literal verbatim is dead weight (A1).
                    if name not in fa.shared and \
                            norm_value(tdefs[name][0]) == norm_value(bval):
                        emit(fa, tdefs[name][1], "theme scope " + theme,
                             "A1", "advisory", name,
                             "override repeats the base literal verbatim")
                    continue
                if _LIGHTDARK.search(bval):
                    census["lightdark_tokens"] += 1
                    continue
                # any value referencing other tokens (pure alias, gradient
                # or shadow built on var()) automatically follows THEIR
                # theme overrides; the referenced literal gets its own T1.
                if "var(" in bval.lower():
                    census["theme_driven_value_exempt"] += 1
                    continue
                if not is_color_literal(bval):
                    census["noncolor_missing"] += 1
                    continue
                emit(fa, bline, "base token", "T1", "error", name,
                     "color token defined at root has no %s-theme root "
                     "override in this file" % theme)

        # T3: the token exists ONLY inside theme scopes anywhere in the
        # corpus (never at base/local in any file), yet this base/local rule
        # consumes it with no fallback — it resolves to nothing unthemed.
        for name, has_fallback, in_theme, line, sel in fa.consumers:
            if name in never_at_base:
                if not in_theme and not has_fallback:
                    emit(fa, line, sel, "T3", "advisory", name,
                         "token exists only inside theme scopes but is "
                         "consumed in a base/local rule")
                continue
            if name not in fa.every:
                if has_fallback:
                    census["fallback_ok"] += 1
                elif name in global_defs:
                    census["cross_file_defined"] += 1
                else:
                    emit(fa, line, sel, "T2", "error", name,
                         "var() consumed with no fallback and no definition "
                         "in file or scanned corpus")

    errors = [f for f in findings if f["severity"] == "error"]
    advisories = [f for f in findings if f["severity"] == "advisory"]
    by_code: Dict[str, int] = {}
    for f in findings:
        by_code[f["code"]] = by_code.get(f["code"], 0) + 1

    payload = {
        "schema": SCHEMA, "tool": TOOL, "version": VERSION,
        "summary": {"files": census["files"],
                    "token_names": census["token_names"],
                    "errors": len(errors), "advisories": len(advisories),
                    "by_code": dict(sorted(by_code.items()))},
        "census": dict(sorted(census.items())),
        "findings": sorted(findings,
                           key=lambda f: (f["code"], f["file"], f["line"],
                                          f["token"])),
    }
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(payload, indent=1) + "\n",
                                       encoding="utf-8")

    if args.json:
        print(json.dumps(payload, indent=1))
    else:
        print("files=%d token_names=%d errors=%d advisories=%d"
              % (census["files"], census["token_names"], len(errors),
                 len(advisories)))
        for f in payload["findings"][:max(0, args.max_examples)]:
            print("  %s %s:%d %s '%s' — %s" % (
                f["code"], Path(f["file"]).name, f["line"], f["token"],
                f["selector"][:40], f["message"]))

    return 1 if (errors or (args.strict_advisories and advisories)) else 0


if __name__ == "__main__":
    sys.exit(main())
