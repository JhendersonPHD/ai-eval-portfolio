"""Wave 393 (mm2): the alignment gate must be able to check the footnote
count against the LIVE collect, not just across cards.

Rationale (measured 2026-12-29): the stamped collect-count rotted
5,325 -> 5,362 -> 5,365 inside one day of sibling test-adding waves, while
check_benchmark_card.py's cross-page comparison stayed green the whole time —
cross-page agreement does not imply the number reproduces. A recruiter who
runs `pytest -q` against a stale stamp loses trust in every other number on
the card. w1352 already does the live assertion as a suite test; this wires
the same guarantee into the stand-alone gate (opt-in --live, because the
collection runs cost ~25s).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_benchmark_card as gate

CARD = """<main><section id="audit-90s">
<pre>python3 run_all_benchmarks.py --summary</pre>
<pre>pytest -q &amp;&amp; pytest -q matcher-bench/tests</pre>
<button data-copy-cmd="python3 run_all_benchmarks.py --summary">c1</button>
<button data-copy-cmd="pytest -q &amp;&amp; pytest -q matcher-bench/tests">c2</button>
<button data-copy-cmd="python3 run_all_benchmarks.py --summary&#10;pytest -q &amp;&amp; pytest -q matcher-bench/tests">all</button>
<p>Expect: <code>SUMMARY: 3 not-reproducible &middot; 14 reproduced</code></p>
<p><code>498 passed (0 failed, 0 network calls)</code></p>
<p>Footnote: 498 is the pinned offline-check subset verified 2026-12-30; bare pytest -q collects ({count} in tests/ + 5 in matcher-bench/tests, measured 2026-12-30).</p>
</section></main>"""


def _root(tmp_path, counts):
    # check_commands() pins the real repo layout (root + ../build). Build it
    # one level below tmp_path: pytest shares tmp_path.parent across tests, so
    # a build/ stub there would poison test_wave247's missing-path assertion.
    root = tmp_path / "ai-eval-portfolio"
    root.mkdir(parents=True, exist_ok=True)
    (root / "run_all_benchmarks.py").write_text("# stub\n", encoding="utf-8")
    build = tmp_path / "build"
    build.mkdir(parents=True, exist_ok=True)
    (build / "preflight_publish_audit.py").write_text("# stub\n", encoding="utf-8")
    for page, count in zip(gate.PAGES, counts):
        p = root / page
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(CARD.format(count=count), encoding="utf-8")
    return root

def test_template_card_is_otherwise_clean():
    issues = gate.check_page(CARD.format(count="5,365"))[0]
    assert issues == [], issues


def test_live_flag_absent_keeps_fast_path_green(tmp_path):
    res = gate.check_root(_root(tmp_path, ["5,365"] * 4))
    assert all(not v for v in res.values())


def test_matching_live_count_passes(tmp_path):
    res = gate.check_root(_root(tmp_path, ["5,365"] * 4), live=(5365, 5))
    assert all(not v for v in res.values())


def test_stale_live_count_flagged_on_every_page(tmp_path):
    # The exact W393 failure: cards agree with each other but not the tree.
    res = gate.check_root(_root(tmp_path, ["5,362"] * 4), live=(5365, 5))
    for page in gate.PAGES:
        assert any("is stale" in i and "5,365" in i for i in res[page]), page


def test_thousands_comma_format_compared_correctly(tmp_path):
    res = gate.check_root(_root(tmp_path, ["5,365"] * 4), live=(5365, 5))
    assert all(not v for v in res.values())
    res = gate.check_root(_root(tmp_path, ["5365"] * 4), live=(5365, 5))  # unpinned format
    assert any("is stale" in i for v in res.values() for i in v)


def test_matcher_count_participates(tmp_path):
    res = gate.check_root(_root(tmp_path, ["5,365"] * 4), live=(5365, 6))
    assert any("is stale" in i for v in res.values() for i in v)


def test_live_error_message_is_a_recruiter_command(tmp_path):
    res = gate.check_root(_root(tmp_path, ["5,000"] * 4), live=(5365, 5))
    msg = next(i for v in res.values() for i in v if "is stale" in i)
    assert "in tests/ + 5 in matcher-bench/tests" in msg  # reproducible phrasing


def test_cli_live_flag_drives_main(monkeypatch, tmp_path, capsys):
    root = _root(tmp_path, ["5,362"] * 4)
    monkeypatch.setattr(gate, "live_counts", lambda r: (5365, 5))
    assert gate.main(["--root", str(root), "--live"]) == 1
    assert "is stale" in capsys.readouterr().out


def test_cli_without_live_flag_skips_collection(monkeypatch, tmp_path):
    # --live is opt-in: the default gate path must stay fast (no ~25s collect),
    # so the live helper must not even be called.
    root = _root(tmp_path, ["5,362"] * 4)
    def boom(r):
        raise AssertionError("collection must not run without --live")
    monkeypatch.setattr(gate, "live_counts", boom)
    assert gate.main(["--root", str(root)]) == 0
