#!/usr/bin/env python3
"""Pins for tools/glossary_tooltip_cards_html.py (schema l3-portfolio/glossary-tooltip-cards/v1).

15 law pins + 16 parametrized fail-closed kinds = 31 items.
"""

import importlib.util
import json
import pathlib

import pytest

_HERE = pathlib.Path(__file__).parent
_spec = importlib.util.spec_from_file_location(
    "glossary_tooltip_cards_html", _HERE / "glossary_tooltip_cards_html.py"
)
gtc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gtc)

EX_PATH = _HERE / "glossary_tooltip_cards_example.json"


def example_spec():
    return json.loads(EX_PATH.read_text(encoding="utf-8"))


def render(spec, title=None):
    out, payload = gtc.render(spec, title)
    return out, payload


def _t(term="m", **over):
    row = {"term": term, "explanation": "plain English %s." % term}
    row.update(over)
    return row


def base(**over):
    spec = {
        "schema": gtc.SCHEMA,
        "title": "T",
        "terms": [_t("alpha"), _t("beta"), _t("gamma")],
    }
    spec.update(over)
    return spec


# --- laws -------------------------------------------------------------------


def test_order_law():
    spec = base(terms=[_t("zebra"), _t("alpha"), _t("middle")])
    out, payload = render(spec)
    assert out.index("zebra") < out.index("alpha")
    assert out.index("alpha") < out.index("middle")
    assert [t["term"] for t in payload["terms"]] == ["zebra", "alpha", "middle"]


def test_slug_law():
    assert gtc.slugify("Cohen's kappa") == "cohen-s-kappa"
    assert gtc.slugify("TTFT") == "ttft"
    assert gtc.slugify("  --- ") == "term"  # empty fallback
    # collision suffix law: distinct fold keys, same slug -> -2 suffix
    spec = base(terms=[_t("Foo Bar"), _t("foo-bar"), _t("gamma")])
    out, payload = render(spec)
    slugs = [t["slug"] for t in payload["terms"]]
    assert slugs == ["foo-bar", "foo-bar-2", "gamma"]
    assert 'href="#foo-bar-2"' not in out  # no dangling links in this spec


def test_dup_casefold_law():
    spec = base(terms=[_t("ECE"), _t(" ece "), _t("gamma")])
    with pytest.raises(gtc.Fail) as ei:
        render(spec)
    assert ei.value.kind == "dup-term"


def test_see_also_law():
    spec = base(
        terms=[
            _t("alpha", see_also=["beta"]),
            _t("beta", see_also=["alpha", "alpha"]),  # self+duplicate legal
            _t("gamma"),
        ]
    )
    out, payload = render(spec)
    assert '<a href="#beta">beta</a>' in out
    assert '<a href="#alpha">alpha</a>' in out
    assert payload["terms"][1]["see_also"] == ["alpha", "alpha"]
    # string form (not list) is legal
    spec2 = base(terms=[_t("alpha", see_also="beta"), _t("beta"), _t("gamma")])
    out2, _ = render(spec2)
    assert '<a href="#beta">beta</a>' in out2


def test_dangling_law():
    spec = base(terms=[_t("alpha", see_also=["nope"]), _t("beta"), _t("gamma")])
    with pytest.raises(gtc.Fail) as ei:
        render(spec)
    assert ei.value.kind == "dangling-see-also"


def test_abbr_law():
    spec = base(terms=[_t("alpha", expansion="a & b"), _t("beta"), _t("gamma")])
    out, _ = render(spec)
    assert '<abbr title="a &amp; b">alpha</abbr>' in out
    # no expansion -> plain headword, no abbr element for that term
    assert out.count("<abbr") == 1


def test_details_law():
    out, payload = render(example_spec())
    assert out.count("<details>") == len(payload["terms"]) == 5
    assert out.count("<summary>") == 5
    assert "<summary><abbr" in out
    assert "</details>" in out
    assert "ECE" in out.split("<summary>")[1].split("</summary>")[0]


def test_no_js_law():
    out, _ = render(example_spec())
    assert "<script" not in out
    assert "onclick" not in out


def test_escape_law():
    spec = base(
        terms=[
            _t("a & b", expansion="<c>", explanation="x < y & z"),
            _t("beta"),
            _t("gamma"),
        ]
    )
    out, _ = render(spec)
    assert '<abbr title="&lt;c&gt;">a &amp; b</abbr>' in out
    assert "x &lt; y &amp; z" in out
    raw = out.replace("&amp;", "").replace("&lt;", "").replace("&gt;", "").replace("&quot;", "")
    assert "&" not in raw


