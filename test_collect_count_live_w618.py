import importlib.util, re
from pathlib import Path
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ccl", HERE / "scripts" / "check_collect_count_live.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

def test_footnote_counts_match_live_collect():
    assert mod.audit(HERE) == []

def test_collect_regex_parses_comma_counts():
    m = mod.COLLECT.search("(5,801 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30)")
    assert m and m.group(1) == "5,801" and m.group(2) == "5"
    assert mod.COUNT_LINE.search("5801 tests collected in 7.33s").group(1) == "5801"
