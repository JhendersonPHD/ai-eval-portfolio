#!/usr/bin/env python3
"""check_scroll_region_naming.py — scrollable-region NAMING audit.

Walks local HTML for scroll wrappers (elements with a horizontal scroll
declaration) that contain a <table>, and judges whether the wrapper is a
NAMED, ROLED region — the second half of the keyboard-scroll fix. Offline,
stdlib-only, deterministic.

WHY THIS TOOL EXISTS (incumbents read before writing; none replaced):
  scripts/check_table_scroll_wrap.py (W199) owns the CONTAINMENT axis:
  unwrapped wide tables (W1), focusability of the wrapper (A1: tabindex),
  overflow-on-table (A2). Its own docstring stops at "wrapper has no
  tabindex" — the recommended fix (rampsight.com/rules scrollable-region-
  `tabindex="0"` + `role="region"` + `aria-label`. No lane tool reads
  role/aria-label ON A WRAPPER; W341/W267 label the TABLE (caption/aria),
  W285 sections, grid-semantics binds headers — all on table elements,
  never the scroll container. Disjoint subject element, disjoint laws.
  Site baseline 2026-12-28: 147 files, 313 table wrappers censused, 0
  R-findings, 25 A1 captioned-only — a regression lock, not a cleanup list.

Findings (move the exit code)
  R1_unnamed_focusable_box   a scroll wrapper containing a table carries
                          tabindex but no role, no aria-label, no resolving
                          aria-labelledby, and its table has no non-empty
                          <caption>: a keyboard user tabs into a scroll box
                          announced as NOTHING.
  R2_region_unnamed       a scroll wrapper declares role="region" or
                          role="group" with no resolvable name (empty
                          aria-label and no resolving aria-labelledby): a
                          nameless landmark pollutes the SR landmarks list.
  R3_labelledby_unresolved  aria-labelledby on a scroll wrapper where EVERY
                          referenced id is absent from the page or resolves
                          only to empty text (W267 T9 covers table tags;
                          this is the wrapper tag).

Advisories (never move the exit code)
  A1_captioned_only       R1-shaped wrapper SAVED by the table caption:
                          named on entry, but the container itself remains
                          unroled — census only.
  A2_wrapper_census       per wrapper: focusable/role/name/table counts.

Measurement laws (observable)
  * Scroll declaration: inline style attribute with
    overflow(-x|-inline)?:(auto|scroll), OR any of the element's class
    tokens named in a CSS rule (inline <style> blocks or the text of a
    LOCAL href named on the page) whose body has the same declaration. CSS
    TEXT grounds the exemption — a class name that merely looks scrolly
    does not (same doctrine as W199).
  * Parsed with html.parser: void/implicit closes handled, script/style
    text can never become markup; attributes case-insensitive, first-wins;
    line numbers from getpos().
  * Only the NEAREST scroll wrapper ancestor of each table is judged.
  * Name resolution: aria-label wins if non-whitespace after strip; else
    aria-labelledby resolves if at least one referenced id exists on the
    page and that element has non-whitespace text (or an img with alt).
  * Deterministic: findings sorted by (law, file, line, detail).

Exit contract: 0 = clean, 2 = findings, 1 = usage/IO error (fail-closed).
Same 0/2/1 family as tools/check_srcset_parity.py (W315).

Stdlib only: argparse, html.parser, json, os, re, sys.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/scroll-region-naming-audit/v1"
TOOL_NAME = "tools/check_scroll_region_naming.py"

FINDING_LAWS = ("R1_unnamed_focusable_box", "R2_region_unnamed",
                "R3_labelledby_unresolved")
ADVISORY_LAWS = ("A1_captioned_only", "A2_wrapper_census")

_SCROLL_RE = re.compile(
    r"overflow(?:-x|-y|-inline|-block)?\s*:\s*(auto|scroll)", re.I)
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
         "link", "meta", "param", "source", "track", "wbr"}
_REF_RE = re.compile(r"\S+")


def _scroll_css_classes(text: str) -> set:
    """Class tokens named in a CSS rule whose body declares scrolling.
    Linear scan (a per-rule [^{}]+ regex backtracks pathologically on
    script-heavy pages)."""
    out = set()
    start = 0
    for m in re.finditer(r"\{", text):
        o = m.start()
        c = text.find("}", o + 1)
        if c < 0:
            break
        if _SCROLL_RE.search(text[o + 1:c]):
            out.update(re.findall(r"\.([A-Za-z_][\w-]*)", text[start:o][-500:]))
        start = c + 1
    return out


class _DocParser(HTMLParser):
    """Element list with parents, id/text census, caption flags."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.stack = []
        self.els = []
        self.ids = {}
        self.text_of = {}
        self._suppress = 0

    def _push(self, tag, attrs, line):
        ad = {}
        for k, v in attrs:
            if k.lower() not in ad:
                ad[k.lower()] = v or ""
        el = {"tag": tag.lower(), "line": line, "attrs": ad,
              "parent": self.stack[-1] if self.stack else None,
              "classes": set((ad.get("class") or "").split())}
        self.els.append(el)
        idx = len(self.els) - 1
        eid = (ad.get("id") or "").strip()
        if eid and eid not in self.ids:
            self.ids[eid] = idx
        self.text_of[idx] = ""
        return idx

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in ("script", "style", "template"):
            self._suppress += 1
        if tag in _VOID:
            self._push(tag, attrs, self.getpos()[0])
            return
        idx = self._push(tag, attrs, self.getpos()[0])
        self.stack.append(idx)

    def handle_startendtag(self, tag, attrs):
        self._push(tag.lower(), attrs, self.getpos()[0])

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in ("script", "style", "template") and self._suppress:
            self._suppress -= 1
        for i in range(len(self.stack) - 1, -1, -1):
            if self.els[self.stack[i]]["tag"] == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        if self._suppress or not self.stack:
            return
        self.text_of[self.stack[-1]] += data


