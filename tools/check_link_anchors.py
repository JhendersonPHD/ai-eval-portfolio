#!/usr/bin/env python3
"""check_link_anchors.py — multi-page internal link & anchor audit (HTML→MD).

Fills the gap the two existing checkers leave. ``scripts/check_internal_links.py``
(w282) owns ``href``/``src``/``poster`` FILE existence but STRIPS ``#fragment``
suffixes; ``tools/check_anchor_fragments.py`` (w305) owns fragment resolution but
emits JSON and never reasons about the corpus as a whole. Neither answers the
question a portfolio owner actually asks: *is this multi-page site reachable, and
does every internal link land somewhere a reader can go?*

This checker walks a synthetic multi-page HTML corpus and emits ONE Markdown
diagnostic report answering all three at once:

  1. broken relative links   — ``link_file_missing`` / ``dir_index_missing``
  2. missing heading anchors — ``anchor_unresolved`` / ``duplicate_anchor``
  3. unreachable pages       — ``orphan_page`` (zero inbound relative links)

Contract (stdlib only, read-only, deterministic, offline):

  * **Parsing** uses ``html.parser.HTMLParser``, not regex: tag names and
    attribute names are lowercased by the parser, so ``<A HREF="..">`` and
    ``<h2 ID="..">`` behave identically to their lowercase forms, and unquoted
    / single-quoted attributes parse for free. Attribute values arrive
    entity-unescaped (``&amp;`` → ``&``). ``src``/``poster``/``data-*`` are
    deliberately NOT collected — w282 owns those.
  * **Ref classes.** Only ``<a href>`` is audited. Skipped, never violations:
    empty, bare ``#`` (scroll-to-top), ``data:``, ``mailto:``, ``tel:``,
    ``javascript:``, ``http:``, ``https:``, protocol-relative ``//``.
  * **Resolution law.** A relative path resolves against the *referencing
    page's own directory*; a ``/``-leading path resolves against the ROOT.
    ``?query`` and ``#fragment`` are split off before resolution and
    percent-decoded (``unquote``) afterwards, so ``a%20b.html`` and ``#a%20b``
    match real files / ids. A trailing-slash path is a DIRECTORY: it resolves
    to ``<dir>/index.html`` and a missing index is ``dir_index_missing``, not
    ``link_file_missing``. An empty relative path with a query/fragment
    (``href="?x=1"``, ``href="#frag"``) means the page ITSELF; ``href="/"``
    means ``<root>/index.html``.
  * **Anchor target set** of a page = EVERY ``id`` attribute (any element —
    a browser resolves a fragment to any id, not only headings) UNION legacy
    ``<a name="...">`` (w305 law). Heading ids (``h1``..``h6``) plus legacy
    names are the EXPECTED landing spots; a fragment that resolves to any
    other id is the soft warning ``anchor_not_heading``.
  * **Orphan law.** In-degree counts inbound relative links that resolve to an
    EXISTING file, excluding self-edges. A discovered page with zero inbound
    edges is ``orphan_page``. ``index.html`` is not exempt: an unreferenced
    index is still unreachable by click. A single-page corpus is exempt — with
    no other page there is nothing that could link to it, so the finding would
    be vacuous.
  * **Violations vs warnings.** Both are ``{page, ref, line, kind, detail}``
    with ``line`` the 1-based tag line (``HTMLParser.getpos()[0]``, which is
    already 1-based; ``0`` for page-level findings), sorted by
    ``(page, line, kind, ref)`` so repeated runs are byte-identical. Hard
    violations (``VIOLATION_KINDS``) gate the exit code; warnings
    (``WARNING_KINDS``) get their own table and never do.
  * **Markdown law.** Cells are pipe-escaped (``|`` → ``\\|``) and newlines
    collapsed, so a raw ``|`` inside an href cannot break the table.
    Zero violations renders a one-line notice instead of an empty table; the
    warnings table is omitted entirely when there are none.

Exit codes: ``0`` = clean, ``2`` = violations found OR no pages discovered
(no-pages prints a ``No HTML pages`` notice on stderr), ``1`` = usage/IO error.

CLI:
    --root PATH     HTML root directory (default: portfolio ``site/``)
    --pattern GLOB  page glob, matched recursively (default: ``*.html``)
    --out PATH      write the Markdown report to PATH instead of stdout
    --json          print the JSON payload instead of Markdown
    --report        print a JSON summary to stderr
                    {schema l3-portfolio/link-anchor-report/v1, root, pattern,
                     pages, refs_checked, refs_skipped, violations, by_kind,
                     orphan_pages, md_sha256} sort_keys

Pure functions (``audit``, ``render_md``, ``resolve_ref``, ``parse_page``) are
importable for pytest pins (see ``test_check_link_anchors.py``).
"""

