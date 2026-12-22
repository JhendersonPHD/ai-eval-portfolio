#!/usr/bin/env python3
"""test_check_anchor_targets_w342.py — 20 pins for check_anchor_targets.py.

Laws under test (see the tool docstring):
  * case-sensitive exact fragment matching, no percent-decoding
  * href="#" skipped; cross-file fragments out of scope
  * targets = id= on any element + legacy name=
  * only <a> elements; comments/script/style contents ignored
  * findings are PER LINK with exact 1-based line numbers
  * exit codes 0 clean / 2 missing / 1 IO error; NO CLOCK; --out parity
Run:  python3 -m pytest ops/qa/test_check_anchor_targets_w342.py -q
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "check_anchor_targets.py"
FIXTURE = HERE / "anchor_fixture"
GOOD = str(FIXTURE / "good.html")
BROKEN = str(FIXTURE / "broken.html")


def _load_module():
    spec = importlib.util.spec_from_file_location("check_anchor_targets", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CAT = _load_module()


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        capture_output=True,
        text=True,
    )


def _check(text: str) -> dict:
    return CAT.check_file("fixture.html", text)


# ---------------------------------------------------------------- fixture laws

def test_broken_fixture_rc_and_finding_lines():
    proc = _run(BROKEN)
    assert proc.returncode == 2, proc.stderr
    out = proc.stdout
    assert "line 7 -> #Summary" in out
    assert "line 8 -> #ghost" in out
    assert "line 9 -> #ghost" in out
    assert out.count("- line ") == 3


def test_good_fixture_clean():
    proc = _run(GOOD)
    assert proc.returncode == 0, proc.stderr
    assert "missing: none" in proc.stdout
    assert "CLEAN" in proc.stdout


def test_fixture_totals_exact():
    result = _check(Path(BROKEN).read_text(encoding="utf-8"))
    assert result["links"] == 4  # lines 6-9; "#" and cross-file excluded
    assert result["targets"] == 1  # only id="summary"
    assert len(result["missing"]) == 3


def test_case_sensitive_fragment_match():
    result = _check('<h2 id="section">S</h2><a href="#Section">x</a>')
    assert result["missing"] == [{"line": 1, "fragment": "Section"}]


def test_empty_fragment_never_missing():
    result = _check('<p><a href="#">top</a></p>')
    assert result["links"] == 0
    assert result["missing"] == []


def test_legacy_name_attribute_is_target():
    result = _check('<a name="legacy">L</a><a href="#legacy">x</a>')
    assert result["missing"] == []


def test_id_on_any_element_is_target():
    result = _check('<div id="sec">d</div><a href="#sec">x</a>')
    assert result["missing"] == []


def test_cross_file_fragment_out_of_scope():
    result = _check('<a href="other.html#sec">x</a>')
    assert result["links"] == 0
    assert result["missing"] == []


def test_duplicate_links_are_per_link_findings():
    result = _check(
        '<a href="#ghost">a</a>\n<a href="#ghost">b</a>\n'
    )
    assert result["missing"] == [
        {"line": 1, "fragment": "ghost"},
        {"line": 2, "fragment": "ghost"},
    ]


def test_comment_content_ignored():
    result = _check('<!-- <a href="#commented">c</a> -->')
    assert result["links"] == 0


def test_script_content_ignored():
    result = _check("<script>var s = '<a href=\"#scripted\">c</a>';</script>")
    assert result["links"] == 0


def test_duplicate_ids_both_count_as_targets():
    result = _check(
        '<h2 id="dup">1</h2>\n<h2 id="dup">2</h2><a href="#dup">x</a>'
    )
    assert result["targets"] == 1
    assert result["missing"] == []


def test_only_a_elements_carry_anchors():
    result = _check('<div href="#x">d</div><area href="#y">')
    assert result["links"] == 0


def test_exact_line_numbers_multi_line():
    text = (
        '<html>\n<body>\n<a href="#one">1</a>\n<a href="#two">2</a>\n'
        '<a href="#three">3</a>\n</body>\n</html>\n'
    )
    result = _check(text)
    assert [m["line"] for m in result["missing"]] == [3, 4, 5]
    assert [m["fragment"] for m in result["missing"]] == ["one", "two", "three"]


# ------------------------------------------------------------------ CLI laws

def test_totals_and_verdict_lines():
    proc = _run(BROKEN)
    out = proc.stdout
    assert "- files: 1" in out
    assert "- same-document anchor links: 4" in out
    assert "- missing anchor targets: 3" in out
    assert "BROKEN — 3 link(s) point at fragments with no id/name target." in out


def test_schema_footer_and_json_payload():
    proc = _run(BROKEN, "--json")
    assert proc.returncode == 2
    assert "schema: l3-portfolio/check-anchor-targets/v1" in proc.stdout
    payload = json.loads(proc.stdout[proc.stdout.index("\n{") + 1 :])
    assert payload["schema"] == "l3-portfolio/check-anchor-targets/v1"
    assert payload["totals"] == {"files": 1, "links": 4, "missing": 3}


def test_byte_determinism_and_out_parity():
    a = _run(BROKEN)
    b = _run(BROKEN)
    assert a.stdout == b.stdout
    with_path = subprocess.run(
        [sys.executable, str(TOOL), BROKEN, "--out", "/tmp/et6-w342-parity.md"],
        capture_output=True,
        text=True,
    )
    assert with_path.stdout == a.stdout
    assert Path("/tmp/et6-w342-parity.md").read_text(encoding="utf-8") == a.stdout


def test_unreadable_file_rc1_with_stderr():
    proc = _run(str(FIXTURE / "does-not-exist.html"))
    assert proc.returncode == 1
    assert "does-not-exist.html" in proc.stderr


def test_multi_file_argument_order_preserved():
    proc = _run(BROKEN, GOOD)
    out = proc.stdout
    assert out.index("### %s" % BROKEN) < out.index("### %s" % GOOD)
    assert "- files: 2" in out
    assert "- missing anchor targets: 3" in out


def test_empty_file_is_clean():
    (Path("/tmp") / "et6-w342-empty.html").write_text("", encoding="utf-8")
    proc = _run("/tmp/et6-w342-empty.html")
    assert proc.returncode == 0
    assert "missing: none" in proc.stdout
