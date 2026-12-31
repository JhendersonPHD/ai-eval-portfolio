import importlib.util, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "check_card_expect_order", ROOT / "scripts" / "check_card_expect_order.py")
m = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(m)

GOOD = ("<pre><code>python3 run_all_benchmarks.py --summary\n"
        "pytest -q && pytest -q matcher-bench/tests\n"
        "python3 ../build/preflight_publish_audit.py --dry-run</code></pre>"
        "<p>Expect: SUMMARY: 5 not-reproducible · 14 reproduced · "
        "498 passed (0 failed) · PREFLIGHT AUDIT: findings listed</p>")


def test_good_page_passes():
    assert m.check_page(GOOD) == []


def test_reordered_expect_flagged():
    bad = GOOD.replace("SUMMARY: 5 not-reproducible · 14 reproduced · 498 passed (0 failed) · PREFLIGHT AUDIT: findings listed",
                       "498 passed (0 failed) · SUMMARY: 5 not-reproducible · 14 reproduced · PREFLIGHT AUDIT: findings listed")
    assert any("out of order" in i for i in m.check_page(bad))


def test_missing_command_and_expect_flagged():
    assert m.check_page("<p>no pre here</p>") == ["no command block found (pre or data-copy-cmd)"]
    issues = m.check_page(GOOD.replace("PREFLIGHT AUDIT: findings listed", "done"))
    assert any("Expect missing: PREFLIGHT AUDIT:" in i for i in issues)


    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_card_expect_order.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count("OK Expect order") == 5
