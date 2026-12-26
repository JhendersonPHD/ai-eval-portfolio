#!/usr/bin/env python3
"""portfolio_heading_lvl_cli.py — heading NAME-semantics auditor (HTML -> MD/JSON).

W382 (mm4_ci_portfolio / neon_1_ci_portfolio, 2026-12-26). Pure stdlib,
deterministic, NO CLOCK. Schema ``l3-portfolio/heading-name-semantics/v1``.

WHY THIS TOOL EXISTS (sibling delta, verified by reading every shipped
heading tool before designing a law):

The directive asked for "skipped heading levels and duplicate H1 tags".
Both are owned FOUR TIMES OVER:

  * ``scripts/check_a11y_headings.py`` (W177) — ``heading_skip`` +
    ``h1_missing`` / ``h1_multiple`` + landmark counts.
  * ``tools/check_heading_skip_order.py`` (W368) — G1 visible-chain
    ``level_skip``, G2 empty/discernible-name, A1 hidden exclusion. Already
    models ``aria-hidden`` / ``hidden`` / ``display:none`` breaking the
    chain, and ``hgroup`` can never match.
  * ``scripts/page_h1_uniqueness_cli.py`` (W121) — E1 ``missing_h1``,
    E2 ``multiple_h1``, A1-A5 (hidden / template / svg / whitespace-only /
    fragment). This one already reasons about ``<template>`` and ``<svg>``
    inertness.
  * ``ops/qa/check_heading_order.py`` (W346) + ``tools/heading_outline.py``
    (W348) O1/O2 — the same two laws again, regex and synthetic.
  * ``tools/check_heading_hierarchy.py`` (W369) — MARKDOWN corpus, MD001.
  * ``scripts/check_heading_jump_report.py`` (W335) — corpus jump PAIRS,
    parity-tested against W177.
  * ``scripts/heading_outline_depth_cli.py`` (W118) — depth budget,
    unreachable levels, ``aria-level`` vs tag mismatch.

Live site: 2085 headings over 146 pages, 0 skip defects reported by the
standing tools, h1-per-page distribution {0:4, 1:140, 2:1, 3:1} — already
owned by E1/E2. Re-emitting either would be a fifth duplicate.

What NO shipped tool reads is the heading's NAME as a semantic unit:

  F1 duplicate_heading_text     the same heading text repeated on ONE page
                                at the SAME level. The outline a screen
                                reader announces lists N identical entries
                                and the user cannot tell which section they
                                are jumping to. No tool owns heading TEXT
                                duplication: ``check_heading_id_anchors.py``
                                (W341) owns ANCHOR collisions (ids), and
                                ``page_h1_uniqueness_cli.py`` owns element
                                COUNT, not text.
  F2 title_h1_disjoint          the document ``<title>`` shares ZERO content
                                tokens with the page's first ``<h1>``. The
                                title is what the tab, history, search
                                result and screen-reader page announcement
                                use; when it names nothing the h1 names, the
                                two disagree about what the page is.
                                ``check_og_card_lengths.py`` (W365) owns
                                ``og:title``/``twitter:title`` CAPS and
                                ``og:title`` vs ``<title>`` byte equality,
                                and explicitly lists ``<title>`` as
                                ``A3 surface_unjudged_no_cap`` — the
                                element's relationship to the h1 is unjudged.

ADVISORIES (rc-neutral)
  B1 duplicate_heading_text_cross_level   same text at DIFFERENT levels.
                                          Not an ambiguity: the level
                                          distinguishes the entries.
  B2 title_h1_partial                     title covers some but <50% of the
                                          h1's content tokens. Directional
                                          weakness, not disagreement.
  B3 duplicate_heading_text_hidden        a duplicate group where fewer than
                                          two members are in the a11y tree
                                          (``hidden`` / ``aria-hidden`` /
                                          inline ``display:none``). The
                                          defect is the outline a screen
                                          reader announces, so a hidden copy
                                          neither creates nor excuses it:
                                          one visible + one hidden member
                                          is clean, two visible + one hidden
                                          is still an F1 (with the hidden
                                          member reported here).
  B4 duplicate_group_distinguished_by_id  F1 pair whose members carry
                                          DIFFERENT ``id`` values: a deep
                                          link still resolves to exactly one
                                          section, which weakens the finding.

BOUNDARY / OWNERSHIP
  * Skipped levels, missing/multiple h1, empty headings, anchor collisions,
    depth budget and ``aria-level`` mismatches are NEVER findings here. They
    appear only as census counters (``h1_count``, ``headings_total``) so the
    overlap stays auditable.
  * ``<title>`` is read from the FIRST ``<title>`` start tag. A second
    ``<title>`` is counted in ``title_elements`` but not compared — the
    duplicate-title axis belongs to no one here.
  * ``<script>`` / ``<style>`` bodies are CDATA to ``html.parser``, and
    ``<template>`` / ``<svg>`` subtrees are inert for outline purposes, so a
    heading inside any of them is never counted. Comments emit no start-tag
    events.
  * Heading text is the element's text content with character references
    resolved (``convert_charrefs=True``), whitespace-normalized, casefolded
    for comparison. ``img[alt]`` inside a heading contributes its alt text,
    because that is what the accessible name resolves to.
  * A heading left open at EOF is still judged (flushed), matching
    ``page_h1_uniqueness_cli.py``.

rc CONTRACT
  0 clean (findings empty; advisories rc-neutral)
  1 one or more findings
  2 collection problem (missing path, or a root that matched zero pages)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from fnmatch import fnmatch
from html.parser import HTMLParser
from pathlib import Path

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/heading-name-semantics/v1"

DEFAULT_MIN_TOKEN = 3
DEFAULT_PARTIAL = 0.5

LAWS = {
    "F1": ("duplicate_heading_text",
           "the same heading text appears more than once on one page at the "
           "same level — the announced outline lists identical entries and "
           "cannot say which section a jump lands in"),
    "F2": ("title_h1_disjoint",
           "the document <title> shares no content token with the page's "
           "first <h1> — the tab/search result and the page heading "
           "disagree about what the page is"),
}

ADVISORIES = {
    "B1": ("duplicate_heading_text_cross_level",
           "same heading text at different levels (the level distinguishes "
           "the entries, so this is not an ambiguity)"),
    "B2": ("title_h1_partial",
           "the title covers some but under --partial of the h1's content "
           "tokens — directional weakness, not disagreement"),
    "B3": ("duplicate_heading_text_hidden",
           "a duplicate group with fewer than two members in the "
           "accessibility tree, or a hidden member of an already-ambiguous "
           "group"),
    "B4": ("duplicate_group_distinguished_by_id",
           "an F1 pair whose members carry different ids, so a deep link "
           "still resolves to exactly one section"),
}

LAW_ORDER = ("F1", "F2", "B1", "B2", "B3", "B4")

_HEADING_TAGS = frozenset(("h1", "h2", "h3", "h4", "h5", "h6"))
_INERT_TAGS = frozenset(("script", "style", "template", "svg", "noscript"))
_VOID_TAGS = frozenset((
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
))

_TOKEN_RX = re.compile(r"[a-z0-9]+")
_WS_RX = re.compile(r"\s+")
_ZERO_WIDTH_RX = re.compile("[\u200b-\u200d\ufeff\u2060]")

STOPWORDS = frozenset("""
a an and are as at be by for from has have how in into is it its of on or
our out over per that the this to via vs was were what when where which who
why will with you your their not but all can
""".split())


def normalize(value: str) -> str:
    """Collapse whitespace, drop zero-width chars, strip."""
    return _WS_RX.sub(" ", _ZERO_WIDTH_RX.sub("", value or "")).strip()


def fold(value: str) -> str:
    """Casefolded normalized form — the duplicate-grouping key."""
    return normalize(value).casefold()


def lemma(word: str) -> str:
    """Collapse regular inflection so "harness" and "harnesses" share a token.

    Deliberately shallow and deterministic: plural ``-s`` / ``-es`` / ``-ies``,
    progressive ``-ing`` and past ``-ed``, each guarded by a length floor so
    nothing collapses into a fragment shorter than ``--min-token``. No stemming
    dictionary and no prefix matching — prefix tricks would merge unrelated
    words ("one"/"only") and silently suppress a real F2, the worse failure for
    a lint.
    """
    w = word
    if len(w) >= 5 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) >= 5 and w.endswith("es"):
        w = w[:-2]
    elif len(w) >= 4 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        w = w[:-1]
    if len(w) >= 6 and w.endswith("ing"):
        w = w[:-3]
        if len(w) >= 4 and w[-1] == w[-2]:
            w = w[:-1]
    elif len(w) >= 5 and w.endswith("ed"):
        w = w[:-1] if w.endswith("eed") else w[:-2]
    return w


def tokens(value: str, min_token: int = DEFAULT_MIN_TOKEN) -> frozenset[str]:
    """Content tokens plus their lemmas; stopwords/short tokens dropped.

    Both the surface form and the stem go into the set, so an over-aggressive
    stem can never hide a shared word: ``harnesses`` matches ``harness``, and a
    word the rules mangle ("phases" -> "phas") still matches its own surface
    form. The error direction is therefore always toward FEWER F2 findings,
    never toward false ones.
    """
    out: set[str] = set()
    for raw in _TOKEN_RX.findall(fold(value)):
        if len(raw) < min_token or raw in STOPWORDS:
            continue
        out.add(raw)
        stem = lemma(raw)
        if len(stem) >= min_token:
            out.add(stem)
    return frozenset(out)


def is_hidden(attrs: dict[str, str]) -> bool:
    """Hidden from the accessibility tree: ``hidden`` (boolean), an
    ``aria-hidden="true"`` ancestor, or inline ``display:none``."""
    if "hidden" in attrs and (attrs["hidden"] or "").strip().lower() != "false":
        return True
    if (attrs.get("aria-hidden") or "").strip().lower() == "true":
        return True
    style = (attrs.get("style") or "").replace(" ", "").lower()
    return "display:none" in style


class Heading:
    """One ``<hN>`` element with its resolved name."""

    __slots__ = ("rel", "line", "level", "text", "id", "hidden")

    def __init__(self, rel: str, line: int, level: int, text: str,
                 hid: str, hidden: bool):
        self.rel = rel
        self.line = line
        self.level = level
        self.text = text
        self.id = hid
        self.hidden = hidden

    @property
    def key(self) -> str:
        return fold(self.text)


class _Outline(HTMLParser):
    """Collects headings and the document title from one page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.headings: list[Heading] = []
        self.title_parts: list[str] = []
        self.title_elements = 0
        self._in_title = False
        self._open: dict | None = None
        # One entry per open non-void element: (tag, hidden). Counters are
        # NOT enough — an unclosed <div hidden> would otherwise mark every
        # later heading hidden for the rest of the document, and a stray
        # </div> would under-count. Depth is derived from this stack.
        self._stack: list[tuple[str, bool]] = []

    def _depth(self, tags: frozenset[str]) -> int:
        return sum(1 for t, _ in self._stack if t in tags)

    def handle_starttag(self, tag, attrs):
        at = {k.lower(): (v if v is not None else "") for k, v in attrs}
        inert = self._depth(_INERT_TAGS) > 0
        # A <title> inside <svg> is the SVG accessible-name element, not the
        # document title, so it must never be compared against the h1.
        if tag == "title" and not inert:
            self.title_elements += 1
            if self.title_elements == 1:
                self._in_title = True
        if tag in _HEADING_TAGS and not inert:
            if self._open is not None:
                self._flush()
            self._open = {
                "level": int(tag[1]),
                "line": self.getpos()[0],
                "text": [],
                "id": at.get("id", ""),
                "hidden": (any(h for _, h in self._stack)
                           or is_hidden(at)),
            }
        elif tag == "img" and self._open is not None and not inert:
            alt = at.get("alt")
            if alt:  # alt="" is decorative and names nothing
                self._open["text"].append(alt)
        if tag not in _VOID_TAGS:
            self._stack.append((tag, is_hidden(at)))

    def handle_startendtag(self, tag, attrs):
        at = {k.lower(): (v if v is not None else "") for k, v in attrs}
        if tag == "img" and self._open is not None \
                and self._depth(_INERT_TAGS) == 0:
            alt = at.get("alt")
            if alt:
                self._open["text"].append(alt)

    def handle_endtag(self, tag):
        if tag in _HEADING_TAGS and self._open is not None \
                and self._open["level"] == int(tag[1]):
            self._flush()
        if tag == "title":
            self._in_title = False
        # Unwind to the matching open element, mirroring how browsers
        # recover from an unclosed tag; a stray end tag with no match pops
        # nothing.
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i][0] == tag:
                del self._stack[i:]
                break

    def handle_data(self, data):
        inert = self._depth(_INERT_TAGS) > 0
        if self._in_title and not inert:
            self.title_parts.append(data)
        if self._open is not None and not inert:
            self._open["text"].append(data)

    def _flush(self) -> None:
        o = self._open
        if o is None:
            return
        self.headings.append(Heading("", o["line"], o["level"],
                                     normalize("".join(o["text"])),
                                     o["id"], o["hidden"]))
        self._open = None

    def finish(self) -> None:
        self._flush()


