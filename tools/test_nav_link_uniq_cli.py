import json
import subprocess
import sys
from pathlib import Path

from tools.nav_link_uniq_cli import InputError, audit_navs, main

CLI = Path(__file__).with_name("nav_link_uniq_cli.py")
GOOD = {"pages": ["/", "/case-studies", "/benchmarks"],
        "navs": [{"id": "header", "kind": "header", "links": [
            {"label": "Benchmark results", "href": "/benchmarks"},
            {"label": "GitHub", "href": "https://example.com/repo"},
            {"label": "Top of page", "href": "#top"}]}]}


def _kinds(rows):
    return {i["kind"] for i in rows[0]["issues"]}


def test_clean_nav_passes():
    rows, summary = audit_navs(GOOD)
    assert summary["pass"] == 1 and summary["links"] == 3
    # Bare-slug hrefs and dict pages also resolve.
    rows, _ = audit_navs({"pages": [{"slug": "about"}],
                          "navs": [{"id": "footer", "links": [
                              {"label": "About the project", "href": "about"}]}]})
    assert rows[0]["ok"]


def test_duplicates_generic_and_dead():
    data = {"pages": ["/about"],
            "navs": [{"id": "header", "links": [
                {"label": "About", "href": "/about"},
                {"label": "about", "href": "/about"},
                {"label": "Click here", "href": "/missing"},
                {"label": "Nowhere", "href": "Bad Slug"},
                {"label": "Empty", "href": "#"}]}]}
    kinds = _kinds(audit_navs(data)[0])
    assert {"duplicate_label", "duplicate_href", "generic_label", "dead_slug",
            "malformed_slug"} <= kinds
    rows, _ = audit_navs({"navs": [{"id": "n", "links": [
        {"label": "about", "href": "about"}]}]})
    assert "label_equals_href" in _kinds(rows)


def test_missing_fields_air_gap_and_mobile_cap():
    rows, _ = audit_navs({"navs": [{"id": "n", "links": [
        {"href": "/x"}, {"label": "L2 GlassThorn", "href": "/y"},
        {"label": "No href"}]}]})
    assert {"missing_label", "air_gap", "missing_href"} <= _kinds(rows)
    many = {"navs": [{"id": "header", "links": [
        {"label": f"Section {i}", "href": f"/s{i}"} for i in range(6)]}]}
    assert _kinds(audit_navs(many)[0]) == {"mobile_cap"}
    assert audit_navs(many, mobile_cap=0)[0][0]["ok"]
    capped = {"navs": [{"id": "header", "mobile_cap": 10, "links": many["navs"][0]["links"]}]}
    assert audit_navs(capped)[0][0]["ok"]


def test_validation():
    for bad in ([], {"navs": []}, {"navs": [{"id": "x", "links": []}]}, 42):
        try:
            audit_navs(bad)
            raise AssertionError(f"expected InputError for {bad!r}")
        except InputError:
            pass
    try:
        audit_navs(GOOD, mobile_cap=-1)
        raise AssertionError("expected InputError")
    except InputError:
        pass


def test_cli_json_out_and_stdin(tmp_path):
    src = tmp_path / "nav.json"
    src.write_text(json.dumps(GOOD))
    r = subprocess.run([sys.executable, str(CLI), str(src), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["schema"] == "l3-portfolio/nav-link-uniq/v1"
    out = tmp_path / "report.json"
    assert main([str(src), "--json", "--out", str(out)]) == 0
    assert json.loads(out.read_text())["results"][0]["id"] == "header"
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]",
                       capture_output=True, text=True)
    assert r.returncode == 2
    r = subprocess.run([sys.executable, str(CLI), str(src)], capture_output=True, text=True)
    assert r.returncode == 0 and "header: PASS" in r.stdout
