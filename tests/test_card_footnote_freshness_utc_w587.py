"""W587: the freshness gate's default clock must be UTC, not local.

Bug (live, reproducible 16h/day on the PST fleet): the W334/W355 restamps
write UTC calendar days, but check_card_footnote_freshness_w365.py defaulted
--today to date.today() (local). Every restamp between 00:00Z and 08:00Z
(16:00-24:00 PST) aged negative -> false DATE_IN_FUTURE + rc 1 while the
card was perfectly fresh. Commit evidence: 1a326af1 stamped
"measured 2026-12-31" at 2026-12-30T16:44-0800 (= 00:44Z).

These tests pin (a) the pre-fix failure mode as a deterministic fixture,
(b) the default now tracking UTC, (c) the freshness/STALE laws still alive,
(d) the live site passes with no --today override.
"""
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "scripts" / "check_card_footnote_freshness_w365.py"
sys.path.insert(0, str(ROOT / "scripts"))
from check_card_footnote_freshness_w365 import PAGES, check, main  # noqa: E402

STAMP = "6,481 in tests/ + 5 in matcher-bench/tests, measured {d}"


def _site(tmp_path, d):
    for name in PAGES:
        (tmp_path / name).write_text(STAMP.format(d=d), encoding="utf-8")
    return tmp_path


def test_default_today_is_utc_not_local(tmp_path):
    """The exact pre-fix repro: a stamp dated TODAY IN UTC. Run with the
    gate's own default (no --today) under a far-west TZ — before the fix
    date.today() there was yesterday and this returned rc 1 DATE_IN_FUTURE."""
    today_utc = datetime.now(timezone.utc).date()
    d = _site(tmp_path, str(today_utc))
    env_off = subprocess.run(
        [sys.executable, str(GATE), "--dir", str(d)],
        capture_output=True, text=True,
        env={"TZ": "America/Los_Angeles", "PATH": "/usr/bin:/bin"},
    )
    assert env_off.returncode == 0, env_off.stdout + env_off.stderr
    assert "DATE_IN_FUTURE" not in env_off.stdout
    env_east = subprocess.run(
        [sys.executable, str(GATE), "--dir", str(d)],
        capture_output=True, text=True,
        env={"TZ": "Pacific/Kiritimati", "PATH": "/usr/bin:/bin"},
    )
    assert env_east.returncode == 0, env_east.stdout + env_east.stderr


def test_pre_fix_mechanism_pinned(tmp_path):
    """check() itself is TZ-agnostic and must stay so: a stamp one day
    ahead of the supplied today flags DATE_IN_FUTURE. That is exactly what
    the old default produced after every 00:00Z-08:00Z restamp on the PST
    fleet (local date.today() = UTC day - 1)."""
    utc_today = datetime.now(timezone.utc).date()
    d = _site(tmp_path, str(utc_today))
    assert check(d, utc_today - timedelta(days=1)) == [
        f"DATE_IN_FUTURE:{utc_today}"]
    assert check(d, utc_today) == []


def test_max_age_law_alive(tmp_path):
    old = str(datetime.now(timezone.utc).date() - timedelta(days=8))
    assert check(_site(tmp_path, old), datetime.now(timezone.utc).date()) == [
        f"STALE:{old} age 8d > 7d"]


def test_boundary_age_seven_days_fresh(tmp_path):
    ok = str(datetime.now(timezone.utc).date() - timedelta(days=7))
    assert check(_site(tmp_path, ok), datetime.now(timezone.utc).date()) == []


def test_cli_default_no_override_is_zero_on_live_site():
    """Live contract: bare invocation (fleet timer style, any TZ) passes."""
    r = subprocess.run([sys.executable, str(GATE)],
                       capture_output=True, text=True, cwd=str(ROOT))
    assert r.returncode == 0, r.stdout
    assert "CARD_FOOTNOTE_FRESH" in r.stdout


def test_explicit_today_override_unchanged(tmp_path):
    d = _site(tmp_path, "2026-12-31")
    assert main(["--dir", str(d), "--today", "2027-01-05"]) == 0
    assert main(["--dir", str(d), "--today", "2027-01-09"]) == 1