def parse_page(rel: str, text: str) -> tuple[list[Heading], str, int, str]:
    """``(headings, title, title_elements, abort_reason)``.

    Lenient about bad MARKUP, strict about bugs. ``html.parser`` raises only
    ``AssertionError``/``ValueError`` on malformed declarations, so those two
    are caught and reported through ``abort_reason`` — the rest of the page is
    simply not parsed. ANY other exception is a defect in this module and
    propagates: swallowing it here would silently truncate every page at its
    first text node, which is exactly how a lost ``__init__`` attribute once
    hid behind a ``pages_readable`` count that still looked healthy.
    """
    parser = _Outline()
    abort = ""
    try:
        parser.feed(text)
        parser.close()
    except (AssertionError, ValueError) as exc:  # malformed declaration
        abort = f"{type(exc).__name__}: {exc}"
    parser.finish()
    for h in parser.headings:
        h.rel = rel
    return (parser.headings, normalize("".join(parser.title_parts)),
            parser.title_elements, abort)


def _row(law: str, rel: str, line: int, detail: str) -> dict:
    return {"law": law, "file": rel, "line": line, "detail": detail}


def _clip(value: str, width: int = 44) -> str:
    v = normalize(value)
    return v if len(v) <= width else v[:width - 1] + "…"


def audit_page(rel: str, text: str,
               min_token: int = DEFAULT_MIN_TOKEN,
               partial: float = DEFAULT_PARTIAL
               ) -> tuple[list[dict], list[dict], dict]:
    """F1/F2 + B1-B4 + census for one page."""
    headings, title, title_elements, abort = parse_page(rel, text)
    findings: list[dict] = []
    advisories: list[dict] = []
    census = {
        "headings_total": len(headings),
        "headings_empty": 0,
        "headings_hidden": 0,
        "h1_count": 0,
        "title_elements": title_elements,
        "title_empty": 0,
        "title_h1_compared": 0,
        "duplicate_text_groups": 0,
        # A non-zero count means a page was parsed only as far as a malformed
        # declaration; its headings below that point were never seen. Silence
        # here would let a truncated parse look like a clean page.
        "pages_parse_aborted": 1 if abort else 0,
    }

    groups: dict[str, list[Heading]] = {}
    for h in headings:
        if h.level == 1:
            census["h1_count"] += 1
        if h.hidden:
            census["headings_hidden"] += 1
        if not h.text:
            census["headings_empty"] += 1
            continue
        groups.setdefault(h.key, []).append(h)

    for key, members in sorted(groups.items()):
        if len(members) < 2:
            continue
        census["duplicate_text_groups"] += 1
        levels = sorted({m.level for m in members})
        ordered = sorted(members, key=lambda x: x.line)
        visible = [m for m in ordered if not m.hidden]
        hidden_count = len(ordered) - len(visible)

        if len(levels) > 1:
            for m in ordered[1:]:
                advisories.append(_row(
                    "B1", rel, m.line,
                    f"heading text repeats at a different level "
                    f"(levels {levels}) — the level distinguishes the "
                    f"entries ({_clip(m.text)})"))
            continue

        # The defect is the outline a screen reader ANNOUNCES, so only visible
        # members can create it. One hidden copy is enough to leave the page
        # clean; two visible copies plus a hidden one is still ambiguous and
        # must stay a finding, with the hidden member reported alongside.
        if len(visible) < 2:
            for m in visible:
                advisories.append(_row(
                    "B3", rel, m.line,
                    f"duplicate heading text where only {len(visible)} of "
                    f"{len(ordered)} same-level copies is in the "
                    f"accessibility tree, so the announced outline lists it "
                    f"once ({_clip(m.text)})"))
            continue

        ids = sorted({m.id for m in visible if m.id})
        for m in visible[1:]:
            findings.append(_row(
                "F1", rel, m.line,
                f"heading text is identical to the h{levels[0]} at line "
                f"{visible[0].line} ({len(visible)} same-level copies in the "
                f"accessibility tree) — the announced outline cannot say "
                f"which section a jump lands in ({_clip(m.text)})"))
        if hidden_count:
            for m in ordered:
                if m.hidden:
                    advisories.append(_row(
                        "B3", rel, m.line,
                        f"a further copy of an already-ambiguous heading is "
                        f"hidden from the accessibility tree, so it is not "
                        f"counted toward the finding ({_clip(m.text)})"))
        if len(ids) > 1:
            advisories.append(_row(
                "B4", rel, visible[-1].line,
                f"the {len(visible)} copies carry {len(ids)} different ids, "
                f"so a deep link still resolves to exactly one section"))

    # ---- F2 / B2: document title vs first h1 ---------------------------
    if not title:
        if title_elements:
            census["title_empty"] = 1
    else:
        h1s = [h for h in headings if h.level == 1 and h.text]
        if h1s:
            first = h1s[0]
            t_tok = tokens(title, min_token)
            h_tok = tokens(first.text, min_token)
            if t_tok and h_tok:
                census["title_h1_compared"] = 1
                shared = t_tok & h_tok
                if not shared:
                    findings.append(_row(
                        "F2", rel, first.line,
                        f"the <title> shares no content token with the "
                        f"page's first h1 — title {_clip(title, 36)!r} vs "
                        f"h1 {_clip(first.text, 36)!r}"))
                elif len(shared) / len(h_tok) < partial:
                    advisories.append(_row(
                        "B2", rel, first.line,
                        f"the <title> covers {len(shared)}/{len(h_tok)} of "
                        f"the h1's content tokens (< --partial {partial})"))
    return findings, advisories, census


