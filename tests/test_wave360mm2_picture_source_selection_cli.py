"""W360 mm2 — tests for picture_source_selection_cli (<picture> branch algebra).

Offline, tmp_path fixtures only, byte-deterministic JSON assertions.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
CLI = SCRIPTS / "picture_source_selection_cli.py"
sys.path.insert(0, str(SCRIPTS))

import picture_source_selection_cli as pss  # noqa: E402


def run(*argv) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *argv],
                          capture_output=True, text=True)


def doc(root: Path, *extra) -> dict:
    r = run("--root", str(root), "--json", *extra)
    assert r.returncode in (0, 1), r.stderr
    return json.loads(r.stdout)


def laws(d: dict):
    return sorted((f["law"], f["where"].rsplit(":", 1)[1])
                  for f in d["findings"])


def page(tmp_path: Path, name: str, body: str) -> Path:
    (tmp_path / name).write_text(
        f"<html><body>{body}</body></html>", encoding="utf-8")
    return tmp_path


# ------------------------------------------------------------ media algebra

def test_min_width_open_end():
    assert pss.parse_media("(min-width: 600px)") == (600.0, pss.INF)


def test_max_width_becomes_half_open():
    assert pss.parse_media("(max-width: 999px)") == (0.0, 1000.0)


def test_closed_pair_interval():
    assert pss.parse_media("(min-width: 600) and (max-width: 899)") \
        == (600.0, 900.0)


def test_bare_number_is_px():
    assert pss.parse_media("(width: 800)") == (800.0, 801.0)


def test_width_ge_and_le():
    assert pss.parse_media("(width >= 500) and (width <= 900)") \
        == (500.0, 901.0)


def test_empty_media_full_range():
    assert pss.parse_media("") == (0.0, pss.INF)
    assert pss.parse_media("   ") == (0.0, pss.INF)


def test_only_screen_prefix_ok():
    assert pss.parse_media("only screen and (min-width: 700px)") \
        == (700.0, pss.INF)


def test_orientation_is_unknown():
    assert pss.parse_media("(orientation: landscape)") is None


def test_aspect_is_unknown():
    assert pss.parse_media("(min-aspect-ratio: 16/9)") is None


def test_em_rem_percent_unknown():
    assert pss.parse_media("(min-width: 40em)") is None
    assert pss.parse_media("(max-width: 60rem)") is None
    assert pss.parse_media("(min-width: 50%)") is None


def test_not_query_unknown():
    assert pss.parse_media("not all and (min-width: 600px)") is None


def test_prefers_scheme_unknown():
    assert pss.parse_media("(prefers-color-scheme: dark)") is None


def test_disjoint_union_unknown():
    assert pss.parse_media("(max-width: 300px), (min-width: 900px)") is None


def test_comma_union_tileable_parsed():
    # two queries that touch merge into one interval
    assert pss.parse_media("(min-width: 300px) and (max-width: 599px), "
                           "(min-width: 600px)") == (300.0, pss.INF)


def test_touching_tile_no_gap():
    a = pss.parse_media("(max-width: 599px)")
    b = pss.parse_media("(min-width: 600px)")
    assert pss._covers(pss._merge([a, b]), 0.0, pss.INF)


def test_gap_at_boundary():
    a = pss.parse_media("(max-width: 500px)")
    b = pss.parse_media("(min-width: 700px)")
    assert pss._gaps(pss._merge([a, b])) == [(501.0, 700.0)]


def test_covers_subset_and_straddle():
    pairs = pss._merge([(0.0, 1000.0), (1200.0, pss.INF)])
    assert pss._covers(pairs, 800.0, 1000.0)
    assert not pss._covers(pairs, 800.0, 1200.0)


def test_unmodelled_bare_word_unknown():
    assert pss.parse_media("(min-zoom: 3)") is None


def test_media_and_nonsense_unknown():
    assert pss.parse_media("(min-width: 600px) or (hover)") is None


# --------------------------------------------------------------------- P1

def test_p1_ordering_flip(tmp_path):
    page(tmp_path, "dead.html", """
