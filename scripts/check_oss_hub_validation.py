#!/usr/bin/env python3
"""check_oss_hub_validation.py — unified OSS hub sitemap / OG parity / JSON-LD
verifier (wave 232, mm4_ci_portfolio, 2026-12-23).

Stdlib only, read-only, deterministic. One page family, one verifier.

SURFACE — derived from the launcher island, never a hand-typed list:
  ``site/oss-tools-hub.html`` plus every page reachable from
  ``site/oss-suite-data.js`` (``window.__OSS_SUITE__.tools[].explorers[].href``).
  A fragment-only href (``#g-hglt``) targets the hub page itself; a
  ``page.html#frag`` href targets that page + anchor.

LAWS (violation kinds)
----------------------
S1 sitemap_loc_missing     page canonical (SITE_BASE + "/" + rel) is absent
                           from site/sitemap.xml <loc> entries.
S2 sitemap_loc_no_file     a sitemap <loc> for an OSS-hub-family path
                           (*oss-*.html basename or under /oss-tools/) has no
                           page on disk.
S3 page_missing            an island explorer href target has no file under
                           the site root.
S4 anchor_missing          an island href fragment has no id/name in its
                           target page.
O1 og_title_missing        no og:title meta tag.
O2 og_title_mismatch       og:title != <title> after entity decode +
                           whitespace collapse (same norm law as
                           check_og_canonical_parity.py P1).
O3 og_description_missing  no og:description meta tag.
O4 og_description_mismatch og:description != meta[name=description]
                           (same norm law as P2).
J1 jsonld_missing          no <script type="application/ld+json"> block.
J2 jsonld_invalid          block unparseable, or root/node not object/array.
J3 jsonld_context_missing  block carries no @context containing schema.org.
J4 jsonld_type_missing     a JSON-LD node has no @type.
J5 jsonld_url_mismatch     a node "url" differs from the page canonical.

Exit codes: 0 clean, 2 findings, 1 bad input (missing/malformed site root,
island, or sitemap). Markdown report is deterministic (no timestamps).
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

SCHEMA = "l3-portfolio/oss-hub-validation/v1"
SITE_BASE = "https://jonathonhendersonphd.com"
HUB_PAGE = "oss-tools-hub.html"
REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SITE = REPO_ROOT / "site"

_ISLAND_PREFIX = re.compile(r"\A\s*window\.__OSS_SUITE__\s*=\s*")
_TITLE_RE = re.compile(r"<title\b[^>]*>(.*?)</title>", re.I | re.S)
_JSONLD_RE = re.compile(
    r"<script\b[^>]*\btype=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>",
    re.I | re.S,
)


class BadInput(Exception):
    """Fail-closed input problem (rc 1, never a silent pass)."""


def norm(value: str) -> str:
    """Decode entities and collapse whitespace (check_seo_meta.norm law)."""
    return " ".join(html.unescape(value).split())


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def expected_canonical(rel: str) -> str:
    rel = rel.replace("\\", "/")
    if rel == "index.html":
        return SITE_BASE + "/"
    return SITE_BASE + "/" + rel


def _meta_patterns(attr: str, name: str) -> list[re.Pattern[str]]:
    n = re.escape(name)
    return [
        re.compile(
            r"<meta\b[^>]*\b" + attr + r"=[\"']" + n + r"[\"'][^>]*\bcontent=[\"']([^\"']*)[\"']",
            re.I,
        ),
        re.compile(
            r"<meta\b[^>]*\bcontent=[\"']([^\"']*)[\"'][^>]*\b" + attr + r"=[\"']" + n + r"[\"']",
            re.I,
        ),
    ]


def _find_meta(text: str, attr: str, name: str) -> tuple[str | None, int]:
    for pat in _meta_patterns(attr, name):
        m = pat.search(text)
        if m:
            return m.group(1), _line_of(text, m.start())
    return None, 0


def _finding(file: str, law: str, kind: str, line: int, detail: str) -> dict[str, Any]:
    return {"file": file, "law": law, "kind": kind, "line": line, "detail": detail}


def load_island(site_root: Path) -> dict[str, Any]:
    path = site_root / "oss-suite-data.js"
    if not path.is_file():
        raise BadInput(f"island missing: {path}")
    raw = path.read_text(encoding="utf-8")
    m = _ISLAND_PREFIX.match(raw)
    if not m:
        raise BadInput("island malformed: missing window.__OSS_SUITE__ assignment")
    body = raw[m.end():].strip()
    if body.endswith(";"):
        body = body[:-1].strip()
    try:
        data = json.loads(body)
    except json.JSONDecodeError as exc:
        raise BadInput(f"island malformed: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("tools"), list):
        raise BadInput("island malformed: tools list missing")
    return data


def surface_from_island(data: dict[str, Any]) -> dict[str, Any]:
    """Deterministic OSS hub page set + anchor demands from the island."""
    targets = {HUB_PAGE}
    anchors: set[tuple[str, str]] = set()
    for tool in data.get("tools", []):
        if not isinstance(tool, dict):
            continue
        for explorer in tool.get("explorers", []) or []:
            if not isinstance(explorer, dict):
                continue
            href = explorer.get("href")
            if not isinstance(href, str) or not href:
                continue
            path, _, frag = href.partition("#")
            if path.startswith(("http://", "https://")):
                continue
            target = (path or HUB_PAGE).lstrip("/")
            if target.startswith("./"):
                target = target[2:]
            if ".." in target.split("/"):
                continue
            targets.add(target)
            if frag:
                anchors.add((target, frag))
    return {
        "targets": sorted(targets),
        "anchors": sorted(anchors),
        "tools": len(data.get("tools", [])),
    }


def load_sitemap_locs(sitemap: Path) -> set[str]:
    if not sitemap.is_file():
        raise BadInput(f"sitemap missing: {sitemap}")
    try:
        root = ET.parse(sitemap).getroot()
    except ET.ParseError as exc:
        raise BadInput(f"sitemap malformed: {exc}") from exc
    locs: set[str] = set()
    for el in root.iter():
        if el.tag.rsplit("}", 1)[-1] == "loc" and el.text:
            locs.add(el.text.strip())
    return locs


def _loc_rel(loc: str) -> str:
    path = unquote(urlsplit(loc).path)
    if path in ("", "/"):
        return "index.html"
    return path.lstrip("/")


def _iter_nodes(block: Any):
    if isinstance(block, dict):
        graph = block.get("@graph")
        if isinstance(graph, list):
            for node in graph:
                yield node
        elif isinstance(graph, dict):
            yield graph
        else:
            yield block
    elif isinstance(block, list):
        for node in block:
            yield node


def _has_schema_context(node: Any) -> bool:
    if isinstance(node, dict):
        ctx = node.get("@context")
        if ctx is not None and "schema.org" in json.dumps(ctx, ensure_ascii=False):
            return True
        return any(_has_schema_context(v) for v in node.values())
    if isinstance(node, list):
        return any(_has_schema_context(v) for v in node)
    return False


def audit_og(rel: str, text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    m = _TITLE_RE.search(text)
    title = m.group(1) if m else None
    og_title, og_title_line = _find_meta(text, "(?:property|name)", "og:title")
    og_desc, og_desc_line = _find_meta(text, "(?:property|name)", "og:description")
    meta_desc, _ = _find_meta(text, "name", "description")
    if og_title is None:
        out.append(_finding(rel, "O1", "og_title_missing", 0,
                            "no og:title meta tag"))
    elif title is not None and norm(og_title) != norm(title):
        out.append(_finding(
            rel, "O2", "og_title_mismatch", og_title_line,
            f"og:title {og_title!r} != <title> {title!r}"))
    if og_desc is None:
        out.append(_finding(rel, "O3", "og_description_missing", 0,
                            "no og:description meta tag"))
    elif meta_desc is not None and norm(og_desc) != norm(meta_desc):
        out.append(_finding(
            rel, "O4", "og_description_mismatch", og_desc_line,
            f"og:description {og_desc!r} != meta description {meta_desc!r}"))
    return out


def audit_jsonld(rel: str, text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    blocks = [(m.group(1), _line_of(text, m.start()))
              for m in _JSONLD_RE.finditer(text)]
    if not blocks:
        out.append(_finding(rel, "J1", "jsonld_missing", 0,
                            "no application/ld+json block"))
        return out
    expected = expected_canonical(rel)
    for raw, line in blocks:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            out.append(_finding(
                rel, "J2", "jsonld_invalid", line,
                f"unparseable JSON-LD: {exc.msg} (col {exc.colno})"))
            continue
        if not isinstance(data, (dict, list)):
            out.append(_finding(
                rel, "J2", "jsonld_invalid", line,
                f"JSON-LD root is {type(data).__name__}, not object/array"))
            continue
        if not _has_schema_context(data):
            out.append(_finding(
                rel, "J3", "jsonld_context_missing", line,
                "no @context containing schema.org"))
        for node in _iter_nodes(data):
            if not isinstance(node, dict):
                out.append(_finding(
                    rel, "J2", "jsonld_invalid", line,
                    f"JSON-LD node is {type(node).__name__}, not object"))
                continue
            if "@type" not in node:
                out.append(_finding(
                    rel, "J4", "jsonld_type_missing", line,
                    "JSON-LD node without @type"))
            url = node.get("url")
            if isinstance(url, str) and url != expected:
                out.append(_finding(
                    rel, "J5", "jsonld_url_mismatch", line,
                    f"JSON-LD url {url!r} != canonical {expected!r}"))
    return out


def scan(site_root: Path, sitemap: Path | None = None) -> dict[str, Any]:
    site_root = Path(site_root)
    if not site_root.is_dir():
        raise BadInput(f"site root missing: {site_root}")
    sitemap_path = Path(sitemap) if sitemap is not None else site_root / "sitemap.xml"
    locs = load_sitemap_locs(sitemap_path)
    data = load_island(site_root)
    surface = surface_from_island(data)
    targets = surface["targets"]
    anchors = surface["anchors"]
    surface_set = set(targets)

    findings: list[dict[str, Any]] = []
    texts: dict[str, str] = {}
    pages_audited = 0

    for loc in sorted(locs):
        rel = _loc_rel(loc)
        basename = rel.rsplit("/", 1)[-1]
        hub_family = (rel in surface_set
                      or basename.startswith("oss-")
                      or "/oss-tools/" in "/" + rel)
        if hub_family and not (site_root / rel).is_file():
            findings.append(_finding(
                rel, "S2", "sitemap_loc_no_file", 0,
                f"sitemap loc {loc!r} has no file {rel!r}"))

    for rel in targets:
        path = site_root / rel
        expected = expected_canonical(rel)
        if not path.is_file():
            findings.append(_finding(
                rel, "S3", "page_missing", 0,
                f"OSS hub surface page {rel!r} absent (island href)"))
            continue
        pages_audited += 1
        text = path.read_text(encoding="utf-8", errors="replace")
        texts[rel] = text
        if expected not in locs:
            findings.append(_finding(
                rel, "S1", "sitemap_loc_missing", 0,
                f"canonical {expected!r} absent from sitemap <loc>"))
        findings.extend(audit_og(rel, text))
        findings.extend(audit_jsonld(rel, text))

    for target, frag in anchors:
        text = texts.get(target)
        if text is None:
            continue
        if not re.search(
            r'\b(?:id|name)=["\']' + re.escape(frag) + r'["\']', text):
            findings.append(_finding(
                target, "S4", "anchor_missing", 0,
                f"island href fragment #{frag} has no id in {target!r}"))

    findings.sort(key=lambda f: (f["file"], f["law"], f["kind"], f["line"],
                                 f["detail"]))
    counts: dict[str, int] = {}
    for f in findings:
        counts[f["kind"]] = counts.get(f["kind"], 0) + 1

    return {
        "schema": SCHEMA,
        "site_root": str(site_root),
        "sitemap_locs": len(locs),
        "surface": targets,
        "tools": surface["tools"],
        "anchors_checked": len(anchors),
        "pages_audited": pages_audited,
        "findings": findings,
        "counts_by_kind": dict(sorted(counts.items())),
        "total_findings": len(findings),
        "clean": not findings,
    }


def render_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# OSS Hub Validation — sitemap / og parity / JSON-LD",
        "",
        f"- schema: `{payload['schema']}`",
        f"- tools in island: {payload['tools']}",
        f"- surface pages: {len(payload['surface'])}",
        f"- pages audited: {payload['pages_audited']}",
        f"- anchors checked: {payload['anchors_checked']}",
        f"- sitemap locs: {payload['sitemap_locs']}",
        f"- findings: {payload['total_findings']}",
        f"- clean: {'yes' if payload['clean'] else 'no'}",
        "",
    ]
    if not payload["findings"]:
        lines.append("No findings.")
        lines.append("")
        return "\n".join(lines)
    lines.append("| file | law | kind | line | detail |")
    lines.append("|---|---|---|---|---|")
    for f in payload["findings"]:
        detail = str(f["detail"]).replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {f['file']} | {f['law']} | {f['kind']} | "
                     f"{f['line']} | {detail} |")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Unified OSS hub sitemap / og parity / JSON-LD verifier.")
    ap.add_argument("--root", default=str(DEFAULT_SITE),
                    help="site directory (default: <repo>/site)")
    ap.add_argument("--sitemap", default=None,
                    help="sitemap XML (default: <root>/sitemap.xml)")
    ap.add_argument("--json", action="store_true", dest="as_json",
                    help="print the JSON payload to stdout")
    ap.add_argument("--out", default=None,
                    help="write the deterministic Markdown report here")
    args = ap.parse_args(argv)

    try:
        payload = scan(Path(args.root),
                       Path(args.sitemap) if args.sitemap else None)
    except BadInput as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    md = render_markdown(payload)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    if args.as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True))
    else:
        print(md, end="")
    return 0 if payload["clean"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
