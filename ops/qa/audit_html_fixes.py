#!/usr/bin/env python3
"""audit_html_fixes.py — static-site broken-link & anchor auditor (HTML→MD).

Fills the gap the lane's existing checkers leave. ``tools/check_anchor_fragments.py``
(w305) owns fragment resolution but emits JSON; ``tools/check_link_anchors.py``
(w320-era) owns the corpus link graph + orphans but never looks at ids as a fix
list or at ``<img>`` alt text. Neither produces the artifact a portfolio owner
actually wants: ONE prioritized Markdown fix table saying, per page, exactly
what to repair and in what order.

This auditor walks a synthetic (or live) local HTML corpus and emits that table:

  P1  missing_href        — relative ``<a href>`` target file does not exist
  P1  missing_dir_index   — trailing-slash href resolves to a dir with no index.html
  P1  page_unreadable     — page could not be read/decoded
  P2  duplicate_id        — same ``id`` defined twice in one page (ambiguous anchors)
  P3  img_alt_missing     — ``<img>`` with no ``alt`` attribute at all

Contract (stdlib only, read-only, deterministic, offline):

  * **Parsing** uses ``html.parser.HTMLParser`` (``convert_charrefs=True``):
    tag/attribute names lowercased by the parser, so ``<A HREF=..>`` and
    ``<IMG SRC=..>`` behave like lowercase; single/unquoted/bare attributes
    parse for free; entity refs in attribute values arrive unescaped
    (``a&amp;b.html`` → ``a&b.html``). ``<img/>`` self-closing form handled.
  * **Href classes.** Audited: relative hrefs only. Skipped, never violations:
    empty/None, bare ``#`` (scroll-to-top), any ``scheme:`` prefix
    (``http:``, ``https:``, ``mailto:``, ``tel:``, ``data:``, ``javascript:``),
    protocol-relative ``//host``.
  * **Resolution law.** ``?query`` and ``#fragment`` split off before
    resolution; the path is percent-decoded (``unquote``) afterwards so
    ``a%20b.html`` matches a real ``a b.html``. A relative path resolves
    against the REFERENCING PAGE's own directory; a ``/``-leading path
    resolves against the ROOT. An empty path with query/fragment (``?x=1``)
    means the page ITSELF. A trailing-slash path is a DIRECTORY: it must
    carry ``index.html`` or the finding is ``missing_dir_index``.
  * **Id law.** Every non-empty ``id`` attribute on any element is collected
    per page (a browser resolves fragments to any id, not only headings).
    Ids are case-SENSITIVE (``Id`` != ``id``). First occurrence wins; each
    later occurrence is one ``duplicate_id`` finding carrying the first line.
  * **Alt law.** ``alt=""`` is PRESENT (decorative image, legal); only a
    wholly missing ``alt`` attribute is ``img_alt_missing``.
  * **Priority law.** P1 = reader cannot navigate / page lost; P2 = anchor
    ambiguity; P3 = accessibility polish. Rows sort by
    ``(priority, page, line, kind, target)`` so repeated runs are
    byte-identical. Pages sort by root-relative path.
  * **Markdown law.** Cells are pipe-escaped (``|`` → ``\\|``) and newlines
    collapsed. Zero findings renders a one-line CLEAN notice instead of an
    empty table.
  * **No clock.** No timestamp anywhere; determinism is exact by construction.

CLI:
    --root PATH     HTML root to scan (default: ``site`` under the repo root
                    two levels up from this tool; discovered recursively,
                    ``*.html`` and ``*.htm``, sorted)
    --json          print the JSON payload instead of the Markdown table
                    {root, pages, findings, counts_by_kind, counts_by_priority}
    --out PATH      ALSO write the Markdown table bytes to PATH (stdout is
                    unchanged; file bytes == stdout bytes)
"""

from __future__ import annotations

import argparse
import html.parser
import json
import os
import re
import sys
from urllib.parse import unquote, urlsplit

SCHEMA = "l3-portfolio/audit-html-fixes/v1"
PRIORITY_OF_KIND = {
    "missing_href": 1,
    "missing_dir_index": 1,
    "page_unreadable": 1,
    "duplicate_id": 2,
    "img_alt_missing": 3,
}
PRIORITY_LABEL = {1: "P1", 2: "P2", 3: "P3"}

SKIPPED_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]*:")


FIX_TEXT = {
    "missing_href": "create the target file or repoint the href",
    "missing_dir_index": "add the directory's index.html or repoint the href",
    "page_unreadable": "fix the file's permissions or encoding",
    "duplicate_id": "rename or remove the duplicate id (first definition wins)",
    "img_alt_missing": 'add alt="" if decorative, else descriptive alt text',
}


