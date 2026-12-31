#!/usr/bin/env python3
"""heading_outline_depth_cli.py — W118 heading OUTLINE DEPTH auditor.

Read-only, offline, stdlib-only CLI over local HTML. It answers the depth
questions the two standing heading auditors cannot:

  * what is the outline's shape and deepest level per page,
  * is every level actually REACHABLE from the root (a level used while its
    parent level exists nowhere in the document),
  * which outline entries never reach an assistive-technology user
    (`<template>` / `<noscript>` / `<dialog>` / `hidden` / `aria-hidden` /
    inline `display:none`),
  * whether the ARIA level agrees with the tag level.

WHY THIS IS NOT ANOTHER COPY OF THE SAME LAW
--------------------------------------------
Three standing auditors touch heading levels; none of them expresses depth or
reachability:
  * `scripts/check_a11y_headings.py` (W177) and
    `scripts/check_heading_skip_links.py` (W171) both implement ONE HTML rule —
    adjacency: a heading may not be more than one level deeper than the heading
    immediately before it (`level > prev + 1`). In both, that skip law is gated
    on the page having an `<h1>` first — W177 line 88 `if n_h1 > 0:` (deferring
    to `h1_missing`), W171 line 143 `if h1_count:` — so on a page with no `<h1>`
    the hierarchy is never judged at all. Measured on the live site
    (2026-12-24): W177 reports 2 adjacency skips; both are `h1 -> h3`.
  * `scripts/docs_link_heading_audit.py` (W255) has an analogous `heading_jump`
    law, but it runs over **Markdown ATX headings in the docs tree**, not the
    HTML pages this CLI audits, and it too is adjacency-only (`level > prev+1`).

Those two facts leave three holes this CLI fills, and none of them is
reachable by an adjacency walk:

  1. **Depth.** `h4 -> h5` is adjacency-legal, so W177/W171 stay silent while
     the page quietly outgrows an H1-H4 outline budget. The site has 8 such
     headings on 2 pages today, none of them reported by either auditor.
  2. **Reachability.** `h1, h2, h4, h2, h4` contains no adjacency violation
     after the first jump if an `h3` ever appears, and conversely
     `h1, h3, h2, h4` has `h3 -> h2` (a legal rise) followed by `h2 -> h4`
     (a skip) — but the *structural* question "is level N reachable, i.e.
     does level N-1 exist anywhere in this document?" is a different
     predicate. It fires where adjacency does not, and stays silent where
     adjacency fires but the chain is intact.
  3. **Visibility.** An AT user hears a DIFFERENT outline than the source
     contains. A heading hidden inside a collapsed `<dialog>` or an
     `aria-hidden` region is counted by W177 (its parser has no suppression
     at all), so a hidden `h2` can MASK a real skip, and a hidden `h5` can
     manufacture a depth breach. This CLI evaluates depth on the outline an
     AT user actually gets, and reports the excluded entries as findings.

The HTML "outline algorithm" that once made `<section>`/`<article>` nesting
change a heading's implicit level was removed from the spec in 2022 and was
never implemented by user agents or assistive technology
(<https://developer.mozilla.org/en-US/blog/h1-element-styles/>,
<https://kb.daisy.org/publishing/docs/html/headings.html>). So sectioning
elements are collected for the census only — they are NOT a level source.
`aria-level`, however, does change the exposed level, so it IS honoured
(<https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Attributes/aria-level>).

Deque files the adjacency rule as a BEST PRACTICE, not a WCAG failure
(<https://dequeuniversity.com/rules/axe/4.9/heading-order>): WCAG 1.3.1
requires the presented outline to match the content's structure, it does not
forbid a skipped level by itself. That is why the depth and reachability
laws here are separated into errors (the outline cannot be navigated as
written) and advisories (the outline works, and is about to stop working).

LAWS
----
  E1 outline_depth_exceeds_budget  a heading deeper than --max-depth (4) in
      the AT-visible outline. Fix by flattening, not by renumbering.
  E2 outline_level_unreachable     level N is used while level N-1 is used
      NOWHERE in the document, so the entry has no parent to hang under.
  E3 outline_absent                a full document (has `<html>`) with zero
      outline entries: there is no hierarchy to judge. Reported as an error
      because the page is un-navigable by heading, and disclosed as an
      overlap with W177's `h1_missing`.
  A1 invisible_outline_entry       an entry inside a region AT does not
      expose. Excluded from the visible outline the E-laws run on.
  A2 aria_level_mismatch           `<hN aria-level="M">` with M != N, or
      `role="heading"` with no `aria-level` (level becomes browser-default,
      i.e. uncontrolled).

Exit codes: 0 clean / 1 errors (or advisories with --strict-advisories) /
2 bad invocation or IO fault / 3 SFW law violation (fail-closed: nothing is
written and no report is produced).

Deterministic: findings sorted by (page, line, code); no clocks, no paths
outside --root, no network, no writes unless --md-out/--json-out are given.
SFW fail-closed: page paths and heading text are tokenized against the
banned list; a hit aborts before any output.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/heading-outline-depth/v1"
VERSION = "1.0.0"

DEFAULT_MAX_DEPTH = 4          # the task's stated budget: H1-H4
DEFAULT_ROOT = "site"
EXCLUDED_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv"})

LAWS: Dict[str, str] = {
    "E1": "outline_depth_exceeds_budget",
    "E2": "outline_level_unreachable",
    "E3": "outline_absent",
    "A1": "invisible_outline_entry",
    "A2": "aria_level_mismatch",
}

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})

_WORD_RE = re.compile(r"[a-z]+")
_INT_RE = re.compile(r"^\s*(\d+)\s*$")
_DISPLAY_NONE_RE = re.compile(r"display\s*:\s*none", re.I)
_TAG_LEVEL = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}

# Regions whose contents are not exposed to assistive technology:
#   <template> inert, never rendered;  <noscript> only when scripting is on;
#   <dialog> inert until .show();  <head>/<style>/<script> are not body.
_INERT_TAGS = frozenset({"template", "noscript", "dialog", "head", "style",
                         "script", "svg", "title"})
# Tags that open a sectioning scope. Census only - the spec removed the
# implicit outline, so these NEVER change a heading's level.
_SECTIONING_TAGS = frozenset({"section", "article", "nav", "aside", "main",
                              "header", "footer", "form", "li", "details"})


class SfwViolation(Exception):
    """Raised before any report is produced when a banned token is found."""


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def _int(value: Optional[str]) -> int:
    m = _INT_RE.match(value or "")
    return int(m.group(1)) if m and int(m.group(1)) > 0 else 0


def _md(text: str) -> str:
    """Escape a value for a Markdown table cell."""
    return text.replace("\\", "\\\\").replace("|", "\\|").replace(
        "\n", " ").replace("\r", " ")


def _clip(text: str, n: int = 64) -> str:
    return text if len(text) <= n else text[:n] + "...(+%d)" % (len(text) - n)


# ------------------------------------------------------------------ collector

class OutlineParser(HTMLParser):
    """Collect heading entries WITH the visibility context they sit in.

    W177's parser records (level, line) and throws the rest away. This one
    keeps the ancestor chain, so a heading inside a closed <dialog> or an
    aria-hidden subtree is identifiable, and keeps the ARIA overrides.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: List[Tuple[str, bool]] = []   # (tag, hides_subtree)
        self.entries: List[Dict[str, Any]] = []
        self.sections = 0
        self.has_html = False
        self._cur: Optional[Dict[str, Any]] = None
        self._buf: List[str] = []

    # -- subtree visibility -------------------------------------------------
    @staticmethod
    def _hides(attrs: Dict[str, str]) -> bool:
        if "hidden" in attrs:
            return True
        if attrs.get("aria-hidden", "").strip().lower() == "true":
            return True
        style = attrs.get("style", "")
        return bool(style and _DISPLAY_NONE_RE.search(style))

    def _inherited_hidden(self) -> bool:
        return any(flag for _, flag in self.stack)

    def _inert(self) -> List[str]:
        return [tag for tag, _ in self.stack if tag in _INERT_TAGS]

    # -- parser hooks -------------------------------------------------------
    def handle_starttag(self, tag, attrs) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "html":
            self.has_html = True
        if tag in _SECTIONING_TAGS:
            self.sections += 1
        hides = self._hides(a)
        if tag in _INERT_TAGS or tag in _SECTIONING_TAGS or hides:
            # <html> stays out of the stack: it is the document, not a scope.
            if tag != "html":
                self.stack.append((tag, hides))
        level = _TAG_LEVEL.get(tag)
        role = a.get("role", "").strip().lower()
        aria_level = _int(a.get("aria-level")) if "aria-level" in a else None
        is_heading = level is not None or "heading" in role.split()
        if not is_heading:
            return
        line = self.getpos()[0]
        hit = sfw_scan(a.get("aria-label", ""))
        if hit:
            raise SfwViolation(f"heading@{line}: banned token {hit!r} in aria-label")
        self._cur = {
            "tag": tag, "line": line, "tag_level": level,
            "aria_level": aria_level, "role_heading": "heading" in role,
            "inert": self._inert(), "hidden": hides or self._inherited_hidden(),
            "scope": len(self.stack), "text": "",
        }
        self._buf = []

    def handle_startendtag(self, tag, attrs) -> None:
        # A self-closed heading has no contents; record it, then judge.
        self.handle_starttag(tag, attrs)
        if self._cur is not None and self._cur["tag"] == tag:
            self._finish()

    def handle_data(self, data) -> None:
        if self._cur is not None:
            self._buf.append(data)

    def handle_endtag(self, tag) -> None:
        if self._cur is not None and tag == self._cur["tag"]:
            self._finish()
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def _finish(self) -> None:
        cur = self._cur
        if cur is None:
            return
        text = " ".join("".join(self._buf).split())
        cur["text"] = text
        hit = sfw_scan(text)
        if hit:
            raise SfwViolation(
                f"heading@{cur['line']}: banned token {hit!r} in text")
        # The level an AT user hears: aria-level wins over the tag, and a
        # bare role="heading" has no level at all (browser default).
        cur["level"] = cur["aria_level"] or cur["tag_level"] or 0
        self.entries.append(cur)
        self._cur = None

    def close(self) -> None:
        super().close()
        if self._cur is not None:      # unclosed heading at EOF
            self._cur["text"] = " ".join("".join(self._buf).split())
            self._cur["level"] = self._cur["aria_level"] or \
                self._cur["tag_level"] or 0
            self.entries.append(self._cur)
            self._cur = None


