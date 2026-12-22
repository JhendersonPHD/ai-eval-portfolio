"""Targeted tests for tools/reading_index_grid_html.py (schema l3-portfolio/reading-index-grid/v1).

Law pins (schema/title/subtitle/wpm/count/grouping/general/slug/nav/reading-time/
card/hierarchy/escape/palette/no-CDN/no-JS/print/a11y/determinism/payload/CLI rc/
--out atomic/example-render/dogfood-drift) + 14 parametrized fail-closed kinds.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reading_index_grid_html as cli  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


def item(study: str = "S0", title: str | None = None, summary: str | None = None,
         tags: list | None = None, word_count=1000, path: str | None = None,
         **kw) -> dict:
    it = {
        "study": study,
        "title": title if title is not None else "Study %s" % study,
        "summary": summary if summary is not None else "Summary %s." % study,
        "word_count": word_count,
    }
    if tags is not None:
        it["tags"] = tags
    if path is not None:
        it["path"] = path
    it.update(kw)
    return it


def spec(n: int = 3, **kw) -> dict:
    s = {
        "schema": cli.SCHEMA,
        "title": "Reading index",
        "items": [item("S%d" % i) for i in range(n)],
    }
    s.update(kw)
    return s


def html_of(n: int = 3) -> str:
    return cli.render(spec(n))[0]


def _first_field(field, value):
    def f(s):
        s["items"][0][field] = value
    return f


# --- law pins -----------------------------------------------------------------


def test_schema_law():
    s = spec(1)
    s["schema"] = "l3-portfolio/other/v1"
    with pytest.raises(cli.Fail) as ei:
        cli.render(s)
    assert ei.value.kind == "bad-schema"
    with pytest.raises(cli.Fail) as ei:
        cli.render(["not", "a", "dict"])
    assert ei.value.kind == "not-object"


def test_title_and_override_law():
    s = spec(1)
    del s["title"]
    with pytest.raises(cli.Fail) as ei:
        cli.render(s)
    assert ei.value.kind == "bad-title"
    out, payload = cli.render(spec(1), title_override="  Custom Index  ")
    assert "<h1>Custom Index</h1>" in out
    assert payload["title"] == "Custom Index"


def test_subtitle_optional_law():
    out = html_of(1)
    assert '<p class="rg-sub">' not in out
    s = spec(1, subtitle="  spaced.com  ")
    out2 = cli.render(s)[0]
    assert '<p class="rg-sub">spaced.com</p>' in out2
    s3 = spec(1, subtitle="   ")
    assert '<p class="rg-sub">' not in cli.render(s3)[0]


def test_wpm_law():
    assert "total reading time 15 min @ 238 wpm" in html_of(3)  # 3 x ceil(1000/238)=5
    s = spec(1, wpm=100)
    s["items"][0]["word_count"] = 2100
    out, payload = cli.render(s)
    assert payload["wpm"] == 100.0
    assert "21 min read" in out  # ceil(2100/100)
    assert "total reading time 21 min @ 100 wpm" in out
    for bad in (0, True, "x", float("inf"), -5):
        sb = spec(1, wpm=bad)
        with pytest.raises(cli.Fail) as ei:
            cli.render(sb)
        assert ei.value.kind == "bad-wpm"


def test_item_count_law():
    for n, ok in ((0, False), (1, True), (24, True), (25, False)):
        s = spec(n)
        if ok:
            assert cli.render(s)[0].count('<article class="rg-card">') == n
        else:
            with pytest.raises(cli.Fail) as ei:
                cli.render(s)
            assert ei.value.kind == "bad-item-count"
    s = spec(1, items="x")
    with pytest.raises(cli.Fail) as ei:
        cli.render(s)
    assert ei.value.kind == "items-not-list"


def test_grouping_first_appearance_law():
    s = spec(3, items=[item("B1", tags=["b"]), item("A1", tags=["a"]),
                       item("B2", tags=["b"])])
    out = cli.render(s)[0]
    assert out.index('id="grp-b"') < out.index('id="grp-a"')  # first appearance
    assert out.index("B1") < out.index("B2")                   # input order in group
    _, payload = cli.render(s)
    assert payload["groups"] == 2


def test_general_group_law():
    s = spec(2, items=[item("T1", tags=["z"]), item("T2")])
    out, payload = cli.render(s)
    assert payload["groups"] == 2
    assert ">General</a>" in out            # nav entry
    assert "<h2>General</h2>" in out        # section heading
    assert 'id="grp-general"' in out


def test_slug_law():
    s = spec(2, items=[item("M1", tags=["Multi Modal"]), item("m2", tags=["multi-modal"])])
    out = cli.render(s)[0]
    assert 'id="grp-multi-modal"' in out
    assert 'id="grp-multi-modal-2"' in out  # collision suffix, first-wins


def test_nav_law():
    s = spec(2, items=[item("N1", tags=["alpha"]), item("N2", tags=["alpha"])])
    out, payload = cli.render(s)
    assert '<nav class="rg-nav" aria-label="Study groups">' in out
    assert '<h2 id="rg-contents">Contents</h2>' in out
    assert '<li><a href="#grp-alpha">alpha</a> (2 &middot; 10 min)</li>' in out
    import re
    hrefs = set(re.findall(r'href="#(grp-[a-z0-9-]+)"', out))
    ids = set(re.findall(r'id="(grp-[a-z0-9-]+)"', out))
    assert hrefs and hrefs <= ids  # every nav anchor resolves


def test_reading_time_law():
    assert cli.minutes_for(2100, 238) == 9
    assert cli.minutes_for(100, 238) == 1   # minimum 1
    assert cli.minutes_for(238, 238) == 1
    assert cli.minutes_for(239, 238) == 2
    assert cli.minutes_for(476, 238) == 2
    out = html_of(1)
    assert '<span class="rg-min">5 min read</span>' in out  # ceil(1000/238)


def test_card_structure_law():
    s = spec(2, items=[item("C1", tags=["multimodal", "video-qa"],
                            path="case-studies/c1.md"),
                       item("C2")])
    out = cli.render(s)[0]
    assert out.count('<article class="rg-card">') == 2
    assert '<h3><a href="case-studies/c1.md">Study C1</a></h3>' in out
    assert "<h3>Study C2</h3>" in out and "<h3><a" not in out.split("Study C1")[1]
    assert '<span class="rg-chip">multimodal</span>' in out
    assert '<span class="rg-chip">video-qa</span>' in out
    assert '<code class="rg-id">C1</code>' in out


def test_heading_hierarchy_law():
    s = spec(3, items=[item("H1x", tags=["g1"]), item("H2x", tags=["g1"]),
                       item("H3x")])
    out = cli.render(s)[0]
    assert out.count("<h1>") == 1
    assert out.count('<h2 id="rg-contents">') == 1   # nav Contents
    assert out.count("<h2>") == 2                    # one per group section
    assert out.count("<h3>") == 3           # one per card
    assert "<h4" not in out


def test_escape_law():
    s = spec(1, items=[item("E1", title="A<b>&c", summary="d>e&f",
                            tags=["ta&b"], path="p<a>q.md")])
    out = cli.render(s)[0]
    assert "<h3>Study E1</h3>" not in out
    assert "A&lt;b&gt;&amp;c" in out
    assert "d&gt;e&amp;f" in out
    assert 'ta&amp;b' in out
    assert 'href="p&lt;a&gt;q.md"' in out


def test_palette_law():
    out = html_of(1)
    for hexv in (cli.C_BG, cli.C_CARD, cli.C_TEXT, cli.C_MUTED, cli.C_DIM,
                 cli.C_OBSIDIAN, cli.C_PASS, cli.C_WARN):
        assert hexv in out


def test_no_cdn_law():
    out = html_of(2)
    for frag in ("<script", "<link", "<img", "@import", "url(http"):
        assert frag not in out


def test_no_js_law():
    out = html_of(1)
    assert "<script" not in out
    assert "onclick" not in out
    assert " onload" not in out


def test_print_law():
    out = html_of(1)
    assert "@media print" in out
    assert "print-color-adjust:exact" in out


def test_a11y_law():
    out = html_of(1)
    assert '<html lang="en">' in out
    assert '<meta name="viewport"' in out
    assert '<meta charset="utf-8">' in out
    assert 'aria-label="Study groups"' in out


def test_determinism_law():
    a, pa = cli.render(spec(3))
    b, pb = cli.render(spec(3))
    assert a == b and pa == pb


def test_payload_law():
    s = spec(2, items=[item("P1", tags=["g"]), item("P2", tags=["g"])])
    out, payload = cli.render(s)
    assert payload["schema"] == cli.SCHEMA
    assert payload["title"] == "Reading index"
    assert payload["studies"] == 2
    assert payload["groups"] == 1
    assert payload["total_minutes"] == 10   # 2 x ceil(1000/238)=5
    assert payload["wpm"] == 238.0
    assert payload["bytes"] == len(out.encode("utf-8"))


def test_cli_rc_law(tmp_path):
    p = tmp_path / "index.json"
    p.write_text(json.dumps(spec(2)))
    tool = str(REPO / "tools" / "reading_index_grid_html.py")
    r0 = subprocess.run([sys.executable, tool, str(p)],
                        capture_output=True, text=True)
    assert r0.returncode == 0 and "<!doctype html>" in r0.stdout
    rj = subprocess.run([sys.executable, tool, str(p), "--json"],
                        capture_output=True, text=True)
    assert rj.returncode == 0
    pl = json.loads(rj.stdout)
    assert pl["schema"] == cli.SCHEMA and pl["studies"] == 2
    bad = tmp_path / "bad.json"
    bad.write_text("not json {")
    r2 = subprocess.run([sys.executable, tool, str(bad)],
                        capture_output=True, text=True)
    assert r2.returncode == 2 and "bad-spec-json" in r2.stderr
    r3 = subprocess.run([sys.executable, tool], capture_output=True, text=True)
    assert r3.returncode == 2 and "usage" in r3.stderr
    mc = tmp_path / "mc.json"
    mc.write_text(json.dumps(spec(0)))
    r4 = subprocess.run([sys.executable, tool, str(mc)],
                        capture_output=True, text=True)
    assert r4.returncode == 2 and "bad-item-count" in r4.stderr
    rt = subprocess.run([sys.executable, tool, str(p), "--title", "T"],
                        capture_output=True, text=True)
    assert rt.returncode == 0 and "<h1>T</h1>" in rt.stdout


def test_out_atomic_law(tmp_path):
    p = tmp_path / "index.json"
    p.write_text(json.dumps(spec(2)))
    dest = tmp_path / "sub" / "dir" / "index.html"
    tool = str(REPO / "tools" / "reading_index_grid_html.py")
    r = subprocess.run([sys.executable, tool, str(p), "--out", str(dest)],
                       capture_output=True, text=True)
    assert r.returncode == 0
    assert dest.exists()
    assert dest.read_text() == r.stdout          # byte parity
    assert not (tmp_path / "sub" / "dir" / "index.html.tmp").exists()


def test_example_render_law():
    ex = REPO / "tools" / "reading_index_grid_example.json"
    out, payload = cli.render(json.loads(ex.read_text()))
    assert payload["studies"] == 6
    assert payload["groups"] == 5     # multimodal x2 + inference + judges + safety + General
    assert payload["total_minutes"] == 43  # 9+7+7+6+6+8 @ 238 wpm
    assert "9 min read" in out        # 2100-word decoy roster study
    assert "<h2>General</h2>" in out  # tagless golden-set-construction
    assert "<script" not in out


def test_example_dogfood_law():
    dog = REPO / "runs" / "reading-index-grid" / "index.html"
    if not dog.exists():
        pytest.skip("dogfood render not produced yet")
    ex = REPO / "tools" / "reading_index_grid_example.json"
    out, _ = cli.render(json.loads(ex.read_text()))
    assert dog.read_text() == out  # byte-identical drift pin


# --- parametrized fail-closed kinds (14) --------------------------------------


def _mut(kind: str, mutate) -> dict:
    s = spec(1)
    mutate(s)
    return s


KIND_CASES = [
    ("bad-schema", lambda s: s.update(schema="l3-portfolio/other/v1")),
    ("bad-title", lambda s: s.pop("title")),
    ("bad-subtitle", lambda s: s.update(subtitle=5)),
    ("bad-wpm", lambda s: s.update(wpm=0)),
    ("items-not-list", lambda s: s.update(items="x")),
    ("bad-item-count", lambda s: s.update(items=[])),
    ("bad-item-entry", lambda s: s.update(items=["nope"])),
    ("bad-study", _first_field("study", "   ")),
    ("bad-item-title", _first_field("title", "")),
    ("bad-summary", _first_field("summary", None)),
    ("bad-word-count", _first_field("word_count", True)),
    ("bad-tags", _first_field("tags", "x")),
    ("bad-tag", _first_field("tags", ["a", ""])),
    ("bad-path", _first_field("path", 5)),
]


@pytest.mark.parametrize("kind,mutate", KIND_CASES, ids=[k for k, _ in KIND_CASES])
def test_fail_closed_kinds(kind, mutate):
    with pytest.raises(cli.Fail) as ei:
        cli.render(_mut(kind, mutate))
    assert ei.value.kind == kind
