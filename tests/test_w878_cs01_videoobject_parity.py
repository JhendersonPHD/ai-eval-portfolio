"""W878: CS01 page carries a VideoObject byte-parity with videos.html.

The 30s explainer was embedded on eval-benchmark-reproducibility.html
without structured data while videos.html already declared it. This
locks the two blocks field-for-field and ties them to the manifest
and the on-disk mp4/poster.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
SLUG = "eval-benchmark-reproducibility-30s"


def _videoobjects(html: str):
    found = []
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        try:
            doc = json.loads(m.group(1))
        except json.JSONDecodeError:
            continue
        stack = [doc]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                if node.get("@type") == "VideoObject":
                    found.append(node)
                stack.extend(node.values())
            elif isinstance(node, list):
                stack.extend(node)
    return found


def _cs01_vo():
    html = (SITE / "eval-benchmark-reproducibility.html").read_text(encoding="utf-8")
    vos = [v for v in _videoobjects(html) if v.get("contentUrl", "").endswith(f"{SLUG}.mp4")]
    assert len(vos) == 1, f"expected exactly one CS01 VideoObject, got {len(vos)}"
    return vos[0], html


def test_cs01_videoobject_parity_with_videos_hub():
    vo, _ = _cs01_vo()
    hub = (SITE / "videos.html").read_text(encoding="utf-8")
    hub_vo = [v for v in _videoobjects(hub) if v.get("contentUrl", "").endswith(f"{SLUG}.mp4")]
    assert len(hub_vo) == 1
    assert {k: v for k, v in vo.items() if k != "@context"} == hub_vo[0], "CS01 page VideoObject must match videos.html field-for-field (hub nests it in @graph, so no @context there)"


def test_cs01_videoobject_required_fields_and_duration():
    vo, _ = _cs01_vo()
    for field in ("name", "description", "thumbnailUrl", "contentUrl", "uploadDate", "duration"):
        assert vo.get(field), f"missing/empty {field}"
    assert vo["duration"] == "PT30S"
    manifest = json.loads((SITE / "media/videos/manifest.json").read_text(encoding="utf-8"))
    entry = [e for e in manifest if e["slug"] == SLUG]
    assert len(entry) == 1 and entry[0]["duration_s"] == 30.0
    assert vo["description"] == entry[0]["description"]
    assert vo["name"] == entry[0]["title"]


def test_cs01_videoobject_urls_resolve_and_match_embed():
    vo, html = _cs01_vo()
    base = "https://jonathonhendersonphd.com/"
    for url in (vo["contentUrl"], vo["thumbnailUrl"]):
        assert url.startswith(base)
        assert (SITE / url[len(base):]).is_file(), url
    assert f'poster="media/videos/{SLUG}.webp"' in html
    assert f'src="media/videos/{SLUG}.mp4"' in html