<picture>
  <source media="(min-width: 600px)" srcset="a-600.jpg 600w, a-1200.jpg 1200w">
  <source media="(min-width: 800px)" srcset="b-800.jpg 800w, b-1600.jpg 1600w">
  <img src="x.jpg" alt="x">
</picture>""")
    d = doc(tmp_path)
    assert laws(d) == [("P1", "4"), ("P3", "5")]
    p1 = [f for f in d["findings"] if f["law"] == "P1"][0]
    assert p1["severity"] == "error"
    assert p1["detail"]["covered_by"] == ">=600px"


def test_p1_clean_when_widest_first(tmp_path):
    page(tmp_path, "ok.html", """
<picture>
  <source media="(min-width: 800px)" srcset="a-800.jpg 800w, a-1600.jpg 1600w">
  <source media="(min-width: 600px)" srcset="b-600.jpg 600w, b-1200.jpg 1200w">
  <img srcset="x-400.jpg 400w, x-800.jpg 800w" src="x-400.jpg" alt="x">
</picture>""")
    d = doc(tmp_path)
    assert d["findings"] == []
    assert d["totals"] == {"errors": 0, "advisories": 0}


def test_p1_touching_boundaries_live(tmp_path):
    page(tmp_path, "tile.html", """
<picture>
  <source media="(max-width: 599px)" srcset="s.jpg 400w, s2.jpg 800w">
  <source media="(min-width: 600px)" srcset="l.jpg 800w, l2.jpg 1600w">
  <img srcset="n-600.jpg 600w" src="n.jpg" alt="n">
</picture>""")
    d = doc(tmp_path)
    assert d["census"]["branches_dead"] == 0
    assert laws(d) == [("P2", "5"), ("P5", "3")]


def test_p1_typed_source_never_dead(tmp_path):
    page(tmp_path, "type.html", """
<picture>
  <source media="(min-width: 600px)" srcset="a.jpg 600w, a2.jpg 1200w">
  <source type="image/avif" media="(min-width: 800px)" srcset="b.avif 800w">
  <img srcset="f-600.jpg 600w, f-1200.jpg 1200w" src="f.jpg" alt="f">
</picture>""")
    d = doc(tmp_path)
    assert [f["law"] for f in d["findings"]] == []
    assert d["census"]["sources_typed"] == 1


def test_p1_unknown_media_never_convicts(tmp_path):
    page(tmp_path, "em.html", """
<picture>
  <source media="(min-width: 600px)" srcset="a.jpg 600w, a2.jpg 1200w">
  <source media="(min-width: 50em)" srcset="b.jpg 800w">
  <img srcset="f-600.jpg 600w, f-1200.jpg 1200w" src="f.jpg" alt="f">
</picture>""")
    d = doc(tmp_path)
    assert d["findings"] == []
    assert d["census"]["sources_media_unknown"] == 1


def test_p1_full_cover_by_earlier(tmp_path):
    page(tmp_path, "cover.html", """
<picture>
  <source media="(max-width: 999px)" srcset="s.jpg 600w, s2.jpg 1200w">
  <source media="(min-width: 1000px)" srcset="l.jpg 1200w, l2.jpg 2400w">
  <source media="(min-width: 600px) and (max-width: 800px)" srcset="dup.jpg 800w, dup2.jpg 1600w">
  <img srcset="f-600.jpg 600w, f-1200.jpg 1200w" src="f.jpg" alt="f">
</picture>""")
    d = doc(tmp_path)
    assert laws(d) == [("P1", "5"), ("P2", "6"), ("P5", "3")]


# --------------------------------------------------------------------- P2

def test_p2_unconditional_source(tmp_path):
    page(tmp_path, "p2.html", """
<picture>
  <source srcset="a.jpg 600w, a2.jpg 1200w">
  <img src="never.jpg" alt="n">
</picture>""")
    d = doc(tmp_path)
    assert [f["law"] for f in d["findings"]] == ["P2"]
    assert d["totals"]["errors"] == 1


def test_p2_tile_full_range(tmp_path):
    page(tmp_path, "p2b.html", """
