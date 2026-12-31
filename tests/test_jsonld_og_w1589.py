"""W1589: index + both new labs — JSON-LD parses, OG/Twitter complete, og:image exists."""
import json
import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
PAGES = ["index.html", "llm-serving-roofline-lab.html", "agent-eval-forensics-lab.html"]
OG_REQUIRED = {"og:title", "og:description", "og:type", "og:url", "og:image"}
TW_REQUIRED = {"twitter:card", "twitter:title", "twitter:description", "twitter:image"}


def _text(name: str) -> str:
    return (SITE / name).read_text(encoding="utf-8")


def _og(name: str) -> dict[str, str]:
    return dict(re.findall(r'property="(og:[^"]+)" content="([^"]*)"', _text(name)))


def test_og_and_twitter_complete_and_consistent():
    for name in PAGES:
        og = _og(name)
        assert OG_REQUIRED <= set(og), f"{name}: missing {OG_REQUIRED - set(og)}"
        tw = dict(re.findall(r'name="(twitter:[^"]+)" content="([^"]*)"', _text(name)))
        assert TW_REQUIRED <= set(tw), f"{name}: missing {TW_REQUIRED - set(tw)}"
        assert tw["twitter:title"] == og["og:title"], f"{name}: twitter/og title drift"
        expected_url = "https://jonathonhendersonphd.com/" if name == "index.html" else "https://jonathonhendersonphd.com/" + name
        assert og["og:url"] == expected_url, f"{name}: og:url {og['og:url']}"
        canon = re.search(r'<link rel="canonical" href="([^"]+)"', _text(name))
        assert canon and canon.group(1) == og["og:url"], f"{name}: canonical != og:url"
        assert og["og:image"].endswith(".png"), f"{name}: og:image not png"


def test_og_image_file_exists():
    for name in PAGES:
        rel = _og(name)["og:image"].removeprefix("https://jonathonhendersonphd.com/")
        assert (SITE / rel).is_file(), f"{name}: og:image {rel} missing on disk"


def test_json_ld_parses_with_typed_nodes():
    for name in PAGES:
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>',
                            _text(name), re.S)
        assert blocks, f"{name}: no JSON-LD"
        for block in blocks:
            doc = json.loads(block)  # raises on bad JSON
            assert doc.get("@context"), f"{name}: JSON-LD missing @context"
            nodes = doc["@graph"] if "@graph" in doc else [doc]
            assert nodes and all(n.get("@type") for n in nodes), (
                f"{name}: JSON-LD node without @type")
