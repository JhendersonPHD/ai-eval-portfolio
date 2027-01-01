import importlib.util, json, subprocess, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKS = ROOT.parent / "content-packs"
if not (PACKS / "verify_kappa_social_pack.py").is_file():
    pytest.skip("requires sibling l3-portfolio/content-packs (standalone CI checkout)", allow_module_level=True)
SPEC = importlib.util.spec_from_file_location(
    "ksp", PACKS / "verify_kappa_social_pack.py")
ksp = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(ksp)
DEMO = {"kappa": 0.5238, "observed_agreement": 0.8, "expected_agreement": 0.58}


def test_real_pack_clean():
    assert ksp.check((PACKS / "kappa-lab-social-pack.md").read_text(), DEMO) == []


def test_x_post_over_limit_flagged():
    text = (PACKS / "kappa-lab-social-pack.md").read_text()
    assert ksp.check(text.replace("Two LLM judges agree 80% of the time.",
                                  "x" * 300), DEMO)


def test_kappa_drift_flagged():
    text = (PACKS / "kappa-lab-social-pack.md").read_text()
    assert ksp.check(text, {**DEMO, "kappa": 0.9})


def test_cli_rc0():
    r = subprocess.run([sys.executable, str(PACKS / "verify_kappa_social_pack.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "OK kappa social pack" in r.stdout
