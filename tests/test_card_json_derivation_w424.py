"""W424: ops/update_benchmark_counts.py also regenerates the DERIVED card JSON.

site/recruiter-benchmark-card.json is extracted from site/recruiter-benchmark-
card.html by scripts/build_recruiter_benchmark_card_json.py (W308 law: the
HTML card is the single source of truth). But the sanctioned stamping command
only rewrote the five HTML pages, so any wave that ran it left the JSON
pointing at the old count -- W926 stamped 6,006 -> 6,022 and never re-ran the
builder: `build_recruiter_benchmark_card_json.py --check` went DRIFT and the
card-JSON test family (W308 sync, W327 parity) failed until a later wave
hand-fixed the JSON. A derived artefact that a generator command forgets is
the classic "generated docs must stay committed" CI failure.

These fixtures carry NO live counts (W536's lesson: hard-pinned totals are a
moving target siblings break hourly); the numbers here are fixture-local.
"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "w424_updater", ROOT / "ops" / "update_benchmark_counts.py")
updater = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(updater)

sys.path.insert(0, str(ROOT / "scripts"))
import build_recruiter_benchmark_card_json as cardjson  # noqa: E402

COUNT = "6,100"
DATE = "2026-12-30"


def _plain_page() -> str:
    return (f"<p>pytest -q collects {COUNT} in tests/ + 5 in matcher-bench/"
            f"tests, measured {DATE} &mdash; re-run to re-verify.</p>")


def _card_page(count: str = COUNT, date: str = DATE) -> str:
    # Renderable by the builder: <pre> command block + matching Expect
    # <code> entry, one collect-count mention, pinned-subset literal.
    return ("<h1>Recruiter benchmark card</h1>"
            f"<p>{count} in tests/ + 5 in matcher-bench/tests, measured {date}</p>"
            f"<p>498 is the pinned offline-check subset verified {date}</p>"
            "<pre><code>python3 ops/update_benchmark_counts.py --check</code></pre>"
            "<p>Expect: <code>IN SYNC</code></p>")


def _tree(tmp_path: Path) -> None:
    for name in updater.PAGES:
        page = tmp_path / name
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(_card_page() if name == cardjson.PAGE else _plain_page(),
                        encoding="utf-8")


def _args(extra=()):
    return ["--live", COUNT, "--matcher-live", "5", "--today", DATE, *extra]


def test_stale_json_alone_is_drift_even_with_html_in_sync(tmp_path, monkeypatch):
    monkeypatch.setattr(updater, "ROOT", tmp_path)
    _tree(tmp_path)  # HTML consistent; JSON never generated
    assert updater.main(_args(["--check"])) == 1
    assert not (tmp_path / cardjson.OUT).exists()  # --check never writes
    for name in updater.PAGES:                     # --check never writes HTML
        assert COUNT in (tmp_path / name).read_text(encoding="utf-8")


def test_sync_rewrites_json_byte_identical_to_builder(tmp_path, monkeypatch):
    monkeypatch.setattr(updater, "ROOT", tmp_path)
    _tree(tmp_path)
    assert updater.main(_args()) == 0
    jpath = tmp_path / cardjson.OUT
    fresh = cardjson.render((tmp_path / cardjson.PAGE).read_text(encoding="utf-8"))
    assert jpath.read_text(encoding="utf-8") == fresh
    assert json.loads(jpath.read_text(encoding="utf-8"))["footnote"]["tests_collected"] == 6100
    assert updater.main(_args(["--check"])) == 0


def test_resync_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(updater, "ROOT", tmp_path)
    _tree(tmp_path)
    assert updater.main(_args()) == 0
    once = (tmp_path / cardjson.OUT).read_bytes()
    assert updater.main(_args()) == 0
    assert (tmp_path / cardjson.OUT).read_bytes() == once


def test_recount_moves_json_with_the_pages(tmp_path, monkeypatch):
    # A wave re-stamps to a new count: ONE command moves HTML and JSON
    # together, so the derived record can never lag the footnote again.
    monkeypatch.setattr(updater, "ROOT", tmp_path)
    _tree(tmp_path)
    assert updater.main(_args()) == 0
    assert updater.main(["--live", "6,150", "--matcher-live", "5",
                         "--today", "2026-12-31"]) == 0
    assert updater.main(["--live", "6,150", "--matcher-live", "5",
                         "--today", "2026-12-31", "--check"]) == 0
    rec = json.loads((tmp_path / cardjson.OUT).read_text(encoding="utf-8"))
    assert rec["footnote"]["tests_collected"] == 6150
    assert rec["footnote"]["measured_date"] == "2026-12-31"


def test_builder_skips_unrenderable_fixtures(tmp_path, monkeypatch):
    # Pages without a command block (W536-style fixtures) must not crash the
    # updater; only the HTML footnote drift counts.
    monkeypatch.setattr(updater, "ROOT", tmp_path)
    for name in updater.PAGES:
        page = tmp_path / name
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(_plain_page(), encoding="utf-8")
    assert updater.main(["--live", "6,150", "--matcher-live", "5",
                         "--today", DATE, "--check"]) == 1     # count drift -> 1
    assert updater.main(_args()) == 0                          # sync
    assert not (tmp_path / cardjson.OUT).exists()              # nothing derived


def test_head_json_is_committed_derived_artefact():
    # Deterministic on the real tree (HTML-only comparison, no live collect):
    # the derived JSON committed at HEAD matches a fresh extraction.
    assert cardjson.main(["--check"]) == 0
