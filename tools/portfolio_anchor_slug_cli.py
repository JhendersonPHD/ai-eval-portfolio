#!/usr/bin/env python3
"""portfolio_anchor_slug_cli.py — mm4 W379: in-page anchor-slug linter CLI.

Answers one question per page that NO sibling owns end-to-end: does every
``href="#fragment"`` on the page resolve, is every ``id`` unique under the
browser's OWN matching law, and would two headings collide once a Markdown
slugger (GitHub-slugger / mdit-anchor style) turns their text into anchors?

Sibling delta (verified 2026-12-26 against each docstring):

  * tools/check_anchor_fragments.py (w305) validates fragments with exact
    string membership. It therefore FALSE-POSITIVES on ``#Intro`` vs
    ``id="intro"`` — a link browsers still resolve via the HTML5
    backwards-compatibility pass — and its ``duplicate_id`` only catches
    byte-identical ids. It never reasons about heading text or slugs.
  * tools/check_link_anchors.py (w318) owns CROSS-page resolution, orphan
    reachability and ``anchor_not_heading``; it does not touch slugs,
    case-variants, or the WHATWG step ordering.
  * tools/external_link_lint.py (w349) owns ``target=_blank``/rel on
    OUTBOUND links. Outbound and file-qualified refs are only CENSUSED here.

Laws (schema l3-portfolio/anchor-slug/v1). The fragment-identification law is
HTML5 §7.4.1.1 / WHATWG "find": exact ``id``, exact legacy ``<a name>``, then
ASCII-case-insensitive ``id``, then ASCII-case-insensitive legacy ``<a name>``.

ERRORS (scored on a page; each finding carries file/line/law/detail):

  S1 duplicate_id            the same ``id`` value defined twice (byte-identical
                             after entity-unescaping) in one page: only the
                             FIRST is reachable; ``getElementById``, ``:target``,
                             in-page fragments and any JS ``#``-routing all
                             resolve to it, silently stranding the other.
  S2 case_variant_duplicate  two ``id`` values differing only by
                             case-insensitive folding / surrounding whitespace
                             (``Intro`` vs ``intro``): exact matching prefers
                             one, the WHATWG back-compat pass makes the other
                             UNREACHABLE for any fragment that isn't its own
                             exact spelling — a collision invisible to w305
                             and w318, which compare exact strings.
  S3 heading_slug_collision  two headings whose derived GitHub-style slug
                             collides, or a heading whose implicit slug
                             collides with ANOTHER heading's explicit ``id``
                             (case-folded): the first ``#slug`` link lands
                             ambiguously once any TOC/renderer emits anchors.
  S4 broken_in_page_fragment an ``href="#frag"`` with no matching id or legacy
                             ``<a name>`` under ANY of the four WHATWG passes.
                             Percent-escapes are decoded first (``#a%20b``
                             matches ``id="a b"``); a ``?query`` before the
                             fragment is legal and stripped.

ADVISORIES (never gate rc unless ``--strict-advisories``):

  A1 case_insensitive_only   the fragment resolves ONLY via a back-compat pass
                             (steps 3/4): works in every browser today, but
                             w305 flags it and JS ``getElementById`` is
                             case-sensitive — spell the link to match.
  A2 heading_without_id      an h1-h6 with text but no ``id``: its anchor
                             depends on which slugger rendered it, so a Deep
                             Dive / TOC link into it is renderer-fragile.
  A3 empty_or_ws_id          ``id=""`` / whitespace-only ``id``: never
                             matchable by a fragment, invalid per the spec
                             (ids must be non-empty, no space).
  A4 legacy_a_name           name-based target (``<a name="x">``): obsolete;
                             still matched by browsers for back-compat, but
                             an ``id`` on the heading itself is the modern,
                             :target-visible form.

Skipped, never violations: ``href="#"`` (scroll-to-top convention, w305 law),
``href=""``, refs with a path before the ``#`` (file-qualified fragments are
w305/w318's domain — censused as ``file_qualified_refs``), scheme refs
(``http:``/``mailto:``/``tel:``/``javascript:``/``data:``//host), ``<base>``
semantics (irrelevant to same-document fragments).

Contract (stdlib-only, read-only, offline, deterministic):
  * Parsing is ``html.parser.HTMLParser``, not regex: attribute names arrive
    lowercased, values entity-unescaped, ``<A HREF=#Frag>`` behaves like
    ``<a href="#Frag">``. Elements inside ``<script>``/``<template>`` never
    register ids or headings (template content is inert DOM).
  * Heading text = visible descendant text (tags stripped, whitespace
    collapsed); ``<svg>`` title text counts, ``img alt`` does not.
  * Slug = GitHub-slugger law: Unicode-NFKC, whitespace-trim, lowercase,
    spaces→hyphens, strip everything outside ``[a-z0-9-_ .]`` (the
    ``gh-slugger`` keep-set: word chars, space, hyphen). Two headings of
    ``"Overview"`` + ``"Overview!"`` collide.
  * Findings sorted ``(file, line, law, detail)``; two runs are byte-identical.

Exit codes: ``0`` clean · ``1`` FAIL (findings; or advisories with
``--strict-advisories``) · ``2`` usage/IO error (no readable page, bad pattern).

CLI:
    python3 tools/portfolio_anchor_slug_cli.py [PATH ...]
      --root PATH        repeatable audit root (dir or single file)
      --pattern GLOB     page glob inside dirs (default ``*.html``;
                         bare ``*.html`` also pairs ``*.htm``)
      --exclude GLOB     repeatable glob; a matching path component is skipped
      --format md|json   report format (default md)
      --out / --json-out write the rendered report to a file
      --max-examples N   cap per-law example lines in the MD law table (0=all)
      --strict-advisories  promote ADVISORY to FAIL (rc 1)
      --quiet            suppress the one-line stderr summary
      --version

Pure functions (``slug``, ``audit_text(rel, text) -> dict``) are importable
for pytest pins; see ``test_portfolio_anchor_slug_cli.py``.
"""

