import json, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_benchmark_card_mit_proof_w1012 as chk

ROOT = Path(__file__).resolve().parents[1]


def test_live_card_mit_proof_aligned():
    assert chk.check(ROOT) == []


def test_claims_parsing():
    html = ('<section aria-label="MIT OSS tool proof">'
            '<li><code>python3 site/oss-tools/x.py --demo</code> — prints '
            '<code>kappa=0.5</code> and <code>n=1</code>.</li></section>')
    assert chk._claims(chk._section(html)) == [
        ("python3 site/oss-tools/x.py --demo", ["kappa=0.5", "n=1"])]


def test_missing_section_is_issue(tmp_path):
    (tmp_path / "site").mkdir()
    (tmp_path / "site/recruiter-benchmark-card.html").write_text("<html></html>")
    assert chk.check(tmp_path) == ["MIT OSS tool proof section missing"]


def test_json_keys_recursive():
    assert chk._json_keys({"a": [{"task_id": 1, "b": 2}]}) == {"a", "task_id", "b"}


def test_cli_rc_zero():
    r = subprocess.run([sys.executable, "scripts/check_benchmark_card_mit_proof_w1012.py"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0 and "OK benchmark-card MIT proof" in r.stdout
