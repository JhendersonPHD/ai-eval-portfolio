#!/usr/bin/env python3
"""W346 (2026-12-23) — JSON-LD required-field validator CLI (Person /
Article-family / Project-family + the live type census).

Sibling to W263 ``check_jsonld.py`` (7-type map), ``check_person_jsonld.py``,
``check_breadcrumb_jsonld.py`` and W343 ``check_videoobject_jsonld.py``:
W263's map covers Person/TechArticle/WebSite/WebPage/CollectionPage/ItemList/
SoftwareSourceCode/VideoObject. This CLI is DATA-DRIVEN over a wider map
covering the full live schema.org census (2026-12 census: Person x83,
TechArticle x47, CreativeWork x62, VideoObject x16, Service/Offer x16,
EducationalOccupationalCredential x5, CollegeOrUniversity x5,
WebApplication x5, Question/Answer x6, WebSite x4, Organization x2,
ProfilePage, FAQPage, ItemList x2, ...):

  J1 ``jsonld_field_missing`` — a node whose ``@type`` is mapped lacks one of
     its REQUIRED_FIELDS (absent, ``null``, empty string, or whitespace-only
     all count as missing). One finding per missing property per node.
     Families (owner focus: Person/Article/Project):
       Person            -> name
       Article, TechArticle, BlogPosting, NewsArticle
                         -> headline, datePublished, author
       Project           -> name, description
       CreativeWork      -> name
     Census types:
       Service           -> name, provider
       Offer             -> price, priceCurrency
       OfferCatalog      -> name, itemListElement
       VideoObject       -> name, contentUrl        (W263/W343 parity)
       EducationalOccupationalCredential -> name, credentialCategory
       CollegeOrUniversity, Organization, WebApplication, WebSite,
       WebPage, ProfilePage, CollectionPage, SoftwareSourceCode -> name
       WebSite additionally -> url
       FAQPage           -> name, mainEntity
       Question, Answer  -> text
  J2 ``jsonld_author_unresolved`` (Article family only) — ``author`` is
     present but resolves to nothing: a dict with no non-empty ``name``, an
     empty/whitespace string, or a list where no element resolves. Strings
     pass (``@id`` URL references); dicts pass when ``name`` is non-empty.
     Grounded in Google's article rich-result requirement that author
     resolves to a Person or Organization with a name
     (https://developers.google.com/search/docs/appearance/structured-data/article).
  A1 ``jsonld_type_unmapped`` ADVISORY (rc-neutral, W262 split) — a top-level
     ``@type`` member absent from the map: coverage signal for map extension.
  J0 ``jsonld_parse_error`` — an ld+json block whose body is not valid JSON.

Extraction: every ``<script type="application/ld+json">`` block; block-level
``@graph`` (list or single node) and list-form blocks are recursed (W263
semantics — nested property nodes such as author are NOT re-checked, keeping
the census at block-root granularity). ``@type`` may be a string or a list;
a node matches a family when ANY of its type members is mapped (first match
wins). Findings are deterministic: sorted by (page, law, kind, line, detail)
with ``line`` = the line of the block's ``<script>`` tag.

Exit-code law (fail-closed, W259/W262 convention): ``0`` clean ·
``1`` violations found · ``2`` usage or IO error.

Pure stdlib, read-only, deterministic. ``--md`` emits
``reports/jsonld-fields-audit.{md,json}``.

Usage::

    python3 scripts/check_jsonld_fields.py            # human summary, 0/1/2
    python3 scripts/check_jsonld_fields.py --json     # machine report
    python3 scripts/check_jsonld_fields.py --md       # emit reports/*
    python3 scripts/check_jsonld_fields.py --site-root /path/to/site
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"
SCHEMA = "l3-portfolio/jsonld-fields/v1"

LD_RE = re.compile(
    r"""<script\b[^>]*\btype\s*=\s*["']application/ld\+json["'][^>]*>(.*?)</script>""",
    re.I | re.S,
)

# ---------------------------------------------------------------------------
# The data-driven map: schema.org @type -> required fields.
# Families: Article = {Article, TechArticle, BlogPosting, NewsArticle};
#           Project = {Project} (+ CreativeWork as the live stand-in).
# ---------------------------------------------------------------------------
TYPE_FIELDS: Dict[str, Tuple[str, ...]] = {
    # --- owner-focus families ---
    "Person": ("name",),
    "Article": ("headline", "datePublished", "author"),
    "TechArticle": ("headline", "datePublished", "author"),
    "BlogPosting": ("headline", "datePublished", "author"),
    "NewsArticle": ("headline", "datePublished", "author"),
    "Project": ("name", "description"),
    "CreativeWork": ("name",),
    # --- live census ---
    "Service": ("name", "provider"),
    "Offer": ("price", "priceCurrency"),
    "OfferCatalog": ("name", "itemListElement"),
    "VideoObject": ("name", "contentUrl"),
    "EducationalOccupationalCredential": ("name", "credentialCategory"),
    "CollegeOrUniversity": ("name",),
    "Organization": ("name",),
    "WebApplication": ("name",),
    "WebSite": ("name", "url"),
    "WebPage": ("name",),
    "ProfilePage": ("name",),
    "CollectionPage": ("name",),
    "SoftwareSourceCode": ("name",),
    "FAQPage": ("name", "mainEntity"),
    "Question": ("text",),
    "Answer": ("text",),
}
ARTICLE_FAMILY = frozenset(
    {"Article", "TechArticle", "BlogPosting", "NewsArticle"})


