#!/usr/bin/env python3
"""check_toc_depth.py — case-study TOC depth & duplicate-title linter (MD -> MD).

Schema: l3-portfolio/toc-depth/v1

Answers one question about a case-study DRAFT: if the page shipped today, what
would its table of contents contain, and does that outline hold together?

Divergence from the three heading tools that already exist here:

  scripts/check_a11y_headings.py (W177) reads RENDERED ``site/*.html`` and owns
    h1 count, heading-skip and main/nav landmark counts.
  scripts/check_heading_skip_links.py (W171) reads RENDERED ``site/*.html`` and
    owns the skip-link axis, re-deriving the outline laws it needs.
  tools/heading_outline.py (W348) reads SYNTHETIC HTML and owns anchor-SLUG
    uniqueness plus the Markdown outline a converter would emit.

None of the three can run on a Markdown draft — the first two need a rendered
page, the third needs HTML to convert — and none of them judges DUPLICATE
SECTION TITLES, which is the defect a draft is cheapest to fix in. This tool
reads SOURCE Markdown only: no site, no HTML, no converter, no network. It
re-derives the skip law deliberately so a draft can be linted before it is
rendered, and states so rather than claiming ownership of it.

Exit codes: 0 clean, 2 findings, 1 usage-or-IO.
Deterministic: no clock, no RNG, no network. Headings inside fenced code and
inside YAML front matter are not headings and are never counted.

Laws (findings, exit 2):
  D1 heading_level_skipped   in document order a heading is >= 2 levels deeper
                             than its predecessor (h1 -> h3). Rises (h3 -> h2)
                             and same-level steps are legal. A document with
                             NO h1 has an unresolvable outline root, so the
                             skip law defers to D3 and never double-flags.
  D2 duplicate_title         two headings with the same rendered title text.
                             Identical titles collide as section anchors, so
                             the second copy is unreachable from the TOC.
  D3 h1_missing              no level-1 heading at all.
  D4 h1_multiple             more than one level-1 heading.
  D5 empty_heading           a heading marker with no title text.
  D6 toc_depth_exceeded      a heading deeper than ``--max-depth`` (default 3).
                             A generated TOC that stops at depth 3 never links
                             it, so the section is reachable only by scrolling.

Advisories (rc-neutral, W262 warning-vs-violation split):
  A1 title_too_long          rendered title over ``--max-title`` chars
                             (default 70): unreadable in a TOC rail.
  A2 trailing_punctuation    a title ending in ``:``/``;``/``-``/``.``/``,``.
  A3 inconsistent_case       the document's titles mix title case and sentence
                             case; reported once per document.
  A4 heading_too_shallow     a document whose deepest heading is h1 — the
                             outline has no sub-structure for a TOC to show.

Sources (live, 2026-12-23): WCAG 2.1 SC 1.3.1 Info and Relationships and the
axe-core ``heading-order`` rule; W3C WAI headings tutorial and technique H42.
https://www.w3.org/WAI/tutorials/page-structure/headings/
https://www.w3.org/WAI/WCAG21/Techniques/html/H42
https://getwcag.com/en/accessibility-guide/heading-order
https://eaacompliant.com/issues/heading-order
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/toc-depth/v1"
DEFAULT_TITLE = "Case-study TOC depth & duplicate-title audit"

DEFAULT_MAX_DEPTH = 3
DEFAULT_MAX_TITLE = 70

EXIT_CLEAN = 0
EXIT_USAGE = 1
EXIT_FINDINGS = 2

LAWS = ("D1", "D2", "D3", "D4", "D5", "D6")
ADVISORIES = ("A1", "A2", "A3", "A4")

FENCE_RE = re.compile(r"^[ ]{0,3}(?P<fence>`{3,}|~{3,})(?P<info>.*)$")
ATX_RE = re.compile(r"^[ ]{0,3}(?P<hashes>#{1,6})(?=$|[ \t])(?P<text>.*?)[ \t]*#*[ \t]*$")
SETEXT_RE = re.compile(r"^[ ]{0,3}(?P<char>=|-)\1*[ \t]*$")
FRONT_MATTER_DELIM = re.compile(r"^---[ \t]*$")

IMAGE_RE = re.compile(r"!\[(?P<alt>[^\[\]\n]*)\]\([^()\n]*\)")
LINK_RE = re.compile(r"\[([^\[\]\n]*)\]\((?:[^()\n]*)\)")
REF_LINK_RE = re.compile(r"\[([^\[\]\n]*)\]\[[^\[\]\n]*\]")
CODE_SPAN_RE = re.compile(r"`+([^`\n]*)`+")
HTML_TAG_RE = re.compile(r"</?[A-Za-z][^>\n]*>")
EMPHASIS_RE = re.compile(r"(\*\*\*|\*\*|\*|___|__|_|~~)")
TRAILING_PUNCT = ":;-.,"


def render_title(raw: str) -> str:
    """Reduce a heading's inline markup to the text a reader actually sees."""
    text = IMAGE_RE.sub(lambda m: m.group("alt"), raw)
    text = LINK_RE.sub(lambda m: m.group(1), text)
    text = REF_LINK_RE.sub(lambda m: m.group(1), text)
    text = CODE_SPAN_RE.sub(lambda m: m.group(1), text)
    text = HTML_TAG_RE.sub(" ", text)
    text = EMPHASIS_RE.sub("", text)
    return " ".join(text.split())


