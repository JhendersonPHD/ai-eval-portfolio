"""W517 mm4 — tests for scripts/transcript_sync_cli.py.

Offline, tmp_path fixtures only, no network/clock. Each test names the law
or rc contract it pins. Run:
  cd l3-portfolio/ai-eval-portfolio && python3 -m pytest \
      tests/test_wave517_mm4_transcript_sync_cli.py -q -p no:cacheprovider
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import transcript_sync_cli as tsc  # noqa: E402

CLI = REPO / "scripts" / "transcript_sync_cli.py"


def cue(text, words):
    return {"text": text, "words": words}


def wlist(words, dur=0.4, start=0.0):
    """Even 0.4 s/word = ~150 wpm: a clean baseline track."""
    out, t = [], start
    for wd in words:
        out.append({"text": wd, "start_s": t, "end_s": t + dur})
        t += dur
    return out


def doc(cues):
    return {"cues": cues}


def write_json(path, obj):
    path.write_text(json.dumps(obj), encoding="utf-8")
    return path


def laws(findings):
    return sorted(f["law"] for f in findings)


def run_cli(args, expect_rc=None):
    p = subprocess.run([sys.executable, str(CLI)] + args,
                       capture_output=True, text=True)
    if expect_rc is not None:
        assert p.returncode == expect_rc, (p.returncode, p.stdout[-500:],
                                           p.stderr[-500:])
    return p


# ------------------------------------------------------------- parse_num
def test_parse_num_accepts_numeric_forms():
    assert tsc.parse_num(1.25) == 1.25
    assert tsc.parse_num("2") == 2.0
    assert tsc.parse_num("01:02:03,500") == 3600 + 120 + 3.5
    assert tsc.parse_num("00:01:02,500") == 62.5
    assert tsc.parse_num("1:02.5") == 62.5
    assert tsc.parse_num("45.25") == 45.25


def test_parse_num_rejects_non_times():
    assert tsc.parse_num(None) is None
    assert tsc.parse_num(True) is None
    assert tsc.parse_num(float("nan")) is None
    assert tsc.parse_num("banana") is None
    assert tsc.parse_num("12:34:56:78") is None
    assert tsc.parse_num({}) is None


# ------------------------------------------------------------------ T1
def test_t1_fires_on_fast_word(tmp_path):
    # 9 chars in 0.06 s = 150 cps >> 25 cap. Rest of cue clean.
    fast = {"text": "spectacular", "start_s": 0.0, "end_s": 0.06}
    f, s, n = tsc.audit_json("a.json", json.dumps(
        doc([cue("one two three.", [fast] + wlist(
            ["four", "five", "six"], start=1.0))])), _cfg())
    assert "T1" in laws(f)
    row = [x for x in f if x["law"] == "T1"][0]
    assert row["metrics"]["cps"] > 25
    assert row["severity"] == "error"


def test_t1_clean_track_no_rate_findings(tmp_path):
    f, s, n = tsc.audit_json("a.json", json.dumps(
        doc([cue("alpha beta gamma.", wlist(
            ["alpha", "beta", "gamma"], dur=0.4))])), _cfg())
    assert laws(f) == []
    assert s["words"] == 3


def test_t1_zero_duration_counted_not_divided():
    z = {"text": "x", "start_s": 1.0, "end_s": 1.0}
    f, s, n = tsc.audit_json("a.json", json.dumps(
        doc([cue("alpha beta gamma.", [z] + wlist(
            ["delta", "epsilon", "zeta"], start=2.0))])), _cfg())
    assert s["zero_dur_words"] == 1
    assert "T1" not in laws(f)


# ------------------------------------------------------------------ T2
def test_t2_window_spike_baselines_against_cue_median():
    # 12 words: 6 clean at 0.4 s, then 6 crammed into 1.2 s total.
    clean = wlist(["alpha", "beta", "gamma", "delta", "epsilon", "zeta"],
                  dur=0.4)
    cram = wlist(["one", "two", "three", "four", "five", "six"], dur=0.2,
                 start=2.4)
    f, s, n = tsc.audit_json("a.json", json.dumps(
        doc([cue(" ".join(w["text"] for w in clean + cram) + ".",
                 clean + cram)])), _cfg())
    t2 = [x for x in f if x["law"] == "T2"]
    assert len(t2) == 1  # one row per cue: the worst window
    m = t2[0]["metrics"]
    assert m["window_wpm"] > 200 >= m["median_wpm"]


def test_t2_even_narration_passes():
    words = wlist([f"word{i}" for i in range(10)], dur=0.4)
    f, s, n = tsc.audit_json("a.json", json.dumps(
        doc([cue(" ".join(w["text"] for w in words) + ".", words)])),
        _cfg())
    assert "T2" not in laws(f)


# ------------------------------------------------------------------ P1
def test_p1_missing_terminal_and_colon_counts_terminal():
    cues = [cue("alpha beta gamma delta", wlist(
        ["alpha", "beta", "gamma", "delta"])),
        cue("the deep dive:", wlist(["the", "deep", "dive"]))]
    f, s, n = tsc.audit_json("a.json", json.dumps(doc(cues)), _cfg())
    p1 = [x for x in f if x["law"] == "P1"]
    assert len(p1) == 1 and p1[0]["cue"] == 0


def test_p1_allows_trailing_close_quote():
    f, s, n = tsc.audit_json("a.json", json.dumps(
        doc([cue('he said "stop!".', wlist(["he", "said", "stop"]))])),
        _cfg())
    assert "P1" not in laws(f)


def test_p1_short_cue_exempt():
    f, s, n = tsc.audit_json("a.json", json.dumps(
        doc([cue("deep dive", wlist(["deep", "dive"]))])), _cfg())
    assert "P1" not in laws(f)


# ------------------------------------------------------------------ P2
def test_p2_unbroken_breath_run():
    long_clause = " ".join(f"w{i}" for i in range(30))  # no breaks at all
    f, s, n = tsc.audit_json("a.json", json.dumps(
        doc([cue(long_clause + ".", wlist(long_clause.split()))])), _cfg())
    p2 = [x for x in f if x["law"] == "P2"]
    assert len(p2) == 1 and p2[0]["severity"] == "advisory"
    assert p2[0]["metrics"]["run_words"] >= 25


def test_p2_commas_break_the_run():
    text = ", ".join(f"w{i}" for i in range(30)) + "."
    f, s, n = tsc.audit_json("a.json", json.dumps(
        doc([cue(text, wlist(text.replace(",", "").split()))])), _cfg())
    assert "P2" not in laws(f)


# ------------------------------------------------------------------ M1
def test_m1_malformed_word_fail_closed():
    bad = [{"text": "alpha", "start_s": 0.0, "end_s": 0.4},
           "just-a-string",
           {"text": "beta"}]  # no timing keys at all
    f, s, n = tsc.audit_json("a.json", json.dumps(
        doc([cue("alpha beta gamma.", bad)])), _cfg())
    assert laws(f).count("M1") == 2
    assert s["malformed"] == 2


def test_m1_document_without_word_track():
    f, s, n = tsc.audit_json("a.json", json.dumps(
        {"cues": [{"text": "one, two.", "start_s": 0.0, "end_s": 1.0},
                  {"text": "three four five.", "start_s": 1.0,
                   "end_s": 2.0}]}), _cfg())
    m1 = [x for x in f if x["law"] == "M1"]
    assert len(m1) == 1 and m1[0]["cue"] == -1


def test_non_transcript_json_skipped():
    f, s, n = tsc.audit_json("cfg.json", json.dumps(
        {"threshold": 3, "name": "eval", "words": "twenty"}), _cfg())
    assert f == [] and s["skipped"] is True


# -------------------------------------------------------------- rc / CLI
def _cfg(**over):
    import argparse
    d = {"max_word_cps": 25.0, "max_window_wpm": 200.0, "window_words": 6,
          "min_words_for_terminal": 3, "max_unpunctuated_words": 25}
    d.update(over)
    return argparse.Namespace(**d)


def _mk_transcript(path):
    fast = {"text": "spectacular", "start_s": 0.0, "end_s": 0.06}
    write_json(path, doc([cue("wow spectacular amazing words here",
                              [fast] + wlist(["tail", "word", "end"]))]))
    return path


def test_rc_protected_before_existence():
    p = run_cli(["--root", "/home/jonathon/ZWork/whatever.json"])
    assert p.returncode == 3
    q = run_cli(["--files", "/home/jonathon/Probate/nope"])
    assert q.returncode == 3


def test_rc_no_inputs_and_unreadable(tmp_path):
    assert run_cli([]).returncode == 2
    ghost = tmp_path / "missing"
    ghost.mkdir()
    assert run_cli(["--files", str(ghost)]).returncode == 2


def test_rc_matrix_and_strict_flip(tmp_path):
    bad = _mk_transcript(tmp_path / "bad.json")
    clean = write_json(tmp_path / "clean.json", doc([
        cue("alpha beta gamma.", wlist(["alpha", "beta", "gamma"]))]))
    p = run_cli(["--files", str(bad)])
    assert p.returncode == 1
    q = run_cli(["--files", str(clean)])
    assert q.returncode == 0
    # advisory-only file: rc 0 default, rc 1 strict
    adv = write_json(tmp_path / "adv.json", doc([cue(
        " ".join(f"w{i}" for i in range(26)) + ".",
        wlist([f"w{i}" for i in range(26)], dur=0.45))]))
    assert run_cli(["--files", str(adv)]).returncode == 0
    assert run_cli(["--files", str(adv),
                    "--strict-advisories"]).returncode == 1


def test_determinism_two_json_out_identical(tmp_path):
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    for out in (a, b):
        run_cli(["--quiet", "--files", str(_mk_transcript(
            tmp_path / "t.json")), "--json-out", str(out)], expect_rc=1)
    assert a.read_bytes() == b.read_bytes()
    assert hashlib.md5(a.read_bytes()).hexdigest() == hashlib.md5(
        b.read_bytes()).hexdigest()


def test_json_payload_schema(tmp_path):
    p = run_cli(["--json", "--files", str(_mk_transcript(
        tmp_path / "t.json"))], expect_rc=1)
    d = json.loads(p.stdout)
    assert d["schema"] == "l3-portfolio/transcript-sync/v1"
    assert set(d["law_counts"]) == {"T1", "T2", "P1", "P2", "M1"}
    assert d["error_count"] >= 1
    assert d["findings"] == sorted(d["findings"], key=lambda f: (
        f["file"], f["cue"], f["law"]))


def test_reports_written(tmp_path):
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    run_cli(["--quiet", "--files", str(_mk_transcript(tmp_path / "t.json")),
             "--out", str(md), "--json-out", str(js)], expect_rc=1)
    assert "word_cps_spike" in md.read_text()
    assert json.loads(js.read_text())["files_audited"] == 1


# ---------------------------------------------------------- live witness
LIVE = REPO / "runs" / "caption-sync" / "caption-sync-v1" / "word-timeline.json"


def test_live_word_timeline_grades():
    if not LIVE.exists():
        import pytest
        pytest.skip("live caption-sync fixture absent")
    f, s, n = tsc.audit_json(str(LIVE), LIVE.read_text(), _cfg())
    assert s["skipped"] is False
    assert s["words"] > 0
