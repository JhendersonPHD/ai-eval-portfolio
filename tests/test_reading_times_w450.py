"""Wave 450: docs/READING-TIMES.md — word-count & read-time table.

Production generator: scripts/build_reading_times.py, reusing
check_case_study_word_budget.py (W252) at 238 wpm. Tests pin the badge
floor, corpus discovery, and that every committed row matches a fresh
recompute (no hand-edited numbers).
"""

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SITE = REPO / "site"
DOC = REPO / "docs" / "READING-TIMES.md"

_spec = importlib.util.spec_from_file_location(
    "build_reading_times", REPO / "scripts" / "build_reading_times.py"
)
gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen)

BANNED = ["consulting", "sow", "glassthorn", "l2", "probate", "cwu"]


def _page(tmp_path, name, body, cs_nav=False):
    d = tmp_path / "site"
    d.mkdir(parents=True, exist_ok=True)
    nav = '<header class="nav cs-nav"></header>' if cs_nav else ""
    (d / name).write_text(
        f"<html><body>{nav}<main>{body}</main></body></html>", encoding="utf-8"
    )
    return d


def test_badge_is_avg_band_with_minimum_one():
    assert gen.badge_minutes(0) == 1
    assert gen.badge_minutes(1) == 1
    assert gen.badge_minutes(14) == 14


def test_corpus_discovery_is_cs_nav_plus_case_studies_dir(tmp_path):
    site = _page(tmp_path, "plain.html", "<p>hello world</p>")
    _page(tmp_path, "cs.html", "<p>hello world</p>", cs_nav=True)
    sub = site / "case-studies"
    sub.mkdir(exist_ok=True)
    (sub / "deep.html").write_text("<main><p>deep</p></main>", encoding="utf-8")
    found = {p.relative_to(site).as_posix() for p in gen.discover_corpus(site)}
    assert found == {"cs.html", "case-studies/deep.html"}


def test_build_rows_counts_prose_not_chrome(tmp_path):
    site = _page(
        tmp_path, "cs.html",
        "<p>" + " ".join(["word"] * 238) + "</p>", cs_nav=True,
    )
    rows = gen.build_rows(site)
    assert len(rows) == 1
    assert rows[0]["prose_words"] == 238
    assert rows[0]["avg_min"] == 1  # 238 / 238 wpm, half-up
    assert rows[0]["badge"] == "1 min read"


def test_committed_doc_matches_fresh_recompute():
    rows = gen.build_rows(SITE)
    assert DOC.read_text(encoding="utf-8") == gen.render_doc(rows)
    assert rows, "corpus must not be empty"
    for r in rows:
        assert r["badge"] == f"{max(1, r['avg_min'])} min read"
        assert r["scan_min"] >= r["avg_min"]  # slower scan rate, >= minutes


def test_doc_is_single_h1_and_clean_copy():
    text = DOC.read_text(encoding="utf-8")
    assert text.count("\n# ") == 0 and text.startswith("# Case-Study Reading Times")
    assert len(re.findall(r"^# ", text, re.M)) == 1
    assert "238 wpm" in text and "Brysbaert" in text
    prose = re.sub(r"`[^`]*`", "", text).lower()  # filenames may contain 'fleet'
    for term in BANNED:
        assert not re.search(rf"\b{term}\b", prose), term


def test_generator_check_cli_passes():
    result = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "build_reading_times.py"), "--check"],
        capture_output=True, text=True, cwd=REPO,
    )
    assert result.returncode == 0, result.stdout + result.stderr