from __future__ import annotations

import argparse
import hashlib
import html.parser
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote, urlsplit

REPO = Path(__file__).resolve().parent.parent
DEFAULT_ROOT = REPO / "site"
DEFAULT_PATTERN = "*.html"
SCHEMA = "l3-portfolio/link-anchor-report/v1"

HEADING_TAGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})

# ref prefix -> skip-class label. Order matters: scheme checks before the
# bare-fragment check is handled upstream in resolve_ref.
SKIP_PREFIXES: Tuple[Tuple[str, str], ...] = (
    ("data:", "data"),
    ("mailto:", "mailto"),
    ("tel:", "tel"),
    ("javascript:", "javascript"),
    ("http:", "http"),
    ("https:", "https"),
    ("//", "protocol-relative"),
)

VIOLATION_KINDS: Tuple[str, ...] = (
    "link_file_missing",
    "dir_index_missing",
    "anchor_unresolved",
    "duplicate_anchor",
    "orphan_page",
    "read_error",
)

# Soft findings: the link lands, but somewhere a reader would not expect.
# Reported in their own table and NOT counted toward the rc-2 gate.
WARNING_KINDS: Tuple[str, ...] = ("anchor_not_heading",)


class _PageParser(html.parser.HTMLParser):
    """Collect ``<a href>`` refs plus every ``id`` and legacy ``<a name>``."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: List[Tuple[str, int]] = []
        self.ids: List[Tuple[str, int]] = []
        self.heading_ids: List[Tuple[str, int]] = []
        self.names: List[Tuple[str, int]] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[Optional[str], Optional[str]]]) -> None:
        # HTMLParser.lineno starts at 1, so getpos()[0] is ALREADY 1-based.
        line = self.getpos()[0]
        bag: Dict[str, Optional[str]] = {}
        for key, value in attrs:
            if key is not None:
                bag[key] = value
        if tag == "a":
            href = bag.get("href")
            if href is not None:
                self.links.append((href, line))
            name = bag.get("name")
            if name:
                self.names.append((name, line))
        ident = bag.get("id")
        if ident:
            # A browser resolves a fragment to ANY element id, not only a
            # heading — so every id is a legal anchor target. Heading ids are
            # tracked separately so a link that lands off-heading (e.g. a
            # skip-link onto ``<main id="main">``) is reported as a WARNING
            # instead of being masked as clean or over-reported as broken.
            self.ids.append((ident, line))
            if tag in HEADING_TAGS:
                self.heading_ids.append((ident, line))


def parse_page(
    path: Path,
) -> Tuple[
    List[Tuple[str, int]],
    List[Tuple[str, int]],
    List[Tuple[str, int]],
    List[Tuple[str, int]],
    Optional[str],
]:
    """Parse one HTML file.

    Returns ``(links, ids, heading_ids, names, error)``; each list holds
    ``(value, 1-based line)`` pairs and ``error`` is ``None`` on success.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [], [], [], [], f"{type(exc).__name__}: {exc}"
    parser = _PageParser()
    try:
        parser.feed(text)
        parser.close()
    except Exception as exc:  # HTMLParser is lenient; never kill the audit
        return (
            parser.links,
            parser.ids,
            parser.heading_ids,
            parser.names,
            f"parse: {type(exc).__name__}: {exc}",
        )
    return parser.links, parser.ids, parser.heading_ids, parser.names, None


