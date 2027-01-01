import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from repo_stat_badges import (  # noqa: E402
    BadgeError, build_repo_badges, format_test_count, format_updated,
    normalize_license, render_badges,
)

TODAY = date(2027, 1, 1)


def test_test_count_formatting():
    assert format_test_count(142) == "142 tests passing"
    assert format_test_count(142, 142) == "142 tests passing"
    assert format_test_count(141, 142) == "141/142 tests passing"
    assert format_test_count(0) == "0 tests"
    assert format_test_count(1_234) == "1,234 tests passing"
    for args in ((-1,), (5, 4), (1.5,), (True,), (1, -1)):
        with pytest.raises(BadgeError):
            format_test_count(*args)


def test_license_normalization():
    assert normalize_license("apache 2.0") == {"key": "apache-2.0", "label": "Apache-2.0"}
    assert normalize_license("GPLv3") == {"key": "gpl-3.0", "label": "GPL-3.0"}
    assert normalize_license("MIT") == {"key": "mit", "label": "MIT"}
    assert normalize_license("Custom License") == {"key": "custom-license", "label": "Custom License"}
    for bad in ("", "  ", 42, "!!!"):
        with pytest.raises(BadgeError):
            normalize_license(bad)


def test_updated_relative_labels():
    assert format_updated("2027-01-01", today=TODAY) == "updated today"
    assert format_updated("2026-12-31", today=TODAY) == "updated yesterday"
    assert format_updated("2026-12-22", today=TODAY) == "updated 10 days ago"
    assert format_updated("2026-11-15", today=TODAY) == "updated 1 months ago"
    assert format_updated("2025-06-01", today=TODAY) == "updated 1 years ago"
    assert format_updated(date(2026, 12, 31), today="2027-01-01") == "updated yesterday"
    for bad in ("2027-01-02", "2026-13-01", "yesterday"):
        with pytest.raises(BadgeError):
            format_updated(bad, today=TODAY)


def test_build_badges_order_tones_and_aliases():
    badges = build_repo_badges(
        {"name": "EvalBench", "passed": 141, "total": 142, "license": "apache 2.0",
         "last_updated": "2026-12-25"}, today=TODAY)
    assert [b["key"] for b in badges] == ["tests", "license", "updated"]
    assert badges[0] == {"key": "tests", "label": "tests",
                         "value": "141/142 tests passing",
                         "aria_label": "EvalBench: 141/142 tests passing", "tone": "warn"}
    assert badges[1]["value"] == "Apache-2.0" and badges[1]["tone"] == "info"
    assert badges[2]["value"] == "updated 7 days ago" and badges[2]["tone"] == "info"
    old = build_repo_badges({"id": "old", "tests_passed": 0, "tests_total": 9,
                             "updated": "2025-01-01"}, today=TODAY)
    assert old[0]["tone"] == "bad" and old[1]["tone"] == "muted"
    assert build_repo_badges({"name": "bare"}) == []
    for bad in ({"name": "GlassThorn"}, {"tests_passed": 1}, {"name": "x", "tests_total": 3}):
        with pytest.raises(BadgeError):
            build_repo_badges(bad, today=TODAY)


def test_render_badges_escaped():
    badges = build_repo_badges({"name": "Eval <Bench>", "tests_passed": 3,
                                "license": "MIT"}, today=TODAY)
    out = render_badges(badges)
    assert '<ul class="repo-badges">' in out
    assert 'aria-label="Eval &lt;Bench&gt;: 3 tests passing"' in out
    assert "license: MIT" in out
    assert render_badges([]) == ""
    with pytest.raises(BadgeError):
        render_badges([{"label": "x"}])