# ------------------------------------------------------------------- judging

def visible_level(entry: Dict[str, Any]) -> int:
    return int(entry["level"] or 0)


def aria_problems(entry: Dict[str, Any]) -> Optional[str]:
    """A2 reason, or None when the ARIA level is consistent/absent."""
    if entry["aria_level"] and entry["tag_level"] and \
            entry["aria_level"] != entry["tag_level"]:
        return (f"<{entry['tag']}> carries aria-level="
                f"\"{entry['aria_level']}\" — AT uses "
                f"level {entry['aria_level']}, source reads "
                f"level {entry['tag_level']}")
    if entry["role_heading"] and not entry["tag_level"] and not \
            entry["aria_level"]:
        return ('role="heading" without aria-level — the exposed level is a '
                'browser default, so the outline depth is uncontrolled')
    if entry["role_heading"] and entry["tag_level"] and not \
            entry["aria_level"]:
        return ('role="heading" on an <hN> is redundant; if aria-level is '
                'added later it silently overrides the tag')
    return None


def judge(rel: str, par: OutlineParser,
          max_depth: int) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """One page -> (findings, census slice). Errors on the VISIBLE outline."""
    findings: List[Dict[str, Any]] = []

    def fire(line: Optional[int], code: str, detail: str) -> None:
        findings.append({"page": rel, "line": line, "code": code,
                         "law": LAWS[code], "detail": detail})

    visible: List[Dict[str, Any]] = []
    levels_vis: List[int] = []
    inert_rows = 0
    aria_rows = 0

    for e in par.entries:
        lv = visible_level(e)
        why = aria_problems(e)
        if why:
            aria_rows += 1
            fire(e["line"], "A2", why)
        if e["inert"] or e["hidden"]:
            inert_rows += 1
            where = ",".join(e["inert"]) if e["inert"] else "hidden/aria-hidden"
            fire(e["line"], "A1",
                 f"h{lv or '?'} \"{_clip(e['text'])}\" sits in {where} — "
                 f"excluded from the AT outline, so it is invisible to "
                 f"heading navigation and cannot anchor a section")
            continue
        visible.append(e)
        if lv:
            levels_vis.append(lv)

    # E3 — a whole document with no outline at all.
    if par.has_html and not visible:
        fire(None, "E3",
             "no AT-visible heading in this document — the page has no "
             "outline to navigate (W177 reports the same page as h1_missing)")
    elif not par.has_html and not par.entries:
        pass   # fragment: judged by the parent template, counted only

    used = set(levels_vis)
    for e in visible:
        lv = visible_level(e)
        if not lv:
            continue
        # E1 — depth budget, on the outline AT actually exposes.
        if lv > max_depth:
            fire(e["line"], "E1",
                 f"h{lv} is deeper than the H1-H{max_depth} outline budget "
                 f"(\"{_clip(e['text'])}\") — flatten the section or merge it "
                 f"into the parent h{max_depth}")
        # E2 — reachability: the parent level exists nowhere in the document.
        if lv - 1 not in used and lv >= 2:
            chain = " -> ".join(f"h{k}" for k in sorted(used))
            fire(e["line"], "E2",
                 f"h{lv} used (\"{_clip(e['text'])}\") while h{lv - 1} "
                 f"appears NOWHERE in this document; levels present: "
                 f"[{chain}] — the entry has no parent to nest under")

    adj = _adjacency(levels_vis)
    cen = {
        "entries_total": len(par.entries),
        "entries_visible": len(visible),
        "entries_inert": inert_rows,
        "entries_aria_bad": aria_rows,
        "sections": par.sections,
        "is_document": par.has_html,
        "max_level": max(levels_vis) if levels_vis else 0,
        "levels": {f"h{k}": sum(1 for x in levels_vis if x == k)
                   for k in sorted(used)},
        # adjacency is W177's law, recomputed here ONLY so the report can
        # publish the parity delta: a count plus the transitions.
        "adjacency_skips": len(adj),
        "adjacency_paths": adj,
    }
    return findings, cen


