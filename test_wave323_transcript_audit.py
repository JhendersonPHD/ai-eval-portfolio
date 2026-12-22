"""W323 — unit tests for scripts/transcript_audit.py.

Five laws, 9 tests:
  L1 fail-closed: unreadable/malformed manifest and empty manifests -> exit 2
  L2 keyword density + filler rate exact on a hand-checked fixture
  L3 slot-fit math + tolerance + slot_overrun finding
  L4 markdown report shape (header row, per-entry sections, verdicts)
  L5 determinism + --json payload schema (byte-identical re-runs)

All paths via tmp_path fixtures; the repo fixtures are dogfooded only.
"""
import importlib.util
import io
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
SCRIPT = REPO / "scripts" / "transcript_audit.py"

_spec = importlib.util.spec_from_file_location("transcript_audit", SCRIPT)
ta = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ta)


def _manifest(tmp_path, entries):
    m = tmp_path / "manifest.json"
    m.write_text(json.dumps({"schema": "x/v1", "entries": entries}),
                 encoding="utf-8")
    return m


def _entry(tmp_path, slug="s", text=None, vtt=None, targets=(), slot_s=30):
    if vtt is not None:
        src = tmp_path / (slug + ".vtt")
        src.write_text(vtt, encoding="utf-8")
    else:
        src = tmp_path / (slug + ".txt")
        src.write_text(text, encoding="utf-8")
    return {"slug": slug, "title": slug, "source": str(src),
            "target_keywords": list(targets), "slot_s": slot_s}


def _main_json(argv):
    """Run main() capturing stdout; return (rc, payload-dict-or-None)."""
    buf = io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    try:
        rc = ta.main(argv)
    finally:
        sys.stdout = old
    out = buf.getvalue()
    try:
        return rc, json.loads(out)
    except json.JSONDecodeError:
        return rc, None


# ---- L1: fail-closed inputs ------------------------------------------------

def test_missing_manifest_exits_2(tmp_path):
    assert ta.main([str(tmp_path / "nope.json")]) == 2


def test_empty_manifest_exits_2(tmp_path):
    assert ta.main([str(_manifest(tmp_path, []))]) == 2


def test_malformed_manifest_exits_2(tmp_path):
    m = tmp_path / "bad.json"
    m.write_text("{not json", encoding="utf-8")
    assert ta.main([str(m)]) == 2


# ---- L2: exact keyword census + filler rate --------------------------------

def test_keyword_and_filler_census_exact(tmp_path):
    # 11 tokens: trace x4, judge x2, um x1, basically x1, the x2, wins x1
    m = _manifest(tmp_path, [_entry(
        tmp_path, "s",
        "Trace the trace trace judge judge. Um, basically the trace wins.",
        targets=["trace"], slot_s=60)])
    rc, p = _main_json([str(m), "--json", "--max-filler-per-100", "5"])
    assert rc == 2  # 2 fillers in 11 words = 18.18 per 100w > 5
    e = p["entries"][0]
    assert e["words"] == 11
    assert e["filler_total"] == 2
    assert e["filler_census"] == {"um": 1, "basically": 1}
    assert e["filler_rate_per_100w"] == round(2 / 11 * 100, 2)
    assert e["top_keywords"][0]["word"] == "trace"
    assert e["top_keywords"][0]["count"] == 4
    assert e["target_hits"] == ["trace"]
    assert e["targets_missing"] == []
    assert e["findings"] == ["filler_high"]
    assert e["est_seconds_at_ref_wpm"] == round(11 / 150 * 60, 1)
    assert e["slot_fits"] is True


# ---- L3: slot-fit math + tolerance -----------------------------------------

