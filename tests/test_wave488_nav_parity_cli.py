"""W488 offline pins for nav_parity_cli.py — chrome link parity across pages."""
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "scripts" / "nav_parity_cli.py"


def load():
    spec = importlib.util.spec_from_file_location("npv_w488", CLI)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["npv_w488"] = mod
    spec.loader.exec_module(mod)
    return mod


MOD = load()


# ----------------------------------------------------------------- fixtures

def page(nav="", foot="", body="<p>content</p>") -> str:
    return ("<!doctype html><html><head><title>t</title></head><body>"
            f"{nav}{body}{foot}</body></html>")


def build(tmp: Path, pages: dict) -> Path:
    site = tmp / "site"
    site.mkdir(parents=True, exist_ok=True)
    for name, html in pages.items():
        p = site / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
    return site


def laws(rep, law=None):
    return sorted(f["law"] for f in rep["findings"] if law is None or f["law"] == law)


def run(tmp: Path, *extra: str):
    return subprocess.run([sys.executable, str(CLI), "--base", str(tmp), *extra],
                          capture_output=True, text=True)


# ------------------------------------------------------------- normalization

def test_norm_label_collapses_and_casefold():
    assert MOD.norm_label("  OSS   Tools ") == "oss tools"
    assert MOD.norm_label("Videos") == MOD.norm_label("VIDEOS")


def test_dest_key_keeps_case_and_slash():
    assert MOD.dest_key("Videos.html") == "Videos.html"
    assert MOD.dest_key("videos.html") != MOD.dest_key("Videos.html")
    assert MOD.dest_key("/x.html") != MOD.dest_key("x.html")
    assert MOD.dest_key("v.html?qs=1#z") == "v.html?qs=1#z"
    assert MOD.dest_key("  v.html  ") == "v.html"


def test_dest_key_skips_external_util_fragment():
    for h in ("https://x.com/a", "//cdn/x.js", "mailto:a@b.c", "tel:+1", "data:,x",
              "javascript:void(0)", "#anchor", "", "   "):
        assert MOD.dest_key(h) is None, h


# ------------------------------------------------------------ resolve_key

def test_resolve_key_collapses_depth_aliases():
    r = MOD.resolve_key
    assert r("../audit.html", "case-studies") == "audit.html"
    assert r("audit.html", "") == "audit.html"
    assert r("/audit.html", "case-studies/deep") == "audit.html"
    assert r("sub/x.html", "case-studies") == "case-studies/sub/x.html"
    assert r("../../x.html", "a/b") == "x.html"       # clamps at root
    assert r("x.html?a=1#z", "") == "x.html?a=1#z"   # verbatim otherwise
    assert r("#frag", "") is None and r("https://x", "") is None


def test_resolve_key_fold_flags():
    r = MOD.resolve_key
    assert r("p.html?case=cs27", "", fold_query=True) == "p.html"
    assert r("p.html#cs21", "", fold_fragment=True) == "p.html"
    assert r("p.html?c=1#f", "", True, True) == "p.html"
    assert r("p.html?c=1", "") == "p.html?c=1"        # off by default


# ---------------------------------------------------------- region capture

def test_top_region_is_before_main():
    html = page(nav='<nav><a href="v.html">Videos</a></nav>',
                body='<main><a href="v.html">Videos</a></main>')
    reg = MOD.extract_regions(html)
    assert [x["dest"] for x in reg["top"]] == ["v.html"]
    assert reg["foot"] == []


def test_footer_tag_and_token_classes():
    html = page(foot='<footer><a href="c.html">Contact</a></footer>'
                     '<div class="site-footer"><a href="r.html">Rankings</a></div>')
    reg = MOD.extract_regions(html)
    assert {x["dest"] for x in reg["foot"]} == {"c.html", "r.html"}


def test_footnote_class_is_not_footer():
    html = page(foot='<div class="footnote"><a href="n.html">Note source</a></div>')
    assert MOD.extract_regions(html)["foot"] == []


def test_nav_with_footer_class_is_foot():
    html = page(body='<main></main>', foot='<nav class="foot-nav">'
                                           '<a href="m.html">More</a></nav>')
    reg = MOD.extract_regions(html)
    assert [x["dest"] for x in reg["foot"]] == ["m.html"]
    assert reg["top"] == []


