import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from pre_push_gate import check_pre_push

CLEAN = "<html><body><p>Eval harnesses, measured locally.</p></body></html>"


def test_clean_page_ok():
    assert check_pre_push({"index.html": CLEAN}) == {
        "findings": [], "counts": {}, "pages": 1, "ok": True}


def test_all_kinds_with_counts():
    page = ('<p>Consulting and consulting again. SOW work for GlassThorn '
            'and L2-GlassThorn. PrivateLaneBrand.</p>'
            '<a href="audit-2026.html">audit</a>')
    out = check_pre_push({"index.html": page})
    assert out["ok"] is False
    assert out["counts"] == {"consulting": 2, "sow": 1, "audit_link": 1,
                             "glassthorn": 2, "l2_ref": 1, "private_lane": 1}
    assert out["pages"] == 1


def test_audit_filename_law_and_allowlist():
    out = check_pre_push({"audit-report.html": CLEAN})
    assert out["findings"] == [{"page": "audit-report.html",
                                "kind": "audit_filename", "count": 1}]
    crosswalk = "<p>SOW = scope-of-work only.</p>"
    assert check_pre_push({"phd-grant-eval-crosswalk.html": crosswalk})["ok"]
    # Explicit empty allowlist disables the default SOW exemption.
    assert not check_pre_push(
        {"phd-grant-eval-crosswalk.html": crosswalk}, allowlist={})["ok"]


def test_word_boundaries_and_case():
    # "sow" inside a word and lowercase "sow" must not fire; "lane 2" must.
    assert check_pre_push({"x.html": "<p>sowing seeds, sow.</p>"})["ok"]
    out = check_pre_push({"x.html": "<p>see lane 2 notes</p>"})
    assert out["counts"] == {"l2_ref": 1}
    # PrivateLaneBrand is case-sensitive.
    assert check_pre_push({"x.html": "<p>privatelanebrand</p>"})["ok"]


def test_validation_and_sorting():
    with pytest.raises(ValueError):
        check_pre_push({})
    with pytest.raises(ValueError):
        check_pre_push({"x.html": 42})
    out = check_pre_push({"b.html": "<p>consulting</p>",
                          "a.html": "<p>GlassThorn</p>"})
    assert [f["page"] for f in out["findings"]] == ["a.html", "b.html"]
