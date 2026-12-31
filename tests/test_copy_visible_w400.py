import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_copy_visible_w400 import check_page, main  # noqa: E402

GOOD = ('<pre><code>python3 run_all_benchmarks.py --summary\n'
        'pytest -q</code></pre>'
        '<button data-copy-cmd="python3 run_all_benchmarks.py --summary&#10;pytest -q">Copy</button>')


def test_good_page_passes():
    assert check_page(GOOD) == []


def test_hidden_copy_line_drifts():
    bad = GOOD.replace("&#10;pytest -q", "&#10;pytest -q --tb=short")
    assert check_page(bad) == ["copy line not visible in any <pre>: pytest -q --tb=short"]


def test_no_pre_or_no_copy_drifts():
    assert check_page('<button data-copy-cmd="pytest -q">Copy</button>') == [
        "no visible <pre> snippet", "copy line not visible in any <pre>: pytest -q"]
    assert check_page("<pre><code>pytest -q</code></pre>") == ["no data-copy-cmd"]


def test_real_site_ok():
    assert main([]) == 0
