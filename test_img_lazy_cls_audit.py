"""W345 — check_img_lazy_cls.py behavior pins (image lazy-loading & CLS auditor).

Targeted unit tests only: tmp_path fixtures and inline page strings;
no dogfood site/ reads, no network, no git.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "scripts" / "check_img_lazy_cls.py"


def _load():
    spec = importlib.util.spec_from_file_location("img_lazy_cls_w345", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m = _load()
audit_text = m.audit_text
extract_facts = m.extract_facts
scan = m.scan
render_md = m.render_md
main = m.main


def _page(*img_tags: str) -> str:
    body = "\n".join(img_tags)
    return f"<html><body>\n{body}\n</body></html>\n"


GOOD1 = '<img src="a.png" alt="A" loading="eager" width="800" height="600">'
GOOD2 = '<img src="b.png" alt="B" loading="lazy" width="800" height="600">'


def test_p1_clean_page_rc0():
    res = audit_text(_page(GOOD1, GOOD2), "p.html")
    assert res["findings"] == []
    assert res["advisories"] == []
    assert res["imgs_seen"] == 2
    assert res["fragment"] is False


def test_p2_l1_missing_loading_flagged():
    bad = '<img src="b.png" alt="B" width="800" height="600">'
    res = audit_text(_page(GOOD1, bad), "p.html")
    assert len(res["findings"]) == 1
    f = res["findings"][0]
    assert (f["law"], f["kind"], f["line"]) == ("L1", "img_lazy_missing", 3)
    assert "b.png" in f["detail"]


def test_p3_first_img_exempt_from_l1():
    # single hero image with no loading attr: eager is the right default
    res = audit_text(_page(GOOD1), "p.html")
    assert res["findings"] == []


def test_p4_l1_invalid_loading_value():
    bad = '<img src="b.png" alt="B" loading="auto" width="800" height="600">'
    res = audit_text(_page(GOOD1, bad), "p.html")
    kinds = [f["kind"] for f in res["findings"]]
    assert kinds == ["img_loading_invalid"]


def test_p5_loading_case_insensitive():
    ok = '<img src="b.png" alt="B" loading="LAZY" width="800" height="600">'
    res = audit_text(_page(GOOD1, ok), "p.html")
    assert res["findings"] == []


def test_p6_l2_missing_dims_flagged():
    bad = '<img src="b.png" alt="B" loading="lazy">'
    res = audit_text(_page(GOOD1, bad), "p.html")
    assert len(res["findings"]) == 1
    f = res["findings"][0]
    assert (f["law"], f["kind"]) == ("L2", "cls_size_unreserved")
    assert "width and height" in f["detail"]


def test_p7_l2_partial_dims_names_missing():
    bad = '<img src="b.png" alt="B" loading="lazy" width="800">'
    res = audit_text(_page(GOOD1, bad), "p.html")
    assert len(res["findings"]) == 1
    assert "height missing" in res["findings"][0]["detail"]


def test_p8_l2_empty_attrs_count_missing():
    bad = ('<img src="b.png" alt="B" loading="lazy" width="" '
           'height=" 600 ">')
    res = audit_text(_page(GOOD1, bad), "p.html")
    assert [f["kind"] for f in res["findings"]] == ["cls_size_unreserved"]


def test_p9_aspect_ratio_style_reserves_box():
    ok = ('<img src="b.png" alt="B" loading="lazy" '
          'style="width:100%;aspect-ratio: 16 / 9">')
    res = audit_text(_page(GOOD1, ok), "p.html")
    assert res["findings"] == []


def test_p10_hero_lazy_advisory_rc_neutral():
    lazy_hero = '<img src="a.png" alt="A" loading="lazy" width="800" height="600">'
    res = audit_text(_page(lazy_hero, GOOD2), "p.html")
    assert res["findings"] == []
    assert len(res["advisories"]) == 1
    assert res["advisories"][0]["kind"] == "hero_lazy_lcp_risk"


def test_p11_fragment_skipped():
    res = audit_text("<body><img src='a.png'></body>", "frag.html")
    assert res["fragment"] is True
    assert res["findings"] == []
    assert res["advisories"] == []


def test_p12_read_error_law_r0(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "good.html").write_text(_page(GOOD1, GOOD2), encoding="utf-8")
    (site / "bad.html").write_bytes(b"\xff\xfe not utf-8")
    rep = scan(site)
    kinds = [f["kind"] for f in rep["findings"]]
    assert kinds == ["read_error"]
    assert rep["pages_scanned"] == 1


def test_p13_determinism(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "z.html").write_text(
        _page(GOOD1, '<img src="b.png" loading="lazy">',
              '<img src="c.png" alt="C" loading="lazy">'),
        encoding="utf-8")
    (site / "a.html").write_text(
        _page('<img src="x.png" alt="X" loading="lazy">', GOOD2),
        encoding="utf-8")
    a = json.dumps(scan(site), sort_keys=True)
    b = json.dumps(scan(site), sort_keys=True)
    assert a == b


def test_p14_findings_sorted(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "z.html").write_text(
        _page(GOOD1, '<img src="b.png">', '<img src="c.png">'),
        encoding="utf-8")
    (site / "a.html").write_text(
        _page('<img src="x.png" loading="lazy" width="1" height="2">',
              '<img src="y.png">'),
        encoding="utf-8")
    rep = scan(site)
    keys = [(f["page"], f["law"], f["kind"], f["line"], f["detail"])
            for f in rep["findings"]]
    assert keys == sorted(keys)
    assert keys[0][0] == "a.html"


def test_p15_schema_surface():
    rep = audit_text(_page(GOOD1, GOOD2), "p.html")
    assert set(rep) == {"findings", "advisories", "imgs_seen", "fragment"}
    facts = extract_facts(_page(GOOD1))
    assert facts["has_html_tag"] is True
    assert len(facts["imgs"]) == 1


def test_p16_cli_rc_and_json(tmp_path, capsys):
    site = tmp_path / "site"
    site.mkdir()
    (site / "dirty.html").write_text(
        _page(GOOD1, '<img src="b.png" loading="lazy">'), encoding="utf-8")
    assert main(["--site", str(site), "--json", "--quiet"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == "l3-portfolio/img-lazy-cls/v1"
    assert payload["by_kind"] == {"cls_size_unreserved": 1}
    assert payload["clean"] is False
    assert main(["--site", str(site), "--quiet"]) == 1
    (site / "dirty.html").write_text(_page(GOOD1, GOOD2), encoding="utf-8")
    assert main(["--site", str(site), "--quiet"]) == 0


def test_p17_bad_site_rc2(tmp_path):
    assert main(["--site", str(tmp_path / "nope")]) == 2


def test_p18_md_emits(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "p.html").write_text(
        _page(GOOD1, '<img src="b.png" loading="lazy">'), encoding="utf-8")
    assert main(["--site", str(site), "--md"]) == 1
    md = (tmp_path / "reports" / "img-lazy-cls-audit.md").read_text()
    js = json.loads(
        (tmp_path / "reports" / "img-lazy-cls-audit.json").read_text())
    assert "cls_size_unreserved" in md
    assert js["by_kind"] == {"cls_size_unreserved": 1}
    assert render_md(js).startswith("# Image lazy-loading & CLS audit")