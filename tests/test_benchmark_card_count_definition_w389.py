"""W389: one collect definition for the recruiter benchmark-card footnote.

Three consumers derive the `N in tests/ + M in matcher-bench/tests`
footnote: w821's live-count test, w1352's live-count test, and
ops/update_benchmark_counts.py (the only sanctioned way to bump cards).
Until W389, w1352 passed `--ignore tests/test_benchmark_card_live_count_w1352.py`
to its collect: it measured 5,297 while the cards, w821 and the updater
demanded the bare 5,298 that a recruiter literally reproduces with the
card's own `pytest -q` command. No footnote value could satisfy both tests
at once -> whack-a-mole bumps (a644d0f; 571c352 whose message says 5,297
while its content ships 5,298). These pins make that class of drift
impossible to reintroduce: parse-driven, no multi-minute subprocesses.
"""
import datetime
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PAGES = ("index.html", "proof-matrix.html", "recruiter-pack.html",
         "eval-reproduction-guide.html")
COUNT_RE = re.compile(r"(\d[\d,]*) in tests/ \+ (\d+) in matcher-bench/tests, measured (\d{4}-\d{2}-\d{2})")

CONSUMERS = [
    ROOT / "tests" / "test_benchmark_card_live_count_w821.py",
    ROOT / "tests" / "test_benchmark_card_live_count_w1352.py",
    ROOT / "ops" / "update_benchmark_counts.py",
]


def _collect_calls(src):
    """Every pytest --collect-only invocation in a consumer's source."""
    return re.findall(r"subprocess\.run\(\[.*?\]\)", src, re.S)


def test_no_consumer_self_excludes_from_the_live_collect():
    # `--ignore` of a sibling live-count test reintroduces the two-number
    # split: footnote != what the card's own `pytest -q` prints.
    for path in CONSUMERS:
        src = path.read_text(encoding="utf-8")
        for call in _collect_calls(src):
            assert "--ignore" not in call, path.name


def test_every_collect_is_the_bare_recruiter_reproducible_form():
    for path in CONSUMERS:
        src = path.read_text(encoding="utf-8")
        for call in _collect_calls(src):
            assert '"--collect-only", "-q"' in call.replace("'", '"'), path.name
            extras = re.findall(r'"--(?!collect-only|q\b)[\w-]+"', call)
            assert not extras, (path.name, extras)


def test_card_footnotes_are_uniform_across_all_pages():
    seen = set()
    for name in PAGES:
        text = (SITE / name).read_text(encoding="utf-8")
        found = set(COUNT_RE.findall(text))
        assert len(found) == 1, (name, found)
        seen |= found
    assert len(seen) == 1, seen  # all four pages carry one number, one date


def test_measured_date_is_recent_not_pinned_literal():
    # A literal date pin survives sibling UTC-vs-PST writes for exactly one
    # day, then joins the whack-a-mole. The real guarantee is freshness: the
    # measured date must parse and be within 7 days of the reviewer's today.
    # A literal date pin survives sibling UTC-vs-PST writes for exactly one
    # day, then joins the whack-a-mole (host: PST 12-29, UTC 12-30 — both
    # appear in cards written by different lanes). The real guarantee is
    # freshness: the measured date parses and sits inside [-1, +7] days of
    # the reviewer's today (the +1 tolerance is the UTC-vs-local skew).
    for name in PAGES:
        text = (SITE / name).read_text(encoding="utf-8")
        d = COUNT_RE.search(text).group(3)
        measured = datetime.date.fromisoformat(d)
        skew = (datetime.date.today() - measured).days
        assert -1 <= skew <= 7, (name, d, skew)

def test_updater_sync_only_touches_the_numbers():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "w389_updater", ROOT / "ops" / "update_benchmark_counts.py")
    assert spec and spec.loader
    up = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(up)
    sample = ("Footnote: bare pytest -q collects more (5,298 in tests/ + 5 in "
              "matcher-bench/tests, measured 2026-12-29) &mdash; re-run the 3 commands")
    out = up.sync_text(sample, "6,001", "9")
    assert out == ("Footnote: bare pytest -q collects more (6,001 in tests/ + 9 in "
                   "matcher-bench/tests, measured 2026-12-29) &mdash; re-run the 3 commands")
    assert up.sync_text(sample, "5,298", "5") == sample  # idempotent
