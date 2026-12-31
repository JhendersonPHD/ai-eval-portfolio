"""Wave 212 — every exec-summary ends with a Next: action; case-study pages link out."""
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

def test_case_study_exec_summaries_have_next_links():
    for page in CASE_PAGES:
        block = _exec(page)
        assert "<strong>Next:</strong>" in block, page
        assert 'href="eval-reproduction-guide.html"' in block, page
        assert 'href="proof-matrix.html"' in block, page
        assert "GlassThorn" not in block and "192.168" not in block, page

def test_reproduction_guide_exec_summary_points_to_proof_matrix():
    block = _exec("eval-reproduction-guide.html")
    assert "<strong>Next:</strong>" in block
    assert 'href="proof-matrix.html"' in block
    assert 'href="eval-reproduction-guide.html"' not in block  # no self-link
