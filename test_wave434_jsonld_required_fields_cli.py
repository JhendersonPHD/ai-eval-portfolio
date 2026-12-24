#!/usr/bin/env python3
"""Wave 434 pins — jsonld_required_fields_cli.py (5 tests).

Fixtures: tiny tmp_path HTML pages only. Zero network, zero clock.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

_CLI = Path(__file__).resolve().parent / "scripts" / "jsonld_required_fields_cli.py"
_spec = importlib.util.spec_from_file_location("jld_cli", _CLI)
cli = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cli)


def _page(tmp: Path, name: str, *blocks: str) -> Path:
    p = tmp / name
    body = "".join(
        f'<script type="application/ld+json">{b}</script>' for b in blocks)
    p.write_text(f"<!doctype html><html><head>{body}</head><body></body></html>",
                 encoding="utf-8")
    return p


def test_inputlaw_rc2_family(tmp_path: Path) -> None:
    """rc 2: missing root / root not a dir / zero HTML pages."""
    assert cli.main(["--root", str(tmp_path / "nope")]) == 2
    f = tmp_path / "f.html"
    f.write_text("<html></html>", encoding="utf-8")
    assert cli.main(["--root", str(f)]) == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert cli.main(["--root", str(empty)]) == 2


def test_clean_rc0_all_carrier_shapes(tmp_path: Path) -> None:
    """rc 0: name / headline / exempt types / nested @graph+author all clean."""
    _page(tmp_path, "clean.html",
          # Person with name
          json.dumps({"@context": "https://schema.org", "@type": "Person",
                      "name": "Jonathon Henderson"}),
          # TechArticle: headline IS the name carrier (schema.org Article family)
          json.dumps({"@context": "https://schema.org",
                      "@type": "TechArticle",
                      "headline": "CS 35 — Guardrail Taxonomy"}),
          # BreadcrumbList + ListItem: exempt (item/position, no name carrier)
          json.dumps({"@context": "https://schema.org",
                      "@type": "BreadcrumbList",
                      "itemListElement": [
                          {"@type": "ListItem", "position": 1,
                           "item": {"@type": "WebPage", "name": "Home"}},
                          {"@type": "ListItem", "position": 2,
                           "item": "This page"}]}),
          # FAQPage top-level exempt; its Question children still checked
          json.dumps({"@context": "https://schema.org",
                      "@type": "FAQPage",
                      "mainEntity": [
                          {"@type": "Question",
                           "name": "What is CS 35?",
                           "acceptedAnswer": {"@type": "Answer",
                                              "text": "A course."}}]}),
          # QuantitativeValue: exempt value type (unitText carries meaning)
          json.dumps({"@context": "https://schema.org",
                      "@type": "QuantitativeValue",
                      "unitText": "hours", "value": 48}),
          # @graph container (not a node) wrapping checked nodes
          json.dumps({"@context": "https://schema.org",
                      "@graph": [
                          {"@type": "VideoObject",
                           "name": "Hook",
                           "author": {"@type": "Person",
                                      "name": "J.H."}}]}))
    rc = cli.main(["--root", str(tmp_path)])
    assert rc == 0, "clean corpus must be rc 0"
    payload = cli.summarize(tmp_path)
    assert payload["summary"]["findings"] == 0
    # nodes: Person + TechArticle + BreadcrumbList + ListItem x2 + WebPage
    #        + FAQPage + Question + Answer + QuantitativeValue + VideoObject
    #        + author-Person = 12
    assert payload["summary"]["nodes"] == 12, payload["summary"]
    assert payload["summary"]["blocks"] == 6


def test_findings_laws_exact(tmp_path: Path) -> None:
    """V1 json_invalid / V2 context_missing / V3 type_missing / V4 name_missing."""
    _page(tmp_path, "bad.html",
          "{not json",                                        # V1
          json.dumps({"@type": "Person", "name": "X"}),       # V2 context
          json.dumps({"@context": "s", "@graph": [
              {"@id": "https://x/y", "name": "Untyped Thing"},  # V3
              {"@type": "Organization", "url": "https://x"},    # V4 name
          ]}))
    rc = cli.main(["--root", str(tmp_path)])
    assert rc == 1
    payload = cli.summarize(tmp_path)
    by_law = payload["summary"]["by_law"]
    assert by_law == {"json_invalid": 1, "context_missing": 1,
                      "type_missing": 1, "name_missing": 1}, by_law
    laws = {f["law"]: f for f in payload["findings"]}
    assert laws["name_missing"]["type"] == "Organization"
    assert laws["type_missing"]["path"] == "$.@graph[0]"


def test_traversal_depth_and_determinism(tmp_path: Path) -> None:
    """Deep nesting audited (@graph -> itemListElement -> item); byte-stable."""
    deep = json.dumps({"@context": "https://schema.org",
                       "@graph": [{
                           "@type": "CollectionPage",
                           "name": "Col",
                           "mainEntity": {"@type": "OfferCatalog",
                                          "name": "Cat",
                                          "itemListElement": {
                                              "@type": "Offer",
                                              "name": ""}}}]})
    _page(tmp_path, "deep.html", deep)
    p1 = cli.summarize(tmp_path)
    p2 = cli.summarize(tmp_path)
    assert json.dumps(p1, sort_keys=True) == json.dumps(p2, sort_keys=True)
    # CollectionPage + OfferCatalog + Offer = 3 nodes; Offer name "" -> finding
    assert p1["summary"]["nodes"] == 3
    assert p1["summary"]["by_law"] == {"name_missing": 1}
    f = p1["findings"][0]
    assert f["path"] == "$.@graph[0].mainEntity.itemListElement"
    md1 = cli.render_md(p1, "t")
    md2 = cli.render_md(p2, "t")
    assert md1 == md2 and "|deep.html|1|3|1|" in md1


def test_outputs_rc_law_and_schema(tmp_path: Path) -> None:
    """--md-out/--json-out written; schema key; rc law findings>0 -> 1."""
    _page(tmp_path, "o.html",
          json.dumps({"@context": "s", "@type": "Service",
                      "name": "Svc"}),
          json.dumps({"@context": "s", "@type": "Service"}))  # name_missing
    md_out = tmp_path / "r.md"
    js_out = tmp_path / "r.json"
    rc = cli.main(["--root", str(tmp_path),
                   "--md-out", str(md_out), "--json-out", str(js_out)])
    assert rc == 1
    payload = json.loads(js_out.read_text(encoding="utf-8"))
    assert payload["schema"] == "l3-portfolio/jsonld-required-fields/v1"
    s = payload["summary"]
    assert s["findings"] == 1 and s["clean"] is False
    assert s["blocks"] == sum(r["blocks"] for r in payload["pages"])
    assert s["nodes"] == sum(r["nodes"] for r in payload["pages"])
    md = md_out.read_text(encoding="utf-8")
    assert "# JSON-LD required-fields audit" in md
    assert "|o.html|2|2|1|" in md and "FINDINGS" in md
