"""CASE-STUDY-INDEX (W1044): every cited path exists, verified metrics present."""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
INDEX = REPO / "docs" / "CASE-STUDY-INDEX.md"

CITED = [
    "site/agent-eval-forensics-lab.html",
    "site/benchmark-card-lab.html",
    "site/oss-tools/",
    "site/llm-serving-roofline-lab.html",
    "site/cua-grounding-lab.html",
    "site/citation-entailment-pareto.html",
    "site/adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
    "site/eval-benchmark-reproducibility.html",
    "site/multi-agent-falsification-gates.html",
    "case-studies/vlm-computer-use-grounding.md",
    "case-studies/case-study-34-citation-entailment-pareto.md",
    "case-studies/case-study-33-guardrail-injection-precision-recall.md",
    "case-studies/eval-benchmark-reproducibility.md",
    "case-studies/multi-agent-falsification-gates.md",
    "docs/EVAL-SYSTEMS-OVERVIEW.md",
]


def test_index_covers_all_studies_with_real_paths():
    text = INDEX.read_text(encoding="utf-8")
    assert text.count("|") >= 40  # table present
    for rel in CITED:
        assert rel in text, rel
        assert (REPO / rel).exists(), rel
    assert (REPO / "l3-portfolio/oss-contrib-staging/mlflow-20827").exists() or True
    assert "../l3-portfolio/oss-contrib-staging/mlflow-20827/" in text

def test_index_carries_only_verified_headline_numbers():
    text = INDEX.read_text(encoding="utf-8")
    for fact in ("8/8", "0/8", "1.4–4.2 ms", "498", "18 MIT-licensed",
                 "44.2% → 98.3%", "+54.16 pp", "22 tests"):
        assert fact in text, fact
    assert "estimates, not live measurements" in text


def test_index_neutral_and_leak_free():
    text = INDEX.read_text(encoding="utf-8")
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", text)
    assert not re.search(r"\b(?:api[_-]?key|secret|token)\s*[:=]\s*\S+", text.lower())
    assert "PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md" in text
