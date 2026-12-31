#!/usr/bin/env python3
"""check_table_overflow_wrap.py — wide-table CELL-REFLOW gate (W367, 2026-12-26).

Read-only, stdlib-only, offline, deterministic (no clock, no mtime; findings
sorted by page -> line -> law -> detail; JSON with ``sort_keys=True``). Walks
every ``*.html`` under ``--root``, RE-USES the W199 parser/guards instead of a
second copy, and audits the CAUSE of horizontal overflow: the text inside the
cells.

WHY THIS TOOL EXISTS (incumbents read before writing, all stay in force):

  * ``scripts/check_table_scroll_wrap.py`` (W199) owns the CONTAINMENT axis:
    is a wide table inside an ``overflow-x:auto`` ancestor (W1), is that
    wrapper keyboard-focusable (A1), is the declaration on the table itself
    (A2). It never reads ``white-space``, ``overflow-wrap``, ``word-break`` or
    ``text-overflow``, so it cannot see WHY the table is wider than the
    viewport, and it will happily pass a wrapper whose cells still clip text
    away.
  * ``check_table_a11y.py`` (W341) is a regex presence gate for
    caption/scope/labelledby. ``table_caption_a11y_cli.py`` (W267) judges
    labelling quality. ``portfolio_table_header_cli.py`` (W285) and
    ``check_table_grid_semantics_cli.py`` judge in-table structure.
    ``html_table_*_audit_cli.py`` judge caption/scope. None reads how cell
    text presents. ``check_md_tables.py`` is Markdown source, not HTML.
  * grep ``nowrap|overflow-wrap|word-break`` across ``tools/`` + ``scripts/``
    hits PAGE BUILDERS (``build_*.py`` emit such styles), never an auditor.
    Three real failure modes ship unguarded:
      - ``white-space: nowrap`` on a wide table with no scroll container
        makes the PAGE scroll horizontally: WCAG 1.4.10 Reflow (AA) fails at
        320 CSS px / 400% zoom. The reflow exception for two-dimensional
        content presumes the content is "designed to scroll horizontally",
        i.e. it needs the wrapper — nowrap is legitimate only inside one.
      - a long unbreakable run (url, commit sha, model id, snake_case key)
        sets the column's min-content width. ``overflow-wrap: break-word``
        is specified NOT to affect intrinsic sizes; only ``anywhere`` or
        ``word-break: break-all`` shrink the box, so the popular
        "we added break-word" fix still overflows at 320 px.
      - ``text-overflow: ellipsis`` on a clipped box removes the complete
        value from the rendered text; without a ``title`` (or expanded
        affordance) it is unreachable.

Grounding (live URLs, fetched 2026-12-26 through search_hub; cache-reused):
  https://developer.mozilla.org/en-US/docs/Web/CSS/overflow-wrap
      "applies to text, setting whether the browser should insert line breaks
       within an otherwise unbreakable string to prevent text from
       overflowing its line box"; ``break-word`` does not change intrinsic
       sizes, ``anywhere`` does; ``word-wrap`` is the legacy alias.
  https://developer.mozilla.org/en-US/docs/Web/CSS/white-space
      ``nowrap`` and ``pre`` suppress wrapping; ``pre-line``/``pre-wrap``
      still wrap; ``text-wrap`` carries ``stable``/``balanced``/``nowrap``.
  https://www.w3.org/WAI/WCAG22/Understanding/reflow.html
      320 CSS px (vertical) at 400% zoom; tabular data passes by
      "presenting the table in its own scrollable container".

Laws (schema ``l3-portfolio/table-overflow-wrap/v1``):

Errors (rc 1):

 E1 nowrap_without_scroll_container
                              a cell of a WIDE table (W199's definition:
                              max colspan sum >= --min-cols, or an inline
                              ``width``/``min-width`` px >= --min-width-px)
                              resolves to a non-wrapping text mode
                              (``white-space:nowrap``/``pre``, or
                              ``text-wrap(-mode): nowrap``) and no ancestor
                              declares a horizontal scroll. Without a
                              container the whole page gains a horizontal
                              scrollbar. Cells rescued by a real wrapper are
                              CENSUSED under ``nowrap_inside_wrapper``, not
                              judged (W199 owns the wrapper's quality).
 E2 ellipsis_clips_value_no_title
                              a cell resolves to ``text-overflow:ellipsis``
                              while the same cell clips its box
                              (``overflow(-x)`` = ``hidden``/``clip``) and has
                              no ``title`` attribute: the full value exists
                              nowhere the user can reach.

Advisories (rc-neutral; --strict-advisories promotes to rc 1):

 A1 unbreakable_run_no_break_rule
                              a wrapping cell contains an unbreakable run of
                              >= --min-token characters and NOTHING in scope
                              declares an in-word break rule. That run fixes
                              the column's min-content width, so the table
                              cannot fit 320 px even inside a scroller.
 A2 unbreakable_run_break_word_only
                              same run, but the only rule in scope is
                              ``overflow-wrap: break-word`` (or the legacy
                              ``word-wrap`` spelling): correct for the painted
                              line box, wrong for min-content, so the
                              intrinsic width is unchanged. The narrow fix is
                              ``overflow-wrap: anywhere`` /
                              ``word-break: break-all``.

Break opportunities are deliberately conservative: a run breaks only at
whitespace, ``-``, ``/``, zero-width space, an explicit ``<wbr>``/``<br>``, or
a child element boundary. Dots and underscores are NOT soft-wrap points for
typical browser line-breaking, so ``eval_suite_v3.long.name.json`` counts as
one long run.

Deliberately NOT owned, with the owner named: wrapper presence/quality (W199
W1/A1/A2 — read here only as a rescue condition), caption/scope/label
semantics (W341, W267), header/section structure (W285), duplicate ids
(W280), grid semantics. ``role="presentation"``/``none`` tables are EXEMPT
from every law but censused under ``tables_exempt_presentation``.

CSS model (documented limits, tuned to fail toward silence, not noise):
  * Rules come from ``<style>`` blocks and stylesheets linked with a relative
    ``href`` resolving under ``--root``, in document order (links then inline
    blocks, the usual build output). Remote CSS is never fetched — offline,
    and it never exempts (same law as W199).
  * Only the properties this tool reads survive parsing; a rule's SUBJECT is
    its last simple selector and ancestor parts match the element's parent
    chain loosely (all combinators treated as descendant). Pseudo-classes and
    pseudo-elements are ignored; ``[attr]`` presence is honoured, its value is
    not. An unparseable selector matches nothing.
  * ``white-space``, ``overflow-wrap``/``word-wrap``, ``word-break``,
    ``text-wrap``/``text-wrap-mode`` are inherited: the deepest chain element
    declaring one supplies the value. ``text-overflow`` and ``overflow*`` are
    not inherited: only the element's own declarations count. Inline ``style``
    beats any rule; among rules, last declaration wins. ``!important`` is
    stripped, not ranked. ``@media``/``@supports`` conditions are ignored —
    their inner rules apply unconditionally, so a break rule that exists only
    inside a mobile media query reads as a rescue. That is a deliberate
    false-negative axis, the same one W199 takes for scroll classes.

Input law (rc 2, fail-closed, nothing written): the W199/W341 siblings missing
(no silent second parser); root missing or not a directory; zero ``*.html``
under root; ``--min-cols``/``--min-width-px``/``--min-token`` < 1; an HTML
file that cannot be read.

SFW law (rc 3, fail-closed, aborts BEFORE any artifact is written): every page
path and every judged detail string is tokenized against
``BANNED_SFW_TOKENS`` imported from ``scripts/check_srcset_width_audit.py`` —
no second copy in the lane.

Usage:
    check_table_overflow_wrap.py [--root DIR] [--exclude GLOB]...
        [--min-cols N] [--min-width-px N] [--min-token N]
        [--strict-advisories] [--json] [--md-out FILE] [--json-out FILE]
        [--quiet]

Verification (W367):
    python3 tools/check_table_overflow_wrap.py --root site --json
    python3 -m pytest tools/test_check_table_overflow_wrap.py -q --noconftest
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

HERE = Path(__file__).resolve().parent
REPO = HERE.parent                                  # ai-eval-portfolio/
SCRIPTS = REPO / "scripts"
SCHEMA = "l3-portfolio/table-overflow-wrap/v1"


def _load(name: str, path: Path):
    if not path.is_file():
        raise SystemExit(f"InputLaw: missing sibling {path}")
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:  # pragma: no cover
        raise SystemExit(f"InputLaw: cannot load sibling {path.name}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


try:  # one parser, one SFW vocabulary: the W199 gate is the shared substrate
    W199 = _load("w367_scroll_wrap_sibling", SCRIPTS / "check_table_scroll_wrap.py")
    SRCSET = _load("w367_srcset_sibling", SCRIPTS / "check_srcset_width_audit.py")
except SystemExit as exc:                            # pragma: no cover
    print(str(exc), file=sys.stderr)
    raise SystemExit(2)

Node = W199.Node
InputLaw = W199.InputLaw
SfwViolation = W199.SfwViolation
BANNED_SFW_TOKENS = SRCSET.BANNED_SFW_TOKENS

# -------------------------------------------------------------------- vocab

# values that suppress soft wrapping. Tokens, not substrings: pre-line and
# pre-wrap DO wrap, so they must not match (MDN white-space).
NOWS_VALUE_RE = re.compile(r"^(?:nowrap|nowrap\s+\S+|\S+\s+nowrap)$", re.I)
# word-break: break-all / anywhere (and break-spaces) reduce min-content;
# overflow-wrap: break-word explicitly does NOT (MDN overflow-wrap).
MIN_CONTENT_BREAK_RE = re.compile(r"^(?:anywhere|break-all|break-spaces)$", re.I)
LAST_RESORT_BREAK_RE = re.compile(r"^break-word$", re.I)
SCROLL_DECL_RE = W199.OVERFLOW_DECL_RE              # overflow(-x|-inline): auto|scroll
CLIP_DECL_RE = re.compile(
    r"\boverflow(?:-(?:x|inline))?\s*:\s*(?:hidden|clip)\b", re.I)
DECL_SPLIT_RE = re.compile(r";")
PROP_VAL_RE = re.compile(r"^\s*([A-Za-z-]+)\s*:\s*([^;{}]+?)\s*$")
RULE_BODY_RE = re.compile(r"([^{}]+)\{([^{}]*)\}", re.S)
SIMPLE_SPLIT_RE = re.compile(r"[\s>+~]+")
SIMPLE_PART_RE = re.compile(
    r"^(?P<tag>[A-Za-z][A-Za-z0-9-]*)?"
    r"(?P<rest>(?:[.#[][^{}()]*|:[A-Za-z-]+(?:\([^()]*\))?)*)$")
SIMPLE_ATOM_RE = re.compile(r"\.([A-Za-z_][\w-]*)|#([A-Za-z_][\w-]*)|"
                            r"\[([A-Za-z_][\w-]*)|(:[A-Za-z-]+(?:\([^()]*\))?)")
RUN_RE = re.compile(r"[^\s<>\"]{4,}")
RUN_SPLIT_RE = re.compile(r"[\s\-/\u200b\u2060]+")
RUN_TRIM = ".,;:!?)]}'\"`*_<>|/\\\"{}[]="
EXPLICIT_BREAK_RE = re.compile(r"<(?:wbr|br)>", re.I)
HARD_SEP = "\x00"

WRAP_PROPS = ("white-space", "text-wrap", "text-wrap-mode")
BREAK_PROPS = ("overflow-wrap", "word-wrap", "word-break")
BOX_PROPS = ("text-overflow", "overflow", "overflow-x", "overflow-inline")
INHERITED = frozenset(WRAP_PROPS + BREAK_PROPS)
INTEREST = frozenset(WRAP_PROPS + BREAK_PROPS + BOX_PROPS)


# ---------------------------------------------------------------- CSS rules

def rules_from_css(css_text: str) -> List[Tuple[List[str], Dict[str, str]]]:
    """Innermost (subject-selector-list, {prop: value}) pairs, source order.

    Comments stripped with the sibling regex; at-rules are not selectors, so
    their bodies are harvested unconditionally (documented FN axis).
    """
    css_text = W199.CSS_COMMENT_RE.sub(" ", css_text)
    out: List[Tuple[List[str], Dict[str, str]]] = []
    for selector, decls in RULE_BODY_RE.findall(css_text):
        selector = selector.strip()
        if selector.startswith("@") or not decls.strip():
            continue
        props: Dict[str, str] = {}
        for piece in DECL_SPLIT_RE.split(decls):
            m = PROP_VAL_RE.match(piece)
            if not m:
                continue
            prop = m.group(1).lower()
            if prop not in INTEREST:
                continue
            val = re.sub(r"\s*!important\b", "", m.group(2).strip(),
                         flags=re.I).lower().strip()
            props[prop] = val
        if props:
            out.append(([s.strip() for s in selector.split(",") if s.strip()],
                        props))
    return out


def page_css_rules(page: Path, html_text: str, root: Path,
                   cache: Dict[Path, List[Tuple[List[str], Dict[str, str]]]]
                   ) -> List[Tuple[List[str], Dict[str, str]]]:
    """Relative linked sheets, then inline <style> blocks (document order)."""
    rules: List[Tuple[List[str], Dict[str, str]]] = []
    root_abs = root.resolve()
    for m in re.finditer(r"<link\b[^>]*>", html_text, re.I):
        tag = m.group(0)
        if not re.search(r"\brel\s*=\s*[\"']?stylesheet", tag, re.I):
            continue
        href = re.search(r"""\bhref\s*=\s*["']([^"']+)["']""", tag, re.I)
        if not href:
            continue
        url = href.group(1)
        if url.startswith(("http://", "https://", "//", "mailto:", "data:")):
            continue          # offline: remote CSS cannot be read, never frees
        target = (page.parent / url).resolve()
        if target not in cache:
            text = ""
            try:
                inside = target == root_abs or root_abs in target.parents
            except OSError:
                inside = False
            if inside and target.is_file():
                text = target.read_text(encoding="utf-8", errors="replace")
            cache[target] = rules_from_css(text)
        rules.extend(cache[target])
    for m in re.finditer(r"<style\b[^>]*>(.*?)</style\s*>", html_text,
                         re.I | re.S):
        rules.extend(rules_from_css(m.group(1)))
    return rules


# -------------------------------------------------------- selector matching

def simple_parts(sel: str):
    """(tag, classes, ids, attrs) of one simple selector; None tag if absent."""
    sel = sel.strip()
    if sel in ("", "*"):
        return None, set(), set(), set()
    m = SIMPLE_PART_RE.match(sel)
    if m is None:                     # exotic: match NOTHING, never everything
        return None, set(), set(), {"\x00"}
    atom_groups = SIMPLE_ATOM_RE.findall(m.group("rest") or "")
    return ((m.group("tag") or "").lower() or None,
            {g[0] for g in atom_groups if g[0]},
            {g[1] for g in atom_groups if g[1]},
            {g[2] for g in atom_groups if g[2]})


def matches_simple(node: Node, parsed) -> bool:
    tag, classes, ids, attrs = parsed
    if tag and node.tag != tag:
        return False
    if not classes <= node.classes():
        return False
    if ids and node.attrs.get("id", "") not in ids:
        return False
    return all(a in node.attrs for a in attrs)


def applies(node: Node, chain: Sequence[Node], selector: str) -> bool:
    """True when `selector` (one of a comma list) matches `node` as subject."""
    parts = [p for p in SIMPLE_SPLIT_RE.split(selector.strip()) if p]
    if not parts or not matches_simple(node, simple_parts(parts[-1])):
        return False
    parsed_anc = [simple_parts(p) for p in reversed(parts[:-1])]
    idx = chain.index(node) - 1
    for parsed in parsed_anc:
        while idx >= 0 and not matches_simple(chain[idx], parsed):
            idx -= 1
        if idx < 0:
            return False
        idx -= 1
    return True


def node_chain(node: Node) -> List[Node]:
    """Root-most-first element chain ending at `node` (sentinel dropped)."""
    chain: List[Node] = []
    cur: Optional[Node] = node
    while cur is not None and cur.tag != "#root":
        chain.append(cur)
        cur = cur.parent
    chain.reverse()
    return chain


def effective_style(node: Node, chain: Sequence[Node],
                    rules: Iterable[Tuple[List[str], Dict[str, str]]],
                    props: Iterable[str]) -> Dict[str, str]:
    """Resolved values for `props` on `node` (see the CSS model above)."""
    want = frozenset(props)
    resolved: Dict[str, str] = {}
    deepest: Dict[str, int] = {}
    for selectors, props_map in rules:
        vals = {k: v for k, v in props_map.items() if k in want}
        if not vals:
            continue
        for pos in range(len(chain) - 1, -1, -1):
            anc = chain[pos]
            if not any(applies(anc, chain[:pos + 1], s) for s in selectors):
                continue
            for key, val in vals.items():
                inherited = key in INHERITED
                if inherited and pos < deepest.get(key, -1):
                    continue      # deeper element already answered it
                if not inherited and pos != len(chain) - 1:
                    continue          # not inherited: own declaration only
                resolved[key] = val
                deepest[key] = pos
            break                     # deepest subject wins for this rule
    for piece in DECL_SPLIT_RE.split(node.attrs.get("style", "")):
        m = PROP_VAL_RE.match(piece)
        if m and m.group(1).lower() in want:
            resolved[m.group(1).lower()] = re.sub(
                r"\s*!important\b", "", m.group(2).strip(), flags=re.I).lower()
    return resolved


def text_nowrap(eff: Dict[str, str]) -> bool:
    """True when the resolved text mode forbids soft wrapping."""
    for prop in WRAP_PROPS:
        val = eff.get(prop, "")
        if val and NOWS_VALUE_RE.match(val):
            return True
    return False


def scroll_ancestor(node: Node,
                    rules: Sequence[Tuple[List[str], Dict[str, str]]]) -> bool:
    """Any ancestor (or the table itself) declares horizontal scrolling."""
    chain = node_chain(node)
    for anc in chain[:-1]:
        anc_chain = chain[:chain.index(anc) + 1]
        eff = effective_style(anc, anc_chain, rules,
                              ("overflow", "overflow-x", "overflow-inline"))
        if SCROLL_DECL_RE.search(anc.attrs.get("style", "")):
            return True
        if any(re.search(r"\b(auto|scroll)\b", eff.get(p, ""))
               for p in ("overflow", "overflow-x", "overflow-inline")):
            return True
    return False


# ----------------------------------------------------------- cell text runs

def run_stream(cell: Node) -> str:
    """Cell text with element boundaries visible as hard separators."""
    parts: List[str] = []

    def walk(n: Node) -> None:
        parts.extend(n.text)
        for c in n.children:
            parts.append(f"<{c.tag}>")
            walk(c)

    walk(cell)
    return "".join(parts)


def longest_run(cell: Node) -> str:
    """Longest stretch with no soft-wrap opportunity."""
    best = ""
    for chunk in EXPLICIT_BREAK_RE.split(run_stream(cell)):
        for cand in RUN_RE.findall(chunk):
            for seg in RUN_SPLIT_RE.split(cand):
                seg = seg.strip(RUN_TRIM)
                if len(seg) > len(best):
                    best = seg
    return best


def break_rule_in_scope(eff: Dict[str, str]) -> str:
    """"min" / "last" / "" for intrinsic-safe / min-content-blind / no rule."""
    for prop in ("word-break", "overflow-wrap", "word-wrap"):
        val = eff.get(prop, "")
        if not val:
            continue
        if MIN_CONTENT_BREAK_RE.match(val):
            return "min"
        if LAST_RESORT_BREAK_RE.match(val):
            return "last"
    return ""


# --------------------------------------------------------------------- laws

def judge_cell(cell: Node, page: Path, wide: bool, min_token: int,
               rules: Sequence[Tuple[List[str], Dict[str, str]]]) -> List[dict]:
    if not wide:
        return []
    chain = node_chain(cell)
    eff = effective_style(cell, chain, rules, INTEREST)
    findings: List[dict] = []
    nowrap = text_nowrap(eff)

    if nowrap and not scroll_ancestor(cell, rules):
        mode = " ".join(eff.get(p, "") for p in WRAP_PROPS if eff.get(p)).strip()
        findings.append({
            "law": "E1", "page": str(page), "line": cell.line,
            "detail": (f"wide-table cell resolves to {mode or 'nowrap'} with no "
                       f"overflow-x:auto/scroll ancestor: the page itself gains "
                       f"a horizontal scrollbar, so WCAG 1.4.10 reflow at 320px "
                       f"fails"),
        })

    style = cell.attrs.get("style", "")
    if (re.search(r"\btext-overflow\s*:\s*ellipsis\b", style, re.I)
            or eff.get("text-overflow", "") == "ellipsis"):
        clips = bool(CLIP_DECL_RE.search(style)) or any(
            re.search(r"\b(hidden|clip)\b", eff.get(p, ""))
            for p in ("overflow", "overflow-x", "overflow-inline"))
        if clips and "title" not in cell.attrs:
            findings.append({
                "law": "E2", "page": str(page), "line": cell.line,
                "detail": ("text-overflow:ellipsis on a clipped cell with no "
                           "title attribute: the truncated value is unreachable "
                           "(MDN: with ellipsis the text is clipped)"),
            })

    if nowrap:
        return findings      # E1/E2 describe it; no break rule can wrap here
    run = longest_run(cell)
    if len(run) < min_token:
        return findings
    scope = break_rule_in_scope(eff)
    if scope == "min":
        return findings      # anywhere / break-all actually shrinks min-content
    law = "A2" if scope == "last" else "A1"
    why = ("only overflow-wrap:break-word (or word-wrap) is in scope, which "
           "leaves min-content width unchanged" if law == "A2"
           else "no overflow-wrap/word-break rule is in scope")
    findings.append({
        "law": law, "page": str(page), "line": cell.line,
        "detail": (f"unbreakable run {run[:40]!r} ({len(run)} chars) sets the "
                   f"column min-content width; {why} -> the table cannot fit "
                   f"320px even inside a scroller (overflow-wrap:anywhere or "
                   f"word-break:break-all is the intrinsic fix)"),
    })
    return findings


# ----------------------------------------------------------------------- run

def walk_html(root: Path, excludes: List[str]) -> List[Path]:
    """The W199 walk: sorted, and site/page.html never read."""
    return W199.walk_html(root, excludes)


def sfw_guard(text: str) -> None:
    W199.sfw_guard(text, BANNED_SFW_TOKENS)


def judge_table(table: Node, page: Path, min_cols: int, min_width_px: int,
                min_token: int, rules: Sequence[Tuple[List[str], Dict[str, str]]]):
    """(findings, wide?, nowrap-inside-wrapper count) or (None, 0, 0) exempt."""
    if table.attrs.get("role", "").lower() in ("presentation", "none"):
        return None, 0, 0
    cols = W199.column_count(table)
    px = W199.declared_px(table)
    wide = cols >= min_cols or px >= min_width_px
    findings: List[dict] = []
    rescued = 0
    for cell in W199.collect_cells(table):
        for f in judge_cell(cell, page, wide, min_token, rules):
            sfw_guard(f["detail"])
            findings.append(f)
        if wide and text_nowrap(effective_style(
                cell, node_chain(cell), rules, WRAP_PROPS)) \
                and scroll_ancestor(cell, rules):
            rescued += 1
    return findings, (1 if wide else 0), rescued


def run(root: Path, min_cols: int, min_width_px: int, min_token: int,
        excludes: List[str]) -> dict:
    files = walk_html(root, excludes)
    if not files:
        raise InputLaw(f"no *.html under {root}")
    cache: Dict[Path, List[Tuple[List[str], Dict[str, str]]]] = {}
    findings: List[dict] = []
    census = {"files_scanned": 0, "tables_total": 0, "tables_wide": 0,
              "tables_exempt_presentation": 0, "cells_scanned": 0,
              "nowrap_cells": 0, "ellipsis_cells": 0, "long_run_cells": 0,
              "nowrap_inside_wrapper": 0, "by_law": {}}
    for page in files:
        try:
            html_text = page.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw(f"unreadable {page}: {exc}") from exc
        census["files_scanned"] += 1
        sfw_guard(str(page.relative_to(root)))
        rules = page_css_rules(page, html_text, root, cache)
        _, tables = W199.build_tree(html_text)
        for table in tables:
            census["tables_total"] += 1
            found, wide, rescued = judge_table(
                table, page, min_cols, min_width_px, min_token, rules)
            if found is None:
                census["tables_exempt_presentation"] += 1
                continue
            census["tables_wide"] += wide
            census["nowrap_inside_wrapper"] += rescued
            census["cells_scanned"] += len(W199.collect_cells(table))
            census["nowrap_cells"] += sum(1 for f in found if f["law"] == "E1")
            census["ellipsis_cells"] += sum(1 for f in found if f["law"] == "E2")
            census["long_run_cells"] += sum(1 for f in found
                                            if f["law"] in ("A1", "A2"))
            findings.extend(found)
    for law in ("E1", "E2", "A1", "A2"):
        n = sum(1 for f in findings if f["law"] == law)
        if n:
            census["by_law"][law] = n
    findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["detail"]))
    return {"schema": SCHEMA, "root": root.as_posix(),
            "knobs": {"min_cols": min_cols, "min_width_px": min_width_px,
                      "min_token": min_token,
                      "excludes": sorted(excludes)},
            "census": census, "findings": findings}


def to_md(report: dict) -> str:
    c = report["census"]
    k = report["knobs"]
    lines = [
        "# Table overflow-wrap / cell-reflow audit "
        "(`l3-portfolio/table-overflow-wrap/v1`)",
        "",
        f"root `{report['root']}` | knobs min_cols={k['min_cols']} "
        f"min_width_px={k['min_width_px']} min_token={k['min_token']}",
        f"files {c['files_scanned']} | tables {c['tables_total']} (wide "
        f"{c['tables_wide']}, presentation-exempt "
        f"{c['tables_exempt_presentation']}) | cells {c['cells_scanned']} "
        f"(nowrap-unwrapped {c['nowrap_cells']}, ellipsis-clipped "
        f"{c['ellipsis_cells']}, long runs {c['long_run_cells']}, nowrap in a "
        f"wrapper {c['nowrap_inside_wrapper']})",
        "",
    ]
    if not report["findings"]:
        lines.append("No findings: wide-table cells wrap, break or scroll safely.")
    else:
        lines.append("| law | page | line | detail |")
        lines.append("|---|---|---|---|")
        for f in report["findings"]:
            lines.append(f"| {f['law']} | {f['page']} | {f['line']} "
                         f"| {f['detail'].replace('|', chr(92) + '|')} |")
        lines.append("")
        lines.append("E1/E2 are errors (nowrap with no scroll container; "
                     "ellipsis clipping a value with no title). A1/A2 are "
                     "advisories (unbreakable run with no break rule in scope / "
                     "break-word only, which leaves min-content untouched). "
                     "Wrapper presence and quality is W199's axis and is not "
                     "re-judged here; site/page.html is never read.")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="wide-table cell-reflow / overflow-wrap gate")
    ap.add_argument("--root", default="site")
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--min-cols", type=int, default=6)
    ap.add_argument("--min-width-px", type=int, default=640)
    ap.add_argument("--min-token", type=int, default=24)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if args.min_cols < 1 or args.min_width_px < 1 or args.min_token < 1:
        print("InputLaw: --min-cols, --min-width-px and --min-token must be >= 1",
              file=sys.stderr)
        return 2
    root = Path(args.root)
    if not root.is_dir():
        print(f"InputLaw: --root {root} is not a directory", file=sys.stderr)
        return 2
    try:
        report = run(root, args.min_cols, args.min_width_px, args.min_token,
                     args.exclude)
    except InputLaw as exc:
        print(f"InputLaw: {exc}", file=sys.stderr)
        return 2
    except SfwViolation as tok:
        print(f"SfwViolation: banned token '{tok}' - no artifact written",
              file=sys.stderr)
        return 3

    payload = json.dumps(report, indent=1, sort_keys=True) + "\n"
    md = to_md(report)
    errors = sum(1 for f in report["findings"] if f["law"] in ("E1", "E2"))
    advisories = sum(1 for f in report["findings"] if f["law"] in ("A1", "A2"))
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(payload, encoding="utf-8")
    if args.json:
        sys.stdout.write(payload)
    elif not args.quiet:
        sys.stdout.write(md)
    if errors:
        return 1
    if advisories and args.strict_advisories:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
