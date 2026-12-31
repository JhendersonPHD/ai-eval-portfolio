import importlib.util, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "hubvoice", ROOT / "scripts/check_hub_exec_voice_w1024.py")
hub = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(hub)

GOOD = ('<section class="exec-summary"><h2>In 15 seconds</h2>'
        '<p><strong>Bottom line:</strong> 36 case studies, re-runnable offline. '
        'See the Audit Me in 90 Seconds panel.</p></section>')


def _fixture(tmp_path, html=GOOD, css="main table:not(.tw table) @media (max-width:640px) "
                                        "@media (min-width:641px) and (max-width:900px) div:has(> table)"):
    (tmp_path / "site").mkdir(parents=True)
    (tmp_path / "site/index.html").write_text(html)
    (tmp_path / "site/proof-matrix.html").write_text(html)
    (tmp_path / "site/style.css").write_text(css)
    return tmp_path


def test_real_hub_pages_clean():
    assert hub.check(ROOT) == []


def test_audit_me_brand_not_pronoun(tmp_path):
    assert hub.check(_fixture(tmp_path)) == []


def test_real_pronoun_flagged(tmp_path):
    bad = GOOD.replace("re-runnable offline", "we re-run it offline")
    assert any("first-person pronoun 'we'" in i for i in hub.check_file(_fixture(tmp_path, bad) / "site/index.html"))


def test_jargon_and_missing_bottom_line_flagged(tmp_path):
    bad = GOOD.replace("Bottom line:", "Summary:").replace("re-runnable offline",
                                                           "leverage re-runnable offline")
    issues = hub.check_file(_fixture(tmp_path, bad) / "site/index.html")
    assert any("Bottom line" in i for i in issues) and any("jargon 'leverage'" in i for i in issues)


def test_css_rules_pinned(tmp_path):
    assert hub.check_css(_fixture(tmp_path, css="body{}"))


def test_cli_rc0_real():
    r = subprocess.run([sys.executable,
                        str(ROOT / "scripts/check_hub_exec_voice_w1024.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "OK hub exec voice + table scroll" in r.stdout
