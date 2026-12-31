"""W562: live collect-census gate tests. Fast: no real pytest runs."""
import importlib.util, json, subprocess, sys, tempfile, types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "check_collect_census_live", ROOT / "scripts" / "check_collect_census_live.py")
m = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(m)

PAGE_NAMES = [p.split("/")[-1] for p in m.PAGES]


def _page(t, sep="&mdash;"):
    return (f"Footnote: 498 is the pinned offline-check subset verified 2026-12-30; "
            f"collects more ({t:,} in tests/ + 5 in matcher-bench/tests, "
            f"measured 2026-12-30) {sep} re-run the 3 commands")


def _tree(stamps=None, json_fn=None):
    """Fresh fixture tree: pages stamped 5,850+5; JSON footnote follows the
    card page stamp unless json_fn overrides it."""
    root = Path(tempfile.mkdtemp(prefix="w562census-"))
    site = root / "site"; site.mkdir(parents=True, exist_ok=True)
    stamps = stamps or {}
    for name in PAGE_NAMES:
        (site / name).write_text(_page(stamps.get(name, 5850)), encoding="utf-8")
    if json_fn is None:
        json_fn = {"tests_collected": stamps.get(PAGE_NAMES[0], 5850),
                   "matcher_bench_collected": 5}
    (site / "recruiter-benchmark-card.json").write_text(
        json.dumps({"schema_version": 1, "footnote": json_fn}), encoding="utf-8")
    return root


def test_parse_stamps_comma_tolerant_and_multi():
    assert m.parse_stamps(_page(5850)) == {(5850, 5)}
    text = _page(5850) + "\n" + _page(5900)
    assert m.parse_stamps(text) == {(5850, 5), (5900, 5)}


def test_live_census_via_fake_runner():
    def runner(cmd, cwd):
        n = 5850 if cmd[-1] == "tests" else 5
        return types.SimpleNamespace(returncode=0,
                                     stdout=f"{n} tests collected in 4.2s", stderr="")
    assert m.live_census(ROOT, runner=runner) == (5850, 5)


def test_live_census_measurement_failure_raises():
    def runner(cmd, cwd):
        return types.SimpleNamespace(returncode=2, stdout="", stderr="boom")
    try:
        m.live_census(ROOT, runner=runner); assert False, "expected RuntimeError"
    except RuntimeError as exc:
        assert "collect" in str(exc)


def test_fresh_tree_no_issues():
    issues, keys = m.audit(_tree(), live=(5860, 5))
    assert issues == [] and list(keys) == [(5850, 5)]


def test_stale_low_beyond_grace_flagged():
    issues, _ = m.audit(_tree(stamps={PAGE_NAMES[0]: 5000}), live=(5850, 5), grace=120)
    assert any("not fresh" in i for i in issues)
    assert any("disagree" in i for i in issues)


def test_within_grace_passes_and_stale_high_flagged():
    ok, _ = m.audit(_tree(stamps={n: 5750 for n in PAGE_NAMES}), live=(5850, 5))
    assert ok == []
    bad, _ = m.audit(_tree(stamps={n: 5900 for n in PAGE_NAMES}), live=(5850, 5))
    assert any("not fresh" in i for i in bad)  # inflated stamp is never honest


def test_json_census_drift_detected():
    issues, _ = m.audit(_tree(json_fn={}))
    assert any("footnote census keys missing" in i for i in issues)
    issues2, _ = m.audit(_tree(json_fn={"tests_collected": 5801, "matcher_bench_collected": 5}))
    assert any("disagree" in i for i in issues2)  # the exact W562-found bug


def test_missing_page_and_missing_census():
    root = _tree()
    (root / "site" / PAGE_NAMES[0]).unlink()
    issues, _ = m.audit(root)
    assert any("MISSING" in i for i in issues)
    (root / "site" / PAGE_NAMES[1]).write_text("no census here", encoding="utf-8")
    issues, _ = m.audit(root)
    assert any("no collect census stamped" in i for i in issues)


def test_real_repo_agrees_without_live():
    issues, keys = m.audit(ROOT)
    assert issues == [] and len(keys) == 1


def test_cli_exit_codes():
    good = _tree()
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_collect_census_live.py"),
                        "--root", str(good)], capture_output=True, text=True)
    assert r.returncode == 0 and "CENSUS_FRESH" in r.stdout
    (good / "site" / PAGE_NAMES[0]).write_text("no census", encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_collect_census_live.py"),
                        "--root", str(good), "--json"], capture_output=True, text=True)
    assert r.returncode == 1 and "no collect census stamped" in r.stdout