def _adjacency(levels: List[int]) -> List[str]:
    """W177's law, recomputed here purely to publish the parity delta."""
    if 1 not in levels:
        return []
    out: List[str] = []
    prev = levels[0]
    for lv in levels[1:]:
        if lv > prev + 1:
            out.append(f"h{prev}->h{lv}")
        prev = lv
    return out


# --------------------------------------------------------------------- walk

def collect_files(root: Path, excludes: List[str]) -> List[Path]:
    if not root.is_dir():
        raise NotADirectoryError(f"root is not a directory: {root}")
    out: List[Path] = []
    for p in sorted(root.rglob("*.html")):
        rel = p.relative_to(root)
        if any(part.startswith(".") for part in rel.parts):
            continue
        if any(part in EXCLUDED_DIRS for part in rel.parts):
            continue
        rs = str(rel)
        if any(g and (g in rs or Path(rel.parts[0]).match(g))
               for g in excludes):
            continue
        if p.is_file():
            out.append(p)
    return out


def audit(root: Path, max_depth: int, excludes: List[str],
          limit: int) -> Dict[str, Any]:
    files = collect_files(root, excludes)
    findings: List[Dict[str, Any]] = []
    pages: List[Dict[str, Any]] = []
    census = {
        "files": 0, "documents": 0, "fragment_pages": 0, "pages_with_outline": 0,
        "entries": 0, "entries_visible": 0, "entries_inert": 0,
        "entries_aria_bad": 0, "sections": 0,
        "by_level": {}, "deepest_hist": {}, "pages_without_h1": 0,
        "adjacency_skips": 0, "max_level": 0, "budget": max_depth,
        "errors": 0, "advisories": 0,
    }
    for path in files[:limit] if limit else files:
        rel = str(path.relative_to(root))
        hit = sfw_scan(rel)
        if hit:
            raise SfwViolation(f"{rel}: banned token {hit!r} in page path")
        text = path.read_text(encoding="utf-8", errors="replace")
        par = OutlineParser()
        par.feed(text)
        par.close()
        page_findings, pcen = judge(rel, par, max_depth)
        findings.extend(page_findings)
        census["files"] += 1
        census["entries"] += pcen["entries_total"]
        census["entries_visible"] += pcen["entries_visible"]
        census["entries_inert"] += pcen["entries_inert"]
        census["entries_aria_bad"] += pcen["entries_aria_bad"]
        census["sections"] += pcen["sections"]
        census["adjacency_skips"] += pcen["adjacency_skips"]
        if pcen["is_document"]:
            census["documents"] += 1
        else:
            census["fragment_pages"] += 1
        if pcen["entries_visible"]:
            census["pages_with_outline"] += 1
            census["deepest_hist"][str(pcen["max_level"])] = \
                census["deepest_hist"].get(str(pcen["max_level"]), 0) + 1
            if "h1" not in pcen["levels"]:
                census["pages_without_h1"] += 1
            census["max_level"] = max(census["max_level"], pcen["max_level"])
        for k, n in pcen["levels"].items():
            census["by_level"][k] = census["by_level"].get(k, 0) + n
        codes = sorted({f["code"] for f in page_findings})
        pages.append({"page": rel, "census": pcen, "codes": codes,
                      "error_count": sum(1 for f in page_findings
                                         if f["code"].startswith("E")),
                      "advisory_count": sum(1 for f in page_findings
                                            if f["code"].startswith("A"))})

    findings.sort(key=lambda f: (f["page"], f["line"] or 0, f["code"]))
    err = sum(1 for f in findings if f["code"].startswith("E"))
    adv = len(findings) - err
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    census["errors"] = err
    census["advisories"] = adv
    return {
        "schema": SCHEMA, "version": VERSION, "root": str(root),
        "max_depth": max_depth, "census": census,
        "summary": {"errors": err, "advisories": adv,
                    "by_law": dict(sorted(by_law.items()))},
        "pages": pages,
        "findings": findings,
        "clean": err == 0,
        "clean_strict": err == 0 and adv == 0,
    }


