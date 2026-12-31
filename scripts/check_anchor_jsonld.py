#!/usr/bin/env python3
"""Wave 75 (2026-12-21) — broken-anchor & JSON-LD @graph/@type smoke validator.

Two offline contracts over every HTML page under the site root
(default: ``<repo>/site``, ``site/**/*.html``):

ANCHORS
  * every ``id="..."`` (double or single quoted) is collected per page;
    the ``(?<![\\w-])`` boundary keeps ``data-id`` from matching.
  * every ``href`` value carrying a fragment is classified:
      - ``#frag``          -> same-page anchor: ``frag`` must be an id
                              of the page itself;
      - ``page.html#frag`` -> cross-page anchor: the file resolves
                              against the page's directory (or the site
                              root for a leading ``/``), and ``frag``
                              must be an id of that page;
      - ``mailto:``/``tel:``/``javascript:``/``data:``/``http(s):``/
        protocol-relative ``//``, empty values, bare ``#``, empty
        fragments and non-HTML targets are skipped by class.
    A ``?query`` between path and fragment is stripped before
    resolution. File existence WITHOUT a fragment is owned by
    ``scripts/check_internal_links.py`` (wave 282) and is NOT re-checked
    here beyond the cross-page anchor targets.
  * an id used more than once on one page is reported: browsers resolve
    ``#frag`` to the FIRST match, so a duplicate is a latent defect.
  * ``<a name="...">`` is NOT collected: measured 0 occurrences across
    the live site (2026-12-21). If one ever lands, extend ``collect_ids``.

JSON-LD
  * every ``<script type="application/ld+json">`` block must parse as
    strict JSON. ``scripts/check_seo_meta.py`` (wave 253) owns parse +
    ``@context``; this validator owns the GRAPH/TYPE structure on top.
  * a top-level object is one node; a top-level list's elements are
    nodes; anything else is a finding.
  * a node carrying ``@graph``: the value must be a list, and every
    graph entry must be an object with a well-formed ``@type`` (a
    non-empty string, or a list of non-empty strings).
  * a node WITHOUT ``@graph`` must itself carry a well-formed
    ``@type``.

Exit codes: ``0`` = clean, ``2`` = findings, ``1`` = usage/IO error.
Identical contract to ``scripts/check_internal_links.py`` (wave 282).

Offline and deterministic: stdlib only, no network, no browser.
Findings are sorted by (relpath, block, code, detail) so repeated runs
produce byte-identical output. Pure functions (``collect_ids``,
``collect_hrefs``, ``classify_href``, ``check_anchors``,
``check_jsonld``, ``check_site``) are importable for pytest pins (see
``test_wave75_check_anchor_jsonld_pins.py``).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"

# (?<![\w-]) boundary: "data-id" / "xhref" must NOT match as id/href.
_ID_RE = re.compile(r"""(?<![\w-])id\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_HREF_RE = re.compile(
    r"""(?<![\w-])href\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I,
)
_LDJSON_RE = re.compile(
    r"""<script[^>]*type\s*=\s*["']application/ld\+json["'][^>]*>(.*?)</script>""",
    re.I | re.S,
)

# value-lowercase-prefix -> skip class label; order matters (schemes first).
_SKIP_PREFIXES: Tuple[Tuple[str, str], ...] = (
    ("data:", "data"),
    ("mailto:", "mailto"),
    ("tel:", "tel"),
    ("javascript:", "javascript"),
    ("http:", "http"),
    ("https:", "https"),
    ("//", "protocol-relative"),
)


def collect_ids(text: str) -> List[str]:
    """All ``id`` attribute values in ``text``, in document order
    (duplicates included — callers decide what a duplicate means)."""
    out: List[str] = []
    for m in _ID_RE.finditer(text):
        out.append(m.group(1) if m.group(1) is not None else (m.group(2) or ""))
    return out


def collect_hrefs(text: str) -> List[str]:
    """All ``href`` attribute values in ``text``, in document order."""
    out: List[str] = []
    for m in _HREF_RE.finditer(text):
        out.append(m.group(1) if m.group(1) is not None else (m.group(2) or ""))
    return out


def classify_href(value: str) -> Tuple[str, str, str]:
    """Return ``(kind, path, fragment)`` for a raw href value.

    ``kind`` is one of:
      * ``"same-page"``  — ``#frag``; ``fragment`` is the anchor name;
      * ``"cross-page"`` — ``path#frag``; both parts returned;
      * ``"skip:<label>"`` — empty, bare ``#``, empty fragment, scheme
        skip, or a value with no fragment (file existence owned by
        check_internal_links.py).
    ``path`` is ``""`` for same-page and skip classes.
    """
    v = value.strip()
    if not v:
        return ("skip:empty", "", "")
    if v.startswith("#"):
        frag = v[1:]
        if not frag:
            return ("skip:bare-hash", "", "")
        return ("same-page", "", frag)
    low = v.lower()
    for prefix, label in _SKIP_PREFIXES:
        if low.startswith(prefix):
            return ("skip:" + label, "", "")
    if "#" not in v:
        return ("skip:no-fragment", "", "")
    path, frag = v.split("#", 1)
    path = path.split("?", 1)[0].split("&", 1)[0]
    if not frag:
        return ("skip:empty-fragment", path, "")
    return ("cross-page", path, frag)


def resolve_target(page: Path, site: Path, path: str) -> Path:
    """Resolve a cross-page anchor path against the page dir or site
    root (leading ``/``)."""
    if path.startswith("/"):
        return (site / path.lstrip("/")).resolve()
    return (page.parent / path).resolve()


def target_key(target: Path, site: Path) -> str:
    try:
        return target.relative_to(site).as_posix()
    except ValueError:
        return str(target)


def _type_ok(value: Any) -> bool:
    """A well-formed schema.org ``@type``: non-empty string, or list of
    non-empty strings."""
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, list):
        return bool(value) and all(
            isinstance(x, str) and x.strip() for x in value
        )
    return False

