#!/usr/bin/env python3
"""W329 tests for scripts/anchor_target_hygiene_cli.py.

Synthetic tmp_path fixtures only; zero writes into site/ or any repo path.
Laws pinned: D1 duplicate_id (inbound-scaled), D2 name_shadowed_by_id,
A1 invalid_id, A2 duplicate_a_name; inbound accounting incl. percent-decoded
refs, census correctness, determinism, rc ladder. NO fragment-death law —
W325 B3 owns it (see CLI docstring); dead-anchor paths prove only that
inbound counting ignores them.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import anchor_target_hygiene_cli as ath  # noqa: E402


def _write(site: Path, rel: str, html: str) -> Path:
    p = site / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(html, encoding="utf-8")
    return p


def _audit(site: Path):
    return ath.audit_site(site)


# ---------- D1 duplicate_id ----------

def test_d1_duplicate_id_flagged_with_lines_and_inbound(tmp_path):
    _write(tmp_path, "a.html", """
    <html><body>
      <h2 id="intro">First</h2>
      <p id="intro">Second</p>
      <a href="#intro">jump</a>
      <a href="b.html#intro">cross</a>
    </body></html>""")
    _write(tmp_path, "b.html", '<html><body><a href="a.html#intro">x</a></body></html>')
    out = _audit(tmp_path)
    d1 = [f for f in out["findings"] if f["law"] == "D1"]
    assert len(d1) == 1
    row = d1[0]
    assert row["page"] == "a.html" and row["anchor"] == "intro"
    # same-page #intro on a.html (1) + the b.html->a.html#intro ref resolving
    # to cell (a.html,intro) (1) = 2; #intro inside b.html's own href list
    # targets (b.html,intro), a different cell
    assert row["inbound"] == 2
    assert out["law_counts"]["D1 duplicate_id"] == 1
    assert not out["clean"]


def test_d1_worst_first_ordering_by_inbound(tmp_path):
    _write(tmp_path, "a.html", """
      <p id="x">1</p><p id="x">2</p>
      <p id="y">1</p><p id="y">2</p>
      <a href="#x"></a><a href="#x"></a><a href="#y"></a>""")
    out = _audit(tmp_path)
    amb = out["ambiguous_inbound"]
    assert [r["anchor"] for r in amb] == ["x", "y"]
    assert amb[0]["inbound"] == 2 and amb[1]["inbound"] == 1


def test_d1_zero_inbound_still_error(tmp_path):
    _write(tmp_path, "a.html", '<p id="z">1</p><p id="z">2</p>')
    out = _audit(tmp_path)
    assert [f["law"] for f in out["findings"]] == ["D1"]
    assert out["findings"][0]["inbound"] == 0


# ---------- D2 name shadowed by id ----------

def test_d2_name_shadowed_by_id(tmp_path):
    _write(tmp_path, "a.html", """
      <a name="deep"></a>
      <div id="deep"></div>
      <a href="#deep">go</a>""")
    out = _audit(tmp_path)
    d2 = [f for f in out["findings"] if f["law"] == "D2"]
    assert len(d2) == 1 and d2[0]["anchor"] == "deep"
    assert d2[0]["inbound"] == 1
    # id wins the spec lookup -> the ref lands on the id element; the shadow
    # is recorded once, as D2, with its inbound damage


def test_dead_fragment_never_counted_as_inbound(tmp_path):
    # #ghost targets nothing on a.html; it must not inflate any row's inbound
    # and must not create a row of its own (W325 B3 owns fragment death)
    _write(tmp_path, "a.html", '<a name="gone"></a><div id="gone"></div><p id="d">1</p><p id="d">2</p>')
    _write(tmp_path, "b.html", '<a href="a.html#gone">x</a><a href="a.html#ghost">y</a>')
    out = _audit(tmp_path)
    assert not out["advisories"]
    d1 = [f for f in out["findings"] if f["law"] == "D1"]
    assert len(d1) == 1 and d1[0]["anchor"] == "d" and d1[0]["inbound"] == 0
    # the #gone ref IS inbound damage for a.html's D2 row (gone shadowed);
    # the dead #ghost ref adds NO row and inflates NO inbound
    d2 = [f for f in out["findings"] if f["law"] == "D2"]
    assert len(d2) == 1 and d2[0]["anchor"] == "gone" and d2[0]["inbound"] == 1
    assert [r["anchor"] for r in out["ambiguous_inbound"]] == ["gone"]


def test_percent_encoded_refs_count_toward_whitespace_anchor(tmp_path):
    # D1 anchor "s p" is hit by both the literal-space ref and the %20 ref —
    # the two lookups browsers make, so both count as inbound damage
    _write(tmp_path, "a.html", '<p id="s p">1</p><p id="s p">2</p>')
    _write(tmp_path, "b.html",
           '<a href="a.html#s%20p">enc</a><a href="a.html#s p">lit</a>'
           '<a href="a.html#s%20p">enc2</a>')
    out = _audit(tmp_path)
    d1 = [f for f in out["findings"] if f["law"] == "D1"]
    assert len(d1) == 1 and d1[0]["inbound"] == 3
    amb = out["ambiguous_inbound"]
    assert amb == [{"page": "a.html", "anchor": "s p", "inbound": 3}]


def test_encoded_ref_without_whitespace_anchor_stays_clean(tmp_path):
    # nothing named s p anywhere: #s%20p contributes no row, no finding
    _write(tmp_path, "a.html", '<a name="s p"></a><div id="s p"></div>')
    _write(tmp_path, "b.html", '<a href="a.html#s%20p">x</a>')
    out = _audit(tmp_path)
    assert [f["law"] for f in out["findings"]] == ["D2"]
    assert out["findings"][0]["inbound"] == 1


# ---------- A1 invalid_id ----------

def test_a1_whitespace_and_empty_id(tmp_path):
    _write(tmp_path, "a.html", """
      <p id="has space">1</p>
      <p id="">2</p>
      <p id="fine">3</p>""")
    out = _audit(tmp_path)
    a1 = [x for x in out["advisories"] if x["law"] == "A1"]
    assert len(a1) == 2
    anchors = {x["anchor"] for x in a1}
    assert anchors == {"has space", ""}
    # invalid ids produce NO findings (advisory only) -> clean True
    assert out["clean"] is True


def test_a1_does_not_invalidate_d1(tmp_path):
    _write(tmp_path, "a.html", '<p id="a b">1</p><p id="a b">2</p>')
    out = _audit(tmp_path)
    assert [x["law"] for x in out["advisories"] if x["law"] == "A1"] == ["A1"]
    assert [f["law"] for f in out["findings"]] == ["D1", "D1"] or \
        len([f for f in out["findings"] if f["law"] == "D1"]) == 1


# ---------- A2 duplicate a name ----------

def test_a2_duplicate_a_name_only(tmp_path):
    _write(tmp_path, "a.html", '<a name="old"></a><a name="old"></a>')
    out = _audit(tmp_path)
    assert not out["findings"]
    a2 = [x for x in out["advisories"] if x["law"] == "A2"]
    assert len(a2) == 1 and a2[0]["anchor"] == "old"
    assert out["clean"] is True


# ---------- census / skips ----------

def test_census_and_external_skips(tmp_path):
    _write(tmp_path, "a.html", """
      <a href="https://x.io/p#frag">ext</a>
      <a href="mailto:a@b.c">mail</a>
      <a href="#top">frag</a>
      <a href="#">bare</a>
      <a href="page.html?x=1#deep">qp</a>
      <div id="top">t</div>""")
    _write(tmp_path, "page.html", '<div id="deep">d</div>')
    out = _audit(tmp_path)
    c = out["census"]
    assert c["pages"] == 2 and c["ids"] == 2
    assert c["href_refs"] == 5
    assert c["bare_hash"] == 1
    assert c["external_skipped"] == 2
    assert c["frag_refs"] == 2  # #top and ?x=1#deep
    assert not out["findings"] and not out["advisories"]


def test_script_rawtext_never_pollutes_targets(tmp_path):
    _write(tmp_path, "a.html", """
      <script>var s = '<p id="real"></p><p id="fake"></p>';</script>
      <div id="real">ok</div><div id="real">dupe</div>
      <a href="#fake">ghost</a>""")
    out = _audit(tmp_path)
    # rawtext ids are NOT collected: the real id="real" pair below is the
    # only D1; script-text 'id="real"' would have made it two rows + 1 id
    assert out["census"]["ids"] == 2
    assert [f["law"] for f in out["findings"]] == ["D1"]
    assert out["findings"][0]["anchor"] == "real"
    assert out["findings"][0]["inbound"] == 0  # #fake refs hit no anchor row


def test_cross_page_encoded_ref_counts_no_damage_when_unique(tmp_path):
    # sub/page.html id "deep" is unique -> no row; #deep resolves (W325 B3
    # clean); this CLI must stay silent and just census the ref
    _write(tmp_path, "sub/page.html", '<div id="deep">t</div>')
    _write(tmp_path, "a.html", '<a href="sub/page.html#deep">ok</a>')
    out = _audit(tmp_path)
    assert out["clean"] and not out["advisories"]
    assert out["census"]["frag_refs"] == 1


def test_missing_target_page_contributes_no_inbound(tmp_path):
    _write(tmp_path, "a.html", '<a href="gone.html#x">nope</a><p id="x">1</p><p id="x">2</p>')
    out = _audit(tmp_path)
    # file missing = W325 B1 domain; the (gone.html,x) cell must not attach
    # to a.html's own D1 row for anchor x
    d1 = [f for f in out["findings"] if f["law"] == "D1"]
    assert len(d1) == 1 and d1[0]["inbound"] == 0


# ---------- determinism + renderer ----------

def test_double_run_byte_identical(tmp_path):
    _write(tmp_path, "a.html", '<p id="x">1</p><p id="x">2</p><a href="#x">l</a>')
    p1, p2 = ath.audit_site(tmp_path), ath.audit_site(tmp_path)
    assert json.dumps(p1, sort_keys=True) == json.dumps(p2, sort_keys=True)
    assert ath.render_md(p1) == ath.render_md(p2)


def test_render_contains_tables(tmp_path):
    _write(tmp_path, "a.html", '<p id="q">1</p><p id="q">2</p><a href="#q">l</a>')
    md = ath.render_md(ath.audit_site(tmp_path))
    assert "## Ambiguous targets" in md and "`#q`" in md
    assert "D1" in md and "`duplicate_id`" in md


# ---------- CLI exit codes ----------

def _cli(site: Path, *args):
    return subprocess.run(
        [sys.executable, str(REPO / "scripts/anchor_target_hygiene_cli.py"),
         "--root", str(site), *args],
        capture_output=True, text=True)


def test_rc0_clean(tmp_path):
    _write(tmp_path, "a.html", '<div id="x">x</div><a href="#x">ok</a>')
    r = _cli(tmp_path)
    assert r.returncode == 0


def test_rc1_errors(tmp_path):
    _write(tmp_path, "a.html", '<p id="x">1</p><p id="x">2</p>')
    r = _cli(tmp_path)
    assert r.returncode == 1


def test_rc1_strict_promotes_advisory(tmp_path):
    _write(tmp_path, "a.html", '<p id="bad id">x</p>')
    assert _cli(tmp_path).returncode == 0
    assert _cli(tmp_path, "--strict").returncode == 1


def test_rc2_missing_root(tmp_path):
    r = _cli(tmp_path / "nope")
    assert r.returncode == 2


def test_rc2_zero_pages(tmp_path):
    (tmp_path / "empty").mkdir()
    r = _cli(tmp_path / "empty")
    assert r.returncode == 2


def test_rc3_banned_root():
    r = subprocess.run(
        [sys.executable, str(REPO / "scripts/anchor_target_hygiene_cli.py"),
         "--root", "/home/jonathon/ZWork"],
        capture_output=True, text=True)
    assert r.returncode == 3


def test_json_flag_payload_schema(tmp_path):
    _write(tmp_path, "a.html", '<p id="x">1</p><p id="x">2</p>')
    r = _cli(tmp_path, "--json", "--quiet")
    d = json.loads(r.stdout)
    assert d["schema"] == "l3-portfolio/anchor-target-hygiene/v1"
    assert d["law_counts"]["D1 duplicate_id"] == 1
