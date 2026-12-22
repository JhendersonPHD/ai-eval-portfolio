#!/usr/bin/env python3
"""check_jsonld_fields.py — JSON-LD structured-data field checker (HTML -> MD).

The lane's SECOND ops/qa/ tool (after w333 audit_html_fixes.py). Walks a local
HTML corpus and validates every embedded ``<script type="application/ld+json">``
block, emitting ONE prioritized Markdown fix table.

KINDS (priority law):
  P1 jsonld_invalid          — block is not valid JSON.
  P1 jsonld_no_type          — parsed block carries no @type anywhere (and no
                               @graph); Google cannot place it in the graph.
  P1 canonical_mismatch      — page HAS <link rel="canonical" href=U>, the
                               block declares url/@id, but NONE equals U.
  P1 page_unreadable         — page bytes not valid UTF-8 / OSError on read.
  P2 missing_key             — a typed dict is missing a required key for its
                               @type (registry REQUIRED_KEYS below; @type may be
                               a list; nested dicts with @type are checked too;
                               @graph items are checked).
  P2 faq_question_missing_name — a FAQPage mainEntity entry lacks `name` or
                               `acceptedAnswer.text`.
  P3 missing_context         — a top-level block object (or @graph item) has
                               no "@context" or it is not exactly
                               "https://schema.org"; nested nodes inherit it.

REQUIRED_KEYS registry (the task's Person/Service/FAQPage + the live site's
CreativeWork/TechArticle/Organization so the dogfood is meaningful):
  Person -> name; Service -> name, provider, description;
  FAQPage -> mainEntity; CreativeWork -> name; TechArticle -> headline;
  Organization -> name.
Types outside the registry still require @type/@context laws (no key check).

LAWS:
  - Corpus discovery: *.html / *.htm, recursive, sorted, root-relative posix
    page paths (same law as audit_html_fixes.py).
  - Parsing: html.parser lowercases tag/attr names and values are
    char-ref-converted; <script> content is buffered until </script>.
  - Canonical law: EXACT string compare (no trailing-slash normalisation); a
    block joins the law only when it declares url/@id strings; canonical
    matches if it equals ANY url/@id string in the page's ld+json (nested
    included); absent canonical = clean; multiple blocks: mismatch is
    reported once per disagreeing block.
  - ORDER: rows sort (priority, page, line, kind, found) - byte-identical
    re-runs. NO CLOCK.
  - MARKDOWN: pipe-escaped cells (| -> \\|), newlines collapsed; CLEAN notice
    at zero findings; NO-PAGES notice; header + separator pinned.
  - RC: 0 clean / 2 findings or no pages / 1 root missing-or-not-a-dir.
  - FLAGS: --root (default repo site/), --json payload
    {schema: l3-portfolio/check-jsonld-fields/v1, root, pages, blocks,
    findings, counts_by_kind, counts_by_priority}, --out byte parity with
    stdout.

 Pure stdlib: argparse, json, os, sys, html.parser. ZERO deps.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from html.parser import HTMLParser

SCHEMA_CONTEXT = "https://schema.org"

# @type -> required keys (case-insensitive type match; a type may be a list).
REQUIRED_KEYS = {
    "person": ("name",),
    "service": ("name", "provider", "description"),
    "faqpage": ("mainEntity",),
    "creativework": ("name",),
    "techarticle": ("headline",),
    "organization": ("name",),
}

PRIORITY_OF_KIND = {
    "jsonld_invalid": "P1",
    "jsonld_no_type": "P1",
    "canonical_mismatch": "P1",
    "page_unreadable": "P1",
    "missing_key": "P2",
    "faq_question_missing_name": "P2",
    "missing_context": "P3",
}


# --------------------------------------------------------------------------
# extraction
# --------------------------------------------------------------------------

class _LDExtractor(HTMLParser):
    """Collect canonical hrefs and ld+json block texts (with start lines)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.canonicals: list[tuple[str, int]] = []
        self.blocks: list[tuple[str, int]] = []  # (raw text, start line)
        self._in_script = False
        self._script_line = 0
        self._buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "link":
            rel = ""
            href = None
            for k, v in attrs:
                if k == "rel" and v:
                    rel = v.lower()
                elif k == "href" and v is not None:
                    href = v
            if href is not None and "canonical" in rel.split():
                self.canonicals.append((href.strip(), self.getpos()[0]))
        elif tag == "script":
            for k, v in attrs:
                if k == "type" and v and v.lower() == "application/ld+json":
                    self._in_script = True
                    self._script_line = self.getpos()[0]
                    self._buf = []
                    return

    def handle_data(self, data):
        if self._in_script:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._in_script:
            self._in_script = False
            self.blocks.append(("".join(self._buf), self._script_line))

    def handle_startendtag(self, tag, attrs):
        # self-closing <script .../> with content is impossible; but a
        # self-closing <link/> still needs the canonical law.
        self.handle_starttag(tag, attrs)