def resolve_ref(
    page_path: Path,
    root: Path,
    ref: str,
) -> Tuple[Optional[Path], Optional[str], Optional[str]]:
    """Resolve one ``href`` against its page.

    Returns ``(target_path, fragment, skip_class)``. ``target_path`` is ``None``
    exactly when ``skip_class`` is set (external / non-file class). ``fragment``
    is percent-decoded and ``None`` when the ref carries no ``#``.
    """
    value = (ref or "").strip()
    if not value:
        return None, None, "empty"
    if value.startswith("#"):
        fragment = unquote(value[1:])
        if not fragment:
            return None, None, "scroll-top"
        return page_path, fragment, None
    for prefix, label in SKIP_PREFIXES:
        if value.lower().startswith(prefix):
            return None, None, label

    split = urlsplit(value)
    raw_path = unquote(split.path)
    fragment = unquote(split.fragment) if split.fragment else None
    if raw_path.startswith("/"):
        base = root
        rel = raw_path.lstrip("/")
    else:
        base = page_path.parent
        rel = raw_path
    if not rel:
        # "href=/'" -> root index; "href=?x" / "href=#f" -> the page itself.
        if base == root and split.path.startswith("/"):
            return _norm(root / "index.html"), fragment, None
        return page_path, fragment, None
    if rel.endswith("/"):
        return _norm(base / rel / "index.html"), fragment, None
    return _norm(base / rel), fragment, None


def _norm(path: Path) -> Path:
    """Collapse ``.``/``..`` segments so ``sub/../index.html`` == ``index.html``.

    Without this a cross-directory relative ref normalizes to a relpath that
    matches neither the page inventory nor the anchor index.
    """
    return Path(os.path.normpath(str(path)))


def _violation(
    page: str,
    ref: str,
    line: int,
    kind: str,
    detail: str,
) -> Dict[str, Any]:
    return {"page": page, "ref": ref, "line": line, "kind": kind, "detail": detail}


