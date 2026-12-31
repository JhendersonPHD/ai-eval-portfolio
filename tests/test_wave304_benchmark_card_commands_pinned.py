"""Wave 304: the 4 audit-90s cards pin the exact 3 command lines, not just a count."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_benchmark_card import EXPECTED_COMMANDS, check_page, check_root  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "site/index.html").read_text(encoding="utf-8")


def test_all_cards_match_pinned_commands():
    results = check_root(ROOT)
    for page in ("site/index.html", "site/proof-matrix.html",
                 "site/recruiter-pack.html", "site/eval-reproduction-guide.html"):
        assert results[page] == [], (page, results[page])


def test_flag_typo_flagged():
    drifted = INDEX.replace("run_all_benchmarks.py --summary",
                            "run_all_benchmarks.py --sumary")
    issues, _ = check_page(drifted)
    assert any("pinned 3" in i for i in issues), issues


def test_command_order_flagged():
    drifted = INDEX.replace(
        "python3 run_all_benchmarks.py --summary\npytest -q",
        "pytest -q\npython3 run_all_benchmarks.py --summary", 1)
    issues, _ = check_page(drifted)
    assert any("pinned 3" in i for i in issues), issues


def test_expected_commands_are_the_live_ones():
    assert EXPECTED_COMMANDS[0] == "python3 run_all_benchmarks.py --summary"
    assert EXPECTED_COMMANDS[2].endswith("../build/preflight_publish_audit.py --dry-run")
