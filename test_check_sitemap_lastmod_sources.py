#!/usr/bin/env python3
"""test_check_sitemap_lastmod_sources.py — targeted pins for
scripts/check_sitemap_lastmod_sources.py (W245).

Each law gets one fixture repo on tmp_path (git init + dated commits; never a
full-tree copy), plus a live read-only tie asserting DERIVED invariants over
the real site (never a frozen count) and the live-freshness CI pin.

Run: /usr/bin/python3 -m pytest test_check_sitemap_lastmod_sources.py -q
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLI = REPO / "scripts" / "check_sitemap_lastmod_sources.py"
SITE = REPO / "site"
sys.path.insert(0, str(REPO / "scripts"))

import check_sitemap_lastmod_sources as mod  # noqa: E402

BASE = "https://example.test"
D10, D20, D30 = "2026-12-10", "2026-12-20", "2026-12-30"


def _git(root: Path, *args: str, date: str = "") -> str:
    env = dict(os.environ)
    if date:
        env["GIT_AUTHOR_DATE"] = f"{date}T12:00:00+00:00"
        env["GIT_COMMITTER_DATE"] = env["GIT_AUTHOR_DATE"]
    proc = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@e", "-C", str(root)]
        + list(args), capture_output=True, text=True, env=env, timeout=60)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def _repo(tmp_path: Path, *, pages=("a.html",),
          extra=("a.json",), entries=None, dates=None) -> Path:
    """Fresh git repo = site root. `dates` maps path -> commit date.

    sitemap.xml is committed last with mtime pinned so a default audit is
    deterministic (reference date derives from its mtime).
    """
    site = tmp_path / "site"
    site.mkdir()
    _git(site, "init", "-q")
    dates = dates or {}
    files = [f for f in (*pages, *extra)]
    for name in files:
        p = site / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"<!doctype html><title>{name}</title>", encoding="utf-8")
        _git(site, "add", "--", name)
        _git(site, "commit", "-qm", name, date=dates.get(name, D10))
    if entries is None:
        listed = list(pages)
        entries = "\n".join(
            f"  <url><loc>{BASE}/{n}</loc>"
            f"<lastmod>{dates.get(n, D10)}</lastmod></url>" for n in listed)
    sm = ('<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          f"{entries}\n</urlset>\n")
    (site / "sitemap.xml").write_text(sm, encoding="utf-8")
    _git(site, "add", "--", "sitemap.xml")
    _git(site, "commit", "-qm", "sitemap", date=D10)
    return site


def _laws(payload: dict) -> set:
    return {f["law"] for f in payload["findings"]}


def test_clean_fixture_has_no_findings(tmp_path):
    site = _repo(tmp_path)
    payload = mod.audit(site)
    assert payload["clean"], payload["findings"]
    assert payload["urls"] == 1
    e = payload["entries"][0]
    assert e["rel"] == "a.html" and e["status"] == "ok"
    assert e["source_max"] == D10 and e["lastmod"] == D10


def test_stale_same_stem_source_fires_F1(tmp_path):
    site = _repo(tmp_path, pages=("a.html",), extra=("a.json",),
                dates={"a.html": D10, "a.json": D20})
    payload = mod.audit(site)
    assert _laws(payload) == {"F1"}
    f = payload["findings"][0]
    assert f["loc"] == f"{BASE}/a.html"
    assert D20 in f["detail"] and "a.json" in f["detail"]
    assert payload["entries"][0]["status"] == "stale"


def test_grace_suppresses_minor_drift(tmp_path):
    site = _repo(tmp_path, pages=("a.html",), extra=("a.json",),
                dates={"a.html": D10, "a.json": "2026-12-11"})
    assert _laws(mod.audit(site)) == {"F1"}          # 1-day drift is real
    assert mod.audit(site, grace=3)["clean"]         # ... and grace-able


def test_lastmod_after_every_commit_fires_F2(tmp_path):
    site = _repo(tmp_path, entries=(
        f"  <url><loc>{BASE}/a.html</loc><lastmod>2027-06-01</lastmod></url>"))
    payload = mod.audit(site)
    assert _laws(payload) == {"F2"}
    assert "newest commit" in payload["findings"][0]["detail"]
    assert payload["entries"][0]["status"] == "unsupported"


def test_lastmod_future_vs_reference_fires_F2(tmp_path):
    # page committed D30 with matching lastmod, but the reference date is
    # pinned earlier: a date the crawler cannot trust yet.
    site = _repo(tmp_path, dates={"a.html": D30})
    payload = mod.audit(site, today=D20)
    assert _laws(payload) == {"F2"}
    assert "in the future" in payload["findings"][0]["detail"]


def test_untracked_page_fires_F3_not_F1(tmp_path):
    site = _repo(tmp_path, pages=("a.html",))
    (site / "b.html").write_text("<html></html>", encoding="utf-8")
    _git(site, "commit", "-q", "--allow-empty", "-m", "tip", date=D30)
    sm = (site / "sitemap.xml").read_text(encoding="utf-8").replace(
        "</urlset>",
        f"  <url><loc>{BASE}/b.html</loc><lastmod>{D10}</lastmod></url>\n"
        "</urlset>")
    site.joinpath("sitemap.xml").write_text(sm, encoding="utf-8")
    payload = mod.audit(site)
    assert _laws(payload) == {"F3"}   # D10 < repo tip D30 must NOT be F1
    e = [x for x in payload["entries"] if x["rel"] == "b.html"][0]
    assert e["status"] == "untracked" and e["sources"] == []


def test_readme_sibling_is_excluded_from_sources(tmp_path):
    # README.md shares the stem directory name only through the page stem?
    # No: exclusion is about non-content sources. Give the page a README in
    # its own dir AND a same-stem README — both must be ignored when newer.
    site = _repo(tmp_path, pages=("c.html",),
                 extra=("sub/README.md",), dates={"c.html": D10})
    (site / "README.md").write_text("docs", encoding="utf-8")
    _git(site, "add", "--", "README.md")
    _git(site, "commit", "-qm", "readme", date=D30)
    assert mod.audit(site)["clean"]   # newest commit is an excluded README


def test_only_content_extensions_join_the_source_set(tmp_path):
    site = _repo(tmp_path, pages=("a.html",), extra=("a.py",),
                 dates={"a.html": D10, "a.py": D20})
    assert mod.audit(site)["clean"]   # .py is not a content source
    payload = mod.audit(site, exts=["html", "htm", "py"])
    assert _laws(payload) == {"F1"}   # ... unless declared as one


def test_no_stem_grouping_ignores_siblings(tmp_path):
    site = _repo(tmp_path, pages=("a.html",), extra=("a.json",),
                 dates={"a.html": D10, "a.json": D20})
    assert mod.audit(site, stem_grouping=False)["clean"]


def test_root_loc_maps_to_index_html(tmp_path):
    site = _repo(tmp_path, pages=("index.html",), extra=(),
                entries=(f"  <url><loc>{BASE}/</loc>"
                         f"<lastmod>{D10}</lastmod></url>"))
    payload = mod.audit(site)
    assert payload["clean"], payload["findings"]
    assert payload["entries"][0]["rel"] == "index.html"


def test_missing_sitemap_and_non_git_repo_fire_F4(tmp_path):
    site = tmp_path / "empty"
    site.mkdir()
    payload = mod.audit(site)
    assert _laws(payload) == {"F4"}
    assert payload["clean"] is False


def test_broken_lastmod_and_missing_lastmod_take_F4_path(tmp_path):
    site = _repo(tmp_path, pages=("a.html", "b.html"), extra=(), entries=(
        f"  <url><loc>{BASE}/a.html</loc><lastmod>not-a-date</lastmod></url>\n"
        f"  <url><loc>{BASE}/b.html</loc></url>"))
    payload = mod.audit(site)
    assert _laws(payload) == {"F4"}
    assert sum("unparseable" in f["detail"] for f in payload["findings"]) == 1
    assert sum("no <lastmod>" in f["detail"] for f in payload["findings"]) == 1


def test_determinism_same_inputs_same_payload(tmp_path):
    site = _repo(tmp_path, pages=("a.html",), extra=("a.json",),
                 dates={"a.html": D10, "a.json": D20})
    a = json.dumps(mod.audit(site), sort_keys=True)
    b = json.dumps(mod.audit(site), sort_keys=True)
    assert a == b


def test_main_cli_rc_json_and_out(tmp_path):
    site = _repo(tmp_path)
    rc = mod.main(["--site", str(site), "--json"])
    assert rc == 0
    out = tmp_path / "report.md"
    rc2 = mod.main(["--site", str(site), "--today", "2026-01-01",
                    "--out", str(out)])
    assert rc2 == 1 and out.is_file()
    assert "# Sitemap lastmod vs source-freshness audit" in out.read_text()


def test_parse_w3c_date_accepts_and_rejects():
    assert mod.parse_w3c_date("2026-12-24") is not None
    assert mod.parse_w3c_date("2026-12-24T06:30:00+00:00") is not None
    assert mod.parse_w3c_date("2026-13-45") is None
    assert mod.parse_w3c_date("") is None


def test_live_site_derived_invariants():
    payload = mod.audit(SITE)
    assert payload["schema"] == mod.SCHEMA
    assert payload["urls"] == len(payload["entries"])
    assert payload["finding_count"] == len(payload["findings"])
    assert sum(payload["by_law"].values()) == payload["finding_count"]
    assert payload["clean"] == (payload["finding_count"] == 0)
    known = {"F1", "F2", "F3", "F4"}
    for f in payload["findings"]:
        assert f["law"] in known and f["detail"]
    repo_latest = payload["repo_latest_commit"]
    assert repo_latest
    for e in payload["entries"]:
        assert e["status"] in ("ok", "stale", "unsupported", "untracked")
        if e["source_max"]:
            assert e["source_max"] <= repo_latest
        if e["status"] != "untracked":
            assert (SITE / e["rel"]).is_file(), e["rel"]


def test_live_site_is_fresh():
    """CI pin: every real sitemap lastmod is git-justified as of this
    commit. Goes red exactly when a wave edits a page or its same-stem
    sources without bumping sitemap.xml — fix by refreshing the lastmod."""
    payload = mod.audit(SITE)
    assert payload["clean"], payload["findings"][:6]