<picture>
  <source media="(max-width: 599px)" srcset="s.jpg 600w, s2.jpg 1200w">
  <source media="(min-width: 600px)" srcset="l.jpg 1200w, l2.jpg 2400w">
  <img src="never.jpg" alt="n">
</picture>""")
    assert [f["law"] for f in doc(tmp_path)["findings"]] == ["P2"]


def test_p2_exempt_when_gap(tmp_path):
    page(tmp_path, "p2c.html", """
<picture>
  <source media="(min-width: 1200px)" srcset="l.jpg 1200w, l2.jpg 2400w">
  <img srcset="m-800.jpg 800w, m-1600.jpg 1600w" src="m.jpg" alt="m">
</picture>""")
    assert doc(tmp_path)["findings"] == []


def test_p2_exempt_with_typed(tmp_path):
    page(tmp_path, "p2d.html", """
<picture>
  <source type="image/webp" srcset="a.webp 600w, a2.webp 1200w">
  <img src="fallback.jpg" alt="f">
</picture>""")
    d = doc(tmp_path)
    assert d["findings"] == []  # typed source: P2 exempt, coverage unknown


def test_p2_exempt_unknown_media(tmp_path):
    page(tmp_path, "p2e.html", """
<picture>
  <source media="(orientation: landscape)" srcset="l.jpg 1200w">
  <source media="(min-width: 0px)" srcset="a.jpg 600w, a2.jpg 1200w">
  <img src="maybe.jpg" alt="m">
</picture>""")
    assert doc(tmp_path)["findings"] == []


# ---------------------------------------------------------------- P3/P4/P5

def test_p3_pin(tmp_path):
    page(tmp_path, "p3.html", """
<picture>
  <source media="(min-width: 900px)" srcset="l.jpg 1200w, l2.jpg 2400w">
  <img src="single.jpg" alt="s">
</picture>""")
    d = doc(tmp_path)
    p3 = [f for f in d["findings"] if f["law"] == "P3"]
    assert len(p3) == 1 and p3[0]["severity"] == "advisory"
    assert p3[0]["detail"]["gaps"] == ["<=899px"]


def test_p3_not_when_x_descriptor_srcset(tmp_path):
    page(tmp_path, "p3x.html", """
<picture>
  <source media="(min-width: 900px)" srcset="l.jpg 1200w, l2.jpg 2400w">
  <img srcset="s.jpg 1x, s2.jpg 2x" src="s.jpg" alt="s">
</picture>""")
    assert [f["law"] for f in doc(tmp_path)["findings"]] == []


def test_p4_pin(tmp_path):
    page(tmp_path, "p4.html", """
<picture>
  <source media="(min-width: 700px)" srcset="only.jpg 700w">
  <img srcset="f-600.jpg 600w, f-1200.jpg 1200w" src="f.jpg" alt="f">
</picture>""")
    d = doc(tmp_path)
    p4 = [f for f in d["findings"] if f["law"] == "P4"]
    assert len(p4) == 1
    assert p4[0]["detail"]["max_w"] == 700.0
    # advisory only: rc stays 0
    assert run("--root", str(tmp_path)).returncode == 0


def test_p4_dead_branch_not_double_flagged(tmp_path):
    page(tmp_path, "p4d.html", """
<picture>
  <source media="(min-width: 600px)" srcset="a.jpg 600w, a2.jpg 1200w">
  <source media="(min-width: 800px)" srcset="b.jpg 800w">
  <img srcset="f-600.jpg 600w, f-1200.jpg 1200w" src="f.jpg" alt="f">
</picture>""")
    got = [f["law"] for f in doc(tmp_path)["findings"]]
    assert got == ["P1"]
    assert "P4" not in got and "P5" not in got


def test_p4_skips_dead(tmp_path):
    page(tmp_path, "p4s.html", """
<picture>
  <source media="(min-width: 600px)" srcset="a.jpg 600w, a2.jpg 1200w">
  <source media="(min-width: 800px)" srcset="b.jpg 800w">
  <img src="f.jpg" alt="f">
</picture>""")
    got = [f["law"] for f in doc(tmp_path)["findings"]]
    assert got.count("P4") == 0
    assert "P1" in got


def test_p5_per_branch(tmp_path):
    page(tmp_path, "p5.html", """