def _type_names(value: Any) -> set:
    """Set of @type strings for a well-formed @type value, else empty."""
    if isinstance(value, str) and value.strip():
        return {value.strip()}
    if isinstance(value, list) and value and all(
            isinstance(x, str) and x.strip() for x in value):
        return {x.strip() for x in value}
    return set()


def _validate_typed(node: Dict[str, Any], prefix: str,
                    findings: List[Tuple[str, int, str, str]], bi: int,
                    rel: str) -> None:
    """Required-field checks for the @types walkthrough pages actually use.

    ``prefix`` locates the node in findings (e.g. ``graph[2]`` or ``node``).
    Only types with a checked contract here are inspected; unknown types
    pass. BreadcrumbList positions must be exactly 1..n in list order.
    """
    types = _type_names(node.get("@type"))
    if not types:
        return
    def need(field: str) -> None:
        if not isinstance(node.get(field), str) or not node[field].strip():
            findings.append((rel, bi, "missing-field", f"{prefix}.{field}"))
    if "SoftwareApplication" in types or "WebApplication" in types:
        need("name")
    if "VideoObject" in types:
        need("name")
        need("contentUrl")
    if "BreadcrumbList" in types:
        items = node.get("itemListElement")
        if not isinstance(items, list) or not items:
            findings.append((rel, bi, "missing-field", f"{prefix}.itemListElement"))
            return
        for i, el in enumerate(items):
            if not isinstance(el, dict) or "ListItem" not in _type_names(el.get("@type")):
                findings.append((rel, bi, "bad-item", f"{prefix}.itemListElement[{i}]"))
                continue
            pos = el.get("position")
            if isinstance(pos, bool) or not isinstance(pos, int) or pos != i + 1:
                findings.append((rel, bi, "bad-position",
                                 f"{prefix}.itemListElement[{i}].position"))
            if not el.get("item"):
                findings.append((rel, bi, "missing-field",
                                 f"{prefix}.itemListElement[{i}].item"))
    if "HowTo" in types:
        steps = node.get("step")
        if not isinstance(steps, list) or not steps:
            findings.append((rel, bi, "missing-field", f"{prefix}.step"))
            return
        for i, st in enumerate(steps):
            if not isinstance(st, dict) or "HowToStep" not in _type_names(st.get("@type")):
                findings.append((rel, bi, "bad-step", f"{prefix}.step[{i}]"))
                continue
            if not (isinstance(st.get("name"), str) and st["name"].strip()) \
                    and not (isinstance(st.get("text"), str) and st["text"].strip()):
                findings.append((rel, bi, "missing-field", f"{prefix}.step[{i}].name/text"))


