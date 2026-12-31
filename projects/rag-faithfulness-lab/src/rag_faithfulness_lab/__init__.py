"""rag-faithfulness-lab — offline RAG citation-faithfulness analyzer.

Synthetic grounded corpus, hand-labeled claim fixtures, deterministic
citation-support judging, and a confusion-matrix chart. Zero credentials,
zero network, zero clock: every artifact re-renders byte-identically.

Methodology lineage (live-search verified 2026-12-21):
  - RAG triad (context relevance / faithfulness / answer relevance):
    https://customgpt.ai/rag-evaluation-metrics/
  - Faithfulness + citation accuracy as the measurable core:
    https://futureagi.com/blog/rag-evaluation-metrics-2025/
  - Deterministic offline evaluators + NLI-style faithfulness scoring:
    https://github.com/neeraj1909/xai-rag
  - Recall/precision/faithfulness/citation-accuracy contract framing:
    https://www.digitalapplied.com/blog/rag-system-metrics-recall-precision-faithfulness-2026
"""

__version__ = "0.1.0"

from rag_faithfulness_lab.analyzer import (  # noqa: F401
    analyze_profile,
    parse_claims,
    support_ratio,
)
from rag_faithfulness_lab.corpus import CASES, CORPUS, sentence  # noqa: F401
from rag_faithfulness_lab.report import render_report, render_svg, write_results  # noqa: F401
