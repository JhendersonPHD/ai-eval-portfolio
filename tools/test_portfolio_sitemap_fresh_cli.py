#!/usr/bin/env python3
"""test_portfolio_sitemap_fresh_cli.py — W385 targeted tests for
tools/portfolio_sitemap_fresh_cli.py (manifest <-> sitemap fidelity).
tmp_path fixtures only; no clock; offline."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import portfolio_sitemap_fresh_cli as m  # noqa: E402

CLI = Path(__file__).resolve().parent / "portfolio_sitemap_fresh_cli.py"

HEAD = ('<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
TAIL = "</urlset>\n"


def sm(entries):
    """entries: list of (loc, lastmod|None) -> sitemap text. lastmod ==
    '' emits an EMPTY element; None omits it."""
    body = []
    for loc, lm in entries:
        row = ["  <url>", f"    <loc>{loc}</loc>"]
        if lm == "":
            row.append("    <lastmod></lastmod>")
        elif lm is not None:
            row.append(f"    <lastmod>{lm}</lastmod>")
        row.append("  </url>")
        body.append("\n".join(row))
    return HEAD + "\n".join(body) + ("\n" if body else "") + TAIL


def mf(base, routes):
    return json.dumps({"base_url": base, "routes": routes}, indent=1)


def write_pair(tmp_path, manifest_text, sitemap_text):
    mp = tmp_path / "manifest.json"
    sp = tmp_path / "sitemap.xml"
    mp.write_text(manifest_text, encoding="utf-8")
    sp.write_text(sitemap_text, encoding="utf-8")
    return mp, sp


def run_audit(tmp_path, manifest_text, sitemap_text):
    mp, sp = write_pair(tmp_path, manifest_text, sitemap_text)
    base, decls, dc = m.load_manifest(mp)
    entries, ec = m.parse_sitemap(sp)
    return m.audit(base, decls, dc, entries, ec)


def laws(payload):
    return sorted((f["law"], f["key"]) for f in payload["findings"])


# ---------- happy path ----------

def test_fully_consistent_pair_is_clean(tmp_path):
    man = mf("https://e.example/", [
        {"path": "/index.html", "lastmod": "2026-12-20"},
        {"path": "about.html", "lastmod": "2026-12-19", "priority": 0.6},
        {"path": "/blog.html"},  # no declared date -> nothing to be faithful to
    ])
    smt = sm([("https://e.example/index.html", "2026-12-20"),
              ("https://e.example/about.html", "2026-12-19T08:30:00+00:00"),
              ("https://e.example/blog.html", None)])
    p = run_audit(tmp_path, man, smt)
    assert p["findings"] == [] and p["rc"] == 0
    assert p["census"]["routes_usable"] == 3
    assert p["census"]["entries_audited"] == 3
    # date-only vs datetime same day is CONSISTENT (no UTC shift)


# ---------- N1 route_unpublished ----------

def test_n1_declared_route_missing_from_sitemap(tmp_path):
    man = mf("https://e.example", [
        {"path": "/a.html", "lastmod": "2026-12-01"},
        {"path": "/b.html"},
    ])
    p = run_audit(tmp_path, man, sm([("https://e.example/a.html",
                                      "2026-12-01")]))
    assert laws(p) == [("N1", "https://e.example/b.html")]
    assert "no matching <loc>" in p["findings"][0]["detail"]


# ---------- N2 loc_undeclared ----------

def test_n2_published_loc_absent_from_manifest(tmp_path):
    man = mf("https://e.example", [{"path": "/a.html"}])
    p = run_audit(tmp_path, man,
                  sm([("https://e.example/a.html", None),
                      ("https://e.example/ghost.html", "2026-12-02")]))
    assert laws(p) == [("N2", "https://e.example/ghost.html")]


# ---------- N3 lastmod_dropped ----------

def test_n3_valid_manifest_date_dropped_omitted_and_empty(tmp_path):
    man = mf("https://e.example", [
        {"path": "/a.html", "lastmod": "2026-12-05"},
        {"path": "/b.html", "lastmod": "2026-12-06T10:00:00Z"},
    ])
    p = run_audit(tmp_path, man,
                  sm([("https://e.example/a.html", None),
                      ("https://e.example/b.html", "")]))
    assert laws(p) == [("N3", "https://e.example/a.html"),
                       ("N3", "https://e.example/b.html")]
    d = {f["key"]: f["detail"] for f in p["findings"]}
    assert "EMPTY <lastmod/>" in d["https://e.example/b.html"]
    assert "has no <lastmod>" in d["https://e.example/a.html"]


def test_invalid_manifest_date_is_builders_law_not_n3(tmp_path):
    # manifest lastmod fails the builder regex -> counted lastmod_invalid,
    # no N3 even though the sitemap entry is dateless.
    man = mf("https://e.example", [
        {"path": "/a.html", "lastmod": "Dec 5 2026"}])
    p = run_audit(tmp_path, man, sm([("https://e.example/a.html", None)]))
    assert p["findings"] == []
    assert p["census"]["routes_lastmod_invalid"] == 1


# ---------- N4 lastmod_divergent ----------

def test_n4_different_day_fires(tmp_path):
    man = mf("https://e.example", [{"path": "/a.html",
                                    "lastmod": "2026-12-20"}])
    p = run_audit(tmp_path, man,
                  sm([("https://e.example/a.html", "2026-12-14")]))
    assert laws(p) == [("N4", "https://e.example/a.html")]
    assert "2026-12-20 vs 2026-12-14" in p["findings"][0]["detail"]


def test_n4_same_day_offset_datetime_is_consistent(tmp_path):
    # The day CLAIMED in the declared offset is the comparison; no UTC shift:
    # 2026-12-20T23:00:00+05:00 IS the 20th, matching a date-only 2026-12-20.
    man = mf("https://e.example", [
        {"path": "/a.html", "lastmod": "2026-12-20"}])
    p = run_audit(tmp_path, man,
                  sm([("https://e.example/a.html",
                       "2026-12-20T23:00:00+05:00")]))
    assert p["findings"] == []


def test_n4_only_when_manifest_declared_valid_date(tmp_path):
    # sitemap has a date, manifest declares none -> nothing to diverge from.
    man = mf("https://e.example", [{"path": "/a.html"}])
    p = run_audit(tmp_path, man,
                  sm([("https://e.example/a.html", "2026-12-01")]))
    assert p["findings"] == []
    assert p["census"]["routes_undeclared_dates"] == 1


# ---------- N5 base_url_drift ----------
def test_n5_host_scheme_drift_cascades_into_n1_n2(tmp_path):
    # A loc whose scheme/host differs never byte-matches its declaration:
    # N5 explains the origin, N1/N2 record the per-URL consequence. All three
    # firing together is the intended semantics, pinned verbatim.
    man = mf("https://e.example", [
        {"path": "/a.html"}, {"path": "/b.html"}, {"path": "/c.html"}])
    p = run_audit(tmp_path, man, sm([
        ("https://e.example/a.html", None),
        ("http://e.example/b.html", None),          # scheme drift
        ("https://legacy.example/c.html", None),    # host drift
    ]))
    assert laws(p) == [
        ("N1", "https://e.example/b.html"),
        ("N1", "https://e.example/c.html"),
        ("N2", "http://e.example/b.html"),
        ("N2", "https://legacy.example/c.html"),
        ("N5", "http://e.example/"),
        ("N5", "https://legacy.example/"),
    ]
    assert p["by_law"] == {"N1": 2, "N2": 2, "N3": 0, "N4": 0, "N5": 2}


def test_n5_port_participates(tmp_path):
    man = mf("https://e.example:8443", [{"path": "/a.html"}])
    p = run_audit(tmp_path, man, sm([("https://e.example/a.html", None)]))
    assert laws(p) == [("N1", "https://e.example:8443/a.html"),
                       ("N2", "https://e.example/a.html"),
                       ("N5", "https://e.example/")]

def test_n5_unparsable_base_fires_once(tmp_path):
    man = mf("e.example", [{"path": "/a.html"}])  # no scheme
    p = run_audit(tmp_path, man, sm([("https://e.example/a.html", None)]))
    n5 = [f for f in p["findings"] if f["law"] == "N5"]
    assert len(n5) == 1 and "no parsable scheme://host" in n5[0]["detail"]


def test_bare_list_manifest_skips_n5(tmp_path):
    man = json.dumps([{"path": "https://e.example/a.html",
                       "lastmod": "2026-12-01"}])
    p = run_audit(tmp_path, man,
                  sm([("https://e.example/a.html", "2026-12-01")]))
    assert p["findings"] == []
    assert p["census"]["base_origin"] is None


# ---------- counting-only axes (owners elsewhere) ----------

def test_duplicate_loc_counted_not_fired(tmp_path):
    man = mf("https://e.example", [{"path": "/a.html",
                                    "lastmod": "2026-12-01"}])
    s = sm([("https://e.example/a.html", "2026-12-01"),
            ("https://e.example/a.html", "2026-12-09")])  # W357 U1 owns
    p = run_audit(tmp_path, man, s)
    assert p["findings"] == []
    assert p["census"]["entries_dup_loc"] == 1


def test_route_path_collision_first_wins(tmp_path):
    man = mf("https://e.example", [
        {"path": "/a.html", "lastmod": "2026-12-01"},
        {"path": "a.html", "lastmod": "2026-12-30"},  # collides w/ first
    ])
    p = run_audit(tmp_path, man,
                  sm([("https://e.example/a.html", "2026-12-01")]))
    assert p["findings"] == []
    assert p["census"]["routes_colliding"] == 1


def test_changefreq_priority_counted_as_ignored(tmp_path):
    man = mf("https://e.example", [{"path": "/a.html"}])
    s = (HEAD + '  <url>\n    <loc>https://e.example/a.html</loc>\n'
         '    <changefreq>weekly</changefreq>\n    <priority>0.9</priority>\n'
         '  </url>\n' + TAIL)
    p = run_audit(tmp_path, man, s)
    assert p["findings"] == []
    assert p["census"]["ignored_by_google"] == {"changefreq": 1,
                                                "priority": 1}


def test_non_object_route_and_empty_path_skipped_counted(tmp_path):
    man = mf("https://e.example", ["nope", {"path": "  "},
                                   {"path": "/ok.html"}])
    p = run_audit(tmp_path, man, sm([("https://e.example/ok.html", None)]))
    assert p["findings"] == []
    assert p["census"]["routes_skipped"] == 2


def test_absolute_path_passthrough(tmp_path):
    man = mf("https://e.example", [
        {"path": "https://cdn.example/video.html"}])
    p = run_audit(tmp_path, man, sm([("https://cdn.example/video.html",
                                      None)]))
    # absolute route: fidelity ok; N5 does NOT fire because cdn.example is a
    # loc origin outside base -> it DOES fire (documented behaviour).
    assert laws(p) == [("N5", "https://cdn.example/")]


# ---------- normalisation ----------

def test_root_path_maps_to_base_slash(tmp_path):
    man = mf("https://e.example/", [{"path": "/"}])
    p = run_audit(tmp_path, man, sm([("https://e.example/", None)]))
    assert p["findings"] == []


def test_base_trailing_slash_double_slash_collapse(tmp_path):
    man = mf("https://e.example//", [{"path": "///a.html"}])
    p = run_audit(tmp_path, man, sm([("https://e.example/a.html", None)]))
    assert p["findings"] == []


# ---------- input laws (rc 2) ----------

def _cli(mp, sp, *extra):
    return subprocess.run([sys.executable, str(CLI), str(mp), str(sp), *extra],
                          capture_output=True, text=True)


def test_input_laws_exit_2(tmp_path):
    mp, sp = write_pair(tmp_path, mf("https://e.example",
                                     [{"path": "/a.html"}]),
                        sm([("https://e.example/a.html", None)]))
    r = _cli(mp, sp)
    assert r.returncode == 0 and "findings: **0**" in r.stdout

    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    r = _cli(bad, sp)
    assert r.returncode == 2 and "manifest JSON invalid" in r.stderr

    idx = tmp_path / "index.xml"
    idx.write_text('<?xml version="1.0"?><sitemapindex xmlns="http://www'
                   '.sitemaps.org/schemas/sitemap/0.9"></sitemapindex>',
                   encoding="utf-8")
    r = _cli(mp, idx)
    assert r.returncode == 2 and "sitemapindex" in r.stderr

    empty = tmp_path / "empty.xml"
    empty.write_text(HEAD + TAIL, encoding="utf-8")
    r = _cli(mp, empty)
    assert r.returncode == 2 and "no auditable" in r.stderr

    nun = tmp_path / "nun.json"
    nun.write_text(mf("https://e.example", []), encoding="utf-8")
    r = _cli(nun, sp)
    assert r.returncode == 2 and "no usable routes" in r.stderr

    r = _cli(tmp_path / "missing.json", sp)
    assert r.returncode == 2 and "unreadable" in r.stderr


def test_xml_parse_error_exit_2(tmp_path):
    mp, _ = write_pair(tmp_path, mf("https://e.example",
                                    [{"path": "/a.html"}]), "")
    sp = tmp_path / "sitemap.xml"
    sp.write_text(HEAD + "  <url><loc>x", encoding="utf-8")
    r = _cli(mp, sp)
    assert r.returncode == 2 and "XML invalid" in r.stderr


# ---------- output contract ----------

def test_json_format_and_json_out_contract(tmp_path):
    mp, sp = write_pair(tmp_path, mf("https://e.example", [
        {"path": "/a.html", "lastmod": "2026-12-01"},
        {"path": "/gone.html"}]),
        sm([("https://e.example/a.html", None),
            ("https://e.example/x.html", None)]))
    r = _cli(mp, sp, "--format", "json")
    assert r.returncode == 1
    payload = json.loads(r.stdout)
    assert payload["schema"] == m.SCHEMA
    assert {"schema", "findings", "finding_count", "by_law", "census",
            "rc"} <= set(payload)
    assert payload["by_law"] == {"N1": 1, "N2": 1, "N3": 1, "N4": 0,
                                 "N5": 0}
    out = tmp_path / "out.json"
    r2 = _cli(mp, sp, "--format", "json", "--json-out", str(out))
    assert out.read_text(encoding="utf-8").strip() == r2.stdout.strip()


def test_findings_sorted_and_deterministic(tmp_path):
    man = mf("https://e.example", [
        {"path": "/z.html"}, {"path": "/a.html"}, {"path": "/m.html",
                                                   "lastmod": "2026-12-01"}])
    smt = sm([("https://e.example/q.html", None),
              ("https://e.example/zz.html", None),
              ("https://e.example/m.html", "2026-11-30")])
    keys = []
    for _ in range(3):
        p = run_audit(tmp_path, man, smt)
        keys.append(json.dumps(p["findings"], sort_keys=True))
    assert keys[0] == keys[1] == keys[2]
    ordered = laws(p)
    assert ordered == [("N1", "https://e.example/a.html"),
                       ("N1", "https://e.example/z.html"),
                       ("N2", "https://e.example/q.html"),
                       ("N2", "https://e.example/zz.html"),
                       ("N4", "https://e.example/m.html")]
    assert ordered == sorted(ordered)


def test_lastmod_regex_accepts_builder_forms():
    for ok in ("2026-12-01", "2026-12-01T08:30:00Z",
               "2026-12-01t08:30:00.123+05:30",
               "2026-12-01T08:30:00-0400"):
        assert m.lastmod_ok(ok), ok
    for bad in ("2026-12-01 08:30", "12/01/2026", "", "  ",
                "2026-12-01T08:30", None, 12345):
        assert not m.lastmod_ok(bad), bad


EX = Path(__file__).resolve().parent / "portfolio_sitemap_fresh_examples"


def test_dogfood_corpus(tmp_path):
    # README contract: clean -> rc0, dirty -> exactly one of each law.
    base, decls, dc = m.load_manifest(EX / "clean.manifest.json")
    entries, ec = m.parse_sitemap(EX / "clean.sitemap.xml")
    p = m.audit(base, decls, dc, entries, ec)
    assert p["rc"] == 0 and p["findings"] == []

    base, decls, dc = m.load_manifest(EX / "dirty.manifest.json")
    entries, ec = m.parse_sitemap(EX / "dirty.sitemap.xml")
    p = m.audit(base, decls, dc, entries, ec)
    assert p["rc"] == 1
    assert p["by_law"] == {"N1": 1, "N2": 2, "N3": 1, "N4": 1, "N5": 1}
    assert (p["census"]["entries_empty_lastmod"],
            p["census"]["ignored_by_google"]) == (1, {"changefreq": 0,
                                                      "priority": 0})
    r = subprocess.run([sys.executable, str(CLI),
                        str(EX / "dirty.manifest.json"),
                        str(EX / "dirty.sitemap.xml")],
                       capture_output=True, text=True)
    assert r.returncode == 1