class _PageCollector(html.parser.HTMLParser):
    """Collect per-page: (line, raw_href) links, (line, id) ids, (line, has_alt) imgs."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[int, str]] = []
        self.ids: list[tuple[int, str]] = []
        self.imgs: list[tuple[int, bool]] = []

    def _scan(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        line = self.getpos()[0]  # 1-based
        flat = {k.lower(): v for k, v in attrs}
        if tag == "a":
            href = flat.get("href")
            if href is not None:
                self.links.append((line, href))
        if flat.get("id"):
            self.ids.append((line, flat["id"]))
        if tag == "img":
            self.imgs.append((line, "alt" in flat))

    def handle_starttag(self, tag, attrs):
        self._scan(tag, attrs)

    def handle_startendtag(self, tag, attrs):
        self._scan(tag, attrs)


def _default_root() -> str:
    # repo root = two levels up from ops/qa/audit_html_fixes.py
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(os.path.dirname(os.path.dirname(here)), "site")


def discover_pages(root: str) -> list[str]:
    out: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            if name.endswith(".html") or name.endswith(".htm"):
                out.append(os.path.join(dirpath, name))
    out.sort(key=lambda p: os.path.relpath(p, root))
    return out


def _href_target(page_rel_dir: str, href: str, root: str) -> tuple[str, str] | None:
    """Return (kind_or_None, display_target_rel) for one audited href.

    kind None means CLEAN. display_target is root-relative posix style.
    """
    parts = urlsplit(href)
    path = parts.path
    if not path:
        # "?x=1" or "" — the page itself, which by construction exists.
        return None
    if path.endswith("/"):
        # directory reference: must carry index.html
        target = os.path.normpath(os.path.join(page_rel_dir, unquote(path)))
        if os.path.isfile(os.path.join(target, "index.html")):
            return None
        display = os.path.relpath(
            os.path.join(target, "index.html"), root
        ).replace(os.sep, "/")
        return ("missing_dir_index", display)
    target = os.path.normpath(os.path.join(page_rel_dir, unquote(path)))
    display = os.path.relpath(target, root).replace(os.sep, "/")
    if os.path.isfile(target):
        return None
    return ("missing_href", display)


def _leading_slash_target(path: str, root: str) -> str:
    return os.path.normpath(os.path.join(root, unquote(path.lstrip("/"))))


def audit_page(root: str, page: str) -> list[dict]:
    """Audit one page; findings carry root-relative page path."""
    page_rel = os.path.relpath(page, root).replace(os.sep, "/")
    try:
        with open(page, "r", encoding="utf-8-sig") as fh:
            text = fh.read()
    except (OSError, UnicodeDecodeError):
        return [
            {
                "priority": 1,
                "page": page_rel,
                "line": 0,
                "kind": "page_unreadable",
                "target": page_rel,
                "detail": "page could not be read or decoded as UTF-8",
                "fix": FIX_TEXT["page_unreadable"],
            }
        ]

    page_dir = os.path.dirname(page)
    collector = _PageCollector()
    try:
        collector.feed(text)
        collector.close()
    except Exception:  # malformed markup must not kill the audit
        pass

    findings: list[dict] = []

    seen_ids: dict[str, int] = {}
    for line, ident in collector.ids:
        if ident in seen_ids:
            findings.append(
                {
                    "priority": PRIORITY_OF_KIND["duplicate_id"],
                    "page": page_rel,
                    "line": line,
                    "kind": "duplicate_id",
                    "target": f"#{ident}",
                    "detail": f'id "{ident}" already defined at line {seen_ids[ident]}',
                    "fix": FIX_TEXT["duplicate_id"],
                }
            )
        else:
            seen_ids[ident] = line

    for line, has_alt in collector.imgs:
        if not has_alt:
            findings.append(
                {
                    "priority": PRIORITY_OF_KIND["img_alt_missing"],
                    "page": page_rel,
                    "line": line,
                    "kind": "img_alt_missing",
                    "target": f"line {line}",
                    "detail": "<img> has no alt attribute",
                    "fix": FIX_TEXT["img_alt_missing"],
                }
            )

    for line, href in collector.links:
        stripped = href.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("//"):
            continue
        if SKIPPED_SCHEME_RE.match(stripped):
            continue
        if stripped.startswith("/"):
            # root-relative: reuse the same file/dir law against the root
            parts = urlsplit(stripped)
            path = parts.path
            if not path:
                continue
            if path.endswith("/"):
                target = os.path.normpath(
                    os.path.join(root, unquote(path.lstrip("/")))
                )
                if not os.path.isfile(os.path.join(target, "index.html")):
                    display = os.path.relpath(
                        os.path.join(target, "index.html"), root
                    ).replace(os.sep, "/")
                    kind = "missing_dir_index"
                    det = f'href "{stripped}" resolves to a directory with no index.html'
                else:
                    kind, det = None, ""
            else:
                target = _leading_slash_target(path, root)
                display = os.path.relpath(target, root).replace(os.sep, "/")
                if os.path.isfile(target):
                    kind, det = None, ""
                else:
                    kind = "missing_href"
                    det = f'href "{stripped}" resolves to missing file {display}'
            if kind is not None:
                findings.append(
                    {
                        "priority": PRIORITY_OF_KIND[kind],
                        "page": page_rel,
                        "line": line,
                        "kind": kind,
                        "target": display,
                        "detail": det,
                        "fix": FIX_TEXT[kind],
                    }
                )
            continue
        result = _href_target(page_dir, stripped, root)
        if result is None:
            continue
        kind, display = result
        if kind == "missing_dir_index":
            det = f'href "{stripped}" resolves to a directory with no index.html'
        else:
            det = f'href "{stripped}" resolves to missing file {display}'
        findings.append(
            {
                "priority": PRIORITY_OF_KIND[kind],
                "page": page_rel,
                "line": line,
                "kind": kind,
                "target": display,
                "detail": det,
                "fix": FIX_TEXT[kind],
            }
        )

    return findings


def sort_findings(findings: list[dict]) -> list[dict]:
    return sorted(
        findings,
        key=lambda f: (f["priority"], f["page"], f["line"], f["kind"], f["target"]),
    )


def audit_root(root: str) -> tuple[list[str], list[dict]]:
    """Audit a root. Pages come back root-relative posix paths, sorted."""
    pages = discover_pages(root)
    findings: list[dict] = []
    for page in pages:
        findings.extend(audit_page(root, page))
    rel = [os.path.relpath(p, root).replace(os.sep, "/") for p in pages]
    return rel, sort_findings(findings)


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def render_markdown(root: str, pages: list[str], findings: list[dict]) -> str:
    lines: list[str] = []
    lines.append(f"# HTML fix table — {_cell(root)}")
    lines.append("")
    if not pages:
        lines.append("**NO PAGES** — no ``*.html``/``*.htm`` files discovered under the root.")
        lines.append("")
        return "\n".join(lines)
    counts: dict[str, int] = {}
    for f in findings:
        counts[f["kind"]] = counts.get(f["kind"], 0) + 1
    lines.append(
        f"Scanned **{len(pages)}** page(s). Findings: **{len(findings)}**"
        + (
            " ("
            + ", ".join(
                f"{PRIORITY_LABEL[PRIORITY_OF_KIND[k]]} {k} ×{n}"
                for k, n in sorted(counts.items(), key=lambda kv: (PRIORITY_OF_KIND[kv[0]], kv[0]))
            )
            + ")"
            if counts
            else "."
        )
    )
    lines.append("")
    if not findings:
        lines.append(f"**CLEAN** — 0 findings across {len(pages)} page(s).")
        lines.append("")
        return "\n".join(lines)
    lines.append("| Pri | Page | Line | Kind | Target | Detail | Fix |")
    lines.append("|---|---|---|---|---|---|---|")
    for f in findings:
        lines.append(
            "| {pri} | {page} | {line} | {kind} | {target} | {detail} | {fix} |".format(
                pri=PRIORITY_LABEL[f["priority"]],
                page=_cell(f["page"]),
                line=f["line"],
                kind=_cell(f["kind"]),
                target=_cell(f["target"]),
                detail=_cell(f["detail"]),
                fix=_cell(f["fix"]),
            )
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Static-site broken-link & anchor auditor: missing relative hrefs, "
        "duplicate element ids, missing img alt -> prioritized Markdown fix table."
    )
    ap.add_argument("--root", default=_default_root(), help="HTML root to scan (default: repo site/)")
    ap.add_argument("--json", action="store_true", help="print the JSON payload instead of Markdown")
    ap.add_argument("--out", default=None, help="also write the Markdown table to PATH")
    args = ap.parse_args(argv)

    root = args.root
    if not os.path.isdir(root):
        print(f"audit_html_fixes: root not a directory: {root}", file=sys.stderr)
        return 1

    pages, findings = audit_root(root)

    if args.json:
        counts_by_kind: dict[str, int] = {}
        counts_by_priority: dict[str, int] = {}
        for f in findings:
            counts_by_kind[f["kind"]] = counts_by_kind.get(f["kind"], 0) + 1
            plabel = PRIORITY_LABEL[f["priority"]]
            counts_by_priority[plabel] = counts_by_priority.get(plabel, 0) + 1
        payload = {
            "schema": SCHEMA,
            "root": root,
            "pages": pages,
            "findings": findings,
            "counts_by_kind": counts_by_kind,
            "counts_by_priority": counts_by_priority,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=1))
    else:
        md = render_markdown(root, pages, findings)
        print(md, end="")
        if args.out:
            try:
                with open(args.out, "w", encoding="utf-8") as fh:
                    fh.write(md)
            except OSError as exc:
                print(f"audit_html_fixes: cannot write --out: {exc}", file=sys.stderr)
                return 1

    if not pages:
        return 2
    return 2 if findings else 0


if __name__ == "__main__":
    sys.exit(main())