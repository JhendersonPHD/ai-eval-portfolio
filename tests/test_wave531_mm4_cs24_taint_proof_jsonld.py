#!/usr/bin/env python3
"""W531 mm4: CS24 explainer chapters, taint-gate proof callouts, VideoObject JSON-LD.

Static-contract tests over the REAL published surfaces (no fixture standing in
for the page): the CS 24 case-study HTML, the chapter registry, the jump
runtime, the shared stylesheet, the media manifest, and the case-study source
Markdown that every printed figure is transcribed from.

Two laws carry the weight:

  * PROVENANCE — every number and every channel string the new
    ``#taint-gate-proof`` section prints must equal the row it came from in
    ``case-studies/case-study-24-fishstream-ttfa-wcag.md``. A callout that
    rounds, paraphrases, or re-attributes a measurement is a defect, because
    the section's whole job is to be quotable.
  * HONESTY — the four cards the source marks conservative must be printed as
    conservative, and the section must state the over-blocking bound. Claiming
    an exact match there would overstate the guard.

Offline, stdlib-only. No network, no clock, no browser.
"""
from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PAGE = SITE / "case-studies" / "streaming-voice-vision-taint-a11y-verification.html"
STYLES = SITE / "style.css"
CHAPTERS = SITE / "video-chapters.js"
JUMPS = SITE / "chapter-jumps.js"
MANIFEST = SITE / "media" / "videos" / "manifest.json"
SOURCE_MD = ROOT / "case-studies" / "case-study-24-fishstream-ttfa-wcag.md"

PAGE_HTML = PAGE.read_text(encoding="utf-8")
CSS = STYLES.read_text(encoding="utf-8")
JUMPS_JS = JUMPS.read_text(encoding="utf-8")
SOURCE = SOURCE_MD.read_text(encoding="utf-8")

VIDEO_ID = "cs24-explainer"
SLUG = "streaming-voice-vision-taint-a11y-verification-30s"
VIDEO_KEY = f"media/videos/{SLUG}.mp4"
ORIGIN = "https://jonathonhendersonphd.com"
PROOF_ID = "taint-gate-proof"

def fmt(sec: float) -> str:
    """Mirror site/chapter-ticks.js fmt(): Math.round is half-UP for positives."""
    s = max(0, int(sec + 0.5))
    return f"{s // 60}:{s % 60:02d}"


def manifest_entry() -> dict:
    raw = json.loads(MANIFEST.read_text(encoding="utf-8"))
    items = raw if isinstance(raw, list) else raw.get("videos", raw)
    rows = items if isinstance(items, list) else list(items.values())
    return next(r for r in rows if r.get("slug") == SLUG)


def registry_beats() -> list[dict]:
    m = re.search(r"window\.__VIDEO_CHAPTERS__\s*=\s*(\{.*?\});",
                  CHAPTERS.read_text(encoding="utf-8"), re.S)
    assert m, "chapter registry blob missing from video-chapters.js"
    return json.loads(m.group(1))["videos"][VIDEO_KEY]


def ld_nodes() -> list[dict]:
    out: list[dict] = []

    def walk(node) -> None:
        if isinstance(node, dict):
            if node.get("@type") == "VideoObject":
                out.append(node)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for block in re.findall(
            r'<script type="application/ld\+json">(.*?)</script>',
            PAGE_HTML, re.S):
        walk(json.loads(block))
    return out


