#!/usr/bin/env python3
"""Wave 263 pins — check_jsonld.py laws (JSON-LD structured-data template
validator for site/index.html + case-study pages).

Nine pins: exit-code law, the five rule detections (missing / parse error /
context / type / required-field), @graph container + list-form handling,
report shape + determinism, scope law, and a live-repo tie law.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLI = REPO / "scripts" / "check_jsonld.py"
SITE = REPO / "site"

INDEX_CLEAN = """<!doctype html><html><head>
<script type="application/ld+json">
{"@context": "https://schema.org", "@graph": [
 {"@type": "Person", "name": "Someone", "jobTitle": "Eval Engineer"},
 {"@type": "WebSite", "name": "S", "url": "https://example.com/"}
]}
</script></head><body>x</body></html>"""

CS_CLEAN = """<!doctype html><html><head>
<script type="application/ld+json">
{"@context": "https://schema.org", "@type": "TechArticle",
 "headline": "H", "description": "D", "datePublished": "2026-12-21",
 "author": {"@type": "Person", "name": "Someone"}}
</script></head><body>y</body></html>"""


def _fixture(tmp_path: Path, index: str, cs: str) -> Path:
    site = tmp_path / "site"
    cs_dir = site / "case-studies"
    cs_dir.mkdir(parents=True)
    (site / "index.html").write_text(index, encoding="utf-8")
    (cs_dir / "case.html").write_text(cs, encoding="utf-8")
    return site


def _run(site: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI), "--site", str(site), *extra],
        capture_output=True, text=True, timeout=30,
    )


def _report(site: Path, *extra: str) -> dict:
    r = _run(site, "--json", *extra)
    assert r.returncode in (0, 1), r.stderr
    return json.loads(r.stdout)


# --- L1 exit-code law -------------------------------------------------------

def test_rc_law(tmp_path):
    site = _fixture(tmp_path, INDEX_CLEAN, CS_CLEAN)
    assert _run(site).returncode == 0
    bad = _fixture(tmp_path / "b", INDEX_CLEAN, "<!doctype html><body>no jsonld</body>")
    assert _run(bad).returncode == 1
    ghost = _run(site, "--files", str(site / "ghost.html"))
    assert ghost.returncode == 2
    assert _run(tmp_path / "nonexistent").returncode == 2


# --- L2 rule detections -----------------------------------------------------

def test_rule_jsonld_missing(tmp_path):
    site = _fixture(tmp_path, INDEX_CLEAN, "<!doctype html><body>plain</body>")
    rep = _report(site)
    rules = {v["rule"] for v in rep["violations"]}
    assert "jsonld_missing" in rules
    assert any(v["rule"] == "jsonld_missing" and "case.html" in v["file"]
               for v in rep["violations"])


def test_rule_parse_error_and_type_missing(tmp_path):
    index = INDEX_CLEAN.replace('{"@type": "Person", "name": "Someone", "jobTitle": "Eval Engineer"}',
                                '{"@type": "Person", "name": "Someone",')
    site = _fixture(tmp_path, index, CS_CLEAN)  # broken comma -> parse error
    rep = _report(site)
    rules = {v["rule"] for v in rep["violations"]}
    assert "jsonld_parse_error" in rules
    site2 = _fixture(tmp_path / "b",
                     INDEX_CLEAN.replace('{"@type": "Person", "name": "Someone", "jobTitle": "Eval Engineer"}',
                                         '{"name": "Someone"}'), CS_CLEAN)
    rep2 = _report(site2)
    assert any(v["rule"] == "jsonld_type_missing" and "@graph[0]" in v["detail"]
               for v in rep2["violations"])


def test_rule_context_missing(tmp_path):
    index = INDEX_CLEAN.replace('"@context": "https://schema.org", "@graph"', '"@graph"')
    site = _fixture(tmp_path, index, CS_CLEAN)
    rep = _report(site)
    assert any(v["rule"] == "jsonld_context_missing" and "block 0" in v["detail"]
               for v in rep["violations"])


def test_rule_required_fields(tmp_path):
    cs = CS_CLEAN.replace('"headline": "H", "description": "D", "datePublished": "2026-12-21",',
                          '"description": "D",')
    site = _fixture(tmp_path, INDEX_CLEAN, cs)
    rep = _report(site)
    v = next(x for x in rep["violations"] if x["rule"] == "jsonld_required_field_missing")
    assert "TechArticle" in v["detail"]
    assert "headline" in v["detail"] and "datePublished" in v["detail"]
    # author-as-dict passes the existence law (clean fixture rc 0 covered in L1)
    site2 = _fixture(tmp_path / "b",
                     INDEX_CLEAN.replace('{"@type": "Person", "name": "Someone", "jobTitle": "Eval Engineer"}',
                                         '{"@type": "Person", "jobTitle": "Eval Engineer"}'),
                     CS_CLEAN)
    rep2 = _report(site2)
    v2 = next(x for x in rep2["violations"] if x["rule"] == "jsonld_required_field_missing")
    assert "Person" in v2["detail"] and "name" in v2["detail"]


# --- L3 graph forms, report shape, scope law --------------------------------

def test_graph_and_list_forms(tmp_path):
    cs_list = """<!doctype html><html><head>
