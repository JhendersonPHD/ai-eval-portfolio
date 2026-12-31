#!/usr/bin/env python3
"""build_search_index.py — portfolio search-index JSON builder (HTML -> JSON).

Schema ``l3-portfolio/search-index/v1``. Pure stdlib (``html.parser``,
``json``, ``argparse``): extracts title, summary, tags and URL from target
case-study HTML pages and emits ONE compact client-side search-index
document consumable by a browser-side search box (the site's
``#study-search-blobs`` data-island pattern generalised to a standalone
JSON artifact).

CLI
---
::

    build_search_index.py [--files P [P ...]] [--case-studies DIR]
                          [--out FILE] [--json]

Defaults: ``--case-studies`` = ``<repo-root>/site/case-studies`` (repo root
= parent of ``tools/``). With ``--files`` the explicit list wins and the
directory glob is skipped.

Extraction laws (first non-empty source wins per field)
-------------------------------------------------------
- ``title``: ``og:title`` -> ``<title>`` -> ld+json ``headline``.
- ``summary``: ``meta[name=description]`` -> ``og:description`` ->
  ld+json ``description``.
- ``tags``: ld+json ``keywords`` (comma string or list) -> ld+json
  ``about`` (list) -> fallback ``["case-study"] + slug tokens``. Every
  tag is stripped, lowercased, deduplicated and sorted.
- ``url``: ``og:url`` -> ``link[rel=canonical]`` -> ld+json ``url`` ->
  derived ``https://jonathonhendersonphd.com/<repo-relative path>``.
- ``id``: the file stem (slug). ``path``: repo-relative when under the
  repo root, else the given path verbatim.

Fail-closed law: a page with no title or no summary (after all fallbacks)
is a usage error (rc 2), not a silent empty entry.

Determinism law
---------------
Entries are totally ordered by ``(url, id)``; the document carries no
timestamp, so equal input sets produce byte-identical output regardless
of file order. ``--out`` writes the COMPACT form
(``separators=(",", ":")``, ``ensure_ascii=False``, trailing newline);
stdout without ``--out`` is the pretty form (``indent=1``) of the same
document. ``--json`` prints a payload
``{path, size_bytes, sha256, count}`` describing the written file.

Exit codes: ``0`` success; ``2`` usage/validation (missing file, zero
pages, title/summary missing); ``1`` unexpected internal error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/search-index/v1"
SITE_ORIGIN = "https://jonathonhendersonphd.com"
TAG_FALLBACK_PREFIX = "case-study"


def repo_root() -> Path:
    """Repo root = parent of the directory holding this script (tools/)."""
    return Path(__file__).resolve().parent.parent


class _PageParser(HTMLParser):
    """Collect head metadata + the first ld+json block from one page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_tag: str | None = None
        self.meta_description: str | None = None
        self.og: dict[str, str] = {}
        self.canonical: str | None = None
        self.ld_json: dict | None = None
        self._in_title = False
        self._in_ld = False
        self._ld_chunks: list[str] = []
        self._title_chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: (v or "") for k, v in attrs}
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            name = a.get("name", "").lower()
            prop = a.get("property", "").lower()
            if name == "description" and self.meta_description is None:
                self.meta_description = a.get("content", "")
            elif prop.startswith("og:") and prop not in self.og:
                self.og[prop] = a.get("content", "")
        elif tag == "link":
            if a.get("rel", "").lower() == "canonical" and self.canonical is None:
                self.canonical = a.get("href", "")
        elif tag == "script":
            if a.get("type", "") == "application/ld+json" and not self._in_ld:
                self._in_ld = True
                self._ld_chunks = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        elif tag == "script" and self._in_ld:
            self._in_ld = False
            try:
                self.ld_json = json.loads("".join(self._ld_chunks))
            except (json.JSONDecodeError, ValueError):
                self.ld_json = None  # lenient: tags fall back, page still indexes

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_chunks.append(data)
        elif self._in_ld:
            self._ld_chunks.append(data)

    @property
    def title_text(self) -> str:
        return "".join(self._title_chunks).strip()


def _first_nonempty(*values: str | None) -> str:
    for v in values:
        if v and v.strip():
            return v.strip()
    return ""