# ----------------------------------------------------------------- reporters

def render_md(rep: Dict[str, Any]) -> str:
    c = rep["census"]
    out: List[str] = []
    out.append(f"# heading outline depth — `{rep['root']}`")
    out.append("")
    out.append(f"Schema `{rep['schema']}` v{rep['version']} · "
               f"{c['files']} html files ({c['fragment_pages']} fragments) · "
               f"{c['entries']} heading entries ({c['entries_visible']} "
               f"AT-visible) · budget H1-H{c['budget']}")
    out.append("")
    out.append("## Outline shape")
    out.append("")
    out.append("| metric | value |")
    out.append("|---|---|")
    out.append(f"| documents / fragments | {c['documents']} / "
               f"{c['fragment_pages']} |")
    out.append(f"| pages with a visible outline | {c['pages_with_outline']} |")
    out.append(f"| pages with no `<h1>` in the outline | "
               f"{c['pages_without_h1']} |")
    out.append(f"| deepest level reached | h{c['max_level']} |")
    out.append(f"| sectioning elements | {c['sections']} |")
    out.append(f"| entries AT cannot see (A1) | {c['entries_inert']} |")
    out.append(f"| entries with bad ARIA level (A2) | "
               f"{c['entries_aria_bad']} |")
    out.append(f"| adjacency skips (W177's law, recomputed) | "
               f"{c['adjacency_skips']} |")
    out.append(f"| errors / advisories | {c['errors']} / {c['advisories']} |")
    out.append("")
    if c["by_level"]:
        out.append("levels in the AT-visible outline: " + ", ".join(
            f"`{k}` x{n}" for k, n in sorted(c["by_level"].items())))
        out.append("")
    if c["deepest_hist"]:
        out.append("per-page deepest level: " + ", ".join(
            f"h{k} x{n}" for k, n in sorted(c["deepest_hist"].items(),
                                            key=lambda kv: int(kv[0]))))
        out.append("")
    out.append("## Findings")
    out.append("")
    if not rep["findings"]:
        out.append("No law fires on this tree.")
    else:
        out.append("| code | law | page | line | what it means |")
        out.append("|---|---|---|---|---|")
        for f in rep["findings"]:
            out.append(f"| {f['code']} | `{f['law']}` | `{_md(f['page'])}` | "
                       f"{f['line'] or '—'} | {_md(f['detail'])} |")
    out.append("")
    out.append("## Per-page outline")
    out.append("")
    out.append("| page | entries | visible | inert | deepest | levels | "
               "E | A |")
    out.append("|---|---|---|---|---|---|---|---|")
    for p in rep["pages"]:
        pc = p["census"]
        if not pc["entries_total"] and not p["error_count"]:
            continue
        levels = " ".join(f"{k}x{v}" for k, v in
                          sorted(pc["levels"].items())) or "—"
        out.append(f"| `{_md(p['page'])}` | {pc['entries_total']} | "
                   f"{pc['entries_visible']} | {pc['entries_inert']} | "
                   f"h{pc['max_level']} | {_md(levels)} | "
                   f"{p['error_count']} | {p['advisory_count']} |")
    out.append("")
    out.append("**Reading the parity line.** `adjacency skips` is W177's "
               "`heading_skip` law recomputed on the AT-visible outline; "
               "E1/E2 are depth and reachability, which an adjacency walk "
               "cannot express. Equal counts mean the two views agree today, "
               "not that the laws are the same.")
    out.append("")
    return "\n".join(out)


