import importlib.util, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "verdicts", ROOT / "scripts/check_benchmark_card_mit_verdicts_w1022.py")
verdicts = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(verdicts)

GOOD_LIS = "".join([
    '<li><code>python3 site/oss-tools/a_gate.py --demo</code> — demo prints '
    '<code>score=0.52</code> (below the 0.6 floor).</li>',
    '<li><code>python3 site/oss-tools/b_gate.py --demo</code> — demo prints '
    '<code>AUROC 0.875</code> (above the 0.8 floor).</li>',
    '<li><code>python3 site/oss-tools/c_gate.py --demo</code> — demo prints '
    '<code>chi2=4.2667 p=0.0389</code> (significant at alpha 0.05).</li>',
    '<li><code>python3 site/oss-tools/d_gate.py --demo</code> — demo prints '
    '<code>chi2=1.0 p=0.3173</code> (not significant at alpha 0.05).</li>',
    '<li><code>python3 site/oss-tools/e_gate.py --demo</code> — demo prints '
    '<code>ECE=0.08</code> (above the 0.05 ceiling).</li>',
    '<li><code>python3 site/oss-tools/f_gate.py --demo</code> — demo prints '
    '<code>Brier 0.025</code> (below the 0.25 ceiling).</li>',
    '<li><code>python3 site/oss-tools/g_gate.py --demo</code> — demo prints '
    '<code>pass@3=0.3542</code> (below the 0.5 floor).</li>',
    '<li><code>python3 site/oss-tools/h_gate.py --demo</code> — demo prints '
    '<code>F1=0.7755</code> (below the 0.8 floor).</li>',
    '<li><code>python3 site/oss-tools/i_gate.py --demo</code> — demo prints '
    '<code>Log-loss 0.1643</code> (below the 0.6931 ceiling).</li>',
])


def _fixture(tmp_path, lis=GOOD_LIS):
    (tmp_path / "site").mkdir(parents=True)
    html = (f'<section aria-label="MIT OSS tool proof"><ul>{lis}</ul></section>')
    (tmp_path / "site/recruiter-benchmark-card.html").write_text(html)
    return tmp_path


def test_real_card_verdicts_clean():
    assert verdicts.check(ROOT) == []


def test_good_fixture_clean(tmp_path):
    assert verdicts.check(_fixture(tmp_path)) == []


def test_below_claim_wrong_direction_flagged(tmp_path):
    bad = GOOD_LIS.replace("score=0.52", "score=0.72")
    assert any("below the 0.6" in i for i in verdicts.check(_fixture(tmp_path, bad)))


def test_significant_claim_wrong_flagged(tmp_path):
    bad = GOOD_LIS.replace("p=0.0389", "p=0.3173")
    assert any("significant at alpha 0.05" in i for i in verdicts.check(_fixture(tmp_path, bad)))


def test_not_significant_claim_wrong_flagged(tmp_path):
    bad = GOOD_LIS.replace("chi2=1.0 p=0.3173", "chi2=9.0 p=0.0027")
    assert any("not significant" in i for i in verdicts.check(_fixture(tmp_path, bad)))


def test_cli_rc0_real():
    r = subprocess.run([sys.executable,
                        str(ROOT / "scripts/check_benchmark_card_mit_verdicts_w1022.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "OK benchmark-card MIT verdicts" in r.stdout
