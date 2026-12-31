import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_card_footnote_freshness_w365 import PAGES, check, main

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
TODAY = date(2026, 12, 31)


def _site(tmp_path, dates):
    for name in PAGES:
        (tmp_path / name).write_text(
            f"6,171 in tests/ + 5 in matcher-bench/tests, measured {dates.get(name, '2026-12-31')}" if dates.get(name) else "no date here",
            encoding="utf-8")
    return tmp_path


def test_real_site_fresh():
    assert check(SITE, TODAY) == []


def test_stale_and_mismatch(tmp_path):
    assert check(_site(tmp_path, {n: "2026-12-20" for n in PAGES}), TODAY) == [
        "STALE:2026-12-20 age 11d > 7d"]
    d = {n: "2026-12-31" for n in PAGES}
    d["index.html"] = "2026-12-30"
    assert check(_site(tmp_path, d), TODAY) == [
        "DATE_MISMATCH:['2026-12-30', '2026-12-31']"]


def test_missing_and_future(tmp_path):
    d = {n: "2026-12-31" for n in PAGES}
    d["proof-matrix.html"] = None
    assert check(_site(tmp_path, d), TODAY) == ["proof-matrix.html:NO_MEASURED_DATE"]
    assert check(_site(tmp_path, {n: "2027-01-05" for n in PAGES}), TODAY) == [
        "DATE_IN_FUTURE:2027-01-05"]


def test_cli(tmp_path):
    _site(tmp_path, {n: "2026-12-31" for n in PAGES})
    assert main(["--dir", str(tmp_path), "--today", "2026-12-31"]) == 0
    assert main(["--dir", "/nonexistent-w365", "--today", "2026-12-31"]) == 2