def collect_pages(roots: list[str], pattern: str,
                  excludes: list[str]) -> tuple[list[Path], list[str]]:
    out: list[Path] = []
    errors: list[str] = []
    pats = [pattern] if pattern != "*.html" else ["*.html", "*.htm"]
    seen: set[Path] = set()
    cwd = Path.cwd()

    for root in roots:
        rp = Path(root)
        if not rp.exists():
            errors.append(f"no such path: {root}")
            continue
        if rp.is_file():
            cands = [rp]
        else:
            cands = []
            for pat in pats:
                cands.extend(sorted(rp.rglob(pat)))
            if not cands:
                errors.append(f"no pages matching {pattern} under: {root}")
        for cand in sorted(set(cands), key=str):
            if cand in seen or not cand.is_file():
                continue
            try:
                parts = (cand.relative_to(cwd).parts
                         if cand.is_relative_to(cwd) else cand.parts)
            except ValueError:
                parts = cand.parts
            if any(fnmatch(part, g) for part in parts for g in excludes):
                continue
            seen.add(cand)
            out.append(cand)
    return out, errors


def merge(findings: list[dict], advisories: list[dict], census: dict,
          collected: int, readable: int, errors: list[str]) -> dict:
    findings = sorted(findings, key=lambda r: (r["file"], r["line"],
                                               r["law"], r["detail"]))
    advisories = sorted(advisories, key=lambda r: (r["file"], r["line"],
                                                   r["law"], r["detail"]))
    counts = {code: sum(1 for r in findings + advisories if r["law"] == code)
              for code in LAW_ORDER}
    return {
        "schema": SCHEMA,
        "tool": "portfolio_heading_lvl_cli",
        "version": VERSION,
        "pages_collected": collected,
        "pages_readable": readable,
        "input_errors": list(errors),
        "census": census,
        "law_counts": counts,
        "findings": findings,
        "advisories": advisories,
    }


