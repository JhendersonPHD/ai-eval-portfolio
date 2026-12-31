"""Wave 1532: RFC1918 leak ranges + matcher-bench/tests path check.

Old literals "10.0." / "172.16." missed 10.1.x (10.0.0.0/8) and
172.20.x / 172.31.x (172.16.0.0/12). check_commands also never
verified the second pytest target directory exists.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_benchmark_card import check_commands, check_page as check_audit90s  # noqa: E402
from check_recruiter_benchmark_card import check_page as check_standalone  # noqa: E402

CARD = '<div id="audit-90s">6,481 in tests/ + 5 in matcher-bench/tests, measured 2026-12-31\n498 is the pinned offline-check subset verified 2026-12-31\n498 passed (0 failed, 0 network calls)\nSUMMARY: 5 not-reproducible\n14 reproduced\nPREFLIGHT AUDIT: findings listed\n</div></main>'


def _audit90s_issues(ip):
    return check_audit90s(CARD.replace("498", ip, 1))[0]


def test_10_1_and_172_20_flagged_on_audit90s_pages():
    assert any("10." in i for i in _audit90s_issues("10.1.2.3"))
    assert any("172.16.0.0/12" in i for i in _audit90s_issues("172.20.0.1"))
    assert any("172.16.0.0/12" in i for i in _audit90s_issues("172.31.255.1"))


def test_172_15_and_172_32_not_flagged():
    assert not any("172" in i for i in _audit90s_issues("172.15.0.1"))
    assert not any("172" in i for i in _audit90s_issues("172.32.0.1"))


def test_standalone_card_172_20_flagged():
    ref = (ROOT / "site/index.html").read_text()
    text = (ROOT / "site/recruiter-benchmark-card.html").read_text() + " 172.20.0.1"
    assert any("172.16.0.0/12" in i for i in check_standalone(text, ref))


def test_check_commands_covers_matcher_bench_tests(tmp_path):
    (tmp_path / "run_all_benchmarks.py").write_text("")
    (tmp_path.parent / "build").mkdir(exist_ok=True)
    (tmp_path.parent / "build" / "preflight_publish_audit.py").write_text("")
    assert check_commands(tmp_path) == ["matcher-bench/tests"]
    (tmp_path / "matcher-bench" / "tests").mkdir(parents=True)
    assert check_commands(tmp_path) == []
