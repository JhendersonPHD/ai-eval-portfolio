"""Wave 342 pins - check_robots_canonical.py (robots.txt & canonical-domain
consistency audit, schema l3-portfolio/robots-canonical/v1).

Six pins: (1) live-census determinism + rc, (2) planted R1/R2 sitemap
host+scheme violations, (3) planted R3/R4 canonical host mismatch +
duplicate, (4) planted all-clean rc0, (5) rc2 fail-closed (missing robots
or site), (6) primitives (sitemap regex, both attribute orders, urlsplit,
sort, md shape).
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "scripts" / "check_robots_canonical.py"


def _load():
    spec = importlib.util.spec_from_file_location("crc", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


crc = _load()


def _run(site: Path, extra=()):
    p = subprocess.run([sys.executable, str(SCRIPT), "--site", str(site),
                        "--json", "--quiet", *extra],
                       capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout) if p.stdout.strip() else None


def _write_site(tmp_path: Path, pages: dict[str, str],
                robots: str | None) -> Path:
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    for name, html in pages.items():
        (site / name).write_text(html, encoding="utf-8")
    if robots is not None:
        (site / "robots.txt").write_text(robots, encoding="utf-8")
    return site


GOOD_ROBOTS = "User-agent: *\nAllow: /\nSitemap: https://jonathonhendersonphd.com/sitemap.xml\n"


def test_1_live_census_determinism_and_rc():
    site = HERE / "site"
    rc1, d1 = _run(site)
    rc2, d2 = _run(site)
    assert d1 == d2, "live census not deterministic"
    assert d1["pages_scanned"] >= 54
    assert d1["canonical_count"] >= d1["pages_scanned"] - 1
    assert d1["sitemaps"] == ["https://jonathonhendersonphd.com/sitemap.xml"]
    assert d1["counts"]["robots_sitemap_host_mismatch"] == 0
    assert d1["counts"]["robots_sitemap_scheme"] == 0
    assert d1["counts"]["canonical_host_mismatch"] == 0
    assert d1["counts"]["canonical_duplicate"] == 0
    assert d1["counts"]["canonical_missing"] <= 1
    assert rc1 == 0
    keys = [(f["source"], f["rule"], f["detail"]) for f in d1["findings"]]
    assert keys == sorted(keys)
    assert d1["advisories"][0]["source"] == "site/page.html"


def test_2_planted_sitemap_violations(tmp_path):
    site = _write_site(tmp_path, {
        "a.html": '<link rel="canonical" href="https://jonathonhendersonphd.com/a.html">',
    }, "Sitemap: https://www.example.com/sitemap.xml\n"
       "Sitemap: http://jonathonhendersonphd.com/sitemap.xml\n")
    rc, d = _run(site)
    assert rc == 1
    assert d["counts"]["robots_sitemap_host_mismatch"] == 1
    assert d["counts"]["robots_sitemap_scheme"] == 1
    assert "www.example.com" in d["findings"][0]["detail"]


def test_3_planted_canonical_violations(tmp_path):
    site = _write_site(tmp_path, {
        "a.html": '<link rel="canonical" href="https://other.com/a.html">',
        "b.html": '<link href="https://jonathonhendersonphd.com/b.html" rel="canonical">'
                  '<link rel="canonical" href="https://jonathonhendersonphd.com/b.html">',
    }, GOOD_ROBOTS)
    rc, d = _run(site)
    assert rc == 1
    assert d["counts"]["canonical_host_mismatch"] == 1
    assert d["counts"]["canonical_duplicate"] == 1
    rules = {f["rule"] for f in d["findings"]}
    assert rules == {"canonical_host_mismatch", "canonical_duplicate"}


def test_4_planted_all_clean(tmp_path):
    site = _write_site(tmp_path, {
        "a.html": '<link rel="canonical" href="https://jonathonhendersonphd.com/a.html">',
        "b.html": "<link href='https://jonathonhendersonphd.com/b.html' rel='canonical'>",
    }, GOOD_ROBOTS)
    rc, d = _run(site)
    assert rc == 0, d
    assert d["findings"] == [] and d["advisories"] == []
    assert d["canonical_count"] == 2


def test_5_rc2_fail_closed(tmp_path):
    rc, d = _run(tmp_path / "missing-site")
    assert rc == 2 and d is None
    nosite = _write_site(tmp_path, {"a.html": "<p>x</p>"}, None)
    rc2, d2 = _run(nosite)
    assert rc2 == 2 and d2 is None


def test_6_primitives():
    assert crc.sitemap_urls("# comment\nSitemap: https://x.com/s.xml\n"
                            "  sitemap : http://y.com/t\n") == \
           ["https://x.com/s.xml", "http://y.com/t"]
    assert crc.canonical_hrefs(
        '<link rel="canonical" href="https://a.com/1">'
        '<link href="https://a.com/2" rel="canonical">'
        '<link rel="next" href="https://a.com/3">') == \
        ["https://a.com/1", "https://a.com/2"]
    from urllib.parse import urlsplit
    assert urlsplit("https://jonathonhendersonphd.com/x").netloc == "jonathonhendersonphd.com"
    md = crc.render_md({"schema": crc.SCHEMA, "host": "jonathonhendersonphd.com",
                        "pages_scanned": 1, "canonical_count": 1,
                        "sitemaps": ["https://jonathonhendersonphd.com/sitemap.xml"],
                        "findings": [], "advisories": [],
                        "counts": {"robots_sitemap_host_mismatch": 0,
                                   "robots_sitemap_scheme": 0,
                                   "canonical_host_mismatch": 0,
                                   "canonical_duplicate": 0,
                                   "canonical_missing": 0}})
    assert "# Robots.txt & canonical-domain consistency audit" in md
    assert "jonathonhendersonphd.com" in md
