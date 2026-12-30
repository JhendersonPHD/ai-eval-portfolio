"""Wave 425 — check_video_explainer_parity.py law pins (<=6 tests).

Laws: MP4_LAW (embedded mp4 absent from manifest), VIDEOOBJECT_MISSING_LAW,
DURATION_LAW (node duration == PT{int(round(duration_s))}S), TITLE_LAW (node
name == manifest title), InputLaw rc 2 family, sheet laws (determinism,
--out, sorted findings), and the real-tree smoke (6 case-study pages).
"""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "cvep", ROOT / "scripts" / "check_video_explainer_parity.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

MANIFEST = [
    {"mp4": "a-30s.mp4", "title": "Alpha Story", "duration_s": 30.0},
    {"mp4": "b-12s.mp4", "title": "Beta Story", "duration_s": 12.0},
]


def _node(mp4, name="Alpha Story", duration="PT30S"):
    return {"@type": "VideoObject", "name": name, "duration": duration,
            "contentUrl":
                f"https://jonathonhendersonphd.com/media/videos/{mp4}"}


def _page(tmp_path: Path, name: str, srcs, nodes=None, graph=False):
    html = "<html><head></head><body>"
    for s in srcs:
        html += (f'<video controls preload="none">'
                 f'<source src="{s}" type="video/mp4"></video>')
    if nodes is not None:
        doc = ({"@context": "https://schema.org", "@graph": nodes}
               if graph else nodes)
        html += ('<script type="application/ld+json">'
                 + json.dumps(doc) + "</script>")
    html += "</body></html>"
    p = tmp_path / name
    p.write_text(html, encoding="utf-8")
    return p


def _mf(tmp_path: Path, entries=MANIFEST):
    p = tmp_path / "manifest.json"
    p.write_text(json.dumps(entries), encoding="utf-8")
    return p


def _bm():
    return {e["mp4"]: e for e in MANIFEST}


def test_1_inputlaw_family(tmp_path):
    # directory page -> InputLaw
    d = tmp_path / "dirpage"
    d.mkdir()
    try:
        mod.check_page(d, _bm())
        assert False, "directory page must raise"
    except ValueError as exc:
        assert "directory" in str(exc)
    # malformed JSON-LD -> InputLaw
    bad = _page(tmp_path, "bad.html", ["../media/videos/a-30s.mp4"])
    bad.write_text(bad.read_text().replace(
        "</body>",
        '<script type="application/ld+json">{oops}</script></body>'),
        encoding="utf-8")
    try:
        mod.check_page(bad, _bm())
        assert False, "malformed JSON-LD must raise"
    except ValueError as exc:
        assert "malformed JSON-LD" in str(exc)
    # manifest entry without title -> InputLaw
    mf2 = tmp_path / "m2.json"
    mf2.write_text(json.dumps([{"mp4": "x.mp4", "duration_s": 30.0}]),
                   encoding="utf-8")
    try:
        mod.load_manifest(mf2)
        assert False, "entry without title must raise"
    except ValueError as exc:
        assert "mp4/title/duration_s" in str(exc)
    # missing manifest -> rc 2 via main
    rc = mod.main(["--page", str(_page(tmp_path, "p.html", [])),
                   "--manifest", str(tmp_path / "nope.json")])
    assert rc == 2


def test_2_missing_laws(tmp_path):
    bm = _bm()
    # manifest mp4 with no VideoObject node -> videoobject_missing
    p = _page(tmp_path, "m.html", ["../media/videos/a-30s.mp4"])
    f, n = mod.check_page(p, bm)
    assert n == 1 and [x["kind"] for x in f] == ["videoobject_missing"]
    # mp4 absent from manifest -> manifest_missing (n_manifest stays 0)
    p2 = _page(tmp_path, "g.html", ["../media/videos/ghost-30s.mp4"])
    f2, n2 = mod.check_page(p2, bm)
    assert n2 == 0 and [x["kind"] for x in f2] == ["manifest_missing"]
    # page with no embedded mp4 -> clean
    p3 = _page(tmp_path, "none.html", [])
    f3, n3 = mod.check_page(p3, bm)
    assert f3 == [] and n3 == 0


def test_3_duration_law(tmp_path):
    assert mod.duration_iso(30.0) == "PT30S"
    assert mod.duration_iso(12.0) == "PT12S"
    bm = _bm()
    good = _page(tmp_path, "gd.html", ["../media/videos/a-30s.mp4"],
                 nodes=[_node("a-30s.mp4")])
    assert mod.check_page(good, bm) == ([], 1)
    bad = _page(tmp_path, "bd.html", ["../media/videos/a-30s.mp4"],
                nodes=[_node("a-30s.mp4", duration="PT31S")])
    f, _ = mod.check_page(bad, bm)
    assert [x["kind"] for x in f] == ["duration_mismatch"]
    # 12s video -> PT12S pins the derivation for non-30s entries
    b12 = _page(tmp_path, "b12.html", ["../media/videos/b-12s.mp4"],
                nodes=[_node("b-12s.mp4", name="Beta Story",
                             duration="PT12S")])
    assert mod.check_page(b12, bm) == ([], 1)


