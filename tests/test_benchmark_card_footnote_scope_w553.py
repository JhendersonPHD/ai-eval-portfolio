"""Wave 553: the benchmark-card footnote discloses the *scope* of its counts.

The card's second command is `pytest -q && pytest -q matcher-bench/tests`.
Run from the repository root, the bare `pytest -q` leg also collects the
root-level and experiment suites, so it prints a much larger number than the
"5,5xx in tests/ + 5 in matcher-bench/tests" the footnote discloses. The
footnote now states that scope explicitly so the copied snippet and the
metric cannot contradict each other.

These pins keep that disclosure (a) on every pinned footnote, (b) identical
across pages, (c) free of any absolute unscoped count that would drift, and
(d) clean of LAN / host / secret paths under the L2-L3 air-gap rule.
"""
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent

PAGES = {
    "site/index.html": 1,
    "site/proof-matrix.html": 1,
    "site/recruiter-pack.html": 2,
    "site/eval-reproduction-guide.html": 1,
}
CLAUSE_RE = re.compile(
    r"(?<=\(script lives in \.\./build/\)\.)"
    r" All counts above are scoped to the tests/ suite "
    r"\(plus matcher-bench/tests\); the second command's bare "
    r"<code>pytest -q</code>, run unscoped from the repository root, also "
    r"collects root-level and experiment suites, so it prints a larger "
    r"number than the counts disclosed here\.(?=</p>)"
)
GROUPED = re.compile(r"\d{1,3},\d{3}")


def text(p):
    return (REPO / p).read_text(encoding="utf-8")


def clauses(p):
    return CLAUSE_RE.findall(text(p))


def test_clause_on_every_pinned_footnote():
    for p, expected in PAGES.items():
        assert len(clauses(p)) == expected, (p, len(clauses(p)))


def test_clause_is_worded_identically_across_pages():
    seen = {clauses(p)[0] for p in PAGES}
    assert len(seen) == 1, "the scope clause drifted between pages"


def test_clause_carries_no_absolute_unscoped_count():
    # A hard-coded root-collection number goes stale the moment a sibling
    # adds a suite; the clause must stay qualitative.
    for p in PAGES:
        for clause in clauses(p):
            assert not GROUPED.search(clause), (p, clause)


def test_clause_scope_token_matches_the_stamp():
    # The clause claims the counts are tests/-scoped; that token must be the
    # same scope the updater stamps into the footnote (FOOT_RE requires
    # "N in tests/ + M in matcher-bench/tests").
    for p in PAGES:
        assert any(" tests/ suite" in c for c in clauses(p)), p
        assert re.search(r"\d[\d,]* in tests/ \+ \d+ in matcher-bench/tests",
                         text(p)), p


def test_clause_leaks_no_lan_host_or_path():
    banned = ("/home/", "/mnt/", ".ts.net", "192.168.", "op://", "ZWork")
    for p in PAGES:
        for clause in clauses(p):
            for b in banned:
                assert b not in clause, (p, b, clause[:60])
