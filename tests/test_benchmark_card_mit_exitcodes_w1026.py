import importlib.util, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "exitcodes", ROOT / "scripts/check_benchmark_card_mit_exitcodes_w1026.py")
ec = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(ec)


def test_expected_rc_verdicts():
    assert ec.expected_rc("<li>demo prints <code>kappa=0.5238</code> (below the 0.6 floor).</li>") == 1
    assert ec.expected_rc("<li>demo prints <code>AUROC 0.875</code> (above the 0.8 floor).</li>") == 0
    assert ec.expected_rc("<li>demo prints <code>ECE=0.08</code> (above the 0.05 ceiling).</li>") == 1
    assert ec.expected_rc("<li>demo prints <code>Brier 0.025</code> (below the 0.25 ceiling).</li>") == 0
    assert ec.expected_rc("<li>demo prints <code>chi2=4.2667 p=0.0389</code> (significant at alpha 0.05).</li>") == 0
    assert ec.expected_rc("<li>demo prints <code>chi2=1.0 p=0.3173</code> (not significant at alpha 0.05).</li>") == 1
    assert ec.expected_rc("<li>demo prints <code>fetch: p90=4500.0ms OVER</code>.</li>") == 1
    assert ec.expected_rc("<li>demo prints <code>Wilson CI [0.7149, 0.9166]</code> for 42/50.</li>") == 0


def test_real_card_exit_codes():
    assert ec.check(ROOT) == []


def test_cli_rc0_real():
    r = subprocess.run([sys.executable,
                        str(ROOT / "scripts/check_benchmark_card_mit_exitcodes_w1026.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "OK benchmark-card MIT exit codes" in r.stdout