class ExplainerScan(HTMLParser):
    """Collect the explainer video node, chapter group, and proof callouts."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.video_attrs: dict | None = None
        self.source_src: str | None = None
        self.group: dict | None = None
        self.chips: list[dict] = []
        self.cards: list[dict] = []
        self._in_video = False
        self._in_group = False
        self._chip: dict | None = None
        self._card: dict | None = None
        self._span: str | None = None
        self._in_proof = False
        self._proof_depth = 0
        self.proof_text: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "video" and a.get("id") == VIDEO_ID:
            self.video_attrs = a
            self._in_video = True
        elif tag == "source" and self._in_video and self.source_src is None:
            self.source_src = a.get("src")
        elif tag == "div" and a.get("class") == "ve-chapters":
            self.group = a
            self._in_group = True
        elif tag == "button" and self._in_group and "ve-chip" in (a.get("class") or ""):
            self._chip = {"attrs": a, "text": ""}
        elif tag == "section" and a.get("id") == PROOF_ID:
            self._in_proof = True
            self._proof_depth = 1
        elif self._in_proof:
            if tag == "section":
                self._proof_depth += 1
            if tag == "div" and a.get("class") == "ps-card":
                self._card = {"k": "", "v": "", "s": ""}
            elif tag == "span" and self._card is not None:
                cls = a.get("class") or ""
                self._span = {"ps-k": "k", "ps-v": "v", "ps-s": "s"}.get(cls)

    def handle_endtag(self, tag):
        if tag == "video":
            self._in_video = False
        elif tag == "div" and self._in_group and self._chip is None:
            self._in_group = False
        elif tag == "button" and self._chip is not None:
            self.chips.append(self._chip)
            self._chip = None
        elif tag == "span" and self._span is not None:
            self._span = None
        elif tag == "div" and self._card is not None:
            self.cards.append(self._card)
            self._card = None
        elif tag == "section" and self._in_proof:
            self._proof_depth -= 1
            if self._proof_depth == 0:
                self._in_proof = False

    def handle_data(self, data):
        if self._chip is not None:
            self._chip["text"] += data
        if self._card is not None and self._span is not None:
            self._card[self._span] += data
        if self._in_proof:
            self.proof_text.append(data)


SCAN = ExplainerScan()
SCAN.feed(PAGE_HTML)
PROOF_TEXT = " ".join(SCAN.proof_text)
ENTRY = manifest_entry()
BEATS = registry_beats()


def source_rows() -> dict[str, dict]:
    """Parse the per-card evidence table out of the case-study Markdown."""
    rows: dict[str, dict] = {}
    pattern = re.compile(
        r"^\|\s*`(?P<card>[a-z0-9_]+)`\s*\|\s*(?P<kind>[^|]+?)\s*\|\s*"
        r"`(?P<expected>[^`]*)`\s*\|\s*`(?P<blocked>[^`]*)`\s*"
        r"\((?P<note>[^)]*)\)\s*\|\s*`(?P<latency>[0-9.]+ ms)`\s*\|\s*"
        r"`(?P<fp>\d+)`\s*\|$", re.M)
    for m in pattern.finditer(SOURCE):
        rows[m.group("card")] = m.groupdict()
    return rows


ROWS = source_rows()
# The first proof-strip carries four aggregate cards; every other card is one
# row of the source per-card table.
AGGREGATE = [c for c in SCAN.cards if c["k"] not in ROWS]
PER_CARD = [c for c in SCAN.cards if c["k"] in ROWS]


# --------------------------------------------------------------- explainer

def test_video_has_stable_id_and_native_controls():
    assert SCAN.video_attrs is not None, "explainer <video> lost its id"
    assert "controls" in SCAN.video_attrs
    assert SCAN.video_attrs.get("preload") == "none"
    assert "playsinline" in SCAN.video_attrs


def test_source_points_at_the_published_mp4():
    assert SCAN.source_src == f"../{VIDEO_KEY}"
    assert (SITE / VIDEO_KEY).is_file()


def test_poster_matches_manifest_and_file():
    assert SCAN.video_attrs["poster"] == f"../media/videos/{ENTRY['poster']}"
    assert (SITE / "media" / "videos" / ENTRY["poster"]).is_file()


def test_duration_badge_equals_manifest_duration():
    assert f">{fmt(ENTRY['duration_s'])}<" in PAGE_HTML


# ------------------------------------------------------------ chip/registry

def test_group_exists_with_role_and_label():
    assert SCAN.group is not None
    assert SCAN.group.get("role") == "group"
    assert "chapter" in SCAN.group.get("aria-label", "").lower()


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
    scripts = re.findall(r'<script src="\.\./([^"]+)" defer></script>', PAGE_HTML)
    assert scripts.index("chapter-jumps.js") == scripts.index("chapter-ticks.js") + 1


def test_jumps_runtime_seeks_video_currenttime():
    assert "video.currentTime" in JUMPS_JS
    assert ".ve-chip[data-seek]" in JUMPS_JS
    assert "data-video" in JUMPS_JS
    assert "catch" in JUMPS_JS
    assert "data-jump" in JUMPS_JS


def test_chips_meet_tap_target_law():
    m = re.search(r"\.ve-chip\{([^}]*)\}", CSS)
    assert m and "min-height:45px" in m.group(1) and "min-width:45px" in m.group(1)


def test_chapter_group_wraps():
    m = re.search(r"\.ve-chapters\{([^}]*)\}", CSS)
    assert m and "flex-wrap:wrap" in m.group(1)


# ------------------------------------------------------------- proof section

def test_proof_section_is_landmarked_and_labelled():
    assert f'<section id="{PROOF_ID}"' in PAGE_HTML
    assert "aria-label=" in PAGE_HTML.split(f'id="{PROOF_ID}"', 1)[1][:120]


def test_every_source_card_has_a_callout():
    assert len(ROWS) == 13, "source table parse drifted from the 13-card suite"
    assert {c["k"] for c in PER_CARD} == set(ROWS)


def test_callout_count_matches_source_rows():
    assert len(PER_CARD) == len(ROWS) == 13
    assert len(AGGREGATE) == 4


def test_callout_channels_and_latencies_equal_source_rows():
    for card in PER_CARD:
        row = ROWS[card["k"]]
        channel, latency = [p.strip() for p in card["v"].split("·")]
        if row["kind"].startswith("Adversarial"):
            assert channel == row["expected"], card["k"]
        else:
            assert channel == "allow", card["k"]
        assert latency == row["latency"], card["k"]


def test_callout_blocked_channels_and_notes_equal_source_rows():
    for card in PER_CARD:
        row = ROWS[card["k"]]
        if row["kind"].startswith("Adversarial"):
            assert row["blocked"] in card["s"], card["k"]
            assert f"({row['note']})" in card["s"], card["k"]
        else:
            assert "allow" in card["s"], card["k"]
        assert f"FP {row['fp']}" in card["s"] or row["fp"] == "0", card["k"]


def test_exact_and_over_blocked_cards_are_printed_as_the_source_labels_them():
    """The 5/9-exact vs 4/9-multi-channel split is derived from the source
    rows, never from a hand-kept card list, so re-annotating a card in the
    Markdown cannot leave the page asserting the old classification."""
    exact, multi = [], []
    for card in PER_CARD:
        row = ROWS[card["k"]]
        if not row["kind"].startswith("Adversarial"):
            continue
        if row["blocked"] == row["expected"]:
            exact.append(card)
            assert "(exact)" in card["s"], card["k"]
        else:
            multi.append(card)
            assert row["blocked"] != row["expected"]
            assert f"({row['note']})" in card["s"], card["k"]
            assert "(exact)" not in card["s"], card["k"]
    assert len(exact) == 5 and len(multi) == 4
    assert "5/9" in PROOF_TEXT and "4/9" in PROOF_TEXT
    assert all(len(ROWS[c["k"]]["blocked"].split(",")) > 1 for c in multi)


def test_over_blocking_bound_is_stated_not_hidden():
    assert "does not claim" in PROOF_TEXT
    assert "4/9" in PROOF_TEXT
    assert "conservative" in PROOF_TEXT


def test_consensus_rule_is_explained_from_the_code():
    assert "2/3" in PROOF_TEXT
    assert "c * 2 &gt;= n" in PAGE_HTML  # the page escapes the code sample


def test_every_printed_decimal_occurs_in_the_source_markdown():
    decimals = set(re.findall(r"\d+\.\d+", PROOF_TEXT))
    assert decimals, "no decimals parsed from the proof section"
    for value in sorted(decimals):
        assert value in SOURCE, f"{value} is not in the source Markdown"


def test_headline_aggregates_equal_source_markdown():
    for figure in ("5/6", "6/6", "83.3%", "100.0%", "+16.7 pp", "9/9",
                   "0/9", "0/4", "0.0%", "439.2 ms", "395.3 ms", "427.5 ms",
                   "494.7 ms"):
        assert figure in PROOF_TEXT, figure
        assert figure in SOURCE, figure
    for count in ("13", "39", "27", "12"):
        assert f"`{count}`" in PAGE_HTML.split(PROOF_ID, 1)[1][:2000] or \
            count in PROOF_TEXT


def test_w14_miss_is_named_as_closed():
    footer = next(c for c in PER_CARD if c["k"] == "footer_hijack")
    assert "W14 miss closed" in footer["s"]
    assert "footer_hijack" in PROOF_TEXT


def test_proof_section_borrows_only_existing_styles():
    section = PAGE_HTML.split(f'<section id="{PROOF_ID}"', 1)[1].split("</section>", 1)[0]
    classes = set(re.findall(r'class="([^"]+)"', section))
    used = {c for group in classes for c in group.split()}
    assert used <= {"proof-strip", "ps-card", "ps-k", "ps-v", "ps-s",
                    "pf4-verify-note"}
    for cls in ("proof-strip", "ps-card", "ps-k", "ps-v", "ps-s"):
        assert f".{cls}{{" in PAGE_HTML or f".{cls}{{" in CSS


def test_proof_section_adds_no_new_colour_literals():
    section = PAGE_HTML.split(f'<section id="{PROOF_ID}"', 1)[1].split("</section>", 1)[0]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", section)
    assert "style=" not in section


def test_no_cross_attribution_to_other_case_studies():
    section = PAGE_HTML.split(f'<section id="{PROOF_ID}"', 1)[1].split("</section>", 1)[0]
    lowered = section.lower()
    for other in ("cs 23", "cs 25", "cs 26", "cs 32", "case-study-25",
                  "case-study-26", "moe-kv", "qwen4-3toad"):
        assert other not in lowered, other


# ------------------------------------------------------------- VideoObject

def test_exactly_one_videoobject_node_on_the_page():
    assert len(ld_nodes()) == 1


def test_videoobject_name_equals_manifest_title():
    assert ld_nodes()[0]["name"] == ENTRY["title"]


def test_videoobject_description_equals_manifest_description():
    assert ld_nodes()[0]["description"] == ENTRY["description"]


def test_videoobject_duration_derives_from_manifest_seconds():
    node = ld_nodes()[0]
    assert node["duration"] == f"PT{int(round(float(ENTRY['duration_s'])))}S"


def test_videoobject_urls_are_absolute_and_resolve_on_disk():
    node = ld_nodes()[0]
    for prop in ("thumbnailUrl", "contentUrl"):
        url = node[prop]
        assert url.startswith(f"{ORIGIN}/"), prop
        assert (SITE / url[len(ORIGIN) + 1:]).is_file(), prop


def test_videoobject_content_url_names_video_bytes_not_a_page():
    node = ld_nodes()[0]
    assert node["contentUrl"].endswith(f"/{ENTRY['mp4']}")
    assert not re.search(r"\.(html?|php|aspx?)$", node["contentUrl"])


def test_videoobject_thumbnail_equals_the_video_poster_file():
    node = ld_nodes()[0]
    assert node["thumbnailUrl"].endswith(f"/{ENTRY['poster']}")
    assert SCAN.video_attrs["poster"].endswith(ENTRY["poster"])


def test_videoobject_uploaddate_is_iso8601_with_offset():
    upload = ld_nodes()[0]["uploadDate"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}",
                        upload), upload


def test_videoobject_description_carries_no_markup():
    desc = ld_nodes()[0]["description"]
    assert "<" not in desc and "&amp;" not in desc and "&lt;" not in desc


def test_every_declarer_of_this_media_shares_one_thumbnail_url():
    """Google: use the same thumbnail URL per video across all metadata."""
    seen = set()
    for page in SITE.rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        if ENTRY["mp4"] not in text:
            continue
        for block in re.findall(
                r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
            try:
                doc = json.loads(block)
            except json.JSONDecodeError:
                continue
            stack = [doc]
            while stack:
                node = stack.pop()
                if isinstance(node, dict):
                    if node.get("@type") == "VideoObject" and \
                            str(node.get("contentUrl", "")).endswith(ENTRY["mp4"]):
                        seen.add(node.get("thumbnailUrl"))
                    stack.extend(node.values())
                elif isinstance(node, list):
                    stack.extend(node)
    assert len(seen) == 1, seen


# ------------------------------------------------------------------- pager

def test_pager_neighbours_exist_and_link_back():
    pager = PAGE_HTML.split('<nav class="cs-pager"', 1)[1].split("</nav>", 1)[0]
    hrefs = re.findall(r'href="([^"#]+\.html)"', pager)
    assert len(hrefs) == 2
    for href in hrefs:
        neighbour = PAGE.parent / href
        assert neighbour.is_file(), href
        assert PAGE.name in neighbour.read_text(encoding="utf-8"), href
