#!/usr/bin/env python3
"""Wave 263 (2026-12-21) — JSON-LD structured-data template validator CLI
for the portfolio (site/index.html + site/case-studies/*.html).

Extracts every ``<script type="application/ld+json">`` block, parses it,
and recurses ``@graph`` arrays so every schema.org node is checked against
five rules:

1. ``jsonld_missing`` — page carries no ld+json block at all.
2. ``jsonld_parse_error`` — block body is not valid JSON.
3. ``jsonld_context_missing`` — document (or list-form block node) without
   ``"@context": "https://schema.org"``.
4. ``jsonld_type_missing`` — node without ``@type``.
5. ``jsonld_required_field_missing`` — node whose ``@type`` appears in
   REQUIRED_FIELDS lacks one of its required properties. The map is
   grounded in the live page shapes (Person nodes here carry name/jobTitle/
   sameAs but no url — Google's Person card needs name only) and in the
   schema.org type families (schemavalidator.org/schemas/techarticle:
   headline, description, author, datePublished for TechArticle;
   VideoObject name+contentUrl; ItemList itemListElement).

Exit-code law (fail-closed, W259/W262 convention): ``0`` clean ·
``1`` violations found · ``2`` usage or IO error.

Pure stdlib, read-only, deterministic (violations sorted by file, rule,
detail). ``--json`` prints the machine report on stdout.

Usage::

    python3 scripts/check_jsonld.py            # human summary, exit 0/1/2
    python3 scripts/check_jsonld.py --json     # JSON report on stdout
    python3 scripts/check_jsonld.py --files a.html b.html
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"

LD_JSON_RE = re.compile(
    r'<script\b[^>]*\btype\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.I | re.S,
)
SCHEMA_CONTEXT = "https://schema.org"

REQUIRED_FIELDS: Dict[str, List[str]] = {
    "Person": ["name"],
    "TechArticle": ["headline", "description", "author", "datePublished"],
    "WebSite": ["name", "url"],
    "WebPage": ["name"],
    "CollectionPage": ["name"],
    "ItemList": ["itemListElement"],
    "SoftwareSourceCode": ["name"],
    "VideoObject": ["name", "contentUrl"],
}


def _node_violations(rel: str, node: Any, path: str,
                     check_context: bool = True) -> List[Dict[str, str]]:
    """Check one node (dict) reached at ``path`` (e.g. '@graph[1]')."""
    out: List[Dict[str, str]] = []
    if not isinstance(node, dict):
        out.append({"file": rel, "rule": "jsonld_type_missing",
                    "detail": f"{path}: node is {type(node).__name__}, not an object"})
        return out
    if check_context and node.get("@context") != SCHEMA_CONTEXT:
        out.append({"file": rel, "rule": "jsonld_context_missing",
                    "detail": f"{path}: missing @context {SCHEMA_CONTEXT}"})
    ntype = node.get("@type")
    if not ntype:
        out.append({"file": rel, "rule": "jsonld_type_missing",
                    "detail": f"{path}: no @type"})
        return out
    if isinstance(ntype, list):
        ntype = ntype[0]
    required = REQUIRED_FIELDS.get(ntype, [])
    missing = [f for f in required if not _has_value(node, f)]
    if missing:
        out.append({"file": rel, "rule": "jsonld_required_field_missing",
                    "detail": f"{path}: {ntype} missing {', '.join(missing)}"})
    return out


def _has_value(node: Dict[str, Any], field: str) -> bool:
    """Presence law: the key exists and is not None/empty string/empty list.
    Author/publisher may be a string or an object — existence only."""
    if field not in node:
        return False
    v = node[field]
    if v is None:
        return False
    if isinstance(v, str) and not v.strip():
        return False
    if isinstance(v, (list, dict)) and not v:
        return False
    return True


def audit_page(path: Path, root: Path) -> Dict[str, Any]:
    rel = str(path.relative_to(root))
    html = path.read_text(encoding="utf-8")
    blocks = LD_JSON_RE.findall(html)
    violations: List[Dict[str, str]] = []
    nodes_checked = 0
    if not blocks:
        violations.append({"file": rel, "rule": "jsonld_missing",
                           "detail": "no <script type=application/ld+json> block"})
    for i, body in enumerate(blocks):
        try:
            doc = json.loads(body)
        except json.JSONDecodeError as exc:
            violations.append({"file": rel, "rule": "jsonld_parse_error",
                               "detail": f"block {i}: {exc}"})
            continue
        if isinstance(doc, list):
            for j, node in enumerate(doc):
                nodes_checked += 1
                violations += _node_violations(rel, node, f"block {i}[{j}]")
        elif isinstance(doc, dict):
            nodes_checked += 1
            if isinstance(doc.get("@graph"), list):
                # @graph container: context law on the container, node laws below
                if doc.get("@context") != SCHEMA_CONTEXT:
                    violations.append({"file": rel, "rule": "jsonld_context_missing",
                                       "detail": f"block {i}: missing @context {SCHEMA_CONTEXT}"})
                for j, node in enumerate(doc["@graph"]):
                    nodes_checked += 1
                    violations += _node_violations(rel, node, f"block {i}/@graph[{j}]",
                                                   check_context=False)
            else:
                violations += _node_violations(rel, doc, f"block {i}")
    return {"file": rel, "blocks": len(blocks), "nodes_checked": nodes_checked,
            "violations": violations}


def resolve_scope(args: argparse.Namespace, site: Path) -> List[Path]:
    if args.files:
        return [Path(f) for f in args.files]
    pages = [site / "index.html"]
    pages += sorted((site / "case-studies").glob("*.html"))
    return pages


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="JSON-LD structured-data template validator")
    ap.add_argument("--json", action="store_true", help="JSON report on stdout")
    ap.add_argument("--files", nargs="*", default=None, help="explicit file subset")
    ap.add_argument("--site", default=None, help="site dir override (tests)")
    args = ap.parse_args(argv)

    site = Path(args.site) if args.site else DEFAULT_SITE
    try:
        pages = resolve_scope(args, site)
        if not pages:
            print("no pages in scope", file=sys.stderr)
            return 2
        for p in pages:
            if not p.is_file():
                print(f"missing file: {p}", file=sys.stderr)
                return 2
        root = site.parent if site.name == "site" else site
        reports = [audit_page(p, root) for p in pages]
    except OSError as exc:
        print(f"IO error: {exc}", file=sys.stderr)
        return 2

    violations = sorted(
        (v for r in reports for v in r["violations"]),
        key=lambda v: (v["file"], v["rule"], v["detail"]),
    )
    payload = {
        "schema": "l3-portfolio/jsonld-template-validators/v1",
        "scope": "files" if args.files else "index+case-studies",
        "pages_audited": len(reports),
        "nodes_checked": sum(r["nodes_checked"] for r in reports),
        "required_field_map": {k: sorted(v) for k, v in sorted(REQUIRED_FIELDS.items())},
        "violations": violations,
        "violation_count": len(violations),
    }
    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=True))
    else:
        print(f"pages audited: {payload['pages_audited']} "
              f"(schema.org nodes checked: {payload['nodes_checked']})")
        for v in violations:
            print(f"  {v['file']}: {v['rule']} — {v['detail']}")
        print(f"violations: {len(violations)}")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())