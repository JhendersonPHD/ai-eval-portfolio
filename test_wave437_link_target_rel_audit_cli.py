#!/usr/bin/env python3
"""test_wave437_link_target_rel_audit_cli.py — W437 pins for
link_target_rel_audit_cli.py.

Five targeted tests: InputLaw rc-2 family, clean page (blank+noopener ok,
internal plain ok, external-plain rc-neutral advisory), exact law R1
blank_missing_noopener (missing rel / rel="" / noreferrer-only / uppercase
target / noopener-among-extra-tokens ok), determinism + document order + rc
law, and output writes + schema + totals parity.
"""
from __future__ import annotations

import json
from importlib import util
from pathlib import Path

import pytest

CLI = Path(__file__).resolve().parent / "scripts" / "link_target_rel_audit_cli.py"


def _load_cli():
    spec = util.spec_from_file_location("link_target_rel_audit_cli", CLI)
    mod = util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cli = _load_cli()


def _page(root: Path, name: str, *inner: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("<html><body>" + "".join(inner) + "</body></html>",
                 encoding="utf-8")
    return p


def test_t1_inputlaw_rc2(tmp_path: Path):
    missing = tmp_path / "nope"
    assert cli.main(["--root", str(missing)]) == 2
    f = tmp_path / "plain.txt"
    f.write_text("x", encoding="utf-8")
    assert cli.main(["--root", str(f)]) == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert cli.main(["--root", str(empty)]) == 2


def test_t2_clean_and_external_advisory(tmp_path: Path):
    site = tmp_path / "site"
    site.mkdir()
    _page(site, "index.html",
          '<a href="about.html">Internal</a>'          # ok
          '<a href="https://ex.com" target="_blank"'
          ' rel="noopener">Ext blank ok</a>'            # ok
          '<a href="https://ex.com">Ext same tab</a>')  # A1 advisory
    assert cli.main(["--root", str(site)]) == 0
    payload = cli.summarize(site)
    s = payload["summary"]
    assert s["anchors_checked"] == 3 and s["blank_links"] == 1
    assert s["findings"] == 0 and s["advisories"] == 1
    assert s["by_law"] == {}
    adv = payload["advisories"][0]
    assert adv["page"] == "index.html" and adv["verdict"] == "external_plain"
    assert adv["href"] == "https://ex.com"


def test_t3_law_r1_exact(tmp_path: Path):
    site = tmp_path / "site"
    site.mkdir()
    _page(site, "index.html",
          '<a href="https://a.com" target="_blank">No rel</a>'        # R1
          '<a href="https://b.com" target="_blank" rel="">Empty</a>'  # R1
          '<a href="https://c.com" target="_blank"'
          ' rel="noreferrer">Noreferrer only</a>'                     # R1
          '<a href="https://d.com" TARGET="_BLANK"'
          '>Upper target</a>'                                         # R1
          '<a href="https://e.com" target="_blank"'
          ' rel="foo NOOPENER bar">Token case ok</a>'                 # ok
          '<a href="https://f.com" target="_parent">Parent</a>')      # ok
    rc = cli.main(["--root", str(site)])
    assert rc == 1
    payload = cli.summarize(site)
    s = payload["summary"]
    assert s["by_law"] == {"blank_missing_noopener": 4}
    assert s["anchors_checked"] == 6 and s["blank_links"] == 5
    recs = payload["pages"][0]["anchors"]
    assert [r["verdict"] for r in recs] == [
        "blank_missing_noopener", "blank_missing_noopener",
        "blank_missing_noopener", "blank_missing_noopener", "ok", "ok"]
    assert [r["idx"] for r in recs] == [1, 2, 3, 4, 5, 6]


def test_t4_determinism_order_and_rc(tmp_path: Path):
    site = tmp_path / "site"
    site.mkdir()
    _page(site, "b.html",
          '<a href="https://z.com" target="_blank">Z</a>'
          '<a href="https://y.com" target="_blank" rel="noopener">Y</a>')
    _page(site, "a.html", '<a href="local.html">Local</a>')
    rc = cli.main(["--root", str(site)])
    assert rc == 1
    p1 = cli.summarize(site)
    p2 = cli.summarize(site)
    assert json.dumps(p1, sort_keys=True) == json.dumps(p2, sort_keys=True)
    assert [pg["page"] for pg in p1["pages"]] == ["a.html", "b.html"]
    # document order within the page: Z (R1) before Y (ok)
    assert [r["verdict"] for r in p1["pages"][1]["anchors"]] == [
        "blank_missing_noopener", "ok"]
    # md render is deterministic too
    assert cli.render_md(p1, "T") == cli.render_md(p2, "T")


def test_t5_outputs_schema_parity(tmp_path: Path):
    site = tmp_path / "site"
    site.mkdir()
    _page(site, "index.html",
          '<a href="https://ex.com" target="_blank">Bare blank</a>'
          '<a href="https://ex.com/x" target="_blank"'
          ' rel="noopener noreferrer">Both</a>')
    md_out = tmp_path / "out.md"
    json_out = tmp_path / "out.json"
    rc = cli.main(["--root", str(site),
                   "--md-out", str(md_out), "--json-out", str(json_out)])
    assert rc == 1
    md = md_out.read_text(encoding="utf-8")
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["schema"] == "l3-portfolio/link-target-rel/v1"
    s = payload["summary"]
    # totals parity: findings+advisory-free records sum to anchors_checked
    assert s["anchors_checked"] == sum(len(pg["anchors"])
                                       for pg in payload["pages"])
    assert s["findings"] == 1 and s["blank_links"] == 2
    assert "blank_missing_noopener" in md and "CLEAN" not in md.split("\n")[6]
    assert "|index.html|1|blank_missing_noopener|https://ex.com|-|" in md
    assert "|index.html|2|2|1|0|" in md  # rollup: 2 anchors, 2 blank, 1 finding
