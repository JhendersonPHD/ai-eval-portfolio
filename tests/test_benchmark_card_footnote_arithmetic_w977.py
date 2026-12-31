"""Wave 977: benchmark-card footnote arithmetic pins."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_benchmark_card_footnote_arithmetic_w977 import check  # noqa: E402

HTML = (ROOT / "site" / "recruiter-benchmark-card.html").read_text(encoding="utf-8")
DATA = json.loads((ROOT / "site" / "recruiter-benchmark-card.json").read_text())


def test_live_card_aligned():
    assert check(HTML, DATA) == []


def test_wrong_total_caught():
    bad = HTML.replace("= 6,824 total", "= 6,485 total")
    assert any("arithmetic" in i for i in check(bad, DATA))


def test_json_drift_caught():
    bad = dict(DATA, footnote=dict(DATA["footnote"], tests_collected=6480))
    assert any("tests_collected" in i for i in check(HTML, bad))


def test_cli_rc():
    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check_benchmark_card_footnote_arithmetic_w977.py")],
        capture_output=True, text=True)
    assert r.returncode == 0 and "OK" in r.stdout
