#!/usr/bin/env python3
"""dark_token_parity.py — light/dark custom-property token parity checker (stdlib).

Audits a stylesheet for the defect that makes an automatic dark theme
*partially* dark: a custom property declared on the base (light) root that the
``prefers-color-scheme`` override block never re-declares, so the dark plane
inherits a light-tuned value. Read-only, offline, deterministic, no
third-party imports.

Input: one or more CSS files (``--file``) or every ``*.css`` under ``--root``.

Planes
  *base plane*  — declarations on the base selector (``--base-selector``,
  default ``:root``) that no ancestor ``@media`` gates on
  ``prefers-color-scheme``, or that are gated on a scheme other than
  ``--alt-scheme``. This is what a user who has expressed no preference sees.
  *alt plane* — declarations on the base selector inside an ``@media`` block
  whose query list reaches ``--alt-scheme`` (default ``dark``) on screen.

A query reaches a scheme when one of its comma-separated parts names
``(prefers-color-scheme: <scheme>)`` and is not negated. Media Queries 5 makes
the bare ``(prefers-color-scheme)`` form true for both ``light`` and ``dark``
(it is false only for ``no-preference``), and makes the media type optional
with ``all`` implied, so a feature-only query reaches every plane.

Approximation, stated because it is observable: a token declared more than
once inside one plane resolves to its last declaration in source order. That is
exact for the unconditional case and an approximation across non-scheme media
queries, whose cascade order is not source order.

Invariant tags
  A token that is deliberately theme-invariant (a radius, a font stack, an
  easing curve) must say so, or it is reported as unpaired. Two spellings:
    /* @invariant --radius --mono */     block form — names its own tokens
    --radius: 14px; /* @invariant */     local form — binds to declarations
                                         on the same line
  ``--invariant-token`` replaces the built-in keyword set.

Laws
  D1  alt_scope_missing       — base plane declares tokens but no ``@media``
                                block reaches the alt scheme on screen. D1
                                supersedes D2 for that file; the unpaired
                                tokens are still listed in the Markdown table.
  D2  token_unpaired          — base token has no alt-plane override and no
                                invariant tag.
  D3  override_identical      — alt override repeats the base value verbatim:
                                a no-op override, so the token is either
                                mis-tagged or the value is wrong.
  D4  alt_only_token          — token declared only in the alt plane. In the
                                base plane ``var(--token)`` substitutes the
                                guaranteed-invalid initial value, making every
                                consuming property invalid at computed-value
                                time.
  D5  empty_token_value       — a custom property written with an empty value.
                                CSS Variables §2.2: "writing an empty value
                                into a custom property, like ``--foo: ;``, is a
                                valid (empty) value, not the guaranteed-invalid
                                value", so consumers do not fall back — they go
                                invalid at computed-value time.
  D6  invariant_tag_unknown   — an invariant tag names a token the base plane
                                never declares.
  D7  invariant_tag_redundant — a token is both tagged invariant and
                                overridden in the alt plane.
  D8  brace_unbalanced        — braces do not balance, so planes cannot be
                                delimited.
  D9  declaration_malformed   — a declaration with no ``:`` or an empty
                                property name inside a base-selector rule.
  D10 comment_unterminated    — a ``/*`` never closed, so everything after it
                                is swallowed and planes cannot be delimited.
  D11 scope_also_matches_base — the block carrying alt overrides also reaches
                                the base scheme, so it clobbers the base plane
                                for users who never asked for the alt theme.

Advisories (never change the exit code)
  A1 override_case_only       — alt value differs from base only by letter
                                case, so the override is cosmetic churn.
  A2 scope_empty              — a scheme-gated ``@media`` block declares
                                nothing.
  A3 scope_selector_mismatch  — an alt-reaching block holds rules but none
                                match the base selector, so it overrides a
                                different scope than the base plane sets.
  A4 scope_not_screen         — alt overrides are gated on a query that never
                                applies to screen (a ``print`` type), so they
                                can never take effect.
  A5 scheme_value_unknown     — ``prefers-color-scheme`` is given a keyword
                                outside ``light`` / ``dark`` /
                                ``no-preference``, so the block cannot be
                                classified.
  A6 invariant_tag_unbound    — a local-form invariant tag sits on a line that
                                declares no custom property.
  A7 wrapper_not_traversed    — a base-selector rule sits inside ``@supports``
                                / ``@layer`` / ``@container`` / ``@scope``,
                                which this checker does not evaluate for
                                conditionality.

Exit codes: 0 = no findings, 2 = findings, 1 = usage / IO / parse error.

CLI:
    --file PATH             stylesheet to audit (repeatable)
    --root PATH             directory scanned recursively for ``*.css``
    --base-selector SEL     base-plane selector (default ``:root``)
    --base-scheme NAME      scheme the base plane serves (default ``light``)
    --alt-scheme NAME       scheme the alt plane serves (default ``dark``)
    --invariant-token WORD  invariant tag keyword (repeatable; replaces the
                            built-in set)
    --json                  print the JSON payload
    --md                    print the Markdown report
    --quiet                 suppress stdout (exit code only)

Importable API: ``mask_comments(text)``, ``iter_comments(text)``,
``query_planes(query)``, ``selector_matches(selector, target)``,
``audit_file(path, **kw)``, ``audit(paths, **kw)``, ``render_md(payload)``.
"""
from __future__ import annotations

