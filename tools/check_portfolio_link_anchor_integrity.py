#!/usr/bin/env python3
"""check_portfolio_link_anchor_integrity.py — unified internal reference
integrity checker for a static HTML portfolio (recursive, offline).

Why this exists. Four sibling checkers each own one slice of "does every
internal reference resolve", and none of them covers the whole surface:

  * ``tools/check_internal_links.py``      top-level ``site/*.html`` only;
                                           ``href`` + ``src``; file existence
                                           plus fragments. Misses every
                                           nested page (``case-studies/``,
                                           ``oss-tools/``, ``reports/``).
  * ``tools/check_relative_path_depth.py`` recursive, but again only
                                           ``href`` + ``src``.
  * ``tools/check_anchor_fragments.py``    recursive fragment resolution for
                                           ``href`` only, plus duplicate ids.
  * ``tools/check_link_anchors.py``        ``<a href>`` only, Markdown report.

The classes none of them audits are exactly the ones that break silently,
because a missing asset is a blank box rather than a visible error:

  * ``video@poster``, ``video@src``, ``audio@src``, ``source@src``,
    ``source@srcset``, ``track@src``  — media sidecars and captions.
  * ``img@srcset`` / ``link@imagesrcset`` — responsive candidate lists.
  * ``object@data``, ``form@action``, ``button@formaction`` — embedded
    documents and form endpoints.
  * CSS ``url()`` references in ``style`` attributes, ``<style>`` blocks and
    SVG presentation attributes (``fill``, ``stroke``, ``filter``,
    ``clip-path``, ``mask``, ``marker-start`` / ``marker-mid`` /
    ``marker-end``). A fragment-only ``url(#id)`` that names no id renders
    NOTHING: an arrowhead, gradient, filter or clip silently disappears with
    no console error. ``tools/check_media_poster_dimensions.py`` explicitly
    leaves "poster unresolved" to another tool; no tool had taken it.

Contract (stdlib only, read-only, deterministic, **zero network**):

  * **No network, ever.** External references (any URL with a scheme,
    protocol-relative ``//host``) are classified ``skipped_external`` and
    counted, never fetched. The module imports no ``socket``, ``http``,
    ``urllib.request`` or third-party client, so a clean run cannot have
    touched the network.
  * **Parsing** uses ``html.parser.HTMLParser`` for tags/attributes (so
    ``<A HREF>``, unquoted and single-quoted attributes, and entity-unescaped
    values all parse), plus a ``url()`` regex over CSS contexts only — never
    over raw page text, which is how ``window.location.href`` inside
    JavaScript gets mistaken for a stylesheet reference.
  * **Ref classes** are ``<tag>@<attr>`` pairs; the class is part of every
    violation so a finding says which attribute broke.
  * **Resolution law.** A relative path resolves against the *referencing
    page's own directory*; a ``/``-leading path resolves against the ROOT.
    ``?query`` and ``#fragment`` are split off before resolution and the path
    is percent-decoded (``unquote``) afterwards. Path segments are normalised
    in memory (no filesystem access), so a ref that climbs above the root is
    ``escapes_root`` rather than an existence probe outside the tree. A
    trailing-slash path is a DIRECTORY: it must contain ``index.html`` or it
    is ``dir_no_index`` (not ``missing_file``). Matching is case-sensitive,
    as on a Linux static host.
  * **Fragment law.** ``#frag`` with no path resolves in the page's own
    target set; a fragment on an ``.html``/``.htm`` target resolves in that
    target's set. A page's target set = every ``id`` attribute (any element —
    a browser resolves a fragment to any id, not only headings) UNION legacy
    ``<a name="...">``. Bare ``href="#"`` (scroll-to-top) and empty refs are
    skipped. Fragments on non-HTML targets (``x.svg#id``, ``x.pdf#page=2``)
    are skipped: intra-SVG and PDF fragment grammars are not id lookups.
  * **srcset law.** Candidates are comma-separated ``url [descriptor]``
    pairs. ``data:`` URIs are neutralised before splitting (they legally
    contain commas), and the first whitespace-delimited token of each
    candidate is the URL. Descriptors are not validated here — that is
    ``tools/check_srcset.py``'s and ``tools/check_img_srcset_ladder.py``'s job.
  * **CSS url() law.** Only ``url(#id)`` (fragment-only) and relative/root
    paths are audited. Fragment-only references must name an id in the SAME
    document. ``url()`` with no argument is skipped.

Violation kinds (each ``{file, line, kind, class, ref, detail}``, sorted by
``(file, line, kind, class, ref)``; ``line`` is the 1-based tag line, 0 for
corpus-level findings):
    missing_file            target path does not exist under the root
    escapes_root            ``../`` climbs above the root
    dir_no_index            trailing-slash target has no ``index.html``
    fragment_unresolved     fragment names no id/name in the target page
    css_fragment_unresolved ``url(#id)`` names no id/name in the same page
    duplicate_id            id defined more than once in one page
    read_error              page unreadable (line 0)

Exit codes: 0 = clean, 2 = violations found, 1 = usage / IO error.

CLI:
    --root PATH      HTML root (default: portfolio ``site/``)
    --json           print the JSON payload
                     {schema, root, includes, excludes, files, refs,
                      violations, by_kind}
    --include GLOB   repeatable; scan only root-relative fnmatch globs
    --exclude GLOB   repeatable; drop root-relative fnmatch globs

Schema: ``l3-portfolio/link-anchor-integrity/v1``.

Importable API: ``parse_srcset``, ``collect_page``, ``scan``, ``iter_html``.
No git, no network, no writes, no clock.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import unquote, urlsplit

SCHEMA = "l3-portfolio/link-anchor-integrity/v1"

# Attributes that carry a single URL reference, keyed by tag. A tag not
# listed here contributes no URL references (cite= is metadata, never
# fetched; longdesc/background are obsolete and absent from the corpus).
SINGLE_REF_ATTRS: Dict[str, Tuple[str, ...]] = {
    "a": ("href",),
    "area": ("href",),
    "audio": ("src",),
    "button": ("formaction",),
    "embed": ("src",),
    "form": ("action",),
    "iframe": ("src",),
    "img": ("src",),
    "input": ("formaction", "src"),
    "link": ("href",),
    "object": ("data",),
    "script": ("src",),
    "source": ("src",),
    "track": ("src",),
    "video": ("poster", "src"),
}

# Candidate-list attributes.
SRCSET_ATTRS: Dict[str, Tuple[str, ...]] = {
    "img": ("srcset",),
    "source": ("srcset",),
    "link": ("imagesrcset",),
}

# SVG presentation attributes whose value may be a url(#id) reference.
SVG_URL_ATTRS = frozenset(
    ("clip-path", "fill", "filter", "marker", "marker-end", "marker-mid",
     "marker-start", "mask", "stroke")
)

_URL_FN = re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)"']*))\s*\)""", re.I)
_DATA_URI = re.compile(r"data:[^\s]+", re.I)


