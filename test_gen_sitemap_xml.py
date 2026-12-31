import importlib.util
import os
import pathlib
import time
import xml.etree.ElementTree as ET

import pytest

SPEC = importlib.util.spec_from_file_location(
    "gsx", pathlib.Path(__file__).parent / "scripts" / "gen_sitemap_xml.py")
GSX = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GSX)

_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def _tree(tmp_path):
    root = tmp_path / "site"
    (root / "sub").mkdir(parents=True)
    (root / "index.html").write_text("<html></html>")
    (root / "page.html").write_text("fixture")  # excluded
    (root / "sub" / "lab.html").write_text("<html></html>")
    (root / "style.css").write_text("body{}")
    return root


def test_discover_excludes_fixture_and_non_html(tmp_path):
    root = _tree(tmp_path)
    assert GSX.discover(root) == ["index.html", "sub/lab.html"]


def test_build_sitemap_well_formed_and_sorted(tmp_path):
    root = _tree(tmp_path)
    xml = GSX.build_sitemap(root, base_url="https://example.com/")
    tree = ET.fromstring(xml)
    locs = [el.text for el in tree.findall("sm:url/sm:loc", _NS)]
    assert locs == ["https://example.com/",
                    "https://example.com/sub/lab.html"]
    for url in tree.findall("sm:url", _NS):
        assert url.find("sm:lastmod", _NS).text  # YYYY-MM-DD present


def test_lastmod_from_mtime(tmp_path):
    root = _tree(tmp_path)
    ts = time.mktime((2026, 1, 2, 12, 0, 0, 0, 0, -1))
    os.utime(root / "index.html", (ts, ts))
    assert GSX.lastmod_for(root / "index.html") == "2026-01-02"


def test_check_detects_missing_and_extra(tmp_path):
    root = _tree(tmp_path)
    out = root / "sitemap.xml"
    out.write_text('<?xml version="1.0"?><urlset>'
                   '<loc>https://jonathonhendersonphd.com/index.html</loc>'
                   '<loc>https://jonathonhendersonphd.com/gone.html</loc>'
                   '</urlset>')
    assert GSX.main(["--root", str(root), "--out", str(out), "--check"]) == 1
    assert GSX.main(["--root", str(root), "--out", str(out)]) == 0
    assert GSX.main(["--root", str(root), "--out", str(out), "--check"]) == 0


def test_main_live_census():
    assert GSX.main(["--check"]) == 0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