def _missing(value: Any) -> bool:
    """True when a required property counts as absent."""
    if value is None:
        return True
    if isinstance(value, str) and not value.strip():
        return True
    return False


def _author_resolves(value: Any) -> bool:
    """Google article law: author resolves to something with a name."""
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, dict):
        return not _missing(value.get("name"))
    if isinstance(value, list):
        return any(_author_resolves(v) for v in value)
    return False


def _type_members(node: Dict[str, Any]) -> List[str]:
    raw = node.get("@type")
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, list):
        return [t for t in raw if isinstance(t, str)]
    return []


def _iter_nodes(block: Any, path: str) -> Iterable[Tuple[str, Dict[str, Any]]]:
    """Block-root nodes + @graph members (W263 granularity).

    A dict carrying ``@graph`` is a CONTAINER: it is only itself a node when
    it also carries ``@type`` (rare, legal)."""
    if isinstance(block, list):
        for i, item in enumerate(block):
            if isinstance(item, dict):
                yield (f"{path}[{i}]", item)
                yield from _iter_nodes(item.get("@graph"), f"{path}[{i}].@graph")
        return
    if not isinstance(block, dict):
        return
    if block.get("@graph") is not None and "@type" not in block:
        pass  # pure container: descend only
    else:
        yield (path, block)
    graph = block.get("@graph")
    if graph is not None:
        yield from _iter_nodes(graph, f"{path}.@graph")