def test_nav_inside_footer_wins_foot():
    html = page(foot='<footer><nav><a href="x.html">X</a></nav></footer>')
    assert MOD.extract_regions(html)["foot"][0]["dest"] == "x.html"


def test_aria_label_beats_text():
    html = page(nav='<nav><a href="v.html" aria-label="Video hub">Watch</a></nav>')
    assert MOD.extract_regions(html)["top"][0]["label"] == "video hub"


def test_title_used_when_no_aria():
    html = page(nav='<nav><a href="v.html" title="Archive">Watch</a></nav>')
    assert MOD.extract_regions(html)["top"][0]["label"] == "archive"


def test_fragment_and_external_counted_not_joined():
    html = page(nav='<nav><a href="#top">Top</a><a href="https://x.io">Ext</a>'
                    '<a href="v.html">Videos</a></nav>')
    reg = MOD.extract_regions(html)
    assert [x["dest"] for x in reg["top"]] == ["v.html"]
    assert reg["fragment_links"] == 1 and reg["external_skipped"] == 1


def test_malformed_nav_a_overlap_still_top():
    html = page(nav='<nav><a href="v.html">Videos</nav>')
    assert MOD.extract_regions(html)["top"][0]["dest"] == "v.html"


def test_unclosed_a_at_eof_still_recorded():
    html = page(nav='<nav><a href="v.html">Videos</nav></body>')
    assert MOD.extract_regions(html)["top"][0]["dest"] == "v.html"


def test_label_less_comparable_link_censused():
    html = page(nav='<nav><a href="i.svg"><img src="i.svg"></a></nav>')
    reg = MOD.extract_regions(html)
    assert reg["top"] == [] and reg["label_less"] == 1


def test_nested_chrome_inner_close_keeps_outer_frame():
    html = page(nav='<nav><div class="sub"><nav><a href="x.html">X</a></nav>'
                    '<a href="y.html">Y</a></nav>')
    assert {x["dest"] for x in MOD.extract_regions(html)["top"]} == {"x.html", "y.html"}


# ---------------------------------------------------------------- P1 / P2

def test_P1_label_two_destinations_error():
    pages = {
        "a.html": page(foot='<footer><a href="videos.html">Videos</a></footer>'),
        "b.html": page(foot='<footer><a href="video.html">Videos</a></footer>'),
    }
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, pages)
        rep = MOD.audit(["site"], t, 0.5, [])
        assert laws(rep, "P1") == ["P1"]
        f = rep["findings"][0]
        assert f["severity"] == "error" and f["region"] == "foot"
        assert set(f["destinations"]) == {"videos.html", "video.html"}


def test_P1_single_page_two_entries_is_not_a_conflict():
    # same label twice on ONE page = two menu entries; P1 needs >= 2 pages
    pages = {
        "p.html": page(foot='<footer><a href="a.html">A</a>'
                            '<a href="b.html">A</a></footer>'),
        "q.html": page(foot='<footer><a href="a.html">A</a></footer>'),
    }
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, pages)
        rep = MOD.audit(["site"], t, 0.5, [])
        assert laws(rep, "P1") == []
        assert rep["summary"]["census"]["ambiguous_labels"] >= 1


def test_P1_depth_alias_is_not_a_conflict():
    pages = {
        "a.html": page(foot='<footer><a href="videos.html">Videos</a></footer>'),
        "sub/b.html": page(foot='<footer><a href="../videos.html">Videos</a></footer>'),
    }
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, pages)
        rep = MOD.audit(["site"], t, 0.5, [])
        assert laws(rep, "P1") == []
        # a TRUE typo still fires across the same shape
        build(t, {"a.html": pages["a.html"],
                  "sub/b.html": page(
                      foot='<footer><a href="video.html">Videos</a></footer>')})
        rep2 = MOD.audit(["site"], t, 0.5, [])
        assert laws(rep2, "P1") == ["P1"]


def test_fold_query_mutes_deep_link_drift():
    pages = {
        "a.html": page(nav='<nav><a href="p.html">Playground</a></nav>'),
        "b.html": page(nav='<nav><a href="p.html?case=cs27">Playground</a></nav>'),
    }
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, pages)
        assert laws(MOD.audit(["site"], t, 0.5, []), "P1") == ["P1"]
        assert laws(MOD.audit(["site"], t, 0.5, [], fold_query=True), "P1") == []


