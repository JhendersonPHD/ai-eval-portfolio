import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = list((ROOT / "site").glob("*.html")) + list((ROOT / "site" / "case-studies").glob("*.html"))


def _mains():
    out = []
    for p in PAGES:
        t = p.read_text(encoding="utf-8", errors="ignore")
        if '<main id="main"' in t:
            out.append((p, t))
    return out


def test_all_mains_have_static_tabindex():
    mains = _mains()
    assert len(mains) >= 50, len(mains)
    bad = [str(p.relative_to(ROOT)) for p, t in mains if '<main id="main" tabindex="-1"' not in t]
    assert bad == [], bad


def test_skip_link_pages_have_focusable_main():
    for p, t in _mains():
        if 'class="skip-link" href="#main"' in t:
            assert '<main id="main" tabindex="-1"' in t, p.name


def test_heading_and_exec_checkers_still_clean():
    for script in ("check_heading_outline.py", "check_exec_summary_sentences.py"):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / script)],
                           capture_output=True, text=True)
        assert r.returncode == 0, f"{script}: {r.stdout} {r.stderr}"
