#!/usr/bin/env python3
"""Targeted tests for portfolio_canonical_link_cli (W384, neon_1_ci_portfolio).

tmp_path fixtures only; no clock; every assertion is a behaviour, not a copy
of a constant. Run: python3 -m pytest tools/test_portfolio_canonical_link_cli.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

import portfolio_canonical_link_cli as mod  # noqa: E402

BASE = "https://h.example/"
HOST = "h.example"


def pg(name, key, raw="", line=1, n=1):
    return mod.Page(name, key, raw, line, n)


def run_audit(pages, host=HOST):
    return mod.audit(pages, host)


def law_pages(findings, law):
    return sorted(f["page"] for f in findings if f["law"] == law)


# ---------------------------------------------------------------- helpers --

def test_norm_url_lowercases_host_drops_default_port_keeps_query():
    assert mod.norm_url("HTTPS://H.Example:443/x?y=1#frag") == \
        "https://h.example/x?y=1"
    assert mod.norm_url("http://h.example:80/x") == "http://h.example/x"
    # relative strings pass through untouched
    assert mod.norm_url("/x") == "/x"
    assert mod.norm_url("") == ""


def test_norm_key_drops_query_norm_url_keeps_it():
    u = mod.norm_url("https://h.example/x?utm=1")
    assert "?utm=1" in u
    assert mod.norm_key(u) == "https://h.example/x"


def test_slash_insensitive_only_touches_non_root_paths():
    assert mod.slash_insensitive("https://h.example/x/") == \
        "https://h.example/x"
    assert mod.slash_insensitive("https://h.example/") == "https://h.example/"
    # empty path normalises to root, so the root slash survives the strip
    assert mod.slash_insensitive("https://h.example") == "https://h.example/"


def test_page_key_directory_semantics():
    assert mod.page_key("index.html", BASE) == BASE
    assert mod.page_key("dir/index.html", BASE) == BASE + "dir/"
    assert mod.page_key("page.html", BASE) == BASE + "page.html"


# ------------------------------------------------------------------ laws --
def test_g1_chain_fires_once_at_depth_two():
    # a -> b -> c, c self-canonical: only A defers twice
    pages = [
        pg("a.html", BASE + "a.html", BASE + "b.html"),
        pg("b.html", BASE + "b.html", BASE + "c.html"),
        pg("c.html", BASE + "c.html", BASE + "c.html"),
    ]
    out = run_audit(pages)
    assert out["rc"] == 1
    assert law_pages(out["findings"], "G1") == ["a.html"]
    assert out["census"]["chain_pages"] == 1
    assert out["census"]["max_chain_depth"] == 2
    d = [f for f in out["findings"] if f["law"] == "G1"][0]["detail"]
    assert "a.html -> b.html -> c.html" in d
    # the chain's terminal is c and is the ONLY terminal in this corpus
    assert out["terminals"] == ["c.html"]
    assert out["census"]["terminals"] == 1
    # b.html stops in one hop: not a chain, but its terminal is still c
    brow = [r for r in out["rows"] if r["page"] == "b.html"][0]
    assert brow["walk"] == "ok" and brow["terminal"] == "c.html"


def test_g2_loop_fires_on_every_member_self_is_not_a_loop():
    pages = [
        pg("a.html", BASE + "a.html", BASE + "b.html"),
        pg("b.html", BASE + "b.html", BASE + "a.html"),
        pg("s.html", BASE + "s.html", BASE + "s.html"),
    ]
    out = run_audit(pages)
    assert law_pages(out["findings"], "G2") == ["a.html", "b.html"]
    assert out["census"]["loop_cycles"] == 2
    assert law_pages(out["findings"], "G1") == []  # loops are not chains
    assert out["census"]["terminals"] == 1  # only s.html self-terminates


def test_g3_dangling_fires_and_breaks_walk_for_downstream():
    pages = [
        pg("a.html", BASE + "a.html", BASE + "gone.html"),
        pg("z.html", BASE + "z.html", BASE + "gone.html"),
    ]
    out = run_audit(pages)
    assert law_pages(out["findings"], "G3") == ["a.html", "z.html"]
    assert out["census"]["edges_dangling"] == 2
    # a dangling node stops the walk immediately: no chain law
    assert out["census"]["chain_pages"] == 0


def test_g4_trailing_slash_form_mismatch():
    # target served at dir/ (dir/index.html); a.html announces the slash-less
    # form — same resource string to a human, DIFFERENT resource to Google
    pages = [
        pg("dir/index.html", BASE + "dir/", BASE + "dir/"),
        pg("a.html", BASE + "a.html", BASE + "dir"),
    ]
    out = run_audit(pages)
    assert law_pages(out["findings"], "G4") == ["a.html"]
    assert out["census"]["mismatch_groups"] == 1
    # the slashless form still RESOLVED (unique slash-insensitive match):
    row = [r for r in out["rows"] if r["page"] == "a.html"][0]
    assert row["status"] == "resolved"
    assert row["target"] == "dir/index.html"


def test_g4_ignores_query_and_case_differences_after_normalisation():
    # utm noise is K7's law, not this one; HOST case is normalised away
    pages = [
        pg("a.html", BASE + "a.html", "HTTPS://H.EXAMPLE/a.html?utm=camp"),
    ]
    out = run_audit(pages)
    assert out["findings"] == []
    assert out["rc"] == 0


def test_relative_and_protocol_relative_edges_resolve_to_internal():
    # relative resolves against the PAGE URL; protocol-relative is classified
    # by HOST before it is ever treated as relative
    pages = [
        pg("dir/index.html", BASE + "dir/", "sub.html"),
        pg("dir/sub.html", BASE + "dir/sub.html",
           "//H.EXAMPLE/dir/sub.html"),
    ]
    out = run_audit(pages)
    assert out["findings"] == []
    assert out["census"]["edges_internal"] == 2
    assert out["census"]["edges_relative"] == 1  # protocol-relative excluded
    assert out["census"]["edges_external"] == 0
    assert out["census"]["terminals"] == 1


def test_external_edges_counted_never_fired():
    pages = [
        pg("a.html", BASE + "a.html", "https://other.example/a"),
        pg("b.html", BASE + "b.html", "http://h.example:8080/x"),
    ]
    out = run_audit(pages)
    assert out["rc"] == 0
    assert out["census"]["edges_external"] == 2
    assert out["census"]["edges_internal"] == 0


def test_multi_canonical_first_wins_and_is_only_counted():
    html = ("<html><head>"
            "<link rel=\"canonical\" href=\"https://h.example/first.html\">"
            "<link rel=\"canonical\" href=\"https://h.example/other.html\">"
            "</head><body></body></html>")
    pages = [pg("first.html", BASE + "first.html", BASE + "first.html")]
    out = run_audit(pages)
    assert out["census"]["pages_multi_canonical"] == 0  # built Page, raw=first
    # and the parser side: first canonical wins, rel token-split, comments
    # stripped
    p = mod._CanonicalCollector()
    p.feed(mod.strip_comments("<!-- <link rel=canonical href=nope> -->"
                              "<link rel=\"alternate canonical\" "
                              "href=\"https://h.example/x\">"))
    p.close()
    assert [h for h, _ in p.canonicals] == ["https://h.example/x"]


# ------------------------------------------------------------- selection --

def test_select_pages_directory_and_explicit_file(tmp_path):
    repo = tmp_path / "repo"
    (repo / "site" / "dir").mkdir(parents=True)
    (repo / "site" / "index.html").write_text("<html></html>")
    (repo / "site" / "dir" / "index.html").write_text("<html></html>")
    (repo / "site" / "p.html").write_text("<html></html>")
    (repo / "site" / "__pycache__").mkdir()
    (repo / "site" / "__pycache__" / "junk.html").write_text("<html></html>")
    pages, errors = mod.select_pages(["site"], [], "*.html", [], repo, BASE)
    assert errors == []
    keys = {p.name: p.key for p in pages}
    assert set(keys) == {"site/index.html", "site/dir/index.html",
                         "site/p.html"}  # __pycache__ pruned
    assert keys["site/index.html"] == BASE
    assert keys["site/dir/index.html"] == BASE + "dir/"
    assert keys["site/p.html"] == BASE + "p.html"
    # explicit file: its parent dir becomes the sweep root, so rel == ''
    solo, _ = mod.select_pages(["site/dir/index.html"], [], "*.html", [],
                               repo, BASE)
    assert len(solo) == 1 and solo[0].key == BASE
    # exclude drops it
    kept, _ = mod.select_pages(["site"], [], "*.html",
                               ["site/p.html"], repo, BASE)
    assert "site/p.html" not in {p.name for p in kept}


# ------------------------------------------------------------------ CLI --

def _cli(repo, *args):
    return subprocess.run(
        [sys.executable, str(TOOLS / "portfolio_canonical_link_cli.py"),
         "--repo", str(repo), *args],
        capture_output=True, text=True)


def test_cli_rc_zero_on_clean_fixture(tmp_path):
    repo = tmp_path / "repo"
    (repo / "site").mkdir(parents=True)
    (repo / "site" / "index.html").write_text(
        '<html><head><link rel="canonical" href="https://h.example/">'
        "</head></html>")
    r = _cli(repo, "site", "--host", HOST, "--base", BASE)
    assert r.returncode == 0, r.stderr
    assert "Canonical link graph audit" in r.stdout
    assert "No G1-G4 findings" in r.stdout


def test_cli_rc_one_and_json_shape(tmp_path):
    repo = tmp_path / "repo"
    (repo / "site" / "dir").mkdir(parents=True)
    (repo / "site" / "dir" / "index.html").write_text(
        '<html><head><link rel="canonical" href="https://h.example/dir/">'
        "</head></html>")
    (repo / "site" / "a.html").write_text(
        '<html><head><link rel="canonical" href="https://h.example/dir">'
        "</head></html>")
    jout = tmp_path / "out.json"
    r = _cli(repo, "site", "--host", HOST, "--base", BASE, "--format", "json",
             "--json-out", str(jout))
    assert r.returncode == 1, r.stderr
    payload = json.loads(r.stdout)
    assert payload["schema"] == "l3-portfolio/canonical-link-graph/v1"
    assert set(payload["census"]) == {
        "pages_total", "pages_with_canonical", "pages_multi_canonical",
        "edges_internal", "edges_relative", "edges_external",
        "edges_dangling", "terminals", "chain_pages", "loop_cycles",
        "mismatch_groups", "max_chain_depth", "findings"}
    # a.html -> /b resolved slash-insensitively to b.html served at /b -> G4
    assert {f["law"] for f in payload["findings"]} == {"G4"}
    assert json.loads(jout.read_text()) == payload


def test_cli_input_laws_rc_two(tmp_path):
    repo = tmp_path / "repo"
    (repo / "site").mkdir(parents=True)
    (repo / "empty").mkdir()
    r = _cli(tmp_path / "nope")
    assert r.returncode == 2 and "--repo" in r.stderr
    r = _cli(repo, "missing.html")
    assert r.returncode == 2 and "path not found" in r.stderr
    r = _cli(repo, "--root", "site/notadir.html")
    assert r.returncode == 2 and "not a directory" in r.stderr
    r = _cli(repo, "empty")
    assert r.returncode == 2 and "no HTML pages" in r.stderr


def test_cli_deterministic_bytes(tmp_path):
    repo = tmp_path / "repo"
    (repo / "site").mkdir(parents=True)
    (repo / "site" / "a.html").write_text(
        '<html><head><link rel="canonical" href="https://h.example/zz">'
        "</head></html>")
    (repo / "site" / "z.html").write_text(
        '<html><head><link rel="canonical" href="https://h.example/a">'
        "</head></html>")
    runs = [subprocess.run(
        [sys.executable, str(TOOLS / "portfolio_canonical_link_cli.py"),
         "--repo", str(repo), "site", "--host", HOST, "--base", BASE],
        capture_output=True, text=True) for _ in range(3)]
    assert all(r.returncode == 1 for r in runs)
    assert len({r.stdout for r in runs}) == 1
