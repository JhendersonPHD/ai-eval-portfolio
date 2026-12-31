#!/usr/bin/env python3
r"""css_theme_fallback_parity_cli.py — mm2 W340: when a var() fallback FIRES,
which theme does it pin? The color-value half of the fallback axis.

Schema: l3-portfolio/css-theme-fallback-parity/v1

THE GAP (collision map read 2026-12-28 before writing a line)
-------------------------------------------------------------
Every incumbent fallback tool asks only *does a fallback exist*:
  scripts/css_dark_mode_token_parity_cli.py (W322) — T1 override-PRESENCE
      parity; T2 undefined-without-fallback; T3 theme-only token consumed in
      base scope WITHOUT a fallback. Never parses a fallback VALUE.
  scripts/css_unused_custom_prop_cli.py (W269) — A2 convicts a fallback that
      EQUALS a declared value (redundancy). The CONTRADICTS direction invisible.
  scripts/port_css_dead_token_cli.py (W458) — U1/U2/F1 walk chains for
      resolvability; terminal bytes never compared to declarations.
  scripts/css_var_typo_pair_cli.py (W328) — header discloses "NOT AUDITED:
      var() fallback semantics (W458 F1)".
  scripts/check_css_var_usage.py — reference-site counting only.
Shipped here: a theme-driven color token whose consumers carry a hard color
literal fallback that contradicts the theme system. Per MDN var() (retrieved
2026-12-28), the fallback is the guaranteed-invalid escape hatch: when it
fires on `--surface-bg` pinned to `#ffffff` inside a dark theme, the page
renders inverted contrast EVEN THOUGH W322's parity census is green — presence
of a fallback was treated as safety; its VALUE is the defect.

LAWS
----
  TF1 error   theme_fallback_unmatched — token is theme-driven (base decl +
              directional override) and a consumer's TERMINAL color fallback
              normalizes to a value equal to NONE of the token's declared
              values. light-dark() bases normalize to nothing, so a literal
              fallback can only ever pin one theme of the pair.
  TF2 error   theme_fallback_scope_contradiction — the sharper TF1 shape:
              terminal fallback normalizes EQUAL to a value from a scope
              that contradicts the consumer's own scope: a base-scope rule
              falling back to a dark/light literal, a dark rule falling back
              to the base or light literal, a light rule falling back to the
              base or dark literal. The fix is re-theme or delete, not tweak.
              TF1 never re-fires on a TF2 site (one row per site).
  A1 advisory stale_fallback_literal — NON-theme-driven token, terminal color
              fallback differs from every declared value: latent drift that
              becomes a live inversion the moment the token gains an override
              or the declaration moves (W328's residue without the typo join).
  A2 advisory themed_only_base_consumer — token declared ONLY inside theme
              scopes (no base decl), consumed in a base-scope rule WITH a
              color fallback: in every unthemed context the render IS the
              fallback literal, not the design token. W322 T3 is the
              no-fallback sibling; the VALUE was never graded.

CENSUS (never findings): files, decl_tokens, theme_driven_tokens,
lightdark_bases, var_sites, nofallback_sites, chain_sites, keyword_fallbacks
(inherit/initial/unset/revert/revert-layer — legal per MDN), color_fallbacks,
equal_fallbacks (W269 A2's turf: counted, not convicted), noncolor_fallbacks,
baseless_refs (token undeclared anywhere — existence is W322 T2 / W458 U1).

SCOPE MODEL: a rule's scope is derived from its at-rule/selector chain —
[data-theme=dark] / .dark / .theme-dark / html.dark markers (or the light
forms) are directional; @media (prefers-color-scheme: dark|light) likewise;
both directions in one chain = "theme-any"; otherwise "base". Inline style=""
attributes are always "base" (disclosed: the element's effective theme is a
layout question). Declaration scopes merge corpus-wide across files — the
custom-property cascade is document-wide (css-variables-1), matching W322.

NORMALIZATION: #rgb/#rgba/#rrggbb/#rrggbbaa expanded, opaque alpha dropped;
rgb()/rgba() legacy-comma and modern-slash forms to #rrggbb when opaque;
common named colors; unparseable -> not a color, never guessed.

EXIT CODES: 0 clean (advisory-only passes unless --strict-advisories) |
1 any TF1/TF2 error, or any advisory under --strict-advisories | 2 input law:
no --root/--file, --root not a directory, unsupported --file extension, no
.css/.html/.htm file in scope (vacuous never green), zero custom properties
scanned, unreadable file, --max-examples < 1, --json-out/--md-out inside a
scanned root | 3 boundary: path under a protected tree (never echoed) or raw
RFC1918 literal in an argument.

Stdlib only; fully offline; read-only except --json-out/--md-out; deterministic
(sorted files, findings ordered by law, file, line).
Grounding (retrieved 2026-12-28): MDN var()
(developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/var) — guaranteed-
invalid trigger list, empty fallback `var(--x,)`, keyword fallbacks, nested
var(); MDN light-dark(); W3C css-variables-1 §Resolving Dependencies.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/css-theme-fallback-parity/v1"
TOOL = "css_theme_fallback_parity_cli.py"

PROTECTED_PREFIXES = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"),
                      Path("/mnt/backup"))
LAN_RE = re.compile(
    r"(?<![\d.])(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})(?![\d.])")

NAME = r"--[A-Za-z0-9_-]+"
BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.S | re.I)
STYLE_ATTR_RE = re.compile(r"""\bstyle\s*=\s*(["'])(.*?)\1""", re.S | re.I)
DARK_MARKER_RE = re.compile(
    r"data-theme\s*=\s*[\"']?dark|\.dark\b|\.dark-mode|\.theme-dark|"
    r"\bdark-theme\b", re.I)
LIGHT_MARKER_RE = re.compile(
    r"data-theme\s*=\s*[\"']?light|\.light\b|\.light-mode|\.theme-light|"
    r"\blight-theme\b", re.I)
PCS_DARK_RE = re.compile(r"prefers-color-scheme\s*:\s*dark", re.I)
PCS_LIGHT_RE = re.compile(r"prefers-color-scheme\s*:\s*light", re.I)
HEX_RE = re.compile(r"^#([0-9a-f]{3,8})$", re.I)
RGB_RE = re.compile(r"^rgba?\((.*)\)$", re.S)
NAMED_COLORS = {
    "white": "#ffffff", "black": "#000000", "red": "#ff0000",
    "green": "#008000", "blue": "#0000ff", "yellow": "#ffff00",
    "orange": "#ffa500", "purple": "#800080", "gray": "#808080",
    "grey": "#808080", "silver": "#c0c0c0", "maroon": "#800000",
    "navy": "#000080", "teal": "#008080", "aqua": "#00ffff",
    "lime": "#00ff00", "olive": "#808000", "fuchsia": "#ff00ff",
    "coral": "#ff7f50", "salmon": "#fa8072", "crimson": "#dc143c",
    "indigo": "#4b0082", "violet": "#ee82ee", "khaki": "#f0e68c",
    "beige": "#f5f5dc", "ivory": "#fffff0", "snow": "#fffafa",
    "dimgray": "#696969", "darkgray": "#a9a9a9", "lightgray": "#d3d3d3",
    "lightblue": "#add8e6", "lightgreen": "#90ee90", "gold": "#ffd700",
    "tan": "#d2b48c", "wheat": "#f5deb3", "azure": "#f0ffff",
    "linen": "#faf0e6", "seashell": "#fff5ee", "mintcream": "#f5fffa",
    "ghostwhite": "#f8f8ff", "whitesmoke": "#f5f5f5", "lavender": "#e6e6fa",
    "rebeccapurple": "#663399",
}
KEYWORD_FALLBACKS = {"inherit", "initial", "unset", "revert", "revert-layer"}
CSS_EXT = (".css",)
HTML_EXT = (".html", ".htm")
SUPPORTED_EXT = CSS_EXT + HTML_EXT

SEVERITY = {"TF1": "error", "TF2": "error", "A1": "advisory", "A2": "advisory"}
LAW_ORDER = ("TF1", "TF2", "A1", "A2")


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


def blank_keep_lines(text: str, pattern: re.Pattern) -> str:
    """Blank matched spans in place so line numbers stay true."""
    out: List[str] = []
    last = 0
    for m in pattern.finditer(text):
        out.append(text[last:m.start()])
        out.append("".join("\n" if ch == "\n" else " " for ch in m.group(0)))
        last = m.end()
    out.append(text[last:])
    return "".join(out)


def norm_color(raw: str) -> Optional[str]:
    """Normalize a color literal to lowercase #rrggbb (or #rrggbbaa when a
    non-opaque alpha survives), else None. Never guesses."""
    s = raw.strip().lower()
    if not s:
        return None
    m = HEX_RE.match(s)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) == 6:
            return "#" + h
        if len(h) == 8:
            return "#" + h[:6] if h[6:] == "ff" else "#" + h
        return None
    if s in NAMED_COLORS:
        return NAMED_COLORS[s]
    m = RGB_RE.match(s)
    if m:
        inner = m.group(1)
        color_part, slash, alpha_part = inner.partition("/")
        if slash:
            parts = [p.strip() for p in re.split(r"[,\s]+", color_part)
                     if p.strip()] + [alpha_part.strip()]
        else:
            parts = [p.strip() for p in re.split(r"[,\s]+", inner) if p.strip()]
        if len(parts) not in (3, 4):
            return None
        try:
            chans = []
            for p in parts[:3]:
                c = (float(p[:-1]) * 255 / 100) if p.endswith("%") else float(p)
                if not c == c:                       # NaN channel: reject
                    return None
                chans.append(c)
        except ValueError:
            return None
        chans_f = [float(c) for c in chans]
        if any(c < 0 or c > 255 for c in chans_f):
            return None
        alpha = 1.0
        if len(parts) == 4:
            a = parts[3]
            try:
                alpha = float(a[:-1]) / 100 if a.endswith("%") else float(a)
            except ValueError:
                return None
            if not 0.0 <= alpha <= 1.0:
                return None
        hx = "#%02x%02x%02x" % tuple(round(c) for c in chans_f)
        return hx if alpha >= 1.0 else hx + "%02x" % round(alpha * 255)
    return None