import argparse
import bisect
import json
import os
import re
import sys

SCHEMA = "l3-portfolio/dark-token-parity/v1"

DEFAULT_BASE_SELECTOR = ":root"
DEFAULT_BASE_SCHEME = "light"
DEFAULT_ALT_SCHEME = "dark"
DEFAULT_INVARIANT_TOKENS = ("invariant", "dark-invariant")
SCHEMES = ("light", "dark", "no-preference")
UNTRAVERSED_AT = ("@supports", "@layer", "@container", "@scope")

FEATURE = re.compile(r"\(\s*prefers-color-scheme\s*(?::\s*([A-Za-z-]+)\s*)?\)",
                     re.I)
TOKEN = re.compile(r"--[A-Za-z0-9_-]+")
WS = re.compile(r"\s+")


# --------------------------------------------------------------------------
# comments
# --------------------------------------------------------------------------
def mask_comments(text: str) -> tuple[str, int | None]:
    """Blank every comment interior, preserving length and line breaks.

    Returns ``(masked, unterminated_line)``. Structural scanning runs on the
    masked text so a ``;``/``{``/``}`` inside a comment cannot split a block;
    offsets into the masked text index the raw text unchanged.
    """
    out = list(text)
    i = 0
    n = len(text)
    unterminated = None
    while i < n:
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            stop = n if end == -1 else end + 2
            if end == -1:
                unterminated = text.count("\n", 0, i) + 1
            for j in range(i, stop):
                if out[j] != "\n":
                    out[j] = " "
            i = stop
            continue
        i += 1
    return "".join(out), unterminated


