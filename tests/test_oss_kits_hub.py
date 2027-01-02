"""Fast offline verification suite for the MIT OSS Kits Hub and navigation wiring."""

from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import re
import xml.etree.ElementTree as ET


REPO = Path(__file__).resolve().parents[1]
HUB_HTML = REPO / "site" / "oss-kits" / "index.html"
INDEX_HTML = REPO / "site" / "index.html"
SITEMAP_XML = REPO / "site" / "sitemap.xml"

EXPECTED_TOOLKITS = (
    "llm-eval-bench-studio",
    "agent-trace-forensics",
    "prompt-eval-diff",
    "rag-citation-verifier",
    "video-funnel-packager",
    "ai-explainer-studio",
)

EXPECTED_FILTERS = (
    "all",
    "evaluation",
    "agents",
    "rag",
    "media",
    "public-sector",
)

RESOURCE_TAGS = {"script", "img", "iframe", "source", "video", "audio", "embed"}


class _PageInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.remote_resources: list[str] = []
        self.canonical_hrefs: list[str] = []
        self.meta_color_scheme: list[str] = []
        self.filter_values: list[str] = []
        self.copy_targets: list[str] = []
        self.ids: set[str] = set()
        self.anchor_hrefs: list[str] = []
        self.svg_count = 0
        self.has_theme_toggle = False

    def handle_starttag(self, tag: str, attrs_list: list[tuple[str, str | None]]) -> None:
        attrs = {k: (v or "") for k, v in attrs_list}
        elem_id = attrs.get("id", "")
        if elem_id:
            self.ids.add(elem_id)
        if tag == "svg":
            self.svg_count += 1
        if tag == "a" and attrs.get("href"):
            self.anchor_hrefs.append(attrs["href"])
        if tag == "meta" and attrs.get("name") == "color-scheme":
            self.meta_color_scheme.append(attrs.get("content", ""))
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonical_hrefs.append(attrs.get("href", ""))
            return
        if tag == "button":
            if elem_id == "theme-toggle":
                self.has_theme_toggle = True
            if "data-filter" in attrs:
                self.filter_values.append(attrs["data-filter"])
            if attrs.get("command", "").startswith("--copy"):
                self.copy_targets.append(attrs.get("commandfor", ""))
        if tag in RESOURCE_TAGS or tag == "link":
            for attr in ("src", "href"):
                val = attrs.get(attr, "")
                if val.startswith(("http://", "https://", "//")):
                    self.remote_resources.append(f"{tag}[{attr}]={val}")


def _parse_html(path: Path) -> tuple[str, _PageInspector]:
    text = path.read_text(encoding="utf-8")
    inspector = _PageInspector()
    inspector.feed(text)
    return text, inspector


def test_oss_kits_hub_exists_and_is_zero_cdn() -> None:
    assert HUB_HTML.is_file(), "site/oss-kits/index.html must exist"
    text, info = _parse_html(HUB_HTML)
    assert info.remote_resources == [], f"Remote resources forbidden: {info.remote_resources}"
    assert "https://jonathonhendersonphd.com/oss-kits/" in info.canonical_hrefs
    assert "light dark" in info.meta_color_scheme
    assert info.has_theme_toggle, "Dark/light theme toggle button is required"
    assert not re.search(r"@import\s+url\s*\(\s*['\"]?https?:", text, re.IGNORECASE)
    assert not re.search(r"url\s*\(\s*['\"]?https?://", text, re.IGNORECASE)


def test_all_six_toolkits_and_copyable_cli_blocks_present() -> None:
    text, info = _parse_html(HUB_HTML)
    for kit in EXPECTED_TOOLKITS:
        assert kit in text, f"Missing toolkit showcase card for {kit}"
    assert len(info.copy_targets) >= 6, "Each of the 6 toolkits must expose a copy-to-clipboard CLI button"
    for target_id in info.copy_targets:
        assert target_id in info.ids, f"copy button commandfor={target_id!r} has no matching code block"
    assert "Synthetic Demo Fixture" in text, "Synthetic demo fixture outputs must be clearly labeled"


def test_flagship_grant_tracker_filters_and_svg_architecture_present() -> None:
    text, info = _parse_html(HUB_HTML)
    assert "/grant-tracker/" in info.anchor_hrefs, "Hub must prominently link to /grant-tracker/"
    assert "Public Housing" in text and "Grant Tracker" in text
    assert info.filter_values == list(EXPECTED_FILTERS), f"Unexpected filter chips: {info.filter_values}"
    assert info.svg_count >= 2, "Hub must contain inline SVG architecture diagram and preview visuals"
    assert 'id="arch-svg-title"' in text, "Inline SVG architecture diagram must include accessible title"


def test_index_html_links_to_oss_kits_and_grant_tracker_without_remote_resources() -> None:
    _, info = _parse_html(INDEX_HTML)
    assert info.remote_resources == [], f"site/index.html must load zero remote resources: {info.remote_resources}"
    assert info.anchor_hrefs.count("/oss-kits/") >= 2, "site/index.html should link to /oss-kits/ in nav and featured/footer"
    assert info.anchor_hrefs.count("/grant-tracker/") >= 2, "site/index.html should link to /grant-tracker/ in nav and featured/footer"


def test_sitemap_xml_valid_and_registers_both_routes() -> None:
    tree = ET.parse(SITEMAP_XML)
    root = tree.getroot()
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {el.text.strip() for el in root.findall("sm:url/sm:loc", ns) if el.text}
    assert "https://jonathonhendersonphd.com/grant-tracker/" in locs
    assert "https://jonathonhendersonphd.com/oss-kits/" in locs


def test_strict_airgap_and_network_hygiene_on_hub_and_sitemap() -> None:
    local_root_pat = re.compile(r"/" + r"ho" + r"me/", re.IGNORECASE)
    rfc1918_pat = re.compile(r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b")
    tailscale_pat = re.compile(r"\.ts\.net\b", re.IGNORECASE)

    for path in (HUB_HTML, SITEMAP_XML):
        content = path.read_text(encoding="utf-8")
        assert not local_root_pat.search(content), f"Local user path found in {path.name}"
        assert not rfc1918_pat.search(content), f"Private IPv4 found in {path.name}"
        assert not tailscale_pat.search(content), f"Tailscale hostname found in {path.name}"
