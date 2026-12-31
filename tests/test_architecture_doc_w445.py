"""Wave 445: ARCHITECTURE.md Mermaid dataflow doc.

Single h1, clean h1->h2 outline, one mermaid flowchart covering
CLI gates -> JSON outputs -> pytest pins -> interactive labs, every
linked path real, no TODOs, no raw LAN IPs.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DOC = REPO / "docs" / "ARCHITECTURE.md"
TEXT = DOC.read_text(encoding="utf-8")
LINES = TEXT.splitlines()


def test_single_h1_clean_outline():
    assert len(LINES) <= 200, f"doc is {len(LINES)} lines"
    assert len(re.findall(r"^# ", TEXT, re.M)) == 1
    assert TEXT.startswith("# Architecture")
    levels = [len(m.group(1)) for m in re.finditer(r"^(#+) ", TEXT, re.M)]
    assert levels and levels[0] == 1
    assert all(level <= 2 for level in levels), levels
    assert all(b <= a + 1 for a, b in zip(levels, levels[1:])), levels


def test_mermaid_dataflow_covers_cli_json_labs():
    blocks = re.findall(r"```mermaid\n(.*?)```", TEXT, re.S)
    assert len(blocks) == 1, f"expected one mermaid block, found {len(blocks)}"
    diagram = blocks[0]
    assert "flowchart LR" in diagram
    for node in ("wilson_ci_gate.py", "--json", "pytest", "agent-eval-forensics-lab",
                 "llm-serving-roofline-lab", "eval-tier-cards", "mlflow-20827"):
        assert node in diagram, node
    assert diagram.count("-->") >= 10, "dataflow needs >= 10 edges"


def test_grounded_facts_and_linked_paths_exist():
    for fact in ("498 passed", "14/14", "8/8", "0/8", "1.4", "4.2",
                 "allow_nan=False", "18 *_gate.py"):
        assert fact in TEXT, fact
    for target in re.findall(r"\]\(([^)]+)\)", TEXT):
        if target.startswith("http") or target.startswith("#"):
            continue
        assert (DOC.parent / target).resolve().exists(), target
    assert "TODO" not in TEXT and "FIXME" not in TEXT
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", TEXT)
