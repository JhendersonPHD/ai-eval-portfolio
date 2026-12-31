#!/usr/bin/env python3
"""test_build_site_sitemap_robots.py — pins for the 14 laws of
build_site_sitemap_robots.py (wave 324, et6_l7_repo_hygiene_and_tests).

Every test asserts BEHAVIOUR (rc, emitted artefacts, finding codes,
byte-parity), never incidental defaults. Deterministic: no clock, no
network, tmp_path fixtures only.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "build_site_sitemap_robots.py"
FIXTURE = HERE / "sitemap_robots_example.json"

_spec = importlib.util.spec_from_file_location("build_site_sitemap_robots", TOOL)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

SCHEMA = mod.SCHEMA
BASE = "https://example.com"


def clean_spec(**overrides):
    spec = {
        "schema": SCHEMA,
        "site_base_url": BASE,
        "routes": [{"path": "/"}],
        "robots": {"allow": ["/"], "disallow": ["/admin"]},
    }
    spec.update(overrides)
    return spec


def write_spec(tmp_path, spec, name="spec.json"):
    path = tmp_path / name
    path.write_text(json.dumps(spec), encoding="utf-8")
    return str(path)


def render_cli(args, stdin_text=None):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          input=stdin_text, capture_output=True, text=True)


def codes(payload):
    return [f["code"] for f in payload["findings"]]


# ---------------------------------------------------------------- law 1 / 13
def test_schema_mismatch_rc2(tmp_path):
    assert mod.main([write_spec(tmp_path, clean_spec(schema="wrong/v9"))]) == 2


def test_schema_missing_rc2(tmp_path):
    spec = clean_spec()
    del spec["schema"]
    assert mod.main([write_spec(tmp_path, spec)]) == 2


def test_bad_json_rc2(tmp_path):
    path = tmp_path / "broken.json"
    path.write_text("{not json", encoding="utf-8")
    assert mod.main([str(path)]) == 2


def test_empty_file_rc2(tmp_path):
    path = tmp_path / "empty.json"
    path.write_text("   ", encoding="utf-8")
    assert mod.main([str(path)]) == 2


def test_missing_file_rc2(tmp_path):
    assert mod.main([str(tmp_path / "nope.json")]) == 2


def test_non_object_spec_rc2(tmp_path):
    path = tmp_path / "list.json"
    path.write_text("[1, 2]", encoding="utf-8")
    assert mod.main([str(path)]) == 2


def test_routes_missing_rc2(tmp_path):
    spec = clean_spec()
    del spec["routes"]
    assert mod.main([write_spec(tmp_path, spec)]) == 2


def test_routes_empty_rc2(tmp_path):
    assert mod.main([write_spec(tmp_path, clean_spec(routes=[]))]) == 2


def test_routes_not_list_rc2(tmp_path):
    assert mod.main([write_spec(tmp_path, clean_spec(routes={"path": "/"}))]) == 2


def test_clean_spec_rc0(tmp_path):
    assert mod.main([write_spec(tmp_path, clean_spec())]) == 0


# ---------------------------------------------------------------- law 2
@pytest.mark.parametrize("base,ok", [
    ("http://example.com", True),
    ("https://example.com/site", True),
    ("https://example.com:8080", True),
    ("example.com", False),
    ("ftp://example.com", False),
    ("https://example.com/", False),
    ("https://example.com/?q=1", False),
    ("https://example.com/#frag", False),
    ("https://exa mple.com", False),
    (None, False),
])
def test_base_url_law(base, ok):
    payload = mod.render(clean_spec(site_base_url=base))
    assert ("bad_base_url" in codes(payload)) is (not ok)


# ---------------------------------------------------------------- law 3
def test_route_not_dict_violation():
    payload = mod.render(clean_spec(routes=["/"]))
    assert "bad_route" in codes(payload)


def test_route_missing_path_violation():
    payload = mod.render(clean_spec(routes=[{"priority": 0.5}]))
    assert "bad_route" in codes(payload)


def test_route_path_not_string_violation():
    payload = mod.render(clean_spec(routes=[{"path": 7}]))
    assert "bad_route" in codes(payload)


def test_too_many_routes_violation():
    routes = [{"path": "/p%d" % i} for i in range(mod.MAX_ROUTES + 1)]
    payload = mod.render(clean_spec(routes=routes))
    assert "too_many_routes" in codes(payload)
    assert payload["counts"]["routes"] == mod.MAX_ROUTES


# ---------------------------------------------------------------- law 4
@pytest.mark.parametrize("path,ok", [
    ("/", True),
    ("/about", True),
    ("/a/b_c-d~e.txt", True),
    ("/p%20q", True),          # percent-encoding allowed
    ("/UPPER", True),
    ("about", False),          # no leading slash
    ("/a b", False),           # space
    ("/../x", False),          # dotdot segment
    ("/a/..", False),
    ("/q?x=1", False),
    ("/f#frag", False),
    ("", False),
])
def test_path_charset(path, ok):
    payload = mod.render(clean_spec(routes=[{"path": path}]))
    assert ("bad_path" in codes(payload)) is (not ok)


def test_root_loc_is_base_plus_slash():
    payload = mod.render(clean_spec(routes=[{"path": "/"}]))
    assert "<loc>%s/</loc>" % BASE in payload["sitemap_xml"]


# ---------------------------------------------------------------- law 5
@pytest.mark.parametrize("priority,ok", [
    (1.0, True),
    (0.0, True),
    (1, True),
    (0.5, True),
    (1.5, False),
    (-0.1, False),
    (True, False),             # bool rejected
    ("0.5", False),            # string rejected
    (float("nan"), False),
])
def test_priority_bounds(priority, ok):
    payload = mod.render(clean_spec(routes=[{"path": "/x", "priority": priority}]))
    assert ("bad_priority" in codes(payload)) is (not ok)


def test_priority_three_decimals():
    payload = mod.render(clean_spec(routes=[{"path": "/x", "priority": 0.98765}]))
    assert "<priority>0.988</priority>" in payload["sitemap_xml"]


def test_priority_int_formatted():
    payload = mod.render(clean_spec(routes=[{"path": "/x", "priority": 1}]))
    assert "<priority>1.000</priority>" in payload["sitemap_xml"]


# ---------------------------------------------------------------- law 6
def test_changefreq_invalid():
    payload = mod.render(clean_spec(routes=[{"path": "/x", "changefreq": "hourly"}]))
    assert "bad_changefreq" in codes(payload)


def test_changefreq_case_sensitive():
    payload = mod.render(clean_spec(routes=[{"path": "/x", "changefreq": "Weekly"}]))
    assert "bad_changefreq" in codes(payload)


@pytest.mark.parametrize("freq", mod.CHANGEFREQS)
def test_changefreq_all_six_ok(freq):
    payload = mod.render(clean_spec(routes=[{"path": "/x", "changefreq": freq}]))
    assert "bad_changefreq" not in codes(payload)
    assert "<changefreq>%s</changefreq>" % freq in payload["sitemap_xml"]


def test_changefreq_absent_emits_no_tag():
    payload = mod.render(clean_spec(routes=[{"path": "/x"}]))
    assert "<changefreq>" not in payload["sitemap_xml"]


# ---------------------------------------------------------------- law 7
@pytest.mark.parametrize("lastmod,ok", [
    ("2026-12-21", True),
    ("2028-02-29", True),      # leap day
    ("2026-13-01", False),     # month 13
    ("2026-02-30", False),     # Feb 30
    ("2026-12-21T00:00:00Z", False),  # datetime rejected: no clock
    ("12-21-2026", False),
    ("20261221", False),
    ("", False),
])
def test_lastmod_calendar(lastmod, ok):
    payload = mod.render(clean_spec(routes=[{"path": "/x", "lastmod": lastmod}]))
    assert ("bad_lastmod" in codes(payload)) is (not ok)


def test_lastmod_passes_through_verbatim():
    payload = mod.render(clean_spec(routes=[{"path": "/x", "lastmod": "2026-01-02"}]))
    assert "<lastmod>2026-01-02</lastmod>" in payload["sitemap_xml"]


# ---------------------------------------------------------------- law 8
def test_dup_first_wins_later_recorded():
    payload = mod.render(clean_spec(routes=[{"path": "/x"}, {"path": "/x"}]))
    assert "dup_path" in codes(payload)
    emitted = [r for r in payload["records"] if r["emitted"]]
    dropped = [r for r in payload["records"] if not r["emitted"]]
    assert len(emitted) == 1 and len(dropped) == 1
    assert payload["sitemap_xml"].count("<loc>") == 1


def test_dup_counts():
    payload = mod.render(clean_spec(routes=[{"path": "/a"}, {"path": "/b"},
                                            {"path": "/a"}]))
    counts = payload["counts"]
    assert (counts["routes"], counts["emitted"], counts["duplicates"]) == (3, 2, 1)


# ---------------------------------------------------------------- laws 9 / 10
def test_xml_escape_unit():
    assert mod.xml_escape("<a&b\"c'd>") == "&lt;a&amp;b&quot;c&apos;d&gt;"


def test_xml_escape_ampersand_first():
    assert mod.xml_escape("&lt;") == "&amp;lt;"  # not double-escaped


def test_xml_declaration_and_namespace():
    xml = mod.render(clean_spec())["sitemap_xml"]
    assert xml.startswith('<?xml version="1.0" encoding="UTF-8"?>\n')
    assert '<urlset xmlns="%s">' % mod.SITEMAP_NS in xml
    assert xml.endswith("</urlset>\n")


def test_join_no_double_slash():
    xml = mod.render(clean_spec(site_base_url="https://x.com",
                                routes=[{"path": "/about"}]))["sitemap_xml"]
    assert "<loc>https://x.com/about</loc>" in xml
    xml2 = mod.render(clean_spec(site_base_url="https://x.com/site",
                                 routes=[{"path": "/a"}]))["sitemap_xml"]
    assert "<loc>https://x.com/site/a</loc>" in xml2


def test_tag_order_spec_order():
    payload = mod.render(clean_spec(routes=[{
        "path": "/x", "priority": 0.5, "changefreq": "daily",
        "lastmod": "2026-01-01"}]))
    xml = payload["sitemap_xml"]
    assert xml.index("<loc>") < xml.index("<lastmod>") < \
        xml.index("<changefreq>") < xml.index("<priority>")


def test_manifest_order_never_sorted():
    payload = mod.render(clean_spec(routes=[{"path": "/z"}, {"path": "/a"}]))
    xml = payload["sitemap_xml"]
    assert xml.index("/z") < xml.index("/a")


# ---------------------------------------------------------------- law 11
def test_robots_default_user_agent():
    payload = mod.render(clean_spec())
    assert payload["robots_txt"].startswith("User-agent: *\n")


def test_robots_custom_user_agent_ok():
    spec = clean_spec()
    spec["robots"]["user_agent"] = "Googlebot"
    payload = mod.render(spec)
    assert "User-agent: Googlebot" in payload["robots_txt"]


@pytest.mark.parametrize("ua", ["a:b", "", "two words", 42])
def test_robots_user_agent_violations(ua):
    spec = clean_spec()
    spec["robots"]["user_agent"] = ua
    payload = mod.render(spec)
    assert "bad_user_agent" in codes(payload)


def test_robots_allow_then_disallow_order():
    payload = mod.render(clean_spec())
    txt = payload["robots_txt"]
    assert txt.index("Allow: /") < txt.index("Disallow: /admin")


def test_robots_empty_entry_bare_colon():
    spec = clean_spec()
    spec["robots"]["disallow"] = [""]
    payload = mod.render(spec)
    assert "\nDisallow:\n" in payload["robots_txt"]


def test_robots_sitemap_line_default():
    payload = mod.render(clean_spec())
    assert "Sitemap: %s/sitemap.xml\n" % BASE in payload["robots_txt"]


def test_robots_sitemap_false_omits_line():
    spec = clean_spec()
    spec["robots"]["sitemap"] = False
    payload = mod.render(spec)
    assert "Sitemap:" not in payload["robots_txt"]


def test_robots_sitemap_nonbool_violation():
    spec = clean_spec()
    spec["robots"]["sitemap"] = "yes"
    payload = mod.render(spec)
    assert "bad_sitemap_flag" in codes(payload)


def test_robots_not_dict_violation():
    payload = mod.render(clean_spec(robots=["/"]))
    assert "bad_robots" in codes(payload)


@pytest.mark.parametrize("entries,code", [
    (["/a b"], "bad_robots_path"),
    (["admin"], "bad_robots_path"),     # no leading slash
    ("not-a-list", "bad_robots_path"),
])
def test_robots_entry_violations(entries, code):
    spec = clean_spec()
    spec["robots"]["disallow"] = entries
    payload = mod.render(spec)
    assert code in codes(payload)


# ---------------------------------------------------------------- law 12
def test_advisory_warning_fires_never_moves_rc():
    payload = mod.render(clean_spec(routes=[
        {"path": "/x", "priority": 0.5}]))
    assert payload["warnings"][0]["code"] == "advisory_tags"
    assert payload["counts"]["warnings"] == 1
    assert payload["counts"]["violations"] == 0


def test_advisory_warning_absent_without_tags():
    payload = mod.render(clean_spec(routes=[{"path": "/x",
                                             "lastmod": "2026-01-01"}]))
    assert payload["warnings"] == []


# ---------------------------------------------------------------- law 13
def test_rc_laws_via_cli(tmp_path):
    assert render_cli([write_spec(tmp_path, clean_spec())]).returncode == 0
    bad = clean_spec(routes=[{"path": "/x", "priority": 9}])
    assert render_cli([write_spec(tmp_path, bad, "bad.json")]).returncode == 1
    assert render_cli([write_spec(tmp_path, clean_spec(routes=[]),
                                  "empty.json")]).returncode == 2


# ---------------------------------------------------------------- law 14
def test_format_xml_stdout():
    out = render_cli(["--format", "xml", "-"],
                     stdin_text=json.dumps(clean_spec())).stdout
    assert out.startswith("<?xml") and out.rstrip().endswith("</urlset>")


def test_format_txt_stdout():
    out = render_cli(["--format", "txt", "-"],
                     stdin_text=json.dumps(clean_spec())).stdout
    assert out.startswith("User-agent:")


def test_format_both_stdout_has_blank_separator():
    out = render_cli(["--format", "both", "-"],
                     stdin_text=json.dumps(clean_spec())).stdout
    assert "</urlset>\n\nUser-agent:" in out


def test_format_json_payload_schema():
    payload = json.loads(render_cli(["--format", "json", "-"],
                                    stdin_text=json.dumps(clean_spec())).stdout)
    assert payload["schema"] == mod.PAYLOAD_SCHEMA
    assert payload["counts"]["emitted"] == 1


def test_json_counts_consistency():
    spec = clean_spec(routes=[{"path": "/a"}, {"path": "/b"}, {"path": "/a"}])
    payload = json.loads(render_cli(["--format", "json", "-"],
                                    stdin_text=json.dumps(spec)).stdout)
    counts = payload["counts"]
    assert counts["emitted"] + counts["duplicates"] == counts["routes"]


def test_sitemap_out_byte_parity(tmp_path):
    spec_path = write_spec(tmp_path, clean_spec())
    xml_stdout = render_cli(["--format", "xml", spec_path]).stdout
    out = tmp_path / "deep" / "nested" / "sitemap.xml"
    rc = mod.main([spec_path, "--sitemap-out", str(out)])
    assert rc == 0
    assert out.read_text(encoding="utf-8") == xml_stdout


def test_robots_out_byte_parity(tmp_path):
    spec_path = write_spec(tmp_path, clean_spec())
    txt_stdout = render_cli(["--format", "txt", spec_path]).stdout
    out = tmp_path / "robots.txt"
    rc = mod.main([spec_path, "--robots-out", str(out)])
    assert rc == 0
    assert out.read_text(encoding="utf-8") == txt_stdout


def test_determinism_identical_payloads():
    spec = clean_spec(routes=[{"path": "/a", "priority": 0.5,
                               "lastmod": "2026-01-01"}])
    args = ["--format", "json", "-"]
    a = render_cli(args, stdin_text=json.dumps(spec)).stdout
    b = render_cli(args, stdin_text=json.dumps(spec)).stdout
    assert a == b
    assert hashlib.sha256(a.encode()).hexdigest() == \
        hashlib.sha256(b.encode()).hexdigest()


# ---------------------------------------------------------------- fixture
def test_fixture_is_clean():
    payload = mod.render(json.loads(FIXTURE.read_text(encoding="utf-8")))
    assert payload["counts"]["violations"] == 0
    assert payload["counts"]["emitted"] == 10
    assert payload["counts"]["warnings"] == 1  # advisory_tags fires once


def test_fixture_dogfood_matches_render():
    runs = HERE.parent / "runs" / "site-sitemap-robots"
    payload = mod.render(json.loads(FIXTURE.read_text(encoding="utf-8")))
    assert (runs / "sitemap.xml").read_text(encoding="utf-8") == \
        payload["sitemap_xml"]
    assert (runs / "robots.txt").read_text(encoding="utf-8") == \
        payload["robots_txt"]
