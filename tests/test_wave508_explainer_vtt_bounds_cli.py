#!/usr/bin/env python3
"""W508 tests for scripts/explainer_vtt_bounds_cli.py — offline tmp_path."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import explainer_vtt_bounds_cli as mod  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


def run(args):
    return mod.main(args)


def w(tmp, name, text):
    p = tmp / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def laws(found):
    return [f["law"] for f in found]


def audit_json(tmp, vtt_name, extra=None):
    jout = tmp / "out.json"
    args = ["--files", str(tmp / vtt_name), "--json-out", str(jout), "--quiet"]
    args += extra or []
    rc = run(args)
    doc = json.loads(jout.read_text(encoding="utf-8"))
    return rc, doc["findings"], doc


# ---------------------------------------------------------------- F laws
def test_fail_closed_header_zero_bad_timing(tmp_path):
    w(tmp_path, "nohdr.vtt", "00:00.000 --> 00:02.000\nhello\n")
    w(tmp_path, "empty.vtt", "WEBVTT\n\n")
    w(tmp_path, "badts.vtt", "WEBVTT\n\n00:70:99 --> abc\nx\n")
    rc, found, _ = audit_json(
        tmp_path, "nohdr.vtt",
        ["--files", str(tmp_path / "empty.vtt"),
         "--files", str(tmp_path / "badts.vtt")])
    got = {(f["file"], f["law"]) for f in found}
    assert rc == 1
    assert ("nohdr.vtt", "F1") in got
    assert ("empty.vtt", "F2") in got
    assert ("badts.vtt", "F3") in got
    bad = [f for f in found if f["law"] == "F3"][0]
    assert bad["line"] == 3  # never silently skipped — line carried


# ---------------------------------------------------------------- B laws
def test_duration_bound_b1_b2(tmp_path):
    w(tmp_path, "over.vtt",
      "WEBVTT\n\n00:28.000 --> 00:34.000\nthis cue ends past the bound\n\n"
      "00:35.000 --> 00:38.000\nnever rendered at all\n")
    rc, found, doc = audit_json(tmp_path, "over.vtt", ["--duration-s", "30"])
    got = laws(found)
    assert rc == 1 and "B1" in got and "B2" in got
    b1 = [f for f in found if f["law"] == "B1"][0]
    assert b1["seconds"] == 4.0  # 34 - 30 measured overshoot
    assert doc["bound_s"] == 30.0
    # inside --tolerance-s: a 40 ms overrun is clean
    w(tmp_path, "edge.vtt", "WEBVTT\n\n00:28.000 --> 00:30.04\nok\n")
    rc2, found2, _ = audit_json(tmp_path, "edge.vtt", ["--duration-s", "30"])
    assert rc2 == 0 and "B1" not in laws(found2)


def test_budget_b3_track_overrun(tmp_path):
    # a 33 s track breaks the spec with NO manifest at all: pre-publish gate
    w(tmp_path, "long.vtt", "WEBVTT\n\n00:00.000 --> 00:05.000\na\n\n"
                            "00:05.000 --> 00:33.000\nb\n")
    rc, found, doc = audit_json(tmp_path, "long.vtt")
    assert rc == 1
    b3 = [f for f in found if f["law"] == "B3"][0]
    assert b3["seconds"] == 3.0 and doc["budget_s"] == 30.0
    # exactly 30.0 is clean (the <=30 s spec bound is inclusive)
    w(tmp_path, "exact.vtt", "WEBVTT\n\n00:00.000 --> 00:30.000\nok\n")
    rc2, found2, _ = audit_json(tmp_path, "exact.vtt")
    assert rc2 == 0


def test_manifest_bound_join(tmp_path):
    w(tmp_path, "m.vtt", "WEBVTT\n\n00:10.000 --> 00:26.000\ntail past media\n")
    man = w(tmp_path, "manifest.json", json.dumps(
        [{"slug": "eval", "duration_s": 24.0}, {"slug": "hook", "slot_s": 8}]))
    rc, found, doc = audit_json(tmp_path, "m.vtt", ["--manifest", str(man)])
    assert rc == 1 and "B1" in laws(found)
    assert doc["bound_s"] == 24.0  # max entry duration wins
    bad = w(tmp_path, "bad.json", "{not json")
    assert run(["--files", str(tmp_path / "m.vtt"),
                "--manifest", str(bad), "--quiet"]) == 2  # never silent


# ---------------------------------------------------------------- R laws
def test_cps_and_flash_r1_r4(tmp_path):
    # 20 chars over 1.0 s = 20 cps > 17 cap (Netflix adult)
    w(tmp_path, "fast.vtt",
      "WEBVTT\n\n00:00.000 --> 00:01.000\nabcdefghijklmnopQRST\n")
    rc, found, _ = audit_json(tmp_path, "fast.vtt")
    r1 = [f for f in found if f["law"] == "R1"]
    assert rc == 1 and len(r1) == 1 and r1[0]["cps"] == 20.0
    # exactly at cap is clean: 34 chars / 2.0 s = 17.0
    w(tmp_path, "cap.vtt",
      "WEBVTT\n\n00:00.000 --> 00:02.000\n" + "x" * 34 + "\n")
    rc2, found2, _ = audit_json(tmp_path, "cap.vtt")
    assert rc2 == 0 and "R1" not in laws(found2)
    # 0.4 s window -> unreadable flash
    w(tmp_path, "flash.vtt", "WEBVTT\n\n00:01.000 --> 00:01.400\nshort\n")
    rc3, found3, _ = audit_json(tmp_path, "flash.vtt")
    assert rc3 == 1 and "R4" in laws(found3)


def test_line_overflow_r2(tmp_path):
    w(tmp_path, "three.vtt",
      "WEBVTT\n\n00:00.000 --> 00:04.000\none\ntwo\nthree\n")
    w(tmp_path, "wide.vtt",
      "WEBVTT\n\n00:00.000 --> 00:06.000\n" + "y" * 50 + "\n")
    # two legal 40-char lines: under the 42 cap and the 2x42 budget
    w(tmp_path, "ok.vtt",
      "WEBVTT\n\n00:00.000 --> 00:06.000\n" + "z" * 40 + "\n" + "z" * 40 + "\n")
    rc, found, _ = audit_json(
        tmp_path, "three.vtt",
        ["--files", str(tmp_path / "wide.vtt"),
         "--files", str(tmp_path / "ok.vtt")])
    got = {(f["file"], f["law"]) for f in found}
    assert rc == 1
    assert ("three.vtt", "R2") in got and ("wide.vtt", "R2") in got
    assert not any(f[0] == "ok.vtt" for f in got)
    # auto-wrap budget: one 86-char soft line (no explicit break) is over
    # 2x42=84 even though every "line" is short on disk?  it IS one line of
    # 86 > 42 -> still R2; the budget clause is what a re-wrap cannot fix
    w(tmp_path, "soft.vtt",
      "WEBVTT\n\n00:00.000 --> 00:08.000\n" + "q" * 86 + "\n")
    rc4, found4, _ = audit_json(tmp_path, "soft.vtt")
    assert any(f["law"] == "R2" for f in found4)


def test_inline_tags_stripped_before_counting(tmp_path):
    # 30 visible chars inside <c.*> tags over 2.0 s = 15 cps: clean.
    # Raw byte length would be far past the cap — proves strip-then-count.
    body = "<c.white>" + "a" * 30 + "</c.white>"
    w(tmp_path, "tag.vtt", f"WEBVTT\n\n00:00.000 --> 00:02.000\n{body}\n")
    rc, found, _ = audit_json(tmp_path, "tag.vtt")
    assert rc == 0 and found == []
    # a voice span <v Name> tag is invisible to the char count too
    v = w(tmp_path, "v.vtt",
          "WEBVTT\n\n00:00.000 --> 00:02.000\n<v Narrator>" + "b" * 30 +
          "</v>\n")
    rc2, found2, _ = audit_json(tmp_path, v.name)
    assert rc2 == 0


# ---------------------------------------------------------------- X laws
def test_stacked_payload_x1_error_vs_x2_advisory(tmp_path):
    # identical OVERLAP SECONDS, different readability: the consequence axis
    line80 = "w" * 40 + " " + "v" * 39  # 80 stripped chars
    w(tmp_path, "stack.vtt",
      f"WEBVTT\n\n00:00.000 --> 00:05.000\n{line80}\n\n"
      f"00:02.000 --> 00:06.000\n{line80}\n")
    w(tmp_path, "light.vtt",
      "WEBVTT\n\n00:00.000 --> 00:05.000\nab\ncd\n\n"
      "00:02.000 --> 00:06.000\nef\ng\n")
    rc, found, doc = audit_json(
        tmp_path, "stack.vtt", ["--files", str(tmp_path / "light.vtt")])
    by = {(f["file"], f["law"]) for f in found}
    assert ("stack.vtt", "X1") in by, "heavy stacked overlap must be ERROR"
    assert ("light.vtt", "X2") in by and ("light.vtt", "X1") not in by
    x1 = [f for f in found if f["law"] == "X1"][0]
    assert x1["seconds"] == 3.0  # same measure the OVL incumbent reports
    assert doc["error_count"] >= 1 and doc["advisory_count"] >= 1


# ---------------------------------------------------------------- G/H/U
def test_advisories_and_strict_flip(tmp_path):
    w(tmp_path, "gaps.vtt",
      "WEBVTT\n\n00:02.000 --> 00:05.000\nstart late\n\n"
      "00:15.000 --> 00:18.000\nhuge gap before this\n")
    rc, found, _ = audit_json(tmp_path, "gaps.vtt")
    got = laws(found)
    assert rc == 0  # advisories alone never move rc without --strict
    assert "H1" in got and "G1" in got
    rc2, _, _ = audit_json(tmp_path, "gaps.vtt", ["--strict-advisories"])
    assert rc2 == 1
    w(tmp_path, "under.vtt", "WEBVTT\n\n00:00.000 --> 00:04.000\nearly end\n")
    rc3, found3, _ = audit_json(tmp_path, "under.vtt", ["--min-track-s", "20"])
    assert "U1" in laws(found3) and rc3 == 0


# ---------------------------------------------------------------- rc2/3
def test_input_and_protected_rc(tmp_path):
    assert run(["--root", str(tmp_path / "nope"), "--quiet"]) == 2
    empty = tmp_path / "novtt"
    empty.mkdir()
    assert run(["--root", str(empty), "--quiet"]) == 2
    f = w(tmp_path, "x.txt", "not vtt")
    assert run(["--root", str(f), "--quiet"]) == 2  # root not a dir
    assert run(["--files", str(tmp_path / "missing.vtt"), "--quiet"]) == 2
    assert run(["--root", str(tmp_path), "--budget-s", "0",
                "--quiet"]) == 2
    # rc 3 BEFORE existence: nonexistent path under a protected prefix
    assert run(["--root", "/home/jonathon/ZWork/no-such-dir",
                "--quiet"]) == 3
    assert run(["--files", "/home/jonathon/Probate/x.vtt", "--quiet"]) == 3


# --------------------------------------------------- parse grammar + live
def test_timestamp_grammar_variants(tmp_path):
    # m:ss without hours, 2-digit fraction, comma decimal (SRT lenient),
    # cue id line, settings after end timestamp, NOTE/STYLE blocks, BOM,
    # CRLF — mm:ss without hours, comma decimal (SRT lenient), hh:mm:ss.
    text = ("\ufeffWEBVTT\r\n\r\nNOTE a block comment\r\n\r\n"
            "cue-1\r\n0:02.500 --> 0:05,000 line:0\r\nAlpha beta\r\n\r\n"
            "1:00.000 --> 1:05.000\r\nTail\r\n")
    w(tmp_path, "gram.vtt", text)
    rc, found, doc = audit_json(tmp_path, "gram.vtt",
                                ["--budget-s", "3600"])
    assert doc["cue_count"] == 2
    assert rc == 0  # 2.5->5.0 (25 chars/2.5s = 10 cps) and 60->65 clean
    head, cues = mod.parse_vtt(text.lstrip("\ufeff").replace("\r\n", "\n"))
    assert head and [c["start_s"] for c in cues] == [2.5, 60.0]
    assert [c["end_s"] for c in cues] == [5.0, 65.0]
    assert cues[0]["id"] == "cue-1"


def test_live_repo_corpus_census_and_determinism():
    out1 = Path("/tmp/_w508_det_a.json")
    out2 = Path("/tmp/_w508_det_b.json")
    rc = run(["--root", str(REPO), "--json-out", str(out1), "--quiet"])
    assert rc == 1  # chapter tracks overrun 30 s, prose cues overflow 42
    doc = json.loads(out1.read_text(encoding="utf-8"))
    rc2 = run(["--root", str(REPO), "--json-out", str(out2), "--quiet"])
    assert rc2 == rc
    assert out1.read_bytes() == out2.read_bytes()  # byte-deterministic
    assert doc["schema"] == "l3-portfolio/explainer-vtt-bounds/v1"
    assert doc["file_count"] == 12 and doc["cue_count"] == 40
    assert doc["law_counts"]["B3"] == 3       # 3 chapter tracks > 30 s
    assert doc["law_counts"]["H1"] == 3       # head gaps in the corpus
    assert doc["error_count"] == 35 and doc["advisory_count"] == 9
    out1.unlink()
    out2.unlink()
