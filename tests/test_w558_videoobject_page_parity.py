"""W558: every manifest explainer embedded on a project/case-study page carries
a VideoObject JSON-LD node whose core fields match the videos.html hub node and
the media/videos manifest byte-for-byte.

W878 locked CS01 alone. This is the site-wide gate: 17 pages gained their missing
block this wave, so the law is now strict instead of per-page opt-in.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
BASE = "https://jonathonhendersonphd.com/"
HUB_EXEMPT = {"videos.html", "index.html"}
CORE = ("name", "description", "thumbnailUrl", "contentUrl", "duration")


def _videoobjects(html):
    found = []
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        doc = json.loads(m.group(1))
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


def _slug(url):
    return (url or "").rsplit("/", 1)[-1][:-4]


def _manifest():
    text = (SITE / "media/videos/manifest.json").read_text(encoding="utf-8")
    return {e["slug"]: e for e in json.loads(text)}


def _hub():
    return {_slug(v.get("contentUrl")): v
            for v in _videoobjects((SITE / "videos.html").read_text(encoding="utf-8"))}


def _page_nodes():
    """slug -> [(relative page path, VideoObject node)] for manifest slugs."""
    man = _manifest()
    out = {}
    for page in sorted(SITE.rglob("*.html")):
        if page.name in HUB_EXEMPT:
            continue
        rel = page.relative_to(SITE)
        for v in _videoobjects(page.read_text(encoding="utf-8")):
            slug = _slug(v.get("contentUrl"))
            if slug in man:
                out.setdefault(slug, []).append((rel, v))
    return out


def _page_embeds():
    """slug -> [relative page path] for pages shipping a <video>/<source> for it."""
    man = _manifest()
    hits = {}
    for page in sorted(SITE.rglob("*.html")):
        if page.name in HUB_EXEMPT:
            continue
        rel = page.relative_to(SITE)
        srcs = {m.rsplit("/", 1)[-1] for m in re.findall(
            r'<(?:source|video)\b[^>]*?src="([^"]+\.mp4)"',
            page.read_text(encoding="utf-8"))}
        for slug in man:
            if f"{slug}.mp4" in srcs:
                hits.setdefault(slug, []).append(rel)
    return hits


def _iso(seconds):
    d = float(seconds)
    return f"PT{int(d)}S" if d.is_integer() else f"PT{d}S"


def test_every_embedded_explainer_has_exactly_one_videoobject():
    embeds, nodes = _page_embeds(), _page_nodes()
    assert embeds, "no manifest explainers embedded outside the hub — matcher is broken"
    for slug, pages in embeds.items():
        declared = {p for p, _ in nodes.get(slug, [])}
        for page in pages:
            assert page in declared, f"{page} embeds {slug}.mp4 with no VideoObject node"
    for slug, pairs in nodes.items():
        seen = {}
        for page, node in pairs:
            assert _slug(node.get("contentUrl")) == slug
            seen[page] = seen.get(page, 0) + 1
        dupes = {str(p): n for p, n in seen.items() if n > 1}
        assert not dupes, f"pages declare a slug more than once: {dupes}"


def test_page_nodes_match_hub_and_manifest_core_fields():
    man, hub, nodes = _manifest(), _hub(), _page_nodes()
    for slug, pairs in nodes.items():
        entry, hub_node = man[slug], hub[slug]
        expected = _iso(entry["duration_s"])
        for page, node in pairs:
            for field in CORE:
                assert node.get(field) == hub_node.get(field), \
                    f"{page} {slug} {field} diverges from the hub node"
            assert node["name"] == entry["title"], (page, slug)
            assert node["description"] == entry["description"], (page, slug)
            assert node["duration"] == expected, (page, slug, node["duration"], expected)
            assert node["contentUrl"] == BASE + "media/videos/" + slug + ".mp4", (page, slug)


def test_declared_media_files_exist_and_urls_are_canonical():
    man, nodes = _manifest(), _page_nodes()
    checked = set()
    for slug, pairs in nodes.items():
        assert slug in man, slug
        for page, node in pairs:
            assert node["contentUrl"].startswith(BASE), (page, node["contentUrl"])
            assert node["thumbnailUrl"].startswith(BASE), (page, node["thumbnailUrl"])
        if slug in checked:
            continue
        rel_mp4 = nodes[slug][0][1]["contentUrl"][len(BASE):]
        rel_webp = nodes[slug][0][1]["thumbnailUrl"][len(BASE):]
        assert (SITE / rel_mp4).is_file(), rel_mp4
        assert (SITE / rel_webp).is_file(), rel_webp
        assert rel_mp4 == f"media/videos/{man[slug]['slug']}.mp4", slug
        checked.add(slug)


def test_hub_descriptions_carry_no_internal_lane_jargon():
    hub, man = _hub(), _manifest()
    banned = ("lane-2", "lane-1", "lane-3", "lane 2", "thor:", "bowser:", "koopa:", "windtoad")
    for slug, node in hub.items():
        if slug not in man:
            continue
        text = (node.get("description") or "").lower()
        for token in banned:
            assert token not in text, f"hub {slug} description leaks internal token {token!r}"
        assert node["description"] == man[slug]["description"], slug


def test_touched_pages_keep_scroll_wrappers_and_air_gap():
    nodes = _page_nodes()
    touched = {p for pairs in nodes.values() for p, _ in pairs}
    assert len(touched) >= 17, sorted(touched)
    cs = sorted((SITE / "case-studies").glob("*.html"))
    tw_total = sum(len(re.findall(r'class="tw"', p.read_text(encoding="utf-8"))) for p in cs)
    assert tw_total >= 15, tw_total
    banned = ("ZWork", "Probate", ".ts.net", "op://", "192.168.", "/home/jonathon", "/mnt/", "10.0.0.")
    for rel in touched | {Path("videos.html")}:
        text = (SITE / rel).read_text(encoding="utf-8")
        for token in banned:
            assert token not in text, f"{rel} leaks {token!r}"
