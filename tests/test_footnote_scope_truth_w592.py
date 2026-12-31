"""W592: footnote scope-truth gate tests.

The W997 defect class is a *mislabelled scope*, not a stale number: the bare
ROOTDIR collect was stamped under the "in tests/" label on all five card
pages. These fixtures reproduce that exact shape with injected numbers (no
pytest run), so the gate's discriminating power is tested directly: a stamp
that is truthful-but-rootdir must fail, an identical value under a rootdir
label must pass, and staleness must fail within grace.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import pytest  # noqa: E402

from check_footnote_scope_truth_w592 import (GRACE, PAGES, audit, main,  # noqa: E402
                                             stamps)

LINE = ("<p>Boundary: 498 is the pinned offline-check subset only; bare "
        "collection counts more ({n} in tests/ + 5 in matcher-bench/tests, "
        "measured 2026-12-31) = {t} total</p>\n")


def build(root, n, total=None):
    """Write the five card pages with census stamp `n`."""
    total = n + 5 if total is None else total
    for rel in PAGES:
        p = Path(root) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(LINE.format(n=f"{n:,}", t=f"{total:,}"), encoding="utf-8")


def test_arithmetic_tautology_passes(tmp_path):
    """A stamp equal to its own components with no live data = label check only."""
    build(tmp_path, 6809)
    assert audit(str(tmp_path)) == []
    assert main(["--root", str(tmp_path)]) == 0


def test_total_must_equal_components(tmp_path):
    build(tmp_path, 6809, total=6815)
    issues = audit(str(tmp_path))
    assert issues and all("!= 6809+5=6814" in i for i in issues)


def test_rootdir_figure_under_tests_label_fails(tmp_path):
    """THE W997 DEFECT: 24,507 is the bare rootdir collect, labelled "in tests/"."""
    build(tmp_path, 24507)
    issues = audit(str(tmp_path), live_tests=6809, live_root=24507)
    assert len(issues) == 2 * len(PAGES)  # stale-high + mislabel per page
    joined = "\n".join(issues)
    assert "BARE ROOTDIR collect" in joined
    assert "scope mislabel (W997 defect class)" in joined
    assert "stale-high" in joined


def test_rootdir_figure_under_rootdir_label_passes(tmp_path):
    """Same value, honest label: not "in tests/" -> no rule fires."""
    for rel in PAGES:
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("<p>bare rootdir collect 24,507 tests (not tests/)</p>",
                     encoding="utf-8")
    issues = audit(str(tmp_path), live_tests=6809, live_root=24507)
    assert all("no 'N in tests/" in i for i in issues)  # missing-census only


def test_stale_low_beyond_grace_fails(tmp_path):
    build(tmp_path, 6809 - GRACE - 1)
    issues = audit(str(tmp_path), live_tests=6809, live_root=24507)
    assert issues and all("stale-low" in i for i in issues)


def test_within_grace_passes(tmp_path):
    build(tmp_path, 6809 - GRACE)
    assert audit(str(tmp_path), live_tests=6809, live_root=24507) == []


def test_missing_page_is_error(tmp_path):
    build(tmp_path, 6809)
    (tmp_path / PAGES[0]).unlink()
    issues = audit(str(tmp_path))
    assert issues == [f"missing page {PAGES[0]}"]


def test_main_exit_codes(tmp_path):
    build(tmp_path, 24507)
    assert main(["--root", str(tmp_path)]) == 0          # label check alone
    build(tmp_path, 6809)
    assert main(["--root", str(tmp_path), "--matcher", "5"]) == 0


def test_stamps_shape(tmp_path):
    build(tmp_path, 6809)
    rows = stamps(str(tmp_path))
    assert len(rows) == len(PAGES)
    assert all(r[1:] == (6809, 5, False) for r in rows)


def test_live_repo_footnotes_are_scope_truthful():
    """Committed pages must match the live tests-scope census — no W997 residue."""
    root = Path(__file__).resolve().parent.parent
    text = (root / PAGES[0]).read_text(encoding="utf-8")
    m = re.search(r"([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests", text)
    assert m, "card page lost its census stamp"
    n = int(m.group(1).replace(",", ""))
    body = "\n".join((root / p).read_text(encoding="utf-8") for p in PAGES)
    assert n < 10000, f"stamp {n} is the W997 rootdir figure, not tests-scope"
    assert "24,507" not in body and "24,512" not in body
    assert audit(str(root)) == []
