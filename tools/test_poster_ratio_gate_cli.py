import json
import subprocess
import sys
from pathlib import Path

from tools.poster_ratio_gate_cli import InputError, check_entries

CLI = Path(__file__).with_name("poster_ratio_gate_cli.py")


def test_og_and_card_targets_and_tolerance():
    rows, summary = check_entries({"posters": [
        {"src": "og.png", "kind": "og", "width": 1200, "height": 630},
        {"src": "card.png", "kind": "card", "dimensions": "1920x1080"},
        {"src": "near.png", "kind": "card", "width": 1910, "height": 1080},
        {"src": "wide.png", "kind": "card", "width": 1200, "height": 630},
    ]})
    assert [r["status"] for r in rows] == ["pass", "pass", "pass", "ratio-off"]
    assert summary == {"schema": "l3-portfolio/poster-ratio-gate/v1", "posters": 4,
                       "pass": 3, "fail": 1, "tolerance": 0.01}
    assert rows[0]["target"] == "1200:630 (1200x630)"


def test_aliases_and_explicit_aspect():
    rows, _ = check_entries([
        {"path": "a.png", "type": "square", "w": "1000", "h": "1000"},
        {"file": "b.png", "aspect": "9:16", "size": "1080x1920"},
        {"name": "c.png", "kind": "card"},
        {"name": "d.png", "kind": "banner", "width": 1200, "height": 628},
    ])
    assert [r["status"] for r in rows] == ["pass", "pass", "missing-dims", "unknown-kind"]

def test_validation():
    for bad in (42, [], {"posters": []}, {"posters": [{"kind": "og", "width": 1, "height": 1}]}):
        try:
            check_entries(bad)
            assert False, bad
        except InputError:
            pass


def test_cli_exit_codes_and_json(tmp_path):
    manifest = tmp_path / "posters.json"
    manifest.write_text(json.dumps({"posters": [
        {"src": "og.png", "kind": "og", "width": 1200, "height": 630}]}))
    r = subprocess.run([sys.executable, str(CLI), str(manifest)], capture_output=True, text=True)
    assert r.returncode == 0 and "1/1 posters pass" in r.stdout
    r = subprocess.run([sys.executable, str(CLI), str(manifest), "--json"], capture_output=True, text=True)
    assert json.loads(r.stdout)["pass"] == 1
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]", capture_output=True, text=True)
    assert r.returncode == 2
