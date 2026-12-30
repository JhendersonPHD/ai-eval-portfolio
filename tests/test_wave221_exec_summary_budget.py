"""Wave 221 — exec-summary word budget: every case-study exec-summary
<=300 words, ends with Next: links, strict L2/L3 air-gap."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASE_PAGES = ["adversarial-guardrail-rag-eval.html",
              "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
              "citation-entailment-pareto.html", "coding-rl-verifiable-rewards-eval.html",
              "jepa-world-model-latent-prediction-eval.html",
              "pass-at-k-confidence-bands.html", "test-time-compute-memory-eval.html",
              "test-time-compute-verifier-eval.html"]


def _exec(page: str) -> str:
    m = re.search(r'<section[^>]*class="exec-summary".*?</section>',
                  (ROOT / "site" / page).read_text(encoding="utf-8"), re.S)
    assert m, page
    return m.group(0)


def test_exec_summaries_within_300_word_budget():
    for page in CASE_PAGES:
        words = len(re.sub(r"<[^>]+>", " ", _exec(page)).split())
        assert words <= 300, (page, words)


def test_exec_summaries_end_with_next_and_air_gap():
    for page in CASE_PAGES:
        block = _exec(page)
        assert "<strong>Next:</strong>" in block, page
        assert "GlassThorn" not in block and "192.168" not in block, page
