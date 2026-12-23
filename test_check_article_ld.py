"""FT5 W367 — pins P1-P17 for tools/check_article_ld.py (HTML -> MD)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent / "tools"
REPO_ROOT = TOOLS_DIR.parent
FIXTURE = TOOLS_DIR / "check_article_ld_example.html"


def _load():
    spec = importlib.util.spec_from_file_location(
        "check_article_ld", TOOLS_DIR / "check_article_ld.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


al = _load()

CLEAN_HEADLINE = "Wind-tunnel reliability study: 84.17% hit rate at 30 m/s"
OVER_HEADLINE = ("Eval harness parity: 30-second visual explainers cut "
                 "bounce 22 percent across the portfolio case-study "
                 "corpus (Q4)")
SHORT_HEADLINE = "AI Eval"
DEL = object()


def _page(*blocks):
    """Wrap raw ld+json block texts; returns (html, script_tag_lines)."""
    out = ["<!DOCTYPE html>", '<html lang="en">', "<head>"]
    starts = []
    for b in blocks:
        starts.append(len(out) + 1)
        out.append('<script type="application/ld+json">')
        out.append(b)
        out.append("</script>")
    out.append("</head><body><main><h1>x</h1></main></body></html>")
    return "\n".join(out) + "\n", starts


def _node(**over):
    d = {"@context": "https://schema.org", "@type": "Article",
         "headline": CLEAN_HEADLINE, "datePublished": "2026-12-02",
         "author": {"@type": "Person", "name": "Jonathon Henderson"},
         "image": "https://jonathonhendersonphd.com/media/og/wind-tunnel-"
                  "og.png"}
    for k, v in over.items():
        if v is DEL:
            d.pop(k, None)
        else:
            d[k] = v
    return json.dumps(d)


def test_p1_clean_node_rc0_census_exact():
    text, starts = _page(_node())
    res = al.check(text)
    assert res["rc"] == 0
    assert res["census"] == {
        "nodes_total": 1, "nodes_clean": 1, "headline_present": 1,
        "date_published_valid": 1, "author_present": 1, "author_named": 1,
        "image_present": 1, "findings": 0, "advisories": 0,
    }
    assert res["findings"] == []
    assert res["advisories"] == []
    md = al.render_md(res, "x.html")
    assert "## Nodes" in md
    assert ("- **Article** @ L%d — %s | 2026-12-02 | "
            "author Jonathon Henderson | image "
            "https://jonathonhendersonphd.com/media/og/wind-tunnel-og.png"
            % (starts[0], CLEAN_HEADLINE)) in md
    assert "Verdict: 0 finding(s), 0 advisory(ies) - rc 0" in md


def test_p2_article_node_missing():
    text, _ = _page()
    res = al.check(text)
    assert res["by_law"] == {"article_node_missing": 1}
    f = res["findings"][0]
    assert (f["law"], f["line"], f["stat"]) == ("article_node_missing", 1, "")
    assert res["census"]["nodes_total"] == 0
    assert res["census"]["nodes_clean"] == 0
    assert res["rc"] == 1


def test_p3_headline_missing():
    text, starts = _page(_node(headline=DEL))
    res = al.check(text)
    assert res["by_law"] == {"headline_missing": 1}
    f = res["findings"][0]
    assert (f["law"], f["line"], f["stat"]) == ("headline_missing",
                                                starts[0], "")
    assert res["census"]["headline_present"] == 0
    assert res["census"]["nodes_clean"] == 0


def test_p4_headline_oversized():
    text, _ = _page(_node(headline="t" * 111))
    res = al.check(text)
    f = res["findings"][0]
    assert f["law"] == "headline_oversized"
    assert f["stat"] == "t" * 111
    assert "111" in f["detail"]
    assert res["rc"] == 1


def test_p5_date_published_missing():
    text, starts = _page(_node(datePublished=DEL))
    res = al.check(text)
    assert res["by_law"] == {"date_published_missing": 1}
    f = res["findings"][0]
    assert (f["law"], f["line"], f["stat"]) == ("date_published_missing",
                                                starts[0], "")


def test_p6_date_published_invalid():
    text, _ = _page(_node(datePublished="11/28/2026"))
    res = al.check(text)
    f = res["findings"][0]
    assert (f["law"], f["stat"]) == ("date_published_invalid", "11/28/2026")
    assert res["census"]["date_published_valid"] == 0


def test_p7_author_missing():
    text, starts = _page(_node(author=DEL))
    res = al.check(text)
    assert res["by_law"] == {"author_missing": 1}
    f = res["findings"][0]
    assert (f["law"], f["line"], f["stat"]) == ("author_missing",
                                                starts[0], "")


def test_p8_author_not_named():
    text, _ = _page(_node(author="Jonathon Henderson"))
    res = al.check(text)
    f = res["findings"][0]
    assert (f["law"], f["stat"]) == ("author_not_named",
                                     "Jonathon Henderson")
    assert res["census"]["author_present"] == 1
    assert res["census"]["author_named"] == 0


def test_p9_image_missing():
    text, starts = _page(_node(image=DEL))
    res = al.check(text)
    assert res["by_law"] == {"image_missing": 1}
    f = res["findings"][0]
    assert (f["law"], f["line"], f["stat"]) == ("image_missing",
                                                starts[0], "")


def test_p10_image_not_url():
    text, _ = _page(_node(image=123))
    res = al.check(text)
    f = res["findings"][0]
    assert (f["law"], f["stat"]) == ("image_not_url", "123")


def test_p11_ld_json_invalid():
    text, starts = _page('{"oops')
    res = al.check(text)
    assert res["by_law"] == {"ld_json_invalid": 1,
                             "article_node_missing": 1}
    f = [x for x in res["findings"] if x["law"] == "ld_json_invalid"][0]
    assert f["line"] == starts[0]
    assert f["stat"] == '{"oops'


def test_p12_headline_short_advisory_rc0():
    text, _ = _page(_node(headline=SHORT_HEADLINE))
    res = al.check(text)
    assert res["rc"] == 0
    assert res["by_code"] == {"headline_short": 1}
    assert res["census"]["findings"] == 0
    assert res["census"]["advisories"] == 1
    assert res["census"]["nodes_clean"] == 1


def test_p13_headline_short_not_fired_clean():
    text, _ = _page(_node())
    res = al.check(text)
    assert res["advisories"] == []
    assert res["by_code"] == {}


def test_p14_graph_nested_node_detected():
    node = json.loads(_node())
    text, starts = _page(json.dumps({"@context": "https://schema.org",
                                     "@graph": [node]}))
    res = al.check(text)
    assert res["rc"] == 0
    assert res["census"]["nodes_total"] == 1
    assert res["census"]["nodes_clean"] == 1


def test_p15_findings_sorted_multi_node():
    text, starts = _page(_node(datePublished="11/01/2026"),
                         _node(datePublished="12/02/2026"))
    res = al.check(text)
    assert res["by_law"] == {"date_published_invalid": 2}
    assert [f["line"] for f in res["findings"]] == sorted(starts)
    assert [f["line"] for f in res["findings"]] == starts


def test_p16_fixture_e2e():
    text = FIXTURE.read_text(encoding="utf-8")
    res = al.check(text)
    assert res["census"] == {
        "nodes_total": 4, "nodes_clean": 2, "headline_present": 4,
        "date_published_valid": 3, "author_present": 3, "author_named": 2,
        "image_present": 4, "findings": 4, "advisories": 1,
    }
    assert res["by_law"] == {
        "author_not_named": 1, "date_published_missing": 1,
        "headline_oversized": 1, "ld_json_invalid": 1,
    }
    triples = [(f["law"], f["line"], f["stat"]) for f in res["findings"]]
    assert triples == [
        ("author_not_named", 13, "Jonathon Henderson"),
        ("date_published_missing", 13, ""),
        ("headline_oversized", 10, OVER_HEADLINE),
        ("ld_json_invalid", 18, triples[3][2]),
    ]
    assert len(triples[3][2]) == 61 and triples[3][2].endswith("\u2026")
    assert [(a["law"], a["line"], a["stat"])
            for a in res["advisories"]] == [("headline_short", 16,
                                             SHORT_HEADLINE)]
    assert res["by_code"] == {"headline_short": 1}
    assert res["rc"] == 1
    md = al.render_md(res, "check_article_ld_example.html")
    assert "Verdict: 4 finding(s), 1 advisory(ies) - rc 1" in md
    assert "nodes_total=4" in md
    assert "- **Article** @ L6 —" in md
    assert "- **TechArticle** @ L9 —" in md
    assert ("- **Article** @ L15 — %s | 2026-12-20 | "
            "author Jonathon Henderson | image "
            "https://jonathonhendersonphd.com/media/og/ai-eval-og.png"
            % SHORT_HEADLINE) in md


def test_p17_main_rc2_and_json_and_md():
    assert al.main([str(REPO_ROOT / "no-such-file.html")]) == 2
    assert al.main([str(FIXTURE), "--json", "--quiet"]) == 1
    res = al.check(FIXTURE.read_text(encoding="utf-8"))
    assert res["schema"] == "l3-portfolio/article-ld/v1"
    md = al.render_md(res, "check_article_ld_example.html")
    assert "Verdict: 4 finding(s), 1 advisory(ies) - rc 1" in md
    assert "records" not in md or "nodes_total=4" in md