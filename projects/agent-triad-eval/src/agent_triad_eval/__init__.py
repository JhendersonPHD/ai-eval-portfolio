"""agent-triad-eval — a flagship, fully offline agent-evaluation suite.

Three axes, because "LLM agent performance" is not a single evaluation
target (arXiv 2602.03238):

1. ``completion`` — multi-step task completion graded against checkable
   criteria (tool trace, payload fields, answer text).
2. ``faithfulness`` — answer-claim grounding on a 1-5 hallucination scale
   (methodology: arXiv 2410.12222), with a per-case hallucination-rate
   census.
3. ``tool_reliability`` — MCP-style tool-call reliability: tool selection,
   schema validity, argument precision/recall, and a breakage-mode census
   ("tool calling is where agents break").

Rule-based judges only: no LLM calls, no network, no credentials. Every
number is reproducible from the committed fixtures. Deterministic by
contract: ``results.json`` carries no timestamps, so runs diff cleanly and
``report`` re-renders a byte-identical HTML page.
"""

SUITE_NAME = "agent-triad-eval"
SUITE_VERSION = "1.0.0"

AXES: tuple[str, ...] = ("completion", "faithfulness", "tool_reliability")

AXIS_DESCRIPTIONS: dict[str, str] = {
    "completion": "multi-step task completion graded against checkable criteria "
    "(tool trace + payload fields + answer text)",
    "faithfulness": "answer-claim grounding on a 1-5 hallucination scale, with a "
    "hallucination-rate census (unsupported / contradicted claims)",
    "tool_reliability": "MCP-style tool-call reliability: selection, schema "
    "validity, argument precision/recall, and a breakage-mode census",
}

__version__ = SUITE_VERSION