<script type="application/ld+json">
[{"@context": "https://schema.org", "@type": "Person", "name": "A"},
 {"@context": "https://schema.org", "@type": "WebPage", "name": "P"}]
</script></head><body>z</body></html>"""
    site = _fixture(tmp_path, INDEX_CLEAN, cs_list)
    rep = _report(site)
    assert rep["violation_count"] == 0
    assert rep["nodes_checked"] >= 4  # 2 index + 2 case-study list nodes
    cs_bad = """<!doctype html><html><head>
<script type="application/ld+json">
[{"@type": "WebPage"}]
</script></head><body>z</body></html>"""
    site2 = _fixture(tmp_path / "b", INDEX_CLEAN, cs_bad)
    rep2 = _report(site2)
    rules = {v["rule"] for v in rep2["violations"]}
    assert "jsonld_context_missing" in rules and "jsonld_required_field_missing" in rules


def test_report_shape_and_determinism(tmp_path):
    site = _fixture(tmp_path, INDEX_CLEAN, CS_CLEAN)
    r1 = _run(site, "--json")
    r2 = _run(site, "--json")
    assert r1.stdout == r2.stdout  # byte-identical deterministic output
    rep = json.loads(r1.stdout)
    assert rep["schema"] == "l3-portfolio/jsonld-template-validators/v1"
    assert rep["pages_audited"] == 2
    assert "TechArticle" in rep["required_field_map"]
    assert rep["violations"] == sorted(rep["violations"],
                                       key=lambda v: (v["file"], v["rule"], v["detail"]))


def test_scope_law_and_live_tie(tmp_path):
    site = _fixture(tmp_path, INDEX_CLEAN, CS_CLEAN)
    rep = _report(site)
    assert rep["scope"] == "index+case-studies"
    assert rep["pages_audited"] == 2
    sub = _report(site, "--files", str(site / "index.html"))
    assert sub["scope"] == "files" and sub["pages_audited"] == 1
    # live-repo tie: real index + 6 case studies
    r = _run(SITE, "--json")
    assert r.returncode in (0, 1), r.stderr
    live = json.loads(r.stdout)
    assert live["pages_audited"] == 1 + len(list((SITE / "case-studies").glob("*.html")))
    assert live["nodes_checked"] >= live["pages_audited"]
    for v in live["violations"]:
        assert v["rule"] in {"jsonld_missing", "jsonld_parse_error",
                             "jsonld_context_missing", "jsonld_type_missing",
                             "jsonld_required_field_missing"}