def test_P2_same_dest_two_labels():
    pages = {
        "a.html": page(foot='<footer><a href="videos.html">Videos</a></footer>'),
        "b.html": page(foot='<footer><a href="videos.html">Video Hub</a></footer>'),
    }
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, pages)
        rep = MOD.audit(["site"], t, 0.5, [])
        got = [f for f in rep["findings"] if f["law"] == "P2"]
        assert len(got) == 1 and got[0]["labels"] == ["video hub", "videos"]


# ------------------------------------------------------------------- P3

def chrome(labels, region="top") -> str:
    links = "".join(f'<a href="{l.lower().replace(" ", "-")}.html">{l}</a>'
                    for l in labels)
    if region == "top":
        return page(nav=f"<nav>{links}</nav>")
    return page(body="<main></main>", foot=f"<footer>{links}</footer>")


def test_P3_canonical_membership_drift():
    pages = {
        "a.html": chrome(["Work", "Videos", "Contact"]),
        "b.html": chrome(["Work", "Videos", "Contact"]),
        "c.html": chrome(["Work", "Videos"]),   # missing Contact
    }
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, pages)
        rep = MOD.audit(["site"], t, 0.66, [])
        got = [f for f in rep["findings"] if f["law"] == "P3"]
        assert len(got) == 1 and got[0]["page"] == "site/c.html"
        assert got[0]["label"] == "contact"


def test_P3_coverage_threshold_configurable():
    pages = {
        "a.html": chrome(["Work", "Videos", "Contact"]),
        "b.html": chrome(["Work", "Videos", "Contact"]),
        "c.html": chrome(["Work", "Videos"]),
    }
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, pages)
        rep = MOD.audit(["site"], t, 0.5, [])   # contact 2/3 canonical -> drift prints
        assert len([f for f in rep["findings"] if f["law"] == "P3"]) == 1
        rep2 = MOD.audit(["site"], t, 1.0, [])  # nothing canonical at 100%
        assert laws(rep2, "P3") == []


def test_P3_extras_are_never_findings():
    pages = {
        "a.html": chrome(["Work", "Videos"]),
        "b.html": chrome(["Work", "Videos"]),
        "hub.html": chrome(["Work", "Videos", "Extra Local"]),
    }
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, pages)
        rep = MOD.audit(["site"], t, 0.5, [])
        assert laws(rep, "P3") == []


# ------------------------------------------------------------------- P4

def test_P4_order_divergence():
    pages = {
        "a.html": chrome(["Work", "Videos", "Contact"]),
        "b.html": chrome(["Work", "Videos", "Contact"]),
        "c.html": chrome(["Contact", "Work", "Videos"]),  # swapped vs ref
    }
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, pages)
        rep = MOD.audit(["site"], t, 0.66, [])
        got = [f for f in rep["findings"] if f["law"] == "P4"]
        assert len(got) == 1 and got[0]["page"] == "site/c.html"
        assert got[0]["swapped"] == ["contact", "work"]


def test_P4_reference_is_most_canonical_page():
    pages = {
        "z.html": chrome(["Videos", "Contact", "Work"]),
        "a.html": chrome(["Videos", "Contact", "Work"]),
        "b.html": chrome(["Videos", "Contact"]),  # prefix order of ref -> clean
    }
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, pages)
        rep = MOD.audit(["site"], t, 0.5, [])
        assert laws(rep, "P4") == []


def test_P4_subset_without_inversion_passes():
    pages = {
        "a.html": chrome(["One", "Two", "Three"]),
        "b.html": chrome(["One", "Two", "Three"]),
        "c.html": chrome(["Two", "Three"]),
    }
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, pages)
        rep = MOD.audit(["site"], t, 0.6, [])
        assert laws(rep, "P4") == []


# ------------------------------------------------------------------- P5

def test_P5_absent_regions_advisory_only():
    pages = {
        "bare.html": page(),          # no nav, no footer
        "nav.html": chrome(["Work"]),  # top only
    }
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, pages)
        rep = MOD.audit(["site"], t, 0.5, [])
        p5 = [f for f in rep["findings"] if f["law"] == "P5"]
        assert all(f["severity"] == "advisory" for f in p5)
        assert {f["region"] for f in p5} == {"top", "foot"}
        assert rep["summary"]["errors"] == 0


