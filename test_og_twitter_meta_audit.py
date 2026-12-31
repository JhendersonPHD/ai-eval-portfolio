"""W343 — check_og_twitter_meta.py behavior pins (OG & Twitter card auditor).

Targeted unit tests only: tmp_path fixtures and inline page strings;
no dogfood site/ reads, no network, no git.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "scripts" / "check_og_twitter_meta.py"


def _load():
    spec = importlib.util.spec_from_file_location("og_twitter_meta_w343",
                                                  TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m = _load()
audit_text = m.audit_text
extract_facts = m.extract_facts
scan = m.scan
render_md = m.render_md
main = m.main

CANON = '<link rel="canonical" href="https://jonathonhendersonphd.com/a.html">'


def _page(og_title='<meta property="og:title" content="Fixture Page">',
          og_description=(
              '<meta property="og:description" content="A fixture.">'),
          og_image=(
              '<meta property="og:image" '
              'content="https://jonathonhendersonphd.com/i.png">'),
          twitter_card=(
              '<meta name="twitter:card" '
              'content="summary_large_image">'),
          twitter_title='<meta name="twitter:title" content="Fixture Page">',
          twitter_description=(
              '<meta name="twitter:description" content="A fixture.">'),
          twitter_image=(
              '<meta name="twitter:image" '
              'content="https://jonathonhendersonphd.com/i.png">'),
          canonical=CANON):
    head = "".join(x for x in (og_title, og_description, og_image,
                               twitter_card, twitter_title,
                               twitter_description, twitter_image,
                               canonical) if x is not None)
    return ("<!doctype html>\n<html><head>\n" + head
            + "\n</head><body>hi</body></html>\n")


def _kinds(res):
    return [f["kind"] for f in res["findings"]]


# ------------------------------------------------------------ extract_facts

def test_extract_facts_reads_all_surfaces():
    facts = extract_facts(_page())
    assert facts["og:title"] == "Fixture Page"
    assert facts["og:image"] == "https://jonathonhendersonphd.com/i.png"
    assert facts["twitter:card"] == "summary_large_image"
    assert facts["canonical"] == "https://jonathonhendersonphd.com/a.html"


def test_extract_facts_absent_is_none():
    facts = extract_facts("<html><head></head></html>")
    assert all(v is None for v in facts.values())


def test_extract_facts_both_attribute_orders():
    src = ('<meta content="Swapped" property="og:title">'
           '<link href="https://x/c.html" rel="canonical">')
    facts = extract_facts(src)
    assert facts["og:title"] == "Swapped"
    assert facts["canonical"] == "https://x/c.html"


# ------------------------------------------------------------ clean baseline

def test_clean_page_has_no_findings_or_advisories():
    res = audit_text(_page(), "a.html")
    assert res["skipped"] is False
    assert res["findings"] == []
    assert res["advisories"] == []


# ------------------------------------------------------------ M1 og laws

def test_og_title_missing_and_empty_kinds():
    assert "og_title_missing" in _kinds(audit_text(_page(og_title=None),
                                                    "a.html"))
    empty = audit_text(
        _page(og_title='<meta property="og:title" content="   ">'),
        "a.html")
    assert "og_title_empty" in _kinds(empty)
    assert "og_title_missing" not in _kinds(empty)


def test_og_description_and_image_laws():
    assert "og_description_missing" in _kinds(
        audit_text(_page(og_description=None), "a.html"))
    assert "og_image_missing" in _kinds(audit_text(_page(og_image=None),
                                                   "a.html"))


def test_empty_value_reports_its_tag_line():
    tag = '<meta property="og:image" content="">'
    page = _page(og_image=tag)
    f = [x for x in audit_text(page, "a.html")["findings"]
         if x["kind"] == "og_image_empty"][0]
    assert f["line"] == page.count("\n", 0, page.index(tag)) + 1


def test_relative_og_image_is_advisory_only():
    page = _page(og_image='<meta property="og:image" content="/i.png">')
    res = audit_text(page, "a.html")
    assert res["findings"] == []
    assert [a["kind"] for a in res["advisories"]] == ["og_image_relative"]


# ------------------------------------------------------------ M2 card laws

def test_twitter_card_missing_empty_invalid():
    assert "twitter_card_missing" in _kinds(
        audit_text(_page(twitter_card=None), "a.html"))
    assert "twitter_card_empty" in _kinds(audit_text(
        _page(twitter_card='<meta name="twitter:card" content="  ">'),
        "a.html"))
    inv = audit_text(
        _page(twitter_card='<meta name="twitter:card" content="fancy">'),
        "a.html")
    assert "twitter_card_invalid" in _kinds(inv)


def test_twitter_card_value_is_case_insensitive():
    page = _page(twitter_card=(
        '<meta name="twitter:card" content="SUMMARY_LARGE_IMAGE">'))
    assert audit_text(page, "a.html")["findings"] == []


# ------------------------------------------------------------ M3 image law

def test_both_images_missing_is_unresolvable_finding():
    res = audit_text(_page(twitter_image=None, og_image=None), "a.html")
    assert "twitter_image_unresolvable" in _kinds(res)


def test_missing_twitter_image_with_og_image_is_advisory_fallback():
    res = audit_text(_page(twitter_image=None), "a.html")
    assert res["findings"] == []
    kinds = [a["kind"] for a in res["advisories"]]
    assert "twitter_image_fallback" in kinds


def test_missing_twitter_title_and_description_are_fallback_advisories():
    res = audit_text(_page(twitter_title=None, twitter_description=None),
                     "a.html")
    kinds = sorted(a["kind"] for a in res["advisories"])
    assert kinds == ["twitter_description_fallback",
                     "twitter_title_fallback"]
    assert res["findings"] == []


# ------------------------------------------------------------ M4 canonical

def test_canonical_missing_empty_relative():
    assert "canonical_missing" in _kinds(audit_text(_page(canonical=None),
                                                    "a.html"))
    assert "canonical_empty" in _kinds(audit_text(
        _page(canonical='<link rel="canonical" href="   ">'), "a.html"))
    rel = audit_text(
        _page(canonical='<link rel="canonical" href="/a.html">'), "a.html")
    assert "canonical_relative" in _kinds(rel)


# ------------------------------------------------------------ skip law

def test_fragment_without_html_tag_is_skipped():
    res = audit_text("<style>i{a:b}</style>", "frag.html")
    assert res["skipped"] is True
    assert res["findings"] == [] and res["advisories"] == []


# ------------------------------------------------------------ determinism

def test_findings_sorted_deterministically():
    page = _page(og_title=None, og_image=None, twitter_card="fancy-x")
    res = audit_text(page, "a.html")
    assert res["findings"] == sorted(
        res["findings"],
        key=lambda f: (f["page"], f["law"], f["kind"], f["line"],
                       f["detail"]))


# ------------------------------------------------------------ scan contract

def _site(tmp_path, pages):
    root = tmp_path / "site"
    root.mkdir(parents=True, exist_ok=True)
    for rel, text in pages.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root


def test_scan_aggregates_sorts_and_counts_skips(tmp_path):
    root = _site(tmp_path, {
        "b.html": _page(og_image=None),
        "a.html": _page(),
        "sub/c.html": _page(twitter_card=None),
        ".hidden/d.html": "<html><head></head></html>",
        "frag.html": "<p>no html tag</p>",
    })
    res = scan(root)
    assert res["pages_scanned"] == 4          # hidden dir excluded
    assert res["skipped"] == 1                # fragment counted
    pages = [f["page"] for f in res["findings"]]
    assert pages == sorted(pages)
    assert {"a.html"} & set(pages) == set()   # clean page contributes none
    assert "b.html" in pages and "sub/c.html" in pages


def test_scan_is_deterministic(tmp_path):
    root = _site(tmp_path, {"b.html": _page(og_image=None),
                            "a.html": _page(twitter_image=None)})
    assert scan(root) == scan(root)


def test_scan_read_error_is_finding_not_crash(tmp_path):
    root = _site(tmp_path, {"a.html": _page()})
    p = root / "bad.html"
    p.write_text(_page(), encoding="utf-8")
    p.chmod(0o000)
    try:
        res = scan(root)
    finally:
        p.chmod(0o644)
    kinds = [f["kind"] for f in res["findings"]]
    assert "read_error" in kinds or res["clean"] is True  # root-perm env
    if "read_error" in kinds:
        ef = [f for f in res["findings"] if f["kind"] == "read_error"][0]
        assert ef["law"] == "R0" and ef["line"] == 0


# ------------------------------------------------------------ render_md

def test_render_md_shape(tmp_path):
    root = _site(tmp_path, {"b.html": _page(og_image=None),
                            "f.html": "<p>x</p>"})
    md = render_md(scan(root))
    assert md.startswith("# Open Graph & Twitter card meta audit")
    assert "l3-portfolio/og-twitter-meta/v1" in md
    assert "**M1/og_image_missing**" in md
    assert md.endswith("\n") and not md.endswith("\n\n")


# ------------------------------------------------------------ CLI contract

def test_cli_rc_law_and_json_payload(tmp_path, capsys):
    root = _site(tmp_path, {"clean.html": _page(),
                            "bad.html": _page(og_image=None)})
    assert main(["--site", str(root), "--json"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == "l3-portfolio/og-twitter-meta/v1"
    assert payload["pages_scanned"] == 2
    assert payload["by_kind"]["og_image_missing"] == 1
    assert payload["clean"] is False

    clean = _site(tmp_path / "c", {"a.html": _page()})
    assert main(["--site", str(clean), "--quiet"]) == 0
    assert capsys.readouterr().out == ""


def test_cli_md_writes_reports(tmp_path, capsys):
    root = _site(tmp_path, {"a.html": _page()})
    assert main(["--site", str(root), "--md", "--quiet"]) == 0
    out = root.parent / "reports" / "og-twitter-meta-audit.md"
    jout = root.parent / "reports" / "og-twitter-meta-audit.json"
    assert out.exists() and jout.exists()
    assert "pages scanned: 1" in out.read_text(encoding="utf-8")
    assert capsys.readouterr().out == ""


def test_cli_bad_root_rc2(tmp_path, capsys):
    assert main(["--site", str(tmp_path / "nope")]) == 2
    assert "root not a directory" in capsys.readouterr().err
