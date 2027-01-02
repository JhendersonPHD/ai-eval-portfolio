import pytest

from ft7_outcome_hdr_ok import (
    OutcomeHdrError,
    check_markdown,
    extract_outcome_line,
    is_quantified,
    render_markdown,
)

GOOD = "# Case Study: Grounding Gates\n\n**Result:** 85.4% accuracy (164/192, 95% CI 79.7%–89.7%).\n\n## Method\nDetails.\n"
PROSE = "# Case Study: Grounding Gates\n\nWe built a grounding gate and it worked well for the team.\n\n## Method\nDetails.\n"


def test_quantified_lead_passes():
    report = check_markdown(GOOD)
    assert report["ok"] and report["issues"] == []
    assert report["outcome_line"].startswith("**Result:**")
    assert is_quantified("Cut latency by 120 ms") and not is_quantified("A qualitative win")


def test_prose_lead_and_missing_h1_fail():
    assert any(i["code"] == "unquantified_lead" for i in check_markdown(PROSE)["issues"])
    assert any(i["code"] == "missing_h1" for i in check_markdown("No heading here.\n\n85% better.")["issues"])
    assert extract_outcome_line(PROSE).startswith("We built")


def test_frontmatter_and_too_late():
    front = "---\ntitle: x\n---\n\n# Case Study\n\n**Result:** 48/48 cases caught.\n"
    assert check_markdown(front)["ok"]
    late = "# Case Study\n\n## Method\n\n85% accuracy.\n"
    assert any(i["code"] == "outcome_too_late" for i in check_markdown(late)["issues"])
    with pytest.raises(OutcomeHdrError):
        check_markdown("   ")
    assert "PASS" in render_markdown(check_markdown(GOOD))