def normalize(title: str) -> str:
    """Case- and whitespace-insensitive key for duplicate detection."""
    return " ".join(title.split()).casefold()


def _fence_toggle(state: Optional[Tuple[str, int]],
                  line: str) -> Tuple[bool, Optional[Tuple[str, int]]]:
    match = FENCE_RE.match(line)
    if state is None:
        if match:
            marker = match.group("fence")
            return True, (marker[0], len(marker))
        return False, None
    char, length = state
    if (match and match.group("fence")[0] == char
            and len(match.group("fence")) >= length
            and not match.group("info").strip()):
        return False, None
    return True, state


def extract_headings(text: str) -> List[Dict[str, Any]]:
    """Collect ATX and setext headings in document order.

    Headings inside fenced code and inside YAML front matter are not headings.
    """
    headings: List[Dict[str, Any]] = []
    lines = text.splitlines()

    start = 0
    if lines and FRONT_MATTER_DELIM.match(lines[0]):
        for index in range(1, len(lines)):
            if FRONT_MATTER_DELIM.match(lines[index]):
                start = index + 1
                break

    state: Optional[Tuple[str, int]] = None
    paragraph: Optional[Tuple[int, str]] = None
    for offset in range(start, len(lines)):
        lineno = offset + 1
        line = lines[offset].rstrip("\n")

        in_code, state = _fence_toggle(state, line)
        if in_code:
            paragraph = None
            continue

        if not line.strip():
            paragraph = None
            continue

        atx = ATX_RE.match(line)
        if atx and line.lstrip().startswith("#"):
            headings.append({
                "level": len(atx.group("hashes")),
                "title": render_title(atx.group("text")),
                "line": lineno,
                "style": "atx",
            })
            paragraph = None
            continue

        setext = SETEXT_RE.match(line)
        if setext and paragraph is not None and line.strip():
            level = 1 if setext.group("char") == "=" else 2
            headings.append({
                "level": level,
                "title": render_title(paragraph[1]),
                "line": paragraph[0],
                "style": "setext",
            })
            paragraph = None
            continue

        paragraph = (lineno, line.strip())

    return headings


def _finding(name: str, line: int, law: str, kind: str, detail: str) -> Dict[str, Any]:
    return {"file": name, "line": line, "law": law, "kind": kind, "detail": detail}


def _advisory(name: str, line: int, code: str, kind: str, detail: str) -> Dict[str, Any]:
    return {"file": name, "line": line, "advisory": code, "kind": kind, "detail": detail}


def _is_title_case(title: str) -> bool:
    words = [w for w in re.split(r"\s+", title) if w]
    significant = [w for w in words if len(w) > 3]
    if not significant:
        return False
    return all(w[0].isupper() for w in significant if w[0].isalpha())


