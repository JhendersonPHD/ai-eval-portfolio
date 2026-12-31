#!/usr/bin/env python3
"""W431 pins — caption_cue_overlap_cli.py (OVL/INV caption laws)."""
import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location(
    "caption_cue_overlap_cli",
    REPO / "scripts" / "caption_cue_overlap_cli.py")
m = importlib.util.module_from_spec(SPEC)
sys.modules["caption_cue_overlap_cli"] = m
SPEC.loader.exec_module(m)

GOOD = ("WEBVTT\n\n"
        "00:00:00.000 --> 00:00:08.000\nfirst\n\n"
        "00:00:08.000 --> 00:00:16.000\nsecond\n")
BAD = ("WEBVTT\n\n"
       "00:00:00.000 --> 00:00:08.000\nfirst\n\n"
       "00:00:07.000 --> 00:00:07.000\nzero and overlap\n\n"
       "dupA\n00:00:20.000 --> 00:00:22.000\na\n\n"
       "dupB\n00:00:19.000 --> 00:00:21.000\nb\n")


def _run(tmp_path, body, name="t.vtt", extra=()):
    f = tmp_path / name
    f.write_text(body, encoding="utf-8")
    rc = m.main([*extra, "--root", str(tmp_path)])
    return rc, f


def test_inputlaw_family(tmp_path):
    assert m.main(["--root", str(tmp_path / "nope")]) == 2
    f = tmp_path / "empty"
    f.mkdir()
    assert m.main(["--root", str(f)]) == 2  # zero sources


def test_inv_law_measured_seconds(tmp_path):
    rc, _ = _run(tmp_path, BAD)
    assert rc == 1
    summary = m.summarize([tmp_path / "t.vtt"])
    fl = summary["results"][0]["findings"]
    kinds = [f["kind"] for f in fl]
    # BAD: 7.000-->7.000 (zero_length 0.0 + overlap 1.0 vs 0->8),
    # dupB 19<22 (overlap 3.0 vs dupA). No inverted cue in BAD.
    assert kinds.count("zero_length") == 1
    assert kinds.count("overlap") == 2
    zero = [f for f in fl if f["kind"] == "zero_length"][0]
    assert zero["seconds"] == 0.0
    ovl = sorted(f["seconds"] for f in fl if f["kind"] == "overlap")
    assert ovl == [1.0, 3.0]


def test_ovl_law_and_touching_chain_clean(tmp_path):
    rc, _ = _run(tmp_path, GOOD)
    assert rc == 0  # 0->8, 8->16 touching chain is CLEAN
    summary = m.summarize([tmp_path / "t.vtt"])
    assert summary["results"][0]["findings"] == []
    # strict overlap flags with measured seconds
    f2 = tmp_path / "ov.vtt"
    f2.write_text("WEBVTT\n\n00:00:00.000 --> 00:00:10.000\na\n\n"
                  "00:00:05.000 --> 00:00:12.000\nb\n", encoding="utf-8")
    s2 = m.summarize([f2])
    fl = s2["results"][0]["findings"]
    assert any(x["kind"] == "overlap" and x["seconds"] == 5.0 for x in fl)


def test_failclosed_and_determinism(tmp_path):
    # missing header (no WEBVTT prefix at all) + bad timing
    f = tmp_path / "broken.vtt"
    f.write_text("Kind: captions\n\n00:00:00.000 --> nope\nx\n",
                 encoding="utf-8")
    s = m.summarize([f])
    kinds = {x["kind"] for x in s["results"][0]["findings"]}
    assert {"missing_header", "bad_timing"} <= kinds
    # determinism: two renders byte-identical, findings sorted by line
    s2 = m.summarize([tmp_path / "broken.vtt"])
    assert m.render_md(s, "t") == m.render_md(s2, "t")
    assert m.render_md(s, "t") == m.render_md(
        m.summarize([tmp_path / "broken.vtt"]), "t")
    lines = [x["line"] for x in s["results"][0]["findings"]]
    assert lines == sorted(lines)


def test_live_sweep_repo(tmp_path):
    # real tree: transcripts chain touching (clean); chapter good.vtt
    # clean; chapter bad.vtt carries overlap 2.0 / inverted -1.5 /
    # overlap 5.0; defects.vtt carries zero_length + overlaps +
    # bad_timing (WEBVTTX is a spec-valid header prefix: WEBVTT + text).
    root = REPO
    summary = m.summarize(sorted(root.rglob("*.vtt")))
    by_file = {Path(r["file"]).name: r for r in summary["results"]}
    assert by_file["eval-30s.vtt"]["findings"] == []  # 0->8->16->30 chain
    assert by_file["good.vtt"]["findings"] == []
    bad = {(f["kind"], f["seconds"]) for f in by_file["bad.vtt"]["findings"]}
    assert bad == {("overlap", 2.0), ("inverted", -1.5), ("overlap", 5.0)}
    kinds = {f["kind"] for f in by_file["defects.vtt"]["findings"]}
    assert {"zero_length", "overlap", "bad_timing"} <= kinds
    assert "missing_header" not in kinds  # WEBVTTX = valid header prefix
    js = json.loads(json.dumps(summary))
    assert js["schema"] == "l3-portfolio/caption-cue-overlap/v1"
    assert summary["findings"] == sum(len(r["findings"])
                                      for r in summary["results"])
