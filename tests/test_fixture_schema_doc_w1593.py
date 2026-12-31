"""Wave 1593: docs/FIXTURE-SCHEMA.md matches the live fixture inventory.

Feature-named tests: they re-measure tools/*_example.json and check
the doc's counts, archetype field tables, and conventions — so the doc
drifts only when a test is updated deliberately.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "FIXTURE-SCHEMA.md"
TEXT = DOC.read_text(encoding="utf-8")
EXAMPLES = sorted((ROOT / "tools").glob("*_example.json"))


def _parsed():
    return [json.loads(p.read_text(encoding="utf-8")) for p in EXAMPLES]


def test_doc_exists_and_inventory_counts_are_live():
    assert DOC.exists()
    assert len(EXAMPLES) == 104, f"fixture count changed: {len(EXAMPLES)}"
    parsed = _parsed()
    assert all(isinstance(d, (dict, list)) for d in parsed)
    assert sum(1 for d in parsed if isinstance(d, dict)) == 103
    assert sum(1 for d in parsed if isinstance(d, list)) == 1
    with_schema = sum(1 for d in parsed if isinstance(d, dict) and "schema" in d)
    assert with_schema == 41
    assert "104" in TEXT and "41" in TEXT


def test_all_schema_values_follow_l3_portfolio_pattern():
    for d in _parsed():
        if "schema" in d:
            assert re.match(r"^l3-portfolio/[a-z0-9-]+/v\d+$", d["schema"]), d["schema"]
    assert "l3-portfolio/<kebab-slug>/v<digit>" in TEXT


def test_four_archetypes_documented_with_real_example_files():
    for name in (
        "benchmark-matrix-example.json",
        "benchmark_regression_example.json",
        "agent_trajectory_timeline_example.json",
        "agent_eval_pareto_frontier_example.json",
    ):
        assert name in TEXT, f"archetype example missing from doc: {name}"
    for field in ("runs[]", "directions", "steps[]", "configs[]", "pass_rate"):
        assert field in TEXT, f"field missing from doc: {field}"


def test_doc_states_synthetic_and_tool_local_status_rules():
    assert "Synthetic only" in TEXT
    assert "status` is tool-local" in TEXT
    assert "pass` / `warn` / `fail`" in TEXT