def analyze_text(text: str, name: str = "draft.md",
                 max_depth: int = DEFAULT_MAX_DEPTH,
                 max_title: int = DEFAULT_MAX_TITLE) -> Dict[str, Any]:
    """Lint one Markdown document. Pure function of its arguments."""
    headings = extract_headings(text)
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []

    levels = [h["level"] for h in headings]
    h1_lines = [h["line"] for h in headings if h["level"] == 1]
    has_h1 = bool(h1_lines)

    if not has_h1:
        findings.append(_finding(
            name, 0, "D3", "h1_missing",
            "no level-1 heading: the outline root is unresolvable, so the "
            "skip law cannot judge the document"))
    elif len(h1_lines) > 1:
        findings.append(_finding(
            name, h1_lines[1], "D4", "h1_multiple",
            f"{len(h1_lines)} level-1 headings (lines "
            f"{', '.join(str(n) for n in h1_lines)}): a TOC has no single root"))

    previous: Optional[int] = 1 if has_h1 else None
    for heading in headings:
        level = heading["level"]
        title = heading["title"]
        line = heading["line"]

        if not title:
            findings.append(_finding(
                name, line, "D5", "empty_heading",
                f"level-{level} heading has no title text: it occupies a TOC "
                f"row and an anchor with nothing in it"))

        # D1 — a >= 2 level downward jump. Only judged once an h1 exists.
        if has_h1 and previous is not None and level - previous >= 2:
            findings.append(_finding(
                name, line, "D1", "heading_level_skipped",
                f"h{previous} -> h{level} at {title!r}: screen-reader users "
                f"navigate by level, so a skipped level reads as a missing "
                f"section"))

        if has_h1:
            previous = level

        if level > max_depth:
            findings.append(_finding(
                name, line, "D6", "toc_depth_exceeded",
                f"h{level} at {title!r} is deeper than --max-depth "
                f"{max_depth}: a generated TOC never links it"))

        if len(title) > max_title:
            advisories.append(_advisory(
                name, line, "A1", "title_too_long",
                f"{len(title)} chars exceeds --max-title {max_title}: "
                f"unreadable in a TOC rail"))
        if title and title[-1] in TRAILING_PUNCT:
            advisories.append(_advisory(
                name, line, "A2", "trailing_punctuation",
                f"{title!r} ends in {title[-1]!r}, which reads as an "
                f"unfinished label in a TOC"))

    seen: Dict[str, Dict[str, Any]] = {}
    for heading in headings:
        title = heading["title"]
        if not title:
            continue
        key = normalize(title)
        if key in seen:
            findings.append(_finding(
                name, heading["line"], "D2", "duplicate_title",
                f"{title!r} already appears at line {seen[key]['line']} "
                f"(h{seen[key]['level']}); identical titles collide as "
                f"section anchors, so the second copy is unreachable from "
                f"the TOC"))
        else:
            seen[key] = heading

    titled = [h["title"] for h in headings if h["title"]]
    if len(titled) >= 2:
        title_case = sum(1 for t in titled if _is_title_case(t))
        if 0 < title_case < len(titled):
            advisories.append(_advisory(
                name, 0, "A3", "inconsistent_case",
                f"{title_case} of {len(titled)} titles are title case and the "
                f"rest are not: a TOC mixing both looks unedited"))

    if levels and max(levels) == 1 and len(headings) > 1:
        advisories.append(_advisory(
            name, 0, "A4", "heading_too_shallow",
            f"all {len(headings)} headings are level 1: the outline has no "
            f"sub-structure for a TOC to show"))

    findings.sort(key=lambda f: (f["file"], f["law"], f["line"], f["kind"]))
    advisories.sort(key=lambda a: (a["file"], a["advisory"], a["line"], a["kind"]))

    return {
        "name": name,
        "headings": len(headings),
        "max_level": max(levels) if levels else 0,
        "titles": titled,
        "findings": findings,
        "advisories": advisories,
    }


def analyze_files(documents: Dict[str, str],
                  max_depth: int = DEFAULT_MAX_DEPTH,
                  max_title: int = DEFAULT_MAX_TITLE) -> Dict[str, Any]:
    """Lint several documents into one deterministic report."""
    docs: List[Dict[str, Any]] = []
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    for name in sorted(documents):
        doc = analyze_text(documents[name], name, max_depth, max_title)
        docs.append({k: v for k, v in doc.items()
                     if k not in ("findings", "advisories")})
        findings.extend(doc["findings"])
        advisories.extend(doc["advisories"])
    findings.sort(key=lambda f: (f["file"], f["law"], f["line"], f["kind"]))
    advisories.sort(key=lambda a: (a["file"], a["advisory"], a["line"], a["kind"]))
    return {
        "schema": SCHEMA,
        "max_depth": max_depth,
        "max_title": max_title,
        "documents": docs,
        "findings": findings,
        "advisories": advisories,
        "exit_code": EXIT_FINDINGS if findings else EXIT_CLEAN,
    }