def _summary_line(rep: Dict[str, Any]) -> str:
    c = rep["census"]
    return (f"{c['files']} files / {c['entries']} entries "
            f"({c['entries_visible']} visible) / deepest h{c['max_level']} / "
            f"errors={c['errors']} advisories={c['advisories']} "
            f"adjacency={c['adjacency_skips']}")


# ----------------------------------------------------------------------- CLI

def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Read-only heading OUTLINE DEPTH auditor over local HTML: "
                    "depth budget, level reachability, AT-invisible entries "
                    "and aria-level agreement. rc 0 clean / 1 errors "
                    "(advisories with --strict-advisories) / 2 input fault / "
                    "3 SFW violation.")
    ap.add_argument("--root", type=Path, default=Path(DEFAULT_ROOT),
                    help=f"tree to walk (default: {DEFAULT_ROOT})")
    ap.add_argument("--max-depth", type=int, default=DEFAULT_MAX_DEPTH,
                    dest="max_depth",
                    help=f"E1 depth budget (default: {DEFAULT_MAX_DEPTH})")
    ap.add_argument("--exclude", action="append", default=[],
                    help="substring/glob matched against the relative path")
    ap.add_argument("--limit", type=int, default=0,
                    help="audit at most N files (0 = all); for fixtures only")
    ap.add_argument("--json", action="store_true", dest="as_json",
                    help="emit the full report as JSON on stdout")
    ap.add_argument("--md-out", type=Path, default=None, dest="md_out",
                    help="write the Markdown report here")
    ap.add_argument("--json-out", type=Path, default=None, dest="json_out",
                    help="write the JSON report here")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the one-line census on stdout")
    ap.add_argument("--strict-advisories", action="store_true",
                    dest="strict_advisories",
                    help="advisories affect the exit code")
    args = ap.parse_args(argv)

    if args.max_depth < 1 or args.max_depth > 6:
        print("heading_outline_depth_cli: --max-depth must be 1..6",
              file=sys.stderr)
        return 2

    try:
        rep = audit(args.root, args.max_depth, args.exclude, args.limit)
    except (NotADirectoryError, FileNotFoundError) as exc:
        print(f"heading_outline_depth_cli: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"heading_outline_depth_cli: IO fault: {exc}", file=sys.stderr)
        return 2
    except SfwViolation as exc:
        print(f"heading_outline_depth_cli: SFW LAW VIOLATION — report NOT "
              f"produced: {exc}", file=sys.stderr)
        return 3

    if args.md_out is not None:
        args.md_out.parent.mkdir(parents=True, exist_ok=True)
        args.md_out.write_text(render_md(rep), encoding="utf-8")
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(rep, indent=1,
                                           ensure_ascii=False) + "\n",
                                 encoding="utf-8")
    if args.as_json:
        print(json.dumps(rep, indent=1, ensure_ascii=False))
    elif not args.quiet:
        print(render_md(rep), end="")
        print(_summary_line(rep), file=sys.stderr)

    if rep["census"]["errors"]:
        return 1
    if args.strict_advisories and rep["census"]["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