from __future__ import annotations

import argparse
import html.parser
import json
import re
import sys
import unicodedata
import urllib.parse
from fnmatch import fnmatch
from pathlib import Path

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/anchor-slug/v1"
HEADINGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})
SKIP_ROOTS = frozenset({"script", "template", "noscript"})


class _El:
    __slots__ = ("tag", "line", "text")

    def __init__(self, tag, line):
        self.tag = tag
        self.line = line
        self.text: list[str] = []


LAWS = {
    "S1": ("duplicate_id", "same id defined twice in one page; only the "
                           "first is reachable"),
    "S2": ("case_variant_duplicate", "ids differ only by case/whitespace "
                                     "folding; back-compat pass strands one"),
    "S3": ("heading_slug_collision", "headings (or heading id vs heading slug) "
                                     "collide after slugger folding"),
    "S4": ("broken_in_page_fragment", "in-page fragment resolves under no "
                                      "WHATWG pass"),
}
ADVISORIES = {
    "A1": ("case_insensitive_only", "fragment resolves only via the "
                                    "back-compat case-insensitive pass"),
    "A2": ("heading_without_id", "heading has no explicit id; anchor is "
                                 "renderer/slugger dependent"),
    "A3": ("empty_or_ws_id", "empty or whitespace id is never fragment "
                             "matchable"),
    "A4": ("legacy_a_name", "obsolete <a name> target; prefer id on the "
                            "heading"),
}
LAW_ORDER = ("S1", "S2", "S3", "S4", "A1", "A2", "A3", "A4")

# gh-slugger keep-set: word chars (incl. unicode letters/digits/underscore),
# space and hyphen; everything else is dropped, spaces become hyphens.
_SLUG_STRIP = re.compile(r"[^\w\- ]+", re.UNICODE)
_WS = re.compile(r"\s+")


def slug(text: str) -> str:
    """GitHub-slugger heading anchor: NFKC, trim, lower, drop punctuation,
    spaces -> hyphens."""
    t = unicodedata.normalize("NFKC", text)
    t = _WS.sub(" ", t).strip().lower()
    t = _SLUG_STRIP.sub("", t)
    return t.replace(" ", "-")


