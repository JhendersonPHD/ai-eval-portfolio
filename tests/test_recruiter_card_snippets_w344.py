"""Wave 344 — recruiter card snippet copyability + footnote arithmetic."""
import importlib.util, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "snip_w344", ROOT / "scripts/check_recruiter_card_snippets.py")
snip = importlib.util.module_from_spec(spec)
sys.modules["snip_w344"] = snip
spec.loader.exec_module(snip)

GOOD_HTML = "<pre>python3 run_all_benchmarks.py --summary\npytest -q &amp;&amp; pytest -q matcher-bench/tests</pre>"
GOOD = {
    "commands": ["python3 run_all_benchmarks.py --summary",
                 "pytest -q && pytest -q matcher-bench/tests"],
    "expect": ["SUMMARY: 5 not-reproducible · 14 reproduced", "498 passed"],
    "footnote": {"tests_collected": 6076, "matcher_bench_collected": 5},
    "pinned_subset": {"passed": 498},
}


def test_good_fixture_clean():
    assert snip.check_snippets(GOOD_HTML, json.loads(json.dumps(GOOD))) == []


def test_entity_and_prompt_rejected():
    bad = json.loads(json.dumps(GOOD))
    bad["commands"][1] = "$ pytest -q &amp;&amp; pytest -q matcher-bench/tests"
    issues = snip.check_snippets(GOOD_HTML, bad)
    assert any("prompt" in i for i in issues)
    assert any("entity" in i for i in issues)


def test_missing_from_html_and_bad_prefix():
    bad = json.loads(json.dumps(GOOD))
    bad["commands"][0] = "python run_all_benchmarks.py --summary"
    issues = snip.check_snippets(GOOD_HTML, bad)
    assert any("verbatim" in i for i in issues)
    assert any("python3/pytest" in i for i in issues)


def test_arithmetic_and_duplicate_expect():
    bad = json.loads(json.dumps(GOOD))
    bad["pinned_subset"]["passed"] = 99999
    bad["expect"][1] = bad["expect"][0]
    issues = snip.check_snippets(GOOD_HTML, bad)
    assert any("exceeds" in i for i in issues)
    assert any("duplicate" in i for i in issues)


def test_main_on_real_card(tmp_path):
    (tmp_path / "site").mkdir()
    import shutil
    shutil.copy(ROOT / "site/recruiter-benchmark-card.html", tmp_path / "site/recruiter-benchmark-card.html")
    shutil.copy(ROOT / "site/recruiter-benchmark-card.json", tmp_path / "site/recruiter-benchmark-card.json")
    assert snip.main(["--root", str(tmp_path)]) == 0
