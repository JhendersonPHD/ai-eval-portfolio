"""Tests for check_read_time_parity_w584 (Wave 584 badge-vs-measured parity gate)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS))
import check_read_time_parity_w584 as gate  # noqa: E402
import showcase_read_time_gen_cli as gen  # noqa: E402

CLI = str(SCRIPTS / "check_read_time_parity_w584.py")


def words(n: int) -> str:
    return " ".join(f"w{i}" for i in range(n))


# --- badge parsing -----------------------------------------------------------

def test_badge_absent_is_none_state():
    assert gate.parse_badge("just some prose here")["state"] == "none"


def test_badge_canonical_parsed():
    b = gate.parse_badge(f"<!-- reading-time: 4 min | words: {780} -->\nbody")
    assert b == {"state": "ok", "minutes": 4.0, "words": 780}


def test_badge_malformed_when_words_half_missing():
    b = gate.parse_badge("<!-- reading-time: 3 min -->\nbody")
    assert b["state"] == "malformed"


# --- measured-count law (reuses gen, never re-derived) -----------------------

def test_measured_word_count_matches_gen():
    text = f"<!-- reading-time: 3 min | words: 600 -->\n\n{words(600)}"
    assert gen.count_words(text) == 600
def test_minutes_floor_and_ceil():
    assert gen.reading_minutes(0, 200) == 0
    assert gen.reading_minutes(1, 200) == 1
    assert gen.reading_minutes(400, 200) == 2
    assert gen.reading_minutes(401, 200) == 3


# --- audit_text decisions ----------------------------------------------------

def test_matching_badge_clean(tmp_path: Path):
    text = f"<!-- reading-time: 3 min | words: 550 -->\n{words(550)}"
    rep = gate.audit_text(text)
    assert rep["findings"] == []
    assert rep["computed_minutes"] == 3


def test_stale_word_count_flagged(tmp_path: Path):
    # badge says 999 words; file actually has 550 -> word count drift only.
    text = f"<!-- reading-time: 3 min | words: 999 -->\n{words(550)}"
    laws = [f["law"] for f in gate.audit_text(text)["findings"]]
    assert "E1_badge_words_stale" in laws
    assert "E2_badge_minutes_stale" not in laws


def test_stale_minutes_flagged():
    # words agree (550 -> 3 min) but badge claims 9 min -> minute drift only.
    text = f"<!-- reading-time: 9 min | words: 550 -->\n{words(550)}"
    laws = [f["law"] for f in gate.audit_text(text)["findings"]]
    assert "E2_badge_minutes_stale" in laws
    assert "E1_badge_words_stale" not in laws


def test_self_contradictory_badge_flags_both():
    text = f"<!-- reading-time: 9 min | words: 999 -->\n{words(550)}"
    laws = [f["law"] for f in gate.audit_text(text)["findings"]]
    assert {"E1_badge_words_stale", "E2_badge_minutes_stale"} <= set(laws)


def test_malformed_badge_flagged():
    text = f"<!-- reading-time: 3 min -->\n{words(550)}"
    laws = [f["law"] for f in gate.audit_text(text)["findings"]]
    assert "E3_badge_malformed" in laws


def test_missing_badge_is_advisory_not_error():
    rep = gate.audit_text(words(550))
    assert rep["findings"] == []
    assert [a["law"] for a in rep["advisories"]] == ["A1_missing_badge"]


def test_no_prose_advisory():
    rep = gate.audit_text("   \n<!-- comment -->  ")
    assert rep["computed_words"] == 0
    assert [a["law"] for a in rep["advisories"]] == ["A2_no_prose"]


def test_frontmatter_disagreement_flagged():
    text = f"---\ntitle: x\nword_count: 99999\nreading_time_minutes: 42\n---\n\n{words(550)}"
    laws = [f["law"] for f in gate.audit_text(text)["findings"]]
    assert "E4_frontmatter_disagrees" in laws
    assert laws.count("E4_frontmatter_disagrees") == 2


# --- file-level / strict mode ------------------------------------------------

def test_strict_missing_promotes_to_error():
    f = REPO / "case-studies" / "safety-eval-pipeline.md"
    rep = gate.audit_file(str(f), strict_missing=True)
    assert any(x["law"] == "E5_missing_badge_strict" for x in rep["findings"])


def test_guarded_path_raises(tmp_path: Path):
    try:
        gate.audit_file("/home/jonathon/ZWork/x.md")
        assert False, "guard should reject ZWork"
    except (gen.InputError, gate.InputError):
        pass


# --- CLI wiring --------------------------------------------------------------

def test_cli_json_reports_live_corpus():
    r = subprocess.run([sys.executable, CLI, "--json"], cwd=REPO,
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    assert d["schema"] == "l3-portfolio/read-time-parity-w584/v1"
    assert d["wpm"] == 200
    assert d["total_errors"] == 0  # live corpus is badge-free but consistent


# --- LIVE PIN: the shipped corpus must stay parity-clean ---------------------

def test_live_corpus_zero_errors_zero_badges():
    files = sorted((REPO / "case-studies").glob("*.md"))
    assert len(files) >= 33
    reports = [gate.audit_file(str(f)) for f in files]
    # No file currently carries a badge -> all clean, all advisory.
    assert all(r["badge"]["state"] == "none" for r in reports)
    assert sum(r["errors"] for r in reports) == 0
    # Prose totals track the gen convention exactly (word law parity).
    total_words = sum(r["computed_words"] for r in reports)
    assert total_words == sum(
        gen.count_words(f.read_text(encoding="utf-8")) for f in files)


def test_cli_exit_1_on_drift(tmp_path: Path):
    bad = tmp_path / "bad.md"
    # 600 words measures 3 min; badge claims 7 min / 1400 words -> both laws.
    bad.write_text(f"<!-- reading-time: 7 min | words: 1400 -->\n{words(600)}",
                   encoding="utf-8")
    r = subprocess.run([sys.executable, CLI, str(bad)], cwd=REPO,
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 1
    assert "E2_badge_minutes_stale" in r.stdout
    assert "E1_badge_words_stale" in r.stdout