def fold(value: str) -> str:
    """Case-insensitive/whitespace fold used by S2 and the WHATWG
    back-compat passes (ASCII case fold after outer-strip)."""
    return value.strip().lower()


class PageParser(html.parser.HTMLParser):
    """One pass: collect id definitions (any element), legacy <a name>,
    headings with visible text, and in-page fragment refs."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids: list[tuple[str, int, str]] = []   # (raw_id, line, tag)
        self.names: list[tuple[str, int]] = []      # legacy <a name>
        self.headings: list[tuple[str, int, str, str | None]] = []
        #            (tag, line, visible_text, explicit_id or None)
        self.refs: list[tuple[str, int]] = []       # (href, line)
        self.file_qualified = 0
        self.external = 0
        self._skip_depth = 0
        self._heading: _El | None = None
        self._heading_id: str | None = None

    def handle_starttag(self, tag, attrs):
        line = self.getpos()[0]
        ad = dict(attrs)
        if tag in SKIP_ROOTS:
            self._skip_depth += 1
        i = ad.get("id")
        if not self._skip_depth:
            if i is not None:
                self.ids.append((i, line, tag))
            if tag == "a":
                n = ad.get("name")
                if n:
                    self.names.append((n, line))
            href = ad.get("href")
            if href is not None:
                self._note_href(href, line)
            if tag in HEADINGS:
                self._flush_heading()  # implicit close: <h1><h2>
                self._heading = _El(tag, line)
                self._heading_id = i

    def _flush_heading(self) -> None:
        if self._heading is not None:
            text = _WS.sub(" ", "".join(self._heading.text)).strip()
            self.headings.append((self._heading.tag, self._heading.line,
                                  text, self._heading_id))
            self._heading = None
            self._heading_id = None

    def _note_href(self, href: str, line: int) -> None:
        if "#" not in href:
            return
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.\-]*:", href) \
                or href.startswith("//"):
            self.external += 1
            return
        pre, _, _frag = href.partition("#")
        if pre and not pre.startswith("?"):
            self.file_qualified += 1
            return  # path-qualified fragment: w305/w318 own that
        self.refs.append((href, line))

    def handle_data(self, data):
        if self._skip_depth:
            return
        if self._heading is not None and data.strip():
            self._heading.text.append(data)

    def handle_endtag(self, tag):
        if tag in SKIP_ROOTS and self._skip_depth:
            self._skip_depth -= 1
        if self._heading is not None and tag == self._heading.tag:
            self._flush_heading()

    def close(self):
        super().close()
        self._flush_heading()  # unclosed heading at EOF


class PageAudit:
    def __init__(self, rel: str):
        self.rel = rel
        self.findings: list[dict] = []
        self.advisories: list[dict] = []
        self.census = {
            "ids": 0, "duplicate_exact": 0, "case_variant_pairs": 0,
            "headings": 0, "headings_with_id": 0, "heading_slug_pairs": 0,
            "in_page_refs": 0, "file_qualified_refs": 0, "external_refs": 0,
            "legacy_names": 0,
        }

    def add(self, law: str, line: int, detail: str) -> None:
        bucket = self.findings if law[0] == "S" else self.advisories
        bucket.append({"file": self.rel, "line": line, "law": law,
                       "name": (LAWS | ADVISORIES)[law][0],
                       "detail": " ".join(detail.split())[:240]})

    def result(self) -> dict:
        def key(f):
            return (f["file"], f["line"], f["law"], f["detail"])
        return {"file": self.rel, "census": self.census,
                "findings": sorted(self.findings, key=key),
                "advisories": sorted(self.advisories, key=key)}


def _clip(text: str, width: int = 44) -> str:
    text = " ".join(text.split())
    return text if len(text) <= width else text[: width - 1] + "…"


def audit_page(rel: str, text: str) -> PageAudit:
    """All S/A laws for one page's source."""
    aud = PageAudit(rel)
    p = PageParser()
    p.feed(text)
    p.close()
    ids = p.ids
    names = p.names
    aud.census["ids"] = len(ids)
    aud.census["legacy_names"] = len(names)
    aud.census["in_page_refs"] = len(p.refs)
    aud.census["file_qualified_refs"] = p.file_qualified
    aud.census["external_refs"] = p.external

    # ---- S1/S2/A3 over the id table -------------------------------------
    by_exact: dict[str, list[tuple[int, str]]] = {}
    by_fold: dict[str, list[tuple[str, int, str]]] = {}
    for raw, line, tag in ids:
        if raw.strip() == "":
            aud.add("A3", line, f"<{tag}> carries an empty/whitespace id= — "
                                "no fragment can ever target it")
            continue
        by_exact.setdefault(raw, []).append((line, tag))
        by_fold.setdefault(fold(raw), []).append((raw, line, tag))
    for raw, occ in by_exact.items():
        if len(occ) > 1:
            aud.census["duplicate_exact"] += len(occ) - 1
            first = occ[0]
            for line, tag in occ[1:]:
                aud.add("S1", line, f'id="{_clip(raw)}" redefined on <{tag}> '
                                    f"line {line}; the definition on line "
                                    f"{first[0]} wins every fragment, "
                                    ":target and getElementById lookup")
    for key, occ in by_fold.items():
        distinct = {raw for raw, _, _ in occ}
        if len(distinct) > 1:
            aud.census["case_variant_pairs"] += 1
            sample = sorted(occ, key=lambda o: (o[0].lower(), o[0], o[1]))
            spellings = ", ".join(f'"{raw}"@{line}' for raw, line, _
                                  in sample[:4])
            aud.add("S2", sample[0][1],
                    f"ids collide under case/whitespace folding: {spellings} "
                    "— exact matching resolves each fragment to one "
                    "spelling; the other is dead for every link not "
                    "spelled exactly like it")

    # ---- S3/A4: slugger collisions and legacy targets ---------------------
    # Claim table: folded anchor -> ordered list of (label, line, ord). A key
    # claimed by more than one source is S3. A heading whose explicit id
    # equals its own derived slug contributes ONE claim, not two.
    claims: dict[str, list[tuple[str, int, int]]] = {}
    aud.census["headings"] = len(p.headings)
    for ord_, (tag, line, htext, hid) in enumerate(p.headings):
        own_slug = slug(htext)
        if hid:
            aud.census["headings_with_id"] += 1
        if hid and fold(hid) == fold(own_slug):
            claims.setdefault(fold(hid), []).append(
                (f'<{tag}> id="{_clip(hid, 24)}"', line, ord_))
            continue
        if hid:
            claims.setdefault(fold(hid), []).append(
                (f'<{tag}> id="{_clip(hid, 24)}"', line, ord_))
        if own_slug:
            claims.setdefault(fold(own_slug), []).append(
                (f"<{tag}> “{_clip(htext, 28)}”", line, ord_))
        if htext and not hid:
            aud.add("A2", line, f"<{tag}> “{_clip(htext, 40)}” has no "
                                "explicit id — its anchor exists only "
                                "after some slugger renders it; give it a "
                                "stable id if anything links here")
    for key, occ in sorted(claims.items()):
        if len(occ) > 1:
            aud.census["heading_slug_pairs"] += 1
            labels = "; ".join(f"{lab} (line {ln})" for lab, ln, _o
                               in occ[:4])
            aud.add("S3", occ[0][1],
                    f"anchor “{key}” claimed by {len(occ)} targets: {labels} "
                    "— a #{key} link is ambiguous once a TOC renderer emits "
                    "these anchors")
    for name, line in p.names:
        aud.add("A4", line, f'legacy <a name="{_clip(name, 28)}">: still '
                            "matched for back-compat, but it is obsolete, "
                            "invisible to :target styling on the heading, "
                            "and w305 counts it as a target — prefer an id")

    # ---- S4/A1 over in-page refs ------------------------------------------
    id_exact = {raw for raw, _, _ in ids if raw.strip() != ""}
    id_fold: dict[str, str] = {}
    for raw in id_exact:
        id_fold.setdefault(fold(raw), raw)
    name_exact = {n for n, _ in names}
    name_fold: dict[str, str] = {}
    for n in name_exact:
        name_fold.setdefault(fold(n), n)
    for href, line in p.refs:
        _, _, frag = href.rpartition("#")
        frag = urllib.parse.unquote(frag)  # #a%20b matches id="a b"
        if frag == "" or fold(frag) in ("top", "html"):
            continue  # #/top/HTML resolve to the body element per WHATWG
        if frag in id_exact or frag in name_exact:
            continue
        f_fold = fold(frag)
        if f_fold in id_fold or f_fold in name_fold:
            win = id_fold.get(f_fold) or name_fold.get(f_fold)
            aud.add("A1", line, f'href="{_clip(href, 30)}" resolves only '
                                f"via the case-insensitive back-compat pass "
                                f"(matches id=\"{win}\") — browsers jump, "
                                "getElementById does not; spell it to match")
            continue
        aud.add("S4", line, f'href="{_clip(href, 40)}" matches no id or '
                            "<a name> on the page under any of the four "
                            "WHATWG fragment passes — the link dead-ends "
                            "at the top of the page")
    return aud


