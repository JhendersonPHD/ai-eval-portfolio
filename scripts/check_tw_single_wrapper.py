#!/usr/bin/env python3
"""mm2 wave 416 — the single-wrapper `.tw` gate (l3-portfolio/tw-single-wrapper/v1).

Commit d3c477ab ("fix(site): single-wrapper .tw tables, never nested") set the
law in prose and in CSS comments; nothing measured it. This gate makes the law
enforceable and adds the mobile half of it:

  N1  error    — a <table> sits inside MORE THAN ONE `.tw` ancestor. A nested
                 double wrapper is the exact regression d3c477ab forbids: the
                 outer .tw owns the scrollport, the inner one never scrolls, so
                 its border, max-height and sticky-top offsets misreport the
                 scroll position and the table reads as unwrapped at 390 px.

  N2  advisory — a table's single `.tw` wrapper sits inside a SECOND distinct
                 scroll container (another wrapper class, or an inline
                 `overflow(-x):auto|scroll`). Two scrollports over one table
                 mean a touch pan can be captured by the outer region and a
                 keyboard Tab into the `.tw` scrolls a box the user cannot see;
                 the note at style.css:439 only documents the inner-`.tw` case.

The scroll-container test is deliberately STRICTER than the sibling gate's:
`check_table_scroll_wrap.py` collects a class token from ANYWHERE in a rule's
selector, so `main table:not(.tw table){overflow-x:auto}` (style.css:1687)
registers `.tw`, `.oc-wrap`, `.ar-scroll` and `.ck-table-wrap` off a NEGATIVE
match. Here only the LAST compound of each comma-part contributes tokens (the
element the declarations actually apply to), and a `:not(...)` argument body is
blanked — otherwise N1/N2 would fire on every wrapped table on the site.

Read-only: never writes site/*, never reads site/page.html, stdlib only.
rc 0 clean | 1 N1 (or N2 with --strict-advisories) | 2 InputLaw | 3 SfwViolation.

CLI: python3 scripts/check_tw_single_wrapper.py [--root site] [--exclude GLOB]
     [--strict-advisories] [--json] [--md-out F] [--json-out F] [--quiet]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

SCHEMA = "l3-portfolio/tw-single-wrapper/v1"
SIBLING = "check_table_scroll_wrap.py"
VOCAB = "check_srcset_width_audit.py"
TW_CLASS = "tw"

ERR_LAWS = ("N1",)
ADV_LAWS = ("N2",)

OVERFLOW_DECL_RE = re.compile(
    r"\boverflow(?:-x|-inline)?\s*:\s*(?:auto|scroll)\b", re.I)
NOT_HEAD_RE = re.compile(r":not\s*\(", re.I)
CLASS_TOKEN_RE = re.compile(r"\.([A-Za-z][A-Za-z0-9_-]*)")
COMBINATOR_SPLIT_RE = re.compile(r"[\s>+~]+")
CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
AT_RULE_HEAD_RE = re.compile(r"@[a-z-]+[^{};]*\{", re.I)
STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style\s*>", re.I | re.S)
LINK_TAG_RE = re.compile(r"<link\b[^>]*>", re.I)
HREF_RE = re.compile(r"""\bhref\s*=\s*["']([^"']+)["']""", re.I)
REL_STYLESHEET_RE = re.compile(r"\brel\s*=\s*[\"']?stylesheet", re.I)
WORD_RE = re.compile(r"[a-z]+")


class InputLaw(Exception):
    """Bad invocation or unreadable corpus — rc 2, fail-closed."""


class SfwViolation(Exception):
    """Banned token in a path or reported string — rc 3, nothing written."""


def _load_named(alias: str, filename: str):
    spec = importlib.util.spec_from_file_location(
        alias, Path(__file__).resolve().parent / filename)
    if spec is None or spec.loader is None:  # pragma: no cover
        raise InputLaw(f"cannot load module {filename}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_sibling():
    """One HTML parser for the whole family: build_tree + walk_html are the
    sibling's, so the two gates can never disagree about what a table is."""
    return _load_named("w416_scroll_sibling", SIBLING)


def _load_vocab():
    """The SFW vocabulary lives in the srcset audit (the sibling imports it
    from there too); a gate must not invent its own list."""
    return _load_named("w416_srcset_vocab", VOCAB)


# ------------------------------------------------- accurate scroll-class set

def blank_not_bodies(sel: str) -> str:
    """Replace every `:not(...)` with spaces, argument included.

    `:is()`/`:where()` arguments are KEPT (they match the element); `:has()`
    arguments carry no class token of their own on this site, and a positive
    `:has(> table)` genuinely styles the element, so it is left alone.
    """
    out = list(sel)
    for m in NOT_HEAD_RE.finditer(sel):
        i = m.end() - 1  # the '('
        depth = 0
        while i < len(sel):
            if sel[i] == "(":
                depth += 1
            elif sel[i] == ")":
                depth -= 1
                if depth == 0:
                    break
            out[i] = " "
            i += 1
        for j in range(m.start(), min(i + 1, len(out))):
            out[j] = " "
    return "".join(out)


