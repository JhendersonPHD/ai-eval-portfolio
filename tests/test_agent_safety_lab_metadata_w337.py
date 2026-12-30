"""Wave 337 — every Safety Lab section has provenance, source, clean title."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = (ROOT / "site/agent-safety-lab-data.js").read_text(encoding="utf-8")
DATA = json.loads(RAW[RAW.index("{"):RAW.rindex("};") + 1])
SECTIONS = [k for k, v in DATA.items() if isinstance(v, dict)]


def test_all_sections_have_provenance_and_source():
    assert len(SECTIONS) == 8, SECTIONS
    for k in SECTIONS:
        assert DATA[k]["provenance"] == "synthetic", k
        assert DATA[k]["source"].startswith("runs/"), k


def test_all_sections_have_clean_title():
    for k in SECTIONS:
        title = DATA[k].get("title", "")
        assert title, f"{k} missing title"
        assert "<" not in title and ">" not in title, f"{k} title has HTML: {title}"
        assert title == title.strip() and len(title) > 3, k


def test_no_leaks_or_placeholders():
    assert "GlassThorn" not in RAW and "192.168" not in RAW
    assert "TODO" not in RAW and "TBD" not in RAW


def test_js_parses():
    r = subprocess.run(["node", "--check", "site/agent-safety-lab-data.js"],
                       cwd=ROOT, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
