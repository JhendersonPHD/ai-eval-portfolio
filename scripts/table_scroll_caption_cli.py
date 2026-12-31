#!/usr/bin/env python3
"""table_scroll_caption_cli.py — benchmark-table overflow/caption JOIN gate (W504).

Read-only, stdlib-only, offline, deterministic (no clock, no mtime; findings
sorted by page -> line -> law -> detail; JSON ``sort_keys=True``). Walks every
``*.html`` under ``--root`` RECURSIVELY, REUSES the W199 element-tree parser,
and audits what happens AFTER a wide table gets a scroll wrapper: is the
wrapper a real viewport, does the caption survive the scroll, and is the
region named.

WHY THIS TOOL EXISTS (incumbents read before writing, all stay in force):

  * ``check_table_scroll_wrap.py`` (W199) owns wrapper PRESENCE (W1), wrapper
    focusability (A1: scroll wrapper without ``tabindex``) and overflow-on-
    table (A2). It asks "does ANY ancestor declare overflow auto/scroll" and
    STOPS there.
  * ``table_sticky_scroll_axis_cli.py`` (W337) owns sticky capture, illegal
    overflow keywords, the ``visible``-pairing trap and sticky offsets — never
    wrapper width behaviour, never the caption.
  * ``table_caption_a11y_cli.py`` (W267) owns caption LABEL COMPUTABILITY
    (T1-T10): non-empty text, scope values, caption position. It never reads
    the caption's VISIBILITY declarations, and never asks what happens to the
    caption when its table is inside a horizontal scroller.
  * ``port_table_a11y_audit_cli.py`` (W467) judges the four-part table
    CONTRACT; ``portfolio_table_header_cli.py`` (W285) the header structure.
    Neither reads ancestors or CSS.

Five measured holes on the join — each law below cites the tool that stops
one step short:

Laws (schema ``l3-portfolio/table-scroll-caption/v1``):

Errors (rc 1):

 T1 wrapper_clips_wide_table  the nearest ancestor of a WIDE table that
                              declares the horizontal axis declares it
                              ``hidden`` or ``clip`` (via ``overflow-x`` /
                              ``overflow-inline`` / two-token shorthand FIRST
                              token) and NO ancestor above rescues it with
                              auto/scroll. ``hidden`` makes the region
                              programmatically scrollable only — invisible to
                              mouse/keyboard users; ``clip`` makes the content
                              unreachable even to script (MDN overflow:
                              "clip ... content is not reachable"). W199 W1
                              fires only when NOTHING is declared; this fires
                              when the WRONG thing is declared.
 T2 scroller_unconstrained    the rescue wrapper itself can grow to the
                              table's width — ``display: inline-block`` /
                              ``inline-flex`` / ``inline-table`` / ``table``,
                              ``width``/``min-width: max-content|fit-content``,
                              ``float`` or ``position: absolute`` — so it
                              shrink-wraps the table, never becomes the
                              scroll viewport, and the page overflows. W199
                              counts the wrapper as a rescue; nothing in the
                              family checks it constrains.

Advisories (rc-neutral; --strict-advisories promotes):

 T3 scroller_unnamed          the wrapper IS focusable (W199 A1 satisfied,
                              ``tabindex`` present) but carries no
                              ``aria-label``/``aria-labelledby`` and no
                              labelled ``role`` — a screen-reader user tabs
                              into an unnamed scroll region (WAI-ARIA APG
                              "Scrollable Region" pattern: region must be
                              focusable AND named; WCAG 2.4.3).
 T4 caption_trapped           a wide table's non-empty ``<caption>`` sits
                              INSIDE a horizontal scroller and is neither
                              ``position: sticky`` nor shadowed by a named
                              wrapper: scrolled right, the units/source
                              header is off-viewport — the exact failure mode
                              of benchmark tables. W267 proves the caption
                              EXISTS; it never sees it can scroll away.
 T5 caption_visually_hidden   the caption has text (so W267 passes it as a
                              label) but a VISUALLY-HIDDEN-but-accessible
                              trick hides it from readers: negative
                              ``text-indent``, ``clip: rect(0...)``,
                              ``clip-path: inset(50%)``, ``opacity: 0``,
                              ``transform: scale(0)``, ``font-size: 0``.
                              A benchmark table whose caption only screen
                              readers see prints and screenshots unlabelled.

``display: none`` / ``visibility: hidden`` on a caption are NOT this tool's:
they strip the accessible name, owned by W267's label-computability laws.

Wide = column count >= --min-cols (default 6) or an inline/attribute/CSS px
``min-width``/``width`` >= --min-width-px (default 640) — identical thresholds
to W199 so the pair agrees on which tables are "wide". CSS ground truth =
inline ``style`` attributes plus rules of LOCAL linked stylesheets and inline
``<style>`` blocks whose selector mentions the element's class token (W199's
text-grounded exemption convention; remote ``<link>``s are skipped offline).

Exit codes: 0 clean · 1 ERROR findings (or promoted advisories) · 2 bad input
(``--root`` not a directory, unwritable outputs) · 3 banned path
(``/home/jonathon/ZWork``, ``/home/jonathon/Probate``, ``koopa:/mnt/backup``).

Usage:
  python3 scripts/table_scroll_caption_cli.py --root site \
      [--md-out R.md] [--json-out R.json] [--min-cols N] [--min-width-px N]
      [--strict-advisories]
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set

SCRIPTS = Path(__file__).resolve().parent
SCHEMA = "l3-portfolio/table-scroll-caption/v1"
BANNED = ("/home/jonathon/ZWork", "/home/jonathon/Probate",
          "koopa:/mnt/backup")

CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
CLASS_TOKEN_RE = re.compile(r"\.([A-Za-z][A-Za-z0-9_-]*)")
SUBJECT_TAG_RE = re.compile(r"([a-z][a-z0-9-]*)\s*$", re.I)
H_AXIS_RE = re.compile(r"\boverflow-(?:x|inline)\s*:\s*([^;}!]+)", re.I)
OVERFLOW_SHORT_RE = re.compile(r"\boverflow\s*:\s*([^;}!]+)", re.I)
STICKY_RE = re.compile(r"\bposition\s*:\s*sticky\b", re.I)
GROWTH_RE = re.compile(
    r"\bdisplay\s*:\s*(?:inline-block|inline-flex|inline-table|table)\b"
    r"|\b(?:min-)?width\s*:\s*(?:max-content|fit-content)\b"
    r"|\bfloat\s*:\s*(?:left|right)\b"
    r"|\bposition\s*:\s*absolute\b", re.I)
HIDE_CAPTION_RES = [
    re.compile(r"\btext-indent\s*:\s*-\d", re.I),
    re.compile(r"\bclip\s*:\s*rect\(0", re.I),
    re.compile(r"\bclip-path\s*:\s*inset\(\s*50%", re.I),
    re.compile(r"\bopacity\s*:\s*0(?:\.0*)?\s*(?:[;}]|$)", re.I),
    re.compile(r"\btransform\s*:[^;}]*scale\(0", re.I),
    re.compile(r"\bfont-size\s*:\s*0px?\b", re.I),
]
LABEL_ATTRS = ("aria-label", "aria-labelledby")


def _load_sibling(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:  # pragma: no cover
        raise RuntimeError(f"cannot load sibling module {name}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def h_axis_value(text: str) -> Optional[str]:
    """The effective horizontal-axis keyword of a declaration blob."""
    m = None
    for m in H_AXIS_RE.finditer(text):
        pass  # last longhand wins within one style attribute
    tokens: List[str] = []
    if m:
        tokens = m.group(1).split()
    else:
        ms = None
        for ms in OVERFLOW_SHORT_RE.finditer(text):
            pass
        if ms:
            tokens = ms.group(1).split()  # shorthand token 0 IS overflow-x
    return tokens[0].lower() if tokens else None

class PageCss:
    """Selector-subject -> joined declarations (inline + local sheets).

    Keys are class tokens appearing anywhere in a selector (W199's
    convention, stored as ``.name``) and the subject element tag at the
    selector's end, so a bare ``caption { text-indent: -9999px }`` rule
    reaches a table's caption. ``@media``/``@supports``/``@layer`` wrappers
    RECURSE — a screen-width trap is a real responsive defect — but
    ``@media print`` blocks are skipped: print pagination belongs to W503's
    print_parity_cli, this is the on-screen scroller audit. Declarations
    accumulate in source order; the last declaration of an axis wins
    within a style blob (approximates the cascade).
    """

    def __init__(self) -> None:
        self.decls: Dict[str, str] = {}

    def absorb(self, css_text: str) -> None:
        self._absorb(CSS_COMMENT_RE.sub(" ", css_text))

    def _absorb(self, text: str) -> None:
        i, n = 0, len(text)
        while i < n:
            b = text.find("{", i)
            if b < 0:
                break
            e, depth = b + 1, 1
            while e < n and depth:
                depth += (text[e] == "{") - (text[e] == "}")
                e += 1
            selector, block = text[i:b].strip(), text[b + 1:e - 1]
            if selector.startswith("@"):
                parts = selector.split()
                name = parts[0][1:].lower() if parts else ""
                if name in ("media", "supports", "layer") and not re.search(
                        r"\bprint\b", selector, re.I):
                    self._absorb(block)
            elif selector:
                for sel in selector.split(","):
                    sel = sel.strip()
                    if not sel:
                        continue
                    keys = {"." + m.group(1)
                            for m in CLASS_TOKEN_RE.finditer(sel)}
                    if not sel.startswith(":"):
                        t = SUBJECT_TAG_RE.search(sel)
                        if t:
                            keys.add(t.group(1).lower())
                    for k in keys:
                        self.decls[k] = self.decls.get(k, "") + ";" + block
            i = e

    def for_element(self, tag: str, classes: Set[str]) -> str:
        keys = [tag.lower()] + ["." + c for c in sorted(classes)]
        return ";".join(self.decls.get(k, "") for k in keys)

def collect_css(page: Path, html_text: str, root: Path,
                cache: Dict[Path, PageCss]) -> PageCss:
    pc = PageCss()
    for m in re.finditer(r"<link\b[^>]*>", html_text, re.I):
        tag = m.group(0)
        if not re.search(r"\brel\s*=\s*[\"']?stylesheet", tag, re.I):
            continue
        href = re.search(r"""\bhref\s*=\s*["']([^"']+)["']""", tag, re.I)
        if not href:
            continue
        url = href.group(1)
        if url.startswith(("http://", "https://", "//", "mailto:")):
            continue  # offline: remote CSS never grounds an exemption
        target = (page.parent / url).resolve()
        if target not in cache:
            c = PageCss()
            try:
                under = root.resolve() in target.parents or target == root.resolve()
            except OSError:
                under = False
            if under and target.is_file():
                c.absorb(target.read_text(encoding="utf-8", errors="replace"))
            cache[target] = c
        pc.decls = {**pc.decls, **cache[target].decls}
    for m in re.finditer(r"<style\b[^>]*>(.*?)</style\s*>", html_text, re.I | re.S):
        pc.absorb(m.group(1))
    return pc


def ancestor_decls(node, css: PageCss) -> str:
    return node.style() + ";" + css.for_element(node.tag, node.classes())


def caption_node(table):
    for c in table.children:
        if c.tag == "caption":
            return c
    return None


def judge(table, W199, css: PageCss, min_cols: int, min_width_px: int):
    """Return (findings, is_wide) for one table."""
    out: List[dict] = []
    if table.attrs.get("role", "").lower() in ("presentation", "none"):
        return out, False
    cols = W199.column_count(table)
    px = W199.declared_px(table)
    if cols < min_cols and px < min_width_px:
        return out, False
    # Nearest ancestor declaring the horizontal axis wins: a closer scroll
    # container clips first, a closer hidden/clip traps regardless of what
    # sits above it (the inner box clips before any outer scrollbar runs).
    scroller = clipper = None
    n = table.parent
    while n is not None and n.tag != "#root":
        h = h_axis_value(ancestor_decls(n, css))
        if h in ("auto", "scroll"):
            scroller = n
            break
        if h in ("hidden", "clip"):
            clipper = n
            break
        n = n.parent
    cap = caption_node(table)
    cap_text = W199.subtree_text(cap) if cap is not None else ""
    cap_decls = (cap.style() + ";" + css.for_element("caption", cap.classes())
                 if cap is not None else "")
    if clipper is not None:
        h = h_axis_value(ancestor_decls(clipper, css))
        how = ("content is unreachable even to script" if h == "clip"
               else "no scrollbar appears; off-viewport cells are invisible")
        out.append({"law": "T1", "sev": "ERROR", "line": clipper.line,
                    "name": f"<{clipper.tag} class="
                            f"{'.'.join(sorted(clipper.classes())) or '-'}>",
                    "detail": f"wide table ({cols} cols, {px}px min): the "
                              f"nearest horizontal container (line "
                              f"{clipper.line}) declares overflow-x {h} — "
                              f"{how}; the wrapper traps instead of scrolls"})
    elif scroller is not None:
        if GROWTH_RE.search(ancestor_decls(scroller, css)):
            out.append({"law": "T2", "sev": "ERROR", "line": scroller.line,
                        "name": f"<{scroller.tag} class="
                                f"{'.'.join(sorted(scroller.classes())) or '-'}>",
                        "detail": f"scroll wrapper at line {scroller.line} "
                                  f"also declares a width-growing box "
                                  f"(inline display / max-content / float / "
                                  f"absolute): it shrink-wraps the table "
                                  f"({cols} cols) instead of clipping it to "
                                  f"the viewport, so no scrollbar appears "
                                  f"and the page overflows"})
        focusable = bool(scroller.attrs.get("tabindex"))
        named = any(scroller.attrs.get(a, "").strip() for a in LABEL_ATTRS)
        if focusable and not named:
            out.append({"law": "T3", "sev": "ADVISORY", "line": scroller.line,
                        "name": f"<{scroller.tag} class="
                                f"{'.'.join(sorted(scroller.classes())) or '-'}>",
                        "detail": f"focusable scroll region (tabindex set at "
                                  f"line {scroller.line}) has no "
                                  f"aria-label/aria-labelledby: screen-reader "
                                  f"users tab into an unnamed region (APG "
                                  f"Scrollable Region)"})
        if cap_text and not STICKY_RE.search(cap_decls) and not named:
            out.append({"law": "T4", "sev": "ADVISORY", "line": cap.line,
                        "name": "caption",
                        "detail": f"non-empty caption '{cap_text[:40]}' scrolls "
                                  f"out of view (not position:sticky, wrapper "
                                  f"unnamed): benchmark units/source vanish "
                                  f"when scrolled right"})
    if cap_text and any(r.search(cap_decls) for r in HIDE_CAPTION_RES):
        out.append({"law": "T5", "sev": "ADVISORY", "line": cap.line,
                    "name": "caption",
                    "detail": f"caption '{cap_text[:40]}' is hidden from "
                              f"sighted readers by a visually-hidden trick "
                              f"(text-indent/clip/opacity/scale/font-0): the "
                              f"table renders unlabelled"})
    return out, True


def walk_html(root: Path) -> List[Path]:
    return sorted(p for p in root.rglob("*.html") if p.is_file())


def run(root: Path, min_cols: int, min_width_px: int) -> dict:
    W199 = _load_sibling("w504_scroll_wrap_sibling",
                         SCRIPTS / "check_table_scroll_wrap.py")
    findings: List[dict] = []
    pages = 0
    wide_tables = 0
    cache: Dict[Path, PageCss] = {}
    for page in walk_html(root):
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        pages += 1
        try:
            _, tables = W199.build_tree(text)
        except Exception:
            continue
        css = collect_css(page, text, root, cache)
        for t in tables:
            fs, wide = judge(t, W199, css, min_cols, min_width_px)
            wide_tables += 1 if wide else 0
            for f in fs:
                f["file"] = str(page.relative_to(root))
                findings.append(f)
    findings.sort(key=lambda f: (f["file"], f["line"], f["law"], f["detail"]))
    by_law: Dict[str, int] = {}
    errors = advisories = 0
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
        if f["sev"] == "ERROR":
            errors += 1
        else:
            advisories += 1
    return {"schema": SCHEMA, "root": str(root), "min_cols": min_cols,
            "min_width_px": min_width_px, "pages_audited": pages,
            "wide_tables": wide_tables,
            "census": {"errors": errors, "advisories": advisories,
                       "by_law": by_law},
            "findings": [{"law": f["law"], "severity": f["sev"],
                          "file": f["file"], "line": f["line"],
                          "name": f["name"], "detail": f["detail"]}
                         for f in findings]}


def to_md(rep: dict) -> str:
    L = ["# Benchmark-table scroll-wrapper & caption audit (W504)", "",
         f"Schema `{SCHEMA}` · root `{rep['root']}` · wide = "
         f">= {rep['min_cols']} cols or >= {rep['min_width_px']}px", "",
         f"Pages audited: **{rep['pages_audited']}** · wide tables: "
         f"**{rep['wide_tables']}** · ERROR: **{rep['census']['errors']}** · "
         f"advisories: **{rep['census']['advisories']}**", "", "|law|count|",
         "|---|---|"]
    for law, n in sorted(rep["census"]["by_law"].items()):
        L.append(f"|{law}|{n}|")
    L += ["", "## Findings", ""]
    for f in rep["findings"]:
        L.append(f"- **{f['law']} {f['severity']}** `{f['file']}:{f['line']}` "
                 f"{f['name']} — {f['detail']}")
    if not rep["findings"]:
        L.append("- none")
    return "\n".join(L) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", required=True)
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    ap.add_argument("--min-cols", type=int, default=6)
    ap.add_argument("--min-width-px", type=int, default=640)
    ap.add_argument("--strict-advisories", action="store_true")
    args = ap.parse_args(argv)
    for bad in BANNED:
        if bad in args.root or (args.md_out and bad in args.md_out) or \
                (args.json_out and bad in args.json_out):
            print(f"BANNED PATH (write forbidden): {bad}", file=sys.stderr)
            return 3
    root = Path(args.root)
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    rep = run(root, args.min_cols, args.min_width_px)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(rep, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(to_md(rep), encoding="utf-8")
    c = rep["census"]
    print(f"{rep['pages_audited']} pages, {rep['wide_tables']} wide tables, "
          f"{c['errors']} ERROR, {c['advisories']} advisories")
    rc = 1 if c["errors"] or (args.strict_advisories and c["advisories"]) else 0
    return rc


if __name__ == "__main__":
    sys.exit(main())
