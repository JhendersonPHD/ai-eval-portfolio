import json

import pytest

from ft7_breadcrumb_ld import (
    BreadcrumbError,
    build_breadcrumb,
    check_breadcrumb,
    check_breadcrumbs,
    check_html,
    check_json_text,
    extract_breadcrumbs,
    is_breadcrumb_ok,
    render_markdown,
    to_json_ld_script,
)

GOOD = {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://example.com/"},
        {"@type": "ListItem", "position": 2, "name": "Case Studies", "item": "https://example.com/case-studies/"},
        {"@type": "ListItem", "position": 3, "name": "Eval Metrics Deep Dive"},
    ],
}


def test_valid_breadcrumb_passes():
    result = check_breadcrumb(GOOD)
    assert result["ok"] and result["issues"] == []
    assert [n["position"] for n in result["normalized"]] == [1, 2, 3]
    assert is_breadcrumb_ok(GOOD)


def test_position_gap_and_out_of_order_rejected():
    gap = json.loads(json.dumps(GOOD))
    gap["itemListElement"][1]["position"] = 3
    assert any(i["code"] == "position_order" for i in check_breadcrumb(gap)["issues"])
    swapped = json.loads(json.dumps(GOOD))
    swapped["itemListElement"][0]["position"], swapped["itemListElement"][1]["position"] = 2, 1
    assert not is_breadcrumb_ok(swapped)
    string_pos = json.loads(json.dumps(GOOD))
    string_pos["itemListElement"][0]["position"] = "1"
    assert any(i["code"] == "bad_position" for i in check_breadcrumb(string_pos)["issues"])


def test_relative_and_missing_items_rejected():
    rel = json.loads(json.dumps(GOOD))
    rel["itemListElement"][1]["item"] = "/case-studies/"
    assert any(i["code"] == "relative_item" for i in check_breadcrumb(rel)["issues"])
    missing = json.loads(json.dumps(GOOD))
    del missing["itemListElement"][0]["item"]
    assert any(i["code"] == "missing_item" for i in check_breadcrumb(missing)["issues"])
    # Final element may omit item (current page).
    assert is_breadcrumb_ok(GOOD)


def test_build_and_script_round_trip():
    node = build_breadcrumb([("Home", "https://example.com/"),
                             ("Case Studies", "https://example.com/case-studies/"),
                             ("Eval Metrics Deep Dive", None)])
    assert node["itemListElement"][2] == {"@type": "ListItem", "position": 3,
                                          "name": "Eval Metrics Deep Dive"}
    html = f"<html><body>{to_json_ld_script(node)}</body></html>"
    assert extract_breadcrumbs(html) == [node]
    assert check_html(html)["ok"]
    with pytest.raises(BreadcrumbError):
        build_breadcrumb([("Home", "/relative/")])
    with pytest.raises(BreadcrumbError):
        build_breadcrumb([])


def test_batch_json_text_and_markdown():
    report = check_breadcrumbs([GOOD, {"@type": "BreadcrumbList", "itemListElement": []}])
    assert report["total"] == 2 and report["passed"] == 1 and report["failed"] == 1
    assert not report["ok"]
    assert check_json_text(json.dumps(GOOD))["ok"]
    assert "PASS" in render_markdown(check_breadcrumbs([GOOD]))
    assert "FAIL" in render_markdown(report)
