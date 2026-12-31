#!/usr/bin/env python3
"""test_port_showcase_card_cta_cli.py — W464 offline tests (stdlib only).

Five tests, zero network, zero clock, fixtures built in tmp_path. They pin
the card-scoped laws (C1-C6) and the CTA semantics that the page-scoped
incumbents (W282/W325/W326) explicitly do not cover: self-loop CTAs, two
cards -> one deep dive, anchorless clickable cards, label normalisation.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import port_showcase_card_cta_cli as m  # noqa: E402

PAGE = """<!doctype html><html><body>
<main>
 <article class="explainer-card">
  <h4>Stopping AI Agents</h4>
  <a class="ex-cta" href="case-studies/cs16.html">Open Deep Dive &rarr;</a>
 </article>
 <article class="explainer-card">
  <h4>Duplicate card</h4>
  <a class="ex-cta" href="case-studies/cs16.html">Open Deep Dive &rarr;</a>
 </article>
 <article class="card reveal">
  <a href="case-studies/missing.html">Read the CS 9 study</a>
 </article>
 <article class="card">
  <a href="index.html">Back home</a>
 </article>
 <article class="card">
  <a href="media/videos/hero.mp4">Watch the 30s reel</a>
 </article>
 <article class="card">
  <a href="media/videos/hero.mp4">Case Study Deep Dive</a>
 </article>
 <article class="card">
  <a href="assets/one-pager.pdf">One-pager</a>
 </article>
 <article class="card"><a href="case-studies/cs16.html">click here</a></article>
 <article class="card">
  <a href="playground.html#cs21">CS 21 sandbox</a>
 </article>
 <article class="card">
  <a href="playground.html#cs21">CS 21 sandbox</a>
 </article>
 <article class="card">
  <a href="playground.html#cs16">CS 16 sandbox</a>
 </article>
 <div class="bento" role="button" tabindex="0"></div>
 <p>top-level link outside cards <a href="nowhere.html">dangling</a></p>
