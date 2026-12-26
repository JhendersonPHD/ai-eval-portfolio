#!/usr/bin/env python3
"""check_aria_landmarks.py unit tests (W366).

Targeted pins for the resolution-fidelity layer: F1 ambiguous labelledby id,
F2 external-first override (copy-paste card), F3 spoken cross-source collapse,
A1 title-only names, A2 labelledby order mismatch, plus the incumbent-hand-off
censuses (byte-equal pair -> W268, nav pair -> W145), the a11y-tree exclusions
(hidden / template), the section-vs-region gate, and CLI exit codes
(0/1/2) + determinism. Local fixtures under tmp_path only; site/ is read only by the
dogfood pin, never written.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import check_aria_landmarks as AL  # noqa: E402

TOOL = ROOT / "check_aria_landmarks.py"


def run(tmp_path: Path, html: str, *argv: str):
    site = tmp_path / "site"
    site.mkdir(exist_ok=True)
    (site / "a.html").write_text(html, encoding="utf-8")
    args = [sys.executable, str(TOOL), "--root", str(site),
            "--json-out", str(tmp_path / "out.json"), *argv]
    p = subprocess.run(args, capture_output=True, text=True, timeout=60)
    rep = None
    op = tmp_path / "out.json"
    if op.exists():
        rep = json.loads(op.read_text(encoding="utf-8"))
    return p, rep


def W(body: str) -> str:
    return ("<!doctype html><html><head><title>t</title></head><body>"
            + body + "</body></html>")


def test_fold_semantics():
    assert AL.fold("Get in Touch!") == "get in touch"
    assert AL.fold("  A--B  ") == "a b"
    assert AL.fold("C++ & Co") == "c co"


def test_f1_ambiguous_token_inside_only(tmp_path):
    # two same-id elements INSIDE the landmark -> F1 (not F2)
    _, rep = run(tmp_path, W(
        '<main aria-labelledby="x"><h1 id="x">a</h1>'
        '<h2 id="x">b</h2></main>'))
    kinds = [f["kind"] for f in rep["findings"]]
    assert "labelledby_id_ambiguous" in kinds
    assert "labelledby_external_override" not in kinds
    assert rep["census"]["ambiguous_tokens"] == 1


def test_f2_external_override_copy_paste(tmp_path):
    # classic: card template duplicated; heading id collides with an
    # earlier sibling section's heading -> every region announces card #1
    _, rep = run(tmp_path, W(
        '<h3 id="h">Card One</h3><section aria-labelledby="h">'
        '<h3 id="h">Card Two</h3><p>body</p></section>'
        '<section aria-labelledby="h2b"><h3 id="h2b">ok</h3></section>'))
    f2 = [f for f in rep["findings"]
          if f["kind"] == "labelledby_external_override"]
    assert len(f2) == 1 and f2[0]["token"] == "h"
    # the announced name is the EXTERNAL text, per first-match semantics
    assert "OUTSIDE" in f2[0]["detail"]


def test_f2_resolution_uses_first_match_text(tmp_path):
    # name comparison must follow the browser: first id wins, last-wins is
    # the bug W268 has. Two regions; second twin id -> both resolve "A".
    _, rep = run(tmp_path, W(
        '<p id="dup">A</p><section aria-labelledby="dup">'
        '<p id="dup">B</p></section>'))
    kinds = [f["kind"] for f in rep["findings"]]
    assert "labelledby_external_override" in kinds


def test_f3_spoken_collapse_cross_source(tmp_path):
    # aria-label vs labelledby-resolved text, folded-equal, bytes differ
    _, rep = run(tmp_path, W(
        '<section aria-labelledby="t"><h2 id="t">Case Studies.</h2></section>'
        '<section aria-label="Case Studies"></section>'))
    kinds = [f["kind"] for f in rep["findings"]]
    assert "spoken_collapse_cross_source" in kinds


def test_f3_requires_cross_source(tmp_path):
    # both aria-label, folded-equal, bytes differ -> NOT ours (source pair
    # is label+label); W202 E1 owns it (that law predates us).
    _, rep = run(tmp_path, W(
        '<section aria-label="Contact   Me"></section>'
        '<section aria-label="contact me!"></section>'))
    kinds = [f["kind"] for f in rep["findings"]]
    assert "spoken_collapse_cross_source" not in kinds
    assert rep["census"]["same_source_fold_pairs"] == 1


def test_f3_nav_pair_handed_to_w145(tmp_path):
    _, rep = run(tmp_path, W(
        '<nav aria-label="Main"></nav>'
        '<nav aria-labelledby="n"><b id="n">main!</b></nav>'))
    kinds = [f["kind"] for f in rep["findings"]]
    assert "spoken_collapse_cross_source" not in kinds
    assert rep["census"]["nav_pairs_to_w145"] == 1


def test_f3_byte_equal_handed_to_w268(tmp_path):
    _, rep = run(tmp_path, W(
        '<section aria-labelledby="t"><h2 id="t">Blog</h2></section>'
        '<section aria-label="Blog"></section>'))
    kinds = [f["kind"] for f in rep["findings"]]
    assert "spoken_collapse_cross_source" not in kinds
    assert rep["census"]["byte_equal_pairs_to_w268"] == 1


def test_a1_title_only_advisory(tmp_path):
    p, rep = run(tmp_path, W(
        '<aside title="Related reading"><p>x</p></aside>'))
    kinds = [a["kind"] for a in rep["advisories"]]
    assert "title_only_landmark_name" in kinds
    assert rep["census"]["named_title_only"] == 1
    assert p.returncode == 0  # advisory, rc-neutral by default


def test_a1_strict_advisories_rc1(tmp_path):
    p, _ = run(tmp_path, W('<aside title="X"><p>x</p></aside>'),
               "--strict-advisories")
    assert p.returncode == 1


def test_a2_order_mismatch(tmp_path):
    _, rep = run(tmp_path, W(
        '<section aria-labelledby="b a"><h2 id="a">one</h2>'
        '<h2 id="b">two</h2></section>'))
    kinds = [a["kind"] for a in rep["advisories"]]
    assert "labelledby_order_mismatch" in kinds
    # name follows ATTRIBUTE order: "two one"
    f = [x for x in rep["advisories"]
         if x["kind"] == "labelledby_order_mismatch"][0]
    assert "b a" in f["detail"]


def test_a2_no_advisory_single_token(tmp_path):
    _, rep = run(tmp_path, W(
        '<section aria-labelledby="a"><h2 id="a">one</h2></section>'))
    assert [a["kind"] for a in rep["advisories"]] == []
    assert rep["findings"] == []


def test_hidden_landmark_excluded_from_laws(tmp_path):
    # W202 E1 would collide the hidden pair; we must census not judge
    _, rep = run(tmp_path, W(
        '<section aria-label="A" aria-hidden="true"></section>'
        '<section aria-labelledby="t"><h2 id="t">A</h2></section>'))
    assert rep["census"]["hidden_excluded"] == 1
    assert rep["findings"] == []
    assert rep["census"]["landmarks"] == 1


def test_template_subtree_exempt_and_ids_unregistered(tmp_path):
    # ids declared inside <template> must not resolve: the page's region
    # pointing at them stays unnamed -> not even a landmark
    _, rep = run(tmp_path, W(
        '<template><section aria-label="Card tpl"><h2 id="q">z</h2>'
        '</section></template>'
        '<section aria-labelledby="q"><p>x</p></section>'))
    assert rep["census"]["exempt_excluded"] >= 1
    assert rep["census"]["landmarks"] == 0
    assert rep["findings"] == []


def test_section_without_name_not_landmark(tmp_path):
    # accname: generic section with NO accessible name is not a region
    _, rep = run(tmp_path, W('<section></section><section></section>'))
    assert rep["census"]["landmarks"] == 0
    assert rep["census"]["unnamed"] == 0


def test_section_with_name_is_region_pair_visible(tmp_path):
    # named sections are regions; cross-source collapse F3 fires on them
    _, rep = run(tmp_path, W(
        '<section aria-labelledby="t"><h2 id="t">Writing ideas</h2></section>'
        '<section aria-label="Writing-ideas"></section>'))
    kinds = [f["kind"] for f in rep["findings"]]
    assert "spoken_collapse_cross_source" in kinds


def test_header_in_section_not_banner(tmp_path):
    _, rep = run(tmp_path, W(
        '<article><header aria-labelledby="z"><b id="z">x</b></header>'
        '</article>'))
    # header nested in sectioning content -> not banner -> not a landmark
    assert rep["census"]["landmarks"] == 0


def test_body_context_header_is_banner(tmp_path):
    _, rep = run(tmp_path, W(
        '<header><a href=/home>home</a></header>'
        '<main aria-label="Home"></main>'))
    assert rep["census"]["landmarks"] == 2
    assert rep["findings"] == []


def test_rc2_missing_root(tmp_path):
    p = subprocess.run([sys.executable, str(TOOL), "--root",
                        str(tmp_path / "nope")],
                       capture_output=True, text=True, timeout=60)
    assert p.returncode == 2
    assert "not a directory" in p.stderr


def test_clean_rc0(tmp_path):
    p, rep = run(tmp_path, W(
        '<header></header><main></main><footer></footer>'))
    assert p.returncode == 0 and rep["verdict"] == "CLEAN"


def test_page_html_never_read(tmp_path):
    # owner directive: page.html is hard-excluded at walk time
    site = tmp_path / "site"
    site.mkdir()
    (site / "page.html").write_text(W(
        '<section aria-labelledby="x"><p id="x">a</p>'
        '<p id="x">b</p></section>'), encoding="utf-8")
    (site / "ok.html").write_text(W("<main></main>"), encoding="utf-8")
    p = subprocess.run([sys.executable, str(TOOL), "--root", str(site)],
                       capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stdout + p.stderr
    assert "fixtures parsed: **1**" in p.stdout


def test_determinism(tmp_path):
    run(tmp_path, W('<section aria-labelledby="t"><h2 id="t">A</h2></section>'
                    '<section aria-label="a!"></section>'))
    a = (tmp_path / "out.json").read_bytes()
    run(tmp_path, W('<section aria-labelledby="t"><h2 id="t">A</h2></section>'
                    '<section aria-label="a!"></section>'))
    b = (tmp_path / "out.json").read_bytes()
    assert a == b


def test_site_dogfood_parseable(tmp_path):
    # the real portfolio must parse and exit 0/1/2 without traceback
    site = ROOT.parent / "site"
    if not site.is_dir():
        return
    p = subprocess.run([sys.executable, str(TOOL), "--root", str(site),
                        "--json-out", str(tmp_path / "s.json")],
                       capture_output=True, text=True, timeout=120)
    assert p.returncode in (0, 1), p.stdout + p.stderr
    assert "Traceback" not in p.stderr
    json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))