def audit(root: Path, pattern: str = DEFAULT_PATTERN) -> Dict[str, Any]:
    """Walk ``root`` and audit every page against every other page.

    Pure and deterministic: pages are discovered sorted by POSIX relpath and
    violations are sorted by ``(page, line, kind, ref)``.
    """
    root = Path(root).resolve()
    page_paths = sorted(root.rglob(pattern), key=lambda p: p.as_posix())

    pages: List[Dict[str, Any]] = []
    anchors_by_page: Dict[str, set] = {}
    headings_by_page: Dict[str, set] = {}
    violations: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []
    refs_checked = 0
    refs_skipped: Dict[str, int] = {}
    inbound: Dict[str, int] = {p.relative_to(root).as_posix(): 0 for p in page_paths}

    parsed: List[Tuple[str, Path, List[Tuple[str, int]], Optional[str]]] = []

    # Pass A — parse EVERY page first so each anchor set is complete before a
    # single ref is resolved. A page that sorts after its referrer (rglob order
    # is lexical, links are not) still resolves its fragments.
    for page_path in page_paths:
        rel = page_path.relative_to(root).as_posix()
        links, ids, heading_ids, names, error = parse_page(page_path)
        anchors_by_page[rel] = {v for v, _ in ids} | {v for v, _ in names}
        headings_by_page[rel] = {v for v, _ in heading_ids} | {v for v, _ in names}
        parsed.append((rel, page_path, links, error))

        seen: Dict[str, int] = {}
        for ident, line in ids + names:
            if ident in seen:
                violations.append(
                    _violation(
                        rel,
                        f"#{ident}",
                        line,
                        "duplicate_anchor",
                        f"id/name '{ident}' already defined at line {seen[ident]}",
                    )
                )
            else:
                seen[ident] = line

        if error is not None:
            violations.append(_violation(rel, "", 0, "read_error", error))
        pages.append(
            {
                "path": rel,
                "anchors": 0 if error is not None else len(anchors_by_page[rel]),
                "outbound": len(links),
                "inbound": 0,
                "error": error,
            }
        )

    # Pass B — resolve refs against the now-complete corpus.
    for rel, page_path, links, error in parsed:
        if error is not None:
            continue
        for ref, line in links:
            target, fragment, skip = resolve_ref(page_path, root, ref)
            if skip is not None:
                refs_skipped[skip] = refs_skipped.get(skip, 0) + 1
                continue
            refs_checked += 1
            assert target is not None
            inside = target.is_relative_to(root)
            target_rel = target.relative_to(root).as_posix() if inside else None
            if not inside or not target.is_file():
                kind = (
                    "dir_index_missing"
                    if urlsplit(ref.strip()).path.endswith("/")
                    else "link_file_missing"
                )
                violations.append(
                    _violation(
                        rel,
                        ref,
                        line,
                        kind,
                        f"resolved to '{target_rel or target}' which is not a file",
                    )
                )
                continue
            if target_rel in inbound and target_rel != rel:
                inbound[target_rel] += 1
            if fragment is not None:
                if fragment not in anchors_by_page.get(target_rel, set()):
                    violations.append(
                        _violation(
                            rel,
                            ref,
                            line,
                            "anchor_unresolved",
                            f"#{fragment} is not an id/name of '{target_rel}'",
                        )
                    )
                elif fragment not in headings_by_page.get(target_rel, set()):
                    warnings.append(
                        _violation(
                            rel,
                            ref,
                            line,
                            "anchor_not_heading",
                            f"#{fragment} lands on a non-heading element of '{target_rel}'",
                        )
                    )

    # A single-page corpus is exempt from the orphan law (see module docstring).
    if len(page_paths) >= 2:
        for rel, count in sorted(inbound.items()):
            if count == 0:
                violations.append(
                    _violation(rel, "", 0, "orphan_page", "no inbound relative link from any page")
                )
            for entry in pages:
                if entry["path"] == rel:
                    entry["inbound"] = count

    sort_key = lambda v: (v["page"], v["line"], v["kind"], v["ref"])  # noqa: E731
    violations.sort(key=sort_key)
    warnings.sort(key=sort_key)
    by_kind: Dict[str, int] = {}
    for violation in violations:
        by_kind[violation["kind"]] = by_kind.get(violation["kind"], 0) + 1
    warning_kinds: Dict[str, int] = {}
    for warning in warnings:
        warning_kinds[warning["kind"]] = warning_kinds.get(warning["kind"], 0) + 1

    return {
        "root": str(root),
        "pattern": pattern,
        "no_pages": not page_paths,
        "pages": pages,
        "refs_checked": refs_checked,
        "refs_skipped": dict(sorted(refs_skipped.items())),
        "violations": violations,
        "by_kind": dict(sorted(by_kind.items())),
        "warnings": warnings,
        "warning_kinds": dict(sorted(warning_kinds.items())),
        "orphan_pages": sorted(r for r, c in inbound.items() if c == 0),
    }


