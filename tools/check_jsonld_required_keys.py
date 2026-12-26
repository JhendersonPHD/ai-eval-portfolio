#!/usr/bin/env python3
"""check_jsonld_required_keys.py — JSON-LD required-keys + graph-reference
auditor for the portfolio HTML corpus (wave W362).

Why it exists alongside the three current JSON-LD tools: W263
``tools/check_jsonld.py`` owns block SYNTAX (@context/@type presence); W346
``scripts/check_jsonld_fields.py`` runs a census map with NO software-family
entry (grep: zero matches for SoftwareApplication); W367
``tools/check_article_ld.py`` owns the Article-family required fields
(headline/datePublished/author/image); ``scripts/check_person_jsonld.py``
owns cross-PAGE Person identity drift. None of them checks (a) the Google
software-app rich-result keys on the live nodes (2026-12 census: 47
WebApplication + 7 SoftwareApplication), nor (b) GRAPH-REFERENCE integrity:
an ``@id`` reference resolving to nothing, or a node with no ``@id`` inside a
multi-node page, is silently dropped — the block parses, the census passes,
the entity is still off-graph (schema.org data model
https://schema.org/docs/gs.html; Google
https://developers.google.com/search/docs/appearance/structured-data/sd-policies#link-your-entities).

Extraction: the HTMLParser-backed ``_LdCollector`` from check_article_ld.py
(attribute-order safe, case-insensitive type match). Blocks whose body is
invalid JSON are counted, never lawed here (W263 owns invalid_json).

Severe laws (finding = {file, line, law, kind, detail}):
  R1 software_name_missing      a node typed SoftwareApplication /
                                WebApplication / MobileApplication /
                                DesktopApplication (or --software-types) has
                                no non-empty ``name``.
  R2 software_category_missing  such a node lacks a non-empty
                                ``applicationCategory`` — one of Google's
                                recommended properties gating the app rich
                                result.
  R3 offer_price_incomplete     the node carries ``offers`` but the value is
                                empty / a non-list scalar / an entry lacking
                                non-empty ``price`` OR ``priceCurrency`` —
                                Google: an invalid offers price disqualifies
                                the snippet.
  R4 rating_count_invalid       ``aggregateRating`` present with no positive
                                numeric ``ratingCount`` (absent, non-numeric,
                                bool, <= 0; a numeric string like "1200"
                                counts) — a rating without a believable count
                                can be suppressed and invites a spam signal.
  R5 dangling_id_reference      a reference object — a dict whose ``@id`` is
                                accompanied by at most one non-@ property
                                (the canonical schema.org reference form,
                                with or without @type) — whose target ``@id``
                                is defined NOWHERE in the same file: the
                                relationship points at nothing.

Advisories (rc-neutral, W262 split):
  A2 unlinkable_toplevel_node   in a page whose blocks collectively hold >=2
                                document-level nodes, a top-level node with no
                                ``@id`` — it can never be the target of a
                                reference, so every relationship a recruiter's
                                crawler (or Google) could infer is lost.
  A1 software_os_missing        software-family node without non-empty
                                ``operatingSystem`` (recommended; "any" is
                                honest for a web app).
  P1 person_url_offcanonical    a Person node's ``url`` missing or != the
                                --canonical-url (slash-normalised); identity
                                splits across URLs. Cross-page drift stays
                                W345 S1's law.
  P2 person_sameas_missing      identity-grade Person (jobTitle / description
                                / knowsAbout) with no non-empty ``sameAs``.

Census keys: pages_scanned, blocks_total, blocks_parsed, software_nodes,
person_nodes, ids_defined, refs_total, findings, advisories.

rc: 0 clean | 1 findings | 2 usage / every input unreadable (the W360/W361
0/1/2 family). NO CLOCK — byte-stable output. Deterministic order:
(file, line, law, detail).

Usage:
    python3 tools/check_jsonld_required_keys.py site/agent-index.html ...
    python3 tools/check_jsonld_required_keys.py --root site --json
    python3 tools/check_jsonld_required_keys.py page.html --quiet
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_article_ld import _LdCollector  # HTMLParser extraction (W367)

SCHEMA = "l3-portfolio/jsonld-required-keys/v1"
DEFAULT_CANONICAL = "https://jonathonhendersonphd.com/"

SOFTWARE_TYPES = ("SoftwareApplication", "WebApplication",
                  "MobileApplication", "DesktopApplication")


# ---------------------------------------------------------------------------
# predicates / walkers
# ---------------------------------------------------------------------------

def _nonempty_str(v):
    return isinstance(v, str) and v.strip() != ""


def _types_of(node):
    t = node.get("@type")
    if isinstance(t, str):
        return [t]
    if isinstance(t, list):
        return [x for x in t if isinstance(x, str)]
    return []


def iter_nodes(parsed):
    """Every dict carrying @type anywhere in a parsed block (list roots and
    @graph included), document order."""
    out = []

    def rec(n):
        if isinstance(n, list):
            for x in n:
                rec(x)
            return
        if not isinstance(n, dict):
            return
        if _types_of(n):
            out.append(n)
        for key in sorted(k for k in n if k not in ("@context", "@type")):
            rec(n[key])
    rec(parsed)
    return out


def iter_toplevel(parsed):
    """Document-level nodes: the dict itself, each list item, each @graph
    item."""
    if isinstance(parsed, list):
        return [x for x in parsed if isinstance(x, dict)]
    if isinstance(parsed, dict):
        g = parsed.get("@graph")
        if isinstance(g, list):
            return [x for x in g if isinstance(x, dict)]
        if _types_of(parsed):
            return [parsed]
    return []


def ref_target(val):
    """@id when val is a schema.org REFERENCE object: a dict carrying a
    non-empty @id plus at most ONE non-@ property (the {"@id": "#x", "name":
    "..."} hint form). A full node (2+ props) is a definition, not a
    reference."""
    if not isinstance(val, dict):
        return None
    if not _nonempty_str(val.get("@id")):
        return None
    props = [k for k in val if not k.startswith("@")]
    return val["@id"] if len(props) <= 1 else None


def collect_refs(node, out):
    """Append (property, target) for every reference object anywhere in the
    subtree."""
    if isinstance(node, list):
        for x in node:
            collect_refs(x, out)
        return
    if not isinstance(node, dict):
        return
    for key, val in node.items():
        if key == "@id":
            continue                     # own id is a definition, not a ref
        t = ref_target(val)
        if t:
            out.append((key, t))
        if isinstance(val, list):
            for item in val:
                t2 = ref_target(item)
                if t2:
                    out.append((key, t2))
        collect_refs(val, out)


# ---------------------------------------------------------------------------
# node laws
# ---------------------------------------------------------------------------

def _label(node):
    name = node.get("name")
    if not _nonempty_str(name):
        name = node.get("headline")
    return name if _nonempty_str(name) else "/".join(_types_of(node)) or "?"


def _rating_count_ok(cnt):
    if isinstance(cnt, bool):
        return False
    if isinstance(cnt, (int, float)):
        return cnt > 0
    if isinstance(cnt, str):
        try:                            # "1200" / "1_240" are believable
            return float(cnt.replace("_", "").strip()) > 0
        except ValueError:
            return False
    return False


def _software_laws(line, node, fname, findings, advisories):
    types = "/".join(_types_of(node))
    if not _nonempty_str(node.get("name")):
        findings.append({
            "file": fname, "line": line, "law": "R1",
            "kind": "software_name_missing",
            "detail": "%s node has no non-empty 'name' — Google needs the app "
                      "name to render the software-app rich result at all"
                      % types})
    if not _nonempty_str(node.get("applicationCategory")):
        findings.append({
            "file": fname, "line": line, "law": "R2",
            "kind": "software_category_missing",
            "detail": "%s 'name=%s' lacks 'applicationCategory' — a "
                      "recommended property that gates the app rich result"
                      % (types, _label(node))})
    if not _nonempty_str(node.get("operatingSystem")):
        advisories.append({
            "file": fname, "line": line, "law": "A1",
            "kind": "software_os_missing",
            "detail": "%s 'name=%s' lacks 'operatingSystem' (recommended; "
                      "'any' is honest for a web app)" % (types,
                                                          _label(node))})
    offers = node.get("offers")
    if offers is not None:
        bad = None
        entries = [offers] if isinstance(offers, dict) else offers
        if not isinstance(entries, list) or not entries:
            bad = "empty or non-offer 'offers' value (%r)" % (
                json.dumps(offers, sort_keys=True)[:60],)
        else:
            for o in entries:
                if (not isinstance(o, dict)
                        or not _nonempty_str(str(o.get("price", "")))
                        or not _nonempty_str(o.get("priceCurrency"))):
                    bad = "offer entry %r lacks non-empty price/priceCurrency" \
                        % (json.dumps(o, sort_keys=True)[:60],)
                    break
        if bad:
            findings.append({
                "file": fname, "line": line, "law": "R3",
                "kind": "offer_price_incomplete",
                "detail": "%s 'name=%s': %s — Google: an invalid offers price "
                          "disqualifies the app snippet"
                          % (types, _label(node), bad)})
    ar = node.get("aggregateRating")
    if ar is not None:
        cnt = ar.get("ratingCount") if isinstance(ar, dict) else None
        if not _rating_count_ok(cnt):
            findings.append({
                "file": fname, "line": line, "law": "R4",
                "kind": "rating_count_invalid",
                "detail": "%s 'name=%s' carries aggregateRating "
                          "(ratingValue=%r) but no positive numeric "
                          "'ratingCount' — a rating without a believable "
                          "count can be suppressed and invites a spam signal"
                          % (types, _label(node),
                             ar.get("ratingValue") if isinstance(ar, dict)
                             else ar)})


def _person_laws(line, node, fname, canonical_url, advisories):
    url = node.get("url")
    if not _nonempty_str(url) or (url.strip().rstrip("/") + "/") != \
            (canonical_url.strip().rstrip("/") + "/"):
        advisories.append({
            "file": fname, "line": line, "law": "P1",
            "kind": "person_url_offcanonical",
            "detail": "Person 'name=%s' url=%r is absent or differs from the "
                      "canonical site url %r — identity signals split across "
                      "two URLs for recruiters and crawlers"
                      % (_label(node), url, canonical_url)})
    identity = any(k in node for k in ("jobTitle", "description",
                                       "knowsAbout"))
    sameas = node.get("sameAs")
    has_sameas = ((isinstance(sameas, list)
                   and any(_nonempty_str(x) for x in sameas))
                  or _nonempty_str(sameas))
    if identity and not has_sameas:
        advisories.append({
            "file": fname, "line": line, "law": "P2",
            "kind": "person_sameas_missing",
            "detail": "identity-grade Person 'name=%s' (jobTitle/description/"
                      "knowsAbout present) has no non-empty sameAs — E-E-A-T "
                      "footprints (GitHub/Scholar/LinkedIn) not linked to "
                      "this node" % _label(node)})


# ---------------------------------------------------------------------------
# per-file audit
# ---------------------------------------------------------------------------

def audit_file(path, software_types, canonical_url, findings, advisories,
               census):
    fname = str(path)
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return {"file": fname, "read_error": str(exc)}
    collector = _LdCollector()
    try:
        collector.feed(text)
    except Exception:                    # noqa: BLE001 — broken HTML
        pass
    blocks = collector.blocks
    census["blocks_total"] += len(blocks)
    docs = []
    for line, body in blocks:
        if body.strip() == "":
            continue
        try:
            doc = json.loads(body)
        except json.JSONDecodeError:
            continue                     # W263 owns invalid_json
        docs.append((line, doc))
        census["blocks_parsed"] += 1

    soft = {t.lower() for t in software_types}
    ids = set()
    refs = []                            # (line, prop, target)
    toplevel = []                        # (line, node)
    for line, doc in docs:
        for n in iter_nodes(doc):
            if _nonempty_str(n.get("@id")):
                ids.add(n["@id"])
            tset = {t.lower() for t in _types_of(n)}
            if tset & soft:
                census["software_nodes"] += 1
                _software_laws(line, n, fname, findings, advisories)
            if "person" in tset:
                census["person_nodes"] += 1
                _person_laws(line, n, fname, canonical_url, advisories)
        doc_refs = []
        collect_refs(doc, doc_refs)
        for prop, target in doc_refs:
            refs.append((line, prop, target))
        toplevel.extend((line, n) for n in iter_toplevel(doc))
    census["ids_defined"] += len(ids)
    census["refs_total"] += len(refs)

    for (line, prop, target) in refs:
        if target not in ids:
            findings.append({
                "file": fname, "line": line, "law": "R5",
                "kind": "dangling_id_reference",
                "detail": "reference via property '%s' to @id %r resolves to "
                          "nothing in this file — Google drops the "
                          "relationship and the entity hangs off-graph"
                          % (prop, target)})
    if len(toplevel) >= 2:
        for (line, n) in toplevel:
            if not _nonempty_str(n.get("@id")):
                advisories.append({
                    "file": fname, "line": line, "law": "A2",
                    "kind": "unlinkable_toplevel_node",
                    "detail": "document-level node '%s' (%s) has no @id in a "
                              "multi-node page — it can never be referenced, "
                              "so relationships to it are unrepresentable"
                              % (_label(n), "/".join(_types_of(n)) or "?")})
    return {"file": fname, "blocks": len(blocks), "parsed": len(docs),
            "ids": len(ids), "refs": len(refs), "toplevel": len(toplevel)}


# ---------------------------------------------------------------------------
# driver
# ---------------------------------------------------------------------------

def audit(paths, software_types=SOFTWARE_TYPES, canonical_url=DEFAULT_CANONICAL):
    findings = []
    advisories = []
    census = dict(pages_scanned=0, blocks_total=0, blocks_parsed=0,
                  software_nodes=0, person_nodes=0, ids_defined=0,
                  refs_total=0, findings=0, advisories=0)
    files = [audit_file(p, software_types, canonical_url, findings,
                        advisories, census) for p in paths]
    ok = [f for f in files if "read_error" not in f]
    key = lambda x: (x["file"], x["line"], x["law"], x["detail"])
    findings.sort(key=key)
    advisories.sort(key=key)
    census.update(pages_scanned=len(ok), findings=len(findings),
                  advisories=len(advisories))
    by_law = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    adv_by_law = {}
    for a in advisories:
        adv_by_law[a["law"]] = adv_by_law.get(a["law"], 0) + 1
    rc = 2 if not ok else (1 if findings else 0)
    return {"schema": SCHEMA, "canonical_url": canonical_url,
            "software_types": list(software_types), "census": census,
            "by_law": by_law, "advisories_by_law": adv_by_law,
            "findings": findings, "advisories": advisories, "files": files,
            "read_errors": [f for f in files if "read_error" in f], "rc": rc}


def render_md(rep):
    c = rep["census"]
    L = ["# JSON-LD required-keys + graph-reference audit", "",
         "pages %d | blocks %d/%d parsed | software nodes %d | Person nodes "
         "%d | @ids %d | refs %d | findings %d | advisories %d"
         % (c["pages_scanned"], c["blocks_parsed"], c["blocks_total"],
            c["software_nodes"], c["person_nodes"], c["ids_defined"],
            c["refs_total"], c["findings"], c["advisories"]), ""]
    for f in rep["read_errors"]:
        L.append("- READ ERROR %s: %s" % (f["file"], f["read_error"]))
    if rep["read_errors"]:
        L.append("")
    if not rep["findings"]:
        L.append("No severe findings.")
    else:
        for f in rep["findings"]:
            L.append("- %s:%d [%s] %s" % (f["file"], f["line"], f["law"],
                                          f["detail"]))
    L.append("")
    if rep["advisories"]:
        L.append("## Advisories")
        for a in rep["advisories"]:
            L.append("- %s:%d (advisory) [%s] %s"
                     % (a["file"], a["line"], a["law"], a["detail"]))
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="check_jsonld_required_keys.py",
        description="JSON-LD required-keys + graph-reference auditor "
                    "(R1-R5 severe, A1/A2/P1/P2 advisory; schema %s)"
                    % SCHEMA)
    ap.add_argument("paths", nargs="*", help="HTML files")
    ap.add_argument("--root", help="scan *.html recursively under this dir")
    ap.add_argument("--canonical-url", default=DEFAULT_CANONICAL)
    ap.add_argument("--software-types", default=",".join(SOFTWARE_TYPES))
    ap.add_argument("--json", action="store_true", help="machine report")
    ap.add_argument("--quiet", action="store_true", help="rc only")
    args = ap.parse_args(argv)
    paths = list(args.paths)
    if args.root:
        root = Path(args.root)
        if not root.is_dir():
            sys.stderr.write("error: --root is not a directory: %s\n" % root)
            return 2
        paths += sorted(str(p) for p in root.rglob("*.html"))
    paths = list(dict.fromkeys(paths))
    if not paths:
        sys.stderr.write("error: no HTML inputs (give files or --root)\n")
        return 2
    st = tuple(x.strip() for x in args.software_types.split(",") if x.strip())
    rep = audit(paths, software_types=st, canonical_url=args.canonical_url)
    if rep["rc"] == 2 and not args.quiet:
        for f in rep["read_errors"]:
            sys.stderr.write("error: unreadable %s: %s\n"
                             % (f["file"], f["read_error"]))
    if args.quiet:
        return rep["rc"]
    if args.json:
        sys.stdout.write(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    else:
        sys.stdout.write(render_md(rep))
    return rep["rc"]


if __name__ == "__main__":
    sys.exit(main())
