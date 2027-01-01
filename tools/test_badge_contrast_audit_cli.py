import json
import subprocess
import sys
from pathlib import Path

from tools.badge_contrast_audit_cli import InputError, audit_badges, contrast_ratio, parse_hex

CLI = Path(__file__).with_name("badge_contrast_audit_cli.py")


def test_luminance_known_ratios():
    assert contrast_ratio((0, 0, 0), (255, 255, 255)) == 21.0
    assert parse_hex("#fff", "t") == (255, 255, 255)
    assert abs(contrast_ratio(parse_hex("#767676", "t"), parse_hex("#ffffff", "t")) - 4.54) < 0.01


def test_both_themes_and_overrides():
    rows, summary = audit_badges({"badges": [
        {"name": "ok", "fg": "#000000", "bg": "#ffffff"},
        {"name": "themed", "fg": "#111111", "bg": "#eeeeee",
         "themes": {"dark": {"fg": "#eeeeee", "bg": "#111111"}}},
        {"name": "weak", "fg": "#999999", "bg": "#ffffff"},
    ]})
    assert [(r["name"], r["theme"], r["pass"]) for r in rows] == [
        ("ok", "light", True), ("ok", "dark", True),
        ("themed", "light", True), ("themed", "dark", True),
        ("weak", "light", False), ("weak", "dark", False)]
    assert summary["checks"] == 6 and summary["fail"] == 2


def test_large_and_aaa_thresholds():
    rows, _ = audit_badges([{"name": "big", "fg": "#767676", "bg": "#ffffff", "size": "large"}], level="aa")
    assert rows[0]["threshold"] == 3.0 and rows[0]["pass"] is True
    rows, _ = audit_badges([{"name": "big", "fg": "#767676", "bg": "#ffffff"}], level="aaa")
    assert rows[0]["threshold"] == 7.0 and rows[0]["pass"] is False


def test_validation():
    for bad in (42, [], {"badges": []}, {"badges": [{"fg": "#000", "bg": "#fff"}]},
                {"badges": [{"name": "x", "fg": "black", "bg": "#fff"}]},
                {"badges": [{"name": "x", "fg": "#000", "bg": "#fff", "size": "huge"}]}):
        try:
            audit_badges(bad)
            assert False, bad
        except InputError:
            pass


def test_cli_exit_codes_and_json(tmp_path):
    manifest = tmp_path / "badges.json"
    manifest.write_text(json.dumps({"badges": [{"name": "ok", "fg": "#000000", "bg": "#ffffff"}]}))
    r = subprocess.run([sys.executable, str(CLI), str(manifest)], capture_output=True, text=True)
    assert r.returncode == 0 and "2/2 checks pass" in r.stdout
    r = subprocess.run([sys.executable, str(CLI), str(manifest), "--json"], capture_output=True, text=True)
    assert json.loads(r.stdout)["pass"] == 2
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]", capture_output=True, text=True)
    assert r.returncode == 2