def _cell(value: Any) -> str:
    """Markdown table cell escape: pipes escaped, newlines collapsed."""
    text = str(value)
    return text.replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def render_md(result: Dict[str, Any]) -> str:
    """Render the audit result as a deterministic Markdown diagnostic report."""
    pages = result["pages"]
    violations = result["violations"]
    lines: List[str] = []
    lines.append(f"# Link & anchor audit — {len(pages)} page(s)")
    lines.append("")
    lines.append(f"- Root: `{_cell(result['root'])}`")
    lines.append(f"- Pattern: `{_cell(result['pattern'])}`")
    lines.append(f"- Pages scanned: {len(pages)}")
    lines.append(f"- Internal refs checked: {result['refs_checked']}")
    skipped = result["refs_skipped"]
    if skipped:
        skipped_text = ", ".join(f"{k}={v}" for k, v in skipped.items())
        lines.append(f"- Refs skipped by class: {skipped_text}")
    lines.append(f"- Violations: {len(violations)}")
    if violations:
        kinds = ", ".join(f"{k}={v}" for k, v in result["by_kind"].items())
        lines.append(f"- By kind: {kinds}")
    warnings = result["warnings"]
    lines.append(f"- Warnings: {len(warnings)}")
    if warnings:
        wkind = ", ".join(f"{k}={v}" for k, v in result["warning_kinds"].items())
        lines.append(f"- Warning kinds: {wkind}")
    if result["orphan_pages"]:
        lines.append(f"- Orphan pages: {', '.join(result['orphan_pages'])}")
    lines.append("")

    lines.append("## Violations")
    lines.append("")
    if not violations:
        lines.append(
            "_No violations — every relative link resolves to a file and "
            "every fragment matches a heading id or legacy anchor name._"
        )
    else:
        lines.append("| # | Page | Ref | Line | Kind | Detail |")
        lines.append("|---:|---|---|---:|---|---|")
        for index, violation in enumerate(violations, start=1):
            lines.append(
                "| {n} | `{page}` | `{ref}` | {line} | `{kind}` | {detail} |".format(
                    n=index,
                    page=_cell(violation["page"]),
                    ref=_cell(violation["ref"]) or "—",
                    line=violation["line"],
                    kind=_cell(violation["kind"]),
                    detail=_cell(violation["detail"]),
                )
            )
    lines.append("")
    if warnings:
        lines.append("## Warnings")
        lines.append("")
        lines.append(
            "_Fragments that resolve to a non-heading element — the link "
            "lands, but not on a heading._"
        )
        lines.append("")
        lines.append("| # | Page | Ref | Line | Kind | Detail |")
        lines.append("|---:|---|---|---:|---|---|")
        for index, warning in enumerate(warnings, start=1):
            lines.append(
                "| {n} | `{page}` | `{ref}` | {line} | `{kind}` | {detail} |".format(
                    n=index,
                    page=_cell(warning["page"]),
                    ref=_cell(warning["ref"]) or "—",
                    line=warning["line"],
                    kind=_cell(warning["kind"]),
                    detail=_cell(warning["detail"]),
                )
            )
        lines.append("")

    lines.append("## Page inventory")
    lines.append("")
    lines.append("| Page | Anchors | Outbound refs | Inbound links |")
    lines.append("|---|---:|---:|---:|")
    for entry in pages:
        lines.append(
            "| `{path}` | {anchors} | {outbound} | {inbound} |".format(
                path=_cell(entry["path"]),
                anchors=entry["anchors"],
                outbound=entry["outbound"],
                inbound=entry["inbound"],
            )
        )
    if not pages:
        lines.append("| _none_ | 0 | 0 | 0 |")
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Multi-page internal link & anchor audit -> Markdown report.",
    )
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="HTML root directory")
    parser.add_argument("--pattern", default=DEFAULT_PATTERN, help="page glob (recursive)")
    parser.add_argument("--out", type=Path, default=None, help="write Markdown to PATH")
    parser.add_argument("--json", action="store_true", help="print the JSON payload")
    parser.add_argument("--report", action="store_true", help="print a JSON summary to stderr")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"error: root is not a directory: {root}", file=sys.stderr)
        return 1

    result = audit(root, args.pattern)
    markdown = render_md(result)

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(markdown, encoding="utf-8")

    payload: Dict[str, Any] = {
        "schema": SCHEMA,
        "root": result["root"],
        "pattern": result["pattern"],
        "pages": len(result["pages"]),
        "refs_checked": result["refs_checked"],
        "refs_skipped": result["refs_skipped"],
        "violations": result["violations"],
        "by_kind": result["by_kind"],
        "warnings": result["warnings"],
        "warning_kinds": result["warning_kinds"],
        "orphan_pages": result["orphan_pages"],
        "md_sha256": hashlib.sha256(markdown.encode("utf-8")).hexdigest(),
    }

    if args.json:
        print(json.dumps(payload, sort_keys=True, indent=2))
    elif args.out is None:
        sys.stdout.write(markdown)

    if args.report:
        report = {
            key: value
            for key, value in payload.items()
            if key not in ("violations", "warnings")
        }
        report["n_violations"] = len(result["violations"])
        report["n_warnings"] = len(result["warnings"])
        print(json.dumps(report, sort_keys=True), file=sys.stderr)

    if result["no_pages"]:
        print(f"No HTML pages under {root} (pattern {args.pattern})", file=sys.stderr)
        return 2
    return 2 if result["violations"] else 0


if __name__ == "__main__":
    raise SystemExit(main())