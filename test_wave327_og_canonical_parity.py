#!/usr/bin/env python3
"""Wave 327 pins — scripts/check_og_canonical_parity.py (HTML -> MD/JSON).

Offline, deterministic, nested-root convention (ROOT-anchored, cwd-
independent): the CLI loads via importlib and every fixture lives under
fixtures/og_parity/ or tmp_path. 17 pins cover extraction (both
attribute orders, entity/whitespace norm), the five parity laws P1-P5,
the fail-closed kinds, the rc law, MD/JSON report writing, sort
determinism, and a read-only live dogfood over the real site/.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "check_og_canonical_parity",
    HERE / "scripts" / "check_og_canonical_parity.py")
mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mod)

extract = mod.extract
norm = mod.norm
audit_text = mod.audit_text
audit_sitemap_locs = mod.audit_sitemap_locs
load_sitemap_locs = mod.load_sitemap_locs
expected_canonical = mod.expected_canonical
scan = mod.scan
render_md = mod.render_md
main = mod.main
SITE_BASE = mod.SITE_BASE
KNOWN_KINDS = mod.KNOWN_KINDS

FIX_GOOD = HERE / "fixtures" / "og_parity" / "good"
FIX_BAD = HERE / "fixtures" / "og_parity" / "bad"
SITE = HERE / "site"

CLEAN = """<!doctype html>
<html lang="en">
<head>
<title>Clean Fixture Page</title>
<meta name="description" content="Clean fixture body.">
<meta property="og:title" content="Clean Fixture Page">
<meta property="og:description" content="Clean fixture body.">
<meta property="og:url" content="https://jonathonhendersonphd.com/clean.html">
<meta property="og:image" content="https://jonathonhendersonphd.com/media/ok.webp">
<link rel="canonical" href="https://jonathonhendersonphd.com/clean.html">
</head>
<body><h1>Clean</h1></body>
</html>
"""

BAD_EXPECTED_COUNTS = {
    "og_title_parity_mismatch": 1,
    "og_description_missing": 1,
    "canonical_path_mismatch": 1,
    "canonical_not_in_sitemap": 1,
    "og_url_canonical_mismatch": 1,
    "og_image_file_missing": 1,
    "sitemap_loc_no_page": 1,
}


def kinds_of(violations) -> list:
    return [v["kind"] for v in violations]


def audit(page: str, rel: str = "clean.html", site_root: Path | None = None,
          locs: set | None = None) -> list:
    return audit_text(page, rel, site_root or Path("/nonexistent-root"),
                      locs if locs is not None else set())


def mk(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


# ---------------------------------------------------------------- extract

def test_extract_facts_clean_page():
    facts, lines = extract(CLEAN)
    assert facts["og_title"] == "Clean Fixture Page"
    assert facts["og_description"] == "Clean fixture body."
    assert facts["meta_description"] == "Clean fixture body."
    assert facts["og_url"] == SITE_BASE + "/clean.html"
    assert facts["og_image"] == SITE_BASE + "/media/ok.webp"
    assert facts["canonical"] == SITE_BASE + "/clean.html"
    assert facts["title"] == "Clean Fixture Page"
    assert all(lines[s] >= 1 for s in mod.SURFACES)


def test_extract_facts_missing_surfaces_none():
    facts, lines = extract("<html><head></head></html>")
    assert all(facts[s] is None for s in mod.SURFACES)
    assert all(lines[s] == 0 for s in mod.SURFACES)


def test_extract_facts_swapped_attribute_order():
    page = ('<meta content="Swapped Title" property="og:title">'
            '<meta content="swapped body" name="description">'
            '<link href="https://jonathonhendersonphd.com/s.html" '
            'rel="canonical">')
    facts, _ = extract(page)
    assert facts["og_title"] == "Swapped Title"
    assert facts["meta_description"] == "swapped body"
    assert facts["canonical"] == SITE_BASE + "/s.html"


def test_norm_parity_entities_and_whitespace(tmp_path):
    # &amp; == & and double-space == single-space: parity holds.
    assert norm("A &amp; B") == norm("A & B")
    assert norm("x   y") == norm("x y")
    (tmp_path / "media").mkdir()
    (tmp_path / "media" / "ok.webp").write_bytes(b"RIFF0000WEBP")
    page = CLEAN.replace('content="Clean Fixture Page">\n',
                         'content="Clean   Fixture &amp; Page">\n', 1)
    # <title> carries the entity form too; og:title adds extra spaces.
    page = page.replace("<title>Clean Fixture Page</title>",
                        "<title>Clean Fixture &amp; Page</title>")
    assert kinds_of(audit(page, site_root=tmp_path,
                          locs={SITE_BASE + "/clean.html"})) == []


# ---------------------------------------------------------------- P1/P2

def test_p1_og_title_mismatch_reports_og_line():
    lines = CLEAN.splitlines()
    og_line = next(i + 1 for i, l in enumerate(lines) if "og:title" in l)
    page = CLEAN.replace('<meta property="og:title" '
                         'content="Clean Fixture Page">',
                         '<meta property="og:title" content="Other Title">')
    vs = audit(page, locs={SITE_BASE + "/clean.html"})
    assert "og_title_parity_mismatch" in kinds_of(vs)
    hit = next(v for v in vs if v["kind"] == "og_title_parity_mismatch")
    assert hit["line"] == og_line and hit["law"] == "P1"


def test_p1_p2_missing_laws():
    no_og_title = CLEAN.replace('<meta property="og:title" '
                                'content="Clean Fixture Page">', "")
    assert "og_title_missing" in kinds_of(
        audit(no_og_title, locs={SITE_BASE + "/clean.html"}))
    no_og_desc = CLEAN.replace('<meta property="og:description" '
                               'content="Clean fixture body.">', "")
    vs = audit(no_og_desc, locs={SITE_BASE + "/clean.html"})
    assert "og_description_missing" in kinds_of(vs)
    # one-sided absence does NOT fire the mismatch law (title present,
    # og:description absent -> missing kind only)
    assert "og_description_parity_mismatch" not in kinds_of(vs)


def test_p2_description_mismatch():
    page = CLEAN.replace('<meta property="og:description" '
                         'content="Clean fixture body.">',
                         '<meta property="og:description" '
                         'content="Different body.">')
    assert "og_description_parity_mismatch" in kinds_of(
        audit(page, locs={SITE_BASE + "/clean.html"}))


# ---------------------------------------------------------------- P3

def test_p3_canonical_laws(tmp_path):
    # missing canonical
    page = CLEAN.replace('<link rel="canonical" '
                         'href="https://jonathonhendersonphd.com/clean.html">',
                         "")
    assert "canonical_missing" in kinds_of(audit(page))
    # relative canonical fires relative + path mismatch
    page = CLEAN.replace('href="https://jonathonhendersonphd.com/clean.html">',
                         'href="/clean.html">')
    ks = kinds_of(audit(page))
    assert "canonical_relative" in ks and "canonical_path_mismatch" in ks
    # og:url absent while canonical present
    page = CLEAN.replace('<meta property="og:url" '
                         'content="https://jonathonhendersonphd.com/clean.html">',
                         "")
    assert "og_url_missing" in kinds_of(
        audit(page, locs={SITE_BASE + "/clean.html"}))
    # og:url != canonical
    page = CLEAN.replace('content="https://jonathonhendersonphd.com/clean.html">\n'
                         '<meta property="og:image"',
                         'content="https://jonathonhendersonphd.com/elsewhere.html">\n'
                         '<meta property="og:image"')
    assert "og_url_canonical_mismatch" in kinds_of(
        audit(page, locs={SITE_BASE + "/clean.html"}))


def test_expected_canonical_index_law():
    assert expected_canonical("index.html") == SITE_BASE + "/"
    assert (expected_canonical("case-studies/x.html")
            == SITE_BASE + "/case-studies/x.html")


# ---------------------------------------------------------------- P4

def test_p4_forward_canonical_not_in_sitemap():
    vs = audit(CLEAN, locs={SITE_BASE + "/other.html"})
    assert "canonical_not_in_sitemap" in kinds_of(vs)
    assert "canonical_not_in_sitemap" not in kinds_of(
        audit(CLEAN, locs={SITE_BASE + "/clean.html"}))


def test_p4_reverse_sitemap_loc_no_page(tmp_path):
    mk(tmp_path, "index.html", "<html><head></head></html>")
    locs = {SITE_BASE + "/", SITE_BASE + "/ghost.html"}
    vs = audit_sitemap_locs(locs, tmp_path)
    assert kinds_of(vs) == ["sitemap_loc_no_page"]
    assert vs[0]["file"] == SITE_BASE + "/ghost.html"
    # a loc whose page exists on disk passes; non-page locs are skipped
    mk(tmp_path, "real.html", "<html><head></head></html>")
    assert audit_sitemap_locs({SITE_BASE + "/real.html",
                               SITE_BASE + "/feed.xml"}, tmp_path) == []


# ---------------------------------------------------------------- P5

def test_p5_og_image_laws(tmp_path):
    # file missing on disk
    assert "og_image_file_missing" in kinds_of(audit(CLEAN, site_root=tmp_path))
    # relative / off-base
    page = CLEAN.replace('content="https://jonathonhendersonphd.com/media/ok.webp">',
                         'content="/media/ok.webp">')
    assert "og_image_relative" in kinds_of(audit(page, site_root=tmp_path))
    # absent
    page = CLEAN.replace('<meta property="og:image" '
                         'content="https://jonathonhendersonphd.com/media/ok.webp">',
                         "")
    assert "og_image_missing" in kinds_of(audit(page, site_root=tmp_path))
    # on disk -> clean
    (tmp_path / "media").mkdir()
    (tmp_path / "media" / "ok.webp").write_bytes(b"RIFF0000WEBP")
    assert "og_image_file_missing" not in kinds_of(
        audit(CLEAN, site_root=tmp_path, locs={SITE_BASE + "/clean.html"}))


# ---------------------------------------------------------------- fixtures

def test_good_fixture_clean():
    result = scan(FIX_GOOD, FIX_GOOD / "sitemap.xml")
    assert result["clean"] is True
    assert result["total_findings"] == 0
    assert result["pages_audited"] == 1
    assert result["sitemap_locs"] == 1


def test_bad_fixture_exact_planted_counts():
    result = scan(FIX_BAD, FIX_BAD / "sitemap.xml")
    assert result["clean"] is False
    assert result["counts_by_kind"] == BAD_EXPECTED_COUNTS
    assert result["total_findings"] == sum(BAD_EXPECTED_COUNTS.values()) == 7
    assert set(result["counts_by_kind"]) <= KNOWN_KINDS


# ---------------------------------------------------------------- laws of the CLI

def test_determinism_and_sort(tmp_path):
    r1 = scan(FIX_BAD, FIX_BAD / "sitemap.xml")
    r2 = scan(FIX_BAD, FIX_BAD / "sitemap.xml")
    assert r1 == r2
    keys = [(f["file"], f["law"], f["kind"], f["line"], f["detail"])
            for f in r1["findings"]]
    assert keys == sorted(keys)


def test_fail_closed_kinds(tmp_path):
    # missing site root
    r = scan(tmp_path / "nope", tmp_path / "sitemap.xml")
    assert r["counts_by_kind"] == {"site_root_missing": 1}
    assert r["clean"] is False
    # empty site root
    empty = tmp_path / "empty"
    empty.mkdir()
    r = scan(empty, empty / "sitemap.xml")
    assert r["counts_by_kind"] == {"no_pages": 1}
    # page but no sitemap
    mk(empty, "a.html", CLEAN)
    r = scan(empty, empty / "sitemap.xml")
    assert r["counts_by_kind"] == {"sitemap_missing": 1}
    # malformed sitemap
    (empty / "sitemap.xml").write_text("not xml <<<", encoding="utf-8")
    r = scan(empty, empty / "sitemap.xml")
    assert r["counts_by_kind"] == {"sitemap_malformed": 1}


def test_rc_law(tmp_path):
    out, js = tmp_path / "o.md", tmp_path / "o.json"
    rc_good = main(["--site-root", str(FIX_GOOD),
                    "--sitemap", str(FIX_GOOD / "sitemap.xml"),
                    "--out", str(out), "--json", str(js)])
    rc_bad = main(["--site-root", str(FIX_BAD),
                   "--sitemap", str(FIX_BAD / "sitemap.xml"),
                   "--out", str(out), "--json", str(js)])
    rc_gone = main(["--site-root", str(tmp_path / "nope"),
                    "--out", str(out), "--json", str(js)])
    assert (rc_good, rc_bad, rc_gone) == (0, 2, 2)


def test_cli_writes_md_json(tmp_path):
    out, js = tmp_path / "nested" / "o.md", tmp_path / "nested" / "o.json"
    rc = main(["--site-root", str(FIX_GOOD),
               "--sitemap", str(FIX_GOOD / "sitemap.xml"),
               "--out", str(out), "--json", str(js)])
    assert rc == 0
    payload = json.loads(js.read_text(encoding="utf-8"))
    assert payload["schema"] == mod.SCHEMA
    assert payload["clean"] is True
    md = out.read_text(encoding="utf-8")
    assert md.startswith("# OG & Canonical Parity Audit (HTML -> MD)")
    assert "| kind | law | count |" in md
    assert "(no findings)" in md
    # deterministic re-render
    assert render_md(payload) == md


# ---------------------------------------------------------------- live site

def test_real_site_dogfood_readonly():
    if not SITE.is_dir():
        pytest.skip("site/ absent")
    pages = sorted(SITE.rglob("*.html"))
    result = scan(SITE, SITE / "sitemap.xml")
    assert result["pages_audited"] == len(pages) >= 50
    assert result["sitemap_locs"] > 0
    for f in result["findings"]:
        assert f["kind"] in KNOWN_KINDS
        if f["file"].startswith(SITE_BASE):
            continue  # sitemap-loc findings carry the loc as file
        assert (SITE / f["file"]).is_file(), f["file"]
    # index.html canonical law holds on the live site
    index = result["pages"].index("index.html")
    assert index >= 0
    idx_findings = [f for f in result["findings"]
                    if f["file"] == "index.html"]
    assert not [f for f in idx_findings
                if f["kind"] == "canonical_path_mismatch"]