def audit_text(rel: str, text: str,
               min_token: int = DEFAULT_MIN_TOKEN,
               partial: float = DEFAULT_PARTIAL) -> dict:
    findings, advisories, census = audit_page(rel, text, min_token, partial)
    return merge(findings, advisories, census, collected=1, readable=1,
                 errors=[])


def audit_paths(roots: list[str], pattern: str = "*.html",
                excludes: list[str] | None = None,
                min_token: int = DEFAULT_MIN_TOKEN,
                partial: float = DEFAULT_PARTIAL) -> dict:
    excludes = excludes or []
    paths, errors = collect_pages(roots, pattern, excludes)
    findings: list[dict] = []
    advisories: list[dict] = []
    census: dict[str, int] = {}
    readable = 0

    for path in paths:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            errors.append(f"unreadable {path}: {exc.strerror or exc}")
            continue
        readable += 1
        try:
            rel = str(path.relative_to(Path.cwd()))
        except ValueError:
            rel = str(path)
        page_f, page_a, page_c = audit_page(rel, text, min_token, partial)
        findings.extend(page_f)
        advisories.extend(page_a)
        for k, v in page_c.items():
            census[k] = census.get(k, 0) + v
    return merge(findings, advisories, census, collected=len(paths),
                 readable=readable, errors=errors)