def _normalize_tags(raw: object) -> list[str]:
    """keywords/about -> stripped, lowercased, deduplicated, sorted list."""
    items: list[str] = []
    if isinstance(raw, str):
        items.extend(part.strip() for part in raw.split(","))
    elif isinstance(raw, list):
        for it in raw:
            if isinstance(it, str):
                items.append(it.strip())
    return sorted({t.lower() for t in items if t})


def extract_page(path: Path, root: Path) -> dict:
    """One HTML page -> one search-index entry. Raises ValueError when the
    page has no title or no summary after all fallbacks (fail-closed law)."""
    parser = _PageParser()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()

    ld = parser.ld_json if isinstance(parser.ld_json, dict) else {}

    title = _first_nonempty(
        parser.og.get("og:title"), parser.title_text, _as_str(ld.get("headline"))
    )
    summary = _first_nonempty(
        parser.meta_description,
        parser.og.get("og:description"),
        _as_str(ld.get("description")),
    )
    if not title:
        raise ValueError(f"{path}: no title after og:title/<title>/headline fallbacks")
    if not summary:
        raise ValueError(f"{path}: no summary after description/og:description fallbacks")

    url = _first_nonempty(
        parser.og.get("og:url"), parser.canonical, _as_str(ld.get("url"))
    )
    if not url:
        try:
            rel = path.resolve().relative_to(root)
        except ValueError:
            rel = Path(path.name)
        url = f"{SITE_ORIGIN}/{rel.as_posix()}"

    tags = _normalize_tags(ld.get("keywords")) or _normalize_tags(ld.get("about"))
    if not tags:
        tags = sorted({TAG_FALLBACK_PREFIX, *(t for t in path.stem.split("-") if t)})

    try:
        rel_path = path.resolve().relative_to(root).as_posix()
    except ValueError:
        rel_path = path.as_posix()

    return {
        "id": path.stem,
        "title": title,
        "summary": summary,
        "tags": tags,
        "url": url,
        "path": rel_path,
    }


def _as_str(v: object) -> str:
    return v.strip() if isinstance(v, str) else ""


def build_index(paths: list[Path], root: Path | None = None) -> dict:
    """Total-order search-index document. Entries sorted by (url, id);
    no timestamp -> byte-deterministic for equal input sets."""
    root = root or repo_root()
    entries = [extract_page(p, root) for p in paths]
    entries.sort(key=lambda e: (e["url"], e["id"]))
    return {"schema": SCHEMA, "count": len(entries), "entries": entries}


def _compact(doc: dict) -> str:
    return json.dumps(doc, separators=(",", ":"), ensure_ascii=False) + "\n"


def _pretty(doc: dict) -> str:
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Build a client-side search-index JSON from case-study HTML pages."
    )
    ap.add_argument("--files", nargs="+", type=Path, default=None,
                    help="explicit HTML pages (wins over --case-studies)")
    ap.add_argument("--case-studies", type=Path, default=None,
                    help="directory to glob *.html from (default: <repo>/site/case-studies)")
    ap.add_argument("--out", type=Path, default=None,
                    help="write the COMPACT index here instead of pretty stdout")
    ap.add_argument("--json", action="store_true",
                    help="with --out: print a {path,size_bytes,sha256,count} payload")
    args = ap.parse_args(argv)

    root = repo_root()
    if args.files:
        paths = list(args.files)
    else:
        d = args.case_studies or (root / "site" / "case-studies")
        if not d.is_dir():
            print(f"error: case-studies directory not found: {d}", file=sys.stderr)
            return 2
        paths = sorted(d.glob("*.html"))
    if not paths:
        print("error: zero HTML pages to index", file=sys.stderr)
        return 2

    missing = [p for p in paths if not p.is_file()]
    if missing:
        for p in missing:
            print(f"error: missing file: {p}", file=sys.stderr)
        return 2

    try:
        doc = build_index(paths, root)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2 if isinstance(exc, ValueError) else 1
    except Exception as exc:  # unexpected internal error law
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.out:
        payload = _compact(doc)
        try:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(payload, encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot write {args.out}: {exc}", file=sys.stderr)
            return 1
        if args.json:
            raw = args.out.read_bytes()
            print(json.dumps({
                "path": args.out.as_posix(),
                "size_bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "count": doc["count"],
            }, indent=1) + "\n", end="")
        return 0

    sys.stdout.write(_pretty(doc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