def _wrapper_info(text: str, css_text: str):
    p = _DocParser()
    p.feed(text)
    p.close()
    css_classes = _scroll_css_classes(text + "\n" + css_text)
    wrappers = {}
    for idx, el in enumerate(p.els):
        grounded = bool(_SCROLL_RE.search(el["attrs"].get("style", ""))) \
            or bool(el["classes"] & css_classes)
        if not grounded or el["tag"] in ("script", "style", "html", "head",
                                         "body", "table"):
            continue
        role = (el["attrs"].get("role") or "").strip().lower()
        label = (el["attrs"].get("aria-label") or "").strip()
        refs = _REF_RE.findall((el["attrs"].get("aria-labelledby") or ""))
        resolved = False
        for r in refs:
            if r not in p.ids:
                continue
            tgt = p.els[p.ids[r]]
            if tgt["tag"] == "img":
                resolved = resolved or bool(tgt["attrs"].get("alt", "").strip())
            else:
                resolved = resolved or bool(p.text_of.get(p.ids[r], "").strip())
        wrappers[idx] = {"idx": idx, "line": el["line"], "tag": el["tag"],
                         "role": role, "label": label, "refs": refs,
                         "named": bool(label) or resolved,
                         "resolved": resolved,
                         "focusable": el["attrs"].get("tabindex") is not None,
                         "tables": []}
    for idx, el in enumerate(p.els):
        if el["tag"] != "table":
            continue
        par = el["parent"]
        while par is not None and par not in wrappers:
            par = p.els[par]["parent"]
        captioned = False
        for k, e in enumerate(p.els):
            if e["parent"] == idx and e["tag"] == "caption" \
                    and p.text_of.get(k, "").strip():
                captioned = True
                break
        if par is not None:
            wrappers[par]["tables"].append({"idx": idx, "line": el["line"],
                                            "captioned": captioned})
    return sorted(wrappers.values(), key=lambda w: w["line"])


def audit_file(path: str, extra_css: str = "") -> tuple:
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    findings, advisories = [], []
    for w in _wrapper_info(text, extra_css):
        if not w["tables"]:
            continue
        cap = any(t["captioned"] for t in w["tables"])
        if w["refs"] and not w["named"]:
            findings.append({"law": "R3_labelledby_unresolved",
                             "file": path, "line": w["line"],
                             "detail": f"<{w['tag']}> "
                                       f"role={w['role'] or '-'} "
                                       "aria-labelledby refs "
                                       f"{w['refs']} resolve to no "
                                       "non-empty text"})
        elif not w["named"] and w["role"] in ("region", "group"):
            findings.append({"law": "R2_region_unnamed", "file": path,
                             "line": w["line"],
                             "detail": f"<{w['tag']}> role={w['role']} "
                                       f"wraps {len(w['tables'])} "
                                       "table(s) with no resolvable "
                                       "name"})
        elif w["focusable"] and not w["role"] and not w["named"]:
            if cap:
                advisories.append({"law": "A1_captioned_only", "file": path,
                                   "line": w["line"],
                                   "detail": f"<{w['tag']}> focusable scroll "
                                             "box unroled/unnamed; table "
                                             "caption is the only label"})
            else:
                findings.append({"law": "R1_unnamed_focusable_box",
                                 "file": path, "line": w["line"],
                                 "detail": f"<{w['tag']}> tabindex scroll "
                                           "box around a table has no role, "
                                           "no name, table has no caption"})
        advisories.append({"law": "A2_wrapper_census", "file": path,
                           "line": w["line"],
                           "detail": f"<{w['tag']}> "
                                     f"focusable={w['focusable']} "
                                     f"role={w['role'] or '-'} "
                                     f"named={w['named']} "
                                     f"tables={len(w['tables'])}"})
    return findings, advisories