def test_slot_fit_and_overrun(tmp_path):
    # 90 words across 6 sentences (avg 15) -> 36.0 s at 150 wpm: overrun
    words = ["evaluation"] * 90
    text = ". ".join(" ".join(words[i:i + 15]) for i in range(0, 90, 15)) + "."
    m = _manifest(tmp_path, [_entry(tmp_path, "long", text, slot_s=30)])
    rc, p = _main_json([str(m), "--json"])
    assert rc == 2
    e = p["entries"][0]
    assert e["est_seconds_at_ref_wpm"] == 36.0
    assert e["slot_fits"] is False
    assert "slot_overrun" in e["findings"]
    # tolerance saves it: 36.0 <= 30 + 7
    rc, p = _main_json([str(m), "--json", "--slot-tolerance-s", "7"])
    assert rc == 0
    # a 39-word, 3-sentence transcript fits: 39/150*60 = 15.6 s
    jw = ["judge"] * 39
    jtext = ". ".join(" ".join(jw[i:i + 13]) for i in range(0, 39, 13)) + "."
    m2 = _manifest(tmp_path, [_entry(tmp_path, "fit", jtext, slot_s=30)])
    rc, p = _main_json([str(m2), "--json"])
    assert rc == 0
    assert p["entries"][0]["est_seconds_at_ref_wpm"] == 15.6
    assert p["entries"][0]["slot_fits"] is True


# ---- L4: markdown report shape ---------------------------------------------

def test_markdown_report_shape(tmp_path):
    m = _manifest(tmp_path, [_entry(
        tmp_path, "demo",
        "Portfolio evaluations with traceability. Judge evidence counts.",
        targets=["portfolio"], slot_s=30)])
    out = tmp_path / "rep.md"
    assert ta.main([str(m), "--out", str(out)]) == 0
    text = out.read_text()
    assert text.startswith("# Transcript keyword-density audit\n")
    assert "| slug | words | filler/100w | top keyword |" in text
    assert "| demo | 7 | 0.00 | counts | 2.8 | 30.0 | CLEAN |" in text
    assert "## demo — demo" in text
    assert "- source: " in text
    assert "- reading time: 130wpm=3.2s 150wpm=2.8s 180wpm=2.3s" in text
    assert "- fillers: 0 total = 0.00 per 100w | census: none" in text
    assert "- keyword density (top 6): counts x1 (14.29%)" in text
    assert "portfolio x1 (14.29%)" in text
    assert "- target keywords: 1/1 hit" in text
    assert "- findings: CLEAN" in text
    assert "OVERRUN" not in text


# ---- L5: determinism + json schema + vtt parsing ---------------------------

def test_vtt_strip_tags_and_determinism(tmp_path):
    vtt = ("WEBVTT\n\n00:00:00.000 --> 00:00:30.000\n"
           "<v Agent>Evidence over vibes</v>. Trace it.\n")
    m = _manifest(tmp_path, [_entry(tmp_path, "v", vtt=vtt,
                                    targets=["evidence"], slot_s=30)])
    o1, o2 = tmp_path / "a.md", tmp_path / "b.md"
    assert ta.main([str(m), "--out", str(o1)]) == 0
    assert ta.main([str(m), "--out", str(o2)]) == 0
    assert o1.read_bytes() == o2.read_bytes()
    text = o1.read_text()
    assert "<v" not in text and "</v>" not in text
    assert "| v | 5 | 0.00 | evidence |" in text


def test_json_payload_schema_and_exit(tmp_path):
    m = _manifest(tmp_path, [_entry(
        tmp_path, "j",
        "Portfolio evaluations traceability judge. Evidence counts.",
        targets=["portfolio", "absent-target"], slot_s=30)])
    rc, p = _main_json([str(m), "--json"])
    assert rc == 0
    assert p["schema"] == "l3-portfolio/transcript-audit/v1"
    assert p["ok"] is True
    assert p["thresholds"]["wpm_speeds"] == [130, 150, 180]
    e = p["entries"][0]
    for key in ("slug", "words", "filler_census", "top_keywords",
                "reading_time_s", "est_seconds_at_ref_wpm", "slot_fits",
                "findings", "avg_sentence_words"):
        assert key in e, key
    assert e["words"] == 6
    assert e["slot_fits"] is True
    assert e["target_hits"] == ["portfolio"]
    assert e["targets_missing"] == ["absent-target"]
    assert p["summary"]["transcripts"] == 1
    assert p["summary"]["findings_total"] == 0


def test_repo_fixtures_dogfood_clean(tmp_path):
    """The three shipped fixtures must audit clean (pinned law)."""
    man = REPO / "fixtures" / "transcripts" / "manifest.json"
    out = tmp_path / "d.md"
    rc = ta.main([str(man), "--out", str(out)])
    assert rc == 0, out.read_text()
    text = out.read_text()
    assert "| intro-30s |" in text and "| redteam-30s |" in text
    assert "| eval-30s |" in text
    assert "- findings: CLEAN" in text