def audit_text(rel: str, text: str) -> dict:
    """Single-page convenience: audit one source string, return dict report."""
    return merge_pages([audit_page(rel, text).result()], collected=1)


# ---------------------------------------------------------------------------
# corpus plumbing
# ---------------------------------------------------------------------------

def collect_pages(roots: list[str], pattern: str,
                  excludes: list[str]) -> tuple[list[Path], list[str]]:
    out: list[Path] = []
    errors: list[str] = []
    pats = [pattern] if pattern != "*.html" else ["*.html", "*.htm"]
    seen: set[Path] = set()

    for root in roots:
        rp = Path(root)
        if not rp.exists():
            errors.append(f"no such path: {root}")
            continue
        cands: list[Path] = []
        if rp.is_file():
            cands = [rp]
        else:
            for pat in pats:
                cands.extend(sorted(rp.rglob(pat)))
            if not cands:
                errors.append(f"no pages matching {pattern} under: {root}")
        for c in sorted(set(cands), key=lambda q: str(q)):
            if c in seen or not c.is_file():
                continue
            try:
                relparts = c.relative_to(Path.cwd()).parts \
                    if c.is_relative_to(Path.cwd()) else c.parts
            except ValueError:
                relparts = c.parts
            if any(fnmatch(part, g) for part in relparts for g in excludes):
                continue
            seen.add(c)
            out.append(c)
    return out, errors


