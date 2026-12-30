import json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent
PAGE = ROOT / "site/eval-monitor-studio.html"
SB = ROOT / "docs/explainers/eval-monitor-studio-30s-storyboard.json"

def _ld():
    return [json.loads(m) for m in re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', PAGE.read_text(), re.S)]

def _manifest():
    d = json.loads((ROOT / "site/media/videos/manifest.json").read_text())
    entries = d if isinstance(d, list) else d.get("videos", [])
    return next(e for e in entries if e["slug"] == "eval-monitor-studio-30s")

def test_videoobject_parity_with_manifest_and_storyboard():
    vo = next(n for n in _ld() if n.get("@type") == "VideoObject")
    man, sb = _manifest(), json.loads(SB.read_text())
    assert vo["name"] == man["title"] == sb["videoobject"]["name"]
    assert vo["description"] == man["description"]
    assert vo["duration"] == "PT30S" and man["duration_s"] == 30.0 == sb["duration_s"]
    assert vo["contentUrl"].endswith("/media/videos/eval-monitor-studio-30s.mp4")
    assert vo["thumbnailUrl"].endswith("/media/videos/eval-monitor-studio-30s.webp")
    assert vo["contentUrl"] == sb["videoobject"]["contentUrl"]
    assert vo["thumbnailUrl"] == sb["videoobject"]["thumbnailUrl"]
    assert (ROOT / "site/media/videos/eval-monitor-studio-30s.mp4").exists()
    assert (ROOT / "site/media/videos/eval-monitor-studio-30s.webp").exists()

def test_storyboard_covers_30s_contiguously_and_air_gap():
    sb = json.loads(SB.read_text())
    scenes = sb["scenes"]
    assert scenes[0]["start_s"] == 0.0 and scenes[-1]["end_s"] == 30.0
    assert all(a["end_s"] == b["start_s"] for a, b in zip(scenes, scenes[1:]))
    assert all(s["visual"] and s["narration"] for s in scenes)
    # Air-gap applies to rendered surfaces (JSON-LD + scenes), not the
    # storyboard's own self-describing air_gap sentence.
    ld_blob = " ".join(json.dumps(n) for n in _ld())
    scene_blob = json.dumps(sb["scenes"]) + json.dumps(sb["videoobject"])
    for leak in ("GlassThorn", "192.168", "10.0.", "172.16", "ZWork", "Probate"):
        assert leak not in ld_blob and leak not in scene_blob
def test_page_video_tag_matches_videoobject():
    html = PAGE.read_text()
    assert 'preload="none"' in html and 'poster="media/videos/eval-monitor-studio-30s.webp"' in html
    assert 'src="media/videos/eval-monitor-studio-30s.mp4"' in html