def scroll_classes_from_css(css_text: str) -> Set[str]:
    """Class tokens whose rules declare a scrollable overflow.

    `@media`/`@supports`/`@keyframes` heads are stripped first so the rules
    nested inside them are parsed (a naive `}` split otherwise eats the first
    rule of every media block); only the FINAL compound selector of each
    comma-part contributes, and `:not(...)` bodies are blanked.
    """
    out: Set[str] = set()
    css_text = CSS_COMMENT_RE.sub(" ", css_text)
    css_text = AT_RULE_HEAD_RE.sub("", css_text)
    for chunk in css_text.split("}"):
        if "{" not in chunk:
            continue
        selector, _, decls = chunk.partition("{")
        if not OVERFLOW_DECL_RE.search(decls):
            continue
        for part in selector.split(","):
            part = part.strip()
            if not part:
                continue
            last = COMBINATOR_SPLIT_RE.split(part)[-1].strip()
            if not last:
                continue
            for m in CLASS_TOKEN_RE.finditer(blank_not_bodies(last)):
                out.add(m.group(1))
    return out


def page_scroll_classes(page: Path, html_text: str, root: Path,
                        cache: Dict[Path, Set[str]]) -> Set[str]:
    """Union of scroll-container classes from local stylesheets + <style>."""
    classes: Set[str] = set()
    for m in LINK_TAG_RE.finditer(html_text):
        tag = m.group(0)
        if not REL_STYLESHEET_RE.search(tag):
            continue
        href = HREF_RE.search(tag)
        if not href:
            continue
        url = href.group(1)
        if url.startswith(("http://", "https://", "//", "mailto:")):
            continue  # offline: remote CSS cannot be read, never counts
        target = (page.parent / url).resolve()
        if target not in cache:
            text = ""
            try:
                under_root = (root.resolve() in target.parents
                              or target == root.resolve())
            except OSError:
                under_root = False
            if under_root and target.is_file():
                text = target.read_text(encoding="utf-8", errors="replace")
            cache[target] = scroll_classes_from_css(text)
        classes |= cache[target]
    for m in STYLE_BLOCK_RE.finditer(html_text):
        classes |= scroll_classes_from_css(m.group(1))
    return classes


# --------------------------------------------------------------------- judge

def scroll_chain(table, page_classes: Set[str]
                 ) -> List[Tuple[str, str, int, bool, bool]]:
    """Wrapper-carrying ancestors of `table`, nearest-first.

    Each entry is (tag, class-string, line, is_tw, is_scroll). `is_scroll` is
    true when the node declares `overflow(-x):auto|scroll` inline OR carries a
    class a local stylesheet gives a scrollable overflow. `is_tw` is the bare
    class, so N1 holds even when no stylesheet is readable — the class alone is
    the regression d3c477ab forbids.
    """
    out: List[Tuple[str, str, int, bool, bool]] = []
    n = table.parent
    while n is not None and n.tag != "#root":
        cls = n.classes()
        is_tw = TW_CLASS in cls
        is_scroll = (bool(OVERFLOW_DECL_RE.search(n.style()))
                     or bool(cls & page_classes))
        if is_tw or is_scroll:
            out.append((n.tag, " ".join(sorted(cls)), n.line, is_tw,
                        is_scroll))
        n = n.parent
    return out


def judge_table(table, rel: str,
                page_classes: Set[str]) -> Tuple[List[dict], dict]:
    """(findings, census-bumps) for one non-presentation table."""
    facts = {"has_tw": 0, "multi_tw": 0, "nested_scroll": 0}
    if (table.attrs.get("role") or "").lower() in ("presentation", "none"):
        return [], facts
    chain = scroll_chain(table, page_classes)
    tw_nodes = [c for c in chain if c[3]]
    if tw_nodes:
        facts["has_tw"] = 1
    if len(tw_nodes) > 1:
        facts["multi_tw"] = 1
        inner, outer = tw_nodes[0], tw_nodes[-1]
        return [{
            "law": "N1", "page": rel, "line": table.line,
            "detail": (f"table sits inside {len(tw_nodes)} nested `.tw` "
                       f"wrappers (inner <{inner[0]}> line {inner[2]}, outer "
                       f"<{outer[0]}> line {outer[2]}); d3c477ab requires "
                       f"exactly one — the outer owns the scrollport so the "
                       f"inner never scrolls and the table reads as unwrapped "
                       f"at 390 px"),
        }], facts
    if tw_nodes:
        others = [c for c in chain if not c[3] and c[4]]
        if others:
            outer = others[-1]
            facts["nested_scroll"] = 1
            return [{
                "law": "N2", "page": rel, "line": table.line,
                "detail": (f"the single `.tw` wrapper (line "
                           f"{tw_nodes[0][2]}) is itself inside another scroll "
                           f"container <{outer[0]}"
                           + (f" class=\"{outer[1]}\"" if outer[1] else "")
                           + f"> at line {outer[2]}; two scrollports over one "
                             f"table — a touch pan can be captured by the "
                             f"outer region and Tab scrolls a box off-screen, "
                             f"so keep the `.tw` as the only scroll owner"),
            }], facts
    return [], facts


