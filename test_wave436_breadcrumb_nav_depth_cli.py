#!/usr/bin/env python3
"""test_wave436_breadcrumb_nav_depth_cli.py — W436 pins for breadcrumb_nav_depth_cli.py.

Five targeted tests: InputLaw rc-2 family, clean chain (case-study shape:
../index.html + ../index.html#studies + aria-current terminal crumb), exact
laws V1-V5 (unresolved / malformed / anchor-missing / deep-traversal /
chain-too-deep), advisories (external crumb + breadcrumb-absent rc-neutral)
plus determinism, and output writes + schema + totals parity + rc law.
"""
from __future__ import annotations

import json
from importlib import util
from pathlib import Path

import pytest

CLI = Path(__file__).resolve().parent / "scripts" / "breadcrumb_nav_depth_cli.py"


def _load_cli():
    spec = util.spec_from_file_location("breadcrumb_nav_depth_cli", CLI)
    mod = util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cli = _load_cli()

NAV = ('<nav class="cs-crumb" aria-label="Breadcrumb"><ol>'
       '<li><a href="../index.html">Home</a></li>'
       '<li><a href="../index.html#studies">Case Studies</a></li>'
       '<li><span aria-current="page">CS 99 — Test</span></li>'
       "</ol></nav>")


def _page(root: Path, name: str, *inner: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("<html><body>" + "".join(inner) + "</body></html>",
                 encoding="utf-8")
    return p

def _index(root: Path) -> None:
    _page(root, "index.html", '<main id="studies">studies</main>')


# ----------------------------------------------------------------------- tests

def test_t1_input_law_rc2(tmp_path: Path):
    assert cli.main(["--root", str(tmp_path / "nope")]) == 2
    f = tmp_path / "afile.html"
    f.write_text("<html></html>")
    assert cli.main(["--root", str(f)]) == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert cli.main(["--root", str(empty)]) == 2
    site = tmp_path / "site"
    site.mkdir()
    _page(site, "index.html")
    assert cli.main(["--root", str(site), "--max-traversal", "-1"]) == 2
    assert cli.main(["--root", str(site), "--max-depth", "-1"]) == 2


def test_t2_clean_case_study_chain(tmp_path: Path):
    site = tmp_path / "site"
    site.mkdir()
    _index(site)
    _page(site, "case-studies/x.html", NAV)
    rc = cli.main(["--root", str(site)])
    assert rc == 0
    payload = cli.summarize(site, 2, 5)
    s = payload["summary"]
    assert s["pages_with_nav"] == 1 and s["crumbs_checked"] == 3
    verdicts = [r["verdict"] for r in payload["pages"][0]["crumbs"]]
    assert verdicts == ["ok", "ok", "ok"]
    assert payload["pages"][0]["chain_depth"] == 3

    # index.html itself: no nav -> breadcrumb_absent advisory, rc-neutral
    assert s["advisories"] == 1
    assert any(a["page"] == "index.html" and a["law"] == "breadcrumb_absent"
               for a in payload["advisories"])


def test_t3_laws_exact(tmp_path: Path):
    site = tmp_path / "site"
    site.mkdir()
    _index(site)
    _page(site, "case-studies/sub/x.html",
          '<nav aria-label="breadcrumb"><ol>'

          '<li><a href="../gone.html">Gone</a></li>'          # V1
          '<li><a href="">Empty</a></li>'                      # V2
          '<li><a href="../../index.html#nope">No anchor</a></li>'  # V3
          '<li><a href="../../../out.html">Deep</a></li>'      # V4
          "</ol></nav>")
    _page(tmp_path, "out.html")  # ../../../out.html from case-studies/ lands here
    _page(site, "case-studies/long.html",
          '<nav aria-label="Breadcrumb"><ol>'
          + "".join(f'<li><a href="../index.html">C{i}</a></li>'
                    for i in range(6))
          + "</ol></nav>")                                      # V5
    rc = cli.main(["--root", str(site)])
    assert rc == 1
    payload = cli.summarize(site, 2, 5)
    s = payload["summary"]
    assert s["by_law"] == {"chain_too_deep": 1, "crumb_anchor_missing": 1,
                           "crumb_malformed": 1, "crumb_unresolved": 1,
                           "deep_traversal": 1}
    assert s["crumbs_checked"] == 10
    # V4: ../../../out.html resolves (out.html exists) but traverses 3 > 2
    deep = [f for f in payload["findings"] if f["verdict"] == "deep_traversal"][0]
    assert deep["traversal"] == 3 and deep["href"] == "../../../out.html"
    # bounds law: raising the bounds clears the findings
    s2 = cli.summarize(site, 3, 6)["summary"]
    assert s2["by_law"] == {"crumb_anchor_missing": 1, "crumb_malformed": 1,
                            "crumb_unresolved": 1}
    # bare "#fragment" crumb resolves to the page itself
    _page(site, "selffrag.html",
          '<nav aria-label="Breadcrumb"><ol>'
          '<li><a href="#studies">Same page anchor</a></li>'
          "</ol></nav>")
    _page(site, "selffrag2.html",
          '<nav aria-label="Breadcrumb"><ol>'
          '<li><a href="index.html#studies">Via sibling</a></li>'
          "</ol></nav>")
    p = cli.summarize(site, 2, 5)
    sf = [r for r in p["pages"] if r["page"] == "selffrag.html"][0]
    assert sf["crumbs"][0]["verdict"] == "crumb_anchor_missing"
    sf2 = [r for r in p["pages"] if r["page"] == "selffrag2.html"][0]
    assert sf2["crumbs"][0]["verdict"] == "ok"  # sibling index has #studies


def test_t4_advisories_and_determinism(tmp_path: Path):
    site = tmp_path / "site"
    site.mkdir()
    _index(site)
    _page(site, "case-studies/x.html",
          '<nav aria-label="Breadcrumb"><ol>'
          '<li><a href="https://example.com/ext">External</a></li>'
          '<li><a href="mailto:a@b.c">Mail</a></li>'
          '<li><span aria-current="page">Term</span></li>'
          "</ol></nav>")
    _page(site, "navless.html", "<main>no breadcrumb here</main>")
    p1 = cli.summarize(site, 2, 5)
    p2 = cli.summarize(site, 2, 5)
    assert p1 == p2
    assert cli.render_md(p1, "T") == cli.render_md(p2, "T")
    s = p1["summary"]
    assert s["findings"] == 0 and s["clean"] is True  # advisories rc-neutral
    assert cli.main(["--root", str(site)]) == 0
    ext = [a for a in p1["advisories"] if a["law"] == "crumb_external"]
    assert len(ext) == 2  # https + mailto
    assert any(a["page"] == "navless.html" for a in p1["advisories"])


def test_t5_outputs_schema_parity_rc(tmp_path: Path):
    site = tmp_path / "site"
    site.mkdir()
    _index(site)
    _page(site, "case-studies/x.html", NAV)
    _page(site, "broken.html",
          '<nav aria-label="Breadcrumb"><ol><li><a href="../gone.html">G</a>'
          "</li></ol></nav>")
    md_out = tmp_path / "audit.md"
    js_out = tmp_path / "audit.json"
    rc = cli.main(["--root", str(site), "--md-out", str(md_out),
                   "--json-out", str(js_out)])
    assert rc == 1
    md = md_out.read_text()
    payload = json.loads(js_out.read_text())
    assert payload["schema"] == "l3-portfolio/breadcrumb-nav-depth/v1"
    assert payload["max_traversal"] == 2 and payload["max_depth"] == 5
    s = payload["summary"]
    # totals parity: crumbs_checked == sum of per-page chain_depth
    assert sum(r["chain_depth"] for r in payload["pages"]) == s["crumbs_checked"]
    assert len(payload["findings"]) == s["findings"]
    assert "|page|li|law|href|traversal|" in md
    assert "## Per-page rollup" in md and "FINDINGS" in md
    # clean-only tree flips rc to 0
    site2 = tmp_path / "site2"
    site2.mkdir()
    _index(site2)
    _page(site2, "case-studies/x.html", NAV)
    assert cli.main(["--root", str(site2)]) == 0