def test_4_title_law(tmp_path):
    bm = _bm()
    good = _page(tmp_path, "gt.html", ["../media/videos/a-30s.mp4"],
                 nodes=[_node("a-30s.mp4", name="Alpha Story")])
    assert mod.check_page(good, bm) == ([], 1)
    bad = _page(tmp_path, "bt.html", ["../media/videos/a-30s.mp4"],
                nodes=[_node("a-30s.mp4", name="Wrong Title")])
    f, _ = mod.check_page(bad, bm)
    assert [x["kind"] for x in f] == ["title_mismatch"]
    # BOTH laws fire independently on one node
    bad2 = _page(tmp_path, "bt2.html", ["../media/videos/a-30s.mp4"],
                 nodes=[_node("a-30s.mp4", name="Wrong", duration="PT1S")])
    f2, _ = mod.check_page(bad2, bm)
    assert sorted(x["kind"] for x in f2) == ["duration_mismatch",
                                             "title_mismatch"]


def test_5_basename_matching_and_sheets(tmp_path):
    bm = _bm()
    # @graph-nested nodes; match by contentUrl BASENAME not position:
    # first node points at b-12s, page embeds a-30s only.
    p = _page(tmp_path, "nest.html", ["../media/videos/a-30s.mp4"],
              graph=True,
              nodes=[_node("b-12s.mp4", name="Beta Story",
                           duration="PT12S"),
                     _node("a-30s.mp4")])
    f, n = mod.check_page(p, bm)
    assert (f, n) == ([], 1)
    # multi-video page: each embedded mp4 matched to its own node
    p2 = _page(tmp_path, "multi.html",
               ["../media/videos/a-30s.mp4",
                "../media/videos/b-12s.mp4"],
               nodes=[_node("a-30s.mp4"),
                      _node("b-12s.mp4", name="Beta Story",
                            duration="PT12S")])
    assert mod.check_page(p2, bm) == ([], 2)
    # sheets: deterministic md/json + --out files + embedded count
    mf = _mf(tmp_path)
    rc = mod.main(["--page", str(p), str(p2), "--manifest", str(mf),
                   "--md-out", str(tmp_path / "s.md"),
                   "--json-out", str(tmp_path / "s.json")])
    assert rc == 0
    j1 = (tmp_path / "s.json").read_text()
    j2 = json.loads(j1)
    assert j2["counts"] == {"pages": 2, "embedded_mp4s": 3, "findings": 0,
                            "by_kind": {k: 0 for k in mod._KINDS}}
    assert j1 == (tmp_path / "s.json").read_text()  # byte-stable
    md = (tmp_path / "s.md").read_text()
    assert "Embedded manifest MP4s:** 3" in md
    assert "Every case-study page's embedded MP4s carry matching" in md


def test_6_real_tree_smoke():
    rc = mod.main([])
    # W531 (mm4) shipped CS 24's VideoObject node; W532 (mm4) CS 23's;
    # W533 (mm4) CS 21's. The remaining 3 are real work items (qwen4-3toad,
    # rdna4, realtime-multimodal), not a fixture artefact.
    assert rc == 1
    out = mod.render_json(*_real_args())
    assert out == mod.render_json(*_real_args())  # deterministic
    doc = json.loads(out)
    c = doc["counts"]
    assert c["pages"] == 6 and c["embedded_mp4s"] == 6
    assert c["by_kind"]["videoobject_missing"] == 3
    assert c["findings"] == 3
    assert not {"streaming-voice-vision-taint-a11y-verification.html",
                "zero-flicker-viseme-motion-graph-avatar.html",
                "unified-kv-vulkan-inference-recovery.html"} & {
        v["page"] for v in doc["violations"]}
    kinds = [(v["page"], v["mp4"], v["kind"]) for v in doc["violations"]]
    assert kinds == sorted(kinds)  # sorted sheet law


def _real_args():
    bm = mod.load_manifest(mod.MANIFEST)
    pages = sorted(mod.SITE.glob(mod.DEFAULT_PAGES_GLOB), key=str)
    results = []
    embedded = 0
    for p in pages:
        r, n = mod.check_page(p, bm)
        embedded += n
        r.sort(key=lambda f: (f["page"], f["mp4"], f["kind"]))
        results.append(r)
    results.sort(key=lambda r: [(f["page"], f["mp4"], f["kind"])
                                for f in r])
    return results, pages, embedded
