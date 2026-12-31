#!/usr/bin/env python3
"""W341 mm2 — behaviour tests for css_breakpoint_device_ladder_cli.py.

Offline, tmp_path fixtures only. Every test asserts DEVICE-level behaviour
(which real width fires which query), not line anchors or source text.
Fixtures live in a ``site/`` subdir so --json-out is never inside a scanned
root (that guard is itself tested). Import mirrors the W340 convention:
load the script by path so Pyright needs no sys.path guess.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "cbl", ROOT / "scripts" / "css_breakpoint_device_ladder_cli.py")
assert _spec and _spec.loader
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def run(argv):
    return mod.main(argv)


def css(base: Path, text: str, name: str = "t.css") -> Path:
    base.mkdir(exist_ok=True)
    p = base / name
    p.write_text(text, encoding="utf-8")
    return p


# ---------------------------------------------------------- interval math


def test_matches_boundary_semantics():
    # inclusive min-width at exactly 600 fires; strict (width > 600) does not.
    incl = {"lo": 600.0, "lo_strict": False, "hi": None, "hi_strict": False}
    strict = {"lo": 600.0, "lo_strict": True, "hi": None, "hi_strict": False}
    assert mod.matches(incl, 600)
    assert not mod.matches(strict, 600)
    assert mod.matches(strict, 600.5)
    maxincl = {"lo": None, "lo_strict": False, "hi": 500.0, "hi_strict": False}
    assert mod.matches(maxincl, 500)
    assert not mod.matches(maxincl, 501)


def test_intersect_empty_and_point():
    empty = mod.intersect([{"lo": 900.0, "lo_strict": False, "hi": None,
                            "hi_strict": False},
                           {"lo": None, "lo_strict": False, "hi": 600.0,
                            "hi_strict": False}])
    assert empty is None
    point = mod.intersect([{"lo": 600.0, "lo_strict": False, "hi": None,
                            "hi_strict": False},
                           {"lo": None, "lo_strict": False, "hi": 600.0,
                            "hi_strict": False}])
    assert point == {"lo": 600.0, "lo_strict": False, "hi": 600.0,
                     "hi_strict": False}
    strict_point = mod.intersect([{"lo": 600.0, "lo_strict": True,
                                   "hi": None, "hi_strict": False},
                                  {"lo": None, "lo_strict": False,
                                   "hi": 600.0, "hi_strict": False}])
    assert strict_point is None  # (width>600) and (max-width:600px) = empty


def test_rem_units_counted_by_authored_unit(tmp_path):
    # 23.4375rem == 375px at root 16: integral after conversion, but the CSS
    # WAS authored in rem — the census must count the unit, not integrality.
    f = css(tmp_path / "site", "@media (min-width: 23.4375rem) { .a {} }")
    out = tmp_path / "o.json"
    run(["--file", str(f), "--ladder", "n374=374", "--ladder",
         "n375=375", "--json-out", str(out), "--phone-max-px", "900"])
    rep = json.loads(out.read_text())
    assert rep["census"]["rem_bounds"] == 1
    assert rep["census"]["queries"] == 1
    # 375 exactly on the inclusive min bound fires; 374 is a fallthrough
    # rung — with only one rung below and none firing, M1 needs BOTH sides,
    # so the histogram is the honest proof of the conversion.
    assert rep["ladder_histogram"]["375"]["files_firing"] == 1
    assert rep["ladder_histogram"]["374"]["files_firing"] == 0


def test_chained_mq4_range_parsed_once(tmp_path):
    # (600px <= width <= 900px) must become ONE band query, not two bounds;
    # 600/750/900 are on-ladder so A1 stays silent, and the 500 rung below /
    # 1000 rung above never fire (no firing neighbour) so M1 stays silent:
    # a clean file is the honest proof of correct chained-range parsing.
    f = css(tmp_path / "site", "@media (600px <= width <= 900px) { .c {} }",
            name="chain.css")
    out = tmp_path / "chain.json"
    run(["--file", str(f), "--ladder", "n500=500", "--ladder",
         "n600=600", "--ladder", "n750=750", "--ladder", "n900=900",
         "--ladder", "n1000=1000", "--phone-max-px", "900",
         "--json-out", str(out)])
    rep = json.loads(out.read_text())
    assert rep["census"]["queries"] == 1
    hist = rep["ladder_histogram"]
    assert hist["750"]["files_firing"] == 1
    assert hist["500"]["files_firing"] == 0
    assert hist["1000"]["files_firing"] == 0
    assert rep["findings"] == []


# ------------------------------------------------------------- law M1


def test_m1_phone_fallthrough_is_error(tmp_path):
    # ladder fires below (320<hi340) and above (min380) but not at 360/375.
    f = css(tmp_path / "site",
            "@media (max-width: 340px) { .a {} }\n"
            "@media (min-width: 380px) { .b {} }\n")
    out = tmp_path / "o.json"
    rc = run(["--file", str(f), "--json-out", str(out)])
    rep = json.loads(out.read_text())
    m1 = [x for x in rep["findings"] if x["law"] == "M1"]
    widths = sorted(int(x["width_px"]) for x in m1)
    assert widths == [360, 375]
    assert all(x["severity"] == "error" for x in m1)
    assert rc == 1


def test_m1_tablet_fallthrough_is_advisory_not_error(tmp_path):
    # fallthrough at 834 only: phone ladder all covered, tablet gap.
    f = css(tmp_path / "site",
            "@media (max-width: 800px) { .a {} }\n"
            "@media (min-width: 900px) { .b {} }\n", name="m1t.css")
    out = tmp_path / "o.json"
    rc = run(["--file", str(f), "--ladder", "p390=390", "--ladder",
              "t768=768", "--ladder", "t834=834", "--ladder", "t1024=1024",
              "--phone-max-px", "500", "--json-out", str(out)])
    rep = json.loads(out.read_text())
    m1 = [x for x in rep["findings"] if x["law"] == "M1"]
    assert [int(x["width_px"]) for x in m1] == [834]
    assert m1[0]["severity"] == "advisory"
    assert rc == 0  # advisory-only passes at default strictness


# ------------------------------------------------------------- law M2


def test_m2_requires_distinct_min_and_max_queries(tmp_path):
    # A SINGLE band query is NOT a double fire (intentional per brief).
    f = css(tmp_path / "site",
            "@media (min-width: 320px) and (max-width: 480px) { .a {} }")
    out = tmp_path / "o.json"
    run(["--file", str(f), "--json-out", str(out)])
    rep = json.loads(out.read_text())
    assert [x for x in rep["findings"] if x["law"] == "M2"] == []


def test_m2_mixed_posture_phone_widths_error(tmp_path):
    f = css(tmp_path / "site",
            "@media (min-width: 360px) { .p {} }\n"
            "@media (max-width: 500px) { .q {} }\n", name="m2.css")
    out = tmp_path / "o.json"
    rc = run(["--file", str(f), "--json-out", str(out)])
    rep = json.loads(out.read_text())
    m2 = [x for x in rep["findings"] if x["law"] == "M2"]
    # 360/375/390/414/440 are all inside both bands
    assert sorted(int(x["width_px"]) for x in m2) == [360, 375, 390, 414, 440]
    assert all(x["severity"] == "error" for x in m2)
    assert rc == 1


# ------------------------------------------------------------- law M3


def test_m3_phantom_phone_band(tmp_path):
    # max-width 319.5px aims below the whole phone ladder (starts 320): no
    # ladder phone width matches the high bound. The min-width:320 sibling
    # keeps the file firing, isolating M3 from M1 noise.
    f = css(tmp_path / "site",
            "@media (max-width: 319.5px) { .a {} }\n"
            "@media (min-width: 320px) { .b {} }\n")
    out = tmp_path / "o.json"
    run(["--file", str(f), "--json-out", str(out)])
    rep = json.loads(out.read_text())
    m3 = [x for x in rep["findings"] if x["law"] == "M3"]
    assert len(m3) == 1
    assert m3[0]["severity"] == "advisory"
    assert m3[0]["width_px"] == 319.5


def test_m3_not_fired_when_band_hits_ladder_rung(tmp_path):
    # max-width 320 DOES hit the 320 ladder rung: no M3.
    f = css(tmp_path / "site",
            "@media (max-width: 320px) { .a {} }\n"
            "@media (min-width: 361px) { .b {} }\n", name="h.css")
    out = tmp_path / "o.json"
    run(["--file", str(f), "--json-out", str(out)])
    rep = json.loads(out.read_text())
    assert [x for x in rep["findings"] if x["law"] == "M3"] == []


# ------------------------------------------------------------- law A1


def test_a1_off_ladder_once_per_value(tmp_path):
    f = css(tmp_path / "site",
            "@media (min-width: 950px) { .a {} }\n"
            "@media (min-width: 950px) { .b {} }\n")  # same value twice
    out = tmp_path / "o.json"
    run(["--file", str(f), "--json-out", str(out)])
    rep = json.loads(out.read_text())
    a1 = [x for x in rep["findings"] if x["law"] == "A1"]
    assert len(a1) == 1
    assert a1[0]["width_px"] == 950.0
    assert a1[0]["severity"] == "advisory"


def test_a1_never_fires_for_ladder_values(tmp_path):
    f = css(tmp_path / "site", "@media (min-width: 768px) { .c {} }",
            name="g.css")
    out = tmp_path / "o.json"
    run(["--file", str(f), "--json-out", str(out)])
    rep = json.loads(out.read_text())
    assert [x for x in rep["findings"] if x["law"] == "A1"] == []


# ------------------------------------------------------- html + posture


def test_inline_style_scanned_and_commas_are_union(tmp_path):
    # comma list = union: (max-width:360px), (min-width:1200px) — 320/360 and
    # 1280/1440 fire; everything between falls through with both sides
    # firing => M1 rows expected, arms correct in the histogram.
    p = tmp_path / "site" / "page.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        "<html><head>\n<style>\n"
        "@media (max-width: 360px), (min-width: 1200px) { .u {} }\n"
        "</style></head><body></body></html>\n", encoding="utf-8")
    out = tmp_path / "o.json"
    run(["--file", str(p), "--json-out", str(out)])
    rep = json.loads(out.read_text())
    hist = rep["ladder_histogram"]
    assert hist["360"]["files_firing"] == 1
    assert hist["1280"]["files_firing"] == 1
    assert hist["768"]["files_firing"] == 0
    laws = {x["law"] for x in rep["findings"]}
    assert "M1" in laws  # tablet/desktop widths fall between the union arms


def test_posture_census(tmp_path):
    site = tmp_path / "site"
    css(site, "@media (min-width: 360px) { .a {} }", name="mf.css")
    css(site, "@media (max-width: 700px) { .b {} }", name="df.css")
    css(site, "@media (min-width: 360px) { .c {} }\n"
              "@media (max-width: 1400px) { .d {} }\n", name="mx.css")
    out = tmp_path / "o.json"  # outside the scanned root (guard is rc2)
    run(["--root", str(site), "--json-out", str(out)])
    rep = json.loads(out.read_text())
    post = rep["census"]["postures"]
    assert post["mobile-first"] >= 1 and post["desktop-first"] >= 1 \
        and post["mixed"] >= 1


def test_unsatisfiable_counted_not_convicted(tmp_path):
    # (min-width:900px) and (max-width:600px) is dead CSS: W320 E1 owns it.
    f = css(tmp_path / "site",
            "@media (min-width: 900px) and (max-width: 600px) { .d {} }\n"
            "@media (min-width: 360px) { .l {} }\n")
    out = tmp_path / "o.json"
    rc = run(["--file", str(f), "--json-out", str(out)])
    rep = json.loads(out.read_text())
    assert rep["census"]["unsatisfiable"] == 1
    assert rep["counts"]["errors"] == 0  # never convicted here
    assert rc == 0


# ------------------------------------------------------------ exit codes


def test_rc2_paths(tmp_path):
    assert run(["--root", str(tmp_path / "nope")]) == 2
    js = tmp_path / "x.js"
    js.write_text("{}", encoding="utf-8")
    assert run(["--file", str(js)]) == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / "a.css").write_text("/* nothing */", encoding="utf-8")
    assert run(["--root", str(empty)]) == 2   # vacuous / zero queries
    f = css(tmp_path / "site", "@media (min-width: 360px) { .a {} }",
            name="ok.css")
    assert run(["--file", str(f), "--max-examples", "0"]) == 2
    assert run(["--file", str(f), "--ladder", "oops"]) == 2
    site = tmp_path / "site"
    out = site / "o.json"   # output inside scanned root: self-poison guard
    assert run(["--root", str(site), "--json-out", str(out)]) == 2


def test_rc3_boundary_never_echoes(capsys):
    assert run(["--root", "/home/jonathon/ZWork"]) == 3
    assert run(["--root", "192.168.1.20/css"]) == 3
    err = capsys.readouterr().err
    assert "/home/jonathon/ZWork" not in err
    assert "192.168.1.20" not in err


def test_strict_advisories_flips_and_output_deterministic(tmp_path):
    f = css(tmp_path / "site", "@media (min-width: 950px) { .a {} }")
    assert run(["--file", str(f)]) == 0        # A1 advisory only
    assert run(["--file", str(f), "--strict-advisories"]) == 1
    j1, m1 = tmp_path / "a.json", tmp_path / "a.md"
    run(["--file", str(f), "--json-out", str(j1), "--md-out", str(m1)])
    run(["--file", str(f), "--json-out", str(j1), "--md-out", str(m1)])
    j2, m2 = tmp_path / "b.json", tmp_path / "b.md"
    run(["--file", str(f), "--json-out", str(j2), "--md-out", str(m2)])
    assert j1.read_bytes() == j2.read_bytes()
    assert m1.read_text().splitlines()[2:] == m2.read_text().splitlines()[2:]


def test_comments_never_fire(tmp_path):
    f = css(tmp_path / "site",
            "/* @media (max-width: 319.5px) { .ghost {} } */\n"
            "@media (min-width: 320px) { .real {} }\n")
    out = tmp_path / "o.json"
    run(["--file", str(f), "--json-out", str(out)])
    rep = json.loads(out.read_text())
    assert [x for x in rep["findings"] if x["law"] == "M3"] == []
    assert rep["census"]["queries"] == 1
