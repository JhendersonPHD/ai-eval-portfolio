#!/usr/bin/env python3
"""W366 mm2: caption_subcue_timing_cli — sub-cue (timestamp-tag / words[]) laws.

Offline, tmp_path-only. No network, no clock. Every law is exercised through the
real grading path, and every negative case asserts the law is ABSENT, not that
the run merely succeeded.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import caption_subcue_timing_cli as cli  # noqa: E402

CLI_PATH = str(ROOT / "scripts" / "caption_subcue_timing_cli.py")


class Cfg:
    """Stand-in for argparse.Namespace with the documented defaults."""

    def __init__(self, **kw):
        self.max_burst_cps = kw.get("max_burst_cps", 20.0)
        self.max_silent_s = kw.get("max_silent_s", 1.0)
        self.tolerance_s = kw.get("tolerance_s", 0.02)
        self.max_word_skew = kw.get("max_word_skew", 1)
        self.ms_suspect_s = kw.get("ms_suspect_s", 10800.0)


def laws(findings):
    return sorted(f["law"] for f in findings)


def one(findings, law):
    hits = [f for f in findings if f["law"] == law]
    assert len(hits) == 1, f"expected exactly one {law}, got {laws(findings)}"
    return hits[0]


# ------------------------------------------------------------- parse tests
def test_parse_ts_forms():
    assert cli.parse_ts("00:01.250") == 1.25
    assert cli.parse_ts("01:02:03.5") == 3723.5
    assert cli.parse_ts("01:02") == 62.0
    assert cli.parse_ts("01:02,250") == 62.25
    assert cli.parse_ts(7) == 7.0
    assert cli.parse_ts(True) is None          # bool is not a time
    assert cli.parse_ts("banana") is None
    assert cli.parse_ts(None) is None


def test_norm_text_decodes_and_collapses():
    assert cli.norm_text("a&nbsp;&amp;&lt;b") == "a &<b"
    assert cli.norm_text("  a\n\t b ") == "a b"
    assert cli.norm_text("<c>tail") == "tail"


# ------------------------------------------------------------ VTT sub-cues
VTT_TAGS = """WEBVTT

00:00.000 --> 00:04.000
<00:00.500 -->Hello <00:01.000 -->world

