"""FT5 W362 — pins for tools/check_breadcrumb_list.py (BreadcrumbList JSON-LD).

16 pins, tmp_path only, no dogfood paths. Loader pattern: importlib by path
(check_breadcrumb_list_w362) so the CLI needs no package install.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOLS = REPO / "tools"
FIXTURE = TOOLS / "check_breadcrumb_list_example.json"


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, TOOLS / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


BL = _load("check_breadcrumb_list_w362", "check_breadcrumb_list.py")


# --- helpers ----------------------------------------------------------------

def el(position=None, name=None, item=None):
    d = {"@type": "ListItem"}
    if position is not None:
        d["position"] = position
    if name is not None:
        d["name"] = name
    if item is not None:
        d["item"] = item
    return d


def page(*element_lists):
    return {"@graph": [
        {"@type": "BreadcrumbList", "itemListElement": list(e)}
        for e in element_lists
    ]}


def clean():
    return page([
        el(1, "Home", "https://x.example/"),
        el(2, "Projects", "https://x.example/projects/"),
        el(3, "Estimator", "https://x.example/tools/estimator.html"),
    ])


def check_text(obj):
    return BL.check(json.dumps(obj, indent=2))


CLEAN_TXT = json.dumps(clean(), indent=2)


# P1 --------------------------------------------------------------------------
def test_p1_clean_page_rc0():
    r = BL.check(CLEAN_TXT)
    assert r["rc"] == 0
    assert r["findings"] == []
    assert r["advisories"] == []
    assert r["census"] == {"breadcrumb_lists": 1, "elements": 3,
                           "positions_present": 3, "https_items": 3,
                           "names_present": 3}


# P2 --------------------------------------------------------------------------
def test_p2_m1_breadcrumb_missing():
    r = check_text({"@graph": []})
    laws = [f["law"] for f in r["findings"]]
    assert laws == ["breadcrumb_missing"]
    assert r["findings"][0]["line"] == 0
    assert r["findings"][0]["list"] == 0
    assert r["rc"] == 1


# P3 --------------------------------------------------------------------------
def test_p3_m2_breadcrumb_multiple():
    r = check_text(page(
        [el(1, "Home", "https://x.example/")],
        [el(1, "Home", "https://y.example/")],
    ))
    assert r["by_law"] == {"breadcrumb_multiple": 1}
    f = r["findings"][0]
    assert f["list"] == 2
    assert f["element"] == 0
    assert f["line"] == 15  # second "@type": "BreadcrumbList" line in dumps


# P4 --------------------------------------------------------------------------
def test_p4_p1_position_not_contiguous():
    r = check_text(page([el(1, "Home", "https://x.example/"),
                         el(3, "Deep", "https://x.example/deep/")]))
    assert r["by_law"] == {"position_not_contiguous": 1}
    f = r["findings"][0]
    assert f["element"] == 2
    assert "position 3" in f["detail"]


# P5 --------------------------------------------------------------------------
def test_p5_p2_position_missing():
    r = check_text(page([el(1, "Home", "https://x.example/"),
                         el(name="Deep", item="https://x.example/deep/")]))
    assert r["by_law"] == {"position_missing": 1}
    f = r["findings"][0]
    assert f["element"] == 2
    assert "expected 2" in f["detail"]
    assert r["census"]["positions_present"] == 1


# P6 --------------------------------------------------------------------------
def test_p6_u1_item_url_not_https():
    r = check_text(page([el(1, "Home", "http://x.example/")]))
    assert r["by_law"] == {"item_url_not_https": 1}
    f = r["findings"][0]
    assert "http://x.example/" in f["detail"]
    assert r["census"]["https_items"] == 0


# P7 --------------------------------------------------------------------------
def test_p7_u1_via_item_dict_id():
    r = check_text(page([
        {"@type": "ListItem", "position": 1, "name": "Home",
         "item": {"@type": "WebPage", "@id": "http://x.example/"}}]))
    assert r["by_law"] == {"item_url_not_https": 1}


# P8 --------------------------------------------------------------------------
def test_p8_n1_name_missing():
    r = check_text(page([el(1, "Home", "https://x.example/"),
                         el(2, item="https://x.example/deep/")]))
    assert r["by_law"] == {"name_missing": 1}
    assert r["findings"][0]["element"] == 2
    assert r["census"]["names_present"] == 1


# P9 --------------------------------------------------------------------------
def test_p9_n1_empty_string_name():
    r = check_text(page([el(1, "", "https://x.example/")]))
    assert r["by_law"] == {"name_missing": 1}
    assert r["census"]["names_present"] == 0


# P10 -------------------------------------------------------------------------
def test_p10_a1_first_item_missing_url_advisory_rc_neutral():
    r = check_text(page([
        el(1, "Home"),
        el(2, "Deep", "https://x.example/deep/"),
    ]))
    assert r["findings"] == []
    assert r["rc"] == 0
    assert r["by_code"] == {"first_item_missing_url": 1}
    a = r["advisories"][0]
    assert a["element"] == 1


# P11 -------------------------------------------------------------------------
def test_p11_a1_not_fired_for_non_first():
    r = check_text(page([
        el(1, "Home", "https://x.example/"),
        el(2, "Deep"),
    ]))
    assert r["advisories"] == []
    assert r["rc"] == 0


# P12 -------------------------------------------------------------------------
def test_p12_fixture_end_to_end():
    r = BL.check(FIXTURE.read_text(encoding="utf-8"))
    assert r["census"] == {"breadcrumb_lists": 2, "elements": 5,
                           "positions_present": 5, "https_items": 2,
                           "names_present": 4}
    assert r["by_law"] == {"breadcrumb_multiple": 1, "item_url_not_https": 1,
                           "name_missing": 1, "position_not_contiguous": 1}
    assert r["by_code"] == {"first_item_missing_url": 1}
    assert {(f["law"], f["line"], f["list"], f["element"])
            for f in r["findings"]} == {
        ("breadcrumb_multiple", 13, 2, 0),
        ("item_url_not_https", 9, 1, 3),
        ("name_missing", 16, 2, 2),
        ("position_not_contiguous", 9, 1, 3),
    }
    assert r["advisories"][0]["law"] == "first_item_missing_url"
    assert r["advisories"][0]["line"] == 15
    assert r["rc"] == 1


# P13 -------------------------------------------------------------------------
def test_p13_main_rc2_missing_and_malformed(tmp_path, capsys):
    missing = tmp_path / "nope.json"
    assert BL.main([str(missing), "--json", "--quiet"]) == 2
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert BL.main([str(bad), "--json", "--quiet"]) == 2
    assert "check_breadcrumb_list" in capsys.readouterr().err


# P14 -------------------------------------------------------------------------
def test_p14_json_flag_shape(tmp_path, capsys):
    p = tmp_path / "page.json"
    p.write_text(CLEAN_TXT, encoding="utf-8")
    assert BL.main([str(p), "--json", "--quiet"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "l3-portfolio/breadcrumb-list/v1"
    assert set(out) == {"schema", "census", "findings", "advisories",
                        "by_law", "by_code", "rc"}


# P15 -------------------------------------------------------------------------
def test_p15_render_md_verdict_and_census():
    r = BL.check(FIXTURE.read_text(encoding="utf-8"))
    md = BL.render_md(r, "check_breadcrumb_list_example.json")
    assert md.startswith("# BreadcrumbList audit")
    assert ("Census: breadcrumb_lists=2, elements=5, positions_present=5, "
            "https_items=2, names_present=4") in md
    assert "- breadcrumb_multiple @ L13 list 2 element 0:" in md
    assert "Verdict: 4 finding(s), 1 advisory(ies) - rc 1" in md


# P16 -------------------------------------------------------------------------
def test_p16_dedup_same_law_line_detail():
    # compact JSON puts every element on line 1; two identical http items
    # produce identical (law, line, detail) -> dedup to one finding.
    txt = json.dumps(page([el(1, "Home", "https://x.example/"),
                           el(2, "A", "http://x.example/a/"),
                           el(3, "B", "http://x.example/a/")]))
    assert txt.count("\n") == 0
    r = BL.check(txt)
    assert r["by_law"] == {"item_url_not_https": 1}
    assert len(r["findings"]) == 1
    assert r["census"]["elements"] == 3
