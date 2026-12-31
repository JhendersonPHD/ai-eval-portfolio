"""W532 mm4 — CS 23 explainer chips, viseme transition proof, VideoObject + manifest parity.

Wave 532 (2026-12-29). ``site/case-studies/zero-flicker-viseme-motion-graph-avatar.html``
already shipped the 30s explainer shell (W136) but was the last case-study page
without chapter jump chips, without a ``<track kind="captions">`` child, without a
``VideoObject`` node and without a proof anchor behind a second CTA. CS 23 has no
markdown source file, so the provenance law for the proof strip is the page's own
Measured Results table — every printed decimal must occur in that table.
"""
from __future__ import annotations

import json
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
PAGE = SITE / "case-studies" / "zero-flicker-viseme-motion-graph-avatar.html"
CSS = SITE / "style.css"
MANIFEST = SITE / "media" / "videos" / "manifest.json"
REGISTRY = SITE / "video-chapters.js"
JUMPS = SITE / "chapter-jumps.js"
TICKS = SITE / "chapter-ticks.js"

VIDEO_ID = "cs23-explainer"
VIDEO_KEY = "media/videos/zero-flicker-viseme-motion-graph-avatar-30s.mp4"
SLUG = "zero-flicker-viseme-motion-graph-avatar-30s"
PROOF_ID = "viseme-transition-proof"
ORIGIN = "https://jonathonhendersonphd.com"

PAGE_HTML = PAGE.read_text(encoding="utf-8")
CSS_TEXT = CSS.read_text(encoding="utf-8")


