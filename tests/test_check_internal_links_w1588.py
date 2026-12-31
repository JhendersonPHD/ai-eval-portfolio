"""W1588: check_internal_links — relative href/src + fragment resolution."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import check_internal_links as cli  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def site(tmp_path):
    (tmp_path / "ok.html").write_text(
        '<a href="other.html#sec">ok</a><a href="https://example.com">ext</a>'
        '<a href="#local">self</a><img src="pic.png"><div id="local"></div>',
        encoding="utf-8")
    (tmp_path / "other.html").write_text('<h2 id="sec">S</h2>', encoding="utf-8")
    (tmp_path / "pic.png").write_bytes(b"\x89PNG")
    return tmp_path

def test_directory_link_ok(site):
    (site / "sub").mkdir()
    (site / "sub" / "README.md").write_text("# x", encoding="utf-8")
    (site / "dir.html").write_text('<a href="sub/">dir</a>', encoding="utf-8")
    assert cli.check(site) == []


def test_clean_site_has_no_findings(site):
    assert cli.check(site) == []
    assert cli.main([str(site)]) == 0


def test_missing_file_and_anchor(site):
    (site / "bad.html").write_text(
        '<a href="nope.html">x</a><a href="other.html#ghost">y</a>'
        '<a href="mailto:a@b.c">m</a>', encoding="utf-8")
    assert cli.check(site) == [
        {"page": "bad.html", "ref": "nope.html", "kind": "missing-file"},
        {"page": "bad.html", "ref": "other.html#ghost", "kind": "missing-anchor"},
    ]
    assert cli.main([str(site)]) == 1


def test_empty_dir_is_read_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        cli.check(tmp_path)
    assert cli.main([str(tmp_path)]) == 2


def test_json_output(site, capsys):
    assert cli.main([str(site), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["findings"] == []


def test_live_site_is_clean():
    assert cli.check(ROOT / "site") == []


def test_cli_subprocess_live_site():
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "check_internal_links.py")],
                       capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr
