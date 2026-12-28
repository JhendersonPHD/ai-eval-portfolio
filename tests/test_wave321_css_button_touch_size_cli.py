"""W321: css_button_touch_size_cli.py — static CSS/HTML 44x44 touch audit.

Offline: subprocess CLI over tmp_path fixtures only. Laws:
S1 fixed-axis under floor (error), S2 no declared height, line-box estimate
(advisory), S3 breach driven by !important (error), S4 inline style
attribute breach (error), A1 boundary band floor-ceil <= hit < floor
(advisory). rc: 0 clean, 1 findings, 2 bad knobs, 3 protected path.
"""
import json
import subprocess
import sys
from pathlib import Path

CLI = (Path(__file__).resolve().parents[1] / "scripts"
       / "css_button_touch_size_cli.py")


def run(root, *extra):
    return subprocess.run([sys.executable, str(CLI), "--root", str(root),
                           "--json", *extra],
                          capture_output=True, text=True, timeout=60)


def write(tmp_path, name, text):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def payload(tmp_path, *extra):
    r = run(tmp_path, *extra)
    assert r.returncode in (0, 1), r.stderr
    return r, json.loads(r.stdout)


def by_code(p, code):
    return [f for f in p["findings"] if f["code"] == code]


def test_fixed_axis_breach_rescue_and_exemptions(tmp_path):
    # S1 on a sized button; padding rescues content-box (30+16=46);
    # border-box denies the rescue (30 stays 30); plain <a> is inline-exempt;
    # descendant selector .card .close is audited on the SUBJECT.
    write(tmp_path, "a.css", """
.icon-btn { height: 28px; width: 28px; }
.pad-btn  { height: 30px; padding: 8px 10px; }
.bb-btn   { box-sizing: border-box; height: 30px; padding: 8px 10px; }
a.plain   { color: blue; }
.card .close { width: 18px; height: 18px; }
""")
    r, p = payload(tmp_path)
    assert r.returncode == 1
    sels = {(f["selector"], f["axis"]) for f in p["findings"]}
    assert (".icon-btn", "height") in {(f["selector"], f["axis"])
                                       for f in by_code(p, "S1")}
    assert (".bb-btn", "height") in {(f["selector"], f["axis"])
                                     for f in by_code(p, "S1")}
    assert (".pad-btn", "height") not in sels      # padding rescue worked
    assert (".card .close", "height") in sels   # subject-axis audit
    assert p["census"]["link_inline_exempt"] == 1
    assert p["census"]["compliant"] == 1           # the rescued rule


def test_important_linebox_band_and_strict_advisories(tmp_path):
    write(tmp_path, "b.css", """
.lock-btn { height: 20px !important; }
button.plain { font-size: 12px; }
button.plain:hover { font-size: 11px; }
.toggle[aria-pressed="true"] { background: red; }
input[type=text] { height: 43px; }
""")
    r, p = payload(tmp_path)
    assert r.returncode == 1
    assert [f["selector"] for f in by_code(p, "S3")] == [".lock-btn"]
    assert all(f["selector"] != ".lock-btn" for f in by_code(p, "S1"))
    s2 = by_code(p, "S2")            # 12*1.2=14.4 < 42 -> line-box law
    assert [f["selector"] for f in s2] == ["button.plain"]  # states skipped
    assert s2[0]["severity"] == "advisory"
    a1 = by_code(p, "A1")            # 43 in [44-2, 44) boundary band
    assert [f["selector"] for f in a1] == ["input[type=text]"]
    # advisories alone pass rc; --strict-advisories flips to 1
    solo = tmp_path / "solo"
    write(solo, "a.css", "button.plain { font-size: 20px; }\n")
    r3, p3 = payload(solo)
    assert r3.returncode == 0 and by_code(p3, "S2")
    r4 = run(solo, "--strict-advisories")
    assert r4.returncode == 1


def test_knob_validation_and_vacuous_floor(tmp_path):
    write(tmp_path, "c.css", ".x-btn { height: 30px; }\n")
    for bad in (["--floor", "0"], ["--floor", "-4"], ["--ceil-px", "-1"],
                ["--root-font-px", "0"], ["--max-examples", "0"]):
        r = run(tmp_path, *bad)
        assert r.returncode == 2, (bad, r.stdout, r.stderr)
    # legal-but-micro floor: no control is under 4px -> clean 0
    r = run(tmp_path, "--floor", "4")
    assert r.returncode == 0, r.stdout
    r = run(tmp_path / "nope-does-not-exist")
    assert r.returncode == 2


def test_protected_path_guard(tmp_path):
    r = subprocess.run([sys.executable, str(CLI), "--file",
                        "/home/jonathon/ZWork/l2/site/x.css", "--json"],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 3
    assert "protected" in r.stderr.lower()
    write(tmp_path, "ok.css", ".ok-btn { height: 48px; }\n")
    r = run(tmp_path)  # normal root unaffected by the guard
    assert r.returncode == 0, r.stdout


def test_html_inline_style_media_and_percent(tmp_path):
    write(tmp_path, "d.html", """<!doctype html>
<html><head>
<style>
  .save-btn { height: 26px; }
@media (max-width: 600px) {
  .mobile-btn { height: 36px; }
}
  .pct-btn { height: 50%; }
</style>
</head><body>
<button style="height:48px">ok</button>
<button class="y" style="box-sizing:border-box;height:30px;padding:12px">bb</button>
<button style="height:20px !important">imp</button>
<a href="/h">plain</a>
</body></html>
""")
    r, p = payload(tmp_path)
    assert r.returncode == 1
    assert p["census"]["html_inline_scanned"] >= 3
    s4 = by_code(p, "S4")
    assert [f["selector"] for f in s4] == ["button.y"]   # border-box: no rescue
    assert any(f["file"] == "d.html" for f in by_code(p, "S3"))  # inline !imp
    # <style>-block rules keep absolute HTML line numbers
    st = next(f for f in p["findings"] if f["selector"] == ".save-btn")
    assert st["line"] == 4
    mob = next(f for f in p["findings"] if f["selector"] == ".mobile-btn")
    assert mob["media"].startswith("@media") and mob["line"] == 6
    # percent height: never asserted, counted as skipped
    assert p["census"]["percent_dim_skipped"] >= 1
    assert all(f["selector"] != ".pct-btn" for f in p["findings"])
