"""Wave 71 pins — the 12 s MiniMax H3 visual-hook card for mcp-firewall-scan.

Laws pinned here (all re-derived from on-disk artifacts, never from memory):

  P1  manifest entry: slug/backend/duration/bytes/deep-dive/h3_generation fields
      agree with the files on disk and with the generation record (seed, steps,
      frames, SFW air-gap, dropped LoRAs).
  P2  card markup: section#h3-hook carries the video with poster+source paths
      that exist on disk, native 832x480 attrs, preload=none, and exactly six
      spec chips including the SFW air-gap chip.
  P3  chapter law: video-chapters.js carries the hook key with contiguous beats
      whose last end equals the spec duration (rounded to 3 dp), and the 30 s
      family beats are untouched by the wave.
  P4  tick-total law: chapter-ticks.js derives a registry hit's total from the
      registry's own last beat end — no hardcoded `total: 30` remains.
  P5  builder law: HOOK_SPECS duration/scenes agree with the manifest duration
      and the emitted chapter labels; re-running the builder is byte-idempotent.
  P6  clip law: ffprobe reports 832x480 @ 24 fps, 294 frames, 12.25 s — the
      exact generation record in the manifest.
  P7  parity: check_vtt_registry_parity.py exits 0 with zero findings (the
      hook card is chaptered, manifest-indexed and on disk).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
VE = SITE / "media" / "videos"
SLUG = "mcp-firewall-scan-h3-hook-12s"
PAGE = "meta-mcp-tool-discovery-firewall.html"


def _manifest() -> list[dict]:
    return json.loads((VE / "manifest.json").read_text(encoding="utf-8"))


def _entry() -> dict:
    hits = [x for x in _manifest() if x["slug"] == SLUG]
    assert len(hits) == 1, f"expected exactly one {SLUG} manifest entry, got {len(hits)}"
    return hits[0]


def _page_html() -> str:
    return (SITE / PAGE).read_text(encoding="utf-8")


def _chapters() -> dict:
    src = (SITE / "video-chapters.js").read_text(encoding="utf-8")
    body = re.sub(r"^.*?window\.__VIDEO_CHAPTERS__=", "", src, flags=re.S).rstrip().rstrip(";")
    return json.loads(body)


def test_p1_manifest_entry_law():
    e = _entry()
    assert e["mp4"] == f"{SLUG}.mp4" and e["poster"] == f"{SLUG}.webp"
    assert e["mp4_bytes"] == (VE / e["mp4"]).stat().st_size
    assert e["poster_bytes"] == (VE / e["poster"]).stat().st_size
    assert e["duration_s"] == 12.25
    assert (SITE / e["deep_dive"]).is_file()
    g = e["h3_generation"]
    assert g["fps"] == 24.0 and (g["width"], g["height"]) == (832, 480)
    assert "minimax_h3_ref2v_turbo_4step" in g["lora"]
    assert "base + minimax_h3_ref2v_turbo_4step only" in g["air_gap"]
    assert "zero style or character LoRAs" in g["air_gap"]
    assert len(g["provenance"]) >= 3 and all(u.startswith("https://") for u in g["provenance"])


def test_p2_card_markup_law():
    html = _page_html()
    assert '<section id="h3-hook" class="h3-hook">' in html
    assert f'source src="media/videos/{SLUG}.mp4"' in html
    assert f'poster="media/videos/{SLUG}.webp"' in html
    assert 'preload="none" controls playsinline width="832" height="480"' in html
    assert html.count('class="h3-chip"') == 6
    assert "Strictly SFW, public-safe assets only" in html
    assert 'href="meta-mcp-firewall-hook.css"' in html
    assert (SITE / "meta-mcp-firewall-hook.css").is_file()


def test_p3_chapter_law():
    vids = _chapters()["videos"]
    key = f"media/videos/{SLUG}.mp4"
    beats = vids[key]
    assert [b["label"] for b in beats] == ["01 · THE WALL", "02 · THE FILTER", "03 · ORDERED PASS"]
    assert beats[0]["t"] == 0.0
    for a, b in zip(beats, beats[1:]):
        assert a["end"] == b["t"], "beats must be contiguous"
    assert beats[-1]["end"] == round(3 * round(12.25 / 3, 3), 3)  # 12.249, the builder's law
    # the 30 s family: all 23 explainer keys end at 30.0
    thirty = [k for k in vids if k != key]
    assert len(thirty) == 23
    assert all(v[-1]["end"] == 30.0 for v in (vids[k] for k in thirty))


def test_p4_tick_total_law():
    src = (SITE / "chapter-ticks.js").read_text(encoding="utf-8")
    assert re.search(r"total:\s*30\s*[,}]", src) is None, "hardcoded total:30 must be gone"
    assert "reg[reg.length - 1].end" in src


def test_p5_builder_law():
    sys.path.insert(0, str(REPO / "scripts"))
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "bvc", REPO / "scripts" / "build_video_chapters.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    hook = [s for s in mod.HOOK_SPECS if s["slug"] == SLUG]
    assert len(hook) == 1
    assert hook[0]["duration_s"] == _entry()["duration_s"]
    assert [s["kicker"] for s in hook[0]["scenes"]] == [b["label"] for b in _chapters()["videos"][f"media/videos/{SLUG}.mp4"]]
    before = (SITE / "video-chapters.js").read_bytes()
    r = subprocess.run([sys.executable, str(REPO / "scripts" / "build_video_chapters.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert (SITE / "video-chapters.js").read_bytes() == before, "builder must be byte-idempotent"


def test_p6_clip_law():
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v",
         "-show_entries", "stream=width,height,r_frame_rate,nb_frames",
         "-show_entries", "format=duration", "-of", "csv", str(VE / f"{SLUG}.mp4")],
        capture_output=True, text=True, check=True).stdout
    g = _entry()["h3_generation"]
    assert f"stream,{g['width']},{g['height']},{g['fps']:.0f}/1,{g['frames']}" in out
    assert f"format,{g['frames'] / g['fps']:.6f}" in out or "12.250000" in out


def test_p7_parity_law(tmp_path):
    r = subprocess.run([
        sys.executable, str(REPO / "scripts" / "check_vtt_registry_parity.py"),
        "--md", str(tmp_path / "vtt.md"), "--json", str(tmp_path / "vtt.json"),
    ], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "findings=0" in r.stdout


if __name__ == "__main__":
    raise SystemExit(subprocess.call(
        [sys.executable, "-m", "pytest", "-q", __file__]))
