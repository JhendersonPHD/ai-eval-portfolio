"""W953: five-way Copy parity — allowed values, combined present, no partial singles."""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_benchmark_card_copy_five_way import check_page  # noqa: E402

CARD = json.loads((ROOT / "site" / "recruiter-benchmark-card.json").read_text())
C1, C2, C3 = CARD["commands"]
COMBINED = "\n".join(CARD["commands"])


def _btn(value):
    return (f'<button data-copy-cmd="{value.replace("&", "&amp;").replace(chr(10), "&#10;")}"></button>')
def test_real_site_clean():
    for name in ["index.html", "proof-matrix.html", "recruiter-pack.html",
                 "eval-reproduction-guide.html", "recruiter-benchmark-card.html"]:
        assert check_page((ROOT / "site" / name).read_text(), CARD) == [], name


def test_combined_only_and_combined_plus_singles_pass():
    assert check_page(_btn(COMBINED), CARD) == []
    assert check_page(_btn(COMBINED) + _btn(C1) + _btn(C2) + _btn(C3), CARD) == []


def test_stale_single_command_flagged():
    assert any("not a JSON command" in i for i in check_page(_btn(COMBINED) + _btn("pytest -q"), CARD))


def test_missing_combined_flagged():
    assert any("no combined" in i for i in check_page(_btn(C1) + _btn(C2) + _btn(C3), CARD))


def test_partial_single_set_flagged():
    page = _btn(COMBINED) + _btn(C1) + _btn(C2)
    assert any("partial single-command set" in i for i in check_page(page, CARD))


def test_cli_rc_zero():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_benchmark_card_copy_five_way.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count("OK  ") == 5