<picture>
  <source media="(min-width: 1000px) and (max-width: 1499px)" srcset="m-2000.jpg 2000w, m-1000.jpg 1000w">
  <source media="(min-width: 1500px)" srcset="xl.jpg 3000w, xl2.jpg 6000w">
  <img srcset="f-600.jpg 600w, f-1200.jpg 1200w" src="f.jpg" alt="f">
</picture>""")
    d = doc(tmp_path)
    p5 = [f for f in d["findings"] if f["law"] == "P5"]
    assert len(p5) == 1
    assert p5[0]["detail"]["need"] == 2998  # (1500-1)*2 at dpr cap 2
    # the middle branch tops at 1499*2=2998 > 2000 -> that is the flagged one


def test_p5_dpr_cap_knob(tmp_path):
    page(tmp_path, "p5b.html", """
<picture>
  <source media="(min-width: 1000px) and (max-width: 1499px)" srcset="m-3200.jpg 3200w, m-1000.jpg 1000w">
  <img srcset="f-600.jpg 600w, f-1200.jpg 1200w" src="f.jpg" alt="f">
</picture>""")
    assert [f["law"] for f in doc(tmp_path)["findings"]] == []
    d = doc(tmp_path, "--dpr-cap", "4")
    assert [f["law"] for f in d["findings"]] == ["P5"]


def test_p5_open_end_skipped(tmp_path):
    # min-width-only branch: no finite upper bound -> never P5
    page(tmp_path, "p5c.html", """
<picture>
  <source media="(min-width: 1200px)" srcset="l.jpg 800w, l2.jpg 900w">
  <img srcset="f-600.jpg 600w, f-1200.jpg 1200w" src="f.jpg" alt="f">
</picture>""")
    assert [f["law"] for f in doc(tmp_path)["findings"]] == []


# ------------------------------------------------------------- structure edge

def test_source_outside_picture_ignored(tmp_path):
    page(tmp_path, "vid.html", """
<video><source src="a.mp4" type="video/mp4"></video>
<picture>
  <source media="(min-width: 800px)" srcset="a.jpg 800w, a2.jpg 1600w">
  <img srcset="f-600.jpg 600w, f-1200.jpg 1200w" src="f.jpg" alt="f">
</picture>""")
    d = doc(tmp_path)
    assert d["census"]["sources"] == 1 and d["census"]["pictures"] == 1
    assert d["findings"] == []


def test_no_fallback_img_census(tmp_path):
    page(tmp_path, "nof.html", """
<picture>
  <source media="(min-width: 800px)" srcset="a.jpg 800w, a2.jpg 1600w">
</picture>""")
    d = doc(tmp_path)
    assert d["census"]["no_fallback"] == 1
    assert d["census"]["img_fallbacks"] == 0
    assert [f["law"] for f in d["findings"]] == []


def test_nested_picture_rejected(tmp_path):
    page(tmp_path, "nest.html", "<picture><picture></picture></picture>")
    r = run("--root", str(tmp_path))
    assert r.returncode == 2 and "nested" in r.stderr


def test_self_closing_tags(tmp_path):
    (tmp_path / "sc.html").write_text(
        '<article><picture><source media="(min-width: 600px)" '
        'srcset="a.jpg 600w"/><img src="f.jpg"/></picture></article>',
        encoding="utf-8")
    d = json.loads(run("--root", str(tmp_path), "--json").stdout)
    assert {f["law"] for f in d["findings"]} == {"P3", "P4"}
    assert len(d["findings"]) == 2


def test_multiple_pictures_sort_order(tmp_path):
    page(tmp_path, "two.html", """
<picture>
  <source media="(min-width: 600px)" srcset="a.jpg 600w, a2.jpg 1200w">
  <source media="(min-width: 900px)" srcset="b.jpg 900w, b2.jpg 1800w">
  <img srcset="f-600.jpg 600w, f-1200.jpg 1200w" src="f.jpg" alt="f">
</picture>
<picture>
  <source srcset="c.jpg 600w, c2.jpg 1200w">
  <img src="never.jpg" alt="n">