def audit_paths(roots: list[str], pattern: str = "*.html",
                excludes: list[str] | None = None) -> dict:
    excludes = excludes or []
    pages, errors = collect_pages(roots, pattern, excludes)
    results = []
    readable = 0
    for path in pages:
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
        results.append(audit_page(rel, text).result())
    return merge_pages(results, collected=len(pages), readable=readable,
                       errors=errors)


def merge_pages(pages: list[dict], collected: int = 0,
                readable: int = 0, errors: list[str] | None = None) -> dict:
    findings = [f for pg in pages for f in pg["findings"]]
    advisories = [a for pg in pages for a in pg["advisories"]]
    census = {k: 0 for k in PageAudit("").census}
    for pg in pages:
        for k, v in pg["census"].items():
            census[k] += v
    law_counts = {code: sum(1 for f in findings + advisories
                            if f["law"] == code) for code in LAW_ORDER}
    findings.sort(key=lambda f: (f["file"], f["line"], f["law"], f["detail"]))
    advisories.sort(key=lambda f: (f["file"], f["line"], f["law"],
                                   f["detail"]))
    return {
        "schema": SCHEMA,
        "tool": "portfolio_anchor_slug_cli",
        "version": VERSION,
        "pages_collected": collected or len(pages),
        "pages_readable": readable or len(pages),
        "pages_with_findings": len({f["file"] for f in findings}),
        "input_errors": list(errors or []),
        "census": census,
        "law_counts": law_counts,
        "findings": findings,
        "advisories": advisories,
    }


def compute_rc(report: dict, strict_advisories: bool = False) -> int:
    if report["input_errors"] and not report["pages_readable"]:
        return 2
    if report["findings"]:
        return 1
    if strict_advisories and report["advisories"]:
        return 1
    return 0


