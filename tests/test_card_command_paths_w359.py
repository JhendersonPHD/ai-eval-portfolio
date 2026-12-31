import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_card_command_paths_w359 import check, main

ROOT = Path(__file__).resolve().parents[1]
CARD = ROOT / "site" / "recruiter-benchmark-card.html"

GOOD = """<pre><code>python3 run_all_benchmarks.py --summary
pytest -q matcher-bench/tests</code></pre>
<p>Expect: <code>SUMMARY: 5 not-reproducible</code> · <code>498 passed</code>.</p>"""


def test_real_card_clean():
    assert check(CARD.read_text(encoding="utf-8"), ROOT) == []


def test_missing_path_flagged(tmp_path):
    (tmp_path / "run_all_benchmarks.py").write_text("")
    assert check(GOOD, tmp_path) == ["PATH_MISSING:matcher-bench/tests"]


def test_ungrounded_expect_flagged(tmp_path):
    (tmp_path / "run_all_benchmarks.py").write_text("")
    (tmp_path / "matcher-bench" / "tests").mkdir(parents=True)
    bad = GOOD.replace("498 passed", "all good")
    assert check(bad, tmp_path) == ["EXPECT_UNGROUNDED:all good"]


def test_no_path_and_no_expect(tmp_path):
    assert check("<pre><code>pytest -q</code></pre>", tmp_path) == [
        "NO_PATH_IN_COMMAND:pytest -q", "NO_EXPECT_LINE"]


def test_cli_real_card_and_missing(tmp_path):
    assert main([str(CARD), "--root", str(ROOT)]) == 0
    assert main([str(tmp_path / "nope.html"), "--root", str(ROOT)]) == 2
