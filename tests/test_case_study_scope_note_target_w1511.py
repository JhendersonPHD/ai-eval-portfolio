"""W1511: every case-study repro-scope note names the file its copy command reads.

The 6 scope notes were uniform boilerplate: they disclaimed re-running the
measurement but never said which artifact the copyable command actually
opens/greps. A recruiter pasting the command could not tell what it proves.
Each note now names its target file, and the command still hits it.
"""
import html as htmllib
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CS = ROOT / "site" / "case-studies"


def _pages():
    return sorted(CS.glob("*.html"))


def _scope_note(h):
    m = re.search(r'<p class="cs-repro-scope"[^>]*>(.*?)</p>', h, re.S)
    assert m, "no cs-repro-scope note"
    return htmllib.unescape(re.sub(r"<[^>]+>", "", m.group(1)))


def _cmd(h):
    m = re.search(r'data-copy-cmd="([^"]+)"', h)
    assert m, "no data-copy-cmd"
    return htmllib.unescape(m.group(1))


def test_scope_note_names_command_target():
    assert len(_pages()) == 6
    for page in _pages():
        h = page.read_text(encoding="utf-8")
        note, cmd = _scope_note(h), _cmd(h)
        # target file: open('...') for python -c, last token for grep
        target = re.search(r"open\('([^']+)'\)", cmd)
        target = target.group(1) if target else cmd.split()[-1]
        assert target in note, (page.name, target)
        assert "not a re-run" in note, page.name


def test_copy_command_still_hits_its_target():
    for page in _pages():
        cmd = _cmd(page.read_text(encoding="utf-8"))
        r = subprocess.run(cmd, shell=True, cwd=ROOT,
                           capture_output=True, text=True, timeout=30)
        assert r.returncode == 0 and r.stdout.strip(), (page.name, cmd, r.stderr)
