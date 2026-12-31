"""Wave 1555: exec-summary nav links extended beyond case-studies.

The 11 non-case-study pages that share the standard nav-links block and
carry id="exec-summary" must link to it exactly once. Pages without the
standard nav (walkthroughs, index, proof-matrix, recruiter pages) are
out of scope here.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = [
    "site/coordinate-ruler-perceptual-gate.html",
    "site/eval-benchmark-reproducibility.html",
    "site/eval-pipeline-production.html",
    "site/eval-reproduction-guide.html",
    "site/golden-set-construction.html",
    "site/judge-inter-run-consistency.html",
    "site/judge-prompt-variant-comparison.html",
    "site/judge-prompt-variant-matrix.html",
    "site/meta-mcp-tool-discovery-firewall.html",
    "site/multi-agent-falsification-gates.html",
    "site/multimodal-judge-comparison.html",
]


def test_exec_nav_link_present_and_targeted():
    for rel in PAGES:
        text = (ROOT / rel).read_text(errors="ignore")
        assert 'id="exec-summary"' in text, rel
        assert text.count('href="#exec-summary"') == 1, rel
        assert 'class="nav-links"' in text, rel
