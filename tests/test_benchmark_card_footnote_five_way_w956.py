"""W956: Footnote paragraph five-way parity with the JSON footnote."""
import copy, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_benchmark_card_footnote_five_way import check_card, check_page  # noqa: E402

CARD = json.loads((ROOT / "site" / "recruiter-benchmark-card.json").read_text())
GOOD = (f'<p>Footnote: bare pytest -q collects more '
         f'({CARD["footnote"]["tests_collected"]:,} in tests/ + '
         f'{CARD["footnote"]["matcher_bench_collected"]} in matcher-bench/tests, '
         f'measured {CARD["footnote"]["measured_date"]}).</p>')
def test_real_site_clean():
    for name in ["index.html", "proof-matrix.html", "recruiter-pack.html",
                 "eval-reproduction-guide.html", "recruiter-benchmark-card.html"]:
        assert check_page((ROOT / "site" / name).read_text(), CARD) == [], name
    assert check_card(CARD) == []


def test_good_footnote_passes():
    assert check_page(GOOD, CARD) == []


def test_stale_date_flagged():
    assert any("measured_date" in i for i in check_page(GOOD.replace(CARD["footnote"]["measured_date"], "2026-12-29"), CARD))


def test_unformatted_count_flagged():
    assert any("tests_collected" in i for i in check_page(GOOD.replace(f'{CARD["footnote"]["tests_collected"]:,}', "6242"), CARD))


def test_missing_matcher_count_flagged():
    assert any("matcher_bench_collected" in i for i in check_page(GOOD.replace(" + 5 in", " + 4 in"), CARD))


def test_no_footnote_flagged():
    assert check_page("<p>no footnote here</p>", CARD) == ["no Footnote: paragraph"]


def test_json_date_mismatch_flagged():
    card = copy.deepcopy(CARD)
    card["pinned_subset"]["verified_date"] = "2026-12-29"
    assert check_card(card)


def test_cli_rc_zero():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_benchmark_card_footnote_five_way.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count("OK  ") == 5