def declared_values_normalized(token_values: Sequence[Tuple[str, str, int]]) -> List[str]:
    """Normalized color members of a token's declared values; unparseable
    values (light-dark(), gradients, keyword chains) contribute nothing —
    which is exactly why a literal fallback against light-dark() can't match."""
    out: List[str] = []
    for _f, value, _l in token_values:
        if re.search(r"light-dark\(|gradient\(", value, re.I):
            continue
        for word in re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)|\b[a-z]{3,20}\b",
                               value):
            nc = norm_color(word)
            if nc and nc not in out:
                out.append(nc)
    return out


# ---------------------------------------------------------------- var() scan


def split_top_commas(args: str) -> List[str]:
    out: List[str] = []
    depth = 0
    buf: List[str] = []
    for ch in args:
        if ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            out.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    out.append("".join(buf))
    return out


def match_paren(text: str, open_idx: int) -> Optional[int]:
    depth = 0
    for i in range(open_idx, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return i
    return None


def peel_var(expr: str) -> Tuple[List[str], Optional[str]]:
    """Fallback expression -> (chain token names past the first, terminal
    literal or None). A keyword terminal ends the chain and returns None
    terminal (counted as keyword by the caller, which sees raw text).
    Malformed/unterminated degrades to terminal=raw expr, never raises."""
    names: List[str] = []
    cur = expr.strip()
    while cur.lower().startswith("var("):
        open_idx = cur.lower().index("var(") + 3
        close = match_paren(cur, open_idx)
        if close is None:
            return names, cur
        parts = split_top_commas(cur[open_idx + 1:close])
        head = parts[0].strip() if parts else ""
        if not re.fullmatch(NAME, head):
            return names, cur
        names.append(head)
        rest = ",".join(parts[1:]).strip() if len(parts) > 1 else ""
        if not rest:
            return names, None
        if rest.lower() in KEYWORD_FALLBACKS:
            return names, None
        cur = rest
    return names, (cur if cur else None)


# ------------------------------------------------------------- rule walking

Decl = Tuple[str, str, int, str]     # name, value, line, scope
Site = Tuple[str, str, int, str]     # referenced token, fallback raw, line, scope


def classify_scope(chain: Sequence[Tuple[str, bool]]) -> str:
    dark = light = False
    for sel, is_at in chain:
        if is_at:
            if PCS_DARK_RE.search(sel):
                dark = True
            if PCS_LIGHT_RE.search(sel):
                light = True
        else:
            if DARK_MARKER_RE.search(sel):
                dark = True
            if LIGHT_MARKER_RE.search(sel):
                light = True
    if dark and light:
        return "theme-any"
    if dark:
        return "dark"
    if light:
        return "light"
    return "base"


def _consume(stmt_start: int, stmt: str, body: str, line_base: int,
             stack: Sequence[Tuple[str, bool]],
             decls: List[Decl], sites: List[Site]) -> None:
    if not stmt or not stack:
        return
    head, sep, rest_raw = stmt.partition(":")
    if not sep:
        return
    name = head.strip()
    value = rest_raw.strip()
    scope = classify_scope(stack)
    if re.fullmatch(NAME, name):
        decls.append((name, value,
                      line_base + body.count("\n", 0, stmt_start), scope))
    value_off = stmt_start + len(stmt) - len(rest_raw.lstrip())
    for m in re.finditer(r"var\(", value, re.I):
        open_idx = value.index("(", m.start())
        close = match_paren(value, open_idx)
        if close is None:
            continue
        parts = split_top_commas(value[open_idx + 1:close])
        if not parts:
            continue
        tok = parts[0].strip()
        if not re.fullmatch(NAME, tok):
            continue
        fb = ",".join(parts[1:]).strip() if len(parts) > 1 else ""
        abs_pos = value_off + m.start()
        sites.append((tok, fb, line_base + body.count("\n", 0, abs_pos), scope))


def walk_body(body: str, line_base: int, decls: List[Decl],
              sites: List[Site]) -> None:
    """Flat brace walk keeping the at-rule/selector chain; line_base is the
    absolute line of body[0] (1-based). Comments must already be blanked."""
    stack: List[Tuple[str, bool]] = []
    buf: List[Tuple[str, int]] = []
    i = 0
    n = len(body)
    while i < n:
        ch = body[i]
        if ch == "{":
            sel = "".join(c for c, _ in buf).strip()
            buf.clear()
            stack.append((sel, sel.startswith("@")))
            i += 1
            continue
        if ch in "};":
            start = next((idx for c, idx in buf if not c.isspace()), i)
            stmt = "".join(c for c, _ in buf).strip()
            buf.clear()
            _consume(start, stmt, body, line_base, stack, decls, sites)
            if ch == "}" and stack:
                stack.pop()
            i += 1
            continue
        buf.append((ch, i))
        i += 1


def scan_text(text: str, line_base: int) -> Tuple[List[Decl], List[Site]]:
    decls: List[Decl] = []
    sites: List[Site] = []
    css = blank_keep_lines(text, BLOCK_COMMENT_RE)
    walk_body(css, line_base, decls, sites)
    return decls, sites


def scan_file(path: Path) -> Tuple[List[Decl], List[Site]]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() in CSS_EXT:
        return scan_text(raw, 1)
    decls: List[Decl] = []
    sites: List[Site] = []
    body = blank_keep_lines(raw, HTML_COMMENT_RE)
    for m in STYLE_BLOCK_RE.finditer(body):
        d, s = scan_text(m.group(1), body.count("\n", 0, m.start(1)) + 1)
        decls.extend(d)
        sites.extend(s)
    for m in STYLE_ATTR_RE.finditer(body):
        d, s = _scan_inline(m.group(2),
                           body.count("\n", 0, m.start(2)) + 1)
        decls.extend(d)
        sites.extend(s)
    return decls, sites


def _scan_inline(value: str, line: int) -> Tuple[List[Decl], List[Site]]:
    """Declarations in a style="" attribute are base-scope; its var() consumers
    too (the element's effective theme is a layout question — disclosed)."""
    decls: List[Decl] = []
    sites: List[Site] = []
    for part in value.split(";"):
        head, sep, rest_raw = part.partition(":")
        if not sep:
            continue
        v = rest_raw.strip()
        if re.fullmatch(NAME, head.strip()):
            decls.append((head.strip(), v, line, "base"))
        for m in re.finditer(r"var\(", v, re.I):
            open_idx = v.index("(", m.start())
            close = match_paren(v, open_idx)
            if close is None:
                continue
            parts = split_top_commas(v[open_idx + 1:close])
            tok = parts[0].strip() if parts else ""
            if not re.fullmatch(NAME, tok):
                continue
            fb = ",".join(parts[1:]).strip() if len(parts) > 1 else ""
            sites.append((tok, fb, line, "base"))
    return decls, sites


# ----------------------------------------------------------------- analysis


def build_report(roots: List[Path], explicit: List[Path],
                 max_examples: int, strict: bool) -> Dict[str, Any]:
    collected: List[Path] = list(explicit)
    for root in roots:
        for f in root.rglob("*"):
            if (f.is_file() and f.suffix.lower() in SUPPORTED_EXT
                    and "__pycache__" not in f.parts and ".git" not in f.parts
                    and "node_modules" not in f.parts):
                collected.append(f)
    files: List[Path] = []
    seen = set()
    for f in collected:
        key = str(f)
        if key in seen:
            continue
        seen.add(key)
        for pre in PROTECTED_PREFIXES:
            if key.startswith(str(pre)):
                raise BoundaryLaw("protected tree refused")
        files.append(f)
    files.sort(key=str)
    if not files:
        raise InputLaw("no .css/.html/.htm files in scope")

    # token -> scope -> [(file, value, line)]
    token_decls: Dict[str, Dict[str, List[Tuple[str, str, int]]]] = {}
    per_file_sites: List[Tuple[str, List[Site]]] = []
    for f in files:
        try:
            decls, sites = scan_file(f)
        except OSError as exc:
            raise InputLaw(f"unreadable file: {exc.__class__.__name__}") from exc
        per_file_sites.append(
            (str(f), sorted(sites, key=lambda x: (x[2], x[0], x[1]))))
        for name, value, line, scope in decls:
            token_decls.setdefault(
                name, {"base": [], "dark": [], "light": [], "theme-any": []})
            token_decls[name][scope].append((str(f), value, line))
        for tok, fb, line, scope in sites:
            token_decls.setdefault(
                tok, {"base": [], "dark": [], "light": [], "theme-any": []})

    if not token_decls:
        raise InputLaw("zero custom properties scanned (vacuous run)")

    census = {
        "files": len(files), "decl_tokens": 0, "theme_driven_tokens": 0,
        "lightdark_bases": 0, "var_sites": 0, "nofallback_sites": 0,
        "chain_sites": 0, "keyword_fallbacks": 0, "color_fallbacks": 0,
        "equal_fallbacks": 0, "noncolor_fallbacks": 0, "baseless_refs": 0,
    }
    findings: List[Dict[str, Any]] = []

    for name, scopes in sorted(token_decls.items()):
        values_all: List[Tuple[str, str, int]] = (
            scopes["base"] + scopes["dark"] + scopes["light"]
            + scopes["theme-any"])
        if values_all:
            census["decl_tokens"] += 1
        base_vals = declared_values_normalized(scopes["base"])
        dark_vals = declared_values_normalized(
            scopes["dark"] + scopes["theme-any"])
        light_vals = declared_values_normalized(
            scopes["light"] + scopes["theme-any"])
        lightdark = any("light-dark(" in v.lower()
                        for _f, v, _l in values_all)
        theme_driven = bool(scopes["base"]) and bool(
            scopes["dark"] or scopes["light"] or scopes["theme-any"]
            or lightdark)
        themed_only = (not scopes["base"]) and bool(
            scopes["dark"] or scopes["light"] or scopes["theme-any"]
            or lightdark)
        if lightdark:
            census["lightdark_bases"] += 1
        if theme_driven:
            census["theme_driven_tokens"] += 1
        all_vals = sorted(set(base_vals) | set(dark_vals) | set(light_vals))
        base_set, dark_set, light_set = set(base_vals), set(dark_vals), set(light_vals)

        for fname, slist in per_file_sites:
            for tok, fb, line, scope in slist:
                if tok != name:
                    continue
                census["var_sites"] += 1
                if not fb:
                    census["nofallback_sites"] += 1
                    continue
                if fb.lower() in KEYWORD_FALLBACKS:
                    census["keyword_fallbacks"] += 1
                    continue
                chain, terminal = peel_var(fb)
                if chain:
                    census["chain_sites"] += 1
                if terminal is None:
                    census["nofallback_sites"] += 1
                    continue
                if terminal.lower() in KEYWORD_FALLBACKS:
                    census["keyword_fallbacks"] += 1
                    continue
                nt = norm_color(terminal)
                if not values_all:
                    census["baseless_refs"] += 1
                    continue
                if nt is None:
                    census["noncolor_fallbacks"] += 1
                    continue
                census["color_fallbacks"] += 1
                row = {"file": fname, "line": line, "token": name,
                       "fallback": terminal.strip(), "normalized": nt,
                       "consumer_scope": scope}
                contrad = ((scope == "base"
                            and nt in (dark_set | light_set))
                           or (scope == "dark"
                               and nt in base_set | light_set)
                           or (scope == "light"
                               and nt in base_set | dark_set))
                if theme_driven and contrad:
                    row["law"] = "TF2"
                    row["declared_values"] = all_vals
                    findings.append(row)
                elif nt in all_vals:
                    census["equal_fallbacks"] += 1
                elif theme_driven:
                    row["law"] = "TF1"
                    row["declared_values"] = all_vals
                    findings.append(row)
                elif themed_only and scope == "base":
                    row["law"] = "A2"
                    row["declared_values"] = all_vals
                    findings.append(row)
                else:
                    row["law"] = "A1"
                    row["declared_values"] = all_vals
                    findings.append(row)

    findings.sort(key=lambda r: (LAW_ORDER.index(r["law"]), r["file"],
                                 r["line"], r["token"]))
    by_law = {law: 0 for law in LAW_ORDER}
    for r in findings:
        by_law[r["law"]] += 1
    errors = by_law["TF1"] + by_law["TF2"]
    advisories = by_law["A1"] + by_law["A2"]
    rc = 1 if (errors or (strict and advisories)) else 0
    return {
        "schema": SCHEMA, "tool": TOOL, "version": VERSION,
        "rc": rc, "strict_advisories": strict,
        "counts": {"findings": len(findings), "errors": errors,
                   "advisories": advisories, "by_law": by_law},
        "census": census,
        "findings": findings[:max_examples] if max_examples else findings,
        "findings_truncated": (len(findings) > max_examples) if max_examples
        else False,
    }


def to_markdown(report: Dict[str, Any]) -> str:
    lines = [
        f"# {TOOL} — theme fallback parity report",
        "",
        f"schema `{report['schema']}` · rc **{report['rc']}** · "
        f"{report['counts']['errors']} error(s), "
        f"{report['counts']['advisories']} advisory(es)",
        "",
        "| law | severity | count |",
        "|---|---|---|",
    ]
    for law in LAW_ORDER:
        lines.append(f"| {law} | {SEVERITY[law]} | "
                     f"{report['counts']['by_law'][law]} |")
    lines += ["", "## Census", ""]
    for k, v in report["census"].items():
        lines.append(f"- `{k}`: {v}")
    lines += ["", "## Findings", ""]
    if not report["findings"]:
        lines.append("None.")
    for r in report["findings"]:
        lines.append(
            f"- **{r['law']}** `{r['token']}` at `{r['file']}:{r['line']}` — "
            f"consumer scope `{r['consumer_scope']}`, fallback "
            f"`{r['fallback']}` → `{r['normalized']}`; declared: "
            f"{', '.join('`'+v+'`' for v in r['declared_values']) or 'none'}")
    if report.get("findings_truncated"):
        lines.append("_(truncated by --max-examples)_")
    lines.append("")
    return "\n".join(lines)


def atomic_write(path: Path, payload: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(payload, encoding="utf-8")
    tmp.replace(path)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL,
        description="Grade WHICH theme a var() color fallback pins "
                    "(schema " + SCHEMA + "). Stdlib-only, offline.")
    ap.add_argument("--root", action="append", default=[],
                    help="directory to scan (*.css/*.html/*.htm)")
    ap.add_argument("--file", action="append", default=[],
                    help="explicit file to scan")
    ap.add_argument("--max-examples", type=int, default=40,
                    help="cap findings in the report (>=1)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="promote A1/A2 to rc 1")
    ap.add_argument("--json-out", help="write the JSON report here")
    ap.add_argument("--md-out", help="write the Markdown report here")
    ap.add_argument("-q", "--quiet", action="store_true")
    args = ap.parse_args(list(argv) if argv is not None else sys.argv[1:])

    try:
        if args.max_examples < 1:
            raise InputLaw("--max-examples must be >= 1")
        for raw in args.root + args.file + [args.json_out or "",
                                            args.md_out or ""]:
            if raw:
                check_boundary(raw)
        roots: List[Path] = []
        for r in args.root:
            p = Path(r)
            if not p.is_dir():
                raise InputLaw("--root is not a directory")
            roots.append(p)
        explicit: List[Path] = []
        for f in args.file:
            p = Path(f)
            if p.suffix.lower() not in SUPPORTED_EXT:
                raise InputLaw("unsupported --file extension")
            if not p.is_file():
                raise InputLaw("--file does not exist")
            explicit.append(p)
        if not roots and not explicit:
            raise InputLaw("no --root/--file given")
        out_dirs = [p.resolve() for p in roots]
        for name in (args.json_out, args.md_out):
            if name:
                np = Path(name).resolve()
                for d in out_dirs:
                    try:
                        np.relative_to(d)
                        raise InputLaw("output path inside a scanned root")
                    except ValueError:
                        pass
        report = build_report(roots, explicit, args.max_examples,
                              args.strict_advisories)
        if args.json_out:
            atomic_write(Path(args.json_out),
                         json.dumps(report, indent=2, sort_keys=True) + "\n")
        if args.md_out:
            atomic_write(Path(args.md_out), to_markdown(report))
        if not args.quiet:
            c = report["counts"]
            print(f"{TOOL}: {c['errors']} error(s), {c['advisories']} "
                  f"advisories, {report['census']['files']} files, "
                  f"{report['census']['decl_tokens']} tokens declared")
            for r in report["findings"]:
                print(f"  {r['law']} {r['token']} {r['file']}:{r['line']} "
                      f"scope={r['consumer_scope']} fallback={r['fallback']}")
        return int(report["rc"])
    except BoundaryLaw as exc:
        print(f"boundary: {exc}", file=sys.stderr)
        return 3
    except InputLaw as exc:
        print(f"input: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