def compute_rc(report: dict, strict_advisories: bool = False) -> int:
    if not report["pages_readable"]:
        return 2
    if report["findings"]:
        return 1
    if strict_advisories and report["advisories"]:
        return 1
    return 0


def _table(rows: list[dict], limit: int) -> list[str]:
    out = ["", "| law | file | line | detail |", "| --- | --- | --- | --- |"]
    for r in rows[:limit]:
        out.append(f"| `{r['law']}` | `{r['file']}` | {r['line']} | "
                   f"{r['detail']} |")
    if len(rows) > limit:
        out.append(f"| … | … | … | +{len(rows) - limit} more |")
    return out


def render_md(report: dict, roots: list[str], max_examples: int = 6) -> str:
    verdict = "FAIL" if report["findings"] else "PASS"
    lines = [f"# heading name-semantics audit — {' '.join(roots)}", "",
             f"tool `portfolio_heading_lvl_cli` v{report['version']} · "
             f"schema `{report['schema']}`",
             f"- {verdict} findings: **{len(report['findings'])}** · "
             f"advisories: **{len(report['advisories'])}** · "
             f"rc {compute_rc(report)}",
             f"- pages: {report['pages_readable']}/"
             f"{report['pages_collected']} readable · with findings: "
             f"{len({f['file'] for f in report['findings']})}",
             "", "## Census", ""]
    for k, v in sorted(report["census"].items()):
        lines.append(f"- `{k}`: {v}")
    if report["input_errors"]:
        lines += ["", "## Input errors", ""]
        lines += [f"- {e}" for e in report["input_errors"]]
    if report["findings"]:
        lines += ["", "## Findings", ""]
        lines += _table(report["findings"], max_examples)
    if report["advisories"]:
        lines += ["", "## Advisories", ""]
        lines += _table(report["advisories"], max_examples)
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="portfolio_heading_lvl_cli",
        description="heading NAME-semantics auditor: same text repeated at "
                    "one level on a page, and <title> vs first <h1> "
                    "disagreement. Does not re-score skipped levels, "
                    "missing/multiple h1, or empty headings.")
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--root", action="append", default=[])
    ap.add_argument("--pattern", default="*.html")
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--min-token", type=int, default=DEFAULT_MIN_TOKEN,
                    help="shortest token counted as content (default 3)")
    ap.add_argument("--partial", type=float, default=DEFAULT_PARTIAL,
                    help="B2 threshold: fraction of h1 tokens the title "
                         "must cover to stay silent (default 0.5)")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--out", default=None)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--max-examples", type=int, default=6)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--version", action="store_true")
    args = ap.parse_args(argv)
    if args.version:
        print(VERSION)
        return 0
    roots = list(args.paths) + list(args.root)
    if not roots:
        roots = [str(Path(__file__).resolve().parent.parent / "site")]
    report = audit_paths(roots, args.pattern, args.exclude,
                         min_token=args.min_token, partial=args.partial)
    rc = compute_rc(report, args.strict_advisories)
    rendered = (json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True)
                if args.format == "json"
                else render_md(report, roots, args.max_examples))
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True)
            + "\n", encoding="utf-8")
    if args.out:
        Path(args.out).write_text(rendered, encoding="utf-8")
    else:
        print(rendered)
    if not args.quiet:
        active = " ".join(f"{k}={v}" for k, v in report["law_counts"].items()
                          if v) or "clean"
        print(f"heading-names: pages {report['pages_readable']} "
              f"findings {len(report['findings'])} "
              f"advisories {len(report['advisories'])} · {active} · rc {rc}",
              file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