def parse_srcset(value: str) -> List[str]:
    """Candidate URLs of a srcset/imagesrcset attribute, in order.

    ``data:`` URIs are replaced by an opaque token before splitting so a
    comma inside a data URI cannot split a candidate; the caller skips them
    as external-class refs. The URL is the first whitespace-delimited token
    of each candidate; descriptors are ignored here.
    """
    if not value:
        return []
    neutral = _DATA_URI.sub("data:__opaque__", value)
    out: List[str] = []
    for chunk in neutral.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        out.append(chunk.split()[0])
    return out


class _Page(HTMLParser):
    """Collects ids, legacy names, URL refs and CSS url() refs with lines."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: List[Tuple[int, str]] = []
        self.names: List[Tuple[int, str]] = []
        self.refs: List[Tuple[int, str, str]] = []  # (line, class, value)
        self._style_depth = 0
        self._style_line = 0
        self._style_buf: List[str] = []

    # -- tags -----------------------------------------------------------
    def handle_starttag(self, tag: str, attrs: Sequence[Tuple[str, Optional[str]]]) -> None:
        line = self.getpos()[0]
        bag = {k.lower(): (v if v is not None else "") for k, v in attrs}
        if bag.get("id"):
            self.ids.append((line, bag["id"]))
        if tag == "a" and bag.get("name"):
            self.names.append((line, bag["name"]))
        for attr in SINGLE_REF_ATTRS.get(tag, ()):
            if attr in bag:
                self.refs.append((line, "%s@%s" % (tag, attr), bag[attr]))
        for attr in SRCSET_ATTRS.get(tag, ()):
            if attr in bag:
                for url in parse_srcset(bag[attr]):
                    self.refs.append((line, "%s@%s" % (tag, attr), url))
        for key, value in bag.items():
            if key == "style" or key in SVG_URL_ATTRS:
                for ref in _css_urls(value):
                    self.refs.append((line, "%s@css-url" % tag, ref))
        if tag == "style":
            self._style_depth = 1
            self._style_line = line
            self._style_buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "style" and self._style_depth:
            self._style_depth = 0
            for ref in _css_urls("".join(self._style_buf)):
                self.refs.append((self._style_line, "style-block@css-url", ref))
            self._style_buf = []

    def handle_data(self, data: str) -> None:
        if self._style_depth:
            self._style_buf.append(data)

    # -- derived --------------------------------------------------------
    def target_set(self) -> set:
        return {v for _, v in self.ids} | {v for _, v in self.names}

    def duplicate_ids(self) -> List[Tuple[int, str, int]]:
        """(line_of_repeat, id, first_line) for ids defined more than once."""
        first: Dict[str, int] = {}
        dups: List[Tuple[int, str, int]] = []
        for line, value in self.ids:
            if value in first:
                dups.append((line, value, first[value]))
            else:
                first[value] = line
        return dups


def _css_urls(css: str) -> List[str]:
    if not css or "url(" not in css.lower():
        return []
    return [(m.group(1) or m.group(2) or m.group(3) or "").strip()
            for m in _URL_FN.finditer(css)]


def iter_html(root: Path, includes: Sequence[str], excludes: Sequence[str]) -> List[Path]:
    """Root-relative-sorted ``.html``/``.htm`` pages, filtered by fnmatch globs.

    The suffix test is case-insensitive (``A.HTML`` is a page), matching how a
    static host serves the file and how ``handle_starttag`` lowercases tags.
    """
    out: List[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in (".html", ".htm"):
            continue
        rel = path.relative_to(root).as_posix()
        if includes and not any(fnmatch.fnmatch(rel, g) for g in includes):
            continue
        if excludes and any(fnmatch.fnmatch(rel, g) for g in excludes):
            continue
        out.append(path)
    return out


def _normalise(root_rel_base: str, path: str) -> Optional[str]:
    """Root-relative normalised path, or None when it climbs above the root.

    Pure string arithmetic: no filesystem access, so a symlink or an
    unreadable parent cannot change the answer.
    """
    segments: List[str] = []
    for segment in (root_rel_base + "/" + path if root_rel_base else path).split("/"):
        if segment in ("", "."):
            continue
        if segment == "..":
            if not segments:
                return None
            segments.pop()
        else:
            segments.append(segment)
    return "/".join(segments)


def collect_page(path: Path) -> _Page:
    parser = _Page()
    parser.feed(path.read_text(encoding="utf-8", errors="ignore"))
    parser.close()
    return parser


def _violation(file: str, line: int, kind: str, cls: str, ref: str, detail: str) -> Dict[str, Any]:
    return {"file": file, "line": line, "kind": kind, "class": cls,
            "ref": ref, "detail": detail}


def scan(root: Path, includes: Optional[Sequence[str]] = None,
         excludes: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    """Audit every page under ``root``. Never writes, never fetches."""
    includes = list(includes or [])
    excludes = list(excludes or [])
    pages = iter_html(root, includes, excludes)
    violations: List[Dict[str, Any]] = []
    parsed: Dict[str, _Page] = {}
    counts: Dict[str, int] = {"total": 0, "local": 0, "skipped_external": 0,
                              "skipped_empty": 0, "skipped_non_html_fragment": 0}
    by_class: Dict[str, int] = {}
    targets_total = 0

    for page in pages:
        rel_page = page.relative_to(root).as_posix()
        try:
            parsed[rel_page] = collect_page(page)
        except OSError as exc:
            violations.append(_violation(rel_page, 0, "read_error", "", "",
                                         "%s: %s" % (type(exc).__name__, exc)))
            continue

    for page in pages:
        rel_page = page.relative_to(root).as_posix()
        parser = parsed.get(rel_page)
        if parser is None:
            continue
        targets_total += len(parser.target_set())
        for line, dup_id, first_line in parser.duplicate_ids():
            violations.append(_violation(
                rel_page, line, "duplicate_id", "id", dup_id,
                "id %r first defined at line %d" % (dup_id, first_line)))

        base = page.parent.relative_to(root).as_posix()
        base = "" if base == "." else base
        own_targets = parser.target_set()

        for line, cls, raw in parser.refs:
            counts["total"] += 1
            by_class[cls] = by_class.get(cls, 0) + 1
            ref = raw.strip()
            if not ref or ref == "#":
                counts["skipped_empty"] += 1
                continue
            parts = urlsplit(ref)
            if parts.scheme or ref.startswith("//"):
                counts["skipped_external"] += 1
                continue
            is_css = cls.endswith("@css-url")

            if not parts.path:
                # Same-document reference.
                counts["local"] += 1
                if not parts.fragment:
                    continue
                frag = unquote(parts.fragment)
                if is_css:
                    if frag not in own_targets:
                        violations.append(_violation(
                            rel_page, line, "css_fragment_unresolved", cls, ref,
                            "url(#%s) names no id/name in this page" % frag))
                elif frag not in own_targets:
                    violations.append(_violation(
                        rel_page, line, "fragment_unresolved", cls, ref,
                        "fragment %r names no id/name in this page" % frag))
                continue

            counts["local"] += 1
            path = unquote(parts.path)
            if path.startswith("/"):
                target_rel = _normalise("", path.lstrip("/"))
            else:
                target_rel = _normalise(base, path)
            if target_rel is None:
                violations.append(_violation(
                    rel_page, line, "escapes_root", cls, ref,
                    "ref climbs above the root"))
                continue

            target = root / target_rel
            if path.endswith("/"):
                if not target.is_dir():
                    violations.append(_violation(
                        rel_page, line, "missing_file", cls, ref,
                        "directory %r does not exist" % (target_rel + "/")))
                elif not (target / "index.html").is_file():
                    violations.append(_violation(
                        rel_page, line, "dir_no_index", cls, ref,
                        "%r has no index.html" % (target_rel + "/")))
                continue
            if not target.is_file():
                violations.append(_violation(
                    rel_page, line, "missing_file", cls, ref,
                    "no file at %r" % target_rel))
                continue
            if not parts.fragment:
                continue
            if target.suffix.lower() not in (".html", ".htm"):
                counts["skipped_non_html_fragment"] += 1
                continue
            target_parser = parsed.get(target_rel)
            if target_parser is None:
                try:
                    target_parser = collect_page(target)
                except OSError as exc:
                    violations.append(_violation(
                        rel_page, line, "read_error", cls, ref,
                        "target %s: %s" % (target_rel, exc)))
                    continue
                parsed[target_rel] = target_parser
            frag = unquote(parts.fragment)
            if frag not in target_parser.target_set():
                violations.append(_violation(
                    rel_page, line, "fragment_unresolved", cls, ref,
                    "fragment %r names no id/name in %s" % (frag, target_rel)))

    violations.sort(key=lambda v: (v["file"], v["line"], v["kind"], v["class"], v["ref"]))
    by_kind: Dict[str, int] = {}
    for v in violations:
        by_kind[v["kind"]] = by_kind.get(v["kind"], 0) + 1
    return {
        "schema": SCHEMA,
        "root": str(root),
        "includes": includes,
        "excludes": excludes,
        "files": len(pages),
        "targets": targets_total,
        "refs": {"total": counts["total"], "local": counts["local"],
                 "skipped_external": counts["skipped_external"],
                 "skipped_empty": counts["skipped_empty"],
                 "skipped_non_html_fragment": counts["skipped_non_html_fragment"],
                 "by_class": dict(sorted(by_class.items()))},
        "violations": violations,
        "by_kind": dict(sorted(by_kind.items())),
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="unified internal href/src/poster/srcset/action/CSS-url integrity checker",
        add_help=True)
    ap.add_argument("--root", default="site", help="HTML root (default: site)")
    ap.add_argument("--json", action="store_true", help="emit the JSON payload")
    ap.add_argument("--include", action="append", default=[], metavar="GLOB")
    ap.add_argument("--exclude", action="append", default=[], metavar="GLOB")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print("check_portfolio_link_anchor_integrity: not a directory: %s" % root,
              file=sys.stderr)
        return 1
    try:
        payload = scan(root, args.include, args.exclude)
    except OSError as exc:
        print("check_portfolio_link_anchor_integrity: %s" % exc, file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        for v in payload["violations"]:
            print("%s:%d: %s: %s %s (%s)" % (v["file"], v["line"], v["kind"],
                                             v["class"], v["ref"], v["detail"]))
        refs = payload["refs"]
        print("%d page(s), %d ref(s) (%d local, %d external skipped), "
              "%d target(s), %d violation(s) %s"
              % (payload["files"], refs["total"], refs["local"],
                 refs["skipped_external"], payload["targets"],
                 len(payload["violations"]), json.dumps(payload["by_kind"],
                                                        sort_keys=True)))
    return 2 if payload["violations"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
