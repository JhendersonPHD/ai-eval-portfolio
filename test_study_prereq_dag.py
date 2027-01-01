import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from study_prereq_dag import (  # noqa: E402
    DagError, build_graph, find_cycle, is_valid_order, prerequisite_chain,
    reading_levels, render_reading_plan, topological_order, validate_study,
)

STUDIES = [
    {"id": "rag-basics", "title": "RAG Basics"},
    {"id": "eval-harness", "prerequisites": ["rag-basics"]},
    {"id": "judge-calibration", "prerequisites": ["eval-harness"]},
    {"id": "prompt-injection", "prerequisites": ["rag-basics"]},
]


def test_topological_order_and_levels():
    assert topological_order(STUDIES) == [
        "rag-basics", "eval-harness", "prompt-injection", "judge-calibration"]
    assert reading_levels(STUDIES) == [
        ["rag-basics"], ["eval-harness", "prompt-injection"],
        ["judge-calibration"]]
    assert is_valid_order(topological_order(STUDIES), STUDIES)
    assert not is_valid_order(["judge-calibration", "rag-basics",
                               "eval-harness", "prompt-injection"], STUDIES)
    assert not is_valid_order(["rag-basics"], STUDIES)


def test_prerequisite_chain_transitive():
    assert prerequisite_chain("judge-calibration", STUDIES) == [
        "rag-basics", "eval-harness"]
    assert prerequisite_chain("rag-basics", STUDIES) == []
    with pytest.raises(DagError):
        prerequisite_chain("missing", STUDIES)


def test_cycle_detection():
    cyclic = [{"id": "a", "prerequisites": ["c"]},
              {"id": "b", "prerequisites": ["a"]},
              {"id": "c", "prerequisites": ["b"]}]
    assert find_cycle(cyclic) == ["a", "b", "c", "a"] or find_cycle(cyclic)[0] == "a"
    with pytest.raises(DagError, match="cycle"):
        topological_order(cyclic)
    with pytest.raises(DagError, match="cycle"):
        reading_levels(cyclic)
    assert find_cycle(STUDIES) is None


def test_validation_errors():
    assert validate_study({"id": "x", "requires": ["y", "y"]}) == {
        "id": "x", "prerequisites": ["y"]}
    for bad in ([], [{"id": "Bad ID"}], [{"id": "x", "prerequisites": ["x"]}],
                [{"id": "x"}, {"id": "x"}], [{"id": "x", "prerequisites": ["ghost"]}],
                [{"id": "GlassThorn"}], [{"id": "x", "title": "L2 notes"}],
                [{"id": "x", "prerequisites": "y"}]):
        with pytest.raises(DagError):
            build_graph(bad)


def test_render_reading_plan():
    out = render_reading_plan(STUDIES)
    assert out.startswith("# Case-study reading plan\n")
    assert "## Read first" in out and "## Level 1" in out
    assert "- rag-basics — RAG Basics" in out
    assert out.index("rag-basics") < out.index("judge-calibration")