</main></body></html>
"""


def site(tmp_path: Path) -> Path:
    root = tmp_path / "site"
    (root / "case-studies").mkdir(parents=True)
    (root / "media" / "videos").mkdir(parents=True)
    (root / "assets").mkdir(parents=True)
    (root / "case-studies" / "cs16.html").write_text("<h1>CS16</h1>")
    (root / "media" / "videos" / "hero.mp4").write_bytes(b"\x00\x00")
    (root / "assets" / "one-pager.pdf").write_bytes(b"%PDF-1.4\n")
    (root / "playground.html").write_text("<h1>Playground</h1>")
    (root / "index.html").write_text(PAGE)
    return root


def lawkeys(findings):
    return {(f["law"].split()[0], f["page"], f["target"]) for f in findings}


def test_laws_on_fixture_site(tmp_path):
    root = site(tmp_path)
    rc = m.main(["--root", str(root), "--json-out",
                 str(tmp_path / "out.json")])
    assert rc == 1  # findings exist
    r = json.loads((tmp_path / "out.json").read_text())
    got = lawkeys(r["findings"])
    assert ("C1", "index.html", "case-studies/missing.html") in got  # dead
    assert ("C3", "index.html", "index.html") in got                  # self
    assert ("C2", "index.html", "media/videos/hero.mp4") in got  # page claim
    assert ("C4", "index.html", "case-studies/cs16.html") in got      # click here
    assert any(f["law"].startswith("C6") for f in r["findings"])  # empty bento
    # C5 is a DOOR rule: same target+fragment+label. Cards 1+2 repeat the
    # deep dive -> 1 finding; cards 9+10 repeat the #cs21 sandbox door -> 1.
    dupes = [f for f in r["findings"] if f["law"].startswith("C5")]
    assert sorted(d["target"] for d in dupes) == \
        ["case-studies/cs16.html", "playground.html"], \
        "only exact-door repeats count"
    # an honest media CTA (Watch the 30s reel -> .mp4) is by design, not C2;
    # a PDF under an ambiguous label is advisory A3, never a finding
    amb = [a for a in r["advisories"] if a["law"].startswith("A3")]
    assert [a["target"] for a in amb] == ["assets/one-pager.pdf"]
    # the top-level link outside any card is NOT our axis (W282 owns it)
    assert not any("nowhere.html" in f["target"] for f in r["findings"])
    # cards/anchors census matches the fixture exactly
    assert r["cards"] == 12 and r["card_anchors"] == 11


def test_clean_site_exits_zero_and_is_deterministic(tmp_path):
    root = tmp_path / "site"
    (root / "case-studies").mkdir(parents=True)
    (root / "case-studies" / "a.html").write_text("<h1>A</h1>")
    (root / "case-studies" / "b.html").write_text("<h1>B</h1>")
    (root / "index.html").write_text(
        '<article class="explainer-card"><a class="ex-cta" '
        'href="case-studies/a.html">Open the A deep dive &rarr;</a></article>'
        '<article class="explainer-card"><a class="ex-cta" '
        'href="case-studies/b.html">Open the B deep dive &rarr;</a></article>')
    j1, j2 = tmp_path / "j1.json", tmp_path / "j2.json"
    assert m.main(["--root", str(root), "--json-out", str(j1)]) == 0
    assert m.main(["--root", str(root), "--json-out", str(j2)]) == 0
    assert j1.read_bytes() == j2.read_bytes()  # clock-free byte-identical


def test_norm_target_route_conventions():
    # trailing slash / extensionless -> index.html; query+frag dropped;
    # absolute anchored to root; remote + pure fragment skipped
    assert m.norm_target("case-studies/cs16/#notes", "videos.html") == \
        "case-studies/cs16/index.html"
    assert m.norm_target("/case-studies/cs16.html?a=1#x", "a/b.html") == \
        "case-studies/cs16.html"
    assert m.norm_target("../sibling.html", "case-studies/x.html") == \
        "sibling.html"
    assert m.norm_target("videos.html", "sub/page.html") == "sub/videos.html"
    assert m.norm_target("#top", "i.html") is None
    assert m.norm_target("https://x.com/y", "i.html") is None
    assert m.norm_target("mailto:a@b.c", "i.html") is None
    assert m.norm_target("?sort=1", "i.html") is None


def test_label_normalisation_and_img_alt_name(tmp_path):
    assert m.norm_label("Open Deep Dive &rarr;") == "Open Deep Dive"
    assert m.norm_label("&nbsp;&bull; Watch the reel") == "Watch the reel"
    assert m.norm_label("&rarr;&rarr;") == ""
    assert m.norm_label("Click here") and \
        m.norm_label("Click here").lower() in m.BOILERPLATE
    root = tmp_path / "site"
    root.mkdir()
    (root / "a.html").write_text("<h1>A</h1>")
    # img-only CTA inside a card: alt supplies the accessible name
    cards = m.collect_cards(
        '<div class="card"><a href="a.html">'
        '<img alt="Open the video lab"></a></div>', "index.html")
    assert len(cards) == 1 and len(cards[0]["anchors"]) == 1
    a = cards[0]["anchors"][0]
    assert not a["bad_name"] and a["name"] == "Open the video lab"
    # alt-less image CTA -> empty name, C4 material
    cards2 = m.collect_cards(
        '<div class="card"><a href="a.html"><img alt=""></a></div>',
        "index.html")
    assert cards2[0]["anchors"][0]["bad_name"]
    # aria-label overrides visible text (accname precedence)
    cards3 = m.collect_cards(
        '<div class="card"><a href="a.html" aria-label="Video lab tour">'
        'click here</a></div>', "index.html")
    assert not cards3[0]["anchors"][0]["bad_name"]


def test_input_laws_and_strict(tmp_path):
    assert m.main(["--root", str(tmp_path / "nope")]) == 2   # missing root
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / "x.html").write_text("<p>no cards here</p>")
    assert m.main(["--root", str(empty)]) == 2               # zero cards
    root = site(tmp_path)
    assert m.main(["--root", str(root), "--page",
                   "../escape.html"]) == 2                   # escape attempt
    # advisories never move rc unless --strict
    clean = tmp_path / "clean"
    (clean / "case-studies").mkdir(parents=True)
    (clean / "case-studies" / "a.html").write_text("<h1>A</h1>")
    (clean / "case-studies" / "b.html").write_text("<h1>B</h1>")
    (clean / "index.html").write_text(
        '<article class="card"><a href="case-studies/a.html">Same Label</a>'
        '</article>'
        '<article class="card"><a href="case-studies/b.html">Same Label</a>'
        '</article>')
    assert m.main(["--root", str(clean)]) == 0               # A1 advisory
    assert m.main(["--root", str(clean), "--strict"]) == 1
