import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from freshness_badge_svg import classify, main, parse_timestamp, render_badge  # noqa: E402


def test_parse_timestamp_variants():
    assert parse_timestamp("2026-12-01T00:00:00Z") == date(2026, 12, 1)
    assert parse_timestamp("2026-12-01") == date(2026, 12, 1)
    assert parse_timestamp("2026-12-01T05:00:00+05:00") == date(2026, 12, 1)
    for bad in ("2026-13-01", "not-a-date", ""):
        try:
            parse_timestamp(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad!r}")


def test_classify_boundaries():
    assert classify(-1) == "future"
    assert classify(0) == "fresh" and classify(30) == "fresh"
    assert classify(31) == "stale" and classify(90) == "stale"
    assert classify(91) == "old"


def test_render_accessible_and_escaped():
    svg, width = render_badge("CS <27> & friends", date(2026, 12, 1), "fresh", 0)
    assert svg.index("<title>") < svg.index("<desc>") < svg.index("<rect")
    assert 'role="img"' in svg and "aria-label=" in svg
    assert "CS &lt;27&gt; &amp; friends" in svg and "fresh · 2026-12-01" in svg
    assert f'width="{width}" height="44" viewBox="0 0 {width} 44"' in svg
    assert "today" in svg


def test_main_json_and_out(tmp_path, capsys):
    out = tmp_path / "badge.svg"
    assert main(["--timestamp", "2026-12-01T00:00:00Z", "--label", "CS 27 benchmark",
                 "--now", "2026-12-31", "--out", str(out), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["label"] == "CS 27 benchmark"
    assert payload["run_date"] == "2026-12-01"
    assert payload["age_days"] == 30 and payload["status"] == "fresh"
    assert payload["height"] == 44 and payload["width"] >= 64
    assert out.read_text().startswith("<svg")
    assert main(["--timestamp", "bogus"]) == 2
    assert main(["--timestamp", "2026-12-01", "--fresh-days", "90", "--stale-days", "30"]) == 2
