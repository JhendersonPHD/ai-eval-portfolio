"""W214 (mm2, 2026-12-26) — hero media <-> preload hint JOIN contract.

Tiny tmp_path trees only (no repo copies, zero network). Pins the join axis
nobody owns: W138/W151 judge EXISTING hints (hint-side), W100 L4 judges
fetchpriority only, W266 is the font join. A hero with NO hint, a poster
preloaded under the wrong destination, a hint outside the srcset, and
hero-keyed duplicate hints are invisible to all four incumbents.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from check_hero_media_preload_hint_cli import main  # noqa: E402


def run(tmp_path, files, *extra, sub="site"):
    site = tmp_path / sub
    site.mkdir(parents=True, exist_ok=True)
    for name, html in files.items():
        p = site / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
    out = tmp_path / (sub + "-out.json")
    rc = main(["--root", str(site), "--json-out", str(out), "--quiet", *extra])
    return rc, json.loads(out.read_text(encoding="utf-8"))


HEAD = "<head><title>t</title></head>"


def test_f1_hero_unprioritized_and_both_pass_paths(tmp_path):
    # page1: bare big first img -> F1. page2: fetchpriority=high -> pass.
    # page3: valid as=image hint in <head> -> pass. page4: first img is
    # loading=lazy (author says below-fold, W100's axis) -> hero skipped.
    rc, d = run(tmp_path, {
        "p1.html": f"{HEAD}<body><img src='media/hero.webp' width='1280' "
                   "height='720' alt='h'></body>",
        "p2.html": f"{HEAD}<body><img src='media/hero.webp' width='1280' "
                   "height='720' fetchpriority='high' alt='h'></body>",
        "p3.html": "<head><link rel='preload' href='media/hero.webp' "
                   "as='image'></head><body><img src='media/hero.webp' "
                   "width='1280' height='720' alt='h'></body>",
        "p4.html": f"{HEAD}<body><img src='media/hero.webp' width='1280' "
                   "height='720' loading='lazy' alt='h'></body>",
    })
    assert rc == 1
    assert d["law_counts"]["F1"] == 1 and d["law_counts"]["F2"] == 0
    assert d["findings"][0]["page"] == "p1.html"
    assert "not prioritized" in d["findings"][0]["detail"]
    assert d["census"]["hero_lazy"] == 1
    assert d["census"]["pages_with_hero"] == 3  # p1,p2,p3 (p4 lazy-skipped)
    # a hint exists but under as=font: F1 still fires (destination mismatch)
    rc2, d2 = run(tmp_path, {
        "p5.html": "<head><link rel='preload' href='media/hero.webp' "
                   "as='font'></head><body><img src='media/hero.webp' "
                   "width='1280' height='720' alt='h'></body>",
    }, sub="site2")
    assert rc2 == 1 and d2["law_counts"]["F1"] == 1
    assert "none declares as=image" in d2["findings"][0]["detail"]


def test_f2_wrong_destination_and_f1_pair_on_poster(tmp_path):
    # video poster preloaded as=video: hint can never match the image fetch
    # (double download), AND the poster is still unprioritized. Both laws.
    rc, d = run(tmp_path, {
        "v.html": "<head><link rel='preload' href='media/p.webp' "
                  "as='video'></head><body><video poster='media/p.webp' "
                  "preload='none' controls width='1280' height='720'>"
                  "<source src='media/c.mp4' type='video/mp4'></video></body>",
    })
    assert rc == 1
    laws = sorted(f["law"] for f in d["findings"])
    assert laws == ["F1", "F2"]
    f2 = [f for f in d["findings"] if f["law"] == "F2"][0]
    assert "as='video'" in f2["detail"]
    assert d["census"]["heroes_poster"] == 1
    # fetchpriority on a <video> tag never rescues the poster (H-b carve)
    rc2, d2 = run(tmp_path, {
        "w.html": f"{HEAD}<body><video poster='media/p.webp' "
                  "fetchpriority='high' controls></video></body>",
    }, sub="site2")
    assert rc2 == 1 and d2["law_counts"]["F1"] == 1


def test_f3_srcset_unmatchable_vs_a2_candidate_match(tmp_path):
    # hint href not among srcset candidates -> F3 finding; href IS a
    # candidate -> A2 advisory only (rc0 unless --strict-advisories). The
    # hint must match the hero's own src key to reach the srcset law at all.
    base = ("<head><link rel='preload' href='{href}' as='image'></head>"
            "<body><img src='{href}' alt='h' width='1280' "
            "height='720' srcset='media/hero-1x.webp 1x, "
            "media/hero-2x.webp 2x'></body>")
    rc, d = run(tmp_path, {"a.html": base.format(href="media/hero-3x.webp")})
    assert rc == 1 and d["law_counts"]["F3"] == 1
    assert "not among the srcset candidates" in d["findings"][0]["detail"]
    rc2, d2 = run(tmp_path, {"b.html": base.format(href="media/hero-2x.webp")},
                  sub="site2")
    assert rc2 == 0 and d2["law_counts"]["F3"] == 0
    assert d2["law_counts"]["A2"] == 1
    rc3, _ = run(tmp_path, {"b.html": base.format(href="media/hero-2x.webp")},
                 "--strict-advisories", sub="site3")
    assert rc3 == 1


def test_f4_hero_keyed_duplicates_only_and_normalisation(tmp_path):
    # same hero preloaded twice with different as values (as=image kept by
    # the F2 pair, plus as=video) -> F4; './x' == 'sub/../x' dedupe;
    # duplicates of a NON-hero asset are W138 territory, silent here.
    rc, d = run(tmp_path, {
        "d.html": ("<head><link rel='preload' href='./media/hero.webp' "
                   "as='image'>"
                   "<link rel='preload' href='media/sub/../hero.webp' "
                   "as='video'>"
                   "<link rel='preload' href='media/decor.png' as='image'>"
                   "<link rel='preload' href='media/decor.png' as='image'>"
                   "</head><body><img src='media/hero.webp' alt='h' "
                   "width='1280' height='720'></body>"),
    })
    assert rc == 1
    assert d["law_counts"]["F4"] == 1  # decor.png dupes NOT counted
    f4 = [f for f in d["findings"] if f["law"] == "F4"][0]
    assert "preloaded 2x" in f4["detail"] and "as=video" not in f4["detail"]
    assert d["law_counts"]["F2"] == 1  # the as=video twin hint still judged
    # hero vocab img beyond the first is a hero too (no size carve by area)
    rc2, d2 = run(tmp_path, {
        "e.html": f"{HEAD}<body><img class='logo' src='media/logo.png' "
                  "width='40' height='40' alt='l'>"
                  "<img class='hero-strip' src='media/banner.webp' "
                  "alt='b'></body>",
    }, sub="site2")
    assert rc2 == 1 and d2["law_counts"]["F1"] == 1
    assert d2["findings"][0]["detail"].count("banner.webp") == 1
    assert d2["census"]["hero_small"] == 1  # 40x40 logo skipped by area


def test_rc2_input_ladder_determinism_and_readonly(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "x.html").write_text(f"{HEAD}<body><img src='a.webp' "
                                 "width='800' height='400'></body>",
                                 encoding="utf-8")
    before = {p.name: p.read_bytes() for p in site.iterdir()}
    j = tmp_path / "r.json"
    rc = main(["--root", str(site), "--json-out", str(j), "--quiet"])
    first = j.read_bytes()
    rc2 = main(["--root", str(site), "--json-out", str(j), "--quiet"])
    assert rc == rc2 == 1 and first == j.read_bytes()  # byte-identical
    assert before == {p.name: p.read_bytes() for p in site.iterdir()}  # read-only
    bad = [
        main(["--root", str(tmp_path / "nope")]),                    # no dir
        main(["--root", str(site), "--max-examples", "0"]),          # knob
        main(["--root", str(site), "--min-area", "0"]),              # knob
        main(["--root", str(site), "--json-out", str(site / "in.json")]),
    ]                                 # output inside scanned root
    assert all(x == 2 for x in bad)
    empty = tmp_path / "empty"
    empty.mkdir()
    assert main(["--root", str(empty)]) == 2                          # no HTML
