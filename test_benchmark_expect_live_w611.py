import importlib.util, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("cbel", HERE / "scripts" / "check_benchmark_expect_live.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

def test_live_summary_matches_all_pages():
    assert mod.audit(HERE) == []

def test_summary_regex_handles_entity():
    import html
    assert html.unescape("SUMMARY: 5 not-reproducible &middot; 14 reproduced") == \
        "SUMMARY: 5 not-reproducible · 14 reproduced"
