#!/usr/bin/env python3
"""test_check_sitemap_lastmod_parity.py — targeted pins for
scripts/check_sitemap_lastmod_parity.py.

W168: one fixture per law on tmp_path only (no full-repo pytest), plus a
live read-only tie asserting DERIVED invariants over the real site (never a
frozen count).

Run: /usr/bin/python3 -m pytest test_check_sitemap_lastmod_parity.py -q
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLI = REPO / "scripts" / "check_sitemap_lastmod_parity.py"
SITE = REPO / "site"
sys.path.insert(0, str(REPO / "scripts"))

import check_sitemap_lastmod_parity as mod  # noqa: E402

BASE = "https://example.test"


def _site(tmp_path: Path, *, pages=("index.html", "a.html"),
          sitemap: str = None, sitemap_name: str = "sitemap.xml") -> Path:
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    for name in pages:
        p = site / name
        p.parent.mkdir(parents=True, exist_ok=True)
        body = "noindex" if name.endswith("-noindex.html") else ""
        p.write_text(
            "<!doctype html><html><head>"
            + (f'<meta name="robots" content="{body}, follow">'
               if body else "")
            + "</head><body>x</body></html>", encoding="utf-8")
        os.utime(p, (1_700_000_000, 1_700_000_000))  # 2023-11-14
    if sitemap is None:
        # The DEFAULT sitemap deliberately covers only index.html + a.html,
        # so a `pages=` list with extra files exercises U5/P1 rather than
        # silently covering everything.
        listed = [n for n in ("index.html", "a.html") if n in pages]
        entries = "\n".join(
            f"  <url><loc>{BASE}/{n}</loc>"
            f"<lastmod>2023-11-14</lastmod></url>" for n in listed)
        sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                   '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                   f"\n{entries}\n</urlset>\n")
    if sitemap is not False:
        (site / sitemap_name).write_text(sitemap, encoding="utf-8")
        os.utime(site / sitemap_name, (1_700_000_000, 1_700_000_000))
    return site


def _audit(site: Path, **kw) -> dict:
    return mod.audit(site, site / "sitemap.xml", **kw)


def _laws(payload: dict) -> set:
    return {f["law"] for f in payload["findings"]}


# -- shape / determinism ------------------------------------------------
def test_clean_site_has_no_findings(tmp_path):
    payload = _audit(_site(tmp_path))
    assert payload["finding_count"] == 0, payload["findings"]
    assert payload["clean"] is True
    assert payload["root_tag"] == "urlset"
    assert payload["urls"] == 2
    assert payload["pages_on_disk"] == 2
    assert payload["pages_covered"] == 2


def test_payload_shape_and_determinism(tmp_path):
    site = _site(tmp_path)
    a, b = _audit(site), _audit(site)
    assert a == b
    assert a["schema"] == "l3-portfolio/sitemap-lastmod-parity/v1"
    assert set(a["entries"][0]) == {"loc", "rel", "lastmod", "changefreq",
                                    "priority"}
    assert a["finding_count"] == len(a["findings"])
    assert sum(a["by_law"].values()) == a["finding_count"]


def test_reference_date_defaults_to_sitemap_mtime(tmp_path):
    payload = _audit(_site(tmp_path))
    assert payload["reference_date"] == "2023-11-14"


def test_findings_are_sorted(tmp_path):
    sitemap = ('<?xml version="1.0"?><urlset '
               'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
               '<url><loc>bogus</loc><lastmod>nope</lastmod></url>'
               '<url><lastmod>2023-11-14</lastmod></url>'
               '</urlset>')
    findings = _audit(_site(tmp_path, sitemap=sitemap))["findings"]
    keys = [(f["law"], f["loc"], f["detail"]) for f in findings]
    assert keys == sorted(keys)


# -- S1..S4 structural --------------------------------------------------
def test_sitemap_missing(tmp_path):
    site = _site(tmp_path, sitemap=False)
    payload = _audit(site)
    assert "S1" in _laws(payload)
    assert payload["root_tag"] is None
    assert payload["urls"] == 0


def test_sitemap_malformed(tmp_path):
    payload = _audit(_site(tmp_path, sitemap="<urlset><url>"))
    assert "S2" in _laws(payload)


def test_sitemap_index_root_is_reported(tmp_path):
    sitemap = ('<?xml version="1.0"?><sitemapindex '
               'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
               '<sitemap><loc>https://example.test/s.xml</loc></sitemap>'
               '</sitemapindex>')
    payload = _audit(_site(tmp_path, sitemap=sitemap))
    assert "S3" in _laws(payload)
    assert payload["root_tag"] == "sitemapindex"


def test_sitemap_wrong_root(tmp_path):
    payload = _audit(_site(tmp_path, sitemap="<html></html>"))
    assert "S3" in _laws(payload)
    assert payload["root_tag"] == "html"


def test_sitemap_empty_urlset(tmp_path):
    sitemap = ('<?xml version="1.0"?><urlset '
               'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"/>')
    payload = _audit(_site(tmp_path, sitemap=sitemap))
    assert "S4" in _laws(payload)
    assert payload["urls"] == 0


# -- U1..U5 urls --------------------------------------------------------
def test_loc_missing(tmp_path):
    sitemap = ('<?xml version="1.0"?><urlset '
               'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
               '<url><lastmod>2023-11-14</lastmod></url></urlset>')
    payload = _audit(_site(tmp_path, sitemap=sitemap))
    assert "U1" in _laws(payload)
    assert payload["entries"][0]["loc"] is None


def test_loc_not_absolute(tmp_path):
    sitemap = ('<?xml version="1.0"?><urlset '
               'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
               '<url><loc>/a.html</loc><lastmod>2023-11-14</lastmod></url>'
               '</urlset>')
    assert "U2" in _laws(_audit(_site(tmp_path, sitemap=sitemap)))


def test_loc_duplicate(tmp_path):
    sitemap = ('<?xml version="1.0"?><urlset '
               'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
               f'<url><loc>{BASE}/a.html</loc>'
               '<lastmod>2023-11-14</lastmod></url>'
               f'<url><loc>{BASE}/a.html</loc>'
               '<lastmod>2023-11-14</lastmod></url></urlset>')
    payload = _audit(_site(tmp_path, sitemap=sitemap))
    assert "U3" in _laws(payload)


def test_loc_no_page_is_a_broken_entry(tmp_path):
    sitemap = ('<?xml version="1.0"?><urlset '
               'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
               f'<url><loc>{BASE}/gone.html</loc>'
               '<lastmod>2023-11-14</lastmod></url>'
               f'<url><loc>{BASE}/index.html</loc>'
               '<lastmod>2023-11-14</lastmod></url>'
               f'<url><loc>{BASE}/a.html</loc>'
               '<lastmod>2023-11-14</lastmod></url></urlset>')
    payload = _audit(_site(tmp_path, sitemap=sitemap))
    assert "U4" in _laws(payload)
    assert payload["pages_covered"] == 2


def test_page_not_in_sitemap(tmp_path):
    payload = _audit(_site(tmp_path, pages=("index.html", "a.html",
                                            "b.html")))
    assert "U5" in _laws(payload)
    assert [f["loc"] for f in payload["findings"] if f["law"] == "U5"] == \
        ["b.html"]


def test_noindex_page_absent_from_sitemap_is_recorded_not_a_violation(tmp_path):
    payload = _audit(_site(tmp_path, pages=("index.html", "a.html",
                                            "b-noindex.html")))
    assert "U5" not in _laws(payload)
    assert "P1" in _laws(payload)
    assert payload["pages_noindex"] == ["b-noindex.html"]


def test_root_loc_maps_to_index_html(tmp_path):
    sitemap = ('<?xml version="1.0"?><urlset '
               'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
               f'<url><loc>{BASE}/</loc>'
               '<lastmod>2023-11-14</lastmod></url>'
               f'<url><loc>{BASE}/a.html</loc>'
               '<lastmod>2023-11-14</lastmod></url></urlset>')
    payload = _audit(_site(tmp_path, sitemap=sitemap))
    assert payload["finding_count"] == 0, payload["findings"]
    assert payload["entries"][0]["rel"] == "index.html"


def test_percent_encoded_loc_resolves(tmp_path):
    sitemap = ('<?xml version="1.0"?><urlset '
               'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
               f'<url><loc>{BASE}/a%2Ehtml</loc>'
               '<lastmod>2023-11-14</lastmod></url>'
               f'<url><loc>{BASE}/index.html</loc>'
               '<lastmod>2023-11-14</lastmod></url></urlset>')
    payload = _audit(_site(tmp_path, sitemap=sitemap))
    assert "U4" not in _laws(payload)


# -- L1..L5 lastmod -----------------------------------------------------
def _one_url(inner: str) -> str:
    return ('<?xml version="1.0"?><urlset '
            'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            f'<url><loc>{BASE}/index.html</loc>{inner}</url>'
            f'<url><loc>{BASE}/a.html</loc>'
            '<lastmod>2023-11-14</lastmod></url></urlset>')


def test_lastmod_missing(tmp_path):
    assert "L1" in _laws(_audit(_site(tmp_path, sitemap=_one_url(""))))


def test_lastmod_malformed(tmp_path):
    for bad in ("14/11/2023", "2023-13-01", "yesterday", "2023-11-14 10:00"):
        payload = _audit(_site(tmp_path, sitemap=_one_url(
            f"<lastmod>{bad}</lastmod>")))
        assert "L2" in _laws(payload), bad


def test_lastmod_accepts_full_w3c_datetime(tmp_path):
    for good in ("2023-11-14T10:00:00Z", "2023-11-14T10:00:00+01:00",
                 "2023-11-14T10:00"):
        payload = _audit(_site(tmp_path, sitemap=_one_url(
            f"<lastmod>{good}</lastmod>")))
        assert "L2" not in _laws(payload), good


def test_lastmod_future(tmp_path):
    payload = _audit(_site(tmp_path, sitemap=_one_url(
        "<lastmod>2030-01-01</lastmod>")))
    assert "L3" in _laws(payload)


def test_lastmod_future_threshold_is_the_reference_date(tmp_path):
    payload = _audit(_site(tmp_path, sitemap=_one_url(
        "<lastmod>2023-11-14</lastmod>")), today="2023-11-13")
    assert "L3" in _laws(payload)


def test_lastmod_older_than_page_mtime(tmp_path):
    payload = _audit(_site(tmp_path, sitemap=_one_url(
        "<lastmod>2020-01-01</lastmod>")))
    assert "L4" in _laws(payload)


def test_lastmod_equal_to_page_mtime_is_clean(tmp_path):
    payload = _audit(_site(tmp_path, sitemap=_one_url(
        "<lastmod>2023-11-14</lastmod>")))
    assert "L4" not in _laws(payload)


def test_lastmod_before_epoch_floor(tmp_path):
    payload = _audit(_site(tmp_path, sitemap=_one_url(
        "<lastmod>1998-01-01</lastmod>")))
    assert "L5" in _laws(payload)


def test_epoch_floor_is_configurable(tmp_path):
    sitemap = _one_url("<lastmod>1998-01-01</lastmod>")
    payload = _audit(_site(tmp_path, sitemap=sitemap), epoch_floor="1990-01-01")
    assert "L5" not in _laws(payload)


def test_parse_w3c_date():
    assert mod.parse_w3c_date("2023-11-14") == __import__("datetime").date(
        2023, 11, 14)
    assert mod.parse_w3c_date("2023-11-14T10:00:00Z") is not None
    assert mod.parse_w3c_date("2023-02-30") is None
    assert mod.parse_w3c_date("") is None


# -- C1/C2 changefreq & priority ---------------------------------------
def test_changefreq_invalid(tmp_path):
    payload = _audit(_site(tmp_path, sitemap=_one_url(
        "<lastmod>2023-11-14</lastmod><changefreq>fortnightly</changefreq>")))
    assert "C1" in _laws(payload)


def test_changefreq_valid_values_are_clean(tmp_path):
    for good in ("always", "hourly", "daily", "weekly", "monthly", "yearly",
                 "never", "Weekly"):
        payload = _audit(_site(tmp_path, sitemap=_one_url(
            f"<lastmod>2023-11-14</lastmod><changefreq>{good}</changefreq>")))
        assert "C1" not in _laws(payload), good


def test_priority_invalid(tmp_path):
    for bad in ("1.5", "-0.1", "high"):
        payload = _audit(_site(tmp_path, sitemap=_one_url(
            f"<lastmod>2023-11-14</lastmod><priority>{bad}</priority>")))
        assert "C2" in _laws(payload), bad


def test_priority_valid_bounds(tmp_path):
    for good in ("0.0", "0.7", "1.0"):
        payload = _audit(_site(tmp_path, sitemap=_one_url(
            f"<lastmod>2023-11-14</lastmod><priority>{good}</priority>")))
        assert "C2" not in _laws(payload), good


# -- CLI ----------------------------------------------------------------
def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True)


def test_cli_rc_json_and_outputs(tmp_path):
    site = _site(tmp_path, pages=("index.html", "a.html", "b.html"))
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    proc = _run("--site", str(site), "--md-out", str(md),
                "--json-out", str(js), "--json")
    assert proc.returncode == 1, proc.stderr
    assert json.loads(proc.stdout)["schema"] == mod.SCHEMA
    assert md.read_text(encoding="utf-8").startswith("# Sitemap lastmod")
    assert json.loads(js.read_text(encoding="utf-8"))["by_law"] == {"U5": 1}


def test_cli_clean_site_is_rc0(tmp_path):
    proc = _run("--site", str(_site(tmp_path)))
    assert proc.returncode == 0, proc.stdout


def test_cli_missing_site_is_rc2(tmp_path):
    proc = _run("--site", str(tmp_path / "nope"))
    assert proc.returncode == 2
    assert "IO error" in proc.stderr


def test_cli_missing_sitemap_is_rc1_not_a_crash(tmp_path):
    proc = _run("--site", str(_site(tmp_path, sitemap=False)), "--json")
    assert proc.returncode == 1
    assert "S1" in json.loads(proc.stdout)["by_law"]


def test_cli_today_flag_threads_through(tmp_path):
    site = _site(tmp_path, sitemap=_one_url(
        "<lastmod>2023-11-14</lastmod>"))
    proc = _run("--site", str(site), "--today", "2023-11-13", "--json")
    assert "L3" in json.loads(proc.stdout)["by_law"]


def test_cli_explicit_sitemap_path(tmp_path):
    site = _site(tmp_path, sitemap=False)
    (site / "other.xml").write_text(
        '<?xml version="1.0"?><urlset '
        'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f'<url><loc>{BASE}/index.html</loc>'
        '<lastmod>2023-11-14</lastmod></url>'
        f'<url><loc>{BASE}/a.html</loc>'
        '<lastmod>2023-11-14</lastmod></url></urlset>', encoding="utf-8")
    proc = _run("--site", str(site), "--sitemap", str(site / "other.xml"),
                "--json")
    assert json.loads(proc.stdout)["finding_count"] == 0


def test_render_md_table_and_findings(tmp_path):
    payload = _audit(_site(tmp_path, pages=("index.html", "a.html", "b.html")))
    md = mod.render_md(payload)
    assert "| law | count |" in md
    assert "`U5`" in md


# -- live tie: derived invariants only ---------------------------------
def test_live_site_derived_invariants():
    payload = mod.audit(SITE, SITE / "sitemap.xml")
    assert payload["root_tag"] == "urlset"
    assert payload["urls"] == len(payload["entries"])
    assert payload["pages_on_disk"] > 0
    assert payload["pages_covered"] <= payload["pages_on_disk"]
    assert payload["finding_count"] == len(payload["findings"])
    assert sum(payload["by_law"].values()) == payload["finding_count"]
    assert payload["clean"] == (payload["finding_count"] == 0)
    known = {"S1", "S2", "S3", "S4", "U1", "U2", "U3", "U4", "U5",
             "L1", "L2", "L3", "L4", "L5", "C1", "C2", "P1"}
    rels = {e["rel"] for e in payload["entries"] if e["rel"]}
    for f in payload["findings"]:
        assert f["law"] in known
        assert f["detail"]
    # every covered page really exists on disk
    for rel in rels:
        assert (SITE / rel).is_file(), rel
    # every entry lastmod present in the live corpus parses (L2 absent)
    for entry in payload["entries"]:
        if entry["lastmod"] is not None:
            assert mod.parse_w3c_date(entry["lastmod"]) is not None
