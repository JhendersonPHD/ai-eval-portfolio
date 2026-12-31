import importlib.util, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "roster", ROOT / "scripts/check_benchmark_card_mit_roster_w1020.py")
roster = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(roster)


def _fixture(tmp_path, prose="Two", lis=None, scripts=("a_gate.py", "b_gate.py")):
    if lis is None:
        lis = "".join(
            f'<li><code>python3 site/oss-tools/{s} --demo</code> — demo prints <code>x=1</code>.</li>'
            for s in scripts)
    (tmp_path / "site/oss-tools").mkdir(parents=True)
    for s in scripts:
        (tmp_path / "site/oss-tools" / s).write_text("# stub\n")
        (tmp_path / "site/oss-tools" / f"test_{Path(s).stem}_w1.py").write_text("# t\n")
    html = (f'<section aria-label="MIT OSS tool proof"><p>{prose} MIT-licensed CLIs '
            f'back the claims:</p><ul>{lis}</ul>'
            f'<p>All {prose.lower()} are MIT-licensed.</p></section>')
    (tmp_path / "site/recruiter-benchmark-card.html").write_text(html)
    return tmp_path


def test_real_card_roster_clean():
    assert roster.check(ROOT) == []


def test_good_fixture_clean(tmp_path):
    assert roster.check(_fixture(tmp_path)) == []


def test_prose_count_mismatch_flagged(tmp_path):
    issues = roster.check(_fixture(tmp_path, prose="Three"))
    assert any("prose count word 3 != 2" in i for i in issues)


def test_duplicate_script_flagged(tmp_path):
    issues = roster.check(_fixture(tmp_path, scripts=("a_gate.py", "a_gate.py")))
    assert any("duplicate proof scripts" in i for i in issues)


def test_missing_sibling_test_flagged(tmp_path):
    root = _fixture(tmp_path)
    (root / "site/oss-tools/test_b_gate_w1.py").unlink()
    assert any("test_b_gate_*.py" in i for i in roster.check(root))


def test_cli_rc0_real():
    r = subprocess.run([sys.executable,
                        str(ROOT / "scripts/check_benchmark_card_mit_roster_w1020.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "OK benchmark-card MIT roster" in r.stdout
