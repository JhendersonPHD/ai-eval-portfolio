#!/usr/bin/env python3
"""W346 pins (P1-P17) for scripts/check_jsonld_fields.py — JSON-LD
required-field validator (Person / Article-family / Project-family + live
census). Deterministic, tmp_path fixtures only.

Run:  python3 -m pytest l3-portfolio/ai-eval-portfolio/test_jsonld_fields_audit.py -q
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SCRIPT = REPO / "scripts" / "check_jsonld_fields.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("jsonld_fields_w346",
                                                  SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

M = _load_module()

def _site(tmp_path: Path, pages: dict) -> Path:
    root = tmp_path / "site"
    root.mkdir(exist_ok=True)
    for name, body in pages.items():
        (root / name).write_text(body, encoding="utf-8")
    return root


def _page(*nodes: str, extra: str = "") -> str:
    blocks = "".join(
        f'<script type="application/ld+json">{n}</script>' for n in nodes)
    return f"<!doctype html>\n<html><head>{blocks}{extra}</head><body>x</body></html>\n"


GOOD = json.dumps({"@context": "https://schema.org", "@type": "Person",
                   "name": "Jonathon Henderson"})
GOOD_TA = json.dumps({"@context": "https://schema.org", "@type": "TechArticle",
                      "headline": "H", "datePublished": "2026-01-01",
                      "author": {"@type": "Person", "name": "JH"}})


def _run(tmp_path, pages):
    site = _site(tmp_path, pages)
    return M.audit_site(site), M.main(["--site-root", str(site), "--quiet"])


# -- P1 clean site -----------------------------------------------------------
def test_p1_clean_site_rc0(tmp_path):
    rep, rc = _run(tmp_path, {"a.html": _page(GOOD, GOOD_TA)})
    assert rc == 0
    assert rep["findings"] == []
    assert rep["pages_scanned"] == 1


# -- P2 Person missing name ---------------------------------------------------
def test_p2_person_missing_name(tmp_path):
    node = json.dumps({"@context": "https://schema.org", "@type": "Person",
                       "jobTitle": "AI Engineer"})
    rep, rc = _run(tmp_path, {"a.html": _page(node)})
    assert rc == 1
    kinds = [(f["law"], f["kind"], f["detail"]) for f in rep["findings"]]
    assert ("J1", "jsonld_field_missing", "$: Person requires 'name'") in kinds


# -- P3 Article family: all three required fields missing ---------------------
def test_p3_techarticle_missing_triple(tmp_path):
    node = json.dumps({"@context": "https://schema.org",
                       "@type": "TechArticle", "url": "https://x/y"})
    rep, rc = _run(tmp_path, {"a.html": _page(node)})
    assert rc == 1
    props = {f["detail"].split("requires ")[1] for f in rep["findings"]
             if f["law"] == "J1"}
    assert props == {"'headline'", "'datePublished'", "'author'"}
    # author missing also fails J2 resolution (absent -> unresolved)
    assert any(f["law"] == "J2" for f in rep["findings"])


# -- P4/P5 empty + whitespace strings count as missing ------------------------
@pytest.mark.parametrize("value", ["", "   "])
def test_p4_p5_empty_and_whitespace_missing(tmp_path, value):
    node = json.dumps({"@context": "https://schema.org", "@type": "Person",
                       "name": value})
    rep, rc = _run(tmp_path, {"a.html": _page(node)})
    assert rc == 1
    assert rep["summary"]["jsonld_field_missing"] == 1


# -- P6 Project family: Project needs name+description; CreativeWork name -----
def test_p6_project_and_creativework(tmp_path):
    proj = json.dumps({"@context": "https://schema.org", "@type": "Project",
                       "name": "P"})
    cw = json.dumps({"@context": "https://schema.org",
                     "@type": "CreativeWork", "url": "https://x"})
    rep, rc = _run(tmp_path, {"a.html": _page(proj, cw)})
    assert rc == 1
    details = [f["detail"] for f in rep["findings"]]
    assert "$: Project requires 'description'" in details
    assert "$: CreativeWork requires 'name'" in details


# -- P7 author dict without name -> J2 ----------------------------------------
def test_p7_author_unresolved_dict(tmp_path):
    node = json.dumps({"@context": "https://schema.org", "@type": "Article",
                       "headline": "H", "datePublished": "2026-01-01",
                       "author": {"@type": "Person", "url": "https://x"}})
    rep, rc = _run(tmp_path, {"a.html": _page(node)})
    assert rc == 1
    assert rep["summary"]["jsonld_author_unresolved"] == 1
    # J1 not raised: author IS present
    assert not any("requires 'author'" in f["detail"]
                   for f in rep["findings"])


# -- P8 author str @id + author dict with name resolve ------------------------
def test_p8_author_resolves(tmp_path):
    by_id = json.dumps({"@context": "https://schema.org", "@type": "Article",
                        "headline": "H", "datePublished": "2026-01-01",
                        "author": "https://x/#person"})
    by_name = json.dumps({"@context": "https://schema.org", "@type": "Article",
                          "headline": "H", "datePublished": "2026-01-01",
                          "author": {"@type": "Organization", "name": "Org"}})
    rep, rc = _run(tmp_path, {"a.html": _page(by_id, by_name)})
    assert rc == 0
    assert rep["findings"] == []


# -- P9 list-form @type: first mapped member wins -----------------------------
def test_p9_list_type(tmp_path):
    node = json.dumps({"@context": "https://schema.org",
                       "@type": ["Person", "Employee"], "name": ""})
    rep, rc = _run(tmp_path, {"a.html": _page(node)})
    assert rc == 1
    assert any(f["detail"] == "$: Person requires 'name'"
               for f in rep["findings"])


# -- P10 @graph recursion -----------------------------------------------------
def test_p10_graph_recursion(tmp_path):
    block = json.dumps({"@context": "https://schema.org", "@graph": [
        {"@type": "Person", "name": "JH"},
        {"@type": "WebSite", "name": "S", "url": "https://x"},
    ]})
    rep, rc = _run(tmp_path, {"a.html": _page(block)})
    assert rc == 0
    assert rep["nodes_seen"] == 2


# -- P11 unmapped type -> A1 advisory, rc-neutral ------------------------------
def test_p11_unmapped_advisory_rc_neutral(tmp_path):
    node = json.dumps({"@context": "https://schema.org", "@type": "ItemList",
                       "itemListElement": []})
    rep, rc = _run(tmp_path, {"a.html": _page(node)})
    assert rc == 0
    assert rep["findings"] == []
    assert rep["advisories"][0]["law"] == "A1"
    assert "ItemList" in rep["advisories"][0]["detail"]


# -- P12 parse error -> J0 -----------------------------------------------------
def test_p12_parse_error(tmp_path):
    bad = '{"@context": "https://schema.org", "@type": "Person", "name": }'
    rep, rc = _run(tmp_path, {"a.html": _page(GOOD, bad)})
    assert rc == 1
    assert rep["summary"]["jsonld_parse_error"] == 1
    assert any(f["kind"] == "jsonld_parse_error" for f in rep["findings"])


# -- P13 page without ld+json counted, no findings -----------------------------
def test_p13_page_without_ld(tmp_path):
    rep, rc = _run(tmp_path, {"a.html": "<!doctype html>\n<html><body>x</body></html>\n"})
    assert rc == 0
    assert rep["pages_without_ld"] == 1
    assert rep["findings"] == []


# -- P14 determinism ------------------------------------------------------------
def test_p14_determinism(tmp_path):
    pages = {
        "z.html": _page(json.dumps({"@context": "https://schema.org",
                                    "@type": "Person"})),
        "a.html": _page(json.dumps({"@context": "https://schema.org",
                                    "@type": "TechArticle"})),
    }
    r1, _ = _run(tmp_path, pages)
    r2, _ = _run(tmp_path, pages)
    assert r1 == r2
    pages_seen = [f["page"] for f in r1["findings"]]
    assert pages_seen == sorted(pages_seen)


# -- P15 CLI bad site root -> rc 2 -----------------------------------------------
def test_p15_cli_bad_site(tmp_path):
    assert M.main(["--site-root", str(tmp_path / "nope"), "--quiet"]) == 2


# -- P16 --md emits reports ------------------------------------------------------------
def test_p16_md_emission(tmp_path):
    site = _site(tmp_path, {"a.html": _page(GOOD)})
    rc = M.main(["--site-root", str(site), "--md", "--quiet"])
    assert rc == 0
    out = tmp_path / "reports"
    assert (out / "jsonld-fields-audit.md").is_file()
    data = json.loads((out / "jsonld-fields-audit.json").read_text())
    assert data["schema"] == M.SCHEMA
    assert "JSON-LD required-field audit" in (
        out / "jsonld-fields-audit.md").read_text()


# -- P17 fragment skip ------------------------------------------------------------
def test_p17_fragment_skipped(tmp_path):
    rep, rc = _run(tmp_path, {"frag.html": "<div>" + GOOD + "</div>\n"})
    assert rc == 0
    assert rep["fragments_skipped"] == 1
    assert rep["pages_scanned"] == 0