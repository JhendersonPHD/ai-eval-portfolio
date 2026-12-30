"""W381 mm2 — index.html video poster/caption/aspect embed parity.

Wave 381 (2026-12-29). site/index.html carries 15 ``<video>`` embeds (14 project
explainers + the Dewey highlight reel). Before this wave every embed declared a
poster, ``preload="none"``, ``controls``, ``playsinline`` and a 1280x720 box, but
none shipped a text track: WCAG 1.2.2 / the incumbent 17 cps readability law
(scripts/explainer_vtt_bounds_cli.py) had captions nowhere to attach. This module
pins the closed loop:

    <video poster preload=none controls playsinline width/height/aspect>
      -> <source src=media/*.mp4>
      -> <track kind="captions" srclang="en" ...>   (exactly one, default)
      -> site/media/captions/<basename>.en.vtt      (WEBVTT, cues ascending)
      -> cue bounds law (<=2 lines, <=42 chars/cue line, <=17 cps, >=0.5 s, no overlap)
      -> manifest.json entry (width/height/poster_width/poster_height/captions)

Plus the Open Graph image declaration honesty: og:image points at the
1200x630 PNG social card (media/social/og/index.png — the format crawlers
officially support, per the wave17 PNG-card law), so og:image:type/width/height
must match what PIL reads off that file, and the live DOM must expose the track
(textTracks[0].kind === 'captions') with a 16:9 rendered box for the authored
cards at desktop and mobile viewports.

Intro showcase note: the 90-second intro is built by site/app.js inside
#intro-stage; its caption wiring is asserted statically on the app.js source
because the element only exists once the intro module mounts.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
INDEX = SITE / "index.html"
APPJS = SITE / "app.js"
CAPDIR = SITE / "media" / "captions"
MANIFEST = SITE / "media" / "videos" / "manifest.json"

MAX_CPS = 17.0
MIN_CUE_S = 0.5
MAX_LINES = 2
MAX_LINE_CHARS = 42


def _index_html() -> str:
    return INDEX.read_text(encoding="utf-8")


def _videos():
    """Every <video ...>...</video> block in index.html with its source + tracks."""
    out = []
    for block in re.findall(r"<video\b[^>]*>.*?</video>", _index_html(), re.S):
        attrs = re.match(r"<video\b([^>]*)>", block, re.S).group(1)
        src = re.search(r'<source src="([^"]+)"', block)
        tracks = re.findall(r"<track\b[^>]*>", block)
        out.append({"attrs": attrs, "src": src.group(1) if src else None, "tracks": tracks})
    return out


def _stamp(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int(seconds % 3600 // 60)
    return f"{h:02d}:{m:02d}:{seconds - 3600 * h - 60 * m:06.3f}"


def _sec(text: str) -> float:
    h, m, s = text.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def _cues(vtt_text: str):
    return [
        (_sec(m.group(1)), _sec(m.group(2)), m.group(3))
        for m in re.finditer(r"(\d\d:\d\d:[\d.]+) --> (\d\d:\d\d:[\d.]+)\n(.*?)(?=\n\n|\Z)", vtt_text, re.S)
    ]


def _mp4_duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
    )
    return float(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None


def _png_or_webp_size(path: Path):
    from PIL import Image

    with Image.open(path) as im:
        return im.size, im.format


# ------------------------------------------------------------------ P1: embed shape


def test_p1_index_has_fifteen_video_embeds_all_attributed():
    vids = _videos()
    assert len(vids) == 15, f"expected 15 video embeds, found {len(vids)}"
    for v in vids:
        a = v["attrs"]
        assert 'poster="' in a, "A1 poster_absent"
        assert 'preload="none"' in a, "A3 preload not none"
        assert "controls" in a
        assert "playsinline" in a
        assert 'width="1280"' in a and 'height="720"' in a, "A2 box_undeclared"
        assert "aspect-ratio:1280/720" in a, "V3 box_ratio_drift"


def test_p2_every_embed_carries_exactly_one_captions_track():
    for v in _videos():
        assert v["src"], "embed without <source>"
        assert len(v["tracks"]) == 1, f"{v['src']}: {len(v['tracks'])} tracks"
        t = v["tracks"][0]
        assert 'kind="captions"' in t
        assert 'srclang="en"' in t
        assert 'label="' in t
        assert "default" in t


# ------------------------------------------------------------------ P2: VTT validity


def test_p3_track_files_exist_and_parse_as_webvtt():
    for v in _videos():
        base = v["src"].split("/")[-1][:-4]
        t = v["tracks"][0]
        href = re.search(r'src="([^"]+)"', t).group(1)
        assert href == f"media/captions/{base}.en.vtt", f"{base}: unexpected track path {href}"
        p = SITE / href
        assert p.is_file(), f"missing {p}"
        txt = p.read_text(encoding="utf-8")
        assert txt.startswith("WEBVTT\n"), f"{base}: no WEBVTT header"
        assert _cues(txt), f"{base}: zero cues"


def test_p4_cues_satisfy_readability_laws():
    for p in sorted(CAPDIR.glob("*.en.vtt")):
        cues = _cues(p.read_text(encoding="utf-8"))
        assert cues, f"{p.name}: empty"
        prev_end = None
        for a, b, text in cues:
            dur = b - a
            lines = [l for l in text.split("\n") if l]
            assert len(lines) <= MAX_LINES, f"{p.name}: {len(lines)} lines in a cue"
            assert all(len(l) <= MAX_LINE_CHARS for l in lines), f"{p.name}: line over {MAX_LINE_CHARS} chars"
            assert dur >= MIN_CUE_S - 1e-6, f"{p.name}: cue {a}s shorter than {MIN_CUE_S}s"
            chars = len(" ".join(lines))
            assert chars / dur <= MAX_CPS + 1e-9, f"{p.name}: {chars / dur:.1f} cps over cue @{a}s"
            if prev_end is not None:
                assert a >= prev_end - 0.05, f"{p.name}: overlapping cue @{a}s"
            prev_end = b


def test_p5_cue_windows_stay_inside_media_duration():
    for p in sorted(CAPDIR.glob("*.en.vtt")):
        base = p.name[: -len(".en.vtt")]
        mp4 = SITE / "media" / "videos" / f"{base}.mp4"
        if not mp4.is_file():
            mp4 = SITE / "media" / f"{base}.mp4"
        assert mp4.is_file(), f"{base}: no mp4 to bound captions"
        d = _mp4_duration(mp4)
        cues = _cues(p.read_text(encoding="utf-8"))
        assert cues[-1][1] <= d + 0.05, f"{base}: captions end {cues[-1][1]:.2f}s past {d:.2f}s"


# ------------------------------------------------------------------ P3: manifest parity


def test_p6_manifest_declares_dims_and_captions_for_every_entry():
    entries = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert entries
    for e in entries:
        assert isinstance(e.get("width"), int) and isinstance(e.get("height"), int), f"{e['slug']}: video dims missing"
        assert isinstance(e.get("poster_width"), int) and isinstance(
            e.get("poster_height"), int
        ), f"{e['slug']}: poster dims missing"
        assert e.get("captions"), f"{e['slug']}: captions field missing"
        assert e.get("captions_kind") == "captions", f"{e['slug']}: captions_kind {e.get('captions_kind')!r}"
        cp = (MANIFEST.parent / e["captions"]).resolve()
        assert cp.is_file(), f"{e['slug']}: captions path does not exist"


def test_p7_manifest_dims_match_encoded_assets():
    entries = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for e in entries:
        mp4 = SITE / "media" / "videos" / e["mp4"]
        if not mp4.is_file():
            continue
        r = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height",
                "-of",
                "csv=p=0",
                str(mp4),
            ],
            capture_output=True,
            text=True,
        )
        assert r.returncode == 0, f"{e['slug']}: ffprobe failed"
        w, h = (int(float(x)) for x in r.stdout.strip().split(",")[:2])
        assert (e["width"], e["height"]) == (w, h), f"{e['slug']}: manifest says {e['width']}x{e['height']}, mp4 is {w}x{h}"
        poster = SITE / "media" / "videos" / e["poster"]
        if poster.is_file():
            (pw, ph), _ = _png_or_webp_size(poster)
            assert (e["poster_width"], e["poster_height"]) == (pw, ph), f"{e['slug']}: poster dims wrong"


# ------------------------------------------------------------------ P4: og honesty


def test_p8_og_image_declaration_matches_asset_truth():
    html = _index_html()
    img = re.search(r'<meta property="og:image" content="[^"]*/media/([^"]+)">', html)
    assert img, "no og:image pointing into /media/"
    path = SITE / "media" / img.group(1)
    (w, h), fmt = _png_or_webp_size(path)
    declared_type = re.search(r'<meta property="og:image:type" content="([^"]+)"', html).group(1)
    dw = int(re.search(r'<meta property="og:image:width" content="(\d+)"', html).group(1))
    dh = int(re.search(r'<meta property="og:image:height" content="(\d+)"', html).group(1))
    assert declared_type == f"image/{fmt.lower()}", f"og:image:type says {declared_type}, PIL says {fmt}"
    assert (dw, dh) == (w, h), f"og dims {dw}x{dh} vs asset {w}x{h}"


# ------------------------------------------------------------------ P5: intro build path


def test_p9_appjs_intro_video_gets_dimensions_and_caption_track():
    js = APPJS.read_text(encoding="utf-8")
    assert "media/captions/" in js, "app.js never references media/captions"
    assert "capNode.kind='captions'" in js.replace('"', "'"), "app.js intro track kind wrong"
    seg = js[js.index("vidEl.id='intro-video'") : js.index("capNode.src=")]
    assert 'vidEl.setAttribute(' in seg or "style.aspectRatio" in js
    for needle in ('width','height','aspectRatio','srclang','label','default'):
        assert needle in js[js.index("vidEl.id='intro-video'") : js.index("svgStage=mkEl")], f"intro build missing {needle}"


# ------------------------------------------------------------------ P6: live DOM


_PW_ERR = ["ok"]


def _browser():
    try:
        from playwright.sync_api import sync_playwright

        pw = sync_playwright().start()
        return pw, pw.chromium.launch()
    except BaseException as e:  # pragma: no cover - CI guard path
        _PW_ERR[0] = f"{type(e).__name__}: {str(e)[:200]}"
        return None, None


@pytest.fixture(scope="module")
def live():
    pw, br = _browser()
    if br is None:
        pytest.skip(f"playwright unavailable: {_PW_ERR[0]}")
    yield br
    br.close()
    pw.stop()


def test_l1_dom_tracks_attached_and_16_9_box(live):
    br = live
    for w, h in ((1440, 900), (390, 844)):
        ctx = br.new_context(viewport={"width": w, "height": h})
        pg = ctx.new_page()
        pg.goto(INDEX.resolve().as_uri())
        # <source> is never painted; wait for attachment, and let app.js mount the
        # intro showcase (a 16th <video>) before sampling.
        pg.wait_for_selector("video source", state="attached")
        pg.wait_for_timeout(1200)
        stats = pg.evaluate(
            """() => Array.from(document.querySelectorAll('video')).map(v => {
                 const r = v.getBoundingClientRect();
                 return {
                   id: v.id || null,
                   tracks: v.textTracks.length,
                   kind: v.textTracks.length ? v.textTracks[0].kind : null,
                   modeDefault: v.textTracks.length ? v.textTracks[0].mode : null,
                   w: r.width, h: r.height,
                   preload: v.preload, poster: !!v.poster, controls: v.controls
                 };
               })"""
        )
        # 15 embeds authored in index.html; app.js may mount a 16th (#intro-video).
        # landing.css:444-445 intentionally cover-crops #intro-video to a 210px
        # cinema-bezel strip, so the painted-box 16:9 law applies to authored cards.
        assert len(stats) in (15, 16), f"video count {len(stats)}"
        for s in stats:
            assert s["tracks"] == 1 and s["kind"] == "captions", f"DOM track: {s}"
            assert s["modeDefault"] == "showing", f"track not default-on: {s}"
            assert s["preload"] == "none" and s["poster"] and s["controls"]
            if s["w"] > 10 and s["id"] != "intro-video":  # laid-out authored cards keep the declared box
                assert abs(s["w"] / s["h"] - 1280 / 720) < 0.02, f"rendered box not 16:9: {s}"
        ctx.close()


def test_l2_intro_video_mounts_caption_when_ready(live):
    br = live
    ctx = br.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    pg.goto(INDEX.resolve().as_uri())
    pg.wait_for_selector("header.hero h1")
    got = pg.evaluate(
        """async () => {
          const v = document.getElementById('intro-video');
          if (!v) return null;
          return {tracks: v.textTracks.length, kind: v.textTracks.length ? v.textTracks[0].kind : null,
                  ar: getComputedStyle(v).aspectRatio};
        }"""
    )
    ctx.close()
    if got is None:
        pytest.skip("intro video element not mounted (storyboard preview mode)")
    assert got["kind"] == "captions"
    assert got["ar"].replace(" / ", "/") == "1280/720"
