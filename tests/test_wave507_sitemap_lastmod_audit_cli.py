"""Wave 507 — tests for ``scripts/sitemap_lastmod_audit_cli.py``.

Offline only: every fixture is a synthetic ``urlset`` written under pytest
``tmp_path``; nothing is fetched. Covers the URL-identity laws S1-S5 (duplicate
identity, path-case collision under each ``--host-case``, scheme, host, URI
characters), the W3C-Datetime laws S6-S8 (calendar validation, zone-offset
form, ``--as-of`` future gate), the namespace-scoped schema law S9 with the
video/image/news extension census and the A9 order advisory, the A1-A8
advisories, the rc matrix (0/1/2/3), ``--strict-advisories``, determinism, and
the live ``site/sitemap.xml`` census.

The positioning half is explicit: ``tools/check_sitemap.py`` (W357) is a text
scraper, so the same fixtures that pass it rc0 fail this tool rc1, and the
legal-but-uppercase ``HTTPS://`` scheme that W357 rejects is accepted here.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "sitemap_lastmod_audit_cli.py"
W357 = REPO / "tools" / "check_sitemap.py"
LIVE = REPO / "site" / "sitemap.xml"

NS = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'


def urlset(inner: str, *, attrs: str = NS) -> str:
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset %s>\n%s\n</urlset>\n'
            % (attrs, inner))


def entry(loc: str, lastmod: str | None = None, *extra: str) -> str:
    lm = "<lastmod>%s</lastmod>" % lastmod if lastmod is not None else ""
    return "  <url><loc>%s</loc>%s%s</url>" % (loc, lm, "".join(extra))


def write(tmp_path: Path, body: str, *, name: str = "sitemap.xml") -> Path:
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body, encoding="utf-8")
    return p


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True, timeout=120)


def audit_json(tmp_path: Path, body: str, *args: str, name: str = "sitemap.xml") -> tuple[int, dict, str]:
    p = write(tmp_path, body, name=name)
    out = tmp_path / "r.json"
    r = run_cli("--sitemap", str(p), "--json-out", str(out), "--quiet", *args)
    payload = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    return r.returncode, payload, r.stdout + r.stderr


def laws(result: dict) -> dict:
    return result["by_law"]


def advs(result: dict) -> dict:
    return result["by_advisory"]


# ---------------------------------------------------------------------------
# (a) core identity + datetime laws
# ---------------------------------------------------------------------------

def test_duplicate_and_case_collision_and_core_laws(tmp_path: Path) -> None:
    body = urlset("\n".join([
        entry("https://site.example/dup.html", "2026-12-30"),
        entry("https://site.example/dup.html", "2026-12-31"),
        entry("https://site.example/Case.html", "2026-12-30"),
        entry("https://site.example/case.html", "2026-12-30"),
        entry("http://site.example/plain.html", "2026-12-30"),
        entry("https://other.example/x.html", "2026-12-30"),
        entry("https://site.example/bad.html", "2026-13-01"),
        entry("https://site.example/z.html", "2026-12-30T23:10:00"),          # no zone -> S7
    ]))
    rc, res, text = audit_json(tmp_path, body)
    assert rc == 1
    assert res["entries"] == 8
    assert res["origin"] == "site.example"
    assert laws(res) == {
        "duplicate_url": 1,
        "case_colliding_duplicate": 1,
        "non_https_scheme": 1,
        "host_mismatch_or_inabsolute": 1,
        "lastmod_invalid_iso": 1,
        "lastmod_time_without_zone": 1,
    }
    dup = next(f for f in res["findings"] if f["law"] == "duplicate_url")
    assert dup["line"] == 4 and "first seen line 3" in dup["detail"]
    case = next(f for f in res["findings"] if f["law"] == "case_colliding_duplicate")
    assert case["line"] == 6
    http = next(f for f in res["findings"] if f["law"] == "non_https_scheme")
    assert "'http'" in http["detail"]
    host = next(f for f in res["findings"] if f["law"] == "host_mismatch_or_inabsolute")
    assert "not the sitemap origin" in host["detail"]
    # every row carries a real editor line number
    assert all(f["line"] and 3 <= f["line"] <= 10 for f in res["findings"])

    # case collision is symmetric in entry order
    flip = urlset("\n".join([
        entry("https://site.example/case.html", "2026-12-30"),
        entry("https://site.example/Case.html", "2026-12-30"),
    ]))
    rc2, res2, _ = audit_json(tmp_path, flip, name="flip.xml")
    assert rc2 == 1 and laws(res2) == {"case_colliding_duplicate": 1}

    # under a case-SENSITIVE origin the collision demotes to advisory A7
    rc3, res3, _ = audit_json(tmp_path, flip, "--host-case", "sensitive",
                               name="sens.xml")
    assert rc3 == 0
    assert advs(res3) == {"case_colliding_pair": 1}
    assert res3["findings"] == []


def test_as_of_future_gate_stays_clock_free(tmp_path: Path) -> None:
    body = urlset(entry("https://site.example/f.html", "2026-12-25T00:00:00Z"))
    rc, res, _ = audit_json(tmp_path, body)
    assert rc == 0 and res["future_check"] == "off" and res["as_of"] is None

    rc1, res1, _ = audit_json(tmp_path, body, "--as-of", "2026-12-01", name="a1.xml")
    assert rc1 == 1 and laws(res1) == {"lastmod_future": 1}
    assert res1["future_check"] == "on" and res1["as_of"] == "2026-12-01"

    rc2, res2, _ = audit_json(tmp_path, body, "--as-of", "2026-12-26", name="a2.xml")
    assert rc2 == 0 and res2["findings"] == []


# ---------------------------------------------------------------------------
# (b) positioning: W357 blindness probes
# ---------------------------------------------------------------------------

def test_w357_blindness_probes(tmp_path: Path) -> None:
    assert W357.exists()

    # namespaced-with-prefix document: regex <url> finds NOTHING
    prefix = urlset(
        '  <sm:url xmlns:sm="http://www.sitemaps.org/schemas/sitemap/0.9">'
        "<sm:loc>https://site.example/p.html</sm:loc>"
        "<sm:lastmod>2026-13-01</sm:lastmod></sm:url>", attrs="")
    p = write(tmp_path, prefix)
    w = subprocess.run([sys.executable, str(W357), str(p)],
                       capture_output=True, text=True, timeout=120)
    assert w.returncode == 0 and "entries=0" in w.stdout  # blind
    rc, res, _ = audit_json(tmp_path, prefix, name="prefix.xml")
    assert rc == 1 and res["entries"] == 1
    assert laws(res) == {"lastmod_invalid_iso": 1}
    assert res["findings"][0]["line"] == 3
    badcal = urlset("\n".join([entry("https://site.example/b1.html", "2026-13-01"),
                               entry("https://site.example/b2.html", "2026-02-30")]))
    p = write(tmp_path, badcal, name="badcal.xml")
    w = subprocess.run([sys.executable, str(W357), str(p)],
                       capture_output=True, text=True, timeout=120)
    assert w.returncode == 0  # W357 accepts month 13
    rc, res, _ = audit_json(tmp_path, badcal, name="badcal2.xml")
    assert rc == 1 and laws(res) == {"lastmod_invalid_iso": 2}
    assert sorted(f["line"] for f in res["findings"]) == [3, 4]

    # +0200 colon-less offset: W357 accepts, W3C Datetime does not (S6, not S7)
    zone = urlset(entry("https://site.example/z.html", "2026-12-30T23:10:00+0200"))
    p = write(tmp_path, zone, name="zone.xml")
    w = subprocess.run([sys.executable, str(W357), str(p)],
                       capture_output=True, text=True, timeout=120)
    assert w.returncode == 0
    rc, res, _ = audit_json(tmp_path, zone, name="zone2.xml")
    assert rc == 1 and laws(res) == {"lastmod_invalid_iso": 1}
    assert "+0200" in res["findings"][0]["detail"]

    # a MISSING zone is the distinct law S7 (sitemaps.org FAQ)
    nozone = urlset(entry("https://site.example/z2.html", "2026-12-30T23:10:00"))
    rc, res, _ = audit_json(tmp_path, nozone, name="nozone.xml")
    assert rc == 1 and laws(res) == {"lastmod_time_without_zone": 1}

    # the legal uppercase scheme: W357 FALSE-POSITIVES, we accept
    up = urlset(entry("HTTPS://SITE.EXAMPLE/u.html", "2026-12-30"))
    p = write(tmp_path, up, name="up.xml")
    w = subprocess.run([sys.executable, str(W357), str(p)],
                       capture_output=True, text=True, timeout=120)
    assert w.returncode == 1 and "non_https_loc" in w.stdout
    rc, res, _ = audit_json(tmp_path, up, name="up2.xml")
    assert rc == 0 and res["findings"] == []

    # CDATA + entity decoding: text scrapers see raw markup
    cdata = urlset("  <url><loc><![CDATA[https://site.example/c.html]]></loc>"
                   "<lastmod><![CDATA[2026-13-01]]></lastmod></url>")
    rc, res, _ = audit_json(tmp_path, cdata, name="cdata.xml")
    assert rc == 1 and laws(res) == {"lastmod_invalid_iso": 1}
    assert res["census"]["locs_seen"] == 1

    ent = urlset(entry("https://site.example/&amp;.html", "2026-12-30T23:10"))
    rc, res, _ = audit_json(tmp_path, ent, name="ent.xml")
    assert laws(res) == {"lastmod_time_without_zone": 1}
    assert "malformed_uri" not in laws(res)  # decoded & is legal


# ---------------------------------------------------------------------------
# (c) scheme / URI-character / advisory laws
# ---------------------------------------------------------------------------

def test_scheme_host_uri_character_laws(tmp_path: Path) -> None:
    body = urlset("\n".join([
        entry("https://site.example/ok.html", "2026-12-30"),
        entry("//cdn.example/rel.html", "2026-12-30"),
        entry("https:/site.example/one-slash.html", "2026-12-30"),
        entry("ftp://site.example/ftp.html", "2026-12-30"),
        entry("https://10.0.0.8/literal.html", "2026-12-30"),
        entry("https://site.example/spaced page.html", "2026-12-30"),
        entry("https://site.example/esc%zzaping.html", "2026-12-30"),
        entry("https://site.example/%2.html", "2026-12-30"),
        entry("https://site.example/caf\u00e9.html", "2026-12-30"),
        entry("https://site.example/frag.html#top", "2026-12-30"),
        "  <url></url>",
    ]))
    rc, res, _ = audit_json(tmp_path, body, "--origin", "site.example")
    assert rc == 1
    assert laws(res) == {
        "non_https_scheme": 3,     # // (no scheme), ftp:, missing <loc>
        "host_mismatch_or_inabsolute": 3,  # cdn.example, https:/x no authority, IP literal
        "malformed_uri": 4,        # space, %zz, %2, raw non-ASCII
    }
    assert advs(res) == {"loc_has_fragment": 1, "entry_without_lastmod": 1}
    text = json.dumps(res)
    assert "10.0.0.8" not in text  # IP literals are redacted in every row
    assert "[ipv4-literal]" in text


def test_advisories_a1_a2_a3_a4_a5_and_strict(tmp_path: Path) -> None:
    body = urlset("\n".join([
        entry("https://site.example/a", None),
        entry("https://site.example/a/", "2026-12-30"),
        entry("https://site.example/index.html", "1970-01-01"),
        entry("https://site.example/", "2026-12-30T09:00:00Z"),
    ]))
    rc, res, _ = audit_json(tmp_path, body)
    assert rc == 0  # advisories are rc-neutral without the flag
    assert advs(res) == {
        "entry_without_lastmod": 1,
        "near_duplicate_slash_pair": 1,
        "default_document_alias": 1,
        "builder_default_date": 1,
        "precision_mixed": 1,
    }
    rc_strict, res_strict, _ = audit_json(tmp_path, body, "--strict-advisories",
                                          name="strict.xml")
    assert rc_strict == 1
    assert res_strict["findings"] == []  # strict escalates exit code, not rows


# ---------------------------------------------------------------------------
# (d) S9 namespace scoping + extension census + A9 order
# ---------------------------------------------------------------------------

def test_schema_law_is_namespace_scoped(tmp_path: Path) -> None:
    video = urlset(
        "  <url xmlns:video=\"http://www.google.com/schemas/sitemap-video/1.1\">"
        "<loc>https://site.example/watch.html</loc><lastmod>2026-12-30</lastmod>"
        "<video:video><video:title>Reel</video:title></video:video></url>")
    rc, res, _ = audit_json(tmp_path, video)
    assert rc == 0 and res["findings"] == []
    assert res["census"]["extension_children"] == {"video (foreign ns)": 1}

    weird = urlset("  <url %s><loc>https://site.example/w.html</loc>"
                   "<priority>0.8</priority><priority>0.6</priority>"
                   "<mystery>x</mystery></url>" % NS)
    rc, res, _ = audit_json(tmp_path, weird, name="weird.xml")
    assert rc == 1 and laws(res) == {"schema_child_violation": 1}
    detail = res["findings"][0]["detail"]
    assert "mystery" in detail and "repeated 2 times" in detail

    order = urlset("  <url><loc>https://site.example/o.html</loc>"
                   "<changefreq>weekly</changefreq><priority>0.7</priority>"
                   "<lastmod>2026-12-30</lastmod></url>")
    rc, res, _ = audit_json(tmp_path, order, name="order.xml")
    assert rc == 0
    assert advs(res) == {"child_order_deviation": 1}
    assert "XSD sequence requires" in res["advisories"][0]["detail"]


# ---------------------------------------------------------------------------
# (e) input laws and the rc matrix
# ---------------------------------------------------------------------------

def test_input_laws_fail_closed_rc2(tmp_path: Path) -> None:
    cases = {
        "broken": '<?xml version="1.0"?>\n<urlset %s>\n  <url><loc>x</loc>\n' % NS,
        "index": '<sitemapindex %s>\n  <sitemap><loc>https://site.example/a.xml'
                 "</loc></sitemap>\n</sitemapindex>" % NS,
        "wrongns": urlset(entry("https://site.example/a.html", "2026-12-30"),
                          attrs='xmlns="http://example.com/other-ns"'),
        "empty": urlset("  <!-- nothing announced -->"),
    }
    for name, body in cases.items():
        rc, _res, text = audit_json(tmp_path, body, name=name + ".xml")
        assert rc == 2, (name, text)

    rc, _, text = audit_json(tmp_path, cases["broken"], name="broken2.xml")
    assert "not well-formed" in text and "line 4" in text  # parser reports EOF
    _, _, text = audit_json(tmp_path, cases["index"], name="index2.xml")
    assert "sitemapindex" in text
    _, _, text = audit_json(tmp_path, cases["wrongns"], name="wrongns2.xml")
    assert "namespace" in text
    _, _, text = audit_json(tmp_path, cases["empty"], name="empty2.xml")
    assert "zero <url> entries" in text

    # missing file -> 2, never a traceback; unreadable argument
    r = run_cli("--sitemap", str(tmp_path / "nope.xml"))
    assert r.returncode == 2 and "Traceback" not in r.stderr

    # bad --as-of -> 2
    ok = urlset(entry("https://site.example/a.html", "2026-12-30"))
    rc, _, text = audit_json(tmp_path, ok, "--as-of", "2026-13-99", name="asof.xml")
    assert rc == 2 and "--as-of" in text

    # protected paths -> 3 BEFORE existence is checked (fail closed early)
    missing_guarded = tmp_path / "ZWork" / "sitemap.xml"
    r = run_cli("--sitemap", str(missing_guarded))
    assert r.returncode == 3 and "protected path" in r.stderr


def test_output_files_and_quiet(tmp_path: Path) -> None:
    body = urlset(entry("https://site.example/a.html", "2026-12-30"))
    p = write(tmp_path, body)
    js, md = tmp_path / "r.json", tmp_path / "r.md"
    r = run_cli("--sitemap", str(p), "--json-out", str(js), "--md-out", str(md))
    assert r.returncode == 0
    assert md.exists() and "# Sitemap lastmod / URL audit" in md.read_text(encoding="utf-8")
    assert json.loads(js.read_text(encoding="utf-8"))["entries"] == 1
    r2 = run_cli("--sitemap", str(p), "--quiet")
    assert r2.stdout == ""


# ---------------------------------------------------------------------------
# (f) determinism + live census
# ---------------------------------------------------------------------------

def test_byte_identical_across_runs(tmp_path: Path) -> None:
    body = urlset("\n".join([
        entry("https://site.example/x.html", "2026-12-30"),
        entry("https://site.example/x.html", "2026-12-29"),
        entry("http://site.example/y.html", "2026-13-01"),
        entry("https://other.example/z.html", "2026-12-30 23:10"),
    ]))
    p = write(tmp_path, body)
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    ra = run_cli("--sitemap", str(p), "--json-out", str(a), "--quiet")
    rb = run_cli("--sitemap", str(p), "--json-out", str(b), "--quiet")
    assert ra.returncode == rb.returncode == 1
    assert a.read_bytes() == b.read_bytes()
    ma, mb = tmp_path / "a.md", tmp_path / "b.md"
    run_cli("--sitemap", str(p), "--md-out", str(ma), "--quiet")
    run_cli("--sitemap", str(p), "--md-out", str(mb), "--quiet")
    assert ma.read_bytes() == mb.read_bytes()


@pytest.mark.skipif(not LIVE.exists(), reason="live site sitemap absent")
def test_live_sitemap_census_pinned(tmp_path: Path) -> None:
    out = tmp_path / "w507-live.json"
    r = run_cli("--sitemap", str(LIVE), "--json-out", str(out), "--quiet")
    assert r.returncode == 0, r.stdout + r.stderr
    res = json.loads(out.read_text(encoding="utf-8"))
    assert res["schema"] == "l3-portfolio/sitemap-lastmod-audit/v1"
    assert res["entries"] == 147
    assert res["origin"] == "jonathonhendersonphd.com"
    assert res["host_case"] == "insensitive"
    assert res["future_check"] == "off"
    assert res["findings"] == []
    assert res["by_law"] == {}
    assert res["by_advisory"] == {"child_order_deviation": 9}
    assert res["census"] == {
        "entries": 147, "locs_seen": 147, "lastmods_seen": 147,
        "lines_from_parser": True, "distinct_identity_keys": 147,
        "hosts": 1, "lastmod_kinds": {"date": 147, "datetime": 0, "nozone": 0, "invalid": 0},
        "schemes": 1, "extension_children": {"video (foreign ns)": 24},
    }