class Scan(HTMLParser):
    """One <video>, its first <source>, its captions tracks and the chip buttons."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.video_attrs: dict | None = None
        self.video_count = 0
        self.source_src: str | None = None
        self.tracks: list[dict] = []
        self.chips: list[dict] = []
        self._video_open = False
        self._chip: dict | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "video":
            self.video_count += 1
            self.video_attrs = a
            self._video_open = True
        elif tag == "source" and self._video_open and self.source_src is None:
            self.source_src = a.get("src")
        elif tag == "track" and self._video_open:
            self.tracks.append(a)
        elif tag == "button" and "ve-chip" in a.get("class", ""):
            self._chip = {"attrs": a, "text": ""}

    def handle_startendtag(self, tag, attrs):
        if tag == "track" and self._video_open:
            self.tracks.append(dict(attrs))

    def handle_endtag(self, tag):
        if tag == "video":
            self._video_open = False
        elif tag == "button" and self._chip is not None:
            self.chips.append(self._chip)
            self._chip = None

    def handle_data(self, data):
        if self._chip is not None:
            self._chip["text"] += data


SCAN = Scan()
SCAN.feed(PAGE_HTML)


def fmt(sec: float) -> str:
    """Mirror site/chapter-ticks.js fmt(): Math.round is half-UP for positives."""
    s = max(0, int(sec + 0.5))
    return f"{s // 60}:{s % 60:02d}"


def manifest_entry() -> dict:
    entries = json.loads(MANIFEST.read_text(encoding="utf-8"))
    hits = [e for e in entries if e["slug"] == SLUG]
    assert len(hits) == 1, f"expected exactly one {SLUG} manifest entry"
    return hits[0]


def registry_beats() -> list[dict]:
    src = REGISTRY.read_text(encoding="utf-8")
    payload = json.loads(re.search(r"window\.__VIDEO_CHAPTERS__\s*=\s*(\{.*\})\s*;", src, re.S).group(1))
    return payload["videos"][VIDEO_KEY]


def ld_nodes() -> list[dict]:
    nodes = []
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', PAGE_HTML, re.S):
        node = json.loads(block)
        nodes.append(node)
    return nodes


def proof_section() -> str:
    return PAGE_HTML.split(f'<section id="{PROOF_ID}"', 1)[1].split("</section>", 1)[0]


def results_table() -> str:
    """The page's own Measured Results table — CS 23's provenance source."""
    start = PAGE_HTML.index("Measured Results &mdash;")
    end = PAGE_HTML.index("</table></div>", start)
    return PAGE_HTML[start:end]


ENTRY = manifest_entry()
BEATS = registry_beats()


# ------------------------------------------------------------------ manifest

def test_manifest_entry_matches_the_encoded_assets():
    mp4 = MANIFEST.parent / ENTRY["mp4"]
    poster = MANIFEST.parent / ENTRY["poster"]
    assert mp4.is_file() and poster.is_file()
    assert mp4.stat().st_size == ENTRY["mp4_bytes"]
    assert poster.stat().st_size == ENTRY["poster_bytes"]
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height", "-show_entries", "format=duration", "-of", "json", str(mp4)],
        capture_output=True, text=True, check=True,
    )
    meta = json.loads(probe.stdout)
    stream = meta["streams"][0]
    assert (stream["width"], stream["height"]) == (ENTRY["width"], ENTRY["height"])
    assert float(meta["format"]["duration"]) == pytest.approx(ENTRY["duration_s"], abs=0.05)


def test_manifest_deep_dive_resolves_to_this_page():
    assert (SITE / ENTRY["deep_dive"]).resolve() == PAGE.resolve()


def test_manifest_captions_file_is_webvtt_ending_inside_the_duration():
    vtt = (MANIFEST.parent / ENTRY["captions"]).resolve()
    assert vtt.is_file()
    text = vtt.read_text(encoding="utf-8")
    assert text.startswith("WEBVTT")
    ends = []
    for m in re.finditer(r"--> \d+:(\d+):(\d+)\.(\d+)", text):
        ends.append(int(m[1]) * 60 + int(m[2]) + int(m[3]) / 1000)
    assert ends, "no cues in the caption track"
    assert max(ends) <= ENTRY["duration_s"]


# --------------------------------------------------------------------- embed

def test_video_has_stable_id_and_native_controls():
    assert SCAN.video_count == 1
    assert SCAN.video_attrs["id"] == VIDEO_ID
    assert "controls" in SCAN.video_attrs and "playsinline" in SCAN.video_attrs
    assert SCAN.video_attrs["preload"] == "none"


def test_source_points_at_the_published_mp4():
    assert SCAN.source_src == "../" + VIDEO_KEY


def test_poster_matches_manifest_and_file():
    poster = SCAN.video_attrs["poster"]
    assert poster.endswith("/" + ENTRY["poster"])
    assert (PAGE.parent / poster).resolve().is_file()


def test_duration_badge_equals_manifest_duration():
    badge = re.search(r'<span class="duration-badge">([^<]+)</span>', PAGE_HTML).group(1)
    assert badge == fmt(ENTRY["duration_s"])


def test_embed_carries_exactly_one_captions_track_that_resolves():
    captions = [t for t in SCAN.tracks if t.get("kind") == "captions"]
    assert len(captions) == 1
    track = captions[0]
    assert track["srclang"] == "en" and track["label"]
    src = (PAGE.parent / track["src"]).resolve()
    assert src == (MANIFEST.parent / ENTRY["captions"]).resolve()
    assert src.read_text(encoding="utf-8").startswith("WEBVTT")


# --------------------------------------------------------------------- chips

def test_group_exists_with_role_and_label():
    assert 'class="ve-chapters" role="group"' in PAGE_HTML
    assert 'aria-label="Explainer chapter jump links"' in PAGE_HTML


def test_chip_count_matches_registry():
    assert len(SCAN.chips) == len(BEATS) == 4


def test_chip_seeks_equal_registry_starts():
    for chip, beat in zip(SCAN.chips, BEATS):
        assert float(chip["attrs"]["data-seek"]) == float(beat["t"])


def test_chip_seeks_are_monotonic_and_unique():
    ts = [float(c["attrs"]["data-seek"]) for c in SCAN.chips]
    assert ts == sorted(ts) and len(set(ts)) == len(ts)


def test_chip_seeks_land_inside_beats():
    for chip, beat in zip(SCAN.chips, BEATS):
        assert float(beat["t"]) <= float(chip["attrs"]["data-seek"]) < float(beat["end"])


def test_chip_labels_carry_beat_titles():
    for chip, beat in zip(SCAN.chips, BEATS):
        assert beat["label"].split("·", 1)[1].strip() in chip["text"]


def test_chip_time_badges_equal_formatted_starts():
    for chip, beat in zip(SCAN.chips, BEATS):
        assert fmt(float(beat["t"])) in chip["text"]


def test_chip_aria_labels_are_actionable():
    for chip, beat in zip(SCAN.chips, BEATS):
        al = chip["attrs"]["aria-label"]
        assert al.startswith("Jump to ")
        assert fmt(float(beat["t"])) in al
        assert beat["label"] in al


def test_chips_target_the_video_and_are_buttons():
    for chip in SCAN.chips:
        assert chip["attrs"]["data-video"] == VIDEO_ID
        assert chip["attrs"]["type"] == "button"


def test_last_beat_reaches_manifest_duration():
    assert float(BEATS[-1]["end"]) == float(ENTRY["duration_s"])


def test_no_media_fragment_links():
    assert "#t=" not in PAGE_HTML


def test_chips_sit_between_shell_and_cta():
    assert PAGE_HTML.index("</video>") < PAGE_HTML.index("ve-chapters")
    assert PAGE_HTML.index("ve-chapters") < PAGE_HTML.index("ve-cta")


def test_deep_dive_and_proof_ctas_both_resolve():
    hrefs = set(re.findall(r'class="ve-cta[^"]*"\s+href="#([^"]+)"', PAGE_HTML))
    assert {"deep-dive", PROOF_ID} <= hrefs
    for target in hrefs:
        assert f'id="{target}"' in PAGE_HTML


# ------------------------------------------------------------------- runtime

def test_jumps_script_is_linked_after_ticks():
    assert PAGE_HTML.index(TICKS.name) < PAGE_HTML.index(JUMPS.name)
    assert f'src="../{JUMPS.name}"' in PAGE_HTML


def test_jumps_runtime_seeks_video_currenttime():
    src = JUMPS.read_text(encoding="utf-8")
    assert "getElementById" in src and "data-video" in src
    assert "currentTime" in src
    assert "data-seek" in src


def test_chips_meet_tap_target_law():
    rule = re.search(r"\.ve-chip\{[^}]*\}", CSS_TEXT).group(0)
    assert "min-height:45px" in rule and "min-width:45px" in rule


# --------------------------------------------------------------------- proof

def test_proof_section_is_landmarked_and_labelled():
    assert f'<section id="{PROOF_ID}" aria-label=' in PAGE_HTML
    assert "Viseme Transition Proof" in proof_section()


def test_proof_section_borrows_only_existing_styles():
    section = proof_section()
    classes = set(re.findall(r'class="([^"]+)"', section))
    used = {c for group in classes for c in group.split()}
    assert used <= {"proof-strip", "ps-card", "ps-k", "ps-v", "ps-s", "pf4-verify-note"}
    for cls in ("proof-strip", "ps-card", "ps-k", "ps-v", "ps-s"):
        assert f".{cls}{{" in PAGE_HTML or f".{cls}{{" in CSS_TEXT


def test_proof_section_adds_no_new_colour_literals():
    section = proof_section()
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", section)
    assert "style=" not in section


def test_every_proof_card_has_a_key_value_and_source_line():
    cards = re.findall(r'<div class="ps-card">(.*?)</div>', proof_section(), re.S)
    assert len(cards) >= 7
    for card in cards:
        for cls in ("ps-k", "ps-v", "ps-s"):
            assert f'class="{cls}"' in card, card


def test_every_printed_decimal_occurs_in_the_results_table():
    """CS 23 has no markdown source; the Measured Results table is the source."""
    table = results_table()
    section = proof_section()
    for token in re.findall(r"\d+\.\d+", section):
        assert token in table, f"{token} is not in the Measured Results table"


def test_proof_headline_aggregates_equal_the_results_table():
    table = results_table()
    section = proof_section()
    for figure in ("0/1,225", "1,225", "85.0", "18.0", "37.3", "0.081 ms",
                   "201/1,225", "35/35", "33/35"):
        assert figure in section, figure
        assert figure in table or figure.replace("ms", " ms") in table, figure


def test_proof_states_the_honest_boundary():
    note = proof_section().split('class="pf4-verify-note"', 1)[1]
    assert "does not claim" in note
    assert "33/35" in note and "0.25s" in note


def test_no_cross_attribution_to_other_case_studies():
    lowered = proof_section().lower()
    for other in ("cs 24", "cs 25", "cs 26", "cs 22", "case-study-24", "case-study-25",
                  "moe-kv", "qwen4-3toad", "taint"):
        assert other not in lowered, other


# --------------------------------------------------------------- VideoObject

def test_exactly_one_videoobject_node_on_the_page():
    nodes = ld_nodes()
    assert sum(1 for n in nodes if n.get("@type") == "VideoObject") == 1
    assert any(n.get("@type") == "TechArticle" for n in nodes)


def test_videoobject_name_equals_manifest_title():
    assert ld_nodes()[1]["name"] == ENTRY["title"]


def test_videoobject_description_equals_manifest_description():
    assert ld_nodes()[1]["description"] == ENTRY["description"]


def test_videoobject_duration_derives_from_manifest_seconds():
    secs = int(ENTRY["duration_s"])
    assert ld_nodes()[1]["duration"] == f"PT{secs}S"


def test_videoobject_urls_are_absolute_and_resolve_on_disk():
    node = ld_nodes()[1]
    for url in (node["contentUrl"], node["thumbnailUrl"]):
        assert url.startswith(ORIGIN + "/")
        assert (SITE / url[len(ORIGIN) + 1:]).is_file(), url


def test_videoobject_content_url_names_video_bytes_not_a_page():
    node = ld_nodes()[1]
    assert node["contentUrl"].endswith("/" + ENTRY["mp4"])
    assert node["contentUrl"] != node["thumbnailUrl"]


def test_videoobject_thumbnail_equals_the_video_poster_file():
    node = ld_nodes()[1]
    assert node["thumbnailUrl"].endswith("/" + ENTRY["poster"])
    assert SCAN.video_attrs["poster"].endswith(ENTRY["poster"])


def test_videoobject_uploaddate_is_iso8601_with_offset():
    upload = ld_nodes()[1]["uploadDate"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}", upload), upload


def test_videoobject_description_carries_no_markup():
    desc = ld_nodes()[1]["description"]
    assert "<" not in desc and "&amp;" not in desc and "&lt;" not in desc


def test_every_declarer_of_this_media_shares_one_thumbnail_url():
    """Google: use the same thumbnail URL per video across all metadata."""
    seen = set()
    for page in SITE.rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        if ENTRY["mp4"] not in text:
            continue
        for url in re.findall(r'"thumbnailUrl":\s*"([^"]+)"', text):
            if url.endswith(ENTRY["poster"]):
                seen.add(url)
    assert seen == {f"{ORIGIN}/media/videos/{ENTRY['poster']}"}, seen