def collect_paths(files, roots):
    paths = []
    for r in roots:
        if not os.path.isdir(r):
            raise NotADirectoryError(r)
        for dirpath, dirnames, names in os.walk(r):
            dirnames.sort()
            for n in sorted(names):
                if n.endswith(".html"):
                    paths.append(os.path.join(dirpath, n))
    paths.extend(files)
    return sorted(set(paths))


def _page_css(path: str) -> str:
    """Text of LOCAL stylesheet hrefs referenced by the page (best effort)."""
    base = os.path.dirname(path)
    chunks = []
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError:
        return ""
    for m in re.finditer(r"<link\b[^>]*>", text, re.I):
        tag = m.group(0)
        if "stylesheet" not in tag.lower():
            continue
        href = re.search(r"href=[\"']([^\"']+)", tag, re.I)
        if not href:
            continue
        h = href.group(1)
        if h.startswith(("http:", "https:", "//", "data:")):
            continue
        p = os.path.normpath(os.path.join(base, h))
        try:
            with open(p, encoding="utf-8", errors="replace") as fh:
                chunks.append(fh.read())
        except OSError:
            continue
    return "\n".join(chunks)


def audit(paths: list) -> dict:
    findings, advisories = [], []
    for p in paths:
        f, a = audit_file(p, _page_css(p))
        findings.extend(f)
        advisories.extend(a)
    key = lambda x: (x["law"], x["file"], x["line"], x["detail"])
    findings.sort(key=key)
    advisories.sort(key=key)
    return {"schema": SCHEMA, "tool": TOOL_NAME, "files_scanned": len(paths),
            "findings": findings, "advisories": advisories,
            "counts": {"files": len(paths), "findings": len(findings),
                       "advisories": len(advisories)}}


def _esc(s: str) -> str:
    return s.replace("|", "\\|")


def render_md(env: dict, title: str) -> str:
    out = [f"# {title}", "",
           f"`{env['tool']}` — schema `{env['schema']}` — exit contract "
           "0 clean / 2 findings / 1 error", "",
           "## Summary", "",
           f"- Files scanned: {env['counts']['files']}",
           f"- Findings: {env['counts']['findings']} | "
           f"Advisories: {env['counts']['advisories']}",
           f"- Verdict: {'FINDINGS' if env['counts']['findings'] else 'CLEAN'}",
           "", "## Findings", "",
           "| # | File | Line | Law | Detail |", "|---:|---|---:|---|---|"]
    for i, f in enumerate(env["findings"], 1):
        out.append(f"| {i} | {_esc(f['file'])} | {f['line']} | {f['law']} | "
                   f"{_esc(f['detail'])} |")
    if not env["findings"]:
        out.append("| — | — | — | — | none |")
    out += ["", "## Advisories", "",
            "| # | File | Line | Law | Detail |", "|---:|---|---:|---|---|"]
    for i, a in enumerate(env["advisories"], 1):
        out.append(f"| {i} | {_esc(a['file'])} | {a['line']} | {a['law']} | "
                   f"{_esc(a['detail'])} |")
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
        description="Audit scrollable regions around tables for role + "
                    "name (the tabindex half belongs to W199).")
    ap.add_argument("files", nargs="*", help="HTML files to audit")
    ap.add_argument("--root", action="append", default=[],
                    help="directory whose *.html files are audited "
                         "recursively (repeatable)")
    ap.add_argument("--json", action="store_true", help="print the envelope")
    ap.add_argument("--out", metavar="PATH",
                    help="write the Markdown report to PATH (atomic); with "
                         "--json also write <stem>.json")
    ap.add_argument("--quiet", action="store_true", help="suppress the report")
    ap.add_argument("--title", metavar="TEXT", help="report title")
    args = ap.parse_args(argv)
    try:
        paths = collect_paths(args.files, args.root)
    except NotADirectoryError as exc:
        print(f"error: --root is not a directory: {exc}", file=sys.stderr)
        return 1
    if not paths:
        print("error: no input files (pass FILE... or --root DIR)",
              file=sys.stderr)
        return 1
    try:
        env = audit(paths)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    title = args.title or "Scroll Region Naming Audit"
    md = render_md(env, title)
    if args.out:
        _write_atomic(args.out, md)
        if args.json:
            stem = args.out[:-3] if args.out.endswith(".md") else args.out
            _write_atomic(stem + ".json",
                          json.dumps(env, indent=2) + "\n")
    if args.json:
        print(json.dumps(env, indent=2))
    elif not args.quiet:
        print(md)
    return 2 if env["counts"]["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
