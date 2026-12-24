#!/usr/bin/env python3
r"""css_unused_custom_prop_cli.py — unused / dangling CSS custom-property audit.

Wave 269 (mm4_ci_portfolio). Read-only stdlib CLI over ``--root``: walks
``**/*.css``, ``**/*.html``, ``**/*.js``, builds the declare/reference graph of
every ``--custom-property``, computes liveness as a fixed point, and emits
Markdown + deterministic JSON. No network, no clock, no third-party imports; the
only writes are the explicit ``--md-out`` / ``--json-out`` paths.
rc: 0 clean / 1 findings / 2 usage error.

WHY THIS IS NOT A SECOND COPY OF THE STANDING LAW
-------------------------------------------------
``scripts/check_css_custom_props.py`` (W176, schema
``l3-portfolio/css-custom-props/v1``) owns the naive name-level set difference
(``U1 custom_prop_unused``, rc 2 on findings; live over this repo:
``css=24 html=89 declared=163 refs=5294 unused=7``). Six of its premises are
false on this corpus, and each one produces a wrong answer today:

1. It never opens ``site/*.js``. Forty JS files *reference* tokens inside
   template literals (``style="color:var(--accent)"``) and *declare* them at
   runtime (``style.setProperty('--gx', v)``). W176 has no concept of a dynamic
   declaration, so a JS-only token is a false ``unused`` and a JS-referenced
   token is credited nowhere.
2. Its ref regex runs over raw bytes: ``var(--x)`` inside a comment, inside a
   quoted string (``content: "var(--x)"`` — a string is never substituted),
   inside an HTML ``<!-- -->`` block, and inside the VALUE of another custom
   property all count as usage. Liveness here is a fixed point over consumer
   references only: a var() inside a dead token's value makes nothing live.
3. ``COMMENT_RE.sub("")`` deletes newlines, so every declaration/reference after
   a multi-line comment reports a line number from a document that does not
   exist. This CLI blanks comment bytes in place, so lines are real.
4. It has no dangling law — the dangerous half. A live reference to a token no
   surface declares, with no fallback, is *invalid at computed-value time*: for
   inherited properties the element silently inherits its ancestor instead of
   using the value the author wrote.
5. Inline ``style="…"`` declarations are not counted, so element-scoped tokens
   (``--rspan``, ``--span``, ``--w`` at 32 sites) look undeclared.
6. Single file per run, no advisory/gate split.

W176's own law (cross-file duplicate declarations) is reported here as census
context only, never re-judged. The rc conventions differ on purpose
(W176 2=findings, 1=bad root; this CLI 1=findings, 2=usage) — stated so nobody
diffs the two exit codes.

GUIDANCE (cited)
----------------
* Custom property names are case-sensitive idents, CSS Variables L1
  ``https://www.w3.org/TR/css-variables-1/``: ``var(--Foo)`` does not resolve to
  ``--foo`` — a case near-miss is a broken reference, not a style preference.
* Substitution order (CSS Variables L1 + MDN
  ``https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/var``,
  ``https://www.w3.org/TR/css-values-5/``): declared value wins, else the
  fallback, else the declaration is invalid at computed-value time.
* ``@property`` with ``initial-value`` resolves with no ``--x:`` declaration
  anywhere (``https://www.w3.org/TR/css-properties-values-api/``) — a
  declaration site of kind ``registered`` here.
* ``style.setProperty`` declares for that element subtree only, so stylesheet
  references that run before it or outside it fall back or go ICVT (MDN
  ``CSSStyleDeclaration.setProperty``) — kind ``dynamic``.
* Substitution happens on the token stream, never inside quoted strings;
  comments and ``url()`` interiors are not declarations or references (CSS
  Variables L1, Resolving Dependencies).

LAWS
----
GATE (rc 1)
  L1 unused_declared        declared, zero live references. Deletion candidate.
                            Row flag ``referenced_only_in_dead_values`` marks a
                            token whose only var() mentions sit inside other
                            dead tokens' values (the chain case, L3), and
                            ``unlinked_only`` marks one whose every static
                            declaration lives in a stylesheet no page links.
  L2 dangling_no_fallback   a LIVE consumer reference to a token with no
                            declaration of any kind and no fallback -> ICVT.
  L3 dead_reference_chain   declared AND referenced, but only from the values of
                            dead tokens: looks used, is not.
  L4 case_mismatch_reference live reference whose exact name is undeclared while
                            a case-variant IS declared.

ADVISORY (rc-neutral; ``--strict-advisories`` makes them gate)
  A1 dangling_with_fallback  undeclared live target surviving on its fallback —
                             the render is the fallback, not the design token.
  A2 redundant_fallback      fallback text equals one of the target's own
                             declared values: dead weight to strip.
  A4 inline_only_declared    declared only from HTML style attributes
                             (element-scoped; never :root).
  A5 declared_only_dynamically declared only from JS setProperty.
  A6 html_only_declared      declared only inside ``<style>`` blocks, never in a
                             shared stylesheet — invisible to the CSS corpus.

(there is deliberately no A3; ids stay stable across waves)

CENSUS: files by kind, declaration/reference sites by kind, distinct tokens, live
vs value-only references, fallback sites, blanked comment/string spans, linked vs
unlinked stylesheets, duplicate-declaration context.

NAME MATCHING: ``--`` then ``[-\w\u0080-\U0010ffff]+``. CSS escape sequences
inside a name (``--a\,b``) are NOT decoded; no file here uses one.

Determinism: lists sorted by (source, line, rule, name); root-relative POSIX
sources; byte-identical reruns.
Schema: ``l3-portfolio/css-unused-custom-prop/v1``
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

SCHEMA = "l3-portfolio/css-unused-custom-prop/v1"

NAME = r"--[-\w\u0080-\U0010ffff]+"
DECL_START_RE = re.compile(r"(?<![-\w])(" + NAME + r")\s*:")
VAR_HEAD_RE = re.compile(r"(?<![-\w])var\(\s*(" + NAME + r")\s*", re.I)
PROP_NORMAL_HEAD_RE = re.compile(r"(?<![-\w])([-]?[a-z][-\w]*)\s*:", re.I)
BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
LINE_COMMENT_RE = re.compile(r"//[^\n]*")
STRING_RE = re.compile(r"\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'")
URL_RE = re.compile(r"url\(\s*(?:\"[^\"]*\"|'[^']*'|[^)]*)\)", re.I)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
STYLE_BLOCK_RE = re.compile(r"<style[^>]*>(.*?)</style>", re.S | re.I)
SCRIPT_BLOCK_RE = re.compile(r"<script[^>]*>(.*?)</script>", re.S | re.I)
STYLE_ATTR_RE = re.compile(r"\bstyle\s*=\s*\"([^\"]*)\"", re.I)
LINK_TAG_RE = re.compile(r"<link\b[^>]*>", re.I)
HREF_RE = re.compile(r"href\s*=\s*\"([^\"]+)\"", re.I)
IMPORT_RE = re.compile(r"@import\s+(?:url\(\s*)?[\"']?([^\"');\s]+)", re.I)
PROPERTY_RE = re.compile(r"@property\s+(" + NAME + r")\s*\{(.*?)\}", re.S | re.I)
INITIAL_VALUE_RE = re.compile(r"initial-value\s*:\s*([^;}]+)", re.I)
SET_PROP_RE = re.compile(r"setProperty\(\s*[\"'](" + NAME + r")[\"']", re.I)
GET_PROP_RE = re.compile(r"getPropertyValue\(\s*[\"'](" + NAME + r")[\"']", re.I)

GATE_RULES = (
    "L1 unused_declared",
    "L2 dangling_no_fallback",
    "L3 dead_reference_chain",
    "L4 case_mismatch_reference",
)
ADVISORY_RULES = (
    "A1 dangling_with_fallback",
    "A2 redundant_fallback",
    "A4 inline_only_declared",
    "A5 declared_only_dynamically",
    "A6 html_only_declared",
)
RULES: Tuple[str, ...] = GATE_RULES + ADVISORY_RULES
RULE_NOTES = {
    "L1 unused_declared": "declared, zero live references; deletion candidate",
    "L2 dangling_no_fallback": "live var() with no declaration anywhere and no "
    "fallback; invalid at computed-value time",
    "L3 dead_reference_chain": "referenced only from the value of a dead token",
    "L4 case_mismatch_reference": "case-variant IS declared; custom idents are "
    "case-sensitive, so this reference resolves to nothing",
    "A1 dangling_with_fallback": "undeclared live target surviving on its fallback",
    "A2 redundant_fallback": "fallback equals one of the token's own declared "
    "values (dead weight)",
    "A4 inline_only_declared": "declared only from HTML style attributes "
    "(element-scoped, never :root)",
    "A5 declared_only_dynamically": "declared only from JS setProperty",
    "A6 html_only_declared": "declared only inside <style> blocks",
}


def blank(text: str, pattern: re.Pattern) -> Tuple[str, int, int]:
    """Blank every match of ``pattern``, keeping newlines and total length.

    Offsets and line numbers survive masking, which ``sub("")`` destroys — that is
    also why a fallback can be re-read from a DIFFERENT mask of the same body at the
    same offsets (see ``var_fallback``).
    Returns (masked_text, matches, multi_line_matches).
    """
    out = list(text)
    hits = 0
    multi = 0
    for m in pattern.finditer(text):
        span = m.group(0)
        hits += 1
        if "\n" in span:
            multi += 1
        for i, ch in enumerate(span):
            if ch != "\n":
                out[m.start() + i] = " "
    return "".join(out), hits, multi


def var_fallback(call_text: str) -> Optional[str]:
    """The fallback bytes of a whole ``var(--x, fb)`` call, or ``None``.

    ``call_text`` starts at ``var(`` and ends one past the matching close paren, so
    the split point is the first comma at paren-depth 1, outside quotes and comments.
    Read this from a COMMENT-ONLY mask, never the full mask: a comment can never
    become a substituted value, while a string (``var(--x, "Times, serif")``) or a
    ``url()`` (``var(--x, url(a.png))``) can, so masking them before the split turns
    a real rescue into a false ``L2`` gate finding — the exact trap the W176
    predecessor hit in commit ``54aaf99``.
    """
    depth = 0
    quote = ""
    comma = -1
    i = 0
    n = len(call_text)
    while i < n:
        ch = call_text[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif call_text[i:i + 2] == "/*":
            j = call_text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return None if comma < 0 else call_text[comma + 1:i]
        elif ch == "," and depth == 1 and comma < 0:
            comma = i
        i += 1
    if comma < 0:
        return None
    return call_text[comma + 1:] if n else None


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def read_var_calls(text: str) -> List[Tuple[str, Optional[str], int, int]]:
    """[(name, fallback, start, end)] for every ``var(--x …)`` call in ``text``.

    ``start`` is the head of the call (so the reported line is the line the author
    wrote), ``end`` one past the closing paren. The balanced scan then resumes at
    the header's tail, so the inner call of ``var(--a, var(--b, 0))`` is reported
    separately and keeps its own fallback bytes.
    """
    calls: List[Tuple[str, Optional[str], int, int]] = []
    pos = 0
    while True:
        m = VAR_HEAD_RE.search(text, pos)
        if m is None:
            break
        depth = 1
        i = m.end()
        while i < len(text) and depth:
            ch = text[i]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        rest = text[m.end():i]
        fallback = rest[1:] if rest.startswith(",") else None
        calls.append((m.group(1), fallback, m.start(), i + 1))
        pos = m.end()
    return calls


def custom_decl_spans(text: str) -> List[Tuple[str, int, int, str]]:
    """[(name, value_start, value_end, value)] for each ``--x: value``.

    The value stops at the first top-level ``;`` or ``}`` with parens respected,
    so ``--a: var(--b, url(x)) calc(1px + 2px);`` bounds correctly.
    """
    spans: List[Tuple[str, int, int, str]] = []
    for m in DECL_START_RE.finditer(text):
        i = m.end()
        depth = 0
        end = len(text)
        while i < len(text):
            ch = text[i]
            if ch in "([":
                depth += 1
            elif ch == ")" or ch == "]":
                depth = max(0, depth - 1)
            elif depth == 0 and (ch == ";" or ch == "}"):
                end = i
                break
            i += 1
        spans.append((m.group(1), m.end(), end, text[m.end():end].strip()))
    return spans


def normal_decl_spans(text: str) -> List[Tuple[str, int, int, int, int]]:
    """[(prop, decl_start, value_start, value_end, cursor)] normal declarations.

    ``PROP_NORMAL_HEAD_RE`` cannot match a ``--x`` header (a leading ``-`` must be
    followed by a letter, and the lookbehind rejects a name after ``-``), so custom
    properties never show up here and never steal the vars in their own values.
    """
    out: List[Tuple[str, int, int, int, int]] = []
    for m in PROP_NORMAL_HEAD_RE.finditer(text):
        i = m.end()
        depth = 0
        end = len(text)
        while i < len(text):
            ch = text[i]
            if ch in "([":
                depth += 1
            elif ch == ")" or ch == "]":
                depth = max(0, depth - 1)
            elif depth == 0 and (ch == ";" or ch == "}"):
                end = i
                break
            i += 1
        out.append((m.group(1).lower(), m.start(), m.end(), end, i))
    return out


class Collector:
    """Every declaration site and reference site, keyed by token name."""

    def __init__(self) -> None:
        self.decls: Dict[str, List[dict]] = {}
        self.refs: Dict[str, List[dict]] = {}
        self.comment_spans = 0
        self.multiline_comments = 0
        self.html_comment_spans = 0
        self.string_spans = 0
        self.url_spans = 0
        self.css_files: List[str] = []
        self.html_files: List[str] = []
        self.js_files: List[str] = []
        self.kind_of: Dict[str, str] = {}
        self.linked: Set[str] = set()
        self.imports: List[Tuple[str, str]] = []

    # -- record ---------------------------------------------------------
    def add_decl(self, name: str, source: str, line: int, kind: str,
                 value: Optional[str], surface: str) -> None:
        self.decls.setdefault(name, []).append(
            {"source": source, "line": line, "kind": kind, "surface": surface,
             "value": (value or "").strip() or None})

    def add_ref(self, name: str, source: str, line: int, context: str,
                fallback: Optional[str], via: Optional[str],
                property_: Optional[str]) -> None:
        self.refs.setdefault(name, []).append(
            {"source": source, "line": line, "context": context,
             "fallback": bool((fallback or "").strip()),
             "fallback_bytes": fallback,
             "via": via, "property": property_})

    # -- surfaces -------------------------------------------------------
    def masked_css(self, body: str) -> str:
        """Strip comments, quoted strings and url() interiors from CSS text."""
        text, c, mc = blank(body, BLOCK_COMMENT_RE)
        self.comment_spans += c
        self.multiline_comments += mc
        nos, s, _ = blank(text, STRING_RE)
        self.string_spans += s
        nourl, u, _ = blank(nos, URL_RE)
        self.url_spans += u
        return nourl

    def scan_css_surface(self, source: str, body: str, offset: int,
                         default_kind: str, surface: str) -> None:
        text = self.masked_css(body)
        # Reference DETECTION reads the full mask (strings/url() must not look like
        # code); fallback TRUTHINESS reads a comment-only mask of the same body, at
        # the same offsets, because both masks preserve length and newlines.
        cmask, _c, _m = blank(body, BLOCK_COMMENT_RE)
        spans = custom_decl_spans(text)
        owners = normal_decl_spans(text)
        owner_bounds = [(vs, ve, p) for p, _ds, vs, ve, _cur in owners]
        for name, vs, ve, value in spans:
            self.add_decl(name, source, offset + line_of(text, vs),
                          default_kind, value, surface)
        # custom values nested inside a normal declaration: `color: var(--a)`
        # is a consumer site, `--b: var(--a)` is value-only.
        spans_at = [(vs, ve, name) for name, vs, ve, _v in spans]
        for name, _fallback, start, end in read_var_calls(text):
            via = None
            for lo, hi, custom in sorted(spans_at, key=lambda b: b[0]):
                if lo <= start < hi:
                    via = custom
            prop = None
            for lo, hi, p in sorted(owner_bounds, key=lambda b: b[0]):
                if lo <= start < hi:
                    prop = p
            context = "value" if via else ("consumer" if prop else "detached")
            self.add_ref(name, source, offset + line_of(text, start), context,
                         var_fallback(cmask[start:end]), via, prop)
        for m in PROPERTY_RE.finditer(text):
            iv = INITIAL_VALUE_RE.search(m.group(2))
            self.add_decl(m.group(1), source, offset + line_of(text, m.start()),
                          "registered", iv.group(1).strip() if iv else None,
                          surface)

    def scan_script_surface(self, source: str, body: str, offset: int) -> None:
        """JS: template literals ARE CSS text; comments/strings are not stripped."""
        text, c, mc = blank(body, BLOCK_COMMENT_RE)
        self.comment_spans += c
        self.multiline_comments += mc
        noline, lc, _ = blank(text, LINE_COMMENT_RE)
        self.comment_spans += lc
        for m in SET_PROP_RE.finditer(noline):
            self.add_decl(m.group(1), source, offset + line_of(noline, m.start()),
                          "dynamic", None, "script")
        for name, fallback, start, _end in read_var_calls(noline):
            self.add_ref(name, source, offset + line_of(noline, start),
                         "detached", fallback, None, None)
        for m in GET_PROP_RE.finditer(noline):
            self.add_ref(m.group(1), source, offset + line_of(noline, m.start()),
                         "detached", None, None, None)

    def scan_css_file(self, rel: str, raw: str) -> None:
        self.css_files.append(rel)
        self.kind_of[rel] = "css"
        self.scan_css_surface(rel, raw, 0, "static", "stylesheet")

    def scan_html_file(self, rel: str, raw: str) -> None:
        self.html_files.append(rel)
        self.kind_of[rel] = "html"
        nocomment, hc, _ = blank(raw, HTML_COMMENT_RE)
        self.html_comment_spans += hc
        for m in LINK_TAG_RE.finditer(nocomment):
            href = HREF_RE.search(m.group(0))
            if href and ".css" in href.group(1).lower():
                target = href.group(1).split("?")[0].split("#")[0]
                self.linked.add(Path(target).name)
        for m in STYLE_BLOCK_RE.finditer(nocomment):
            offset = line_of(nocomment, m.start(1)) - 1
            self.scan_css_surface(f"{rel} <style>", m.group(1), offset,
                                  "static", "style_block")
        for m in STYLE_ATTR_RE.finditer(nocomment):
            offset = line_of(nocomment, m.start(1)) - 1
            self.scan_css_surface(f"{rel} style=", m.group(1), offset,
                                  "inline", "inline_attr")
        for m in SCRIPT_BLOCK_RE.finditer(nocomment):
            offset = line_of(nocomment, m.start(1)) - 1
            self.scan_script_surface(f"{rel} <script>", m.group(1), offset)

    def scan_js_file(self, rel: str, raw: str) -> None:
        self.js_files.append(rel)
        self.kind_of[rel] = "js"
        self.scan_script_surface(rel, raw, 0)


def collect(root: Path, include_js: bool = True) -> Collector:
    col = Collector()
    for f in sorted(root.rglob("*.css")):
        if f.is_file():
            rel = f.relative_to(root).as_posix()
            col.scan_css_file(rel, f.read_text(encoding="utf-8", errors="replace"))
    for f in sorted(root.rglob("*.html")):
        if f.is_file():
            rel = f.relative_to(root).as_posix()
            col.scan_html_file(rel, f.read_text(encoding="utf-8", errors="replace"))
    if include_js:
        for f in sorted(root.rglob("*.js")):
            if f.is_file():
                rel = f.relative_to(root).as_posix()
                col.scan_js_file(rel, f.read_text(encoding="utf-8",
                                                  errors="replace"))
    # @import transitivity: a stylesheet pulled by a linked one is live too
    names = {Path(p).name for p in col.css_files}
    reachable = set(col.linked) & names
    queue = sorted(reachable)
    while queue:
        rel = queue.pop()
        text, _c, _m = blank((root / rel).read_text(encoding="utf-8",
                                                    errors="replace"),
                             BLOCK_COMMENT_RE)
        for m in IMPORT_RE.finditer(text):
            target = Path(m.group(1)).name
            col.imports.append((rel, target))
            if target in names and target not in reachable:
                reachable.add(target)
                queue.append(target)
    col.linked = reachable
    return col


def _count(decls: Dict[str, List[dict]], kind: str) -> int:
    return sum(1 for rows in decls.values() for d in rows if d["kind"] == kind)


def sort_key(row: dict) -> Tuple:
    return (row["source"], row["line"], row.get("rule", ""), row.get("name", ""))


def analyse(col: Collector) -> dict:
    declared = set(col.decls)
    lower_index: Dict[str, Set[str]] = {}
    for name in declared:
        lower_index.setdefault(name.lower(), set()).add(name)

    consumer = {n: [r for r in rows if r["context"] == "consumer"]
                for n, rows in col.refs.items()}
    detached = {n: [r for r in rows if r["context"] == "detached"]
                for n, rows in col.refs.items()}
    value_only = {n: [r for r in rows if r["context"] == "value"]
                  for n, rows in col.refs.items()}

    # liveness fixed point: a var() in a normal declaration (consumer) or in JS
    # (detached) is real usage; a var() inside another token's value only counts
    # if that token is itself live.
    alive: Set[str] = {n for n in declared if consumer.get(n) or detached.get(n)}
    changed = True
    while changed:
        changed = False
        for name, rows in value_only.items():
            if name in alive or name not in declared:
                continue
            if any(r["via"] in alive for r in rows):
                alive.add(name)
                changed = True
    dead = declared - alive

    unlinked_static: Dict[str, bool] = {}
    for name in sorted(declared):
        static = [d for d in col.decls[name]
                  if d["kind"] == "static" and d["surface"] == "stylesheet"]
        unlinked_static[name] = bool(static) and all(
            Path(d["source"]).name not in col.linked for d in static)

    findings: List[dict] = []
    advisories: List[dict] = []

    for name in sorted(dead):
        sites = sorted(col.decls[name], key=lambda d: (d["source"], d["line"]))
        first = sites[0]
        chain = value_only.get(name) or []
        if chain:
            r = sorted(chain, key=lambda r: (r["source"], r["line"]))[0]
            findings.append({
                "rule": "L3 dead_reference_chain", "name": name,
                "source": r["source"], "line": r["line"],
                "declared_at": f"{first['source']}:{first['line']}",
                "via": r["via"],
                "detail": RULE_NOTES["L3 dead_reference_chain"]
                + f" (declared {len(sites)}x; only var() mention sits inside the "
                f"value of dead `{r['via']}`)",
            })
        else:
            findings.append({
                "rule": "L1 unused_declared", "name": name,
                "source": first["source"], "line": first["line"],
                "declared_at": f"{first['source']}:{first['line']}",
                "kinds": sorted({d["kind"] for d in sites}),
                "declaration_count": len(sites),
                "unlinked_only": unlinked_static.get(name, False),
                "detail": RULE_NOTES["L1 unused_declared"]
                + f" ({len(sites)} declaration site(s), 0 live references)",
            })

    for name in sorted(set(col.refs) - declared):
        rows = consumer.get(name, []) + detached.get(name, [])
        if not rows:
            continue
        variants = sorted(lower_index.get(name.lower(), set()) - {name})
        for r in sorted(rows, key=lambda r: (r["source"], r["line"])):
            if variants:
                findings.append({
                    "rule": "L4 case_mismatch_reference", "name": name,
                    "source": r["source"], "line": r["line"],
                    "candidates": variants, "fallback": r["fallback"],
                    "context": r["context"],
                    "detail": RULE_NOTES["L4 case_mismatch_reference"]
                    + f" (declared as "
                    + ", ".join(f"`{v}`" for v in variants) + ")",
                })
            elif r["fallback"]:
                advisories.append({
                    "rule": "A1 dangling_with_fallback", "name": name,
                    "source": r["source"], "line": r["line"],
                    "context": r["context"],
                    "detail": RULE_NOTES["A1 dangling_with_fallback"],
                })
            else:
                findings.append({
                    "rule": "L2 dangling_no_fallback", "name": name,
                    "source": r["source"], "line": r["line"],
                    "context": r["context"],
                    "detail": RULE_NOTES["L2 dangling_no_fallback"],
                })

    values: Dict[str, Set[str]] = {}
    for name, rows in col.decls.items():
        for d in rows:
            if d["value"]:
                values.setdefault(name, set()).add(
                    " ".join(d["value"].lower().split()))
    for name in sorted(declared):
        for r in sorted(consumer.get(name, []),
                        key=lambda r: (r["source"], r["line"])):
            fb = r.get("fallback_bytes")
            if not fb:
                continue
            if " ".join(fb.lower().split()) in values.get(name, set()):
                advisories.append({
                    "rule": "A2 redundant_fallback", "name": name,
                    "source": r["source"], "line": r["line"],
                    "fallback": fb.strip(),
                    "detail": RULE_NOTES["A2 redundant_fallback"]
                    + f" (fallback `{fb.strip()}` equals a declared value)",
                })

    for name in sorted(declared):
        kinds = {d["kind"] for d in col.decls[name]}
        surfaces = {d["surface"] for d in col.decls[name]}
        sites = sorted(col.decls[name], key=lambda d: (d["source"], d["line"]))
        first = sites[0]
        if kinds == {"inline"}:
            advisories.append({
                "rule": "A4 inline_only_declared", "name": name,
                "source": first["source"], "line": first["line"],
                "detail": RULE_NOTES["A4 inline_only_declared"]
                + f" ({len(sites)} style-attribute site(s))",
            })
        elif kinds == {"dynamic"}:
            advisories.append({
                "rule": "A5 declared_only_dynamically", "name": name,
                "source": first["source"], "line": first["line"],
                "detail": RULE_NOTES["A5 declared_only_dynamically"],
            })
        elif kinds == {"static"} and surfaces == {"style_block"}:
            advisories.append({
                "rule": "A6 html_only_declared", "name": name,
                "source": first["source"], "line": first["line"],
                "detail": RULE_NOTES["A6 html_only_declared"]
                + f" ({len(sites)} site(s))",
            })

    findings.sort(key=sort_key)
    advisories.sort(key=sort_key)
    rule_counts = {"gate": {r: 0 for r in GATE_RULES},
                   "advisory": {r: 0 for r in ADVISORY_RULES}}
    for row in findings:
        rule_counts["gate"][row["rule"]] += 1
    for row in advisories:
        rule_counts["advisory"][row["rule"]] += 1

    ref_sites = sum(len(v) for v in col.refs.values())
    consumer_sites = sum(len(v) for v in consumer.values())
    detached_sites = sum(len(v) for v in detached.values())
    fallback_sites = sum(1 for rows in col.refs.values() for r in rows
                         if r["fallback"] and r["context"] != "value")
    unlinked = [p for p in col.css_files if Path(p).name not in col.linked]
    dup = sum(1 for name, rows in col.decls.items()
              if len([d for d in rows if d["kind"] == "static"]) > 1)
    return {
        "schema": SCHEMA,
        "rc": 1 if findings else 0,
        "census": {
            "css_files": len(col.css_files),
            "html_files": len(col.html_files),
            "js_files": len(col.js_files),
            "unlinked_css_files": len(unlinked),
            "distinct_declared": len(declared),
            "declaration_sites": sum(len(v) for v in col.decls.values()),
            "declared_static": _count(col.decls, "static"),
            "declared_inline": _count(col.decls, "inline"),
            "declared_dynamic": _count(col.decls, "dynamic"),
            "declared_registered": _count(col.decls, "registered"),
            "distinct_referenced": len(col.refs),
            "reference_sites": ref_sites,
            "consumer_sites": consumer_sites,
            "detached_sites": detached_sites,
            "value_only_sites": ref_sites - consumer_sites - detached_sites,
            "fallback_sites": fallback_sites,
            "live_tokens": len(alive & declared),
            "dead_tokens": len(dead),
            "dangling_targets": len(set(col.refs) - declared),
            "duplicate_declaration_tokens": dup,
            "comment_spans": col.comment_spans,
            "multiline_comment_spans": col.multiline_comments,
            "html_comment_spans": col.html_comment_spans,
            "string_spans": col.string_spans,
            "url_spans": col.url_spans,
            "findings": len(findings),
            "advisories": len(advisories),
        },
        "rule_counts": rule_counts,
        "findings": findings,
        "advisories": advisories,
        "tokens": {"dead": sorted(dead), "live": sorted(alive & declared),
                   "dangling": sorted(set(col.refs) - declared)},
        "unlinked_css_files": unlinked,
        "rules": RULE_NOTES,
        "divergence": (
            "scripts/check_css_custom_props.py (W176) credits any var() mention "
            "anywhere — comments, quoted strings, HTML comment blocks, the value "
            "of another dead token — as usage; never opens .js, so runtime "
            "setProperty declarations and template-literal references are "
            "invisible; deletes newlines while stripping comments, shifting every "
            "later reported line number; and has no law for a reference to an "
            "undeclared token, the invalid-at-computed-value-time class this gate "
            "leads with. Exit codes differ by design: W176 returns 2 on findings, "
            "this CLI returns 1 (2 is reserved for usage errors)."),
    }


def render_md(report: dict, root: str) -> str:
    c = report["census"]
    lines = [
        "# CSS custom-property audit (unused / dangling)",
        "",
        f"- schema `{report['schema']}` · root `{root}` · rc {report['rc']}",
        f"- files: {c['css_files']} css · {c['html_files']} html · {c['js_files']} js"
        f" ({c['unlinked_css_files']} css linked by no page)",
        f"- declarations: {c['declaration_sites']} sites /"
        f" {c['distinct_declared']} distinct tokens"
        f" ({c['declared_static']} static, {c['declared_inline']} inline style attr,"
        f" {c['declared_dynamic']} JS setProperty, {c['declared_registered']} @property)",
        f"- references: {c['reference_sites']} sites / {c['distinct_referenced']} targets"
        f" ({c['consumer_sites']} consumer sites, {c['detached_sites']} JS/detached,"
        f" {c['value_only_sites']} inside another custom value, {c['fallback_sites']}"
        f" carrying a fallback)",
        f"- liveness: {c['live_tokens']} live · {c['dead_tokens']} dead ·"
        f" {c['dangling_targets']} undeclared targets ·"
        f" {c['duplicate_declaration_tokens']} tokens declared in >1 stylesheet"
        " (W176's own law, census only here)",
        f"- masking: {c['comment_spans']} comment spans"
        f" ({c['multiline_comment_spans']} multi-line — the line-number skew W176"
        f" cannot see), {c['html_comment_spans']} HTML comments,"
        f" {c['string_spans']} quoted strings, {c['url_spans']} url() interiors",
        f"- results: {c['findings']} findings · {c['advisories']} advisories",
        "",
        "## Rules",
        "",
    ]
    for rule in RULES:
        lines.append(f"- `{rule}` — {RULE_NOTES[rule]}")
    lines += ["", "## Rows by rule", "", "| rule | kind | rows |", "|---|---|---|"]
    for r in GATE_RULES:
        lines.append(f"| `{r}` | gate | {report['rule_counts']['gate'][r]} |")
    for r in ADVISORY_RULES:
        lines.append(f"| `{r}` | advisory | {report['rule_counts']['advisory'][r]} |")
    lines += ["", "## Findings", ""]
    if report["findings"]:
        for row in report["findings"]:
            extra = ""
            if row["rule"] == "L1 unused_declared" and row.get("unlinked_only"):
                extra = " — **declared only in stylesheets no page links**"
            lines.append(f"- `{row['source']}`:{row['line']} — `{row['rule']}` —"
                         f" `{row['name']}` — {row['detail']}{extra}")
    else:
        lines.append("None.")
    lines += ["", "## Advisories", ""]
    if report["advisories"]:
        for row in report["advisories"]:
            lines.append(f"- `{row['source']}`:{row['line']} — `{row['rule']}` —"
                         f" `{row['name']}` — {row['detail']}")
    else:
        lines.append("None.")
    lines += ["", "## Divergence from `check_css_custom_props.py` (W176)", "",
              report["divergence"], ""]
    if report["unlinked_css_files"]:
        lines += ["## Unlinked stylesheets", ""]
        for p in report["unlinked_css_files"]:
            lines.append(f"- `{p}`")
        lines.append("")
    return "\n".join(lines)


def build(root: Path, include_js: bool = True) -> dict:
    return analyse(collect(root, include_js=include_js))

CLI_FLAGS = frozenset(
    ("--root", "--md-out", "--json-out", "--token", "--no-js",
     "--strict-advisories", "--quiet", "--help"))
TOKEN_ARG_RE = re.compile(r"\A" + NAME + r"\Z")


def normalize_argv(argv: Sequence[str]) -> List[str]:
    """Let custom-property names starting with ``--`` follow ``--token``.

    argparse refuses to read an option-shaped token (``--ink``) as a value, so
    rewrite ``--token --ink`` into the ``--token=--ink`` form it does accept and
    keep swallowing further name-looking tokens, so ``--token --a --b`` behaves
    the way the flag reads. ``--token=--a`` passes through untouched.
    """
    out: List[str] = []
    collecting = False
    for tok in argv:
        if tok == "--token":
            collecting = True          # values arrive as --token=NAME
            continue
        if tok in CLI_FLAGS:
            collecting = False
            out.append(tok)
            continue
        if collecting and TOKEN_ARG_RE.match(tok):
            out.append("--token=" + tok)
            continue
        collecting = False
        out.append(tok)
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="css_unused_custom_prop_cli.py",
        description="read-only unused / dangling CSS custom-property audit")
    ap.add_argument("--root", default="site", type=Path,
                    help="directory to sweep (default: site)")
    ap.add_argument("--md-out", default=None, type=Path,
                    help="write the Markdown report here")
    ap.add_argument("--json-out", default=None, type=Path,
                    help="write the deterministic JSON here")
    ap.add_argument("--token", action="append", default=[], metavar="NAME",
                    help="keep only rows for this exact token; names start "
                    "with '--', so both --token --name and --token=--name work "
                    "(repeatable)")
    ap.add_argument("--no-js", action="store_true",
                    help="skip .js surfaces (reproduces the W176 blind spot)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories escalate to gate rows for the exit code")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout")
    argv = list(sys.argv[1:] if argv is None else argv)
    args = ap.parse_args(normalize_argv(argv))

    root = args.root
    if not root.is_dir():
        print(f"css_unused_custom_prop_cli: not a directory: {root}",
              file=sys.stderr)
        return 2
    for dest in (args.md_out, args.json_out):
        if dest is None:
            continue
        if root in Path(dest).resolve().parents:
            print(f"css_unused_custom_prop_cli: refusing to write inside --root:"
                  f" {dest}", file=sys.stderr)
            return 2

    report = build(root.resolve(), include_js=not args.no_js)
    if args.token:
        wanted = set(args.token)
        report["findings"] = [r for r in report["findings"] if r["name"] in wanted]
        report["advisories"] = [r for r in report["advisories"]
                                if r["name"] in wanted]
        report["rule_counts"]["gate"] = {
            r: sum(1 for x in report["findings"] if x["rule"] == r)
            for r in GATE_RULES}
        report["rule_counts"]["advisory"] = {
            r: sum(1 for x in report["advisories"] if x["rule"] == r)
            for r in ADVISORY_RULES}
        report["census"]["findings"] = len(report["findings"])
        report["census"]["advisories"] = len(report["advisories"])
    rc = 1 if report["findings"] else 0
    if args.strict_advisories and report["advisories"]:
        rc = 1
    report["rc"] = rc

    md = render_md(report, args.root.as_posix())
    if args.md_out is not None:
        args.md_out.parent.mkdir(parents=True, exist_ok=True)
        args.md_out.write_text(md, encoding="utf-8")
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n",
                                 encoding="utf-8")
    if not args.quiet:
        print(md)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
