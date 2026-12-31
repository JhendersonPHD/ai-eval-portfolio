#!/usr/bin/env python3
"""W351 (ft5, 2026-12-23) — pins for tools/check_video_object_parity.py.

VideoObject JSON-LD thumbnail parity: every embedded VideoObject MUST
declare duration, uploadDate, thumbnailUrl and contentUrl (Google video
rich-result required fields — brandstory.in/blogs/video-schema;
foxcue.com/video-seo/videoobject-schema; frontendchecklist.io/rules/seo/
video), duration must be an ISO-8601 duration, uploadDate an ISO-8601
date, and the JSON-LD thumbnailUrl MUST match the poster of the embedded
<video> whose src equals contentUrl (rich result == page). Synthetic
fixtures only — tmp_path, NO dogfood paths.
"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "video_object_parity_w351",
    ROOT / "tools" / "check_video_object_parity.py")
MOD = importlib.util.module_from_spec(_SPEC)
sys.modules["video_object_parity_w351"] = MOD
_SPEC.loader.exec_module(MOD)

SCHEMA = MOD.SCHEMA
FIXTURE = ROOT / "tools" / "check_video_object_parity_example.html"

BASE_NODE = {"@type": "VideoObject", "name": "Clip A", "duration": "PT30S",
             "uploadDate": "2026-12-20",
             "thumbnailUrl": "media/a.webp", "contentUrl": "media/a.mp4"}
BASE_VIDEO = '<video src="media/a.mp4" poster="media/a.webp"></video>'


def _audit(html: str):
    return MOD.audit_text("t.html", html)


def _block(node):
    return '<script type="application/ld+json">\n%s\n</script>' % json.dumps(
        node)


def _audit_page(node=None, video=BASE_VIDEO):
    n = dict(BASE_NODE if node is None else node)
    html = (video + "\n" if video else "") + _block(n)
    return _audit(html)


def _laws_page(**over):
    node = dict(BASE_NODE)
    for k, v in over.items():
        if v is None:
            node.pop(k, None)
        else:
            node[k] = v
    return [f["law"] for f in _audit_page(node=node)["findings"]]


def _write(tmp_path, html, name):
    p = tmp_path / name
    p.write_text(html, encoding="utf-8")
    return str(p)


# P1 — fixture census: 4 ld+json blocks, 4 VideoObjects (two inside a
# @graph container, one block a parse error); J0x1 V1x1 V2x1 V3x1 V5x1
# V6x1 P1x1 = 7 findings; A1x2 A2x1 advisories.
def test_p1_fixture_census():
    res = MOD.audit_paths([str(FIXTURE)])
    f = res["files"][0]
    assert res["blocks_total"] == 4
    assert res["videoobjects_total"] == 4
    assert res["by_law"] == {"J0": 1, "V1": 1, "V2": 1, "V3": 1, "V4": 0,
                             "V5": 1, "V6": 1, "P1": 1}
    assert res["advisories"] == {"A1": 2, "A2": 1}
    assert f["counts"]["blocks_total"] == 4
    assert f["counts"]["videoobjects_total"] == 4
    assert len(res["findings"]) == 7


# P2 — the fixture exercises every finding kind.
def test_p2_finding_kinds():
    res = MOD.audit_paths([str(FIXTURE)])
    kinds = {x["kind"] for x in res["files"][0]["findings"]}
    assert kinds == {"ldjson_parse_error", "video_missing_duration",
                     "video_missing_uploadDate",
                     "video_missing_thumbnailUrl",
                     "video_duration_format", "video_uploadDate_format",
                     "thumbnail_parity_mismatch"}


# P3 — a complete, parity-matched VideoObject is fully clean.
def test_p3_clean_video_object():
    res = _audit_page()
    assert res["findings"] == []
    assert res["advisories"] == []


# P4 — missing duration fires V1.
def test_p4_missing_duration():
    assert _laws_page(duration=None) == ["V1"]


# P5 — missing uploadDate fires V2.
def test_p5_missing_uploadDate():
    assert _laws_page(uploadDate=None) == ["V2"]


# P6 — missing thumbnailUrl fires V3 (and no A2: advisory needs a value).
def test_p6_missing_thumbnailUrl():
    assert _laws_page(thumbnailUrl=None) == ["V3"]


# P7 — missing contentUrl fires V4 (and no A1: orphan needs a contentUrl).
def test_p7_missing_contentUrl():
    assert _laws_page(contentUrl=None) == ["V4"]


# P8 — duration must be ISO-8601: "30s" fires V5, "PT2M30S" is clean.
def test_p8_duration_format():
    assert _laws_page(duration="30s") == ["V5"]
    assert _laws_page(duration="PT2M30S") == []


# P9 — uploadDate must start with an ISO-8601 date; datetime prefix OK.
def test_p9_uploadDate_format():
    assert _laws_page(uploadDate="December 2026") == ["V6"]
    assert _laws_page(uploadDate="2026-12-20T08:00:00Z") == []


# P10 — parity match: poster == thumbnailUrl -> no P1.
def test_p10_parity_match():
    res = _audit_page()
    assert "P1" not in [f["law"] for f in res["findings"]]


# P11 — poster != thumbnailUrl fires P1.
def test_p11_parity_mismatch():
    html = ('<video src="media/a.mp4" poster="media/other.webp"></video>\n'
            + _block(BASE_NODE))
    assert [f["law"] for f in _audit(html)["findings"]] == ["P1"]


# P12 — matched video with NO poster fires P1 (poster absent).
def test_p12_parity_poster_absent():
    html = '<video src="media/a.mp4"></video>\n' + _block(BASE_NODE)
    assert [f["law"] for f in _audit(html)["findings"]] == ["P1"]


# P13 — contentUrl with no matching <video>: A1 orphan advisory, no findings.
def test_p13_orphan_advisory():
    res = _audit_page(video="")
    assert [a["law"] for a in res["advisories"]] == ["A1"]
    assert res["findings"] == []


# P14 — non-WebP thumbnailUrl fires A2 advisory (parity kept here).
def test_p14_non_webp_advisory():
    html = ('<video src="media/a.mp4" poster="media/a.jpg"></video>\n'
            + _block(dict(BASE_NODE, thumbnailUrl="media/a.jpg")))
    res = _audit(html)
    assert [a["law"] for a in res["advisories"]] == ["A2"]
    assert res["findings"] == []


# P15 — unparseable ld+json block fires J0 and audits no nodes from it.
def test_p15_parse_error():
    res = _audit('<script type="application/ld+json">\n'
                 '{"@type": VideoObject oops\n</script>')
    assert res["counts"]["J0"] == 1
    assert res["counts"]["videoobjects_total"] == 0
    assert [f["law"] for f in res["findings"]] == ["J0"]


# P16 — @graph container nodes are audited; cross-file findings sort and
# JSON round-trips.
def test_p16_graph_container_and_cross_file_sort(tmp_path):
    z = {k: v for k, v in BASE_NODE.items() if k != "duration"}
    z["name"] = "Clip Z"
    a_html = BASE_VIDEO + "\n" + _block({"@graph": [dict(BASE_NODE), z]})
    a = _write(tmp_path, a_html, name="a.html")
    b_html = ('<video src="x.mp4"></video>\n'
              + _block(dict(BASE_NODE, contentUrl="x.mp4")))
    b = _write(tmp_path, b_html, name="b.html")
    res = MOD.audit_paths([b, a])
    keys = [(f["file"], f["line"], f["law"], f["kind"])
            for f in res["findings"]]
    assert keys == sorted(keys)
    assert keys[0][0].endswith("a.html")   # graph node z -> V1
    assert keys[-1][0].endswith("b.html")  # poster absent -> P1
    blob = json.dumps(res, indent=2, sort_keys=True)
    assert json.loads(blob)["schema"] == SCHEMA


# P17 — render_md is byte-deterministic and carries the header census.
def test_p17_render_md_deterministic():
    res = MOD.audit_paths([str(FIXTURE)])
    md1 = MOD.render_md(res)
    md2 = MOD.render_md(MOD.audit_paths([str(FIXTURE)]))
    assert md1 == md2
    assert "# video-object-parity audit" in md1
    assert "blocks_total: 4" in md1
    assert "videoobjects_total: 4" in md1
    assert "J0 ldjson_parse_error: 1" in md1
    assert "P1 thumbnail_parity_mismatch: 1" in md1
    assert "A1 thumbnail_parity_orphan (advisory): 2" in md1
    assert "A2 thumbnail_non_webp (advisory): 1" in md1


# P18 — exit-code law: findings -> 1, clean -> 0, unreadable -> 2
# (read errors win over findings).
def test_p18_exit_codes(tmp_path):
    bad = _write(tmp_path, '<video src="x.mp4"></video>\n'
                  + _block(dict(BASE_NODE, contentUrl="x.mp4")),
                 name="bad.html")
    good = _write(tmp_path, BASE_VIDEO + "\n" + _block(dict(BASE_NODE)),
                  name="good.html")
    miss = str(tmp_path / "missing.html")
    assert MOD.main([bad, "--json", "--quiet"]) == 1
    assert MOD.main([good, "--json", "--quiet"]) == 0
    assert MOD.main([miss, "--json", "--quiet"]) == 2
    assert MOD.main([bad, miss, "--json", "--quiet"]) == 2
