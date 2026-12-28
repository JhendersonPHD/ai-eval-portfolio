"""Wave 310 — html_ext_link_scheme_gate_cli tests (blank x scheme joins).

Pins: L1 presence (case-insensitive tokens, rel="" fires, noreferrer-only
fires, area tag + line numbers), S2 compound (same anchor http:// + blank +
no noopener; https:// and // do NOT fire S2), S1 mixed host per page +
tree rollup, A1/A2 advisory census with non-fetch carve-out (W107 owns),
rc 0/1/2/3 incl. protected tree path-not-echoed + SFW fail-closed nothing
written, byte-determinism of --json-out. tmp_path fixtures only, offline.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import html_ext_link_scheme_gate_cli as gate  # noqa: E402

TOOL = REPO / "scripts" / "html_ext_link_scheme_gate_cli.py"


def laws(fs):
    return sorted(f["law"] for f in fs)


def test_l1_blank_missing_noopener():
    fs = gate.judge_page("p.html", """
<a href="https://x.example/a" TARGET="_BLANK">t</a>
<a href="https://x.example/b" target=_blank rel="noopener">ok</a>
<a href="https://x.example/c" target="_blank" rel="">empty rel</a>
<a href="https://x.example/d" target="_blank" rel="noreferrer">nr</a>
<a href="https://x.example/e" target="_blank" rel="NoOpener">ci</a>
<map><area href="https://x.example/f" target="_blank"></map>""")
    l1 = [f for f in fs if f["law"] == "L1"]
    assert len(l1) == 4 and all(f["severity"] == "error" for f in l1)
    assert {f["line"] for f in l1} == {2, 4, 5, 7}  # noopener case-insens


def test_s2_compound_insecure_newtab():
    fs = gate.judge_page("p.html", """
<a href="http://v.example/x" target="_blank">bad</a>
<a href="HTTP://V.EXAMPLE/y" target="_blank" rel="nofollow">upper</a>
<a href="http://v.example/z" target="_blank" rel="noopener">safe</a>
<a href="http://v.example/w">plain http no blank</a>
<a href="//cdn.example/v.svg" target="_blank">proto no noopener</a>""")
    assert laws(fs) == ["A1", "L1", "L1", "L1", "S2", "S2"]
    # // href co-files L1 but never S2 (scheme inherited, not plaintext)
    a1 = [f for f in fs if f["law"] == "A1"][0]
    assert "cdn.example" in a1["detail"]
    assert [f["line"] for f in fs if f["law"] == "S2"] == [2, 3]


def test_s1_mixed_host_and_tree_rollup(tmp_path):
    (tmp_path / "one.html").write_text("""
<a href="https://docs.example/g">ok</a>
<a href="http://docs.example/h">downgrade</a>
<a href="https://other.example/i">solo https</a>""")
    rep = gate.audit_roots([tmp_path], [], [])
    s1 = [f for f in rep["findings"] if f["law"] == "S1"]
    assert s1[0]["line"] == 2  # min offending line across both schemes
    assert rep["summary"]["tree_mixed_scheme_hosts"] == ["docs.example"]
    # host split across pages: no per-page S1, but the tree rollup keeps it
    (tmp_path / "two.html").write_text(
        '<a href="http://docs.example/j">a</a>')
    (tmp_path / "three.html").write_text(
        '<a href="https://solo.example/k">a</a>')
    rep2 = gate.audit_roots([tmp_path], [], [])
    s1b = [f for f in rep2["findings"] if f["law"] == "S1"]
    assert len(s1b) == 1  # still only one.html mixes
    assert rep2["summary"]["tree_mixed_scheme_hosts"] == ["docs.example"]


def test_advisories_nonfetch_and_relative():
    fs = gate.judge_page("p.html", """
<a href="mailto:x@example.com" target="_blank">mail</a>
<a href="tel:+15551234567" target="_blank">tel</a>
<a href="/relative/page.html" target="_blank">rel</a>
<a href="#sec" target="_blank">frag</a>""")
    assert laws(fs) == ["A2", "A2"]  # relative/frag never L1 (W107 carve)


def test_cli_rc_determinism_failclosed(tmp_path):
    (tmp_path / "bad.html").write_text(
        '<a href="http://e1.example/x" target="_blank">go</a>')
    assert gate.main(["--root", str(tmp_path), "--quiet"]) == 1
    out = tmp_path / "r.json"
    assert gate.main(["--root", str(tmp_path), "--quiet",
                      "--json-out", str(out)]) == 1
    first = out.read_bytes()
    gate.main(["--root", str(tmp_path), "--quiet", "--json-out", str(out)])
    assert out.read_bytes() == first  # byte-deterministic

    clean = tmp_path / "c"
    clean.mkdir()
    (clean / "ok.html").write_text(
        '<a href="https://e2.example/y" target="_blank" rel="noopener">'
        'ok</a>')
    assert gate.main(["--root", str(clean), "--quiet"]) == 0
    # advisories alone: rc 0, flips to 1 under --strict-advisories
    (clean / "p.html").write_text('<a href="//cdn.example/a">x</a>')
    assert gate.main(["--root", str(clean), "--quiet"]) == 0
    assert gate.main(["--root", str(clean), "--quiet",
                      "--strict-advisories"]) == 1
    assert gate.main(["--root", str(tmp_path / "nope"), "--quiet"]) == 2

    proc = subprocess.run([sys.executable, str(TOOL), "--root",
                           "/home/jonathon/ZWork", "--quiet"],
                          capture_output=True, text=True)
    assert proc.returncode == 3
    assert "ZWork" not in proc.stdout and "ZWork" not in proc.stderr

    (tmp_path / "sfw.html").write_text("<a href='https://x.example/erotic'>"
                                       "x</a>")
    jout = tmp_path / "never.json"
    assert gate.main(["--root", str(tmp_path), "--quiet",
                      "--json-out", str(jout)]) == 3
    assert not jout.exists()