00:05.000 --> 00:09.000
<00:05.000 -->one <00:04.200 -->two <00:09.500 -->three
"""


def test_vtt_tag_windows_and_laws(tmp_path):
    p = tmp_path / "tags.vtt"
    p.write_text(VTT_TAGS, encoding="utf-8")
    findings, stats, _ = cli.audit_vtt(str(p), VTT_TAGS, Cfg())
    assert stats["cues"] == 2 and stats["cues_with_sub_timing"] == 2
    assert stats["sub_windows"] == 5
# cue 0 (tags 0.5/1.0 inside a 0-4 cue) is clean. cue 1 has the reversed tag
# 4.2: W3C requires ascending timestamps inside a cue, so S1 fires on the
# ORDER (gap -0.8 against the previous tag's start), plus S3 twice for the two
# inverted windows and S2 once for the 4.2->9.5 window poking out both ends.
    assert laws(findings) == ["S1", "S2", "S3", "S3"]
    assert all(f["cue"] == 1 for f in findings)
    s1 = one(findings, "S1")
    assert s1["metrics"]["subtype"] == "out_of_order"
    assert s1["metrics"]["gap_s"] == -0.8
    s2 = one(findings, "S2")
    assert s2["metrics"]["over_start_s"] == 0.8
    assert s2["metrics"]["over_end_s"] == 0.5
    assert sorted(f["metrics"]["duration_s"] for f in findings
                  if f["law"] == "S3") == [-0.8, -0.5]


def test_vtt_clean_tags_raise_nothing():
    good = ("WEBVTT\n\n00:00.000 --> 00:02.000\n"
            "<00:00.000 -->Alpha <00:01.000 -->beta\n")
    findings, stats, _ = cli.audit_vtt("g.vtt", good, Cfg())
    assert findings == []
    assert stats["sub_windows"] == 2


def test_vtt_burst_cps_visible_against_cue_average():
    # 24 chars are highlighted inside 0.8s (30 cps) while the cue stays on
    # screen 4.0s (6 cps) — W508 R1 measures only the cue average.
    text = ("WEBVTT\n\n00:00.000 --> 00:04.000\n"
            "<00:00.000 -->abcdefghijklmnopqrstuvwx <00:00.800 -->\n")
    findings, _, _ = cli.audit_vtt("b.vtt", text, Cfg())
    assert laws(findings) == ["S5"]
    s5 = one(findings, "S5")
    assert s5["metrics"]["burst_cps"] == 30.0
    assert s5["metrics"]["avg_cps"] == 6.0
    assert "what the cue-level rate gate sees" in s5["detail"]


def test_vtt_dead_air_advisory_and_threshold():
    # an empty segment (two adjacent tags) leaves the cue on screen with
    # nothing highlighted from 1s to 5s.
    text = ("WEBVTT\n\n00:00.000 --> 00:08.000\n"
            "<00:00.000 -->one two <00:01.000 --><00:05.000 -->three four\n")
    findings, _, _ = cli.audit_vtt("d.vtt", text, Cfg())
    assert laws(findings) == ["S4"]
    s4 = one(findings, "S4")
    assert s4["severity"] == "advisory"
    assert s4["metrics"]["silent_s"] == 4.0
    assert cli.audit_vtt("d.vtt", text, Cfg(max_silent_s=5.0))[0] == []


def test_vtt_contiguous_tags_have_no_dead_air():
    text = ("WEBVTT\n\n00:00.000 --> 00:06.000\n"
            "<00:00.000 -->one two <00:05.000 -->three four\n")
    assert cli.audit_vtt("c.vtt", text, Cfg())[0] == []


def test_vtt_malformed_tag_fails_closed():
    text = "WEBVTT\n\n00:00.000 --> 00:02.000\n<00:0o.000 -->oops\n"
    findings, stats, _ = cli.audit_vtt("m.vtt", text, Cfg())
    assert cli.stray_tags(["<banana -->oops"]) == []   # styling, not timing
    assert cli.stray_tags(["<00:0o.000 -->x"]) == ["<00:0o.000 -->"]
    s7 = one(findings, "S7")
    assert s7["severity"] == "error" and stats["malformed"] == 1
    assert "cannot be graded" in s7["detail"] and s7["cue"] == 0

def test_tag_windows_orders_without_clamping():
    _, cues = cli.read_vtt(VTT_TAGS)
    items = cli.tag_windows(cues[0])
    assert [i["start_s"] for i in items] == [0.5, 1.0]
    assert items[0]["end_s"] == 1.0 and items[1]["end_s"] == 4.0
    assert items[0]["active"] == "Hello"
    assert items[1]["active"] == "world"
    late = cli.tag_windows(cues[1])
    assert [i["start_s"] for i in late] == [5.0, 4.2, 9.5]


def test_read_vtt_skips_blocks_and_header_note():
    text = ("STYLE\n::cue { color: red }\n\nNOTE a note\n\n"
            "00:00.000 --> 00:01.000\nx\n")
    header_ok, cues = cli.read_vtt(text)
    assert header_ok is False and len(cues) == 1
    assert cli.audit_vtt("n.vtt", text, Cfg())[2]  # note recorded


# ----------------------------------------------------------- JSON sub-cues
WORDS_DOC = {
    "cues": [
        {"start_s": 0.0, "end_s": 3.0, "text": "Alpha beta",
         "words": [{"start_s": 0.0, "end_s": 1.0, "text": "Alpha"},
                   {"start_s": 0.5, "end_s": 1.4, "text": "beta"}]},
        {"start_s": 4.0, "end_s": 8.0, "text": "Gamma delta pause echo",
         "words": [{"start_s": 4.0, "end_s": 4.6, "text": "Gamma"},
                   {"start_s": 4.6, "end_s": 5.05, "text": "delta"},
                   {"start_s": 6.5, "end_s": 6.5, "text": "pause"},
                   {"start_s": 8.4, "end_s": 9.0, "text": "echo"}]},
    ]
}


def test_json_word_laws(tmp_path):
    p = tmp_path / "w.json"
    p.write_text(json.dumps(WORDS_DOC), encoding="utf-8")
    findings, stats, _ = cli.audit_json(str(p), p.read_text(), Cfg())
    assert stats["cues_with_sub_timing"] == 2 and stats["sub_windows"] == 6
    assert laws(findings) == ["S1", "S2", "S3", "S4"]
    assert one(findings, "S1")["metrics"]["overlap_s"] == 0.5
    assert one(findings, "S2")["metrics"]["over_end_s"] == 0.6
    assert one(findings, "S3")["metrics"]["duration_s"] == 0.0


def test_json_clean_word_track_raises_nothing():
    doc = {"captions": [{"start": 0.0, "duration": 2.0, "text": "one two",
                         "words": [{"start": 0.0, "end": 0.9, "text": "one"},
                                   {"start": 1.0, "end": 1.9,
                                    "text": "two"}]}]}
    findings, stats, _ = cli.audit_json("c.json", json.dumps(doc), Cfg())
    assert findings == [] and stats["cues_with_sub_timing"] == 1


def test_json_payload_mismatch(tmp_path):
    doc = {"cues": [{"start_s": 0.0, "end_s": 2.0,
                     "text": "one two three",
                     "words": [{"start_s": 0.0, "end_s": 0.5, "text": "uno"},
                               {"start_s": 0.6, "end_s": 1.2,
                                "text": "dos tres"}]}]}
    findings, _, _ = cli.audit_json("p.json", json.dumps(doc), Cfg())
    s6 = one(findings, "S6")
    assert s6["severity"] == "error"
    assert s6["metrics"]["payload_words"] == 3
    assert "uno dos tres" in s6["detail"]


def test_json_malformed_words_fail_closed():
    doc = {"cues": [{"start_s": 0.0, "end_s": 2.0, "text": "a b",
                     "words": ["not an object",
                               {"text": "no timing"},
                               {"start_s": 0.0, "end_s": 0.5, "text": "a"},
                               {"start_s": 0.6, "end_s": 1.0,
                                "text": "b"}]}]}
    findings, stats, _ = cli.audit_json("f.json", json.dumps(doc), Cfg())
    assert sum(1 for f in findings if f["law"] == "S7") == 2
    assert stats["malformed"] == 2


def test_json_cue_without_window_is_s7_not_silence():
    doc = {"segments": [{"text": "hello", "words": [{"text": "hello",
                                                     "start": 1.0,
                                                     "end": 2.0}]}]}
    findings, stats, _ = cli.audit_json("s.json", json.dumps(doc), Cfg())
    assert one(findings, "S7")["cue"] == 0
    assert stats["sub_windows"] == 1


def test_json_unit_suspect_ms_advisory():
    doc = {"cues": [{"start_s": 0, "end_s": 20000, "text": "a",
                     "words": [{"start_s": 0, "end_s": 1, "text": "a"}]}]}
    findings, _, _ = cli.audit_json("u.json", json.dumps(doc), Cfg())
    s8 = one(findings, "S8")
    assert s8["severity"] == "advisory" and s8["metrics"]["max_s"] == 20000
    # fractional timestamps are not "integral" -> no S8 noise
    doc2 = json.loads(json.dumps(doc))
    doc2["cues"][0]["end_s"] = 20000.5
    assert "S8" not in laws(
        cli.audit_json("u2.json", json.dumps(doc2), Cfg())[0])


def test_audit_json_rejects_non_track_documents():
    for raw in ("[]", "{}", "5", '{"results": [1,2]}'):
        findings, stats, notes = cli.audit_json("x.json", raw, Cfg())
        assert findings == [] and stats["skipped"] is True
    bad = "{not json"
    findings, stats, notes = cli.audit_json("y.json", bad, Cfg())
    assert findings == [] and stats["skipped"] and "not JSON" in notes[0]


# ---------------------------------------------------------------- discovery
def test_discover_dedupes_and_filters(tmp_path):
    (tmp_path / "a.vtt").write_text("WEBVTT\n", encoding="utf-8")
    (tmp_path / "b.json").write_text("{}", encoding="utf-8")
    (tmp_path / "c.txt").write_text("no", encoding="utf-8")
    sub = tmp_path / "node_modules"
    sub.mkdir()
    (sub / "d.vtt").write_text("WEBVTT\n", encoding="utf-8")
    found = cli.discover([str(tmp_path), str(tmp_path / "a.vtt")],
                         {".vtt", ".json"}, set())
    assert [p.name for p in found] == ["a.vtt", "b.json"]
    assert cli.discover([str(tmp_path)], {".vtt", ".json"},
                        {"a.vtt"})[0].name == "b.json"


# ----------------------------------------------------------- entrypoint rc
def _run(args, tmp_path):
    return subprocess.run([sys.executable, CLI_PATH] + args,
                          capture_output=True, text=True, cwd=str(tmp_path))


def test_cli_clean_rc0_and_reports(tmp_path):
    d = tmp_path / "t"
    d.mkdir()
    (d / "clean.vtt").write_text(
        "WEBVTT\n\n00:00.000 --> 00:02.000\n"
        "<00:00.000 -->one <00:01.000 -->two\n", encoding="utf-8")
    jo, mo = d / "o.json", d / "o.md"
    r = _run(["--root", str(d / "clean.vtt"), "--json-out", str(jo),
              "--md-out", str(mo), "--quiet"], tmp_path)
    assert r.returncode == 0, r.stderr
    doc = json.loads(jo.read_text())
    assert doc["schema"] == cli.SCHEMA and doc["error_count"] == 0
    md = mo.read_text()
    assert md.startswith("# W366") and "clean rc here is NOT evidence" in md


def test_cli_findings_rc1_and_strict_rc(tmp_path):
    d = tmp_path / "t2"
    d.mkdir()
    (d / "w.json").write_text(json.dumps(WORDS_DOC), encoding="utf-8")
    r = _run(["--root", str(d), "--quiet"], tmp_path)
    assert r.returncode == 1
    r2 = _run(["--root", str(d), "--quiet", "--json"], tmp_path)
    doc = json.loads(r2.stdout)
    assert doc["error_count"] == 3 and doc["advisory_count"] == 1
    assert doc["by_law"]["S1"] == 1
    # only-advisory track: rc 0 normally, rc 1 with --strict
    (d / "w.json").write_text(json.dumps(
        {"cues": [{"start_s": 0, "end_s": 20000, "text": "a",
                   "words": [{"start_s": 0, "end_s": 1, "text": "a"}]}]}),
        encoding="utf-8")
    assert _run(["--root", str(d), "--quiet"], tmp_path).returncode == 0
    assert _run(["--root", str(d), "--quiet", "--strict"],
                tmp_path).returncode == 1


def test_cli_protected_paths_and_usage_errors():
    assert cli.build(["--root", "/home/jonathon/ZWork/x.vtt"])[0] == 3
    assert cli.build(["--root", "/home/jonathon/Probate"])[0] == 3
    assert cli.build([])[0] == 2
    assert cli.build(["--root", "/nonexistent-dir-w366"])[0] == 2


def test_cli_deterministic_bytes(tmp_path):
    d = tmp_path / "t3"
    d.mkdir()
    src = (ROOT / "runs" / "caption-sync" / "caption-sync-v1"
           / "word-timeline.json")
    if not src.exists():
        d.joinpath("w.json").write_text(json.dumps(WORDS_DOC),
                                        encoding="utf-8")
    else:
        d.joinpath("w.json").write_text(src.read_text(encoding="utf-8"),
                                        encoding="utf-8")
    outs = []
    for i in (1, 2):
        o = d / f"o{i}.json"
        m = d / f"m{i}.md"
        r = _run(["--root", str(d / "w.json"), "--json-out", str(o),
                  "--md-out", str(m), "--quiet"], tmp_path)
        assert r.returncode in (0, 1)
        outs.append((o.read_bytes(), m.read_bytes()))
    assert outs[0] == outs[1]


def test_cli_children_key_shapes_are_serializable(tmp_path):
    d = tmp_path / "t4"
    d.mkdir()
    (d / "w.json").write_text(json.dumps(WORDS_DOC), encoding="utf-8")
    o = d / "o.json"
    _run(["--root", str(d), "--json-out", str(o), "--quiet"], tmp_path)
    doc = json.loads(o.read_text())
    for key in ("schema", "version", "tool", "roots", "strict", "cfg",
                "files_found", "files_audited", "files_skipped", "unreadable",
                "totals", "by_law", "error_count", "advisory_count",
                "findings", "per_file", "notes", "grounding"):
        assert key in doc, key
    assert set(doc["totals"]) == {"cues", "cues_with_sub_timing",
                                  "sub_windows", "malformed"}
    assert doc["grounding"]["netflix_ttsg"].startswith("https://")
    md = (d / "o.json").read_text()  # json exists; md path checked above
    assert "S1" in md


def test_repo_corpus_dogfood(tmp_path):
    src = (ROOT / "runs" / "caption-sync" / "caption-sync-v1"
           / "word-timeline.json")
    if not src.exists():
        return
    rc, doc = cli.build(["--root", str(src), "--quiet", "--json"])
    assert rc == 1
    assert doc["error_count"] == 4 and doc["advisory_count"] == 1
    assert sorted(f["law"] for f in doc["findings"]) == [
        "S1", "S2", "S2", "S3", "S4"]
    assert doc["by_law"]["S2"] == 2
