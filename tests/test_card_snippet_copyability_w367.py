import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_card_snippet_copyability_w367 import EXPECTED, check_file, main

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
COPY = "data-copy-cmd=\"" + chr(10).join(EXPECTED).replace('"', "&quot;") + "\""


def _page(pre_inner, copy_attr=COPY):
    return f'<section id="audit-90s"><pre><code>{pre_inner}</code></pre><button {copy_attr}>Copy</button></section>'


def _write(tmp_path, text):
    p = tmp_path / "x.html"
    p.write_text(text, encoding="utf-8")
    return p


def test_real_site_copyable():
    assert main(["--dir", str(SITE)]) == 0


def test_partial_pre_ok_and_full_pre_ok(tmp_path):
    assert check_file(_write(tmp_path, _page("python3 run_all_benchmarks.py --summary"))) == []
    full = chr(10).join(EXPECTED).replace("&&", "&amp;&amp;")
    assert check_file(_write(tmp_path, _page(full))) == []


def test_pre_line_not_in_copy(tmp_path):
    bad = _page("python3 run_all_benchmarks.py --summary\npytest -q")
    assert check_file(_write(tmp_path, bad)) == ["x.html:PRE_LINE_NOT_IN_COPY:pytest -q"]


def test_copy_attr_not_canonical(tmp_path):
    bad = _page("python3 run_all_benchmarks.py --summary",
                'data-copy-cmd="pytest -q"')
    assert check_file(_write(tmp_path, bad)) == [
        "x.html:COPY_ATTR_NOT_CANONICAL:['pytest -q']",
        "x.html:PRE_LINE_NOT_IN_COPY:python3 run_all_benchmarks.py --summary"]


def test_missing_pre_and_copy(tmp_path):
    assert check_file(_write(tmp_path, "<p>nothing</p>")) == [
        "x.html:NO_COPY_ATTR", "x.html:NO_PRE"]


def test_cli_missing_dir():
    assert main(["--dir", "/nonexistent-w367"]) == 2
