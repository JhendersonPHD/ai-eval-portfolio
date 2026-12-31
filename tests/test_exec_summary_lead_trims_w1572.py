"""Wave 1572 (et1): the 6 exec-summary leads trimmed to <= 200 chars.

check_exec_summary_leads flagged these six pages (208-243 chars) after
W1570; each lead now states the conclusion first with its evidence,
no restated second sentence. The site-wide checker must stay green.
"""
import html, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRIMMED = [
    "dom-action-replay-validator.html",
    "eval-benchmark-reproducibility.html",
    "golden-set-construction.html",
    "grounding-pareto-frontier.html",
    "judge-prompt-variant-matrix.html",
    "test-time-compute-memory-eval.html",
]


def _lead(name):
    t = (ROOT / "site" / name).read_text(errors="ignore")
    block = re.search(r'class="exec-summary".*?</section>', t, re.S).group(0)
    first = re.search(r'<p[^>]*>(.*?)</p>', block, re.S).group(1)
    return html.unescape(re.sub(r"<[^>]+>", "", first)).strip()


def test_trimmed_leads_under_200_and_evidenced():
    for name in TRIMMED:
        lead = _lead(name)
        assert lead.startswith("Bottom line:"), name
        assert len(lead) <= 200, (name, len(lead))
        assert re.search(r"\d", lead), name  # evidence number survived the trim


def test_site_wide_lead_checker_green():
    r = subprocess.run([sys.executable, "scripts/check_exec_summary_leads.py"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
