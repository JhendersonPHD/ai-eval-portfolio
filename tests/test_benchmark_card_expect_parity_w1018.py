import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_benchmark_card_expect_parity_w1018 as chk

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "site/recruiter-benchmark-card.json").read_text())
HTML = (ROOT / "site/recruiter-benchmark-card.html").read_text()


def _fixture(tmp_path, html, data):
    (tmp_path / "site").mkdir(parents=True)
    (tmp_path / "site/recruiter-benchmark-card.html").write_text(html)
    (tmp_path / "site/recruiter-benchmark-card.json").write_text(json.dumps(data))
    return tmp_path


def test_real_card_parity_no_live():
    assert chk.check(ROOT, live=False) == []


def test_expect_codes_extracted():
    assert chk._expect_codes(HTML) == DATA["expect"]


def test_command_block_extracted():
    assert chk._command_block(HTML) == DATA["commands"]


def test_expect_drift_flagged(tmp_path):
    bad = dict(DATA, expect=["SUMMARY: 9 not-reproducible · 0 reproduced",
                             DATA["expect"][1], DATA["expect"][2]])
    _fixture(tmp_path, HTML, bad)
    assert any("Expect codes" in i for i in chk.check(tmp_path, live=False))


def test_command_drift_flagged(tmp_path):
    bad = dict(DATA, commands=["python3 other.py", DATA["commands"][1], DATA["commands"][2]])
    _fixture(tmp_path, HTML, bad)
    assert any("command block" in i for i in chk.check(tmp_path, live=False))
