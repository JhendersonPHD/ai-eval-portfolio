import pytest

from badge_label_norm import (
    normalize_badges,
    normalize_badge,
    normalize_status,
    render_badges,
)


def test_status_aliases_and_priority_order():
    badges = normalize_badges({
        "has_video": True, "open_source": True, "status": "live",
        "verified": True, "reproducible": "yes",
    })
    assert [b["key"] for b in badges] == [
        "published", "verified", "reproducible", "open-source", "video"]
    assert badges[0] == {"key": "published", "label": "Published",
                         "tone": "ok", "aria_label": "Status: Published"}
    assert badges[4]["label"] == "Video walkthrough"


def test_missing_status_not_invented_and_falsy_flags_skipped():
    badges = normalize_badges({"verified": False, "demo": "no",
                               "experimental": 0})
    assert badges == []
    with pytest.raises(ValueError):
        normalize_badges({"status": "banana"})
    with pytest.raises(ValueError):
        normalize_status("")


def test_flag_aliases_and_explicit_tokens_dedupe():
    badges = normalize_badges({
        "state": "wip", "is_reproducible": 1, "tags": ["video", "Video",
                                                       "judge-drift"],
    })
    assert [b["key"] for b in badges] == ["draft", "reproducible", "video",
                                          "judge-drift"]
    assert badges[-1]["label"] == "Judge Drift"
    assert normalize_badge("  ") is None
    assert normalize_badge("open_source")["key"] == "open-source"


def test_list_input_and_max_badges():
    badges = normalize_badges(["published", "verified", "flagship"],
                              max_badges=2)
    assert [b["key"] for b in badges] == ["published", "verified"]
    with pytest.raises(ValueError):
        normalize_badges(["published"], max_badges=0)
def test_render_badges_accessible_and_escaped():
    badges = normalize_badges({"status": "draft", "verified": True})
    markup = render_badges(badges)
    assert markup.startswith('<ul class="study-badges">')
    assert 'aria-label="Status: Draft"' in markup
    assert '<span class="badge badge--warn"' in markup
    assert '<span class="badge badge--ok">Verified</span>' in markup
    assert render_badges([]) == ""
    assert "X &amp; Y" in render_badges([{"label": "X & Y", "tone": "info"}])