</picture>""")
    d = doc(tmp_path)
    assert [f["law"] for f in d["findings"]] == ["P1", "P2"]
    where_lines = [int(f["where"].rsplit(":", 1)[1]) for f in d["findings"]]
    assert where_lines == sorted(where_lines)


# -------------------------------------------------------------------- census

def test_census_fields(tmp_path):
    page(tmp_path, "c.html", """
<picture>
  <source media="(min-width: 700px)" srcset="a.jpg 700w">
  <source type="image/avif" media="(orientation: landscape)" srcset="b.avif 800w">
  <img srcset="f-600.jpg 600w" src="f.jpg" alt="f">
</picture>""")
    c = doc(tmp_path)["census"]
    assert c["pictures"] == 1 and c["sources"] == 2
    assert c["sources_typed"] == 1 and c["sources_media_unknown"] == 1
    assert c["img_fallbacks"] == 1 and c["no_fallback"] == 0
    assert c["files"] == 1 and c["dpr_cap"] == 2.0


def test_doc_shape_deterministic(tmp_path):
    page(tmp_path, "k.html", """
<picture>
  <source media="(min-width: 800px)" srcset="a.jpg 800w, a2.jpg 1600w">
  <img srcset="f-600.jpg 600w" src="f.jpg" alt="f">
</picture>""")
    a = run("--root", str(tmp_path), "--json").stdout
    b = run("--root", str(tmp_path), "--json").stdout
    assert a == b
    d = json.loads(a)
    assert d["schema"] == "l3-portfolio/picture-source-selection/v1"
    assert d["tool"] == "picture_source_selection_cli"
    assert set(d) == {"schema", "tool", "version", "inputs", "knobs",
                      "census", "totals", "findings", "sources"}
    assert d["sources"] and all("://" not in s for s in d["sources"])


def test_json_out_bytes(tmp_path):
    page(tmp_path, "j.html", """
<picture>
  <source media="(min-width: 800px)" srcset="a.jpg 800w, a2.jpg 1600w">
  <img srcset="f-600.jpg 600w" src="f.jpg" alt="f">
</picture>""")
    out = tmp_path / "o.json"
    r = run("--root", str(tmp_path), "--json-out", str(out))
    assert r.returncode == 0 and not r.stdout
    assert out.read_bytes() == \
        run("--root", str(tmp_path), "--json").stdout.encode()


def test_md_out(tmp_path):
    page(tmp_path, "m.html", """
<picture>
  <source srcset="a.jpg 600w, a2.jpg 1200w">
  <img src="never.jpg" alt="n">
</picture>""")
    out = tmp_path / "o.md"
    r = run("--root", str(tmp_path), "--md-out", str(out))
    assert r.returncode == 1
    md = out.read_text(encoding="utf-8")
    assert "img_fallback_dead" in md and "P2" in md


# --------------------------------------------------------------------- knobs

def test_bad_dpr_cap(tmp_path):
    r = run("--root", str(tmp_path), "--dpr-cap", "0")
    assert r.returncode == 2 and "dpr-cap" in r.stderr


def test_negative_dpr(tmp_path):
    assert run("--root", str(tmp_path), "--dpr-cap", "-1").returncode == 2


def test_bad_max_findings(tmp_path):
    assert run("--root", str(tmp_path), "--max-findings", "0").returncode == 2


def test_bad_top(tmp_path):
    assert run("--root", str(tmp_path), "--top", "-5").returncode == 2


def test_missing_root(tmp_path):
    r = run("--root", str(tmp_path / "nope"))
    assert r.returncode == 2 and "no such" in r.stderr


def test_vacuous_zero_pictures(tmp_path):
    page(tmp_path, "plain.html", "<img srcset='a.jpg 400w' src='a.jpg'>")
    r = run("--root", str(tmp_path))
    assert r.returncode == 2 and "vacuous" in r.stderr


def test_strict_advisories_rc(tmp_path):
    page(tmp_path, "s.html", """
<picture>
  <source media="(min-width: 700px)" srcset="a.jpg 700w">
  <img srcset="f-600.jpg 600w, f-1200.jpg 1200w" src="f.jpg" alt="f">
