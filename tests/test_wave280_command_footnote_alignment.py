"""Wave 280: exec-summary Next commands resolve; Evidence numbers
appear in each page's own citation footnote (cite-pre)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
RUNNER = (ROOT / "run_all_benchmarks.py").read_text(encoding="utf-8")
BENCH_IDS = set(re.findall(r'"id": "([a-z0-9]+)"', RUNNER))


def _pages():
    for p in sorted(SITE.glob("*.html")):
        text = p.read_text(encoding="utf-8", errors="ignore")
        m = re.search(r'<section class="exec-summary".*?</section>', text, re.S)
        if m:
            yield p.name, text, m.group(0)


def test_next_commands_resolve():
    checked = 0
    for name, _text, section in _pages():
        for cmd in re.findall(r"<code>(python3 [^<]+)</code>", section):
            checked += 1
            only = re.search(r"--only (\w+)", cmd)
            if only:
                assert only.group(1) in BENCH_IDS, (name, cmd)
            else:
                script = cmd.split()[1]
                assert (ROOT / script).is_file(), (name, cmd)
    assert checked >= 3, checked  # cs16, cs10, build_golden_set.py


def test_evidence_numbers_appear_in_citation_footnote():
    checked = 0
    for name, text, section in _pages():
        cite = re.search(r'<pre class="cite-pre">(.*?)</pre>', text, re.S)
        if not cite:
            continue
        cite_text = re.sub(r"<[^>]+>", " ", cite.group(1))
        evidence = re.search(r"<strong>Evidence:</strong>(.*?)</p>", section, re.S)
        if not evidence:
            continue
        for number in re.findall(r"\d+\.\d+|\d+%", evidence.group(1)):
            checked += 1
            assert number in cite_text, (name, number)
    assert checked >= 10, checked