def test_accessibility_law():
    out, _ = render(example_spec())
    assert '<section class="gtc" aria-labelledby="gtc-h">' in out
    assert '<h2 id="gtc-h">' in out
    assert '<ol class="gtc-cards">' in out
    assert out.count('<li class="gtc-card">') == 5
    assert out.index('id="gtc-h"') < out.index("ECE")


def test_determinism_law():
    out1, p1 = render(example_spec())
    out2, p2 = render(example_spec())
    assert out1 == out2
    assert p1 == p2


def test_payload_law():
    out, payload = render(example_spec())
    assert payload["schema"] == "l3-portfolio/glossary-tooltip-cards/v1"
    assert payload["title"] == "Eval terms in plain English"
    assert len(payload["terms"]) == 5
    assert payload["bytes"] == len(out.encode("utf-8"))
    for t in payload["terms"]:
        assert set(t) == {"term", "slug", "expansion", "explanation", "category", "see_also"}
        assert t["slug"] == gtc.slugify(t["term"]) or t["slug"].endswith("-2")


def test_title_override_law():
    out, payload = render(example_spec(), "Override")
    assert payload["title"] == "Override"
    assert '<h2 id="gtc-h">Override</h2>' in out
    assert "Eval terms in plain English" not in out.split("</h2>")[0]


def test_category_law():
    spec = base(
        terms=[_t("alpha", category="Calibration"), _t("beta"), _t("gamma", category="  ")]
    )
    out, payload = render(spec)
    assert '<span class="gtc-cat">Calibration</span>' in out
    # whitespace-only category collapses to empty -> no span for that card
    assert payload["terms"][2]["category"] == ""
    assert out.count('class="gtc-cat"') == 1


def test_cli_rc_law(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{oops", encoding="utf-8")
    assert gtc.main([str(bad)]) == 2
    assert "bad-spec-json" in capsys.readouterr().err
    assert gtc.main([]) == 2
    assert "usage" in capsys.readouterr().err
    good = tmp_path / "g.json"
    good.write_text(json.dumps(example_spec()), encoding="utf-8")
    assert gtc.main([str(good)]) == 0


# --- fail-closed kinds -------------------------------------------------------


def _terms3(**over):
    return [_t("alpha", **over), _t("beta"), _t("gamma")]


KIND_CASES = [
    (["not", "a", "dict"], "bad-schema"),
    ({"schema": "wrong/v1", "title": "T", "terms": _terms3()}, "bad-schema"),
    ({"schema": gtc.SCHEMA, "terms": _terms3()}, "bad-title"),
    ({"schema": gtc.SCHEMA, "title": "  ", "terms": _terms3()}, "bad-title"),
    ({"schema": gtc.SCHEMA, "title": "T", "terms": {}}, "bad-terms"),
    (
        {"schema": gtc.SCHEMA, "title": "T", "terms": [_t("alpha"), _t("beta")]},
        "term-count",
    ),
    (
        {"schema": gtc.SCHEMA, "title": "T", "terms": [_t("k%d" % i) for i in range(13)]},
        "term-count",
    ),
    ({"schema": gtc.SCHEMA, "title": "T", "terms": ["x", _t("beta"), _t("gamma")]}, "bad-entry"),
    ({"schema": gtc.SCHEMA, "title": "T", "terms": [_t(""), _t("beta"), _t("gamma")]}, "bad-term"),
    (
        {"schema": gtc.SCHEMA, "title": "T", "terms": _terms3(expansion=7)},
        "bad-expansion",
    ),
    (
        {"schema": gtc.SCHEMA, "title": "T", "terms": [_t("alpha", explanation=" "), _t("beta"), _t("gamma")]},
        "bad-explanation",
    ),
    (
        {"schema": gtc.SCHEMA, "title": "T", "terms": _terms3(category=9)},
        "bad-category",
    ),
    (
        {"schema": gtc.SCHEMA, "title": "T", "terms": _terms3(see_also=5)},
        "bad-see-also",
    ),
    (
        {"schema": gtc.SCHEMA, "title": "T", "terms": _terms3(see_also=["beta", 7])},
        "bad-see-also",
    ),
    (
        {"schema": gtc.SCHEMA, "title": "T", "terms": [_t("ECE"), _t("ece"), _t("gamma")]},
        "dup-term",
    ),
    (
        {"schema": gtc.SCHEMA, "title": "T", "terms": _terms3(see_also=["ghost"])},
        "dangling-see-also",
    ),
]


@pytest.mark.parametrize(("spec_obj", "kind"), KIND_CASES)
def test_fail_closed_kinds(spec_obj, kind):
    with pytest.raises(gtc.Fail) as ei:
        render(spec_obj)
    assert ei.value.kind == kind