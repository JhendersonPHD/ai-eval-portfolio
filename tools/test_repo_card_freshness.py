import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from repo_card_freshness import (  # noqa: E402
    build_report, check_card, classify, extract_entries, main,
    parse_timestamp, resolve_slug, resolve_timestamp,
)

NOW = datetime(2026, 12, 31, tzinfo=timezone.utc)


def test_classify_boundaries():
    assert classify(-1) == "future"
    assert classify(0) == "fresh" and classify(30) == "fresh"
    assert classify(31) == "stale" and classify(90) == "stale"
    assert classify(91) == "old" and classify(180) == "old"
    assert classify(181) == "archived"
    assert classify(10, fresh_days=5, stale_days=10, old_days=20) == "stale"


def test_parse_timestamp_forms():
    assert parse_timestamp("2026-12-01").date().isoformat() == "2026-12-01"
    assert parse_timestamp("2026-12-01T05:00:00Z").hour == 5
    assert parse_timestamp("2026-12-01T05:00:00+05:00").hour == 0  # UTC-normalized
    assert parse_timestamp("2026-13-01") is None
    assert parse_timestamp(42) is None and parse_timestamp("") is None


def test_resolve_slug_and_timestamp_precedence():
    assert resolve_slug({"slug": "My-Slug", "url": "https://x.test/other"}) == "my-slug"
    assert resolve_slug({"url": "https://x.test/case-studies/Foo.HTML"}) == "foo"
    assert resolve_slug({"title": "x"}) is None
    raw, parsed, field = resolve_timestamp(
        {"date": "2026-01-01", "benchmark_date": "2026-12-01"})
    assert (raw, field) == ("2026-12-01", "benchmark_date") and parsed is not None
    assert resolve_timestamp({"title": "x"}) == (None, None, None)


def test_check_card_statuses_and_per_card_override():
    assert check_card({"id": "a", "benchmark_date": "2026-12-15"}, NOW)["status"] == "fresh"
    assert check_card({"id": "a", "last_run": "2026-11-01"}, NOW)["status"] == "stale"
    assert check_card({"id": "a", "last_run": "2026-09-01"}, NOW)["status"] == "old"
    assert check_card({"id": "a", "last_run": "2026-01-01"}, NOW)["status"] == "archived"
    assert check_card({"id": "a", "last_run": "2027-01-05"}, NOW)["status"] == "future"
    assert check_card({"id": "a"}, NOW)["status"] == "missing"
    row = check_card({"id": "a", "last_run": "not-a-date"}, NOW)
    assert row["status"] == "invalid" and row["age_days"] is None
    # Per-card fresh_days=60 makes a 45-day-old card fresh.
    assert check_card({"id": "a", "last_run": "2026-11-16", "fresh_days": 60},
                      NOW)["status"] == "fresh"


def test_extract_entries_shapes():
    assert extract_entries([{"id": "a"}])[0] == [{"id": "a"}]
    for key in ("entries", "cards", "repos", "projects", "items"):
        assert extract_entries({key: [{"id": "a"}]})[0] == [{"id": "a"}]
    assert extract_entries([])[1] and extract_entries({"url": "x"})[1]
    assert extract_entries([1])[1] and extract_entries({"cards": []})[1]


def test_build_report_counts():
    report = build_report(
        [{"id": "fresh", "benchmark_date": "2026-12-30"},
         {"id": "stale", "benchmark_date": "2026-11-01"},
         {"id": "missing"}], NOW)
    assert report["schema"] == "l3-portfolio/repo-card-freshness/v1"
    assert report["card_count"] == 3
    assert report["counts"] == {"fresh": 1, "stale": 1, "old": 0, "archived": 0,
                                "future": 0, "missing": 1, "invalid": 0}
    assert len(report["issues"]) == 2
    assert report["cards"][1]["age_days"] == 60


def _write(tmp_path, payload):
    src = tmp_path / "cards.json"
    src.write_text(json.dumps(payload))
    return src


def test_main_out_exit_codes_and_threshold_validation(tmp_path):
    src = _write(tmp_path, {"cards": [{"id": "a", "benchmark_date": "2026-12-30"}]})
    dest = tmp_path / "nested" / "report.json"
    assert main([str(src), "--now", "2026-12-31", "--out", str(dest)]) == 0
    assert json.loads(dest.read_text())["counts"]["fresh"] == 1
    stale = _write(tmp_path, {"cards": [{"id": "a", "benchmark_date": "2026-11-01"}]})
    assert main([str(stale), "--now", "2026-12-31"]) == 1
    assert main([str(tmp_path / "missing.json"), "--now", "2026-12-31"]) == 2
    assert main([str(src), "--now", "2026-12-31", "--fresh-days", "90"]) == 2
    assert main([str(src), "--now", "bogus"]) == 2