def extract(html_text: str) -> tuple[list[str], list[tuple[str, int]]]:
    """-> (canonical hrefs, [(ld+json raw, start line), ...])."""
    p = _LDExtractor()
    p.feed(html_text)
    p.close()
    return [h for h, _ in p.canonicals], p.blocks


# --------------------------------------------------------------------------
# JSON-LD validation
# --------------------------------------------------------------------------

def _types_of(node: dict) -> list[str]:
    t = node.get("@type")
    if isinstance(t, str):
        return [t]
    if isinstance(t, list):
        return [x for x in t if isinstance(x, str)]
    return []


def _walk_typed(obj, out=None):
    """Yield every dict in the tree that carries a non-empty @type."""
    if out is None:
        out = []
    if isinstance(obj, dict):
        if _types_of(obj):
            out.append(obj)
        for v in obj.values():
            _walk_typed(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _walk_typed(v, out)
    return out


def _url_id_strings(obj, out=None):
    """Every string value under a 'url' or '@id' key anywhere in the tree."""
    if out is None:
        out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("url", "@id"):
                if isinstance(v, str):
                    out.append(v)
                else:
                    _url_id_strings(v, out)
            else:
                _url_id_strings(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _url_id_strings(v, out)
    return out


def check_block(parsed, page, line, canonicals):
    """Findings for one parsed ld+json value. canonicals: list of hrefs."""
    findings = []

    def add(kind, found, fix):
        findings.append({
            "priority": PRIORITY_OF_KIND[kind],
            "kind": kind,
            "page": page,
            "line": line,
            "found": found,
            "fix": fix,
        })

    typed = _walk_typed(parsed)
    if not typed and not (isinstance(parsed, dict) and "@graph" in parsed):
        add("jsonld_no_type",
            json.dumps(parsed)[:80],
            'add "@type" (e.g. "TechArticle") to every top-level object')

    # P3 context law: once per top-level object (or per @graph item).
    tops = parsed
    if isinstance(parsed, dict) and "@graph" in parsed:
        g = parsed["@graph"]
        tops = g if isinstance(g, list) else [g]
    for t in (tops if isinstance(tops, list) else [tops]):
        if isinstance(t, dict) and t.get("@context") != SCHEMA_CONTEXT:
            add("missing_context",
                f"@context={t.get('@context')!r}",
                f'add "@context": "{SCHEMA_CONTEXT}" to the top-level object')

    for node in typed:
        types = _types_of(node)
        folded = {t.lower(): t for t in types}
        # (context law is per-block above; nested nodes inherit @context)
        for key in folded:
            reg = REQUIRED_KEYS.get(key)
            if reg is None:
                continue
            for req in reg:
                if req not in node or node[req] is None:
                    add("missing_key",
                        f"{folded[key]}.{req}",
                        f'add "{req}" (required for {folded[key]})')
        # FAQPage mainEntity law.
        if "faqpage" in folded:
            me = node.get("mainEntity")
            entries = me if isinstance(me, list) else ([me] if me else [])
            for i, ent in enumerate(entries, 1):
                if not isinstance(ent, dict):
                    add("faq_question_missing_name",
                        f"mainEntity[{i}]={ent!r}",
                        "each mainEntity entry must be a Question object")
                    continue
                name = ent.get("name")
                ans = ent.get("acceptedAnswer")
                ans_text = ans.get("text") if isinstance(ans, dict) else None
                if not (isinstance(name, str) and name.strip()
                        and isinstance(ans_text, str) and ans_text.strip()):
                    add("faq_question_missing_name",
                        f"Question #{i} name/acceptedAnswer.text",
                        "each Question needs name + acceptedAnswer.text")

    # P1 canonical law: the block DECLARES url/@id but the page's canonical
    # matches none of them exactly. Blocks without url/@id stay out.
    if canonicals:
        ids = _url_id_strings(parsed)
        if ids:
            for href in canonicals:
                if href not in ids:
                    add("canonical_mismatch",
                        f"canonical={href} vs url/@id={ids[0]}",
                        "make <link rel=canonical> equal one of the ld+json "
                        "url/@id values (exact string)")
    return findings


# --------------------------------------------------------------------------
# corpus audit
# --------------------------------------------------------------------------

def audit_root(root: str):
    """-> (pages, findings, block_count). Pages root-relative posix, sorted."""
    pages = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for fn in sorted(filenames):
            if fn.endswith((".html", ".htm")):
                full = os.path.join(dirpath, fn)
                pages.append(os.path.relpath(full, root).replace(os.sep, "/"))
    pages.sort()
    findings = []
    block_count = 0
    for page in pages:
        full = os.path.join(root, *page.split("/"))
        try:
            with open(full, encoding="utf-8-sig", errors="strict") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError):
            findings.append({
                "priority": "P1", "kind": "page_unreadable",
                "page": page, "line": 0, "found": "not valid UTF-8",
                "fix": "save the page as UTF-8 (BOM tolerated)",
            })
            continue
        canonicals, blocks = extract(text)
        block_count += len(blocks)
        for raw, line in blocks:
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                findings.append({
                    "priority": "P1", "kind": "jsonld_invalid",
                    "page": page, "line": line,
                    "found": raw.strip()[:80],
                    "fix": "block must parse as JSON (no trailing commas, "
                           "double-quoted keys)",
                })
                continue
            findings.extend(check_block(parsed, page, line, canonicals))
    findings.sort(key=lambda f: (f["priority"], f["page"], f["line"],
                                 f["kind"], f["found"]))
    return pages, findings, block_count


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------

def _cell(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ").replace("\r", " ")


HEADER = ("| Pri | Kind | Page | Line | Found | Fix |\n"
          "|-----|------|------|------|-------|-----|\n")


def render_markdown(root: str, pages, findings) -> str:
    lines = [f"# JSON-LD field check — `{root}`", ""]
    if not pages:
        lines += ["NO PAGES FOUND — nothing to check.", ""]
        return "\n".join(lines)
    lines.append(f"{len(pages)} page(s) scanned; {len(findings)} finding(s).")
    lines.append("")
    if not findings:
        lines += ["CLEAN — every embedded ld+json block passes.", ""]
        return "\n".join(lines)
    by_kind: dict[str, int] = {}
    for f in findings:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1
    summary = ", ".join(f"{k} x{n}" for k, n in sorted(by_kind.items()))
    lines.append(f"Summary: {summary}")
    lines.append("")
    lines.append(HEADER)
    for f in findings:
        lines.append(
            f"| {f['priority']} | {f['kind']} | {_cell(f['page'])} "
            f"| {f['line']} | {_cell(f['found'])} | {_cell(f['fix'])} |")
    lines.append("")
    return "\n".join(lines)


def build_payload(root, pages, findings, block_count) -> dict:
    by_kind: dict[str, int] = {}
    by_pri: dict[str, int] = {}
    for f in findings:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1
        by_pri[f["priority"]] = by_pri.get(f["priority"], 0) + 1
    return {
        "schema": "l3-portfolio/check-jsonld-fields/v1",
        "root": root,
        "pages": pages,
        "blocks": block_count,
        "findings": findings,
        "counts_by_kind": dict(sorted(by_kind.items())),
        "counts_by_priority": dict(sorted(by_pri.items())),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    repo = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    ap.add_argument("--root", default=os.path.join(repo, "site"))
    ap.add_argument("--json", action="store_true",
                    help="emit the JSON payload instead of Markdown")
    ap.add_argument("--out", default=None,
                    help="write output to this path (byte parity with stdout)")
    args = ap.parse_args(argv)

    root = args.root
    if not os.path.isdir(root):
        print(f"ERROR: root not a directory: {root}", file=sys.stderr)
        return 1
    pages, findings, block_count = audit_root(root)
    if args.json:
        out = json.dumps(build_payload(root, pages, findings, block_count),
                         indent=2)
    else:
        out = render_markdown(root, pages, findings)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(out)
    print(out)
    return 2 if (findings or not pages) else 0


if __name__ == "__main__":
    sys.exit(main())