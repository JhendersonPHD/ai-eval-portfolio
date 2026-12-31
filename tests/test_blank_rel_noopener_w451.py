"""Wave 451: tools/check_blank_rel_noopener.py — target=_blank rel hygiene.

Fixtures pin the rule (noopener / noreferrer pass; missing, empty, or
opener-conflicted rel fails; target matching is case-insensitive;
same-tab and named-target links are out of scope). Real-site test
asserts every site/**/*.html page is clean.
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SITE = REPO / "site"
SCRIPT = REPO / "tools" / "check_blank_rel_noopener.py"

_spec = importlib.util.spec_from_file_location(
    "check_blank_rel_noopener", SCRIPT
)
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)


def test_noopener_and_noreferrer_pass():
    assert checker.check_text(
        '<a href="https://x.test" target="_blank" rel="noopener">x</a>'
        '<a href="https://x.test" target="_blank" rel="noreferrer">x</a>'
        '<a href="https://x.test" target="_blank" rel="noopener external">x</a>'
    ) == []


def test_missing_or_empty_rel_flagged_with_line():
    issues = checker.check_text(
        '<p>ok</p>\n<a href="https://x.test" target="_blank">x</a>\n'
        '<a href="https://y.test" target="_blank" rel="">y</a>'
    )
    assert [i["line"] for i in issues] == [2, 3]
    assert all("without noopener" in i["reason"] for i in issues)


def test_target_and_rel_matching_is_case_insensitive():
    assert checker.check_text(
        '<a href="https://x.test" target="_BLANK" rel="NoOpener">x</a>'
    ) == []
    assert len(checker.check_text(
        '<a href="https://x.test" target="_Blank">x</a>'
    )) == 1


def test_opener_conflict_and_area_flagged():
    issues = checker.check_text(
        '<a href="https://x.test" target="_blank" rel="noopener opener">x</a>'
        '<area href="https://y.test" target="_blank">'
    )
    assert len(issues) == 2
    assert "both noopener and opener" in issues[0]["reason"]


def test_same_tab_and_named_targets_out_of_scope():
    assert checker.check_text(
        '<a href="index.html">home</a>'
        '<a href="https://x.test" target="_self">x</a>'
        '<a href="https://x.test" target="panel">x</a>'
    ) == []


def test_real_site_is_clean():
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(SITE)],
        capture_output=True, text=True, cwd=REPO,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "0 with blank-rel issues" in result.stdout
    assert "checked" in result.stdout and "page(s)" in result.stdout


def test_cli_json_and_missing_dir(tmp_path):
    bad = tmp_path / "site"
    bad.mkdir()
    (bad / "p.html").write_text(
        '<a href="https://x.test" target="_blank">x</a>', encoding="utf-8"
    )
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(bad), "--json"],
        capture_output=True, text=True, cwd=REPO,
    )
    assert result.returncode == 1
    assert '"p.html"' in result.stdout
    missing = subprocess.run(
        [sys.executable, str(SCRIPT), str(tmp_path / "nope")],
        capture_output=True, text=True, cwd=REPO,
    )
    assert missing.returncode == 2