</picture>""")
    assert run("--root", str(tmp_path)).returncode == 0
    assert run("--root", str(tmp_path),
               "--strict-advisories").returncode == 1


def test_error_rc(tmp_path):
    page(tmp_path, "e.html", """
<picture>
  <source srcset="a.jpg 600w, a2.jpg 1200w">
  <img src="never.jpg" alt="n">
</picture>""")
    assert run("--root", str(tmp_path)).returncode == 1


def test_exclude_glob(tmp_path):
    page(tmp_path, "keep.html", """
<picture><source srcset="a.jpg 600w, a2.jpg 1200w">
<img src="never.jpg" alt="n"></picture>""")
    page(tmp_path, "skipme.html", """
<picture><source srcset="b.jpg 600w, b2.jpg 1200w">
<img src="never2.jpg" alt="n"></picture>""")
    r = run("--root", str(tmp_path), "--exclude", "*skip*", "--json")
    d = json.loads(r.stdout)
    assert d["census"]["pictures"] == 1
    assert d["inputs"] == [str(tmp_path / "keep.html")]


def test_max_findings_truncates(tmp_path):
    page(tmp_path, "t.html", """
<picture>
  <source srcset="a.jpg 600w"><img src="n1.jpg" alt="a">
</picture>
<picture>
  <source srcset="b.jpg 600w"><img src="n2.jpg" alt="b">
</picture>""")
    d = doc(tmp_path, "--max-findings", "2")
    assert len(d["findings"]) == 2
    assert d["totals"]["truncated"] is True
    assert d["totals"]["errors"] == 2


def test_duplicate_roots_dedup(tmp_path):
    page(tmp_path, "d.html", """
<picture><source srcset="a.jpg 600w, a2.jpg 1200w">
<img srcset="f-600.jpg 600w" src="f.jpg" alt="n"></picture>""")
    d = doc(tmp_path, "--root", str(tmp_path))
    assert d["census"]["pictures"] == 1


def test_html_file_as_root(tmp_path):
    page(tmp_path, "direct.html", """
<picture><source srcset="a.jpg 600w, a2.jpg 1200w">
<img src="never.jpg" alt="n"></picture>""")
    r = run("--root", str(tmp_path / "direct.html"), "--json")
    assert json.loads(r.stdout)["totals"]["errors"] == 1


# ------------------------------------------------------------------ boundary

def test_protected_arg_rc3():
    r = run("--root", "/home/jonathon/ZWork/site")
    assert r.returncode == 3 and "protected" in r.stderr


def test_lan_arg_rc3():
    r = run("--root", "site/192.168.1.20/index.html")
    assert r.returncode == 3 and "LAN" in r.stderr


def test_banned_arg_rc3():
    r = run("--root", "erotic-site")
    assert r.returncode == 3 and "banned" in r.stderr


def test_banned_page_rc3(tmp_path):
    (tmp_path / "b.html").write_text(
        "<picture><img src='x.jpg'></picture>"
        "<p>the word here is porn and it aborts</p>", encoding="utf-8")
    r = run("--root", str(tmp_path))
    assert r.returncode == 3
    out = tmp_path / "never.json"
    r2 = run("--root", str(tmp_path), "--json-out", str(out))
    assert r2.returncode == 3 and not out.exists()


def test_banned_only_in_comment_ok(tmp_path):
    (tmp_path / "c.html").write_text(
        "<!-- note: nudity was flagged upstream -->\n"
        "<picture><source media='(min-width: 800px)' srcset='a.jpg 800w, "
        "a2.jpg 1600w'><img srcset='f-600.jpg 600w, f-1200.jpg 1200w' "
        "src='f.jpg' alt='f'></picture>", encoding="utf-8")
    r = run("--root", str(tmp_path))
    assert r.returncode == 0


def test_no_lan_in_output(tmp_path):
    page(tmp_path, "n.html", """
<picture><source srcset="a.jpg 600w, a2.jpg 1200w">
<img src="never.jpg" alt="n"></picture>""")
    blob = run("--root", str(tmp_path), "--json").stdout
    assert not pss._LAN_RE.search(blob)
