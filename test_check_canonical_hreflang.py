"""FT5 W368 — pins P1-P20 for tools/check_canonical_hreflang.py (HTML -> MD)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent / "tools"
REPO_ROOT = TOOLS_DIR.parent
FIXTURE_DIR = TOOLS_DIR / "check_canonical_hreflang_examples"
FIXTURES = [FIXTURE_DIR / n for n in
            ("alpha.html", "beta.html", "gamma.html", "delta.html",
             "zeta.html")]


def _load():
    spec = importlib.util.spec_from_file_location(
        "check_canonical_hreflang", TOOLS_DIR / "check_canonical_hreflang.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ch = _load()


def _doc(head_rows, body_rows=()):
    """Synthetic page; head row i lands on line 4+i, body row i on 10+i."""
    out = ["<!DOCTYPE html>", '<html lang="en">', "<head>"]
    out.extend(head_rows)
    out.append("</head>")
    out.append("<body>")
    out.append("<main>")
    out.append("<h1>t</h1>")
    out.append("<p>")
    out.extend(body_rows)
    out.append("</p>")
    out.append("</main>")
    out.append("</body>")
    out.append("</html>")
    return "\n".join(out) + "\n"


def _clean_pair():
    a = _doc(['<link rel="canonical" href="https://synthetic.test/a/">',
              '<link rel="alternate" hreflang="en" '
              'href="https://synthetic.test/b/">',
              '<link rel="alternate" hreflang="x-default" '
              'href="https://synthetic.test/b/">'])
    b = _doc(['<link rel="canonical" href="https://synthetic.test/b/">',
              '<link rel="alternate" hreflang="en" '
              'href="https://synthetic.test/a/">',
              '<link rel="alternate" hreflang="x-default" '
              'href="https://synthetic.test/a/">'])
    return [("a.html", a), ("b.html", b)]


def test_p1_clean_corpus_rc0_census_exact():
    res = ch.check(_clean_pair())
    assert res["rc"] == 0
    assert res["census"] == {
        "pages_total": 2, "canonical_present": 2, "canonical_https": 2,
        "hreflang_tags": 4, "hreflang_symmetric_pairs": 4,
        "hreflang_asymmetric_pairs": 0, "slash_conflicts": 0,
        "findings": 0, "advisories": 0}
    md = ch.render_md(res, ["a.html", "b.html"])
    assert "# Canonical & Hreflang Audit" in md
    assert "Verdict: 0 finding(s), 0 advisory(ies) - rc 0" in md


def test_p2_canonical_missing_anchors_head():
    res = ch.check([("x.html", _doc(["<title>t</title>"]))])
    assert res["rc"] == 1
    assert [(f["law"], f["line"], f["page"]) for f in res["findings"]] \
        == [("C1", 3, "x.html")]


def test_p3_canonical_not_https():
    res = ch.check([("x.html", _doc(
        ['<link rel="canonical" href="http://synthetic.test/x/">']))])
    f = res["findings"][0]
    assert (f["law"], f["line"], f["stat"]) \
        == ("C2", 4, "http://synthetic.test/x/")


def test_p4_canonical_multiple():
    res = ch.check([("x.html", _doc(
        ['<link rel="canonical" href="https://synthetic.test/x/">',
         '<link rel="canonical" href="https://synthetic.test/y/">']))])
    assert [(f["law"], f["line"]) for f in res["findings"]] == [("C3", 5)]


def test_p5_slash_minority_flagged():
    res = ch.check([("x.html", _doc(
        ['<link rel="canonical" href="https://synthetic.test/x/">'],
        ['<a href="/x/">ok</a>', '<a href="/x">bare</a>']))])
    f = res["findings"][0]
    assert (f["law"], f["line"], f["stat"]) == ("S1", 11, "/x")
    assert "1 slash-suffixed" not in f["detail"]  # 2 slash vs 1 bare
    assert res["census"]["slash_conflicts"] == 1


def test_p6_slash_tie_prefers_slash_style():
    res = ch.check([("x.html", _doc(
        ['<link rel="canonical" href="https://synthetic.test/x/">'],
        ['<a href="/x">bare</a>']))])
    f = res["findings"][0]
    assert (f["law"], f["line"], f["stat"]) == ("S1", 10, "/x")
    assert "(1 slash-suffixed vs 1 bare refs)" in f["detail"]


def test_p7_hreflang_missing_href():
    res = ch.check([("x.html", _doc(
        ['<link rel="canonical" href="https://synthetic.test/x/">',
         '<link rel="alternate" hreflang="en">']))])
    assert [(f["law"], f["line"], f["page"]) for f in res["findings"]] \
        == [("H1", 5, "x.html")]


def test_p8_hreflang_empty_code():
    res = ch.check([("x.html", _doc(
        ['<link rel="canonical" href="https://synthetic.test/x/">',
         '<link rel="alternate" hreflang="" '
         'href="https://synthetic.test/y/">']))])
    assert [(f["law"], f["line"]) for f in res["findings"]] == [("H1", 5)]


def test_p9_hreflang_asymmetric():
    a = _doc(['<link rel="canonical" href="https://synthetic.test/a/">',
              '<link rel="alternate" hreflang="en" '
              'href="https://synthetic.test/b/">'])
    b = _doc(['<link rel="canonical" href="https://synthetic.test/b/">'])
    res = ch.check([("a.html", a), ("b.html", b)])
    assert [(f["law"], f["line"], f["page"]) for f in res["findings"]] \
        == [("H2", 5, "a.html")]
    assert res["census"]["hreflang_asymmetric_pairs"] == 1


def test_p10_symmetric_pair_not_flagged():
    res = ch.check(_clean_pair())
    assert "H2" not in res["by_law"]
    assert res["census"]["hreflang_symmetric_pairs"] == 4


def test_p11_backlink_code_aware():
    a = _doc(['<link rel="canonical" href="https://synthetic.test/a/">',
              '<link rel="alternate" hreflang="en" '
              'href="https://synthetic.test/b/">'])
    b = _doc(['<link rel="canonical" href="https://synthetic.test/b/">',
              '<link rel="alternate" hreflang="fr" '
              'href="https://synthetic.test/a/">'])
    res = ch.check([("a.html", a), ("b.html", b)])
    assert sorted((f["law"], f["page"]) for f in res["findings"]) \
        == [("H2", "a.html"), ("H2", "b.html")]


def test_p12_hreflang_target_unresolved():
    res = ch.check([("x.html", _doc(
        ['<link rel="canonical" href="https://synthetic.test/x/">',
         '<link rel="alternate" hreflang="en" '
         'href="https://synthetic.test/nowhere/">']))])
    assert [(f["law"], f["line"]) for f in res["findings"]] == [("H3", 5)]
    assert [a["law"] for a in res["advisories"]] == ["A1"]


def test_p13_hreflang_duplicate_code():
    res = ch.check([("x.html", _doc(
        ['<link rel="canonical" href="https://synthetic.test/x/">',
         '<link rel="alternate" hreflang="en" '
         'href="https://synthetic.test/x/">',
         '<link rel="alternate" hreflang="en" '
         'href="https://synthetic.test/x/">']))])
    assert [(f["law"], f["line"]) for f in res["findings"]] == [("H4", 6)]
    assert res["rc"] == 1  # self-pair symmetric, no H2/H3


def test_p14_xdefault_advisory_rc_neutral():
    res = ch.check([("x.html", _doc(
        ['<link rel="canonical" href="https://synthetic.test/x/">',
         '<link rel="alternate" hreflang="en" '
         'href="https://synthetic.test/x/">']))])
    assert res["rc"] == 0
    assert [(a["law"], a["line"], a["page"]) for a in res["advisories"]] \
        == [("A1", 3, "x.html")]


def test_p15_census_keys_exact():
    res = ch.check(_clean_pair())
    assert set(res["census"]) == {
        "pages_total", "canonical_present", "canonical_https",
        "hreflang_tags", "hreflang_symmetric_pairs",
        "hreflang_asymmetric_pairs", "slash_conflicts", "findings",
        "advisories"}


def test_p16_findings_sorted_by_page():
    z = _doc(['<link rel="canonical" '
              'href="http://synthetic.test/z/">'])
    a = _doc(["<title>a</title>"])
    res = ch.check([("z.html", z), ("a.html", a)])
    assert [f["page"] for f in res["findings"]] == ["a.html", "z.html"]
    assert [f["law"] for f in res["findings"]] == ["C1", "C2"]


def test_p17_fixture_e2e():
    pages = [(str(p), p.read_text(encoding="utf-8")) for p in FIXTURES]
    res = ch.check(pages)
    assert res["rc"] == 1
    assert res["census"] == {
        "pages_total": 5, "canonical_present": 4, "canonical_https": 3,
        "hreflang_tags": 9, "hreflang_symmetric_pairs": 4,
        "hreflang_asymmetric_pairs": 4, "slash_conflicts": 1,
        "findings": 9, "advisories": 3}
    assert res["by_law"] == {"C1": 1, "C2": 1, "S1": 1,
                             "H2": 4, "H3": 1, "H4": 1}
    got = {(f["law"], f["line"], Path(f["page"]).name)
           for f in res["findings"]}
    assert ("S1", 13, "alpha.html") in got
    assert ("C2", 6, "gamma.html") in got
    assert ("H4", 8, "delta.html") in got
    assert ("H3", 9, "delta.html") in got
    assert ("C1", 3, "zeta.html") in got
    md = ch.render_md(res, [p[0] for p in pages])
    assert "Verdict: 9 finding(s), 3 advisory(ies) - rc 1" in md


def test_p18_main_rc2_unreadable():
    assert ch.main([str(REPO_ROOT / "no-such-file.html")]) == 2


def test_p19_main_json_payload(capsys):
    rc = ch.main([str(FIXTURES[0]), "--json", "--quiet"])
    data = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert data["schema"] == ch.SCHEMA
    assert data["census"]["pages_total"] == 1
    assert "_page_index" not in data


def test_p20_external_and_fragment_refs_excluded():
    res = ch.check([("x.html", _doc(
        ['<link rel="canonical" href="https://synthetic.test/x/">'],
        ['<a href="//synthetic.test/x">proto-rel bare</a>',
         '<a href="https://other.test/x">ext</a>',
         '<a href="mailto:x@y.z">m</a>', '<a href="#frag">f</a>']))])
    s1 = [f for f in res["findings"] if f["law"] == "S1"]
    assert len(s1) == 1
    assert s1[0]["stat"] == "//synthetic.test/x"
    assert res["census"]["slash_conflicts"] == 1