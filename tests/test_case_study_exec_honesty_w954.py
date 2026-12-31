"""W954: Evidence must be measured, Boundary must be scoped."""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_case_study_exec_honesty_w954 import check_page  # noqa: E402


def _page(evidence, boundary):
    return (f'<section class="exec-summary"><p><strong>Evidence:</strong> {evidence}</p>'
            f'<p><strong>Boundary:</strong> {boundary}</p></section>')


def test_real_site_clean():
    for p in sorted((ROOT / "site" / "case-studies").glob("*.html")):
        assert check_page(p.read_text()) == [], p.name


def test_good_pair_passes():
    assert check_page(_page("Latency drops to 144 ms (16.7x faster).",
                            "One operator fleet — not a synthetic demo.")) == []


def test_evidence_without_number_flagged():
    assert any("no measured number" in i for i in check_page(
        _page("Latency improves dramatically in practice.", "One lab fleet — not cloud.")))


def test_boundary_without_limit_flagged():
    assert any("no limit marker" in i for i in check_page(
        _page("Latency drops to 144 ms.", "Measured across production workloads.")))


def test_missing_paragraphs_flagged():
    assert check_page('<section class="exec-summary"><p>Bottom line: x</p></section>') == \
        ["no Evidence paragraph", "no Boundary paragraph"]


def test_cli_rc_zero():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_case_study_exec_honesty_w954.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count("OK  ") == 6
