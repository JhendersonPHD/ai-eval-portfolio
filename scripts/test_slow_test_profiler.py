import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from slow_test_profiler import file_for_testcase, main, parse_junit, profile  # noqa: E402

HERE = Path(__file__).resolve().parent

XML_A = """<?xml version="1.0"?>
<testsuites><testsuite name="pytest" tests="3">
  <testcase classname="tests.test_slow.TestSlow" name="test_a" time="2.5" file="tests/test_slow.py"/>
  <testcase classname="tests.test_slow.TestSlow" name="test_b" time="1.0" file="tests/test_slow.py"/>
  <testcase classname="tests.test_fast" name="test_c" time="0.1" file="tests/test_fast.py"/>
</testsuite></testsuites>"""

XML_B = """<testsuite name="pytest" tests="2">
  <testcase classname="pkg.mod.TestX" name="test_d" time="4.0"/>
  <testcase classname="pkg.mod" name="test_e" time="0.5"/>
</testsuite>"""


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text)
    return p


def test_aggregates_by_file_and_ranks_by_total(tmp_path):
    ranked = profile([_write(tmp_path, "a.xml", XML_A)])
    assert [s.file for s in ranked] == ["tests/test_slow.py", "tests/test_fast.py"]
    slow, fast = ranked
    assert slow.tests == 2 and slow.total_time == pytest.approx(3.5)
    assert slow.slowest_name == "test_a" and slow.slowest_time == pytest.approx(2.5)
    assert fast.total_time == pytest.approx(0.1)


def test_classname_fallback_drops_class_and_merges(tmp_path):
    ranked = profile([_write(tmp_path, "a.xml", XML_A), _write(tmp_path, "b.xml", XML_B)])
    by_file = {s.file: s for s in ranked}
    # Both classname forms resolve to pkg/mod.py and merge.
    assert by_file["pkg/mod.py"].tests == 2
    assert by_file["pkg/mod.py"].total_time == pytest.approx(4.5)
    assert by_file["pkg/mod.py"].slowest_name == "test_d"
    assert ranked[0].file == "pkg/mod.py"


def test_file_for_testcase_prefers_file_attr():
    import xml.etree.ElementTree as ET
    el = ET.fromstring('<testcase file="x/y.py" classname="a.b.C" name="t" time="1"/>')
    assert file_for_testcase(el) == "x/y.py"
    el2 = ET.fromstring('<testcase classname="a.b" name="t" time="1"/>')
    assert file_for_testcase(el2) == "a/b.py"
    el3 = ET.fromstring('<testcase name="t" time="1"/>')
    assert file_for_testcase(el3) is None


def test_bad_time_and_missing_time_count_zero(tmp_path):
    xml = ('<testsuite><testcase name="t1" time="bogus" file="f.py"/>'
           '<testcase name="t2" file="f.py"/></testsuite>')
    stats = parse_junit(_write(tmp_path, "x.xml", xml))
    assert stats["f.py"].tests == 2 and stats["f.py"].total_time == 0.0


def test_cli_json_top_min_time_and_fail_above(tmp_path, capsys):
    a = _write(tmp_path, "a.xml", XML_A)
    assert main([str(a), "--json", "--top", "1"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert len(report["files"]) == 1
    assert report["files"][0]["file"] == "tests/test_slow.py"
    assert report["files"][0]["mean_time"] == pytest.approx(1.75)
    assert report["total_tests"] == 3

    assert main([str(a), "--min-time", "1.0"]) == 0
    assert "test_fast" not in capsys.readouterr().out

    assert main([str(a), "--fail-above", "3.0"]) == 1
    assert main([str(a), "--fail-above", "99"]) == 0


def test_cli_missing_and_malformed_exit_2(tmp_path):
    assert main([str(tmp_path / "nope.xml")]) == 2
    assert main([str(_write(tmp_path, "bad.xml", "<not xml"))]) == 2


def test_cli_subprocess_smoke(tmp_path):
    a = _write(tmp_path, "a.xml", XML_A)
    r = subprocess.run([sys.executable, str(HERE / "slow_test_profiler.py"), str(a)],
                       capture_output=True, text=True, check=False)
    assert r.returncode == 0
    assert r.stdout.splitlines()[0].startswith("1. tests/test_slow.py")
