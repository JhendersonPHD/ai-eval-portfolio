#!/usr/bin/env python3
"""test_external_link_lint.py — 18 behavior pins for tools/external_link_lint.py (ft5 W349).

Pure-behavior tests: importlib unique-spec, tmp_path fixtures only,
NO dogfood paths (synthetic HTML in -> link census + findings out).

Law groups (cited 2026-12-23 via search_hub):
  X1 blank-noopener   every ``target="_blank"`` anchor MUST carry
                      ``rel=noopener`` (window.opener tab-nabbing law;
                      tompka.io/posts/secure-target-blank-with-noopener-noreferrer;
                      linkindex.us/instruments/rel-noopener-noreferrer; the same
                      defect class as github.com/internetarchive/openlibrary#12329).
  X2 blank-noreferrer an EXTERNAL ``target="_blank"`` anchor MUST also carry
                      ``rel=noreferrer`` (internal _blank is exempt — same-origin
                      referrer is useful, not a leak).
  X3 http-scheme      an external ``http://`` href MUST be upgraded to
                      ``https://`` (HTTPS hygiene; scheme check is
                      case-insensitive).
  A1 protocol-relative (ADVISORY, rc-neutral) ``//host/...`` hrefs inherit the
                      page scheme — prefer an explicit ``https://``.
Exit-code law: 0 clean (advisories included) / 1 findings / 2 IO error.
NO CLOCK: render_md + --json are byte-deterministic.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "external_link_lint.py"
FIXTURE = HERE / "tools" / "external_link_lint_example.html"


def _load():
    spec = importlib.util.spec_from_file_location("external_link_lint_w349", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["external_link_lint_w349"] = mod
    spec.loader.exec_module(mod)
    return mod


MOD = _load()
SCHEMA = "l3-portfolio/external-link-lint/v1"


def _audit(html: str, name: str = "page.html"):
    return MOD.audit_text(name, html)


def _laws(html: str):
    return sorted(f["law"] for f in _audit(html)["findings"])


def _write(tmp_path, html: str, name: str = "page.html") -> str:
    p = tmp_path / name
    p.write_text(html, encoding="utf-8")
    return str(p)


# P1 — reference fixture: exact planted census.
def test_p1_fixture_census():
    assert FIXTURE.exists()
    res = MOD.audit_paths([str(FIXTURE)])
    assert res["schema"] == SCHEMA
    assert res["links_total"] == 9
    assert res["external_total"] == 6
    assert res["by_law"] == {"X1": 1, "X2": 2, "X3": 1}
    assert res["advisories"]["A1"] == 1
    assert MOD.main([str(FIXTURE), "--quiet"]) == 1


# P2 — X1+X2 fire on target=_blank with no rel at all.
def test_p2_blank_no_rel():
    f = _audit('<a href="https://e.com/x" target="_blank">P</a>')["findings"]
    assert sorted(x["law"] for x in f) == ["X1", "X2"]
    assert {x["kind"] for x in f} == {"blank_without_noopener",
                                      "blank_without_noreferrer"}


# P3 — rel=noopener clears X1 but X2 (noreferrer) still fires.
def test_p3_noopener_only():
    assert _laws('<a href="https://e.com/x" target="_blank" '
                 'rel="noopener">R</a>') == ["X2"]


# P4 — tags/attrs/values are case-insensitive (rel tokens lowercased).
def test_p4_case_insensitive():
    assert _laws('<A HREF="https://e.com" TARGET="_BLANK" '
                 'REL="NOOPENER">U</A>') == ["X2"]


# P5 — X2 is EXTERNAL-only: internal _blank without rel gets X1 only.
def test_p5_internal_blank_exempt_x2():
    assert _laws('<a href="/about" target="_blank">A</a>') == ["X1"]


# P6 — the clean law: external _blank with rel="noopener noreferrer".
def test_p6_clean_pair():
    assert _laws('<a href="https://e.com/x" target="_blank" '
                 'rel="noopener noreferrer">C</a>') == []


# P7 — X3 fires on http:// externals only.
def test_p7_http_scheme():
    assert _laws('<a href="http://legacy.example.com/old">L</a>') == ["X3"]
    assert _laws('<a href="https://e.com/x">S</a>') == []


# P8 — X3 scheme check is case-insensitive.
def test_p8_http_uppercase():
    assert _laws('<a href="HTTP://E.COM/X">U</a>') == ["X3"]


# P9 — mailto/tel/relative are internal (X2/X3 exempt); X1 still applies to
# ANY _blank regardless of scheme.
def test_p9_non_http_schemes():
    assert _laws('<a href="mailto:hi@e.com">M</a>') == []
    assert _laws('<a href="tel:+15551234">T</a>') == []
    assert _laws('<a href="/rel/path">R</a>') == []
    assert _laws('<a href="mailto:hi@e.com" target="_blank">M</a>') == ["X1"]


# P10 — A1 is an rc-neutral ADVISORY, not a finding.
def test_p10_protocol_relative_advisory(tmp_path):
    p = _write(tmp_path, '<a href="//cdn.e.com/a.json">C</a>')
    res = MOD.audit_paths([p])
    assert res["findings"] == []
    assert res["advisories"]["A1"] == 1
    assert res["files"][0]["counts"]["external_total"] == 1
    assert MOD.main([p, "--quiet"]) == 0


# P11 — rel is a whitespace-separated TOKEN list: one glued word matches
# neither token.
def test_p11_rel_token_law():
    assert _laws('<a href="https://e.com" target="_blank" '
                 'rel="noopenernoreferrer">G</a>') == ["X1", "X2"]


# P12 — anchors with no href (or empty href) are not links for these laws.
def test_p12_hrefless_anchors_skipped():
    res = _audit('<a name="top">t</a><a href="">e</a>')
    assert res["counts"]["links_total"] == 0
    assert res["findings"] == []


# P13 — commented-out anchors are not markup.
def test_p13_comment_ghost():
    res = _audit('<!-- <a href="https://e.com" target="_blank">g</a> -->')
    assert res["counts"]["links_total"] == 0


# P14 — flat-anchor law: a second <a> start tag implicitly closes the open one;
# both are collected in document order.
def test_p14_flat_anchor_law():
    res = _audit('<a href="https://a.com">one'
                 '<a href="/two">two')
    assert res["counts"]["links_total"] == 2
    assert [l["href"] for l in res["links"]] == ["https://a.com", "/two"]


# P15 — cross-file findings sort (file, line, law, kind); JSON round-trips.
def test_p15_cross_file_sort_and_json(tmp_path):
    a = _write(tmp_path, '<a href="http://x.example" target="_blank">X</a>',
               name="a.html")
    b = _write(tmp_path, '<a href="https://y.example" target="_blank">Y</a>',
               name="b.html")
    res = MOD.audit_paths([b, a])
    keys = [(f["file"], f["line"], f["law"], f["kind"]) for f in res["findings"]]
    assert keys == sorted(keys)
    assert keys[0][0].endswith("a.html") and keys[-1][0].endswith("b.html")
    blob = json.dumps(res, indent=2, sort_keys=True)
    assert json.loads(blob)["schema"] == SCHEMA


# P16 — render_md is byte-deterministic and carries the header census.
def test_p16_render_md_deterministic():
    res = MOD.audit_paths([str(FIXTURE)])
    md = MOD.render_md(res)
    assert md == MOD.render_md(res)
    assert "schema: %s" % SCHEMA in md
    assert "X1 blank_without_noopener: 1" in md
    assert "X2 blank_without_noreferrer: 2" in md
    assert "X3 http_scheme: 1" in md


# P17 — unreadable page = rc 2 (fail-closed, never silently skipped).
def test_p17_read_error_rc2(tmp_path):
    missing = str(tmp_path / "missing.html")
    res = MOD.audit_paths([missing])
    assert len(res["read_errors"]) == 1
    assert MOD.main([missing, "--quiet"]) == 2


# P18 — link records: whitespace-normalized text + scheme/target/rel fields.
def test_p18_link_records():
    res = _audit('<a href="https://e.com/x" target="_blank" '
                 'rel="noopener noreferrer">C</a>\n'
                 '<a href="/y">\n  Multi\n  line \n</a>')
    links = res["links"]
    assert links[0] == {"line": 1, "href": "https://e.com/x", "text": "C",
                        "external": True, "blank": True,
                        "rel": ["noopener", "noreferrer"]}
    assert links[1]["text"] == "Multi line"
    assert links[1]["external"] is False
    assert links[1]["blank"] is False