def iter_comments(text: str) -> list[tuple[int, int, str]]:
    """Yield ``(line, offset, body)`` for every comment, body without
    delimiters."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            stop = n if end == -1 else end + 2
            out.append((text.count("\n", 0, i) + 1, i, text[i + 2:stop - 2]))
            i = stop
            continue
        i += 1
    return out


# --------------------------------------------------------------------------
# selectors and media queries
# --------------------------------------------------------------------------
def _norm_selector(sel: str) -> str:
    return WS.sub(" ", sel.strip()).lower()


def selector_matches(selector: str, target: str) -> bool:
    """True when any comma-separated compound equals ``target``.

    Deliberately exact per compound: ``[data-theme=light]`` and ``:root`` are
    different scopes, and a dark block on a different scope than the base plane
    is the defect A3 reports, not a match.
    """
    want = _norm_selector(target)
    return any(_norm_selector(part) == want for part in selector.split(","))


def query_planes(query: str) -> dict:
    """Classify a media query list.

    Returns ``{schemes, mentions, applies_to_screen, unknown}`` where
    ``schemes`` is the union of ``prefers-color-scheme`` values the list
    reaches (every scheme when the feature is absent or negated) and
    ``unknown`` is True when a part names a keyword outside ``SCHEMES``.
    """
    schemes: set[str] = set()
    mentions = False
    unknown = False
    applies_to_screen = False
    for part in (query or "").split(","):
        part = part.strip()
        if not part:
            continue
        tokens = part.split()
        negated = bool(tokens) and tokens[0].lower() == "not"
        if negated:
            tokens = tokens[1:]
        if tokens and tokens[0].lower() == "only":
            tokens = tokens[1:]
        mtype = "all"
        if tokens and not tokens[0].startswith("("):
            mtype = tokens[0].lower()
        if (mtype in ("all", "screen") and not negated) or \
           (mtype == "print" and negated):
            applies_to_screen = True
        match = FEATURE.search(part)
        if not match:
            schemes |= set(SCHEMES)
            continue
        mentions = True
        value = (match.group(1) or "").lower()
        if not value:
            # Media Queries 5: the bare form is false only for no-preference.
            reached = {"light", "dark"}
        elif value in SCHEMES:
            reached = {value}
        else:
            unknown = True
            continue
        if negated:
            reached = set(SCHEMES) - reached
        schemes |= reached
    return {"schemes": schemes, "mentions": mentions,
            "applies_to_screen": applies_to_screen, "unknown": unknown}


# --------------------------------------------------------------------------
# structural scan
# --------------------------------------------------------------------------
class _Scanner:
    """Depth- and quote-aware cursor over the masked stylesheet."""

    def __init__(self, masked: str):
        self.s = masked
        self.newlines = [i for i, ch in enumerate(masked) if ch == "\n"]

    def line(self, offset: int) -> int:
        return bisect.bisect_right(self.newlines, offset - 1) + 1

    def next_structural(self, i: int, end: int) -> tuple[int, str]:
        """Return ``(offset, char)`` for the next ``{`` / ``;`` / ``}``."""
        depth = 0
        quote = ""
        while i < end:
            ch = self.s[i]
            if quote:
                if ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = ""
            elif ch in "\"'":
                quote = ch
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth = max(0, depth - 1)
            elif depth == 0 and ch in "{;}":
                return i, ch
            i += 1
        return -1, ""

    def match_brace(self, open_idx: int, end: int) -> int:
        depth = 0
        quote = ""
        i = open_idx
        while i < end:
            ch = self.s[i]
            if quote:
                if ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = ""
            elif ch in "\"'":
                quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return i
            i += 1
        return -1


def _declaration(raw_chunk: str) -> tuple[str, str]:
    """Split one raw declaration chunk into ``(property, value)``."""
    masked, _ = mask_comments(raw_chunk)
    if ":" not in masked:
        return "", masked.strip()
    prop, _, value = masked.partition(":")
    return prop.strip().lower(), value.strip()


def parse_body(sc: _Scanner, raw: str, start: int, end: int) -> tuple[list, list]:
    """Split a block body into ``(declarations, child_nodes)``.

    A declaration chunk's ``offset`` is trimmed to its first non-whitespace
    character in the *masked* text. Masking blanks comments, so a comment that
    trails the previous ``;`` falls in the gap between chunks rather than inside
    the next one — which is what lets an invariant tag bind to the declaration
    it follows.
    """
    decls: list[dict] = []
    children: list[dict] = []
    i = start

    def chunk(lo: int, hi: int) -> dict | None:
        head = lo
        while head < hi and sc.s[head] in " \t\r\n":
            head += 1
        if head >= hi:
            return None
        return {"raw": raw[lo:hi], "offset": head, "span": hi - head,
                "line": sc.line(head)}

    while i < end:
        off, ch = sc.next_structural(i, end)
        if off == -1:
            row = chunk(i, end)
            if row is not None:
                decls.append(row)
            break
        if ch == ";":
            row = chunk(i, off)
            if row is not None:
                decls.append(row)
            i = off + 1
            continue
        if ch == "}":
            i = off + 1
            continue
        close = sc.match_brace(off, end)
        if close == -1:
            children.append({"kind": "unbalanced", "prelude": sc.s[i:off].strip(),
                             "line": sc.line(i), "start": i, "end": end,
                             "decls": [], "children": []})
            break
        # The prelude is read from the masked text so a leading comment cannot
        # hide an @media keyword; offsets stay valid against the raw text.
        children.append({"kind": "at" if sc.s[i:off].strip().startswith("@")
                         else "rule",
                         "prelude": sc.s[i:off].strip(), "line": sc.line(i),
                         "start": i, "end": close, "decls": [], "children": []})
        child = children[-1]
        child["decls"], grand = parse_body(sc, raw, off + 1, close)
        child["children"] = grand
        i = close + 1
    return decls, children


def parse_stylesheet(raw: str) -> dict:
    masked, unterminated = mask_comments(raw)
    sc = _Scanner(masked)
    decls, children = parse_body(sc, raw, 0, len(masked))
    return {"scanner": sc, "masked": masked, "top_decls": decls,
            "nodes": children, "unterminated_comment": unterminated}


# --------------------------------------------------------------------------
# plane collection
# --------------------------------------------------------------------------
def _tag_tokens(body: str, keywords: tuple[str, ...]) -> tuple[bool, list[str]]:
    lowered = body.lower()
    if not any(f"@{k.lower()}" in lowered for k in keywords):
        return False, []
    return True, TOKEN.findall(body)


def _record(plane: dict, prop: str, value: str, line: int, selector: str,
            query: str, offset: int = -1, span: int = 0) -> None:
    if not prop.startswith("--"):
        return
    plane[prop] = {"value": value, "line": line, "selector": selector,
                   "query": query, "offset": offset, "span": span}


def collect(sheet: dict, cfg: dict) -> dict:
    """Walk the parsed stylesheet, filling per-plane token maps.

    Plane assignment turns on whether an enclosing ``@media`` *explicitly
    mentions* ``prefers-color-scheme``:

    * no ``@media`` ancestor            -> base plane
    * mentions, reaches alt only        -> alt plane (a real theme override)
    * mentions, reaches base and alt    -> clobber plane (D11), satisfies
                                          neither plane
    * mentions, reaches base only       -> base plane
    * no mention (e.g. ``max-width``)   -> neutral plane; a responsive rule
                                          that redefines a token on the base
                                          selector overrides the theme value at
                                          that breakpoint in *both* planes, so
                                          it is not a dark override (A8)

    Nested ``@media`` blocks intersect: a rule inside
    ``@media (min-width:320px) { @media (prefers-color-scheme:dark) {…} }``
    reaches dark only.
    """
    base: dict[str, dict] = {}
    alt: dict[str, dict] = {}
    clobber: dict[str, dict] = {}
    neutral: dict[str, dict] = {}
    out = {"base": base, "alt": alt, "clobber": clobber, "neutral": neutral,
           "blocks": [], "malformed": [], "unbalanced": [],
           "untraversed": [], "stray": sheet["top_decls"]}
    base_sel = cfg["base_selector"]
    alt_scheme = cfg["alt_scheme"]
    base_scheme = cfg["base_scheme"]

    def walk(nodes: list, ctx: dict) -> None:
        for node in nodes:
            if node["kind"] == "unbalanced":
                out["unbalanced"].append(node)
                continue
            prelude = node["prelude"]
            if node["kind"] == "at":
                match = re.match(r"@[\w-]+", prelude)
                at = (match.group(0) if match else "@").lower()
                if at == "@media":
                    query = prelude[len(at):].strip()
                    q = query_planes(query)
                    block = {"query": query, "line": node["line"],
                             "schemes": sorted(q["schemes"]),
                             "mentions": q["mentions"],
                             "applies_to_screen": q["applies_to_screen"],
                             "unknown": q["unknown"],
                             "rules": 0, "base_rules": 0, "clobber": 0,
                             "media_children": 0, "decls": 0}
                    if ctx["block"] is not None:
                        ctx["block"]["media_children"] += 1
                    out["blocks"].append(block)
                    nctx = dict(ctx)
                    nctx["schemes"] = ctx["schemes"] & q["schemes"] \
                        if ctx["schemes"] is not None else set(q["schemes"])
                    nctx["mentions"] = ctx["mentions"] or q["mentions"]
                    nctx["applies_to_screen"] = (ctx["applies_to_screen"]
                                                 and q["applies_to_screen"])
                    nctx["query"] = query
                    nctx["block"] = block
                    walk(node["children"], nctx)
                    continue
                if at in UNTRAVERSED_AT:
                    for sub in node["children"]:
                        if sub["kind"] == "rule" and \
                           selector_matches(sub["prelude"], base_sel):
                            out["untraversed"].append(
                                {"line": sub["line"], "at": at,
                                 "selector": sub["prelude"]})
                    walk(node["children"], ctx)
                    continue
                walk(node["children"], ctx)
                continue

            if selector_matches(prelude, base_sel):
                block = ctx["block"]
                if block is not None:
                    block["rules"] += 1
                    block["base_rules"] += 1
                if not ctx["applies_to_screen"]:
                    plane = None
                elif ctx["schemes"] is None:
                    plane = base
                elif not ctx["mentions"]:
                    plane = neutral
                elif alt_scheme in ctx["schemes"] and \
                        base_scheme not in ctx["schemes"]:
                    plane = alt
                elif base_scheme in ctx["schemes"] and \
                        alt_scheme not in ctx["schemes"]:
                    plane = base
                else:
                    plane = clobber
                for decl in node["decls"]:
                    prop, value = _declaration(decl["raw"])
                    if not prop or ":" not in mask_comments(decl["raw"])[0]:
                        out["malformed"].append(
                            {"line": decl["line"], "selector": prelude,
                             "chunk": decl["raw"].strip()[:60]})
                        continue
                    if plane is not None:
                        _record(plane, prop, value, decl["line"], prelude,
                                ctx["query"], decl["offset"], decl["span"])
                        if block is not None:
                            block["decls"] += 1
                            if plane is clobber:
                                block["clobber"] += 1
            walk(node["children"], ctx)

    root = {"schemes": None, "mentions": False, "applies_to_screen": True,
            "query": "", "block": None}
    walk(sheet["nodes"], root)
    return out


# --------------------------------------------------------------------------
# audit
# --------------------------------------------------------------------------
def audit_file(path: str, base_selector: str = DEFAULT_BASE_SELECTOR,
               base_scheme: str = DEFAULT_BASE_SCHEME,
               alt_scheme: str = DEFAULT_ALT_SCHEME,
               invariant_tokens: tuple[str, ...] = DEFAULT_INVARIANT_TOKENS
               ) -> dict:
    """Audit one stylesheet for base/alt token parity."""
    findings: list[dict] = []
    advisories: list[dict] = []
    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw = handle.read()
    except OSError as exc:
        return {"file": path, "findings": [], "advisories": [], "error": str(exc),
                "stats": {}, "tokens": []}

    def add(bucket: list, kind: str, detail: str, line: int = 0,
            token: str = "", selector: str = "") -> None:
        bucket.append({"file": path, "line": line, "token": token,
                       "selector": selector, "kind": kind, "detail": detail})

    sheet = parse_stylesheet(raw)
    cfg = {"base_selector": base_selector, "base_scheme": base_scheme,
           "alt_scheme": alt_scheme}
    planes = collect(sheet, cfg)
    base, alt = planes["base"], planes["alt"]

    # ---- structural blockers -------------------------------------------
    if sheet["unterminated_comment"]:
        add(findings, "comment_unterminated",
            "a /* comment is never closed, so every plane after it is "
            "swallowed", sheet["unterminated_comment"])
    for node in planes["unbalanced"]:
        add(findings, "brace_unbalanced",
            "braces do not balance, so planes cannot be delimited",
            node["line"], selector=node["prelude"])
    for row in planes["malformed"]:
        add(findings, "declaration_malformed",
            f"declaration {row['chunk']!r} has no property name or no colon",
            row["line"], selector=row["selector"])

    # ---- block scope ---------------------------------------------------
    # A block counts as an alt override only when it explicitly mentions
    # prefers-color-scheme and reaches the alt scheme without reaching the
    # base scheme. A scheme-free responsive block is neutral (A8), never an
    # override, so a max-width breakpoint cannot masquerade as a dark theme.
    alt_blocks = []
    for block in planes["blocks"]:
        reaches_alt = block["mentions"] and alt_scheme in block["schemes"]
        if block["unknown"]:
            add(advisories, "scheme_value_unknown",
                "prefers-color-scheme is given a keyword outside light / dark "
                "/ no-preference, so this block cannot be classified",
                block["line"], selector=block["query"])
        if block["base_rules"] and not block["mentions"]:
            add(advisories, "neutral_scope_token",
                "a scheme-free @media block redefines a token on the base "
                "selector, so it overrides the theme value at that breakpoint "
                "in both planes; it is not a theme override",
                block["line"], selector=block["query"])
        if block["mentions"] and not block["base_rules"]:
            add(advisories, "scope_empty",
                "a scheme-gated @media block declares nothing on the base "
                "selector", block["line"], selector=block["query"])
        if not reaches_alt:
            continue
        if not block["applies_to_screen"]:
            add(advisories, "scope_not_screen",
                "alt overrides are gated on a query that never applies to "
                "screen, so they can never take effect",
                block["line"], selector=block["query"])
            continue
        if base_scheme in block["schemes"] and block["clobber"]:
            add(findings, "scope_also_matches_base",
                f"the block carrying alt overrides also reaches "
                f"{base_scheme}, so it clobbers the base plane for users who "
                "never asked for the alt theme",
                block["line"], selector=block["query"])
        if block["rules"] == 0 and not block["media_children"]:
            add(advisories, "scope_selector_mismatch",
                "an alt-reaching block holds rules but none match the base "
                f"selector {base_selector!r}, so it overrides a different "
                "scope than the base plane sets",
                block["line"], selector=block["query"])
        alt_blocks.append(block)

    for row in planes["untraversed"]:
        add(advisories, "wrapper_not_traversed",
            f"a base-selector rule sits inside {row['at']}, whose "
            "conditionality this checker does not evaluate",
            row["line"], selector=row["selector"])

    # ---- invariant tags ------------------------------------------------
    # Local form binds to the ONE declaration chunk the comment claims, not to
    # every declaration sharing its line. A chunk is delimited by `;` in the
    # masked text, so a comment sitting inside a chunk span claims that chunk
    # (`--a: 1; /* @invariant */ --b: 2` claims --b). A comment trailing the
    # terminating `;` claims the chunk that just ended, provided no `{` or `}`
    # intervenes, so a tag can never leak across a rule boundary.
    tagged: dict[str, int] = {}
    spans: list[tuple[int, int, str]] = []
    for plane in (base, alt):
        for name, row in plane.items():
            spans.append((row["offset"], row["offset"] + row["span"], name))
    spans.sort()
    masked = sheet["masked"]
    for line, offset, body in iter_comments(raw):
        hit, tokens = _tag_tokens(body, invariant_tokens)
        if not hit:
            continue
        if tokens:
            for name in tokens:
                tagged.setdefault(name, line)
            continue
        inside = [name for start, end, name in spans if start <= offset < end]
        if inside:
            bound = inside
        else:
            ended = [(end, name) for start, end, name in spans if end <= offset]
            bound = []
            if ended:
                end, name = max(ended)
                if not any(ch in "{}" for ch in masked[end:offset]):
                    bound = [name]
        if not bound:
            add(advisories, "invariant_tag_unbound",
                "a local-form invariant tag claims no custom-property "
                "declaration, so it binds nothing", line)
            continue
        for name in bound:
            tagged.setdefault(name, line)

    for name, line in sorted(tagged.items()):
        if name not in base:
            add(findings, "invariant_tag_unknown",
                f"invariant tag names {name}, which the base plane never "
                "declares", line, token=name)
        if name in alt:
            add(findings, "invariant_tag_redundant",
                f"{name} is tagged invariant but the alt plane overrides it, "
                "so the tag contradicts the stylesheet",
                line, token=name)

    # ---- token parity --------------------------------------------------
    rows: list[dict] = []
    alt_scope_missing = bool(base) and not alt_blocks
    if alt_scope_missing:
        add(findings, "alt_scope_missing",
            f"the base plane declares {len(base)} custom propert"
            f"{'y' if len(base) == 1 else 'ies'} but no @media block reaches "
            f"{alt_scheme} on screen, so the alt theme is never applied",
            0, selector=base_selector)

    for name in sorted(base):
        base_row = base[name]
        alt_row = alt.get(name)
        status = "unpaired"
        if alt_row is None:
            if name in tagged:
                status = "invariant"
            elif not alt_scope_missing:
                add(findings, "token_unpaired",
                    f"{name} is declared on the base plane but no "
                    f"{alt_scheme} override re-declares it and no invariant "
                    "tag claims it", base_row["line"], token=name,
                    selector=base_row["selector"])
        else:
            status = "overridden"
            if alt_row["value"] == base_row["value"]:
                status = "identical"
                add(findings, "override_identical",
                    f"the {alt_scheme} override repeats the base value "
                    f"{base_row['value']!r} verbatim, so it changes nothing",
                    alt_row["line"], token=name,
                    selector=alt_row["selector"])
            elif alt_row["value"].lower() == base_row["value"].lower():
                add(advisories, "override_case_only",
                    "the override differs from the base value only by letter "
                    "case, so it is cosmetic churn",
                    alt_row["line"], token=name,
                    selector=alt_row["selector"])
        if not base_row["value"]:
            add(findings, "empty_token_value",
                f"{name} is written with an empty value on the base plane; "
                "CSS Variables 2.2 makes that a valid empty value, not the "
                "guaranteed-invalid value, so consumers go invalid at "
                "computed-value time instead of falling back",
                base_row["line"], token=name,
                selector=base_row["selector"])
        if alt_row is not None and not alt_row["value"]:
            add(findings, "empty_token_value",
                f"{name} is written with an empty value on the {alt_scheme} "
                "plane; CSS Variables 2.2 makes that a valid empty value, not "
                "the guaranteed-invalid value, so the dark plane is the one "
                "that goes invalid at computed-value time",
                alt_row["line"], token=name, selector=alt_row["selector"])
        rows.append({"token": name, "base": base_row["value"],
                     "alt": alt_row["value"] if alt_row else "",
                     "status": status, "line": base_row["line"]})

    for name in sorted(alt):
        if name in base:
            continue
        alt_row = alt[name]
        add(findings, "alt_only_token",
            f"{name} is declared only in the {alt_scheme} plane; on the base "
            "plane var() substitutes the guaranteed-invalid initial value and "
            "every consuming property goes invalid at computed-value time",
            alt_row["line"], token=name, selector=alt_row["selector"])
        if not alt_row["value"]:
            add(findings, "empty_token_value",
                f"{name} is written with an empty value on the {alt_scheme} "
                "plane; CSS Variables 2.2 makes that a valid empty value, not "
                "the guaranteed-invalid value",
                alt_row["line"], token=name, selector=alt_row["selector"])
        rows.append({"token": name, "base": "", "alt": alt_row["value"],
                     "status": "alt-only", "line": alt_row["line"]})

    rows.sort(key=lambda r: (r["token"], r["line"]))
    stats = {"base_tokens": len(base), "alt_tokens": len(alt),
             "clobber_tokens": len(planes["clobber"]),
             "neutral_tokens": len(planes["neutral"]),
             "media_blocks": len(planes["blocks"]),
             "alt_blocks": len(alt_blocks),
             "invariant_tags": len(tagged)}
    return {"file": path, "findings": findings, "advisories": advisories,
            "stats": stats, "tokens": rows, "error": None}


def audit(paths: list[str], base_selector: str = DEFAULT_BASE_SELECTOR,
          base_scheme: str = DEFAULT_BASE_SCHEME,
          alt_scheme: str = DEFAULT_ALT_SCHEME,
          invariant_tokens: tuple[str, ...] = DEFAULT_INVARIANT_TOKENS
          ) -> dict:
    """Audit every stylesheet in ``paths``."""
    results = [audit_file(p, base_selector, base_scheme, alt_scheme,
                          invariant_tokens) for p in paths]
    findings = [f for r in results for f in r["findings"]]
    advisories = [a for r in results for a in r["advisories"]]
    errors = [{"file": r["file"], "detail": r["error"]}
              for r in results if r["error"]]
    by_kind: dict[str, int] = {}
    for item in findings + advisories:
        by_kind[item["kind"]] = by_kind.get(item["kind"], 0) + 1
    return {
        "schema": SCHEMA,
        "config": {"base_selector": base_selector,
                   "base_scheme": base_scheme,
                   "alt_scheme": alt_scheme,
                   "invariant_tokens": list(invariant_tokens)},
        "files": [{"file": r["file"], **r["stats"]} for r in results],
        "errors": errors,
        "findings": findings,
        "advisories": advisories,
        "tokens": [dict(r, file=f["file"]) for f in results
                   for r in f["tokens"]],
        "by_kind": dict(sorted(by_kind.items())),
        "counts": {"files": len(results), "findings": len(findings),
                   "advisories": len(advisories), "errors": len(errors)},
    }


def render_md(payload: dict) -> str:
    c = payload["counts"]
    cfg = payload["config"]
    out = [
        "# Dark-mode token parity audit",
        "",
        f"- base selector: `{cfg['base_selector']}` · base scheme: "
        f"`{cfg['base_scheme']}` · alt scheme: `{cfg['alt_scheme']}`",
        f"- invariant keywords: "
        + ", ".join(f"`@{k}`" for k in cfg["invariant_tokens"]),
        f"- files: {c['files']}",
        f"- findings: {c['findings']} · advisories: {c['advisories']} · "
        f"read errors: {c['errors']}",
        "",
        "## Findings",
        "",
    ]
    for title, rows in (("Findings", payload["findings"]),
                        ("Advisories", payload["advisories"])):
        if title == "Advisories":
            out += ["", "## Advisories", ""]
        if rows:
            out += ["| file | line | token | kind | detail |",
                    "|---|---|---|---|---|"]
            out += [f"| `{r['file']}` | {r['line']} | "
                    f"{'`' + r['token'] + '`' if r['token'] else ''} | "
                    f"{r['kind']} | {r['detail']} |" for r in rows]
        else:
            out.append("_none_")
    if payload["errors"]:
        out += ["", "## Read errors", ""]
        out += [f"- `{e['file']}`: {e['detail']}" for e in payload["errors"]]
    out += ["", "## Token parity", "",
            "| file | line | token | base | alt | status |",
            "|---|---|---|---|---|---|"]
    if payload["tokens"]:
        for r in payload["tokens"]:
            base = r["base"].replace("|", "\\|") or "—"
            alt = r["alt"].replace("|", "\\|") or "—"
            out.append(f"| `{r['file']}` | {r['line']} | `{r['token']}` | "
                       f"`{base}` | `{alt}` | {r['status']} |")
    else:
        out.append("| — | — | _none_ | — | — | — |")
    out += ["", "## Files", "",
            "| file | base tokens | alt tokens | media blocks | alt blocks | "
            "invariant tags |",
            "|---|---|---|---|---|---|"]
    out += [f"| `{f['file']}` | {f.get('base_tokens', 0)} | "
            f"{f.get('alt_tokens', 0)} | {f.get('media_blocks', 0)} | "
            f"{f.get('alt_blocks', 0)} | {f.get('invariant_tags', 0)} |"
            for f in payload["files"]]
    return "\n".join(out) + "\n"


def _collect(root: str) -> list[str]:
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            if name.lower().endswith(".css"):
                found.append(os.path.join(dirpath, name))
    return found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--root")
    ap.add_argument("--base-selector", default=DEFAULT_BASE_SELECTOR)
    ap.add_argument("--base-scheme", default=DEFAULT_BASE_SCHEME)
    ap.add_argument("--alt-scheme", default=DEFAULT_ALT_SCHEME)
    ap.add_argument("--invariant-token", action="append", default=[])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    for name, value in (("--base-scheme", args.base_scheme),
                        ("--alt-scheme", args.alt_scheme)):
        if value not in SCHEMES:
            print(f"error: {name} must be one of {', '.join(SCHEMES)}",
                  file=sys.stderr)
            return 1
    if args.base_scheme == args.alt_scheme:
        print("error: --base-scheme and --alt-scheme must differ",
              file=sys.stderr)
        return 1

    paths = list(args.file)
    if args.root:
        if not os.path.isdir(args.root):
            print(f"error: root not a directory: {args.root}", file=sys.stderr)
            return 1
        paths += _collect(args.root)
    if not paths:
        print("error: pass --root and/or --file", file=sys.stderr)
        return 1
    for path in paths:
        if not os.path.isfile(path):
            print(f"error: not a file: {path}", file=sys.stderr)
            return 1

    tokens = tuple(args.invariant_token) or DEFAULT_INVARIANT_TOKENS
    payload = audit(paths, args.base_selector, args.base_scheme,
                    args.alt_scheme, tokens)
    if not args.quiet:
        if args.json:
            print(json.dumps(payload, indent=2, sort_keys=True))
        if args.md or not args.json:
            print(render_md(payload), end="")
    if payload["errors"]:
        return 1
    return 2 if payload["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