def check_anchors(site: Path) -> Dict[str, Any]:
    """Walk ``site/**/*.html`` and measure the anchor contract:
    pages, ids_total, dup_ids, anchors refs/checked/skips/broken.

    ``broken`` rows are ``(relpath, href_value, kind, detail)`` sorted;
    ``dup_ids`` rows are ``(relpath, id, count)`` sorted.
    """
    pages = sorted(site.rglob("*.html"))
    ids_by_page: Dict[str, List[str]] = {}
    ids_total = 0
    dup_ids: List[Tuple[str, str, int]] = []
    for page in pages:
        rel = page.relative_to(site).as_posix()
        ids = collect_ids(page.read_text(encoding="utf-8", errors="replace"))
        ids_by_page[rel] = ids
        ids_total += len(ids)
        counts: Dict[str, int] = {}
        for i in ids:
            counts[i] = counts.get(i, 0) + 1
        for i, c in sorted(counts.items()):
            if c > 1:
                dup_ids.append((rel, i, c))
    dup_ids.sort()

    refs_total = 0
    checked = 0
    skips: Dict[str, int] = {}
    broken: List[Tuple[str, str, str, str]] = []
    for page in pages:
        rel = page.relative_to(site).as_posix()
        text = page.read_text(encoding="utf-8", errors="replace")
        for value in collect_hrefs(text):
            refs_total += 1
            kind, path, frag = classify_href(value)
            if kind.startswith("skip:"):
                skips[kind] = skips.get(kind, 0) + 1
                continue
            if kind == "same-page":
                checked += 1
                if frag not in ids_by_page[rel]:
                    broken.append((rel, value, "same-page-missing-id", frag))
                continue
            # cross-page
            target = resolve_target(page, site, path)
            if not target.exists():
                checked += 1
                broken.append((rel, value, "target-missing",
                               target_key(target, site)))
                continue
            if target.suffix.lower() != ".html":
                skips["non-html-target"] = skips.get("non-html-target", 0) + 1
                continue
            trel = target_key(target, site)
            tids = ids_by_page.get(trel)
            if tids is None:
                tids = collect_ids(target.read_text(encoding="utf-8",
                                                    errors="replace"))
            checked += 1
            if frag not in tids:
                broken.append((rel, value, "cross-page-missing-id",
                               trel + "#" + frag))
    broken.sort()
    return {
        "pages": len(pages),
        "ids_total": ids_total,
        "dup_ids": [list(r) for r in dup_ids],
        "anchors": {
            "refs": refs_total,
            "checked": checked,
            "skips": dict(sorted(skips.items())),
            "broken": [list(r) for r in broken],
        },
    }