# ------------------------------------------------------------ allow/census

def test_allow_regex_suppresses():
    pages = {
        "a.html": page(foot='<footer><a href="videos.html">Videos</a></footer>'),
        "b.html": page(foot='<footer><a href="video.html">Videos</a></footer>'),
    }
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, pages)
        assert laws(MOD.audit(["site"], t, 0.5, []), "P1") == ["P1"]
        assert laws(MOD.audit(["site"], t, 0.5, [re.compile(r"videos\.html")]),
                    "P1") == []


def test_census_counts():
    pages = {
        "a.html": page(nav='<nav><a href="#x">Jump</a><a href="https://x.io">Ext</a>'
                           '<a href="v.html">V</a></nav>',
                       foot='<footer><a href="m.html">M</a></footer>'),
    }
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, pages)
        rep = MOD.audit(["site"], t, 0.5, [])
        s = rep["summary"]
        assert rep["schema"] == "l3-portfolio/nav-parity/v1"
        assert s["census"]["fragment_links"] == 1
        assert s["census"]["external_skipped"] == 1
        assert s["top_links"] == 1 and s["footer_links"] == 1


# ------------------------------------------------------------ determinism

def test_deterministic_output():
    pages = {
        "a.html": chrome(["Work", "Videos", "Contact"]),
        "b.html": chrome(["Videos", "Work", "Contact"]),
        "c.html": page(foot='<footer><a href="v1.html">Vids</a></footer>'),
    }
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, pages)
        r1 = json.dumps(MOD.audit(["site"], t, 0.5, []), sort_keys=True)
        r2 = json.dumps(MOD.audit(["site"], t, 0.5, []), sort_keys=True)
        assert r1 == r2
        rep = json.loads(r1)
        keys = [(f["law"], str(f.get("page", ""))) for f in rep["findings"]]
        assert keys == sorted(keys)


# --------------------------------------------------------------------- CLI

def test_cli_error_rc_and_writers():
    pages = {
        "a.html": page(foot='<footer><a href="videos.html">Videos</a></footer>'),
        "b.html": page(foot='<footer><a href="video.html">Videos</a></footer>'),
    }
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, pages)
        r = run(t, "--root", "site", "--json-out", str(t / "r.json"),
                "--md-out", str(t / "r.md"))
        assert r.returncode == 1, r.stderr
        rep = json.loads((t / "r.json").read_text())
        assert rep["schema"] == "l3-portfolio/nav-parity/v1"
        assert rep["summary"]["by_law"]["P1"] == 1
        md = (t / "r.md").read_text()
        assert md.startswith("# header/footer nav link parity") and "|P1|" in md


def test_cli_fold_flags_reach_audit():
    pages = {
        "a.html": page(nav='<nav><a href="p.html">Playground</a></nav>'),
        "b.html": page(nav='<nav><a href="p.html?case=cs27">Playground</a></nav>'),
    }
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, pages)
        assert run(t, "--root", "site").returncode == 1
        assert run(t, "--root", "site", "--fold-query").returncode == 0


def test_cli_clean_rc0_and_strict_rc1():
    both = page(nav='<nav><a href="work.html">Work</a></nav>',
                foot='<footer><a href="m.html">Mail</a></footer>')
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"a.html": both, "b.html": both})
        r = run(t, "--root", "site")
        assert r.returncode == 0 and "findings: none" in r.stdout, r.stderr
        # chrome-less pages -> P5 advisories: rc 0, rc 1 under --strict-advisories
        build(t, {"a.html": chrome(["Work"]), "b.html": chrome(["Work"])})
        r2 = run(t, "--root", "site")
        assert r2.returncode == 0 and "P5" in r2.stdout
        r3 = run(t, "--root", "site", "--strict-advisories")
        assert r3.returncode == 1


def test_cli_input_laws():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        assert run(t, "--root", "nope").returncode == 2
        (t / "site").mkdir()
        (t / "site" / "empty.txt").write_text("x")  # dir, zero html
        assert run(t, "--root", "site").returncode == 2
        (t / "site" / "a.html").write_text(page())
        assert run(t, "--root", "site", "--allow", "[").returncode == 2
