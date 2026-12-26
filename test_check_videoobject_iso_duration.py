#!/usr/bin/env python3
"""W358 (2026-12-26) — pins for tools/check_videoobject_iso_duration.py.

VideoObject JSON-LD manifest audit: strict ISO-8601 durations (schema.org
/Google video rich results require the PT..H..M..S form — developers.
google.com/search/docs/appearance/structured-data/video; schema.org/
VideoObject duration = ISO 8601 Duration) and absolute http(s)
thumbnailUrl. Synthetic fixtures only — tmp_path, NO site/ paths,
NO network, zero edits to site/page.html.
"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "videoobject_iso_duration_w358",
    ROOT / "tools" / "check_videoobject_iso_duration.py")
MOD = importlib.util.module_from_spec(_SPEC)
sys.modules["videoobject_iso_duration_w358"] = MOD
_SPEC.loader.exec_module(MOD)

SCHEMA = MOD.SCHEMA
FIXTURE = ROOT / "tools" / "check_videoobject_iso_duration_example.json"

GOOD = {"@type": "VideoObject", "name": "Clip A", "duration": "PT1M30S",
        "uploadDate": "2026-12-20",
        "thumbnailUrl": "https://e.com/a.webp",
        "contentUrl": "https://e.com/a.mp4"}


def _doc(*nodes):
    return json.dumps({"@context": "https://schema.org",
                       "@graph": list(nodes)})


def _audit(text, max_seconds=None):
    return MOD.audit_json("t.json", text, max_seconds)


def _laws(node, **kw):
    return [f["law"] for f in _audit(_doc(node), **kw)["findings"]]


# ---------------------------------------------------------------- parser

def test_parse_basic_values():
    assert MOD.parse_iso_duration("PT30S") == (30, False)
    assert MOD.parse_iso_duration("PT2H15M30S") == (8130, False)
    assert MOD.parse_iso_duration("P1DT2H") == (93600, False)
    assert MOD.parse_iso_duration("P2W") == (1209600, False)
    assert MOD.parse_iso_duration("PT1.5S") == (1.5, False)


def test_parse_month_vs_minute_sections():
    # time-section M = minutes; date-section M = calendar months
    assert MOD.parse_iso_duration("PT1M") == (60, False)
    assert MOD.parse_iso_duration("P1M") == (None, True)
    assert MOD.parse_iso_duration("P1Y2M3D") == (None, True)
    assert MOD.parse_iso_duration("P1MT5S") == (None, True)


def test_parse_rejects_non_iso():
    for bad in ("P", "PT", "P1DT", "120", "PT120", "PT1X", "PT1H30",
                "P1D2Y", "PT2M2M", "P2W1W", "PT1.5M30S", "-PT5S", "pT5S",
                "PT5S1M", "P1YT2T", "", " PT5S", "PT5S "):
        try:
            MOD.parse_iso_duration(bad)
        except MOD.DurationError:
            continue
        raise AssertionError("should reject %r" % bad)


def test_parse_rejects_non_string():
    for bad in (None, 270, 270.5, ["PT5S"]):
        try:
            MOD.parse_iso_duration(bad)
        except MOD.DurationError:
            continue
        raise AssertionError("should reject %r" % (bad,))


# ---------------------------------------------------------------- laws

def test_clean_graph_no_findings():
    res = _audit(_doc(GOOD))
    assert res["findings"] == []
    assert res["advisories"] == []
    assert res["counts"]["videoobjects_total"] == 1


def test_missing_and_zero_duration():
    n = dict(GOOD)
    del n["duration"]
    assert _laws(n) == ["D1"]
    n = dict(GOOD, duration="PT0S")
    assert _laws(n) == ["D3"]
    n = dict(GOOD, duration="270")
    assert _laws(n) == ["D2"]


def test_max_duration_hours_law_d4():
    assert _laws(GOOD, max_seconds=3600) == []          # 90s <= 1h
    assert _laws(GOOD, max_seconds=60) == ["D4"]        # 90s > 1min


def test_calendar_duration_is_advisory_only():
    n = dict(GOOD, duration="P1M")
    res = _audit(_doc(n))
    assert res["findings"] == []
    assert [a["law"] for a in res["advisories"]] == ["A1"]


def test_thumbnail_laws():
    n = dict(GOOD)
    del n["thumbnailUrl"]
    assert _laws(n) == ["T1"]
    n = dict(GOOD, thumbnailUrl=[])
    assert _laws(n) == ["T1"]
    n = dict(GOOD, thumbnailUrl=["https://e.com/a.webp", 42])
    assert _laws(n) == ["T2"]
    n = dict(GOOD, thumbnailUrl="/media/a.png")
    assert _laws(n) == ["T3"]
    n = dict(GOOD, thumbnailUrl="ftp://e.com/a.png")
    assert _laws(n) == ["T3"]


def test_thumbnail_raster_ext_advisory():
    res = _audit(_doc(dict(GOOD,
                           thumbnailUrl="https://e.com/thumb.html")))
    assert res["findings"] == []
    assert [a["law"] for a in res["advisories"]] == ["A2"]


def test_structural_laws():
    res = _audit(json.dumps({"@type": "WebSite", "name": "S"}))
    assert [f["law"] for f in res["findings"]] == ["J1"]
    res = _audit("{not json")
    assert [f["law"] for f in res["findings"]] == ["J2"]
    assert res["counts"]["J2"] == 1


def test_array_document_and_paths():
    doc = json.dumps([dict(GOOD, name="ok"),
                      dict(GOOD, name="bad", duration="PT90")])
    res = _audit(doc)
    assert res["counts"]["videoobjects_total"] == 2
    assert [f["path"] for f in res["findings"]] == ["[1]"]
    assert res["findings"][0]["law"] == "D2"


# ---------------------------------------------------------------- CLI

def test_cli_exit_codes(tmp_path, capsys):
    good = tmp_path / "good.json"
    good.write_text(_doc(GOOD), encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text(_doc(dict(GOOD, duration="PT90")), encoding="utf-8")
    assert MOD.main(["--quiet", str(good)]) == 0
    assert MOD.main(["--quiet", str(bad)]) == 1
    assert MOD.main(["--quiet", str(tmp_path / "missing.json")]) == 2


def test_cli_selfcheck_mode(capsys):
    assert MOD.main(["--selfcheck"]) == 0
    assert "SELFCHECK: ok" in capsys.readouterr().out


def test_cli_json_output(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text(_doc(GOOD), encoding="utf-8")
    assert MOD.main(["--json", str(bad)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == SCHEMA
    assert out["videoobjects_total"] == 1


def test_example_fixture_laws(capsys):
    """tools/..._example.json demonstrates D2 + T3, exit 1."""
    res = _audit(FIXTURE.read_text(encoding="utf-8"))
    laws = sorted({f["law"] for f in res["findings"]})
    assert laws == ["D2", "T3"]
    assert res["counts"]["videoobjects_total"] == 2
