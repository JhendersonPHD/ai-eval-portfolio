"""Offline tests for port_caption_wrap_cli (W469). tmp_path only, no network."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
CLI = HERE / "port_caption_wrap_cli.py"
spec = importlib.util.spec_from_file_location("pcw", CLI)
pcw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pcw)


def run(args, cwd=None):
    return subprocess.run([sys.executable, str(CLI)] + args,
                          capture_output=True, text=True, cwd=cwd)


def srt(cues, sep="\n", trail="\n"):
    blocks = []
    for i, (ts, text) in enumerate(cues, 1):
        blocks.append(str(i) + sep + ts + sep + text)
    return (("\n\n" if sep == "\n" else "\r\n\r\n").join(blocks)
            + trail).encode("utf-8")


TS_A = "00:00:01,000 --> 00:00:03,000"


def test_1_parse_structural_laws_and_preservation(tmp_path):
    # X1: bad timestamp line; X2: wrong declared index; BOM + CRLF kept by emit
    bad = ("1\r\n00:00:01,000 -> 00:00:02,000\r\nhello\r\n\r\n"
           "5\r\n00:00:02,000 --> 00:00:04,000\r\nworld\r\n").encode("utf-8")
    bad = b"\xef\xbb\xbf" + bad
    f = tmp_path / "bad.srt"
    f.write_bytes(bad)
    r = run([str(f), "--profile", "16x9", "--json"])
    assert r.returncode == 1, r.stderr
    d = json.loads(r.stdout)
    laws = {x["law"] for x in d["findings"]}
    assert {"X1", "X2"} <= laws, d["findings"]
    out_dir = tmp_path / "em"
    r2 = run([str(f), "--profile", "16x9", "--emit-wrapped", str(out_dir)])
    assert r2.returncode == 1  # emitted source still flags original file
    got = (out_dir / "bad.srt").read_bytes()
    assert got.startswith(b"\xef\xbb\xbf"), "BOM lost"
    assert b"\r\n" in got, "CRLF lost"
    assert b"00:00:01,000 -> 00:00:02,000" in got, "raw ts line not preserved"


def test_2_wrap_quality_laws_fire_and_clean_passes(tmp_path):
    lines42 = "The quick brown fox jumps over the lazy dog again today"  # 53
    orphans = "40 chars padding padding padding padding padding end"
    cue_orphan = "%s\n%s" % ("So what", "is the rest of this second line here")
    # craft a cue whose line 2 begins with a comma
    f = tmp_path / "q.srt"
    f.write_bytes(srt([
        (TS_A, lines42),                                     # W1 (+W7)
        (TS_A, cue_orphan),                                  # W2
        (TS_A, "abc def, ghi"),                              # clean
    ]))
    r = run([str(f), "--profile", "16x9", "--json"])
    assert r.returncode == 1
    d = json.loads(r.stdout)
    per = {}
    for x in d["findings"]:
        per.setdefault(x["cue"], set()).add(x["law"])
    assert "W1" in per[1] and "W7" in per[1], per
    assert "W2" in per[2], per
    assert 3 not in per or per[3] <= {"W3", "W6", "A1"}, per
    # dangling: break before word starting with comma is impossible in wrap,
    # but a hand-broken cue must be caught by W4
    f2 = tmp_path / "d.srt"
    f2.write_bytes(srt([(TS_A, "sentence ends here now, and the tail\n"
                                 "follows with leading junk")]))
    r = run([str(f2), "--profile", "16x9", "--json"])
    d = json.loads(r.stdout)
    assert not any(x["law"] == "W4" for x in d["findings"])
    f3 = tmp_path / "d2.srt"
    f3.write_bytes(srt([(TS_A, "sentence ends here now\n"
                               ", and the tail follows with leading junk")]))
    r = run([str(f3), "--profile", "16x9", "--json"])
    d = json.loads(r.stdout)
    assert any(x["law"] == "W4" for x in d["findings"]), d["findings"]
    assert orphans  # keep literal referenced


def test_3_profiles_916_budget_and_max_lines(tmp_path):
    longv = "vertical phone captions need far fewer characters per"
    f = tmp_path / "p.srt"
    f.write_bytes(srt([(TS_A, longv)]))  # 49 chars: >25, <=42? no, 49>42 too
    r = run([str(f), "--profile", "16x9", "--json"])
    d = json.loads(r.stdout)
    assert any(x["law"] in ("W1", "W7") for x in d["findings"])
    # 33-char line: passes 16x9, fails 9x16
    mid = "thirty-three chars here aaaaaaa"  # 31
    f2 = tmp_path / "p2.srt"
    assert len(mid) <= 42 and len(mid) > 25
    f2.write_bytes(srt([(TS_A, mid)]))
    r = run([str(f2), "--profile", "16x9", "--json"])
    assert r.returncode == 0, r.stdout
    r = run([str(f2), "--profile", "9x16", "--json"])
    assert r.returncode == 1
    d = json.loads(r.stdout)
    assert any(x["law"] == "W7" for x in d["findings"])
    # budget override + max-lines relief on a 3-line cue
    f3 = tmp_path / "p3.srt"
    body = "aa bb cc dd\n" + "ee ff gg\n" + "hh ii jj kk ll mm nn"
    cues3 = [(TS_A, body)]
    f3.write_bytes(srt(cues3))
    r = run([str(f3), "--profile", "9x16", "--json"])
    assert r.returncode == 1  # 3 lines > 2
    r = run([str(f3), "--profile", "9x16", "--max-lines", "3", "--json"])
    assert r.returncode == 0, r.stdout


def test_4_formatter_wrap_properties_and_roundtrip(tmp_path):
    t = "Evaluating frontier models on production traces is hard when judges drift"
    w = pcw.wrap_text(t, 42, 2)
    assert w and len(w) == 2 and all(len(x) <= 42 for x in w)
    assert len(w[0].split()) > 2  # never a one/two-word orphan top
    assert w[0] + " " + w[1] == t  # lossless
    # balanced split where budget allows both halves under 42
    b = pcw.wrap_text("Evaluating frontier models on production traces is "
                      "hard when the judge drifts", 42, 2)
    assert b and abs(len(b[0]) - len(b[1])) <= 6, b
    # wrappable when each long word fits under budget; lossless
    s = pcw.wrap_text("supercalifragilisticexpialidocious andthenanother"
                      "monsterwordhere ok", 42, 2)
    assert s == ["supercalifragilisticexpialidocious",
                 "andthenanothermonsterwordhere ok"], s
    # single unbreakable word longer than budget => honestly unfixed
    assert pcw.wrap_text("x" * 45, 42, 2) is None
    assert pcw.wrap_text("tiny", 42, 2) == ["tiny"]
    # emit roundtrip: re-wrap then re-audit is clean (idempotent)
    f = tmp_path / "in.srt"
    f.write_bytes(srt([(TS_A, t)]))
    out = tmp_path / "out"
    r = run([str(f), "--profile", "16x9", "--emit-wrapped", str(out)])
    assert r.returncode == 1  # source violates
    r2 = run([str(out / "in.srt"), "--profile", "16x9", "--json"])
    assert r2.returncode == 0, r2.stdout
    r3 = run([str(out / "in.srt"), "--profile", "16x9",
              "--emit-wrapped", str(tmp_path / "out2")])
    assert r3.returncode == 0, r3.stdout  # clean file re-emits clean
    assert (tmp_path / "out2" / "in.srt").read_text() == \
        (out / "in.srt").read_text(), "formatter not idempotent"


def test_5_determinism_strict_and_rc2(tmp_path):
    f = tmp_path / "z.srt"
    f.write_bytes(srt([("00:00:01,000 --> 00:00:01,200",
                        "short"),
                       ("00:00:02,000 --> 00:00:03,000",
                        "This one-line caption exceeds the forty-two budget "
                        "for landscape exports")]))
    a = run([str(tmp_path), "--json", "--quiet"])
    b = run([str(tmp_path), "--json", "--quiet"])
    assert a.stdout == b.stdout and a.returncode == b.returncode
    d = json.loads(a.stdout)
    # 53-char line + 0.2s window -> A1 advisory present, not error w/o strict
    assert d["counts"]["A1"] >= 1
    assert a.returncode == 1  # W1/W7 error on cue 2
    s = run([str(f), "--profile", "16x9", "--cps-cap", "0", "--json"])
    assert s.returncode == 1
    r2a = run(["/nope", "--json"])
    assert r2a.returncode == 2
    r2b = run([str(f), "--max-line-chars", "30", "--json"])  # profile both
    assert r2b.returncode == 2
    empty = tmp_path / "emptydir"
    empty.mkdir()
    r2c = run([str(empty), "--json"])
    assert r2c.returncode == 2
