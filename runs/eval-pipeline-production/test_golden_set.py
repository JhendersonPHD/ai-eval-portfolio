"""Deterministic tests for the golden set (no network, no image files).

MEASURED 2026-11-30: the golden set is the artifact the market's own 2026
"applied evals engineer" blueprint hires on ("a golden set of 50-200 labeled
cases wired into CI, with the pass threshold derived from measured variance").
It was built and then invisible -- the word "golden" appeared in ZERO files
across site/, case-studies/ and runs/. These tests make sure it cannot quietly
drift back: the set must stay countable, self-consistent with its manifest, and
independently labelled.

Run:  python3 -m pytest runs/eval-pipeline-production/test_golden_set.py -q
"""

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import build_golden_set as bgs  # noqa: E402


def _rows():
    rows, manifest, labels, results = bgs.build()
    return rows, manifest, labels, results


def test_golden_set_file_exists_and_is_not_empty():
    """The artifact must exist. Before 2026-11-30 it was named 'corpus_manifest'."""
    assert bgs.OUT.exists(), "golden_set.jsonl is missing - run build_golden_set.py"
    assert bgs.OUT.stat().st_size > 0


def test_every_line_is_valid_json_with_the_required_fields():
    """A reader must be able to do one-liners over this file."""
    required = {
        "id", "class", "expected_verdict", "framing", "sha256",
        "arcface_cos_to_reference", "label_independent_of_judge",
    }
    rows = [json.loads(line) for line in bgs.OUT.read_text().splitlines() if line.strip()]
    assert rows, "the golden set is empty"
    for r in rows:
        assert required <= set(r), f"{r.get('id')} is missing {required - set(r)}"


def test_ids_and_sha256s_are_unique():
    """A golden set with a duplicate case is a set with a bug in it."""
    rows = [json.loads(line) for line in bgs.OUT.read_text().splitlines() if line.strip()]
    assert len({r["id"] for r in rows}) == len(rows)
    assert len({r["sha256"] for r in rows}) == len(rows)


def test_the_set_agrees_with_the_corpus_manifest():
    """The golden set is a VIEW of the manifest. If they drift, the set lies."""
    rows, manifest, labels, results = _rows()
    assert len(rows) == manifest["n_items"]
    assert [r["id"] for r in rows] == [i["id"] for i in manifest["items"]]
    by_id = {i["id"]: i for i in manifest["items"]}
    for r in rows:
        assert r["sha256"] == by_id[r["id"]]["sha256"]
        assert r["class"] == by_id[r["id"]]["class"]


def test_the_labels_are_independent_of_the_judge():
    """THE property that makes it a golden set rather than the judge's own opinion."""
    rows, manifest, labels, results = _rows()
    assert labels["independent_of_judge"] is True
    assert all(r["label_independent_of_judge"] is True for r in rows)


def test_the_set_is_negative_enriched():
    """A gate that has only ever seen positives is unmeasured. So is a set that
    has only ever seen positives. There must be real negatives in here."""
    rows, manifest, labels, results = _rows()
    classes = [r["class"] for r in rows]
    assert classes.count("negative") >= 10, "the negative class is too small to audit a gate"
    assert classes.count("positive") >= 10
    assert classes.count("null_control") >= 1, "there must be a null control"


def test_the_class_separation_has_no_overlap():
    """Same-person vs different-person cosine must not overlap, or the labels
    are not separable and the whole check is noise."""
    rows, manifest, labels, results = _rows()
    assert labels["overlap"] is False
    assert labels["separation_margin"] > 0
    assert labels["same_min"] > labels["different_max"]


def test_every_case_carries_an_expected_verdict():
    """A golden set exists to be RUN. A case without an expected verdict cannot
    be scored, so it cannot be a gate."""
    rows, manifest, labels, results = _rows()
    for r in rows:
        assert r["expected_verdict"] in {"accept", "reject", "reference"}


def test_the_builder_is_deterministic(tmp_path: Path):
    """Rebuilding must produce byte-identical output, or the artifact's
    sha256s cannot be cited."""
    first = bgs.OUT.read_bytes()
    rows, _, _, _ = bgs.build()
    out = tmp_path / "golden_set.jsonl"
    with out.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    assert out.read_bytes() == first, "the rebuild is not byte-identical"


def test_the_committed_file_matches_a_fresh_build(tmp_path: Path):
    """The committed golden_set.jsonl must equal what the builder produces now."""
    rows, _, _, _ = bgs.build()
    out = tmp_path / "golden_set.jsonl"
    with out.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    assert out.read_text() == bgs.OUT.read_text(), (
        "the committed golden set is stale - re-run build_golden_set.py")


def test_the_case_study_names_the_golden_set():
    """MEASURED 2026-11-30: 'golden' appeared in ZERO published files. That is
    the discoverability bug this whole change exists to fix - so it is a test."""
    repo = HERE.parent.parent
    for rel in ("case-studies/eval-pipeline-production.md",
                "runs/eval-pipeline-production/README.md"):
        text = (repo / rel).read_text().lower()
        assert "golden set" in text, f"{rel} does not name the golden set"
