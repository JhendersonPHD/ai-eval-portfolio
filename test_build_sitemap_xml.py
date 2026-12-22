"""W313 — build_sitemap_xml.py behavior pins.

25+ behavior laws: loc join + slash normalization, XML escape law,
priority default/invalid/edge laws, lastmod W3C format law,
changefreq enum law, duplicate first-wins law, loc-ascending sort
law, element order law, document head/tail laws, required-field
rc laws (0/1/2), --out + --report payload law, determinism,
importable API shape. tmp_path fixtures only; no network.
"""
import hashlib
import importlib.util
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "tools" / "build_sitemap_xml.py"
sys.path.insert(0, str(TOOL.parent))


def _load():
    spec = importlib.util.spec_from_file_location("sitemap_xml_w313", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ec = _load()
compute, render, main = ec.compute, ec.render, ec.main

FULL = {
    "base_url": "https://ex.com",
    "routes": [
        {"path": "/index.html", "lastmod": "2026-12-21", "priority": 0.9},
        {"path": "about.html", "priority": 0.5},
    ],
}


def _ce(manifest):
    entries, viols = compute(manifest)
    return entries, viols


def _doc(manifest):
    entries, _ = compute(manifest)
    return render(entries)


# ------------------------------------------------------------ default laws


def test_default_manifest_law():
    entries, viols = _ce(FULL)
    assert viols == []
    assert len(entries) == 2
    assert [e["loc"] for e in entries] == [
        "https://ex.com/about.html", "https://ex.com/index.html"]


def test_document_head_law():
    doc = _doc(FULL)
    assert doc.startswith('<?xml version="1.0" encoding="UTF-8"?>\n'
                          '<urlset xmlns="http://www.sitemaps.org/'
                          'schemas/sitemap/0.9">')

def test_element_order_law():
    doc = _doc({"base_url": "https://ex.com", "routes": [
        {"path": "x.html", "lastmod": "2026-12-21",
         "priority": 0.8, "changefreq": "daily"}]})
    block = [ln.strip() for ln in doc.splitlines()
             if ln.strip().startswith("<")
             and not ln.strip().startswith("</")]
    tags = [ln[1:].split(" ")[0].split(">")[0] for ln in block]
    tags = [t for t in tags
            if t in ("loc", "lastmod", "changefreq", "priority")]
    assert tags == ["loc", "lastmod", "changefreq", "priority"]


def test_priority_always_emitted_law():
    doc = _doc(FULL)
    assert doc.count("<priority>") == 2
    assert "<priority>0.9</priority>" in doc
    assert "<priority>0.5</priority>" in doc


def test_trailing_newline_law():
    doc = _doc(FULL)
    assert doc.endswith("</urlset>\n") and not doc.endswith("\n\n")


# ------------------------------------------------------------ escape laws


def test_escape_law():
    doc = _doc({"base_url": "https://ex.com", "routes": [
        {"path": 'search.html?q=a&b=c"z', "lastmod": "2026-12-21"}]})
    assert "&amp;b=c" in doc and "&quot;z" in doc
    assert "&b=c" not in doc.replace("&amp;b=c", "")


def test_slash_normalization_law():
    m = {"base_url": "https://ex.com/", "routes": [
        {"path": "/about.html", "priority": 0.5},
        {"path": "about.html/", "priority": 0.5},
        {"path": "about.html", "priority": 0.5}]}
    entries, viols = _ce(m)
    assert len(entries) == 1  # all three normalize to one loc
    assert entries[0]["loc"] == "https://ex.com/about.html"
    assert [v["kind"] for v in viols] == ["duplicate_path", "duplicate_path"]


# ------------------------------------------------------------ required law


def test_base_url_missing_law(tmp_path):
    m = {"routes": [{"path": "a.html"}]}
    entries, viols = _ce(m)
    assert entries == []
    assert viols == [{"kind": "base_url_missing", "detail": ""}]
    p = tmp_path / "m.json"
    p.write_text(json.dumps(m))
    assert main([str(p)]) == 1


def test_path_missing_law(tmp_path):
    m = {"base_url": "https://ex.com", "routes": [
        {"lastmod": "2026-12-21"}, {"path": "b.html"}]}
    entries, viols = _ce(m)
    assert [e["loc"] for e in entries] == ["https://ex.com/b.html"]
    assert viols == [{"kind": "path_missing", "detail": "0"}]
    p = tmp_path / "m.json"
    p.write_text(json.dumps(m))
    assert main([str(p)]) == 1


def test_route_not_object_law():
    entries, viols = _ce({"base_url": "https://ex.com",
                          "routes": ["oops", {"path": "b.html"}]})
    assert [e["loc"] for e in entries] == ["https://ex.com/b.html"]
    assert viols == [{"kind": "route_not_object", "detail": "0"}]


# ------------------------------------------------------------ priority law


def test_priority_invalid_defaults_law():
    entries, viols = _ce({"base_url": "https://ex.com", "routes": [
        {"path": "a.html", "priority": "high"}]})
    assert entries[0]["priority"] == "0.5"
    assert viols == [{"kind": "priority_invalid", "detail": "high"}]


def test_priority_out_of_range_law():
    _, viols = _ce({"base_url": "https://ex.com", "routes": [
        {"path": "a.html", "priority": 1.5},
        {"path": "b.html", "priority": -0.2}]})
    assert [v["kind"] for v in viols] == ["priority_invalid",
                                          "priority_invalid"]


def test_priority_bool_law():
    entries, viols = _ce({"base_url": "https://ex.com", "routes": [
        {"path": "a.html", "priority": True}]})
    assert entries[0]["priority"] == "0.5"
    assert viols[0]["kind"] == "priority_invalid"


def test_priority_missing_and_null_default_law():
    entries, viols = _ce({"base_url": "https://ex.com", "routes": [
        {"path": "a.html"}, {"path": "b.html", "priority": None}]})
    assert viols == []
    assert [e["priority"] for e in entries] == ["0.5", "0.5"]


def test_priority_edge_pass_law():
    entries, viols = _ce({"base_url": "https://ex.com", "routes": [
        {"path": "a.html", "priority": 0.0},
        {"path": "b.html", "priority": 1.0}]})
    assert viols == []
    assert [e["priority"] for e in entries] == ["0.0", "1.0"]


# ------------------------------------------------------------ lastmod law


def test_lastmod_date_and_datetime_laws():
    entries, viols = _ce({"base_url": "https://ex.com", "routes": [
        {"path": "a.html", "lastmod": "2026-12-21"},
        {"path": "b.html", "lastmod": "2026-12-21T08:30:00+00:00"},
        {"path": "c.html", "lastmod": "2026-12-19T08:30:00Z"}]})
    assert viols == []
    assert [e["lastmod"] for e in entries] == [
        "2026-12-21", "2026-12-21T08:30:00+00:00", "2026-12-19T08:30:00Z"]


def test_lastmod_invalid_omits_law():
    entries, viols = _ce({"base_url": "https://ex.com", "routes": [
        {"path": "a.html", "lastmod": "21-12-2026"}]})
    assert entries[0]["lastmod"] is None
    assert viols == [{"kind": "lastmod_invalid", "detail": "21-12-2026"}]


def test_lastmod_missing_omits_law():
    entries, viols = _ce(FULL)
    about = next(e for e in entries if e["loc"].endswith("about.html"))
    assert about["lastmod"] is None
    assert not [v for v in viols if v["kind"] == "lastmod_invalid"]


# ------------------------------------------------------------ changefreq law


def test_changefreq_valid_law():
    entries, viols = _ce({"base_url": "https://ex.com", "routes": [
        {"path": "a.html", "changefreq": "daily"}]})
    assert entries[0]["changefreq"] == "daily" and viols == []


def test_changefreq_invalid_omits_law():
    entries, viols = _ce({"base_url": "https://ex.com", "routes": [
        {"path": "a.html", "changefreq": "Daily"}]})
    assert entries[0]["changefreq"] is None  # case-sensitive enum
    assert viols == [{"kind": "changefreq_invalid", "detail": "Daily"}]


# ------------------------------------------------------------ sort + dedupe


def test_duplicate_path_first_wins_law():
    entries, viols = _ce({"base_url": "https://ex.com", "routes": [
        {"path": "index.html", "priority": 0.9},
        {"path": "/index.html", "priority": 0.3}]})
    assert len(entries) == 1
    assert entries[0]["priority"] == "0.9"  # FIRST occurrence wins
    assert viols == [{"kind": "duplicate_path",
                      "detail": "https://ex.com/index.html"}]


def test_sort_law():
    fwd = {"base_url": "https://ex.com", "routes": [
        {"path": "a.html"}, {"path": "b.html"}, {"path": "c.html"}]}
    rev = {"base_url": "https://ex.com", "routes": list(reversed(
        fwd["routes"]))}
    assert _doc(fwd) == _doc(rev)


def test_violations_sort_law():
    _, viols = _ce({"base_url": "https://ex.com", "routes": [
        {"path": "a.html", "priority": 9},
        {"path": "b.html", "changefreq": "nope"},
        {"path": "c.html", "lastmod": "bad"}]})
    assert [v["kind"] for v in viols] == [
        "changefreq_invalid", "lastmod_invalid", "priority_invalid"]


# ------------------------------------------------------------ rc laws


def test_rc_happy_path(tmp_path):
    p = tmp_path / "m.json"
    p.write_text(json.dumps(FULL))
    assert main([str(p)]) == 0


def test_rc_not_object(tmp_path):
    p = tmp_path / "m.json"
    p.write_text('"scalar"')
    assert main([str(p)]) == 2


def test_rc_no_routes(tmp_path):
    p = tmp_path / "m.json"
    p.write_text(json.dumps({"base_url": "https://ex.com", "routes": []}))
    assert main([str(p)]) == 2


def test_rc_unreadable(tmp_path):
    assert main([str(tmp_path / "nope.json")]) == 2


def test_rc_no_manifest(tmp_path):
    assert main([]) == 2


# ------------------------------------------------------------ CLI laws


def test_out_file_and_report_law(tmp_path):
    p = tmp_path / "m.json"
    p.write_text(json.dumps(FULL))
    o = tmp_path / "s.xml"
    import io
    import contextlib
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        rc = main([str(p), "--out", str(o), "--report"])
    assert rc == 0
    body = o.read_text(encoding="utf-8")
    assert ET.fromstring(body).tag == \
        "{http://www.sitemaps.org/schemas/sitemap/0.9}urlset"
    payload = json.loads(err.getvalue())
    assert payload["schema"] == "l3-portfolio/sitemap-xml/v1"
    assert payload["n_urls"] == 2 and payload["violations"] == []
    assert payload["xml_sha256"] == \
        hashlib.sha256(body.encode("utf-8")).hexdigest()


def test_determinism_law():
    assert _doc(FULL) == _doc(FULL)


def test_importable_api_shape_law():
    for name in ("compute", "render", "main"):
        assert callable(getattr(ec, name))
