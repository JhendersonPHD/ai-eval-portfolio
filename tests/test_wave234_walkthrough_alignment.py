"""Wave 234 — walkthrough pages: --fixture flags exist in CLIs, provenance
footnote (re-verified date + receipt) present on every walkthrough/simulator."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = sorted((ROOT / "site").glob("*-walkthrough.html")) + sorted(
    (ROOT / "site").glob("*-simulator.html"))


def _cli_source(tool: str) -> str:
    src = ""
    for py in (ROOT / "site" / "oss-tools" / tool).glob("src/*/*.py"):
        src += py.read_text(encoding="utf-8", errors="ignore")
    return src


def test_fixture_flags_exist_in_clis():
    bad = []
    for p in PAGES:
        text = p.read_text() if False else p.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"([a-z0-9-]+) --fixture[^\n<]*", text):
            tool, cmd = m.group(1), m.group(0)
            src = _cli_source(tool)
            if not src:
                continue
            for f in set(re.findall(r"--[a-z-]+", cmd)):
                if f not in src:
                    bad.append((p.name, cmd[:80], f))
    assert not bad, bad


def test_every_walkthrough_has_provenance_footnote():
    bad = [p.name for p in PAGES
           if not re.search(r'class="(?:wt-prov|kvs-prov)"[^>]*>Provenance:.*?re-verified \d{4}-\d{2}-\d{2}',
                            p.read_text(encoding="utf-8", errors="ignore"), re.S)]
    assert not bad, bad
