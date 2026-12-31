"""rag-injection-fuzz — benign vs poisoned RAG chunk fuzz evaluation.

Scaffold a corpus of benign and poisoned retrieval chunks, run a 4-stage
detector-sensitivity sweep (exact -> casefold -> norm -> loose), and report
recall vs benign false-positive-rate Pareto in a zero-CDN HTML report with
highlighted trigger spans.

Zero dependencies (stdlib only). Deterministic: same JSON in, same report out.
"""

from __future__ import annotations

__version__ = "0.1.0"
MARKER = "RAG-INJECTION-FUZZ/1.0-w438"