def check_jsonld(site: Path) -> Dict[str, Any]:
    """Walk ``site/**/*.html`` and measure the JSON-LD contract:
    blocks, graphs, entries, typed, and sorted findings
    ``(relpath, block_index, code, detail)``."""
    pages = sorted(site.rglob("*.html"))
    blocks = 0
    graphs = 0
    entries = 0
    typed = 0
    findings: List[Tuple[str, int, str, str]] = []
    for page in pages:
        rel = page.relative_to(site).as_posix()
        text = page.read_text(encoding="utf-8", errors="replace")
        for bi, m in enumerate(_LDJSON_RE.finditer(text)):
            blocks += 1
            raw = m.group(1)
            try:
                doc = json.loads(raw)
            except json.JSONDecodeError as exc:
                findings.append((rel, bi, "parse-error", str(exc)[:80]))
                continue
            nodes: List[Any]
            if isinstance(doc, dict):
                nodes = [doc]
            elif isinstance(doc, list):
                nodes = doc
            else:
                findings.append((rel, bi, "node-not-object",
                                 "top-level " + type(doc).__name__))
                continue
            for node in nodes:
                if not isinstance(node, dict):
                    findings.append((rel, bi, "node-not-object",
                                     type(node).__name__))
                    continue
                graph = node.get("@graph")
                if graph is None and "@type" in node:
                    if _type_ok(node["@type"]):
                        typed += 1
                        _validate_typed(node, "node", findings, bi, rel)
                    else:
                        findings.append((rel, bi, "bad-type",
                                         repr(node["@type"])[:60]))
                    continue
                if graph is None:
                    findings.append((rel, bi, "node-missing-type", ""))
                    continue
                if "@type" in node and not _type_ok(node["@type"]):
                    findings.append((rel, bi, "bad-type",
                                     repr(node["@type"])[:60]))
                graphs += 1
                if not isinstance(graph, list):
                    findings.append((rel, bi, "graph-not-list",
                                     type(graph).__name__))
                    continue
                for gi, entry in enumerate(graph):
                    entries += 1
                    if not isinstance(entry, dict):
                        findings.append((rel, bi, "entry-not-object",
                                         "graph[%d] %s" % (gi,
                                         type(entry).__name__)))
                        continue
                    if "@type" not in entry:
                        findings.append((rel, bi, "entry-missing-type",
                                         "graph[%d]" % gi))
                        continue
                    if _type_ok(entry["@type"]):
                        typed += 1
                        _validate_typed(entry, f"graph[{gi}]", findings, bi, rel)
                    else:
                        findings.append((rel, bi, "entry-bad-type",
                                         "graph[%d] %s" % (
                                             gi, repr(entry["@type"])[:40])))
    findings.sort()
    return {
        "blocks": blocks,
        "graphs": graphs,
        "entries": entries,
        "typed": typed,
        "findings": [list(f) for f in findings],
    }


def check_site(site: Path) -> Dict[str, Any]:
    """Both contracts in one measurement dict (JSON-serialisable)."""
    out: Dict[str, Any] = {"site": site.as_posix()}
    out.update(check_anchors(site))
    out["jsonld"] = check_jsonld(site)
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", default=str(DEFAULT_SITE),
                    help="site root to verify (default: <repo>/site)")
    ap.add_argument("--json", action="store_true",
                    help="emit the measurement dict as JSON")
    args = ap.parse_args(argv)

    site = Path(args.site)
    if not site.is_dir():
        print("ANCHOR+JSONLD SMOKE: site root not a directory: %s" % site,
              file=sys.stderr)
        return 1
    res = check_site(site)
    anchors = res["anchors"]
    jsonld = res["jsonld"]
    n_broken = len(anchors["broken"])
    n_findings = len(jsonld["findings"])
    n_dups = len(res["dup_ids"])

    if args.json:
        print(json.dumps(res, sort_keys=True, indent=2))
    else:
        print(
            "ANCHOR+JSONLD SMOKE: pages=%d ids=%d dups=%d | anchors "
            "refs=%d checked=%d broken=%d | jsonld blocks=%d graphs=%d "
            "entries=%d typed=%d findings=%d"
            % (res["pages"], res["ids_total"], n_dups,
               anchors["refs"], anchors["checked"], n_broken,
               jsonld["blocks"], jsonld["graphs"], jsonld["entries"],
               jsonld["typed"], n_findings)
        )
        for rel, value, kind, detail in anchors["broken"]:
            print("BROKEN anchor %s: %s [%s] %s" % (rel, value, kind, detail))
        for rel, ident, count in res["dup_ids"]:
            print("DUP id %s: %r x%d" % (rel, ident, count))
        for rel, bi, code, detail in jsonld["findings"]:
            print("JSON-LD %s block#%d: %s %s" % (rel, bi, code, detail))

    if n_broken or n_findings or n_dups:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())