# ---------------------------------------------------------------------------
# rendering
# ---------------------------------------------------------------------------

def _law_rows(report: dict, max_examples: int) -> list[str]:
    rows = []
    for code in LAW_ORDER:
        table = LAWS if code[0] == "S" else ADVISORIES
        name, blurb = table[code]
        hits = [f for f in report["findings"] + report["advisories"]
                if f["law"] == code]
        rows.append(f"| `{code}` | {name} — {blurb} | {len(hits)} |")
    return rows


def render_md(report: dict, roots: list[str], max_examples: int = 6) -> str:
    n_err = len(report["findings"])
    n_adv = len(report["advisories"])
    rc = compute_rc(report)
    verdict = "PASS" if rc == 0 else ("FAIL" if rc == 1 else "ERROR")
    out = [
        f"# Anchor-slug audit — {', '.join(roots) or 'site'}",
        "",
        f"tool `{report['tool']}` v{report['version']} · schema `{SCHEMA}`",
        f"- {verdict} findings: **{n_err}** · advisories: **{n_adv}** · rc {rc}",
        f"- pages: {report['pages_readable']}/{report['pages_collected']} "
        f"readable · with findings: {report['pages_with_findings']}",
        "",
        "## Census",
        "",
    ]
    for k, v in report["census"].items():
        out.append(f"- `{k}`: {v}")
    out += ["", "## Laws", "", "| law | definition | count |", "|---|---|---|"]
    out += _law_rows(report, max_examples)
    if report["findings"]:
        out += ["", "## Findings", "",
                "| law | file | line | detail |", "|---|---|---|---|"]
        shown = report["findings"] if max_examples <= 0 \
            else report["findings"][:max_examples * len(LAWS)]
        for f in shown:
            out.append(f"| `{f['law']}` | `{f['file']}` | {f['line']} | "
                       f"{f['detail'].replace('|', chr(92) + '|')} |")
        if len(shown) < n_err:
            out.append(f"| … | | | {n_err - len(shown)} more |")
    if report["advisories"]:
        out += ["", "## Advisories", "",
                "| law | file | line | detail |", "|---|---|---|---|"]
        shown = report["advisories"] if max_examples <= 0 \
            else report["advisories"][:max_examples * len(ADVISORIES)]
        for a in shown:
            out.append(f"| `{a['law']}` | `{a['file']}` | {a['line']} | "
                       f"{a['detail'].replace('|', chr(92) + '|')} |")
        if len(shown) < n_adv:
            out.append(f"| … | | | {n_adv - len(shown)} more |")
    if report["input_errors"]:
        out += ["", "## Input errors", ""]
        out += [f"- {e}" for e in report["input_errors"]]
    out.append("")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="portfolio_anchor_slug_cli",
        description="In-page anchor-slug linter: duplicate/case-variant ids, "
                    "heading slug collisions, broken in-page fragments.")
    ap.add_argument("paths", nargs="*", help="files or directories to audit")
    ap.add_argument("--root", action="append", default=[],
                    help="repeatable audit root")
    ap.add_argument("--pattern", default="*.html")
    ap.add_argument("--exclude", action="append", default=[])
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
    report = audit_paths(roots, args.pattern, args.exclude)
    rc = compute_rc(report, args.strict_advisories)
    rendered = (json.dumps(report, indent=2, ensure_ascii=False,
                           sort_keys=True)
                if args.format == "json"
                else render_md(report, roots, args.max_examples))
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(report, indent=2, ensure_ascii=False,
                       sort_keys=True) + "\n", encoding="utf-8")
    if args.out:
        Path(args.out).write_text(rendered, encoding="utf-8")
    else:
        print(rendered)
    if not args.quiet:
        c = report["law_counts"]
        active = " ".join(f"{k}={v}" for k, v in c.items() if v) or "clean"
        print(f"anchor-slug: pages {report['pages_readable']} "
              f"findings {len(report['findings'])} "
              f"advisories {len(report['advisories'])} · {active} · rc {rc}",
              file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