class _LdCollector(HTMLParser):
    """Capture ld+json block bodies with their opening-tag line numbers."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: List[Tuple[int, str]] = []
        self._depth = 0
        self._start_line = 0
        self._buf: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Any]]) -> None:
        if tag != "script":
            return
        a = dict(attrs)
        if (a.get("type") or "").strip().lower() == "application/ld+json":
            self._depth += 1
            if self._depth == 1:
                self._start_line = self.getpos()[0]
                self._buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._depth >= 1:
            self._depth -= 1
            if self._depth == 0:
                self.blocks.append((self._start_line, "".join(self._buf)))

    def handle_data(self, data: str) -> None:
        if self._depth >= 1:
            self._buf.append(data)

    def error(self, message: str) -> None:  # pragma: no cover (py3.10+)
        pass


def _html_has_html_tag(text: str) -> bool:
    return re.search(r"<html[\s>]", text, re.I) is not None


def audit_site(site: Path) -> Dict[str, Any]:
    pages = sorted(p for p in site.rglob("*.html") if p.is_file())
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    blocks_seen = 0
    nodes_seen = 0
    pages_without_ld = 0
    fragments_skipped = 0
    parse_errors = 0
    type_census: Counter = Counter()

    def add(kind: str, rel: str, line: int, detail: str,
            law: str, out: List[Dict[str, Any]]) -> None:
        out.append({"law": law, "kind": kind, "page": rel, "line": line,
                    "detail": detail})

    for page in pages:
        rel = str(page.relative_to(site.parent))
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError:
            add("read_error", rel, 0, str(page), "R0", findings)
            continue
        if not _html_has_html_tag(text):
            fragments_skipped += 1
            continue
        collector = _LdCollector()
        collector.feed(text)
        collector.close()
        page_blocks = 0
        for line, body in collector.blocks:
            page_blocks += 1
            blocks_seen += 1
            try:
                block = json.loads(body)
            except json.JSONDecodeError as exc:
                parse_errors += 1
                add("jsonld_parse_error", rel, line,
                    f"line {exc.lineno}: {exc.msg}", "J0", findings)
                continue
            for path, node in _iter_nodes(block, "$"):
                nodes_seen += 1
                members = _type_members(node)
                matched = None
                for member in members:
                    type_census[member] += 1
                    if matched is None and member in TYPE_FIELDS:
                        matched = member
                if matched is None:
                    for member in members:
                        if member:
                            add("jsonld_type_unmapped", rel, line,
                                f"{path}: @type {member!r} not in the map",
                                "A1", advisories)
                    continue
                for prop in TYPE_FIELDS[matched]:
                    if _missing(node.get(prop)):
                        add("jsonld_field_missing", rel, line,
                            f"{path}: {matched} requires {prop!r}",
                            "J1", findings)
                if matched in ARTICLE_FAMILY and not _author_resolves(
                        node.get("author")):
                    add("jsonld_author_unresolved", rel, line,
                        f"{path}: {matched} author does not resolve "
                        "(dict without name / empty string)",
                        "J2", findings)
        if page_blocks == 0:
            pages_without_ld += 1

    findings.sort(key=lambda f: (f["page"], f["law"], f["kind"], f["line"],
                                 f["detail"]))
    advisories.sort(key=lambda a: (a["page"], a["kind"], a["line"],
                                   a["detail"]))
    return {
        "schema": SCHEMA,
        "site_root": str(site),
        "pages_scanned": len(pages) - fragments_skipped,
        "fragments_skipped": fragments_skipped,
        "blocks_seen": blocks_seen,
        "nodes_seen": nodes_seen,
        "pages_without_ld": pages_without_ld,
        "parse_errors": parse_errors,
        "type_census": dict(sorted(type_census.items())),
        "findings": findings,
        "advisories": advisories,
        "summary": {
            "jsonld_field_missing": sum(
                1 for f in findings if f["kind"] == "jsonld_field_missing"),
            "jsonld_author_unresolved": sum(
                1 for f in findings if f["kind"] == "jsonld_author_unresolved"),
            "jsonld_parse_error": parse_errors,
            "read_error": sum(1 for f in findings if f["kind"] == "read_error"),
            "hero_type_unmapped_advisories": len(advisories),
        },
    }


def _render_md(report: Dict[str, Any]) -> str:
    s = report["summary"]
    lines = [
        "# JSON-LD required-field audit — portfolio (W346)",
        "",
        f"- schema: `{report['schema']}`",
        f"- site root: `{report['site_root']}`",
        f"- pages scanned: {report['pages_scanned']}"
        f" (fragments skipped: {report['fragments_skipped']})",
        f"- ld+json blocks: {report['blocks_seen']}"
        f" · nodes checked: {report['nodes_seen']}"
        f" · pages without ld+json: {report['pages_without_ld']}",
        f"- **J1 jsonld_field_missing: {s['jsonld_field_missing']}**",
        f"- **J2 jsonld_author_unresolved: {s['jsonld_author_unresolved']}**",
        f"- J0 jsonld_parse_error: {s['jsonld_parse_error']}"
        f" · read_error: {s['read_error']}",
        f"- A1 jsonld_type_unmapped advisories (rc-neutral): "
        f"{s['hero_type_unmapped_advisories']}",
        "",
        "## Findings",
        "",
    ]
    if report["findings"]:
        lines.append("| page | law | kind | line | detail |")
        lines.append("|---|---|---|---|---|")
        for f in report["findings"]:
            lines.append(
                f"| `{f['page']}` | {f['law']} | `{f['kind']}` | {f['line']} "
                f"| {f['detail']} |")
    else:
        lines.append("_No findings._")
    lines += ["", "## Type census (mapped types + members)", ""]
    for t, n in report["type_census"].items():
        flag = "" if t in TYPE_FIELDS else "  _(unmapped -> A1 advisory)_"
        lines.append(f"- `{t}` x{n}{flag}")
    return "\n".join(lines) + "\n"


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site-root", default=str(DEFAULT_SITE),
                    help=f"site root (default {DEFAULT_SITE})")
    ap.add_argument("--json", action="store_true",
                    help="print the machine report on stdout")
    ap.add_argument("--md", action="store_true",
                    help="emit reports/jsonld-fields-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary")
    args = ap.parse_args(argv)

    site = Path(args.site_root)
    if not site.is_dir():
        print(f"jsonld-fields: site root not found: {site}", file=sys.stderr)
        return 2
    report = audit_site(site)

    if args.md:
        out = site.parent / "reports"
        out.mkdir(parents=True, exist_ok=True)
        (out / "jsonld-fields-audit.md").write_text(_render_md(report),
                                                    encoding="utf-8")
        (out / "jsonld-fields-audit.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    elif not args.quiet:
        s = report["summary"]
        print(f"pages={report['pages_scanned']} blocks={report['blocks_seen']}"
              f" nodes={report['nodes_seen']}")
        print(f"J1 jsonld_field_missing={s['jsonld_field_missing']}"
              f" · J2 jsonld_author_unresolved="
              f"{s['jsonld_author_unresolved']}"
              f" · J0 parse_error={s['jsonld_parse_error']}")
        print(f"A1 type_unmapped advisories="
              f"{s['hero_type_unmapped_advisories']} (rc-neutral)")
        for f in report["findings"][:40]:
            print(f"  {f['page']}:{f['line']} [{f['law']}] {f['kind']}: "
                  f"{f['detail']}")
        if len(report["findings"]) > 40:
            print(f"  ... {len(report['findings']) - 40} more")

    n_findings = len(report["findings"])
    return 1 if n_findings else 0


if __name__ == "__main__":
    sys.exit(main())