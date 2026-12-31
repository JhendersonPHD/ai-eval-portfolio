"""Wave 1556: exec-summary links on walkthrough pages.

Walkthroughs have no nav-links block; the exec link sits directly after
</header>, immediately before the exec-summary section it targets.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = [
    "site/agent-zombie-trace-walkthrough.html",
    "site/cua-ruler-bench-walkthrough.html",
    "site/h3-video-eval-walkthrough.html",
    "site/jepa-occlusion-probe-walkthrough.html",
    "site/judge-drift-check-walkthrough.html",
    "site/mcp-firewall-scan-walkthrough.html",
    "site/rag-injection-fuzz-walkthrough.html",
]


def test_walkthrough_exec_link_before_summary():
    for rel in PAGES:
        text = (ROOT / rel).read_text(errors="ignore")
        assert 'id="exec-summary"' in text, rel
        assert text.count('href="#exec-summary"') == 1, rel
        assert text.index('href="#exec-summary"') < text.index('id="exec-summary"'), rel
        assert text.index('</header>') < text.index('href="#exec-summary"'), rel