def render_outline(headings: List[Dict[str, Any]], max_depth: int) -> List[str]:
    """The TOC a generator would emit: depth-limited, indented 2 spaces/level."""
    out: List[str] = []
    for heading in headings:
        if heading["level"] > max_depth:
            continue
        indent = "  " * (heading["level"] - 1)
        out.append(f"{indent}- {heading['title']}")
    return out


def render_markdown(report: Dict[str, Any], title: Optional[str] = None) -> str:
    out: List[str] = []
    out.append(f"# {title or DEFAULT_TITLE} — {len(report['documents'])} file(s)")
    out.append("")
    out.append(f"_Schema: {report['schema']} · max depth "
               f"{report['max_depth']} · max title {report['max_title']}_")
    out.append("")
    out.append("## Documents")
    out.append("")
    out.append("| File | Headings | Deepest |")
    out.append("|------|---------:|--------:|")
    for d in report["documents"]:
        out.append(f"| {d['name']} | {d['headings']} | h{d['max_level']} |")
    out.append("")
    out.append("## Findings")
    out.append("")
    if not report["findings"]:
        out.append("_None._")
    else:
        out.append("| File | Line | Law | Kind | Detail |")
        out.append("|------|-----:|-----|------|--------|")
        for f in report["findings"]:
            out.append(f"| {f['file']} | {f['line']} | {f['law']} | "
                       f"{f['kind']} | {f['detail']} |")
    out.append("")
    out.append("## Advisories")
    out.append("")
    if not report["advisories"]:
        out.append("_None._")
    else:
        out.append("| File | Line | Advisory | Kind | Detail |")
        out.append("|------|-----:|----------|------|--------|")
        for a in report["advisories"]:
            out.append(f"| {a['file']} | {a['line']} | {a['advisory']} | "
                       f"{a['kind']} | {a['detail']} |")
    out.append("")
    out.append(f"_Total: {len(report['findings'])} finding(s), "
               f"{len(report['advisories'])} advisory(ies)._")
    out.append("")
    return "\n".join(out)


def render_json(report: Dict[str, Any], title: Optional[str] = None) -> str:
    payload = dict(report)
    if title:
        payload["title"] = title
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="check_toc_depth.py",
        description="Lint case-study Markdown headings for skipped levels and "
                    "duplicate section titles.")
    parser.add_argument("paths", nargs="+", metavar="MD",
                        help="Markdown draft(s) to lint")
    parser.add_argument("--max-depth", type=int, default=DEFAULT_MAX_DEPTH,
                        help=f"deepest heading a TOC keeps (default "
                             f"{DEFAULT_MAX_DEPTH})")
    parser.add_argument("--max-title", type=int, default=DEFAULT_MAX_TITLE,
                        help=f"advisory title length (default "
                             f"{DEFAULT_MAX_TITLE})")
    parser.add_argument("--json", action="store_true",
                        help="emit JSON instead of Markdown")
    parser.add_argument("--out", metavar="PATH", help="write the report here")
    parser.add_argument("--title", metavar="TEXT", help="override the H1 title")
    parser.add_argument("--quiet", action="store_true",
                        help="suppress stdout (implies --out)")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return EXIT_USAGE if exc.code else EXIT_CLEAN

    if args.max_depth < 1:
        print(f"check_toc_depth.py: --max-depth must be >= 1, got "
              f"{args.max_depth}", file=sys.stderr)
        return EXIT_USAGE
    if args.max_title < 1:
        print(f"check_toc_depth.py: --max-title must be >= 1, got "
              f"{args.max_title}", file=sys.stderr)
        return EXIT_USAGE

    documents: Dict[str, str] = {}
    for raw in args.paths:
        path = Path(raw)
        try:
            documents[path.name] = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"check_toc_depth.py: cannot read {path}: {exc}",
                  file=sys.stderr)
            return EXIT_USAGE

    report = analyze_files(documents, args.max_depth, args.max_title)
    rendered = (render_json(report, args.title) if args.json
                else render_markdown(report, args.title))

    if args.out:
        out_path = Path(args.out)
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(rendered, encoding="utf-8")
        except OSError as exc:
            print(f"check_toc_depth.py: cannot write {out_path}: {exc}",
                  file=sys.stderr)
            return EXIT_USAGE

    if not args.quiet:
        sys.stdout.write(rendered)

    return report["exit_code"]


if __name__ == "__main__":  # pragma: no cover - CLI entry
    sys.exit(main())