def sfw_guard(text: str, banned: frozenset) -> None:
    for tok in WORD_RE.findall(text.lower()):
        if tok in banned:
            raise SfwViolation(tok)


# ----------------------------------------------------------------------- run

def run(root: Path, excludes: List[str], banned: frozenset) -> dict:
    sibling = _load_sibling()
    files = sibling.walk_html(root, excludes)
    if not files:
        raise InputLaw(f"no *.html under {root}")
    cache: Dict[Path, Set[str]] = {}
    findings: List[dict] = []
    census = {"files_scanned": 0, "tables_total": 0,
              "tables_exempt_presentation": 0, "tables_with_tw": 0,
              "tables_multi_tw": 0, "tables_nested_scrollport": 0,
              "by_law": {}}
    for page in files:
        try:
            html_text = page.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw(f"unreadable {page}: {exc}") from exc
        rel = page.relative_to(root).as_posix()
        sfw_guard(rel, banned)
        census["files_scanned"] += 1
        _, tables = sibling.build_tree(html_text)
        page_classes = page_scroll_classes(page, html_text, root, cache)
        for t in tables:
            census["tables_total"] += 1
            found, facts = judge_table(t, rel, page_classes)
            census["tables_with_tw"] += facts["has_tw"]
            census["tables_multi_tw"] += facts["multi_tw"]
            census["tables_nested_scrollport"] += facts["nested_scroll"]
            if (t.attrs.get("role") or "").lower() in ("presentation", "none"):
                census["tables_exempt_presentation"] += 1
            for f in found:
                sfw_guard(f["detail"], banned)
            findings.extend(found)
    for law in ERR_LAWS + ADV_LAWS:
        n = sum(1 for f in findings if f["law"] == law)
        if n:
            census["by_law"][law] = n
    findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["detail"]))
    return {"schema": SCHEMA, "root": root.as_posix(),
            "knobs": {"tw_class": TW_CLASS, "excludes": sorted(excludes)},
            "census": census, "findings": findings}


def to_md(report: dict) -> str:
    c = report["census"]
    lines = [
        "# Single-wrapper `.tw` audit (`l3-portfolio/tw-single-wrapper/v1`)",
        "",
        f"root `{report['root']}` | wrapper class `."
        f"{report['knobs']['tw_class']}`",
        f"files {c['files_scanned']} | tables {c['tables_total']}"
        f" (`.tw`-wrapped {c['tables_with_tw']},"
        f" double-`.tw` {c['tables_multi_tw']},"
        f" nested scrollport {c['tables_nested_scrollport']},"
        f" presentation-exempt {c['tables_exempt_presentation']})",
        "",
    ]
    if not report["findings"]:
        lines.append("No findings: every wrapped table has exactly one `.tw`"
                     " ancestor, and that `.tw` is its only scroll container.")
    else:
        lines.append("| law | page | line | detail |")
        lines.append("|---|---|---|---|")
        for f in report["findings"]:
            lines.append(f"| {f['law']} | {f['page']} | {f['line']} |"
                         f" {f['detail']} |")
        lines.append("")
        lines.append("N1 = error (nested double `.tw`, d3c477ab); N2 ="
                     " advisory (`.tw` inside a second scroll container)."
                     " Scroll containers come from inline overflow plus local"
                     " stylesheet rules whose FINAL compound selector carries"
                     " the class, with `:not()` bodies blanked. Presentation"
                     " tables exempt; site/page.html never read.")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="single-wrapper .tw table gate (d3c477ab)")
    ap.add_argument("--root", default="site")
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"InputLaw: --root {root} is not a directory", file=sys.stderr)
        return 2
    try:
        banned = _load_vocab().BANNED_SFW_TOKENS
    except (InputLaw, AttributeError) as exc:
        print(f"InputLaw: SFW vocabulary unavailable: {exc}", file=sys.stderr)
        return 2
    try:
        report = run(root, args.exclude, banned)
    except InputLaw as exc:
        print(f"InputLaw: {exc}", file=sys.stderr)
        return 2
    except SfwViolation as tok:
        print(f"SfwViolation: banned token '{tok}' — no artifact written",
              file=sys.stderr)
        return 3

    payload = json.dumps(report, indent=1, sort_keys=True) + "\n"
    md = to_md(report)
    errors = sum(1 for f in report["findings"] if f["law"] in ERR_LAWS)
    advisories = sum(1 for f in report["findings"] if f["law"] in ADV_LAWS)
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
